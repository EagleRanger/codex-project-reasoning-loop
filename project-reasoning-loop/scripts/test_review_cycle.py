"""Offline cases for the daily and periodic public entry points."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from review_cycle import review


def result(steps=5, resources=8, **kw):
    return dict(basis={"revision": 2}, correct=True, existing=True, used=True,
                metrics=dict(interventions=0, recurrences=0, steps=steps, resources=resources)) | kw


def sample(**kw):
    return dict(task=dict(basis={"revision": 2}, requirements=["/correct", "/existing"]),
                before=result(), after=result(3)) | kw


class ReviewCycle(unittest.TestCase):
    def test_receipt_does_not_define_its_own_evidence(self):
        for key in ("entries", "artifacts", "reuse_id", "artifact_sha256"):
            for side in ("before", "after"):
                data = sample()
                data[side][key] = {"unverified.py": "0"*64} if key in ("entries", "artifacts") else "0"*64
                for row in (data[side], [data[side]]):
                    report = review(data | {side: row})
                    self.assertEqual((report["action"], report.get("signal")),
                                     ("use_project_review", "unbound_evidence"), (key, side))
                # A declared boolean of the same name is an ordinary result.
                data["task"]["requirements"].append("/"+key)
                data["before"][key] = data["after"][key] = True
                self.assertEqual(review(data)["comparison"]["verdict"], "prefer_candidate")

    def test_same_omission_in_two_paths_is_not_a_saving(self):
        data = sample()
        required = {"A": ["dimension", "peers"], "B": ["peers"]}
        data["task"]["variations"] = {"coverage": {"expected": required}}
        for seen in (["peers"], ["peers", "peers"], ["peers", "other"]):
            for side in ("before", "after"):
                data[side]["variations"] = {"coverage": required | {"A": seen}}
            self.assertEqual(review(data)["action"], "repair")
        data["after"]["variations"] = {"coverage": required}
        self.assertNotEqual(review(data).get("comparison", {}).get("verdict"), "prefer_candidate")
        data["before"]["variations"] = {"coverage": required}
        self.assertEqual(review(data)["comparison"]["verdict"], "prefer_candidate")

    def test_single_baseline_list_keeps_goal_and_alternative_guards(self):
        bad = result(goal_review={"met": False})
        self.assertEqual(review(sample(before=[bad]))["action"], "verify_result")
        data = sample(before=[result()], after=result(1, reuse_id="unknown"), candidates={"safe": result(3)})
        self.assertEqual(review(data)["trial"]["selected"], "safe")

    def test_lean_review_scope(self):
        d=sample()
        self.assertNotIn('structure_review',review(d))
        d['task']['change']='refactor'
        self.assertIn('落地前',review({'task':d['task']})['structure_review'])
        self.assertIn('待证',review(d)['structure_review'])
        self.assertNotIn('structure_review',review(dict(d,state='paused')))
        d['task']['mode']='Light'
        self.assertNotIn('structure_review',review(d))

    def test_one_removal_needs_equal_coverage_and_no_cost_transfer(self):
        d=sample()
        d['task'].update(change='repeated_cost',variations={'wrong':{'expected':'hold'}})
        for x in ('before','after'):d[x]['variations']={'wrong':'hold'}
        self.assertNotIn('可删合',review(d)['structure_review'])
        d['after']['simplified']='duplicate check'
        self.assertIn('可删合',review(d)['structure_review'])
        d['after']['metrics']['resources']+=1
        self.assertIn('保留原路',review(d)['structure_review'])
        d['after']['variations']['wrong']='pass'
        self.assertIn('必要保留',review(d)['structure_review'])
        d['after']['variations']={}
        self.assertNotIn('可删合',review(d).get('structure_review',''))

    def test_shared_file_is_read_once_both_roles_still_checked(self):
        from unittest.mock import patch
        import review_cycle as module
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'run.py'
            path.write_bytes(b'print(1)')
            pins={'run.py':hashlib.sha256(path.read_bytes()).hexdigest()}
            d=sample()
            for x in ('task','before','after'):d[x].update(entries=pins,artifacts=pins)
            with patch.object(module,'matches',wraps=module.matches) as check:
                self.assertEqual(review(d,Path(tmp))['action'],'review_result')
                self.assertEqual(check.call_count,1)
            d['task']['entries']={'run.py':'0'*64}
            self.assertEqual(review(d,Path(tmp))['action'],'recheck_version')
            d['task']['entries']=pins
            del d['after']['entries']
            self.assertEqual(review(d,Path(tmp))['action'],'verify_result')
            path.write_bytes(b'changed')
            self.assertEqual(review(d,Path(tmp))['action'],'recheck_version')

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

        for side in ("before", "after"):
            data = sample(artifact=pin)
            for k in ("before", "after"):
                data[k]["artifact_sha256"] = pin["sha256"]
            self.assertEqual(review(data, self.root)["comparison"]["verdict"], "prefer_candidate")
            data[side]["artifact_sha256"] = "0"*64
            self.assertEqual(review(data, self.root)["action"], "recheck_version")

    def test_current_file_read_rejects_same_metadata_in_place_change(self):
        p = self.root / "page.txt"
        pin = dict(path=p.name, sha256=self.outputs[p.name])
        original = p.stat()
        opened = Path.open
        fired = False

        def inject(q, *args, **kwargs):
            stream = opened(q, *args, **kwargs)
            if q == p and args == ("rb",):
                fetch = stream.read

                def read(*a, **kw):
                    nonlocal fired
                    data = fetch(*a, **kw)
                    if data and not fired:
                        fired = True
                        with opened(p, "r+b") as writer:
                            writer.write(b"def")
                        os.utime(p, ns=(original.st_atime_ns, original.st_mtime_ns))
                    return data
                stream.read = read
            return stream

        with patch.object(Path, "open", inject):
            self.assertEqual(review(sample(artifact=pin), self.root)["action"], "recheck_version")
        self.assertTrue(fired)
        self.assertEqual(p.read_bytes(), b"def")
        now = p.stat()
        self.assertTrue(os.path.samestat(original, now))
        self.assertEqual((original.st_mtime_ns, original.st_size), (now.st_mtime_ns, now.st_size))

    def test_opened_file_identity_cannot_borrow_another_object(self):
        p = self.root / "page.txt"
        pin = dict(path=p.name, sha256=self.outputs[p.name])
        p.write_bytes(b"def")
        alternate = self.root / "alternate.txt"
        alternate.write_bytes(b"abc")
        saved = self.root / "saved.txt"
        original = p.stat()
        opened = Path.open
        fired = False

        def inject(q, *args, **kwargs):
            if q != p or args != ("rb",) or fired:
                return opened(q, *args, **kwargs)

            @contextmanager
            def switched():
                nonlocal fired
                fired = True
                p.replace(saved)
                alternate.replace(p)
                try:
                    with opened(p, *args, **kwargs) as stream:
                        yield stream
                finally:
                    p.replace(alternate)
                    saved.replace(p)
            return switched()

        with patch.object(Path, "open", inject):
            self.assertEqual(review(sample(artifact=pin), self.root)["action"], "recheck_version")
        self.assertTrue(fired)
        self.assertEqual(p.read_bytes(), b"def")
        self.assertTrue(os.path.samestat(original, p.stat()))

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
