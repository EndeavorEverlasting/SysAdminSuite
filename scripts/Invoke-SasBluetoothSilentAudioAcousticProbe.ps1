#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateRange(4, 60)][int]$Samples = 16,
    [ValidateRange(10, 200)][int]$DelayMs = 40,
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

$cs = Join-Path $PSScriptRoot 'SasBluetoothAudioAcousticProbe.cs'
$framework = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
$dll = Join-Path $destination ('SasBluetoothAudioAcousticProbe-' + [guid]::NewGuid().ToString('N') + '.dll')
$csc = & (Join-Path $framework 'csc.exe') @('/nologo', '/target:library', "/out:$dll", $cs) 2>&1
if ($LASTEXITCODE -ne 0) { throw ('ACOUSTIC_PROBE_COMPILE_FAILED: ' + ($csc -join ' ')) }
Add-Type -Path $dll
$probe = [SasBluetoothAudioAcousticProbe]::Probe($Samples, $DelayMs)

$receipt = [ordered]@{
    schema = $probe.Schema
    effect = $probe.Effect
    render_median = $probe.RenderMedian
    capture_median = $probe.CaptureMedian
    classification = $probe.Classification
    next_gate = $probe.NextGate
    error = $probe.Error
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
    silence_without_operator_reply = 'TREAT_AS_NOT_HEARD'
}
$file = Join-Path $destination ('silent-audio-acoustic-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $file -Encoding UTF8

$status = if ($probe.Error) { 'ACOUSTIC_PROBE_FAILED' } else { 'ACOUSTIC_PROBE_CAPTURED' }
[pscustomobject]@{
    Status = $status
    Evidence = $file
    Classification = $probe.Classification
    NextGate = $probe.NextGate
    RenderMedian = $probe.RenderMedian
    CaptureMedian = $probe.CaptureMedian
} | ConvertTo-Json -Compress
if ($probe.Error) { exit 1 }
exit 0
