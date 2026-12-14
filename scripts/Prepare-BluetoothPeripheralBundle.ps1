[CmdletBinding()]
param([Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$Destination)
$ErrorActionPreference='Stop'
Import-Module (Join-Path $PSScriptRoot 'SasBluetoothRuntime.psm1') -Force
$root=Split-Path $PSScriptRoot -Parent
$files=@('SasBluetooth.cmd','Add-BluetoothMouse.cmd','Recover-BluetoothPeripheral.cmd','Install-BluetoothPeripheralRelease.cmd','scripts/SasBluetooth.ps1','scripts/SasBluetoothProfile.psm1','scripts/Add-BluetoothMouse.ps1','scripts/Invoke-BluetoothPeripheralRecovery.ps1','scripts/SasBluetoothRuntime.psm1','scripts/SasBluetoothPairing.cs','scripts/Install-BluetoothPeripheralRelease.ps1','scripts/Prepare-BluetoothPeripheralBundle.ps1','scripts/Get-SasBluetoothAudioPath.ps1','scripts/SasBluetoothAudioPath.cs','scripts/Invoke-SasBluetoothSilentAudioEnsureVolume.ps1','scripts/SasBluetoothAudioEnsureVolume.cs','scripts/Invoke-SasBluetoothSilentAudioKick.ps1','scripts/SasBluetoothAudioKick.cs','scripts/Invoke-SasBluetoothSilentAudioDefaultFlip.ps1','scripts/SasBluetoothAudioDefaultFlip.cs','scripts/Invoke-SasBluetoothSilentAudioMediaRestart.ps1','scripts/Invoke-SasBluetoothSilentAudioAcousticProbe.ps1','scripts/SasBluetoothAudioAcousticProbe.cs','scripts/Invoke-SasBluetoothSilentAudioRecover.ps1','scripts/SasBluetoothAudioTransportBounce.cs','scripts/Invoke-SasBluetoothSilentAudioTransportBounce.ps1')
$sourceCommit=$null
if(-not (Test-Path -LiteralPath (Join-Path $root '.git'))){throw 'PREPARATION_REQUIRES_TRACKED_SOURCE_CHECKOUT'}
$sourceCommit=& git -C $root rev-parse HEAD
    if($LASTEXITCODE -ne 0){throw 'PREPARATION_SOURCE_UNPROVEN'}
    $dirty=& git -C $root status --porcelain --untracked-files=no
    if($LASTEXITCODE -ne 0 -or $dirty){throw 'COMMIT_PREPARATION_SOURCE_FIRST'}
    $null=& git -C $root ls-files --error-unmatch -- @files 2>&1
    if($LASTEXITCODE -ne 0){throw 'ALL_BUNDLE_SOURCES_MUST_BE_TRACKED'}
if(Test-Path -LiteralPath $Destination){throw 'Destination must be new; existing deployments are never overwritten.'}
$destinationPath=[IO.Path]::GetFullPath($Destination)
New-Item -ItemType Directory -Path $destinationPath -ErrorAction Stop | Out-Null
New-Item -ItemType Directory -Path (Join-Path $destinationPath 'scripts'),(Join-Path $destinationPath 'runtime') | Out-Null
foreach($file in $files){Copy-Item -LiteralPath (Join-Path $root $file) -Destination (Join-Path $destinationPath $file)}
$null=New-SasBluetoothHelper (Join-Path $destinationPath 'runtime\SasBluetoothPairing.dll')
$files+='runtime/SasBluetoothPairing.dll'
$hashes=@(foreach($file in $files){@{Path=$file;SHA256=(Get-SasBluetoothHash (Join-Path $destinationPath $file))}})
@{Schema='sas-bluetooth-bundle/v2';SourceCommit=$sourceCommit;PreparedAt=(Get-Date).ToString('o');HostRuntime='Windows 10/11 x64, Windows PowerShell 5.1, approved .NET Framework/WinRT execution';TargetSDKRequired=$false;Files=$hashes} | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $destinationPath 'bluetooth-bundle.json')
$null=Test-SasBluetoothBundle $destinationPath
@{Status='PREPARED_NOT_TARGET_CERTIFIED';Destination=$destinationPath;EntryPoint='SasBluetooth.cmd';SecurityPolicyChanged=$false} | ConvertTo-Json
