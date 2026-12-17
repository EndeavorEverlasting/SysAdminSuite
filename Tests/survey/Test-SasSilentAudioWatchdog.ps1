# Native Windows fixture tests for the speaker watchdog decision and acoustic verdict. No device access.
$ErrorActionPreference = 'Stop'
$root = Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) 'scripts\silent-audio-watchdog'
. (Join-Path $root 'SasSilentAudioDecision.ps1')
. (Join-Path $root 'SasAcousticVerdict.ps1')
$fail = 0; $total = 0
function Assert-Eq($name, $expected, $actual) {
    $script:total++
    if($expected -ceq $actual) { "PASS $name" } else { $script:fail++; "FAIL $name expected=$expected actual=$actual" }
}
$d = @{TargetStatus='OK'; AllowRecover=$true}
# Missed trigger, 2026-12-16 replay: unplugged after our own bounce, default moved away.
Assert-Eq 'replay-1216-unplugged-not-default-reconnects' 'RECONNECT_UNPLUGGED_TARGET' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_UNPLUGGED' -DefaultRenderIsTarget $false)
Assert-Eq 'unplugged-intentional-off-respected' 'INTENTIONALLY_DISCONNECTED' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_UNPLUGGED' -IntentionallyOff $true)
Assert-Eq 'unplugged-dry-run-no-effect' 'UNPLUGGED_DETECTED_DRY_RUN' (Get-SasSilentAudioDecision -TargetStatus OK -KsAudioStatus 'AUDIO_RENDER_UNPLUGGED' -AllowRecover $false)
Assert-Eq 'unplugged-budget-exhausted' 'RECONNECT_BUDGET_EXHAUSTED' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_UNPLUGGED' -RecentReconnects 3 -ReconnectBudget 3)
Assert-Eq 'unplugged-under-budget' 'RECONNECT_UNPLUGGED_TARGET' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_UNPLUGGED' -RecentReconnects 2 -ReconnectBudget 3)
Assert-Eq 'active-not-default-idle' 'NOT_TARGET_OUTPUT' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_ACTIVE' -DefaultRenderIsTarget $false)
Assert-Eq 'active-default-silent-candidate' 'SILENT_CANDIDATE' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_ACTIVE' -DefaultRenderIsTarget $true -AcousticVerdict 'SILENT_WHILE_RENDERING')
Assert-Eq 'active-default-healthy' 'NO_ACTION' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_ACTIVE' -DefaultRenderIsTarget $true -AcousticVerdict 'AUDIBLE')
Assert-Eq 'target-missing' 'TARGET_NOT_PRESENT' (Get-SasSilentAudioDecision -AllowRecover $true -TargetStatus 'TARGET_NOT_UNIQUE:0' -KsAudioStatus 'x')
Assert-Eq 'audio-not-enumerated' 'TARGET_AUDIO_NOT_ENUMERATED' (Get-SasSilentAudioDecision @d -KsAudioStatus 'AUDIO_RENDER_NOT_ENUMERATED')

# 2026-12-16 19:19 'before' window: mic rose 4x over room floor while rendering -> not silent.
$r = [double[]](0.128,0.046,0.004,0.005,0.005,0.088,0.223,0.178,0.082,0.188,0.124,0.114,0.201,0.2,0.046,0.015,0.002,0.002,0.011,0.005)
$c = [double[]](0.067,0.045,0.02,0.007,0.002,0.003,0.031,0.07,0.085,0.045,0.051,0.056,0.031,0.031,0.046,0.039,0.015,0.006,0.004,0.003)
Assert-Eq 'replay-1216-relative-rise-not-silent' 'AUDIBLE_RELATIVE_RISE' (Get-SasAcousticVerdict -Render $r -Capture $c).Verdict
# True silence: render active, mic flat at the room floor.
$c2 = [double[]](@(0.004) * 20)
Assert-Eq 'flat-room-is-silent' 'SILENT_WHILE_RENDERING' (Get-SasAcousticVerdict -Render ([double[]](@(0.3) * 20)) -Capture $c2).Verdict
Assert-Eq 'loud-is-audible' 'AUDIBLE' (Get-SasAcousticVerdict -Render ([double[]](@(0.3) * 20)) -Capture ([double[]](@(0.5) * 20))).Verdict
Assert-Eq 'no-render' 'NO_RENDER_SIGNAL' (Get-SasAcousticVerdict -Render ([double[]](@(0) * 20)) -Capture $c2).Verdict

# Mouse safety: watchdog source never names input devices or radio/driver resets.
$src = Get-Content (Join-Path $root 'Invoke-SasSilentAudioRecovery.ps1') -Raw
foreach($bad in 'BTHLE','Disable-PnpDevice','Restart-Service','pnputil','Remove-PnpDevice','RemoveDevice','ProtoArc') {
    Assert-Eq "no-$bad" $false ($src -match [regex]::Escape($bad))
}
# Review findings (f2c0dbd): loop guard, single exhaustion notice, target re-check before reconnect.
Assert-Eq 'silent-held-after-reconnect' $true ($src -match "SILENT_CANDIDATE' -and \`$reconnectLog.Count -gt 0")
Assert-Eq 'exhaustion-notified-once' $true ($src -match 'exhausted_notified_unix')
Assert-Eq 'reconnect-rechecks-target' $true ($src -match "RECONNECT_UNPLUGGED_TARGET' -and \(\`$ctx = Get-TargetContext\).Status -ne 'OK'")
# #610: exact native helper compilation and red-zone decision fixtures.
if(-not ('SasAudioMaintenanceGate' -as [type])) { Add-Type -Path (Join-Path $root 'SasBluetoothAudio.cs') }
function New-Observation([string]$Audio='QUIET',[long]$Idle=3000,[uint32]$Epoch=42,[long]$At=1000,[bool]$Known=$true,[int]$Session=1) {
    $o = New-Object SasAudioMaintenanceObservation
    $o.Audio=$Audio; $o.IdleMs=$Idle; $o.Epoch=$Epoch; $o.SampledMs=$At; $o.Known=$Known; $o.Session=$Session
    $o
}
$first = New-Observation
$second = New-Observation -At 1200 -Idle 3200
Assert-Eq 'quiet-idle-eligible' 'QUIET_RESUME_CANDIDATE' ([SasAudioMaintenanceGate]::Decide($first,$second,1200,$false))
Assert-Eq '2999ms-input-active' 'HOLD_OPERATOR_ACTIVE' ([SasAudioMaintenanceGate]::Decide((New-Observation -Idle 2999),$second,1200,$false))
Assert-Eq 'render-active-even-with-idle-input' 'HOLD_AUDIO_RED_ZONE' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -Audio RENDER_ACTIVE -At 1200),1200,$false))
Assert-Eq 'capture-active-even-with-idle-input' 'HOLD_AUDIO_RED_ZONE' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -Audio CAPTURE_ACTIVE -At 1200),1200,$false))
Assert-Eq 'unknown-audio-holds' 'HOLD_SESSION_OR_AUDIO_UNKNOWN' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -Known $false -At 1200),1200,$false))
Assert-Eq 'new-input-yields' 'HOLD_OPERATOR_ACTIVE' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -Epoch 43 -At 1200),1200,$false))
Assert-Eq 'session-changed-holds' 'HOLD_SESSION_OR_AUDIO_UNKNOWN' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -Session 2 -At 1200),1200,$false))
Assert-Eq 'stale-sample-holds' 'HOLD_STALE_AUDIO_OBSERVATION' ([SasAudioMaintenanceGate]::Decide($first,$second,1701,$false))
Assert-Eq 'too-short-confirmation' 'HOLD_STALE_AUDIO_OBSERVATION' ([SasAudioMaintenanceGate]::Decide($first,(New-Observation -At 1199),1200,$false))
Assert-Eq 'stop-or-intent-preempts' 'HOLD_OPERATOR_OR_INTENT' ([SasAudioMaintenanceGate]::Decide($first,$second,1200,$true))
Assert-Eq 'unguarded-connect-denied' 'HOLD_UNGUARDED_AUDIO_EFFECT' ([SasBluetoothAudio]::Run([guid]::NewGuid(),'connect'))
Assert-Eq 'unguarded-disconnect-denied' 'HOLD_UNGUARDED_AUDIO_EFFECT' ([SasBluetoothAudio]::Run([guid]::NewGuid(),'disconnect'))
Assert-Eq 'no-active-probe-in-watchdog' $false ($src -match 'Media\.SoundPlayer|SasAcousticAudioProbe\]::Sample|New-ToneStream')
Assert-Eq 'guarded-connect-is-real-runtime-seam' $true ($src -match 'SasBluetoothAudio\]::RunGuardedConnect')
Assert-Eq 'no-direct-native-mutation' $false ($src -match "SasBluetoothAudio\]::Run\([^\r\n]+,\s*'(connect|disconnect)'")
Assert-Eq 'reserve-before-native-effect' $true ($src.IndexOf('Write-ReconnectBudget @($reconnectLog + $reserved)') -lt $src.IndexOf('[SasBluetoothAudio]::RunGuardedConnect'))
$native = Get-Content (Join-Path $root 'SasBluetoothAudio.cs') -Raw
Assert-Eq 'gate-before-kernel-effect' $true ($native.IndexOf('string gate = SasAudioMaintenanceGate.Check(holdPaths);') -lt $native.IndexOf('int hr = control.KsProperty'))
Assert-Eq 'both-endpoint-flows-checked' $true ($native -match 'flow <= 1')
Assert-Eq 'active-session-is-red-zone' $true ($native -match 'state == 1\) return flow == 0')
Assert-Eq 'sampled-quiet-dwell' $true ($native -match 'QuietDwellMs = 3000')
Assert-Eq 'receipt-completion-heartbeat' $true ($src.IndexOf('$receipt.heartbeat_utc =') -gt $src.IndexOf('$receipt.decision ='))
Assert-Eq 'unknown-route-not-invented' $true ($src -match 'default_render_is_target = \$defaultTarget')
"RESULT $($total - $fail)/$total"
if($fail) { exit 1 }
