[CmdletBinding()]
param(
    [ValidateRange(1, 120)][int]$EventMinutes = 30,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')
)
$ErrorActionPreference = 'Stop'
# Capture only; private host evidence is never published to Git.
$privateRoot = [IO.Path]::GetFullPath((Join-Path $env:LOCALAPPDATA 'SysAdminSuite\Evidence\Bluetooth')).TrimEnd('\')
$destination = [IO.Path]::GetFullPath($OutputRoot).TrimEnd('\')
if(-not ($destination.Equals($privateRoot,[StringComparison]::OrdinalIgnoreCase) -or
          $destination.StartsWith(($privateRoot + '\'),[StringComparison]::OrdinalIgnoreCase))) {
    throw 'PRIVATE_EVIDENCE_ROOT_REQUIRED'
}
if(-not (Test-Path -LiteralPath $destination)) {
    $null = New-Item -ItemType Directory -Path $destination -Force
}
$errorsFound = New-Object System.Collections.Generic.List[string]
$readings = @()
try {
    Add-Type -Path (Join-Path $PSScriptRoot 'SasBluetoothAudioPath.cs') -ErrorAction Stop
    $readings = @([SasBluetoothAudioPath]::Capture())
} catch { $errorsFound.Add('CORE_AUDIO_PROBE: ' + $_.Exception.Message) }
$devices = @()
try {
    $devices = @(Get-PnpDevice -PresentOnly -ErrorAction Stop | Where-Object {
        $_.Class -in @('AudioEndpoint','Media','Bluetooth')
    } | Select-Object Class,FriendlyName,Status,Problem,InstanceId)
} catch { $errorsFound.Add('PNP_INVENTORY: ' + $_.Exception.Message) }
$services = @()
try {
    $services = @(Get-Service -Name Audiosrv,AudioEndpointBuilder,bthserv,BluetoothUserService_* -ErrorAction SilentlyContinue |
        Select-Object Name,@{Name='Status';Expression={[string]$_.Status}},@{Name='StartType';Expression={[string]$_.StartType}})
} catch { $errorsFound.Add('SERVICE_INVENTORY: ' + $_.Exception.Message) }
$events = @()
try {
    $events = @(Get-WinEvent -FilterHashtable @{
        LogName='System'; StartTime=(Get-Date).AddMinutes(-$EventMinutes)
    } -ErrorAction Stop | Where-Object {
        $_.ProviderName -match 'Bluetooth|BTH|Audio|Kernel-PnP|Service Control Manager'
    } | Select-Object -First 80 TimeCreated,ProviderName,Id,LevelDisplayName)
} catch {
    # An empty window is complete coverage with zero matching events, not a collector failure.
    if($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound*') {
        $errorsFound.Add('SYSTEM_EVENT_COVERAGE: ' + $_.Exception.Message)
    }
}
$result = [ordered]@{
    schema = 'sas.bluetooth-audio-path-observation/v1'
    capture_utc = (Get-Date).ToUniversalTime().ToString('o')
    effect = 'LOCAL_READ_ONLY'
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
    meter_meaning = 'SAMPLE_ONLY_NOT_PHYSICAL_SOUND_PROOF'
    default_output_roles = $readings
    related_pnp = $devices
    services = $services
    recent_system_events = $events
    partial_errors = @($errorsFound)
}
$file = Join-Path $destination ('audio-path-' + [guid]::NewGuid().ToString('N') + '.json')
$result | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $file -Encoding UTF8
$roleErrors = @($readings | Where-Object { -not [string]::IsNullOrWhiteSpace($_.Error) })
$captureStatus = if($errorsFound.Count -gt 0 -or $roleErrors.Count -gt 0 -or $readings.Count -eq 0) { 'PARTIAL_EVIDENCE' } else { 'CAPTURED_PRIVATE' }
[pscustomobject]@{Status=$captureStatus;Evidence=$file;Effect='NONE';Roles=$readings.Count;PartialErrors=($errorsFound.Count + $roleErrors.Count)} |
    ConvertTo-Json -Compress
