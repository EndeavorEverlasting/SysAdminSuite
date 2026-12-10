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

## Invalid historical typed event recovery

The current producer now rejects malformed `finding.measurements.attempt_v1` or `precondition_v1` **before** writing any private event or hash receipt. The admission reader calls the same shared `harness/api/sas_attempt_types.py` validator for previously recorded events, including unrelated incidents. If a preexisting invalid typed event exists, the reader fails closed with `EVIDENCE_INVALID`. It must **not silently skip that event** or interpret a corrected new event as permission to ignore the old corrupt record.

An approved recovery must preserve the original event and receipt bytes and verified hashes in an operator-private recoverable archive, inspect the exact invalid typed field without publishing it, append a compliant corrected event with a distinct immutable event ID and explicit link to the archival receipt, and only then **with explicit operator authority** exclude the archived invalid event from the active reader's private event directory. Verify the archive and restored valid admission state before calling the recovery complete. Do not delete/overwrite the original, auto-quarantine on a parser failure, or claim that this repository branch performed any such local archival. Without the backup, approval, and current host evidence, status remains `LEGACY_TYPED_EVENT_REQUIRES_REVIEW`, not `PASS`.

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
