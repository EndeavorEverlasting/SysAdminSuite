# Canonical repository-wide incident continuity and replay admission

**Owner:** SysAdminSuite harness spine. **Tracking:** [#583](https://github.com/EndeavorEverlasting/SysAdminSuite/issues/583). **Regression consumers:** #580, #581, #582, #564 and the independent printer, dock, Android, workstation, deployment and CC-reader lanes.

## Parent acceptance — one repository, not one incident

A new local agent must not ask the operator to repeat a diagnosis, action or GUI search that the approved current private record already shows was completed, rejected, impossible, unsafe or exhausted. It must recover source evidence, retain the original goal, choose the first *new* unproven authorized gate, execute reachable work, and separately prove its functional/physical effect. A successful tool call, chat summary, issue comment or merged PR does not certify the host.

**Canonical routing:** `AGENTS.md` → `CODEBASE_MAP.md` → `harness/workflows/fresh-agent-intake.yaml` → selected product skill/route → existing evidence and command registries → same owner execution and independent proof. This plan extends those authorities; it never replaces them. Do not create a second finding database, scheduler or technician entrypoint.

## Source owners and protection boundary

| Existing authority | Responsibility |
| --- | --- |
| `AGENTS.md` and `CODEBASE_MAP.md` | Compact universal doctrine and demand-loaded ownership |
| `harness/workflows/fresh-agent-intake.yaml` | Mandatory agent intake, evidence recovery, continuation and proof gates |
| `harness/api/sas_finding_ingest.py` | Append-only local `sas-finding-event/v1` evidence, hash receipts and private/public split |
| `docs/SAS_FINDING_CONTINUITY.md` | Producer schema, privacy and readback; event identity is not a command |
| `harness/api/sas_attempt_admission.py` | Offline, read-only **consumer** of existing `Findings/private` events; deterministic replay decision |
| Product field skills, CMD front doors, command/outcome/artifact/validator registries | Actual domain authority, target/profiles and permitted action |
| Separate MoonWake P111 #985 | Cross-owner fresh-consumer projection only, no authority over Windows remediation |

Keep private incident, host, serial, USB, hardware-ID, profile and raw log evidence under the already configured local SAS Findings root. The Git repository contains generic code, plans and synthetic fixtures only. Never publish a real event, local path, personal identifier, device ID or source log in issues/PRs.

## End-to-end lifecycle (every SysAdminSuite workstream)

1. **Recover floor:** fetch fresh remote truth, preserve dirty work, locate canonical development/runtime path, establish requested parent goal, user corrections, explicit rejected routes and the current source-receipt set. Do not infer the operator's last action from memory.
2. **Recover source events:** inspect existing local `sas-finding-event/v1` private findings before proposing an action. Classify evidence separately as operator-reported, historical capture, observed runtime or validated. Absence of a private event is `HISTORY_UNAVAILABLE`, not proof that nothing was previously tried. If an existing private run receipt has not been ingested, use the existing `sas_finding_ingest.py` producer once and retain its stable opaque event ID.
3. **Normalize action history in place:** one finding may carry `finding.measurements.attempt_v1` with exact incident, action, precondition digest and outcome. Another may carry a later `precondition_v1` observation. These are fields in the **same private evidence store**, not a second tracker or writable diagnosis history.
4. **Gate the candidate:** before recommending/running a repeated command, call `sas_attempt_admission.py --request <private-request.json>` from an independently refreshed approved checkout. It reads local evidence only and prints a decision constant; exit 0 means `ADMIT_READ_ONLY` only. All other decisions exit 2. It never contacts a target, launches a repair, or grants authorization for mutation.
5. **Resolve the next gate:** deny same-precondition repeats after `EXHAUSTED`, `UNAVAILABLE`, `FAILED`, `SUCCEEDED`, `REJECTED` or `BLOCKED_BY_CHECKOUT`. `REJECTED` remains operator-protected even when conditions change. After a genuine changed precondition, require a later existing private state event whose proof level is observed/validated and matches the new digest before treating the old failed gate as eligible again. If source identity is unknown or evidence corrupt, stop and recover rather than invent another step.
6. **Execute existing domain workflow:** select the already-owned product route and launcher's freshness, network intent, privileges, backup, target identity and rollback gates. A permitted *read-only* action is not a green light for a mutating action. `REQUIRES_OPERATOR_APPROVAL` always defers to an independently established authority, including if a previous approval exists elsewhere.
7. **Observe and retain:** separately capture technical success, physical acceptance, protected baseline, reversibility, provenance, administrative completion, deployment and actual runtime. Ingest one new fact per meaningful observation. No automatic repeat because a downstream publication failed.
8. **Converge:** promote reusable patterns (not private observations) through issue → isolated branch → checks → review → authorized merge → exact main readback → separate local consumer certification. Continue after a green checkpoint until a real authority or host boundary.

## Versioned private finding shapes

A recorded attempt is an ordinary existing finding event with a measurement field:

```json
"attempt_v1": {
  "schema_version": "sas-attempt-evidence/v1",
  "incident_id": "synthetic.0001",
  "action_id": "read.diagnostic",
  "preconditions_sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "outcome": "EXHAUSTED"
}
```

Allowed outcomes are `EXHAUSTED`, `UNAVAILABLE`, `FAILED`, `SUCCEEDED`, `REJECTED`, `BLOCKED_BY_CHECKOUT`, `UNKNOWN`, `AWAITING_APPROVAL`. These classify *attempt history*, not the endpoint's physical state. Opaque IDs are stable per case; the precondition digest is SHA-256 of a canonical sorted JSON encoding of the **materially relevant preconditions only**, excluding observation time and unrelated devices. Do not invent or reuse a digest for a changed condition. Contradictions require additional events and source evidence, not deletion of older events.

A later observation uses:

```json
"precondition_v1": {
  "schema_version": "sas-precondition-evidence/v1",
  "incident_id": "synthetic.0001",
  "preconditions_sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
}
```

Such an event must already exist in the same private store, have a later timestamp than the previous attempt, have a matching incident and fingerprint, and carry `observed_runtime`/`locally_validated`/`integration_validated` proof classification. A claimed changed hash or chat assertion alone does not satisfy the automated gate. The proof level remains a *producer assertion* until independently verified; the admission script does not cryptographically authenticate hardware observations.

A request object must contain exactly `schema_version=sas-attempt-admission-request/v1`, `incident_id`, `action_id`, `preconditions_sha256`, `effect=READ_ONLY|MUTATION`, `history_policy=REQUIRE_PRIOR_EVIDENCE|VERIFIED_NEW_INCIDENT` and `changed_precondition_event_id` (nullable). Use `VERIFIED_NEW_INCIDENT` only after explicitly verifying that the incident really is new, never as a shortcut around lost receipts.

## Cross-domain synthetic canaries

- Bluetooth: `Add device` is current discovery, not saved pairing inventory; exhausted power cycles/UI menus cannot be reoffered; a working mouse, nearby OCS1-LAP-010 and unrelated AMD Code 28 do not prove Sine audio recovery.
- Dock: if prior collection failed because the canonical checkout was dirty, preserve it and select an authorized isolated checkout; do not reset, switch or stash private work.
- Printer: a previously verified mapped queue must not be mapped again without a new target state.
- Android: SDK/ADB acquisition or a failed prerequisite is not automatically reattempted on every agent restart.
- Payment reader: an exhausted numeric credential/UI gate is not rerun without newly proved conditions.
- Cybernet/AutoLogon: previously completed clinical-core packages retain their independent proof and AutoLogon remains last under eligible profile/organization authority.
- Universal: rejected actions stay blocked; changed conditions require newer evidence; unavailable evidence fails closed; private data never leaks through public results.

## Acceptance and evidence / outstanding real gates

Static suite: `python Tests/survey/test_sas_attempt_admission.py`; existing instruction factoring, capability, routing, finding and harness validators; Windows AI-layer/E2E where available. Test both ordinary and hostile evidence, redacted output, all domain cases, stale-change refusal and no target mutation. Tests here are **local synthetic policy proof**, not Windows live certification.

This implementation creates a repo-global **decision consumer**, not automatic capture of arbitrary conversations or device logs. An approved local agent/producer must use existing finding ingestion on actual host receipts; cross-chat replay requires that local evidence be available. Current Intel Bluetooth/Sine physical recovery remains #580, observer #564, domain semantics #581 and local replay consumer #582. No radio power/driver/pairing changes are authorized by this plan.

**Independent statuses:** `CANONICAL_ROUTED` / `SOURCE_RECOVERED` / `ATTEMPT_INGESTED` / `REPLAY_DECISION` / `ACTION_AUTHORIZED` / `ACTION_EXECUTED` / `HOST_ACCEPTED` / `REPO_TESTED` / `MERGED_MAIN` / `FRESH_CONSUMER_CERTIFIED`. Unknown is not pass.
