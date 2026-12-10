"""Evidence-first Bluetooth recovery decision for SysAdminSuite agents.

This is a *pure* decision gate: it never unpairs, changes Windows settings,
starts discovery, or claims that a speaker produced audio. The Windows runtime
must execute an authorized action through its existing SasBluetooth front door
and provide fresh, exact-device readback before asking again.

See SysAdminSuite #580/#581 and MoonWake #1062 (Strangler consumer).
"""
from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping

SCHEMA = "sas.bluetooth-recovery-decision/v1"
HEX = re.compile(r"^[0-9a-f]{64}$")
STATES = {"YES", "NO", "UNKNOWN"}
STEPS = {"INSPECT", "RECONNECT", "REMOVE", "DISCOVER", "PAIR", "CONNECT", "AUDIO"}
INPUTS = {
    "schema", "target_ref", "witness_ref", "stage", "pairing_saved", "transport_connected",
    "windows_advertisement", "target_identity_matched", "pairable", "audio_endpoint",
    "audio_output_selected", "audible_playback", "radio_healthy", "working_input_preserved",
    "association_fault_verified", "reconnect_attempts", "authorization", "last_action",
    "last_effect", "effect_readback_ref",
}
FLAGS = {"reconnect", "remove", "pair", "connect", "select_audio"}


class DecisionError(ValueError):
    pass


def _validate(snapshot: Mapping) -> None:
    if not isinstance(snapshot, Mapping) or set(snapshot) != INPUTS:
        raise DecisionError("INVALID_SNAPSHOT_SCHEMA")
    if snapshot["schema"] != SCHEMA:
        raise DecisionError("UNSUPPORTED_SNAPSHOT_VERSION")
    for key in ("target_ref", "witness_ref"):
        if not isinstance(snapshot[key], str) or not HEX.fullmatch(snapshot[key]):
            raise DecisionError("UNSAFE_OR_MISSING_OPAQUE_REF:" + key)
    if snapshot["stage"] not in STEPS or snapshot["last_action"] not in (None, *STEPS):
        raise DecisionError("INVALID_STAGE")
    for key in ("pairing_saved", "transport_connected", "windows_advertisement",
                "target_identity_matched", "pairable", "audio_endpoint", "audio_output_selected",
                "audible_playback", "radio_healthy", "working_input_preserved",
                "association_fault_verified"):
        if snapshot[key] not in STATES:
            raise DecisionError("INVALID_EVIDENCE_VALUE:" + key)
    if type(snapshot["reconnect_attempts"]) is not int or not 0 <= snapshot["reconnect_attempts"] <= 100:
        raise DecisionError("INVALID_RECONNECT_COUNT")
    auth = snapshot["authorization"]
    if (not isinstance(auth, dict) or set(auth) != {"target_ref", "actions", "source", "scope_ref"}
            or not isinstance(auth["actions"], list) or len(set(auth["actions"])) != len(auth["actions"])
            or any(a not in FLAGS for a in auth["actions"]) or
            auth["source"] not in ("OPERATOR_EXPLICIT", "NONE") or
            not isinstance(auth["scope_ref"], str) or
            (auth["scope_ref"] and not HEX.fullmatch(auth["scope_ref"])) or
            (auth["target_ref"] not in (None, snapshot["target_ref"]))):
        raise DecisionError("INVALID_AUTHORIZATION")
    if auth["source"] == "NONE" and auth["actions"]:
        raise DecisionError("UNAUTHORIZED_ACTION_GRANT")
    if auth["actions"] and (auth["target_ref"] != snapshot["target_ref"] or not auth["scope_ref"]):
        raise DecisionError("UNBOUND_ACTION_GRANT")
    if snapshot["last_effect"] not in ("NONE", "UNKNOWN", "CONFIRMED", "FAILED"):
        raise DecisionError("INVALID_EFFECT_STATE")
    receipt = snapshot["effect_readback_ref"]
    if not (receipt is None or isinstance(receipt, str) and HEX.fullmatch(receipt)):
        raise DecisionError("INVALID_READBACK_REF")
    if snapshot["last_action"] is None and snapshot["last_effect"] != "NONE":
        raise DecisionError("EFFECT_WITHOUT_ACTION")
    if snapshot["last_effect"] == "CONFIRMED" and receipt is None:
        raise DecisionError("MISSING_EFFECT_READBACK")


def decide(snapshot: Mapping) -> dict:
    """Return the *next unproven gate*, never an inferred Bluetooth operation.

    Replays with a pending/unknown mutation refuse to continue rather than
    repeating potentially consequential external side effects.
    """
    _validate(snapshot)
    s = snapshot
    grants = s["authorization"]["actions"]

    def result(action, reason, *, grant=None, terminal=False, path="UNDECIDED"):
        allowed = grant is None or grant in grants
        return {"schema": SCHEMA, "target_ref": s["target_ref"], "next_action": action if allowed else "HOLD_AUTHORIZATION",
                "requested_action": action, "reason": reason if allowed else "EXPLICIT_EXACT_TARGET_APPROVAL_REQUIRED",
                "grant_required": grant, "declared_grant_matches": allowed, "host_grant_admission": "NOT_VERIFIED",
                "terminal": terminal and allowed, "path": path,
                "proof": "REPORTED_AUDIO_UNVERIFIED" if terminal and allowed else "NEXT_GATE_ONLY",
                "effect_authority": "NONE", "strangler_step": action if allowed else "AUTHORIZATION_BOUNDARY"}

    if s["last_action"] and s["last_effect"] == "UNKNOWN":
        return result("RECONCILE_LAST_EFFECT", "UNKNOWN_EFFECT_MUST_NOT_BE_REPLAYED")
    if s["last_action"] and s["last_effect"] == "CONFIRMED" and not s["effect_readback_ref"]:
        raise DecisionError("CONFIRMED_EFFECT_NOT_WITNESSED")
    if s["last_action"] == "REMOVE" and s["last_effect"] in ("FAILED", "CONFIRMED") and s["pairing_saved"] != "NO":
        return result("RECONCILE_ASSOCIATION_REMOVAL", "DO_NOT_REPEAT_REMOVE_WITHOUT_POST_REMOVAL_ASSOCIATION_READBACK")
    if s["last_action"] == "PAIR" and s["last_effect"] in ("FAILED", "CONFIRMED") and s["pairing_saved"] != "YES":
        return result("RECONCILE_PAIRING", "DO_NOT_REPEAT_PAIR_WITHOUT_POST_PAIR_ASSOCIATION_READBACK")
    if s["radio_healthy"] != "YES":
        return result("TRACE_RADIO", "RADIO_HEALTH_NOT_ESTABLISHED")
    if s["target_identity_matched"] != "YES":
        return result("TRACE_TARGET", "NO_EXACT_DEVICE_IDENTITY_WITNESS")
    if s["working_input_preserved"] != "YES":
        return result("HOLD_OTHER_INPUT", "WORKING_MOUSE_OR_INPUT_BASELINE_UNVERIFIED")
    if s["audible_playback"] == "YES":
        if all(s[k] == "YES" for k in ("pairing_saved", "transport_connected", "audio_endpoint", "audio_output_selected")):
            return result("REQUEST_INDEPENDENT_AUDIO_ACCEPTANCE", "REPORTED_AUDIO_NEEDS_TRUSTED_WITNESS", path="AUDIO_VERIFICATION")
        return result("RECONCILE_CONTRADICTION", "AUDIO_WITNESS_CONTRADICTS_TRANSPORT_STATE")
    if s["pairing_saved"] == "UNKNOWN":
        return result("INSPECT_ASSOCIATION", "PAIRED_STATE_UNOBSERVED")
    if s["pairing_saved"] == "YES":
        if s["transport_connected"] == "UNKNOWN":
            return result("INSPECT_TRANSPORT", "TRANSPORT_STATE_MUST_BE_OBSERVED_BEFORE_ANY_REMOVAL", path="CONNECTION_RECOVERY")
        if s["transport_connected"] == "YES":
            if s["audio_endpoint"] != "YES":
                return result("TRACE_AUDIO_ENDPOINT", "CONNECTED_BUT_AUDIO_ENDPOINT_UNPROVEN", path="CONNECTION_RECOVERY")
            if s["audio_output_selected"] != "YES":
                return result("SELECT_EXACT_AUDIO_OUTPUT", "ENDPOINT_NOT_SELECTED", grant="select_audio", path="CONNECTION_RECOVERY")
            return result("VERIFY_AUDIBLE_AUDIO", "TRANSPORT_IS_NOT_PHYSICAL_PLAYBACK", path="CONNECTION_RECOVERY")
        if s["reconnect_attempts"] < 2 or s["association_fault_verified"] != "YES":
            if s["windows_advertisement"] == "NO":
                return result("TRACE_WINDOWS_DISCOVERY", "SAVED_DEVICE_NOT_VISIBLE_DURING_DISCOVERY", path="CONNECTION_RECOVERY")
            if s["transport_connected"] == "UNKNOWN":
                return result("INSPECT_TRANSPORT", "TRANSPORT_STATE_UNOBSERVED", path="CONNECTION_RECOVERY")
            return result("RECONNECT_SAVED", "PRESERVE_ASSOCIATION_FIRST", grant="reconnect", path="CONNECTION_RECOVERY")
        # Destructive association removal is *never* inferred from a generic failed connect.
        return result("REMOVE_EXACT_ASSOCIATION", "VERIFIED_ASSOCIATION_FAULT_AND_RECONNECT_EXHAUSTED",
                      grant="remove", path="PAIRING_RECOVERY")
    if s["windows_advertisement"] != "YES":
        return result("DISCOVER_EXACT_TARGET", "FRESH_WINDOWS_ADVERTISEMENT_NOT_OBSERVED", path="PAIRING_RECOVERY")
    if s["pairable"] != "YES":
        return result("INSPECT_PAIRABILITY", "FRESH_TARGET_NOT_YET_PAIRABLE", path="PAIRING_RECOVERY")
    if s["transport_connected"] == "YES":
        return result("RECONCILE_CONTRADICTION", "UNPAIRED_BUT_TRANSPORT_CONNECTED")
    return result("PAIR_EXACT_TARGET", "EXACT_FRESH_TARGET_READY_FOR_PAIRING", grant="pair", path="PAIRING_RECOVERY")


def main() -> int:
    try:
        print(json.dumps(decide(json.load(sys.stdin)), sort_keys=True))
    except (DecisionError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "next_action": "HOLD_INVALID_EVIDENCE",
                          "reason": str(exc), "effect_authority": "NONE"}, sort_keys=True))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
