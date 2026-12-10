#!/usr/bin/env python3
"""Executable and failure-path checks for native SAS agent tool navigation."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "harness/api/sas_agent_tool_navigator.py"
spec = importlib.util.spec_from_file_location("sas_agent_tool_navigator", SOURCE)
assert spec is not None and spec.loader is not None
navigator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(navigator)


class NavigatorTests(unittest.TestCase):
    def test_registered_executable_tools_are_exact_and_no_arbitrary_command_allowed(self):
        catalog = navigator.discover("harness")
        names = [v["tool_id"] for v in catalog["tools"]]
        self.assertEqual(set(names), set(navigator.SAFE_EXECUTORS))
        self.assertTrue(all(v["network_required"] is False for v in catalog["tools"]))
        self.assertTrue(all(v["capability"] == "EXECUTABLE_OFFLINE" for v in catalog["tools"]))
        with self.assertRaises(navigator.NavigatorError):
            navigator.run("printer-map-and-apply")
        with self.assertRaises(navigator.NavigatorError):
            navigator.run("bluetooth.adapter_restart")

    def test_live_bluetooth_tools_are_discovered_not_unapproved_repair_commands(self):
        catalog = navigator.discover("bluetooth")
        self.assertEqual(catalog["route"], "field-workflow")
        self.assertTrue(catalog["tools"])
        self.assertEqual(catalog["tools"][0]["tool_id"], "bluetooth.inspect")
        self.assertEqual(catalog["tools"][0]["capability"], "HOST_WORKFLOW_ONLY")
        self.assertFalse(catalog["tools"][0]["host_runtime_proved"])
        self.assertTrue(any(v["approval_required"] for v in catalog["tools"]))
        self.assertEqual(navigator.describe("bluetooth.inspect")["effect_class"], "LOCAL_READ_ONLY")

    def test_existing_owner_registry_routing_is_used_not_generated_prompts(self):
        route = navigator.discover("all", "SAS BLUETOOTH INCIDENT")
        self.assertEqual(route["route"], "field-workflow")
        self.assertGreater(len(route["tools"]), 3)
        self.assertTrue(any(v["tool_id"] == "operator-evidence-recovery" for v in route["tools"]))
        self.assertTrue(any(v["tool_id"] == "bluetooth.inspect" and
                            v["requires_host_admission"] for v in route["tools"]))
        self.assertTrue(any(v["tool_id"] == "bluetooth.capabilities" and
                            v["requires_host_admission"] for v in route["tools"]))
        self.assertTrue(all("registered_command" not in v for v in route["tools"]),
                        "broad tool discovery must not dump full command templates into context")
        self.assertFalse(navigator.describe("operator-evidence-recovery")["requires_host_admission"] is False)
        self.assertEqual(navigator.describe("harness-validate")["artifact_id"], "harness-registry-validation-result")

    def test_unknown_domains_tools_and_ambiguous_specs_fail_closed(self):
        with self.assertRaises(navigator.NavigatorError):
            navigator.discover("unlisted-domain")
        with self.assertRaises(navigator.NavigatorError):
            navigator.describe("arbitrary.module")
        original = navigator._load
        source = original(navigator.REGISTRIES["commands"])
        source["commands"][0]["id"] = "harness-validate"
        with mock.patch.object(navigator, "_load", side_effect=lambda path: source if path == navigator.REGISTRIES["commands"] else original(path)):
            with self.assertRaises(navigator.NavigatorError):
                navigator._index()

    def test_drifted_allowlist_protection(self):
        commands = navigator._load(navigator.REGISTRIES["commands"])
        registry_copy = json.loads(json.dumps(commands))
        target = next(x for x in registry_copy["commands"] if x["id"] == "harness-outcome-validate")
        target["command"] = "python unexpected.py"
        original = navigator._load
        with mock.patch.object(navigator, "_load", side_effect=lambda path: registry_copy if path == navigator.REGISTRIES["commands"] else original(path)):
            with self.assertRaisesRegex(navigator.NavigatorError, "SAFE_EXECUTOR_REGISTRY_DRIFT"):
                navigator.discover("harness")

    def test_executes_existing_registered_python_tool_with_private_provenance(self):
        with tempfile.TemporaryDirectory() as temporary:
            findings = str(Path(temporary) / "Findings")
            result = navigator.run("harness-outcome-validate", timeout_seconds=90, finding_root=findings)
            self.assertEqual(result["execution_result"], "EXIT_ZERO")
            self.assertEqual(result["exit_code"], 0)
            self.assertEqual(result["private_evidence_state"], "RECORDED_PRIVATE")
            eid = result["private_event_id"]
            event = json.loads((Path(findings) / "private" / (eid + ".json")).read_text())
            receipt = json.loads((Path(findings) / "receipts" / (eid + ".json")).read_text())
            self.assertEqual(receipt["private_evidence_state"], "PERSISTED_LOCAL")
            observed = event["finding"]["measurements"]["tool_invocation_v1"]
            self.assertEqual(observed["registered_tool_id"], "harness-outcome-validate")
            self.assertEqual(observed["actor_identity"], "UNVERIFIED_LOCAL_PROCESS_CALLER")
            self.assertEqual(observed["replay_admission_state"], "NOT_REQUESTED_NO_INCIDENT_CONTEXT")
            self.assertEqual(observed["source_revision_proof"], result["source_revision_proof"])
            self.assertEqual(observed["selection_authority"], navigator.REGISTRIES["commands"])
            self.assertEqual(observed["execution_adapter"], "EXACT_REGISTERED_OFFLINE")
            self.assertGreaterEqual(observed["duration_ms"], 0)
            self.assertLessEqual(observed["started_at"], observed["finished_at"])
            self.assertFalse(observed["live_device_proof"])
            self.assertFalse(observed["approval_granted_by_tool"])
            output = (Path(findings) / "tool-output" / (eid + ".bin"))
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            proof = navigator.verify_invocation(eid, findings)
            self.assertEqual(proof["event_integrity"], "VERIFIED_LOCAL_HASH_RECEIPT")
            self.assertEqual(proof["output_integrity"], "VERIFIED_LOCAL_SHA256")
            self.assertEqual(proof["current_source_binding"], "MATCH")
            self.assertFalse(proof["remote_source_attestation"])
            self.assertFalse(proof["host_effect_proven"])
            self.assertNotIn("private:", json.dumps(result))
            output.write_bytes(output.read_bytes() + b"tampered")
            with self.assertRaisesRegex(navigator.NavigatorError, "PROVENANCE_OUTPUT_MISMATCH"):
                navigator.verify_invocation(eid, findings)

    def test_receipt_verification_never_accepts_untrusted_event_ids(self):
        for value in ("../../etc/passwd", "tool-invoke-", "tool-invoke-" + "z" * 32):
            with self.subTest(value=value):
                with self.assertRaisesRegex(navigator.NavigatorError, "INVALID_EVENT_ID"):
                    navigator.verify_invocation(value)

    def test_executable_tool_failures_still_emit_evidence_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(navigator.subprocess, "run", side_effect=OSError("synthetic private failure")):
                result = navigator.run("harness-validate", finding_root=str(Path(directory) / "Findings"))
            self.assertEqual(result["execution_result"], "PROCESS_UNAVAILABLE")
            self.assertIsNone(result["exit_code"])
            self.assertEqual(result["private_evidence_state"], "RECORDED_PRIVATE")

    def test_registered_dock_printer_and_android_tools_preserve_host_boundaries(self):
        for domain, expected in (("dock", "dock-incident-capture"),
                                 ("printer", "printer-field-incident"),
                                 ("android", "android-toolchain")):
            with self.subTest(domain=domain):
                entries = navigator.discover(domain)["tools"]
                match = next((tool for tool in entries if tool["tool_id"] == expected), None)
                self.assertIsNotNone(match)
                self.assertEqual(match["capability"], "DELEGATE_TO_EXISTING_WORKFLOW")
                self.assertTrue(match["requires_host_admission"])
                with self.assertRaises(navigator.NavigatorError):
                    navigator.run(expected)

    def test_replay_admission_uses_existing_producer_events_not_new_ledger(self):
        source = ROOT / "harness/api/sas_finding_ingest.py"
        module_spec = importlib.util.spec_from_file_location("sas_finding_ingest", source)
        producer = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(producer)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Findings"
            event = {
                "schema_version": "sas-finding-event/v1",
                "event_id": "event.0001",
                "logical_subject_key": "fictional-host",
                "event_type": "FINDING_RECORDED",
                "occurred_at": "2026-12-09T22:00:00-05:00",
                "evidence_ref": "private-fixture",
                "category": "workflow",
                "proof_level": "operator_reported",
                "privacy": "private_operational",
                "finding": {"summary": "Synthetic exhausted prior step",
                            "measurements": {"attempt_v1": {
                                "schema_version": "sas-attempt-evidence/v1",
                                "incident_id": "incident.0001",
                                "action_id": "tool.harness-validate",
                                "preconditions_sha256": "a" * 64,
                                "outcome": "EXHAUSTED"
                            }}}
            }
            producer.ingest(event, root)
            request = {
                "schema_version": "sas-attempt-admission-request/v1",
                "incident_id": "incident.0001",
                "action_id": "tool.harness-validate",
                "preconditions_sha256": "a" * 64,
                "effect": "READ_ONLY",
                "history_policy": "REQUIRE_PRIOR_EVIDENCE",
                "changed_precondition_event_id": None
            }
            path = Path(directory) / "request.json"
            path.write_text(json.dumps(request))
            result = navigator.admit(str(path), str(root))
            self.assertEqual(result["decision"], "BLOCK_REPLAY")
            self.assertFalse(result["permission_to_mutate"])
            with self.assertRaisesRegex(navigator.NavigatorError, "REPLAY_ADMISSION_BLOCK_REPLAY"):
                navigator.run("harness-validate", finding_root=str(root), admission_request=str(path))
            with self.assertRaisesRegex(navigator.NavigatorError, "REPLAY_TOOL_IDENTITY_MISMATCH"):
                navigator.run("harness-outcome-validate", finding_root=str(root), admission_request=str(path))
            self.assertEqual(len(list((root / "private").glob("*.json"))), 1)

    def test_cli_is_machine_readable_and_unknown_tool_blocked(self):
        ok = subprocess.run([sys.executable, str(SOURCE), "discover", "--domain", "harness"],
                            text=True, capture_output=True, timeout=25)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["schema_version"], navigator.SCHEMA)
        bad = subprocess.run([sys.executable, str(SOURCE), "run", "unknown-tool"],
                             text=True, capture_output=True, timeout=25)
        self.assertEqual(bad.returncode, 2)
        self.assertEqual(json.loads(bad.stdout)["reason"], "NO_EXECUTOR_FOR_TOOL")

    def test_canonical_workflows_and_registries_expose_navigator(self):
        required = ("AGENTS.md", "CODEBASE_MAP.md", "harness/workflows/fresh-agent-intake.yaml",
                    "harness/workflows/operational-harness-maintenance.yaml")
        for path in required:
            with self.subTest(path=path):
                self.assertIn("sas_agent_tool_navigator.py", (ROOT / path).read_text())
        names = {r["id"] for r in navigator._load(navigator.REGISTRIES["commands"])["commands"]}
        self.assertIn("sas-agent-tool-navigator", names)
        validator = json.loads((ROOT / navigator.VALIDATOR_REGISTRY).read_text())
        self.assertIn("sas-agent-tool-navigator-contracts", {r["id"] for r in validator["validators"]})


if __name__ == "__main__":
    unittest.main()
