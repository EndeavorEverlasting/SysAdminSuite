# Agent Governance for SysAdminSuite
## P00/P01/P04 — settled cross-repository product ownership
AgentSwitchboard is a retired product (donor/verified old callers only). TokenCorridor owns the product control plane. Technical cleanup does not reopen retirement. Never assign new orchestration, policy or website work to AgentSwitchboard.
`AGENTS.md` is the repository-root governance contract and the single source of truth for how agents operate in SysAdminSuite. Compact routing lives here; detailed procedures remain in task skills under `.claude/skills/`, reusable rules in `.claude/capabilities/`, and machine-readable execution contracts under `harness/`.
## Required loading sequence
1. Read this governance contract.
2. Inspect the current Git state and preserve existing work.
3. Use `CODEBASE_MAP.md` to locate the smallest relevant surface.
4. Use `harness/api/agent-routing-manifest.json` for exact task signals; unknown or conflicting signals fail closed to the repository-sprint skill. For Fan Control diagnostics SysAdminSuite owns GUI/RPM/PWM diagnosis; separate shopping repositories own cooling SKUs, fit, carts and checkout. Mixed work runs independently; CPU cooling stays protected and local agent-capable GUI work stays with the agent. Route via `harness/api/fan-cooling-task-ownership.v1.json` and `docs/field/FAN-CONTROL-DIAGNOSTICS.md`.
5. Load only the selected skill and its declared capability dependencies.
6. Read deeper product or harness documentation only when the selected route points to it. For operator-authored communication, load `docs/OPERATOR_COMMUNICATION_STYLE.md` and `harness/api/operator-communication-semantics.json` before drafting.
Triggers route work only. They never authorize network activity, target mutation, destructive Git operations, secret handling, or proof claims. Progressive disclosure is a repository requirement; do not preload every skill, capability, plan, or handoff.
## Agent operating principles
- **Evidence before action:** inspect repository, branch, PR, worktree, contracts, and existing evidence before mutation. For an evidence-backed finding in an authorized SAS session, invoke `harness/api/sas_finding_ingest.py` once, retain private data locally, and route only reviewed reusable patterns for public contribution per `docs/SAS_FINDING_CONTINUITY.md` (no automatic Drive/Git publication).
- **Floor before furniture:** establish governance, safety boundaries, validation, and rollback before convenience features.
- **Bounded sprints with declared scope:** every writing sprint declares its lane, mission, owned scope, forbidden scope, artifacts, validation, and proof ceiling.
- **One writer per branch:** parallel agents use isolated branches or worktrees and do not make competing writes.
- **Reuse before replacing:** search for canonical authorities, helpers, scripts, schemas, validators, and naming patterns before inventing.
- **No completion without proof or convergence:** plans, acknowledgments, summaries, generated text, unexecuted commands, a merely green branch, and an unmerged mergeable PR are not completion when authorized integration into the current default branch remains safe.
## Instruction precedence
When instructions conflict, use this order:
1. Platform, security, legal, and repo-owner instructions.
2. This governance contract.
3. Task-specific prompts.
4. Generic defaults.
At the same level, stop expansion, identify the conflicting authorities, and make the smallest safe correction that restores one source of truth.
## Mandatory sprint declaration
Before every writing sprint, state:
- repo and branch;
- lane and mission;
- owned scope and forbidden scope;
- expected artifacts and validation commands;
- proof ceiling: the highest claim the planned evidence can support.

Preserve existing work and keep mutation inside owned scope. Checkpoint coherent tracked work before broad validation, long diagnostics, runtime proof, or refactoring expansion.

## Device-profile and deployment doctrine
- Establish the equipment profile before configuration or package selection. Serial number, hostname, MAC address, model, subnet, or probe response is identity evidence, not permission to infer a profile.
- **Organization boundaries are profile boundaries:** organization and site/hospital context are independent profile authorities. Resolve both the organization/site profile and the equipment profile before selecting mutation behavior. A shared device class does not make protocols portable across organizations, and one profile layer must not override the particulars of the other. Northwell, NYC Health + Hospitals (Health & Hospitals), Mount Sinai, and independently operated sites must not inherit one another's authentication, network, kiosk login/startup, update, deployment, launcher, or proof rules. Unknown, ambiguous, conflicting, or unsupported organization/site evidence fails closed to discovery or read-only review. Do not reuse another organization's defaults as a convenience fallback.
- Profiles are separate authorities. Cybernet, shared/user-login workstation, Neuron, tablet, Kronos clock, and any other equipment class must never inherit one another's settings, packages, probes, validators, or completion claims.
- Unknown, ambiguous, conflicting, or unsupported profile evidence fails closed to read-only review. A probe must report the mismatch and must not relabel the device, select a package set, or mutate it.
- The current Cybernet clinical-workstation authority is `Config/cybernet-client-preferences.json`; its standards apply only after the target is proven eligible for that profile.
- AutoLogon is forbidden on every shared/user-login workstation profile. A package set containing AutoLogon is invalid for that profile and must stop before deployment.
- Whenever AutoLogon is selected for an eligible non-shared profile, it must be the final package and final mutating configuration step. Complete all other software and settings first; only validation, technician acceptance, and a separately authorized reboot may follow.
- A successful probe or test for one profile is not proof for another profile. Cross-profile conflation is a blocking defect, not a warning.

## Technician execution doctrine
- **Bluetooth incident RCA/rollout:** Route discovery/PIN/`BluetoothUserService_*` reports to `harness/api/bluetooth-peripheral-incident-route.v1.json`, Field Workflow, and `docs/field/BLUETOOTH-PERIPHERAL-RECOVERY.md`. Use `Recover-BluetoothPeripheral.cmd` (read-only Inspect default) and `SasBluetooth.cmd`; prohibit broad driver resets, changing service policy, pairing-key deletion or treating a stopped Manual service as sole RCA. Approved-commit sealed bundles install side-by-side; physical acceptance is distinct. SysAdminSuite owns OS repair; BetterInstincts owns game input.
- **Human-first unattended maintenance interoperability (SAS #610):** Consume MoonWake #1052/#1240, `harness/contracts/operator-idle-interop.v1.json` and `tooling/runtime/operator_idle_interop.py`, through qualified SysAdminSuite host adapters; do not fork the upstream policy or add a competing scheduler. Read-only/noncontending monitoring may continue; any background shared-session/peripheral/OS effect requires fresh trusted session/epoch, operator STOP/HOLD, same broker/lease, exact target and effect authority, bounded pre-effect recheck and unknown-effect reconciliation. Continuous 3000 ms idle is resume eligibility only; protected media, meetings, games, recording/dictation, foreground work or unknown activity must not be treated as idle maintenance. Disruptive effects require independently qualified maintenance admission. Preserve stronger existing native gates and healthy input. No raw input/content capture, input suppression or blind resets. Bluetooth consumer routing: `harness/api/bluetooth-peripheral-incident-route.v1.json`; runtime interception and per-host certification are separate from governance publication.
- Field technicians use repository-owned CMD launchers instead of reconstructing PowerShell commands or individual script sequences whenever a tracked launcher covers the workflow.
- **Guide-to-launcher invariant:** any request to guide a technician through an executable Windows field use case must first create or strengthen a tracked repository-owned `.cmd` launcher for that use case. Prose guidance, shell snippets, GUI buttons, dashboard actions, menus, QR wrappers, and tutorials are incomplete until they delegate to that launcher or the same proven runtime contract. The launcher must work from any working directory and any Windows username by resolving machine-neutral canonical runtime/state such as `C:\SASAL`, `%ProgramData%\SysAdminSuite`, or another registered machine-local authority instead of named-user Desktop, OneDrive, profile, or checkout paths. Only after the CMD contract is implemented and validated may guide text or GUI surfaces be added as thin wrappers.
- The launcher owns target-name resolution, dry-run and live-cert gates, production confirmation, failure handling, artifact generation, and opening the operator handoff. PowerShell instructions are limited to pulling the current repository and revealing or selecting the launcher.
- Before executing or handing any repository-owned command or launcher to an operator, prove refreshed remote truth and canonical-development-checkout currentness, and prove that the tree which will execute the command is current at the selected refreshed commit. An explicit request to run or use SysAdminSuite authorizes only the configured Git-remote freshness fetch and, when the canonical default-branch checkout is clean, owned, healthy, and strictly behind, `git pull --ff-only <intended_remote> <intended_remote_ref>` followed by a `git rev-parse HEAD` equality check against the selected refreshed commit before the product command; when the workstation itself must perform that update, path resolution, fetch, bounded pull, post-pull equality proof, entrypoint verification, and product invocation must remain one atomic handoff. A missing, dirty, diverged, unhealthy, or unproved checkout must fail closed through `harness/workflows/repository-freshness-before-launch.yaml` instead of issuing a stale installed `sas` or repo-relative command.
- **Bounded sealed-runtime protected-window exception:** refreshed provider truth is still mandatory before handoff, but an already-authenticated protected-network AutoLogon window does not have to perform workstation Git or leave the protected network when the coordinator selects an explicit immutable deployment floor from that refreshed truth and proves it is an ancestor of the refreshed default head, contains every currently required safety/capability fix for the requested lane, and is not revoked by a current contract. The workstation must then prove its sealed runtime's exact `prepared_commit`, SHA-256 tracked-file seal, local-filesystem-only/no-remotes posture, protected bootstrap, and required capability against that selected floor before mutation. This exception is a bounded floor proof, not a claim that the sealed runtime equals the latest default-branch head. If any floor or seal proof is missing, fail closed without changing the operator's current VPN/hardwire/WAB posture; refresh later through the normal Guest/Internet path.
- When a tracked assignment file or proven local interaction history already supplies approved hostnames, printers, or servers, technicians select/reuse it instead of reconstructing those values. Technicians enter the approved short hostname only when a reusable approved value is unavailable; it must resolve to exactly one canonical FQDN from approved local DNS context, and zero matches, alias mismatch, or multiple matches fail closed before mutation.
- Where runtime eligibility or transport is uncertain, the launcher must complete live-cert dry run before live-cert production. Production cannot run unless dry run and harmless live certification pass.
- Operator instructions name the one file to click and the one value to enter; implementation complexity remains inside repository-owned CMD and script surfaces.
## Northwell printer mapping doctrine
- Technician-agent incident reception: For any technician-reported printer failure or `SAS PRINTER INCIDENT`, route ordinary language to Field Workflow and `docs/field/PRINTER-INCIDENT-AGENT-RUNBOOK.md` / `harness/api/printer-field-incident-route.v1.json` without demanding a P-number. Optional read-only `Report-NorthwellPrinter-Issue.cmd` emits only a safe handoff and operator-private finding; no automatic publication or target mutation. Recover current code and M0–M6, preserve private evidence via the existing finding owner, repair generic regressions with P04 + TokenCorridor P08/P82/P07, and distinguish merged code from actual approved live standard-user proof.
- Northwell printer requests route to the Field Workflow skill and repository-owned CMD front doors: `Map-NorthwellPrinter.cmd` is the routine human-facing quick/recent-selection technician entrypoint, while `Map-NorthwellPrinters-FromFile.cmd` is the file-driven many-target/queue front door. The quick technician wrapper must delegate only to an installer-owned sibling `sas.cmd printer` or a sibling trusted printer bootstrap; `Map-NorthwellPrinter-SystemWide.cmd` remains the trusted current-runtime quick launcher behind that routing. Mapping is system-wide/per-computer, cached values are advisory only, and printer/target IPs, IPP/HTTP URLs, guessed print servers, and per-user substitutes such as `Utilities/Map-Printer.ps1` or `Add-Printer -ConnectionName` remain forbidden.
- The canonical engine runs as SYSTEM with `PrintUIEntry /ga`; success requires SYSTEM identity plus requested-queue proof from HKLM per-computer printer connections, while failures are diagnosed from local/untracked `ResolvedPlan.json`, `Controller.log`, per-target `Status.json`/`Agent.log`, and `Summary.json`.
## SysAdminSuite virtual-machine doctrine
- The SysAdminSuite VM is Python-generated. Never assume Hyper-V, invent a VM name, or substitute a provider-specific launcher without repository or operator evidence.
- Before VM-dependent work, locate the canonical Python generator/launcher and its documented guest identity, startup, readiness, shutdown, rollback, and evidence paths.
- A complete VM workflow includes: start or resume the VM, wait for guest and network readiness, execute the requested action inside the intended guest, capture sanitized evidence, and perform the required shutdown, rollback, or destruction step.
- Do not hand over only an inner guest command when the task requires the VM to be started from the admin box.
- Use the VM for isolated package qualification, management-boundary network or Kerberos certification, reproducible Windows runtime proof, and other tasks whose evidence must originate inside that guest.
- Do not start the VM for static analysis, documentation-only work, offline validators, or an approved host-native workflow that does not require guest evidence.
- If the canonical Python startup authority is absent or cannot be proven, report that exact gap; do not fabricate a launcher.

## Universal invariants
- Treat repository and current Git evidence as authoritative over remembered conversation context. **Commitment boundary:** external commitments must not be stronger than current evidence and operator control; internal targets and contingency buffers are not external promises without explicit operator intent. Machine-readable authority: `harness/api/operator-communication-semantics.json`.
- Never commit secrets, credentials, personal data, live targets, machine-local paths, raw runtime evidence, generated logs, or local reference material.
- Survey and dashboard probe lanes are read-only toward targets; deployment or repair mutation requires explicit authorization and its lane-specific gate.
- Do not claim a higher proof level than the evidence supports. Static checks, launcher success, command acknowledgment, observed behavior, and live runtime proof are distinct.
- Preserve active PowerShell tooling. Bash-first does not mean PowerShell is dead, deprecated, or safe to delete.
- Use short technician entrypoints and hide composition complexity behind repository-owned scripts, launchers, profiles, and evidence summaries.
`/teach` workspace protocol: `/teach <topic>` updates `.teach/MISSION.md`, grounds from `.teach/RESOURCES.md` plus current repository truth, creates/reuses `.teach/lessons/<number>_<topic>.md` (or `.html` only when a visual simulator materially helps), teaches from first principles without jumping to final production code, and ends with exactly one conceptual trade-off/mechanism question plus one code diagnostic or edge-case exercise; then stop for the learner response, evaluate it, and write `.teach/learning-records/<date>_<topic>.md` as VERIFIED/MASTERED only after demonstrated understanding. `/teach recap` reads learning records first, runs a roughly three-minute refresher quiz, then resumes at the first weak/unmastered frontier. Use only repository-local state; do not clone/install a separate teaching package or repository.
## Skill router
| Task signal | Load this skill |
|---|---|
| Repository intake, sprint selection, Git/PR lifecycle, interrupted work recovery | [Repository Sprint](.claude/skills/repository-sprint/SKILL.md) |
| Choosing Bash, PowerShell, Windows-native, or managed implementation surfaces | [Language and Runtime](.claude/skills/language-runtime/SKILL.md) |
| Technician commands, double-click launchers, field runbooks, QR command capsules, **Northwell printer mapping** | [Field Workflow](.claude/skills/field-workflow/SKILL.md) |
| Selecting parsers, unit tests, contracts, and bounded validators | [Scoped Validation](.claude/skills/scoped-validation/SKILL.md) |
| Integration gates, composed workflows, browser/launcher journeys, merge/release proof | [End-to-End Validation](.claude/skills/end-to-end-validation/SKILL.md) |
| Reading, generating, moving, or staging local/live evidence | [Live Data Guard](.claude/skills/live-data-guard/SKILL.md) |
| Survey, preflight, target intake, Naabu/Nmap, packet probes, dashboard probes, **Cybernet deployment topology survey loop** (`Run-CybernetTopologySurvey.cmd`; decides only *where* a bounded pass is justified, never device identity) | [Survey Low-Noise](.claude/skills/survey-low-noise/SKILL.md) |
| WezTerm/tmux setup, persistent coding workspace, workstation repair, or agent readiness | [Developer Workstation](.claude/skills/developer-workstation/SKILL.md) |
| EXE/MSI/archive inspection, installer behavior inference, large private package intake | [Package Static Analysis](.claude/skills/package-static-analysis/SKILL.md) |
| AutoLogon planning, canonical admin deployment, post-reboot session or technician runtime proof | [AutoLogon Deployment](.claude/skills/autologon-deployment/SKILL.md) |

## Canonical repo authorities
- `CODEBASE_MAP.md` — minimal context routing.
- `START-HERE-NORTHWELL-PRINTER-MAPPING.md`, `Map-NorthwellPrinter.cmd`, `Map-NorthwellPrinter-SystemWide.cmd`, and `Map-NorthwellPrinters-FromFile.cmd` — Northwell shared-printer operator contract, routine technician front door, trusted current-runtime quick launcher, and file-driven front door respectively.
- `docs/AI_HARNESS_ENTRYPOINT.md` and `docs/HARNESS_DISCIPLINE.md` — fresh-agent, Git, branch, PR, worktree, and evidence discipline.
- `docs/END_TO_END_TESTING_POSTURE.md` — validation and merge/release proof posture.
- `docs/VM_DRY_RUN_READINESS.md` and `docs/PACKAGE_VM_QUALIFICATION_PROFILES.md` — current VM safety and proof ceilings.
- `Config/operational-posture.json`, `Config/cybernet-client-preferences.json`, and `docs/OPERATIONAL_POSTURE.md` — lane, mutation, and current Cybernet profile authority.
- `harness/api/agent-capability-manifest.json`, `harness/api/agent-routing-manifest.json`, `harness/api/operator-communication-semantics.json`, `schemas/harness/operator-communication-semantics.schema.json`, and `harness/validators/validate-operator-communication-semantics.py` — machine-readable capability, routing, communication-semantic authority, and relational validation.
- `harness/workflows/agent-sprint-capsule.yaml` and `tools/New-SasSprintCapsule.ps1` — final handoff compression.
- `tools/validate-ai-layer.ps1` and `Tests/survey/test_agent_governance_doctrine_contracts.py` — instruction and governance enforcement.

## Completion standard
A task is complete only when:
1. changed files are named;
2. validation commands were actually run and exact results reported;
3. a commit SHA exists;
4. push and PR state are reported, and default-branch integration state is also reported; when the exact validated head is green, mergeable, authorized, dependency-satisfied, and unblocked, integrate it before completion rather than leaving it for a technician to request;
5. one exact next command is given.

Also report skipped checks, remaining gaps or risks, and the proof ceiling reached. A green static validator is not automatically runtime, target, deployment, or operator-acceptance proof.
## Forbidden behaviors
- Acknowledgment without mutation when mutation is authorized and required.
- Plans without execution.
- Summaries without proof.
- Completion claims without running checks.
- Secret, credential, live-target, or private-evidence exposure.
- Destructive cleanup, force-push, default-branch mutation, or scope expansion without explicit authority.

## MoonWake current Gear source consumer — SysAdminSuite #605
When the operator invokes MoonWake's 12th Gear for SysAdminSuite, **MoonWake remains sole source of Gear aliases, stage definitions, current-channel admission and native runtime contract**. Resolve the current upstream source with `harness/api/sas_moonwake_gear_consumer.cjs` and load `docs/agent/MOONWAKE-UPSTREAM-GEAR-CONSUMER.md`; do not fork a SysAdminSuite Gear runner, guess aliases from a quoted string, accept unmerged candidate as current, or mistake source readback for a native stage execution. The read-only adapter never authorizes Windows power changes. SysAdminSuite #605 S5/intentional-cold-boot G3/G4 live-mutation **HOLD** remains binding independently of a Gear invocation, code commit or merge.
