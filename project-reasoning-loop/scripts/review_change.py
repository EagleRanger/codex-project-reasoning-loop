"""Compare two local sets of evidence. No task state, network or writes."""
import argparse
import json
import math
import re
import sys


def named(value):
    return isinstance(value, str) and bool(value.strip())


def implementation_matches(task, row):
    if "entries" in task and row.get("entries") != task["entries"]:
        return False
    choice = task.get("reuse")
    return (not isinstance(choice, dict) or not named(choice.get("id"))
            or row.get("reuse_id") == choice["id"])


def development_review(task, rows, passed):
    """Report evidence for one chosen implementation without running or installing it."""
    reuse = task.get("reuse")
    if not isinstance(reuse, dict) or str(task.get("mode","")).casefold()=="light":
        return None
    def present(field):
        return isinstance(reuse.get(field), str) and bool(reuse[field].strip())
    if not present("source"):
        stage, advice = "compare_sources", "先查本地、官方和成熟项目。方案成形后，去掉新增步骤会损失什么？无损就合并或省去。"
    elif not present("design"):
        stage, advice = "consulted", "先看现有入口能否解决。能就沿用，只为剩余缺口试最短路径。"
    else:
        stage, advice = "design", "落地前试删。每个新增环节要解决什么故障或保护什么？现有入口能做就复用，重复就合并。"
        if (present("id") and rows and isinstance(task.get("basis"), dict) and task["basis"]
                and all(isinstance(r, dict) and implementation_matches(task, r)
                        and r.get("basis") == task["basis"] for r in rows)):
            if passed and task.get("requirements") and len(rows)==1 and rows[0].get("used") is False:
                return {"stage":"review_need", "authority_granted":False,
                        "next":"未用新增步骤也通过了所列检查。先核原目标、漏检和成本，无独立收益就沿用原流程，继续交付。"}
            if not all(r.get("used") is True for r in rows):
                return {"stage":stage, "next":"先核实际调用和结果，缺证不判多余。", "authority_granted":False}
            if passed:
                stage, advice = "checks_passed", "原验收通过，复用效果看下一独立样本。"
            else:
                stage, advice = "invoked", "已调用，按原要求补验实际效果或修复失败项。"
    return {"stage": stage, "next": advice, "authority_granted": False}


def structure_review(task, report, *, finish, compared=False):
    """One decision from existing evidence. No new authorization or business verdict."""
    if str(task.get("mode","")).casefold()=="light":
        return None
    if not finish:
        return "落地前先试删。每项新增职责须能说明防什么错或保护什么，原入口够用就复用。"
    if (report.get("owner_review") or report.get("diagnostics")
            or (report.get("goal_review") or {}).get("met") is False
            or (report.get("delivery_review") or {}).get("status") in
                ("continue_verification","continue_repair")):
        return "先补当前未验项、阻塞或保护项，未解决不确认删合。"
    trial = report.get("daily_trial") or {}
    if trial.get("removed_rule_sha256") or trial.get("simplified_sha256"):
        selected=trial.get("selected")
        rows=trial.get("attempts")
        picks=[x for x in rows if isinstance(x,dict) and x.get("name")==selected] if isinstance(rows,list) else []
        winner=picks[0] if len(picks)==1 else {}
        if (trial.get("state")=="candidate" and named(selected) and selected!="original"
                and winner.get("state")=="prefer_candidate" and winner.get("unknown")==[] and winner.get("worse")==[]
                and isinstance(winner.get("improved"),list) and winner["improved"] and all(map(named,winner["improved"]))
                and named(winner.get("proof")) and re.fullmatch(r"[0-9a-f]{64}",winner["proof"])):
            return "删合候选已过同版对照，沿原入口核异常和独立实绩，不重复试删。"
        return "保留原法。试删未证实净收益，核成本和保护项。"
    if compared:
        cost = report.get("comparison") or {}
        changes = report.get("changes") or {}
        if "regressed" in changes.values() or (report.get("variations") or {}).get("regressed"):
            return "必要保留。删后原有能力退化，恢复受影响的保护，再核原入口。"
        if cost.get("worse"):
            return "保留原路。删后 "+", ".join(cost["worse"])+" 恶化。"
        if (cost.get("verdict")=="prefer_candidate" and not cost.get("quality_improved")
                and not cost.get("unknown") and cost.get("improved") and report.get("method")=="observed"
                and changes and set(changes.values())=={"retained"} and report.get("action")=="review_result"
                and (report.get("variations") or {}).get("status")=="pass"):
            return "可删合。"+", ".join(cost["improved"])+" 改善，原验收与反例通过。采用后复核真实入口。"
    return "待证。隔离删合一处重复职责，核原入口、保护项、异常和成本。无损有益才采用，否则保留。"


def pointer(value, at: str):
    if not at:
        return value
    if not at.startswith("/"):
        raise ValueError("JSON selection must be an RFC 6901 pointer beginning with /")
    for part in at[1:].split("/"):
        if re.search(r"~(?![01])", part):
            raise ValueError("Invalid JSON pointer escape")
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
            or any(record.get(k) is True for k in ('inFlight','in_flight','needs_reconciliation','requires_approval','awaiting_approval'))
            or any(re.sub(r'[ _-]+','',str(record.get(k,'')).strip().casefold()) in
                   ('failed','error','partial','blocked','inprogress','paused','cancelled','canceled',
                    'unverified','pending','inflight','waiting','timeout','timedout','running','queued',
                    'submitted','unknown','unconfirmed','needsreconciliation','awaitingapproval',
                    'approvalrequired','requiresapproval','awaitinguser','failure','fail','regressed')
                   for k in ('status','state')))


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
