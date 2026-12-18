"""Foundry v2.3 merge-convergence ontology and effect-boundary canaries."""
from copy import deepcopy
import unittest
from harness.api import foundry_stack_convergence as c

SHA = "a" * 40
NEXT = "b" * 40


def item(pr=953, sha=SHA, *, merged=False, predecessor=None):
    return {
        "pr":pr, "predecessor_pr":predecessor, "head":sha, "base":"main", "expected_base":"main",
        "source_verified":True, "merged":merged, "mergeable":True,
        "review":{"unresolved_findings":False, "approved_head":sha,
                  "independent":True, "changes_requested":False},
        "tests":{"head_sha":sha, "executed":True, "passed":True, "isolated":True},
        "authority":{"owner":"EndeavorEverlasting/Moonwake",
                     "allowed_action":"MERGE_MAIN", "scope_approved":True,
                     "risk":"PROTECTED", "task_specific_grant":True},
        "checks":{"required_provider_checks":True,"main_readback":merged},
    }


class FoundryMergeWalkerTests(unittest.TestCase):
    def test_ready_without_execute_never_calls_publisher(self):
        ready=c.walk([item()])
        self.assertEqual(ready["state"],"READY_FOR_TRUSTED_PUBLISHER")
        self.assertFalse(ready["effect_performed"])
        self.assertEqual(ready["stage"],"PUBLISH")

    def test_unresolved_reviews_take_priority_over_mergeable(self):
        record=item()
        record["review"]["unresolved_findings"]=True
        report=c.walk([record])
        self.assertEqual(report["stage"],"REPAIR")
        self.assertEqual(report["next_action"],"REPAIR_FINDINGS_RETEST_REVIEW")

    def test_zero_step_ci_is_not_equivalent_to_isolated_execution(self):
        record=item()
        record["tests"]={"head_sha":SHA,"executed":False,"passed":True,"isolated":False}
        self.assertEqual(c.walk([record])["stage"],"TEST")
        record["tests"]["executed"]=True
        record["tests"]["isolated"]=True
        record["tests"]["head_sha"]=NEXT
        self.assertEqual(c.walk([record])["stage"],"TEST")

    def test_commented_review_never_becomes_approved(self):
        record=item()
        record["review"]["approved_head"]=None
        self.assertEqual(c.walk([record])["stage"],"REVIEW")

    def test_protected_merge_without_task_grant_blocks(self):
        record=item()
        record["authority"].pop("task_specific_grant")
        self.assertEqual(c.walk([record])["stage"],"AUTHORITY")
        record["authority"]["task_specific_grant"]=True
        self.assertEqual(c.walk([record])["stage"],"PUBLISH")

    def test_unverified_required_provider_checks_are_not_ignored(self):
        record=item()
        record["checks"]["required_provider_checks"]=None
        self.assertEqual(c.walk([record])["reason"],"PROVIDER_REQUIRED_CHECKS_UNVERIFIED")

    def test_stacked_child_must_retarget_main_after_predecessor(self):
        child=item(977,NEXT,predecessor=953)
        child["base"]="feat/foundry-v1-1"
        child["expected_base"]="feat/foundry-v1-1"
        ready=c.walk([item(953,merged=True),child])
        self.assertEqual(ready["reason"],"STACKED_CHILD_NOT_TARGETING_MAIN")
        self.assertEqual(ready["next_action"],
                         "RETARGET_CHILD_TO_MAIN_REQUALIFY_HEAD_AND_REVIEWS")
        self.assertFalse(ready["effect_performed"])

    def test_mergeable_false_cannot_publish(self):
        record=item()
        record["mergeable"]=False
        self.assertEqual(c.walk([record])["reason"],"PR_NOT_MERGEABLE")

    def test_stale_base_or_unverified_source_never_publishes(self):
        for field,value in [("base","feature"),("source_verified",False)]:
            record=item()
            record[field]=value
            with self.subTest(field=field):
                self.assertEqual(c.walk([record])["stage"],"SOURCE")

    def test_predecessor_first_even_when_child_looks_ready(self):
        first=item(953);first["review"]["unresolved_findings"]=True
        child=item(977,NEXT,predecessor=953);child["base"]="feat/v1";child["expected_base"]="feat/v1"
        report=c.walk([first,child])
        self.assertEqual(report["current_pr"],953)
        self.assertEqual(report["stage"],"REPAIR")

    def test_prior_merge_requires_main_readback_before_child(self):
        first=item(953,merged=True)
        first["checks"]["main_readback"]=False
        child=item(977,NEXT,predecessor=953)
        report=c.walk([first,child])
        self.assertEqual(report["stage"],"READBACK")
        self.assertEqual(report["state"],"HOLD")

    def test_authorized_trusted_merge_requires_independent_readback(self):
        calls=[]
        def publish(pr,sha):
            calls.append(("publish",pr,sha))
            return {"merged":True}
        def observe(pr,sha):
            calls.append(("observe",pr,sha))
            return {"provider_verified":True,"candidate_sha":sha,
                    "parent_accepted":True,"main_sha":NEXT}
        verdict=c.walk([item()],execute=True,trusted_publisher=publish,
                       authenticated_readback=observe)
        self.assertEqual(verdict["state"],"MERGED_MAIN_READBACK")
        self.assertEqual(calls,[("publish",953,SHA),("observe",953,SHA)])

    def test_unknown_effect_does_not_replay_merge(self):
        calls=[]
        result=c.walk([item()],execute=True,
                      trusted_publisher=lambda pr,sha: calls.append((pr,sha)) or {"merged":True},
                      authenticated_readback=lambda pr,sha: {"provider_verified":False})
        self.assertEqual(result["state"],"EFFECT_UNKNOWN")
        self.assertEqual(result["next_action"],"READ_PROVIDER_BEFORE_ANY_RETRY")
        self.assertEqual(calls,[(953,SHA)])

    def test_timeout_after_merge_reconciles_successful_provider_main(self):
        read_calls=[]
        def publisher(_number,_sha):
            raise TimeoutError("publisher response lost after successful PUT")
        def readback(number,sha):
            read_calls.append((number,sha))
            return {"provider_verified":True,"candidate_sha":sha,
                    "parent_accepted":True,"main_sha":NEXT}
        result=c.walk([item()],execute=True,trusted_publisher=publisher,
                      authenticated_readback=readback)
        self.assertEqual(result["state"],"MERGED_MAIN_READBACK")
        self.assertEqual(read_calls,[(953,SHA)])

    def test_publisher_and_readback_errors_yield_unknown_effect(self):
        for fail_at in ("publisher","readback"):
            read_calls=[]
            def publisher(_number,_sha):
                if fail_at=="publisher":
                    raise OSError("response missing")
                return {"merged":True}
            def readback(number,sha):
                read_calls.append((number,sha))
                raise TimeoutError("provider GET unavailable")
            with self.subTest(fail_at=fail_at):
                result=c.walk([item()],execute=True,trusted_publisher=publisher,
                              authenticated_readback=readback)
                self.assertEqual(result["state"],"EFFECT_UNKNOWN")
                self.assertEqual(result["next_action"],"READ_PROVIDER_BEFORE_ANY_RETRY")
                self.assertEqual(read_calls,[(953,SHA)])

    def test_no_callbacks_no_effect(self):
        with self.assertRaisesRegex(c.StackError,"ADAPTER_REQUIRED"):
            c.walk([item()],execute=True)

    def test_complete_stack_is_not_native_certification(self):
        report=c.walk([item(953,merged=True),item(977,NEXT,merged=True,predecessor=953)])
        self.assertEqual(report["state"],"ALL_PRS_MERGED_MAIN_READBACK")
        self.assertEqual(report["next_action"],"CERTIFY_NATIVE_ACTIVATION_SEPARATELY")

    def test_omitted_or_swapped_predecessor_cannot_approve_merge(self):
        parent=item(953,merged=True)
        unlinked=item(977,NEXT)
        with self.assertRaisesRegex(c.StackError,"INVALID_ORDERED"):
            c.walk([parent,unlinked])
        linked=item(977,NEXT,predecessor=953)
        with self.assertRaisesRegex(c.StackError,"INVALID_ORDERED"):
            c.walk([linked,parent])

    def test_malformed_or_duplicate_records_rejected(self):
        for malformed in ([],[item(),item()],[{"merged":True}],
                          [{**item(),"extra_authority":True}]):
            with self.subTest(malformed=repr(malformed)[:80]):
                with self.assertRaises(c.StackError):
                    c.walk(malformed)


if __name__=="__main__":
    unittest.main()
