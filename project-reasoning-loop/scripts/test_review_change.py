import unittest
from review_change import compare, unique


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.basis={"object":"example","revision":"R1","acceptance":"check and preserve"}
        self.old={"basis":self.basis,"correct":False,"saved":True,
                  "metrics":{"interventions":1,"recurrences":1,"steps":4,"resources":8}}
        self.new={"basis":self.basis,"correct":True,"saved":True,"used":True,
                  "metrics":{"interventions":0,"recurrences":0,"steps":2,"resources":4}}
        self.request={"task":{"basis":self.basis,"requirements":{"repair":"/correct","guard":"/saved"}},
                      "before":self.old,"after":self.new}

    def test_dominance_is_not_promotion(self):
        r=compare(self.request)
        self.assertEqual(r["changes"],{"repair":"recovered","guard":"retained"})
        self.assertEqual(r["comparison"]["verdict"],"prefer_candidate")
        self.assertFalse(r["comparison"]["auto_promote"] or r["business_accepted"] or r["authority_granted"])

    def test_regression_beats_savings(self):
        self.new["saved"]=False
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"reject")

    def test_missing_cost_and_conflicting_cost(self):
        self.new["metrics"]["interventions"]=3
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"tradeoff")
        self.new["metrics"]["interventions"]=False
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"partial")

    def test_absence_is_not_failure_of_the_method(self):
        self.new["used"]=False
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"unattributed")
        self.new["correct"]=False
        self.assertEqual(compare(self.request)["method"],"missed")

    def test_mixed_versions_and_duplicate_keys(self):
        self.new["basis"]={**self.basis,"revision":"R2"}
        with self.assertRaises(ValueError):
            compare(self.request)
        with self.assertRaises(ValueError):
            unique([("a",True),("a",False)])

    def test_independent_fragments_and_disagreement(self):
        row={"basis":self.basis,"used":True}
        self.request["after"]=[dict(row,saved=True),dict(row,correct=True)]
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"partial")
        self.request["after"].append(dict(row,correct=False))
        self.assertEqual(compare(self.request)["checks"]["repair"],"conflict")
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"unverified")

    def test_no_silent_narrowing(self):
        self.request["task"]["requirements"]["added"]="/extra"
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"unverified")


    def test_unsettled_receipt_cannot_recommend_optimization(self):
        for state in ("pending","in_flight","inProgress","waiting","canceled","timed-out","inFlight","in progress","queued","running","submitted","unknown","awaiting_approval"):
            self.new["status"]=state
            self.assertEqual(compare(self.request)["comparison"]["verdict"],"reject",state)

    def test_complete_status_does_not_clear_pending_state(self):
        self.new.update(status="success",state="inFlight")
        self.assertEqual(compare(self.request)["comparison"]["verdict"],"reject")

    def test_json_pointer_escape_is_strict(self):
        from review_change import pointer
        for suffix in ("~","~2","~a"):
            with self.assertRaises(ValueError):
                pointer({suffix:True},"/"+suffix)
        self.assertEqual(pointer({"~1":True},"/~01"),True)
        self.assertEqual(pointer({"/":True},"/~1"),True)


    def test_pruning_advice_respects_current_blockers(self):
        from review_change import structure_review
        trial=dict(state="candidate",simplified_sha256="f"*64,selected="candidate-1",
                   attempts=[dict(name="candidate-1",state="prefer_candidate",unknown=[],worse=[],improved=["steps"],proof="a"*64)])
        task=dict(change="refactor")
        good=structure_review(task,dict(daily_trial=trial),finish=True)
        for blocker in (dict(goal_review={"met":False}),dict(owner_review="still blocked"),
                        dict(diagnostics=["missing source"]),dict(delivery_review={"status":"continue_verification"})):
            self.assertNotEqual(structure_review(task,dict(daily_trial=trial,**blocker),finish=True),good)
        self.assertNotEqual(structure_review(task,dict(daily_trial=dict(trial,attempts=[])),finish=True),good)
        attempts=trial["attempts"]+[dict(trial["attempts"][0],state="reject")]
        self.assertNotEqual(structure_review(task,dict(daily_trial=dict(trial,attempts=attempts)),finish=True),good)
        for missing in ("proof","unknown","worse"):
            row={k:v for k,v in trial["attempts"][0].items() if k!=missing}
            self.assertNotEqual(structure_review(task,dict(daily_trial=dict(trial,attempts=[row])),finish=True),good)
