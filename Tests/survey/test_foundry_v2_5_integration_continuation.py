"""Foundry v2.5: review materiality, repository provenance and mainline continuity."""
import unittest
from copy import deepcopy

from harness.api import foundry_stack_convergence as convergence

SHA = "c" * 40


def record():
    return {
        "pr": 600, "predecessor_pr": None, "head": SHA, "base": "main",
        "expected_base": "main", "source_verified": True,
        "merged": False, "mergeable": True,
        "review": {"unresolved_findings": False, "approved_head": None,
                   "independent": False, "changes_requested": False},
        "tests": {"head_sha": SHA, "executed": True, "passed": True, "isolated": True},
        "authority": {"owner": "EndeavorEverlasting/SysAdminSuite",
                      "provider_verified_repository": "EndeavorEverlasting/SysAdminSuite",
                      "provider_identity_authenticated": True,
                      "allowed_action": "MERGE_MAIN", "scope_approved": True,
                      "risk": "ROUTINE", "standing_grant": True,
                      "review_fallback_qualified": True,
                      "trusted_main_policy_verified": True},
        "checks": {"required_provider_checks": True, "main_readback": False},
    }


class FoundryIntegrationAdmissionV25Tests(unittest.TestCase):
    def test_routine_deferred_review_is_qualified_not_approval(self):
        result = convergence.diagnose(record())
        self.assertEqual(result["state"], "READY_FOR_TRUSTED_PUBLISHER")
        self.assertEqual(result["review_disposition"], "REVIEW_DEFERRED_NOT_APPROVED")

    def test_no_untrusted_deferred_review_assertion(self):
        for key in ("review_fallback_qualified", "trusted_main_policy_verified", "standing_grant"):
            item = record()
            del item["authority"][key]
            with self.subTest(key=key):
                self.assertEqual(convergence.diagnose(item)["stage"], "REVIEW")

    def test_protected_governance_cannot_use_deferred_review(self):
        item = record()
        item["authority"].update(risk="PROTECTED", task_specific_grant=True)
        self.assertEqual(convergence.diagnose(item)["stage"], "REVIEW")
        item["review"].update(approved_head=SHA, independent=True)
        result = convergence.diagnose(item)
        self.assertEqual(result["review_disposition"], "APPROVED")

    def test_changes_requested_or_unresolved_finding_still_blocks(self):
        for field, section in (("changes_requested", "review"), ("unresolved_findings", "review")):
            item = record()
            item[section][field] = True
            with self.subTest(field=field):
                self.assertNotEqual(convergence.diagnose(item)["state"], "READY_FOR_TRUSTED_PUBLISHER")

    def test_foreign_repository_requires_authenticated_provenance(self):
        for key in ("provider_identity_authenticated", "provider_verified_repository"):
            item = record()
            del item["authority"][key]
            with self.subTest(key=key):
                self.assertEqual(convergence.diagnose(item)["stage"], "AUTHORITY")
        item = record()
        item["authority"]["provider_verified_repository"] = "Elsewhere/Forged"
        self.assertEqual(convergence.diagnose(item)["stage"], "AUTHORITY")

    def test_provider_checks_and_exact_head_tests_remain_gates(self):
        item = record()
        item["checks"]["required_provider_checks"] = None
        self.assertEqual(convergence.diagnose(item)["stage"], "PUBLISH")
        item = record()
        item["tests"]["head_sha"] = "d" * 40
        self.assertEqual(convergence.diagnose(item)["stage"], "TEST")

    def test_no_implicit_merge_without_trusted_publisher(self):
        self.assertEqual(convergence.walk([record()])["state"], "READY_FOR_TRUSTED_PUBLISHER")
        with self.assertRaisesRegex(convergence.StackError, "ADAPTER_REQUIRED"):
            convergence.walk([record()], execute=True)

    def test_rejected_base_drift_and_stacked_child(self):
        item = record()
        item["expected_base"] = "stale-parent"
        self.assertEqual(convergence.diagnose(item)["stage"], "SOURCE")
        item = record()
        item["base"] = item["expected_base"] = "feature/parent"
        self.assertEqual(convergence.diagnose(item)["reason"], "STACKED_CHILD_NOT_TARGETING_MAIN")

class FoundryContinuousWalkV25Tests(unittest.TestCase):
    def test_trusted_provider_continues_merges_and_retargets_without_reinvocation(self):
        parent = record()
        child = record()
        child.update(pr=601, head="d" * 40, predecessor_pr=600,
                     base="feature/parent", expected_base="feature/parent")
        child["tests"]["head_sha"] = child["head"]
        source = [parent, child]
        effects = []

        def publish(pr, sha):
            effects.append(("merge", pr, sha))
            item = next(r for r in source if r["pr"] == pr)
            item["merged"] = True
            item["checks"]["main_readback"] = True
            return {"merged": True}

        def observe(pr, sha):
            return {"provider_verified": True, "candidate_sha": sha,
                    "parent_accepted": True, "main_sha": "b" * 40}

        def retarget(pr, base):
            effects.append(("retarget", pr, base))
            item = next(r for r in source if r["pr"] == pr)
            item["base"] = item["expected_base"] = base
            # A trusted provider refresh has requalified this exact new base.
            item["checks"]["post_retarget_requalified"] = True

        result = convergence.converge_authorized_stack(
            source, execute=True, trusted_publisher=publish,
            authenticated_readback=observe,
            refresh_records=lambda: deepcopy(source), trusted_retarget=retarget)
        self.assertEqual(result["state"], "ALL_PRS_MERGED_MAIN_READBACK")
        self.assertTrue(result["effect_performed"])
        self.assertEqual(result["effects_in_invocation"], 3)
        self.assertEqual([x[0] for x in effects], ["merge", "retarget", "merge"])
        self.assertEqual([x[1] for x in effects], [600, 601, 601])

    def test_refresh_must_verify_merge_before_any_second_effect(self):
        item = record()
        calls = []
        result = convergence.converge_authorized_stack(
            [item], execute=True,
            trusted_publisher=lambda pr, sha: calls.append((pr, sha)) or {"merged": True},
            authenticated_readback=lambda pr, sha: {
                "provider_verified": True, "candidate_sha": sha,
                "parent_accepted": True, "main_sha": "b" * 40},
            refresh_records=lambda: [deepcopy(item)])
        self.assertEqual(result["state"], "EFFECT_UNKNOWN")
        self.assertEqual(calls, [(600, SHA)])

    def test_refresh_adapter_is_mandatory_for_continuous_effects(self):
        with self.assertRaisesRegex(convergence.StackError, "REFRESH"):
            convergence.converge_authorized_stack(
                [record()], execute=True, trusted_publisher=lambda *_: None,
                authenticated_readback=lambda *_: None)

    def test_retarget_before_review_on_obsolete_base(self):
        item = record()
        item["authority"].update(risk="PROTECTED", task_specific_grant=True)
        item["base"] = item["expected_base"] = "feature/predecessor"
        self.assertEqual(convergence.diagnose(item)["reason"],
                         "STACKED_CHILD_NOT_TARGETING_MAIN")
        # After retarget, protected approval is again a real gate.
        item["base"] = item["expected_base"] = "main"
        self.assertEqual(convergence.diagnose(item)["stage"], "REVIEW")

    def test_retarget_requires_requalification_of_changed_comparison_base(self):
        item = record()
        item["base"] = item["expected_base"] = "feature/predecessor"
        def retarget(pr, base):
            item["base"] = item["expected_base"] = base
        report = convergence.converge_authorized_stack(
            [item], execute=True, trusted_publisher=lambda *_: None,
            authenticated_readback=lambda *_: None,
            trusted_retarget=retarget, refresh_records=lambda: [deepcopy(item)])
        self.assertEqual(report["reason"], "POST_RETARGET_REQUALIFICATION_REQUIRED")
        self.assertEqual(report["next_action"], "RECHECK_CURRENT_BASE_TESTS_AND_REVIEW")

    def test_unverifiable_retarget_never_retries(self):
        item = record()
        item["base"] = item["expected_base"] = "feature/predecessor"
        called = []
        result = convergence.converge_authorized_stack(
            [item], execute=True, trusted_publisher=lambda *_: None,
            authenticated_readback=lambda *_: None,
            trusted_retarget=lambda pr, base: called.append(pr),
            refresh_records=lambda: [deepcopy(item)])
        self.assertEqual(result["state"], "EFFECT_UNKNOWN")
        self.assertEqual(called, [600])


if __name__ == "__main__":
    unittest.main()
