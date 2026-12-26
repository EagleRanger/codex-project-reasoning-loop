"""Compare two local sets of evidence. No task state, network or writes."""
import argparse
import json
import math
import re
import sys


def pointer(value, at: str):
    if not at:
        return value
    if not at.startswith("/"):
        raise ValueError("JSON selection must be an RFC 6901 pointer beginning with /")
    for part in at[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(value, list):
            if not re.fullmatch(r"0|[1-9][0-9]*", part):
                raise ValueError("Invalid JSON array index")
            value = value[int(part)]
        elif isinstance(value, dict):
            value = value[part]
        else:
            raise ValueError("JSON pointer enters a scalar")
    return value


def _verdict(record, at, accepted, rejected):
    try:
        value = pointer(record, at)
    except (KeyError, IndexError, TypeError, ValueError):
        return "unknown"
    if type(value) is type(accepted) and value == accepted:
        return "passed"
    if rejected is not None and type(value) is type(rejected) and value == rejected:
        return "failed"
    return "unknown"


def _required_fields(source, at):
    fields = pointer(source, at)
    if isinstance(fields, list) and all(isinstance(p, str) for p in fields):
        fields = {p: p for p in fields}
    if (not isinstance(fields, dict) or not fields
            or any(not isinstance(label, str) or not label.strip()
                   or not isinstance(path, str) or not path.startswith("/") for label, path in fields.items())):
        raise ValueError("Expected a non-empty list of result pointers or a label-to-pointer mapping in the original requirements")
    return fields


DIMENSIONS = ("interventions", "recurrences", "steps", "resources")


def contradicted(record):
    if not isinstance(record,dict):
        return False
    return (any(record.get(k) is False for k in ('ok','success','verified','passed'))
            or any(type(record.get(k)) is int and record[k]!=0 for k in ('exit','exit_code','returncode'))
            or any(record.get(k) for k in ('failed','failures','errors','unfinished_steps'))
            or str(record.get('status','')).lower() in
                ('failed','error','partial','blocked','in_progress','paused','cancelled','unverified'))


def assess_alternative(a, b, changes, measures=None, invocation=None):
    """Compare only recorded costs under a previously checked common basis. Never promote."""
    paths = {key: "/metrics/"+key for key in DIMENSIONS}
    if (any(isinstance(x,dict) and isinstance(x.get('metrics'),dict) and 'elapsed_ms' in x['metrics']
            for x in (a,b)) or any(s.startswith('elapsed_ms=') for s in measures or ())):
        paths['elapsed_ms'] = '/metrics/elapsed_ms'
    explicit = set()
    for spec in measures or ():
        key, _, path = spec.partition("=")
        if key not in paths or not path.startswith("/") or key in explicit:
            raise ValueError("每个比较项只指定一次，例如 steps=/actions")
        paths[key] = path
        explicit.add(key)
    if len(set(paths.values())) != len(paths):
        raise ValueError("同一计量字段不能算作两种收益")
    measured = {}
    for key, path in paths.items():
        try:
            old, new = pointer(a, path), pointer(b, path)
            if all(type(x) in (int, float) and x >= 0 and math.isfinite(x) for x in (old,new)):
                measured[key] = {"pointer":path, "before":old, "after":new, "delta":new-old}
        except (KeyError, IndexError, TypeError, ValueError, OverflowError):
            continue
    unknown = [k for k in paths if k not in measured]
    improved = [k for k,v in measured.items() if v["delta"]<0]
    worse = [k for k,v in measured.items() if v["delta"]>0]
    changes = set(changes)
    if contradicted(b) or changes & {"regressed","still_failing"}:
        verdict, action = "reject","候选未过原验收。保留有效部分，修失败项。"
    elif (contradicted(a) and "recovered" not in changes) or not changes or changes - {"retained","recovered"}:
        verdict, action = "unverified","两版验收证据不全，先核原成果。"
    elif invocation != "observed":
        verdict, action = "unattributed","未证实候选实际执行，先核调用。"
    elif worse and (improved or "recovered" in changes):
        verdict, action = "tradeoff","收益伴随额外代价，查能否保留收益并去掉新增负担。"
    elif worse:
        verdict, action = "keep","已知成本上升且未见收益，沿用原方案。"
    elif unknown:
        verdict, action = "partial","只认已证实的差异，后续从同类实绩核缺项。"
    elif improved or "recovered" in changes:
        verdict, action = "prefer_candidate","验证独立样本和边界反例，确认后在原入口替换旧做法，保留回退。"
    else:
        verdict, action = "keep","未见增益，不叠加新做法。"
    return {"verdict":verdict,"quality_improved":"recovered" in changes and changes <= {"retained","recovered"},
            "measured":measured,"unknown":unknown,"improved":improved,"worse":worse,
            "elapsed_status":"measured" if "elapsed_ms" in measured else "unknown",
            **({"measure_paths":{k:paths[k] for k in sorted(explicit)}} if explicit else {}),
            "next":action,"auto_promote":False}


def compare(data, measures=None, *, allow_first=False):
    task=data["task"]
    basis=task["basis"]
    if not isinstance(basis,dict) or not basis:
        raise ValueError("Supply a nonempty, versioned comparison basis")
    fields=_required_fields(task, "/requirements")
    if len(set(fields.values()))!=len(fields):
        raise ValueError("Use a distinct original check per result pointer")
    def key(value):
        return json.dumps(value,sort_keys=True,allow_nan=False)
    def gather(group):
        rows=data[group]
        rows=rows if isinstance(rows,list) else [rows]
        if not rows or any(not isinstance(r,dict) or key(r.get("basis"))!=key(basis) for r in rows):
            raise ValueError("Different object, version or acceptance basis")
        votes={}
        for name,at in fields.items():
            states={_verdict(row,at,True,False) for row in rows}-{"unknown"}
            votes[name]=("conflict" if len(states)>1 else next(iter(states),"unknown"))
        return rows,votes
    if allow_first and "before" not in data:
        # An initial run has observable checks but no history or measured savings.
        before, old = [], dict.fromkeys(fields, "unknown")
    else:
        before,old=gather("before")
    after,new=gather("after")
    variations = None
    if "variations" in task:
        if __package__:
            from .review_variations import review
        else:
            from review_variations import review
        variations = review(task["variations"], after, before)
    use={_verdict(row,"/used",True,False) for row in after}
    invoked="observed" if use=={"passed"} else "missed" if use=={"failed"} else "unknown"
    mapping={("passed","passed"):"retained",("failed","passed"):"recovered",
             ("passed","failed"):"regressed",("failed","failed"):"still_failing"}
    delta={k:mapping.get((old[k],new[k]),"unknown") for k in fields}
    # Costs in fragments might overlap. Never sum them or choose the cheapest fragment.
    if len(before)!=1 or len(after)!=1:
        before,after=[{}],[{}]
    quality = list(delta.values())
    if variations:
        state = {"pass":"passed", "failed":"failed"}
        for name, case in task["variations"].items():
            if not case.get("explore"):
                pair = (state.get(variations["before"][name]), state.get(variations["cases"][name]))
                quality.append(mapping.get(pair, "unknown"))
    result=assess_alternative(before[0],after[0],quality,measures,invoked)
    if "failed" in new.values():
        result.update(verdict="reject",next="核实际入口。" if invoked=="missed" else "按原要求修失败项，再复验保护项。")
    if variations:
        if variations["status"] == "failed":
            result.update(verdict="reject", quality_improved=False,
                          next="修复失败的变化样本，保留已通过的独立结果。")
        elif variations["status"] in ("conflict", "unverified") and result["verdict"] != "reject":
            result.update(verdict="unverified", quality_improved=False,
                          next="先核缺失或互相矛盾的变化证据。")
        elif variations["status"] == "review" and result["verdict"] == "prefer_candidate":
            result.update(verdict="review", next="核对探索项的适用范围，再决定是否采用。")
    return {"checks":new,"changes":delta,"method":invoked,"comparison":result,
            **({"variations": variations} if variations is not None else {}),
            "business_accepted":False,"authority_granted":False}


def unique(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError("Duplicate keys in evidence")
    return obj


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--measure",action="append",help="Map lower-is-better counters, e.g. steps=/actions")
    args=cli.parse_args()
    try:
        payload=json.loads(sys.stdin.buffer.read().decode("utf-8-sig"),object_pairs_hook=unique)
        result=compare(payload,args.measure)
    except (KeyError,TypeError,ValueError,IndexError,OverflowError) as e:
        print(json.dumps({"verdict":"unverified","error":type(e).__name__,"auto_promote":False}))
        sys.exit(2)
    print(json.dumps(result,allow_nan=False))
