"""SineAudio recurrence: prevent repeated confirmation of already-failed sound."""
import sys
import unittest
import subprocess
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from harness.api.sas_bluetooth_silent_audio_route import SCHEMA, route


def case(**values):
    sha = 'a' * 64
    s = dict(schema='sas.bluetooth-recovery-decision/v1', target_ref=sha,
             witness_ref='b'*64, stage='AUDIO', pairing_saved='YES',
             transport_connected='YES', windows_advertisement='UNKNOWN',
             target_identity_matched='YES', pairable='UNKNOWN',
             audio_endpoint='YES', audio_output_selected='YES', audible_playback='NO',
             radio_healthy='YES', working_input_preserved='YES',
             association_fault_verified='NO', reconnect_attempts=0,
             authorization=dict(target_ref=sha, actions=[], source='NONE', scope_ref=''),
             last_action=None, last_effect='NONE', effect_readback_ref=None)
    s.update(values)
    return dict(schema=SCHEMA, snapshot=s, audio_trace='NOT_RUN', trace_receipt_ref=None)


class SilentAudioTests(unittest.TestCase):
    def test_silent_connected_routes_native_trace_not_repeat_sound(self):
        r = route(case())
        self.assertEqual(r['next_action'], 'CAPTURE_READONLY_AUDIO_PATH')
        self.assertFalse(r['host_mutation_authorized'])
        self.assertEqual(r['recover_entrypoint'], 'Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio')
        self.assertEqual(r['audible_witness_entrypoint'], 'Recover-BluetoothPeripheral.cmd -Action AcknowledgeAudibleWitness')
        self.assertEqual(r['operator_silence_means'], 'NOT_HEARD')

    def test_captured_trace_does_not_replay_capture(self):
        req = case()
        req.update(audio_trace='CAPTURED', trace_receipt_ref='f'*64)
        r = route(req)
        self.assertEqual(r['next_action'], 'CORRELATE_AUDIO_TRACE_AND_CHOOSE_CONTROLLED_EXPERIMENT')
        self.assertTrue(r['bypass_already_connected_restore'])
        self.assertEqual(r['next_recover_when_host_exhausted'], 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE')

    def test_failed_trace_gets_reconciliation_not_replay(self):
        req = case()
        req.update(audio_trace='FAILED')
        self.assertEqual(route(req)['next_action'], 'RECONCILE_AUDIO_TRACE_FAILURE')

    def test_unknown_audio_still_proves_audible_state(self):
        req = case(audible_playback='UNKNOWN')
        self.assertEqual(route(req)['next_action'], 'VERIFY_AUDIBLE_AUDIO')
        self.assertFalse(route(req)['adapted'])

    def test_radio_and_identity_gate_take_precedence(self):
        self.assertEqual(route(case(radio_healthy='UNKNOWN'))['next_action'], 'TRACE_RADIO')
        self.assertEqual(route(case(target_identity_matched='UNKNOWN'))['next_action'], 'TRACE_TARGET')

    def test_missing_endpoint_stays_canonical(self):
        self.assertEqual(route(case(audio_endpoint='NO'))['next_action'], 'TRACE_AUDIO_ENDPOINT')

    def test_no_unpair_grants_ever_added(self):
        self.assertEqual(route(case())['grant_required'], None)
        self.assertEqual(route(case())['effect_authority'], 'NONE')

    def test_invalid_witness_fails_closed(self):
        req = case();req.update(audio_trace='CAPTURED', trace_receipt_ref=None)
        with self.assertRaises(ValueError): route(req)

    def test_direct_cli_from_foreign_working_directory(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            completed = subprocess.run(
                [sys.executable, str(ROOT/'harness/api/sas_bluetooth_silent_audio_route.py')],
                input=json.dumps(case()), capture_output=True, text=True, cwd=temp, timeout=15)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(json.loads(completed.stdout)['next_action'], 'CAPTURE_READONLY_AUDIO_PATH')

    def test_unexpected_key_fails_closed(self):
        req = case();req['unpair_now'] = True
        with self.assertRaises(ValueError): route(req)


if __name__ == '__main__': unittest.main()
