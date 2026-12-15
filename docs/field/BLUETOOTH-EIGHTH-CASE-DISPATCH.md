# Bluetooth Eighth Gear — portable evidence intake and local safe dispatch

**Owned by:** SysAdminSuite issues #580 (Windows incident), #581 (device-state taxonomy), #582 (exhausted-action guard), and #590 (Feature Atlas). Private shared orchestration is owned by MoonWake issues #553, #1064, #998, and #1000. This public repository **does not copy MoonWake's private instructions**, create a competing Walker, or publish the operator's original transcript.

## Source and causal separation

The operator-provided 2026-12-10 conversation export contains 39 valid JSONL records, directly examined on an isolated ChatGPT Linux runtime. Its assistant descriptions of signed driver repair, stale Classic peer cache clearance, physical sound playback, and later 6.7-second code-only recovery are **transcript claims**, not live observations in this repository. The original Bluetooth audio recovery source commit `ec344056b12c38c2f70515f7a9f5cba456381b96` exists on GitHub; active Windows task enrollment and native post-disconnect acceptance must be checked independently. Never repeat exhausted operator UI actions because the assistant gave up at a shell-owned dialog.

## Code-first workflow

Run MoonWake `scripts/eighth_case_dispatch.py` from the verified private MoonWake checkout on the original locally held JSONL. It emits `moonwake.eighth-case-dispatch/v1`, with eight issue-owned work lanes and no raw message content. Keep the local private receipt **out of either tracked Git checkout**, and never pass raw device IDs, registry entries, Windows logs, or user profile paths to a public issue/PR. A public allowlisted candidate is review-only until independently accepted.

Consume that receipt from the verified SysAdminSuite checkout:

```text
python harness/api/sas_bluetooth_dispatch_adapter.py --receipt "<PRIVATE_CASE_RECEIPT>"
python harness/api/sas_bluetooth_dispatch_adapter.py --receipt "<PRIVATE_CASE_RECEIPT>" --probe-capabilities
python -m unittest discover -s Tests/survey -p test_bluetooth_dispatch_adapter.py -v
```

The second command first verifies the existing canonical checkout resolver, a clean default branch and an exact match to the **live remote default-branch SHA** and an effective `git ls-remote --get-url origin` URL on the registered GitHub origin (never a Git `url.*.insteadOf` rewrite to an offline mirror) without fetching or altering work; stale, dirty, offline or noncanonical sources fail closed with CHECKOUT_FRESHNESS_NOT_VERIFIED. Only after that proof does it run one **read-only** `SasBluetooth.cmd capabilities` on Windows, with an exact local path, no shell, a 20-second bound and an output digest. It is optional; the adapter does not automatically run the command. On non-Windows, the probe returns HOST_UNAVAILABLE without subprocess launch. Host stdout never enters the result. It cannot pair, remove, re-pair, restart a Bluetooth radio, update drivers, change audio output, install a scheduler or consent to a UAC prompt. The actual Windows host's permission/consent gate remains authoritative.

The adapter refuses unknown issue IDs, commands, duplicated or omitted lanes, inconsistent proof ceiling, forged grants and unrecognized foreign-owner tasks. The only actionable local command is already supported by the existing Bluetooth CLI, which remains sole owner of local device effects. It does not consume or execute arbitrary agent text.

## Existing policy and cross-harness handoff

Agent routing and capability ownership remain in `AGENTS.md`, `CODEBASE_MAP.md`, `harness/api/agent-routing-manifest.json` and `harness/api/sas_bluetooth_recovery_decision.py`. Existing finding capture stays with `harness/api/sas_finding_ingest.py` and its private-first/public-candidate policy.

MoonWake's canonical `harness/handoffs/moonwake-553-bluetooth-trace-dispatch.json` is a **non-authorizing** READY_FOR_AGENT context candidate. Existing MoonWake factory reads validated handoffs only after mainline integration and a real host run. A checked-in handoff does not mean a local agent launched, a Windows hook installed, the operator granted a privileged effect, or the speaker reconnected. Verify source commit/PR, qualification, host delivery, and physical acceptance as separate evidence dimensions.

## Actual source and test state

Isolated Python on this implementation's source bytes: 16/16 SysAdminSuite adapter unit tests PASS, including injected-command, duplicate, missing task, wrong issue, false authorization, non-Windows refusal, exact read-only command and non-mutating CLI tests. The companion MoonWake analyzer: 12/12 tests PASS, plus end-to-end reading of the private 39-record source and safe consumer handoff. These tests **do not** prove the specific Windows machine's Bluetooth driver or playback behavior. Do not count GitHub Actions jobs with zero executed steps as Python PASS or FAIL.

Protected driver/service/unpair operations require their existing exact-target grants. Parent outcome is actual **failed state → code trigger → recovered endpoint → physical acceptance**, not an already-healthy status page. Preserve baseline working input devices and previous signed-driver rollback before host changes.
