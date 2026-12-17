[CmdletBinding(SupportsShouldProcess)]
param(
    [string]$Target = 'SineAudio DS6345',
    [string]$RuntimeRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Runtime\SilentAudio'),
    [string]$TaskName = 'SysAdminSuite Silent Audio Watch'
)
# Installs the repo-owned speaker watchdog into the per-user runtime and (re)registers the one
# per-user 2-minute task. Limited principal; no elevation. Previous runtime is kept as runtime.prev.
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$commit = (& git -C $repo rev-parse HEAD).Trim()
$dirty = [bool](& git -C $repo status --porcelain -- scripts/silent-audio-watchdog scripts/Get-SasBluetoothAudioPath.ps1 scripts/SasBluetoothAudioPath.cs)
if($dirty) { throw 'WATCHDOG_SOURCE_UNCOMMITTED: commit before installing so the seal names real source.' }
$files = @(
    (Join-Path $PSScriptRoot 'Invoke-SasSilentAudioRecovery.ps1'), (Join-Path $PSScriptRoot 'SasSilentAudioDecision.ps1'),
    (Join-Path $PSScriptRoot 'SasAcousticVerdict.ps1'), (Join-Path $PSScriptRoot 'SasAcousticAudioProbe.cs'),
    (Join-Path $PSScriptRoot 'SasBluetoothAudio.cs'),
    (Join-Path $repo 'scripts\Get-SasBluetoothAudioPath.ps1'), (Join-Path $repo 'scripts\SasBluetoothAudioPath.cs'))
if($PSCmdlet.ShouldProcess($RuntimeRoot, "install watchdog $commit")) {
    if(Test-Path -LiteralPath $RuntimeRoot) {
        $prev = "$RuntimeRoot.prev"; if(Test-Path -LiteralPath $prev) { Remove-Item -LiteralPath $prev -Recurse -Force }
        Copy-Item -LiteralPath $RuntimeRoot -Destination $prev -Recurse
    }
    $null = New-Item -ItemType Directory -Path $RuntimeRoot -Force
    $files | ForEach-Object { Copy-Item -LiteralPath $_ -Destination $RuntimeRoot -Force }
    [ordered]@{ commit = $commit; installed_utc = (Get-Date).ToUniversalTime().ToString('o')
        files = @($files | ForEach-Object { [ordered]@{file = (Split-Path $_ -Leaf); sha256 = (Get-FileHash $_).Hash} }) } |
        ConvertTo-Json -Depth 4 | Set-Content -LiteralPath (Join-Path $RuntimeRoot 'runtime-seal.json') -Encoding UTF8
    $script = Join-Path $RuntimeRoot 'Invoke-SasSilentAudioRecovery.ps1'
    $action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument ("--headless powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$script`" -Target `"$Target`" -AllowRecover")
    $triggers = @((New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 2)), (New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME))
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 3) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
    $null = Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggers -Settings $settings -Principal $principal -Force
}
[pscustomobject]@{Status='INSTALLED'; Commit=$commit; Runtime=$RuntimeRoot; Task=$TaskName} | ConvertTo-Json -Compress
