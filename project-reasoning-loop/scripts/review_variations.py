"""Evaluate approved variations in memory. Only the Python caller can supply an observer."""
from __future__ import annotations

from collections import Counter
from copy import deepcopy
import json
import sys


def canonical(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def validate(cases):
    if not isinstance(cases, dict) or not cases:
        raise ValueError("Supply at least one named variation")
    for name, case in cases.items():
        if (not isinstance(name, str) or not name.strip() or not isinstance(case, dict)
                or case.get("expected") is None or type(case.get("explore", False)) is not bool):
            raise ValueError("A case needs a name and a non-null expected observation")
        if set(case) - {"input", "expected", "explore"}:
            raise ValueError("Unknown case option")
        canonical(case)


def review(cases, rows, previous=()):
    """Compare observations to a fixed contract, keeping conflicting fragments visible."""
    validate(cases)

    def classify(group):
        observed = {name: set() for name in cases}
        for row in group:
            values = row.get("variations", {})
            if not isinstance(values, dict) or set(values) - set(cases):
                raise ValueError("Observation names must belong to the declared variations")
            for name, value in values.items():
                if value is not None:
                    observed[name].add(canonical(value))
        result = {}
        for name, case in cases.items():
            seen = observed[name]
            if not seen:
                state = "unverified"
            elif canonical(case["expected"]) in seen:
                state = "pass" if len(seen) == 1 else "conflict"
            else:
                state = "review" if case.get("explore") else "failed"
            result[name] = state
        return result

    before, after = classify(previous), classify(rows)
    counts = dict(Counter(after.values()))
    status = next(k for k in ("failed", "conflict", "unverified", "review", "pass") if k in counts)
    return {
        "status": status, "counts": counts, "cases": after,
        "before": before,
        "recovered": [k for k in cases if before[k] == "failed" and after[k] == "pass"],
        "regressed": [k for k in cases if before[k] == "pass" and after[k] == "failed"],
        "attention": [k for k in cases if after[k] != "pass"],
        "business_accepted": False, "authority_granted": False,
    }


def run_cases(cases, observe):
    """Call a local, side-effect-free adapter for each sample. Never load a command from data."""
    validate(cases)
    if any("input" not in case for case in cases.values()):
        raise ValueError("Missing sample input")
    outputs, errors = {}, {}
    for name, case in cases.items():
        try:
            value = deepcopy(observe(deepcopy(case["input"])))
            canonical(value)
            outputs[name] = value
        except Exception as exc:
            # Keep successful independent cases. No exception text or private inputs in reports.
            errors[name] = type(exc).__name__
    result = review(cases, [{"variations": outputs}])
    result["errors"] = errors
    return result


def demo():
    """One synthetic batch keeps verified rows separate from unresolved rows."""
    def summarize(batch):
        ready, pending = [], []
        for row in batch:
            target = ready if row.get("kind") == "standard" and row.get("current") is True else pending
            target.append(row["id"])
        return {"ready": sorted(ready), "pending": sorted(pending)}

    a = {"id": "A", "kind": "standard", "current": True}
    b = dict(a, id="B")
    both = {"ready": ["A", "B"], "pending": []}
    partial = {"ready": ["A"], "pending": ["B"]}
    return run_cases({
        "original": {"input": [a, b], "expected": both},
        "reordered": {"input": [b, a], "expected": both},
        "extra_field": {"input": [a, dict(b, note="extra")], "expected": both},
        "stale": {"input": [a, dict(b, current=False)], "expected": partial},
        "unknown_kind": {"input": [a, dict(b, kind="new")], "expected": partial},
        "restored": {"input": [a, dict(b, current=True)], "expected": both},
    }, summarize)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True, help="Run synthetic cases")
    parser.parse_args()
    result = demo()
    print(json.dumps(result, ensure_ascii=True))
    sys.exit(0 if result["status"] == "pass" else 1)
