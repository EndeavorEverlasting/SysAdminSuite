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
"RESULT $($total - $fail)/$total"
if($fail) { exit 1 }
