#!/usr/bin/env python3
"""Offline repository-wide attempt-history admission fixtures; no host probing."""
import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "harness/api/sas_attempt_admission.py"
spec = importlib.util.spec_from_file_location("sas_attempt_admission", SCRIPT)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)
H1, H2 = "a" * 64, "b" * 64


def request(action="scan.bluetooth", fingerprint=H1, effect="READ_ONLY", policy="REQUIRE_PRIOR_EVIDENCE", changed=None, incident="incident.0001"):
    return {"schema_version": engine.REQUEST_SCHEMA, "incident_id": incident, "action_id": action,
            "preconditions_sha256": fingerprint, "effect": effect, "history_policy": policy,
            "changed_precondition_event_id": changed}


def event(event_id, when, attempt=None, change=None, proof="observed_runtime"):
    measurements = {}
    if attempt:
        incident, action, fingerprint, outcome = attempt
        measurements["attempt_v1"] = {"schema_version": engine.ATTEMPT_SCHEMA, "incident_id": incident,
                                      "action_id": action, "preconditions_sha256": fingerprint, "outcome": outcome}
    if change:
        incident, fingerprint = change
        measurements["precondition_v1"] = {"schema_version": engine.STATE_SCHEMA, "incident_id": incident,
                                           "preconditions_sha256": fingerprint}
    return {"schema_version": "sas-finding-event/v1", "event_type": "FINDING_RECORDED",
            "event_id": event_id, "occurred_at": when, "proof_level": proof,
            "finding": {"summary": "Synthetic device incident", "measurements": measurements}, "_time": engine._timestamp(when)}


class AttemptAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.past = event("event.0001", "2026-12-09T21:00:00-05:00",
                          attempt=("incident.0001", "scan.bluetooth", H1, "EXHAUSTED"))
        self.current = event("event.0002", "2026-12-09T22:00:00-05:00",
                             change=("incident.0001", H2))

    def test_discovery_replay_blocked_after_exhausted_scan(self):
        self.assertEqual(engine.decide(request(), [self.past]), "BLOCK_REPLAY")
        self.assertEqual(engine.decide(request(action="power.cycle"), [event(
            "event.0003", "2026-12-09T21:00:00-05:00",
            attempt=("incident.0001", "power.cycle", H1, "FAILED"))]), "BLOCK_REPLAY")

    def test_new_device_and_new_action_do_not_inherit_unrelated_failed_step(self):
        self.assertEqual(engine.decide(request(action="trace.radio"), [self.past]), "ADMIT_READ_ONLY")
        self.assertEqual(engine.decide(request(incident="incident.0002"), [self.past]), "HISTORY_UNAVAILABLE")

    def test_rejected_action_stays_blocked_even_if_precondition_changes(self):
        banned = event("event.0003", "2026-12-09T21:00:00-05:00",
                       attempt=("incident.0001", "scan.bluetooth", H1, "REJECTED"))
        self.assertEqual(engine.decide(request(fingerprint=H2, changed="event.0002"), [banned, self.current]),
                         "BLOCK_OPERATOR_REJECTION")

    def test_changed_condition_needs_current_observed_receipt(self):
        self.assertEqual(engine.decide(request(fingerprint=H2), [self.past]), "CHANGED_PRECONDITION_UNPROVEN")
        self.assertEqual(engine.decide(request(fingerprint=H2, changed="event.0002"), [self.past, self.current]),
                         "ADMIT_READ_ONLY")
        reported = event("event.0002", "2026-12-09T22:00:00-05:00",
                         change=("incident.0001", H2), proof="operator_reported")
        self.assertEqual(engine.decide(request(fingerprint=H2, changed="event.0002"), [self.past, reported]),
                         "CHANGED_PRECONDITION_UNPROVEN")

    def test_old_or_incorrect_change_evidence_cannot_reopen_exhausted_action(self):
        prior = event("event.0004", "2026-12-09T20:00:00-05:00", change=("incident.0001", H2))
        self.assertEqual(engine.decide(request(fingerprint=H2, changed="event.0004"), [self.past, prior]),
                         "CHANGED_PRECONDITION_UNPROVEN")
        self.assertEqual(engine.decide(request(changed="event.0002"), [self.past, self.current]), "BLOCK_REPLAY")

    def test_mutation_not_authorized_by_finding_or_replay_gate(self):
        self.assertEqual(engine.decide(request(effect="MUTATION"), [self.current]), "REQUIRES_OPERATOR_APPROVAL")
        self.assertEqual(engine.decide(request(effect="MUTATION"), [self.past]), "BLOCK_REPLAY")
        self.assertEqual(engine.decide(request(policy="VERIFIED_NEW_INCIDENT", effect="MUTATION"), []),
                         "HISTORY_UNAVAILABLE")

    def test_missing_history_explicitly_unknown(self):
        self.assertEqual(engine.decide(request(), []), "HISTORY_UNAVAILABLE")
        self.assertEqual(engine.decide(request(policy="VERIFIED_NEW_INCIDENT"), []), "HISTORY_UNAVAILABLE")

    def test_unknown_prior_same_precondition_fails_closed(self):
        uncertain = event("event.0005", "2026-12-09T21:00:00-05:00",
                          attempt=("incident.0001", "scan.bluetooth", H1, "UNKNOWN"))
        self.assertEqual(engine.decide(request(), [uncertain]), "HISTORY_UNRESOLVED")

    def test_cli_reads_only_existing_private_findings_and_redacts_output(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            private = base / "Findings" / "private"
            private.mkdir(parents=True)
            attempt = dict(self.past)
            attempt.pop("_time")
            attempt["finding"]["details"] = "private-rig-identity-DO_NOT_ECHO"
            raw = (json.dumps(attempt, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
            (private / "event.0001.json").write_bytes(raw)
            receipts = base / "Findings" / "receipts"
            receipts.mkdir()
            (receipts / "event.0001.json").write_text(json.dumps({"event_sha256": hashlib.sha256(raw).hexdigest(), "private_evidence_state": "PERSISTED_LOCAL"}))
            req = base / "request.json"
            req.write_text(json.dumps(request()))
            result = subprocess.run([sys.executable, str(SCRIPT), "--request", str(req), "--finding-root",
                                     str(base / "Findings")], text=True, capture_output=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["decision"], "BLOCK_REPLAY")
            self.assertNotIn("private-rig", result.stdout + result.stderr)
            (private / "event.0001.json").write_text("{broken")
            rerun = subprocess.run([sys.executable, str(SCRIPT), "--request", str(req), "--finding-root",
                                    str(base / "Findings")], text=True, capture_output=True)
            self.assertEqual(rerun.returncode, 2)
            self.assertEqual(json.loads(rerun.stdout)["decision"], "EVIDENCE_INVALID")

    def test_real_findings_producer_to_replay_consumer_end_to_end(self):
        producer_path = ROOT / "harness/api/sas_finding_ingest.py"
        source_spec = importlib.util.spec_from_file_location("sas_finding_ingest", producer_path)
        producer = importlib.util.module_from_spec(source_spec)
        source_spec.loader.exec_module(producer)
        with tempfile.TemporaryDirectory() as folder:
            private_root = Path(folder) / "Findings"
            for fixture in (self.past, self.current):
                entry = {key: value for key, value in fixture.items() if key != "_time"}
                entry.update({"logical_subject_key": "fictional-workstation-01",
                              "evidence_ref": "private-evidence-reference",
                              "category": "workflow", "privacy": "private_operational"})
                receipt = producer.ingest(entry, private_root)
                self.assertEqual(receipt["private_evidence_state"], "PERSISTED_LOCAL")
                self.assertEqual(producer.ingest(entry, private_root)["admission_state"], "IDEMPOTENT_REPLAY")
            found = engine._events(private_root)
            self.assertEqual(len(found), 2)
            self.assertEqual(engine.decide(request(), found), "BLOCK_REPLAY")
            self.assertEqual(engine.decide(request(fingerprint=H2, changed="event.0002"), found), "ADMIT_READ_ONLY")

    def test_corrupt_existing_typed_record_fails_closed_with_verified_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "Findings"
            private = root / "private"
            receipts = root / "receipts"
            private.mkdir(parents=True)
            receipts.mkdir()
            bad = dict(self.past)
            bad.pop("_time")
            bad["finding"]["measurements"]["attempt_v1"] = {}
            raw = (json.dumps(bad, sort_keys=True, separators=(",", ":")) + "\n").encode()
            (private / "event.0001.json").write_bytes(raw)
            (receipts / "event.0001.json").write_text(json.dumps({
                "event_sha256": hashlib.sha256(raw).hexdigest(),
                "private_evidence_state": "PERSISTED_LOCAL"
            }))
            request_file = Path(directory) / "request.json"
            request_file.write_text(json.dumps(request()))
            call = subprocess.run([sys.executable, str(SCRIPT), "--request",
                                   str(request_file), "--finding-root", str(root)],
                                  capture_output=True, text=True)
            self.assertEqual(call.returncode, 2)
            self.assertEqual(json.loads(call.stdout)["decision"], "EVIDENCE_INVALID")
            self.assertNotIn("Traceback", call.stderr)
            self.assertTrue((private / "event.0001.json").exists(),
                            "historical invalid data must not be deleted silently")

    def test_deeply_nested_request_returns_constant_error(self):
        with tempfile.TemporaryDirectory() as directory:
            request_file = Path(directory) / "deep.json"
            request_file.write_text("[" * 1200 + "]" * 1200)
            call = subprocess.run([sys.executable, str(SCRIPT), "--request",
                                   str(request_file), "--finding-root", directory],
                                  capture_output=True, text=True)
            self.assertEqual(call.returncode, 2)
            self.assertEqual(json.loads(call.stdout)["decision"], "EVIDENCE_INVALID")
            self.assertNotIn("Traceback", call.stderr)

    def test_canonical_ci_covers_root_governance_and_shared_typed_validator(self):
        ci = (ROOT / ".github/workflows/sas-finding-continuity.yml").read_text()
        for expected in ("'AGENTS.md'", "'CODEBASE_MAP.md'",
                         "'harness/api/sas_attempt_types.py'"):
            self.assertIn(expected, ci)

    def test_all_incident_lanes_share_guard_not_bluetooth_only(self):
        cases = (("reader.0001", "attempt.pin"), ("printer.0001", "remap.queue"),
                 ("android.0001", "retry.sdk"), ("deploy.0001", "rerun.install"))
        for incident, action in cases:
            historical = event("event.0006", "2026-12-09T21:00:00-05:00",
                               attempt=(incident, action, H1, "UNAVAILABLE"))
            with self.subTest(incident=incident):
                self.assertEqual(engine.decide(request(incident=incident, action=action), [historical]),
                                 "BLOCK_REPLAY")

    def test_canonical_discovery_routes_exist(self):
        self.assertIn("sas_attempt_admission.py", (ROOT / "AGENTS.md").read_text())
        self.assertIn("sas_attempt_admission.py", (ROOT / "CODEBASE_MAP.md").read_text())
        self.assertIn("sas_attempt_admission.py", (ROOT / "harness/workflows/fresh-agent-intake.yaml").read_text())
        self.assertIn("sas_attempt_admission.py", (ROOT / "harness/workflows/operational-harness-maintenance.yaml").read_text())
        self.assertIn("sas_finding_ingest.py", (ROOT / "docs/plans/repository-wide-incident-continuity-20261209.plan.md").read_text())


if __name__ == "__main__":
    unittest.main()
