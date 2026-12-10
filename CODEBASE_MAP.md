# SysAdminSuite Codebase Map

## Windows Fan Control diagnostics and external shopping boundary
- `harness/api/fan-cooling-task-ownership.v1.json` + `harness/api/sas_fan_cooling_route.py` deterministically classify fan-control/thermal-diagnostic requests as SysAdminSuite work, shopping/cart/price requests as external shopping owner work, and mixed prompts as parallel splits. No live host control in the classifier.
- `docs/field/FAN-CONTROL-DIAGNOSTICS.md` owns the no-operator-desktop-delegation and CPU-fan protection runbook; `Tests/survey/test_fan_cooling_ownership_route.py` enforces synthetic routes. Shopping ledgers remain external and private.

## Dock incident evidence

- `Capture-DockIncident.cmd` → `scripts/Open-SasDockIncident.ps1` (canonical checkout and freshness) → `scripts/Get-SasDockIncident.ps1` → `scripts/SasDockIncident.psm1` collects Windows event and device state before any repair. [Dock Incident Capture](docs/field/DOCK-INCIDENT-CAPTURE.md) documents baseline comparison, coverage limits, and when to continue to Bluetooth recovery.

## Bluetooth peripherals and user-session services

- Technician/agent incident intake: `harness/api/bluetooth-peripheral-incident-route.v1.json` and `harness/api/agent-routing-manifest.json` route discovery/PIN/service symptoms directly to Field Workflow. `Tests/survey/test_bluetooth_incident_route.py` guards discoverability, rollout and non-destructive boundaries.
- Same-day sealed hotfix rollout: prepare once on approved SDK host, then `Install-BluetoothPeripheralRelease.cmd -ApprovedCommit <verified 40-hex commit>` from the **prepared** bundle installs side-by-side under user-local SysAdminSuite releases. No overwrite, auto-activation, service reset or target SDK; choose the approved release explicitly.

- `SasBluetooth.cmd` -> `scripts/SasBluetooth.ps1`: local API CLI for capability discovery, paired/connected mappings, exact-name/ID pairing, per-user saved-device restore/watch, service recovery and adapter escalation.
- `scripts/SasBluetoothProfile.psm1`: private profile persistence, exact saved endpoint selection, and recovery outcome policy.
- `scripts/SasBluetoothRuntime.psm1`, `scripts/SasBluetoothPairing.cs`, `scripts/Prepare-BluetoothPeripheralBundle.ps1`: coordinator-prepared, hash-verified portable runtime; target SDK unnecessary; no UAC/ACL/template policy changes.
- `docs/field/BLUETOOTH-PERIPHERAL-RECOVERY.md`: privileges, intended interactive-user session, deployment bounds, regression and physical-acceptance gates. `Tests/survey/test_bluetooth_peripheral_recovery.py` owns synthetic Windows service/preference regressions.
- `docs/plans/bluetooth-desktop-closeout-20261110.plan.md`: canonical P02/P12 successor map for SAS #562, BI #160 parent and separately owned BI #161 Cursor guard; preserves exact proof and dependency boundaries.

Use this map to load only the files needed for a task.

## Kronos clock field inventory

- `Report-KronosClocks.cmd` → `GetInfo/Open-KronosClockBatch.ps1` (checkout and network admission) → `GetInfo/Start-KronosClockBatch.ps1` → `GetInfo/Get-KronosClockInfo.ps1` is the technician batch path. `GetInfo/KronosClockBatch.psm1` owns exact evidence reconciliation and bounded read-only network checks.
- [Kronos clock batch field guide](docs/field/KRONOS-CLOCK-BATCH.md) defines inputs, report states and private output locations. The collector also supports the existing probe and saved-inventory modes.

## SysAdminSuite native Feature Atlas and one-command local Windows agent certification

- Source and platform truth: `harness/api/sas-feature-atlas.v1.json`, `harness/api/sas_feature_atlas.py`, `docs/FEATURE-ATLAS.md` (#590). Exact issue ownership, source candidate vs provider merge readback, ChatGPT Linux vs hosted Windows vs operator Windows, unverified vs qualified evidence, physical/audio acceptance and honest denominators are separate.
- Runnable local agent entry: `python -m harness.api.sas_windows_local_cert --expected-head <GITHUB_VERIFIED_SHA> --domains bluetooth,windows-services,intel-drivers --samples 1`. This invokes existing MCP stdio discovery, fixed read-only host inspector and independent private receipt verification, keeps raw results under existing private Findings, and writes sanitized UNVERIFIED Atlas candidates. No automatic repo publication, repair, pairing/reset, service/driver policy or privileged mutation. Local Windows host identity is not inferred from a bare environment variable.
- Tests: `python Tests/survey/test_sas_feature_atlas.py`, `python Tests/survey/test_sas_windows_local_cert.py` and Windows GitHub Actions native MCP execution + exact-head. Each source/host/merge proof dimension remains separately certificated.

## Windows Services, Intel driver and Bluetooth source-pinned local inspections

- `sas_host_inspect` is an actual registered on-demand MCP entry in the **existing** `harness/mcp/sas_agent_tools_server.py`. It delegates only to `harness/api/sas_host_adapter.py` and `scripts/Get-SasHostEvidence.ps1`; domain is exactly `bluetooth`, `windows-services`, or `intel-drivers`. Bluetooth preserves the saved paired/disconnected distinction using existing `SasBluetooth.cmd capabilities/list`, never the Add Device dialog. Windows Services reads local `Win32_Service`; Intel reads `Win32_PnPSignedDriver`. No installation, service start/stop, reset, pairing, driver or power-policy changes.
- Windows and the exact current local Git HEAD are mandatory; unsupported/stale states HOLD. Local raw identifiers and logs go only to the original private Findings producer; MCP returns a sanitized count and opaque event ID. Verify the private receipt with `sas_invocation_verify`. The caller's self-provided local HEAD and finding hash are not trusted human/agent provenance; audio/physical functionality remains unproven.
- `python Tests/survey/test_sas_host_adapter.py` exercises positive mocked invocation, no-raw-data, invalid-domain/source, non-Windows, fail-closed and no-mutation fixtures. GitHub CI separately parses Windows PowerShell source; actual user Windows host execution requires authenticated client consumption and normal local admission, not a simulated Windows fixture.

## Eighth Gear toolset certification and local agent economics

- Local source evaluator: `python -m harness.api.sas_agent_tool_eval evaluate`, actual n-sample p50/p95/p99: `python -m harness.api.sas_agent_tool_eval benchmark --iterations 20`, host/project file readiness: `python -m harness.api.sas_agent_tool_eval readiness`. The same tools are exposed through the existing on-demand MCP server as `sas_tools_evaluate`, `sas_tools_benchmark`, `sas_local_readiness`; no new daemon or evidence owner.
- Benchmarks certify real source/runtime Python invocation only; they never prove a Windows speaker, physical audio, authenticated actor, or current remote Git revision. The accountable plan is `docs/plans/eighth-gear-local-agent-tools-20261209.plan.md`, owner #587, dependent #583/#585, cross-harness MoonWake #1075.
- Normal agent intake discovers a tool from the repository, checks effect/replay and provenance, executes eligible actions, verifies the local finding receipt, measures time and evaluates failure denominators. A terminal printed command is not sufficient if the tool is reachable.

## Native local agent tool navigation and provenance

- `harness/mcp/sas_agent_tools_server.py` is the **implemented local MCP stdio adapter** to the same navigator, declared in `mcp/local/servers.json` and typed by `harness/api/sas-harness-api.json`. Project-scoped clients find this same tool server through `.mcp.json` (Claude), `.cursor/mcp.json` (Cursor), and `.codex/config.toml` (Codex); the entries are source-controlled, do not edit account settings and still require the client's ordinary project-trust / Python availability gate. A local agent can invoke `python -m harness.mcp.sas_agent_tools_server` as its client-managed tool subprocess, receiving `sas_tools_discover`, `sas_tool_describe`, `sas_attempt_admit`, `sas_invocation_verify`, and `sas_tool_run_offline`. No background daemon, raw shell execution, or Windows host change. `Tests/survey/test_sas_agent_tools_mcp.py` exercises actual JSON-RPC invocation and hashed private receipts.
- `harness/api/sas_agent_tool_navigator.py` is the executable JSON CLI for `discover --domain all|harness|evidence|bluetooth`, `describe TOOL_ID`, `admit --request PRIVATE_JSON` and `run TOOL_ID`. It reads existing `harness-command-registry.json`, outcome/artifact registries, the agent routing manifest and Bluetooth field contract. The offline `run` verb is restricted to reviewed repository-read-only Python validators; it never executes arbitrary command strings.
- Actual invocations write their stdout/stderr into private `Findings/tool-output` and emit a hashed `sas-finding-event/v1` through existing `sas_finding_ingest.py`. The result identifies the registered tool ID, local source hash, current Git HEAD when resolvable, effect class and actual exit status; caller identity is **unverified**, and host/physical acceptance is **unproven**.
- Windows field commands remain discoverable using existing canonical front doors (Bluetooth `Recover-BluetoothPeripheral.cmd`, `SasBluetooth.cmd`, dock, printer and other routes), but are **not executed** by the offline adapter without owning host-freshness, identity and approval gates. Use `Tests/survey/test_sas_agent_tool_navigator.py` and the existing SAS Finding Continuity CI.
- This extends the repository-wide attempt admission of #583/#584, with concrete tool execution owned by #585. It does not replace the Field Workflow or MoonWake Sixth Gear release runner.

## Repository-wide incident continuity and non-repetition admission

- `docs/plans/repository-wide-incident-continuity-20261209.plan.md` is the canonical **cross-domain** recovery lifecycle (not a Bluetooth-only handoff).
- `harness/api/sas_finding_ingest.py` and `docs/SAS_FINDING_CONTINUITY.md` own the existing private, append-only event store. `harness/api/sas_attempt_admission.py` is its offline read-only replay consumer; it never contacts targets, publishes evidence, or grants mutation authority.
- `harness/workflows/fresh-agent-intake.yaml` routes recurrence candidates through private evidence recovery and attempted-action admission before old troubleshooting is reoffered. `Tests/survey/test_sas_attempt_admission.py` covers replay, changed-precondition proof, invalid evidence, privacy and cross-lane fixtures.
- Bluetooth #580–#582, printers, docking stations, Android, CC readers, Cybernet and deployments inherit this global gate, while retaining their own product-specific skill, launcher and acceptance rules.

## Agent instruction architecture

- `AGENTS.md` — compact universal invariants and task-to-skill router; keep detailed procedures out of this file.
- `CLAUDE.md` — progressive-disclosure front door for Claude-compatible agents.
- `.claude/skills/*/SKILL.md` — task workflows that compose reusable capabilities.
- `.claude/capabilities/*.md` — stable atomic rules shared by multiple skills.
- `harness/api/agent-capability-manifest.json` — machine-readable skill/capability catalog and dependency graph.
- `harness/api/agent-routing-manifest.json` — deterministic task-signal catalog; equal-priority primary conflicts fail closed.
- `schemas/harness/agent-capability-manifest.schema.json` — fail-closed catalog schema.
- `tools/validate-ai-layer.ps1` — validates the instruction architecture, required safety language, and local-data exclusions.
- `Tests/survey/test_agent_instruction_factoring_contracts.py` — dependency-free factoring and anti-bloat contract.
- `Tests/survey/test_agent_capability_manifest_contracts.py` — machine-readable catalog contract.
- `Tests/survey/test_agent_routing_manifest_contracts.py` — deterministic routing and package-operation wiring contract.

## Windows Setup / OOBE -> BIOS / UEFI field recovery

- `START-HERE-WINDOWS-SETUP-BIOS.md` and `docs/field/WINDOWS-SETUP-UEFI-BIOS.md` — technician-first Shift+F10 CMD, `shutdown /r /fw /t 0`, Dell QCM1250 F2 fallback, evidence states, no desktop dependency or client-specific identity.
- `Open-WindowsSetupBios.cmd` — machine-neutral support-PC launcher delegating to existing `Run-FieldHotfixesGui.cmd`, never reboots the support PC.
- `configs/hotfix-commands/windows-setup-uefi-bios.json` — reviewed QR payload; Field Hotfixes GUI uses manifest-driven instructions; existing Cybernet setup registry repair stays a separate command.
- `Tests/survey/test_windows_setup_bios_field_contracts.py` and `.github/workflows/windows-setup-bios.yml` — offline contracts and CI regression for one-command exactness, safe routing, and proof classification; no live BIOS entry is inferred from CI.

## Printer field failure -> agent repair

- `Report-NorthwellPrinter-Issue.cmd` -> `scripts/Invoke-SasPrinterFieldIncident.ps1`: offline, non-elevated technician intake; controlled, privacy-safe handoff plus operator-private local finding input.
- `docs/field/PRINTER-INCIDENT-AGENT-RUNBOOK.md` and `harness/api/printer-field-incident-route.v1.json`: canonical M0–M6 symptom resolution, TokenCorridor P04 + P08/P82/P07, privacy, regression, rollback and live-proof boundaries. `AGENTS.md` and the Field Workflow skill route plain-language technician queries here.
- `Tests/survey/test_printer_field_incident_contracts.py` and `.github/workflows/printer-field-incident.yml`: static and executable Windows fixture checks; never touch live printers.

## Operational harness infrastructure

- `harness/workflows/fresh-agent-intake.yaml` — canonical fresh-agent sequence: governance, Git preservation, requested-goal/desired-state resolution, routing, execution, validator selection, artifacts, continuation, and handoff.
- `harness/api/operational-harness-manifest.json` — central machine-readable inventory of maps, workflows, registries, validators, hooks, skills, reports, run context, handoff, text policy, and CI.
- `harness/api/harness-command-registry.json` — canonical build, test, run, deployment, restart-complete S4U AutoLogon, and optional runtime-proof command index with mutation/network classification.
- `harness/api/harness-validator-registry.json` — canonical validator commands, scope selection, blocking posture, escalation, and proof descriptions.
- `harness/api/harness-artifact-registry.json` — artifact types, generators, locations, naming conventions, tracking, live-data boundaries, and critical deployment/runtime proof roles.
- `harness/api/harness-outcome-registry.json` — command-by-command success artifact, terminal outcome, and same-turn continuation authority; a green validator or dry run is not completion when the requested goal remains unproven.
- `harness/api/deployment-state-registry.json` — AutoLogon/Cybernet desired-state authority. Resolves test/live-cert/deploy/runtime wording, pins the five operator-confirmed package source paths, preserves proven clinical-core state, enforces AutoLogon-last ordering and restart, and names critical artifacts.
- harness/api/operational-publication-boundary.v1.json, schemas/harness/operational-publication-boundary.schema.json, and harness/validators/validate-operational-publication-boundary.py — reusable authority→event→projection→publication contract: provider-independent logical artifact identity, orthogonal operational/publication state, idempotent event promotion, private publication manifests, manual publication gates, fail-closed drift, no automatic reverse sync, and the rule that downstream visibility must never become an upstream availability dependency.
- `harness/api/sas-android-provider-boundary.v1.json`, `schemas/harness/sas-android-provider-boundary.schema.json`, `harness/validators/validate-sas-android-provider-boundary.py`, `Tests/survey/test_sas_android_provider_boundary_contracts.py`, `docs/research/sas-android-provider-p97-reference-architecture-20261007.md`, and `docs/plans/sas-android-management-plane-p04-p82-20261007.plan.md` — reusable AndroidProvider management-plane contract and execution handoff: PTop/AdminBox node roles, offline qualified Platform-Tools, one loopback-only host provider, transport-independent device identity, orthogonal capability/authority/proof, mandatory cleanup, ADB CLI as the current backend, and H&H CC-reader as a workload consumer rather than the generic provider owner.
- harness/api/hh-cc-reader-firmware-policy.json, schemas/harness/hh-cc-reader-firmware-policy.schema.json, harness/api/hh_cc_reader_estate_authority.py, harness/api/hh_cc_reader_estate_packet_normalize.py, harness/api/hh_cc_reader_firmware_roundtrip.py, harness/api/hh_cc_reader_firmware_event.py, schemas/harness/hh-cc-reader-firmware-event.schema.json, harness/api/hh-cc-reader-live-execution-boundary.v1.json, harness/api/hh_cc_reader_live_execution_boundary.py, harness/api/hh_cc_reader_paxstore_terminal_observe.py, harness/api/hh_cc_reader_paxstore_ui_observation.py, harness/api/hh_cc_reader_version_domain.py, harness/api/hh_cc_reader_adb_control_plane.py, Evaluate-HHCCReaderEstateAuthority.cmd, Normalize-HHCCReaderEstatePacket.cmd, Evaluate-HHCCReaderFirmwareRoundtrip.cmd, Normalize-HHCCReaderFirmwareBatch.cmd, Export-HHCCReaderFirmwareEvent.cmd, Observe-HHCCReaderPaxstoreTerminal.cmd, Ingest-HHCCReaderPaxstoreUiObservation.cmd, Classify-HHCCReaderVersionDomain.cmd, Prepare-HHCCReaderAdbHost.cmd, Probe-HHCCReaderAdb.cmd, Capture-HHCCReaderAdbInventory.cmd, Certify-HHCCReaderAdbTcpip.cmd, Certify-HHCCReaderRemoteView.cmd, Evaluate-HHCCReaderAdbControlPlane.cmd, docs/HH_CC_READER_FIRMWARE_OBSERVATION_PROGRAM.md, docs/HH_CC_READER_ADB_ADMIN_BOX_WORKFLOW.md, and harness/validators/validate-hh-cc-reader-firmware-policy.py — H&H PAX A80 firmware decision authority plus the Admin Box ADB control-plane: preserves Active Outdated client semantics, the accepted candidate set, deterministic default target 2.0.15.260522, the open 2.0.14.221110 discrepancy, supersession rules, pre-mutation gates, PROVEN_PATH acceptance, the read-only estate checklist evaluator, P5-B settled/derivable packet normalization, offline round-trip/batch admission seams (identity, baseline, restore-path, preview, rollback compare), deterministic hh-cc-reader-firmware-event/v1 producer handoff (tracker/spreadsheet/company-share independent), the P95 live-execution boundary that prevents nonblocking harness/project work from displacing the active firmware gate, the thin PAXSTORE getTerminalBySn observation seam (owned-estate missing keys map to AUTHORIZED_ACCESS_SETUP_REQUIRED), the Terminal Management UI ingest seam with optional UI/API parity, labeled version-domain classification that keeps campaign 2.0.15.260522 unresolved until section/heading evidence binds it, and typed Admin Box ADB host/USB/inventory/network/remote-view workflows that never authorize mutation.

- `schemas/harness/harness-outcome-registry.schema.json` and `schemas/harness/deployment-state-registry.schema.json` — fail-closed schemas for outcome/continuation and desired-state contracts.
- `harness/skills/harness-maintenance/SKILL.md` — scoped procedure for harness-only changes without modifying product behavior or `AGENTS.md`.
- `harness/skills/outcome-driven-execution/SKILL.md` — prevents agents from handing safe executable work back to the operator after tests, plans, fixtures, or transport live certs.
- `harness/skills/cybernet-autologon-deployment-state/SKILL.md` — makes AutoLogon test/live-cert/deploy requests converge on real S4U application plus the required target restart; preserves already-proven clinical-core state and treats runtime proof as optional higher-ceiling evidence.
- `harness/validators/validate-harness-registries.py` — dependency-free integrity check for registries, source paths, fresh-agent workflow, skills, deployment-state wiring, and report wiring.
- `harness/validators/validate-outcome-contracts.py` — proves every canonical command resolves a concrete artifact/outcome and deploy-plan continuations stay same-turn.
- `harness/validators/validate-deployment-state-contracts.py` — cross-checks desired-state routing against package catalogs, real S4U/restart/runtime entrypoints, command/outcome registries, and critical artifacts.
- `harness/reports/render-harness-status.py` — renders a current English registry, desired-state, and proof status without modifying tracked docs.
- `schemas/harness/operational-harness-manifest.schema.json` — fail-closed schema for the central harness inventory.
- `harness/workflows/operational-harness-maintenance.yaml` — bounded implementation, validation, failure handling, commit, desired-state/outcome continuation, and handoff sequence.
- `harness/workflows/outcome-driven-execution.yaml` — treats validation/dry-run/fixture/transport-cert success as admission and continues until artifact, deployment, runtime proof, or a real external blocker.
- `harness/workflows/cybernet-autologon-deployment-state.yaml` — explicit Cybernet clinical-core → AutoLogon S4U apply → required restart-complete deployment state chain; runtime proof is optional and must not delay deployment.
- `harness/workflows/operational-harness-publish.yaml` — separate operator-approved push and pull-request publication sequence.
- `Tests/survey/test_operational_harness_completeness_contracts.py` — proves required manifest components exist, are tracked, and are wired into hooks, CI, reports, and this map.
- `scripts/check-repo-text-policy.py` and `.gitattributes` — validate canonical LF storage in Git while allowing Windows checkout endings; prevent CRLF from being misreported as trailing whitespace.
- `.githooks/pre-commit`, `.githooks/pre-push`, and `scripts/install-local-harness-hooks.sh` — local staged, push, evidence, outcome-contract, deployment-state, and contract guardrails.
- `docs/HARNESS_STATUS.md` — English operator report of working components, AutoLogon/Cybernet desired-state behavior, repaired boundaries, known gaps, and proof ceilings.
- `.github/workflows/harness-infrastructure.yml` — completeness, outcome/deployment-state contract, local-harness, text-policy, syntax, whitespace, and Windows handoff CI gate.
- `.github/workflows/harness-registry-integrity.yml` — focused registry/schema/outcome/deployment-state integrity, fresh-agent wiring, report-rendering, hook-syntax, and whitespace CI gate; it reruns when the AutoLogon/Cybernet deployment surfaces or product truths it validates change.

## Antivirus ownership and status contract

SysAdminSuite owns installed antivirus providers, scheduling and operational
receipts. [FileSteward](https://github.com/EndeavorEverlasting/FileSteward/blob/main/docs/antivirus.md)
owns opted-in directory inspection, signature trust, match evidence and
review. An exact match goes to local human review. Remediation requires
independent operator approval in FileSteward.

The FileSteward scheduler interface consumes only a process exit status.
Completion does not encode match presence. Partial coverage remains
incomplete even when FileSteward saw a match. The adapter never imports
the private review queue, paths, file hashes, or approval state.
`scripts/sas_antivirus_semantics.py` is the consumer mapping and validates
the public JSON from `filesteward antivirus contract`. The validation command
runs without an installed provider or OS scheduler.

## Package analysis

- `.claude/skills/package-static-analysis/SKILL.md` — umbrella package workflow across static, semantic, offline trust, and VM qualification.
- `.claude/capabilities/package-*.md` — atomic package inspection, semantic enrichment, offline trust, and VM-qualification capabilities.
- `harness/workflows/package-analysis.yaml` — canonical package-analysis workflow mapping inputs to entrypoints.
- `harness/api/package-static-analysis-skill.json`, `package-semantic-analysis-skill.json`, `package-trust-verification-skill.json`, `package-vm-qualification-skill.json` — operation manifests.
- `scripts/Invoke-SasPackageTrust.ps1` and `tools/package-analysis/SasPackageTrustInterop.cs` — cache-only WinTrust trust gate.
- `tools/package-analysis/validate_vm_qualification_profile.py` — fail-closed disposable-VM qualification validator; never starts a VM.
- `docs/PACKAGE_STATIC_ANALYSIS.md`, `PACKAGE_SEMANTIC_ANALYSIS.md`, `PACKAGE_TRUST_VERIFICATION.md`, `PACKAGE_VM_QUALIFICATION_PROFILES.md` — operator guides and proof ceilings.
- `Tests/survey/test_package_*_contracts.py` and `Tests/survey/Test-PackageTrustVerificationContracts.ps1` — focused package contracts.
- `.github/workflows/package-static-analysis.yml` — Ubuntu/Windows package-analysis CI gate.

## Developer workstation provisioning

- `Manage-AndroidToolchain.cmd`, `Manage-AdminBoxAndroidToolchain.cmd`, `scripts/Invoke-SasAndroidToolchain.ps1`, `Config/android-toolchain-profile.json`, `Config/android-adminbox-toolchain-profile.json`, and `docs/ANDROID_TOOLCHAIN_PROVISIONING.md` — role-factored Android Inventory/Plan/Apply/Verify/Repair on one shared engine: preserved `ptop_lab` front door plus the Admin Box 1 `adminbox_reference` front door; official acquisition and independent installation, CLI, GUI, build, emulator and SAS qualification proof.
- `Tests/survey/test_android_toolchain_contracts.py`, `Tests/Fixtures/android-toolchain/`, and `.github/workflows/android-toolchain.yml` — synthetic negative controls and bounded fixture execution; no live workstation proof.
- `docs/plans/android-adminbox1-coldstart-bootstrap-p04-20261010.plan.md`, `docs/handoff/android-adminbox1-bootstrap-opencode-20261010.md`, `docs/plans/android-suite-closeout-dispatch.provisional.json`, and `Tests/survey/test_android_adminbox_coldstart_dispatch_contracts.py` — **MANDATORY Admin Box 1 OpenCode first-run cold-start** before SAS provider closeout: PTop-only lifecycle role factoring, official SDK/Android CLI/Studio/JDK acquisition, approved-network/offline stage, fresh-shell real verification, disjoint P04 worker ownership and independent SAS Platform-Tools authority. These are integrated execution instructions and static gates, **not proof that Admin Box 1 was already installed**.

- `docs/DEVELOPER_WORKSTATION_PROVISIONING.md` — layered WezTerm terminal, tmux workspace, Windows WSL backend, native-Linux backend, PowerShell fallback, and ownership contract.
- `docs/DEVELOPER_WORKSTATION_PR_STACK.md` — preservation, blocking, repair, and supersession decisions for workstation PRs #199–#204.
- `schemas/harness/developer-workstation-profile.schema.json` — fail-closed v3 terminal/workspace/backend/shell/agent-domain contract.
- `Config/developer-workstation-profile.sample.json` — sanitized v3 sample with Windows WSL and native-Linux tmux backends plus Windows PowerShell fallback.
- `Tests/survey/test_developer_workstation_profile_contracts.py` — dependency-free layer, domain, safety, negative-case, discoverability, and optional JSON Schema validation.
- `schemas/harness/developer-workstation-run.schema.json` — canonical workstation operation/run envelope.
- `schemas/harness/developer-workstation-lifecycle-result.schema.json` — lifecycle outcomes, states, reason codes, artifact references, and proof flags.
- `harness/api/developer-workstation-artifact-types.json` — closed artifact role registry; runtime output stays under ignored run roots.
- `Tests/Fixtures/developer-workstation-lifecycle/` — sanitized success, partial, failure, action-required, and unsupported lifecycle fixtures.
- `Tests/survey/test_developer_workstation_lifecycle_contracts.py` — dependency-free lifecycle schema, registry, fixture, API, workflow, and evidence-boundary contracts.
- `scripts/Invoke-SasWindowsTmuxWorkspace.ps1` — Plan/Apply/Start/Status/Stop/Repair/Rollback service for the Windows WezTerm → WSL → tmux workspace.
- `scripts/*-SasWindowsTmuxWorkspace.ps1` — stable technician-facing lifecycle entrypoints.
- `Config/wezterm-windows-tmux.lua.template` — managed native Windows WezTerm configuration that enters WSL tmux `dev` and retains a PowerShell fallback.
- `Launch-WorkstationWezTerm.ps1` and `.cmd` — detached daily launcher; the GUI is always started through `wezterm-gui.exe`.
- `Tests/Fixtures/windows-tmux-workspace/` — sanitized healthy, missing, stale, malformed, nested, failure, and rollback fixture inputs.
- `Tests/survey/test_windows_wezterm_tmux_service_contracts.py` and `Tests/Pester/WindowsWezTermTmuxService.Tests.ps1` — temporary-HOME lifecycle, preservation, launcher, and ownership proof.
- `.github/workflows/windows-wezterm-tmux-service.yml` — Windows fixture lifecycle and Pester CI gate.

## Developer workstation inventory

- `docs/DEVELOPER_WORKSTATION_INVENTORY.md` — read-only host inventory surface, detected fields, reason codes, proof ceiling, and fixture strategy.
- `schemas/harness/developer-workstation-inventory.schema.json` — typed terminal, domain, tmux, service, agent, lifecycle, and proof-ceiling inventory v2.
- `scripts/Get-SasDeveloperWorkstationInventory.ps1` — read-only Windows/WSL domain collector with lifecycle artifact output.
- `scripts/get-sas-developer-workstation-inventory.sh` — read-only native-Linux/WSL-context collector with lifecycle artifact output.
- `scripts/Render-SasWorkstationInventoryEnglish.py` — dependency-free English renderer for inventory results.
- `Tests/Fixtures/workstation-inventory/` — Windows-native, Linux-native, WSL, missing-tools, malformed-output, and unsupported-platform fixtures.
- `Tests/survey/test_developer_workstation_inventory_contracts.py` — dependency-free schema, fixture, renderer, script, and wiring contracts.
- `.github/workflows/developer-workstation-inventory.yml` — contract, schema, PowerShell fixture, and Bash fixture CI gates.

## Developer workstation agent routing

- `.claude/skills/developer-workstation/SKILL.md` — progressive-disclosure workflow that routes to application entrypoints.
- `.claude/capabilities/workstation-*.md` and `.claude/capabilities/agentswitchboard-invocation.md` — atomic inventory, plan, configuration, backend, session, agent, adapter, and rollback rules.
- `harness/api/developer-workstation-agent-routing.json` — deterministic trigger and terminal-context record.
- `schemas/harness/developer-workstation-agent-routing.schema.json` — fail-closed routing contract.
- `Tests/survey/test_developer_workstation_agent_harness_contracts.py` — trigger uniqueness, path, manifest, context, and prompt/application separation tests.

## Native Linux workstation host

- `scripts/invoke-sas-linux-tmux-workspace.sh` — native Plan/Apply/Start/Status/Stop/Repair/Rollback lifecycle implementation.
- `scripts/*-sas-linux-tmux-workspace.sh` — stable operator entrypoints with Plan as the installation default.
- `Config/wezterm-linux-tmux.lua.template`, `Config/tmux-sysadminsuite.conf`, and `Config/bashrc-sysadminsuite.sh` — bounded native-Linux managed fragments.
- `Tests/Fixtures/linux-tmux-workspace/` and `Tests/survey/test_linux_wezterm_tmux_contracts.py` — required-failure and temporary-HOME lifecycle proof.
- `docs/DEVELOPER_WORKSTATION_LINUX_HOST.md` — operator commands, preservation rules, and the native-GUI proof ceiling.
- `.github/workflows/linux-wezterm-tmux-host.yml` — Ubuntu fixture contract gate; it is not a native desktop GUI claim.

## End-to-end validation

- `docs/END_TO_END_TESTING_POSTURE.md` — default merge/release proof posture and E2E safety classes.
- `docs/SOFTWARE_INSTALL_E2E.md` — fixture software-install proof, deltas, logs, artifacts, and proof ceiling.
- `.claude/skills/end-to-end-validation/SKILL.md` — task workflow for composed integration and runtime gates.
- `.claude/capabilities/end-to-end-testing.md` — reusable E2E invariants.
- `harness/e2e/e2e-profiles.json` — default fixture/loopback journey catalog.
- `schemas/harness/e2e-validation-profiles.schema.json` — E2E profile schema.
- `scripts/Invoke-SasEndToEndValidation.ps1` — one-command E2E gate and evidence emitter.
- `scripts/Invoke-SasSoftwareInstallE2E.ps1` — runs the real operator wrapper and installer process against an isolated fixture target.
- `Tests/survey/test_e2e_default_posture_contracts.py` — default-posture, software-install, and profile contract.
- `.github/workflows/default-e2e-validation.yml` — executable default E2E CI gate.

## AutoLogon proof contract floor

- `docs/AUTOLOGON_PROOF_CONTRACT_FLOOR.md` — frozen operation IDs, existing-emission ledger, migration boundaries, proof classifications, and privacy ceiling.
- `schemas/harness/autologon-*.schema.json` — canonical deployment, final-gate, state, session-access, technician-runtime, operator-local source-evidence, and public-receipt contracts.
- `harness/api/autologon-artifact-types.json` — closed artifact-role registry and canonical run-context requirements.
- `harness/workflows/autologon-proof-contract-floor.yaml` — frozen workflow mapping without application or live-execution authority.
- `Tests/Fixtures/autologon-contract-floor/` — sanitized success, failure, overclaim, and private-field fixtures.
- `Tests/survey/test_autologon_proof_contract_floor_contracts.py` — dependency-free schema, fixture, operation, artifact, privacy, proof-ceiling, migration, and CI validator.
- `.github/workflows/autologon-proof-contract-floor.yml` — focused offline contract and Draft 2020-12 validation gate.

## AutoLogon agent routing

- `.claude/skills/autologon-deployment/SKILL.md` — progressive-disclosure orchestration for planning, canonical admin deployment, and post-reboot proof.
- `.claude/capabilities/autologon-deployment-orchestration.md` — admin identity, authority, canonical entrypoint, guardrail, and deployment-ceiling contract.
- `.claude/capabilities/autologon-runtime-proof.md` — signed-in identity, current-token access, application observation, and runtime-ceiling contract.
- `harness/api/agent-capability-manifest.json` and `harness/api/agent-routing-manifest.json` — deterministic plan, admin, and runtime activation authority.
- `Tests/survey/test_autologon_agent_harness_contracts.py` — activation, collision, ambiguity, negative-routing, prompt/application separation, and proof-ceiling contracts.

## AutoLogon canonical fixture E2E

- `scripts/Invoke-SasAutoLogonE2E.ps1` — composed zero-network runner for the real AutoLogon entrypoint, harmless generated installer, canonical SMB/task fixture adapter, final gate, state failure matrix, teardown, and sanitized receipt ingest.
- `Tests/Fixtures/autologon-canonical-e2e/scenarios.json` — closed success and deterministic failure matrix; fixture identity and S-1-5-18 markers never become live proof.
- `schemas/harness/autologon-canonical-e2e-result.schema.json` — closed composed-result contract with explicit simulated-SYSTEM and no-live-proof boundaries.
- `harness/e2e/e2e-profiles.json` — dedicated `autologon` profile and `autologon-canonical-fixture-e2e` journey; the default profile remains unchanged.
- `Tests/survey/test_autologon_canonical_e2e_contracts.py`, `Tests/Pester/AutoLogonCanonicalE2E.Tests.ps1`, and `.github/workflows/autologon-canonical-e2e.yml` — offline, Windows PowerShell 5.1 parser/Pester, executable journey, and sanitized artifact gates.

## AutoLogon administrator and runtime operations

- `docs/AUTOLOGON_DEPLOYMENT_WORKFLOW.md` — canonical administrator SYSTEM workflow documentation; current package disposition still blocks canonical SYSTEM AutoLogon live installation.
- `docs/AUTOLOGON_KERBEROS_S4U_PILOT.md` — internal S4U apply-engine reference; proves the clean pre-reboot Winlogon state used by the restart-complete wrapper.
- `docs/AUTOLOGON_PHYSICAL_PILOT_CHECKLIST.md` — one-target go/no-go checklist; it is not an alternate command authority.
- `scripts/Invoke-SasAutoLogonDeployment.ps1` — canonical administrator SYSTEM entrypoint, usable only when its package disposition/gates permit it; current package catalog keeps canonical SYSTEM AutoLogon blocked.
- `scripts/Invoke-SasAutoLogonKerberosS4UPilot.ps1` — real S4U apply engine. Its `KERBEROS_S4U_AUTOLOGON_CONFIGURED_REBOOT_PROOF_PENDING` result is an internal pre-reboot gate, not technician deployment completion.
- `scripts/Invoke-SasAutoLogonS4URestartDeployment.ps1` — current AutoLogon-only field deployment behind `sas autologon Remote HOST`; runs the S4U engine, restarts the target, observes the restart cycle, and emits `autologon_s4u_deployment_result.json`.
- `scripts/Invoke-SasCybernetSoftwareDeployment.ps1` and `Deploy-CybernetSoftware.cmd` — full software deployment behind `sas cybernet Deploy HOST`: five clinical applications first, AutoLogon last, then required target restart.
- `scripts/Show-SasAutoLogonResult.ps1` and `Inspect-LatestAutoLogon.cmd` — read-only public-safe classification, cleanup/remnant, digest-continuity, and proof-ceiling presentation without identities or paths.
- `scripts/Invoke-SasAutoLogonSessionAccessProof.ps1` — bounded expected-account current-token path access and optional create/remove marker proof from the real signed-in session.
- `scripts/Start-SasAutoLogonTechnicianRuntimeProof.cmd` and `scripts/Invoke-SasAutoLogonTechnicianRuntimeProof.ps1` — optional actual-session application readiness and technician behavior observation; success requires `TECHNICIAN_OBSERVED_LIVE_RUNTIME`.
- `Tests/Fixtures/autologon-result-inspector/`, `Tests/Pester/AutoLogonCanonicalResultPresenter.Tests.ps1`, and `Tests/survey/test_autologon_admin_runtime_runbook_contracts.py` — safe presenter fixture, Windows execution, documentation, privacy, command, index, and CI contracts.

## AutoLogon / Cybernet field desired state

- `configs/software-packages/windows-native-package-sets.json` defines `cybernet-clinical-core` (five apps), `cybernet-autologon-only`, and full `cybernet-clinical-workstation` with AutoLogon last.
- The five operator-confirmed source entries are pinned by `harness/api/deployment-state-registry.json`; `harness/validators/validate-deployment-state-contracts.py` cross-checks each package id, folder, entrypoint, and enabled state against the package-set catalog.
- `configs/software-packages/approved-apps.json` and the package-set catalog currently mark AutoLogon install-enabled but canonical LocalSystem install disabled after failed runtime validation; do not infer that the six-package SYSTEM path is safe.
- `harness/api/deployment-state-registry.json` is the harness authority for interpreting field intent against that current product truth.
- Full software deployment resolves to `sas cybernet Deploy HOST`: five clinical applications first, AutoLogon last through S4U, then the required target restart. Terminal status is `CYBERNET_SOFTWARE_DEPLOYMENT_COMPLETED_RESTARTED`.
- When the five clinical-core apps are already proven installed/accepted, preserve them; do not reinstall them merely to reach AutoLogon. Use `sas autologon Remote HOST`.
- `test AutoLogon`, `deploy AutoLogon`, or AutoLogon/Cybernet `live cert` with one authorized Cybernet and mutation authority resolves to the real AutoLogon deployment lane, not fixture or transport-only certification.
- `KERBEROS_S4U_AUTOLOGON_CONFIGURED_REBOOT_PROOF_PENDING` proves only the internal pre-reboot apply gate. Do not stop there.
- AutoLogon deployment completion requires `autologon_s4u_deployment_result.json` with `AUTOLOGON_DEPLOYMENT_RESTART_COMPLETED`, `automatic_reboot_performed=true`, `restart_offline_observed=true`, and `restart_online_observed=true`.
- Runtime proof is optional higher-ceiling evidence after restart-complete deployment. When explicitly requested, run `scripts\Start-SasAutoLogonTechnicianRuntimeProof.cmd targets\local\autologon-runtime.json` from the actual AutoLogon desktop; success requires `TECHNICIAN_OBSERVED_LIVE_RUNTIME`, `runtime_proof=true`, and `overall_success=true`.

## Repo doctrine

- `README.md` — user entrypoint, repo layout, runtime policy, and local source folder policy.
- `docs/HARNESS_COMPLETION_PLAN.md` — AI harness completion sequencing; load for harness work, not every task.
- `docs/PYDANTIC_AI_CAPABILITY_ADAPTER_DECISION.md` — boundary for capability-oriented adapters; repo-local skills/capabilities remain authoritative.
- `docs/ENGLISH_LOG_ARTIFACT_CONTRACT.md` — future English report/run-context artifact contract.
- `docs/OPERATIONAL_POSTURE.md` — lane model for survey, dashboard probes, deployment, mapping, and teardown.
- `docs/HARNESS_DISCIPLINE.md` — full repository mutation and PR/worktree operation contract.
- `docs/LOCAL_REFERENCE_POLICY.md` — gitignored operator-local reference rules.

## Cybernet hardware batch configuration

- `Hardware/Cybernet/README.md` — operator sequence, authority boundaries, COM local-only rule, and proof ceiling.
- `Hardware/Cybernet/Invoke-CybernetBatchConfiguration.ps1` — Plan/Apply/Validate orchestrator; Plan is the default.
- `Hardware/Cybernet/Set-NoSleep.ps1` — bounded AC/DC standby and hibernate idle timeout configuration with readback.
- `Hardware/Cybernet/Set-PowerButtonDoNothing.ps1` — wrapper for the canonical Windows physical power-button hardening lane.
- `Hardware/Cybernet/Disable-PrivacyButton.ps1` and `Enable-PrivacyButton.ps1` — DDC/CI VCP `0xCA` apply and exact-manifest restore wrappers.
- `Hardware/Cybernet/COM-Port-Check.ps1` — read-only COM1-COM4 validation and local AutoFix routing.
- `Hardware/Cybernet/PostInstall-Validation.ps1` — read-only composed hardware validation.
- `Run-CybernetBatchConfiguration.cmd` — one-target Plan/Apply/Validate launcher.
- `Tests/survey/test_cybernet_hardware_batch_contracts.py`, `Tests/Pester/CybernetHardwareBatch.Tests.ps1`, and `.github/workflows/cybernet-hardware-batch.yml` — static, parser, fixture, composition, and CI proof.

## Cybernet power and display-button control

- `docs/CYBERNET_POWER_HARDENING.md` — operator contract, proof ceilings, pilot sequence, and rollback guidance for Windows power-button and MCCS display-button control.
- `scripts/Invoke-SasCybernetPowerHardening.ps1` — bounded network lane for the Windows physical power-button action.
- `scripts/Invoke-SasCybernetDisplayButtonControl.ps1` — bounded Probe, Apply, and Restore lane for MCCS 2.2 VCP `0xCA` display-controller buttons.
- `scripts/SasDdcciMonitorControl.cs` — repo-owned Windows Monitor Configuration API helper with eligibility, readback, and rollback enforcement.
- `QRTasks/Test-DisplayMenuButtonEvent.ps1` — read-only local Windows-event probe; it does not apply DDC/CI changes.
- `Tests/Pester/CybernetPowerHardening.Tests.ps1` and `Tests/Pester/CybernetDisplayButtonControl.Tests.ps1` — Windows parser, compilation, and mutation-boundary contracts.
- `Tests/survey/test_cybernet_power_hardening_contracts.py` and `Tests/survey/test_cybernet_display_button_control_contracts.py` — dependency-free contract checks.
- `.github/workflows/cybernet-power-hardening.yml` and `.github/workflows/cybernet-display-button-control.yml` — executable Windows fixture gates.

## Survey and low-noise files

- `survey/README.md` — Bash-on-Windows survey entrypoints and field command standards.
- `survey/naabu_profiles.json` — doctrine source for approved Naabu profiles.
- `Config/cybernet-naabu-profiles.json` — generated runtime profile config.
- `survey/sas-run-naabu-pipeline.sh` and `survey/sas-run-packet-probe.sh` — preferred packet-probe wrappers.
- `docs/LOW_NOISE_SURVEY_DOCTRINE.md` — narrative low-noise policy.
- `docs/SURVEY_LANES.md` and `targets/README.md` — local target intake and tracked fixture boundaries.

## Cybernet deployment topology survey loop

Answers only *where* a bounded targeted pass is justified. Never decides whether a host is a Cybernet.

- `START-HERE-CYBERNET-TOPOLOGY-SURVEY.md` and `Run-CybernetTopologySurvey.cmd` — operator contract and the single repeat-safe technician front door; the first click and every later click run the same iteration.
- `scripts/Invoke-SasCybernetTopologySession.ps1` — session entry behind the CMD; absorbs `ingest/` and `inbox/`, recomputes eligibility, and writes the probe plan, review queue, run summary, and operator handoff.
- `scripts/SasCybernetTopologySession.psm1` — offline session engine: idempotent bootstrap, evidence merge and dedupe, freshness refresh, run-to-run delta, and bundle export/import.
- `DeploymentTracker/CybernetTopology.Eligibility.psm1` — the only eligibility authority. Do not reimplement its semantics in the session lane.
- `Config/Cybernet/sas-cybernet-topology-evidence-bundle.v1.schema.json` — technician-to-technician share bundle; always operator-local data and never committed.
- `docs/CYBERNET_DEPLOYMENT_TOPOLOGY_REGISTRY.md` — registry design, authority split, and corroboration rules.
- `Tests/Pester/CybernetTopologySession.Tests.ps1` — idempotency, merge, delta, bundle exchange, launcher, and no-network contracts.
- Session state lives under gitignored `evidence/CybernetTopology/`. `BUDGET_NOT_DECLARED` in a probe plan means not yet permitted, not unlimited.

## Dashboard and field entry

- `docs/DASHBOARD_ENTRYPOINT.md` — canonical field and IT/developer launcher guidance.
- `START-HERE-SysAdminSuite-Dashboard.bat` — field-user dashboard launcher.
- `Launch-SysAdminSuiteDashboard.Host.bat` — IT/developer dashboard launcher.
- `dashboard/test_relay_cancel_e2e.py` — real relay cancellation journey over loopback.
- `dashboard/test_relay_abort_e2e.js` — real relay/client abort journey over loopback.

## Canonical build, test, deployment, and runtime commands

The machine-readable command authority is `harness/api/harness-command-registry.json`; do not reconstruct commands from memory. The terminal-outcome authority is `harness/api/harness-outcome-registry.json`. For AutoLogon/Cybernet field work, resolve `harness/api/deployment-state-registry.json` before treating a test or live cert as complete.

| Intent | Canonical command | Boundary |
|---|---|---|
| Harness registry validation | `python harness/validators/validate-harness-registries.py` | Local/read-only; emits registered validation result |
| Outcome contract validation | `python harness/validators/validate-outcome-contracts.py` | Local/read-only; rejects tests-only/status-only endpoints |
| Deployment-state validation | `python harness/validators/validate-deployment-state-contracts.py` | Local/read-only; rejects AutoLogon/Cybernet diagnostic-only substitutes, missing restart, and product-truth drift |
| Harness completeness | `python Tests/survey/test_operational_harness_completeness_contracts.py` | Local/read-only |
| Broad offline floor | `bash tests/survey/run_offline_survey_tests.sh` | Local/read-only |
| PowerShell tests | `pwsh -NoProfile -ExecutionPolicy Bypass -File tools/Test-Pester5Suite.ps1 -TestPath Tests/Pester` | Local/read-only |
| Managed tests | `dotnet test SysAdminSuite.sln -c Release --verbosity normal` | Build/test only |
| Dashboard build | `dotnet publish src/SysAdminSuite.DashboardHost/SysAdminSuite.DashboardHost.csproj -c Release -r win-x64 --self-contained false -o tools/publish/SysAdminSuite.DashboardHost` | Build output only; continue to launcher when requested goal is run |
| Cybernet hardware plan | `sas cybernet Plan HOST` | No target contact; hardware-only plan |
| Cybernet hardware apply | `sas cybernet Apply HOST` | Authorized hardware-only target mutation; not the software deployment command |
| Full Cybernet software deployment | `sas cybernet Deploy HOST` | Five clinical apps → AutoLogon last through S4U → automatic target restart; terminal status `CYBERNET_SOFTWARE_DEPLOYMENT_COMPLETED_RESTARTED` |
| AutoLogon-only deploy/test/live-cert | `sas autologon Remote HOST` | Real S4U AutoLogon apply → automatic target restart; terminal classification `AUTOLOGON_DEPLOYMENT_RESTART_COMPLETED` |
| Optional AutoLogon actual-session runtime proof | `scripts\Start-SasAutoLogonTechnicianRuntimeProof.cmd targets\local\autologon-runtime.json` | Higher-ceiling proof after restart-complete deployment; it is not a prerequisite for deployment completion |

## Validation and tests

- `harness/api/harness-validator-registry.json` — canonical validator selection by changed surface and proof ceiling.
- `harness/api/harness-outcome-registry.json` — maps validation/build/plan/deploy/runtime commands to terminal artifacts and safe continuations.
- `harness/api/deployment-state-registry.json` — maps AutoLogon/Cybernet field intent and existing state to the required product/restart/runtime state chain.
- `harness/validators/validate-harness-registries.py` — first harness integrity gate.
- `harness/validators/validate-outcome-contracts.py` — rejects command chains that can stop at a green test while the requested goal remains unproven.
- `harness/validators/validate-deployment-state-contracts.py` — rejects state chains that confuse transport/fixture proof with AutoLogon application, required restart, or optional runtime proof.
- `harness/api/evidence-provenance-registry.json`, `harness/api/evidence_provenance_policy.py`, and `harness/validators/validate-evidence-provenance-contracts.py` — two-axis artifact-provenance/discriminator-satisfaction contract: `PRIOR_RUN` evidence may satisfy a current discriminator as `SATISFIED_BY_PRIOR_PROVENANCE` without RUN_ID mutation, and missing same-run duplication alone never forces operator rework.
- `Tests/survey/test_evidence_provenance_reuse_contracts.py` — focused fixtures for reuse, recorded invalidation, conflict, cross-window refusal, binding markers, and wiring.
- `tools/validate-ai-layer.ps1` — PowerShell validator for the AI harness layer.
- `tests/survey/run_offline_survey_tests.sh` — offline survey/harness contract runner.
- `tests/bash/` — Bash contract and smoke tests.
- `Tests/Pester/` — PowerShell test suite for Windows tooling.
- `SysAdminSuite.sln` and `managed-tests/` — .NET validation surface.

## Local data boundaries

- `targets/local/`, `logs/targets/`, `survey/input/`, `survey/output/`, `survey/artifacts/`, `logs/nmap/`, and `Mapping/Output/GuiRuns/` are local/evidence areas unless a tracked sample path explicitly says otherwise.
- Tracked examples belong under approved sanitized, fixture, sample, or template paths.

## Reusable AndroidProvider

- `harness/api/android_provider.py` — qualified offline runtime, device identity, host lease, typed inspection and exact-target transport cleanup.
- `Run-SasAndroidProvider.cmd` and `harness/api/android_provider_cli.py` — typed technician front door and private operation receipts.
- `schemas/harness/android-provider-receipt.schema.json` — receipt states and successful transport cleanup/authority requirements.
- `Tests/survey/test_android_provider_implementation.py` — offline bundle, alias/lease, source admission, migrated H&H adapter and CMD fixture proof.
- `docs/ANDROID_PROVIDER.md` — preparation, node roles, offline admission, private identity and recovery contract.

## Cross-session finding continuity
- `harness/api/sas_finding_ingest.py`, `schemas/harness/sas-finding-event.schema.json`, `Tests/survey/test_sas_finding_ingest.py`, and `.github/workflows/sas-finding-continuity.yml` — one-write offline private finding event with idempotent admission, fail-closed conflict, safe review candidate, local receipts and isolated CI.
- `docs/SAS_FINDING_CONTINUITY.md` — routing, authority vs publication state, external adapter boundary, and precise proof ceilings. Reuses the existing operational-publication-boundary/v1; never add an independent Git/Drive sync authority.
