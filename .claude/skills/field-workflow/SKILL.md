# Field Workflow Skill

## Fan Control / workstation thermal diagnostics — SysAdminSuite-owned
Route Fan Control GUI disappearance, RPM readings, PWM header mapping, fan-noise localization, or a fan stop test through `harness/api/fan-cooling-task-ownership.v1.json` and `docs/field/FAN-CONTROL-DIAGNOSTICS.md`. SysAdminSuite owns that diagnosis, not the shopping repository or operator. Use computer-use capabilities on an authorized desktop instead of offloading routine GUI steps to the user. CPU cooling stays protected and unverified controls remain read-only. Price comparison, SKU choice, fan fit and checkout stay in the separately owned shopping workflow; a diagnostic obstacle does not block it.

Use this skill for technician commands, launchers, menus, QR command capsules, operator runbooks, dashboard entry guidance, and organization-scoped shared-printer mapping.

## Dock display, LED and peripheral incident

For a docking station LED extinguishing during use, monitor flicker or resequencing, Bluetooth loss following a dock interruption, or Windows reporting **USB device not recognized**, **Unknown USB Device**, or an apparent Lenovo/Windows driver reset, use [Dock Incident Capture](../../../docs/field/DOCK-INCIDENT-CAPTURE.md). Capture via `Capture-DockIncident.cmd` before any display cache reset, service repair, dock reconnection or firmware decision. Record physical observations separately. Correlate the exact reported time with PnP, SetupAPI, Windows Update and available Lenovo-source evidence. A USB reconnect, a driver binding change and a Lenovo update are distinct hypotheses; never disable scheduled updates or reset a working mouse based on timing alone. If Bluetooth is functionally affected, continue through the existing Bluetooth lane below.

## Bluetooth discovery, pairing and service incident — first-class field lane

For `SAS BLUETOOTH INCIDENT`, Bluetooth mouse invisibility, pairing PIN failures, stopped `BluetoothUserService_*`, adapter stalls, driver-recovery requests, or **connected-but-silent Bluetooth audio** (speaker Connected with no audible playback), load `harness/api/bluetooth-peripheral-incident-route.v1.json` and `docs/field/BLUETOOTH-PERIPHERAL-RECOVERY.md` **before** suggesting repair. This selects the existing `Recover-BluetoothPeripheral.cmd` (Inspect default; `InspectAudio` / `RecoverSilentAudio` for silent speakers) and `SasBluetooth.cmd` (capabilities/list/ensure-service/exact pairing), not a newly invented mouse-reset or broad driver script. `ALREADY_CONNECTED` is not audible proof—route silent speakers through `RecoverSilentAudio`, not restore-only. Operator silence means not-heard; after `HOST_RENDERING_ACOUSTIC_SILENT`, require a physical speaker power/mode cycle then `-AcknowledgePhysicalCycle`. A stopped Manual per-user service is a clue, not proof of sole causality. Start only stopped uniquely selected services with authorization; physical mouse acceptance before adapter escalation. Repair never changes Print Screen preferences, UAC, service start types, service ACLs or pairing keys. Keep raw device evidence private. For rollout, only promote an independently approved prepared bundle with `Install-BluetoothPeripheralRelease.cmd` side-by-side; do not auto-fetch or overwrite a running release. The installer reports installation, not a verified live repair.

## Kronos clock batch documentation

For Kronos or Cronus clock inventory, read [the field workflow](../../../docs/field/KRONOS-CLOCK-BATCH.md). The CMD front door uses the existing Kronos collector to reconcile sparse assignments with site-approved inventory and DHCP exports, and optionally checks exact matched addresses on a protected Northwell connection.

## Capability dependencies

- [Field Command Design](../../capabilities/field-command-design.md)
- [Language Runtime Selection](../../capabilities/language-runtime-selection.md)
- [Mutation and Evidence Boundaries](../../capabilities/mutation-and-evidence-boundaries.md)

## Canonical references

Load only the references that match the selected field lane:

- Composed operator command handoff: [`harness/skills/operator-command-handoff/SKILL.md`](../../../harness/skills/operator-command-handoff/SKILL.md)
- Printer mapping use-case registry: [`harness/api/printer-mapping-use-case-registry.json`](../../../harness/api/printer-mapping-use-case-registry.json)
- Printer mapping use-case workflow: [`harness/workflows/printer-mapping-use-case-routing.yaml`](../../../harness/workflows/printer-mapping-use-case-routing.yaml)
- Printer mapping use-case skill: [`harness/skills/printer-mapping-use-case-routing/SKILL.md`](../../../harness/skills/printer-mapping-use-case-routing/SKILL.md)
- Northwell shared-printer mapping: [`START-HERE-NORTHWELL-PRINTER-MAPPING.md`](../../../START-HERE-NORTHWELL-PRINTER-MAPPING.md)
- Northwell quick technician front door: [`Map-NorthwellPrinter-SystemWide.cmd`](../../../Map-NorthwellPrinter-SystemWide.cmd)
- Northwell local-default editor: [`Edit-NorthwellPrinter-Defaults.cmd`](../../../Edit-NorthwellPrinter-Defaults.cmd)
- Northwell batch editor: [`Edit-NorthwellPrinter-Batch.cmd`](../../../Edit-NorthwellPrinter-Batch.cmd)
- Northwell batch mapper: [`Map-NorthwellPrinters-Batch.cmd`](../../../Map-NorthwellPrinters-Batch.cmd)
- Canonical Northwell printer engine: [`mapping/Invoke-NorthwellPrinterMapping.ps1`](../../../mapping/Invoke-NorthwellPrinterMapping.ps1)
- Northwell printer evidence precedence: [`harness/api/northwell-printer-mapping-evidence-policy.json`](../../../harness/api/northwell-printer-mapping-evidence-policy.json)
- Copy-safe capsule source policy: [`harness/api/copy-safe-operator-command-policy.json`](../../../harness/api/copy-safe-operator-command-policy.json)
- H&H CC-reader firmware decision policy: [`harness/api/hh-cc-reader-firmware-policy.json`](../../../harness/api/hh-cc-reader-firmware-policy.json)
- H&H CC-reader live-execution boundary: [`harness/api/hh-cc-reader-live-execution-boundary.v1.json`](../../../harness/api/hh-cc-reader-live-execution-boundary.v1.json)
- Windows Setup/OOBE BIOS entry (Dell QCM1250): [`docs/field/WINDOWS-SETUP-UEFI-BIOS.md`](../../../docs/field/WINDOWS-SETUP-UEFI-BIOS.md) with CMD-first [`Open-WindowsSetupBios.cmd`](../../../Open-WindowsSetupBios.cmd) and versioned QR manifest; no Windows desktop required.
- Dashboard front door and fallback: [`docs/DASHBOARD_ENTRYPOINT.md`](../../../docs/DASHBOARD_ENTRYPOINT.md)
- Software deployment tutorial: [`docs/tutorials/SOFTWARE_DEPLOYMENT_DRY_RUN_AND_PILOT.md`](../../../docs/tutorials/SOFTWARE_DEPLOYMENT_DRY_RUN_AND_PILOT.md)
- Software installation safety contract: [`docs/SOFTWARE_INSTALL_HARNESS.md`](../../../docs/SOFTWARE_INSTALL_HARNESS.md)
- Executable fixture proof: [`docs/SOFTWARE_INSTALL_E2E.md`](../../../docs/SOFTWARE_INSTALL_E2E.md)
- Software-install result presentation: [`docs/SOFTWARE_INSTALL_RESULT_INSPECTION.md`](../../../docs/SOFTWARE_INSTALL_RESULT_INSPECTION.md)

## Windows Setup/OOBE -> BIOS technician recovery

For requests containing **Dell QCM1250 BIOS**, **Windows Setup BIOS**, **OOBE firmware**, **pre-desktop Command Prompt**, **Shift+F10**, or `shutdown /r /fw /t 0`, route to `docs/field/WINDOWS-SETUP-UEFI-BIOS.md`. This is the general firmware-access runbook, independent of the customer's location. Read its model-specific hardware fallback and proof statuses. The repo-owned `Open-WindowsSetupBios.cmd` on the support workstation uses the existing Field Hotfixes GUI to display the QR; the target uses Shift+F10 to enter its Setup CMD. Do not tell a pre-desktop technician to use Win+X, PowerShell (Admin), or Windows Settings. Do not confuse this task with the separate Cybernet registry completion-flag repair. Reboot and firmware changes remain distinct; the QR must not silently execute on the support workstation.

## Northwell printer field incident — repair, not reconstruct

When any technician says that printing, mapping, a standard-user session, the logon task, Startup helper, printer recovery, or the CMD/download flow **failed**, load `docs/field/PRINTER-INCIDENT-AGENT-RUNBOOK.md` and `harness/api/printer-field-incident-route.v1.json` before diagnosing. Text-only queries qualify even without screenshots, incident packets, commit SHA or P-number. For optional private read-only collection, offer `Report-NorthwellPrinter-Issue.cmd` rather than asking technicians to copy PowerShell commands or public logs. The generated `SAS PRINTER INCIDENT` text is sanitized; unreviewed raw evidence remains private.

Route symptom to canonical existing M0–M6 owner; derive earliest unproven gate (SYSTEM HKLM machine state, actual standard-user HKU/HKCU materialization, approved driver condition, Task/TaskShareless, Startup one-shot/cleanup or persistent exception, distribution/version). Recover refreshed repository and installed runtime evidence separately, inspect existing issues/PRs, use P04 and canonical TokenCorridor P08/P82/P07 according to their roles, and execute a bounded code/test repair with regression proof if warranted. Never conflate old `Summary.json`, a task registration ACK, a previous user receipt, or CI with observed field operation. Only a separately authorized P08 can certify target runtime; a technician asking for help is not blanket permission to change a protected hospital workstation or publish operational data. Resume normal Field Workflow after closure; do not fork an alternate printer mapper.

## H&H CC-reader firmware decision gate

For NYC Health + Hospitals PAX A80 firmware planning, load `harness/api/hh-cc-reader-firmware-policy.json` before proposing, changing, or describing the target firmware. The machine policy is the source of truth for the current `Active Outdated` interpretation, accepted-candidate set, fleet-level default-target selection rule, site/hospital discovery state, open ambiguities, supersession conditions, pre-mutation gates, and PROVEN_PATH acceptance. Resolve organization and site/hospital context before treating any fleet planning candidate as an execution target.

Do not restate current firmware values or candidate lists in this skill. Read them from the policy at execution time so a policy update cannot leave field guidance stale. If the policy and any prose disagree, stop and surface the conflict rather than choosing a convenient value.


### H&H live-execution priority

When the selected field lane is H&H CC-reader firmware execution, load the live-execution boundary before starting side work.

The firmware gate is primary. A harness task may interrupt only when a demonstrated harness defect blocks the current gate and is backed by an existing local evidence artifact whose SHA-256 matches the supplied digest and whose gate binding matches the current gate. Missing credentials/MFA, missing live firmware observation, physical device access, downstream tracker/publication work, and non-blocking architecture improvements do not qualify.

If a blocking harness defect is repaired, rerun the narrow gate and resume the same live gate. Do not restart already-proven identity/network work merely because repository code changed.


### Mechanism-first update-path exhaustion

Before escalating to a client, coworker, relationship owner, reseller, vendor owner, or support contact merely to ask **who owns the terminal**, exhaust the mechanism classes in `policy["mechanism_discovery"]`. Management surface and firmware-delivery mechanism are separate discriminators. Use repository evidence, current vendor/public documentation, operator-managed field evidence, and already-authorized access surfaces first.

Every mechanism candidate must be dispositioned as `PROVEN_PATH`, `NOT_APPLICABLE`, `CREDENTIAL_GATE`, or `EVIDENCE_GAP`. A `CREDENTIAL_GATE` must name the exact surface and missing access/permission; do not broaden it into a generic "find the owner" request. Human escalation is a fallback only after mechanism exhaustion or when a named surface has a concrete credential/support gate unavailable to automation.

Do not reset a reader, erase settings, change networking/TMS endpoints, sideload firmware, or perform a firmware push merely to discover which management path exists. Discovery remains read-only until the machine policy's pre-mutation gates and separately authorized pilot gate are satisfied.

The read-only estate checklist and PROVEN_PATH acceptance record live in the same machine policy (`proven_path_acceptance`, `readonly_estate_checklist`) and are evaluated by `harness/api/hh_cc_reader_estate_authority.py` through the operator front door `Evaluate-HHCCReaderEstateAuthority.cmd`. Do not invent alternate promotion rules in chat. A complete acceptance record still leaves mutation unauthorized; P6 remains a separate pilot authorization.

## Operator command composition gate

Before this skill emits, executes, or asks a technician to run **any SysAdminSuite-owned command or snippet**, load `harness/skills/operator-command-handoff/SKILL.md` and satisfy its transaction in order:

1. resolve/enter the canonical development path **and capture the starting network before any transition**;
2. perform repository freshness under the `InternetSync` contract (`git fetch --all --prune --tags`, then only a proven-safe `git pull --ff-only` when needed) and return to the captured starting network posture before product-intent selection;
3. prove any separate sealed/runtime currentness, then resolve the product command's required network intent from the recorded/restored starting posture;
4. run the canonical registered front door;
5. restore the starting network when the repository-owned product workflow changed it, and treat a failed required restore as command failure.

Do not give a bare `sas ...`, CMD, or PowerShell product command merely because it is familiar. Path, freshness, runtime currentness, and network posture are prerequisites to the handoff, not troubleshooting steps to add after the snippet fails.

For network-sensitive commands, preserve `scripts/Invoke-SasNetworkAwareField.ps1` and `scripts/SasNetworkIntent.psm1` as the implementation owners. Do not hand-code Wi-Fi or VPN switching in an agent response. Automatic switching is limited to repository-proven saved WLAN transitions; manual VPN/hardwire transitions remain explicit operator gates, and the required return posture must be stated. When eligible, the repository-owned return surface is `%LOCALAPPDATA%\SysAdminSuite\bin\sas-leave.cmd` / `Switch-Back-To-Previous-Network.cmd`.

For sealed AutoLogon execution, `C:\SASAL` is not the Git freshness surface. Refresh canonical repository truth on Guest/Internet first, then use the repository-owned `sas refresh` / `scripts/Refresh-SasOperatorCommand.ps1` path to produce the sealed runtime. Protected execution must prove `%LOCALAPPDATA%\SysAdminSuite\autologon-short-runtime.json`, its `prepared_commit`, and tracked SHA-256 seal against the selected refreshed commit; do not run remote Git inside `C:\SASAL`.

## Source freshness before field continuation

Before emitting a next command for a registered field capsule, **reconcile current repository truth** rather than reusing a branch/SHA from an earlier handoff.

- Once the capability is merged or superseded, canonical `main` is the executable source of truth.
- A historical PR branch or pinned SHA may be used to review or reproduce that exact old state, but it is not an operator retry source after merge.
- If a branch no longer equals a previously expected SHA, treat the mismatch as a supersession/reconciliation signal. Do not ask the technician to chase the old commit, force the branch backward, or create a detached worktree for a superseded implementation.
- Resolve the current tracked launcher from the capsule policy and use the current canonical implementation.
- Freshness alone does not authorize a product command; continue through the composed operator-command handoff runtime-currentness, network-intent, and restoration gates.

## Printer mapping context gate

Before applying **any** printer-mapping implementation:

1. Read `harness/api/printer-mapping-use-case-registry.json`.
2. Treat organization and site/hospital as part of printer-mapping identity, not optional descriptive context.
3. Select an exact `site_override` first when one exists; otherwise use the registered organization default.
4. If the organization is unknown, the site is known to operate independently without an override, or the selected record is `discovery_required`, stop before mapping and surface the discovery requirements.
5. Load mapping scope, queue conventions, execution identity, launcher, engine, and proof rules only from the selected `proven` use case.
6. **Northwell rules are not portable defaults.** Never infer another organization uses SYSTEM, `/ga`, UNC queues, HKLM registration, or the same network/authentication model merely because Northwell does.
7. **Health & Hospitals is currently `discovery_required`.** Do not route it to the Northwell launcher, engine, mapping mechanism, or proof policy until a separate Health & Hospitals implementation is learned, tracked, and validated.
8. Newly acquired or independently operated hospitals that differ from their parent organization require an explicit `site_override`; do not silently inherit the organization default.
9. Runtime acceptance and failure evidence apply only to the same selected use case and organization/site context that produced them.

## Northwell printer mapping route

Only after `northwell.shared-printer.organization-default` is selected, when a technician asks to map, add, install, or connect a printer on a Northwell Windows PC:

1. Treat **system-wide/per-computer** mapping as a hard client requirement because the workstation may have multiple users.
2. Ask only for missing operational inputs: target PC hostname(s), print-server hostname(s), and printer queue(s).
3. Accept printer queue input as `\\server\queue`, `//server/queue`, or queue name only. Do not ask for or recommend a printer IP address.
4. Choose the technician front door by task shape:
   - **Ad-hoc / one-off / one shared printer set:** double-click `Map-NorthwellPrinter-SystemWide.cmd`.
   - **Maintain one approved local default pair:** double-click `Edit-NorthwellPrinter-Defaults.cmd`; this edits only `Config\northwell-printer-defaults.local.json` and does not map a printer.
   - **Repeated or tabular assignments:** double-click `Edit-NorthwellPrinter-Batch.cmd`, edit `mapping\NorthwellPrinterBatch.csv`, then double-click `Map-NorthwellPrinters-Batch.cmd`.
5. In the batch CSV, one row means **every queue in that row maps to every computer in that row**. Use semicolons inside `ComputerName` and `QueueName` cells for multiple values. Do not invent a different batch format.
6. Never commit a live print server/queue as a default or example. Tracked examples use synthetic `REPLACE-WITH-*` values only. Approved convenience defaults live in the gitignored `Config\northwell-printer-defaults.local.json`; the target computer never has a default.
7. Batch mode performs a local-only shape/placeholder pass first. It must then pass `Assert-SasNorthwellWifi` **before** any AD/DNS-backed queue resolution.
8. Batch mode must display/write the complete resolved plan and require exact `MAP` confirmation before live mutation unless an advanced caller explicitly supplies `-ConfirmBatch`.
9. Batch mode is orchestration only. It must delegate each row to `mapping\Invoke-NorthwellPrinterMapping.ps1`; do not implement a second mapping engine in a batch helper.
10. Do not substitute `Utilities\Map-Printer.ps1` or `Add-Printer -ConnectionName`, which are per-user paths.
11. Let the canonical runner resolve queue-only input from Active Directory, normalize short Northwell hostnames, reject IP/URL inputs, run the endpoint action as SYSTEM, and use `PrintUIEntry /ga`.
12. Do not call the mapping successful merely because a command launched. The canonical mapping engine proves SYSTEM identity plus the requested queue under the HKLM per-computer printer-connection registry evidence.
13. If the user was already signed in when `/ga` ran, explain that sign-out/sign-in may be needed before the printer becomes visible in that user's shell session; do not remap it per-user as a workaround.
14. If the operator reports that a real requested document printed successfully after the canonical mapping workflow, treat that as **runtime acceptance evidence that the mapped print path works**. Do not request another test page, remove/rebuild the printer, or reinterpret the mapping as failed solely because local `PortName`, `WorkOffline`, CIM, RPC, SMB, or remote `Get-Printer` telemetry looks contradictory. Preserve that lower-ranked telemetry as diagnostic context unless a later observed print failure reopens the incident.
15. `Repair-NorthwellPrinter-Queue-Evidence.cmd` is **artifact reclassification only**. Use it only when preserved local JSON explicitly records `physical_output_observed=true` and the derived classifier is wrong. Do not use it merely because a real requested document already printed successfully.
16. On failure, direct diagnosis to the run-scoped evidence. Quick runs use `ResolvedPlan.json`, `Controller.log`, per-target `Status.json`/`Agent.log`, and `Summary.json`; batch runs add parent `BatchPlan.json`, parent `Summary.json`, and `Group-NNN` child engine evidence.

## Evidence provenance and no-restage gate

Before requesting operator recapture of anything already attempted, run this sequence against `harness/api/evidence-provenance-registry.json`:

1. Recover prior evidence for the target question.
2. Identify the factual discriminator the evidence must answer.
3. Determine artifact provenance separately: a `PRIOR_RUN` artifact stays `PRIOR_RUN` and is never relabeled into the current run.
4. Evaluate invalidation and freshness for that discriminator class.
5. If the state is `SATISFIED_BY_PRIOR_PROVENANCE`: preserve the old provenance, do not request duplicate operator work, and advance to the next unresolved discriminator.
6. Restage only with an explicit recorded invalidation reason: different reader identity, firmware/software change, network or control-plane change, prior evidence illegible or incomplete, conflict with newer evidence, a true same-window temporal comparison, or an explicit operator reproduction request.

Contract: missing same-run duplication is not by itself a reason to repeat operator work. A newer `RUN_ID`, an empty receipt cell, an uncopied prior artifact, or an evidence index that distinguishes prior from current provenance never forces a repeat.

## Workflow

1. Identify the field user, organization, site/hospital when relevant, target environment, mutation posture, and starting network posture when a command may be network-sensitive.
2. For printer mapping, resolve the registered organization/site use case before selecting any launcher or implementation.
3. Reconcile the current repository floor before reusing any branch, SHA, worktree, or next-command from a prior chat/handoff.
4. Before operator command handoff, route through `harness/skills/operator-command-handoff/SKILL.md`; do not skip canonical relocation, pre-freshness network capture, currentness proof, sealed/runtime proof when applicable, product network intent, or required restoration.
5. Prefer an existing launcher, profile, menu, or wrapper.
6. Reduce the technician action to one short entrypoint when practical, but keep all prerequisite gates in the same atomic handoff.
7. Put target validation, elevation, retries, teardown, network restoration, progress, evidence, and classification inside the repo-owned workflow.
8. For software-install results, use `Inspect-LatestSoftwareInstall.cmd` as the field front door. Agents invoke `scripts/Show-SasSoftwareInstallResult.ps1` immediately after the install, when recovering an interrupted run, and before saying deployment succeeded.
9. Keep developer diagnostics separate from the field front door.
10. Provide a dry-run or review mode before mutation when the operation supports it.
11. Validate the launcher contract and the delegated workflow separately.

## Guardrails

- Do not require technicians to memorize run IDs or reconstruct long commands when state can be stored locally and safely.
- Do not ask a technician to repair a missing canonical-path/freshness/network prerequisite in a later snippet when the original handoff should have contained it.
- Do not hide scope, mutation, network transition/restore, or failure classifications.
- A launcher ACK is not proof that the intended behavior occurred.
- Installer completion is not package-level post-install acceptance; present the remaining verification gate.
- For merged registered capsules, do not emit historical PR branches or pinned SHAs as normal operator retry sources.
- For printer mapping, do not select an implementation until the organization/site use case is registered and proven.
- Never use one organization's printer-mapping rules as another organization's defaults.
- For Northwell printer mapping, direct-IP installation and per-user-only mapping are blocking contract violations, not fallbacks.
- Never commit `mapping\NorthwellPrinterBatch.csv` or `Config\northwell-printer-defaults.local.json`; they may contain live assignment/infrastructure data. Only synthetic examples are tracked.
- For Northwell batch mapping, network authority must precede AD/DNS-backed resolution and production mapping requires the displayed-plan `MAP` confirmation (or explicit advanced `-ConfirmBatch`).
- For Northwell printer diagnosis, successful real-world document output after canonical mapping outranks contradictory diagnostic telemetry. Do not turn a proven working mapping into a repair target solely to make lower-level telemetry look cleaner.
