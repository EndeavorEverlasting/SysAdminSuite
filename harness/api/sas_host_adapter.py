#!/usr/bin/env python3
"""Admitted, fixed-command Windows host inspection via the existing SAS MCP server.

This is an on-demand local read-only adapter, never an elevated repair runner.
Raw local host observations go only to the existing private finding store.
Neither a matching local Git HEAD nor a caller flag proves human/agent identity.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from harness.api import sas_agent_tool_navigator as navigator

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "Get-SasHostEvidence.ps1"
DOMAINS = {"bluetooth": "Bluetooth", "windows-services": "WindowsServices",
           "intel-drivers": "IntelDrivers"}
SCHEMA = "sas-host-inspection/v1"
MAX_OUTPUT_BYTES = 1_000_000


def _is_windows() -> bool:
    return os.name == "nt"


def _require_clean_tracked_checkout() -> None:
    """Never bind modified working-tree scripts to a clean Git commit ID."""
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"],
            cwd=ROOT, capture_output=True, text=True, check=False, timeout=12,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise navigator.NavigatorError("LOCAL_SOURCE_INTEGRITY_UNAVAILABLE") from exc
    if result.returncode != 0:
        raise navigator.NavigatorError("LOCAL_SOURCE_INTEGRITY_UNAVAILABLE")
    if result.stdout.strip():
        raise navigator.NavigatorError("DIRTY_TRACKED_CHECKOUT")


def inspect(domain: str, expected_source_head: str) -> dict:
    """Inspect one local host domain, storing full output privately, returning no IDs."""
    if not isinstance(domain, str) or domain not in DOMAINS:
        raise navigator.NavigatorError("INVALID_HOST_INSPECTION_DOMAIN")
    if not isinstance(expected_source_head, str) or re.fullmatch(r"[0-9a-f]{40}", expected_source_head) is None:
        raise navigator.NavigatorError("INVALID_EXPECTED_SOURCE_HEAD")
    if not _is_windows():
        raise navigator.NavigatorError("WINDOWS_HOST_REQUIRED")
    source = navigator._git_head()
    if source["source_revision"] != expected_source_head:
        raise navigator.NavigatorError("SOURCE_HEAD_MISMATCH")
    _require_clean_tracked_checkout()
    if SCRIPT.is_symlink() or not SCRIPT.is_file() or ROOT.resolve() not in SCRIPT.resolve().parents:
        raise navigator.NavigatorError("CANONICAL_SOURCE_UNAVAILABLE")

    start = time.perf_counter_ns()
    try:
        result = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
             "-File", str(SCRIPT), "-Domain", DOMAINS[domain]],
            cwd=ROOT, capture_output=True, check=False, timeout=75,
        )
    except subprocess.TimeoutExpired as exc:
        raise navigator.NavigatorError("WINDOWS_READ_ONLY_PROBE_TIMEOUT") from exc
    except OSError as exc:
        raise navigator.NavigatorError("WINDOWS_POWERSHELL_UNAVAILABLE") from exc
    elapsed_ms = round((time.perf_counter_ns() - start) / 1_000_000, 3)
    raw = result.stdout
    if not isinstance(raw, bytes) or len(raw) > MAX_OUTPUT_BYTES:
        raise navigator.NavigatorError("WINDOWS_PROBE_OUTPUT_BOUND")
    parsed = None
    try:
        parsed = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, UnicodeError):
        pass

    valid = (
        result.returncode == 0 and isinstance(parsed, dict)
        and parsed.get("schema_version") == SCHEMA
        and parsed.get("domain") == DOMAINS[domain]
        and parsed.get("status") == "OBSERVED_READ_ONLY"
        and parsed.get("target_mutated") is False
        and isinstance(parsed.get("record_count"), int)
        and parsed["record_count"] >= 0
    )
    # Retain failed/partial nonempty observations privately, without publishing
    # their device identifiers, service accounts, driver INF names, or stderr.
    invocation = {
        "schema_version": navigator.RUN_SCHEMA,
        "registered_tool_id": "sas-host-inspect",
        "selection_authority": navigator.REGISTRIES["commands"],
        "script_sha256": navigator._sha(SCRIPT.read_bytes()),
        "command_registry_sha256": navigator._sha(
            (ROOT / navigator.REGISTRIES["commands"]).read_bytes()),
        "combined_output_sha256": navigator._sha(raw),
        "execution_adapter": "EXACT_REGISTERED_WINDOWS_READ_ONLY",
        "actor_identity": "UNVERIFIED_LOCAL_PROCESS_CALLER",
        "source_revision": expected_source_head,
        "source_revision_proof": source["source_revision_proof"],
        "execution_result": "EXIT_ZERO" if valid else "BLOCKED",
        "exit_code": result.returncode,
        "duration_ms": elapsed_ms,
        "proof_scope": "LOCAL_HOST_READ_ONLY_OBSERVATION",
        "physical_audio_proven": False,
        "driver_installed_or_changed": False,
        "service_changed": False,
        "approval_granted_by_tool": False,
        "host_runtime_observed": True,
        "data_domain": domain,
    }
    if not raw:
        raise navigator.NavigatorError("WINDOWS_PROBE_EMPTY_OUTPUT")
    try:
        event_id, evidence_state = navigator._ingest_private(
            "sas-host-inspect", invocation, raw
        )
    except navigator.NavigatorError:
        raise
    except (OSError, ValueError, TypeError) as exc:
        raise navigator.NavigatorError("PROVENANCE_INGEST_FAILED") from exc

    if not valid:
        # The event is retained but the result is not a success receipt.
        raise navigator.NavigatorError("WINDOWS_READ_ONLY_PROBE_FAILED")
    return {
        "schema_version": SCHEMA,
        "status": "RECORDED_PRIVATE",
        "domain": domain,
        "record_count": parsed["record_count"],
        "truncated": parsed.get("truncated") is True,
        "private_event_id": event_id,
        "private_evidence_state": evidence_state,
        "source_revision": expected_source_head,
        "source_revision_proof": source["source_revision_proof"],
        "execution_result": "EXIT_ZERO",
        "duration_ms": elapsed_ms,
        "actor_identity": "UNVERIFIED_LOCAL_PROCESS_CALLER",
        "host_runtime_observed": True,
        "trusted_causal_authorship_verified": False,
        "target_mutated": False,
        "physical_bluetooth_audio_proven": False,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SAS Windows read-only host inspection")
    parser.add_argument("--domain", required=True, choices=sorted(DOMAINS))
    parser.add_argument("--expected-source-head", required=True)
    args = parser.parse_args(argv)
    try:
        result = inspect(args.domain, args.expected_source_head)
        print(json.dumps(result, sort_keys=True))
        return 0
    except navigator.NavigatorError as exc:
        print(json.dumps({"schema_version": SCHEMA, "status": "HOLD",
                          "reason": str(exc)}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
