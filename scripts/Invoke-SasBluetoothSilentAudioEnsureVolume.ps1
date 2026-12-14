#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateRange(0.1, 1.0)][float]$MinimumScalar = 0.85,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA "SysAdminSuite\Evidence\Bluetooth")
)
$ErrorActionPreference = "Stop"
$privateRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA "SysAdminSuite\Evidence\Bluetooth")).TrimEnd("\")
$destination = [IO.Path]::GetFullPath($OutputRoot).TrimEnd("\")
if (-not ($destination.Equals($privateRoot, [StringComparison]::OrdinalIgnoreCase) -or $destination.StartsWith(($privateRoot + "\"), [StringComparison]::OrdinalIgnoreCase))) {
    throw "PRIVATE_EVIDENCE_ROOT_REQUIRED"
}
if (-not (Test-Path -LiteralPath $destination)) { $null = New-Item -ItemType Directory -Path $destination -Force }
$cs = Join-Path $PSScriptRoot "SasBluetoothAudioEnsureVolume.cs"
$framework = Join-Path $env:SystemRoot "Microsoft.NET\Framework64\v4.0.30319"
$dll = Join-Path $destination ("SasBluetoothAudioEnsureVolume-" + [guid]::NewGuid().ToString("N") + ".dll")
$csc = & (Join-Path $framework "csc.exe") @("/nologo","/target:library","/out:$dll",$cs) 2>&1
if ($LASTEXITCODE -ne 0) { throw ("ENSURE_VOLUME_COMPILE_FAILED: " + ($csc -join " ")) }
Add-Type -Path $dll
$r = [SasBluetoothAudioEnsureVolume]::Ensure($MinimumScalar)
$receipt = [ordered]@{
  schema=$r.Schema; effect=$r.Effect; before_mute=$r.BeforeMute; before_scalar=$r.BeforeScalar
  after_mute=$r.AfterMute; after_scalar=$r.AfterScalar; changed=$r.Changed; error=$r.Error
  radio_reset=$false; unpair=$false; audible_playback="UNVERIFIED_REQUIRES_OPERATOR_WITNESS"
}
$file = Join-Path $destination ("silent-audio-ensure-volume-" + [guid]::NewGuid().ToString("N") + ".json")
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $file -Encoding UTF8
$status = if ($r.Error) { "ENSURE_VOLUME_FAILED" } else { "ENSURE_VOLUME_COMPLETED_AWAITING_AUDIBLE_WITNESS" }
[pscustomobject]@{Status=$status;Evidence=$file;Effect=$r.Effect;Changed=$r.Changed;AfterScalar=$r.AfterScalar} | ConvertTo-Json -Compress
if ($r.Error) { exit 1 }
exit 0
