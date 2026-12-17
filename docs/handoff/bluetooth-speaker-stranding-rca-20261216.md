# SineAudio speaker stranding RCA — 2026-12-16

Owners: #564 (autonomous protection), #580 (RCA), #582 (replay prevention). Fix: PR #606 (`a20f29f`).
Root-cause findings and functional recovery are kept separate below.

## Functional failure (proved from local receipts)

1. 19:19 EST — the installed per-user task `SysAdminSuite Silent Audio Watch` (2-min trigger, local-only
   runtime from 2026-12-13, not repo-owned) classified the speaker `SILENT_WHILE_RENDERING` and ran an
   audio-profile disconnect+connect.
2. The verdict was probably false: mic median 0.048 while rendering vs 0.011 quiet (4.3x rise). The
   classifier used only an absolute ceiling (0.06). Whether the speaker was already silent at 19:15 is
   operator-reported and unresolved.
3. The reconnect left the endpoint `AUDIO_RENDER_UNPLUGGED`; Windows moved the default output away.
4. Every later run returned `NOT_TARGET_OUTPUT` (default-output gate evaluated first) → effect NONE.
   The protected speaker was stranded by the watchdog's own intervention.
5. The explicit-disconnect owner, task `SysAdminSuite SineAudio Reconnect`, is logon-only, points at a
   stale portable bundle (`sine-watch-ec34405`), and had been dead since 2026-12-12 (`0x40010004`).

## Fix shipped (main `a20f29f`, installed and sealed)

- Runtime now repo-owned: `scripts/silent-audio-watchdog/`, installer seals commit, keeps `runtime.prev`.
- Explicit disconnection is decided before the default-output gate: association-preserving
  audio-profile connect, budget 3 per 30 min, intent-off flag
  `%LOCALAPPDATA%\SysAdminSuite\Bluetooth\speaker-intended-off.flag`, toast notification.
- Relative-rise guard: `AUDIBLE_RELATIVE_RISE` when mic ≥ 3x room floor.
- Heartbeat and `runtime_commit` in every receipt.

Proof: `Tests/survey/Test-SasSilentAudioWatchdog.ps1` 21/21 (includes 12-16 replays and a no-input-device
/ no-radio-reset source guard); Bluetooth silent-audio pytest 29/29; PR CI parse/contracts/test green.
Live: injected audio-profile disconnect at ~20:12 was detected and reconnected by the scheduled task in
40 s (`RECONNECT_UNPLUGGED_TARGET`, `active_after_s=2`); later heartbeats continued at `a20f29f`;
both ProtoArc BLE nodes stayed OK. Natural recurrence has not yet been certified.

## Open gaps (not fixed)

- **False-connected silence is not detected autonomously.** After the 20:12 staged test the operator
  heard none of four probe tones while Windows reported `AUDIO_RENDER_ACTIVE`; the watchdog needs a
  render signal to evaluate and saw `NO_RENDER_SIGNAL`. The staged test most likely induced this state.
- **Probe tone is not measurable.** `System.Media.SoundPlayer` and a WASAPI shared-mode writer both left
  the endpoint peak meter at 0 on the BT endpoint (WASAPI: 227k frames consumed). Unproven work is parked
  on `wip/580-wasapi-tone-probe-20261216` (`72551b7`) and must not be installed until verified against a
  loopback capture. Meter-flat must never by itself trigger recovery (would bounce every 2 min).
- Windows Settings "Not connected" coexisted with present PnP nodes; the WinRT Present/Connected gap
  (#581) is unexplained.
- Stale `SineAudio Reconnect` task still registered; PR #591 conflicts with main.
- Radio/USB/driver/dock mechanism (#580) not investigated in this pass; no event evidence was captured
  for 19:10–19:30 by the provider filter used.
