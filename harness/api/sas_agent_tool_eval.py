#!/usr/bin/env python3
"""On-demand, offline agent toolset evaluation and factual performance benchmarks.

Reuses the existing SAS navigator, registries and MCP server. Does not execute
Windows field commands or create a second provenance/evaluation ledger.
Runtime timings are measurements, not fabricated SLAs or host live proof.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import statistics
import sys
import time

from harness.api import sas_agent_tool_navigator as nav

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "sas-agent-toolset-evaluation/v1"
DOMAINS = ("all", "harness", "evidence", "bluetooth", "android",
           "printer", "dock", "cc-reader", "cybernet", "deployment",
           "windows-services", "intel-drivers")
FRONT_DOORS = {
    "bluetooth": ("SasBluetooth.cmd", "Recover-BluetoothPeripheral.cmd"),
    "dock": ("Capture-DockIncident.cmd",),
    "printer": ("Report-NorthwellPrinter-Issue.cmd",),
    "host-inspection": ("scripts/Get-SasHostEvidence.ps1",),
}
CLIENT_CONFIGS = {
    "claude_project": ".mcp.json",
    "cursor_project": ".cursor/mcp.json",
    "codex_project": ".codex/config.toml",
}


class EvaluationError(ValueError):
    pass


def percentile(samples: list[float], percentile: int) -> float:
    if not samples or not 0 <= percentile <= 100:
        raise EvaluationError("INVALID_BENCHMARK_SAMPLES")
    ordered = sorted(samples)
    index = max(0, (len(ordered) * percentile + 99) // 100 - 1)
    return round(ordered[index], 3)


def _status(name: str, passed: bool, observed: object = None) -> dict:
    result = {"gate": name, "passed": bool(passed)}
    if observed is not None:
        result["observed"] = observed
    return result


def evaluate() -> dict:
    commands, outcomes = nav._index()
    all_tools = nav.discover("all")["tools"]
    bluetooth = nav.discover("bluetooth")["tools"]
    expected = set(commands) | {t["tool_id"] for t in bluetooth}
    actual = [x["tool_id"] for x in all_tools]
    present = set(actual)
    gates = [
        _status("all_catalog_is_complete", present == expected and len(actual) == len(present),
                {"actual": len(actual), "expected": len(expected), "missing": sorted(expected-present),
                 "extra": sorted(present-expected)}),
        _status("exact_registered_offline_exec_set",
                {x["tool_id"] for x in nav.discover("harness")["tools"]} == set(nav.SAFE_EXECUTORS)),
        _status("windows_field_tools_not_executable_from_offline_adapter",
                all(nav.describe(i)["requires_host_admission"]
                    for i in ("dock-incident-capture", "printer-field-incident",
                              "android-toolchain", "operator-evidence-recovery"))),
        _status("host_inspector_not_offline_executor",
                "sas-host-inspect" not in nav.SAFE_EXECUTORS
                and nav.describe("sas-host-inspect")["requires_host_admission"]
                and nav.describe("sas-host-inspect")["mcp_tool"] == "sas_host_inspect"),
        _status("compact_discovery_no_raw_command_templates",
                all("registered_command" not in x for x in all_tools)),
        _status("outcome_registry_matches_known_commands",
                {c["command_id"] for c in outcomes["contracts"]} == set(commands)),
    ]
    for domain in DOMAINS:
        try:
            result = nav.discover(domain)
            gates.append(_status("domain." + domain, bool(result.get("tools"))
                                 and result.get("schema_version") == nav.SCHEMA,
                                 {"count": len(result.get("tools", []))}))
        except (ValueError, nav.NavigatorError, OSError):
            gates.append(_status("domain." + domain, False))
    for label, fn in (
        ("unregistered_tool_rejected", lambda: nav.describe("unexpected-tool;rm")),
        ("mutating_tool_not_executable", lambda: nav.run("dock-incident-capture")),
        ("unknown_domain_rejected", lambda: nav.discover("nonexistent-domain")),
    ):
        try:
            fn()
            passed = False
        except nav.NavigatorError:
            passed = True
        gates.append(_status(label, passed))
    passed = sum(int(row["passed"]) for row in gates)
    return {
        "schema_version": SCHEMA,
        "kind": "OFFLINE_CAPABILITY_AND_POLICY_EVALUATION",
        "source_revision": nav._git_head(),
        "command_registry_sha256": hashlib.sha256((ROOT / nav.REGISTRIES["commands"]).read_bytes()).hexdigest(),
        "tests": {"passed": passed, "total": len(gates), "failed": len(gates)-passed},
        "gates": gates,
        "host_runtime_verified": False,
        "physical_bluetooth_audio_verified": False,
        "mutation_authority": False,
        "provenance_claim": "LOCAL_SOURCE_AND_POLICY_ONLY",
    }


def readiness() -> dict:
    """Source/host-tool availability. This never invokes Windows field commands."""
    clients = {}
    for name, relative in CLIENT_CONFIGS.items():
        file = ROOT / relative
        clients[name] = "PROJECT_CONFIG_PRESENT" if file.is_file() and not file.is_symlink() else "ABSENT"
    front_doors = {}
    for domain, files in FRONT_DOORS.items():
        for entry in files:
            file = ROOT / entry
            front_doors[entry] = "SOURCE_PRESENT" if file.is_file() and not file.is_symlink() else "ABSENT"
    is_windows = os.name == "nt"
    return {
        "schema_version": SCHEMA,
        "kind": "READ_ONLY_LOCAL_READINESS",
        "source_revision": nav._git_head(),
        "runtime": {"python": platform.python_version(), "platform": "windows" if is_windows else "non-windows"},
        "python_available": sys.executable is not None,
        "powershell_available": bool(shutil.which("powershell.exe") or shutil.which("pwsh")),
        "registered_native_mcp_server_source": (ROOT / "harness/mcp/sas_agent_tools_server.py").is_file(),
        "project_clients": clients,
        "front_doors": front_doors,
        "windows_execution_admitted": False,
        "hardware_discovered": False,
        "user_service_authenticated": False,
        "physical_audio_proven": False,
    }


def benchmark(iterations: int = 10) -> dict:
    if type(iterations) is not int or not 1 <= iterations <= 50:
        raise EvaluationError("ITERATION_RANGE_REQUIRED")
    cases = {
        "discover_all": lambda: nav.discover("all"),
        "discover_bluetooth": lambda: nav.discover("bluetooth"),
        "describe_exact": lambda: nav.describe("harness-outcome-validate"),
    }
    results = {}
    for name, action in cases.items():
        elapsed = []
        passed = 0
        for _ in range(iterations):
            start_ns = time.perf_counter_ns()
            try:
                payload = action()
                success = isinstance(payload, dict) and payload.get("schema_version") == nav.SCHEMA
            except (ValueError, nav.NavigatorError, OSError, UnicodeError):
                success = False
            elapsed.append(round((time.perf_counter_ns() - start_ns) / 1_000_000, 3))
            passed += int(success)
        results[name] = {
            "n": len(elapsed), "passed": passed, "failed": len(elapsed)-passed,
            "latency_ms": {"p50": percentile(elapsed, 50),
                           "p95": percentile(elapsed, 95),
                           "p99": percentile(elapsed, 99),
                           "minimum": min(elapsed), "maximum": max(elapsed)},
        }
    return {
        "schema_version": SCHEMA,
        "kind": "OBSERVED_NATIVE_PYTHON_LATENCY",
        "iterations_requested": iterations,
        "source_revision": nav._git_head(),
        "measurements": results,
        "operations_executed": sum(x["n"] for x in results.values()),
        "performance_target_inferred": False,
        "no_external_device_or_network_calls": True,
        "host_runtime_verified": False,
        "physical_audio_proven": False,
        "identity_proof": "UNVERIFIED_PROCESS_CALLER",
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="SAS read-only agent capability evaluations")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("evaluate")
    commands.add_parser("readiness")
    sample = commands.add_parser("benchmark")
    sample.add_argument("--iterations", type=int, default=10)
    args = parser.parse_args(argv)
    try:
        if args.command == "evaluate":
            result = evaluate()
        elif args.command == "readiness":
            result = readiness()
        else:
            result = benchmark(args.iterations)
        print(json.dumps(result, sort_keys=True))
        return 0 if result.get("tests", {}).get("failed", 0) == 0 and all(
            row.get("failed", 0) == 0 for row in result.get("measurements", {}).values()) else 2
    except (nav.NavigatorError, EvaluationError, ValueError, OSError, TypeError) as exc:
        reason = str(exc) if isinstance(exc, (nav.NavigatorError, EvaluationError)) else "EVALUATION_UNAVAILABLE"
        print(json.dumps({"schema_version": SCHEMA, "status": "HOLD", "reason": reason}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
