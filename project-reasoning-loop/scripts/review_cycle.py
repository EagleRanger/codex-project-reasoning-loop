"""Review a local task or compare minimal project summaries. No execution, writes or network."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

if __package__:
    from .review_change import compare, unique, contradicted
else:
    from review_change import compare, unique, contradicted


SIGNALS = {"acceptance_gap", "repair_entry", "reopen_method", "lost_protection"}
HOLD = {"paused", "cancelled", "in_flight", "pending"}
HASH = re.compile("[0-9a-f]{64}")


def named(value):
    return isinstance(value, str) and bool(value.strip())


def implementation_matches(task, row):
    if "entries" in task and row.get("entries") != task["entries"]:
        return False
    choice = task.get("reuse")
    return (not isinstance(choice, dict) or not named(choice.get("id"))
            or row.get("reuse_id") == choice["id"])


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
        if not file.is_relative_to(base) or file.resolve(strict=True) != file or not file.is_file():
            return False
        start = file.stat()
        if start.st_size == 0:
            return False
        h = hashlib.sha256()
        with file.open("rb") as stream:
            for block in iter(lambda: stream.read(65536), b""):
                h.update(block)
        end = file.stat()
        return ((start.st_ino, start.st_size, start.st_mtime_ns)
                == (end.st_ino, end.st_size, end.st_mtime_ns) and h.hexdigest() == digest)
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
    for group in ("artifacts", "entries"):
        if group not in task:
            continue
        pins = task[group]
        if not isinstance(pins, dict) or not pins:
            return False
        seen = set()
        for path, digest in pins.items():
            if not matches(root, {"path": path, "sha256": digest}) or Path(path) in seen:
                return False
            seen.add(Path(path))
    return True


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
    gaps = {receipt_gap(task, row, artifact) for row in rows}
    wrong_method = "check_entry" in gaps or any(not implementation_matches(task, row) for row in rows)
    if wrong_method:
        out["method"] = "unknown"
    for action in ("recheck_version", "verify_result"):
        if action in gaps:
            return dict(out, action=action)
    if green and any(contradicted(row) for row in rows):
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
        comparison = trial(task, data["before"], {"after": data["after"], **options},
                           data.get("without_rule"), artifact)
        return dict(out, action=comparison["state"], trial=comparison)
    return dict(out, action="review_result", comparison=result["comparison"])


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


def development_review(task, rows, passed):
    """Report evidence for one chosen implementation without running or installing it."""
    reuse = task.get("reuse")
    if not isinstance(reuse, dict):
        return None
    def present(field):
        return isinstance(reuse.get(field), str) and bool(reuse[field].strip())
    if not present("source"):
        stage, advice = "compare_sources", "先查本地、官方和成熟项目，简报可用部分、差距和选择。"
    elif not present("design"):
        stage, advice = "consulted", "说明沿用哪部分、哪里不适用，再选最小真实路径对照。"
    else:
        stage, advice = "design", "用原入口跑最小真实路径，核对选定实现和实际结果。"
        if (present("id") and rows and isinstance(task.get("basis"), dict) and task["basis"]
                and all(isinstance(r, dict) and implementation_matches(task, r)
                        and r.get("used") is True and r.get("basis") == task["basis"] for r in rows)):
            if passed:
                stage, advice = "checks_passed", "原要求已核，沿原任务复用，下一独立样本再看收益。"
            else:
                stage, advice = "invoked", "已调用，按原要求补验实际效果或修复失败项。"
    return {"stage": stage, "next": advice, "authority_granted": False}


def review(data, root=None):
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
    return dict(result, auto_promote=False, business_accepted=False, authority_granted=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, help="Trusted base for optional output and entry checks")
    cli.add_argument("--input", type=Path, help="Read an existing UTF-8 JSON receipt instead of stdin")
    args = cli.parse_args()
    try:
        raw = args.input.read_bytes() if args.input else sys.stdin.buffer.read()
        payload = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
        print(json.dumps(review(payload, args.root), ensure_ascii=True))
    except (OSError, KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError) as exc:
        print(json.dumps({"action": "unverified", "error": type(exc).__name__,
                          "auto_promote": False, "business_accepted": False, "authority_granted": False}))
        sys.exit(2)
