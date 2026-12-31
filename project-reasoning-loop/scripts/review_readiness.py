"""Advisory, evidence-driven capability readiness. No probes, mutation, dispatch or network."""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from collections import Counter, defaultdict

STAGES = ("installed", "identified", "adapted", "invoked", "achieved", "stable")
SOURCES = {
    "installed": {"file_manifest"},
    "identified": {"native_discovery"},
    "adapted": {"local_probe"},
    "invoked": {"native_invocation"},
    "achieved": {"effect_observation", "business_result"},
    "stable": {"lifecycle_observation"},
}
BASE = ("host", "capability", "version", "entry_sha256")
DISCOVERY = BASE + ("project", "discovery_revision")
ENV = DISCOVERY + ("environment_revision",)
RUN = ENV + ("run",)
SCOPE_KEYS = {
    "installed": BASE, "identified": DISCOVERY, "adapted": ENV,
    "invoked": RUN, "achieved": RUN, "stable": ENV,
}
HOLD = {"paused", "cancelled", "pending", "in_flight"}
HASH = re.compile(r"^[0-9a-f]{64}$")
MAX_RECORDS = 1000


def present(s):
    return isinstance(s, str) and s.strip() == s and bool(s) and s.lower() not in {"unknown", "unset", "none"}


def finite(n):
    return type(n) is int or (type(n) is float and math.isfinite(n))


def require_dict(v):
    if not isinstance(v, dict):
        raise ValueError("expected object")
    return v


def bounded_list(v):
    if not isinstance(v, list) or len(v) > MAX_RECORDS:
        raise ValueError("invalid list or batch too large")
    return v


def strings(v):
    v = bounded_list(v)
    if not all(present(x) for x in v) or len(set(v)) != len(v):
        raise ValueError("expected unique nonempty identifiers")
    return v


def scope_valid(scope, keys):
    return isinstance(scope, dict) and all(present(scope.get(k)) for k in keys) and (
        "entry_sha256" not in keys or bool(HASH.fullmatch(scope["entry_sha256"])))


def same_scope(target, scope, keys):
    return scope_valid(scope, keys) and all(scope[k] == target.get(k) for k in keys)


def status(values):
    if not values:
        return "unknown"
    if values == {True, False}:
        return "conflict"
    return "passed" if True in values else "failed"


def nonlive(sample):
    return isinstance(sample,str) and sample.strip().casefold().replace("-","_") in {
        "fixture","synthetic","historical","replay","test","simulation","simulated","mock","dry_run"}


def reference(r, mode, root, pins=None):
    if not present(r.get("id")) or not present(r.get("ref")):
        return "missing_reference"
    if mode == "observed" and (r["ref"].casefold().startswith(("fixture:", "synthetic:", "replay:", "historical:"))
            or nonlive(r.get("sample_type")) or nonlive(r["scope"].get("sample_type"))):
        return "not_live"
    if "pin" in r:
        if __package__:
            from .review_cycle import matches
        else:
            from review_cycle import matches
        pin=r["pin"]
        # A receipt validates one pinned snapshot, even if several roles cite it.
        key=(pin.get("path"),pin.get("sha256")) if isinstance(pin,dict) else None
        if pins is not None and key is not None and all(isinstance(v,str) for v in key):
            if key not in pins:
                pins[key]=matches(root,pin)
            verified=pins[key]
        else:
            verified=matches(root,pin)
        if not verified:
            return "pin_not_verified"


def evidence(rows, target, stage, mode, root, case=None, pins=None):
    """A receipt is caller's evidence, not authentication. Synthetic cannot prove observed effect."""
    accepted, rejected, values = [], Counter(), set()
    keys = SCOPE_KEYS.get(stage, RUN)
    for r in rows:
        require_dict(r)
        if r.get("stage") != stage or (case is not None and r.get("case") != case):
            continue
        if r.get("mode") != mode:
            rejected["different_evidence_mode"] += 1
        elif r.get("source") not in SOURCES.get(stage, {"runtime_measurement"}):
            rejected["wrong_source"] += 1
        elif not same_scope(target, r.get("scope"), keys):
            rejected["stale_or_other_scope"] += 1
        elif reason := reference(r, mode, root, pins):
            rejected[reason] += 1
        elif stage == "identified" and r.get("passed") is True and (
                r.get("selected", True) is not True or
                r.get("selected_entry_sha256", target["entry_sha256"]) != target["entry_sha256"] or
                (mode=="observed" and r.get("selected_entry_sha256") is None)):
            rejected["selection_unverified"] += 1
        elif type(r.get("passed")) is not bool:
            rejected["missing_outcome"] += 1
        elif stage == "stable" and (not present(r["scope"].get("run")) or r["scope"]["run"] == target["run"]):
            rejected["not_independent_run"] += 1
        else:
            accepted.append(r)
            values.add(r["passed"])
    return accepted, values, dict(rejected)


def outcome(rows, target, stage, mode, root, case=None, pins=None):
    accepted, values, rejected = evidence(rows, target, stage, mode, root, case, pins)
    return {"status": status(values), "evidence": sorted({r["id"] for r in accepted}),
            "ignored": rejected}


def validate_observations(rows):
    """Reject an ID reused with different source, scope, or result within a receipt."""
    seen, unique = {}, []
    for r in bounded_list(rows):
        require_dict(r)
        key = r.get("id")
        if present(key):
            if key in seen:
                if json.dumps(seen[key],sort_keys=True,allow_nan=False) != json.dumps(r,sort_keys=True,allow_nan=False):
                    raise ValueError("conflicting receipt identity")
                continue
            seen[key] = r
        unique.append(r)
    return unique


def quality(rows, target, policy, mode, root, pins=None):
    policy = require_dict(policy)
    out, buckets = {}, defaultdict(list)
    for row in rows:
        if isinstance(row.get("metric"), str):
            buckets[row["metric"]].append(row)
    for metric, spec in sorted(policy.items()):
        require_dict(spec)
        if not present(metric) or not finite(spec.get("max")) or spec["max"] < 0 or not finite(spec.get("min_seconds")) or spec["min_seconds"] < 0:
            raise ValueError("quality policy must name max and min_seconds")
        vals, ids, ignored = set(), set(), Counter()
        for r in buckets[metric]:
            if r.get("stage") != "quality" or r.get("metric") != metric:
                continue
            valid = (r.get("source") == "runtime_measurement" and r.get("mode") == mode
                     and same_scope(target, r.get("scope"), RUN)
                     and finite(r.get("value")) and r["value"] >= 0
                     and finite(r.get("duration_seconds")) and r["duration_seconds"] >= 0
                     and (r["duration_seconds"] >= spec["min_seconds"] or
                          (spec["max"] == 0 and r["value"] > 0)) and not reference(r, mode, root, pins))
            if not valid:
                ignored["missing_stale_or_short_sample"] += 1
                continue
            vals.add(r["value"] <= spec["max"])
            ids.add(r["id"])
        out[metric] = {"status": "failed" if False in vals else status(vals), "evidence": sorted(ids), "ignored": dict(ignored)}
    return out


def assess(spec, mode, root):
    spec = require_dict(spec)
    target = require_dict(spec["target"])
    if not scope_valid(target, RUN):
        raise ValueError("target must bind actual host/project/entry/version/discovery/environment/run")
    required = strings(spec["required"])
    if not required or not set(required) <= set(STAGES):
        raise ValueError("unknown or empty required stage")
    # Actual levels are independent. A requested higher level cannot silently omit a prerequisite.
    highest = max(STAGES.index(s) for s in required)
    required = list(STAGES[:highest + 1])
    cases = strings(spec.get("stability_cases", []))
    if "stable" in required and not cases:
        raise ValueError("stable requires a project-defined independent lifecycle case")
    if cases and "stable" not in required:
        raise ValueError("stability_cases without required stable")
    rows = validate_observations(spec.get("observations", []))
    buckets, stable_rows, quality_rows, pins = defaultdict(list), defaultdict(list), [], {}
    for row in rows:
        stage = row.get("stage")
        if stage == "stable" and isinstance(row.get("case"), str):
            stable_rows[row["case"]].append(row)
        elif stage == "quality":
            quality_rows.append(row)
        elif isinstance(stage,str):
            buckets[stage].append(row)
    levels = {stage: outcome(buckets[stage], target, stage, mode, root, pins=pins) for stage in STAGES[:-1]}
    case_rows = {case: outcome(stable_rows[case], target, "stable", mode, root, case, pins) for case in cases}
    # Each case must have independent supporting evidence; an ID cannot satisfy distinct cases.
    cs = {r["status"] for r in case_rows.values()}
    stable = "not_required" if not cases else ("failed" if "failed" in cs else
              "conflict" if "conflict" in cs else "unknown" if "unknown" in cs else "passed")
    levels["stable"] = {"status": stable, "cases": case_rows}
    # Required stage failure/conflict/unknown is never overridden by later green evidence.
    gaps = [{"stage": s, "status": levels[s]["status"]} for s in required if levels[s]["status"] != "passed"]
    q = quality(quality_rows, target, spec.get("quality", {}), mode, root, pins)
    qgaps = [{"metric": m, "status": v["status"]} for m, v in q.items() if v["status"] != "passed"]
    return {"required": required, "levels": levels, "gaps": gaps,
            "quality": q, "quality_gaps": qgaps, "checks_passed": not gaps and not qgaps}


def alternatives(routes, attempts):
    # Only candidate metadata; never execute, grant authority, or suggest defeating an access check.
    ids, tried, unknown, completed, settled = set(), set(), set(), set(), {}
    for a in bounded_list(attempts):
        require_dict(a)
        result = a.get("result")
        if (not present(a.get("route")) or not present(a.get("condition")) or not present(a.get("ref"))
                or result not in {"failed", "blocked", "unknown", "succeeded", "resolved_written", "resolved_not_written"}):
            raise ValueError("invalid attempt")
        pair = (a["route"], a["condition"])
        event = a.get("event_id")
        identity = (pair,event if present(event) else None)
        if result.startswith("resolved_"):
            if a.get("source") != "native_readback":
                raise ValueError("native readback required")
            if not present(event):
                if identity in unknown:
                    continue  # Legacy unbound ACKs cannot establish whether a write occurred.
                raise ValueError("readback lacks original event")
            if identity in settled:
                if settled[identity] != result:
                    raise ValueError("conflicting native reconciliation")
                continue
            if identity not in unknown:
                raise ValueError("unknown outcome requires matching event")
            if result == "resolved_not_written" and identity in completed:
                raise ValueError("success conflicts with negative readback")
            unknown.remove(identity)
            settled[identity]=result
            if result == "resolved_written":
                completed.add(identity)
        elif result == "unknown":
            if identity not in settled:
                unknown.add(identity)
        elif result == "succeeded":
            if settled.get(identity) == "resolved_not_written":
                raise ValueError("success conflicts with negative readback")
            completed.add(identity)  # Do not drop an older success while another write is uncertain.
        elif identity not in unknown and (present(event) or not any(p==pair for p,_ in unknown)):
            tried.add(pair)
    eligible, excluded = [], {}
    for r in bounded_list(routes):
        require_dict(r)
        rid, cond = r.get("id"), r.get("condition")
        if not present(rid) or not present(cond) or rid in ids or not present(r.get("owner")):
            raise ValueError("invalid or duplicate route")
        ids.add(rid)
        pair = (rid, cond)
        if unknown:
            excluded[rid] = "reconcile_unknown_before_retry"
        elif r.get("authorization") != "confirmed" or not present(r.get("authorization_ref")):
            excluded[rid] = "authorization_not_confirmed"
        elif any(r.get(k) is not True for k in ("supported", "target_matches", "within_scope", "preserves_owner")):
            excluded[rid] = "route_not_proven_safe_supported"
        elif completed:
            excluded[rid] = "already_completed"
        elif pair in tried:
            excluded[rid] = "same_failed_condition"
        else:
            eligible.append({"id": rid, "owner": r["owner"], "condition": cond})
    return {"eligible": eligible, "excluded": excluded, "unknown_attempt": bool(unknown),
            "completed_attempt": bool(completed)}


def review_trigger(data):
    """Select only affected evidence groups; never run probes or change task state."""
    data = require_dict(data)
    state = data.get("state", "active")
    base = {"authority_granted": False, "auto_promote": False, "business_accepted": False}
    if state in HOLD:
        return dict(base, action="hold", invalidated=[])
    if state != "active":
        raise ValueError("invalid state")
    events = set(strings(data.get("events", [])))
    known = {"new_host", "new_project", "entry_changed", "permission_changed",
             "dependency_changed", "repeated_failure", "quality_anomaly", "receipt_conflict",
             "lifecycle_changed", "normal_result"}
    if not events <= known:
        raise ValueError("unknown trigger event")
    current = data.get("current")
    if not scope_valid(current, RUN):
        return dict(base, action="discover_identity", invalidated=[])
    previous = data.get("previous")
    if previous is not None and not scope_valid(previous, RUN):
        raise ValueError("previous target is not a verified identity")
    if previous is None:
        changed = set(RUN)
    else:
        changed = {k for k in RUN if current[k] != previous[k]}
    invalidated = set()
    for stage, keys in SCOPE_KEYS.items():
        if changed.intersection(keys):
            invalidated.add(stage)
    if events & {"new_host","entry_changed"}:
        invalidated.update(STAGES)
    if "new_project" in events:
        invalidated.update(STAGES[1:])
    if events & {"permission_changed","dependency_changed"}:
        invalidated.update(STAGES[2:])
    if "lifecycle_changed" in events:
        invalidated.add("stable")
    flags = []
    if previous is not None and "run" in changed and "stable" not in invalidated:
        # The old independent sample may have become the current run.
        if current["run"] in strings(data.get("stability_runs", [])):
            invalidated.add("stable")
        elif "stability_runs" not in data:
            flags.append("recheck_independence")
    if "quality_anomaly" in events:
        flags.append("quality")
    if "receipt_conflict" in events:
        flags.append("reconcile_evidence")
    if "repeated_failure" in events:
        flags.append("first_failure_and_alternative")
    if "dependency_changed" in events:
        flags.append("review_existing_impact")
    if invalidated or flags:
        action = "review_affected_only"
    else:
        action = "use_existing_review"
    return dict(base, action=action, invalidated=[x for x in STAGES if x in invalidated],
                changed=sorted(changed), checks=flags)


def concise(report):
    """Reduce repeated context. Full evidence remains available with detail=true."""
    compact = {k: report[k] for k in (
        "mode", "owner", "action", "all_requested_checks_passed",
        "observed_checks_passed", "ready_for_original_review",
        "auto_promote", "business_accepted", "authority_granted",
        "continue_independent_authorized_work", "gaps", "quality_gaps")}
    compact["levels"] = {k: report["levels"][k]["status"] for k in report["required"]}
    if report["quality"]:
        compact["quality"] = {k:v["status"] for k,v in report["quality"].items()}
    if report["dependency_gaps"]:
        compact["dependency_gaps"] = {
            k: {"owner":report["dependencies"][k]["owner"],
                "gaps":report["dependencies"][k]["gaps"],
                "quality_gaps":report["dependencies"][k]["quality_gaps"]}
            for k in report["dependency_gaps"]}
    if report["action"] in ("consider_alternative", "diagnose_or_discover_supported_route", "reconcile_unknown", "report_actual_boundary", "verify_existing_effect"):
        if report["routes"]["eligible"] or report["routes"]["excluded"]:
            compact["routes"] = report["routes"]
    if report["boundary"]:
        compact["boundary"] = {k:report["boundary"][k] for k in ("kind","owner","ref")}
    if "trigger" in report:
        compact["trigger"] = report["trigger"]
    return compact


def review_capability(data, root: Path | None = None):
    data = require_dict(data)
    state = data.get("state", "active")
    if state in HOLD:
        return {"action": "hold", "state": state, "auto_promote": False,
                "business_accepted": False, "authority_granted": False}
    if state != "active" or data.get("mode") not in {"observed", "historical", "synthetic"}:
        raise ValueError("declare evidence mode")
    mode = data["mode"]
    if mode=="observed" and nonlive(require_dict(data["target"]).get("sample_type")):
        raise ValueError("non-live target")
    detail = data.get("detail", False)
    if type(detail) is not bool:
        raise ValueError("detail must be boolean")
    if not present(data.get("owner")):
        raise ValueError("owner required")
    main = assess(data, mode, root)
    trigger = None
    if "trigger" in data:
        req = require_dict(data["trigger"])
        if req.get("state","active") in HOLD:
            return review_capability({"state": req["state"]})
        trigger = review_trigger(dict(req,current=data["target"]))
        # A changed permission with an unchanged revision must not recycle
        # the previous successful proof. Rebind only the affected levels.
        events=set(req.get("events",[]))
        previous=req.get("previous")
        guards=[("new_host",("host",)),("new_project",("project","discovery_revision")),
                ("entry_changed",("entry_sha256","version")),("permission_changed",("environment_revision",)),
                ("dependency_changed",("environment_revision",)),("lifecycle_changed",("environment_revision","run"))]
        if any(e in events and same_scope(data["target"], previous, fields) for e,fields in guards):
            for level in trigger["invalidated"]:
                if level in main["required"] and main["levels"][level]["status"]=="passed":
                    main["levels"][level]["status"]="unknown"
                    main["gaps"].append(dict(stage=level,status="unknown",reason="refresh_scope"))
        if "quality_anomaly" in events and not main["quality_gaps"] and (
                not main["quality"] or previous is None or same_scope(data["target"],previous,RUN)):
            main["quality_gaps"].append(dict(metric="runtime_measurement",status="unknown"))
        if ("repeated_failure" in events and not main["gaps"] and
                (previous is None or same_scope(data["target"],previous,RUN))):
            main["gaps"].append(dict(stage="repeated_failure",status="failed"))
        if "receipt_conflict" in events:
            main["gaps"].append(dict(stage="receipt",status="conflict"))
        main["checks_passed"]=not (main["gaps"] or main["quality_gaps"])
    dependencies = {}
    for dep in bounded_list(data.get("dependencies", [])):
        require_dict(dep)
        key = dep.get("id")
        if not present(key) or key in dependencies or not present(dep.get("owner")) or dep.get("dependencies"):
            raise ValueError("unique immediate dependency and owner required; use registry for graph")
        if dep.get("mode",mode)!=mode or dep.get("state","active")!="active":
            dependencies[key] = {"owner":dep["owner"],"checks_passed":False,
                                 "gaps":[dict(stage="dependency",status="unknown")],"quality_gaps":[]}
        else:
            sub = review_capability(dict(dep,mode=mode,detail=True),root)
            dependencies[key] = {"owner": dep["owner"],"checks_passed":sub.get("all_requested_checks_passed",False),
                "gaps":sub.get("gaps",[]),"quality_gaps":sub.get("quality_gaps",[]),"action":sub["action"]}
            if detail:
                dependencies[key].update({k:sub[k] for k in ("levels","quality","required") if k in sub})
            if not sub.get("all_requested_checks_passed") and not sub.get("gaps") and not sub.get("quality_gaps"):
                dependencies[key]["gaps"]=[dict(stage="dependency",status=sub["action"])]
    bad = [k for k, v in dependencies.items() if not v["checks_passed"]]
    route = alternatives(data.get("routes", []), data.get("attempts", []))
    ready = main["checks_passed"] and not bad and not route["unknown_attempt"]
    gaps = main["gaps"] + main["quality_gaps"]
    boundary = data.get("boundary")
    if boundary is not None:
        boundary = require_dict(boundary)
        if (boundary.get("kind") not in {"authorization", "external_dependency", "unsupported", "unsafe"}
                or not present(boundary.get("ref")) or not present(boundary.get("owner"))
                or boundary.get("verified") is not True
                or not same_scope(data["target"], boundary.get("scope"), RUN)):
            raise ValueError("boundary requires current owner-confirmed evidence")
        # A current blocking boundary conflicts with a claim all requested checks passed.
        if ready:
            ready = False
            main["gaps"].append({"stage": "boundary", "status": "conflict"})
            gaps = main["gaps"] + main["quality_gaps"]
    if route["unknown_attempt"]:
        action = "reconcile_unknown"
    elif any(g["status"] == "conflict" for g in gaps):
        action = "reconcile_evidence"
    elif bad:
        action = "refer_dependency_owner"
    elif ready:
        action = ("return_to_original_review" if mode == "observed" else
                  "review_historical" if mode == "historical" else "verify_real_entry")
    elif route["completed_attempt"]:
        action = "verify_existing_effect"
    elif boundary is not None and not route["eligible"]:
        action = "report_actual_boundary"
    elif any(g["status"] == "failed" for g in gaps):
        action = "consider_alternative" if route["eligible"] else "diagnose_or_discover_supported_route"
    else:
        action = "collect_minimum_missing_evidence"
    report = {"mode": mode, "owner": data["owner"], "action": action,
            "target": data["target"], **main, "dependencies": dependencies,
            "dependency_gaps": bad, "routes": route, "boundary": boundary,
            "continue_independent_authorized_work": not ready,
            "checks_passed": ready, "all_requested_checks_passed": ready,
            "observed_checks_passed": ready if mode == "observed" else None,
            "ready_for_original_review": mode == "observed" and ready,
            "auto_promote": False, "business_accepted": False, "authority_granted": False,
            "note": "Independent review dimensions; source claims are not authenticated by this script."}
    if trigger:
        report["trigger"]={k:trigger[k] for k in ("action","invalidated","checks") if trigger.get(k)}
    return report if detail else concise(report)

