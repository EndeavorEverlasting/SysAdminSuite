function Resolve-SasDockIncidentWindow {
    param([string]$Start, [string]$End, [DateTimeOffset]$Now)

    if (-not $Start -and -not $End) {
        return @{ Start = $Now.AddMinutes(-10).UtcDateTime; End = $Now.UtcDateTime }
    }
    if (-not $Start -or -not $End) { throw 'Specify both Start and End, or omit both for the last 10 minutes.' }
    $parsed = foreach ($value in @($Start, $End)) {
        if ($value -notmatch '^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,7})?(?:Z|[+-]\d{2}:\d{2})$') {
            throw 'Use ISO 8601 timestamps with an explicit offset or Z.'
        }
        [DateTimeOffset]::Parse($value, [Globalization.CultureInfo]::InvariantCulture).UtcDateTime
    }
    if ($parsed[0] -ge $parsed[1] -or ($parsed[1] - $parsed[0]).TotalHours -gt 2 -or $parsed[1] -gt $Now.UtcDateTime) {
        throw 'Use a completed, increasing event window of at most two hours.'
    }
    return @{ Start = $parsed[0]; End = $parsed[1] }
}

function Select-SasDockIncidentEvents {
    param([object[]]$Records, [hashtable]$Window, [string]$ProviderPattern, [string]$MessagePattern)

    foreach ($record in $Records) {
        if ($null -eq $record.TimeCreated) { continue }
        $utc = $record.TimeCreated.ToUniversalTime()
        if ($utc -lt $Window.Start -or $utc -ge $Window.End) { continue }
        if ($ProviderPattern -and $record.ProviderName -notmatch $ProviderPattern) { continue }
        $message = try { $record.Message } catch { $null }
        if ($MessagePattern -and ([string]$message -notmatch $MessagePattern)) { continue }
        [pscustomobject]@{
            TimeUtc = $utc.ToString('o')
            Channel = $record.LogName
            Provider = $record.ProviderName
            EventId = $record.Id
            RecordId = $record.RecordId
            Message = $message
        }
    }
}

function Get-SasDockEventEvidence {
    param([string]$Channel, [hashtable]$Window, [string]$ProviderPattern, [string]$MessagePattern)

    $source = [ordered]@{
        Channel = $Channel; Status = 'READ'; Detail = $null; Events = @()
        Enabled = $null; RetainedRecordCount = $null; OldestRetainedUtc = $null
    }
    $records = @()
    $oldest = $null
    try {
        $log = Get-WinEvent -ListLog $Channel -ErrorAction Stop
        $source.Enabled = $log.IsEnabled
        $source.RetainedRecordCount = $log.RecordCount
        if (-not $log.IsEnabled) {
            $source.Status = 'DISABLED'
            return [pscustomobject]$source
        }
        if ($log.RecordCount -gt 0) {
            $oldest = Get-WinEvent -LogName $Channel -Oldest -MaxEvents 1 -ErrorAction SilentlyContinue
            if ($oldest -and $oldest.TimeCreated) {
                $source.OldestRetainedUtc = $oldest.TimeCreated.ToUniversalTime().ToString('o')
            }
        }
        # Explicit UTC strings survive Get-WinEvent's local-culture DateTime parse.
        # Widen the native end by one millisecond and enforce exact bounds below.
        $filter = @{
            LogName = $Channel
            StartTime = $Window.Start.ToString('o', [Globalization.CultureInfo]::InvariantCulture)
            EndTime = $Window.End.AddMilliseconds(1).ToString('o', [Globalization.CultureInfo]::InvariantCulture)
        }
        $queryErrors = @()
        $records = @(Get-WinEvent -FilterHashtable $filter -MaxEvents 4097 -ErrorAction SilentlyContinue -ErrorVariable queryErrors)
        $source.Events = @(Select-SasDockIncidentEvents -Records ($records | Select-Object -First 4096) -Window $Window -ProviderPattern $ProviderPattern -MessagePattern $MessagePattern)
        $failures = @($queryErrors | Where-Object FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*')
        if ($failures.Count) {
            $source.Status = if ($records.Count) { 'QUERY_PARTIAL' } else { 'QUERY_FAILED' }
            $source.Detail = $failures[0].Exception.Message
        }
        if ($records.Count -gt 4096) { $source.Status = 'TRUNCATED' }
    } catch {
        $id = $_.FullyQualifiedErrorId
        if ($id -like 'NoMatchingEventsFound,*') {
            $source.Status = 'READ'
        } elseif ($id -like 'NoMatchingLogsFound,*') {
            $source.Status = 'UNAVAILABLE'
        } else {
            $source.Status = 'QUERY_FAILED'
            $source.Detail = $_.Exception.Message
        }
    } finally {
        if ($oldest -is [IDisposable]) { $oldest.Dispose() }
        foreach ($record in $records) {
            if ($record -is [IDisposable]) { $record.Dispose() }
        }
    }
    return [pscustomobject]$source
}

function Get-SasDockSetupEvidence {
    param([string]$Path, [hashtable]$Window, [TimeZoneInfo]$Zone)

    $result = [ordered]@{ Status = 'READ'; Detail = $null; AmbiguousSections = 0; Sections = @() }
    $stream = $null
    $reader = $null
    try {
        $share = [IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete
        $stream = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, $share)
        $reader = [IO.StreamReader]::new($stream, $true)
        $heading = $null
        $section = $null
        $result.Sections = @(while ($null -ne ($line = $reader.ReadLine())) {
            if ($line -match '^>>>  \[(?<header>.+)\]') {
                if ($section) { [pscustomobject]$section }
                $heading = $Matches.header
                $section = $null
                continue
            }
            if ($heading -and $line -match '^>>>  Section start (?<stamp>\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{3})?)') {
                $local = [datetime]::ParseExact($Matches.stamp, [string[]]@('yyyy/MM/dd HH:mm:ss.fff', 'yyyy/MM/dd HH:mm:ss'), [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::None)
                if ($Zone.IsAmbiguousTime($local)) {
                    foreach ($offset in $Zone.GetAmbiguousTimeOffsets($local)) {
                        $candidate = ([DateTimeOffset]::new($local, $offset)).UtcDateTime
                        if ($candidate -ge $Window.Start -and $candidate -lt $Window.End) {
                            $result.AmbiguousSections++
                            break
                        }
                    }
                    continue
                }
                if ($Zone.IsInvalidTime($local)) { continue }
                $utc = [TimeZoneInfo]::ConvertTimeToUtc($local, $Zone)
                if ($utc -ge $Window.Start -and $utc -lt $Window.End) {
                    $section = [ordered]@{ TimeUtc = $utc.ToString('o'); Header = $heading; ExitStatus = $null }
                }
                continue
            }
            if ($section -and $line -match '^<<<  \[Exit status: (?<status>.+)\]') {
                $section.ExitStatus = $Matches.status
                [pscustomobject]$section
                $section = $null
                $heading = $null
            }
        }; if ($section) { [pscustomobject]$section })
        if ($result.AmbiguousSections) { $result.Status = 'AMBIGUOUS_LOCAL_TIME' }
    } catch {
        $result.Status = 'UNAVAILABLE'
        $result.Detail = $_.Exception.Message
    } finally {
        if ($reader) { $reader.Dispose() }
        elseif ($stream) { $stream.Dispose() }
    }
    return [pscustomobject]$result
}

function Get-SasDockSnapshotSection {
    param([scriptblock]$Read)
    try {
        [pscustomobject]@{ Status = 'READ'; Items = @(& $Read); Detail = $null }
    } catch {
        [pscustomobject]@{ Status = 'QUERY_FAILED'; Items = @(); Detail = $_.Exception.Message }
    }
}

# Compare previously observed state, not properties added by a newer collector.
# Missing old fields are uncomparable; novel location/read metadata is not a device change.
function Test-SasDockHistoricalStateChange {
    param($Old, $New)

    if ($Old -is [System.Collections.IDictionary]) { $Old = [pscustomobject]$Old }
    if ($New -is [System.Collections.IDictionary]) { $New = [pscustomobject]$New }
    foreach ($property in @($Old.PSObject.Properties)) {
        if ($property.Name -in @('LocationPaths', 'ParentReadState')) { continue }
        $current = $New.PSObject.Properties[$property.Name]
        if ($null -eq $current) { return 'NOT_COMPARABLE' }
        $beforeJson = ConvertTo-Json -InputObject $property.Value -Depth 12 -Compress
        $afterJson = ConvertTo-Json -InputObject $current.Value -Depth 12 -Compress
        if ($beforeJson -cne $afterJson) { return 'CHANGED' }
    }
    return 'UNCHANGED'
}

function Compare-SasDockSnapshot {
    param($Before, $After)

    foreach ($area in @('Devices', 'Drivers', 'Services', 'NetworkAdapters')) {
        $previous = $Before.$area
        $current = $After.$area
        if ($previous.Status -ne 'READ' -or $current.Status -ne 'READ') {
            [pscustomobject]@{ Section = $area; Status = 'NOT_COMPARABLE'; Changes = @() }
            continue
        }
        $old = @{}
        $new = @{}
        foreach ($row in $previous.Items) { $old[[string]$row.Key] = $row }
        foreach ($row in $current.Items) { $new[[string]$row.Key] = $row }
        $changes = foreach ($key in (@($old.Keys) + @($new.Keys) | Sort-Object -Unique)) {
            if (-not $old.ContainsKey($key)) { $state = 'APPEARED' }
            elseif (-not $new.ContainsKey($key)) { $state = 'DISAPPEARED' }
            else {
                $state = Test-SasDockHistoricalStateChange -Old $old[$key] -New $new[$key]
                if ($state -eq 'UNCHANGED') { continue }
            }
            [pscustomobject]@{ Key = $key; State = $state; Before = $old[$key]; After = $new[$key] }
        }
        [pscustomobject]@{ Section = $area; Status = 'COMPARED'; Changes = @($changes) }
    }
}

function Write-SasDockIncidentReceipt {
    param([string]$Root, [System.Collections.IDictionary]$Receipt)

    [void][IO.Directory]::CreateDirectory($Root)
    $path = Join-Path $Root ('dock-{0}-{1}.json' -f [datetime]::UtcNow.ToString('yyyyMMddTHHmmssZ'), [guid]::NewGuid().ToString('N'))
    $temp = "$path.tmp"
    try {
        [IO.File]::WriteAllText($temp, ($Receipt | ConvertTo-Json -Depth 12), [Text.UTF8Encoding]::new($false))
        [IO.File]::Move($temp, $path)
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
    return $path
}


# Pure, read-only assessment. Consumes the private native receipt; never acts on devices.
# Event proximity is a lead, never proof that Lenovo, Windows Update, or a driver caused the fault.
function Get-SasDockUsbDriverAssessment {
    param([Parameter(Mandatory=$true)]$Receipt)

    if ($Receipt.Schema -ne 'sas-dock-incident/v1' -or -not $Receipt.EventWindow) {
        throw 'INVALID_DOCK_INCIDENT_RECEIPT'
    }
    $sources = @($Receipt.EventSources | Where-Object { $null -ne $_ })
    $partial = ($sources.Count -eq 0 -or @($sources | Where-Object {
        $_.Status -ne 'READ'
    }).Count -gt 0 -or $null -eq $Receipt.SetupApi -or $Receipt.SetupApi.Status -ne 'READ')
    $start = [datetime]::Parse([string]$Receipt.EventWindow.StartUtc).ToUniversalTime()
    foreach ($source in $sources) {
        if ($source.OldestRetainedUtc) {
            try {
                if ([datetime]::Parse([string]$source.OldestRetainedUtc).ToUniversalTime() -gt $start) {
                    $partial = $true
                }
            } catch { $partial = $true }
        }
    }

    $signals = @()
    foreach ($event in @($Receipt.Timeline | Where-Object { $null -ne $_ })) {
        $provider = [string]$event.Provider
        $channel = [string]$event.Channel
        $message = [string]$event.Message
        $kind = $null
        if (($provider -match 'USB|PnP|DeviceSetupManager' -or $channel -match 'USB|PnP') -and
            $message -match '(?i)not recognized|device descriptor|enumerat|reset|code 43|failed|disconnected') {
            $kind = 'USB_OR_PNP_FAULT_LEAD'
        } elseif ($channel -match 'TaskScheduler' -and $message -match '(?i)Lenovo|Vantage') {
            $kind = 'LENOVO_TASK_ACTIVITY_ONLY'
        } elseif ($provider -match 'WindowsUpdateClient' -or $channel -match 'WindowsUpdateClient') {
            $kind = 'WINDOWS_UPDATE_ACTIVITY_ONLY'
        }
        if ($kind -and $signals.Count -lt 64) {
            $signals += [pscustomobject][ordered]@{
                Kind = $kind
                TimeUtc = [string]$event.TimeUtc
                Channel = $channel
                Provider = $provider
                EventId = $event.EventId
                RecordId = $event.RecordId
            }
        }
    }
    foreach ($section in @($Receipt.SetupApi.Sections | Where-Object { $null -ne $_ })) {
        if ([string]$section.Header -match '(?i)Device Install' -and $signals.Count -lt 64) {
            $signals += [pscustomobject][ordered]@{
                Kind = 'SETUPAPI_DEVICE_INSTALL_SECTION_ONLY'
                TimeUtc = [string]$section.TimeUtc
                Channel = 'SetupAPI.dev.log'
                Provider = 'SetupAPI'
                EventId = $null
                RecordId = $null
            }
        }
    }
    $kinds = @($signals | Select-Object -ExpandProperty Kind -Unique)
    $next = if ('USB_OR_PNP_FAULT_LEAD' -in $kinds) {
        'Resolve the exact affected USB instance and its parent chain; compare SetupAPI INF/package binding and updater history before recommending a change.'
    } elseif ($signals.Count -gt 0) {
        'Correlate independent updater and install records with the actual USB instance; timestamp proximity alone does not establish the cause.'
    } else {
        'Check event-source retention and previously archived private EVTX; no matching record is not proof that no device reset occurred.'
    }
    return [pscustomobject][ordered]@{
        Schema = 'sas-dock-usb-driver-assessment/v1'
        EvidenceWindow = $Receipt.EventWindow
        Coverage = if ($partial) { 'PARTIAL' } else { 'COLLECTED_SOURCES_READ' }
        SignalKinds = @($kinds)
        Signals = @($signals)
        CausalAttribution = 'UNRESOLVED'
        DriverPackageChanged = 'NOT_ESTABLISHED'
        LenovoInitiator = 'NOT_ESTABLISHED'
        PhysicalBluetoothAcceptance = 'NOT_OBSERVED_BY_COLLECTOR'
        NextReadOnlyGate = $next
        MutationAuthorized = $false
    }
}


# Current-snapshot USB ancestry only. A Windows placeholder VID_0000/PID_0002
# is evidence of failed enumeration, not evidence of the real device vendor.
# Physical USB-A port labels cannot be derived reliably from PnP IDs alone.
function Get-SasDockUsbTopologyTrace {
    param([object[]]$Devices)

    $byId = @{}
    foreach ($device in @($Devices | Where-Object { $null -ne $_ })) {
        $key = [string]$device.Key
        if (-not $key) { continue }
        # Preserve the observation that actually read a parent, even if it came second.
        if (-not $byId.ContainsKey($key) -or
            ([string]$byId[$key].ParentReadState -ne 'READ' -and [string]$device.ParentReadState -eq 'READ')) {
            $byId[$key] = $device
        }
    }

    $faults = @(
        foreach ($key in @($byId.Keys | Sort-Object)) {
            $device = $byId[$key]
            if ($key -notmatch '(?i)^USB\\VID_0000&PID_0002' -and
                [string]$device.Name -notmatch '(?i)Device Descriptor Request Failed') {
                continue
            }
            $chain = @()
            $visited = @{}
            $next = $key
            $state = 'PARENT_NOT_IN_SNAPSHOT'
            for ($level = 0; $level -lt 16; $level++) {
                if (-not $next) { $state = 'PARENT_PROPERTY_UNAVAILABLE'; break }
                if ($visited.ContainsKey($next)) { $state = 'CYCLE_DETECTED'; break }
                if (-not $byId.ContainsKey($next)) { break }
                $visited[$next] = $true
                $node = $byId[$next]
                $parentId = [string]$node.Parent
                $chain += [pscustomobject][ordered]@{
                    Key = $next
                    Name = [string]$node.Name
                    Parent = $parentId
                    ParentReadState = [string]$node.ParentReadState
                    LocationPaths = @($node.LocationPaths | Where-Object { $null -ne $_ })
                    Status = [string]$node.Status
                }
                $next = $parentId
                if (-not $parentId) {
                    $state = if ([string]$node.ParentReadState -eq 'READ') { 'ROOT_REACHED' } else { 'PARENT_PROPERTY_UNAVAILABLE' }
                    break
                }
                if ($level -eq 15) { $state = 'DEPTH_LIMIT' }
            }
            $siblingKeys = @(
                if ($device.Parent) {
                    foreach ($otherKey in @($byId.Keys | Sort-Object)) {
                        if ($otherKey -ne $key -and
                            [string]$byId[$otherKey].Parent -eq [string]$device.Parent) {
                            $otherKey
                        }
                    }
                }
            )
            [pscustomobject][ordered]@{
                FaultInstance = $key
                ActualVendorIdentity = 'UNREADABLE_DESCRIPTOR'
                PhysicalPortLabel = 'NOT_ESTABLISHED'
                Source = 'CURRENT_PNP_SNAPSHOT_ONLY'
                ChainState = $state
                Chain = @($chain)
                SiblingKeys = @($siblingKeys)
            }
        }
    )

    return [pscustomobject][ordered]@{
        Schema = 'sas-dock-usb-topology-trace/v1'
        Source = 'CURRENT_PNP_SNAPSHOT_ONLY'
        PhysicalPortMapping = 'NOT_ESTABLISHED'
        HostModification = $false
        FaultNodes = @($faults)
        NextGate = 'Match LocationPaths and actual USB hub parent to physical dock labeling without unplugging anything; use a separately approved isolated test only if passive evidence cannot identify the port.'
    }
}

Export-ModuleMember -Function Resolve-SasDockIncidentWindow, Select-SasDockIncidentEvents, Get-SasDockEventEvidence, Get-SasDockSetupEvidence, Get-SasDockSnapshotSection, Compare-SasDockSnapshot, Write-SasDockIncidentReceipt, Get-SasDockUsbDriverAssessment, Get-SasDockUsbTopologyTrace
