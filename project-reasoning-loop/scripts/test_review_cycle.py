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


class FileEvidence(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.outputs = {"page.txt": self.put("page.txt", b"abc"), "note.txt": self.put("note.txt", b"xyz")}
        self.entries = {"tool.py": self.put("tool.py", b"v2")}
        self.files = dict(artifacts=self.outputs, entries=self.entries)
        self.data = sample(after=result(3, **self.files))
        self.data["task"].update(self.files)
        self.repair = dict(project="alpha", before=result(correct=False),
                           repair=dict(signal="acceptance_gap", failed="/correct", control="/existing"))

    def put(self, name, content):
        (self.root / name).write_bytes(content)
        return hashlib.sha256(content).hexdigest()

    def test_existing_result_names_do_not_enable_file_checks(self):
        data = sample(after=result(artifacts=True, entries=True))
        data["task"]["requirements"] = ["/artifacts", "/entries"]
        self.assertEqual(review(data)["action"], "review_result")

    def test_missing_entry_proof_cannot_report_invocation(self):
        self.data["task"]["reuse"] = dict(id="reader", source="manual", design="parse")
        self.data["after"]["reuse_id"] = "reader"
        del self.data["after"]["entries"]
        out = review(self.data, self.root)
        self.assertEqual((out["method"], out["development_review"]["stage"]), ("unknown", "design"))

    def test_old_receipt_against_new_single_output(self):
        pin = dict(path="page.txt", sha256=self.outputs["page.txt"])
        for row in (result(), result(artifact_sha256=pin["sha256"])):
            self.assertEqual(review(sample(artifact=pin, after=row), self.root)["action"], "review_result")
        for row in (result(artifact_sha256="f" * 64), [result(), result(artifact_sha256="f" * 64)]):
            out = review(sample(artifact=pin, after=row), self.root)
            self.assertEqual(out["action"], "recheck_version")
            self.assertNotIn("comparison", out)

    def test_non_exploratory_control_needs_an_old_observation(self):
        data = self.data | self.repair
        data["task"]["variations"] = {"guard": {"expected": 1}}
        data["after"]["variations"] = {"guard": 1}
        self.assertEqual(review(data, self.root)["action"], "verify_result")
        data["before"] = [result(correct=False, variations={"guard": n}) for n in (1, 2)]
        self.assertEqual(review(data, self.root)["action"], "verify_result")
        data["before"] = data["before"][0]
        self.assertEqual(review(data, self.root)["action"], "resume_original")

    def test_multiple_outputs_and_entry_can_resume(self):
        data = self.data | self.repair
        out = review(data, self.root)
        self.assertEqual(out["action"], "resume_original")
        self.assertFalse(out["auto_promote"] or out["business_accepted"] or out["authority_granted"])
        self.assertNotIn("page.txt", json.dumps(out["summary"]))
        data["after"]["artifacts"] = dict(reversed(list(self.outputs.items())))
        self.assertEqual(review(data, self.root)["summary"], out["summary"])
        self.assertEqual(review(data | {"state": "paused"})["action"], "hold")
        self.assertEqual(review(data | {"needs_owner": True}, self.root)["action"], "refer_owner")
        data["after"]["basis"] = dict(revision=2, attempt=1)
        with self.assertRaises(ValueError):
            review(data, self.root)

    def test_no_recovery_from_an_entry_alone(self):
        data = self.data | self.repair
        for group in ("task", "after"):
            del data[group]["artifacts"]
        self.assertEqual(review(data, self.root)["action"], "verify_result")

    def test_changes_to_secondary_outputs_or_tools(self):
        data = self.data | self.repair
        for name in ("note.txt", "tool.py"):
            original = (self.root / name).read_bytes()
            for changed in (b"another version", b"", None):
                if changed is None:
                    (self.root / name).unlink()
                else:
                    self.put(name, changed)
                out = review(data, self.root)
                self.assertEqual(out["action"], "recheck_version")
                self.assertNotIn("summary", out)
            self.put(name, original)
            self.assertEqual(review(data, self.root)["action"], "resume_original")

    def test_partial_and_conflicting_receipts_do_not_pool(self):
        self.data["task"]["reuse"] = dict(id="reader", source="manual", design="parse")
        row = self.data["after"] | {"reuse_id": "reader"}
        for bad, action in ((dict(artifacts={"page.txt": self.outputs["page.txt"]}), "verify_result"),
                            (dict(entries={}), "verify_result"), (dict(used=False), "check_entry"),
                            (dict(entries={"tool.py": "a"*64}), "recheck_version")):
            for after in (row | bad, [row, row, row | bad]):
                out = review(self.data | {"after": after}, self.root)
                self.assertEqual(out["action"], action)
                self.assertNotIn("summary", out)
                self.assertNotEqual(out.get("development_review", {}).get("stage"), "checks_passed")

    def test_stale_faster_alternative_is_excluded(self):
        valid = result(2, **self.files)
        options = {"stale": valid | {"entries": {"tool.py": "f" * 64}}, "partial": result(1)}
        out = review(self.data | {"candidates": options}, self.root)
        self.assertEqual(out["trial"]["selected"], "after")
        for name in options:
            self.assertEqual(out["trial"]["attempts"][name]["state"], "unverified")

    def test_input_paths_are_scoped_and_unambiguous(self):
        for pins in ({}, None, {"../page.txt": "f"*64}, {"page.txt": 4}, {"tool.py": "f"*64}):
            task = self.data["task"] | {"entries": pins}
            self.assertEqual(review(self.data | {"task": task}, self.root)["action"], "recheck_version")
        self.assertEqual(review(self.data)["action"], "recheck_version")
        with self.assertRaises(ValueError):
            review(self.data | {"artifact": {"path": "page.txt", "sha256": self.outputs["page.txt"]}}, self.root)

    def test_multi_file_cli_checks_actual_bytes(self):
        args = [sys.executable, "-B", str(Path(__file__).with_name("review_cycle.py")), "--root", str(self.root)]
        payload = json.dumps(self.data | self.repair).encode()
        for expected in ("resume_original", "recheck_version"):
            cmd = subprocess.run(args, input=payload, capture_output=True, check=True)
            self.assertEqual(json.loads(cmd.stdout)["action"], expected)
            self.put("tool.py", b"v3")


class ComparableCosts(unittest.TestCase):
    @staticmethod
    def timed(steps,ms):
        r=result(steps)
        r["metrics"]["elapsed_ms"]=ms
        return r

    def test_time_cost_can_reverse_a_simplification(self):
        out=review(sample(before=self.timed(3,110),after=self.timed(2,170)))
        self.assertEqual(out["comparison"]["verdict"],"tradeoff")
        self.assertEqual(out["comparison"]["worse"],["elapsed_ms"])

    def test_time_absent_is_not_zero(self):
        self.assertEqual(review(sample())["comparison"]["elapsed_status"],"unknown")
        self.assertEqual(review(sample(before=self.timed(5,100)))["comparison"]["verdict"],"partial")

    def test_false_receipt_does_not_win(self):
        for flag in (dict(verified=False),dict(ok=False),dict(exit_code=2),dict(status="blocked")):
            self.assertEqual(review(sample(after=result(1,**flag)))["action"],"verify_result")
            report=review(sample(candidates={"failed":result(1,**flag)}))
            self.assertNotEqual(report["trial"]["selected"],"failed")

    def test_alternative_with_higher_costs_is_dominated(self):
        out=review(sample(candidates={"lower":result(2)}))["trial"]
        self.assertEqual(out["selected"],"lower")
        self.assertEqual(out["dominated"],["after"])
        self.assertEqual(review(sample(candidates={"tie":result(3)}))["trial"]["selected"],None)
