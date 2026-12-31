import copy
import tempfile
import unittest
from pathlib import Path

from schedule_loop import Grant, Schedule, demo, project_view


def plan():
    return {"project": "x", "goal": "build",
            "steps": [{"id": "first", "revision": "A", "accept": "has rows"},
                      {"id": "last", "revision": "A", "accept": "checked", "needs": ["first"]},
                      {"id": "side", "revision": "A", "accept": "ok"}]}


class Scheduling(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "jobs.db"
        self.db = self.open()
        self.plan = plan()
        self.rev = self.db.set_plan(self.plan)
        self.grant = Grant("x", self.rev, frozenset({"first", "last", "side"}))

    def open(self, project="x"):
        store = Schedule(self.path, project)
        self.addCleanup(store.close)
        return store

    def claim(self):
        return self.db.claim(self.grant)

    def test_demo_independent_failure_and_repair(self):
        result = demo()
        self.assertEqual(result["trace"], ["load", "check", "check", "deliver"])
        self.assertEqual(result["action"], "complete")

    def test_read_only_plan_and_missing_grant(self):
        self.assertEqual(self.db.set_plan(self.plan), self.rev)
        self.assertEqual(self.db.claim(Grant("x", self.rev, frozenset()))["action"], "needs_authority")
        self.assertFalse(self.db.pending())
        self.assertEqual(project_view(self.plan)["waiting"], {"last": ["first"]})

    def test_cycle_duplicate_and_missing(self):
        for needs in [["last"], ["absent"], ["side", "side"]]:
            bad = plan()
            bad["steps"][0]["needs"] = needs
            with self.assertRaises(ValueError):
                project_view(bad)
        bad = plan()
        bad["steps"].append(bad["steps"][0])
        with self.assertRaises(ValueError):
            project_view(bad)

    def test_interrupt_priority_and_return(self):
        job = self.claim()
        self.plan["steps"][2]["priority"] = 10
        new = self.db.set_plan(self.plan, self.rev)
        self.assertEqual(self.claim()["action"], "replan")
        self.assertEqual(self.db.view()["action"], "reconcile")
        self.db.record(job, "accepted", "first saved")
        self.rev = new
        self.grant = Grant("x", new, self.grant.steps)
        side = self.claim()
        self.assertEqual(side["step"], "side")
        self.db.record(side, "accepted", "side checked")
        self.assertEqual(self.claim()["step"], "last")

    def test_edit_invalidates_only_descendants(self):
        for step in ["first", "last", "side"]:
            job = self.claim()
            self.assertEqual(job["step"], step)
            self.db.record(job, "accepted", "reviewed")
        self.plan["steps"][0]["revision"] = "B"
        self.db.set_plan(self.plan, self.rev)
        self.assertEqual(self.db.view()["accepted"], ["side"])
        self.assertEqual(self.db.view()["next"], "first")

    def test_old_receipt_is_not_new_approval(self):
        old = self.claim()
        self.plan["steps"][0]["accept"] = "new criterion"
        self.rev = self.db.set_plan(self.plan, self.rev)
        with self.assertRaises(ValueError):
            self.db.record(old, "accepted", "stale input")
        self.assertEqual(self.claim()["action"], "replan")
        self.grant = Grant("x", self.rev, self.grant.steps)
        self.assertEqual(self.claim()["action"], "reconcile")
        self.db.record(old, "superseded", "old effects checked")
        self.assertNotEqual(self.claim()["pin"], old["pin"])

    def test_crash_does_not_reissue(self):
        def failed(job):
            raise ConnectionError("lost ACK")
        with self.assertRaises(ConnectionError):
            self.db.drive(self.grant, failed, None)
        second = self.open()
        self.assertEqual(second.claim(self.grant)["action"], "reconcile")
        one, = second.pending()
        self.assertEqual(second.record(one, "accepted", "receipt 1"), "accepted")
        self.assertEqual(self.db.record(one, "accepted", "receipt 1"), "already_recorded")
        with self.assertRaises(ValueError):
            self.db.record(one, "rework", "another result")

    def test_project_isolation(self):
        job = self.claim()
        db = self.open("y")
        version = db.set_plan(dict(self.plan, project="y"))
        with self.assertRaises(ValueError):
            db.claim(self.grant)
        self.assertEqual(db.claim(Grant("y", version, self.grant.steps))["step"], "first")
        with self.assertRaises(ValueError):
            db.record(job, "accepted", "wrong tenant")

    def test_pause_and_stale_revision(self):
        current = self.db.set_plan(dict(self.plan, paused=True), self.rev)
        with self.assertRaises(ValueError):
            self.db.set_plan(self.plan, self.rev)
        self.assertEqual(self.db.claim(Grant("x", current, self.grant.steps))["action"], "paused")
        plan2 = copy.deepcopy(self.plan)
        plan2["steps"][0]["paused"] = True
        self.db.set_plan(plan2, current)
        self.assertEqual(self.db.view()["next"], "side")

    def test_uncertain_review_stops(self):
        result = self.db.drive(self.grant, lambda job: None, lambda *_: ("unknown", ""))
        self.assertEqual(result["action"], "reconcile")
        self.assertEqual(len(self.db.pending()), 1)

    def test_persistent_error_yields_for_review(self):
        seen = []
        result = self.db.drive(self.grant, seen.append, lambda *_: ("rework", "missing"))
        self.assertEqual(result["action"], "review_failure")
        self.assertEqual(len(seen), 2)
        self.assertEqual(seen[-1]["previous"]["ticket"], seen[0]["ticket"])


    def test_rework_limit_survives_reopen_and_priority_edit(self):
        plan1 = dict(self.plan, steps=[self.plan["steps"][0]])
        v = self.db.set_plan(plan1, self.rev)
        grant = Grant("x", v, frozenset({"first"}))
        calls = []
        result = self.db.drive(grant, calls.append, lambda *_: ("rework", "missing"))
        self.assertEqual(result["action"], "review_failure")
        store = self.open()
        self.assertEqual(store.claim(grant)["action"], "review_failure")
        plan1["steps"][0]["priority"] = 8
        v = store.set_plan(plan1, v)
        self.assertEqual(store.claim(Grant("x", v, grant.steps))["action"], "review_failure")
        self.assertEqual(len(calls), 2)

    def test_prior_approval_never_moves_to_updated_plan(self):
        self.plan["steps"][0]["revision"] = "new"
        self.db.set_plan(self.plan, self.rev)
        self.assertEqual(self.db.claim(self.grant)["action"], "replan")
        with self.assertRaises(ValueError):
            self.db.claim(self.grant.steps)
        self.assertFalse(self.db.pending())


if __name__ == "__main__":
    unittest.main()
