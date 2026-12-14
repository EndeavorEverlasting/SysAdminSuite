"""Cross-runtime Foundry governance admission and additive installer regression."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from harness.api.foundry_portable_governance import GovernanceError, inspect, stage, admit, POLICY_PATH, MARKER


class PortableGovernanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                        "commit", "--allow-empty", "-qm", "init"], check=True)
        subprocess.run(["git", "-C", str(self.root), "checkout", "-q", "-b", "feature/portable"], check=True)
        subprocess.run(["git", "-C", str(self.root), "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main"], check=True)
        (self.root / "AGENTS.md").write_text("# Existing rules\n\nProtect source code.\n")

    def test_origin_independence_for_unknown_cloud_chat_and_os(self):
        claims = {"task_authorized": True, "owned_branch": True}
        for runtime in ({"os": "Windows", "harness": "Codex", "environment": "host"},
                        {"os": "unknown", "harness": "future-harness", "environment": "cloud"},
                        {"os": "Android", "harness": "ChatGPT", "environment": "chat"},
                        {"os": "FreeBSD", "harness": "new", "environment": "CI"}):
            with self.subTest(runtime=runtime):
                result = admit("COMMIT", runtime, claims)
                self.assertTrue(result["runtime_eligible"])
                self.assertEqual(result["status"], "ADMIT_TO_OWNED_BRANCH_WORKFLOW")
                self.assertFalse(result["provider_permission_proved"])

    def test_restricted_worker_routes_not_host_denial(self):
        result = admit("MERGE_MAIN", {"os": "Linux", "environment": "ChatGPT cloud"},
                       {"task_authorized": True, "owned_branch": True,
                        "restricted_worker": True, "publisher_available": True})
        self.assertEqual(result["status"], "ROUTE_TO_TRUSTED_PUBLISHER")

    def test_provider_permission_is_never_inferred(self):
        claims = {"task_authorized": True, "owned_branch": True,
                  "publisher_available": True, "exact_head_tested": True,
                  "independent_review": True, "required_checks": True,
                  "provider_mergeable": True}
        for action in ("PUSH", "MERGE_MAIN"):
            result = admit(action, {"cloud": "any"}, claims)
            self.assertFalse(result["effect_performed"])
            self.assertFalse(result["provider_permission_proved"])
            self.assertIn("TRUSTED", result["status"])

    def test_protected_merge_requires_protected_grant(self):
        proof = {"task_authorized": True, "owned_branch": True, "publisher_available": True,
                 "exact_head_tested": True, "independent_review": True,
                 "required_checks": True, "provider_mergeable": True, "protected": True}
        self.assertEqual(admit("MERGE_MAIN", {"os": "Linux"}, proof)["reason"], "PROTECTED_GRANT_REQUIRED")
        proof["task_specific_grant"] = True
        self.assertEqual(admit("MERGE_MAIN", {"os": "Linux"}, proof)["status"],
                         "VERIFY_WITH_TRUSTED_MERGER")

    def test_bad_merge_claims_fail_closed(self):
        proof = {"task_authorized": True, "owned_branch": True, "publisher_available": True}
        self.assertEqual(admit("MERGE_MAIN", {"os": "Windows"}, proof)["status"], "HOLD")
        self.assertEqual(admit("PUSH", {"os": "Windows"}, {"task_authorized": False})["status"], "HOLD")

    def test_read_only_inspect_and_idempotent_stage(self):
        before = (self.root / "AGENTS.md").read_bytes()
        self.assertEqual(inspect(self.root)["status"], "STAGING_REQUIRED")
        self.assertEqual((self.root / "AGENTS.md").read_bytes(), before)
        result = stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(result["status"], "STAGED_LOCAL_ONLY")
        self.assertEqual(result["changed_paths"], [POLICY_PATH, "AGENTS.md"])
        self.assertTrue((self.root / "AGENTS.md").read_bytes().startswith(before))
        self.assertEqual((self.root / "AGENTS.md").read_text().count(MARKER), 2)
        self.assertTrue((self.root / POLICY_PATH).exists())
        self.assertEqual(inspect(self.root)["status"], "ALREADY_STAGED")
        self.assertEqual(stage(self.root, base_branch="main", authorized=True)["status"], "ALREADY_STAGED")

    def test_stage_requires_authority_and_feature_branch(self):
        with self.assertRaisesRegex(GovernanceError, "AUTHORITY"):
            stage(self.root, base_branch="main", authorized=False)
        subprocess.run(["git", "-C", str(self.root), "checkout", "-q", "main"], check=True)
        with self.assertRaisesRegex(GovernanceError, "NONDEFAULT"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_master_default_is_never_mutated_by_main_assumption(self):
        subprocess.run(["git", "-C", str(self.root), "branch", "master"], check=True)
        subprocess.run(["git", "-C", str(self.root), "update-ref", "refs/remotes/origin/master", "HEAD"], check=True)
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/master"], check=True)
        subprocess.run(["git", "-C", str(self.root), "checkout", "-q", "master"], check=True)
        with self.assertRaisesRegex(GovernanceError, "DEFAULT_BRANCH_MISMATCH"):
            stage(self.root, base_branch="main", authorized=True)
        with self.assertRaisesRegex(GovernanceError, "NONDEFAULT"):
            stage(self.root, base_branch="master", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_missing_origin_head_does_not_guess_a_default(self):
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref", "--delete", "refs/remotes/origin/HEAD"], check=True)
        with self.assertRaisesRegex(GovernanceError, "DEFAULT_BRANCH_NOT_OBSERVED"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_explicit_foundry_optout_is_respected(self):
        target = self.root / "AGENTS.md"
        original = "Foundry is opted out. Do not install Foundry governance or route work to an external publisher.\n"
        target.write_text(original)
        with self.assertRaisesRegex(GovernanceError, "PREEXISTING_GOVERNANCE_CONFLICT"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(target.read_text(), original)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_external_publisher_prohibition_is_respected(self):
        target = self.root / "AGENTS.md"
        target.write_text("Never route any work to external publisher.\n")
        with self.assertRaisesRegex(GovernanceError, "PREEXISTING_GOVERNANCE_CONFLICT"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_new_owner_optout_after_stage_is_detected(self):
        stage(self.root, base_branch="main", authorized=True)
        target = self.root / "AGENTS.md"
        target.write_text(target.read_text() + "Foundry is opted out; do not install Foundry governance.\n")
        with self.assertRaisesRegex(GovernanceError, "PREEXISTING_GOVERNANCE_CONFLICT"):
            inspect(self.root)

    def test_foundry_must_not_be_installed_is_owner_optout(self):
        p = self.root / "AGENTS.md"
        original = "Foundry must not be installed.\n"
        p.write_text(original)
        with self.assertRaisesRegex(GovernanceError, "PREEXISTING_GOVERNANCE_CONFLICT"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(p.read_text(), original)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_crlf_agents_prefix_is_byte_preserved_on_stage(self):
        p = self.root / "AGENTS.md"
        original = b"# Existing rules\r\n\r\nProtect source code.\r\n"
        p.write_bytes(original)
        result = stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(result["status"], "STAGED_LOCAL_ONLY")
        self.assertTrue(p.read_bytes().startswith(original))
        self.assertEqual(inspect(self.root)["status"], "ALREADY_STAGED")

    def test_dangling_origin_head_does_not_authorize_governance_write(self):
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref",
                        "refs/remotes/origin/HEAD", "refs/remotes/origin/missing"], check=True)
        with self.assertRaisesRegex(GovernanceError, "DEFAULT_BRANCH_REF_NOT_RESOLVED"):
            stage(self.root, base_branch="missing", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_existing_policy_preserved_without_overwrite(self):
        path = self.root / POLICY_PATH
        path.parent.mkdir(parents=True)
        path.write_text('{"custom":"stronger"}\n')
        with self.assertRaisesRegex(GovernanceError, "SEMANTIC_RECONCILIATION"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(json.loads(path.read_text()), {"custom": "stronger"})

    def test_symlink_and_foreign_directory_refused(self):
        foreign = self.root / "sub"
        foreign.mkdir()
        with self.assertRaisesRegex(GovernanceError, "EXACT_GIT_ROOT"):
            inspect(foreign)
        (self.root / "AGENTS.md").unlink()
        (self.root / "AGENTS.md").symlink_to(foreign, target_is_directory=True)
        with self.assertRaisesRegex(GovernanceError, "SYMLINKED"):
            stage(self.root, base_branch="main", authorized=True)

    def test_existing_marker_collision_does_not_overwrite(self):
        target = self.root / "AGENTS.md"
        target.write_text("old\n" + MARKER + "\ncollided\n" + MARKER + "\n")
        with self.assertRaisesRegex(GovernanceError, "REQUIRES_REVIEW"):
            stage(self.root, base_branch="main", authorized=True)
        self.assertEqual(target.read_text(), "old\n" + MARKER + "\ncollided\n" + MARKER + "\n")

    def test_original_empty_agents_can_be_created(self):
        (self.root / "AGENTS.md").unlink()
        self.assertEqual(stage(self.root, base_branch="main", authorized=True)["status"], "STAGED_LOCAL_ONLY")
        self.assertIn("cross-runtime", (self.root / "AGENTS.md").read_text())


if __name__ == "__main__":
    unittest.main()
