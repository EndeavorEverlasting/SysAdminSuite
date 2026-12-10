#!/usr/bin/env python3
"""Local Windows read-only MCP certify: authority, privacy and denominator tests."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api import sas_windows_local_cert as cert

SHA = "a" * 40


def fake_rpc(name, args):
    if name == "sas_tool_describe":
        return {"mcp_tool": "sas_host_inspect",
                "requires_host_admission": True,
                "capability": "WINDOWS_READ_ONLY_HOST_ADMISSION_REQUIRED"}
    if name == "sas_host_inspect":
        return {"status": "RECORDED_PRIVATE", "execution_result": "EXIT_ZERO",
                "private_event_id": "tool-invoke-" + "c" * 32, "source_revision": SHA,
                "record_count": 12, "target_mutated": False,
                "trusted_causal_authorship_verified": False, "duration_ms": 1.4}
    if name == "sas_invocation_verify":
        return {"event_integrity": "VERIFIED_LOCAL_HASH_RECEIPT",
                "output_integrity": "VERIFIED_LOCAL_SHA256",
                "current_source_binding": "MATCH",
                "read_only_host_observation": True, "host_effect_proven": False,
                "identity_attribution": "UNVERIFIED_LOCAL_PROCESS_CALLER",
                "remote_source_attestation": False}
    raise ValueError("not in allowed MCP")


class CertTests(unittest.TestCase):
    def test_off_windows_host_must_hold_before_subprocess(self):
        with mock.patch.object(cert.os, "name", "posix"), mock.patch.object(cert, "_run") as run:
            with self.assertRaisesRegex(cert.CertificationHold, "WINDOWS_HOST_REQUIRED"):
                cert.certify(SHA, ("windows-services",), persist=False)
            run.assert_not_called()

    def test_exact_head_clean_checkout_and_transport(self):
        with mock.patch.object(cert.os, "name", "nt"), \
             mock.patch.object(cert, "_run", side_effect=[
                 subprocess.CompletedProcess([], 0, SHA + "\n", ""),
                 subprocess.CompletedProcess([], 0, "", ""),
             ]):
            self.assertEqual(cert._preflight(SHA), SHA)
        with mock.patch.object(cert, "_exchange", return_value=[
            {"jsonrpc": "2.0", "result": {"protocolVersion": cert.PROTOCOL}},
            {"jsonrpc": "2.0", "result": {"tools": [{"name": x}
                for x in ("sas_host_inspect", "sas_invocation_verify",
                          "sas_tool_describe", "sas_tools_discover")]}},
        ]), mock.patch.object(cert, "_rpc", side_effect=fake_rpc):
            cert._handshake()

    def test_dirty_and_stale_source_fail_closed(self):
        for head, dirty, expected in ((SHA, "M tracked.py\n", "DIRTY_TRACKED_CHECKOUT"),
                                      ("b" * 40, "", "LOCAL_SOURCE_HEAD_MISMATCH")):
            with self.subTest(expected=expected), \
                 mock.patch.object(cert.os, "name", "nt"), \
                 mock.patch.object(cert, "_run", side_effect=[
                     subprocess.CompletedProcess([], 0, head + "\n", ""),
                     subprocess.CompletedProcess([], 0, dirty, ""),
                 ]):
                with self.assertRaisesRegex(cert.CertificationHold, expected):
                    cert._preflight(SHA)

    def test_positive_proof_private_events_never_returned_in_summary(self):
        counter = [0]
        def unique_rpc(name, args):
            value = fake_rpc(name, args)
            if name == "sas_host_inspect":
                counter[0] += 1
                value["private_event_id"] = "tool-invoke-" + format(counter[0], "032x")
            return value
        with mock.patch.object(cert, "_preflight", return_value=SHA), \
             mock.patch.object(cert, "_handshake"), \
             mock.patch.object(cert, "_rpc", side_effect=unique_rpc), \
             mock.patch.object(cert, "_private_publish", return_value="private-receipt"):
            result = cert.certify(SHA, ("windows-services", "intel-drivers"), samples=2)
        self.assertEqual(result["status"], "PASSED")
        self.assertEqual(result["domains_passed"], 2)
        self.assertEqual(result["sample_attempts"], 4)
        self.assertEqual(result["sample_successes"], 4)
        self.assertTrue(result["private_evidence_persisted"])
        self.assertFalse(result["original_host_identity_authenticated"])
        self.assertFalse(result["atlas_candidate_qualified"])
        self.assertFalse(result["physical_bluetooth_audio_proven"])
        self.assertNotIn("private_event_id", json.dumps(result))
        self.assertNotIn("c" * 32, json.dumps(result))

    def test_replayed_event_id_cannot_pad_benchmark_denominator(self):
        with mock.patch.object(cert, "_preflight", return_value=SHA), \
             mock.patch.object(cert, "_handshake"), \
             mock.patch.object(cert, "_rpc", side_effect=fake_rpc), \
             mock.patch.object(cert, "_private_publish", return_value="private-receipt"):
            result = cert.certify(SHA, ("intel-drivers",), samples=2)
        self.assertEqual(result["status"], "PARTIAL_OR_BLOCKED")
        self.assertEqual(result["sample_attempts"], 2)
        self.assertEqual(result["sample_successes"], 1)
        self.assertEqual(result["samples_failed_or_blocked"], 1)
        self.assertEqual(result["samples_not_executed"], 0)
        self.assertEqual(result["domains"][0]["hold_reason"], "REPLAYED_INVOCATION_EVENT")

    def test_failed_domain_is_accounted_without_erasing_other_pass(self):
        def rpc(name, args):
            if name == "sas_host_inspect" and args["domain"] == "bluetooth":
                raise cert.CertificationHold("MCP_TOOL_BLOCKED")
            return fake_rpc(name, args)
        with mock.patch.object(cert, "_preflight", return_value=SHA), \
             mock.patch.object(cert, "_handshake"), \
             mock.patch.object(cert, "_rpc", side_effect=rpc), \
             mock.patch.object(cert, "_private_publish", return_value="private-receipt"):
            result = cert.certify(SHA, ("bluetooth", "windows-services"))
        self.assertEqual(result["status"], "PARTIAL_OR_BLOCKED")
        self.assertEqual(result["domains_passed"], 1)
        self.assertEqual(result["domains_requested"], 2)
        self.assertEqual(result["sample_successes"], 1)
        self.assertEqual(result["domains"][0]["hold_reason"], "MCP_TOOL_BLOCKED")
        self.assertFalse(result["domains"][0]["status"] == "OBSERVED_READ_ONLY")

    def test_replay_tamper_and_wrong_source_cannot_be_pass(self):
        def bad(name, args):
            v = fake_rpc(name, args)
            if name == "sas_invocation_verify":
                v["output_integrity"] = "MISMATCH"
            return v
        with mock.patch.object(cert, "_preflight", return_value=SHA), \
             mock.patch.object(cert, "_handshake"), \
             mock.patch.object(cert, "_rpc", side_effect=bad), \
             mock.patch.object(cert, "_private_publish", return_value="private-receipt"):
            result = cert.certify(SHA, ("windows-services",))
        self.assertEqual(result["domains_passed"], 0)
        self.assertEqual(result["domains"][0]["hold_reason"], "PRIVATE_RECEIPT_READBACK_FAILED")

    def test_unknown_and_duplicate_domains_and_samples_block(self):
        for domains, n in ((("driver-install",), 1), (("bluetooth", "bluetooth"), 1),
                           ((), 1), (("intel-drivers",), 0), (("intel-drivers",), True),
                           (("windows-services",), 21)):
            with self.subTest(domains=domains, n=n):
                with self.assertRaises(cert.CertificationHold):
                    cert.certify(SHA, domains, n, persist=False)

    def test_percentiles_use_measured_observations_only(self):
        self.assertIsNone(cert._percentile([], 95))
        self.assertEqual(cert._percentile([4, 1, 9, 2], 50), 4)
        self.assertEqual(cert._percentile([4, 1, 9, 2], 99), 9)

    def test_real_linux_cli_holds_without_unsafe_execution(self):
        if os.name == "nt":
            self.skipTest("Windows native CI owns positive test")
        cp = subprocess.run([sys.executable, "-m", "harness.api.sas_windows_local_cert",
                             "--expected-head", SHA, "--domains", "intel-drivers"],
                            cwd=ROOT, capture_output=True, text=True, timeout=20)
        self.assertEqual(cp.returncode, 2)
        self.assertEqual(json.loads(cp.stdout)["reason"], "WINDOWS_HOST_REQUIRED")


if __name__ == "__main__":
    unittest.main()
