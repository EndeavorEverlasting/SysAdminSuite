#!/usr/bin/env python3
"""Registry-backed local SAS agent tool navigator.

Discovery never runs a command. Execution is limited to three exact registered,
offline repository validators. Host/field tools remain visible but require their
existing admission and front-door workflows. Private provenance uses the
existing SAS finding ingestion store; this is not a second incident database.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "sas-agent-tool-navigator/v1"
RUN_SCHEMA = "sas-agent-tool-invocation/v1"
# A reviewed adapter table, NOT an invitation to execute command strings from a registry.
SAFE_EXECUTORS = {
    "harness-validate": "harness/validators/validate-harness-registries.py",
    "harness-outcome-validate": "harness/validators/validate-outcome-contracts.py",
    "harness-completeness": "Tests/survey/test_operational_harness_completeness_contracts.py",
}
REGISTRIES = {
    "commands": "harness/api/harness-command-registry.json",
    "outcomes": "harness/api/harness-outcome-registry.json",
    "artifacts": "harness/api/harness-artifact-registry.json",
    "routes": "harness/api/agent-routing-manifest.json",
    "bluetooth": "harness/api/bluetooth-peripheral-incident-route.v1.json",
}
VALIDATOR_REGISTRY = "harness/api/harness-validator-registry.json"
MAX_TOOL_OUTPUT = 1_000_000
# Existing MCP server delegates these local-read-only operations to their
# exact registered API implementations; they are not generic shell executors.
LOCAL_MCP_TOOLS = {
    "sas-agent-tool-eval": "sas_tools_evaluate",
    "sas-agent-tool-benchmark": "sas_tools_benchmark",
    "sas-agent-local-readiness": "sas_local_readiness",
}
# Host-bound MCP tools remain separate from safe offline validators.
HOST_MCP_TOOLS = {"sas-host-inspect": "sas_host_inspect"}
# This table is ONLY for receipt verification; it grants no offline execution.
HOST_VERIFICATION_SOURCES = {"sas-host-inspect": "scripts/Get-SasHostEvidence.ps1"}


class NavigatorError(Exception):
    pass


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load(path: str) -> dict[str, Any]:
    source = ROOT / path
    if source.is_symlink() or not source.is_file():
        raise NavigatorError("CANONICAL_SOURCE_UNAVAILABLE")
    raw = source.read_bytes()
    try:
        result = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise NavigatorError("CANONICAL_SOURCE_INVALID") from exc
    if not isinstance(result, dict):
        raise NavigatorError("CANONICAL_SOURCE_INVALID")
    return result


def _index() -> tuple[dict, dict]:
    commands = _load(REGISTRIES["commands"])
    outcome = _load(REGISTRIES["outcomes"])
    if commands.get("schema_version") != "sas-harness-command-registry/v1":
        raise NavigatorError("COMMAND_REGISTRY_MISMATCH")
    if outcome.get("schema_version") != "sas-harness-outcome-registry/v1":
        raise NavigatorError("OUTCOME_REGISTRY_MISMATCH")
    entries = commands.get("commands")
    if not isinstance(entries, list) or not all(isinstance(x, dict) and isinstance(x.get("id"), str) for x in entries):
        raise NavigatorError("COMMAND_REGISTRY_INVALID")
    ids = [e["id"] for e in entries]
    if len(set(ids)) != len(ids):
        raise NavigatorError("DUPLICATE_COMMAND_IDS")
    mapping = {e["id"]: e for e in entries}
    for tool_id, path in SAFE_EXECUTORS.items():
        c = mapping.get(tool_id)
        if not c or c.get("command") != "python " + path or c.get("mutation") != "repository_read_only" or c.get("network") is not False:
            raise NavigatorError("SAFE_EXECUTOR_REGISTRY_DRIFT")
        p = ROOT / path
        if p.is_symlink() or not p.is_file() or ROOT not in p.resolve().parents:
            raise NavigatorError("SAFE_EXECUTOR_SOURCE_UNAVAILABLE")
    return mapping, outcome


def _git_head() -> dict[str, str]:
    try:
        cp = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"],
                            capture_output=True, text=True, timeout=5, check=False)
        sha = cp.stdout.strip()
        if cp.returncode == 0 and len(sha) == 40 and all(c in "0123456789abcdef" for c in sha):
            return {"source_revision": sha, "source_revision_proof": "LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED"}
    except (OSError, subprocess.TimeoutExpired):
        pass
    return {"source_revision": "UNKNOWN", "source_revision_proof": "UNAVAILABLE"}


def _descriptor(cmd: dict, outcomes: dict) -> dict:
    tool_id = cmd["id"]
    artifact = next((c.get("success_artifact_id") for c in outcomes.get("contracts", [])
                     if c.get("command_id") == tool_id), None)
    executable = tool_id in SAFE_EXECUTORS
    mcp_local = tool_id in LOCAL_MCP_TOOLS
    mcp_host = tool_id in HOST_MCP_TOOLS
    return {
        "tool_id": tool_id,
        "command_id": tool_id,
        "source": cmd.get("source_of_truth"),
        "effect_class": cmd.get("mutation"),
        "network_required": cmd.get("network"),
        "registered_command": cmd.get("command"),
        "artifact_id": artifact,
        "capability": ("EXECUTABLE_OFFLINE" if executable else
                       "EXECUTABLE_LOCAL_MCP_READ_ONLY" if mcp_local else
                       "WINDOWS_READ_ONLY_HOST_ADMISSION_REQUIRED" if mcp_host else
                       "DELEGATE_TO_EXISTING_WORKFLOW"),
        "mcp_tool": LOCAL_MCP_TOOLS.get(tool_id) or HOST_MCP_TOOLS.get(tool_id),
        "requires_host_admission": not (executable or mcp_local),
    }


def discover(domain: str, query: str | None = None) -> dict:
    commands, outcomes = _index()
    routes = _load(REGISTRIES["routes"])
    if routes.get("schema_version") != "sas-agent-routing-manifest/v1":
        raise NavigatorError("ROUTING_REGISTRY_INVALID")
    selected = None
    if domain == "bluetooth":
        policy = _load(REGISTRIES["bluetooth"])
        native = [{"tool_id": "bluetooth." + g["id"].lower(),
                   "registered_command": g["command"], "capability": "HOST_WORKFLOW_ONLY",
                   "effect_class": g["effect"], "approval_required": g["requires_approval"],
                   "proof": g["proof"], "host_runtime_proved": False}
                  for g in policy["ordered_gates"]]
        for operation in ("capabilities", "list"):
            native.append({"tool_id": "bluetooth." + operation,
                           "registered_command": policy["api_entrypoint"] + " " + operation,
                           "capability": "HOST_WORKFLOW_ONLY", "effect_class": "LOCAL_READ_ONLY",
                           "approval_required": False, "proof": "LOCAL_API_OBSERVATION_NOT_AUDIO",
                           "host_runtime_proved": False})
        native.append({"tool_id": "bluetooth.host_inspect",
                       "registered_command": "sas_host_inspect domain=bluetooth expected_source_head=<EXACT_HEAD>",
                       "mcp_tool": "sas_host_inspect",
                       "capability": "WINDOWS_READ_ONLY_HOST_ADMISSION_REQUIRED",
                       "effect_class": "LOCAL_READ_ONLY", "approval_required": False,
                       "requires_host_admission": True,
                       "proof": "PRIVATE_LOCAL_WINDOWS_OBSERVATION_NOT_AUDIO",
                       "host_runtime_proved": False})
        return {"schema_version": SCHEMA, "domain": domain, "route": "field-workflow",
                "tools": native,
                "next_gate": "HOST_ADMISSION_AND_PRIOR_ATTEMPT_REPLAY_CHECK",
                "note": "No host command executed; use the verified canonical field front door."}
    if query:
        hits = []
        for trigger in routes.get("triggers", []):
            phrases = trigger.get("deterministic_task_signals", [])
            if isinstance(phrases, list) and any(isinstance(s, str) and s.casefold() in query.casefold() for s in phrases):
                hits.append(trigger)
        if hits:
            hits.sort(key=lambda x: x["priority"], reverse=True)
            if len(hits) > 1 and hits[0]["priority"] == hits[1]["priority"] and hits[0]["target"] != hits[1]["target"]:
                raise NavigatorError("AMBIGUOUS_ROUTE")
            selected = hits[0]["target"]
    valid_domains = ("all", "harness", "evidence", "android", "printer", "dock", "cc-reader", "cybernet", "deployment",
                     "windows-services", "intel-drivers")
    if domain not in valid_domains:
        raise NavigatorError("UNRECOGNIZED_DOMAIN")
    eligible = [v for v in commands.values() if domain == "all" or
                (domain == "harness" and v["id"] in SAFE_EXECUTORS) or
                (domain == "evidence" and ("evidence" in v["id"] or "context" in v["id"])) or
                (domain not in ("all", "harness", "evidence") and
                 domain.replace("-", "") in (v["id"] + " " + str(v.get("purpose", ""))).lower().replace("-", ""))]
    tools = [_descriptor(x, outcomes) for x in eligible]
    if domain == "all":
        # Low-context inventory includes domain-owned field gates not yet in
        # the generic command registry. Inspect an exact ID with describe.
        tools = [{"tool_id": x["tool_id"], "capability": x["capability"],
                  "requires_host_admission": x["requires_host_admission"]} for x in tools]
        tools += [{"tool_id": x["tool_id"], "capability": x["capability"],
                   "requires_host_admission": True}
                  for x in discover("bluetooth")["tools"]]
    return {"schema_version": SCHEMA, "domain": domain,
            "route": selected or ("repository-sprint" if domain in ("all", "harness") else "field-workflow"),
            "tools": tools,
            "next_gate": "SELECT_REGISTERED_TOOL_AND_CHECK_REPLAY",
            "detail_tool": "describe TOOL_ID",
            "invocation_is_authorization": False}


def describe(tool_id: str) -> dict:
    commands, outcomes = _index()
    if tool_id in commands:
        return {"schema_version": SCHEMA, **_descriptor(commands[tool_id], outcomes)}
    if tool_id.startswith("bluetooth."):
        for item in discover("bluetooth")["tools"]:
            if item["tool_id"] == tool_id:
                return {"schema_version": SCHEMA, **item}
    raise NavigatorError("UNKNOWN_TOOL_ID")


def _finding_root() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
        return base / "SysAdminSuite" / "Evidence" / "Findings"
    return Path.home() / ".local" / "share" / "SysAdminSuite" / "Evidence" / "Findings"


def _ingest_private(tool_id: str, result: dict, output_bytes: bytes, finding_root: str | None = None) -> tuple[str, str]:
    path = ROOT / "harness/api/sas_finding_ingest.py"
    spec = importlib.util.spec_from_file_location("sas_finding_ingest", path)
    if spec is None or spec.loader is None:
        raise NavigatorError("FINDING_PRODUCER_UNAVAILABLE")
    producer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(producer)
    event_id = "tool-invoke-" + uuid.uuid4().hex
    root = producer._root(finding_root)
    outdir = root / "tool-output"
    outdir.mkdir(mode=0o700, parents=True, exist_ok=True)
    output_path = outdir / (event_id + ".bin")
    if output_path.exists() or output_path.is_symlink():
        raise NavigatorError("OUTPUT_ID_COLLISION")
    handle, stage = tempfile.mkstemp(prefix=".sas-tool-", dir=outdir)
    try:
        if os.name != "nt":
            os.fchmod(handle, 0o600)
        with os.fdopen(handle, "wb") as f:
            f.write(output_bytes)
            f.flush()
            os.fsync(f.fileno())
        os.replace(stage, output_path)
    finally:
        if os.path.exists(stage):
            os.unlink(stage)
    event = {
        "schema_version": "sas-finding-event/v1",
        "event_id": event_id,
        "logical_subject_key": "sas-agent-tool-runtime",
        "event_type": "FINDING_RECORDED",
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "evidence_ref": "private:tool-output/" + event_id,
        "category": "automation",
        "proof_level": "observed_runtime",
        "privacy": "private_operational",
        "finding": {
            "summary": ("A registered Windows read-only host inspector was invoked"
                        if result.get("execution_adapter") == "EXACT_REGISTERED_WINDOWS_READ_ONLY"
                        else "A registered offline agent tool command was invoked"),
            "measurements": {"tool_invocation_v1": result}
        }
    }
    try:
        receipt = producer.ingest(event, root)
    except Exception as exc:
        # Keep original evidence recoverable; no claim of persistence success.
        raise NavigatorError("TOOL_PROVENANCE_INGEST_FAILED") from exc
    return event_id, receipt["admission_state"]


def run(tool_id: str, timeout_seconds: int = 90, finding_root: str | None = None, admission_request: str | None = None) -> dict:
    registry, _ = _index()
    if tool_id not in SAFE_EXECUTORS:
        raise NavigatorError("NO_EXECUTOR_FOR_TOOL")
    if not 1 <= timeout_seconds <= 180:
        raise NavigatorError("TIMEOUT_OUT_OF_BOUNDS")
    admission_state = "NOT_REQUESTED_NO_INCIDENT_CONTEXT"
    if admission_request is not None:
        request_file = Path(admission_request)
        if request_file.is_symlink() or not request_file.is_file() or request_file.stat().st_size > 4096:
            raise NavigatorError("INVALID_PRIVATE_REQUEST")
        try:
            context = json.loads(request_file.read_text(encoding="utf-8"))
        except (ValueError, UnicodeError, OSError) as exc:
            raise NavigatorError("INVALID_PRIVATE_REQUEST") from exc
        if not isinstance(context, dict) or context.get("action_id") != "tool." + tool_id:
            raise NavigatorError("REPLAY_TOOL_IDENTITY_MISMATCH")
        admission_state = admit(admission_request, finding_root)["decision"]
        if admission_state != "ADMIT_READ_ONLY":
            raise NavigatorError("REPLAY_ADMISSION_" + admission_state)
    command = registry[tool_id]
    script = ROOT / SAFE_EXECUTORS[tool_id]
    revision = _git_head()
    registry_hash = _sha((ROOT / REGISTRIES["commands"]).read_bytes())
    script_hash = _sha(script.read_bytes())
    started_at = datetime.now(timezone.utc).isoformat()
    started_ns = time.monotonic_ns()
    result = "PROCESS_UNAVAILABLE"
    return_code = None
    stdout = b""
    stderr = b""
    try:
        child = subprocess.run([sys.executable, str(script)], cwd=ROOT,
                               stdin=subprocess.DEVNULL, capture_output=True,
                               timeout=timeout_seconds, check=False, shell=False)
        return_code = child.returncode
        stdout = child.stdout[:MAX_TOOL_OUTPUT]
        stderr = child.stderr[:MAX_TOOL_OUTPUT]
        result = "EXIT_ZERO" if return_code == 0 else "EXIT_NONZERO"
    except subprocess.TimeoutExpired as exc:
        stdout = (exc.stdout or b"")[:MAX_TOOL_OUTPUT]
        stderr = (exc.stderr or b"")[:MAX_TOOL_OUTPUT]
        result = "TIMED_OUT"
    except OSError:
        result = "PROCESS_UNAVAILABLE"
    finished_at = datetime.now(timezone.utc).isoformat()
    provenance = {
        "schema_version": RUN_SCHEMA, "registered_tool_id": tool_id,
        "selection_authority": REGISTRIES["commands"],
        "execution_adapter": "EXACT_REGISTERED_OFFLINE",
        "started_at": started_at, "finished_at": finished_at,
        "duration_ms": max(0, (time.monotonic_ns() - started_ns) // 1_000_000),
        "canonical_command": command["command"], "declared_effect": "repository_read_only",
        "actor_identity": "UNVERIFIED_LOCAL_PROCESS_CALLER",
        "invocation_origin": "LOCAL_CLI_PROCESS", "approval_granted_by_tool": False,
        "source_revision": revision["source_revision"],
        "source_revision_proof": revision["source_revision_proof"],
        "command_registry_sha256": registry_hash, "script_sha256": script_hash,
        "execution_result": result, "exit_code": return_code,
        "replay_admission_state": admission_state,
        "stdout_sha256": _sha(stdout), "stderr_sha256": _sha(stderr),
        "combined_output_sha256": _sha(stdout + b"\n--- stderr ---\n" + stderr),
        "output_truncated": len(stdout) == MAX_TOOL_OUTPUT or len(stderr) == MAX_TOOL_OUTPUT,
        "physical_target_observed": False, "live_device_proof": False,
    }
    event_id, state = _ingest_private(tool_id, provenance, stdout + b"\n--- stderr ---\n" + stderr, finding_root)
    return {"schema_version": SCHEMA, "tool_id": tool_id, "execution_result": result,
            "exit_code": return_code, "source_revision_proof": revision["source_revision_proof"],
            "private_event_id": event_id, "private_evidence_state": state,
            "output_sha256": _sha(stdout + b"\n--- stderr ---\n" + stderr),
            "host_effect_claimed": False}


def verify_invocation(event_id: str, finding_root: str | None = None) -> dict:
    """Verify the local private producer receipt and output against a registered tool.

    Local hash agreement does not authenticate the human/agent caller, prove
    current remote HEAD, or assert that a physical target changed.
    """
    if not isinstance(event_id, str) or not re.fullmatch(r"tool-invoke-[0-9a-f]{32}", event_id):
        raise NavigatorError("INVALID_EVENT_ID")
    root = (Path(finding_root).expanduser() if finding_root else _finding_root()).resolve()
    if (root == ROOT or ROOT in root.parents) and not (
        root == ROOT / "survey" / "output" or ROOT / "survey" / "output" in root.parents
    ):
        raise NavigatorError("TRACKED_EVIDENCE_PATH_FORBIDDEN")
    record = root / "private" / (event_id + ".json")
    receipt_file = root / "receipts" / (event_id + ".json")
    output_file = root / "tool-output" / (event_id + ".bin")
    for file in (record, receipt_file, output_file):
        if file.is_symlink() or not file.is_file():
            raise NavigatorError("PROVENANCE_ARTIFACT_MISSING")
    if record.stat().st_size > 48000 or receipt_file.stat().st_size > 8192 or output_file.stat().st_size > 2 * MAX_TOOL_OUTPUT + 100:
        raise NavigatorError("PROVENANCE_ARTIFACT_OVERSIZED")
    try:
        raw_event = record.read_bytes()
        receipt = json.loads(receipt_file.read_bytes())
        event = json.loads(raw_event)
        output = output_file.read_bytes()
    except (ValueError, UnicodeError, OSError) as exc:
        raise NavigatorError("PROVENANCE_ARTIFACT_INVALID") from exc
    if (not isinstance(receipt, dict)
            or receipt.get("private_evidence_state") != "PERSISTED_LOCAL"
            or receipt.get("event_sha256") != _sha(raw_event)):
        raise NavigatorError("PROVENANCE_RECEIPT_MISMATCH")
    if (not isinstance(event, dict) or event.get("schema_version") != "sas-finding-event/v1"
            or event.get("event_id") != event_id or event.get("event_type") != "FINDING_RECORDED"):
        raise NavigatorError("PROVENANCE_EVENT_IDENTITY_MISMATCH")
    finding = event.get("finding")
    if not isinstance(finding, dict) or not isinstance(finding.get("measurements"), dict):
        raise NavigatorError("PROVENANCE_EVENT_STRUCTURE_INVALID")
    observed = finding["measurements"].get("tool_invocation_v1")
    if not isinstance(observed, dict) or observed.get("schema_version") != RUN_SCHEMA:
        raise NavigatorError("PROVENANCE_INVOCATION_SCHEMA_INVALID")
    if observed.get("combined_output_sha256") != _sha(output):
        raise NavigatorError("PROVENANCE_OUTPUT_MISMATCH")
    selected_id = observed.get("registered_tool_id")
    host_observation = selected_id in HOST_VERIFICATION_SOURCES
    if selected_id in SAFE_EXECUTORS:
        code_relative = SAFE_EXECUTORS[selected_id]
        if observed.get("execution_adapter") != "EXACT_REGISTERED_OFFLINE":
            raise NavigatorError("PROVENANCE_ADAPTER_MISMATCH")
    elif host_observation:
        code_relative = HOST_VERIFICATION_SOURCES[selected_id]
        if (observed.get("execution_adapter") != "EXACT_REGISTERED_WINDOWS_READ_ONLY"
                or observed.get("proof_scope") != "LOCAL_HOST_READ_ONLY_OBSERVATION"
                or observed.get("driver_installed_or_changed") is not False
                or observed.get("service_changed") is not False
                or observed.get("approval_granted_by_tool") is not False):
            raise NavigatorError("PROVENANCE_HOST_EFFECT_MISMATCH")
    else:
        raise NavigatorError("PROVENANCE_UNREGISTERED_TOOL")
    registered, _ = _index()
    if selected_id not in registered:
        raise NavigatorError("PROVENANCE_UNREGISTERED_TOOL")
    code = ROOT / code_relative
    source_match = (code.is_file() and not code.is_symlink()
                    and observed.get("script_sha256") == _sha(code.read_bytes())
                    and observed.get("command_registry_sha256") ==
                    _sha((ROOT / REGISTRIES["commands"]).read_bytes()))
    if host_observation:
        source_match = source_match and observed.get("source_revision") == _git_head()["source_revision"]
    return {
        "schema_version": "sas-agent-tool-verification/v1",
        "event_id": event_id,
        "tool_id": selected_id,
        "event_integrity": "VERIFIED_LOCAL_HASH_RECEIPT",
        "output_integrity": "VERIFIED_LOCAL_SHA256",
        "current_source_binding": "MATCH" if source_match else "DIFFERS_OR_UNAVAILABLE",
        "identity_attribution": "UNVERIFIED_LOCAL_PROCESS_CALLER",
        "remote_source_attestation": False,
        "read_only_host_observation": (host_observation
                                        and observed.get("execution_result") == "EXIT_ZERO"),
        "host_effect_proven": False,
    }


def admit(request_path: str, finding_root: str | None = None) -> dict:
    spec = importlib.util.spec_from_file_location("sas_attempt_admission", ROOT / "harness/api/sas_attempt_admission.py")
    if spec is None or spec.loader is None:
        raise NavigatorError("REPLAY_ENGINE_UNAVAILABLE")
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    req = Path(request_path)
    if req.is_symlink() or req.stat().st_size > 4096:
        raise NavigatorError("INVALID_PRIVATE_REQUEST")
    try:
        request = json.loads(req.read_text(encoding="utf-8"))
        decision = policy.decide(request, policy._events(policy._root(finding_root)))
    except (ValueError, OSError, TypeError) as exc:
        raise NavigatorError("REPLAY_EVIDENCE_INVALID") from exc
    return {"schema_version": SCHEMA, "decision": decision,
            "permission_to_mutate": False, "effect": "READ_ONLY_ADMISSION_ONLY"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Existing SAS command tool navigator (read-only by default)")
    sub = parser.add_subparsers(dest="action", required=True)
    discover_p = sub.add_parser("discover")
    discover_p.add_argument("--domain", choices=("all", "harness", "evidence", "bluetooth", "android", "printer", "dock", "cc-reader", "cybernet", "deployment", "windows-services", "intel-drivers"), default="all")
    discover_p.add_argument("--intent")
    describe_p = sub.add_parser("describe")
    describe_p.add_argument("tool_id")
    run_p = sub.add_parser("run")
    run_p.add_argument("tool_id")
    run_p.add_argument("--timeout", type=int, default=90)
    run_p.add_argument("--finding-root", help="Approved private local Findings root (offline fixtures)")
    run_p.add_argument("--request", help="Private replay-admission request for a recurring incident")
    verify_p = sub.add_parser("verify")
    verify_p.add_argument("--event-id", required=True)
    verify_p.add_argument("--finding-root", help="Existing private Findings root")
    admit_p = sub.add_parser("admit")
    admit_p.add_argument("--request", required=True)
    admit_p.add_argument("--finding-root", help="Existing private SAS Findings root")
    args = parser.parse_args(argv)
    try:
        if args.action == "discover":
            payload = discover(args.domain, args.intent)
        elif args.action == "describe":
            payload = describe(args.tool_id)
        elif args.action == "run":
            payload = run(args.tool_id, args.timeout, args.finding_root, args.request)
        elif args.action == "verify":
            payload = verify_invocation(args.event_id, args.finding_root)
        else:
            payload = admit(args.request, args.finding_root)
        print(json.dumps(payload, sort_keys=True))
        return 0 if payload.get("execution_result", "EXIT_ZERO") == "EXIT_ZERO" and payload.get("decision", "ADMIT_READ_ONLY") == "ADMIT_READ_ONLY" else 2
    except (NavigatorError, OSError, ValueError, UnicodeError) as exc:
        print(json.dumps({"schema_version": SCHEMA, "status": "BLOCKED",
                          "reason": str(exc) if isinstance(exc, NavigatorError) else "UNAVAILABLE"}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
