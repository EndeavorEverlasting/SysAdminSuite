# SysAdminSuite local host read-only inspection. No service/driver/device mutations.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Bluetooth','WindowsServices','IntelDrivers')]
    [string]$Domain
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# Child-process stdout must be UTF-8 for JSON/Unicode driver and service names.
# This is process-local; it does not change a user or machine setting.
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding

try {
    $records = @()
    $truncated = $false
    switch ($Domain) {
        'Bluetooth' {
            # Reuse the existing Windows Bluetooth adapter instead of the
            # 'Add device' dialog, which excludes paired hidden devices.
            $front = Join-Path (Split-Path $PSScriptRoot -Parent) 'SasBluetooth.cmd'
            if (-not (Test-Path -LiteralPath $front -PathType Leaf)) {
                throw 'BLUETOOTH_FRONT_DOOR_UNAVAILABLE'
            }
            $capabilities = (& $front capabilities 2>$null | Out-String).Trim()
            if ($LASTEXITCODE -ne 0 -or -not $capabilities) { throw 'BLUETOOTH_CAPABILITIES_UNAVAILABLE' }
            # Reuse the same saved/paired device helper without its legacy
            # secondary raw mappings.json copy; the Findings receipt is owner.
            $paired = (& $front list -NoEvidenceFile 2>$null | Out-String).Trim()
            if ($LASTEXITCODE -ne 0 -or -not $paired) { throw 'BLUETOOTH_MAPPING_UNAVAILABLE' }
            $records = @(
                [pscustomobject]@{ Kind = 'capabilities'; Json = $capabilities },
                [pscustomobject]@{ Kind = 'paired_and_disconnected'; Json = $paired }
            )
        }
        'WindowsServices' {
            $all = @(Get-CimInstance -ClassName Win32_Service -ErrorAction Stop |
                Sort-Object Name |
                Select-Object Name, DisplayName, State, StartMode, ProcessId)
            $truncated = $all.Count -gt 800
            $records = @($all | Select-Object -First 800)
        }
        'IntelDrivers' {
            # Identity and version inventory ONLY. No driver download,
            # install, disable, re-enumeration or Windows Update invocation.
            $all = @(Get-CimInstance -ClassName Win32_PnPSignedDriver -ErrorAction Stop |
                Where-Object {
                    $_.Manufacturer -match '(?i)Intel' -or
                    $_.DriverProviderName -match '(?i)Intel' -or
                    $_.DeviceName -match '(?i)Intel'
                } |
                Sort-Object DeviceName |
                Select-Object DeviceName, Manufacturer, DriverProviderName,
                    DriverVersion, DriverDate, InfName, IsSigned, Signer)
            $truncated = $all.Count -gt 800
            $records = @($all | Select-Object -First 800)
        }
    }
    [pscustomobject]@{
        schema_version = 'sas-host-inspection/v1'
        domain = $Domain
        status = 'OBSERVED_READ_ONLY'
        recorded_utc = [DateTime]::UtcNow.ToString('o')
        record_count = @($records).Count
        truncated = $truncated
        target_mutated = $false
        actor_identity = 'UNVERIFIED_LOCAL_PROCESS_CALLER'
        records = @($records)
    } | ConvertTo-Json -Depth 6 -Compress
    exit 0
} catch {
    # Device paths and service/driver details must not escape to MCP stderr.
    [Console]::Error.WriteLine('WINDOWS_READ_ONLY_PROBE_FAILED')
    exit 2
}
