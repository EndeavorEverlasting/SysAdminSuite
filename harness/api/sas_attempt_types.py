#!/usr/bin/env python3
"""Shared typed SAS incident measurement admission (offline; no target effects).

The existing sas-finding-event/v1 remains the private event authority.
Only registered optional attempt/precondition measurements are typed here;
independent product-specific measurement fields remain owned by their producers.
"""
from __future__ import annotations

import re
from typing import Any

ATTEMPT_SCHEMA = "sas-attempt-evidence/v1"
PRECONDITION_SCHEMA = "sas-precondition-evidence/v1"
ATTEMPT_FIELDS = {"schema_version", "incident_id", "action_id", "preconditions_sha256", "outcome"}
PRECONDITION_FIELDS = {"schema_version", "incident_id", "preconditions_sha256"}
OUTCOMES = frozenset({"EXHAUSTED", "UNAVAILABLE", "FAILED", "SUCCEEDED", "REJECTED",
                      "BLOCKED_BY_CHECKOUT", "UNKNOWN", "AWAITING_APPROVAL"})
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9._-]{7,79}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def _id(value: Any) -> bool:
    return isinstance(value, str) and bool(IDENTIFIER.fullmatch(value))


def _digest(value: Any) -> bool:
    return isinstance(value, str) and bool(DIGEST.fullmatch(value))


def validate_measurements(measurements: Any) -> None:
    """Raise constant ValueError for malformed recognized measurements."""
    if not isinstance(measurements, dict):
        raise ValueError("INVALID_TYPED_MEASUREMENTS")
    attempt = measurements.get("attempt_v1")
    if "attempt_v1" in measurements:
        if (not isinstance(attempt, dict) or set(attempt) != ATTEMPT_FIELDS
                or attempt["schema_version"] != ATTEMPT_SCHEMA
                or not _id(attempt["incident_id"]) or not _id(attempt["action_id"])
                or not _digest(attempt["preconditions_sha256"])
                or not isinstance(attempt["outcome"], str)
                or attempt["outcome"] not in OUTCOMES):
            raise ValueError("INVALID_ATTEMPT_MEASUREMENT")
    change = measurements.get("precondition_v1")
    if "precondition_v1" in measurements:
        if (not isinstance(change, dict) or set(change) != PRECONDITION_FIELDS
                or change["schema_version"] != PRECONDITION_SCHEMA
                or not _id(change["incident_id"])
                or not _digest(change["preconditions_sha256"])):
            raise ValueError("INVALID_PRECONDITION_MEASUREMENT")
