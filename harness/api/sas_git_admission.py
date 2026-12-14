#!/usr/bin/env python3
"""Portable, fail-closed Git lifecycle admission over normalized evidence.

This is a deterministic decision surface, not a GitHub API client or an
authorization grant. The caller must independently gather current provider
and validator evidence; reported facts are not cryptographic attestations.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "sas-git-admission/v1"
SHA = re.compile(r"^[0-9a-f]{40}$")
ACTIONS = {"commit", "push", "merge"}


def _get(value: object, *keys: str) -> object:
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def assess(evidence: object) -> dict:
    """Report what is eligible based on supplied evidence, never execute Git."""
    reasons: list[str] = []
    if not isinstance(evidence, dict):
        return {"schema_version": VERSION, "decision": "HOLD",
                "reasons": ["INVALID_ENVELOPE"], "execution_performed": False}
    action = evidence.get("action")
    if evidence.get("schema_version") != VERSION:
        reasons.append("SCHEMA_MISMATCH")
    if not isinstance(action, str) or action not in ACTIONS:
        reasons.append("UNKNOWN_ACTION")
    repo = evidence.get("repository")
    if not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        reasons.append("REPOSITORY_UNRESOLVED")
    for key, code in (("branch_owned", "BRANCH_OWNERSHIP_UNKNOWN"),
                      ("changes_in_scope", "SCOPE_NOT_PROVED"),
                      ("no_private_or_secret_material", "PRIVACY_NOT_PROVED"),
                      ("no_unrelated_work_overwritten", "WORK_PRESERVATION_NOT_PROVED")):
        if _get(evidence, "scope", key) is not True:
            reasons.append(code)
    if _get(evidence, "authority", "git_write_granted") is not True:
        reasons.append("GIT_WRITE_NOT_AUTHORIZED")
    if _get(evidence, "authority", "force_push") is not False:
        reasons.append("FORCE_PUSH_UNRESOLVED")
    if _get(evidence, "authority", "live_target_mutation") is not False:
        reasons.append("TARGET_MUTATION_OUT_OF_SCOPE")

    if action == "merge":
        head = _get(evidence, "git", "head_sha")
        base = _get(evidence, "git", "base_sha")
        if not isinstance(head, str) or not SHA.fullmatch(head):
            reasons.append("HEAD_SHA_UNRESOLVED")
        if not isinstance(base, str) or not SHA.fullmatch(base):
            reasons.append("BASE_SHA_UNRESOLVED")
        if head == base:
            reasons.append("NO_CHANGE_TO_MERGE")
        for path, code in (
            (("git", "head_refreshed"), "HEAD_FRESHNESS_UNPROVED"),
            (("git", "base_refreshed"), "BASE_FRESHNESS_UNPROVED"),
            (("git", "mergeable"), "MERGEABILITY_UNPROVED"),
            (("verification", "dependencies_satisfied"), "DEPENDENCIES_UNPROVED"),
            (("verification", "scope_reviewed"), "DIFF_REVIEW_UNPROVED"),
            (("authority", "merge_granted"), "MERGE_NOT_AUTHORIZED"),
        ):
            if _get(evidence, *path) is not True:
                reasons.append(code)
        if _get(evidence, "git", "draft") is not False:
            reasons.append("DRAFT_OR_UNKNOWN")
        if _get(evidence, "authority", "protected_change") is not False:
            if _get(evidence, "authority", "separate_operator_approval") is not True:
                reasons.append("PROTECTED_CHANGE_REQUIRES_APPROVAL")
        checks = _get(evidence, "verification", "checks")
        if not isinstance(checks, list) or not checks:
            reasons.append("CHECKS_MISSING")
        else:
            required_seen = False
            for check in checks:
                if (not isinstance(check, dict)
                        or not isinstance(check.get("name"), str)
                        or not check["name"].strip()
                        or not isinstance(check.get("required"), bool)):
                    reasons.append("INVALID_CHECK")
                    continue
                if check["required"] is True:
                    required_seen = True
                if check.get("head_sha") != head:
                    reasons.append("STALE_CHECK")
                # Optional checks may be recorded, but real failing checks
                # are not dismissed as green merely because they are optional.
                if check.get("conclusion") != "success":
                    reasons.append("CHECK_NOT_GREEN")
            if not required_seen:
                reasons.append("REQUIRED_CHECK_NOT_PROVED")
        e2e = _get(evidence, "verification", "e2e")
        if not isinstance(e2e, dict):
            reasons.append("E2E_CLASSIFICATION_MISSING")
        elif e2e.get("applicable") is True:
            if e2e.get("head_sha") != head or e2e.get("passed") is not True:
                reasons.append("E2E_NOT_PROVED_ON_HEAD")
        elif e2e.get("applicable") is False:
            if not isinstance(e2e.get("reason"), str) or not e2e["reason"].strip():
                reasons.append("E2E_NOT_APPLICABLE_REASON_MISSING")
        else:
            reasons.append("E2E_APPLICABILITY_UNKNOWN")
        review = _get(evidence, "verification", "review")
        if not isinstance(review, dict) or review.get("approved") is not True:
            reasons.append("REVIEW_NOT_APPROVED")
        else:
            if review.get("head_sha") != head:
                reasons.append("REVIEW_NOT_ON_HEAD")
            author = review.get("author")
            reviewer = review.get("reviewer")
            if (not isinstance(author, str) or not isinstance(reviewer, str)
                    or not author.strip() or not reviewer.strip()
                    or author.strip().casefold() == reviewer.strip().casefold()
                    or review.get("independent") is not True):
                reasons.append("INDEPENDENT_REVIEW_UNPROVED")
        if _get(evidence, "verification", "provider_observed") is not True:
            reasons.append("PROVIDER_EVIDENCE_UNPROVED")

    reasons = list(dict.fromkeys(reasons))
    decision = "HOLD" if reasons else ("MERGE_ELIGIBLE" if action == "merge" else "GIT_WRITE_ELIGIBLE")
    return {
        "schema_version": VERSION,
        "action": action,
        "repository": repo,
        "decision": decision,
        "reasons": reasons,
        "head_sha": _get(evidence, "git", "head_sha") if action == "merge" else None,
        "execution_performed": False,
        "evidence_is_caller_reported": True,
        "next": ("independently verify the provider and perform an expected-head Git action"
                 if not reasons else "repair the listed admission gates"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="JSON evidence envelope")
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"))
        result = assess(payload)
    except (OSError, UnicodeError, ValueError, RecursionError):
        result = {"schema_version": VERSION, "decision": "HOLD",
                  "reasons": ["EVIDENCE_READ_OR_PARSE_FAILED"],
                  "execution_performed": False}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["decision"] != "HOLD" else 2


if __name__ == "__main__":
    sys.exit(main())
