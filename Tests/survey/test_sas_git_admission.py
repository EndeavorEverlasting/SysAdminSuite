#!/usr/bin/env python3
"""Portable regression tests for source-only Git admission governance."""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "harness/api/sas_git_admission.py"
spec = importlib.util.spec_from_file_location("sas_git_admission", SCRIPT)
module = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(module)
SHA_A = "a" * 40
SHA_B = "b" * 40


def fixture(action="merge"):
    return {
        "schema_version": module.VERSION,
        "action": action,
        "repository": "EndeavorEverlasting/SysAdminSuite",
        "scope": {
            "branch_owned": True,
            "changes_in_scope": True,
            "no_private_or_secret_material": True,
            "no_unrelated_work_overwritten": True,
        },
        "authority": {
            "git_write_granted": True, "force_push": False,
            "live_target_mutation": False, "merge_granted": True,
            "protected_change": False, "separate_operator_approval": False,
        },
        "git": {
            "head_sha": SHA_A, "base_sha": SHA_B,
            "head_refreshed": True, "base_refreshed": True,
            "mergeable": True, "draft": False,
        },
        "verification": {
            "provider_observed": True, "dependencies_satisfied": True,
            "scope_reviewed": True,
            "checks": [{"name": "contracts", "required": True,
                        "head_sha": SHA_A, "conclusion": "success"}],
            "e2e": {"applicable": False, "reason": "docs-only, no runtime boundary"},
            "review": {"author": "agent-a", "reviewer": "agent-b",
                       "independent": True, "approved": True, "head_sha": SHA_A},
        },
    }


class AdmissionTests(unittest.TestCase):
    def test_ready_merge_does_not_execute(self):
        result = module.assess(fixture())
        self.assertEqual(result["decision"], "MERGE_ELIGIBLE")
        self.assertFalse(result["execution_performed"])
        self.assertTrue(result["evidence_is_caller_reported"])

    def test_default_commit_and_push_do_not_require_pr(self):
        for action in ("commit", "push"):
            with self.subTest(action=action):
                x = fixture(action)
                x.pop("git")
                x.pop("verification")
                self.assertEqual(module.assess(x)["decision"], "GIT_WRITE_ELIGIBLE")

    def test_missing_authority_blocks(self):
        x = fixture("push")
        x["authority"]["git_write_granted"] = False
        self.assertIn("GIT_WRITE_NOT_AUTHORIZED", module.assess(x)["reasons"])

    def test_scope_and_unrelated_dirty_work_block(self):
        x = fixture()
        x["scope"]["changes_in_scope"] = False
        x["scope"]["no_unrelated_work_overwritten"] = False
        self.assertIn("SCOPE_NOT_PROVED", module.assess(x)["reasons"])
        self.assertIn("WORK_PRESERVATION_NOT_PROVED", module.assess(x)["reasons"])

    def test_force_push_and_live_target_mutation_do_not_inherit_git_grant(self):
        x = fixture("commit")
        x["authority"]["force_push"] = True
        x["authority"]["live_target_mutation"] = True
        self.assertEqual(module.assess(x)["decision"], "HOLD")

    def test_self_review_blocked(self):
        x = fixture()
        x["verification"]["review"]["reviewer"] = "agent-a"
        self.assertIn("INDEPENDENT_REVIEW_UNPROVED", module.assess(x)["reasons"])

    def test_stale_ci_blocks(self):
        x = fixture()
        x["verification"]["checks"][0]["head_sha"] = SHA_B
        self.assertIn("STALE_CHECK", module.assess(x)["reasons"])

    def test_missing_checks_not_implicitly_green(self):
        x = fixture()
        x["verification"]["checks"] = []
        self.assertIn("CHECKS_MISSING", module.assess(x)["reasons"])

    def test_optional_green_checks_are_accepted_with_required_green(self):
        x = fixture()
        x["verification"]["checks"].append(
            {"name": "informational", "required": False,
             "head_sha": SHA_A, "conclusion": "success"})
        self.assertEqual(module.assess(x)["decision"], "MERGE_ELIGIBLE")

    def test_optional_failing_check_requires_diagnosis(self):
        x = fixture()
        x["verification"]["checks"].append(
            {"name": "additional", "required": False,
             "head_sha": SHA_A, "conclusion": "failure"})
        self.assertIn("CHECK_NOT_GREEN", module.assess(x)["reasons"])

    def test_only_optional_checks_cannot_satisfy_required_floor(self):
        x = fixture()
        x["verification"]["checks"][0]["required"] = False
        self.assertIn("REQUIRED_CHECK_NOT_PROVED", module.assess(x)["reasons"])

    def test_invalid_check_names_fail_closed(self):
        for name in ({"bad": True}, True, " ", ""):
            with self.subTest(name=name):
                x = fixture()
                x["verification"]["checks"][0]["name"] = name
                self.assertIn("INVALID_CHECK", module.assess(x)["reasons"])

    def test_e2e_required_for_runtime_change(self):
        x = fixture()
        x["verification"]["e2e"] = {"applicable": True, "passed": False, "head_sha": SHA_A}
        self.assertIn("E2E_NOT_PROVED_ON_HEAD", module.assess(x)["reasons"])

    def test_e2e_exception_requires_reason(self):
        x = fixture()
        x["verification"]["e2e"] = {"applicable": False}
        self.assertIn("E2E_NOT_APPLICABLE_REASON_MISSING", module.assess(x)["reasons"])

    def test_protected_change_requires_specific_operator_approval(self):
        x = fixture()
        x["authority"]["protected_change"] = True
        self.assertIn("PROTECTED_CHANGE_REQUIRES_APPROVAL", module.assess(x)["reasons"])
        x["authority"]["separate_operator_approval"] = True
        self.assertEqual(module.assess(x)["decision"], "MERGE_ELIGIBLE")

    def test_missing_provider_proof_blocks(self):
        x = fixture()
        x["verification"]["provider_observed"] = False
        self.assertIn("PROVIDER_EVIDENCE_UNPROVED", module.assess(x)["reasons"])

    def test_draft_or_not_mergeable_blocks(self):
        x = fixture()
        x["git"]["draft"] = True
        x["git"]["mergeable"] = False
        self.assertEqual(module.assess(x)["decision"], "HOLD")

    def test_case_insensitive_self_review_blocks(self):
        x = fixture()
        x["verification"]["review"]["reviewer"] = "AGENT-A"
        self.assertIn("INDEPENDENT_REVIEW_UNPROVED", module.assess(x)["reasons"])

    def test_blank_and_padded_review_identifiers_fail_closed(self):
        for author, reviewer in ((" ", "\\t"), ("agent-a", " AGENT-A ")):
            with self.subTest(author=author, reviewer=reviewer):
                x = fixture()
                x["verification"]["review"]["author"] = author
                x["verification"]["review"]["reviewer"] = reviewer
                self.assertIn("INDEPENDENT_REVIEW_UNPROVED", module.assess(x)["reasons"])

    def test_non_string_action_fails_closed(self):
        x = fixture()
        x["action"] = ["merge"]
        self.assertIn("UNKNOWN_ACTION", module.assess(x)["reasons"])

    def test_bad_envelope_blocks(self):
        self.assertEqual(module.assess([])["decision"], "HOLD")
        x = fixture()
        del x["scope"]
        self.assertEqual(module.assess(x)["decision"], "HOLD")

    def test_cli_has_no_side_effects_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "evidence.json"
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), "--input", str(path)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["decision"], "MERGE_ELIGIBLE")
            for action in (["merge"], {"kind": "merge"}):
                with self.subTest(action=action):
                    invalid = fixture()
                    invalid["action"] = action
                    path.write_text(json.dumps(invalid), encoding="utf-8")
                    denied = subprocess.run([sys.executable, str(SCRIPT), "--input", str(path)],
                                            capture_output=True, text=True, check=False)
                    self.assertEqual(denied.returncode, 2, denied.stderr)
                    payload = json.loads(denied.stdout)
                    self.assertEqual(payload["decision"], "HOLD")
                    self.assertIn("UNKNOWN_ACTION", payload["reasons"])
            for name in ({"invalid": True}, " ", True):
                with self.subTest(check_name=name):
                    invalid = fixture()
                    invalid["verification"]["checks"][0]["name"] = name
                    path.write_text(json.dumps(invalid), encoding="utf-8")
                    denied = subprocess.run([sys.executable, str(SCRIPT), "--input", str(path)],
                                            capture_output=True, text=True, check=False)
                    self.assertEqual(denied.returncode, 2, denied.stderr)
                    self.assertIn("INVALID_CHECK", json.loads(denied.stdout)["reasons"])
            path.write_text("[" * 1800 + "0" + "]" * 1800, encoding="utf-8")
            too_deep = subprocess.run([sys.executable, str(SCRIPT), "--input", str(path)],
                                      capture_output=True, text=True, check=False)
            self.assertEqual(too_deep.returncode, 2, too_deep.stderr)
            self.assertEqual(json.loads(too_deep.stdout)["decision"], "HOLD")
            path.write_text("{invalid", encoding="utf-8")
            rejected = subprocess.run([sys.executable, str(SCRIPT), "--input", str(path)],
                                      capture_output=True, text=True, check=False)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(json.loads(rejected.stdout)["decision"], "HOLD")


if __name__ == "__main__":
    unittest.main()
