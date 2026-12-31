"""Review a local task or compare minimal project summaries. No execution, writes or network."""
import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
import re
import sys

if __package__:
    from .review_change import compare, unique, contradicted, named, implementation_matches, development_review, structure_review
else:
    from review_change import compare, unique, contradicted, named, implementation_matches, development_review, structure_review


SIGNALS = {"acceptance_gap", "repair_entry", "reopen_method", "lost_protection"}
HOLD = {"paused", "cancelled", "in_flight", "pending"}
HASH = re.compile("[0-9a-f]{64}")


def check_ablation(a, b, rule):
    """A trial removing a rule must differ by exactly that line on comparable runs."""
    if a.get("used") is not True:
        raise ValueError("The original method must have run")
    basis = a["basis"]
    if (not all(named(basis.get(k)) for k in ("model", "effort", "input_sha256"))
            or not HASH.fullmatch(basis["input_sha256"].lower())):
        raise ValueError("Missing input or model identity")
    if not named(rule) or len(rule.splitlines()) != 1 or not isinstance(a.get("instructions"), str):
        raise ValueError("Specify one removed instruction")
    lines = a["instructions"].splitlines(keepends=True)
    keep = [s for s in lines if s.rstrip("\r\n") != rule]
    if len(lines) - len(keep) != 1 or "".join(keep) != b.get("instructions"):
        raise ValueError("The runs differ by more than the requested instruction")


def trial(task, before, options, rule=None, artifact=None):
    """Each option must independently preserve quality. Never pool partial receipts."""
    out = {"selected": None, "attempts": {}, "state": "retain", "auto_promote": False}
    if not isinstance(options, dict) or not options or not isinstance(before, dict):
        raise ValueError("Use one baseline and named alternatives")
    if len(options) > 4:
        return dict(out, state="budget")
    finalists = {}
    for name, option in options.items():
        if not named(name) or not isinstance(option, dict):
            raise ValueError("Invalid alternative")
        if receipt_gap(task, option, artifact) or (
                rule is not None and receipt_gap(task, before, artifact)):
            out["attempts"][name] = {"state": "unverified", "reason": "file_evidence"}
            continue
        if not implementation_matches(task, option) or (
                rule is not None and not implementation_matches(task, before)):
            out["attempts"][name] = {"state": "unverified", "reason": "implementation_mismatch"}
            continue
        try:
            report = compare(dict(task=task, before=before, after=option))
            if protected_pair(task,before,option):
                action,reason=pair_protection(task,before,option,require_files=False,
                                              variation=report.get("variations"),artifact=artifact)
                if action!="pass":
                    out["attempts"][name]={"state":"reject" if action=="repair" else "unverified",
                                           "reason":action,"detail":reason}
                    continue
            if rule is not None:
                check_ablation(before, option, rule)
            cost = report["comparison"]
            verdict = cost["verdict"]
            if ("recovered" in report["changes"].values()
                    or report.get("variations", {}).get("recovered")):
                verdict = "review_repair" if verdict == "prefer_candidate" else verdict
            if verdict == "prefer_candidate":
                finalists[name] = {k: v["after"] for k, v in cost["measured"].items()}
            out["attempts"][name] = {"state": verdict, "improved": cost["improved"],
                                     "worse": cost["worse"], "unknown": cost["unknown"]}
        except (ValueError, KeyError, TypeError, IndexError, AttributeError, OverflowError):
            out["attempts"][name] = {"state": "unverified"}
    # Only suggest a candidate that dominates every other qualified alternative.
    winners = [n for n, x in finalists.items()
               if all(set(x)==set(y) and all(x[k] <= v for k, v in y.items()) for y in finalists.values())]
    out["dominated"] = sorted(n for n,x in finalists.items() if any(
        set(x)==set(other) and all(other[k]<=x[k] for k in x) and other!=x
        for other in finalists.values()))
    if len(winners) == 1:
        out.update(selected=winners[0], state="test_locally")
    return out


def matches(root, pin):
    """Only inspect an explicit file below a caller-supplied trusted root."""
    if root is None or not isinstance(pin, dict):
        return False
    path, digest = pin.get("path"), pin.get("sha256")
    if (not named(path) or any(c in path for c in "\\:\0")
            or any(s in ("", ".", "..") for s in path.split("/"))
            or not named(digest) or not HASH.fullmatch(digest)):
        return False
    try:
        base = Path(root).resolve(strict=True)
        file = base / path
        if not file.is_relative_to(base) or file.resolve(strict=True) != file:
            return False
        start = file.stat()
        if not stat.S_ISREG(start.st_mode) or start.st_size == 0:
            return False

        def stamp(st):
            return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns

        def fingerprint(stream):
            h = hashlib.sha256()
            for block in iter(lambda: stream.read(65536), b""):
                h.update(block)
            return h.hexdigest()

        with file.open("rb", buffering=0) as stream:
            first = os.fstat(stream.fileno())
            if stamp(first) != stamp(start) or fingerprint(stream) != digest:
                return False
            if stamp(os.fstat(stream.fileno())) != stamp(first):
                return False
            # Current-content confirmation: an in-place write can preserve size and mtime.
            stream.seek(0)
            if fingerprint(stream) != digest or stamp(os.fstat(stream.fileno())) != stamp(first):
                return False
        # Do not treat a different object at the path as the checked file. This is not a lock.
        return file.resolve(strict=True) == file and stamp(file.stat()) == stamp(first)
    except (OSError, RuntimeError, ValueError):
        return False


def receipt_gap(task, row, artifact):
    """Each current receipt must cover the same declared files, even in a trial."""
    if artifact is not None and "artifact_sha256" in row and row["artifact_sha256"] != artifact["sha256"]:
        return "recheck_version"
    for group in ("artifacts", "entries"):
        if group not in task:
            continue
        expected, seen = task[group], row.get(group)
        if not isinstance(seen, dict) or seen.keys() != expected.keys():
            return "verify_result"
        if seen != expected:
            return "recheck_version"
    if "entries" in task and row.get("used") is not True:
        return "check_entry"
    return None


def current_files(task, root):
    """Read only task-declared paths, never file names taken from a result."""
    files = {}
    for group in ("artifacts", "entries"):
        if group not in task:
            continue
        pins = task[group]
        if not isinstance(pins, dict) or not pins:
            return False
        seen = set()
        for path, digest in pins.items():
            if not named(path) or Path(path) in seen or files.get(path,digest)!=digest:
                return False
            seen.add(Path(path))
            files[path]=digest
    return all(matches(root, {"path": p, "sha256": h}) for p,h in files.items())


def protected_pair(task, *rows):
    # A goal can fail outside the checklist, even in an otherwise plain legacy pair.
    return any(k in task for k in ("entries","artifacts","variations","reuse")) or any(
        isinstance(row,dict) and any(k in row for k in ("goal_review","owner_review","blocked","unresolved","entries","artifacts","reuse_id","artifact_sha256"))
        for row in rows)


def pair_protection(task, before, after, root=None, *, require_files=True, variation=None, project_contract=False, artifact=None):
    """One pre-ranking guard for declared method, evidence, states and counterexamples.

    A missing root never proves current files. Pure comparisons can use already
    matched receipts only where an outer caller independently verified the pins.
    """
    if not isinstance(task,dict) or not isinstance(after,dict) or before is not None and not isinstance(before,dict):
        return "use_project_review", "invalid_result"
    extensions={"goal_checks","object_checks","goal","objective","final_goal","delivery_intent"} if project_contract else set()
    if set(task) - ({"basis","requirements","variations","entries","artifacts",
                     "change","reuse","mode","state","status"} | extensions):
        return "use_project_review", "additional_contract"
    if any(task.get(k, "active") != "active" for k in ("state", "status")):
        return "hold", "task"
    if "reuse" in task and (not isinstance(task["reuse"],dict) or not named(task["reuse"].get("id"))):
        return "check_entry", "unbound_method"
    holds = {"paused", "cancelled", "canceled", "remaining", "owner_review", "diagnostics",
             "repairs", "component_repairs", "awaiting_user", "issue", "needs_owner", "inFlight",
             "in_flight", "needs_reconciliation", "requires_approval", "awaiting_approval"}
    known = holds | {"used", "basis", "entries", "artifacts", "variations", "metrics",
                     "simplified", "reuse_id", "state", "status", "goal_review", "notes",
                     "ok", "success", "verified", "passed", "exit", "exit_code", "returncode",
                     "failed", "failures", "errors", "unfinished_steps", "instructions",
                     "artifact_sha256"}
    fields = task.get("requirements", {})
    paths = set(fields.values() if isinstance(fields, dict) else fields)
    paths.update(task.get("goal_checks", {}).values())
    def declared(value, at):
        if at in paths:
            return True
        return isinstance(value, dict) and bool(value) and all(
            declared(v, at + "/" + k.replace("~", "~0").replace("/", "~1"))
            for k, v in value.items())
    for side, row in ((("before",before),) if before is not None else ()) + (("after",after),):
        if any(row.get(k) for k in holds):
            return "hold", side
        if contradicted(row):
            return "verify_result", "original_checks"
        if any(str(row[k]).casefold() not in {"ok", "pass", "passed", "success", "succeeded", "completed", "done"}
               for k in ("state", "status") if k in row):
            return "verify_result", side
        if "goal_review" in row and (not isinstance(row["goal_review"],dict) or row["goal_review"].get("met") is not True):
            return "verify_result", side
        if "goal_review" in row and set(row["goal_review"]) != {"met"}:
            return "use_project_review", "additional_contract"
        # Receipt identities need an independent pin. Preserve ordinary named Boolean checks.
        for key, bound in (("entries", "entries" in task), ("artifacts", "artifacts" in task),
                           ("reuse_id", "reuse" in task), ("artifact_sha256", artifact is not None)):
            if key in row and not bound and not (row[key] is True and "/" + key in paths):
                return "use_project_review", "unbound_evidence"
        if any(k not in known and not declared(v, "/" + k.replace("~", "~0").replace("/", "~1"))
               for k, v in row.items()):
            return "use_project_review", "additional_contract"
        if set(row.get("metrics", {})) - {"steps", "elapsed_ms", "interventions", "recurrences", "resources"}:
            return "use_project_review", "other_costs"
        # A legacy control may use a different implementation. Bind its roles when
        # the comparison is a same-method counterexample or the control claims them.
        if side=="before" and "variations" not in task and not ({"entries","artifacts","reuse_id","artifact_sha256"} & row.keys()):
            continue
        if not implementation_matches(task, row):
            # Entry fingerprint mismatch is a version/evidence failure, not a new method.
            gap = receipt_gap(task, row, artifact)
            return (gap or "check_entry"), "original_checks" if side == "after" else side
        gap = receipt_gap(task, row, artifact)
        if gap:
            return gap, "original_checks" if side == "after" else side
    if require_files and ((artifact is not None and not matches(root, artifact)) or not current_files(task, root)):
        return "recheck_version", "original_checks"
    if "reuse" in task and after.get("used") is not True:
        return "check_entry", "original_checks"
    if before is not None and "variations" in task and before.get("used") is not True:
        return "check_entry", "before"
    if "variations" in task:
        if variation is None:
            if __package__:
                from .review_variations import review as variations
            else:
                from review_variations import review as variations
            variation = variations(task["variations"], [after], [before] if before is not None else [])
        if variation["status"] == "failed":
            return "repair", "lost_protection"
        if variation["status"] != "pass":
            return "verify_result", "original_checks"
        if before is not None and set(variation["before"].values()) != {"pass"}:
            return "verify_result", "different_or_incomplete_controls"
    return "pass", "declared_protection"


def recovery_digest(task, artifact, after):
    """Summaries identify output content only. A renamed copy is the same evidence."""
    if artifact is not None:
        if after.get("artifact_sha256") == artifact["sha256"]:
            return artifact["sha256"]
        return None
    hashes = sorted(set(task.get("artifacts", {}).values()))
    if not hashes:
        return None
    if len(hashes) == 1:
        return hashes[0]
    return hashlib.sha256("".join(hashes).encode("ascii")).hexdigest()


def daily(data, root=None):
    """Review one current result against the existing review_change contract."""
    state = data.get("state", "active")
    if state in HOLD:
        return {"action": "hold", "state": state}
    if state != "active":
        raise ValueError("Unknown task state")
    issue = data.get("issue", False)
    needs_owner = data.get("needs_owner", False)
    if type(issue) is not bool or type(needs_owner) is not bool:
        raise ValueError("Use boolean issue and needs_owner")
    task = data["task"]
    if "after" not in data and set(data) <= {"task", "project", "state", "needs_owner", "issue"}:
        if needs_owner:
            return {"action": "refer_owner"}
        step = development_review(task, [], False)
        if not step or issue:
            return {"action": "verify_result"}
        return {"action": "prepare", "development_review": step}
    # compare treats a one-record list as one run. Use that same record for protection.
    baseline = data.get("before")
    if isinstance(baseline, list) and len(baseline) == 1:
        data = dict(data, before=baseline[0])
    result = compare(data, allow_first=True)
    checks = set(result["checks"].values())
    variation = result.get("variations", {}).get("status", "pass")
    green = checks == {"passed"} and variation == "pass"
    regression = ("regressed" in result["changes"].values()
                  or bool(result.get("variations", {}).get("regressed")))
    out = {"checks": result["checks"], "changes": result["changes"], "method": result["method"]}
    if "before" not in data:
        out["baseline"] = "absent"
    if "variations" in result:
        out["variations"] = result["variations"]
    artifact = data.get("artifact")
    if "artifact" in data and "artifacts" in task:
        raise ValueError("Choose one output contract")
    if ("artifact" in data and not matches(root, artifact)) or not current_files(task, root):
        return dict(out, action="recheck_version")
    rows = data["after"] if isinstance(data["after"], list) else [data["after"]]
    options=data.get("candidates")
    prepared_trial=None
    if options and not issue and not needs_owner and "before" in data:
        if not isinstance(options,dict) or "after" in options:
            raise ValueError("Use unique alternative names other than after")
        prepared_trial=trial(task,data["before"],{"after":data["after"],**options},data.get("without_rule"),artifact)
        winner=prepared_trial.get("selected")
        if winner and winner!="after":
            selected=compare(dict(task=task,before=data["before"],after=options[winner]))
            out.update({k:selected[k] for k in ("checks","changes","method")})
            if "variations" in selected:out["variations"]=selected["variations"]
            return dict(out,action=prepared_trial["state"],trial=prepared_trial)
    gaps = {receipt_gap(task, row, artifact) for row in rows}
    wrong_method = "check_entry" in gaps or any(not implementation_matches(task, row) for row in rows)
    if wrong_method:
        out["method"] = "unknown"
    for action in ("recheck_version", "verify_result"):
        if action in gaps:
            return dict(out, action=action)
    if green and any(contradicted(row) or (isinstance(row,dict) and (
            ("goal_review" in row and (not isinstance(row["goal_review"],dict) or row["goal_review"].get("met") is not True))
            or row.get("owner_review") or row.get("blocked") or row.get("unresolved"))) for row in rows):
        return dict(out, action="verify_result")
    if issue or "failed" in checks or variation == "failed":
        if issue and green:
            signal = "acceptance_gap"
        elif wrong_method or result["method"] == "missed":
            signal = "repair_entry"
        elif regression:
            signal = "lost_protection"
        elif out["method"] == "observed":
            signal = "reopen_method"
        else:
            signal = None
        action = "repair_check" if signal == "acceptance_gap" else "repair"
        return dict(out, action="refer_owner" if needs_owner else action, signal=signal)
    if not green:
        return dict(out, action="verify_result")
    if needs_owner:
        return dict(out, action="refer_owner")
    if "before" not in data and {"repair", "candidates", "without_rule"}.intersection(data):
        return dict(out, action="verify_result")
    if wrong_method:
        return dict(out, action="check_entry")
    if "repair" in data:
        proof = data["repair"]
        signal = proof["signal"]
        # Re-evaluate the old defect and a protected control under the same corrected
        # checks. A file digest alone says nothing about the quality of its contents.
        after = data["after"]
        changes = result["changes"]
        digest = recovery_digest(task, artifact, after) if isinstance(after, dict) else None
        old_cases = result.get("variations", {}).get("before", {})
        if (signal not in SIGNALS or result["method"] != "observed" or not digest
                or any(old_cases[name] not in {"pass", "failed"}
                       for name, case in task.get("variations", {}).items() if not case.get("explore"))
                or changes.get(proof.get("failed")) != "recovered"
                or changes.get(proof.get("control")) != "retained"
                or "unknown" in changes.values()):
            return dict(out, action="verify_result")
        out["action"] = "resume_original"
        if named(data.get("project")):
            out["summary"] = {"project": data["project"], "signal": signal,
                              "evidence": digest}
        return out
    if result["method"] == "missed":
        return dict(out, action="check_entry")
    if "before" not in data:
        return dict(out, action="review_result")
    if "candidates" in data or "without_rule" in data:
        options = data.get("candidates", {})
        if not isinstance(options, dict) or "after" in options:
            raise ValueError("Use unique alternative names other than after")
        comparison = prepared_trial or trial(task, data["before"], {"after": data["after"], **options},
                           data.get("without_rule"), artifact)
        return dict(out, action=comparison["state"], trial=comparison)
    costs=result["comparison"]
    if costs["verdict"]=="prefer_candidate" and protected_pair(task,data["before"],*rows):
        if set(result["changes"].values())!={"retained"} or result.get("variations",{}).get("recovered"):
            costs=dict(costs,verdict="review_repair")
        elif len(rows)==1 and isinstance(data["before"],dict):
            action,reason=pair_protection(task,data["before"],rows[0],require_files=False,
                                          variation=result.get("variations"),artifact=artifact)
            if action!="pass":
                return dict(out,action=action,signal=reason)
    return dict(out, action="review_result", comparison=costs)


def weekly(rows, previous):
    """Only distinct project and evidence pairs can suggest a common cause."""
    if not isinstance(rows, list) or not isinstance(previous, dict):
        raise ValueError("Expected summaries and the previous signals map")
    signals = {}
    for row in rows:
        project, signal, digest = row["project"], row["signal"], row["evidence"]
        if (not named(project) or signal not in SIGNALS or not named(digest)
                or not HASH.fullmatch(digest)):
            raise ValueError("Invalid project signal")
        signals.setdefault(signal, {}).setdefault(digest, set()).add(project.strip())
    shared = {}
    for signal, objects in signals.items():
        # A copied receipt with inconsistent ownership cannot establish independence.
        projects = sorted({next(iter(p)) for p in objects.values() if len(p) == 1})
        if len(projects) > 1:
            shared[signal] = projects
    return {"signals": shared, "shared_checks": [
        {"signal": k, "projects": p} for k, p in sorted(shared.items()) if previous.get(k) != p
    ]}


def capability(spec, rows, root=None):
    """Keep the task contract authoritative. Results can add facts, never relax checks."""
    if __package__:
        from .review_readiness import review_capability
    else:
        from review_readiness import review_capability
    if not isinstance(spec,dict):
        raise ValueError("capability contract required")
    if spec.get("state") in HOLD:
        return review_capability(spec,root)
    facts=spec.get("observations",[])
    if not isinstance(facts,list):
        raise ValueError("observation list required")
    facts=list(facts)
    for row in rows:
        extra=row.get("capability_observations",[])
        if not isinstance(extra,list) or "capability_review" in row:
            raise ValueError("conflicting or invalid capability data")
        facts.extend(extra)
    return review_capability(dict(spec,observations=facts),root)


def review(data, root=None):
    if not isinstance(data,dict):
        raise ValueError("object required")
    if "capability_trigger" in data:
        if set(data) != {"capability_trigger"}:
            raise ValueError("Review trigger independently")
        if __package__:
            from .review_readiness import review_trigger
        else:
            from review_readiness import review_trigger
        return review_trigger(data["capability_trigger"])
    if "capability_review" in data:
        if set(data) != {"capability_review"}:
            raise ValueError("Review capability separately from local results and summaries")
        return capability(data["capability_review"],[],root)
    if "summaries" in data:
        if set(data) - {"summaries", "previous"}:
            raise ValueError("Review local results separately from summaries")
        result = weekly(data["summaries"], data.get("previous", {}))
    else:
        result = daily(data, root)
        if "after" in data and result["action"] not in {"hold", "recheck_version", "refer_owner"}:
            rows = data["after"] if isinstance(data["after"], list) else [data["after"]]
            reuse = development_review(data["task"], rows, result["action"] in
                                       {"review_result", "resume_original", "test_locally", "retain"})
            if reuse:
                result["development_review"] = reuse
        if result["action"] not in {"hold","recheck_version"} and "capability_review" in data["task"]:
            rows=data.get("after",[])
            outcome=capability(data["task"]["capability_review"],rows if isinstance(rows,list) else [rows],root)
            result["capability"]=outcome
            if not outcome.get("ready_for_original_review"):
                for field in ("comparison","trial","summary","development_review"):
                    result.pop(field,None)
                if result["action"] not in {"repair","repair_check","refer_owner","check_entry","verify_result"}:
                    result["action"]=outcome["action"]
        task=data.get("task") or {}
        changed=task.get("change") in ("development","refactor","architecture","repeated_cost")
        if (changed or isinstance(task.get("reuse"),dict)) and result["action"] in {
                "prepare","review_result","repair","verify_result","retain","test_locally","resume_original"}:
            before,after=data.get("before"),data.get("after")
            comparable=(isinstance(before,dict) and isinstance(after,dict) and before.get("used") is True
                        and named(after.get("simplified")) and after.get("used") is True
                        and all(implementation_matches(task,x) for x in (before,after))
                        and not receipt_gap(task,before,data.get("artifact")) and not result.get("capability",{}).get("gaps"))
            if comparable or result["action"]!="repair":
                hint=structure_review(task,result,finish="after" in data,compared=comparable)
                if hint:result["structure_review"]=hint
    return dict(result, auto_promote=False, business_accepted=False, authority_granted=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, help="Trusted base for optional output and entry checks")
    cli.add_argument("--input", type=Path, help="Read an existing UTF-8 JSON receipt instead of stdin")
    args = cli.parse_args()
    try:
        raw = args.input.read_bytes() if args.input else sys.stdin.buffer.read()
        payload = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
        report = review(payload, args.root)
        if "capability_review" in payload or "capability_trigger" in payload:
            sys.stdout.buffer.write(json.dumps(report, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n")
        else:
            print(json.dumps(report, ensure_ascii=True))
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError) as exc:
        print(json.dumps({"action": "unverified", "error": type(exc).__name__,
                          "auto_promote": False, "business_accepted": False, "authority_granted": False}))
        sys.exit(2)
