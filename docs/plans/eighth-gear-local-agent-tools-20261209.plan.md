# Eighth Gear live-certification consumer — SysAdminSuite native local agent tools

Owner: SysAdminSuite issue [#587](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/587), on top of #583 / PR #584 and #585 / PR #586.
Control-plane source: MoonWake Eighth Gear [#1064](https://github.com/EndeavorEverlasting/Moonwake/issues/1064), cumulative candidate PR #1074; portable native certification owner #1075. **This plan is not a substitute for a usable tool.** Execute the repository-native adapter and use its results to evolve this plan.

## Parent and protected floor

The original request is to finish *tool-driven*, repeat-safe local agent execution and its provenance, with an Eighth Gear native-walker certification. A local agent must recover actual evidence and avoid asking the operator to repeat already exhausted Bluetooth discovery, paired-device searches, power resets or driver work. Preserve saved speaker pairing unless a later independently admitted mutation action justifies change. Current speaker playback **NOT OBSERVED**; do not claim the device is repaired.

Canonical owners: `AGENTS.md`, `CODEBASE_MAP.md`, `harness/workflows/fresh-agent-intake.yaml`, `harness/api/harness-command-registry.json`, `harness/api/sas-harness-api.json`, `mcp/local/servers.json`, `harness/api/sas_finding_ingest.py`, `sas_attempt_admission.py`, `sas_agent_tool_navigator.py`, and `sas_agent_tools_server.py`. No duplicate evidence store, scheduler, evaluator authority or agent tool executor. Reject unregistered shell strings and non-admitted host mutations. Keep output private; no credential, employee, private client, Bluetooth address or raw host log goes to public Git.

## Current source versus execution truth

- `#584` is the upstream private replay and typed-event admission floor. `#586` adds the native `discover / describe / admit / run_offline / verify` tools and existing Claude/Cursor/Codex project-scoped MCP configs. Both are independent from OS activation.
- `#587` adds `sas_tools_evaluate`, `sas_tools_benchmark`, and `sas_local_readiness` to the SAME on-demand MCP server, with native Python implementations and registered artifact/outcome/validator contracts. These tools do not run Windows host actions.
- MoonWake `eighth-gear@0.6.1` is a source candidate until its exact native suite, independent admission and ordered mainline/host proof are observed. The newly authored certification runner calls the **real** `python -m scripts.eighth_gear_walk` subprocess; Stage 1/2 synthetic fixtures are not trusted governance or true eight-stage lifecycle completion.
- Connected-provider source write is not proof that this chat's isolated Python workspace has installed private repository content. Track provider read vs native Python executed separately.

## Executable local-agent entrypoint: no greenfield commands

From an independently current, authorized SysAdminSuite checkout on the actual machine, after normal host/source freshness admission:

```sh
python -m harness.api.sas_agent_tool_eval readiness
python -m harness.api.sas_agent_tool_eval evaluate
python -m harness.api.sas_agent_tool_eval benchmark --iterations 20
python -m harness.api.sas_agent_tool_navigator discover --domain all
python -m harness.api.sas_agent_tool_navigator discover --domain bluetooth
python -m harness.api.sas_agent_tool_navigator describe sas-agent-tool-eval
python Tests/survey/test_sas_agent_tool_eval.py
python Tests/survey/test_sas_agent_tool_navigator.py
python Tests/survey/test_sas_agent_tools_mcp.py
```

Local MCP client should use the checked-in project config (`.mcp.json`, `.cursor/mcp.json`, `.codex/config.toml`) to start `python -m harness.mcp.sas_agent_tools_server` on demand. It then calls `sas_tools_discover`, `sas_tool_describe`, `sas_attempt_admit`, `sas_tool_run_offline`, `sas_invocation_verify`, `sas_tools_evaluate`, `sas_tools_benchmark` and `sas_local_readiness`. Those tools have effect/authority ceilings; the local client must not substitute direct Windows shell calls just because a command string is visible.

### Real Windows host gate (separate permission / device proof)

If source and session are genuinely eligible, `SasBluetooth.cmd capabilities` and `SasBluetooth.cmd list` are existing read-only *Windows* front doors. Assess saved mapping before considering discoverable mode; connected devices may not appear in Add device. `sas evidence` locates private prior findings. Gate any repeated action with `sas_attempt_admission.py` and the exact `tool.<id>` identity when applicable. Reject previously operator-rejected paths unconditionally, independent of changed conditions. Do not revoke saved pairing, reset radio/power policy, reinstall drivers, or alter protected network without separate authority.

## Eight-stage certification: independently account every gate

| Stage | What the local agent must actually do | Evidence / stop class |
| --- | --- | --- |
| 1 SEMANTICS_AND_PROVENANCE | Preserve original operator objective and actual user-role event, source revisions, host/agent origin separately. | Source+ingress, actor may be UNKNOWN. |
| 2 GOVERNANCE | Verify current original repositories, release, branch/write scope, replay/admission and operator approval. | Admission receipt; no permission inferred. |
| 3 IMPLEMENTATION | Use MCP `tools/list` and exact registry IDs to perform available read-only gates. | Tool invocation receipt, registered outcome. |
| 4 LIVE_CERTIFICATION | Real native source CLI/MCP handshake and original Eighth Walker subprocess, plus Windows read-only checks when host exists. | Actual subprocess/host receipts, no fixture passed off as live. |
| 5 VERIFICATION_AND_AUTHORSHIP | Check local private event/hash receipt, exact revision, causal order, actor/author/executor/publisher and trusted witness. | Verified LOCAL hashes vs UNKNOWN real attribution; reject replay/conflict. |
| 6 FEATURE_ATLAS | Project observed capabilities and correct source/effect statuses. | Unverified feature must not acquire verified human/agent credit. |
| 7 WHOLE_LIFECYCLE_EVALUATION | Compute denominators including failures/blocked/partial and compare measured latency, coverage, identity and no-repeat. | Reproducible benchmark JSON and independent review. |
| 8 REPOSITORY_WIDE_PLAN | Update THIS owner plan and existing issues with exact findings and safe next command. | Commit/PR/merge/main/host each separate; no fabricated completion. |

No stage receives positive effect or attribution credit from a self-asserted JSON witness. Missing trusted host certificate leaves actual-device proof pending, but does not prevent safe offline source tests or benchmark delivery.

## Deterministic evaluation / benchmark matrix

| Metric / adversarial case | Method | Acceptance |
| --- | --- | --- |
| Global discovery coverage | Compare `discover(all)` IDs to canonical command registry union Bluetooth subregistry, check uniqueness. | Expected == actual; missing/extra zero. |
| Domain routing | Query each registered domain and typed result. | 10/10 domain access checks PASS or exact unsupported reason. |
| Local MCP transport | Actual stdio initialize, `tools/list`, evaluate, benchmark, describe, offline run, receipt verify. | Real subprocess and JSON-RPC, no console chatter. |
| Field admission | Unknown command / host mutator via offline run, mismatched tool replay, exhausted / rejected action. | Refusal before mutation; no new successful invocation. |
| Receipt provenance | Writer event, private output digest, receipt SHA, changed output tamper, current source binding. | Hash/readback matches only trusted local bytes; no human attribution. |
| Source freshness | Compare exact Git SHA, existing immutable archive, current source command digest to independently retrieved provider head. | No stale-source PASS; provider vs local proof distinct. |
| Host and device | Read-only readiness / existing Windows capability and saved profile, then actual audio effect separately. | File presence ≠ device, successful pairing ≠ speaker playback. |
| Resource economics | Read-only n=20 measured `discover_all`, `discover_bluetooth`, `describe_exact`. | Actual N, passed, failed, p50/p95/p99/min/max; no invented target. |
| Degradation / recovery | Missing executable, invalid JSON, stale/invalid event, partial tools, provider outage. | Exact HOLD with recoverable successor and no redaction leak. |
| Cross-harness inheritance | Compare current 8-stage Eighth to full Seventh and current Sixth release; exact baseline digest and any regression. | Monotonic inventory; no bypass of Stage 5 or lower execution floor. |

All measurements must retain **numerator, denominator, environment, source SHA, evidence reference and origin class**. The first authentic host benchmark becomes the baseline (not this description). Only compare later p95 against same host/profile and enough samples; proposed investigation threshold >1.5× original measured p95 *after* repeated comparable trials, not a mandatory unmeasured SLA. False positive verified-credit count MUST be zero; that is an integrity invariant, not a tunable performance target.

## Owner's implementation order / executable successor

1. From isolated branch, run the new read-only tools + all existing private Finding tests and source/MCP validators, and record exact source SHA, category denominator and times.
2. Repair failure at **first actual failing gate**, then rerun it and cross-check registry/outcome/artifact changes. Keep event and registered command IDs stable. Do not mutate user settings or physical devices.
3. On a complete Eighth source checkout, run `python -m scripts.eighth_runtime_certify --iterations 5`; separately run original `python -m scripts.eighth_gear_walk compile` and associated causal, inheritance, archive and Atlas suites. If ChatGPT isolated container cannot access the private checkout, report access ceiling and use a verified CI/local agent runtime—not a fake native pass.
4. Feed safe benchmark gaps into existing owner issues #583/#585/#587. Add actual host read-only tool adapters only after source/host identity, replay admission, scope, privilege and physical side effects have independent tests. Never auto-implement or expose a generic privileged shell tool.
5. Obtain independent exact-head review, repair, integrate source in dependency order with protected GitHub rules and independent readback of main. Prove installed client project tool registration via actual `tools/list` in Claude/Cursor/Codex before claiming adoption.
6. For Bluetooth, only then run eligible actual host observation through existing front doors; preserve pairing and exhausted UI actions. End only when physical audio is observed or a genuine operator-only blocker is documented.

**Current status:** Source candidate with executable tests written; exact-head CI, independent reviews, merges, host installation, source-native Eighth full lifecycle and physical speaker output are **not established by this plan**. This status must change only on provider/host receipts, never because the text says ready.

## 2026-12-10 — three-domain Windows host source candidate

Use the existing MCP service and registry: `sas_tools_discover` with `domain=windows-services` or `intel-drivers`, or `domain=bluetooth` for saved/paired peripheral gates. `sas_tool_describe tool_id=sas-host-inspect` advertises a local Windows-host read-only gate, **not** an offline executor. Once source/session policy and prior-incident replay are admitted on the target Windows machine, get `git rev-parse HEAD` and invoke `sas_host_inspect` with `{"domain":"bluetooth","expected_source_head":"<EXACT_40_LOWERCASE_HEX_HEAD>"}` (or `windows-services`, `intel-drivers`). Verify the opaque private event ID via `sas_invocation_verify`. The source-head parameter is a local freshness check, not remote attestation or actor authentication.

The Bluetooth branch calls existing `SasBluetooth.cmd capabilities` and `SasBluetooth.cmd list`, not the unreliable Add Device discovery view. The Services/Intel branches use read-only `Win32_Service` and `Win32_PnPSignedDriver`. Raw outputs are retained in the existing private Findings area; only count, revision, receipt ID, execution timing and proof ceiling leave the tool. No pairing reset, service mutation, INF install, driver re-enumeration, or account settings are permitted. A read-only inventory is not proof of speaker playback or driver health.

Source/negative gates: `python Tests/survey/test_sas_host_adapter.py`, `python Tests/survey/test_sas_agent_tools_mcp.py`, `python Tests/survey/test_sas_agent_tool_navigator.py`, `python Tests/survey/test_sas_agent_tool_eval.py`; GitHub Windows runner **syntax-only** PowerShell parse. For real host certification, invoke N=20 permitted read-only inspections per domain and measure executed/blocked/failed, p50/p95/p99; corroborate actual target Windows process, exact source and private finding hashes separately. Full MoonWake eight-stage native Walker and physical device proof remain separate gates.
