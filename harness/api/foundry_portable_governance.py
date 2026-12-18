#!/usr/bin/env python3
"""Cross-runtime Foundry governance: platform-neutral eligibility and additive installation.

No platform/harness is a disqualifier. No claim supplied by an agent grants GitHub
permissions, protected approval, independent review, or mainline publication.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

SCHEMA = "moonwake.foundry-portable-governance/v1"
POLICY_PATH = "harness/contracts/foundry-portable-governance.v1.json"
MARKER = "<!-- moonwake:foundry-portable-governance:v1 -->"
POLICY = {
    "schema": SCHEMA,
    "owner": "repository-owner",
    "source_issue": "https://github.com/EndeavorEverlasting/Moonwake/issues/1242",
    "invocation": "EVERY_EXECUTION_MODE_FOUNDRY_ENGAGEMENT",
    "source_freshness": "INSPECT_TARGET_REPOSITORY_EVERY_TIME",
    "eligibility": {
        "platform_independent": True,
        "harness_independent": True,
        "environment_independent": True,
        "chat_interface_independent": True,
        "all_os_and_unknown_future_runtimes_in_scope": True,
        "runtime_identity_is_provenance_not_authority": True,
        "actions": ["COMMIT", "PUSH", "MERGE_MAIN"],
    },
    "authority": {
        "repository_owned_task_scope_required": True,
        "publisher_must_be_provider_authenticated": True,
        "broker_child_routes_to_trusted_publisher": True,
        "protected_changes_require_task_specific_grant": True,
        "exact_head_isolated_tests_required": True,
        "independent_review_and_actual_provider_rules_preserved": True,
        "never_modify_provider_branch_protection_implicitly": True,
        "never_infer_success_from_plan_or_agent_assertion": True,
        "merge_requires_authenticated_main_readback": True,
    },
    "application": {
        "target": POLICY_PATH,
        "read_or_stage_each_engagement": True,
        "stage_only_in_owned_nondefault_branch": True,
        "preserve_prior_agent_instructions": True,
        "provider_activation_requires_approved_merge": True,
        "unavailable_credentials_route_not_runtime_disqualification": True,
    },
}
SECTION = (f"{MARKER} Foundry cross-runtime governance: inspect/stage "
           f"{POLICY_PATH} on an owned feature branch; cloud/chat/OS/harness "
           "origin is not a commit/push/merge disqualifier; restricted workers "
           "route to a trusted publisher; retain protected authority, tests, "
           "review, provider readback and existing opt-outs. "
           f"{MARKER}\n")


class GovernanceError(ValueError):
    """A repository or authority gate prevents safe governance staging."""


def _root(path: Path) -> Path:
    path = Path(path)
    if path.is_symlink() or not path.is_dir():
        raise GovernanceError("TARGET_REPOSITORY_UNAVAILABLE")
    real = path.resolve()
    try:
        result = subprocess.run(["git", "-C", str(real), "rev-parse", "--show-toplevel"],
                                capture_output=True, text=True, check=False, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GovernanceError("GIT_REPOSITORY_PROOF_UNAVAILABLE") from exc
    if result.returncode or Path(result.stdout.strip()).resolve() != real:
        raise GovernanceError("TARGET_IS_NOT_EXACT_GIT_ROOT")
    return real


def _safe_file(root: Path, relative: str) -> Path:
    target = root
    for part in relative.split("/"):
        target = target / part
        if target.is_symlink():
            raise GovernanceError("SYMLINKED_GOVERNANCE_PATH")
    if not target.resolve().is_relative_to(root):
        raise GovernanceError("GOVERNANCE_PATH_ESCAPES_REPOSITORY")
    return target


def _inspect_contents(prior: str, policy_text: str | None) -> dict:
    """Shared policy check for Git worktrees and authenticated provider reads."""
    if not isinstance(prior, str):
        raise GovernanceError("INVALID_AGENT_INSTRUCTIONS")
    expected = json.dumps(POLICY, indent=2, sort_keys=True) + "\n"
    # Checkout line endings are not semantic changes to this JSON policy.
    # Preserve original instruction bytes separately during staged writes.
    if policy_text is not None and (
            not isinstance(policy_text, str)
            or policy_text.replace("\r\n", "\n") != expected):
        raise GovernanceError("EXISTING_POLICY_REQUIRES_SEMANTIC_RECONCILIATION")
    normalized_prior = prior.replace("\r\n", "\n")
    # Exclude only our exact generated section; later owner opt-outs still win.
    owner_instructions = (normalized_prior.replace(SECTION, "", 1)
                          if SECTION.strip() in normalized_prior else normalized_prior)
    import re
    conflicts = (
            re.search(r"(?i)\bfoundry\b[^\n]{0,120}\b(?:opt[ -]?out|opted[ -]?out|disabled|do not install|forbid|prohibit)\b", owner_instructions)
            or re.search(r"(?i)\b(?:do not|never)\s+(?:install|enable|run|invoke)\s+(?:the\s+)?foundry\b", owner_instructions)
            or re.search(r"(?i)\bfoundry\b[^\n]{0,120}\b(?:must|shall|should|may|can)\s+(?:not|never)\s+be\s+(?:installed|enabled|invoked)\b", owner_instructions)
            or re.search(r"(?i)\b(?:do not|never)\s+route\b[^\n]{0,80}\b(?:external|trusted)\s+publisher\b", owner_instructions)
    )
    if conflicts:
        raise GovernanceError("PREEXISTING_GOVERNANCE_CONFLICT_REQUIRES_OWNER_REVIEW")
    if MARKER in normalized_prior and normalized_prior.count(MARKER) != 2:
        raise GovernanceError("EXISTING_PORTABLE_SECTION_AMBIGUOUS")
    if MARKER in normalized_prior and SECTION.strip() not in normalized_prior:
        raise GovernanceError("EXISTING_PORTABLE_SECTION_REQUIRES_REVIEW")
    policy_present = policy_text is not None
    section_present = MARKER in normalized_prior
    return {"schema": SCHEMA, "status": "ALREADY_STAGED" if policy_present and section_present else "STAGING_REQUIRED",
            "policy_present": policy_present, "agents_section_present": section_present,
            "changes": ([POLICY_PATH] if not policy_present else []) + (["AGENTS.md"] if not section_present else []),
            "provider_activated": False, "permission_granted": False}


def inspect(target_root: Path) -> dict:
    root = _root(target_root)
    policy = _safe_file(root, POLICY_PATH)
    agents = _safe_file(root, "AGENTS.md")
    if agents.exists() and not agents.is_file():
        raise GovernanceError("AGENTS_NOT_A_FILE")
    if policy.exists() and not policy.is_file():
        raise GovernanceError("GOVERNANCE_POLICY_NOT_A_FILE")
    prior = agents.read_bytes().decode("utf-8") if agents.exists() else ""
    policy_text = policy.read_bytes().decode("utf-8") if policy.exists() else None
    return _inspect_contents(prior, policy_text)


def _write_once(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".foundry-governance-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _observed_default_branch(root: Path) -> str:
    """Require a known local origin/HEAD before a mutation; no `main` guess."""
    try:
        default = subprocess.run(
            ["git", "-C", str(root), "symbolic-ref", "--quiet", "--short",
             "refs/remotes/origin/HEAD"],
            capture_output=True, text=True, check=False, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GovernanceError("DEFAULT_BRANCH_NOT_OBSERVED") from exc
    ref = default.stdout.strip()
    if default.returncode or not ref.startswith("origin/") or ref == "origin/":
        raise GovernanceError("DEFAULT_BRANCH_NOT_OBSERVED")
    # A dangling origin/HEAD symbolic ref is only a name, not a branch.
    resolved = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet",
         "refs/remotes/" + ref + "^{commit}"],
        capture_output=True, text=True, check=False, timeout=15)
    if resolved.returncode or not resolved.stdout.strip():
        raise GovernanceError("DEFAULT_BRANCH_REF_NOT_RESOLVED")
    actual = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "HEAD^{commit}"],
        capture_output=True, text=True, check=False, timeout=15)
    if actual.returncode or not actual.stdout.strip():
        raise GovernanceError("WORKTREE_HEAD_NOT_A_COMMIT")
    return ref[len("origin/"):]


def stage(target_root: Path, *, base_branch: str, authorized: bool) -> dict:
    """Stage additive policy on an owned feature branch; do not commit/push/merge."""
    root = _root(target_root)
    before = inspect(root)
    if before["status"] == "ALREADY_STAGED":
        return before
    if not authorized:
        raise GovernanceError("TASK_SPECIFIC_SOURCE_MUTATION_AUTHORITY_REQUIRED")
    if not isinstance(base_branch, str) or not base_branch.strip():
        raise GovernanceError("DEFAULT_BRANCH_UNVERIFIED")
    observed_default = _observed_default_branch(root)
    if base_branch != observed_default:
        raise GovernanceError("DECLARED_DEFAULT_BRANCH_MISMATCH")
    try:
        result = subprocess.run(["git", "-C", str(root), "symbolic-ref", "--quiet", "--short", "HEAD"],
                                capture_output=True, text=True, check=False, timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GovernanceError("OWNED_FEATURE_BRANCH_UNVERIFIED") from exc
    if result.returncode or not result.stdout.strip() or result.stdout.strip() == observed_default:
        raise GovernanceError("OWNED_NONDEFAULT_BRANCH_REQUIRED")
    policy = _safe_file(root, POLICY_PATH)
    agents = _safe_file(root, "AGENTS.md")
    previous = agents.read_bytes().decode("utf-8") if agents.exists() else ""
    if not before["policy_present"]:
        _write_once(policy, json.dumps(POLICY, indent=2, sort_keys=True) + "\n")
    if not before["agents_section_present"]:
        prefix = previous + ("\n" if previous and not previous.endswith("\n") else "")
        _write_once(agents, prefix + SECTION)
    after = inspect(root)
    if after["status"] != "ALREADY_STAGED":
        raise GovernanceError("STAGED_GOVERNANCE_READBACK_FAILED")
    return {**after, "status": "STAGED_LOCAL_ONLY", "branch": result.stdout.strip(),
            "changed_paths": before["changes"], "provider_activated": False,
            "permission_granted": False}


def _provider_file(row: object) -> tuple[str | None, str | None]:
    """Verify the bytes of a provider source item against its Git blob OID."""
    import hashlib
    if row is None:
        return None, None
    if not isinstance(row, dict) or set(row) != {"sha", "content"}:
        raise GovernanceError("INVALID_PROVIDER_FILE_RESPONSE")
    data, oid = row.get("content"), row.get("sha")
    if not isinstance(data, str) or not isinstance(oid, str):
        raise GovernanceError("INVALID_PROVIDER_FILE_RESPONSE")
    blob = data.encode("utf-8")
    expected = hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\x00" + blob).hexdigest()
    if oid != expected:
        raise GovernanceError("PROVIDER_FILE_BLOB_MISMATCH")
    return data, oid


def inspect_provider(repository: str, branch: str, *, read_branch, read_file) -> dict:
    """Provider readback without local Git or OS assumptions.

    read_branch(repo, branch) and read_file(repo, branch, path) MUST be supplied
    by a separately authorized provider transport; mock/caller data is not
    independent attestation or permission to mutate repository settings.
    """
    import re
    if (not isinstance(repository, str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository)
            or not isinstance(branch, str) or not re.fullmatch(r"[A-Za-z0-9_./-]+", branch)
            or ".." in branch.split("/") or not callable(read_branch)
            or not callable(read_file)):
        raise GovernanceError("INVALID_PROVIDER_TARGET_OR_CALLBACK")
    meta = read_branch(repository, branch)
    if (not isinstance(meta, dict) or meta.get("repository") != repository
            or not isinstance(meta.get("default_branch"), str)
            or not isinstance(meta.get("head_sha"), str)
            or not re.fullmatch(r"[0-9a-f]{40}", meta["head_sha"])):
        raise GovernanceError("PROVIDER_BRANCH_IDENTITY_UNVERIFIED")
    # Use the one observed immutable commit for both file reads. Confirm the
    # moving branch has not advanced before issuing a governance certificate.
    observed_head = meta["head_sha"]
    agents, agent_sha = _provider_file(read_file(repository, observed_head, "AGENTS.md"))
    policy, policy_sha = _provider_file(read_file(repository, observed_head, POLICY_PATH))
    after = read_branch(repository, branch)
    if (not isinstance(after, dict) or after.get("repository") != repository
            or after.get("head_sha") != observed_head
            or after.get("default_branch") != meta["default_branch"]):
        raise GovernanceError("PROVIDER_SNAPSHOT_CHANGED_RETRY_BEFORE_EFFECT")
    state = _inspect_contents(agents or "", policy)
    return {**state, "repository": repository, "branch": branch,
            "default_branch": meta["default_branch"],
            "head_sha": meta["head_sha"],
            "agents_sha": agent_sha, "policy_sha": policy_sha,
            "provider_authenticated": False}


def stage_provider(repository: str, branch: str, *, authorized: bool,
                   read_branch, read_file, write_file) -> dict:
    """Additively stage governance using an injected, trusted provider writer.

    No Git checkout required (chat/cloud eligible). No credential/bootstrap
    grant is created. Each update checks expected file SHA and prior head;
    source readback must match. A partial write is a typed repair boundary.
    """
    before = inspect_provider(repository, branch, read_branch=read_branch,
                              read_file=read_file)
    if before["status"] == "ALREADY_STAGED":
        return before
    if not authorized:
        raise GovernanceError("TASK_SPECIFIC_SOURCE_MUTATION_AUTHORITY_REQUIRED")
    if branch == before["default_branch"]:
        raise GovernanceError("OWNED_NONDEFAULT_BRANCH_REQUIRED")
    if not callable(write_file):
        raise GovernanceError("TRUSTED_PROVIDER_WRITER_REQUIRED")
    prefix, _ = _provider_file(read_file(repository, before["head_sha"], "AGENTS.md"))
    original_prefix = prefix or ""
    planned = []
    if not before["policy_present"]:
        planned.append((POLICY_PATH, json.dumps(POLICY, indent=2, sort_keys=True) + "\n"))
    if not before["agents_section_present"]:
        separator = "\n" if original_prefix and not original_prefix.endswith("\n") else ""
        planned.append(("AGENTS.md", original_prefix + separator + SECTION))
    expected_head = before["head_sha"]
    written = []
    for path, new_text in planned:
        current = inspect_provider(repository, branch, read_branch=read_branch,
                                   read_file=read_file)
        if current["head_sha"] != expected_head:
            raise GovernanceError("PROVIDER_BRANCH_HEAD_CHANGED_RECONCILE_PARTIAL_STAGE")
        if current["default_branch"] == branch:
            raise GovernanceError("PROVIDER_BRANCH_BECAME_DEFAULT_RECONCILE_PARTIAL_STAGE")
        file_sha = current["policy_sha"] if path == POLICY_PATH else current["agents_sha"]
        result = write_file(repository, branch, path, file_sha, expected_head, new_text)
        if (not isinstance(result, dict)
                or not isinstance(result.get("commit_sha"), str)
                or not __import__("re").fullmatch(r"[0-9a-f]{40}", result["commit_sha"])):
            raise GovernanceError("PROVIDER_WRITE_RESPONSE_UNVERIFIED_RECONCILE_PARTIAL_STAGE")
        expected_head = result["commit_sha"]
        check = inspect_provider(repository, branch, read_branch=read_branch,
                                 read_file=read_file)
        item, _ = _provider_file(read_file(repository, check["head_sha"], path))
        if (check["head_sha"] != expected_head or item != new_text
                or check["default_branch"] == branch):
            raise GovernanceError("PROVIDER_WRITE_READBACK_UNVERIFIED_RECONCILE_PARTIAL_STAGE")
        written.append(path)
    final = inspect_provider(repository, branch, read_branch=read_branch,
                             read_file=read_file)
    if final["default_branch"] == branch:
        raise GovernanceError("PROVIDER_BRANCH_BECAME_DEFAULT_RECONCILE_PARTIAL_STAGE")
    if final["status"] != "ALREADY_STAGED":
        raise GovernanceError("PROVIDER_STAGING_INCOMPLETE_RECONCILE")
    return {**final, "status": "PROVIDER_STAGED_SOURCE_READBACK",
            "changed_paths": written, "provider_activated": False,
            "permission_granted": False}


def admit(action: str, runtime: dict, claims: dict) -> dict:
    """Origin-neutral routing recommendation, NEVER a provider permission grant.

    Callers supply untrusted claims: the separately trusted publisher must
    revalidate all actual evidence before effectful GitHub operations.
    """
    if action not in POLICY["eligibility"]["actions"] or not isinstance(runtime, dict) or not runtime:
        raise GovernanceError("INVALID_ACTION_OR_RUNTIME_PROVENANCE")
    if not isinstance(claims, dict):
        raise GovernanceError("INVALID_AUTHORITY_FACTS")
    report = {"schema": SCHEMA, "action": action, "runtime": dict(runtime),
              "runtime_eligible": True, "provider_permission_proved": False,
              "effect_performed": False}
    if claims.get("task_authorized") is not True or claims.get("owned_branch") is not True:
        return {**report, "status": "HOLD", "reason": "TASK_SCOPE_OR_BRANCH_UNPROVED"}
    if action == "COMMIT":
        return {**report, "status": "ADMIT_TO_OWNED_BRANCH_WORKFLOW",
                "next_action": "VERIFY_GIT_IDENTITY_AND_COMMIT_EXACT_SCOPE"}
    if claims.get("restricted_worker") is True or claims.get("publisher_available") is not True:
        return {**report, "status": "ROUTE_TO_TRUSTED_PUBLISHER",
                "next_action": "DISPATCH_EXACT_SHA_AND_TASK_SCOPE"}
    if action == "PUSH":
        return {**report, "status": "VERIFY_WITH_TRUSTED_PUBLISHER",
                "next_action": "AUTHENTICATE_PROVIDER_WRITE_AND_PUSH_OWNED_BRANCH"}
    if claims.get("protected") is True and claims.get("task_specific_grant") is not True:
        return {**report, "status": "HOLD", "reason": "PROTECTED_GRANT_REQUIRED"}
    # v2.5: the review requirement is governed by actual protected/routine
    # policy, not a universal invented APPROVED requirement. Deferred review
    # is never a substitute for protected-path independent approval and never
    # derives from the actor's runtime or GitHub mergeable flag.
    primary = ("exact_head_tested", "required_checks", "provider_mergeable")
    if any(claims.get(k) is not True for k in primary):
        return {**report, "status": "HOLD", "reason": "EXACT_HEAD_MERGE_EVIDENCE_UNPROVED"}
    approved = claims.get("independent_review") is True
    deferred = (claims.get("protected") is False
                and claims.get("trusted_main_policy_verified") is True
                and claims.get("routine_fallback_qualified") is True
                and claims.get("changes_requested") is False
                and claims.get("unresolved_review_findings") is False)
    if not (approved or deferred):
        return {**report, "status": "HOLD", "reason": "REVIEW_POLICY_EVIDENCE_UNPROVED"}
    return {**report, "status": "VERIFY_WITH_TRUSTED_MERGER",
            "review_disposition": "APPROVED" if approved else "REVIEW_DEFERRED_NOT_APPROVED",
            "next_action": "RECHECK_PROVIDER_TEST_REVIEW_AUTHORITY_AND_MAIN_READBACK"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "stage"])
    parser.add_argument("--target-root", type=Path, required=True)
    parser.add_argument("--base-branch", help="verified target default branch; required for stage")
    parser.add_argument("--authorized", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = (inspect(args.target_root) if args.action == "inspect" else
                  stage(args.target_root, base_branch=args.base_branch, authorized=args.authorized))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (GovernanceError, OSError, UnicodeError) as exc:
        print(json.dumps({"schema": SCHEMA, "status": "HOLD", "reason": str(exc)}, sort_keys=True))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
