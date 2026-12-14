#Requires -Version 5.1
<#
.SYNOPSIS
  Association-preserving Classic Bluetooth ACL disconnect/reconnect for a silent speaker.

.DESCRIPTION
  Bypasses ALREADY_CONNECTED restore no-op by disconnecting the link (not the pairing),
  then forcing RFCOMM service discovery reconnect. Targets one exact friendly name only.
#>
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

$cs = Join-Path $PSScriptRoot 'SasBluetoothAudioTransportBounce.cs'
$framework = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319'
$gac = Join-Path $env:SystemRoot 'Microsoft.NET\assembly\GAC_MSIL'
$winmd = @(Get-ChildItem -Path "${env:ProgramFiles(x86)}\Windows Kits\10\UnionMetadata\*\Windows.winmd" -ErrorAction SilentlyContinue |
    Where-Object { $_.Directory.Name -match '^\d+\.\d+\.\d+\.\d+$' } |
    Sort-Object @{ e = { [version]$_.Directory.Name } } -Descending |
    Select-Object -First 1)
if ($winmd.Count -ne 1) { throw 'PREPARED_RUNTIME_REQUIRED: Windows.winmd missing for transport bounce compile.' }
$dll = Join-Path $destination ('SasBluetoothAudioTransportBounce-' + [guid]::NewGuid().ToString('N') + '.dll')
$refs = @(
    $winmd[0].FullName,
    (Join-Path $framework 'System.Runtime.WindowsRuntime.dll'),
    (Join-Path $gac 'System.Runtime\v4.0_4.0.0.0__b03f5f7f11d50a3a\System.Runtime.dll'),
    (Join-Path $gac 'System.Runtime.InteropServices.WindowsRuntime\v4.0_4.0.0.0__b03f5f7f11d50a3a\System.Runtime.InteropServices.WindowsRuntime.dll')
)
$args = @('/nologo', '/target:library', "/out:$dll") + @($refs | ForEach-Object { '/r:' + $_ }) + @($cs)
$csc = & (Join-Path $framework 'csc.exe') @args 2>&1
if ($LASTEXITCODE -ne 0) {
    throw ('SILENT_AUDIO_TRANSPORT_BOUNCE_COMPILE_FAILED: ' + ($csc -join ' '))
}
Add-Type -Path $dll

# PnP address fallback when WinRT name enumeration misses a Connected Classic speaker.
$addressHex = $null
$pnp = @(Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object {
    $_.FriendlyName -eq $ExactFriendlyName -and $_.InstanceId -match 'BTHENUM\\DEV_([0-9A-Fa-f]{12})'
})
if ($pnp.Count -ge 1 -and $pnp[0].InstanceId -match 'BTHENUM\\DEV_([0-9A-Fa-f]{12})') {
    $addressHex = $Matches[1]
}
$bounce = [SasBluetoothAudioTransportBounce]::BounceExactClassicOrAddress($ExactFriendlyName, $addressHex)

$receipt = [ordered]@{
    schema = $bounce.Schema
    effect = $bounce.Effect
    status = $bounce.Status
    exact_friendly_name = $bounce.ExactName
    device_id_present = $bounce.DeviceIdPresent
    bluetooth_address_hex = $bounce.BluetoothAddressHex
    before_connection = $bounce.BeforeConnection
    after_disconnect = $bounce.AfterDisconnect
    reconnect_discovery = $bounce.ReconnectDiscovery
    after_reconnect = $bounce.AfterReconnect
    disconnect_win32 = $bounce.DisconnectWin32
    error = $bounce.Error
    radio_reset = $false
    unpair = $false
    audible_playback = 'UNVERIFIED_REQUIRES_OPERATOR_WITNESS'
    bypass_already_connected = $true
    next_if_still_silent = 'PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE'
}
$file = Join-Path $destination ('silent-audio-transport-bounce-' + [guid]::NewGuid().ToString('N') + '.json')
$receipt | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $file -Encoding UTF8

[pscustomobject]@{
    Status = $bounce.Status
    Evidence = $file
    Effect = $bounce.Effect
    Before = $bounce.BeforeConnection
    After = $bounce.AfterReconnect
    Error = $bounce.Error
} | ConvertTo-Json -Compress

if ($bounce.Status -ne 'TRANSPORT_BOUNCE_COMPLETED_AWAITING_AUDIBLE_WITNESS') { exit 1 }
exit 0
