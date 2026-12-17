# Pure decision function for the silent-audio watchdog (#564, #580, #582). No device access.
# Two independent failure branches for one protected speaker:
#   explicit disconnection : endpoint UNPLUGGED while the pairing still exists -> association-preserving connect
#   false connected        : endpoint ACTIVE and default, renders, room silent  -> audio-profile disconnect+connect
# The 2026-12-16 incident: the silent branch left the endpoint UNPLUGGED, Windows moved the default
# output away, and every later run returned NOT_TARGET_OUTPUT. The unplugged branch is therefore
# evaluated BEFORE the default-output gate so a protected speaker can never be stranded that way.
function Get-SasSilentAudioDecision {
    param(
        [Parameter(Mandatory)][string]$TargetStatus,        # OK | TARGET_NOT_UNIQUE:n
        [Parameter(Mandatory)][string]$KsAudioStatus,       # AUDIO_RENDER_ACTIVE | AUDIO_RENDER_UNPLUGGED | other
        [bool]$DefaultRenderIsTarget,
        [string]$AcousticVerdict = 'NO_RENDER_SIGNAL',
        [bool]$IntentionallyOff,
        [bool]$AllowRecover,
        [int]$RecentReconnects = 0,
        [int]$ReconnectBudget = 3
    )
    if($TargetStatus -ne 'OK') { return 'TARGET_NOT_PRESENT' }
    if($KsAudioStatus -eq 'AUDIO_RENDER_UNPLUGGED') {
        if($IntentionallyOff) { return 'INTENTIONALLY_DISCONNECTED' }
        if(-not $AllowRecover) { return 'UNPLUGGED_DETECTED_DRY_RUN' }
        if($RecentReconnects -ge $ReconnectBudget) { return 'RECONNECT_BUDGET_EXHAUSTED' }
        return 'RECONNECT_UNPLUGGED_TARGET'
    }
    if($KsAudioStatus -ne 'AUDIO_RENDER_ACTIVE') { return 'TARGET_AUDIO_NOT_ENUMERATED' }
    if(-not $DefaultRenderIsTarget) { return 'NOT_TARGET_OUTPUT' }
    if($AcousticVerdict -eq 'SILENT_WHILE_RENDERING') { return 'SILENT_CANDIDATE' }
    return 'NO_ACTION'
}
