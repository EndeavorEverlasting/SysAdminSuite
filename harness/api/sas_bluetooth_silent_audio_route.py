"""Nonmutating adapter for *known* connected-but-silent Bluetooth playback.

Preserves the historical two-path decision engine and its immutable source
certification receipt. Only an already observed silent playback moves from
VERIFY_AUDIBLE_AUDIO to a fresh native read-only trace, never to unpair/reset.
"""
from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path

# Direct CLI execution from any working directory must still locate its canonical owner.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from harness.api.sas_bluetooth_recovery_decision import decide

SCHEMA = 'sas.bluetooth-silent-audio-route/v1'
TRACE_STATES = {'NOT_RUN', 'CAPTURED', 'FAILED'}
HEX = re.compile(r'^[0-9a-f]{64}$')


def route(request: Mapping) -> dict:
    if not isinstance(request, Mapping) or set(request) != {'schema', 'snapshot', 'audio_trace', 'trace_receipt_ref'}:
        raise ValueError('INVALID_SILENT_AUDIO_ROUTE_INPUT')
    if request['schema'] != SCHEMA or request['audio_trace'] not in TRACE_STATES:
        raise ValueError('INVALID_SILENT_AUDIO_STATE')
    ref = request['trace_receipt_ref']
    if (request['audio_trace'] == 'CAPTURED') != (isinstance(ref, str) and bool(HEX.fullmatch(ref))):
        raise ValueError('TRACE_RECEIPT_MUST_MATCH_CAPTURED_STATE')
    if request['audio_trace'] != 'CAPTURED' and ref is not None:
        raise ValueError('UNEXPECTED_TRACE_RECEIPT')
    decision = decide(request['snapshot'])
    # Preserve prior authoritative safety/approval/identity gates unchanged.
    if not (decision['next_action'] == 'VERIFY_AUDIBLE_AUDIO' and
            request['snapshot']['audible_playback'] == 'NO'):
        return dict(decision, adapter=SCHEMA, adapted=False)
    next_step = {'NOT_RUN': 'CAPTURE_READONLY_AUDIO_PATH',
                 'CAPTURED': 'CORRELATE_AUDIO_TRACE_AND_CHOOSE_CONTROLLED_EXPERIMENT',
                 'FAILED': 'RECONCILE_AUDIO_TRACE_FAILURE'}[request['audio_trace']]
    out = dict(decision, next_action=next_step, requested_action=next_step,
               path='AUDIO_PATH_DIAGNOSIS', adapter=SCHEMA, adapted=True,
               native_readonly_entrypoint='Recover-BluetoothPeripheral.cmd -Action InspectAudio',
               controlled_experiment_entrypoint='Recover-BluetoothPeripheral.cmd -Action KickSilentAudio',
               recover_entrypoint='Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio',
               physical_cycle_ack_entrypoint='Recover-BluetoothPeripheral.cmd -Action RecoverSilentAudio -AcknowledgePhysicalCycle',
               audible_witness_entrypoint='Recover-BluetoothPeripheral.cmd -Action AcknowledgeAudibleWitness',
               operator_silence_means='NOT_HEARD',
               physical_gate='PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE',
               reason='CONNECTED_SELECTED_BUT_SILENT_REQUIRES_AUDIO_PATH_EVIDENCE',
               proof='NEXT_GATE_ONLY', effect_authority='NONE', terminal=False,
               host_mutation_authorized=False)
    if request['audio_trace'] == 'CAPTURED':
        out['next_recover_when_host_exhausted'] = 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE'
        out['bypass_already_connected_restore'] = True
    return out


def main() -> int:
    try:
        print(json.dumps(route(json.load(sys.stdin)), sort_keys=True))
        return 0
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        print(json.dumps({'schema': SCHEMA, 'next_action': 'HOLD_INVALID_EVIDENCE',
                          'reason': str(exc), 'effect_authority': 'NONE'}, sort_keys=True))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
