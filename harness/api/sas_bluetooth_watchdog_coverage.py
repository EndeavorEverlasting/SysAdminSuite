"""Read-only speaker watchdog coverage from existing private receipts (#564/#608).

A scheduled task or a fresh heartbeat is not evidence of physical audio. This
reader never launches or installs a watcher, or modifies a receipt or device.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = "sas.bluetooth-watchdog-coverage/v1"
RECEIPT = "sas.bluetooth-silent-audio-recovery/v1"
SHA = re.compile(r"[0-9a-f]{40}")
MAX_BYTES = 2 * 1024 * 1024


def _utc(value):
    if not isinstance(value, str):
        raise ValueError("timestamp missing")
    stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if stamp.tzinfo is None or stamp.utcoffset() is None:
        raise ValueError("timestamp must be offset aware")
    return stamp.astimezone(timezone.utc)


def evaluate(root: Path, *, commit: str, target: str, now: datetime, max_age: int = 360) -> dict:
    """Report source-bound heartbeat freshness, not task ownership or audio.

    The watchdog writes idle receipts to a rolling file and action receipts to
    individual run directories. Neither can be omitted from the freshness gate.
    A damaged/newer receipt must not be hidden by an older valid heartbeat.
    """
    if not isinstance(commit, str) or not SHA.fullmatch(commit):
        raise ValueError("expected full source commit")
    if not isinstance(target, str) or not target or len(target) > 256:
        raise ValueError("expected exact target")
    if type(max_age) is not int or not 1 <= max_age <= 3600:
        raise ValueError("invalid maximum age")
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be offset aware")
    now = now.astimezone(timezone.utc)
    result = {"schema": SCHEMA, "expected_commit": commit, "status": "NO_HEARTBEAT",
              "task_state": "NOT_OBSERVED", "physical_audio": "NOT_OBSERVED",
              "mouse_protection": "NOT_OBSERVED", "effect_authority": "NONE"}
    if root.is_symlink():
        raise ValueError("untrusted evidence root")
    if not root.is_dir():
        return result
    entries = [root / "silent-audio-last-check.json"]
    entries += list(root.glob("silent-audio-*/silent-audio-receipt.json"))
    candidates = []
    bad = []
    other_targets = 0
    for path in entries:
        try:
            if not path.exists():
                continue
            if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
                raise ValueError("untrusted receipt path")
            mtime = path.stat().st_mtime
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("oversize receipt")
            item = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(item, dict) or item.get("schema") != RECEIPT:
                raise ValueError("invalid receipt schema")
            if not isinstance(item.get("target"), str) or not item["target"]:
                raise ValueError("missing target")
            if item["target"] != target:
                other_targets += 1
                continue
            stamp = _utc(item.get("heartbeat_utc"))
            if stamp > now:
                raise ValueError("future heartbeat")
            source = item.get("runtime_commit")
            if not isinstance(source, str) or not SHA.fullmatch(source):
                raise ValueError("missing runtime commit")
            if not isinstance(item.get("outcome"), str) or not re.fullmatch(r"[A-Z0-9_]{1,100}", item["outcome"]):
                raise ValueError("missing outcome")
            candidates.append((stamp, mtime, source, item["outcome"]))
        except (OSError, ValueError, TypeError):
            try:
                bad.append(path.stat().st_mtime)
            except OSError:
                bad.append(float("inf"))
    result["valid_receipts"] = len(candidates)
    result["unreadable_receipts"] = len(bad)
    result["other_target_receipts"] = other_targets
    if not candidates:
        if bad:
            result["status"] = "HEARTBEAT_UNREADABLE"
        return result
    stamp, mtime, source, outcome = max(candidates)
    if any(c[0] == stamp and c[2:] != (source, outcome) for c in candidates):
        result["status"] = "HEARTBEAT_AMBIGUOUS"
        return result
    age = (now - stamp).total_seconds()
    result.update(heartbeat_utc=stamp.isoformat(), age_seconds=age,
                  observed_commit=source, last_outcome=outcome)
    if any(t >= mtime for t in bad):
        result["status"] = "HEARTBEAT_UNREADABLE"
    elif source != commit:
        result["status"] = "WRONG_RUNTIME_COMMIT"
    elif age > max_age:
        result["status"] = "HEARTBEAT_STALE"
    else:
        result["status"] = "RECENT_CYCLE_OBSERVED"
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-root", required=True, type=Path)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--expected-target", required=True)
    parser.add_argument("--max-age-seconds", type=int, default=360)
    args = parser.parse_args()
    try:
        result = evaluate(args.evidence_root, commit=args.expected_commit,
                          target=args.expected_target, now=datetime.now(timezone.utc),
                          max_age=args.max_age_seconds)
    except (ValueError, OSError):
        print(json.dumps({"schema": SCHEMA, "status": "INVALID_EVIDENCE",
                          "effect_authority": "NONE"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "RECENT_CYCLE_OBSERVED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
