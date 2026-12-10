#!/usr/bin/env python3
"""On-demand local MCP stdio adapter to existing SysAdminSuite agent tool navigator.

No network listener, daemon, generic shell, host/device mutation or credential
acquisition. JSON-RPC messages are newline-delimited. stdout is protocol only.
The existing navigator and registry are the sole tool/effect authorities.
"""
from __future__ import annotations

import json
import sys
from typing import Any

from harness.api import sas_agent_tool_navigator as navigator
from harness.api import sas_agent_tool_eval as tool_eval
from harness.api import sas_host_adapter as host_adapter

PROTOCOL_VERSION = "2025-11-25"
MAX_MESSAGE_BYTES = 65_536

TOOLS = (
    {
        "name": "sas_tools_discover",
        "description": "Discover existing, typed SysAdminSuite registered tools. Does not execute a command.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "domain": {
                    "type": "string",
                    "enum": ["all", "harness", "evidence", "bluetooth", "android",
                             "printer", "dock", "cc-reader", "cybernet", "deployment"],
                    "default": "all",
                },
                "intent": {"type": "string", "maxLength": 240},
            },
        },
    },
    {
        "name": "sas_tool_describe",
        "description": "Inspect one exact registered tool ID, effect and host-admission requirements.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {"tool_id": {"type": "string", "minLength": 1, "maxLength": 120}},
            "required": ["tool_id"],
        },
    },
    {
        "name": "sas_attempt_admit",
        "description": "Read existing private SAS findings to determine whether an action may be repeated. Never grants mutation authority.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "request": {"type": "string", "minLength": 1, "maxLength": 4096},
                "finding_root": {"type": "string", "maxLength": 4096},
            },
            "required": ["request"],
        },
    },
    {
        "name": "sas_invocation_verify",
        "description": "Verify private local invocation event, producer receipt, output digest and current source binding; no raw logs returned.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "event_id": {"type": "string", "minLength": 44, "maxLength": 44},
                "finding_root": {"type": "string", "maxLength": 4096},
            },
            "required": ["event_id"],
        },
    },
    {
        "name": "sas_tools_evaluate",
        "description": "Evaluate exact registry coverage, existing Windows tool admission, unknown command and unsafe-execution refusals; no host actions.",
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "sas_tools_benchmark",
        "description": "Measure read-only native discovery/describe p50 p95 p99 latency with explicit denominators, no invented SLA.",
        "inputSchema": {"type": "object", "additionalProperties": False,
                        "properties": {"iterations": {"type": "integer", "minimum": 1,
                                                       "maximum": 50}}},
    },
    {
        "name": "sas_local_readiness",
        "description": "Inspect local source/client/PowerShell availability without scanning hardware or starting host field operations.",
        "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}},
    },
    {
        "name": "sas_host_inspect",
        "description": "On an admitted Windows checkout, inspect Bluetooth, Windows Services or Intel drivers without mutation; raw output stays in existing private findings. Requires exact local Git HEAD.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "domain": {"type": "string", "enum": ["bluetooth", "windows-services", "intel-drivers"]},
                "expected_source_head": {"type": "string", "pattern": "^[0-9a-f]{40}$"},
            },
            "required": ["domain", "expected_source_head"],
        },
    },
    {
        "name": "sas_tool_run_offline",
        "description": "Run an exact reviewed registry-backed offline validator with private invocation provenance. Windows field tools are never executable here.",
        "inputSchema": {
            "type": "object", "additionalProperties": False,
            "properties": {
                "tool_id": {"type": "string", "minLength": 1, "maxLength": 120},
                "timeout_seconds": {"type": "integer", "minimum": 1, "maximum": 180},
                "finding_root": {"type": "string", "maxLength": 4096},
                "request": {"type": "string", "maxLength": 4096},
            },
            "required": ["tool_id"],
        },
    },
)
TOOL_BY_NAME = {tool["name"]: tool for tool in TOOLS}
PERMITTED_ARGS = {
    "sas_tools_discover": {"domain", "intent"},
    "sas_tool_describe": {"tool_id"},
    "sas_attempt_admit": {"request", "finding_root"},
    "sas_invocation_verify": {"event_id", "finding_root"},
    "sas_tools_evaluate": set(),
    "sas_tools_benchmark": {"iterations"},
    "sas_local_readiness": set(),
    "sas_host_inspect": {"domain", "expected_source_head"},
    "sas_tool_run_offline": {"tool_id", "timeout_seconds", "finding_root", "request"},
}
REQUIRED_ARGS = {
    "sas_tools_discover": set(),
    "sas_tool_describe": {"tool_id"},
    "sas_attempt_admit": {"request"},
    "sas_invocation_verify": {"event_id"},
    "sas_tools_evaluate": set(),
    "sas_tools_benchmark": set(),
    "sas_local_readiness": set(),
    "sas_host_inspect": {"domain", "expected_source_head"},
    "sas_tool_run_offline": {"tool_id"},
}


def _error(message_id: Any, code: int, reason: str) -> dict:
    return {"jsonrpc": "2.0", "id": message_id, "error": {"code": code, "message": reason}}


def _string(value: Any, field: str, *, required: bool = False, max_length: int = 4096) -> str | None:
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value or len(value) > max_length:
        raise ValueError("INVALID_" + field.upper())
    return value


def _call(name: str, args: dict) -> dict:
    if name not in TOOL_BY_NAME:
        raise ValueError("UNKNOWN_REGISTERED_MCP_TOOL")
    if not isinstance(args, dict) or set(args) - PERMITTED_ARGS[name] or not REQUIRED_ARGS[name] <= set(args):
        raise ValueError("INVALID_MCP_TOOL_ARGUMENTS")
    root = _string(args.get("finding_root"), "finding_root")
    if name == "sas_tools_discover":
        domain = args.get("domain", "all")
        if not isinstance(domain, str) or domain not in TOOL_BY_NAME[name]["inputSchema"]["properties"]["domain"]["enum"]:
            raise ValueError("INVALID_DOMAIN")
        intent = _string(args.get("intent"), "intent", max_length=240)
        return navigator.discover(domain, intent)
    if name == "sas_tool_describe":
        return navigator.describe(_string(args.get("tool_id"), "tool_id", required=True, max_length=120))
    if name == "sas_attempt_admit":
        return navigator.admit(_string(args.get("request"), "request", required=True), root)
    if name == "sas_invocation_verify":
        return navigator.verify_invocation(_string(args.get("event_id"), "event_id", required=True, max_length=44), root)
    if name == "sas_tools_evaluate":
        return tool_eval.evaluate()
    if name == "sas_tools_benchmark":
        iterations = args.get("iterations", 10)
        if type(iterations) is not int or not 1 <= iterations <= 50:
            raise ValueError("INVALID_ITERATIONS")
        return tool_eval.benchmark(iterations)
    if name == "sas_local_readiness":
        return tool_eval.readiness()
    if name == "sas_host_inspect":
        domain = _string(args.get("domain"), "domain", required=True, max_length=30)
        head = _string(args.get("expected_source_head"), "expected_source_head", required=True, max_length=40)
        return host_adapter.inspect(domain, head)
    timeout = args.get("timeout_seconds", 90)
    if type(timeout) is not int or not 1 <= timeout <= 180:
        raise ValueError("INVALID_TIMEOUT")
    return navigator.run(
        _string(args.get("tool_id"), "tool_id", required=True, max_length=120),
        timeout_seconds=timeout,
        finding_root=root,
        admission_request=_string(args.get("request"), "request"),
    )


def dispatch(raw: Any) -> dict | None:
    if not isinstance(raw, dict) or raw.get("jsonrpc") != "2.0":
        return _error(None, -32600, "INVALID_REQUEST")
    method = raw.get("method")
    if not isinstance(method, str):
        return _error(raw.get("id"), -32600, "INVALID_METHOD")
    if method.startswith("notifications/") and "id" not in raw:
        return None
    if "id" not in raw or type(raw["id"]) not in (int, str):
        return _error(None, -32600, "INVALID_REQUEST_ID")
    mid = raw["id"]
    params = raw.get("params", {})
    if method == "initialize":
        if not isinstance(params, dict):
            return _error(mid, -32602, "INVALID_INITIALIZE_PARAMS")
        return {"jsonrpc": "2.0", "id": mid,
                "result": {"protocolVersion": PROTOCOL_VERSION,
                           "capabilities": {"tools": {"listChanged": False}},
                           "serverInfo": {"name": "sysadminsuite-local-agent-tools",
                                          "version": "1.0.0"}}}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method != "tools/call":
        return _error(mid, -32601, "METHOD_NOT_FOUND")
    if not isinstance(params, dict) or set(params) - {"name", "arguments"}:
        return _error(mid, -32602, "INVALID_TOOL_PARAMS")
    try:
        name = params.get("name")
        if not isinstance(name, str):
            raise ValueError("MISSING_TOOL_NAME")
        value = _call(name, params.get("arguments", {}))
        result = {"content": [{"type": "text", "text": json.dumps(value, sort_keys=True)}],
                  "isError": value.get("execution_result") not in (None, "EXIT_ZERO") or
                             value.get("decision") not in (None, "ADMIT_READ_ONLY") or
                             value.get("tests", {}).get("failed", 0) != 0 or
                             any(x.get("failed", 0) for x in value.get("measurements", {}).values())}
        return {"jsonrpc": "2.0", "id": mid, "result": result}
    except (ValueError, navigator.NavigatorError, OSError, UnicodeError) as exc:
        reason = str(exc) if isinstance(exc, (ValueError, navigator.NavigatorError)) else "TOOL_UNAVAILABLE"
        # No exception stack, raw private paths, untrusted input or tool output in response.
        allowed_prefixes = ("INVALID_", "UNKNOWN_", "MISSING_", "NO_EXECUTOR_",
                            "SAFE_EXECUTOR_", "REPLAY_ADMISSION_", "CANONICAL_",
                            "COMMAND_", "OUTCOME_", "ROUTING_", "DUPLICATE_", "TIMEOUT_",
                            "FINDING_", "UNRECOGNIZED_", "AMBIGUOUS_", "REPLAY_", "TRACKED_", "PROVENANCE_",
                            "WINDOWS_", "SOURCE_HEAD_")
        if not reason.startswith(allowed_prefixes):
            reason = "TOOL_BLOCKED"
        return {"jsonrpc": "2.0", "id": mid,
                "result": {"content": [{"type": "text",
                                        "text": json.dumps({"status": "BLOCKED", "reason": reason})}],
                           "isError": True}}


def main() -> int:
    for raw in sys.stdin.buffer:
        if len(raw) > MAX_MESSAGE_BYTES:
            response = _error(None, -32600, "MESSAGE_TOO_LARGE")
        else:
            try:
                response = dispatch(json.loads(raw))
            except (ValueError, UnicodeError):
                response = _error(None, -32700, "PARSE_ERROR")
        if response is not None:
            sys.stdout.write(json.dumps(response, separators=(",", ":"), ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
