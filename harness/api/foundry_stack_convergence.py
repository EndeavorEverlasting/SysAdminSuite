#!/usr/bin/env python3
"""Foundry v2.3 ordered mainline-convergence ontology.

Pure provider-evidence admission plus an injected, trusted publisher. A candidate
branch may evaluate but NEVER grants itself host credentials or merge permission.
The caller must bind provider GETs and independent tests to the exact PR head.
"""
from __future__ import annotations

import re

SCHEMA = "moonwake.foundry-stack-convergence/v1"
HEX = re.compile(r"[0-9a-f]{40}\Z")
STAGES = ("SOURCE", "REPAIR", "TEST", "REVIEW", "AUTHORITY", "PUBLISH", "READBACK")


class StackError(ValueError):
    pass


def _valid(entry: object) -> bool:
    return (isinstance(entry, dict) and set(entry) == {
        "pr", "predecessor_pr", "head", "base", "expected_base", "source_verified",
        "merged", "mergeable", "review", "tests", "authority", "checks"}
        and type(entry["pr"]) is int and entry["pr"] > 0
        and (entry["predecessor_pr"] is None or
             type(entry["predecessor_pr"]) is int and entry["predecessor_pr"] > 0)
        and isinstance(entry["head"], str) and HEX.fullmatch(entry["head"])
        and isinstance(entry["base"], str) and bool(entry["base"].strip())
        and isinstance(entry["expected_base"], str) and bool(entry["expected_base"].strip())
        and type(entry["source_verified"]) is bool
        and type(entry["merged"]) is bool
        and type(entry["mergeable"]) is bool
        and isinstance(entry["review"], dict)
        and isinstance(entry["tests"], dict)
        and isinstance(entry["authority"], dict)
        and isinstance(entry["checks"], dict))


def diagnose(entry: dict) -> dict:
    """One exact-head stage and causal next action; never mergeable == merged."""
    if not _valid(entry):
        raise StackError("INVALID_STACK_RECORD")
    pr, sha = entry["pr"], entry["head"]
    result = {"schema_version": SCHEMA, "pr": pr, "current_pr": pr, "head_sha": sha,
              "merged": False, "effect_performed": False}
    if entry["merged"]:
        if entry["checks"].get("main_readback") is True:
            return {**result, "merged": True, "stage": "READBACK",
                    "state": "MERGED_MAIN_READBACK", "next_action": None}
        return {**result, "stage": "READBACK", "state": "HOLD",
                "reason": "MERGED_PR_MAIN_ANCESTRY_NOT_OBSERVED",
                "next_action": "VERIFY_GITHUB_MAIN_ANCESTRY"}
    if not entry["source_verified"] or entry["base"] != entry["expected_base"]:
        return {**result, "stage": "SOURCE", "state": "HOLD",
                "reason": "SOURCE_OR_PARENT_BASE_DRIFT",
                "next_action": "RECOVER_EXACT_HEAD_AND_DEPENDENCY_BASE"}
    if entry["review"].get("unresolved_findings") is not False:
        return {**result, "stage": "REPAIR", "state": "WORK_REQUIRED",
                "reason": "UNRESOLVED_OR_UNVERIFIED_REVIEW_FINDINGS",
                "next_action": "REPAIR_FINDINGS_RETEST_REVIEW"}
    # Retarget an integrated predecessor's child *before* demanding tests or
    # approval on a feature base that will no longer be its review base.
    if entry["base"] != "main":
        return {**result, "stage": "PUBLISH", "state": "WORK_REQUIRED",
                "reason": "STACKED_CHILD_NOT_TARGETING_MAIN",
                "next_action": "RETARGET_CHILD_TO_MAIN_REQUALIFY_HEAD_AND_REVIEWS"}
    t = entry["tests"]
    if (t.get("head_sha") != sha or t.get("executed") is not True
            or t.get("passed") is not True or t.get("isolated") is not True):
        return {**result, "stage": "TEST", "state": "WORK_REQUIRED",
                "reason": "EXACT_HEAD_EXECUTED_ISOLATED_TESTS_MISSING",
                "next_action": "RUN_TRUSTED_SHA_BOUND_TESTS"}
    # V2.5: do not invent a universal review veto. Protected paths keep
    # independent exact-head approval; an unprotected routine path may use
    # the trusted-main, explicitly qualified deferred-review allowance.
    # The allowance is not APPROVED and never derives from mergeable:true.
    review = entry["review"]
    auth = entry["authority"]
    approved = (review.get("approved_head") == sha
                and review.get("independent") is True
                and review.get("changes_requested") is False)
    deferred = (auth.get("risk") == "ROUTINE"
                and auth.get("standing_grant") is True
                and auth.get("review_fallback_qualified") is True
                and auth.get("trusted_main_policy_verified") is True
                and review.get("changes_requested") is False
                and review.get("unresolved_findings") is False)
    if not (approved or deferred):
        return {**result, "stage": "REVIEW", "state": "WORK_REQUIRED",
                "reason": "EXACT_HEAD_REVIEW_OR_QUALIFIED_ROUTINE_FALLBACK_MISSING",
                "next_action": "QUALIFY_ACTUAL_REVIEW_POLICY_OR_OBTAIN_APPROVAL"}
    # Repository identity is provider-bound, not a hard-coded Windows/MoonWake
    # destination. The trusted publisher still rechecks the actual target.
    owner_valid = (auth.get("owner") == "EndeavorEverlasting/Moonwake"
                   or (isinstance(auth.get("owner"), str)
                       and bool(auth["owner"].strip())
                       and auth.get("provider_verified_repository") == auth["owner"]
                       and auth.get("provider_identity_authenticated") is True))
    if not (owner_valid
            and auth.get("allowed_action") == "MERGE_MAIN"
            and auth.get("scope_approved") is True
            and (auth.get("risk") == "ROUTINE" and auth.get("standing_grant") is True
                 or auth.get("risk") == "PROTECTED"
                 and auth.get("task_specific_grant") is True)):
        return {**result, "stage": "AUTHORITY", "state": "HOLD",
                "reason": "SCOPE_SPECIFIC_PROTECTED_MERGE_AUTHORITY_UNPROVED",
                "next_action": "RECOVER_EXISTING_OWNER_GRANT_OR_REAL_APPROVAL"}
    checks = entry["checks"]
    if checks.get("required_provider_checks") is not True:
        return {**result, "stage": "PUBLISH", "state": "HOLD",
                "reason": "PROVIDER_REQUIRED_CHECKS_UNVERIFIED",
                "next_action": "QUALIFY_ACTUAL_PROVIDER_REQUIRED_CHECKS"}
    if not entry["mergeable"]:
        return {**result, "stage": "PUBLISH", "state": "WORK_REQUIRED",
                "reason": "PR_NOT_MERGEABLE",
                "next_action": "RESOLVE_CONFLICTS_WITHOUT_LOSING_PROOF"}
    return {**result, "stage": "PUBLISH", "state": "READY_FOR_TRUSTED_PUBLISHER",
            "reason": None, "next_action": "EXECUTE_TRUSTED_MERGE_AND_MAIN_READBACK",
            "risk": auth["risk"],
            "review_disposition": "APPROVED" if approved else "REVIEW_DEFERRED_NOT_APPROVED"}


def walk(records: list[dict], *, execute: bool = False, trusted_publisher=None,
         authenticated_readback=None) -> dict:
    """Enforce predecessor order; execute at most one qualified merge per call.

    Both supplied callbacks must come from separately admitted trusted runtime.
    A source-only candidate may inspect state, never acquire those capabilities.
    """
    if (not isinstance(records, list) or not records or len(records) > 32
            or any(not _valid(item) for item in records)
            or len({item["pr"] for item in records}) != len(records)
            or records[0]["predecessor_pr"] is not None
            or any(records[i]["predecessor_pr"] != records[i - 1]["pr"]
                   for i in range(1, len(records)))):
        raise StackError("INVALID_ORDERED_FOUNDRY_STACK")
    # Predecessors must already have provider main readback before a child merge.
    for position, item in enumerate(records):
        verdict = diagnose(item)
        if verdict["state"] == "MERGED_MAIN_READBACK":
            continue
        if position and records[position - 1]["merged"] is not True:
            # This branch may still be independently repaired/tested.
            return {"schema_version": SCHEMA, "state": "DEPENDENCY_WORK_REQUIRED",
                    "current_pr": item["pr"], "blocked_on_pr": records[position - 1]["pr"],
                    "next_action": "REPAIR_AND_INTEGRATE_PREDECESSOR_FIRST",
                    "effect_performed": False}
        if verdict["state"] != "READY_FOR_TRUSTED_PUBLISHER":
            return {**verdict, "blocked_on_pr": item["pr"]}
        if not execute:
            return verdict
        if not callable(trusted_publisher) or not callable(authenticated_readback):
            raise StackError("TRUSTED_MERGE_AND_READBACK_ADAPTER_REQUIRED")
        # An effectful PUT may succeed even when its response is lost. Always
        # attempt independently authenticated readback once after dispatch,
        # including when the publisher raises or the readback transport fails.
        # No automatic retry is allowed after an ambiguous effect.
        try:
            merged = trusted_publisher(item["pr"], item["head"])
        except Exception:
            merged = None
        try:
            read = authenticated_readback(item["pr"], item["head"])
        except Exception:
            read = None
        # Provider ancestry is authoritative even when the publisher timed out.
        if (not isinstance(read, dict) or read.get("provider_verified") is not True
                or read.get("candidate_sha") != item["head"]
                or read.get("parent_accepted") is not True
                or not isinstance(read.get("main_sha"), str)
                or not HEX.fullmatch(read["main_sha"])):
            return {**verdict, "state": "EFFECT_UNKNOWN",
                    "reason": "MERGE_DISPATCH_WITHOUT_CONFIRMED_MAIN_READBACK",
                    "effect_performed": True,
                    "next_action": "READ_PROVIDER_BEFORE_ANY_RETRY"}
        return {**verdict, "state": "MERGED_MAIN_READBACK", "merged": True,
                "effect_performed": True, "main_sha": read["main_sha"],
                "next_action": "REQUALIFY_NEXT_STACK_DEPENDENCY"}
    return {"schema_version": SCHEMA, "state": "ALL_PRS_MERGED_MAIN_READBACK",
            "merged_count": len(records), "effect_performed": False,
            "next_action": "CERTIFY_NATIVE_ACTIVATION_SEPARATELY"}


def converge_authorized_stack(records: list[dict], *, execute: bool = False,
                              trusted_publisher=None, authenticated_readback=None,
                              refresh_records=None, trusted_retarget=None) -> dict:
    """V2.5: finish an authorized stack without asking for another invocation.

    Each effect is made exclusively by an injected trusted provider publisher.
    Never reuse stale review, branch-base, tests or authority after a write.
    Refresh is mandatory for any continuing effect and each prior effect must
    independently appear on main before the next. No callback gains authority
    simply by being passed in from a source branch.
    """
    if not execute:
        return walk(records)
    if not callable(refresh_records) or not callable(authenticated_readback):
        raise StackError("TRUSTED_PROVIDER_REFRESH_AND_READBACK_REQUIRED")
    if not callable(trusted_publisher):
        raise StackError("TRUSTED_MERGE_AND_READBACK_ADAPTER_REQUIRED")
    # At most one merge and one retarget per candidate. Prevent infinite
    # rechecks or an untrusted provider loop without monotonic progress.
    limit = 2 * len(records) + 2 if isinstance(records, list) else 0
    if not 0 < limit <= 66:
        raise StackError("INVALID_ORDERED_FOUNDRY_STACK")
    seen_effects = set()
    for _ in range(limit):
        verdict = walk(records, execute=False)
        if verdict["state"] == "ALL_PRS_MERGED_MAIN_READBACK":
            return {**verdict, "effect_performed": bool(seen_effects),
                    "effects_in_invocation": len(seen_effects)}
        mode = verdict.get("reason")
        if (mode == "STACKED_CHILD_NOT_TARGETING_MAIN"
                and callable(trusted_retarget)):
            pr = verdict["pr"]
            key = ("RETARGET", pr)
            if key in seen_effects:
                return {**verdict, "state": "EFFECT_UNKNOWN",
                        "next_action": "READ_PROVIDER_BEFORE_ANY_RETRY"}
            seen_effects.add(key)
            try:
                trusted_retarget(pr, "main")
            except Exception:
                # The request may have succeeded. Read before any retry.
                pass
            try:
                fresh = refresh_records()
            except Exception:
                fresh = None
            if (not isinstance(fresh, list) or len(fresh) != len(records)
                    or [x.get("pr") for x in fresh if isinstance(x, dict)] !=
                       [x["pr"] for x in records]
                    or not any(x.get("pr") == pr and x.get("base") == "main"
                               for x in fresh if isinstance(x, dict))):
                return {**verdict, "state": "EFFECT_UNKNOWN",
                        "effect_performed": True,
                        "next_action": "READ_PROVIDER_BEFORE_ANY_RETRY"}
            # Retargeting changes the PR's comparison base. Do not reuse
            # proofs collected against the obsolete base as if still current.
            current = next(x for x in fresh if x["pr"] == pr)
            if current.get("checks", {}).get("post_retarget_requalified") is not True:
                return {**verdict, "state": "WORK_REQUIRED",
                        "effect_performed": True,
                        "reason": "POST_RETARGET_REQUALIFICATION_REQUIRED",
                        "next_action": "RECHECK_CURRENT_BASE_TESTS_AND_REVIEW"}
            records = fresh
            continue
        if verdict["state"] != "READY_FOR_TRUSTED_PUBLISHER":
            return verdict
        pr, sha = verdict["pr"], verdict["head_sha"]
        key = ("MERGE", pr)
        if key in seen_effects:
            return {**verdict, "state": "EFFECT_UNKNOWN",
                    "next_action": "READ_PROVIDER_BEFORE_ANY_RETRY"}
        seen_effects.add(key)
        effect = walk(records, execute=True, trusted_publisher=trusted_publisher,
                      authenticated_readback=authenticated_readback)
        if effect["state"] != "MERGED_MAIN_READBACK":
            return effect
        try:
            fresh = refresh_records()
        except Exception:
            fresh = None
        if (not isinstance(fresh, list) or len(fresh) != len(records)
                or [x.get("pr") for x in fresh if isinstance(x, dict)] !=
                   [x["pr"] for x in records]
                or not any(x.get("pr") == pr and x.get("head") == sha
                           and x.get("merged") is True
                           and x.get("checks", {}).get("main_readback") is True
                           for x in fresh if isinstance(x, dict))):
            return {**effect, "state": "EFFECT_UNKNOWN",
                    "next_action": "READ_PROVIDER_BEFORE_ANY_RETRY"}
        records = fresh
    return {"schema_version": SCHEMA, "state": "HOLD",
            "reason": "CONTINUATION_PROGRESS_LIMIT",
            "next_action": "INSPECT_CURRENT_PROVIDER_STACK_STATE",
            "effect_performed": bool(seen_effects)}
