"""Read one existing Loop simplification pair. No project code, writes or promotion."""
import argparse
import json
import os
from pathlib import Path
import sys


def decide(data, root, loop):
    if not isinstance(data, dict) or set(data) != {"task", "before", "after"}:
        return "use_project_review", "single_pair_required"
    task, old, new = (data[k] for k in ("task", "before", "after"))
    if not all(isinstance(x, dict) for x in (task, old, new)):
        return "use_project_review", "separate_alternatives"
    if not loop.named(new.get("simplified")) or not any(
            not case.get("explore") for case in task.get("variations", {}).values()):
        return "verify_result", "missing_change_or_counterexample"
    report=loop.compare(data)
    action,reason=loop.pair_protection(task,old,new,root,variation=report.get("variations"))
    if action!="pass":
        return action,reason
    if any(v in {"regressed","still_failing"} for v in report["changes"].values()):
        return "repair", "lost_protection"
    if set(report["changes"].values())!={"retained"}:
        return "keep", "separate_repair_from_savings"
    costs = report["comparison"]
    if costs["verdict"] != "prefer_candidate":
        return "keep", costs["verdict"]
    return "candidate_only", costs["improved"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Original UTF-8 pair, otherwise stdin")
    parser.add_argument("--root", type=Path, help="Trusted base of declared files")
    args = parser.parse_args()
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    folder = home / "skills" / "project-reasoning-loop" / "scripts"
    try:
        if not folder.is_absolute() or not (folder / "review_cycle.py").is_file():
            raise ImportError("project-reasoning-loop")
        sys.path.insert(0, str(folder))
        import review_cycle as loop
        raw = args.input.read_bytes() if args.input else sys.stdin.buffer.read()
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=loop.unique)
        action, reason = decide(data, args.root, loop)
    except (ImportError, SyntaxError, AttributeError, KeyError, IndexError, TypeError,
            ValueError, OSError, OverflowError, RecursionError) as exc:
        action, reason = "use_project_review", type(exc).__name__
    print(json.dumps(dict(action=action, reason=reason, business_accepted=False,
                          authority_granted=False, auto_promote=False)))
    return 0 if action == "candidate_only" else 2 if action == "use_project_review" else 1


if __name__ == "__main__":
    sys.exit(main())
