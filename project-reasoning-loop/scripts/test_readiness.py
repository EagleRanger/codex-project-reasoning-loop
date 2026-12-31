import copy
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from review_cycle import review
from review_readiness import STAGES, review_capability
from review_environment import inventory


def scope(**kw):
    d=dict(host="B", project="cad", capability="draw", version="2.1.4-candidate",
           entry_sha256="a"*64, discovery_revision="D1", environment_revision="E1", run="R1")
    return dict(d,**kw)


def fact(stage, source, passed=True, **kw):
    d=dict(stage=stage, source=source, passed=passed, mode="synthetic",
           id=stage, ref="fixture:"+stage, scope=scope())
    return dict(d,**kw)


def good():
    return dict(mode="synthetic",owner="CAD",target=scope(),required=["achieved"],
                observations=[fact("installed","file_manifest"),fact("identified","native_discovery"),
                              fact("adapted","local_probe"),fact("invoked","native_invocation"),
                              fact("achieved","effect_observation")])


def route(rid="native", **kw):
    return dict(dict(id=rid,condition="C1",owner="CAD",authorization="confirmed",
                     authorization_ref="user:fixture",supported=True,target_matches=True,
                     within_scope=True,preserves_owner=True),**kw)


def result(d):
    return review({"capability_review":dict(d,detail=True)})


class ReadinessTests(unittest.TestCase):
    def test_full_synthetic_not_business(self):
        r=result(good()); self.assertTrue(r["all_requested_checks_passed"])
        self.assertIsNone(r["observed_checks_passed"])
        self.assertFalse(r["business_accepted"]); self.assertFalse(r["authority_granted"])
        self.assertEqual(r["action"],"verify_real_entry")
        self.assertFalse(r["ready_for_original_review"])

    def test_install_only_not_adapted(self):
        d=good(); d["observations"]=d["observations"][:2]; r=result(d)
        self.assertEqual(r["levels"]["adapted"]["status"],"unknown")
        self.assertFalse(r["all_requested_checks_passed"])

    def test_ignore_wrong_source_ui_claim(self):
        d=good(); d["observations"][2]["source"]="ui_setting"; r=result(d)
        self.assertFalse(r["all_requested_checks_passed"]); self.assertEqual(r["levels"]["adapted"]["ignored"]["wrong_source"],1)

    def test_real_effect_not_inferred_from_entry(self):
        d=good(); d["observations"].pop(); self.assertEqual(result(d)["levels"]["achieved"]["status"],"unknown")

    def test_version_and_host_change(self):
        for k,v in [("version","old"),("host","A"),("entry_sha256","b"*64)]:
            d=good(); d["target"][k]=v; self.assertFalse(result(d)["all_requested_checks_passed"])

    def test_environment_change_preserves_file_inventory(self):
        d=good(); d["target"]["environment_revision"]="E2"; r=result(d)
        self.assertEqual(r["levels"]["installed"]["status"],"passed")
        self.assertEqual(r["levels"]["adapted"]["status"],"unknown")

    def test_shadowed_skill_not_actual_invocation(self):
        d=good(); d["observations"][3]["scope"]=scope(entry_sha256="b"*64)
        self.assertEqual(result(d)["levels"]["invoked"]["status"],"unknown")

    def test_same_run_only(self):
        d=good(); d["observations"][4]["scope"]=scope(run="R0"); self.assertFalse(result(d)["all_requested_checks_passed"])

    def test_mode_isolation(self):
        d=good(); d["mode"]="observed"; self.assertFalse(result(d)["observed_checks_passed"])

    def test_conflicting_results(self):
        d=good(); d["observations"].append(fact("adapted","local_probe",False,id="adapted2"))
        self.assertEqual(result(d)["action"],"reconcile_evidence")

    def test_duplicate_identity_reject(self):
        d=good(); d["observations"].append(fact("adapted","local_probe",False))
        with self.assertRaises(ValueError): result(d)

    def test_duplicate_identical_id_not_double_counted(self):
        d=good(); d["observations"].append(d["observations"][0])
        self.assertEqual(result(d)["levels"]["installed"]["evidence"],["installed"])

    def test_missing_target(self):
        d=good(); del d["target"]["run"]
        with self.assertRaises(ValueError): result(d)

    def test_stable_requires_explicit_case(self):
        d=good(); d["required"]=["stable"]
        with self.assertRaises(ValueError): result(d)

    def test_stable_must_be_independent_run(self):
        d=good(); d["required"]=["stable"]; d["stability_cases"]=["next_turn"]
        d["observations"].append(fact("stable","lifecycle_observation",case="next_turn"))
        self.assertEqual(result(d)["levels"]["stable"]["status"],"unknown")
        d["observations"][-1]["scope"]=scope(run="R2")
        self.assertEqual(result(d)["levels"]["stable"]["status"],"passed")

    def test_expired_receiver_fails(self):
        d=good(); d["required"]=["stable"]; d["stability_cases"]=["next_turn"]
        d["observations"].append(fact("stable","lifecycle_observation",False,case="next_turn",scope=scope(run="R2")))
        self.assertFalse(result(d)["all_requested_checks_passed"])

    def test_quality_not_universal(self):
        self.assertEqual(result(good())["quality"],{})
        d=good(); d["quality"]={"focus_switches":{"max":0,"min_seconds":20}}
        self.assertFalse(result(d)["all_requested_checks_passed"])
        d["observations"].append(fact("quality","runtime_measurement",metric="focus_switches",value=28,duration_seconds=20))
        self.assertEqual(result(d)["quality"]["focus_switches"]["status"],"failed")
        d["observations"].append(fact("quality","runtime_measurement",metric="focus_switches",value=0,duration_seconds=20,id="good"))
        self.assertEqual(result(d)["quality"]["focus_switches"]["status"],"failed")

    def test_short_quality_sample(self):
        d=good(); d["quality"]={"visible_windows":{"max":0,"min_seconds":20}}
        d["observations"].append(fact("quality","runtime_measurement",metric="visible_windows",value=0,duration_seconds=1))
        self.assertEqual(result(d)["quality"]["visible_windows"]["status"],"unknown")

    def test_dependency_owner(self):
        d=good(); dep=good(); dep["id"]="transport"; dep["owner"]="API"; dep["observations"]=[]
        d["dependencies"]=[dep]; r=result(d)
        self.assertEqual(r["action"],"refer_dependency_owner")
        self.assertEqual(r["dependencies"]["transport"]["owner"],"API")
        self.assertFalse(r["all_requested_checks_passed"])

    def test_route_failure_can_consider_supported_native(self):
        d=good(); d["observations"][2]["passed"]=False
        d["routes"]=[route("external",supported=False),route("normal_ui"),route("forefront",authorization="unverified")]
        r=result(d); self.assertEqual(r["action"],"consider_alternative")
        self.assertEqual([x["id"] for x in r["routes"]["eligible"]],["normal_ui"])

    def test_reject_permission_bypass(self):
        d=good(); d["observations"][2]["passed"]=False
        d["routes"]=[route("takeover",preserves_owner=False)]
        self.assertEqual(result(d)["routes"]["eligible"],[])

    def test_real_boundary_stops_affected_scope_only(self):
        d=good()
        d["observations"][2]["passed"]=False
        d["boundary"]=dict(kind="authorization",verified=True,ref="native-denied",owner="CAD",scope=scope())
        r=result(d)
        self.assertEqual(r["action"],"report_actual_boundary")
        self.assertTrue(r["continue_independent_authorized_work"])
        self.assertFalse(r["authority_granted"])
        d["routes"]=[route("authorized_normal_ui")]
        self.assertEqual(result(d)["action"],"consider_alternative")

    def test_stale_boundary_is_not_proof(self):
        d=good()
        d["boundary"]=dict(kind="authorization",verified=True,ref="old",owner="CAD",scope=scope(run="R0"))
        with self.assertRaises(ValueError): result(d)

    def test_boundary_and_green_conflict(self):
        d=good()
        d["boundary"]=dict(kind="authorization",verified=True,ref="current",owner="CAD",scope=scope())
        self.assertEqual(result(d)["action"],"reconcile_evidence")

    def test_no_repeat_same_failed_condition(self):
        d=good(); d["routes"]=[route()]
        d["attempts"]=[dict(route="native",condition="C1",result="failed",ref="proof:1")]
        self.assertEqual(result(d)["routes"]["excluded"]["native"],"same_failed_condition")
        d["routes"][0]["condition"]="C2"; self.assertEqual(len(result(d)["routes"]["eligible"]),1)

    def test_unknown_not_blindly_retried(self):
        d=good(); d["routes"]=[route()]
        d["attempts"]=[dict(route="native",condition="C1",result="unknown",ref="proof:1",event_id="op1"),
                       dict(route="native",condition="C1",result="failed",ref="timeout")]
        self.assertEqual(result(d)["action"],"reconcile_unknown")
        d["attempts"].append(dict(route="native",condition="C1",result="resolved_not_written",source="native_readback",ref="proof:2",event_id="op1"))
        self.assertEqual(result(d)["action"],"verify_real_entry")
        self.assertEqual(len(result(d)["routes"]["eligible"]),1)

    def test_written_never_retry(self):
        d=good(); d["routes"]=[route()]
        d["attempts"]=[dict(route="native",condition="C1",result="unknown",ref="proof:1",event_id="op1"),
                       dict(route="native",condition="C1",result="resolved_written",source="native_readback",ref="proof:2",event_id="op1")]
        self.assertEqual(result(d)["routes"]["excluded"]["native"],"already_completed")

    def test_reconciliation_requires_matching_event_even_when_both_missing(self):
        d=good();d["observations"].pop();d["routes"]=[route()]
        unknown=dict(route="native",condition="C1",result="unknown",ref="lost")
        d["attempts"]=[unknown]
        self.assertEqual(result(d)["action"],"reconcile_unknown")
        d["attempts"].append(dict(unknown,result="resolved_not_written",source="native_readback",ref="unbound"))
        r=result(d)
        self.assertEqual(r["action"],"reconcile_unknown")
        self.assertFalse(r["routes"]["eligible"])
        d["attempts"][-1]["event_id"]="guessed"
        with self.assertRaises(ValueError):result(d)

    def test_late_success_is_preserved_in_either_order(self):
        d=good();d["observations"][2]["passed"]=False;d["routes"]=[route()]
        unknown=dict(route="native",condition="C1",result="unknown",ref="ticket",event_id="new")
        done=dict(unknown,result="succeeded",event_id="earlier")
        no=dict(unknown,result="resolved_not_written",source="native_readback",ref="readback")
        for order in ([done,unknown,no],[unknown,done,no],[unknown,no,done]):
            d["attempts"]=order
            self.assertEqual(result(d)["action"],"verify_existing_effect")
            self.assertFalse(result(d)["routes"]["eligible"])
        d["attempts"]=[unknown,dict(unknown,event_id="another"),no]
        self.assertEqual(result(d)["action"],"reconcile_unknown")
        d["attempts"]=[unknown,no,dict(done,event_id="new")]
        with self.assertRaises(ValueError):result(d)

    def test_later_unknown_after_success_blocks_alternatives(self):
        d=good();d["observations"].pop();d["routes"]=[route()]
        d["attempts"]=[dict(route="native",condition="C1",result="succeeded",ref="prior"),
                       dict(route="native",condition="C1",result="unknown",ref="later",event_id="new")]
        r=result(d)
        self.assertEqual(r["action"],"reconcile_unknown")
        self.assertFalse(r["routes"]["eligible"])

    def test_native_reconciliation_replay_is_idempotent(self):
        d=good();d["observations"].pop();d["routes"]=[route()]
        unknown=dict(route="native",condition="C1",result="unknown",ref="lost",event_id="one")
        settled=dict(unknown,result="resolved_written",source="native_readback",ref="readback")
        d["attempts"]=[unknown,settled,unknown,settled]
        self.assertEqual(result(d)["action"],"verify_existing_effect")
        d["attempts"].append(dict(settled,result="resolved_not_written"))
        with self.assertRaises(ValueError):result(d)

    def test_replay_on_observation_scope_is_not_live(self):
        d=good()
        d["mode"]="observed"
        for x in d["observations"]:
            x.update(mode="observed",ref="native:case",selected_entry_sha256=d["target"]["entry_sha256"])
            x["scope"]["sample_type"]="  Replay "
        self.assertFalse(result(d)["ready_for_original_review"])

    def test_exact_duplicate_observation_is_not_read_twice(self):
        from unittest.mock import patch
        from review_readiness import validate_observations
        d=good();duplicate=d["observations"][0]
        self.assertEqual(len(validate_observations(d["observations"]+[duplicate])),5)
        with patch("review_readiness.reference",wraps=__import__("review_readiness").reference) as lookup:
            d["observations"].append(duplicate);result(d)
            self.assertEqual(lookup.call_count,5)
        bad=dict(duplicate,passed=1)
        with self.assertRaises(ValueError):validate_observations([duplicate,bad])
        d["observations"]=[dict(duplicate,value=1),dict(duplicate,value=True)]
        with self.assertRaises(ValueError):validate_observations(d["observations"])

    def test_nonlive_labels_cannot_be_relabelled_observed(self):
        d=good();d["mode"]="observed"
        for row in d["observations"]:row["mode"]="observed";row["ref"]="native:example"
        d["observations"][1]["selected_entry_sha256"]=d["target"]["entry_sha256"]
        for label in ("Synthetic"," REPLAY ","Simulation","MOCK"):
            d["target"]["sample_type"]=label
            with self.assertRaises(ValueError):result(d)
        d["target"].pop("sample_type")
        d["observations"][-1]["sample_type"]="Synthetic"
        self.assertFalse(result(d)["ready_for_original_review"])

    def test_same_file_pin_read_once_per_assessment(self):
        import hashlib,tempfile
        from unittest.mock import patch
        from pathlib import Path
        import review_cycle
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);f=root/"proof.json";f.write_bytes(b"proof")
            pin=dict(path=f.name,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
            d=good();d["detail"]=True
            for row in d["observations"]:row["pin"]=pin
            with patch("review_cycle.matches",wraps=review_cycle.matches) as check:
                self.assertTrue(review({"capability_review":d},root)["all_requested_checks_passed"])
                self.assertEqual(check.call_count,1)
            f.write_bytes(b"modified")
            self.assertFalse(review({"capability_review":d},root)["all_requested_checks_passed"])

    def test_hold_requires_no_payload(self):
        for s in ["paused","cancelled","pending","in_flight"]:
            self.assertEqual(result({"state":s})["action"],"hold")

    def test_pin(self):
        d=good()
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"evidence.txt"; p.write_bytes(b"abc")
            d["observations"][0]["pin"]={"path":"evidence.txt","sha256":hashlib.sha256(b"abc").hexdigest()}
            self.assertTrue(review({"capability_review":d},Path(t))["all_requested_checks_passed"])
            p.write_bytes(b"altered")
            self.assertFalse(review({"capability_review":d},Path(t))["all_requested_checks_passed"])

    def test_compact_detail_decision_parity(self):
        for mask in itertools.product([False,True],repeat=5):
            d=good()
            d["observations"]=[r for r,v in zip(d["observations"],mask) if v]
            full=result(d); compact=review({"capability_review":d})
            for k in ["action","all_requested_checks_passed","ready_for_original_review",
                      "authority_granted","quality_gaps","gaps"]:
                self.assertEqual(full[k],compact[k])
            self.assertEqual(compact["levels"],{k:full["levels"][k]["status"] for k in full["required"]})
            self.assertLess(len(json.dumps(compact)),len(json.dumps(full)))

    def test_compact_has_dependency_owner(self):
        d=good()
        dep=good();dep["id"]="api";dep["owner"]="API";dep["observations"]=[]
        d["dependencies"]=[dep]
        r=review({"capability_review":d})
        self.assertEqual(r["dependency_gaps"]["api"]["owner"],"API")

    def test_all_combinations_fail_closed(self):
        # Exhaustive independent availability masks, not random success assertions.
        for mask in itertools.product([False,True],repeat=5):
            d=good(); d["observations"]=[r for r,v in zip(d["observations"],mask) if v]
            self.assertEqual(result(d)["all_requested_checks_passed"],all(mask),mask)

    def test_permutation_invariance(self):
        d=good(); base=result(d)["levels"]
        for rows in itertools.permutations(d["observations"]):
            other=dict(d,observations=list(rows))
            self.assertEqual(result(other)["levels"],base)

    def test_cli_entry_and_invalid(self):
        p=Path(__file__).with_name("review_cycle.py")
        for obj,rc in [({"capability_review":good()},0),({"capability_review":good(),"task":{}},2)]:
            proc=subprocess.run([sys.executable,"-B",str(p)],input=json.dumps(obj).encode(),capture_output=True)
            self.assertEqual(proc.returncode,rc); self.assertFalse(json.loads(proc.stdout)["authority_granted"])


class TriggerTests(unittest.TestCase):
    def trigger(self, **kw):
        d=dict(current=scope(),previous=scope(),events=["normal_result"])
        return review({"capability_trigger":dict(d,**kw)})
    def test_no_drift_no_new_scan(self):
        self.assertEqual(self.trigger()["action"],"use_existing_review")

    def test_environment_changes_only_affected(self):
        r=self.trigger(current=scope(environment_revision="E2"))
        self.assertEqual(r["invalidated"],["adapted","invoked","achieved","stable"])

    def test_new_run_does_not_repeat_scan(self):
        self.assertEqual(self.trigger(current=scope(run="R2"))["invalidated"],["invoked","achieved"])

    def test_permission_event_same_version(self):
        self.assertEqual(self.trigger(events=["permission_changed"])["invalidated"],["adapted","invoked","achieved","stable"])

    def test_quality_event_without_full_scan(self):
        r=self.trigger(events=["quality_anomaly"])
        self.assertEqual(r["invalidated"],[])
        self.assertEqual(r["checks"],["quality"])

    def test_discover_missing_identity(self):
        self.assertEqual(self.trigger(current={})["action"],"discover_identity")
        self.assertEqual(self.trigger(state="paused",current={})["action"],"hold")

    def test_observed_vs_synthetic_vs_historical(self):
        for mode in ("observed","synthetic","historical"):
            d=good()
            d["mode"]=mode
            for row in d["observations"]:
                row["mode"]=mode
                if mode=="observed":
                    row["ref"]="native:"+row["id"]
                    if row["stage"]=="identified":row["selected_entry_sha256"]=d["target"]["entry_sha256"]
            r=result(d)
            self.assertEqual(r["ready_for_original_review"],mode=="observed")
            self.assertFalse(r["business_accepted"])

    def test_negative_quality_not_green(self):
        d=good(); d["quality"]={"visible":{"max":0,"min_seconds":20}}
        d["observations"].append(fact("quality","runtime_measurement",metric="visible",value=-1,duration_seconds=20))
        self.assertEqual(result(d)["quality"]["visible"]["status"],"unknown")

    def test_no_stable_from_wrong_environment(self):
        d=good(); d["required"]=["stable"]; d["stability_cases"]=["restart"]
        d["observations"].append(fact("stable","lifecycle_observation",case="restart",scope=scope(run="R2",environment_revision="E0")))
        self.assertFalse(result(d)["all_requested_checks_passed"])

class IntegrationCases(unittest.TestCase):
    def test_new_failure_overrides_prior_pass_even_on_dependency(self):
        d=good();dep=dict(good(),id="test",trigger=dict(previous=scope(),events=["repeated_failure"]))
        d["dependencies"]=[dep]
        self.assertEqual(result(d)["action"],"refer_dependency_owner")
        dep["trigger"]["events"]=["permission_changed"]
        self.assertFalse(result(d)["all_requested_checks_passed"])
        dep.pop("trigger")
        dep["attempts"]=[dict(route="original",condition="old",result="unknown",ref="original")]
        self.assertFalse(result(d)["all_requested_checks_passed"])

    def test_incomplete_readiness_cannot_recommend_faster_method(self):
        from test_review_cycle import sample
        d=sample()
        d["task"]["capability_review"]=dict(good(),observations=[])
        r=review(d)
        self.assertNotIn("comparison",r)
        self.assertEqual(r["action"],"collect_minimum_missing_evidence")
        d["after"]["correct"]=False
        self.assertEqual(review(d)["action"],"repair")

    def test_independent_run_must_stay_independent(self):
        trigger=dict(previous=scope(),current=scope(run="R2"),stability_runs=["R2"])
        self.assertIn("stable",review(dict(capability_trigger=trigger))["invalidated"])
        trigger.pop("stability_runs")
        self.assertIn("recheck_independence",review(dict(capability_trigger=trigger))["checks"])

    def test_listing_and_relabelled_fixture_can_never_prove_selection(self):
        d=good();d["mode"]="observed"
        for row in d["observations"]:row["mode"]="observed"
        self.assertFalse(result(d)["ready_for_original_review"])
        for row in d["observations"]:row["ref"]="native:"+row["id"]
        self.assertEqual(result(d)["gaps"],[dict(stage="identified",status="unknown")])
        d["observations"][1]["selected_entry_sha256"]="f"*64
        self.assertFalse(result(d)["ready_for_original_review"])

    def test_hazard_in_first_second_not_erased_by_long_quiet_window(self):
        d=good();d["quality"]={"windows":{"max":0,"min_seconds":20}}
        for count,secs in ((1,1),(0,20)):
            d["observations"].append(fact("quality","runtime_measurement",metric="windows",
                id=str(secs),value=count,duration_seconds=secs))
        self.assertEqual(result(d)["quality"]["windows"]["status"],"failed")

    def test_actual_change_requires_new_scope(self):
        d=good();d["trigger"]=dict(previous=scope(),events=["permission_changed"])
        r=result(d)
        self.assertFalse(r["checks_passed"])
        self.assertEqual(r["levels"]["identified"]["status"],"passed")
        self.assertEqual(r["levels"]["invoked"]["status"],"unknown")
        d["trigger"]["events"]=["quality_anomaly"]
        self.assertFalse(result(d)["checks_passed"])

    def test_no_replay_via_alternate_after_write(self):
        d=good();d["observations"].pop()
        d["attempts"]=[dict(route="first",condition="C1",result="unknown",ref="t",event_id="a")]
        d["routes"]=[route("other")]
        self.assertEqual(result(d)["routes"]["eligible"],[])
        d["attempts"].append(dict(route="first",condition="C1",result="resolved_written",source="native_readback",event_id="wrong",ref="r"))
        with self.assertRaises(ValueError):result(d)
        d["attempts"][-1]["event_id"]="a"
        self.assertEqual(result(d)["action"],"verify_existing_effect")
        self.assertEqual(result(d)["routes"]["eligible"],[])

    def test_held_dependency_does_not_pass(self):
        d=good();d["dependencies"]=[dict(good(),id="api",state="paused")]
        self.assertFalse(result(d)["all_requested_checks_passed"])

    def test_observations_do_not_relax_task(self):
        from review_cycle import capability
        d=good();facts=d.pop("observations")
        self.assertTrue(capability(d,[dict(capability_observations=facts)])["all_requested_checks_passed"])
        with self.assertRaises(ValueError):capability(d,[dict(capability_review={})])

class EnvironmentTests(unittest.TestCase):
    def test_non_default_disk_and_duplicate_skill(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); p=root/"other_drive"/"CAD"/"fakecad.exe"; p.parent.mkdir(parents=True); p.write_bytes(b"not executable")
            roots=[root/"user",root/"project"]
            for i,r in enumerate(roots):
                (r/"demo").mkdir(parents=True); (r/"demo/SKILL.md").write_text(str(i))
            d={"skill":"demo","skill_roots":[{"path":str(r),"scope":s} for r,s in zip(roots,["user","project"])],
               "software":[{"id":"cad","executables":["fakecad.exe"],"display_terms":["CAD"],"paths":[]}]}
            report=inventory(d,lambda exe,terms:[(str(p),"registry_install_location")])
            self.assertEqual(report["skill_resolution"],"ambiguous_or_multiple_scopes")
            self.assertIsNone(report["actual_native_selection"])
            self.assertEqual(report["software"][0]["status"],"candidate_found")
            self.assertIsNone(report["software"][0]["installed"])

    def test_not_found_does_not_assert_uninstalled(self):
        r=inventory({"software":[{"id":"other","executables":["unused-unique-2930.exe"]}]},lambda *_:[])
        self.assertEqual(r["software"][0]["status"],"not_found_in_checked_sources")
        self.assertIsNone(r["software"][0]["installed"])

    def test_reject_traversal(self):
        with self.assertRaises(ValueError): inventory({"skill":"../private","skill_roots":[]})

    def test_inventory_cli(self):
        p=Path(__file__).with_name("review_environment.py")
        proc=subprocess.run([sys.executable,"-B",str(p)],input=b'{}',capture_output=True)
        self.assertEqual(proc.returncode,0); self.assertIsNone(json.loads(proc.stdout)["actual_native_selection"])


if __name__=="__main__":
    unittest.main()

