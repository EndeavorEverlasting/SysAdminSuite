# Complete Classic Bluetooth recovery — native live certification plan

Owner: SysAdminSuite [#580](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/580), state semantics #581, replay #582, observer #564, tools #587, Feature Atlas #590. MoonWake Eighth Gear #1064 owns inherited cross-harness controls. **This is a source candidate; no live Windows action was performed by this ChatGPT session.**

## Goal and falsification baseline

The existing 6.7-second Windows test was code-only audio reconnect with the existing pairing intact. The complete design requires a **separate** host-certified exact-speaker unpair/absent association, if necessary removal of the *one backed-up* stale BTHPORT Classic peer cache key, fresh native Classic inquiry of the exact advertised Bluetooth address, freshly executed WinRT ConfirmOnly pairing, endpoint recovery, independent audible acceptance, and protected mouse / Print Screen invariants. A cache key that disappears through supported UnpairAsync is **not** evidence that the targeted eviction handler was exercised. A protected Render cache entry is not automatically deleted or declared absent.

## Provenance and inherited tool paths

Reuse `SasBluetooth.cmd` as the one field front door, existing `SasBluetoothRuntime.psm1` prepared helper and `SasBluetoothPairing.cs`, existing #581 Python selector and replay/Findings ledgers. The new `certify-full` CMD subcommand routes to `scripts/Invoke-SasBluetoothFullLifecycleCert.ps1` **only from a clean canonical repository checkout**. No competing watcher, MCP server, code generator or driver reset. PR #591 owns ordinary saved-endpoint reconnect and has overlapping `SasBluetooth.ps1` and bundle packaging; this branch avoids those files. The old [targeted eviction PR #173](https://github.com/EndeavorEverlasting/SysAdminSuite/pull/173) is relevant donor evidence but its broad flush/Force mode is NOT imported. The original operator-supplied Bluetooth transcript is private and is not committed here.

## Safety and approval

This instruction authorizes **source code and dry-run certification tools**, not destruction of the currently working pairing or registry on the user's Windows machine. In live `-Action inspect` there is no device/registry mutation; compile-on-host may create a local helper DLL if the Windows SDK is available. `-Action execute` requires a clean source SHA equal to explicitly supplied `-ApprovedCommit`, intended interactive user, preflight exact address/name/optional ID, mouse and Print Screen snapshots, console-typed exact removal approval, administrator authority and no active conflicting watched task. The console proof is an approval interaction, **not cryptographically authenticated human authorship**; do not silently reframe it as provider-signed. Do not create, spoof or import a grant in order to bypass that gate.

Only after preflight does the native helper invoke `DeviceInformation.Pairing.UnpairAsync()`. If an exact BTHPORT peer cache key existed, it must first be exported and hashed; if it remains after unpair, remove *only that exact key*, verify its absence, and leave protected Render entries, radio settings, other pairings and signed driver packages untouched. No ACL escalation, silent UAC, arbitrary PIN, nearby similar-name pairing, service restarting or broad registry cleanup. Failure/timeout after a mutation is UNKNOWN/PARTIAL; reconcile rather than replay. Prepared sealed runtime adoption must additionally update the single package version inventory with native checks after the open PR #591 is reconciled; a direct source checkout invocation does not prove a sealed bundle deployed.

## Native executable tools

From the **same clean approved source checkout**, a Windows operator or authenticated local agent can inspect without mutation:

```bat
SasBluetooth.cmd certify-full -Action inspect -ExactName "<observed exact speaker>" -BluetoothAddress <12-hex local exact address>
```

For a separately approved **controlled removal and re-pair test**, from the intended signed-in Windows session, with known working alternate input and the reconciled watcher stopped under its own owner:

```bat
SasBluetooth.cmd certify-full -Action execute -ExactName "<observed exact speaker>" -BluetoothAddress <12-hex address> -ApprovedCommit <approved exact 40-hex SHA>
```

This prompts once for deliberate operator authorization, then attempts native code-only execution. It does **not** ask the agent to click pairing dialogs. Some devices require an OS-mediated credential or consent ceremony; that is a legitimate explicit HOLD, not a prompt to bypass the OS. The local evidence directory is under `%LOCALAPPDATA%\SysAdminSuite\Evidence\Bluetooth\full-cert-<opaque-run>`; do not publish the raw data or exact MAC/instance identifiers.

Audit an original host receipt using:

```bat
python harness\api\sas_bluetooth_full_cycle_cert.py "<local private full-cert folder>\result.json"
```

The auditor is portable and pure. It distinguishes native unpair plus fresh pair, actual exact stale-cache eviction plus fresh pair, partial/unknown effect, and paired/active audio endpoints versus independent physical sound. It never transforms a self-reported local result into trusted actor or full parent certification.

## Ordered live gates and proofs

1. SOURCE & HOST — current canonical HEAD equals approved SHA, checked-out files clean, original target exact name plus Classic address; capture actual process/session and Windows build privately. Tool output currently proves local SHA only; compare to an independent connected GitHub readback and pin sealed package if used.
2. BASELINE — private same-run AEP association, exact peer key presence, protected mouse and Print Screen, radio/driver/audio states; preserve known-good references and active reconnect tasks. A device absent from **Add device** is not evidence it was unpaired.
3. OPERATOR MUTATION APPROVAL — confirm exact target and optional cache repair. An agent-generated file or scripted stdin is not a substitute for operator approval.
4. BACKUP — device profile and registry export/readback for exact target; no deletion without verified recovery archive. Record protected records that cannot be removed; do not override ACL.
5. UNPAIR — `UnpairExactClassic` exact identity, native status and a fresh paired-state observation; if already unpaired, record NOT_EXECUTED rather than invent unpair success.
6. STALE CACHE — remove only diagnosed backed-up peer key if it persists, verify absence; record NOT_EXERCISED if UnpairAsync already cleared it. Protected Render records remain separate.
7. FRESH INQUIRY — `DiscoverFreshExactClassic` requires unique, stable, present and **unpaired** exact-address candidate. If absent, stop; do not fabricate the remote advertisement or demand the user repeat exhausted UI tests.
8. FRESH PAIRING — `PairFreshExactClassic` binds the *new* candidate ID and original address, allows only supported ConfirmOnly and bounded timeout; preserve native Windows consent.
9. AUDIO & INPUT — native paired readback, candidate playback endpoint, same mouse identities and Print Screen baseline; independent endpoint/audio output selection and audible listening remain separate cert gates. An endpoint candidate is not playback.
10. AUDIT / ATLAS / CONTINUATION — run portable receipt auditor, distinguish ordinary reconnect, native unpair cycle, actual stale key eviction, independent native host activation and audible physical witness. Include test denominator, exact head/source, claim ceiling, first unproved gate. Project separately into native SysAdminSuite Feature Atlas #590; preserve existing #564 observer and #582 replay history. Persist executable NEXT and local private original evidence.

## Synthetic negative test matrix

Missing/ambiguous exact address; same-name wrong address; stale pairing still present; missing backup; wrong privilege; redirected/absent approval; active watcher race; no healthy mouse; Print Screen drift; unpair timeout/unknown effect; protected Render cache access denial; cache key newly appears after unpair; absent or duplicate discovery; same-name different speaker; pair requires other pairing kind or fails; audio endpoint absent; speaker paired but inaudible; driver/radio failure vs association fault; stale source; unapproved active setting; corrupt/misordered/duplicate receipts; replay after uncertain mutation; no full certificate from simple reconnect.

## Source and runtime acceptance

A portable Python unit test or GitHub commit demonstrates **source validation**, not live Windows API correctness. Windows native compile, read-only inspect, a deliberately authorized run with real backed-up target, separate device-status readback, speaker heard, working mouse and independent original receipts constitute host evidence. Keep these status dimensions distinct: SOURCE_WRITTEN, PYTHON_TESTED, CSHARP_WINDOWS_COMPILED, WIN_POWERSHELL_NATIVE_TESTED, AUTHORIZED_REMOVAL_EXECUTED, CACHE_EVICTION_EXECUTED, REDISCOVERY_OBSERVED, FRESH_PAIR_OBSERVED, AUDIO_ENDPOINT_ACTIVE, AUDIBLE_CONFIRMED, INDEPENDENTLY_ADMITTED, ATLAS_PROJECTED, MERGED, INSTALLED.

## Exit criteria

Do not merge this source simply because an unrelated watcher passes. Preserve the parent work through independent exact-head code review, Windows-native compile/fixture smoke, dependency reconciliation with PR #591, approved merge and main readback. Host-specific effects remain unproved until they actually occur. Genuine external/safety/approval HOLD is scoped to its dependent gate; safe independent tests and documentation can still progress.

## After live certification: graduate repair into the existing watcher, not a second daemon

The live tool is intentionally **on-demand certification**; it does not yet convert full association repair into an unattended recurring Windows service. After a real exact-device full-cycle PASS, evolve the existing #564/#591 one-target guard and #581 decision model, preserving their owners, cooldowns, loop prevention, and private receipts. Its two paths must be distinct:

- `SAVED_PAIRED_DISCONNECTED` → existing bounded A2DP/transport reconnect, no pairing deletion.
- `EXACT_STALE_ASSOCIATION_VERIFIED` → only an **already-authorized, time-/run-/target-scoped** full repair capability may follow unpair → backed-up exact peer-cache removal if residual → native inquiry → fresh pair → audio verification. Missing/revoked grant, unsupported pairing ceremony, ambiguous identity, repeated timeout, healthy working input at risk or unknown effect ⇒ hold the destructive gate, preserve independent read-only diagnostics and surface the exact reason.

Do not accept a ChatGPT instruction, environment variable, agent-authored JSON, command-line flag or console text as cryptographically authenticated continuing authority to destroy future pairings. A future resident auto-repair grant requires its own installed, operator-approved trust/expiry/revocation contract; this source PR deliberately does **not** mint that privilege. Require real natural-recurrence/controlled-effect tests, repeat count and cooldown metrics, feature-specific Atlas qualification and authenticated recovery receipts before activation. Thus source-tested live-cert tooling is not a claim that the broader always-on repair product is already installed.
