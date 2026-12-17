[CmdletBinding()]
param(
    # Exact friendly name of the one Bluetooth speaker this automation may touch.
    [Parameter(Mandatory)][string]$Target,
    # Compatibility switch; active probes currently held pending #607.
    [switch]$ActiveProbe,
    # Without this switch the run only detects and records (dry-run).
    [switch]$AllowRecover,
    [ValidateRange(5, 240)][int]$CooldownMinutes = 15,
    # Compatibility switch; synthetic silence cannot authorize production effects.
    [switch]$CertifyRecoveryPath,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth'),
    # Explicit-disconnection budget: at most this many reconnects per window, then notify and wait.
    [ValidateRange(1, 10)][int]$ReconnectBudget = 3,
    [ValidateRange(5, 240)][int]$ReconnectWindowMinutes = 30,
    [string]$RuntimeCommit = ''
)
# Connected-but-silent detection and association-preserving recovery (#580).
# Only allowed unattended effect: guarded connect of an explicitly disconnected saved target.
# Never unpairs, removes, restarts services/radios, changes volume or default device, or touches other devices.
$ErrorActionPreference = 'Stop'
Add-Type -Path (Join-Path $PSScriptRoot 'SasBluetoothAudio.cs')

$privateRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')).TrimEnd('\')
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot).TrimEnd('\')
if(-not ($OutputRoot.Equals($privateRoot,'OrdinalIgnoreCase') -or $OutputRoot.StartsWith($privateRoot + '\','OrdinalIgnoreCase'))) { throw 'PRIVATE_EVIDENCE_ROOT_REQUIRED' }
$run = Join-Path $OutputRoot ('silent-audio-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,6))
$null = New-Item -ItemType Directory -Path $run -Force
$reconnectStatePath = Join-Path $OutputRoot 'silent-audio-reconnect-state.json'
# Operator intent: while this file exists the speaker is intentionally off and is never reconnected.
$intentOffPath = Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Bluetooth\speaker-intended-off.flag'
$maintenanceHoldPath = Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Bluetooth\watchdog-maintenance-hold.flag'
$holdPaths = [string[]]@($intentOffPath, $maintenanceHoldPath)
# Existing scheduled owner plus a private lock protects reservations from overlapping manual runs.
$cycleLock = [IO.File]::Open((Join-Path $OutputRoot 'silent-audio-cycle.lock'), [IO.FileMode]::OpenOrCreate, [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
try {
if(-not $RuntimeCommit) {
    $seal = Join-Path $PSScriptRoot 'runtime-seal.json'
    if(Test-Path -LiteralPath $seal) { try { $RuntimeCommit = [string](Get-Content -LiteralPath $seal -Raw | ConvertFrom-Json).commit } catch {} }
}
. (Join-Path $PSScriptRoot 'SasSilentAudioDecision.ps1')

function Show-SasNotification([string]$Text) {
    # Visible status without new dependencies; failures never block recovery.
    try {
        $null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
        $xml = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
        $t = $xml.GetElementsByTagName('text'); $null = $t.Item(0).AppendChild($xml.CreateTextNode('SysAdminSuite speaker guard')); $null = $t.Item(1).AppendChild($xml.CreateTextNode($Text))
        $appId = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
        [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
    } catch {}
}

function Get-TargetContext {
    $parents = @(Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction SilentlyContinue |
        Where-Object { $_.InstanceId -like 'BTHENUM\DEV_*' -and $_.FriendlyName -eq $Target })
    if($parents.Count -ne 1) { return [pscustomobject]@{Status="TARGET_NOT_UNIQUE:$($parents.Count)"} }
    $container = [guid](Get-PnpDeviceProperty -InstanceId $parents[0].InstanceId -KeyName DEVPKEY_Device_ContainerId).Data
    $endpoints = @(Get-PnpDevice -Class AudioEndpoint -PresentOnly -ErrorAction SilentlyContinue | Where-Object {
        $cid = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_ContainerId -ErrorAction SilentlyContinue).Data
        $cid -and ([guid]$cid) -eq $container })
    [pscustomobject]@{Status='OK'; Container=$container
        EndpointIds=@($endpoints | ForEach-Object { ($_.InstanceId -split '\.')[-1].ToLowerInvariant() })}
}

function Get-Snapshot([string]$Label, [bool]$Tone) {
    $ctx = Get-TargetContext
    $ks = if($ctx.Status -eq 'OK') { [SasBluetoothAudio]::Run($ctx.Container, 'status') } else { $ctx.Status }
    # Passive only: no SoundPlayer, microphone capture, or audio meter test stream.
    # #607 owns a qualified loopback probe; an idle window alone is not permission.
    $inspect = $null
    $defaultTarget = $null
    try {
        $inspect = & (Join-Path $PSScriptRoot 'Get-SasBluetoothAudioPath.ps1') -OutputRoot $run -EventMinutes 10 | ConvertFrom-Json
        if($ctx.Status -eq 'OK' -and $inspect.Status -eq 'CAPTURED_PRIVATE' -and $inspect.Evidence) {
            $observed = Get-Content -LiteralPath $inspect.Evidence -Raw | ConvertFrom-Json
            $role = @($observed.default_output_roles | Where-Object { $_.Role -eq 'Multimedia' -and -not $_.Error -and $_.EndpointId })
            if($role.Count -eq 1) {
                $renderId = ($role[0].EndpointId -split '\.')[-1].ToLowerInvariant()
                $defaultTarget = ($ctx.EndpointIds -contains $renderId)
            }
        }
    } catch { $defaultTarget = $null }
    [ordered]@{
        label = $Label; utc = (Get-Date).ToUniversalTime().ToString('o'); tone_probe = $false
        target_status = $ctx.Status; ks_audio_status = $ks
        container = if($ctx.Status -eq 'OK') { $ctx.Container } else { $null }
        default_render_is_target = $defaultTarget
        acoustic = [pscustomobject]@{Verdict='PROBE_DEFERRED_PENDING_607'}
        inspect_audio = $inspect
    }
}

function Get-EndpointTransitions([datetime]$Since) {
    try {
        @(Get-WinEvent -FilterHashtable @{LogName='Microsoft-Windows-Audio/Operational'; Id=65; StartTime=$Since} -ErrorAction Stop |
            ForEach-Object { $x = [xml]$_.ToXml(); $d = @{}; $x.Event.EventData.Data | ForEach-Object { $d[$_.Name] = $_.'#text' }
                if($d.DeviceName -eq $Target) { [pscustomobject]@{utc=$_.TimeCreated.ToUniversalTime().ToString('o'); new_state=[int]$d.NewState} } } |
            Sort-Object utc)
    } catch { @() }
}

$receipt = [ordered]@{
    schema = 'sas.bluetooth-silent-audio-recovery/v1'; target = $Target; effect = 'NONE'
    allow_recover = [bool]$AllowRecover; meter_meaning = 'ACOUSTIC_LOOPBACK_VIA_DEFAULT_MICROPHONE'
}
$receipt.started_utc = (Get-Date).ToUniversalTime().ToString('o')
$receipt.runtime_commit = $RuntimeCommit
$before = Get-Snapshot 'before' $ActiveProbe.IsPresent
# Synthetic silence and unqualified tones cannot authorize a real effect.
if($CertifyRecoveryPath -or $ActiveProbe) { $receipt.probe_disposition = 'HOLD_UNQUALIFIED_ACTIVE_PROBE' }
$receipt.before = $before

# Independent explicit-disconnection budget (separate from the silent-branch cooldown).
$nowUnix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$reconnectLog = @()
$budgetValid = $true
if(Test-Path -LiteralPath $reconnectStatePath) {
    try {
        $budget = Get-Content -LiteralPath $reconnectStatePath -Raw | ConvertFrom-Json
        if(-not $budget.PSObject.Properties['attempts_unix'] -or $null -eq $budget.attempts_unix) { throw 'INVALID_BUDGET' }
        foreach($attempt in @($budget.attempts_unix)) {
            if($attempt -isnot [int] -and $attempt -isnot [long]) { throw 'INVALID_BUDGET' }
            if($attempt -lt 0 -or $attempt -gt $nowUnix) { throw 'INVALID_BUDGET' }
            if(($nowUnix - $attempt) -lt ($ReconnectWindowMinutes * 60)) { $reconnectLog += $attempt }
        }
    } catch { $budgetValid = $false }
}
function Write-ReconnectBudget([long[]]$Attempts) {
    $tmp = $reconnectStatePath + '.' + [guid]::NewGuid().ToString('N') + '.tmp'
    try {
        [ordered]@{attempts_unix = @($Attempts)} | ConvertTo-Json | Set-Content -LiteralPath $tmp -Encoding UTF8 -ErrorAction Stop
        if(Test-Path -LiteralPath $reconnectStatePath) { [IO.File]::Replace($tmp, $reconnectStatePath, $null) }
        else { [IO.File]::Move($tmp, $reconnectStatePath) }
    } finally { if(Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force } }
}
$decision = Get-SasSilentAudioDecision -TargetStatus $before.target_status -KsAudioStatus ([string]$before.ks_audio_status) `
    -DefaultRenderIsTarget ([bool]$before.default_render_is_target) -AcousticVerdict ([string]$before.acoustic.Verdict) `
    -IntentionallyOff (Test-Path -LiteralPath $intentOffPath) -AllowRecover ([bool]$AllowRecover) `
    -RecentReconnects $reconnectLog.Count -ReconnectBudget $ReconnectBudget
if($CertifyRecoveryPath -or $ActiveProbe) { $decision = 'HOLD_UNQUALIFIED_ACTIVE_PROBE' }
elseif($decision -eq 'RECONNECT_UNPLUGGED_TARGET' -and -not $budgetValid) { $decision = 'HOLD_INVALID_RECONNECT_BUDGET' }
elseif($decision -eq 'RECONNECT_UNPLUGGED_TARGET' -and ($ctx = Get-TargetContext).Status -ne 'OK') { $decision = 'TARGET_NOT_PRESENT' }
elseif($decision -eq 'RECONNECT_UNPLUGGED_TARGET' -and $ctx.Container -ne $before.container) { $decision = 'HOLD_TARGET_CHANGED' }
if($decision -eq 'RECONNECT_UNPLUGGED_TARGET') {
    $receipt.maintenance_admission = [SasAudioMaintenanceGate]::Check($holdPaths)
    if($receipt.maintenance_admission -ne 'QUIET_RESUME_CANDIDATE') { $decision = $receipt.maintenance_admission }
    else {
        # Reserve BEFORE native action. Unknown effects consume the reservation.
        $reserved = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
        Write-ReconnectBudget @($reconnectLog + $reserved)
        $t0 = Get-Date
        $steps = [ordered]@{connect = [SasBluetoothAudio]::RunGuardedConnect($ctx.Container, $holdPaths)}
        $receipt.intervention = $steps
        if($steps.connect -like 'HOLD_*') {
            # Native denial is an explicit no-effect receipt; do not burn a retry on waiting.
            Write-ReconnectBudget $reconnectLog
            $decision = $steps.connect
        }
        elseif($steps.connect -eq 'AUDIO_RENDER_ACTIVE' -or $steps.connect -eq 'AUDIO_RENDER_NOT_ENUMERATED') {
            Write-ReconnectBudget $reconnectLog
            $decision = 'HOLD_TARGET_STATE_CHANGED'
        }
        else {
            $receipt.effect = if($steps.connect -eq 'AUDIO_RECONNECT_REQUESTED') { 'BLUETOOTH_AUDIO_PROFILE_CONNECT' } else { 'UNKNOWN_REQUIRES_RECONCILIATION' }
            for($j = 0; $j -lt 30 -and [SasBluetoothAudio]::Run($ctx.Container,'status') -ne 'AUDIO_RENDER_ACTIVE'; $j++) { Start-Sleep -Seconds 1 }
            $steps.active_after_s = $j
            $steps.final_status = [SasBluetoothAudio]::Run($ctx.Container,'status')
            $steps.endpoint_transitions = Get-EndpointTransitions $t0.AddSeconds(-2)
            $receipt.acoustic_check = 'UNVERIFIED_PENDING_607'
            $receipt.after = Get-Snapshot 'after-reconnect' $false
        }
    }
}
elseif($decision -eq 'SILENT_CANDIDATE' -and $reconnectLog.Count -gt 0) {
    $decision = 'SILENT_HELD_AFTER_RECENT_RECONNECT'
}
elseif($decision -eq 'SILENT_CANDIDATE') {
    # No automatic bounce until the probe and maintenance admission are qualified.
    $decision = 'HOLD_DISRUPTIVE_RECOVERY_PENDING_607_610'
}
$receipt.decision = $decision
$receipt.outcome = if(-not $receipt.Contains('after')) { $decision }
    elseif($decision -eq 'RECONNECT_UNPLUGGED_TARGET') {
        if($receipt.intervention.final_status -ne 'AUDIO_RENDER_ACTIVE') { 'RECONNECT_NOT_ACTIVE_RETRY_NEXT_CYCLE' }
        else { 'RECONNECTED_ENDPOINT_ACTIVE_ACOUSTIC_UNVERIFIED' }
    }
    else { 'HOLD_UNQUALIFIED_RECOVERY_OUTCOME' }
$firstExhausted = $false
if($decision -eq 'RECONNECT_BUDGET_EXHAUSTED') {
    $st = $null; try { $st = Get-Content -LiteralPath $reconnectStatePath -Raw | ConvertFrom-Json } catch {}
    if(-not ($st -and $st.exhausted_notified_unix -and ($nowUnix - [long]$st.exhausted_notified_unix) -lt ($ReconnectWindowMinutes * 60))) {
        $firstExhausted = $true
        [ordered]@{attempts_unix = @($reconnectLog); exhausted_notified_unix = $nowUnix} | ConvertTo-Json | Set-Content -LiteralPath $reconnectStatePath -Encoding UTF8
    }
}
if($decision -in 'RECONNECT_UNPLUGGED_TARGET','RECOVER_ASSOCIATION_PRESERVING_AUDIO_RECONNECT' -or $firstExhausted) {
    Show-SasNotification ("{0}: {1}" -f $Target, $receipt.outcome)
}
if($receipt.Contains('after')) {
    $receipt.delta = [ordered]@{
        ks_audio_status = @($before.ks_audio_status, $receipt.after.ks_audio_status)
        acoustic_verdict = @($before.acoustic.Verdict, $receipt.after.acoustic.Verdict)
        capture_median_while_rendering = @($before.acoustic.CaptureMedianWhileRendering, $receipt.after.acoustic.CaptureMedianWhileRendering)
        endpoint_cycled_unplugged_to_active = [bool](@($receipt.intervention.endpoint_transitions | Where-Object new_state -eq 8).Count -and
                                                     @($receipt.intervention.endpoint_transitions | Where-Object new_state -eq 1).Count)
    }
}
$receipt.heartbeat_utc = (Get-Date).ToUniversalTime().ToString('o')
if($decision -like 'HOLD_*' -or $decision -in 'NO_ACTION','NOT_TARGET_OUTPUT','INTENTIONALLY_DISCONNECTED','TARGET_NOT_PRESENT','TARGET_AUDIO_NOT_ENUMERATED','UNPLUGGED_DETECTED_DRY_RUN','SILENT_HELD_AFTER_RECENT_RECONNECT' -or ($decision -eq 'RECONNECT_BUDGET_EXHAUSTED' -and -not $firstExhausted)) {
    # Healthy/idle checks overwrite one rolling heartbeat instead of accumulating every interval.
    $file = Join-Path $OutputRoot 'silent-audio-last-check.json'
    $receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $file -Encoding UTF8
    Remove-Item -LiteralPath $run -Recurse -Force
} else {
    $file = Join-Path $run 'silent-audio-receipt.json'
    $receipt | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $file -Encoding UTF8
}
[pscustomobject]@{Outcome=$receipt.outcome; Before=$before.acoustic.Verdict; Effect=$receipt.effect; Receipt=$file} | ConvertTo-Json -Compress
if($receipt.outcome -like 'NOT_RECOVERED*' -or $receipt.outcome -like 'COOLDOWN*' -or $receipt.outcome -like 'RECONNECT_NOT_ACTIVE*' -or $receipt.outcome -eq 'RECONNECT_BUDGET_EXHAUSTED') { exit 2 }
exit 0
} finally { $cycleLock.Dispose() }
