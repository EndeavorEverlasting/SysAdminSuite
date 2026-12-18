# Closers P02/P12: Bluetooth autonomous reactivation coalescence — 2026-12-18

Canonical successor map for coalescing `origin/main` with deterministic speaker reactivation that requires no tokens, human, or agent after install. Parent issues: #564, #582, #608. Related: #580, #581, #607, #591, #610.

## Verified floor (host + provider, 2026-12-18)

| Fact | Evidence |
| --- | --- |
| Repo floor | `origin/main` @ `51d6c06` (fetched) |
| Speaker stranding fix on main | PR #606 / `a20f29f`; decision evaluates `AUDIO_RENDER_UNPLUGGED` before default-output gate → `RECONNECT_UNPLUGGED_TARGET` |
| Watchdog review fixes on main | `cb2475e`, reconnect receipt `1d5b69e`, coverage gate `8464d68` |
| Installed Silent Audio Watch | **Disabled**; last heartbeat `2026-12-17T15:09:26Z`; `runtime_commit=1d5b69e…`; `decision=NO_ACTION`; 661 missed runs |
| Competing owner | Task `SysAdminSuite SineAudio Reconnect` **Running** since 2026-12-17 20:50 local; action = stale portable `sine-watch-ec34405\scripts\SasBluetooth.ps1 watch -ExactName "SineAudio DS6345" -RequireAudioRender` |
| Installer gap | `Install-SasSilentAudioWatchdog.ps1` seals/registers Silent Audio Watch only; **does not retire** the stale Reconnect task (#608 open) |
| Intent-off flag | Absent (`speaker-intended-off.flag` false) |
| PnP now | SineAudio DS6345 Bluetooth/MEDIA/AudioEndpoint OK |
| Parallel branch collision | Local checkout `feat/chrome-ghost-session-close` is unrelated; do not land Bluetooth work there |
| PR #591 | OPEN + CONFLICTING; must not introduce a second speaker owner |

Likely antithetical host effect: with Silent Audio Watch disabled, the only live speaker automation is the stale `SineAudio Reconnect` watch. That matches #608 acceptance and the 2026-12-16 RCA open gap.

## Mission

One supervised, repo-owned, scheduled deterministic owner reconnects the protected speaker when it is unplugged/disconnected without intentional-off, within budget, with private receipts — no agent, token, or human in the recovery loop after install/enable.

## Launch order

One prompt panel → one new chat.

1. Wave 1: **One-owner installer + retire stale SineAudio Reconnect** (BUILD/VALIDATE; issue #608). Blocks Wave 2.
2. Wave 2: **Seal/enable Silent Audio Watch from current main and prove autonomous reconnect** (RUNTIME; depends on Wave 1). No parallel second speaker owner.
3. Wave 3: **Coverage + status surface for competing/disabled owners** (HARNESS; parallel-safe after Wave 1 source lands; may finish after Wave 2 evidence).
4. Deferred / separate lanes (do not block Waves 1–2): false-silence probe (#607), PR #591 rebase for mouse-only exact-profile auto-reconnect, dock/radio RCA (#580), MoonWake #610 power HOLD (no S5/cold-boot automation).

## Owned / forbidden (all waves)

**Owned:** `scripts/silent-audio-watchdog/**`, related Tests under `Tests/survey/Test-SasSilentAudioWatchdog.ps1` and `test_bluetooth_watchdog_coverage.py`, `harness/api/sas_bluetooth_watchdog_coverage.py`, this handoff, CODEBASE_MAP Bluetooth watchdog bullets, private `%LOCALAPPDATA%\SysAdminSuite\**` receipts/runtime/tasks for the speaker owner.

**Forbidden:** second speaker scheduled owner; merging CONFLICTING #591 as-is; installing `wip/580-wasapi-tone-probe-20261216`; radio reset / unpair / driver wipe; muting as “success”; agent/token loops for ordinary reconnect; Chrome-ghost branch mutation; physical power / S5 automation (#605/#610 HOLD); committing live evidence.

## Factoring

| Surface | Status | Action |
| --- | --- | --- |
| Application logic | Partial | Extend installer to unregister/retire `SysAdminSuite SineAudio Reconnect` with receipt; keep single task `SysAdminSuite Silent Audio Watch` |
| Decision contract | Sufficient on main | `SasSilentAudioDecision.ps1` already returns `RECONNECT_UNPLUGGED_TARGET` before `NOT_TARGET_OUTPUT` |
| Harness spine | Partial | Coverage evaluator proves heartbeat/source, not task ownership — Wave 3 adds competing/disabled classification from explicit install receipts only |
| Agent harness | Sufficient | Field route + CODEBASE_MAP already point at watchdog; no new skill required for reconnect |
| Runtime proof | Broken on host | Watch disabled + stale competitor running |

## Wave briefs (executable)

### Wave 1 — One-owner installer

Branch from current `origin/main`. Teach `Install-SasSilentAudioWatchdog.ps1` to locate and retire exact stale task name `SysAdminSuite SineAudio Reconnect` (Unregister or Disable+document if unregister blocked), write private retirement receipt, refuse dual-owner install. Fixture+PowerShell tests for retire/idempotent re-install. Commit, push, PR → #608. Do not enable host task in this wave unless CI-only.

### Wave 2 — Host seal + autonomous proof

After Wave 1 is on the exact tree used to install: stop/unregister stale Reconnect if still present; run installer from clean committed HEAD; ensure Silent Audio Watch **Ready** (not Disabled); confirm heartbeat `runtime_commit` matches seal; inject or observe UNPLUGGED and prove `RECONNECT_UNPLUGGED_TARGET` without agent. Keep ProtoArc untouched. Private evidence only.

### Wave 3 — Coverage ownership status

Extend read-only coverage or a sibling evaluator to consume the install/retire receipt (not live Task Scheduler scraping as sole authority if that expands scope unsafely). Distinguish `COMPETING_OWNER`, `WATCH_DISABLED`, `HEARTBEAT_STALE`, `SOURCE_MISMATCH`. Fixtures only; never claim audible proof.

## Success

- Main (or mergeable PR into main) retires the stale Reconnect task as part of install.
- Only Silent Audio Watch owns speaker reconnect.
- Host task enabled, sealed to a verified main commit, heartbeating.
- Unplugged protected speaker returns via scheduled script alone.
- #608 acceptance items for speaker owner closed; mouse/#591 remain separate.

## Next command after this map

Open Wave 1 chat with the panel from the Closers response (or, if already in an execution chat): refresh `origin/main` and implement installer retirement on an owned branch.
