#!/usr/bin/env python3
"""Feature Atlas contract and adversarial source/platform evidence checks (#590)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api import sas_feature_atlas as atlas

SHA = "a" * 40
WRONG = "b" * 40
REF = "https://github.com/EndeavorEverlasting/SysAdminSuite/actions/runs/48559624185"


def sample(feature="windows.services-readonly", platform="github-windows-runner",
           **updates):
    item = {"feature_id": feature, "platform_id": platform,
            "stage": "NATIVE_TESTED", "source_sha": SHA,
            "evidence_ref": REF, "observed_at": "2026-12-10T13:45:08+00:00",
            "qualification": atlas.REPORT, "executed": True, "passed": True}
    item.update(updates)
    return item


class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.manifest = atlas.load_manifest()

    def test_manifest_has_issue_owned_native_platforms_and_inherited_source(self):
        result = atlas.project(self.manifest, source_sha=SHA)
        self.assertEqual(result["feature_count"], 6)
        self.assertEqual(result["source_revision"], SHA)
        self.assertFalse(result["source_merged_readback"])
        self.assertFalse(result["host_or_provider_authenticated_by_cli"])
        self.assertFalse(result["other_platforms_required_for_source_merge"])
        self.assertEqual({x["platform_id"] for x in result["coverage"]},
                         {"chatgpt-linux", "github-windows-runner", "local-windows-host"})
        self.assertEqual(next(x for x in result["features"] if x["id"] == "bluetooth.physical-audio")["acceptance"],
                         "PHYSICAL_AUDIO")

    def test_candidate_or_self_attested_proof_never_qualifies(self):
        view = atlas.project(self.manifest, [sample(qualification=atlas.TRUSTED)], source_sha=SHA)
        item = next(r for r in view["features"] if r["id"] == "windows.services-readonly")
        cell = next(c for c in item["platforms"] if c["platform_id"] == "github-windows-runner")
        self.assertEqual(cell["reported_stage"], "NATIVE_TESTED")
        self.assertIsNone(cell["effective_stage"])
        self.assertEqual(cell["evidence_admission"], "NOT_AUTHENTICATED")
        self.assertEqual(next(c for c in view["coverage"] if c["platform_id"] == "github-windows-runner")["qualified_cells"], 0)

    def test_trusted_exact_source_qualification_never_grants_merge_or_user_machine(self):
        view = atlas.project(self.manifest, [sample(qualification=atlas.TRUSTED)],
                             source_sha=SHA, trusted_verified_refs=frozenset({REF}))
        cell = next(c for r in view["features"] if r["id"] == "windows.services-readonly"
                    for c in r["platforms"] if c["platform_id"] == "github-windows-runner")
        self.assertEqual(cell["effective_stage"], "NATIVE_TESTED")
        self.assertEqual(cell["evidence_admission"], "QUALIFIED")
        self.assertFalse(view["source_merged_readback"])
        local = next(c for r in view["features"] if r["id"] == "windows.services-readonly"
                     for c in r["platforms"] if c["platform_id"] == "local-windows-host")
        self.assertEqual(local["evidence_admission"], "NOT_ASSESSED")

    def test_stale_sha_and_failure_do_not_qualify_even_with_trusted_ref(self):
        for item in (sample(source_sha=WRONG, qualification=atlas.TRUSTED),
                     sample(passed=False, qualification=atlas.TRUSTED),
                     sample(executed=False, qualification=atlas.TRUSTED)):
            with self.subTest(item=item):
                view = atlas.project(self.manifest, [item], source_sha=SHA,
                                     trusted_verified_refs=frozenset({REF}))
                self.assertEqual(next(c for r in view["features"] if r["id"] == "windows.services-readonly"
                                       for c in r["platforms"] if c["platform_id"] == "github-windows-runner")["effective_stage"], None)

    def test_independently_attested_source_merge_does_not_install_any_host(self):
        ref = "https://github.com/EndeavorEverlasting/SysAdminSuite/pull/589"
        merge = {"candidate_sha": SHA, "merge_commit_sha": "c" * 40,
                 "provider_ref": ref, "merged": True, "main_readback_verified": True}
        data = atlas.project(self.manifest, source_sha=SHA,
                             trusted_verified_refs=frozenset({ref}),
                             trusted_source_merges={"windows.services-readonly": merge})
        source = next(f for f in data["features"] if f["id"] == "windows.services-readonly")
        self.assertEqual(source["source_state"], "MERGED_READBACK")
        self.assertEqual(source["source_merge_commit_sha"], "c" * 40)
        self.assertFalse(data["source_merged_readback"])
        self.assertTrue(all(c["effective_stage"] is None for c in source["platforms"]))

    def test_unverified_merge_claim_and_stale_source_never_promote(self):
        ref = "https://github.com/EndeavorEverlasting/SysAdminSuite/pull/589"
        record = {"candidate_sha": SHA, "merge_commit_sha": "c" * 40,
                  "provider_ref": ref, "merged": True, "main_readback_verified": True}
        for evidence, head in ((frozenset(), SHA),
                               (frozenset({ref}), WRONG)):
            with self.subTest(head=head, evidence=evidence):
                view = atlas.project(self.manifest, source_sha=head,
                    trusted_verified_refs=evidence,
                    trusted_source_merges={"intel.driver-inventory": record})
                feature = next(f for f in view["features"] if f["id"] == "intel.driver-inventory")
                self.assertNotEqual(feature["source_state"], "MERGED_READBACK")

    def test_spoofed_physical_audio_rejected_without_original_witness(self):
        item = sample("bluetooth.physical-audio", "local-windows-host",
                      stage="LIVE_CERTIFIED", qualification=atlas.TRUSTED, runtime_observed=True)
        self.assertIsNone(next(c for r in atlas.project(
            self.manifest, [item], source_sha=SHA,
            trusted_verified_refs=frozenset({REF}))["features"]
            if r["id"] == "bluetooth.physical-audio" for c in r["platforms"]
            if c["platform_id"] == "local-windows-host")["effective_stage"])

    def test_runtime_install_claim_needs_host_observation_and_trusted_ref(self):
        item = sample(stage="LIVE_CERTIFIED", qualification=atlas.TRUSTED)
        self.assertIsNone(next(c for r in atlas.project(
            self.manifest, [item], source_sha=SHA,
            trusted_verified_refs=frozenset({REF}))["features"]
            if r["id"] == "windows.services-readonly" for c in r["platforms"]
            if c["platform_id"] == "github-windows-runner")["effective_stage"])

    def test_malicious_metadata_and_host_ids_fail_closed(self):
        for bad in (
            sample(machine_name="private-machine"),
            sample(evidence_ref="C:/Users/user/private/log"),
            sample(evidence_ref="https://example.org/foo"),
            sample(source_sha="../../HEAD"),
            sample(qualification="AUTOCERTIFIED"),
            sample(platform_id="operator-phone"),
            sample(feature_id="unknown.feature"),
            sample(stage="COMPLETE"),
            sample(passed=1),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(atlas.AtlasError):
                    atlas.project(self.manifest, [bad], source_sha=SHA)

    def test_conflict_and_unknown_platform_denominators(self):
        with self.assertRaisesRegex(atlas.AtlasError, "DUPLICATE"):
            atlas.project(self.manifest, [sample(), sample()], source_sha=SHA)
        view = atlas.project(self.manifest, source_sha=SHA)
        windows = next(x for x in view["coverage"] if x["platform_id"] == "github-windows-runner")
        self.assertTrue(windows["denominator_partial"])
        self.assertEqual(windows["unknown_applicability"], 1)
        self.assertEqual(windows["qualified_cells"], 0)
        self.assertFalse(windows["repository_complete_claim"])
        self.assertNotEqual(windows["coverage_ratio_known"], 1.0)

    def test_modified_manifest_and_unknown_applicability_are_blocked(self):
        manifest = copy.deepcopy(self.manifest)
        manifest["features"][0]["applicability"]["not-a-platform"] = "APPLICABLE"
        with self.assertRaises(atlas.AtlasError):
            atlas.project(manifest, source_sha=SHA)
        manifest = copy.deepcopy(self.manifest)
        manifest["features"][0]["source_path"] = "../../secret"
        with self.assertRaises(atlas.AtlasError):
            atlas.project(manifest, source_sha=SHA)

    def test_json_cli_never_infers_provider_attestation(self):
        from unittest import mock
        with mock.patch.object(atlas, "current_revision", return_value=SHA):
            with mock.patch("builtins.print") as emit:
                self.assertEqual(atlas.main([]), 0)
                payload = json.loads(emit.call_args.args[0])
                self.assertFalse(payload["host_or_provider_authenticated_by_cli"])
                self.assertEqual(payload["feature_count"], 6)


if __name__ == "__main__":
    unittest.main()
