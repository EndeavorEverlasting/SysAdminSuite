# Repository Sprint Skill

Use this skill for repository intake, sprint ranking, Git/PR lifecycle work, interrupted-agent recovery, worktree decisions, or evidence-led execution.

## Capability dependencies

- [Repository Evidence](../../capabilities/repository-evidence.md)
- [Proof and Checkpointing](../../capabilities/proof-and-checkpointing.md)
- [Mutation and Evidence Boundaries](../../capabilities/mutation-and-evidence-boundaries.md)

## Operator next-command dependency

When this skill is about to emit, execute, or ask an operator to run a SysAdminSuite-owned next command, load [`harness/skills/operator-command-handoff/SKILL.md`](../../../harness/skills/operator-command-handoff/SKILL.md) first. A repository sprint does not get to bypass workstation prerequisites merely because repository implementation is complete.

The operator handoff must compose **path -> freshness -> network intent -> command -> restoration**. In particular: relocate to the canonical machine/profile development path and capture the starting network **before any transition**; perform repository freshness under `InternetSync` and return to that captured posture; prove any separate sealed/runtime currentness; resolve the product command's own network intent; execute the registered front door; and restore/return the network posture when required. Do not emit a bare product command and defer those prerequisites to a later corrective snippet.

For sealed `C:\SASAL` execution, pull-latest/currentness proof belongs to the canonical development/freshness surface first, followed by the repository-owned `sas refresh` seal path. Do not run remote Git in the sealed runtime.

## Workflow

1. Run compact Git and PR preflight using available tools.
2. Preserve dirty or concurrent work; isolate the lane when ownership differs.
3. Read `AGENTS.md`, `CODEBASE_MAP.md`, and only the product/harness files relevant to the task.
4. Build a compact evidence ledger: identity, center of gravity, workstreams, harness/product inventory, validation, unresolved signals, risks, and important paths.
5. Rank bounded sprint candidates by unblock value, size, risk, proof ceiling, and collision risk.
6. Execute the highest-value safe slice; do not stop at a plan when a useful tracked change is available.
7. Checkpoint before broad validation or runtime proof.
8. Validate, review the diff, commit, push, and open/update the PR when the environment allows.
9. Report exact Git state and proof level. If one next command is still required and it is SysAdminSuite-owned, route it through `harness/skills/operator-command-handoff/SKILL.md` before emitting it; otherwise report the exact external/user-only gate.

## Default-authorized Git convergence

For a declared operator-authorized repository lane, treat ordinary in-scope
commit, push, PR creation, and eligible merge as granted Git workflow actions;
do not ask for a new manual click per step merely because a harness is running
on another OS. Normalize current provider, CI, independent-review, scope,
dependency and applicable E2E evidence using
[`docs/GIT_ADMISSION.md`](../../../docs/GIT_ADMISSION.md) and the
portable `harness/api/sas_git_admission.py` decision surface. A decision
does not replace fresh provider verification or carry out a merge. Repair HOLD
reasons; when eligible, use expected-head merge, then read back main.
Preserve branch rules, unrelated work, secrets, live-target and production gates.

## Guardrails

- Floor before furniture: repair unsafe repository state before feature work.
- Shared contracts before duplicated reports, dashboards, or adapters.
- Do not merge, close, delete, force-push, or remove worktrees without current evidence.
- Do not turn an evidence harvest into a tracked census document unless downstream workflows require it.
- Do not use sprint completion as a reason to skip canonical relocation, pre-freshness starting-network capture, pull-latest/currentness proof, sealed/runtime currentness when applicable, product network-intent selection, or required network restoration in an operator handoff.
