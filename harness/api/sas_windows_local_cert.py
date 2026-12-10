#!/usr/bin/env python3
"""On-demand local Windows native certification through the existing SAS MCP.

This is a fixed read-only tool pipeline: no daemon, network/credential search,
device changes, replay bypass or autonomous host authorization. It writes
original invocation IDs only under the existing private Findings owner and
emits sanitized, UNVERIFIED Atlas candidates for independent qualification.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import uuid

from harness.api import sas_agent_tool_navigator as navigator
from harness.api import sas_feature_atlas as atlas

ROOT = Path(__file__).resolve().parents[2]
DOMAINS = {
    "bluetooth": "bluetooth.saved-device-inventory",
    "windows-services": "windows.services-readonly",
    "intel-drivers": "intel.driver-inventory",
}
PROTOCOL = "2025-11-25"
MAX_JSON = 300_000


class CertificationHold(ValueError):
    pass


def _run(cmd: list[str], *, input_data: str | None = None,
         timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, input=input_data,
                          text=True, capture_output=True, timeout=timeout,
                          check=False, shell=False)


def _exchange(messages: list[dict], timeout: int = 125) -> list[dict]:
    # A native on-demand stdio process, never a remote shell or daemon.
    payload = "\n".join(json.dumps(m, separators=(",", ":")) for m in messages) + "\n"
    proc = _run([sys.executable, "-m", "harness.mcp.sas_agent_tools_server"],
                input_data=payload, timeout=timeout)
    if proc.returncode != 0 or len(proc.stdout.encode("utf-8")) > MAX_JSON:
        raise CertificationHold("MCP_TRANSPORT_UNAVAILABLE")
    try:
        records = [json.loads(s) for s in proc.stdout.splitlines()]
    except (ValueError, UnicodeError):
        raise CertificationHold("MCP_PROTOCOL_INVALID") from None
    if len(records) != len(messages) or any(not isinstance(x, dict)
                                            or x.get("jsonrpc") != "2.0" for x in records):
        raise CertificationHold("MCP_RESPONSE_COUNT_MISMATCH")
    return records


def _rpc(name: str, args: dict) -> dict:
    m = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": name, "arguments": args}}
    response = _exchange([m])[0]
    try:
        result = response["result"]
        if result.get("isError") is True:
            raise CertificationHold("MCP_TOOL_BLOCKED")
        return json.loads(result["content"][0]["text"])
    except (KeyError, TypeError, IndexError, ValueError, AttributeError):
        raise CertificationHold("MCP_TOOL_RESPONSE_INVALID") from None


def _preflight(expected_head: str) -> str:
    if os.name != "nt":
        raise CertificationHold("WINDOWS_HOST_REQUIRED")
    if not isinstance(expected_head, str) or re.fullmatch(r"[0-9a-f]{40}", expected_head) is None:
        raise CertificationHold("EXACT_EXPECTED_SOURCE_HEAD_REQUIRED")
    try:
        proc = _run(["git", "rev-parse", "HEAD"], timeout=8)
        dirty = _run(["git", "status", "--porcelain", "--untracked-files=no"], timeout=10)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CertificationHold("LOCAL_GIT_UNAVAILABLE") from exc
    if proc.returncode or proc.stdout.strip() != expected_head:
        raise CertificationHold("LOCAL_SOURCE_HEAD_MISMATCH")
    if dirty.returncode or dirty.stdout.strip():
        raise CertificationHold("DIRTY_TRACKED_CHECKOUT")
    return expected_head


def _handshake() -> None:
    request = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": PROTOCOL, "capabilities": {},
                    "clientInfo": {"name": "sas-native-local-cert", "version": "1.0.0"}}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    a, b = _exchange(request)
    try:
        if a["result"]["protocolVersion"] != PROTOCOL:
            raise CertificationHold("MCP_PROTOCOL_VERSION_MISMATCH")
        names = {t["name"] for t in b["result"]["tools"]}
    except (KeyError, IndexError, TypeError):
        raise CertificationHold("MCP_DISCOVERY_INVALID") from None
    if not {"sas_host_inspect", "sas_invocation_verify", "sas_tool_describe",
            "sas_tools_discover"}.issubset(names):
        raise CertificationHold("MCP_EXPECTED_TOOLS_MISSING")
    desc = _rpc("sas_tool_describe", {"tool_id": "sas-host-inspect"})
    if (desc.get("mcp_tool") != "sas_host_inspect"
            or desc.get("requires_host_admission") is not True
            or desc.get("capability") != "WINDOWS_READ_ONLY_HOST_ADMISSION_REQUIRED"):
        raise CertificationHold("MCP_TOOL_AUTHORITY_MISMATCH")


def _percentile(items: list[float], p: float) -> float | None:
    if not items:
        return None
    ordered = sorted(items)
    i = max(0, min(len(ordered) - 1, int(((len(ordered) - 1) * p / 100) + .99999)))
    return round(ordered[i], 3)


def _private_publish(summary: dict, events: list[dict], observations: list[dict]) -> str:
    """Store private receipt bindings and a separate sanitized contribution candidate.

    Both are under the ORIGINAL Findings owner. Neither is tracked in Git,
    remotely published or a new storage service.
    """
    if os.name != "nt":
        raise CertificationHold("WINDOWS_PRIVATE_ROOT_REQUIRED")
    root = navigator._finding_root()
    if root.is_symlink():
        raise CertificationHold("PRIVATE_FINDINGS_ROOT_INVALID")
    opaque = uuid.uuid4().hex
    directory = root / "atlas-candidates"
    if directory.is_symlink():
        raise CertificationHold("PRIVATE_ATLAS_ROOT_INVALID")
    directory.mkdir(parents=True, exist_ok=True)
    original = directory / (opaque + ".private.json")
    candidate = directory / (opaque + ".candidate.json")
    private_payload = json.dumps({"summary": summary, "event_bindings": events},
                                 sort_keys=True).encode("utf-8")
    public_payload = json.dumps({"schema_version": atlas.OBS_SCHEMA,
                                 "observations": observations},
                                sort_keys=True).encode("utf-8")
    for path, payload in ((original, private_payload), (candidate, public_payload)):
        try:
            with os.fdopen(os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
                           "wb") as out:
                out.write(payload)
                out.flush()
                os.fsync(out.fileno())
        except OSError as exc:
            raise CertificationHold("PRIVATE_CANDIDATE_WRITE_BLOCKED") from exc
    try:
        if original.read_bytes() != private_payload or candidate.read_bytes() != public_payload:
            raise CertificationHold("PRIVATE_CANDIDATE_READBACK_FAILED")
    except OSError as exc:
        raise CertificationHold("PRIVATE_CANDIDATE_READBACK_FAILED") from exc
    return opaque


def certify(expected_head: str, domains: tuple[str, ...],
            samples: int = 1, *, persist: bool = True) -> dict:
    if (not isinstance(domains, tuple) or not domains or len(set(domains)) != len(domains)
            or any(d not in DOMAINS for d in domains)):
        raise CertificationHold("INVALID_DOMAIN_SELECTION")
    if type(samples) is not int or not 1 <= samples <= 20:
        raise CertificationHold("INVALID_SAMPLE_COUNT")
    _preflight(expected_head)
    _handshake()
    platform = ("github-windows-runner" if os.environ.get("GITHUB_ACTIONS") == "true"
                else "local-windows-host")
    results: list[dict] = []
    attempts_started = 0
    seen_event_ids: set[str] = set()
    events: list[dict] = []
    candidates: list[dict] = []
    for domain in domains:
        durations = []
        count = None
        status = "BLOCKED"
        error = None
        proof_fingerprint = None
        for _ in range(samples):
            try:
                attempts_started += 1
                observed = _rpc("sas_host_inspect",
                                {"domain": domain, "expected_source_head": expected_head})
                event = observed.get("private_event_id")
                if (not isinstance(event, str) or not re.fullmatch(r"tool-invoke-[0-9a-f]{32}", event)
                        or observed.get("status") != "RECORDED_PRIVATE"
                        or observed.get("execution_result") != "EXIT_ZERO"
                        or observed.get("source_revision") != expected_head
                        or observed.get("target_mutated") is not False
                        or observed.get("trusted_causal_authorship_verified") is not False
                        or type(observed.get("record_count")) is not int
                        or observed["record_count"] < 0):
                    raise CertificationHold("HOST_INSPECTION_CONTRACT_INVALID")
                if event in seen_event_ids:
                    raise CertificationHold("REPLAYED_INVOCATION_EVENT")
                verified = _rpc("sas_invocation_verify", {"event_id": event})
                if (verified.get("event_integrity") != "VERIFIED_LOCAL_HASH_RECEIPT"
                        or verified.get("output_integrity") != "VERIFIED_LOCAL_SHA256"
                        or verified.get("current_source_binding") != "MATCH"
                        or verified.get("read_only_host_observation") is not True
                        or verified.get("host_effect_proven") is not False
                        or verified.get("identity_attribution") != "UNVERIFIED_LOCAL_PROCESS_CALLER"
                        or verified.get("remote_source_attestation") is not False):
                    raise CertificationHold("PRIVATE_RECEIPT_READBACK_FAILED")
                seen_event_ids.add(event)
                durations.append(float(observed["duration_ms"]))
                count = observed["record_count"]
                events.append({"domain": domain, "private_event_id": event})
                proof_fingerprint = hashlib.sha256(
                    (expected_head + domain + event).encode("ascii")).hexdigest()
                status = "OBSERVED_READ_ONLY"
            except (CertificationHold, OSError, subprocess.TimeoutExpired,
                    KeyError, ValueError, TypeError) as exc:
                error = (str(exc) if isinstance(exc, CertificationHold)
                         else "NATIVE_PROCESS_OR_RESPONSE_UNAVAILABLE")
                status = "BLOCKED"
                break
        results.append({"domain": domain, "status": status, "samples_requested": samples,
                        "samples_passed": len(durations), "record_count": count,
                        "latency_ms": {"p50": _percentile(durations, 50),
                                       "p95": _percentile(durations, 95),
                                       "p99": _percentile(durations, 99)},
                        "hold_reason": error})
        if status == "OBSERVED_READ_ONLY":
            candidates.append({
                "feature_id": DOMAINS[domain], "platform_id": platform,
                "stage": "NATIVE_TESTED", "source_sha": expected_head,
                "evidence_ref": "local:sha256:" + proof_fingerprint,
                "observed_at": datetime.now(timezone.utc).isoformat(),
                "qualification": atlas.REPORT, "executed": True, "passed": True,
                "runtime_observed": True,
            })
    summary = {
        "schema_version": "sas.windows-native-readonly-cert/v1",
        "status": ("PASSED" if all(r["status"] == "OBSERVED_READ_ONLY"
                                   and r["samples_passed"] == samples for r in results)
                   else "PARTIAL_OR_BLOCKED"),
        "source_sha": expected_head, "source_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED",
        "platform_id": platform,
        "domains_requested": len(domains), "domains_passed": sum(
            r["status"] == "OBSERVED_READ_ONLY" for r in results),
        "samples_requested_total": len(domains) * samples,
        "sample_attempts": attempts_started,
        "sample_successes": sum(r["samples_passed"] for r in results),
        "samples_failed_or_blocked": attempts_started - sum(r["samples_passed"] for r in results),
        "samples_not_executed": len(domains) * samples - attempts_started,
        "domains": results,
        "host_process_observed": True, "original_host_identity_authenticated": False,
        "physical_bluetooth_audio_proven": False,
        "driver_or_service_mutation_authorized": False,
        "full_eighth_walker_certified": False,
        "atlas_candidate_qualified": False,
        "private_evidence_persisted": False,
    }
    if persist:
        _private_publish(summary, events, candidates)
        summary["private_evidence_persisted"] = True
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only native Windows SAS MCP + Atlas candidate certification")
    parser.add_argument("--expected-head", required=True, help="Exact GitHub-verified 40-hex candidate HEAD")
    parser.add_argument("--domains", default="bluetooth,windows-services,intel-drivers",
                        help="Comma-separated allowlisted domains (default all 3)")
    parser.add_argument("--samples", type=int, default=1, help="1-20 read-only samples per domain")
    args = parser.parse_args(argv)
    try:
        selected = tuple(args.domains.split(","))
        result = certify(args.expected_head, selected, args.samples)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "PASSED" else 2
    except (CertificationHold, OSError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, CertificationHold) else "NATIVE_CERT_UNAVAILABLE"
        print(json.dumps({"schema_version": "sas.windows-native-readonly-cert/v1",
                          "status": "BLOCKED", "reason": reason,
                          "host_proof_claimed": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
