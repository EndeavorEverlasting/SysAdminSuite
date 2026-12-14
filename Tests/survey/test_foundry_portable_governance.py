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

    def test_windows_crlf_policy_and_agent_marker_survive_checkout(self):
        self.assertEqual(stage(self.root,base_branch="main",authorized=True)["status"],
                         "STAGED_LOCAL_ONLY")
        for relative in (POLICY_PATH,"AGENTS.md"):
            path=self.root / relative
            path.write_bytes(path.read_bytes().replace(b"\n",b"\r\n"))
        self.assertEqual(inspect(self.root)["status"],"ALREADY_STAGED")
        self.assertIn(b"\r\n",(self.root / POLICY_PATH).read_bytes())
        self.assertIn(b"\r\n",(self.root / "AGENTS.md").read_bytes())

    def test_dangling_origin_head_does_not_authorize_governance_write(self):
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref",
                        "refs/remotes/origin/HEAD", "refs/remotes/origin/missing"], check=True)
        with self.assertRaisesRegex(GovernanceError, "DEFAULT_BRANCH_REF_NOT_RESOLVED"):
            stage(self.root, base_branch="missing", authorized=True)
        self.assertFalse((self.root / POLICY_PATH).exists())

    def test_unborn_current_head_denies_policy_staging(self):
        subprocess.run(["git", "-C", str(self.root), "symbolic-ref",
                        "HEAD", "refs/heads/feature/unborn"], check=True)
        with self.assertRaisesRegex(GovernanceError, "WORKTREE_HEAD_NOT_A_COMMIT"):
            stage(self.root, base_branch="main", authorized=True)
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


class ProviderOnlyHarnessTests(unittest.TestCase):
    """A chat/cloud harness with a trusted provider tool needs no git clone."""
    def setUp(self):
        from harness.api.foundry_portable_governance import _provider_file
        import hashlib
        self.repo="EndeavorEverlasting/SysAdminSuite"
        self.branch="feature/cloud-governance"
        self.head="a"*40
        self.default="main"
        self.files={"AGENTS.md": "# Existing owner instructions\n"}
        self.snapshots={}
        self.read_refs=[]
        self.puts=[]
        self.counter=1

    def meta(self, repo, branch):
        assert (repo,branch)==(self.repo,self.branch)
        return {"repository":repo,"default_branch":self.default,"head_sha":self.head}

    def read(self,repo,ref,path):
        import hashlib
        assert repo==self.repo
        assert ref==self.head or ref in self.snapshots
        self.read_refs.append((ref,path))
        content=(self.files if ref==self.head else self.snapshots[ref]).get(path)
        if content is None: return None
        raw=content.encode('utf-8')
        oid=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\x00'+raw).hexdigest()
        return {"content":content,"sha":oid}

    def write(self,repo,branch,path,file_sha,expected_head,content):
        assert (repo,branch)==(self.repo,self.branch)
        assert expected_head==self.head
        current=self.read(repo,self.head,path)
        assert file_sha==(current['sha'] if current else None)
        self.snapshots[self.head]=dict(self.files)
        self.files[path]=content
        self.puts.append(path)
        self.head=f'{self.counter:040x}'
        self.counter+=1
        return {"commit_sha":self.head}

    def test_provider_only_cloud_stages_and_rechecks_without_checkout(self):
        from harness.api.foundry_portable_governance import stage_provider,inspect_provider,POLICY_PATH
        before=inspect_provider(self.repo,self.branch,read_branch=self.meta,read_file=self.read)
        self.assertEqual(before['status'],'STAGING_REQUIRED')
        result=stage_provider(self.repo,self.branch,authorized=True,
                              read_branch=self.meta,read_file=self.read,write_file=self.write)
        self.assertEqual(result['status'],'PROVIDER_STAGED_SOURCE_READBACK')
        self.assertEqual(self.puts,[POLICY_PATH,'AGENTS.md'])
        self.assertTrue(self.files['AGENTS.md'].startswith('# Existing owner instructions\n'))
        self.assertFalse(result['provider_authenticated'])
        self.assertFalse(result['provider_activated'])
        self.assertFalse(result['permission_granted'])
        again=stage_provider(self.repo,self.branch,authorized=True,
                             read_branch=self.meta,read_file=self.read,write_file=self.write)
        self.assertEqual(again['status'],'ALREADY_STAGED')
        self.assertEqual(len(self.puts),2)

    def test_provider_default_branch_or_unapproved_task_never_mutates(self):
        from harness.api.foundry_portable_governance import stage_provider,GovernanceError
        with self.assertRaisesRegex(GovernanceError,'AUTHORITY'):
            stage_provider(self.repo,self.branch,authorized=False,
                           read_branch=self.meta,read_file=self.read,write_file=self.write)
        self.default=self.branch
        with self.assertRaisesRegex(GovernanceError,'NONDEFAULT'):
            stage_provider(self.repo,self.branch,authorized=True,
                           read_branch=self.meta,read_file=self.read,write_file=self.write)
        self.assertEqual(self.puts,[])

    def test_provider_optout_blocks_automatic_staging(self):
        from harness.api.foundry_portable_governance import stage_provider,GovernanceError
        self.files['AGENTS.md']='Foundry must not be installed.\n'
        with self.assertRaisesRegex(GovernanceError,'PREEXISTING_GOVERNANCE_CONFLICT'):
            stage_provider(self.repo,self.branch,authorized=True,
                           read_branch=self.meta,read_file=self.read,write_file=self.write)
        self.assertEqual(self.puts,[])

    def test_provider_blob_spoof_blocks_staging(self):
        from harness.api.foundry_portable_governance import inspect_provider,GovernanceError
        def bad_read(repo,branch,path):
            value=self.read(repo,branch,path)
            return {**value,'sha':'f'*40} if value else None
        with self.assertRaisesRegex(GovernanceError,'BLOB_MISMATCH'):
            inspect_provider(self.repo,self.branch,read_branch=self.meta,read_file=bad_read)
        self.assertEqual(self.puts,[])

    def test_provider_snapshot_is_commit_pinned_and_rejects_midread_optout(self):
        from harness.api.foundry_portable_governance import inspect_provider,GovernanceError
        initial=self.head
        base=self.read
        def racing(repo,ref,path):
            value=base(repo,ref,path)
            if path=="AGENTS.md":
                self.snapshots[initial]=dict(self.files)
                self.files["AGENTS.md"]+="Foundry must not be installed.\n"
                self.head="b"*40
            return value
        with self.assertRaisesRegex(GovernanceError,"PROVIDER_SNAPSHOT_CHANGED"):
            inspect_provider(self.repo,self.branch,read_branch=self.meta,read_file=racing)
        self.assertTrue(self.read_refs)
        self.assertEqual(self.read_refs[0][0],initial)

    def test_provider_branch_becoming_default_during_stage_never_writes(self):
        from harness.api.foundry_portable_governance import stage_provider,GovernanceError
        observations=0
        def changing_default(repo,branch):
            nonlocal observations
            observations+=1
            if observations>=3:
                self.default=self.branch
            return self.meta(repo,branch)
        with self.assertRaisesRegex(GovernanceError,"BRANCH_BECAME_DEFAULT"):
            stage_provider(self.repo,self.branch,authorized=True,
                           read_branch=changing_default,read_file=self.read,
                           write_file=self.write)
        self.assertEqual(self.puts,[])

    def test_provider_crlf_policy_is_semantically_equal_and_unchanged(self):
        from harness.api.foundry_portable_governance import stage_provider,inspect_provider,POLICY_PATH
        stage_provider(self.repo,self.branch,authorized=True,
                       read_branch=self.meta,read_file=self.read,write_file=self.write)
        before=dict(self.files)
        self.files[POLICY_PATH]=self.files[POLICY_PATH].replace("\n","\r\n")
        self.files["AGENTS.md"]=self.files["AGENTS.md"].replace("\n","\r\n")
        state=inspect_provider(self.repo,self.branch,read_branch=self.meta,read_file=self.read)
        self.assertEqual(state["status"],"ALREADY_STAGED")
        self.assertEqual(self.files[POLICY_PATH],before[POLICY_PATH].replace("\n","\r\n"))
        self.assertEqual(len(self.puts),2)

    def test_provider_branch_race_aborts_before_source_writes(self):
        from harness.api.foundry_portable_governance import stage_provider,GovernanceError
        calls=0
        def moving(repo,branch):
            nonlocal calls
            calls+=1
            result=self.meta(repo,branch)
            if calls==2: result['head_sha']='b'*40
            return result
        with self.assertRaisesRegex(GovernanceError,'SNAPSHOT_CHANGED|HEAD_CHANGED'):
            stage_provider(self.repo,self.branch,authorized=True,
                           read_branch=moving,read_file=self.read,write_file=self.write)
        self.assertEqual(self.puts,[])


class FoundryV25ReviewPolicyTests(unittest.TestCase):
    def test_unprotected_trusted_policy_can_defer_without_fabricating_approval(self):
        proofs = {"task_authorized": True, "owned_branch": True,
                  "publisher_available": True, "exact_head_tested": True,
                  "required_checks": True, "provider_mergeable": True,
                  "protected": False, "independent_review": False,
                  "trusted_main_policy_verified": True,
                  "routine_fallback_qualified": True,
                  "changes_requested": False, "unresolved_review_findings": False}
        result = admit("MERGE_MAIN", {"harness": "ChatGPT-Web", "os": "Linux"}, proofs)
        self.assertEqual(result["status"], "VERIFY_WITH_TRUSTED_MERGER")
        self.assertEqual(result["review_disposition"], "REVIEW_DEFERRED_NOT_APPROVED")
        self.assertFalse(result["effect_performed"])
        self.assertFalse(result["provider_permission_proved"])

    def test_deferment_never_applies_to_protected_or_unverified_paths(self):
        proof = {"task_authorized": True, "owned_branch": True,
                 "publisher_available": True, "exact_head_tested": True,
                 "required_checks": True, "provider_mergeable": True,
                 "protected": False, "independent_review": False,
                 "trusted_main_policy_verified": True,
                 "routine_fallback_qualified": True,
                 "changes_requested": False, "unresolved_review_findings": False}
        for changed in (
            {"protected": True, "task_specific_grant": True},
            {"protected": None}, {"trusted_main_policy_verified": False},
            {"routine_fallback_qualified": False}, {"changes_requested": True},
            {"unresolved_review_findings": True}):
            candidate = dict(proof, **changed)
            with self.subTest(changed=changed):
                self.assertEqual(admit("MERGE_MAIN", {"os": "unknown"}, candidate)["status"], "HOLD")


if __name__ == "__main__":
    unittest.main()
