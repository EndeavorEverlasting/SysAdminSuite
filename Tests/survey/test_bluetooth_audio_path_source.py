"""Portable static and native-compile guards for the read-only silent-audio observer."""
import json
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class AudioPathSourceTests(unittest.TestCase):
    def test_existing_entrypoint_owns_inspect_audio(self):
        source = (ROOT/'scripts/Invoke-BluetoothPeripheralRecovery.ps1').read_text(encoding='utf-8')
        self.assertIn("'InspectAudio'", source)
        self.assertIn('Get-SasBluetoothAudioPath.ps1', source)

    def test_audio_path_is_read_only_and_private(self):
        script = (ROOT/'scripts/Get-SasBluetoothAudioPath.ps1').read_text(encoding='utf-8')
        self.assertIn(r'SysAdminSuite\Evidence\Bluetooth', script)
        for evidence in ('Get-PnpDevice', 'Get-Service', 'Get-WinEvent', 'SasBluetoothAudioPath',
                         'PRIVATE_EVIDENCE_ROOT_REQUIRED', 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS',
                         'SAMPLE_ONLY_NOT_PHYSICAL_SOUND_PROOF', 'PARTIAL_EVIDENCE'):
            self.assertIn(evidence, script)
        for forbidden in ('Start-Service','Restart-Service','Disable-PnpDevice','Remove-PnpDevice',
                          'Set-Service','Remove-Item','Set-ItemProperty','Restart-Computer'):
            self.assertNotIn(forbidden, script)

    def test_empty_event_window_is_not_partial_coverage(self):
        # Host capture 2026-12-13: Get-WinEvent throws NoMatchingEventsFound for a quiet
        # window, which falsely downgraded a complete capture to PARTIAL_EVIDENCE.
        script = (ROOT/'scripts/Get-SasBluetoothAudioPath.ps1').read_text(encoding='utf-8')
        self.assertIn("-notlike 'NoMatchingEventsFound*'", script)

    def test_core_audio_is_read_only_render_roles(self):
        source = (ROOT/'scripts/SasBluetoothAudioPath.cs').read_text(encoding='utf-8')
        self.assertIn('GetDefaultAudioEndpoint(0, role', source)
        self.assertIn('GetPeakValue(out peak)', source)
        self.assertIn('GetState(out state)', source)
        self.assertIn('Marshal.FreeCoTaskMem(rawId)', source)
        for forbidden in ('.SetMasterVolume', '.SetMute(', '.SetDefaultAudio', 'SetEndpoint', 'BluetoothDevice.Unpair'):
            self.assertNotIn(forbidden, source)

    def test_route_admits_read_only_probe(self):
        contract = json.loads((ROOT/'harness/api/bluetooth-peripheral-incident-route.v1.json').read_text(encoding='utf-8'))
        probe = contract['silent_audio_inspection']
        self.assertEqual(probe['entrypoint'], 'Recover-BluetoothPeripheral.cmd -Action InspectAudio')
        self.assertEqual(probe['effect'], 'LOCAL_READ_ONLY')
        self.assertFalse(probe['requires_approval'])
        self.assertEqual(probe['physical_sound_proof'], 'INDEPENDENT_OPERATOR_WITNESS_REQUIRED')
        manifest = json.loads((ROOT/'harness/api/agent-routing-manifest.json').read_text(encoding='utf-8'))
        field = next(t for t in manifest['triggers'] if t['id'] == 'field-workflow-trigger')
        self.assertIn('Bluetooth connected but no sound', field['deterministic_task_signals'])
        self.assertIn('Bluetooth audio output silent', contract['signals'])
        self.assertEqual(probe['decision_adapter'], 'harness/api/sas_bluetooth_silent_audio_route.py')


POWERSHELL = shutil.which('powershell.exe') if os.name == 'nt' else shutil.which('pwsh')


@unittest.skipUnless(os.name == 'nt' and POWERSHELL, 'Native Windows PowerShell required')
class AudioPathNativeCompileTests(unittest.TestCase):
    def test_compile_core_audio_helper_and_parse_capture_script(self):
        helper = ROOT/'scripts/SasBluetoothAudioPath.cs'
        script = ROOT/'scripts/Get-SasBluetoothAudioPath.ps1'
        # Do not capture from a CI runner or require actual audio hardware.
        cmd = ("Add-Type -Path '" + str(helper).replace("'", "''") + "' -ErrorAction Stop; "
               "$null=$tokens=$errors=$null; "
               "[System.Management.Automation.Language.Parser]::ParseFile('" +
               str(script).replace("'", "''") +
               "', [ref]$tokens, [ref]$errors) | Out-Null; "
               "if($errors.Count -gt 0){ throw 'POWERSHELL_PARSE_FAILURE' }")
        done = subprocess.run([POWERSHELL, '-NoProfile', '-Command', cmd],
                              capture_output=True, text=True, timeout=45)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


if __name__ == '__main__':
    unittest.main()
