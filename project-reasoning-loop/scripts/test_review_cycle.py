"""Offline cases for the daily and periodic public entry points."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from review_cycle import review


def result(steps=5, resources=8, **kw):
    return dict(basis={"revision": 2}, correct=True, existing=True, used=True,
                metrics=dict(interventions=0, recurrences=0, steps=steps, resources=resources)) | kw


def sample(**kw):
    return dict(task=dict(basis={"revision": 2}, requirements=["/correct", "/existing"]),
                before=result(), after=result(3)) | kw


class ReviewCycle(unittest.TestCase):
    def test_start_without_making_up_a_previous_run(self):
        reuse = {}
        data = {"task": {"reuse": reuse}}
        for field, value, expected in (("id", "reader", "compare_sources"),
                                       ("source", "manual", "consulted"),
                                       ("design", "stream", "design")):
            reuse[field] = value
            out = review(data)
            self.assertEqual(out["action"], "prepare")
            self.assertEqual(out["development_review"]["stage"], expected)
            self.assertNotIn("summary", out)
        self.assertEqual(review(data | {"needs_owner": True})["action"], "refer_owner")
        self.assertEqual(review(data | {"issue": True})["action"], "verify_result")

    def test_hold_needs_no_task_or_result(self):
        for state in ("paused", "cancelled", "in_flight", "pending"):
            out = review({"state": state})
            self.assertEqual(out["action"], "hold")
            self.assertNotIn("development_review", out)

    def test_first_result_never_claims_a_delta(self):
        data = sample()
        del data["before"]
        data["task"]["reuse"] = dict(source="manual", design="parser", id="reader")
        data["after"]["reuse_id"] = "reader"
        out = review(data)
        self.assertEqual(out["development_review"]["stage"], "checks_passed")
        self.assertEqual(out["baseline"], "absent")
        self.assertEqual(set(out["changes"].values()), {"unknown"})
        self.assertNotIn("comparison", out)
        self.assertFalse(out["business_accepted"])
        for request in (dict(repair={}), dict(candidates={"x": result()}), dict(without_rule="line")):
            out = review(data | request)
            self.assertEqual(out["action"], "verify_result")
            self.assertNotIn("summary", out)
            self.assertNotIn("trial", out)
        self.assertEqual(review(data | {"issue": True})["action"], "repair_check")
        data["after"]["correct"] = False
        self.assertEqual(review(data)["action"], "repair")
        data["after"]["basis"] = {"revision": 3}
        with self.assertRaises(ValueError):
            review(data)

    def test_first_variation_cannot_count_as_recovered(self):
        data = sample()
        del data["before"]
        data["task"]["variations"] = {"new": {"expected": "ok"}}
        self.assertEqual(review(data)["action"], "verify_result")
        data["after"]["variations"] = {"new": "ok"}
        self.assertEqual(review(data)["variations"]["recovered"], [])
        data["before"] = None
        with self.assertRaises(ValueError):
            review(data)

    def test_wrong_method_cannot_claim_a_win(self):
        data = sample(candidates={})
        data["task"]["reuse"] = dict(source="manual", design="parser", id="reader")
        data["after"]["reuse_id"] = "other"
        out = review(data)
        self.assertEqual(out["action"], "check_entry")
        self.assertEqual(out["method"], "unknown")
        self.assertNotIn("trial", out)
        self.assertEqual(out["development_review"]["stage"], "design")

    def test_alternatives_must_use_the_selected_implementation(self):
        data = sample(candidates={"other": result(1, reuse_id="another"), "no_id": result(2)})
        data["task"]["reuse"] = dict(id="reader", source="manual", design="parser")
        data["after"]["reuse_id"] = "reader"
        outcome = review(data)["trial"]
        self.assertEqual(outcome["selected"], "after")
        for candidate in ("other", "no_id"):
            self.assertEqual(outcome["attempts"][candidate]["state"], "unverified")
        data["after"].pop("reuse_id")
        data["after"].pop("used")
        self.assertEqual(review(data)["action"], "check_entry")

    def test_input_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "existing receipt.json"
            file.write_text(json.dumps({"task": {"reuse": {}}}), encoding="utf-8-sig")
            raw = file.read_bytes()
            command = [sys.executable, "-B", str(Path(__file__).with_name("review_cycle.py")),
                       "--input", str(file)]
            output = subprocess.run(command, capture_output=True, check=True)
            self.assertEqual(json.loads(output.stdout)["action"], "prepare")
            self.assertEqual(file.read_bytes(), raw)
            file.write_text('{"state":"paused","state":"pending"}', encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)

    def test_cli(self):
        def call(data):
            p = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("review_cycle.py"))],
                               input=data.encode(), capture_output=True, check=False)
            return p.returncode, json.loads(p.stdout)
        code, report = call(json.dumps(sample(issue=True)))
        self.assertEqual((code, report["action"]), (0, "repair_check"))
        self.assertFalse(report["business_accepted"])
        self.assertEqual(call('{"task":0,"task":1}')[0], 2)

    def test_open_defect_overrules_green_checks(self):
        out = review(sample(issue=True))
        self.assertEqual(out["signal"], "acceptance_gap")
        self.assertNotIn("comparison", out)
        self.assertEqual(review(sample(issue=True, needs_owner=True))["action"], "refer_owner")

    def test_design_and_execution_are_distinct(self):
        data = sample()
        data["task"]["reuse"] = dict(source="manual", design="parser", id="reader")
        for change, expected in [({}, "design"), (dict(reuse_id="reader"), "checks_passed"),
                                 (dict(reuse_id="reader", existing=False), "invoked")]:
            data["after"] = result(**change)
            self.assertEqual(review(data)["development_review"]["stage"], expected)

    def test_local_vs_method_and_entry_failures(self):
        for used, signal in [(True, "lost_protection"), (False, "repair_entry")]:
            out = review(sample(after=result(existing=False, used=used)))
            self.assertEqual((out["action"], out["signal"]), ("repair", signal))
        out = review(sample(before=result(correct=False), after=result(correct=False)))
        self.assertEqual(out["signal"], "reopen_method")

    def test_no_replay_on_hold(self):
        for state in ("paused", "cancelled", "in_flight", "pending"):
            self.assertEqual(review(sample(state=state, issue=True))["action"], "hold")

    def test_recovery_requires_control_and_current_file(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "output.txt"
            file.write_bytes(b"new")
            digest = hashlib.sha256(b"new").hexdigest()
            proof = dict(signal="acceptance_gap", failed="/correct", control="/existing")
            data = sample(project="a", before=result(correct=False), after=result(artifact_sha256=digest),
                          artifact=dict(path=file.name, sha256=digest), repair=proof)
            out = review(data, folder)
            self.assertEqual(out["action"], "resume_original")
            self.assertEqual(set(out["summary"]), {"project", "signal", "evidence"})
            self.assertFalse(out["business_accepted"])
            self.assertEqual(review(data)["action"], "recheck_version")
            held = review(data | {"needs_owner": True}, folder)
            self.assertEqual(held["action"], "refer_owner")
            self.assertNotIn("summary", held)
            for partial in ({"before": result()}, {"after": result()},
                            {"repair": proof | {"control": "/correct"}},
                            {"before": result(correct=False, existing=False)},
                            {"repair": dict(signal="lost_protection", old_failure_detected=True,
                                            fixed_passed=True, control_passed=True, artifact_sha256=digest)}):
                out = review(data | partial, folder)
                self.assertEqual(out["action"], "verify_result")
                self.assertNotIn("summary", out)
            for path in ("../output.txt", str(file), "file:stream", r"..\output.txt"):
                self.assertEqual(review(data | {"artifact": dict(path=path, sha256=digest)},
                                        folder)["action"], "recheck_version")
            file.write_bytes(b"other")
            self.assertEqual(review(data, folder)["action"], "recheck_version")

    def test_conflicting_receipts_do_not_become_candidates(self):
        receipts = [result(), result(existing=False)]
        self.assertEqual(review(sample(after=receipts))["action"], "verify_result")
        self.assertEqual(review(sample(after=result(used=False)))["action"], "check_entry")

    def test_partial_metrics_tradeoffs_and_ties(self):
        for row in (result(3), result(2, 10), result(4, 5), result(metrics={"steps": 1})):
            out = review(sample(after=result(5), candidates={"x": row, "y": result(3, 8)}))
            if row["metrics"].get("steps") in (1, 2):
                self.assertEqual(out["trial"]["selected"], "y")
            else:
                self.assertIsNone(out["trial"]["selected"])

    def test_dominance_protects_output_and_limits_comparisons(self):
        data = sample(candidates={"faster": result(2), "broken": result(1, existing=False)})
        out = review(data)
        self.assertEqual(out["trial"]["selected"], "faster")
        self.assertEqual(out["trial"]["attempts"]["broken"]["state"], "reject")
        self.assertFalse(out["auto_promote"])
        self.assertEqual(review(sample(candidates={str(i): result(i) for i in range(5)}))["action"],
                         "budget")

    def test_not_a_speedup_when_repairing(self):
        out = review(sample(before=result(existing=False), candidates={}))
        self.assertIsNone(out["trial"]["selected"])

    def test_single_rule_removed_in_isolation(self):
        data = sample(without_rule="extra")
        data["before"]["instructions"] = "first\nextra\nlast"
        data["after"]["instructions"] = "first\nlast"
        self.assertIsNone(review(data)["trial"]["selected"])
        basis = dict(model="local", effort="fixed", input_sha256="f" * 64)
        for key in ("task", "before", "after"):
            data[key]["basis"].update(basis)
        self.assertEqual(review(data)["trial"]["selected"], "after")
        data["before"]["used"] = False
        self.assertIsNone(review(data)["trial"]["selected"])
        data["before"]["used"] = True
        data["after"]["instructions"] = "first\nchanged"
        self.assertIsNone(review(data)["trial"]["selected"])

    def test_independent_project_signals_only(self):
        a = dict(project="a", signal="repair_entry", evidence="a" * 64)
        b = dict(project="b", signal="repair_entry", evidence="b" * 64)
        for second in (a, a | {"project": "b"}, b | {"project": "a"}, b | {"signal": "reopen_method"}):
            self.assertFalse(review(dict(summaries=[a, second]))["shared_checks"])
        out = review(dict(summaries=[a, b, b | {"private": "omitted"}]))
        self.assertEqual(out["signals"], {"repair_entry": ["a", "b"]})
        self.assertNotIn("omitted", json.dumps(out))
        self.assertFalse(out["auto_promote"])
        self.assertFalse(review(dict(summaries=[b, a], previous=out["signals"]))["shared_checks"])
