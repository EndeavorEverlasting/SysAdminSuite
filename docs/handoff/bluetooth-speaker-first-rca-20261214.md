# Windows live handoff — 2026-12-14 Bluetooth speaker-first RCA

**Owner / parent:** SysAdminSuite [#580](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/580). Follow the canonical [Bluetooth field recovery guide](../field/BLUETOOTH-PERIPHERAL-RECOVERY.md), [dock capture guide](../field/DOCK-INCIDENT-CAPTURE.md), [fresh-agent intake](../../harness/workflows/fresh-agent-intake.yaml), and [typed handoff](../../harness/api/bluetooth-speaker-first-rca-20261214.v1.json). This file is a **local Windows-agent execution assignment**, not a claim of a dispatched/installed worker.

## Outcome and ordering (operator authority)

1. **First, restore SineAudio DS6345 to actually audible Bluetooth playback.** Windows Settings at approximately **2026-12-14 10:51 EST** shows **Connected audio**; this is not proof sound is heard.
2. **Second, restore ProtoArc EM11 NL Bluetooth use** and physically verify movement/clicks, **after** the speaker is audible. The operator switched the mouse to alternative wireless mode to continue working. The Settings tile says **Connected**, but that does not establish physical Bluetooth use.
3. **Do not rectify the keyboard.** It was already working in wireless mode and remains out of repair scope.
4. **Independently determine and prevent the shared recurrence** if credible evidence links a radio/USB/driver cycle to both endpoints. Functional recovery and proven root cause are different outcomes.

**10:48 EST operator event:** apparent Lenovo-related driver cycle with Bluetooth device disconnects. Lenovo updater causation, exact installed driver package and a shared failure mechanism are **unconfirmed hypotheses**.

**2026-12-14 ~15:17 EST speaker acceptance:** operator confirmed SineAudio playback is working (`AUDIO_HEARD` via `AcknowledgeAudibleWitness`). Causal attribution remains **UNKNOWN**. ProtoArc Bluetooth physical acceptance remains deferred after speaker.

## Known proof floor — do not restart exhausted troubleshooting

- Earlier Intel radio commands timed out **47 times** during a December 9 window (operator/native history in #580/#564). A later reboot stopped observed timeouts but did not immediately restore Sine speaker discovery.
- On **December 13**, the speaker was connected, selected and unmuted, with an active Windows A2DP/Core Audio render meter but physically silent. A targeted kernel-streaming connection request was followed by **audible recovery**, although no UNPLUGGED state was observed, so **causal mechanism was not isolated**. Reuse that before/after pattern as a diagnostic lead, not proof that repeated disconnects or resets are justified.
- The **December 13 21:33:08 EST** USB incident showed a descriptor enumeration/start failure under Lenovo dock hubs, a Microsoft `usb.inf`/failure-placeholder binding, and **no proven Lenovo updater or driver-package replacement**. A related source prototype exists in [#602](https://github.com/EndeavorEverlasting/SysAdminSuite/pull/602); do not assume that unmerged code is on `main`.
- Windows **Add device** is a discovery UI, not the saved/connected inventory. Do not send the operator back through repeated speaker unplug/mode/scan tests or a nonexistent Default/Advanced Settings control. Do not pair unrelated nearby devices.

## Native host execution — first new read-only gate

**Agent, execute autonomously on the affected interactive Windows host if accessible.** Preserve current functional input and current network posture. Recover local private findings, attempt/replay status, prior #580 capture and actual checkout state before touching the speaker. Resolve the current canonical checkout via `AGENTS.md`, `CODEBASE_MAP.md`, `harness/workflows/repository-freshness-before-launch.yaml` and `harness/skills/operator-command-handoff/SKILL.md`. A remote `main` SHA alone is **not** proof the Windows worktree or sealed runtime is current. Dirty/diverged paths must be preserved. If the launcher reports InternetSync inconclusive while the existing NordLynx session is active, **do not change VPN or network settings**; report the admission boundary and take only an independently authorized LocalOnly read-only route.

From the **admitted current canonical checkout**, the already-merged collector can capture the observed time window (the exclusive end includes the 10:51 screenshot):

```cmd
Capture-DockIncident.cmd -Start "2026-12-14T10:38:00-05:00" -End "2026-12-14T10:52:00-05:00" -Observation "10:48 apparent driver cycle and Bluetooth disconnects; 10:51 SineAudio Connected audio; ProtoArc wireless fallback in use."
Recover-BluetoothPeripheral.cmd -Action Inspect
SasBluetooth.cmd capabilities
SasBluetooth.cmd list
```

Retain outputs locally under `%LOCALAPPDATA%\SysAdminSuite\Evidence\Dock` and `%LOCALAPPDATA%\SysAdminSuite\Evidence\Bluetooth`. Verify each command exit status, collector source coverage and private receipt, not simply that a file exists. A host agent should expand the time interval or use prior private snapshots only when coverage shows a material missing segment, not run endless duplicate captures.

**Conditional audio collector:** [PR #595](https://github.com/EndeavorEverlasting/SysAdminSuite/pull/595) has `Recover-BluetoothPeripheral.cmd -Action InspectAudio` and `scripts/Get-SasBluetoothAudioPath.ps1`. At handoff read, #595 was **draft, unmerged** at `9ba3291e4ce214505f9236e4fc4f52efd70a9b92`; it remains draft/unmerged at the 2026-12-16 source reconciliation. The capability subsequently entered main through [PR #604](https://github.com/EndeavorEverlasting/SysAdminSuite/pull/604), merge `c300f89519fa50cb64f6e7080470e7943a620f64`. Verify the exact capability in the *selected* local checkout or approved sealed release before executing. **Mainline source is not proof of native installation or execution.** Host receipts and physical audio remain independent.

When available, InspectAudio should compare actual endpoint identity, default **Console / Multimedia / Communications** render roles, A2DP endpoint active/unplugged/disabled state, system/session volume/mute and stream/meter activity. A positive meter is **not** audible acceptance. Check Bluetooth services and radio health, but do not misclassify a stopped *Manual* per-user Bluetooth service as corruption by itself.

## RCA decision / next falsifiable experiment

| Evidence seen now | Select next gate | Do not infer |
|---|---|---|
| Speaker connected in UI, physically audible | Preserve working state, capture RCA read-only | UI connection explains 10:48 failure |
| Connected + physically silent, meter nonzero | Correlate A2DP endpoint, stream path and last exact-target attempt; consider one approved association-preserving connection experiment | Speaker power cycle or driver update is necessary |
| Connected + silent, meter zero or endpoint absent | Inspect output-role selection, endpoint state, audio session and device/PnP transitions first | Radio is healthy merely because Bluetooth says On |
| Speaker saved but transport disconnected | Investigate exact saved endpoint/transport, preserving the association; approval for actual connect action | Missing Add-device listing means never paired |
| Radio/USB PnP fault at 10:48 | Compare affected parent/child chain, event IDs, SetupAPI, `DriverInfPath`, vendor tasks, source availability | Lenovo software initiated the failure without evidence |
| InspectAudio capability missing from selected runtime | Mark source unavailable; continue existing native read-only collectors; admit an exact runtime containing the merged #604 capability | Merged source == deployed host tool |

After each **read-only** baseline, propose **one** effect-specific intervention to the operator if necessary: exact-speaker connection request, physical power/mode control, or association-preserving disconnect/reconnect, justified by the observed state and prior attempts. **Obtain approval for consequential actions.** Never automatically remove pairing, cycle the shared adapter, reinstall drivers, disable tasks, change Bluetooth service policy, reboot, disconnect the working mouse fallback or change keyboard/network settings. Record the precise expected observable delta and the before/after actual states. A successful sound test does not establish causality without a differentiating observation.

For underlying RCA, rank separately: **(A)** USB/hub/radio device reset or command timeout, **(B)** driver binding/package install, **(C)** Lenovo/Windows updater or initiating process, **(D)** speaker A2DP/KS stream or endpoint transition, **(E)** peripheral-side behavior. Correlate actual timestamps and device ancestry before promoting any to root cause; absent/disabled log sources yield `UNKNOWN`, not negative proof. Retain evidence on the host, use canonical `sas_finding_ingest.py`, and publish only reviewed sanitized findings.

## Acceptance and return receipt

**SPEAKER PASS:** exact intended speaker route selected **and operator actually hears sound** after test. Then proceed to mouse Bluetooth recovery, preserving the functioning fallback until physical movement/clicks on Bluetooth are observed. Keyboard remains untouched. **RCA PASS** independently requires a cause supported by private time-correlated host evidence; if root cause cannot be proven, return an explicit open hypothesis and the first discriminating future observation. **PREVENTION PASS** separately requires an authorized correction, rollback safety, repeatability tests and natural-recurrence observation.

Return `CHANGED | PROVED | NEXT` with actual local source SHA, launcher/exit status, private receipt location, exact target state, audio meter and audible witness, working mouse mode, input preservation, time-window coverage, evidence-supported cause versus hypotheses, and the **single next action**. Never publish raw hardware identifiers, private log contents, account names or filesystem paths to GitHub. Mark `SOURCE_COMMITTED`, `PR_REVIEWED`, `MERGED_MAIN`, `HOST_EXECUTED`, `AUDIO_HEARD`, `MOUSE_BLUETOOTH_VERIFIED`, `RCA_ESTABLISHED`, `PREVENTION_VERIFIED` independently.

### Next-agent instruction

> Continue SysAdminSuite #580 from this handoff and its typed JSON contract. Recover current Git and local private receipts; do not repeat exhausted UI steps. Execute the first admitted read-only 10:48 dock/radio capture and exact SineAudio endpoint baseline. Verify the #604 InspectAudio capability in the selected source/runtime before using it. Restore **audible speaker first**, then physically verified mouse Bluetooth, while preserving the wireless keyboard and mouse fallback. Pursue upstream USB/driver RCA separately, without inventing Lenovo attribution or applying unapproved mutations. Return exact private host evidence and one next justified action.

### Eleventh Gear (CANDIDATE)

Status remains **CANDIDATE** — Stage 11 trust credit is not claimed. Skill blob `7144de97`; candidate checkout head `cb71cd82` (earlier declared pin `a909dd61` is an ancestor, not current HEAD). Unknown causal attribution (Lenovo package / dock USB / A2DP renegotiate) stays unknown. Inherit Tenth obligations via Eighth floor where runnable; do not promote trust from host-ladder receipts alone.

### Deterministic silent-audio strangler

Use Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio for the association-preserving ladder (volume, KS kick, default flip, Sine stack pnputil restart, acoustic probe). Operator silence means not-heard. When classification is HOST_RENDERING_ACOUSTIC_SILENT, the next gate is a physical speaker power or mode cycle—not another host-only loop. Recover fails closed on a recent physical gate (`RECENT_PHYSICAL_GATE_STILL_OPEN`); after the operator power/mode-cycles the speaker, reopen with `Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio -AcknowledgePhysicalCycle`, then wait for an audible YouTube witness.
