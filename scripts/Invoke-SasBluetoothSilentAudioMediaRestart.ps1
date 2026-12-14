#Requires -Version 5.1
[CmdletBinding()]
param(
    [ValidateNotNullOrEmpty()][string]$ExactFriendlyName = 'SineAudio DS6345',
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

# Restart every present Sine MEDIA/Bluetooth node (A2DP + AVRCP). Never the shared radio adapter.
$targets = @(Get-PnpDevice -ErrorAction Stop | Where-Object {
    $_.Status -eq 'OK' -and $_.Class -in @('MEDIA', 'Bluetooth') -and (
        $_.FriendlyName -eq $ExactFriendlyName -or
        $_.FriendlyName -like ($ExactFriendlyName + ' Avrcp*')
    )
})
if ($targets.Count -lt 1) {
    throw ("SINE_STACK_NODES_MISSING: name=" + $ExactFriendlyName)
}
$pnputil = Join-Path $env:SystemRoot 'System32\pnputil.exe'
$results = @()
foreach ($target in $targets) {
    $proc = Start-Process -FilePath $pnputil -ArgumentList @('/restart-device', $target.InstanceId) -Wait -PassThru -WindowStyle Hidden
    $after = Get-PnpDevice -InstanceId $target.InstanceId -ErrorAction SilentlyContinue
    $results += [ordered]@{
        class = [string]$target.Class
        name = [string]$target.FriendlyName
        pnputil_exit = $proc.ExitCode
        after_status = $(if ($after) { [string]$after.Status } else { 'MISSING' })
    }
}
$ep = @(Get-PnpDevice -Class AudioEndpoint -ErrorAction SilentlyContinue | Where-Object {
    $_.FriendlyName -like ("*" + $ExactFriendlyName + "*")
})
$failed = @($results | Where-Object { $_.pnputil_exit -ne 0 }).Count

$receipt = [ordered]@{
    schema = 'sas.bluetooth.silent-audio-media-restart/v1'
    effect = 'ASSOCIATION_PRESERVING_SINE_STACK_PNP_RESTART'
    exact_friendly_name = $ExactFriendlyName
    node_results = $results
    failed_count = $failed
    after_endpoint_count = $ep.Count
    after_endpoint_statuses = @($ep | ForEach-Object { [string]$_.Status })
    radio_reset = $false
    unpair = $false
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
    next_if_acoustic_silent = 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE'
}
$file = Join-Path $destination ('silent-audio-media-restart-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $file -Encoding UTF8

$status = if ($failed -gt 0) { 'MEDIA_RESTART_FAILED' }
elseif (@($ep | Where-Object Status -eq 'OK').Count -lt 1) { 'MEDIA_RESTART_PARTIAL' }
else { 'MEDIA_RESTART_COMPLETED_AWAITING_AUDIBLE_WITNESS' }

[pscustomobject]@{
    Status = $status
    Evidence = $file
    Effect = $receipt.effect
    NodesRestarted = $results.Count
    FailedCount = $failed
} | ConvertTo-Json -Compress

if ($failed -gt 0) { exit 1 }
exit 0
