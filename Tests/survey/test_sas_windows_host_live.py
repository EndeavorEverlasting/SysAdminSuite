#!/usr/bin/env python3
"""Actual Windows hosted-runner MCP live probe, private receipt and source check.

This test runs locally on Windows and is NOT a physical user-PC acceptance.
It exercises existing stdio JSON-RPC tools and only reads host service/Intel
metadata. It never publishes raw service/driver details or changes the host.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
MODULE = "harness.mcp.sas_agent_tools_server"


def call(name: str, args: dict) -> dict:
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": name, "arguments": args}}
    proc = subprocess.run(
        [sys.executable, "-m", MODULE], input=json.dumps(request) + "\n",
        text=True, capture_output=True, cwd=ROOT, check=False, timeout=120
    )
    if proc.returncode != 0:
        raise RuntimeError("NATIVE_MCP_PROCESS_NOT_READY")
    try:
        lines = proc.stdout.splitlines()
        if len(lines) != 1:
            raise ValueError("response count")
        response = json.loads(lines[0])["result"]
        if response.get("isError") is True:
            # Do not print raw exception text or private evidence path.
            raise RuntimeError("NATIVE_MCP_TOOL_BLOCKED")
        return json.loads(response["content"][0]["text"])
    except (KeyError, ValueError, IndexError, TypeError) as exc:
        raise RuntimeError("NATIVE_MCP_RESPONSE_INVALID") from exc


def main() -> int:
    if os.name != "nt":
        print("HOLD: Windows host required; Linux tests are not device certification")
        return 2
    try:
        cp = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                            capture_output=True, text=True, timeout=10, check=True)
        head = cp.stdout.strip()
        if re.fullmatch(r"[0-9a-f]{40}", head) is None:
            raise RuntimeError("INVALID_CURRENT_SOURCE_REVISION")
        counts = []
        for domain in ("windows-services", "intel-drivers"):
            observed = call("sas_host_inspect", {
                "domain": domain, "expected_source_head": head})
            if (observed.get("status") != "RECORDED_PRIVATE"
                    or observed.get("execution_result") != "EXIT_ZERO"
                    or observed.get("source_revision") != head
                    or observed.get("actor_identity") != "UNVERIFIED_LOCAL_PROCESS_CALLER"
                    or observed.get("trusted_causal_authorship_verified") is not False
                    or observed.get("target_mutated") is not False
                    or type(observed.get("record_count")) is not int
                    or observed["record_count"] < 0):
                raise RuntimeError("WINDOWS_MCP_OBSERVATION_CONTRACT_INVALID")
            proof = call("sas_invocation_verify", {
                "event_id": observed["private_event_id"]})
            if (proof.get("event_integrity") != "VERIFIED_LOCAL_HASH_RECEIPT"
                    or proof.get("output_integrity") != "VERIFIED_LOCAL_SHA256"
                    or proof.get("current_source_binding") != "MATCH"
                    or proof.get("read_only_host_observation") is not True
                    or proof.get("host_effect_proven") is not False
                    or proof.get("identity_attribution") != "UNVERIFIED_LOCAL_PROCESS_CALLER"
                    or proof.get("remote_source_attestation") is not False):
                raise RuntimeError("WINDOWS_PRIVATE_RECEIPT_READBACK_FAILED")
            counts.append({"domain": domain, "record_count": observed["record_count"],
                           "receipt_integrity": "LOCAL_SHA256_VERIFIED",
                           "source_binding": "EXACT_LOCAL_HEAD"})
        # No raw device/service/driver IDs or private event paths go into CI logs.
        print(json.dumps({
            "schema_version": "sas-windows-runner-live-cert/v1",
            "source_sha": head, "windows_mcp_tools_verified": 2,
            "domains": counts, "executor": "GITHUB_HOSTED_EPHEMERAL_WINDOWS",
            "human_or_agent_authorship": "UNVERIFIED",
            "user_windows_pc_proved": False,
            "physical_bluetooth_audio_proven": False,
            "host_mutation_performed": False,
            "full_eighth_walker_certified": False,
        }, sort_keys=True))
        return 0
    except (RuntimeError, OSError, subprocess.TimeoutExpired,
            subprocess.CalledProcessError, KeyError) as exc:
        # Fixed labels only, never environment paths or raw machine inventory.
        reason = str(exc) if isinstance(exc, RuntimeError) else "PROCESS_UNAVAILABLE"
        if reason not in {"NATIVE_MCP_PROCESS_NOT_READY", "NATIVE_MCP_TOOL_BLOCKED",
                          "NATIVE_MCP_RESPONSE_INVALID", "INVALID_CURRENT_SOURCE_REVISION",
                          "WINDOWS_MCP_OBSERVATION_CONTRACT_INVALID",
                          "WINDOWS_PRIVATE_RECEIPT_READBACK_FAILED"}:
            reason = "WINDOWS_RUNNER_CERT_BLOCKED"
        print(json.dumps({"status": "HOLD", "reason": reason}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
