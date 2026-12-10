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
        self.assertFalse(navigator.describe("operator-evidence-recovery")["requires_host_admission"] is False)
        self.assertEqual(navigator.describe("harness-validate")["artifact_id"], "harness-registry-validation-result")

    def test_unknown_domains_tools_and_ambiguous_specs_fail_closed(self):
        with self.assertRaises(navigator.NavigatorError):
            navigator.discover("unlisted-domain")
        with self.assertRaises(navigator.NavigatorError):
            navigator.describe("arbitrary.module")
        with mock.patch.object(navigator, "_load", wraps=navigator._load) as patched:
            source = navigator._load(navigator.REGISTRIES["commands"])
            source["commands"][0]["id"] = "harness-validate"
            def fake(path):
                return source if path == navigator.REGISTRIES["commands"] else navigator._load(path)
            patched.side_effect = fake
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
            self.assertEqual(observed["source_revision_proof"], result["source_revision_proof"])
            self.assertFalse(observed["live_device_proof"])
            self.assertFalse(observed["approval_granted_by_tool"])
            output = (Path(findings) / "tool-output" / (eid + ".bin"))
            self.assertTrue(output.is_file())
            self.assertGreater(output.stat().st_size, 0)
            self.assertNotIn("private:", json.dumps(result))

    def test_executable_tool_failures_still_emit_evidence_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(navigator.subprocess, "run", side_effect=OSError("synthetic private failure")):
                result = navigator.run("harness-validate", finding_root=str(Path(directory) / "Findings"))
            self.assertEqual(result["execution_result"], "PROCESS_UNAVAILABLE")
            self.assertIsNone(result["exit_code"])
            self.assertEqual(result["private_evidence_state"], "RECORDED_PRIVATE")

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
