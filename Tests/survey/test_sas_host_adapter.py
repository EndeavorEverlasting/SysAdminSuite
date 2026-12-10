#!/usr/bin/env python3
"""Read-only Windows inspection MCP adapter: off-host and mocked process canaries."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api import sas_host_adapter as host

SHA = "a" * 40


def completed(domain="IntelDrivers", *, status="OBSERVED_READ_ONLY", changed=False, exit_code=0):
    result = {
        "schema_version": host.SCHEMA, "domain": domain, "status": status,
        "target_mutated": changed, "record_count": 2, "truncated": False,
        "records": [{"DeviceName": "private device identifier"}],
    }
    return subprocess.CompletedProcess(["powershell.exe"], exit_code,
                                       json.dumps(result).encode("utf-8"), b"")


class HostAdapterTests(unittest.TestCase):
    def test_domain_allowlist_never_accepts_command_strings_or_extra_operations(self):
        for bad in ("driver-install", "services; Restart-Service", "bluetooth pairing", "", None):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(host.navigator.NavigatorError, "INVALID_HOST_INSPECTION_DOMAIN"):
                    host.inspect(bad, SHA)

    def test_missing_windows_host_blocks_before_any_probe(self):
        with mock.patch.object(host, "_is_windows", return_value=False), \
             mock.patch.object(host.subprocess, "run") as run:
            with self.assertRaisesRegex(host.navigator.NavigatorError, "WINDOWS_HOST_REQUIRED"):
                host.inspect("intel-drivers", SHA)
            run.assert_not_called()

    def test_dirty_tracked_script_is_denied_before_device_observation(self):
        with mock.patch.object(host, "_is_windows", return_value=True), \
             mock.patch.object(host.navigator, "_git_head", return_value={
                 "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
             mock.patch.object(host, "_require_clean_tracked_checkout",
                 side_effect=host.navigator.NavigatorError("DIRTY_TRACKED_CHECKOUT")), \
             mock.patch.object(host.subprocess, "run") as run:
            with self.assertRaisesRegex(host.navigator.NavigatorError, "DIRTY_TRACKED_CHECKOUT"):
                host.inspect("windows-services", SHA)
            run.assert_not_called()

    def test_existing_bluetooth_list_has_no_extra_raw_evidence_copy(self):
        ps = (ROOT / "scripts/SasBluetooth.ps1").read_text()
        collector = (ROOT / "scripts/Get-SasHostEvidence.ps1").read_text()
        self.assertIn("[switch]$NoEvidenceFile", ps)
        self.assertIn("if ($NoEvidenceFile)", ps)
        self.assertIn("list -NoEvidenceFile", collector)
        self.assertIn("mappings.json", ps, "legacy explicit raw-list path must remain backward-compatible")

    def test_source_head_mismatch_blocks_before_any_probe(self):
        with mock.patch.object(host, "_is_windows", return_value=True), \
             mock.patch.object(host, "_require_clean_tracked_checkout"), \
             mock.patch.object(host.navigator, "_git_head", return_value={
                 "source_revision": "b" * 40, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
             mock.patch.object(host.subprocess, "run") as run:
            with self.assertRaisesRegex(host.navigator.NavigatorError, "SOURCE_HEAD_MISMATCH"):
                host.inspect("windows-services", SHA)
            run.assert_not_called()

    def test_bad_source_head_format_blocks(self):
        for value in ("", "../../main", "A" * 40, "a" * 39, "z" * 40, None):
            with self.subTest(value=value):
                with self.assertRaisesRegex(host.navigator.NavigatorError, "INVALID_EXPECTED_SOURCE_HEAD"):
                    host.inspect("bluetooth", value)

    def test_fixed_powershell_path_and_private_only_response(self):
        for domain, ps_domain in host.DOMAINS.items():
            with self.subTest(domain=domain), \
                 mock.patch.object(host, "_is_windows", return_value=True), \
                 mock.patch.object(host, "_require_clean_tracked_checkout"), \
                 mock.patch.object(host.navigator, "_git_head", return_value={
                     "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
                 mock.patch.object(host.subprocess, "run", return_value=completed(ps_domain)) as run, \
                 mock.patch.object(host.navigator, "_ingest_private", return_value=("tool-invoke-" + "1" * 32, "RECORDED_PRIVATE")) as ingest:
                result = host.inspect(domain, SHA)
                self.assertEqual(result["status"], "RECORDED_PRIVATE")
                self.assertEqual(result["record_count"], 2)
                self.assertNotIn("records", result)
                self.assertNotIn("private device identifier", json.dumps(result))
                self.assertFalse(result["target_mutated"])
                self.assertFalse(result["trusted_causal_authorship_verified"])
                self.assertFalse(result["physical_bluetooth_audio_proven"])
                args = run.call_args.args[0]
                self.assertEqual(args[:5], ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-File"])
                self.assertEqual(args[-2:], ["-Domain", ps_domain])
                self.assertTrue(run.call_args.kwargs["capture_output"])
                self.assertFalse(run.call_args.kwargs["check"])
                self.assertEqual(ingest.call_args.args[0], "sas-host-inspect")
                self.assertIn(b"private device identifier", ingest.call_args.args[2])

    def test_real_private_ingest_then_independent_readback_and_tamper_refusal(self):
        with tempfile.TemporaryDirectory() as folder:
            findings = str(Path(folder) / "Findings")
            original_ingest = host.navigator._ingest_private
            with mock.patch.object(host, "_is_windows", return_value=True), \
                 mock.patch.object(host, "_require_clean_tracked_checkout"), \
                 mock.patch.object(host.navigator, "_git_head", return_value={
                     "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
                 mock.patch.object(host.subprocess, "run", return_value=completed("WindowsServices")), \
                 mock.patch.object(host.navigator, "_ingest_private",
                     side_effect=lambda tool_id, observed, raw: original_ingest(tool_id, observed, raw, findings)):
                observed = host.inspect("windows-services", SHA)
                event = observed["private_event_id"]
                proof = host.navigator.verify_invocation(event, findings)
                self.assertEqual(proof["event_integrity"], "VERIFIED_LOCAL_HASH_RECEIPT")
                self.assertEqual(proof["output_integrity"], "VERIFIED_LOCAL_SHA256")
                self.assertEqual(proof["current_source_binding"], "MATCH")
                self.assertTrue(proof["read_only_host_observation"])
                self.assertFalse(proof["host_effect_proven"])
                self.assertEqual(proof["identity_attribution"], "UNVERIFIED_LOCAL_PROCESS_CALLER")
                out = Path(findings) / "tool-output" / (event + ".bin")
                out.write_bytes(b"altered-private-inventory")
                with self.assertRaisesRegex(host.navigator.NavigatorError, "PROVENANCE_OUTPUT_MISMATCH"):
                    host.navigator.verify_invocation(event, findings)

    def test_error_exit_is_not_a_success_receipt(self):
        with mock.patch.object(host, "_is_windows", return_value=True), \
             mock.patch.object(host, "_require_clean_tracked_checkout"), \
             mock.patch.object(host.navigator, "_git_head", return_value={
                 "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
             mock.patch.object(host.subprocess, "run", return_value=completed("Bluetooth", exit_code=2)), \
             mock.patch.object(host.navigator, "_ingest_private", return_value=("tool-invoke-" + "2" * 32, "RECORDED_PRIVATE")):
            with self.assertRaisesRegex(host.navigator.NavigatorError, "WINDOWS_READ_ONLY_PROBE_FAILED"):
                host.inspect("bluetooth", SHA)

    def test_fabricated_mutation_or_wrong_domain_never_passes(self):
        with mock.patch.object(host, "_is_windows", return_value=True), \
             mock.patch.object(host, "_require_clean_tracked_checkout"), \
             mock.patch.object(host.navigator, "_git_head", return_value={
                 "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}), \
             mock.patch.object(host.navigator, "_ingest_private", return_value=("tool-invoke-" + "3" * 32, "RECORDED_PRIVATE")):
            for response in (completed("IntelDrivers", changed=True), completed("Bluetooth")):
                with self.subTest(response=response.stdout), \
                     mock.patch.object(host.subprocess, "run", return_value=response):
                    with self.assertRaisesRegex(host.navigator.NavigatorError, "WINDOWS_READ_ONLY_PROBE_FAILED"):
                        host.inspect("intel-drivers", SHA)

    def test_empty_and_oversized_output_are_holds(self):
        with mock.patch.object(host, "_is_windows", return_value=True), \
             mock.patch.object(host, "_require_clean_tracked_checkout"), \
             mock.patch.object(host.navigator, "_git_head", return_value={
                 "source_revision": SHA, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}):
            for payload, reason in ((b"", "WINDOWS_PROBE_EMPTY_OUTPUT"),
                                    (b"x" * (host.MAX_OUTPUT_BYTES + 1), "WINDOWS_PROBE_OUTPUT_BOUND")):
                with self.subTest(reason=reason), \
                     mock.patch.object(host.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, payload, b"")):
                    with self.assertRaisesRegex(host.navigator.NavigatorError, reason):
                        host.inspect("windows-services", SHA)

    def test_powershell_implementation_has_no_service_or_driver_mutation_paths(self):
        script = (ROOT / "scripts/Get-SasHostEvidence.ps1").read_text()
        for forbidden in ("Start-Service ", "Stop-Service ", "Restart-Service ",
                          "Set-Service ", "pnputil /", "Install-PnpDevice",
                          "Disable-PnpDevice", "Enable-PnpDevice"):
            self.assertNotIn(forbidden, script)
        self.assertIn("Get-CimInstance -ClassName Win32_Service", script)
        self.assertIn("Get-CimInstance -ClassName Win32_PnPSignedDriver", script)
        self.assertIn("SasBluetooth.cmd", script)


if __name__ == "__main__":
    unittest.main()
