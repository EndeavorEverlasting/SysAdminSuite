[CmdletBinding()]
param(
    # Exact friendly name of the one Bluetooth speaker this automation may touch.
    [Parameter(Mandatory)][string]$Target,
    # Play a short 440 Hz probe tone during the before window (operator/on-demand use).
    [switch]$ActiveProbe,
    # Without this switch the run only detects and records (dry-run).
    [switch]$AllowRecover,
    [ValidateRange(5, 240)][int]$CooldownMinutes = 15,
    # Certification only: treat both windows as silent to exercise the recovery path on a healthy device.
    [switch]$CertifyRecoveryPath,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth'),
    # Explicit-disconnection budget: at most this many reconnects per window, then notify and wait.
    [ValidateRange(1, 10)][int]$ReconnectBudget = 3,
    [ValidateRange(5, 240)][int]$ReconnectWindowMinutes = 30,
    [string]$RuntimeCommit = ''
)
# Connected-but-silent detection and association-preserving recovery (#580).
# Only allowed effect: Bluetooth audio-profile disconnect+connect of $Target via kernel streaming.
# Never unpairs, removes, restarts services/radios, changes volume or default device, or touches other devices.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'SasAcousticVerdict.ps1')
Add-Type -Path (Join-Path $PSScriptRoot 'SasAcousticAudioProbe.cs')
Add-Type -Path (Join-Path $PSScriptRoot 'SasBluetoothAudio.cs')

$privateRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')).TrimEnd('\')
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot).TrimEnd('\')
if(-not ($OutputRoot.Equals($privateRoot,'OrdinalIgnoreCase') -or $OutputRoot.StartsWith($privateRoot + '\','OrdinalIgnoreCase'))) { throw 'PRIVATE_EVIDENCE_ROOT_REQUIRED' }
$run = Join-Path $OutputRoot ('silent-audio-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '-' + [guid]::NewGuid().ToString('N').Substring(0,6))
$null = New-Item -ItemType Directory -Path $run -Force
$statePath = Join-Path $OutputRoot 'silent-audio-state.json'
$reconnectStatePath = Join-Path $OutputRoot 'silent-audio-reconnect-state.json'
# Operator intent: while this file exists the speaker is intentionally off and is never reconnected.
$intentOffPath = Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Bluetooth\speaker-intended-off.flag'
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

function New-ToneStream([double]$Seconds) {
    $rate = 44100; $n = [int]($rate * $Seconds); $ms = New-Object IO.MemoryStream; $w = New-Object IO.BinaryWriter($ms)
    $w.Write([Text.Encoding]::ASCII.GetBytes('RIFF')); $w.Write([int](36 + $n*2)); $w.Write([Text.Encoding]::ASCII.GetBytes('WAVEfmt '))
    $w.Write([int]16); $w.Write([int16]1); $w.Write([int16]1); $w.Write([int]$rate); $w.Write([int]($rate*2)); $w.Write([int16]2); $w.Write([int16]16)
    $w.Write([Text.Encoding]::ASCII.GetBytes('data')); $w.Write([int]($n*2))
    for($i = 0; $i -lt $n; $i++) { $w.Write([int16](8000 * [Math]::Sin(2*[Math]::PI*440*$i/$rate))) }
    $ms.Position = 0; $ms
}

function Get-Snapshot([string]$Label, [bool]$Tone) {
    $ctx = Get-TargetContext
    $ks = if($ctx.Status -eq 'OK') { [SasBluetoothAudio]::Run($ctx.Container, 'status') } else { $ctx.Status }
    $player = $null
    if($Tone) { $player = New-Object Media.SoundPlayer (New-ToneStream 2.5); $player.Play() }
    $win = [SasAcousticAudioProbe]::Sample(20, 100)
    if($player) { $player.Stop() }
    $renderId = if($win.RenderEndpointId) { ($win.RenderEndpointId -split '\.')[-1].ToLowerInvariant() } else { '' }
    $verdict = if($win.Error) { [pscustomobject]@{Verdict='PROBE_ERROR'; Error=$win.Error} }
        else { Get-SasAcousticVerdict -Render ([double[]]$win.Render) -Capture ([double[]]$win.Capture) }
    $inspect = $null
    try { $inspect = & (Join-Path $PSScriptRoot 'Get-SasBluetoothAudioPath.ps1') -OutputRoot $run -EventMinutes 10 | ConvertFrom-Json } catch {}
    [ordered]@{
        label = $Label; utc = (Get-Date).ToUniversalTime().ToString('o'); tone_probe = $Tone
        target_status = $ctx.Status; ks_audio_status = $ks
        default_render_is_target = ($ctx.Status -eq 'OK' -and $ctx.EndpointIds -contains $renderId)
        acoustic = $verdict
        render_peaks = @($win.Render | ForEach-Object { [Math]::Round($_,3) })
        capture_peaks = @($win.Capture | ForEach-Object { [Math]::Round($_,3) })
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
$receipt.heartbeat_utc = (Get-Date).ToUniversalTime().ToString('o')
$receipt.runtime_commit = $RuntimeCommit
$before = Get-Snapshot 'before' $ActiveProbe.IsPresent
if($CertifyRecoveryPath) {
    $receipt.certification_injected_silence = $true
    $before.acoustic | Add-Member -Force -NotePropertyName Verdict -NotePropertyValue 'SILENT_WHILE_RENDERING'
}
$receipt.before = $before

# Independent explicit-disconnection budget (separate from the silent-branch cooldown).
$nowUnix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
$reconnectLog = @()
if(Test-Path -LiteralPath $reconnectStatePath) {
    try { $reconnectLog = @((Get-Content -LiteralPath $reconnectStatePath -Raw | ConvertFrom-Json).attempts_unix | Where-Object { ($nowUnix - [long]$_) -lt ($ReconnectWindowMinutes * 60) }) } catch {}
}
$decision = Get-SasSilentAudioDecision -TargetStatus $before.target_status -KsAudioStatus ([string]$before.ks_audio_status) `
    -DefaultRenderIsTarget ([bool]$before.default_render_is_target) -AcousticVerdict ([string]$before.acoustic.Verdict) `
    -IntentionallyOff (Test-Path -LiteralPath $intentOffPath) -AllowRecover ([bool]$AllowRecover) `
    -RecentReconnects $reconnectLog.Count -ReconnectBudget $ReconnectBudget
if($decision -eq 'RECONNECT_UNPLUGGED_TARGET' -and ($ctx = Get-TargetContext).Status -ne 'OK') { $decision = 'TARGET_NOT_PRESENT' }
if($decision -eq 'RECONNECT_UNPLUGGED_TARGET') {
    $receipt.effect = 'BLUETOOTH_AUDIO_PROFILE_CONNECT'
    $t0 = Get-Date
    $steps = [ordered]@{connect = [SasBluetoothAudio]::Run($ctx.Container, 'connect')}
    for($j = 0; $j -lt 30 -and [SasBluetoothAudio]::Run($ctx.Container,'status') -ne 'AUDIO_RENDER_ACTIVE'; $j++) { Start-Sleep -Seconds 1 }
    $steps.active_after_s = $j
    $steps.final_status = [SasBluetoothAudio]::Run($ctx.Container,'status')
    $steps.endpoint_transitions = Get-EndpointTransitions $t0.AddSeconds(-2)
    $receipt.intervention = $steps
    [ordered]@{attempts_unix = @($reconnectLog + $nowUnix)} | ConvertTo-Json | Set-Content -LiteralPath $reconnectStatePath -Encoding UTF8
    Start-Sleep -Seconds 2
    # SoundPlayer tone is not measurable on the BT render meter (#607): observe passively, record as unverified.
    $receipt.acoustic_check = 'UNVERIFIED_PENDING_607'
    $receipt.after = Get-Snapshot 'after-reconnect' $false
}
elseif($decision -eq 'SILENT_CANDIDATE' -and $reconnectLog.Count -gt 0) {
    # A reconnect already happened in this window: do not bounce again (prevents silent/reconnect loop).
    $decision = 'SILENT_HELD_AFTER_RECENT_RECONNECT'
}
elseif($decision -eq 'SILENT_CANDIDATE') {
    $decision = 'NO_ACTION'
    # Confirm on a second independent window before any effect.
    Start-Sleep -Seconds 3
    $confirm = Get-Snapshot 'confirm' $ActiveProbe.IsPresent
    $receipt.confirm = $confirm
    if($CertifyRecoveryPath) { $confirm.acoustic | Add-Member -Force -NotePropertyName Verdict -NotePropertyValue 'SILENT_WHILE_RENDERING' }
    if($confirm.acoustic.Verdict -ne 'SILENT_WHILE_RENDERING') { $decision = 'SILENCE_NOT_CONFIRMED' }
    elseif(-not $AllowRecover) { $decision = 'SILENT_DETECTED_DRY_RUN' }
    else {
        $state = if(Test-Path -LiteralPath $statePath) { Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json } else { $null }
        if($state -and $state.last_recovery_unix -and ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds() - [long]$state.last_recovery_unix) -lt ($CooldownMinutes * 60)) {
            $decision = 'COOLDOWN_ESCALATE_PHYSICAL_POWER_CYCLE'
        } else {
            $decision = 'RECOVER_ASSOCIATION_PRESERVING_AUDIO_RECONNECT'
            $ctx = Get-TargetContext; $t0 = Get-Date
            $receipt.effect = 'BLUETOOTH_AUDIO_PROFILE_DISCONNECT_CONNECT'
            $steps = [ordered]@{disconnect = [SasBluetoothAudio]::Run($ctx.Container, 'disconnect')}
            for($i = 0; $i -lt 30 -and [SasBluetoothAudio]::Run($ctx.Container,'status') -ne 'AUDIO_RENDER_UNPLUGGED'; $i++) { Start-Sleep -Seconds 1 }
            $steps.unplugged_after_s = $i
            $steps.connect = [SasBluetoothAudio]::Run($ctx.Container, 'connect')
            for($j = 0; $j -lt 60 -and [SasBluetoothAudio]::Run($ctx.Container,'status') -ne 'AUDIO_RENDER_ACTIVE'; $j++) { Start-Sleep -Seconds 1 }
            $steps.active_after_s = $j
            Start-Sleep -Seconds 2
            $steps.endpoint_transitions = Get-EndpointTransitions $t0.AddSeconds(-2)
            $receipt.intervention = $steps
            [ordered]@{last_recovery_unix = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); last_recovery_utc = $t0.ToUniversalTime().ToString('o')} | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding UTF8
            # After proof always uses the probe tone: silence had already been confirmed.
            # A freshly re-activated A2DP endpoint can swallow the first render; retry the probe.
            for($k = 1; $k -le 4; $k++) {
                Start-Sleep -Seconds 3
                $after = Get-Snapshot "after-$k" $true
                if($after.acoustic.Verdict -ne 'NO_RENDER_SIGNAL') { break }
            }
            $receipt.after = $after
            $receipt.after_probe_attempts = $k
        }
    }
}
$receipt.decision = $decision
$audibleVerdicts = 'AUDIBLE','AUDIBLE_RELATIVE_RISE'
$receipt.outcome = if(-not $receipt.Contains('after')) { $decision }
    elseif($decision -eq 'RECONNECT_UNPLUGGED_TARGET') {
        if($receipt.intervention.final_status -ne 'AUDIO_RENDER_ACTIVE') { 'RECONNECT_NOT_ACTIVE_RETRY_NEXT_CYCLE' }
        elseif($receipt.after.acoustic.Verdict -in $audibleVerdicts) { 'RECONNECTED_ACOUSTICALLY_VERIFIED' }
        else { 'RECONNECTED_ENDPOINT_ACTIVE_ACOUSTIC_UNVERIFIED' }
    }
    elseif($receipt.after.acoustic.Verdict -in $audibleVerdicts) { 'RECOVERED_ACOUSTICALLY_VERIFIED' }
    else { 'NOT_RECOVERED_ESCALATE_PHYSICAL_POWER_CYCLE' }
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
if($decision -in 'NO_ACTION','NOT_TARGET_OUTPUT','INTENTIONALLY_DISCONNECTED','TARGET_NOT_PRESENT','TARGET_AUDIO_NOT_ENUMERATED','UNPLUGGED_DETECTED_DRY_RUN','SILENT_HELD_AFTER_RECENT_RECONNECT' -or ($decision -eq 'RECONNECT_BUDGET_EXHAUSTED' -and -not $firstExhausted)) {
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
