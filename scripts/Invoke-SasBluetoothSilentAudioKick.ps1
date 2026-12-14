#Requires -Version 5.1
[CmdletBinding()]
param(
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')
)
$ErrorActionPreference = 'Stop'
$privateRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')).TrimEnd('\')
$destination = [IO.Path]::GetFullPath($OutputRoot).TrimEnd('\')
if (-not ($destination.Equals($privateRoot, [StringComparison]::OrdinalIgnoreCase) -or
          $destination.StartsWith(($privateRoot + '\'), [StringComparison]::OrdinalIgnoreCase))) {
    throw 'PRIVATE_EVIDENCE_ROOT_REQUIRED'
}
if (-not (Test-Path -LiteralPath $destination)) {
    $null = New-Item -ItemType Directory -Path $destination -Force
}

$cs = Join-Path $PSScriptRoot 'SasBluetoothAudioKick.cs'
$framework = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
$dll = Join-Path $destination ('SasBluetoothAudioKick-' + [guid]::NewGuid().ToString('N') + '.dll')
$csc = & (Join-Path $framework 'csc.exe') @('/nologo', '/target:library', "/out:$dll", $cs) 2>&1
if ($LASTEXITCODE -ne 0) {
    throw ('SILENT_AUDIO_KICK_COMPILE_FAILED: ' + ($csc -join ' '))
}
Add-Type -Path $dll
$kick = [SasBluetoothAudioKick]::KickDefaultConsoleRender()

$beforeMeter = $null
$afterMeter = $null
$meterError = $null
try {
    $pathCs = Join-Path $PSScriptRoot 'SasBluetoothAudioPath.cs'
    if (Test-Path -LiteralPath $pathCs) {
        $meterDll = Join-Path $destination ('SasBluetoothAudioPath-' + [guid]::NewGuid().ToString('N') + '.dll')
        $null = & (Join-Path $framework 'csc.exe') @('/nologo', '/target:library', "/out:$meterDll", $pathCs) 2>&1
        if ($LASTEXITCODE -eq 0) {
            if (-not ('SasBluetoothAudioPath' -as [type])) { Add-Type -Path $meterDll }
            $afterMeter = @([SasBluetoothAudioPath]::Capture())
        }
    }
} catch {
    $meterError = $_.Exception.Message
}

$receipt = [ordered]@{
    schema = 'sas.bluetooth.silent-audio-kick-receipt/v1'
    effect = $kick.Effect
    initialize_hr = $kick.InitializeHr
    started_stopped = $kick.StartedStopped
    endpoint_state = $kick.EndpointState
    endpoint_id_present = -not [string]::IsNullOrWhiteSpace($kick.EndpointId)
    kick_error = $kick.Error
    meter_error = $meterError
    after_meter_roles = @($afterMeter | ForEach-Object {
        [ordered]@{
            Role = $_.Role
            State = $_.State
            Peak = $_.Peak
            Error = $_.Error
        }
    })
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
    radio_reset = $false
    unpair = $false
}
$file = Join-Path $destination ('silent-audio-kick-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding UTF8

$status = if ($kick.Error) { 'KICK_FAILED' } elseif (-not $kick.StartedStopped) { 'KICK_PARTIAL' } else { 'KICK_COMPLETED_AWAITING_AUDIBLE_WITNESS' }
[pscustomobject]@{
    Status = $status
    Evidence = $file
    Effect = $kick.Effect
    InitializeHr = $kick.InitializeHr
    StartedStopped = $kick.StartedStopped
} | ConvertTo-Json -Compress
if ($kick.Error) { exit 1 }
exit 0
