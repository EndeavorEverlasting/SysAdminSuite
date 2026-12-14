# Bluetooth mouse discovery recovery

## Portable CLI and constrained hosts

`SasBluetooth.cmd` is the unified front door. It uses Windows device/service APIs, not computer vision. Commands run locally in the explicitly selected workstation context; they do not discover remote hosts or change network posture.

| Command | Behavior | Rights and context |
| --- | --- | --- |
| `SasBluetooth.cmd capabilities` | Report runtime, language mode, prepared helper, services and elevation | Read-only; use this first on a new host |
| `SasBluetooth.cmd list` | List paired Bluetooth mappings, stable DeviceId, connected/disconnected/unknown state | Intended user; four-second observation; powered-off paired devices are retained |
| `SasBluetooth.cmd profile-save` | Merge observed paired devices into this Windows user's profile. Supply `-DeviceId` to save one. | Intended interactive user |
| `SasBluetooth.cmd profile-list` | Show saved endpoint IDs and names, including devices absent today | Read-only, local user |
| `SasBluetooth.cmd restore -DeviceId "<SAVED_ID>"` | Run one recovery attempt for the saved endpoint and record Windows connection evidence | Intended interactive user |
| `SasBluetooth.cmd watch -DeviceId "<SAVED_ID>"` | Recheck one saved endpoint and try to reconnect it when Windows sees it in range | Foreground, intended interactive user |
| `SasBluetooth.cmd pair -ExactName "ProtoArc EM11 NL"` | Ensure selected services if stopped, then pair exact target; optional `-DeviceId` disambiguates | Intended interactive user; existing/delegated service rights or explicit administrator repair if denied |
| `SasBluetooth.cmd ensure-service` | Idempotently start bthserv and one selected per-user instance; never stop/restart a running service | Existing or delegated rights; `-ServiceName` required if ambiguous |
| `SasBluetooth.cmd restart -InstanceId "EXACT_INSPECTED_RADIO_ID"` | Targeted adapter restart | Administrator; briefly interrupts Bluetooth devices |
| `SasBluetooth.cmd reenumerate -InstanceId "EXACT_INSPECTED_RADIO_ID"` | Export driver, remove radio node, rescan | Administrator; separate escalation |
| `SasBluetooth.cmd prepare -Destination "NEW_BUNDLE_DIRECTORY"` | Build and hash a portable runtime folder | Preparation host with Windows SDK; committed clean source required |

Prepare on an approved development/IT host, then copy the entire folder to the authorized workstation through its existing approved deployment channel. The target does not need Git, Python, the Windows SDK, a named user's checkout, or computer vision. Launch-folder independence comes from sibling runtime paths. The SHA-256 manifest records the source commit and verifies deployment drift; it is integrity evidence, not a digital signature or publisher identity. Only deploy from a trusted source through the host's approved channel.

The supported target floor is Windows 10/11 x64, Windows PowerShell 5.1 and permitted .NET Framework/WinRT execution. Capabilities are reported rather than promising every locked-down host can execute arbitrary code. AppLocker, WDAC, Constrained Language, organizational policy and Windows consent remain authoritative. A Session 0 service/WinRM process cannot stand in for the intended interactive user's pairing session. Service repair tries existing rights; access denial returns REQUIRES_ELEVATION without changing UAC, service ACLs, startup templates, or machine execution policy. CMD launchers use a process-local script execution preference; enforced organizational policy still wins.

Windows normally creates per-user services from templates at sign-in, and BluetoothUserService is Manual by default. A changing suffix or stopped Manual service alone is not evidence of corruption. Preserve that configuration; diagnose recurrence before introducing any persistent policy change. Source: [Microsoft per-user services](https://learn.microsoft.com/en-us/windows/application-management/per-user-services-in-windows). Windows may still require its native pairing/consent ceremony; the CLI does not guess PINs or suppress required consent. Source: [Microsoft device pairing](https://learn.microsoft.com/en-us/windows/uwp/devices-sensors/pair-devices).

Current operator acceptance: ProtoArc connected and working; second mouse paired for future use and intentionally powered off. A disconnected paired spare is not a regression.

Critical recurring desktop incident: a ProtoArc EM11 NL stopped being discoverable between the previous night and the operator's report. Other laptops could discover it. A separate M343 mouse must not inherit this diagnosis.

## Save and recover a personal Bluetooth device

After verifying the current launcher or approved portable release, run `profile-save` while Windows knows the devices you want to retain. Capture can be repeated and merges records by Windows association endpoint ID. Old records are retained when a device is absent. The profile is per Windows user at `%LOCALAPPDATA%\SysAdminSuite\Bluetooth\device-profile.json`. It contains names and Windows IDs only. Use `profile-list` to find the ID, or select with a unique `-ExactName` from the saved profile.

`restore` leaves an already connected endpoint alone. For a retained pairing, it requests targeted service discovery through Windows (GATT for LE, RFCOMM for Classic). Windows and the peripheral control whether that request brings the link back. If Windows finds the exact saved endpoint unpaired, present and pairable, `restore` attempts ConfirmOnly pairing. PIN or other consent must be handled in Windows. If Windows changed the endpoint ID, pair the intended device through Windows and capture its new ID.

`watch` is opt-in for one saved endpoint at a time, defaults to a 30-second delay between checks, and stops on Ctrl+C. It attempts retained-pairing recovery only when Windows reports the endpoint present and disconnected or connection unknown. It leaves sleeping or absent devices alone and requires a one-shot restore for re-pairing. Stop the watch before deliberately disconnecting the selected device. It never starts background tasks or resets drivers, adapters or services. Use the incident path below when Windows reports a service or radio fault.

The receipt records the exact device, the action, the native response, and observations before and after the attempt under `%LOCALAPPDATA%\SysAdminSuite\Evidence\Bluetooth`. A one-shot restore exits 0 for `ALREADY_CONNECTED` or `CONNECTED_OBSERVED`, 2 when connection could not be verified, and 1 for a profile/launch failure. `PAIRED_CONNECTION_NOT_OBSERVED` keeps successful pairing separate from an observed link. Verify actual pointer movement and clicks or audio playback for physical acceptance.

`ALREADY_CONNECTED` is Windows link evidence only. It is **not** proof of audible speaker playback. Do not stop a connected-but-silent speaker incident at `SasBluetooth.cmd restore`.

## Connected-but-silent Bluetooth speaker (association-preserving)

Use this lane when Windows shows Connected audio (or a healthy A2DP/MEDIA node) but the operator does not hear playback. Operator silence means **not-heard**. Keep mouse/keyboard fallbacks intact; do not unpair, reset the radio, or interrupt working input by default.

| Command | Behavior | Rights and context |
| --- | --- | --- |
| `Recover-BluetoothPeripheral.cmd -Action InspectAudio` | Read-only Core Audio roles, peak sample, related PnP and services | Read-only; private evidence only |
| `Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio` | One-shot association-preserving ladder: ensure volume → IAudioClient kick → default flip → MEDIA pnputil restart → ACL transport bounce → acoustic probe | Intended interactive user; no radio reset/unpair |
| `Recover-BluetoothPeripheral.cmd -Action BounceSilentAudioTransport` | Disconnect/reconnect Classic ACL for the exact speaker only (bypasses `ALREADY_CONNECTED` restore no-op; keeps pairing) | Intended interactive user |
| `Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio -AcknowledgePhysicalCycle` | Operator-attested speaker power/mode cycle, then re-run the host ladder | Only after a physical power or mode cycle |
| `Recover-BluetoothPeripheral.cmd -Action AcknowledgeAudibleWitness` | Record operator-heard playback (`AUDIO_HEARD`) | Only after independent audible confirmation |

When classification is `HOST_RENDERING_ACOUSTIC_SILENT`, stop host-only looping. The next gate is a physical speaker power or mode cycle (`PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE`). Recover fails closed on a recent physical gate (`RECENT_PHYSICAL_GATE_STILL_OPEN`) until `-AcknowledgePhysicalCycle`. Audible YouTube (or equivalent) playback remains the operator acceptance proof; Core Audio peak is not physical sound proof.

## Responsible owners

SysAdminSuite owns OS service, Bluetooth adapter and driver recovery. BetterInstincts owns cooperative game capture/input and must preserve OS peripheral preferences. Companion fix: BetterInstincts branch `fix/capture-desktop-ownership-20261110`, `docs/PERIPHERAL_INCIDENT.md`. No responsible Cursor session has been established.

## Ordered diagnostic and repair gates

The repository front door is `Recover-BluetoothPeripheral.cmd`. It resolves its script relative to itself, defaults to read-only Inspect, and stores private before/after evidence outside Git. Preserve the current network posture; this is LocalOnly work. Follow the repository's freshness-before-launch procedure before running a repository command. Adapter repair requires an elevated Windows session. Service startup uses existing/delegated rights and reports access denial; the launcher never silently elevates.

1. Inspect exact mouse identity, present adapter, screenshot preference, `bthserv`, and the suffixed `BluetoothUserService_*`. Stopped Manual services are observations, not sufficient proof of failure. Do not change all service start types to Automatic.
2. If the per-user service is stopped, use the unified ensure-service command. StartUserService remains a compatibility action for the per-user instance only. Selection requires exactly one suffixed instance or an explicit ServiceName and refuses Disabled services. Use existing/delegated rights; elevate only when needed. Check discovery and physical behavior before escalation; never hardcode a suffix across sessions.
3. For adapter nonresponse/timeouts or failed service-only recovery, use `RestartAdapter` with the exact inspected USB Bluetooth adapter InstanceId. This may briefly disconnect Bluetooth input/audio. It does not remove pairing records, reset preferences or delete the driver package.
4. If restart fails to recover discovery, use `ReenumerateAdapter` for that exact radio. It first exports and verifies the third-party INF backup, removes only the radio node, then scans for hardware. This retains the installed package and pairing records. Re-enumeration is not a fresh driver-package installation. If the node does not return, use Device Manager to install the backed-up INF; preserve error receipts and escalate rather than loop.
5. Driver replacement is a separate reviewed escalation: verify actual motherboard/radio identity, hardware IDs, installed INF/version, signed vendor support and rollback package. Never select a Lenovo package merely because another computer is Lenovo. Do not delete the only driver package or reboot automatically.
6. Pair only the exact observed mouse through `Add-BluetoothMouse.cmd -ExactName "ProtoArc EM11 NL"` for this model (substitute only an independently observed, intended device name). It uses the Windows association-endpoint watcher across protocols, including name updates, and limits discovery to 20 seconds and pairing to 30 seconds. It accepts only ConfirmOnly pairing for the exact target; it never guesses a PIN. Source preparation requires the Windows SDK; a prepared target requires only the supported Windows/.NET runtime and approved execution policy. No downloads. Close competing pairing attempts first. Name matching alone is not cryptographic identity verification; same-name ambiguity requires Windows UI identification. A discovery result is not pairing success. Classic Bluetooth-only fallback is insufficient for LE-only devices.
7. Verify target-associated HID mouse node, movement, clicks and physical Print Screen. Any regression stops repair. Keep the incident open until physical acceptance.

## Observed recovery and evidence ceiling

The main Bluetooth service was running; the per-user service was stopped. A targeted adapter restart completed, both services subsequently ran, and Windows displayed ProtoArc EM11 NL. Native exact-name ConfirmOnly pairing returned Paired, a target-associated Bluetooth HID mouse node reported healthy, and the operator confirmed pointer movement and clicks work. Print Screen baseline remained intact. Functional incident recovered; recurrence cause remains open. The operator identifies the per-user service as the likely fault. Adapter restart and service transition happened together; a service-only cause was not isolated. Earlier adapter command timeouts support investigating the radio stack. A historical pairing-key removal belongs to an unidentified device and must not be labeled EM11 without identity evidence.

An earlier peripheral repair also changed the Print Screen shortcut preference. Restoring the prior state was physically confirmed. The recovery tool snapshots that preference and fails if it changes; it never sets a universal screenshot preference. No evidence establishes a shared Bluetooth/capture root cause or deliberate interference.

Do not run this as a watchdog, install a scheduled reset, force per-user service templates to Automatic, or repeatedly reset devices during game automation. Record recurrence and trigger-start/service errors first. Raw MACs, serials, logs, screenshots, device inventories and user-profile paths remain private; commit reusable code, synthetic tests and reviewed incident findings only.

## Same-day technician hotfix release — sealed and reversible

The canonical agent intake is `harness/api/bluetooth-peripheral-incident-route.v1.json`, selected by the Bluetooth trigger in `harness/api/agent-routing-manifest.json`. This routes even plain-language "Bluetooth mouse not discoverable" reports without a P-number, photo, or specific hardware model. `Recover-BluetoothPeripheral.cmd` starts in Inspect and creates private receipts; only subsequent explicitly selected repair actions mutate the host.

For a code correction, independently refresh and verify the intended Git commit on an approved preparation machine. Run `SasBluetooth.cmd prepare -Destination "NEW_APPROVED_BUNDLE_PATH"` from that clean commit. The prepared folder now contains `Install-BluetoothPeripheralRelease.cmd` alongside the existing diagnostic/pairing commands. Distribute the **whole** prepared folder through an approved channel without requiring Git, Python or the Windows SDK on the target. The manifest is a hash seal, **not** a signed publisher attestation; trusted release provenance must be established independently.

On the target, run `Install-BluetoothPeripheralRelease.cmd -ApprovedCommit <verified 40-hex source commit>` **from within the prepared bundle**. Optionally provide `-ReleaseRoot` for an approved per-user release location. The installer checks the manifest, compares the independently approved commit, rejects unlisted files, duplicates or links, stages into a new folder, rechecks the staged copy and atomically renames it to `release-<commit>`. The default root is `%LOCALAPPDATA%\SysAdminSuite\Bluetooth\Releases`. It refuses any existing release and leaves previous bundles in place. No network connection, driver/service change, reboot, auto-switch, startup task or overwrite occurs.

Launch that release's `SasBluetooth.cmd capabilities` and `list` from its returned path; then explicitly select the intended safe incident action. For rollback launch the prior verified release. A promoted bundle is **available**, not automatically active, and a successful verification is **not** physical mouse acceptance. Capture release commit, bundle integrity, selected host and functional result as separate evidence. Do not run the installer while another agent is concurrently replacing the same target release folder.

The user has now reported both the ProtoArc and the pink M343 successfully connecting over Bluetooth after the Windows service repair. That is functional acceptance of both connections; the evidence from the earlier mixed adapter/service transition does not uniquely identify which transition initially caused discovery failure. This distinction should remain visible in every incident/RCA record.
