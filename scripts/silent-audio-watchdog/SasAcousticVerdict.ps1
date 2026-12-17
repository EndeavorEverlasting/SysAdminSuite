# Pure classifier for an acoustic loopback window (#580). No device access.
# Calibrated on the interactive host 2026-12-13: room floor ~0.02 mic peak; audible
# 440 Hz tone at render 0.244 -> mic ~0.65; silent recurrence render 0.244 -> no room response.
function Get-SasMedian([double[]]$Values) {
    if(-not $Values -or $Values.Count -eq 0) { return 0.0 }
    $s = @($Values | Sort-Object); $m = [int][Math]::Floor($s.Count / 2)
    if($s.Count % 2) { return [double]$s[$m] } else { return ([double]$s[$m-1] + [double]$s[$m]) / 2 }
}

function Get-SasAcousticVerdict {
    param(
        [Parameter(Mandatory)][double[]]$Render,
        [Parameter(Mandatory)][double[]]$Capture,
        [double]$RenderActive = 0.05,
        [double]$RenderConfident = 0.10,
        [double]$MinActiveSamples = 8,
        [double]$SilentCeiling = 0.06,
        [double]$AudibleFloor = 0.12,
        # 2026-12-16: mic 0.048 while rendering vs 0.011 quiet (4.3x) was classified silent and
        # triggered a disconnect. A clear rise over the room floor means the room responds.
        [double]$RiseRatio = 3.0,
        [double]$QuietFloorMin = 0.005
    )
    if($Render.Count -ne $Capture.Count -or $Render.Count -eq 0) { return [pscustomobject]@{Verdict='INVALID_WINDOW'} }
    if(@($Capture | Where-Object { $_ -ge 0.001 }).Count -eq 0) {
        return [pscustomobject]@{Verdict='SENSOR_UNAVAILABLE'; Reason='capture meter flat zero (muted or absent microphone)'}
    }
    $idx = @(0..($Render.Count-1) | Where-Object { $Render[$_] -ge $RenderActive })
    $quiet = @(0..($Render.Count-1) | Where-Object { $Render[$_] -lt $RenderActive })
    $renderMed = Get-SasMedian @($idx | ForEach-Object { $Render[$_] })
    $micActive = Get-SasMedian @($idx | ForEach-Object { $Capture[$_] })
    $micQuiet  = Get-SasMedian @($quiet | ForEach-Object { $Capture[$_] })
    $base = [ordered]@{ActiveSamples=$idx.Count; RenderMedian=[Math]::Round($renderMed,4)
        CaptureMedianWhileRendering=[Math]::Round($micActive,4); CaptureMedianWhileQuiet=[Math]::Round($micQuiet,4)}
    $verdict = if($idx.Count -lt $MinActiveSamples) { 'NO_RENDER_SIGNAL' }
        elseif($micActive -ge $AudibleFloor) { 'AUDIBLE' }
        elseif($micQuiet -ge $QuietFloorMin -and $micActive -ge ($RiseRatio * $micQuiet)) { 'AUDIBLE_RELATIVE_RISE' }
        elseif($micActive -le $SilentCeiling -and $renderMed -ge $RenderConfident) { 'SILENT_WHILE_RENDERING' }
        else { 'INCONCLUSIVE' }
    $base.Verdict = $verdict
    [pscustomobject]$base
}
