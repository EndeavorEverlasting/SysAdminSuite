"""Offline source and harmless native policy tests for per-user Bluetooth auto reconnect."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "scripts" / "SasBluetoothAutoReconnect.psm1"


class SourceAdmission(unittest.TestCase):
    def setUp(self):
        self.module = MODULE.read_text(encoding="utf-8")
        self.cli = (ROOT / "scripts/SasBluetooth.ps1").read_text(encoding="utf-8")
        self.bundler = (ROOT / "scripts/Prepare-BluetoothPeripheralBundle.ps1").read_text(encoding="utf-8")
        self.runtime = (ROOT / "scripts/SasBluetoothRuntime.psm1").read_text(encoding="utf-8")

    def test_existing_technician_entrypoint_owns_commands(self):
        for command in ("auto-once", "auto-watch", "auto-install", "auto-remove", "auto-status"):
            with self.subTest(command=command):
                self.assertIn("'" + command + "'", self.cli)
        self.assertIn("Invoke-SasBluetoothAutoReconnect", self.cli)
        self.assertIn("SasBluetooth.cmd", (ROOT / "docs/field/BLUETOOTH-PERIPHERAL-RECOVERY.md").read_text(encoding="utf-8"))

    def test_automatic_repair_excludes_destructive_escalations(self):
        for forbidden in ("RestartAdapter", "ReenumerateAdapter", "pnputil", "Remove-PnpDevice",
                          "Remove-ItemProperty", "Set-Service", "PairSaved", "Start-Service"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, self.module)
        self.assertIn("AUTOMATIC_PAIRING_FORBIDDEN", self.module)
        self.assertIn("Invoke-SasBluetoothSavedDevice", self.module)

    def test_fault_eligibility_and_debounce(self):
        for required in ("$Endpoint.Paired -eq $true", "$Endpoint.Present -eq $true",
                         "$Endpoint.Connected -eq $false", "ConsecutiveSamples -lt 2",
                         "NEEDS_SECOND_OBSERVATION", "HOST_SERVICE_NEEDS_EXPLICIT_REPAIR"):
            with self.subTest(required=required):
                self.assertIn(required, self.module)

    def test_bounded_retries_survive_monitor_restart(self):
        for required in ("attempts-", "Get-SasBluetoothAutoRecentAttempts",
                         "HOURLY_RETRY_BUDGET_EXHAUSTED", "COOLDOWN_ACTIVE",
                         "Write-SasBluetoothAutoRecord", "TotalSeconds -lt 300"):
            with self.subTest(required=required):
                self.assertTrue(
                    required in self.module or
                    (required == "TotalSeconds -lt 300" and "SecondsSinceLastAttempt -lt 300" in self.module)
                )

    def test_native_attempt_has_preaction_reservation_and_final_eligibility_guard(self):
        self.assertLess(
            self.module.index("Write-SasBluetoothAutoRecord $EvidenceRoot $reservation"),
            self.module.index("Invoke-SasBluetoothSavedDevice $device"),
        )
        self.assertIn("Invoke-SasBluetoothAutoGuardedReconnect $target", self.module)
        self.assertIn("ATTEMPT_RESERVED", self.module)
        self.assertIn("ATTEMPT_RESULT", self.module)
        self.assertIn("AUTO_ATTEMPT_JOURNAL_READBACK_FAILED", self.module)

    def test_user_session_and_task_ownership(self):
        for required in ("INTERACTIVE_USER_PROFILE_REQUIRED", "INTERACTIVE_USER_REQUIRED_NO_SYSTEM_TASK",
                         "New-ScheduledTaskTrigger -AtLogOn", "New-ScheduledTaskPrincipal",
                         "-RunLevel Limited", "-MultipleInstances IgnoreNew",
                         "Test-SasBluetoothAutoTaskOwnership", "EXISTING_BLUETOOTH_GUARD_REQUIRES_RECONCILIATION",
                         "Unregister-ScheduledTask"):
            with self.subTest(required=required):
                self.assertIn(required, self.module)

    def test_sealed_release_required_without_overwriting_older_bundle_formats(self):
        self.assertIn("AUTO_INSTALL_REQUIRES_APPROVED_SEALED_BUNDLE", self.module)
        self.assertIn("Test-SasBluetoothBundle", self.module)
        self.assertIn("SasBluetoothAutoReconnect.psm1", self.bundler)
        self.assertIn("sas-bluetooth-bundle/v3", self.bundler)
        for schema in ("sas-bluetooth-bundle/v1", "sas-bluetooth-bundle/v2", "sas-bluetooth-bundle/v3"):
            self.assertIn(schema, self.runtime)

    def test_powershell_module_not_truncated_or_splice_duplicated(self):
        # Prevent faulty source replacement from splicing an entire file
        # at PowerShell regex "$" followed by a quote.
        import re
        functions = re.findall(r"^function ([A-Za-z][A-Za-z0-9-]*)", self.module, re.MULTILINE)
        self.assertEqual(len(functions), len(set(functions)), "duplicate module functions")
        self.assertEqual(self.module.count("Export-ModuleMember"), 1)
        self.assertIn("System32\\WindowsPowerShell\\v1.0\\powershell.exe", self.module)
        self.assertIn("$Task.Principal.LogonType -ne 'Interactive'", self.module)
        self.assertIn("return ($seconds -ge 10 -and $seconds -le 3600)", self.module)
        self.assertIn("function Invoke-SasBluetoothAutoTask", self.module)
        self.assertNotIn("powershell\\.exe\n}", self.module)

    def test_non_deletion_archive_precedes_task_removal(self):
        self.assertIn("Export-ScheduledTask", self.module)
        self.assertIn("TASK_ARCHIVE_READBACK_FAILED_NO_REMOVAL", self.module)
        self.assertIn("Unregister-ScheduledTask", self.module)
        self.assertLess(self.module.index("Export-ScheduledTask"), self.module.index("Unregister-ScheduledTask"))

    def test_continuous_watch_records_non_actionable_endpoint_states(self):
        for status in ("SAVED_ENDPOINT_NOT_OBSERVED", "OBSERVATION_ID_MISMATCH",
                       "PAIRING_NOT_OBSERVED", "CONNECTED_FUNCTION_UNVERIFIED",
                       "ENDPOINT_NOT_PRESENT", "CONNECTION_UNKNOWN",
                       "NEEDS_SECOND_OBSERVATION"):
            self.assertIn(status, self.module)
        self.assertIn("sas-bluetooth-auto-cycle/v1", self.module)
        self.assertIn("Get-SasBluetoothAutoHeartbeat", self.module)
        self.assertIn("WATCH_HEARTBEAT_STALE", self.module)
        self.assertIn("NO_WATCH_HEARTBEAT", self.module)
        self.assertIn("AUTO_ONCE_INCOMPLETE", self.module)

    def test_no_implicit_task_install_or_hidden_driver_mutation(self):
        self.assertIn("if ($Command -in 'auto-install','auto-remove','auto-status')", self.module)
        self.assertIn("DriverReset=$false", self.module)
        self.assertIn("PhysicalAcceptance='UNKNOWN'", self.module)
        self.assertIn("ServicePolicyChanged=$false", self.module)


@unittest.skipUnless(os.name == "nt", "Native Windows PowerShell 5.1 proof requires Windows")
class WindowsPowerShellPolicy(unittest.TestCase):
    def test_watch_heartbeat_distinguishes_missing_fresh_stale_and_corrupt(self):
        script = r"""
param([string]$ModulePath)
Import-Module -Name $ModulePath -Force -ErrorAction Stop
$root = Join-Path $env:TEMP ('sas-bt-cycle-fixture-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
try {
    $now = [datetime]::UtcNow
    $missing = (Get-SasBluetoothAutoHeartbeat $root $now).Status
    $path = Join-Path $root ('cycles-' + $now.ToString('yyyyMMdd') + '.jsonl')
    $record = [ordered]@{
        Schema='sas-bluetooth-auto-cycle/v1';TimestampUtc=$now.ToString('o')
        Mode='auto-watch';IntervalSeconds=30;Health='MONITORING'
        Results=@();PhysicalAcceptance='UNKNOWN'
    }
    $record | ConvertTo-Json -Compress | Set-Content -LiteralPath $path -Encoding UTF8
    $fresh = (Get-SasBluetoothAutoHeartbeat $root $now).Status
    $stale = (Get-SasBluetoothAutoHeartbeat $root $now.AddSeconds(61)).Status
    'invalid JSON' | Add-Content -LiteralPath $path -Encoding UTF8
    $corrupt = (Get-SasBluetoothAutoHeartbeat $root $now).Status
    @($missing,$fresh,$stale,$corrupt) | ConvertTo-Json -Compress
} finally {
    Remove-Item -LiteralPath $root -Force -Recurse -ErrorAction SilentlyContinue
}
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "& { " + script + " } -ModulePath '" + str(MODULE).replace("'", "''") + "'"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual(["NO_WATCH_HEARTBEAT", "RECENT_WATCH_CYCLE_OBSERVED",
                          "WATCH_HEARTBEAT_STALE", "WATCH_HEARTBEAT_UNREADABLE"],
                         json.loads(result.stdout))

    def test_final_observation_blocks_unknown_and_renamed_endpoint(self):
        script = r"""
param([string]$ModulePath)
Import-Module -Name $ModulePath -Force -ErrorAction Stop
$id = 'BTHLE\DEV_EXACT_SAVED'
$global:attempts = 0
$global:current = [pscustomobject]@{DeviceId=$id;Paired=$true;Present=$true;Connected=$null}
$observe = {param($target) $global:current}
$reconnect = {param($target) $global:attempts++; 'NATIVE_CALLED'}
$unknown = Invoke-SasBluetoothAutoGuardedReconnect $id $observe $reconnect
$global:current.Connected = $false
$eligible = Invoke-SasBluetoothAutoGuardedReconnect $id $observe $reconnect
$global:current.DeviceId = 'BTHLE\DIFFERENT'
$wrong = Invoke-SasBluetoothAutoGuardedReconnect $id $observe $reconnect
$global:current.DeviceId = $id
$global:current.Connected = $true
$already = Invoke-SasBluetoothAutoGuardedReconnect $id $observe $reconnect
@($unknown, $eligible, $wrong, $already, $global:attempts) | ConvertTo-Json -Compress
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "& { " + script + " } -ModulePath '" + str(MODULE).replace("'", "''") + "'"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual(
            ["RECHECK_NOT_ELIGIBLE", "NATIVE_CALLED", "RECHECK_NOT_ELIGIBLE", "RECHECK_NOT_ELIGIBLE", 1],
            json.loads(result.stdout),
        )

    def test_reservation_is_counted_once_and_readonly_journal_blocks_writes(self):
        script = r"""
param([string]$ModulePath)
Import-Module -Name $ModulePath -Force -ErrorAction Stop
$root = Join-Path $env:TEMP ('sas-bt-autoreconnect-fixture-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
try {
    $now = [datetime]::UtcNow
    $record = [pscustomobject]@{
        Schema='sas-bluetooth-auto-attempt/v1';RecordType='ATTEMPT_RESERVED'
        DeviceId='EXACT_SYNTHETIC_ENDPOINT';TimestampUtc=$now.ToString('o')
    }
    Write-SasBluetoothAutoRecord $root $record
    $countBefore = @(Get-SasBluetoothAutoRecentAttempts $root $record.DeviceId ([datetime]::UtcNow)).Count
    $record.RecordType = 'ATTEMPT_RESULT'
    Write-SasBluetoothAutoRecord $root $record
    $countAfter = @(Get-SasBluetoothAutoRecentAttempts $root $record.DeviceId ([datetime]::UtcNow)).Count
    $path = Join-Path $root ('attempts-' + [datetime]::UtcNow.ToString('yyyyMMdd') + '.jsonl')
    $file = Get-Item -LiteralPath $path -ErrorAction Stop
    $file.IsReadOnly = $true
    $blocked = $false
    try { Write-SasBluetoothAutoRecord $root $record } catch { $blocked = $true }
    $file.IsReadOnly = $false
    @($countBefore, $countAfter, $blocked) | ConvertTo-Json -Compress
} finally {
    Remove-Item -LiteralPath $root -Force -Recurse -ErrorAction SilentlyContinue
}
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "& { " + script + " } -ModulePath '" + str(MODULE).replace("'", "''") + "'"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual([1, 1, True], json.loads(result.stdout))

    def test_native_task_ownership_rejects_foreign_or_modified_actions(self):
        script = r"""
param([string]$ModulePath)
Import-Module -Name $ModulePath -Force -ErrorAction Stop
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$source = 'C:\Trusted\SasBluetooth.ps1'
$args = '-NoLogo -NoProfile -Mta -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $source + '" auto-watch -IntervalSeconds 30'
$task = [pscustomobject]@{
    Actions = @([pscustomobject]@{ Execute=$exe; Arguments=$args })
    Principal = [pscustomobject]@{UserId=$id.User.Value; RunLevel='Limited'; LogonType='Interactive'}
}
$valid = Test-SasBluetoothAutoTaskOwnership $task $source
$task.Actions[0].Arguments = $args + ' ; Invoke-ForeignCommand'
$extra = Test-SasBluetoothAutoTaskOwnership $task $source
$task.Actions[0].Arguments = $args
$task.Actions[0].Execute = 'C:\Untrusted\powershell.exe'
$foreignExe = Test-SasBluetoothAutoTaskOwnership $task $source
$task.Actions[0].Execute = $exe
$task.Principal.UserId = 'S-1-5-21-0-0-0-999999'
$foreignUser = Test-SasBluetoothAutoTaskOwnership $task $source
$task.Principal.UserId = $id.User.Value
$task.Actions[0].Arguments = $args.Replace('30','9999')
$invalidInterval = Test-SasBluetoothAutoTaskOwnership $task $source
@($valid,$extra,$foreignExe,$foreignUser,$invalidInterval) | ConvertTo-Json -Compress
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "& { " + script + " } -ModulePath '" + str(MODULE).replace("'", "''") + "'"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual([True, False, False, False, False], json.loads(result.stdout))

    def test_real_module_executes_negative_and_positive_policy_cases(self):
        script = r"""
param([string]$ModulePath)
Import-Module -Name $ModulePath -Force -ErrorAction Stop
$id = 'BTHLE\DEV_EXACT_SAVED'
$base = [pscustomobject]@{ DeviceId=$id;Paired=$true;Present=$true;Connected=$false }
$missing = [pscustomobject]@{ DeviceId='OTHER';Paired=$true;Present=$true;Connected=$false }
$off = [pscustomobject]@{ DeviceId=$id;Paired=$true;Present=$false;Connected=$false }
$unpaired = [pscustomobject]@{ DeviceId=$id;Paired=$false;Present=$true;Connected=$false }
$unknown = [pscustomobject]@{ DeviceId=$id;Paired=$true;Present=$true;Connected=$null }
$connected = [pscustomobject]@{ DeviceId=$id;Paired=$true;Present=$true;Connected=$true }
@(
    (Get-SasBluetoothAutoDisposition $base $id 1 0 9999),
    (Get-SasBluetoothAutoDisposition $base $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $base $id 2 2 9999),
    (Get-SasBluetoothAutoDisposition $base $id 2 1 120),
    (Get-SasBluetoothAutoDisposition $missing $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $off $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $unpaired $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $unknown $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $connected $id 2 0 9999),
    (Get-SasBluetoothAutoDisposition $null $id 2 0 9999)
) | ConvertTo-Json -Compress
"""
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "& { " + script + " } -ModulePath '" + str(MODULE).replace("'", "''") + "'"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(0, result.returncode, result.stderr + result.stdout)
        self.assertEqual([
            "NEEDS_SECOND_OBSERVATION", "RECONNECT", "HOURLY_RETRY_BUDGET_EXHAUSTED",
            "COOLDOWN_ACTIVE", "NOT_ELIGIBLE", "NOT_ELIGIBLE", "NOT_ELIGIBLE",
            "NOT_ELIGIBLE", "NOT_ELIGIBLE", "NOT_ELIGIBLE"
        ], json.loads(result.stdout))


if __name__ == "__main__":
    unittest.main()
