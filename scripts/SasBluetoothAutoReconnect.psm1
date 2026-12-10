Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Test-SasBluetoothAutoCandidate($Endpoint, [string]$DeviceId) {
    # Automatic recovery must not treat an absent, sleeping, unpaired or
    # unknown-state endpoint as a failed connection.
    return ($null -ne $Endpoint -and $Endpoint.DeviceId -eq $DeviceId -and
        $Endpoint.Paired -eq $true -and $Endpoint.Present -eq $true -and
        $Endpoint.Connected -eq $false)
}

function Get-SasBluetoothAutoTaskName {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    if ($null -eq $identity.User -or [Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0) {
        throw 'INTERACTIVE_USER_REQUIRED_NO_SYSTEM_TASK'
    }
    'SysAdminSuite-BluetoothReconnect-' + $identity.User.Value.Split('-')[-1]
}

function Get-SasBluetoothAutoTask {
    $name = Get-SasBluetoothAutoTaskName
    Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
}

function Test-SasBluetoothAutoTaskOwnership($Task, [string]$ScriptPath) {
    if ($null -eq $Task) { return $false }
    $actions = @($Task.Actions)
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    return ($actions.Count -eq 1 -and $actions[0].Execute -match '(?i)powershell\.exe
}

function Invoke-SasBluetoothAutoTask([string]$Mode, [string]$ScriptPath, [int]$IntervalSeconds, [string]$ProfilePath) {
    $name = Get-SasBluetoothAutoTaskName
    $existing = Get-SasBluetoothAutoTask
    if ($Mode -eq 'auto-status') {
        [pscustomobject]@{ Schema='sas-bluetooth-autoreconnect/v1'; Status=if($existing){'TASK_PRESENT'}else{'NOT_INSTALLED'};
            TaskName=$name; VerifiedOwnTask=(Test-SasBluetoothAutoTaskOwnership $existing $ScriptPath);
            SavedCount=@(Read-SasBluetoothProfile $ProfilePath).Count }
        return
    }
    if ($existing -and -not (Test-SasBluetoothAutoTaskOwnership $existing $ScriptPath)) {
        throw 'TASK_NAME_COLLISION_OR_DIFFERENT_RELEASE: manual reconciliation required'
    }
    if ($Mode -eq 'auto-remove') {
        if ($existing) {
            # Non-deletion invariant: archive the owned task before any removal.
            $archiveRoot = Join-Path (Split-Path $ProfilePath -Parent) 'TaskArchive'
            New-Item -ItemType Directory -Path $archiveRoot -Force -ErrorAction Stop | Out-Null
            $archive = Join-Path $archiveRoot ($name + '-' + [guid]::NewGuid().ToString('N') + '.xml')
            $xml = Export-ScheduledTask -TaskName $name -ErrorAction Stop
            [IO.File]::WriteAllText($archive, $xml, [Text.Encoding]::UTF8)
            if ([IO.File]::ReadAllText($archive, [Text.Encoding]::UTF8) -cne $xml) {
                throw 'TASK_ARCHIVE_READBACK_FAILED_NO_REMOVAL'
            }
            if ([string]$existing.State -eq 'Running') {
                Stop-ScheduledTask -TaskName $name -ErrorAction Stop
            }
            Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction Stop
        }
        [pscustomobject]@{Status='REMOVED_OR_ABSENT'; TaskName=$name; ArchivedBeforeRemoval=($null -ne $existing)}
        return
    }
    if ($existing) {
        [pscustomobject]@{Status='ALREADY_INSTALLED'; TaskName=$name}
        return
    }
    # A pre-existing host-only observer/guard may own this function already.
    # Never install a competing automatic repair task over unknown local work.
    $others = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
        $_.TaskName -ne $name -and $_.TaskName -match '(?i)(bluetooth.*guard|bluetooth.*reconnect|sas.*bluetooth.*watch)'
    })
    if ($others.Count) { throw 'EXISTING_BLUETOOTH_GUARD_REQUIRES_RECONCILIATION' }
    if (@(Read-SasBluetoothProfile $ProfilePath).Count -eq 0) { throw 'SAVE_PAIRED_PROFILE_BEFORE_AUTOSTART' }
    $root = Split-Path (Split-Path $ScriptPath -Parent) -Parent
    if (-not (Test-Path -LiteralPath (Join-Path $root 'bluetooth-bundle.json'))) {
        throw 'AUTO_INSTALL_REQUIRES_APPROVED_SEALED_BUNDLE'
    }
    $null = Test-SasBluetoothBundle $root
    if (-not (Test-Path -LiteralPath (Join-Path $root 'runtime\SasBluetoothPairing.dll'))) {
        throw 'PREPARED_HELPER_REQUIRED'
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $arguments = '-NoLogo -NoProfile -Mta -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" auto-watch -IntervalSeconds {1}' -f $ScriptPath, $IntervalSeconds
    $action = New-ScheduledTaskAction -Execute $exe -Argument $arguments
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
    $principal = New-ScheduledTaskPrincipal -UserId $identity.User.Value -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -StartWhenAvailable
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -ErrorAction Stop | Out-Null
    $actual = Get-SasBluetoothAutoTask
    if (-not (Test-SasBluetoothAutoTaskOwnership $actual $ScriptPath)) {
        throw 'INSTALLED_TASK_READBACK_FAILED'
    }
    [pscustomobject]@{Status='INSTALLED_AT_NEXT_INTERACTIVE_LOGON';TaskName=$name;Source='SEALED_BUNDLE';
        DriverReset=$false;ServicePolicyChanged=$false;PhysicalAcceptance='NOT_OBSERVED' }
}

function Get-SasBluetoothAutoDisposition($Endpoint, [string]$DeviceId, [int]$ConsecutiveSamples,
                                              [int]$AttemptsThisHour, [double]$SecondsSinceLastAttempt) {
    if (-not (Test-SasBluetoothAutoCandidate $Endpoint $DeviceId)) { return 'NOT_ELIGIBLE' }
    if ($ConsecutiveSamples -lt 2) { return 'NEEDS_SECOND_OBSERVATION' }
    if ($AttemptsThisHour -ge 2) { return 'HOURLY_RETRY_BUDGET_EXHAUSTED' }
    if ($SecondsSinceLastAttempt -lt 300) { return 'COOLDOWN_ACTIVE' }
    'RECONNECT'
}

function Get-SasBluetoothAutoRecentAttempts([string]$EvidenceRoot, [string]$DeviceId, [datetime]$Now) {
    $items = @()
    foreach ($day in @($Now.AddDays(-1), $Now)) {
        $file = Join-Path $EvidenceRoot ('attempts-' + $day.ToString('yyyyMMdd') + '.jsonl')
        if (-not (Test-Path -LiteralPath $file)) { continue }
        foreach ($line in @(Get-Content -LiteralPath $file -ErrorAction Stop)) {
            if ([string]::IsNullOrWhiteSpace($line)) { continue }
            $record = $line | ConvertFrom-Json -ErrorAction Stop
            if ($record.Schema -cne 'sas-bluetooth-auto-attempt/v1') { throw 'AUTO_ATTEMPT_JOURNAL_UNRECOGNIZED' }
            $when = [datetime]::Parse($record.TimestampUtc).ToUniversalTime()
            if ($record.DeviceId -ceq $DeviceId -and $when -ge $Now.AddHours(-1) -and $when -le $Now) {
                $items += $when
            }
        }
    }
    @($items | Sort-Object -Descending)
}

function Write-SasBluetoothAutoRecord([string]$EvidenceRoot, $Record) {
    $path = Join-Path $EvidenceRoot ('attempts-' + [datetime]::UtcNow.ToString('yyyyMMdd') + '.jsonl')
    $Record | ConvertTo-Json -Depth 7 -Compress | Add-Content -LiteralPath $path -Encoding UTF8
}

function Write-SasBluetoothAutoHealth([string]$EvidenceRoot, [string]$Status, [string]$Reason) {
    $record = [ordered]@{
        Schema='sas-bluetooth-auto-health/v1';TimestampUtc=[datetime]::UtcNow.ToString('o');
        Status=$Status;Reason=$Reason;HostMutated=$false;PhysicalAcceptance='UNKNOWN'
    }
    $path = Join-Path $EvidenceRoot ('health-' + [datetime]::UtcNow.ToString('yyyyMMdd') + '.jsonl')
    $record | ConvertTo-Json -Compress | Add-Content -LiteralPath $path -Encoding UTF8
}

function Invoke-SasBluetoothAutoScan([string]$ProfilePath, [string]$EvidenceRoot, [hashtable]$Streaks,
                                     [int]$MaxAttemptsPerHour) {
    $service = Get-Service -Name bthserv -ErrorAction SilentlyContinue
    if ($null -eq $service -or $service.Status -ne 'Running') {
        return [pscustomobject]@{Status='HOST_SERVICE_NEEDS_EXPLICIT_REPAIR';Mutated=$false}
    }
    $devices = @(Read-SasBluetoothProfile $ProfilePath)
    if ($devices.Count -eq 0) { return [pscustomobject]@{Status='NO_SAVED_DEVICES';Mutated=$false} }
    $results = @()
    foreach ($device in $devices) {
        $id = [string]$device.DeviceId
        $observed = $null
        try { $observed = [SasBluetoothPairing]::Observe($id).GetAwaiter().GetResult() }
        catch {
            $Streaks[$id] = 0
            $results += [pscustomobject]@{Status='OBSERVATION_UNAVAILABLE';Mutated=$false}
            continue
        }
        if (-not (Test-SasBluetoothAutoCandidate $observed $id)) {
            $Streaks[$id] = 0
            continue
        }
        $Streaks[$id] = [int]$Streaks[$id] + 1
        if ($Streaks[$id] -lt 2) { continue }
        $now = [datetime]::UtcNow
        $recent = @(Get-SasBluetoothAutoRecentAttempts $EvidenceRoot $id $now)
        $elapsed = if ($recent.Count -gt 0) { ($now - $recent[0]).TotalSeconds } else { [double]::PositiveInfinity }
        $disposition = Get-SasBluetoothAutoDisposition $observed $id ([int]$Streaks[$id]) $recent.Count $elapsed
        if ($disposition -ne 'RECONNECT' -or $recent.Count -ge $MaxAttemptsPerHour) {
            $results += [pscustomobject]@{Status=$disposition;Mutated=$false}
            continue
        }
        # The existing exact-ID recovery path owns the native attempt and
        # post-attempt connection check. Never pair, reset or reinstall here.
        $observe = { param($target) [SasBluetoothPairing]::Observe($target).GetAwaiter().GetResult() }
        $reconnect = { param($target) [SasBluetoothPairing]::Reconnect($target).GetAwaiter().GetResult() }
        $denyPair = { throw 'AUTOMATIC_PAIRING_FORBIDDEN' }
        $attempt = Invoke-SasBluetoothSavedDevice $device $false $observe $reconnect $denyPair
        $receipt = [pscustomobject]@{
            Schema='sas-bluetooth-auto-attempt/v1';TimestampUtc=$now.ToString('o');
            DeviceId=$id;Action=$attempt.Action;Status=$attempt.Status;NativeResult=$attempt.NativeResult;
            Error=$attempt.Error;PhysicalAcceptance='UNKNOWN';DriverReset=$false;ServicePolicyChanged=$false
        }
        Write-SasBluetoothAutoRecord $EvidenceRoot $receipt
        $results += $receipt
        $Streaks[$id] = 0
    }
    if ($results.Count) { return $results }
    [pscustomobject]@{Status='MONITORING_NO_ACTION';Mutated=$false}
}

function Invoke-SasBluetoothAutoReconnect([string]$Command, [int]$IntervalSeconds, [string]$ScriptPath) {
    $localData = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $localData -or [Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0) {
        throw 'INTERACTIVE_USER_PROFILE_REQUIRED'
    }
    $profileRoot = Join-Path $localData 'SysAdminSuite\Bluetooth'
    $profilePath = Join-Path $profileRoot 'device-profile.json'
    if ($Command -in 'auto-install','auto-remove','auto-status') {
        Invoke-SasBluetoothAutoTask $Command $ScriptPath $IntervalSeconds $profilePath
        return
    }
    $evidenceRoot = Join-Path $localData 'SysAdminSuite\Evidence\Bluetooth\AutoReconnect'
    New-Item -ItemType Directory -Path $evidenceRoot -Force | Out-Null
    New-Item -ItemType Directory -Path $profileRoot -Force | Out-Null
    $streaks = @{}
    $initialized = $false
    $lastHealth = $null
    do {
        $lock = $null
        $results = @()
        try {
            # Coexist with manual restore/watch. Never race a second writer.
            $lock = [IO.File]::Open((Join-Path $profileRoot 'recovery.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
        } catch [IO.IOException] {
            $results = @([pscustomobject]@{Status='OTHER_RECOVERY_ACTIVE';Mutated=$false})
        }
        if ($null -ne $lock) {
            try {
                if (-not $initialized) {
                    Import-SasBluetoothHelper $evidenceRoot
                    $initialized = $true
                }
                $results = @(Invoke-SasBluetoothAutoScan $profilePath $evidenceRoot $streaks 2)
                if ($Command -eq 'auto-once') {
                    # A one-shot command also satisfies the two-observation gate.
                    Start-Sleep -Seconds 2
                    $results += @(Invoke-SasBluetoothAutoScan $profilePath $evidenceRoot $streaks 2)
                }
            } catch {
                $results = @([pscustomobject]@{Status='WATCH_ERROR_REQUIRES_INSPECTION';Mutated=$false})
                if ($lastHealth -ne 'WATCH_ERROR_REQUIRES_INSPECTION') {
                    Write-SasBluetoothAutoHealth $evidenceRoot 'WATCH_ERROR_REQUIRES_INSPECTION' $_.Exception.Message
                }
            } finally {
                $lock.Dispose()
            }
        }
        $statuses = @($results | ForEach-Object { $_.Status })
        $health = if ($statuses -contains 'HOST_SERVICE_NEEDS_EXPLICIT_REPAIR') {'HOST_SERVICE_NEEDS_EXPLICIT_REPAIR'}
            elseif ($statuses -contains 'OBSERVATION_UNAVAILABLE') {'OBSERVATION_UNAVAILABLE'}
            elseif ($statuses -contains 'WATCH_ERROR_REQUIRES_INSPECTION') {'WATCH_ERROR_REQUIRES_INSPECTION'}
            elseif ($statuses -contains 'NO_SAVED_DEVICES') {'NO_SAVED_DEVICES'}
            elseif ($statuses -contains 'OTHER_RECOVERY_ACTIVE') {'OTHER_RECOVERY_ACTIVE'}
            else {'MONITORING'}
        if ($health -ne $lastHealth) {
            if ($health -ne 'WATCH_ERROR_REQUIRES_INSPECTION') {
                Write-SasBluetoothAutoHealth $evidenceRoot $health 'STATE_TRANSITION'
            }
            $lastHealth = $health
        }
        $results | ConvertTo-Json -Depth 7 -Compress
        if ($Command -eq 'auto-once') { break }
        Start-Sleep -Seconds $IntervalSeconds
    } while ($true)
}
Export-ModuleMember -Function Invoke-SasBluetoothAutoReconnect,Test-SasBluetoothAutoCandidate,Get-SasBluetoothAutoRecentAttempts,Get-SasBluetoothAutoDisposition
 -and
        $actions[0].Arguments -like ('*-File "' + $ScriptPath + '" auto-watch*') -and
        $Task.Principal.UserId -eq $sid -and [string]$Task.Principal.RunLevel -eq 'Limited' -and
        [string]$Task.Principal.LogonType -eq 'Interactive')
}

function Invoke-SasBluetoothAutoTask([string]$Mode, [string]$ScriptPath, [int]$IntervalSeconds, [string]$ProfilePath) {
    $name = Get-SasBluetoothAutoTaskName
    $existing = Get-SasBluetoothAutoTask
    if ($Mode -eq 'auto-status') {
        [pscustomobject]@{ Schema='sas-bluetooth-autoreconnect/v1'; Status=if($existing){'TASK_PRESENT'}else{'NOT_INSTALLED'};
            TaskName=$name; VerifiedOwnTask=(Test-SasBluetoothAutoTaskOwnership $existing $ScriptPath);
            SavedCount=@(Read-SasBluetoothProfile $ProfilePath).Count }
        return
    }
    if ($existing -and -not (Test-SasBluetoothAutoTaskOwnership $existing $ScriptPath)) {
        throw 'TASK_NAME_COLLISION_OR_DIFFERENT_RELEASE: manual reconciliation required'
    }
    if ($Mode -eq 'auto-remove') {
        if ($existing) { Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction Stop }
        [pscustomobject]@{Status='REMOVED_OR_ABSENT'; TaskName=$name}
        return
    }
    if ($existing) {
        [pscustomobject]@{Status='ALREADY_INSTALLED'; TaskName=$name}
        return
    }
    # A pre-existing host-only observer/guard may own this function already.
    # Never install a competing automatic repair task over unknown local work.
    $others = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
        $_.TaskName -ne $name -and $_.TaskName -match '(?i)(bluetooth.*guard|bluetooth.*reconnect|sas.*bluetooth.*watch)'
    })
    if ($others.Count) { throw 'EXISTING_BLUETOOTH_GUARD_REQUIRES_RECONCILIATION' }
    if (@(Read-SasBluetoothProfile $ProfilePath).Count -eq 0) { throw 'SAVE_PAIRED_PROFILE_BEFORE_AUTOSTART' }
    $root = Split-Path (Split-Path $ScriptPath -Parent) -Parent
    if (-not (Test-Path -LiteralPath (Join-Path $root 'bluetooth-bundle.json'))) {
        throw 'AUTO_INSTALL_REQUIRES_APPROVED_SEALED_BUNDLE'
    }
    $null = Test-SasBluetoothBundle $root
    if (-not (Test-Path -LiteralPath (Join-Path $root 'runtime\SasBluetoothPairing.dll'))) {
        throw 'PREPARED_HELPER_REQUIRED'
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $arguments = '-NoLogo -NoProfile -Mta -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" auto-watch -IntervalSeconds {1}' -f $ScriptPath, $IntervalSeconds
    $action = New-ScheduledTaskAction -Execute $exe -Argument $arguments
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $identity.Name
    $principal = New-ScheduledTaskPrincipal -UserId $identity.User.Value -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -StartWhenAvailable
    Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -ErrorAction Stop | Out-Null
    $actual = Get-SasBluetoothAutoTask
    if (-not (Test-SasBluetoothAutoTaskOwnership $actual $ScriptPath)) {
        throw 'INSTALLED_TASK_READBACK_FAILED'
    }
    [pscustomobject]@{Status='INSTALLED_AT_NEXT_INTERACTIVE_LOGON';TaskName=$name;Source='SEALED_BUNDLE';
        DriverReset=$false;ServicePolicyChanged=$false;PhysicalAcceptance='NOT_OBSERVED' }
}

function Get-SasBluetoothAutoDisposition($Endpoint, [string]$DeviceId, [int]$ConsecutiveSamples,
                                              [int]$AttemptsThisHour, [double]$SecondsSinceLastAttempt) {
    if (-not (Test-SasBluetoothAutoCandidate $Endpoint $DeviceId)) { return 'NOT_ELIGIBLE' }
    if ($ConsecutiveSamples -lt 2) { return 'NEEDS_SECOND_OBSERVATION' }
    if ($AttemptsThisHour -ge 2) { return 'HOURLY_RETRY_BUDGET_EXHAUSTED' }
    if ($SecondsSinceLastAttempt -lt 300) { return 'COOLDOWN_ACTIVE' }
    'RECONNECT'
}

function Get-SasBluetoothAutoRecentAttempts([string]$EvidenceRoot, [string]$DeviceId, [datetime]$Now) {
    $items = @()
    foreach ($day in @($Now.AddDays(-1), $Now)) {
        $file = Join-Path $EvidenceRoot ('attempts-' + $day.ToString('yyyyMMdd') + '.jsonl')
        if (-not (Test-Path -LiteralPath $file)) { continue }
        foreach ($line in @(Get-Content -LiteralPath $file -ErrorAction Stop)) {
            if ([string]::IsNullOrWhiteSpace($line)) { continue }
            $record = $line | ConvertFrom-Json -ErrorAction Stop
            if ($record.Schema -cne 'sas-bluetooth-auto-attempt/v1') { throw 'AUTO_ATTEMPT_JOURNAL_UNRECOGNIZED' }
            $when = [datetime]::Parse($record.TimestampUtc).ToUniversalTime()
            if ($record.DeviceId -ceq $DeviceId -and $when -ge $Now.AddHours(-1) -and $when -le $Now) {
                $items += $when
            }
        }
    }
    @($items | Sort-Object -Descending)
}

function Write-SasBluetoothAutoRecord([string]$EvidenceRoot, $Record) {
    $path = Join-Path $EvidenceRoot ('attempts-' + [datetime]::UtcNow.ToString('yyyyMMdd') + '.jsonl')
    $Record | ConvertTo-Json -Depth 7 -Compress | Add-Content -LiteralPath $path -Encoding UTF8
}

function Write-SasBluetoothAutoHealth([string]$EvidenceRoot, [string]$Status, [string]$Reason) {
    $record = [ordered]@{
        Schema='sas-bluetooth-auto-health/v1';TimestampUtc=[datetime]::UtcNow.ToString('o');
        Status=$Status;Reason=$Reason;HostMutated=$false;PhysicalAcceptance='UNKNOWN'
    }
    $path = Join-Path $EvidenceRoot ('health-' + [datetime]::UtcNow.ToString('yyyyMMdd') + '.jsonl')
    $record | ConvertTo-Json -Compress | Add-Content -LiteralPath $path -Encoding UTF8
}

function Invoke-SasBluetoothAutoScan([string]$ProfilePath, [string]$EvidenceRoot, [hashtable]$Streaks,
                                     [int]$MaxAttemptsPerHour) {
    $service = Get-Service -Name bthserv -ErrorAction SilentlyContinue
    if ($null -eq $service -or $service.Status -ne 'Running') {
        return [pscustomobject]@{Status='HOST_SERVICE_NEEDS_EXPLICIT_REPAIR';Mutated=$false}
    }
    $devices = @(Read-SasBluetoothProfile $ProfilePath)
    if ($devices.Count -eq 0) { return [pscustomobject]@{Status='NO_SAVED_DEVICES';Mutated=$false} }
    $results = @()
    foreach ($device in $devices) {
        $id = [string]$device.DeviceId
        $observed = $null
        try { $observed = [SasBluetoothPairing]::Observe($id).GetAwaiter().GetResult() }
        catch {
            $Streaks[$id] = 0
            $results += [pscustomobject]@{Status='OBSERVATION_UNAVAILABLE';Mutated=$false}
            continue
        }
        if (-not (Test-SasBluetoothAutoCandidate $observed $id)) {
            $Streaks[$id] = 0
            continue
        }
        $Streaks[$id] = [int]$Streaks[$id] + 1
        if ($Streaks[$id] -lt 2) { continue }
        $now = [datetime]::UtcNow
        $recent = @(Get-SasBluetoothAutoRecentAttempts $EvidenceRoot $id $now)
        $elapsed = if ($recent.Count -gt 0) { ($now - $recent[0]).TotalSeconds } else { [double]::PositiveInfinity }
        $disposition = Get-SasBluetoothAutoDisposition $observed $id ([int]$Streaks[$id]) $recent.Count $elapsed
        if ($disposition -ne 'RECONNECT' -or $recent.Count -ge $MaxAttemptsPerHour) {
            $results += [pscustomobject]@{Status=$disposition;Mutated=$false}
            continue
        }
        # The existing exact-ID recovery path owns the native attempt and
        # post-attempt connection check. Never pair, reset or reinstall here.
        $observe = { param($target) [SasBluetoothPairing]::Observe($target).GetAwaiter().GetResult() }
        $reconnect = { param($target) [SasBluetoothPairing]::Reconnect($target).GetAwaiter().GetResult() }
        $denyPair = { throw 'AUTOMATIC_PAIRING_FORBIDDEN' }
        $attempt = Invoke-SasBluetoothSavedDevice $device $false $observe $reconnect $denyPair
        $receipt = [pscustomobject]@{
            Schema='sas-bluetooth-auto-attempt/v1';TimestampUtc=$now.ToString('o');
            DeviceId=$id;Action=$attempt.Action;Status=$attempt.Status;NativeResult=$attempt.NativeResult;
            Error=$attempt.Error;PhysicalAcceptance='UNKNOWN';DriverReset=$false;ServicePolicyChanged=$false
        }
        Write-SasBluetoothAutoRecord $EvidenceRoot $receipt
        $results += $receipt
        $Streaks[$id] = 0
    }
    if ($results.Count) { return $results }
    [pscustomobject]@{Status='MONITORING_NO_ACTION';Mutated=$false}
}

function Invoke-SasBluetoothAutoReconnect([string]$Command, [int]$IntervalSeconds, [string]$ScriptPath) {
    $localData = [Environment]::GetFolderPath([Environment+SpecialFolder]::LocalApplicationData)
    if (-not $localData -or [Diagnostics.Process]::GetCurrentProcess().SessionId -eq 0) {
        throw 'INTERACTIVE_USER_PROFILE_REQUIRED'
    }
    $profileRoot = Join-Path $localData 'SysAdminSuite\Bluetooth'
    $profilePath = Join-Path $profileRoot 'device-profile.json'
    if ($Command -in 'auto-install','auto-remove','auto-status') {
        Invoke-SasBluetoothAutoTask $Command $ScriptPath $IntervalSeconds $profilePath
        return
    }
    $evidenceRoot = Join-Path $localData 'SysAdminSuite\Evidence\Bluetooth\AutoReconnect'
    New-Item -ItemType Directory -Path $evidenceRoot -Force | Out-Null
    New-Item -ItemType Directory -Path $profileRoot -Force | Out-Null
    $streaks = @{}
    $initialized = $false
    $lastHealth = $null
    do {
        $lock = $null
        $results = @()
        try {
            # Coexist with manual restore/watch. Never race a second writer.
            $lock = [IO.File]::Open((Join-Path $profileRoot 'recovery.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
        } catch [IO.IOException] {
            $results = @([pscustomobject]@{Status='OTHER_RECOVERY_ACTIVE';Mutated=$false})
        }
        if ($null -ne $lock) {
            try {
                if (-not $initialized) {
                    Import-SasBluetoothHelper $evidenceRoot
                    $initialized = $true
                }
                $results = @(Invoke-SasBluetoothAutoScan $profilePath $evidenceRoot $streaks 2)
                if ($Command -eq 'auto-once') {
                    # A one-shot command also satisfies the two-observation gate.
                    Start-Sleep -Seconds 2
                    $results += @(Invoke-SasBluetoothAutoScan $profilePath $evidenceRoot $streaks 2)
                }
            } catch {
                $results = @([pscustomobject]@{Status='WATCH_ERROR_REQUIRES_INSPECTION';Mutated=$false})
                if ($lastHealth -ne 'WATCH_ERROR_REQUIRES_INSPECTION') {
                    Write-SasBluetoothAutoHealth $evidenceRoot 'WATCH_ERROR_REQUIRES_INSPECTION' $_.Exception.Message
                }
            } finally {
                $lock.Dispose()
            }
        }
        $statuses = @($results | ForEach-Object { $_.Status })
        $health = if ($statuses -contains 'HOST_SERVICE_NEEDS_EXPLICIT_REPAIR') {'HOST_SERVICE_NEEDS_EXPLICIT_REPAIR'}
            elseif ($statuses -contains 'OBSERVATION_UNAVAILABLE') {'OBSERVATION_UNAVAILABLE'}
            elseif ($statuses -contains 'WATCH_ERROR_REQUIRES_INSPECTION') {'WATCH_ERROR_REQUIRES_INSPECTION'}
            elseif ($statuses -contains 'NO_SAVED_DEVICES') {'NO_SAVED_DEVICES'}
            elseif ($statuses -contains 'OTHER_RECOVERY_ACTIVE') {'OTHER_RECOVERY_ACTIVE'}
            else {'MONITORING'}
        if ($health -ne $lastHealth) {
            if ($health -ne 'WATCH_ERROR_REQUIRES_INSPECTION') {
                Write-SasBluetoothAutoHealth $evidenceRoot $health 'STATE_TRANSITION'
            }
            $lastHealth = $health
        }
        $results | ConvertTo-Json -Depth 7 -Compress
        if ($Command -eq 'auto-once') { break }
        Start-Sleep -Seconds $IntervalSeconds
    } while ($true)
}
Export-ModuleMember -Function Invoke-SasBluetoothAutoReconnect,Test-SasBluetoothAutoCandidate,Get-SasBluetoothAutoRecentAttempts,Get-SasBluetoothAutoDisposition
