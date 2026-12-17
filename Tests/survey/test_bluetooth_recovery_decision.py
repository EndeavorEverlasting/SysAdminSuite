"""Portable regression proof: reconnect is not remove/rediscover/re-pair or audio acceptance."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api.sas_bluetooth_recovery_decision import SCHEMA, DecisionError, decide

REF = "a" * 64
WITNESS = "b" * 64
SCOPE = "c" * 64


def snapshot(**changes):
    s = dict(schema=SCHEMA, target_ref=REF, witness_ref=WITNESS, stage="INSPECT",
             pairing_saved="YES", transport_connected="NO", windows_advertisement="YES",
             target_identity_matched="YES", pairable="YES", audio_endpoint="NO",
             audio_output_selected="NO", audible_playback="NO", radio_healthy="YES",
             working_input_preserved="YES", association_fault_verified="NO", reconnect_attempts=0,
             authorization=dict(target_ref=REF, actions=["reconnect"], source="OPERATOR_EXPLICIT", scope_ref=SCOPE),
             last_action=None, last_effect="NONE", effect_readback_ref=None)
    s.update(changes)
    return s


class BluetoothDecisionTests(unittest.TestCase):
    def test_saved_disconnect_is_reconnect_not_remove(self):
        d = decide(snapshot()); self.assertEqual(d["next_action"], "RECONNECT_SAVED"); self.assertEqual(d["path"], "CONNECTION_RECOVERY")
        self.assertFalse(d["terminal"])

    def test_generic_failed_reconnect_not_unpair_grant(self):
        d = decide(snapshot(reconnect_attempts=3)); self.assertEqual(d["next_action"], "RECONNECT_SAVED")

    def test_verified_fault_requires_scoped_grant(self):
        d = decide(snapshot(reconnect_attempts=2, association_fault_verified="YES"))
        self.assertEqual(d["next_action"], "HOLD_AUTHORIZATION")
        self.assertEqual(d["requested_action"], "REMOVE_EXACT_ASSOCIATION")
        approved = snapshot(reconnect_attempts=2, association_fault_verified="YES")
        approved["authorization"]["actions"].append("remove")
        self.assertEqual(decide(approved)["next_action"], "REMOVE_EXACT_ASSOCIATION")

    def test_unknown_transport_must_be_observed_even_after_reconnect_exhaustion(self):
        s = snapshot(transport_connected="UNKNOWN", reconnect_attempts=4, association_fault_verified="YES")
        s["authorization"]["actions"].append("remove")
        d = decide(s)
        self.assertEqual(d["next_action"], "INSPECT_TRANSPORT")
        self.assertNotEqual(d["next_action"], "REMOVE_EXACT_ASSOCIATION")

    def test_removed_requires_new_advertisement_then_pair_grant(self):
        d = decide(snapshot(pairing_saved="NO", windows_advertisement="NO"))
        self.assertEqual(d["next_action"], "DISCOVER_EXACT_TARGET")
        d = decide(snapshot(pairing_saved="NO"))
        self.assertEqual(d["next_action"], "HOLD_AUTHORIZATION")
        self.assertEqual(d["requested_action"], "PAIR_EXACT_TARGET")
        s = snapshot(pairing_saved="NO")
        s["authorization"]["actions"].append("pair")
        self.assertEqual(decide(s)["next_action"], "PAIR_EXACT_TARGET")

    def test_android_visible_windows_missing_not_pair_success(self):
        self.assertEqual(decide(snapshot(windows_advertisement="NO"))["next_action"], "TRACE_WINDOWS_DISCOVERY")
        self.assertEqual(decide(snapshot(pairing_saved="NO", windows_advertisement="NO"))["next_action"], "DISCOVER_EXACT_TARGET")

    def test_connected_not_audio(self):
        self.assertEqual(decide(snapshot(transport_connected="YES"))["next_action"], "TRACE_AUDIO_ENDPOINT")
        self.assertEqual(decide(snapshot(transport_connected="YES", audio_endpoint="YES"))["next_action"], "HOLD_AUTHORIZATION")
        s = snapshot(transport_connected="YES", audio_endpoint="YES", audio_output_selected="YES")
        self.assertEqual(decide(s)["next_action"], "VERIFY_AUDIBLE_AUDIO")
        self.assertFalse(decide(s)["terminal"])
        s["audible_playback"] = "YES"
        self.assertEqual(decide(s)["next_action"], "REQUEST_INDEPENDENT_AUDIO_ACCEPTANCE")
        self.assertFalse(decide(s)["terminal"])

    def test_ambiguity_and_mouse_safety_hold(self):
        self.assertEqual(decide(snapshot(target_identity_matched="UNKNOWN"))["next_action"], "TRACE_TARGET")
        self.assertEqual(decide(snapshot(working_input_preserved="UNKNOWN"))["next_action"], "HOLD_OTHER_INPUT")
        self.assertEqual(decide(snapshot(radio_healthy="UNKNOWN"))["next_action"], "TRACE_RADIO")

    def test_confirmed_remove_not_replayed_when_association_still_present(self):
        s = snapshot(reconnect_attempts=2, association_fault_verified="YES",
                     last_action="REMOVE", last_effect="CONFIRMED", effect_readback_ref="d" * 64)
        s["authorization"]["actions"].append("remove")
        self.assertEqual(decide(s)["next_action"], "RECONCILE_ASSOCIATION_REMOVAL")

    def test_confirmed_pair_not_replayed_when_saved_state_is_absent(self):
        s = snapshot(pairing_saved="NO", last_action="PAIR", last_effect="CONFIRMED",
                     effect_readback_ref="d" * 64)
        s["authorization"]["actions"].append("pair")
        self.assertEqual(decide(s)["next_action"], "RECONCILE_PAIRING")

    def test_unknown_effect_never_replayed(self):
        d = decide(snapshot(last_action="RECONNECT", last_effect="UNKNOWN"))
        self.assertEqual(d["next_action"], "RECONCILE_LAST_EFFECT")
        self.assertEqual(d["effect_authority"], "NONE")

    def test_wrong_target_authorization_refused(self):
        s = snapshot(); s["authorization"]["target_ref"] = "f" * 64
        with self.assertRaises(DecisionError): decide(s)

    def test_no_authority_laundering(self):
        s = snapshot(); s["authorization"] = dict(target_ref=REF, source="NONE", actions=["remove"], scope_ref=SCOPE)
        with self.assertRaises(DecisionError): decide(s)
        s = snapshot(); s["authorization"]["scope_ref"] = ""
        with self.assertRaises(DecisionError): decide(s)

    def test_no_false_confirmation_or_raw_ids(self):
        s = snapshot(last_action="RECONNECT", last_effect="CONFIRMED")
        with self.assertRaises(DecisionError): decide(s)
        s = snapshot(); s["target_ref"] = "Bluetooth\\SINE-123"
        with self.assertRaises(DecisionError): decide(s)
        s = snapshot(); s["friendly_name"] = "Sine"
        with self.assertRaises(DecisionError): decide(s)

    def test_durable_source_receipt_matches_native_file(self):
        import hashlib
        source = ROOT / "harness/api/sas_bluetooth_recovery_decision.py"
        receipt = json.loads((ROOT / "harness/evals/bluetooth-two-path-source-certification-20261210.json").read_text(encoding="utf-8"))
        # The receipt binds the canonical LF Git blob, not Windows checkout EOLs.
        raw = source.read_bytes().replace(b"\r\n", b"\n")
        actual_blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.assertEqual(receipt["source"]["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(receipt["source"]["git_blob_sha1"], actual_blob)
        self.assertEqual(receipt["source"]["path"], "harness/api/sas_bluetooth_recovery_decision.py")
        self.assertEqual(receipt["host_impact"], "NONE")

    def test_cli_structured_and_fail_closed(self):
        p = subprocess.run([sys.executable, str(ROOT/"harness/api/sas_bluetooth_recovery_decision.py")],
                           input=json.dumps(snapshot()), text=True, capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["next_action"], "RECONNECT_SAVED")
        p = subprocess.run([sys.executable, str(ROOT/"harness/api/sas_bluetooth_recovery_decision.py")],
                           input="{}", text=True, capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["next_action"], "HOLD_INVALID_EVIDENCE")


if __name__ == "__main__": unittest.main()
