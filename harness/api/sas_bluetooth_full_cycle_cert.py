"""Pure source-level auditor for local, private Bluetooth full-cycle receipts.

This reader never changes Windows Bluetooth state and cannot authenticate
the operator, a host, audio heard, or a provider from agent-authored fields.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

SCHEMA = "sas-bluetooth-full-cycle-cert/v1"
STEPS = ("SOURCE", "BASELINE", "OPERATOR_APPROVAL", "PROFILE_BACKUP",
         "CACHE_BACKUP", "UNPAIR", "ASSOCIATION_ABSENCE", "STALE_PEER_EVICTION",
         "FRESH_DISCOVERY", "FRESH_PAIR", "FINAL_PAIRING", "AUDIO_ENDPOINT",
         "PROTECTED_INPUT")
SHA = re.compile(r"\A[0-9a-f]{64}\Z")
STATUS = {"PASS", "NOT_EXECUTED", "NOT_EXERCISED", "FAIL", "UNKNOWN_OR_FAIL",
          "CANDIDATE_NOT_PHYSICAL_PROOF", "NOT_OBSERVED",
          "PRESENT_NOT_PHYSICALLY_CONFIRMED", "LOCAL_INTERACTIVE_CONFIRMED"}


class EvidenceError(ValueError):
    pass


def evaluate(data: dict) -> dict:
    """Gate-level evidence classification; original audio must be independent."""
    if not isinstance(data, dict) or data.get("Schema") != SCHEMA:
        raise EvidenceError("UNSUPPORTED_OR_MISSING_RECEIPT")
    if data.get("Action") not in ("inspect", "execute"):
        raise EvidenceError("INVALID_ACTION")
    if data.get("Target") != "EXACT_LOCAL_PRIVATE":
        raise EvidenceError("RAW_OR_UNBOUND_TARGET")
    stages = data.get("Stages")
    if not isinstance(stages, list) or len(stages) > 24:
        raise EvidenceError("INVALID_STAGES")
    parsed = {}
    previous = None
    last = -1
    for row in stages:
        if not isinstance(row, dict) or set(row) != {"Stage", "Status", "Note", "AtUtc"}:
            raise EvidenceError("MALFORMED_STAGE")
        name, state, at = row["Stage"], row["Status"], row["AtUtc"]
        if name not in STEPS + ("ERROR",) or state not in STATUS | {"HELD"}:
            raise EvidenceError("UNKNOWN_STAGE")
        if name in parsed:
            raise EvidenceError("DUPLICATE_STAGE")
        if name != "ERROR":
            i = STEPS.index(name)
            if i <= last:
                raise EvidenceError("OUT_OF_ORDER_STAGE")
            last = i
        try:
            t = datetime.fromisoformat(at.replace("Z", "+00:00"))
            if t.tzinfo is None:
                raise ValueError("naive")
            if previous is not None and t < previous:
                raise EvidenceError("NON_MONOTONIC_STAGE_TIME")
            previous = t
        except (TypeError, AttributeError, ValueError) as exc:
            raise EvidenceError("INVALID_STAGE_TIMESTAMP") from exc
        parsed[name] = state
    ok = lambda name, val="PASS": parsed.get(name) == val
    source = ok("SOURCE") and ok("BASELINE") and data.get(
        "SourceAdmission") == "LOCAL_CHECKOUT_SHA_ONLY_NOT_PROVIDER_AUTHENTICATED"
    preflight = source and data.get("Action") == "inspect" and data.get(
        "Result") == "READ_ONLY_PREFLIGHT_COMPLETE"
    grant = ok("OPERATOR_APPROVAL", "LOCAL_INTERACTIVE_CONFIRMED")
    paired = (source and grant and data.get("Action") == "execute" and ok("UNPAIR") and ok("ASSOCIATION_ABSENCE")
              and ok("FRESH_DISCOVERY") and ok("FRESH_PAIR")
              and ok("FINAL_PAIRING") and ok("AUDIO_ENDPOINT", "CANDIDATE_NOT_PHYSICAL_PROOF") and data.get("Result") == "PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING" and parsed.get("STALE_PEER_EVICTION") in {"PASS", "NOT_EXERCISED"} and ok("PROTECTED_INPUT",
                                             "PRESENT_NOT_PHYSICALLY_CONFIRMED"))
    evicted = (source and grant and data.get("Action") == "execute" and ok("CACHE_BACKUP")
               and ok("STALE_PEER_EVICTION") and ok("ASSOCIATION_ABSENCE")
               and ok("FRESH_DISCOVERY") and ok("FRESH_PAIR")
               and ok("FINAL_PAIRING") and ok("AUDIO_ENDPOINT", "CANDIDATE_NOT_PHYSICAL_PROOF") and data.get("Result") == "PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING" and ok("PROTECTED_INPUT",
                                              "PRESENT_NOT_PHYSICALLY_CONFIRMED"))
    # The operator's original stale-cache fault needs actual cache eviction.
    full_stale = evicted and data.get("Result") == "PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING"
    # Neither a screenshot, paired status nor an audio endpoint list proves
    # acoustic output. Trusted independent acceptance is a separate owner.
    physical_audio = "UNVERIFIED"
    return {
        "schema": "sas-bluetooth-full-cycle-audit/v1",
        "read_only_preflight": preflight,
        "code_only_repair_after_local_console_approval": paired or full_stale,
        "native_unpair_repair": paired,
        "exact_stale_cache_eviction_and_repair": full_stale,
        "cache_step": parsed.get("STALE_PEER_EVICTION", "NOT_RUN"),
        "audio_endpoint": parsed.get("AUDIO_ENDPOINT", "NOT_RUN"),
        "physical_audio": physical_audio,
        "independent_host_origin": "NOT_AUTHENTICATED",
        "full_parent_certified": False,
        "result": data.get("Result"),
        "next": ("TRUSTED_NATIVE_AUDIO_AND_HOST_ADMISSION" if full_stale
                 else "LIVE_EXACT_STALE_ASSOCIATION_REPAIR" if paired
                 else "EXACT_HOST_PREFLIGHT" if not preflight else "SCOPED_LIVE_AUTHORIZATION"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, help="Original private result.json")
    args = parser.parse_args()
    try:
        if args.receipt.stat().st_size > 250_000:
            raise EvidenceError("RECEIPT_OVERSIZED")
        parsed = json.loads(args.receipt.read_text(encoding="utf-8-sig"))
        answer = evaluate(parsed)
        print(json.dumps(answer, sort_keys=True, indent=2))
        return 0 if answer["read_only_preflight"] or answer["code_only_repair_after_local_console_approval"] else 2
    except (OSError, json.JSONDecodeError, EvidenceError) as exc:
        print(json.dumps({"schema": "sas-bluetooth-full-cycle-audit/v1",
                          "result": "INVALID_EVIDENCE", "reason": str(exc),
                          "full_parent_certified": False}, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
