#!/usr/bin/env python3
"""Read-only, repository-wide replay admission over existing private SAS finding events.

Does not probe devices, execute a proposed action, authorize mutations, or publish evidence.
Agent input and all event files stay local. CLI output contains only decision constants.
"""
from __future__ import annotations

import argparse
import importlib.util
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _typed_measurement_validator():
    source = ROOT / "harness/api/sas_attempt_types.py"
    spec = importlib.util.spec_from_file_location("sas_attempt_types", source)
    if spec is None or spec.loader is None:
        raise RuntimeError("TYPED_MEASUREMENT_VALIDATOR_UNAVAILABLE")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.validate_measurements


REQUEST_SCHEMA = "sas-attempt-admission-request/v1"
ATTEMPT_SCHEMA = "sas-attempt-evidence/v1"
STATE_SCHEMA = "sas-precondition-evidence/v1"
BLOCKED = frozenset({"EXHAUSTED", "UNAVAILABLE", "FAILED", "SUCCEEDED", "REJECTED", "BLOCKED_BY_CHECKOUT"})
ALLOWED_OUTCOMES = BLOCKED | {"UNKNOWN", "AWAITING_APPROVAL"}
PROVEN = frozenset({"observed_runtime", "locally_validated", "integration_validated"})
ID = re.compile(r"[a-z0-9][a-z0-9._-]{7,79}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


class EvidenceError(ValueError):
    pass


def _timestamp(value):
    if not isinstance(value, str):
        raise EvidenceError("INVALID_TIMESTAMP")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvidenceError("INVALID_TIMESTAMP") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise EvidenceError("INVALID_TIMESTAMP")
    return parsed.timestamp()


def _id(value):
    return isinstance(value, str) and bool(ID.fullmatch(value))


def _hash(value):
    return isinstance(value, str) and bool(DIGEST.fullmatch(value))


def _root(value):
    if value:
        path = Path(value).expanduser().resolve()
    elif os.name == "nt":
        path = (Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "SysAdminSuite" / "Evidence" / "Findings").resolve()
    else:
        path = (Path.home() / ".local" / "share" / "SysAdminSuite" / "Evidence" / "Findings").resolve()
    if (path == ROOT or ROOT in path.parents) and not (path == ROOT / "survey" / "output" or ROOT / "survey" / "output" in path.parents):
        raise EvidenceError("TRACKED_EVIDENCE_PATH_FORBIDDEN")
    return path


def _request(raw):
    if not isinstance(raw, dict) or set(raw) != {"schema_version", "incident_id", "action_id", "preconditions_sha256", "effect", "history_policy", "changed_precondition_event_id"}:
        raise EvidenceError("INVALID_REQUEST_FIELDS")
    if raw["schema_version"] != REQUEST_SCHEMA or not _id(raw["incident_id"]) or not _id(raw["action_id"]) or not _hash(raw["preconditions_sha256"]):
        raise EvidenceError("INVALID_REQUEST_IDENTITY")
    if raw["effect"] not in ("READ_ONLY", "MUTATION") or raw["history_policy"] not in ("REQUIRE_PRIOR_EVIDENCE", "VERIFIED_NEW_INCIDENT"):
        raise EvidenceError("INVALID_REQUEST_EFFECT")
    if raw["changed_precondition_event_id"] is not None and not _id(raw["changed_precondition_event_id"]):
        raise EvidenceError("INVALID_CHANGE_REFERENCE")
    return raw


def _events(root):
    directory = root / "private"
    if not directory.is_dir():
        return []
    paths = list(directory.glob("*.json"))
    if len(paths) > 1000:
        raise EvidenceError("EVENT_INDEX_TOO_LARGE")
    events = []
    for path in paths:
        if path.is_symlink() or path.stat().st_size > 48000:
            raise EvidenceError("UNTRUSTED_EVENT_FILE")
        try:
            raw_bytes = path.read_bytes()
            event = json.loads(raw_bytes)
            receipt_path = root / "receipts" / path.name
            if receipt_path.is_symlink():
                raise EvidenceError("UNTRUSTED_EVENT_RECEIPT")
            receipt = json.loads(receipt_path.read_bytes())
            if not isinstance(receipt, dict) or receipt.get("event_sha256") != hashlib.sha256(raw_bytes).hexdigest() or receipt.get("private_evidence_state") != "PERSISTED_LOCAL":
                raise EvidenceError("UNTRUSTED_EVENT_RECEIPT")
        except (ValueError, UnicodeError, OSError, RecursionError) as exc:
            raise EvidenceError("UNREADABLE_EVENT_FILE") from exc
        if not isinstance(event, dict) or event.get("schema_version") != "sas-finding-event/v1" or event.get("event_type") != "FINDING_RECORDED":
            raise EvidenceError("UNEXPECTED_EVENT_SCHEMA")
        if not _id(event.get("event_id")) or path.stem != event["event_id"] or not isinstance(event.get("finding"), dict):
            raise EvidenceError("UNTRUSTED_EVENT_IDENTITY")
        if not isinstance(event["finding"].get("measurements", {}), dict):
            raise EvidenceError("UNTRUSTED_MEASUREMENTS")
        try:
            _typed_measurement_validator()(event["finding"].get("measurements", {}))
        except (ValueError, OSError, RuntimeError) as exc:
            # Historical invalid records remain preserved and fail closed.
            raise EvidenceError("LEGACY_TYPED_EVENT_REQUIRES_REVIEW") from exc
        event["_time"] = _timestamp(event.get("occurred_at"))
        events.append(event)
    return events


def decide(request, events):
    """Pure selector; missing/corrupt history cannot be mistaken for a green light."""
    q = _request(request)
    attempts = []
    changes = {}
    incident_seen = False
    for event in events:
        measurements = event["finding"].get("measurements", {})
        att = measurements.get("attempt_v1")
        if att is not None:
            if not isinstance(att, dict) or set(att) != {"schema_version", "incident_id", "action_id", "preconditions_sha256", "outcome"}:
                raise EvidenceError("INVALID_ATTEMPT")
            if att["schema_version"] != ATTEMPT_SCHEMA or not _id(att["incident_id"]) or not _id(att["action_id"]) or not _hash(att["preconditions_sha256"]) or att["outcome"] not in ALLOWED_OUTCOMES:
                raise EvidenceError("INVALID_ATTEMPT")
            if att["incident_id"] == q["incident_id"]:
                incident_seen = True
                if att["action_id"] == q["action_id"]:
                    attempts.append((event["_time"], att))
        change = measurements.get("precondition_v1")
        if change is not None:
            if not isinstance(change, dict) or set(change) != {"schema_version", "incident_id", "preconditions_sha256"}:
                raise EvidenceError("INVALID_PRECONDITION")
            if change["schema_version"] != STATE_SCHEMA or not _id(change["incident_id"]) or not _hash(change["preconditions_sha256"]):
                raise EvidenceError("INVALID_PRECONDITION")
            if change["incident_id"] == q["incident_id"]:
                incident_seen = True
                if event.get("proof_level") in PROVEN:
                    changes[event["event_id"]] = (event["_time"], change["preconditions_sha256"])
    attempts.sort(key=lambda pair: pair[0])
    same = [a for _, a in attempts if a["preconditions_sha256"] == q["preconditions_sha256"]]
    if any(a["outcome"] == "REJECTED" for _, a in attempts):
        return "BLOCK_OPERATOR_REJECTION"
    if any(a["outcome"] == "AWAITING_APPROVAL" for a in same):
        return "AWAITING_APPROVAL"
    if any(a["outcome"] in BLOCKED for a in same):
        return "BLOCK_REPLAY"
    if same:
        return "HISTORY_UNRESOLVED"
    if attempts:
        ref = q["changed_precondition_event_id"]
        if not ref or ref not in changes:
            return "CHANGED_PRECONDITION_UNPROVEN"
        event_time, state_hash = changes[ref]
        if state_hash != q["preconditions_sha256"] or event_time <= attempts[-1][0]:
            return "CHANGED_PRECONDITION_UNPROVEN"
    elif not incident_seen:
        return "HISTORY_UNAVAILABLE"
    if q["effect"] == "MUTATION":
        return "REQUIRES_OPERATOR_APPROVAL"
    return "ADMIT_READ_ONLY"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only replay check over private SAS finding events")
    parser.add_argument("--request", required=True, help="Local JSON request file")
    parser.add_argument("--finding-root", help="Existing private SAS Findings evidence root")
    args = parser.parse_args(argv)
    try:
        payload = Path(args.request).read_bytes()
        if len(payload) > 4096:
            raise EvidenceError("OVERSIZED_REQUEST")
        decision = decide(json.loads(payload), _events(_root(args.finding_root)))
    except (EvidenceError, OSError, ValueError, TypeError, RecursionError):
        decision = "EVIDENCE_INVALID"  # Never echo private paths, events, IDs, or exceptions.
    print(json.dumps({"schema_version": "sas-attempt-admission-result/v1", "decision": decision}, sort_keys=True))
    return 0 if decision == "ADMIT_READ_ONLY" else 2


if __name__ == "__main__":
    raise SystemExit(main())
