#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$base = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Import-Module (Join-Path $base 'scripts/SasDockIncident.psm1') -Force

function Assert-Dock([bool]$Pass, [string]$Case) {
    if (-not $Pass) { throw $Case }
    Write-Output "PASS: $Case"
}

$now = [DateTimeOffset]::Parse('2026-01-15T19:00:00Z')
$window = Resolve-SasDockIncidentWindow -Start '2026-01-15T13:00:00-05:00' -End '2026-01-15T13:03:00-05:00' -Now $now
Assert-Dock ($window.Start.ToString('o') -eq '2026-01-15T18:00:00.0000000Z' -and $window.End.Minute -eq 3) 'Eastern timestamp resolves to the full incident minutes in UTC'
$rolling = Resolve-SasDockIncidentWindow -Now $now
Assert-Dock (($rolling.End - $rolling.Start).TotalMinutes -eq 10 -and $rolling.End -eq $now.UtcDateTime) 'Default lookback is ten minutes'
$invalid = @(
    @{ Start = '2026-01-15T13:00:00'; End = '2026-01-15T13:03:00-05:00' },
    @{ Start = '2026-01-15T13:00:00-05:00'; End = '2026-01-15T12:59:00-05:00' },
    @{ Start = '2026-01-15T10:00:00-05:00'; End = '2026-01-15T13:00:00-05:00' },
    @{ Start = '2026-01-15T13:00:00-05:00'; End = '2026-01-15T14:01:00-05:00' },
    @{ Start = '2026-01-15T13:00:00-05:00' }
)
foreach ($argsForWindow in $invalid) {
    $rejected = $false
    try { $null = Resolve-SasDockIncidentWindow -Now $now @argsForWindow }
    catch { $rejected = $true }
    Assert-Dock $rejected "Invalid window rejected: $($argsForWindow.Start) to $($argsForWindow.End)"
}

function Get-WinEvent {
    [CmdletBinding()]
    param($ListLog, $LogName, [switch]$Oldest, $FilterHashtable, $MaxEvents)
    if ($ListLog) {
        if ($ListLog -eq 'Missing') {
            $PSCmdlet.ThrowTerminatingError([Management.Automation.ErrorRecord]::new([Exception]::new('missing'), 'NoMatchingLogsFound', 'ObjectNotFound', $null))
        }
        return @{ IsEnabled = $ListLog -ne 'Disabled'; RecordCount = 50 }
    }
    if ($Oldest) { return @{ TimeCreated = $window.Start.AddDays(-1) } }
    $script:queriedWindow = $FilterHashtable
    if ($FilterHashtable.LogName -eq 'Empty') {
        $PSCmdlet.WriteError([Management.Automation.ErrorRecord]::new([Exception]::new('empty'), 'NoMatchingEventsFound', 'ObjectNotFound', $null))
        return
    }
    if ($FilterHashtable.LogName -eq 'Partial') {
        $PSCmdlet.WriteError([Management.Automation.ErrorRecord]::new([Exception]::new('message formatting failed'), 'EventLogException', 'ReadError', $null))
    }
    foreach ($record in $fixtureRecords) { $record }
}
$fixtureRecords = @(
    @{ TimeCreated = $window.Start.AddTicks(-1); ProviderName = 'Display'; Id = 4101 },
    @{ TimeCreated = $window.Start; ProviderName = 'Display'; Id = 4101 },
    @{ TimeCreated = $window.Start.AddMinutes(1); ProviderName = 'FixtureUnrelated'; Id = 5 },
    @{ TimeCreated = $window.End.AddTicks(-1); ProviderName = 'BTHUSB'; Id = 17 },
    @{ TimeCreated = $window.End; ProviderName = 'Display'; Id = 4101 }
)
$observed = Get-SasDockEventEvidence -Channel System -Window $window -ProviderPattern 'Display|BTHUSB'
Assert-Dock ($queriedWindow.StartTime -ceq '2026-01-15T18:00:00.0000000Z' -and $queriedWindow.EndTime -ceq '2026-01-15T18:03:00.0010000Z') 'Native event query receives explicit UTC bounds'
Assert-Dock ($observed.Events.Count -eq 2 -and $observed.Events[1].Provider -eq 'BTHUSB') 'Timeline keeps relevant records and excludes the exact end'
Assert-Dock ($observed.OldestRetainedUtc -eq '2026-01-14T18:00:00.0000000Z') 'Oldest retained event is reported independently'
$earlierFixtureRecords = $fixtureRecords
$fixtureRecords = @(
    @{ TimeCreated = $window.Start.AddMinutes(1); ProviderName = 'Microsoft-Windows-TaskScheduler'; Id = 201; Message = 'Task \\Lenovo\\SystemUpdate completed' },
    @{ TimeCreated = $window.Start.AddMinutes(1); ProviderName = 'Microsoft-Windows-TaskScheduler'; Id = 201; Message = 'Task \\Unrelated\\Backup completed' }
)
$updaterTask = Get-SasDockEventEvidence -Channel 'Microsoft-Windows-TaskScheduler/Operational' -Window $window -MessagePattern 'Lenovo|Vantage|System.?Update|Dock'
Assert-Dock ($updaterTask.Events.Count -eq 1 -and $updaterTask.Events[0].Message -match 'Lenovo') 'Scheduled updater tasks are selected by message without treating every scheduled task as Lenovo'
$fixtureRecords = $earlierFixtureRecords
Assert-Dock ((Get-SasDockEventEvidence -Channel Disabled -Window $window).Status -eq 'DISABLED') 'Disabled source is reported'
Assert-Dock ((Get-SasDockEventEvidence -Channel Missing -Window $window).Status -eq 'UNAVAILABLE') 'Missing source is reported'
$empty = Get-SasDockEventEvidence -Channel Empty -Window $window
Assert-Dock ($empty.Status -eq 'READ' -and $empty.Events.Count -eq 0) 'Zero matches retain successful read status'
$partial = Get-SasDockEventEvidence -Channel Partial -Window $window
Assert-Dock ($partial.Status -eq 'QUERY_PARTIAL' -and $partial.Events.Count -gt 0) 'A provider error retains readable event records'

$before = @{ Devices = @{ Status = 'READ'; Items = @([pscustomobject]@{ Key = 'same'; Problem = 'OK' }, [pscustomobject]@{ Key = 'old' }) } }
$after = @{ Devices = @{ Status = 'READ'; Items = @([pscustomobject]@{ Key = 'same'; Problem = 'failed' }, [pscustomobject]@{ Key = 'new' }) } }
$diff = @(Compare-SasDockSnapshot -Before $before -After $after)
Assert-Dock (($diff[0].Changes.State -join ',') -eq 'APPEARED,DISAPPEARED,CHANGED') 'Baseline comparison reports all three changes'

$oldDock = @{ Devices = @{ Status = 'READ'; Items = @(
    [pscustomobject]@{ Key = 'USB\VID_0000&PID_0002\fixture'; Name = 'Unknown USB Device'; Status = 'Error'; Parent = 'USB\hub' }
) } }
$newDock = @{ Devices = @{ Status = 'READ'; Items = @(
    [pscustomobject]@{ Key = 'USB\VID_0000&PID_0002\fixture'; Name = 'Unknown USB Device'; Status = 'Error'; Parent = 'USB\hub'; ParentReadState = 'READ'; LocationPaths = @('PCIROOT(0)#USBROOT(0)#USB(2)') }
) } }
Assert-Dock ((@(Compare-SasDockSnapshot -Before $oldDock -After $newDock)[0].Changes).Count -eq 0) 'Collector metadata additions cannot manufacture historical device state changes'
$newDock.Devices.Items[0].Status = 'OK'
Assert-Dock ((@(Compare-SasDockSnapshot -Before $oldDock -After $newDock)[0].Changes)[0].State -eq 'CHANGED') 'Historical status change still detected despite new collector metadata'
$newDock.Devices.Items[0].Status = 'Error'
$newDock.Devices.Items[0].PSObject.Properties.Remove('Parent')
Assert-Dock ((@(Compare-SasDockSnapshot -Before $oldDock -After $newDock)[0].Changes)[0].State -eq 'NOT_COMPARABLE') 'Missing previously recorded parent property is unknown, never a device mutation'

$after.Devices.Status = 'QUERY_FAILED'
$diff = @(Compare-SasDockSnapshot -Before $before -After $after)
Assert-Dock ($diff[0].Status -eq 'NOT_COMPARABLE' -and $diff[0].Changes.Count -eq 0) 'Failed snapshot cannot imply disappearance'


# Floor-to-finish Windows source contract: no causal attribution from co-timed events alone.
$eventAt = '2026-01-15T18:01:00Z'
$fixture = [pscustomobject]@{
    Schema = 'sas-dock-incident/v1'
    EventWindow = @{ StartUtc = '2026-01-15T18:00:00Z'; EndUtcExclusive = '2026-01-15T18:03:00Z' }
    EventSources = @(
        [pscustomobject]@{ Channel = 'System'; Status = 'READ'; OldestRetainedUtc = '2026-01-14T18:00:00Z' },
        [pscustomobject]@{ Channel = 'Microsoft-Windows-TaskScheduler/Operational'; Status = 'READ'; OldestRetainedUtc = '2026-01-14T18:00:00Z' }
    )
    Timeline = @(
        [pscustomobject]@{ TimeUtc = $eventAt; Channel = 'System'; Provider = 'Microsoft-Windows-USB-USBHUB3'; EventId = 43; RecordId = 8; Message = 'USB device not recognized, descriptor request failed' },
        [pscustomobject]@{ TimeUtc = $eventAt; Channel = 'Microsoft-Windows-TaskScheduler/Operational'; Provider = 'Microsoft-Windows-TaskScheduler'; EventId = 201; RecordId = 9; Message = 'Lenovo Vantage task completed' },
        [pscustomobject]@{ TimeUtc = $eventAt; Channel = 'Microsoft-Windows-WindowsUpdateClient/Operational'; Provider = 'Microsoft-Windows-WindowsUpdateClient'; EventId = 19; RecordId = 10; Message = 'Install successful' },
        [pscustomobject]@{ TimeUtc = $eventAt; Channel = 'Microsoft-Windows-TaskScheduler/Operational'; Provider = 'Microsoft-Windows-TaskScheduler'; EventId = 201; RecordId = 11; Message = 'Backup task completed' }
    )
    SetupApi = [pscustomobject]@{ Status = 'READ'; Sections = @([pscustomobject]@{
        TimeUtc = $eventAt; Header = 'Device Install (Hardware initiated) - USB\TEST'; ExitStatus = 'SUCCESS'
    }) }
}
$assessment = Get-SasDockUsbDriverAssessment -Receipt $fixture
Assert-Dock ($assessment.Schema -eq 'sas-dock-usb-driver-assessment/v1' -and
    $assessment.SignalKinds.Count -eq 4 -and $assessment.Signals.Count -eq 4) 'Correlate independent USB, Lenovo task, Windows Update, and SetupAPI signals'
Assert-Dock ($assessment.CausalAttribution -eq 'UNRESOLVED' -and
    $assessment.DriverPackageChanged -eq 'NOT_ESTABLISHED' -and
    $assessment.LenovoInitiator -eq 'NOT_ESTABLISHED' -and
    -not $assessment.MutationAuthorized) 'Multiple same-minute signals never grant attribution or driver mutation'
Assert-Dock ($assessment.Signals.RecordId -notcontains 11 -and
    $assessment.PhysicalBluetoothAcceptance -eq 'NOT_OBSERVED_BY_COLLECTOR') 'Unrelated task excluded, device acceptance never inferred'
$fixture.EventSources[0].Status = 'DISABLED'
$partialAssessment = Get-SasDockUsbDriverAssessment -Receipt $fixture
Assert-Dock ($partialAssessment.Coverage -eq 'PARTIAL' -and $partialAssessment.CausalAttribution -eq 'UNRESOLVED') 'Disabled channels remain partial evidence without false cause'
$fixture.EventSources[0].Status = 'READ'
$fixture.EventSources[0].OldestRetainedUtc = '2026-01-15T18:01:00Z'
Assert-Dock ((Get-SasDockUsbDriverAssessment -Receipt $fixture).Coverage -eq 'PARTIAL') 'Rolled-over log leaves unobserved start interval'
$fixture.EventSources[0].OldestRetainedUtc = '2026-01-14T18:00:00Z'
$fixture.Timeline = @()
$fixture.SetupApi.Sections = @()
$emptyAssessment = Get-SasDockUsbDriverAssessment -Receipt $fixture
Assert-Dock ($emptyAssessment.Signals.Count -eq 0 -and $emptyAssessment.CausalAttribution -eq 'UNRESOLVED' -and
    $emptyAssessment.NextReadOnlyGate -match 'no matching record is not proof') 'Empty evidence does not imply incident absent'
$badReceiptRejected = $false
try { $null = Get-SasDockUsbDriverAssessment -Receipt @{ Schema = 'unrelated/v1' } }
catch { $badReceiptRejected = $true }
Assert-Dock $badReceiptRejected 'Unrelated receipt schema is rejected rather than attributed'


# No unplugging or vendor inference: an anonymous descriptor-failure node is
# traced through retained PnP parents, siblings and LocationPaths only.
$topologyNodes = @(
    [pscustomobject]@{ Key='USB\VID_0000&PID_0002\fault'; Parent='USB\VID_1A40&PID_0101\hub'; Name='Unknown USB Device (Device Descriptor Request Failed)'; Status='Error'; ParentReadState='READ'; LocationPaths=@('PCIROOT(0)#USBROOT(0)#USB(2)') },
    [pscustomobject]@{ Key='USB\VID_1234&PID_5678\sibling'; Parent='USB\VID_1A40&PID_0101\hub'; Name='Unrelated dock sibling'; Status='OK'; ParentReadState='READ'; LocationPaths=@() },
    [pscustomobject]@{ Key='USB\VID_1A40&PID_0101\hub'; Parent='USB\VID_17EF&PID_30D5\lenovo'; Name='Terminus hub'; Status='OK'; ParentReadState='READ'; LocationPaths=@() },
    [pscustomobject]@{ Key='USB\VID_17EF&PID_30D5\lenovo'; Parent=$null; Name='Lenovo hub'; Status='OK'; ParentReadState='READ'; LocationPaths=@() }
)
$topology = Get-SasDockUsbTopologyTrace -Devices $topologyNodes
Assert-Dock ($topology.Schema -eq 'sas-dock-usb-topology-trace/v1' -and
    $topology.FaultNodes.Count -eq 1 -and
    $topology.FaultNodes[0].Chain.Count -eq 3 -and
    $topology.FaultNodes[0].ChainState -eq 'ROOT_REACHED') 'Present and ghost USB parent ancestry follows precise PnP links'
$duplicateNodes = @(
    [pscustomobject]@{ Key = 'USB\VID_0000&PID_0002\duplicate'; Parent = $null; ParentReadState = 'UNAVAILABLE'; Name = 'Unknown USB Device'; Status = 'Error'; LocationPaths = @() },
    [pscustomobject]@{ Key = 'USB\VID_0000&PID_0002\duplicate'; Parent = 'USB\VID_1A40&PID_0101\hub'; ParentReadState = 'READ'; Name = 'Unknown USB Device'; Status = 'Error'; LocationPaths = @('USB(2)') },
    [pscustomobject]@{ Key = 'USB\VID_1A40&PID_0101\hub'; Parent = $null; ParentReadState = 'READ'; Name = 'Terminus hub'; Status = 'OK'; LocationPaths = @() }
)
$dupTrace = Get-SasDockUsbTopologyTrace -Devices $duplicateNodes
Assert-Dock ($dupTrace.FaultNodes.Count -eq 1 -and $dupTrace.FaultNodes[0].Chain.Count -eq 2 -and
    $dupTrace.FaultNodes[0].Chain[0].ParentReadState -eq 'READ' -and
    $dupTrace.FaultNodes[0].Chain[0].Parent -eq 'USB\VID_1A40&PID_0101\hub') 'Duplicate instance chooses complete parent read without mixing observations'
Assert-Dock ($topology.FaultNodes[0].SiblingKeys -contains 'USB\VID_1234&PID_5678\sibling' -and
    $topology.FaultNodes[0].Chain[0].LocationPaths[0] -match 'USB\(2\)') 'USB location path and sibling remain passive correlation, not physical label'
Assert-Dock ($topology.FaultNodes[0].ActualVendorIdentity -eq 'UNREADABLE_DESCRIPTOR' -and
    $topology.PhysicalPortMapping -eq 'NOT_ESTABLISHED' -and
    -not $topology.HostModification) 'Placeholder VID_0000 never invents real vendor or grants unplugging'
$cycle = @( [pscustomobject]@{
    Key = 'USB\VID_0000&PID_0002\loop'
    Parent = 'USB\VID_0000&PID_0002\loop'
    Name = 'Unknown USB Device'
    Status = 'Error'
    ParentReadState = 'READ'
    LocationPaths = @()
} )
$cycleTrace = Get-SasDockUsbTopologyTrace -Devices $cycle
Assert-Dock ($cycleTrace.FaultNodes.Count -eq 1 -and
    $cycleTrace.FaultNodes[0].ChainState -eq 'CYCLE_DETECTED') 'Self-parent cycle is bounded and reported'
$missing = @( [pscustomobject]@{
    Key = 'USB\VID_0000&PID_0002\missing'
    Parent = 'USB\NOT_CAPTURED'
    Name = 'Unknown USB Device'
    Status = 'Error'
    ParentReadState = 'READ'
    LocationPaths = @()
} )
Assert-Dock ((Get-SasDockUsbTopologyTrace -Devices $missing).FaultNodes[0].ChainState -eq
    'PARENT_NOT_IN_SNAPSHOT') 'Absent hub parent is a coverage gap, not a fabricated path'
Assert-Dock ((Get-SasDockUsbTopologyTrace -Devices @()).FaultNodes.Count -eq 0) 'No visible fault nodes does not fabricate physical USB failure'
$propertyUnknown = @( [pscustomobject]@{
    Key = 'USB\VID_0000&PID_0002\unknown'
    Parent = $null
    ParentReadState = 'UNAVAILABLE'
    Name = 'Unknown USB Device'
    Status = 'Error'
    LocationPaths = @()
} )
Assert-Dock ((Get-SasDockUsbTopologyTrace -Devices $propertyUnknown).FaultNodes[0].ChainState -eq
    'PARENT_PROPERTY_UNAVAILABLE') 'Failed parent property lookup cannot masquerade as confirmed root'
$propertyKnownRoot = @( [pscustomobject]@{
    Key = 'USB\VID_0000&PID_0002\root'
    Parent = $null
    ParentReadState = 'READ'
    Name = 'Unknown USB Device'
    Status = 'Error'
    LocationPaths = @()
} )
Assert-Dock ((Get-SasDockUsbTopologyTrace -Devices $propertyKnownRoot).FaultNodes[0].ChainState -eq
    'ROOT_REACHED') 'Confirmed null parent remains a root only when property read succeeded'


$temp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
try {
    $null = New-Item -Path $temp -ItemType Directory
    $setupLog = Join-Path $temp 'setupapi.dev.log'
    @'
>>>  [Device Install (Hardware initiated) - USB\FIXTURE]
>>>  Section start 2026/01/15 13:02:30.125
     dvi: fixture
<<<  Section end 2026/01/15 13:02:31.010
<<<  [Exit status: SUCCESS]
>>>  [Device Install - OUTSIDE]
>>>  Section start 2026/01/15 13:03:00.000
<<<  [Exit status: FAILURE]
'@ | Set-Content -LiteralPath $setupLog -Encoding Unicode
    $zone = [TimeZoneInfo]::CreateCustomTimeZone('Fixture Eastern', [timespan]::FromHours(-5), 'fixture', 'fixture')
    $install = Get-SasDockSetupEvidence -Path $setupLog -Window $window -Zone $zone
    Assert-Dock ($install.Sections.Count -eq 1 -and $install.Sections[0].ExitStatus -eq 'SUCCESS' -and $install.Sections[0].TimeUtc -eq '2026-01-15T18:02:30.1250000Z') 'SetupAPI handles native section shape, BOM, and local-zone timestamps'
    $receipt = [ordered]@{ OperatorReport = @{ Observation = 'Fixture LED off' }; Timeline = @($observed.Events) }
    $one = Write-SasDockIncidentReceipt -Root $temp -Receipt $receipt
    $two = Write-SasDockIncidentReceipt -Root $temp -Receipt $receipt
    $loaded = Get-Content -LiteralPath $one -Raw | ConvertFrom-Json
    Assert-Dock ($one -ne $two -and $loaded.OperatorReport.Observation -eq 'Fixture LED off' -and $loaded.Timeline.Count -eq 2 -and -not @(Get-ChildItem $temp -Filter '*.tmp').Count) 'Receipt preserves separate operator observations and has unique atomic output'
} finally {
    Remove-Item -LiteralPath $temp -Recurse -Force
}

# Exercise the actual admission script with synthetic path, Git, network and collector boundaries.
$admission = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString('N'))
$env:SAS_DOCK_TEST_TRACE = Join-Path $admission 'trace'
$fixtureScripts = Join-Path $admission 'scripts'
try {
    $null = New-Item -Path $fixtureScripts -ItemType Directory -Force
    Copy-Item (Join-Path $base 'scripts/Open-SasDockIncident.ps1') $fixtureScripts
    @'
if ($env:SAS_DOCK_TEST_CASE -eq 'copied') {
    '{"candidate_classification":"UNREGISTERED_CHECKOUT"}'
} else {
    '{"candidate_classification":"CANONICAL_DEVELOPMENT"}'
}
exit 0
'@ | Set-Content (Join-Path $fixtureScripts 'Resolve-SasCanonicalDevelopmentPath.ps1')
    @'
function Get-SasNetworkIntentState {
    @{ classification = 'GUEST_INTERNET'; label = 'fixture' }
}
function Enter-SasNetworkIntent {
    param([string] $Intent)
    Add-Content $env:SAS_DOCK_TEST_TRACE $Intent
    if ($env:SAS_DOCK_TEST_CASE -eq 'offline') { throw 'offline fixture' }
    @{ restore_required = $false }
}
function Restore-SasNetworkIntent {
    Add-Content $env:SAS_DOCK_TEST_TRACE 'restored'
}
'@ | Set-Content (Join-Path $fixtureScripts 'SasNetworkIntent.psm1')
    @'
param([string]$Start,[string]$End)
if (-not $Start -or -not $End) { exit 1 }
Add-Content $env:SAS_DOCK_TEST_TRACE 'collected'
exit 2
'@ | Set-Content (Join-Path $fixtureScripts 'Get-SasDockIncident.ps1')

    function git {
        $global:LASTEXITCODE = 0
        $sha = 'a' * 40
        switch ($args[2]) {
            'branch' { 'main' }
            'fetch' { Add-Content $env:SAS_DOCK_TEST_TRACE 'fetch' }
            'ls-remote' { 'ref: refs/heads/main  HEAD'; "$sha  HEAD" }
            'rev-parse' { $sha }
        }
    }

    $entry = Join-Path $fixtureScripts 'Open-SasDockIncident.ps1'
    $env:SAS_DOCK_TEST_CASE = 'online'
    $null = & $entry
    $result = $LASTEXITCODE
    $trace = (Get-Content $env:SAS_DOCK_TEST_TRACE) -join ','
    Assert-Dock ($result -eq 2 -and $trace -eq 'InternetSync,fetch,restored,LocalOnly,collected') 'Admitted launcher forwards a bounded window and preserves capture exit status'

    Remove-Item $env:SAS_DOCK_TEST_TRACE
    $env:SAS_DOCK_TEST_CASE = 'copied'
    $null = & $entry 2>$null
    $result = $LASTEXITCODE
    Assert-Dock ($result -eq 1 -and -not (Test-Path $env:SAS_DOCK_TEST_TRACE)) 'Copied launcher fails before any Git or collector activity'

    $env:SAS_DOCK_TEST_CASE = 'offline'
    $null = & $entry 2>$null
    $result = $LASTEXITCODE
    Assert-Dock ($result -eq 1 -and (Get-Content $env:SAS_DOCK_TEST_TRACE) -eq 'InternetSync') 'Internet admission failure prevents Git and collector activity'
} finally {
    Remove-Item Env:SAS_DOCK_TEST_CASE, Env:SAS_DOCK_TEST_TRACE -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $admission -Recurse -Force
}
