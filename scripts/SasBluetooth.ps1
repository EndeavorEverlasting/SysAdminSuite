[CmdletBinding()]
param(
    [Parameter(Position=0)][ValidateSet('capabilities','inspect','list','profile-save','profile-list','restore','watch','audio-status','audio-disconnect','pair','ensure-service','restart','reenumerate','prepare')][string]$Command='capabilities',
    [string]$ExactName,[string]$DeviceId,[string]$ServiceName,[string]$InstanceId,[string]$Destination,
    [switch]$NoEvidenceFile,
    [switch]$RequireAudioRender,
    [ValidateRange(10,3600)][int]$IntervalSeconds=30
)
$ErrorActionPreference='Stop'
function Get-SasBluetoothAudioContainer($Device) {
    if ($Device.DeviceId -notmatch '(?i)^Bluetooth#Bluetooth[^-]*-(?<address>(?:[0-9a-f]{2}:){5}[0-9a-f]{2})$') {
        throw 'CLASSIC_AUDIO_ID_NOT_RESOLVED'
    }
    $address = $Matches.address.Replace(':', '')
    $parents = @(Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue |
        Where-Object InstanceId -Like "BTHENUM\DEV_$address\*")
    if ($parents.Count -ne 1) { throw 'CLASSIC_AUDIO_PARENT_NOT_OBSERVED' }
    $container = (Get-PnpDeviceProperty -InstanceId $parents[0].InstanceId -KeyName DEVPKEY_Device_ContainerId).Data
    if (!$container -or $container -eq [guid]::Empty) { throw 'CLASSIC_AUDIO_CONTAINER_NOT_OBSERVED' }
    [guid]$container
}

function Invoke-SasBluetoothAudioControl($Device, [string]$Run) {
    $container = Get-SasBluetoothAudioContainer $Device
    $previous = $null
    do {
        $before = [SasBluetoothAudio]::Run($container, 'status')
        $request = $null
        $after = $before
        if (($Command -eq 'audio-disconnect' -and $before -eq 'AUDIO_RENDER_ACTIVE') -or
            ($Command -in 'restore','watch' -and $before -eq 'AUDIO_RENDER_UNPLUGGED')) {
            $action = if ($Command -eq 'audio-disconnect') { 'disconnect' } else { 'connect' }
            $expected = if ($action -eq 'connect') { 'AUDIO_RENDER_ACTIVE' } else { 'AUDIO_RENDER_UNPLUGGED' }
            $request = [SasBluetoothAudio]::Run($container, $action)
            $after = [SasBluetoothAudio]::Run($container, 'status')
            if ($request -in 'AUDIO_RECONNECT_REQUESTED','AUDIO_DISCONNECT_REQUESTED') {
                $deadline = [Diagnostics.Stopwatch]::StartNew()
                while ($after -ne $expected -and $deadline.Elapsed.TotalSeconds -lt 15) {
                    Start-Sleep -Milliseconds 500
                    $after = [SasBluetoothAudio]::Run($container, 'status')
                }
            }
        }

        if ($request -or $after -ne $previous) {
            $result = [ordered]@{
                Schema = 'sas-bluetooth-audio-control/v1'
                TimestampUtc = [DateTime]::UtcNow.ToString('o')
                Name = $Device.Name
                Before = $before
                Request = $request
                After = $after
            }
            $json = $result | ConvertTo-Json -Compress
            Add-Content -LiteralPath (Join-Path $Run 'results.jsonl') -Value $json -Encoding UTF8
            $json
        }
        $previous = $after
        if ($Command -ne 'watch') {
            if ($Command -eq 'audio-disconnect') {
                if ($after -ne 'AUDIO_RENDER_UNPLUGGED') { exit 2 }
            } elseif ($Command -ne 'audio-status' -and $after -ne 'AUDIO_RENDER_ACTIVE') { exit 2 }
            return
        }
        Start-Sleep -Seconds $IntervalSeconds
    } while ($true)
}

function Invoke-SasBluetoothProfileCommand {
    Import-Module (Join-Path $PSScriptRoot 'SasBluetoothProfile.psm1') -Force
    $localData = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $localData) { throw 'LOCAL_USER_PROFILE_REQUIRED' }
    $profileRoot = Join-Path $localData 'SysAdminSuite\Bluetooth'
    $profilePath = Join-Path $profileRoot 'device-profile.json'

    if ($Command -eq 'profile-list') {
        ConvertTo-Json -InputObject @(Read-SasBluetoothProfile $profilePath) -Depth 5
        return
    }
    if ([Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0) {
        throw 'INTERACTIVE_USER_SESSION_REQUIRED'
    }
    if ($Command -eq 'profile-save') {
        if ($ExactName) { throw 'PROFILE_SAVE_USE_DEVICE_ID_OR_CAPTURE_ALL' }
        $null = New-Item -ItemType Directory -Path $profileRoot -Force
        $run = Join-Path $localData ('SysAdminSuite\Evidence\Bluetooth\capture-' + [guid]::NewGuid().ToString('N'))
        $null = New-Item -ItemType Directory -Path $run -Force
        Import-SasBluetoothHelper $run
        $mappings = [SasBluetoothPairing]::List().GetAwaiter().GetResult()
        Save-SasBluetoothProfile $profilePath $mappings $DeviceId | ConvertTo-Json -Depth 5
        return
    }

    $device = Select-SasBluetoothProfileDevice @(Read-SasBluetoothProfile $profilePath) $DeviceId $ExactName
    $run = Join-Path $localData ('SysAdminSuite\Evidence\Bluetooth\' + $Command + '-' + [guid]::NewGuid().ToString('N'))
    if ($Command -eq 'audio-status') {
        $null = New-Item -ItemType Directory -Path $run -Force
        Import-SasBluetoothHelper $run
        Invoke-SasBluetoothAudioControl $device $run
        return
    }
    try {
        # Keep a one-shot restore from racing a running watch in this user profile.
        $lock = [IO.File]::Open((Join-Path $profileRoot 'recovery.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [IO.IOException] {
        throw 'BLUETOOTH_RECOVERY_LOCK_UNAVAILABLE: stop the other restore or watch and try again.'
    }
    try {
        $null = New-Item -ItemType Directory -Path $run -Force
        Import-SasBluetoothHelper $run
        if ($RequireAudioRender -or $Command -eq 'audio-disconnect') {
            Invoke-SasBluetoothAudioControl $device $run
            return
        }
        $observe = { param($id) [SasBluetoothPairing]::Observe($id).GetAwaiter().GetResult() }
        $reconnect = { param($id) [SasBluetoothPairing]::Reconnect($id).GetAwaiter().GetResult() }
        $pair = { param($id) [SasBluetoothPairing]::PairSaved($id).GetAwaiter().GetResult() }
        $lastStatus = $null
        do {
            $result = Invoke-SasBluetoothSavedDevice $device ($Command -eq 'restore') $observe $reconnect $pair
            # Record state changes and actual attempts, without retaining idle polls.
            if ($result.Status -ne $lastStatus -or $result.Action -in 'PAIR', 'RECONNECT') {
                $result | Add-Member -NotePropertyName Evidence -NotePropertyValue $run
                $json = ConvertTo-Json -InputObject $result -Depth 5 -Compress
                Add-Content -LiteralPath (Join-Path $run 'results.jsonl') -Value $json -Encoding UTF8
                $json
            }
            $lastStatus = $result.Status
            if ($Command -eq 'restore') {
                if ($lastStatus -notin 'ALREADY_CONNECTED','CONNECTED_OBSERVED') { exit 2 }
                return
            }
            Start-Sleep -Seconds $IntervalSeconds
        } while ($true)
    } finally {
        $lock.Dispose()
    }
}

try {
    if ($RequireAudioRender -and $Command -notin 'restore','watch') { throw 'AUDIO_RENDER_REQUIRES_RESTORE_OR_WATCH' }
    Import-Module (Join-Path $PSScriptRoot 'SasBluetoothRuntime.psm1') -Force
    $root=Split-Path $PSScriptRoot -Parent
    if(Test-Path -LiteralPath (Join-Path $root 'bluetooth-bundle.json')){$null=Test-SasBluetoothBundle $root}
    if ($Command -in 'profile-save','profile-list','restore','watch','audio-status','audio-disconnect') {
        Invoke-SasBluetoothProfileCommand
        exit 0
    }
    switch($Command) {
        'capabilities' {Get-SasBluetoothCapabilities | ConvertTo-Json -Depth 5}
        'prepare' {& (Join-Path $PSScriptRoot 'Prepare-BluetoothPeripheralBundle.ps1') -Destination $Destination; exit $LASTEXITCODE}
        'pair' {
            if([string]::IsNullOrWhiteSpace($ExactName)){throw 'EXACT_DEVICE_NAME_REQUIRED'}
            $states=@(Get-Service bthserv,BluetoothUserService_* -ErrorAction Stop)
            $userServices=@($states|Where-Object {$_.Name -like 'BluetoothUserService_*'})
            if($ServiceName){$userServices=@($userServices|Where-Object {$_.Name -eq $ServiceName})}
            if($userServices.Count -ne 1){throw 'EXACT_USER_SERVICE_REQUIRED: select the intended signed-in user service using -ServiceName.'}
            $selected=@($states|Where-Object {$_.Name -eq 'bthserv'})+$userServices
            if(@($selected|Where-Object {$_.Status -ne 'Running'}).Count) {
                & (Join-Path $PSScriptRoot 'Invoke-BluetoothPeripheralRecovery.ps1') -Action EnsureServices -ServiceName $ServiceName
                if($LASTEXITCODE -ne 0){exit $LASTEXITCODE}
            }
            & (Join-Path $PSScriptRoot 'Add-BluetoothMouse.ps1') -ExactName $ExactName -DeviceId $DeviceId
            exit $LASTEXITCODE
        }
        'list' {
            $run=Join-Path $env:LOCALAPPDATA ('SysAdminSuite\Evidence\Bluetooth\list-'+[guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory -Path $run -Force | Out-Null
            Import-SasBluetoothHelper $run
            $mappings=[SasBluetoothPairing]::List().GetAwaiter().GetResult()
            if ($NoEvidenceFile) {
                ConvertTo-Json -InputObject @($mappings) -Depth 5
            } else {
                ConvertTo-Json -InputObject @($mappings) -Depth 5 | Tee-Object -FilePath (Join-Path $run 'mappings.json')
            }
        }
        default {
            $actions=@{inspect='Inspect';'ensure-service'='EnsureServices';restart='RestartAdapter';reenumerate='ReenumerateAdapter'}
            & (Join-Path $PSScriptRoot 'Invoke-BluetoothPeripheralRecovery.ps1') -Action $actions[$Command] -InstanceId $InstanceId -ServiceName $ServiceName
            exit $LASTEXITCODE
        }
    }
} catch {
    @{Status='UNAVAILABLE';Error=$_.Exception.Message;SecurityPolicyChanged=$false} | ConvertTo-Json
    exit 1
}
