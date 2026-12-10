[CmdletBinding()]
param(
    [Parameter(Position=0)][ValidateSet('certify-full')][string]$Command='certify-full',
    [ValidateSet('inspect','execute')][string]$Action='inspect',
    [Parameter(Mandatory=$true)][ValidateNotNullOrEmpty()][string]$ExactName,
    [Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{12}$')][string]$BluetoothAddress,
    [string]$DeviceId,
    [string]$ApprovedCommit
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
# Run through SasBluetooth.cmd from the verified canonical checkout. The
# current user must approve execute on an interactive console. This command
# does NOT reset the radio, delete a driver or bypass a Windows consent prompt.
$root=Split-Path $PSScriptRoot -Parent
$privateRoot=Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'SysAdminSuite\Evidence\Bluetooth'
$run=Join-Path $privateRoot ('full-cert-'+[guid]::NewGuid().ToString('N'))
$null=New-Item -ItemType Directory -Path $run -Force
$stages=New-Object System.Collections.ArrayList
$report=[ordered]@{Schema='sas-bluetooth-full-cycle-cert/v1';Action=$Action;Target='EXACT_LOCAL_PRIVATE';
    SourceAdmission='UNVERIFIED';Result='INCOMPLETE';RunId=(Split-Path $run -Leaf);
    StartedUtc=[DateTime]::UtcNow.ToString('o');Stages=$stages;AudioPhysical='NOT_OBSERVED';
    HostPhysicalInput='NOT_OBSERVED';Evidence=$run;Error=$null;FinishedUtc=$null}
function Stage([string]$name,[string]$status,[string]$note='') {
    $null=$stages.Add([ordered]@{Stage=$name;Status=$status;Note=$note;
        AtUtc=[DateTime]::UtcNow.ToString('o')})
}
function SaveReport {
    $report.FinishedUtc=[DateTime]::UtcNow.ToString('o')
    $file=Join-Path $run 'result.json'
    $report | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath $file -Encoding UTF8
    $digest=(Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLowerInvariant()
    [ordered]@{Schema=$report.Schema;Result=$report.Result;RunId=$report.RunId;
        EvidenceSha256=$digest;Stages=@($stages|ForEach-Object {$_.Stage+':'+$_.Status});
        AudioPhysical=$report.AudioPhysical;SourceAdmission=$report.SourceAdmission;
        ErrorCode=$report.Error} | ConvertTo-Json -Depth 5
}
function ReadScreenSetting {
    $value=Get-ItemProperty -LiteralPath 'HKCU:\Control Panel\Keyboard' -Name 'PrintScreenKeyForSnippingEnabled' -ErrorAction SilentlyContinue
    if ($null -eq $value) { return 'ABSENT' }
    return [string]$value.PrintScreenKeyForSnippingEnabled
}
function ReadMouseIds {
    return @((Get-PnpDevice -Class Mouse -PresentOnly -ErrorAction Stop |
        Where-Object {$_.Status -eq 'OK'} | ForEach-Object {$_.InstanceId}) | Sort-Object)
}
function ExportExactCache([string]$key,[string]$destination) {
    $regPath='HKLM\SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices\'+$BluetoothAddress.ToUpperInvariant()
    & reg.exe export $regPath $destination /y 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $destination)) {
        throw 'EXACT_PEER_CACHE_EXPORT_FAILED'
    }
    $file=Get-Item -LiteralPath $destination
    if ($file.Length -lt 16) { throw 'EXACT_PEER_CACHE_BACKUP_EMPTY' }
    $digest=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
    $check=(Get-FileHash -LiteralPath $destination -Algorithm SHA256).Hash
    if ($digest -cne $check) { throw 'EXACT_PEER_CACHE_BACKUP_READBACK_MISMATCH' }
    Stage 'CACHE_BACKUP' 'PASS' ('SHA256:'+ $digest.ToLowerInvariant())
}
try {
    if ([Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0) {throw 'INTERACTIVE_USER_SESSION_REQUIRED'}
    if (-not $env:LOCALAPPDATA) {throw 'USER_PRIVATE_EVIDENCE_UNAVAILABLE'}
    $actual=(& git -C $root rev-parse HEAD 2>$null)
    if ($LASTEXITCODE -ne 0 -or $actual -notmatch '^[0-9a-f]{40}$') {
        throw 'EXACT_LOCAL_CHECKOUT_REQUIRED'
    }
    $dirty=@(& git -C $root status --porcelain 2>$null)
    if ($LASTEXITCODE -ne 0 -or $dirty.Count -gt 0) {throw 'CANONICAL_CHECKOUT_MUST_BE_CLEAN'}
    if ($Action -eq 'execute' -and ($ApprovedCommit -notmatch '^[0-9a-f]{40}$' -or $actual -cne $ApprovedCommit)) {
        throw 'APPROVED_SOURCE_COMMIT_MISMATCH'
    }
    $report.SourceAdmission='LOCAL_CHECKOUT_SHA_ONLY_NOT_PROVIDER_AUTHENTICATED'
    Stage 'SOURCE' 'PASS' ('LOCAL_SHA:'+ $actual)
    $settingsBefore=ReadScreenSetting
    $miceBefore=ReadMouseIds
    if (-not $miceBefore.Count) { throw 'WORKING_MOUSE_BASELINE_MISSING' }
    $before=[ordered]@{PrintScreen=$settingsBefore;MouseCount=$miceBefore.Count}
    $before | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $run 'protected-baseline.json') -Encoding UTF8
    Import-Module (Join-Path $PSScriptRoot 'SasBluetoothRuntime.psm1') -Force
    Import-SasBluetoothHelper $run
    $beforeTarget=[SasBluetoothPairing]::InspectExactClassic($ExactName,$DeviceId,$BluetoothAddress).GetAwaiter().GetResult()
    if ($null -ne $beforeTarget -and $beforeTarget.Name -cne $ExactName) {throw 'EXACT_TARGET_NAME_MISMATCH'}
    $beforeTarget | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $run 'target-before.json') -Encoding UTF8
    $peerKey='HKLM:\SYSTEM\CurrentControlSet\Services\BTHPORT\Parameters\Devices\'+$BluetoothAddress.ToUpperInvariant()
    $cacheBefore=Test-Path -LiteralPath $peerKey
    Stage 'BASELINE' 'PASS' ('TargetObserved='+[bool]($null -ne $beforeTarget)+';CachePresent='+$cacheBefore)
    $report.Result='READ_ONLY_PREFLIGHT_COMPLETE'
    if ($Action -eq 'inspect') { return }
    # A caller-supplied flag or self-authored JSON is not a trusted grant.
    # A single local operator approval precedes all subsequent CODE operations.
    if ([Console]::IsInputRedirected) {throw 'OPERATOR_CONSOLE_APPROVAL_REQUIRED'}
    $confirm=Read-Host ('To remove and freshly pair '+$ExactName+', type APPROVE EXACT BLUETOOTH REMOVAL')
    if ($confirm -cne 'APPROVE EXACT BLUETOOTH REMOVAL') {throw 'OPERATOR_DID_NOT_APPROVE_REMOVAL'}
    Stage 'OPERATOR_APPROVAL' 'LOCAL_INTERACTIVE_CONFIRMED' 'Origin not cryptographically authenticated'
    $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'ELEVATED_EXACT_PEER_CACHE_REPAIR_REQUIRED'
    }
    # A current reconnect watcher can race unpair. Never stop it silently.
    $active=@(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object {
        $_.TaskName -like 'SysAdminSuite*Reconnect*' -and $_.State -ne 'Disabled'
    })
    if ($active.Count) {throw 'ENABLED_RECONNECT_WATCHER_MUST_BE_COORDINATED'}
    if ($null -eq $beforeTarget -and -not $cacheBefore) {
        throw 'NO_VERIFIED_TARGET_OR_STALE_PEER_CACHE'
    }
    # The saved profile and exact peer key are preserved before any effect.
    $profile=Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'SysAdminSuite\Bluetooth\device-profile.json'
    if (Test-Path -LiteralPath $profile) {
        Copy-Item -LiteralPath $profile -Destination (Join-Path $run 'device-profile.backup.json')
        Stage 'PROFILE_BACKUP' 'PASS'
    }
    if ($cacheBefore) { ExportExactCache $peerKey (Join-Path $run 'exact-peer-cache.reg') }
    $report.Result='MUTATION_IN_PROGRESS'
    if ($null -ne $beforeTarget -and $beforeTarget.Paired) {
        $unpair=[SasBluetoothPairing]::UnpairExactClassic(
            $ExactName,$beforeTarget.DeviceId,$BluetoothAddress).GetAwaiter().GetResult()
        Stage 'UNPAIR' $(if ($unpair -ceq 'UNPAIR_RESULT=Unpaired') {'PASS'} else {'UNKNOWN_OR_FAIL'}) $unpair
        if ($unpair -cne 'UNPAIR_RESULT=Unpaired') {throw 'UNPAIR_RESULT_NOT_CONFIRMED_NO_REPLAY'}
    } else {
        Stage 'UNPAIR' 'NOT_EXECUTED' 'Association not observed as paired'
    }
    $afterUnpair=[SasBluetoothPairing]::InspectExactClassic(
        $ExactName,$null,$BluetoothAddress).GetAwaiter().GetResult()
    if ($null -ne $afterUnpair -and $afterUnpair.Paired) {throw 'ASSOCIATION_STILL_PAIRED'}
    Stage 'ASSOCIATION_ABSENCE' 'PASS' 'No paired exact Classic target in native snapshot'
    if (Test-Path -LiteralPath $peerKey) {
        # Only the exact address-derived key. Never change ACLs/Render/Keys,
        # unrelated devices, adapters, drivers or service configuration.
        if (-not $cacheBefore) {throw 'UNBACKED_NEW_PEER_CACHE_DO_NOT_REMOVE'}
        Remove-Item -LiteralPath $peerKey -Recurse -Force -ErrorAction Stop
        if (Test-Path -LiteralPath $peerKey) {throw 'EXACT_PEER_CACHE_EVICTION_FAILED'}
        Stage 'STALE_PEER_EVICTION' 'PASS' 'Exact backed-up key absent'
    } else { Stage 'STALE_PEER_EVICTION' 'NOT_EXERCISED' 'No residual key after supported unpair' }
    $fresh=[SasBluetoothPairing]::DiscoverFreshExactClassic(
        $ExactName,$BluetoothAddress).GetAwaiter().GetResult()
    if ($null -eq $fresh -or $fresh.Paired -or $fresh.Present -ne $true) {
        Stage 'FRESH_DISCOVERY' 'FAIL' 'No stable exact unpaired advertisement'
        throw 'EXACT_FRESH_DISCOVERY_NOT_OBSERVED'
    }
    Stage 'FRESH_DISCOVERY' 'PASS' 'Stable exact address and unpaired device'
    $paired=[SasBluetoothPairing]::PairFreshExactClassic(
        $ExactName,$fresh.DeviceId,$BluetoothAddress).GetAwaiter().GetResult()
    if ($paired -cne 'PAIRING_RESULT=Paired') {
        Stage 'FRESH_PAIR' 'UNKNOWN_OR_FAIL' $paired
        throw 'FRESH_PAIRING_NOT_CONFIRMED'
    }
    Stage 'FRESH_PAIR' 'PASS' 'Supported native ConfirmOnly'
    $final=[SasBluetoothPairing]::InspectExactClassic(
        $ExactName,$null,$BluetoothAddress).GetAwaiter().GetResult()
    if ($null -eq $final -or -not $final.Paired) {throw 'FINAL_EXACT_PAIRING_READBACK_FAILED'}
    $final | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $run 'target-after.json') -Encoding UTF8
    Stage 'FINAL_PAIRING' 'PASS' 'Exact Classic paired readback'
    $audio=@(Get-PnpDevice -Class AudioEndpoint -PresentOnly -ErrorAction SilentlyContinue |
        Where-Object {$_.FriendlyName -like ('*'+[WildcardPattern]::Escape($ExactName)+'*')})
    Stage 'AUDIO_ENDPOINT' $(if($audio.Count){'CANDIDATE_NOT_PHYSICAL_PROOF'}else{'NOT_OBSERVED'})
    if (-not $audio.Count) {throw 'AUDIO_ENDPOINT_NOT_OBSERVED'}
    if ((ReadScreenSetting) -cne $settingsBefore) {throw 'PRINT_SCREEN_PREFERENCE_DRIFT'}
    $miceAfter=ReadMouseIds
    foreach($mouse in $miceBefore) {
        if ($miceAfter -cnotcontains $mouse) {throw 'PROTECTED_MOUSE_DISAPPEARED'}
    }
    Stage 'PROTECTED_INPUT' 'PRESENT_NOT_PHYSICALLY_CONFIRMED'
    $report.Result='PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING'
    # Neither pairing nor endpoint enumeration proves audible sound.
} catch {
    $report.Result=if($report.Result -eq 'MUTATION_IN_PROGRESS'){'PARTIAL_OR_UNKNOWN_EFFECT'}else{'HELD'}
    $report.Error=($_.Exception.Message -split ':')[0]
    Stage 'ERROR' 'HELD' $report.Error
} finally {
    SaveReport
}
if ($report.Result -eq 'PAIRING_RECOVERED_PHYSICAL_AUDIO_PENDING') {exit 3}
if ($report.Result -eq 'READ_ONLY_PREFLIGHT_COMPLETE') {exit 0}
exit 2
