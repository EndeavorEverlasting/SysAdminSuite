#!/usr/bin/env python3
"""Native on-demand MCP stdio adapter contract and actual tool-invocation tests."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = "harness.mcp.sas_agent_tools_server"


def message(mid, method, params=None):
    item = {"jsonrpc": "2.0", "id": mid, "method": method}
    if params is not None:
        item["params"] = params
    return item


def exchange(messages, timeout=120):
    payload = "\n".join(json.dumps(item) for item in messages) + "\n"
    cp = subprocess.run([sys.executable, "-m", MODULE], input=payload, cwd=ROOT,
                        capture_output=True, text=True, timeout=timeout, check=False)
    parsed = [json.loads(line) for line in cp.stdout.splitlines()]
    return cp, parsed


class SasMcpTests(unittest.TestCase):
    def test_stdio_json_rpc_handshake_discovery_and_no_debug_output(self):
        cp, data = exchange([
            message(1, "initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                        "clientInfo": {"name": "fixture", "version": "1"}}),
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            message(2, "tools/list"),
            message(3, "tools/call", {"name": "sas_tools_discover",
                                       "arguments": {"domain": "bluetooth"}}),
            message(4, "tools/call", {"name": "sas_tool_describe",
                                       "arguments": {"tool_id": "harness-validate"}}),
            message(5, "ping"),
        ])
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual([item["id"] for item in data], [1, 2, 3, 4, 5],
                         "MCP stdout contains only expected JSON-RPC responses")
        self.assertEqual(data[0]["result"]["capabilities"], {"tools": {"listChanged": False}})
        tools = data[1]["result"]["tools"]
        self.assertEqual({item["name"] for item in tools},
                         {"sas_tools_discover", "sas_tool_describe", "sas_attempt_admit",
                          "sas_invocation_verify", "sas_tool_run_offline",
                          "sas_tools_evaluate", "sas_tools_benchmark", "sas_local_readiness",
                          "sas_host_inspect"})
        self.assertTrue(all(item["inputSchema"]["additionalProperties"] is False for item in tools))
        speaker = json.loads(data[2]["result"]["content"][0]["text"])
        self.assertEqual(speaker["route"], "field-workflow")
        self.assertFalse(speaker["tools"][0]["host_runtime_proved"])
        self.assertTrue(any(item["tool_id"] == "bluetooth.list" for item in speaker["tools"]))
        self.assertEqual(json.loads(data[3]["result"]["content"][0]["text"])["capability"],
                         "EXECUTABLE_OFFLINE")
        self.assertEqual(data[4]["result"], {})

    def test_windows_host_inspector_holds_without_windows_proof(self):
        cp, data = exchange([
            message(1, "tools/call", {"name": "sas_host_inspect",
                "arguments": {"domain": "intel-drivers", "expected_source_head": "a" * 40}}),
            message(2, "tools/call", {"name": "sas_host_inspect",
                "arguments": {"domain": "restart-service", "expected_source_head": "a" * 40}}),
            message(3, "tools/call", {"name": "sas_host_inspect",
                "arguments": {"domain": "windows-services", "expected_source_head": "HEAD"}}),
        ])
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertEqual(len(data), 3)
        self.assertTrue(all(item["result"]["isError"] for item in data))
        self.assertNotIn("DeviceName", str(data))
        self.assertNotIn("Start-Service", str(data))

    def test_unknown_and_mutating_tools_never_execute(self):
        cp, responses = exchange([
            message(1, "tools/call", {"name": "sas_tool_run_offline",
                                      "arguments": {"tool_id": "bluetooth.adapter_restart"}}),
            message(2, "tools/call", {"name": "sas_tool_run_offline",
                                      "arguments": {"tool_id": "dock-incident-capture"}}),
            message(3, "tools/call", {"name": "sas_tool_run_offline",
                                      "arguments": {"tool_id": "sh -c id"}}),
            message(4, "tools/call", {"name": "sas_tool_run_offline",
                                      "arguments": {"tool_id": "harness-validate", "unexpected": "data"}}),
            message(5, "tools/call", {"name": "sas_tool_run_offline",
                                      "arguments": {"tool_id": "harness-validate", "timeout_seconds": True}}),
        ])
        self.assertEqual(cp.returncode, 0)
        self.assertEqual(len(responses), 5)
        self.assertTrue(all(item["result"]["isError"] for item in responses))
        self.assertTrue(all("BLOCKED" in str(item["result"]) for item in responses))

    def test_actual_offline_registered_validator_invocation_produces_private_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "Findings"
            cp, data = exchange([message(1, "tools/call",
                                         {"name": "sas_tool_run_offline",
                                          "arguments": {"tool_id": "harness-outcome-validate",
                                                        "timeout_seconds": 90,
                                                        "finding_root": str(root)}})])
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertEqual(len(data), 1)
            self.assertFalse(data[0]["result"]["isError"], data[0])
            outcome = json.loads(data[0]["result"]["content"][0]["text"])
            self.assertEqual(outcome["execution_result"], "EXIT_ZERO")
            self.assertEqual(outcome["exit_code"], 0)
            event_id = outcome["private_event_id"]
            self.assertTrue((root / "receipts" / (event_id + ".json")).is_file())
            observed = json.loads((root / "private" / (event_id + ".json")).read_text())
            fields = observed["finding"]["measurements"]["tool_invocation_v1"]
            self.assertEqual(fields["registered_tool_id"], "harness-outcome-validate")
            self.assertEqual(fields["actor_identity"], "UNVERIFIED_LOCAL_PROCESS_CALLER")
            self.assertFalse(fields["approval_granted_by_tool"])
            self.assertEqual(fields["execution_result"], "EXIT_ZERO")
            self.assertFalse(fields["physical_target_observed"])
            cp2, proof_data = exchange([message(9, "tools/call",
                                                {"name": "sas_invocation_verify",
                                                 "arguments": {"event_id": event_id,
                                                               "finding_root": str(root)}})])
            self.assertEqual(cp2.returncode, 0)
            self.assertFalse(proof_data[0]["result"]["isError"], proof_data)
            proof = json.loads(proof_data[0]["result"]["content"][0]["text"])
            self.assertEqual(proof["event_integrity"], "VERIFIED_LOCAL_HASH_RECEIPT")
            self.assertEqual(proof["output_integrity"], "VERIFIED_LOCAL_SHA256")
            self.assertEqual(proof["current_source_binding"], "MATCH")
            self.assertFalse(proof["remote_source_attestation"])
            self.assertNotIn(str(root), cp.stdout + cp2.stdout)

    def test_replay_refuses_exhausted_action_before_offline_tool_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "Findings"
            sys.path.insert(0, str(ROOT))
            from harness.api import sas_finding_ingest as ingest
            event = {
                "schema_version": "sas-finding-event/v1",
                "event_id": "fixture.0001", "logical_subject_key": "synthetic-host",
                "event_type": "FINDING_RECORDED", "occurred_at": "2026-12-09T22:00:00-05:00",
                "evidence_ref": "private-fixture", "category": "automation",
                "proof_level": "operator_reported", "privacy": "private_operational",
                "finding": {"summary": "Synthetic exhausted action", "measurements": {
                    "attempt_v1": {"schema_version": "sas-attempt-evidence/v1",
                                   "incident_id": "incident.0001",
                                   "action_id": "tool.harness-outcome-validate",
                                   "preconditions_sha256": "a" * 64,
                                   "outcome": "EXHAUSTED"}}}}
            ingest.ingest(event, root)
            request = {"schema_version": "sas-attempt-admission-request/v1",
                       "incident_id": "incident.0001", "action_id": "tool.harness-outcome-validate",
                       "preconditions_sha256": "a" * 64, "effect": "READ_ONLY",
                       "history_policy": "REQUIRE_PRIOR_EVIDENCE",
                       "changed_precondition_event_id": None}
            request_file = Path(folder) / "request.json"
            request_file.write_text(json.dumps(request))
            cp, responses = exchange([
                message(1, "tools/call", {"name": "sas_attempt_admit",
                                           "arguments": {"request": str(request_file),
                                                         "finding_root": str(root)}}),
                message(2, "tools/call", {"name": "sas_tool_run_offline",
                                           "arguments": {"tool_id": "harness-outcome-validate",
                                                         "request": str(request_file),
                                                         "finding_root": str(root)}}),
            ])
            self.assertEqual(cp.returncode, 0)
            self.assertTrue(responses[0]["result"]["isError"])
            self.assertEqual(json.loads(responses[0]["result"]["content"][0]["text"])["decision"],
                             "BLOCK_REPLAY")
            self.assertTrue(responses[1]["result"]["isError"])
            self.assertEqual(len(list((root / "private").glob("*.json"))), 1,
                             "blocked replay must not invoke validator or write an invocation event")

    def test_malformed_protocol_returns_errors_not_traceback(self):
        cp = subprocess.run([sys.executable, "-m", MODULE], cwd=ROOT,
                            input="not json\n", capture_output=True, text=True, timeout=20)
        self.assertEqual(cp.returncode, 0)
        self.assertEqual(json.loads(cp.stdout)["error"]["code"], -32700)
        self.assertNotIn("Traceback", cp.stdout)

    def test_repo_scoped_mcp_configs_offer_tools_without_mutating_user_settings(self):
        expected = ["-m", MODULE]
        for path in (".mcp.json", ".cursor/mcp.json"):
            with self.subTest(path=path):
                config = json.loads((ROOT / path).read_text(encoding="utf-8"))
                self.assertEqual(set(config["mcpServers"]), {"sysadminsuite-local-tools"})
                server = config["mcpServers"]["sysadminsuite-local-tools"]
                self.assertEqual(server["command"], "python")
                self.assertEqual(server["args"], expected)
                self.assertFalse(any(k in server for k in ("env", "url", "headers", "token")))
        codex = (ROOT / ".codex/config.toml").read_text(encoding="utf-8")
        self.assertIn("[mcp_servers.sysadminsuite-local-tools]", codex)
        self.assertIn('command = "python"', codex)
        self.assertIn('args = ["-m", "harness.mcp.sas_agent_tools_server"]', codex)
        self.assertNotIn("api_key", codex.lower())

    def test_registry_and_canonical_routing_are_wired(self):
        catalog = json.loads((ROOT / "mcp/local/servers.json").read_text())
        entry = next(item for item in catalog["servers"] if item["id"] == "sas-agent-tool-navigator")
        self.assertEqual(entry["status"], "implemented_local_stdio")
        self.assertEqual(entry["command"], "python -m " + MODULE)
        self.assertEqual(set(entry["allowed_apis"]), {"agent_tools.discover", "agent_tools.describe",
                                                       "agent_tools.admit", "agent_tools.verify", "agent_tools.run_offline",
                                                       "agent_tools.evaluate", "agent_tools.benchmark", "agent_tools.readiness",
                                                       "agent_tools.inspect_host"})
        api = json.loads((ROOT / "harness/api/sas-harness-api.json").read_text())
        self.assertTrue(set(entry["allowed_apis"]) <= {item["id"] for item in api["operations"]})
        for path in ("AGENTS.md", "CODEBASE_MAP.md", "harness/workflows/fresh-agent-intake.yaml",
                     "harness/workflows/operational-harness-maintenance.yaml"):
            self.assertIn("sas_agent_tool_navigator.py", (ROOT / path).read_text())


if __name__ == "__main__":
    unittest.main()
