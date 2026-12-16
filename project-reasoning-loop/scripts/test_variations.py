"""Synthetic inputs for result review and change impact."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from review_change import compare
from review_impact import impact
from review_variations import demo, review, run_cases

class Variations(unittest.TestCase):
    def setUp(self):
        self.cases = {"same": {"expected": True}, "missing": {"expected": "hold"}}
        self.cost = dict(interventions=1, recurrences=1, steps=1, resources=1)
        self.basis = {"object":"example", "revision":"v1", "gate":"same cases"}
        self.good = dict(basis=self.basis, used=True, safe=True, metrics=self.cost,
                         variations={"same": True, "missing":"hold"})
        self.data = dict(task=dict(basis=self.basis, requirements={"safe":"/safe"}, variations=self.cases),
                         before=dict(self.good, metrics=dict(self.cost, steps=2)), after=self.good)

    def test_demo(self):
        self.assertEqual(demo()["counts"], {"pass":6})

    def test_old_evidence_stays_compatible(self):
        del self.data['task']['variations']
        self.assertNotIn('variations',compare(self.data))

    def test_protected_regression_beats_savings(self):
        self.data["after"] = dict(self.good, variations={"same":1,"missing":"hold"})
        r = compare(self.data)
        self.assertEqual(r["variations"]["regressed"], ["same"])
        self.assertEqual(r["comparison"]["verdict"], "reject")

    def test_review_does_not_block_independent_success(self):
        self.cases["missing"]["explore"] = True
        self.data["after"] = dict(self.good, variations={"same": True,"missing":"partial"})
        r = compare(self.data)
        self.assertEqual(r["variations"]["cases"], {"same":"pass","missing":"review"})
        self.assertEqual(r["comparison"]["verdict"], "review")
        self.assertFalse(r["authority_granted"])

    def test_conflict_and_absence_stay_visible(self):
        result = review(self.cases, [{"variations":{"same":False}},{"variations":{"same":True}}])
        self.assertEqual(result["cases"], {"same":"conflict","missing":"unverified"})
        self.data["after"] = dict(self.good, variations={})
        self.assertEqual(compare(self.data)["comparison"]["verdict"], "unverified")

    def test_recovery_requires_an_old_failure(self):
        self.data["before"] = dict(self.good, variations={"missing":"proceed"})
        self.assertEqual(compare(self.data)["variations"]["recovered"], ["missing"])

    def test_different_wrong_values_still_fail(self):
        self.data["after"] = [dict(self.good, variations={"same":True,"missing":value})
                              for value in ("continue","discard")]
        result = compare(self.data)
        self.assertEqual(result["comparison"]["verdict"], "reject")
        self.assertEqual(result["variations"]["regressed"], ["missing"])

    def test_confirmed_recovery_at_equal_cost(self):
        self.data["before"] = dict(self.good, variations={"same": True,"missing":"continue"})
        result = compare(self.data)
        self.assertTrue(result["comparison"]["quality_improved"])
        self.assertEqual(result["comparison"]["verdict"], "prefer_candidate")
        self.cases["missing"]["explore"] = True
        result = compare(self.data)
        self.assertFalse(result["comparison"]["quality_improved"])
        self.assertEqual(result["variations"]["recovered"], [])
        self.assertEqual(result["comparison"]["verdict"], "keep")

    def test_missing_previous_protection_cannot_claim_improvement(self):
        self.data["before"] = dict(self.good, variations={"same":True}, metrics=dict(self.cost,steps=4))
        self.assertEqual(compare(self.data)["comparison"]["verdict"], "unverified")

    def test_observer_error_is_local_and_never_grants_execution(self):
        cases = {"bad":{"input":[],"expected":0}, "ok":{"input":[1],"expected":1}}
        result = run_cases(cases, lambda a:a.pop())
        self.assertEqual(result["cases"], {"bad":"unverified","ok":"pass"})
        self.assertEqual(cases["ok"]["input"], [1])
        self.assertFalse(result["authority_granted"])

    def test_untrusted_fields_are_data_only(self):
        with self.assertRaises(ValueError):
            review({"test":{"expected":True, "command":"do not execute"}}, [])
        with self.assertRaises(ValueError):
            review(self.cases, [{"variations":{"other":False}}])

    def test_cli(self):
        script = Path(__file__).with_name("review_change.py")
        p = subprocess.run([sys.executable, "-B", str(script)],
                           input=json.dumps(self.data).encode(), capture_output=True, check=True)
        self.assertEqual(json.loads(p.stdout)["variations"]["status"], "pass")

class Dependencies(unittest.TestCase):
    def test_old_and_new_consumers_with_one_removed_link(self):
        a = {"components":[{"id":"old"}, {"id":"core","dependencies":["old"]},
                            {"id":"view","dependencies":["core"]}, {"id":"other"}]}
        b = {"components":[{"id":"core","dependencies":["absent"]},
                            {"id":"view","dependencies":["core"]},{"id":"other"}]}
        r = impact(a,b)
        self.assertEqual(r["direct"], ["core","old"])
        self.assertEqual(r["downstream"], ["view"])
        self.assertEqual(r["missing_after"], ["absent"])
        self.assertNotIn("other",str(r))

    def test_explicit_seed_and_cycle(self):
        a = {"components":[{"id":"X","dependencies":["Y"]},{"id":"Y","dependencies":["X"]}]}
        self.assertEqual(impact(a,a,["X"])["downstream"],["Y"])
        with self.assertRaises(ValueError):
            impact(a,a,["missing"])
        with self.assertRaises(ValueError):
            impact(a,{"components":[{"id":"X"},{"id":"X"}]})
