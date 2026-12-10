# Finding continuity — one source event, governed destinations

**Owner:** SysAdminSuite, `harness/api/sas_finding_ingest.py`, under existing
`sas-operational-publication-boundary/v1`. **Status:** local private event
intake implemented. External adapters / unattended event capture **not implemented**.

## Goal and scope

When an agent, workstation tool, or technician makes a meaningful new observation,
**record it once**, with its proof level, before writing a second summary or
starting a new probe. The single private event may feed multiple **independent**
destinations. No downstream destination can alter the authoritative observation.

| Surface | Authority | Implemented behavior | Completion claim |
| --- | --- | --- | --- |
| SAS private evidence | machine-/operator-local event | private event + hash receipt, replay detection | `PERSISTED_LOCAL` only |
| Reusable public SAS | versioned code/contracts, not machine facts | constant-only publication candidate | `CANDIDATE`, **never** auto-committed |
| Operator-controlled Drive/elsewhere | private workspace under operator's account | connector adapter not included in SAS | `NOT_CONFIGURED` until independently verified |
| Chat/agent observation | chat/photo/agent runtime | an authorized agent must submit a typed event | no autonomous chat access from SAS |

A successful local write does **not** prove Drive update, public Git publication,
physical repairs, installed tools, or a target state. Publication progression must
follow `harness/api/operational-publication-boundary.v1.json`.

## Event producer contract

Submit exactly one `sas-finding-event/v1` JSON object per observation. This is an
offline producer; it never signs in to Drive, opens URLs, runs a device probe,
changes a machine, or pushes Git. `event_id` is a stable opaque id; reuse it when
retrying the **same** event. Reusing it for changed evidence must fail `CONFLICT`.
Use a new event for a materially newer observation; do not rewrite history.

```json
{
  "schema_version": "sas-finding-event/v1",
  "event_id": "synthetic-finding-0001",
  "logical_subject_key": "fictional-workstation-01",
  "event_type": "FINDING_RECORDED",
  "occurred_at": "2026-10-09T20:00:00-04:00",
  "evidence_ref": "private-evidence-reference-not-for-publication",
  "category": "hardware",
  "proof_level": "operator_reported",
  "privacy": "private_operational",
  "finding": {
    "summary": "A fictional laptop may require a cooling inspection",
    "details": "No internal inspection or temperature measurement has been performed"
  }
}
```

Use `python harness/api/sas_finding_ingest.py --input PATH` from an
**already refreshed and validated development checkout**, or pipe the JSON via
`--input -` from an authorized agent. This is an agent/API intake, not a new
technician field command or a substitute for the canonical `sas` launcher.
The optional `--output-root` is a private evidence root for fixtures or
explicit operator-selected locations. Otherwise outputs go to the current
user's local SAS evidence area **outside tracked Git**:

- Windows: `%LOCALAPPDATA%\SysAdminSuite\Evidence\Findings`
- Linux: `~/.local/share/SysAdminSuite/Evidence/Findings`

Outputs: `private/<event_id>.json` (entire private event),
`candidates/<event_id>.json` (fixed allowlisted categories/proof levels and
constant reusable text only), `receipts/<event_id>.json` (hash, outcome,
publication state, no raw evidence). Candidate files **remain local and private**
until separately reviewed, implemented as a generalized change, validated,
and committed in an ordinary PR. Private event identifiers, serials, model/
host identity, photos, logs, local paths, private Drive identifiers, URLs,
free-text summaries and timestamps never enter public candidate payloads.

**On every finding:** (1) classify the observation vs inference vs proof;
(2) emit the event with an existing evidence reference or a `no-artifact-yet`
private reference; (3) use the receipt to avoid repeated transcription;
(4) update the private external workspace through an authorized connector
when available; (5) promote reusable *behavior* to Git only through review;
(6) record separate readback proofs. Never skip local preservation because
Drive/Git publication is unavailable. Never retry a physical probe solely
because publication failed.

## Public/private boundary

- SysAdminSuite is public. **No** raw device snapshots, live serials, IPs,
  MACs, hostnames, personal file locations, operator images, or restricted
  records in Git, Issues or PR comments.
- Existing `docs/EXTERNAL_FIELD_EVIDENCE.md` forbids SAS from depending on or
  crawling an arbitrary cloud provider. An optional external connector may
  subscribe to *approved* local events without expanding SAS's authority.
- External publish state starts at `NOT_CONFIGURED`. Do **not** relabel a
  generated publication candidate as pushed, merged, or Drive-synchronized.
- Repository contributions must be reusable patterns, contracts, validators,
  tests, launchers, or adapter interfaces — **not** a public log of private
  observations. The ingest routine will not auto-push even if credentials exist.
- Machine-specific facts are recoverable through the operator's private
  evidence source, not by searching a public repository for a machine alias.
- The code intentionally contains no OAuth secrets, Git push code, cloud API,
  chat polling, file watchers, or target contact.

## Validation

```text
python Tests/survey/test_sas_finding_ingest.py
python -m py_compile harness/api/sas_finding_ingest.py
```

A green result proves local fixture ingestion, idempotency, conflict denial,
private/public splitting, failure isolation, and safe CLI output only.
It does **not** prove unattended ingestion of future conversations, Drive
synced state, Windows field behavior, or hosted Git integration.

## Local MCP tool invocation: no parallel evidence store

`mcp/local/servers.json` now registers one **implemented on-demand stdio** server, `python -m harness.mcp.sas_agent_tools_server`, over the same `sas_agent_tool_navigator.py` and existing finding store. The local agent requests `tools/list`, then invokes `sas_tools_discover`, `sas_tool_describe`, `sas_attempt_admit`, `sas_invocation_verify`, or `sas_tool_run_offline` using JSON-RPC over stdin/stdout. The server produces no background daemon, network listener, generic command execution, or raw output publication. The only executable tools remain the three reviewed offline repository validators; Windows field tools appear as host-gated descriptors. `sas_invocation_verify` checks the existing local event, producer receipt hash and output digest against current local source; this does not certify the remote repository, actual caller identity or device effect.

Every successful or failed executable invocation uses the existing private `Findings/private` event, receipt and `tool-output` location. The agent can inspect returned opaque event identity, recorded source and effect/proof, while host identity and actual Windows device behavior require separate evidence. `Tests/survey/test_sas_agent_tools_mcp.py` performs a real client/server protocol roundtrip, checks blocked mutation and exhausted actions, and verifies the private event and receipt after an actual registered subprocess. Original three MCP catalog entries remain planned, not falsely promoted.

## Tool reachability and performance evidence (Eighth Gear owner #587)

The existing on-demand MCP tool server also offers `sas_tools_evaluate`, `sas_tools_benchmark`, and `sas_local_readiness`, backed by `harness/api/sas_agent_tool_eval.py`. The evaluator compares native capability catalog IDs against the existing canonical command registry plus Bluetooth-specific gates, probes only registered no-effect descriptors, measures actual local read-only Python call latency (p50/p95/p99, explicit n), and reports local source/PowerShell/project-config availability. The source-based benchmark does not perform host field commands and is not physical Bluetooth proof, independent actor authentication, a CI pass by itself, or a substitute for registered outcomes.

## Provenance for actual agent tool invocations

The existing private finding event producer is also the sole local source for `sas_agent_tool_navigator.py run` receipts. For recurring work, supply `run TOOL_ID --request PRIVATE_ADMISSION_JSON --finding-root PRIVATE_FINDINGS_ROOT`; the navigator invokes the existing replay admission engine before launching the registered executable. An exhausted, rejected or unavailable action stops before subprocess execution. The request's `action_id` must bind exactly to `tool.<REGISTERED_TOOL_ID>`; the adapter blocks a receipt for one command from being used to justify a different command. The stored `replay_admission_state` distinguishes an evaluated `ADMIT_READ_ONLY` from `NOT_REQUESTED_NO_INCIDENT_CONTEXT` for a validator run with no incident binding. `discover` and `describe` return machine-readable capability metadata but never execute or claim a host effect. The reviewed offline `run` adapter invokes exactly one allowlisted registered Python validator through `subprocess.run`, with no shell expansion or network. It captures the actual child exit status and SHA-256 hashes of the observed output, stores private output in `Findings/tool-output`, and ingests a `tool_invocation_v1` measurement in the original `sas-finding-event/v1` store.

The receipt distinguishes `LOCAL_CLI_PROCESS` (observed invocation origin) from `UNVERIFIED_LOCAL_PROCESS_CALLER` (identity not cryptographically authenticated); the current local Git HEAD is marked `LOCAL_GIT_HEAD_NOT_REMOTE_VERIFIED` until independent provider readback. The tool adapter never claims a physical Bluetooth endpoint, actual speaker playback, deployed status or authorization to change live device state. Failed commands must also produce receipts; a missing or failed event write leaves the result unproven, rather than claiming success.

Local agents can discover the native Windows command names without running them through this offline adapter. Field execution remains with the repository's verified CMD front door, checkout-freshness and profile/session authority, as well as the universal replay gate. Never treat the tool catalog as a replacement for actual capability/identity/authorization evidence. Tests: `python Tests/survey/test_sas_agent_tool_navigator.py`.

## Repository-wide attempt replay admission — read-only consumer

The existing `sas_finding_ingest.py` producer also admits synthetic/private incident attempt facts as **normal** `sas-finding-event/v1` events. The `finding.measurements` object may include `attempt_v1` (typed action, incident, preconditions SHA-256, outcome) or a later `precondition_v1` (typed incident and changed preconditions hash). No duplicate ledger is created. Full shapes, boundaries, workflow inheritance and consumer-facing statuses are in [the canonical repository-wide plan](plans/repository-wide-incident-continuity-20261209.plan.md).

To evaluate a *proposed* action, the agent constructs a private local `sas-attempt-admission-request/v1` JSON request after verifying the incident, action and material preconditions. From an admitted current source checkout it runs `python harness/api/sas_attempt_admission.py --request <private-request-file>`. The default event root is the exact same local `Findings` root as the producer; `--finding-root` supports an explicitly selected private test/evidence root. The consumer neither writes to the event store nor calls Git, Drive, a target or an OS repair command.

Only `ADMIT_READ_ONLY` exits 0. `BLOCK_REPLAY`, `BLOCK_OPERATOR_REJECTION`, `AWAITING_APPROVAL`, `HISTORY_UNAVAILABLE`, `HISTORY_UNRESOLVED`, `CHANGED_PRECONDITION_UNPROVEN`, `REQUIRES_OPERATOR_APPROVAL` and `EVIDENCE_INVALID` exit 2. Neither result makes a host mutation permissible: the selected product skill and actual approved launcher still own target identity, state, privileges, effect boundaries and rollback.

If a returning agent cannot find earlier attempts in `Findings/private`, it must recover the existing underlying private product receipt (e.g. Bluetooth, printer, Android or deployment evidence) and submit its already demonstrated outcome as one new event; it must not treat that absence as permission to repeat the action. `VERIFIED_NEW_INCIDENT` is reserved for a genuinely new incident proven outside the absence of events. A different fingerprint only reopens a failed action when a newer **recorded observed/validated** precondition event supplies evidence for that digest. The producer proof level is metadata, not independently authenticated hardware proof; verify provenance before allowing production changes.

Tests: `python Tests/survey/test_sas_attempt_admission.py` plus existing finding-ingestion and harness intake validations. A static pass does not prove that any real Windows local agent has produced or consumed the event, nor that the original Bluetooth speaker functions.

## Next integration slice

An event-producing adapter from a real source (assistant bridge, permitted
workstation capture, or operator workflow) must invoke the producer for each
new finding and persist the associated private source reference. A separate
operator-authorized connector adapter should write/update a private Drive
artifact and verify revision/readback. An optional repository agent can
turn a reviewed candidate into a bounded PR with validators. These are
independent, recoverable stages; unavailable providers leave local admission
untouched. Never retype the event into multiple ledgers.
