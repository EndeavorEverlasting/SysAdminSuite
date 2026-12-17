"""Synthetic regression fixtures; no Windows or Bluetooth effects."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api.sas_bluetooth_watchdog_coverage import evaluate, RECEIPT

COMMIT = "a" * 40
TARGET = "Synthetic speaker"
NOW = datetime(2026, 12, 16, 20, 0, tzinfo=timezone.utc)


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write(self, path="silent-audio-last-check.json", age=0, commit=COMMIT,
              outcome="NO_ACTION", target=TARGET):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(dict(schema=RECEIPT, target=target,
                     heartbeat_utc=(NOW - timedelta(seconds=age)).isoformat(),
                     runtime_commit=commit, outcome=outcome)), encoding="utf-8-sig")
        return p

    def read(self):
        return evaluate(self.root, commit=COMMIT, target=TARGET, now=NOW)

    def test_missing(self):
        self.assertEqual(self.read()["status"], "NO_HEARTBEAT")

    def test_fresh_never_claims_function(self):
        self.write()
        result = self.read()
        self.assertEqual(result["status"], "RECENT_CYCLE_OBSERVED")
        for field in ("task_state", "physical_audio", "mouse_protection"):
            self.assertEqual(result[field], "NOT_OBSERVED")
        self.assertEqual(result["effect_authority"], "NONE")

    def test_stale(self):
        self.write(age=361)
        self.assertEqual(self.read()["status"], "HEARTBEAT_STALE")

    def test_wrong_source(self):
        self.write(commit="b" * 40)
        self.assertEqual(self.read()["status"], "WRONG_RUNTIME_COMMIT")

    def test_latest_action_not_rolling_idle(self):
        self.write(age=900)
        self.write("silent-audio-action/silent-audio-receipt.json", age=20,
                   outcome="RECONNECTED_ENDPOINT_ACTIVE_ACOUSTIC_UNVERIFIED")
        result = self.read()
        self.assertEqual(result["status"], "RECENT_CYCLE_OBSERVED")
        self.assertEqual(result["last_outcome"], "RECONNECTED_ENDPOINT_ACTIVE_ACOUSTIC_UNVERIFIED")

    def test_latest_wrong_commit_not_hidden(self):
        self.write(age=90)
        self.write("silent-audio-action/silent-audio-receipt.json", commit="b" * 40)
        self.assertEqual(self.read()["status"], "WRONG_RUNTIME_COMMIT")

    def test_newer_corruption_not_hidden(self):
        p = self.write(age=90)
        os.utime(p, (1, 1))
        bad = self.root / "silent-audio-action" / "silent-audio-receipt.json"
        bad.parent.mkdir()
        bad.write_text("{", encoding="utf-8")
        self.assertEqual(self.read()["status"], "HEARTBEAT_UNREADABLE")

    def test_other_target_cannot_certify(self):
        self.write(target="Another speaker")
        self.assertEqual(self.read()["status"], "NO_HEARTBEAT")

    def test_same_timestamp_conflict(self):
        self.write()
        self.write("silent-audio-action/silent-audio-receipt.json", commit="b" * 40)
        self.assertEqual(self.read()["status"], "HEARTBEAT_AMBIGUOUS")

    def test_future_is_invalid(self):
        self.write(age=-1)
        self.assertEqual(self.read()["status"], "HEARTBEAT_UNREADABLE")

    def test_cli_missing_exit_nonzero(self):
        p = subprocess.run([sys.executable, str(ROOT / "harness/api/sas_bluetooth_watchdog_coverage.py"),
                            "--evidence-root", str(self.root), "--expected-commit", COMMIT, "--expected-target", TARGET],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["status"], "NO_HEARTBEAT")

    def test_invalid_expected_commit(self):
        with self.assertRaises(ValueError):
            evaluate(self.root, commit="main", target=TARGET, now=NOW)


if __name__ == "__main__":
    unittest.main()
