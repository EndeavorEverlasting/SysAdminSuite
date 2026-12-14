# Platform-neutral Git admission and convergence

SysAdminSuite owns this repository-specific rule. MoonWake may orchestrate agents,
but a Windows/WSL, native Linux, macOS, or cloud harness applies the same
repository evidence and decision semantics. No provider-specific UI gesture is
a substitute for repository authority, fresh proof, or the owning review policy.

## Default authority

Within an explicitly declared, operator-authorized SysAdminSuite writing lane,
an agent is **already authorized** to create an isolated branch/worktree, edit
owned paths, checkpoint, commit, push, open/update a PR, and pursue eligible merge
to the default branch. Do not ask for a new operator approval per ordinary
commit, push, or merge solely because the executing harness has changed.
GitHub account write permission, provider policy, and scope still must be real.

This default Git authority **does not** authorize destructive reset, force push,
publication of private evidence, review self-approval, branch-rule bypass, live
Windows settings, production deployments, secrets, device mutation, or an
unapproved protected operation. Domain-specific gates remain independent.

## Canonical admission evaluator

`harness/api/sas_git_admission.py` accepts one normalized JSON evidence envelope
and emits a machine-readable decision. The CLI runs on Python 3 with no external
Python dependencies on Windows, Linux, and macOS:

```text
python3 harness/api/sas_git_admission.py --input path/to/local-evidence.json
```

For `commit`/`push`, it requires declared repository, branch ownership,
in-scope changes, dirty-work preservation, privacy, actual Git-write authority,
and exclusion of force push / target mutation. `GIT_WRITE_ELIGIBLE` is
preflight permission **based on supplied facts**, not a commit or push receipt.

For `merge`, it additionally requires fresh exact 40-hex base/head SHAs,
mergeable non-draft PR, dependency resolution, reviewed diff scope,
an independently approved exact-head review, at least one named required green
check tied to the same head, provider-observed evidence, and applicable
E2E-on-head proof (or a documented non-applicable reason). Protected changes
require their separate authorization. The `verification.checks` envelope
may include optional green checks; every named check must have a nonblank
string name, exact candidate SHA, boolean `required` field, and `success`
conclusion. At least one required check must be present. An actually failing
optional check is investigated rather than silently suppressed.
`MERGE_ELIGIBLE` is a decision only;
the evaluator performs no Git or provider action.

Malformed, omitted, stale, mixed-head, red, unreviewed or unsafe inputs
return `HOLD` with explicit machine-readable reasons; CLI exit code 2.
A passing envelope is **caller-reported**, not cryptographically authenticated.
Before a real merge, the executing adapter independently retrieves current
provider state, compares head and base again, validates the independent review
and required checks on the exact head, and executes GitHub's expected-head
merge API or the corresponding provider's guarded merge. An expected-head
SHA guards the head only, **not the base**: immediately before PUT, retrieve
both base and head from the provider, compare to the admitted snapshots, and
abort/requalify if either has advanced. After PUT, read back both PR and main
and report the actual base/merge commit observed; if the base advanced during
the API race, do not claim an earlier base was merged or roll back an already
successful merge. Treat unknown PUT outcomes as requiring reconciliation,
not as proof that the merge failed.

## Convergence loop

1. Read root `AGENTS.md`, current git state, branch/PR ownership, and only
   the relevant scope. Preserve unrelated working changes.
2. Execute the largest coherent approved sprint; write tests and recoverable
   commits, push, and open/update the PR without an extra permission ritual.
3. Run targeted and applicable E2E tests, then read actual current CI/checks,
   review disposition, policy protections, mergeability and dependencies.
4. Normalize observed facts into the input envelope. Evaluate admission;
   repair failing gates and rerun with refreshed provider evidence.
5. When `MERGE_ELIGIBLE` and provider verification is current, merge using
   the expected head SHA and the repository's allowed strategy. Never treat
   an unprotected branch or a response flag as proof that other gates passed.
6. Read back the actual default branch and changed files. Record separately
   `COMMITTED`, `PUSHED`, `PR_REVIEWED`, `CI_GREEN`,
   `MERGED_TO_MAIN`, `MAIN_READBACK`, `HOST_CONSUMED`, and
   `LIVE_FUNCTIONALITY_OBSERVED`. A merge alone does not assert host success.

`Tests/survey/test_sas_git_admission.py` exercises both the pure decision and
real CLI/subprocess boundary, including negative controls. CI exercises the
same Python code across hosted operating systems. Physical SysAdminSuite
Windows live certification remains a separate operator/host-owned proof
dimension; no agent may self-certify physical symptoms from tests or GitHub.

## Provider adaptation contract

Adapters collect provider state from documented APIs, never from an agent's
unverified prose. Normalize into version `sas-git-admission/v1`; retain
provider identity, actor/model attribution where observed, timestamps,
check/run identifiers, review authorship, exact head SHA and source URLs
in private/appropriate receipts. This initial classifier does **not**
implement authenticated provider collection or the provider merge mutation.
Those are explicit consumers to implement and verify, not a reason to
stop safe branch-local implementation. Do not wire arbitrary caller-supplied
JSON to unattended automatic merge.
