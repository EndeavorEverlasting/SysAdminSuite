#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()][string]$ExactFriendlySubstring = 'SineAudio',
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

$cs = Join-Path $PSScriptRoot 'SasBluetoothAudioDefaultFlip.cs'
$framework = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
$dll = Join-Path $destination ('SasBluetoothAudioDefaultFlip-' + [guid]::NewGuid().ToString('N') + '.dll')
$csc = & (Join-Path $framework 'csc.exe') @('/nologo', '/target:library', "/out:$dll", $cs) 2>&1
if ($LASTEXITCODE -ne 0) { throw ('SILENT_AUDIO_DEFAULT_FLIP_COMPILE_FAILED: ' + ($csc -join ' ')) }
Add-Type -Path $dll
$flip = [SasBluetoothAudioDefaultFlip]::FlipToAlternateThenBack($ExactFriendlySubstring)

$receipt = [ordered]@{
    schema = $flip.Schema
    effect = $flip.Effect
    status = $flip.Status
    target_name = $flip.TargetName
    alternate_name = $flip.AlternateName
    error = $flip.Error
    radio_reset = $false
    unpair = $false
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
}
$file = Join-Path $destination ('silent-audio-default-flip-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $file -Encoding UTF8

$status = if ($flip.Status -eq 'FLIPPED_AND_RESTORED') { 'DEFAULT_FLIP_COMPLETED_AWAITING_AUDIBLE_WITNESS' } else { 'DEFAULT_FLIP_FAILED' }
[pscustomobject]@{ Status = $status; Evidence = $file; Effect = $flip.Effect; FlipStatus = $flip.Status } | ConvertTo-Json -Compress
if ($flip.Status -ne 'FLIPPED_AND_RESTORED') { exit 1 }
exit 0
