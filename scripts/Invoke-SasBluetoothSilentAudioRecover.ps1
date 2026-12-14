#Requires -Version 5.1
<#
.SYNOPSIS
  Deterministic connected-but-silent recovery ladder for Bluetooth render endpoints.

.DESCRIPTION
  Association-preserving only: ensure volume -> IAudioClient kick -> default flip
  renegotiate -> MEDIA pnputil restart -> acoustic probe.
  Does not unpair, reset the radio, or interrupt mouse/keyboard fallbacks.
  Operator silence is treated as not-heard. Physical speaker power/mode cycle is
  emitted when the host is rendering but acoustics remain silent.
#>
[CmdletBinding()]
param(
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth'),
    [ValidateRange(0.1, 1.0)][float]$MinimumScalar = 0.85,
    [switch]$AcknowledgePhysicalCycle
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

$steps = New-Object System.Collections.Generic.List[object]

# Operator-attested physical speaker power/mode cycle clears the fail-closed gate.
if ($AcknowledgePhysicalCycle) {
    $cycleReceipt = [ordered]@{
        schema = 'sas.bluetooth.physical-speaker-cycle/v1'
        status = 'OPERATOR_ATTESTED_PHYSICAL_SPEAKER_CYCLE'
        effect = 'PHYSICAL_PRECONDITION_RECORDED'
        next_gate = 'RE_RUN_HOST_LADDER_AND_OPERATOR_AUDIBLE_WITNESS'
        operator_silence_means = 'NOT_HEARD'
        audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
        attested_at = (Get-Date).ToString('o')
    }
    $cycleFile = Join-Path $destination ('physical-speaker-cycle-' + [guid]::NewGuid().ToString('N') + '.json')
    $cycleReceipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $cycleFile -Encoding UTF8
}

# Fail closed: if a recent recover already demanded a physical speaker gate, do not
# burn another full host ladder until an operator physical-cycle attestation is newer.
# Scan private evidence root recursively: each recover run uses a fresh OutputRoot subfolder.
$recent = Get-ChildItem -LiteralPath $privateRoot -Recurse -Filter 'silent-audio-recover-*.json' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
$cycleAttested = Get-ChildItem -LiteralPath $privateRoot -Recurse -Filter 'physical-speaker-cycle-*.json' -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($recent -and ((Get-Date) - $recent.LastWriteTime).TotalMinutes -lt 15) {
    try {
        $prev = Get-Content -LiteralPath $recent.FullName -Raw | ConvertFrom-Json
        $gateOpen = ($prev.next_gate -eq 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE' -or $prev.classification -eq 'HOST_RENDERING_ACOUSTIC_SILENT')
        $clearedByCycle = ($null -ne $cycleAttested -and $cycleAttested.LastWriteTime -gt $recent.LastWriteTime)
        if ($gateOpen -and -not $clearedByCycle) {
            $receipt = [ordered]@{
                schema = 'sas.bluetooth.silent-audio-recover/v1'
                effect = 'ASSOCIATION_PRESERVING_SILENT_AUDIO_LADDER'
                status = 'RECOVER_BLOCKED_ON_PHYSICAL_SPEAKER_GATE'
                classification = 'HOST_RENDERING_ACOUSTIC_SILENT'
                next_gate = 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE'
                operator_silence_means = 'NOT_HEARD'
                skipped_host_ladder = $true
                prior_receipt = $recent.Name
                reason = 'RECENT_PHYSICAL_GATE_STILL_OPEN'
                radio_reset = $false
                unpair = $false
                audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
            }
            $file = Join-Path $destination ('silent-audio-recover-' + [guid]::NewGuid().ToString('N') + '.json')
            $receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding UTF8
            [pscustomobject]@{
                Status = $receipt.status
                Evidence = $file
                Classification = $receipt.classification
                NextGate = $receipt.next_gate
                SkippedHostLadder = $true
            } | ConvertTo-Json -Compress
            exit 2
        }
    } catch {}
}

function Invoke-Step {
    param([string]$Name, [string]$ScriptName, [string[]]$ScriptArgs = @())
    $record = [ordered]@{ name = $Name; ok = $false; detail = $null }
    $scriptPath = Join-Path $PSScriptRoot $ScriptName
    $argList = @("-NoLogo","-NoProfile","-ExecutionPolicy","Bypass","-File", $scriptPath, "-OutputRoot", $destination) + $ScriptArgs
    try {
        $out = & "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" @argList 2>&1 | Out-String
        $record.ok = ($LASTEXITCODE -eq 0)
        $record.detail = $out.Trim()
        if (-not $record.ok) { $record.detail = "exit=$LASTEXITCODE " + $record.detail }
    } catch {
        $record.ok = $false
        $record.detail = $_.Exception.Message
    }
    $steps.Add([pscustomobject]$record) | Out-Null
    return $record
}

$null = Invoke-Step 'EnsureSilentAudioVolume' 'Invoke-SasBluetoothSilentAudioEnsureVolume.ps1' @('-MinimumScalar', ([string]$MinimumScalar))
$null = Invoke-Step 'KickSilentAudio' 'Invoke-SasBluetoothSilentAudioKick.ps1'
$null = Invoke-Step 'RenegotiateSilentAudioDefaults' 'Invoke-SasBluetoothSilentAudioDefaultFlip.ps1'
$null = Invoke-Step 'EnsureSilentAudioVolumeAfterFlip' 'Invoke-SasBluetoothSilentAudioEnsureVolume.ps1' @('-MinimumScalar', ([string]$MinimumScalar))
$null = Invoke-Step 'RestartSilentAudioMedia' 'Invoke-SasBluetoothSilentAudioMediaRestart.ps1'
$null = Invoke-Step 'BounceSilentAudioTransport' 'Invoke-SasBluetoothSilentAudioTransportBounce.ps1'

# Brief host tone so acoustic probe has render energy if YouTube is paused
$wav = Join-Path $env:WINDIR 'Media\Alarm01.wav'
$player = $null
if (Test-Path -LiteralPath $wav) {
    $player = New-Object System.Media.SoundPlayer $wav
    $player.Play()
    Start-Sleep -Milliseconds 300
}
$probeRecord = Invoke-Step 'ProbeSilentAudioAcoustic' 'Invoke-SasBluetoothSilentAudioAcousticProbe.ps1'
if ($player) { try { $player.Stop() } catch {} }

$classification = 'UNKNOWN'
$nextGate = 'OPERATOR_AUDIBLE_WITNESS'
try {
    $probeJson = $probeRecord.detail | ConvertFrom-Json -ErrorAction Stop
    if ($probeJson.Classification) { $classification = [string]$probeJson.Classification }
    if ($probeJson.NextGate) { $nextGate = [string]$probeJson.NextGate }
} catch {
    # probe detail may be multi-line; try last JSON object line
    foreach ($line in ($probeRecord.detail -split "`n")) {
        $trim = $line.Trim()
        if ($trim.StartsWith('{')) {
            try {
                $probeJson = $trim | ConvertFrom-Json -ErrorAction Stop
                if ($probeJson.Classification) { $classification = [string]$probeJson.Classification }
                if ($probeJson.NextGate) { $nextGate = [string]$probeJson.NextGate }
            } catch {}
        }
    }
}

$status = switch ($classification) {
    'HOST_RENDERING_ACOUSTIC_SILENT' { 'RECOVER_BLOCKED_ON_PHYSICAL_SPEAKER_GATE' }
    'HOST_NOT_RENDERING' { 'RECOVER_HOST_PATH_INCOMPLETE' }
    'ACOUSTIC_ENERGY_DETECTED_OR_AMBIGUOUS' { 'RECOVER_AWAITING_OPERATOR_AUDIBLE_WITNESS' }
    default { 'RECOVER_COMPLETED_AWAITING_OPERATOR_AUDIBLE_WITNESS' }
}

$receipt = [ordered]@{
    schema = 'sas.bluetooth.silent-audio-recover/v1'
    effect = 'ASSOCIATION_PRESERVING_SILENT_AUDIO_LADDER'
    status = $status
    classification = $classification
    next_gate = $nextGate
    operator_silence_means = 'NOT_HEARD'
    steps = @($steps | ForEach-Object { [ordered]@{ name = $_.name; ok = [bool]$_.ok; detail = [string]$_.detail } })
    radio_reset = $false
    unpair = $false
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
}
$file = Join-Path $destination ('silent-audio-recover-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $file -Encoding UTF8

[pscustomobject]@{
    Status = $status
    Evidence = $file
    Classification = $classification
    NextGate = $nextGate
    StepsOk = @($steps | Where-Object ok).Count
    StepsTotal = $steps.Count
} | ConvertTo-Json -Compress

if ($classification -eq 'HOST_RENDERING_ACOUSTIC_SILENT') { exit 2 }
if ($status -like '*INCOMPLETE*' -or $status -like '*FAILED*') { exit 1 }
exit 0
