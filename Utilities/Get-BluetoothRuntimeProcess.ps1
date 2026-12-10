<#
.SYNOPSIS
Reports the current Windows Bluetooth Settings, shell window and service owners.
.DESCRIPTION
Use -OpenSettings to start Bluetooth Settings. Use -ObserveSeconds to watch for
a shell-owned Add a device dialog or service process change. Each PID is paired
with its process start time when Windows exposes it. The tool observes windows
in the invoking desktop session. It does not inject input or approve prompts.
#>
[CmdletBinding()]
param(
    [switch]$OpenSettings,
    [ValidateRange(0,120)][int]$ObserveSeconds = 0
)

$ErrorActionPreference = 'Stop'
$session = [Diagnostics.Process]::GetCurrentProcess().SessionId
if ($session -eq 0) { throw 'An interactive Windows session is required.' }

if (-not ('SasBluetoothWindows' -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class SasBluetoothWindows
{
    public sealed class Window
    {
        public uint ProcessId { get; set; }
        public string Handle { get; set; }
        public string Title { get; set; }
    }

    private delegate bool EnumWindow(IntPtr window, IntPtr parameter);
    [DllImport("user32.dll")] private static extern bool EnumWindows(EnumWindow callback, IntPtr parameter);
    [DllImport("user32.dll")] private static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32.dll")] private static extern uint GetWindowThreadProcessId(IntPtr window, out uint processId);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] private static extern int GetWindowText(IntPtr window, StringBuilder title, int count);

    public static Window[] Read(uint[] owners)
    {
        var results = new List<Window>();
        var processIds = new HashSet<uint>(owners);
        EnumWindows((window, parameter) =>
        {
            uint processId;
            GetWindowThreadProcessId(window, out processId);
            if (!processIds.Contains(processId) || !IsWindowVisible(window)) return true;
            var title = new StringBuilder(512);
            GetWindowText(window, title, title.Capacity);
            results.Add(new Window { ProcessId = processId, Handle = window.ToInt64().ToString("X"), Title = title.ToString() });
            return true;
        }, IntPtr.Zero);
        return results.ToArray();
    }
}
"@
}

if ($OpenSettings) { Start-Process 'ms-settings:bluetooth' }

$timer = [Diagnostics.Stopwatch]::StartNew()
$previous = $null
do {
    $ui = @(Get-Process SystemSettings,ShellExperienceHost -ErrorAction SilentlyContinue |
        Where-Object SessionId -eq $session)
    $services = @(Get-CimInstance Win32_Service -Filter "Name='bthserv' OR Name='DeviceAssociationService' OR Name LIKE 'BluetoothUserService[_]%'")
    $servicePids = @($services.ProcessId | Where-Object { $_ -gt 0 } | Sort-Object -Unique)
    $serviceProcesses = @(if ($servicePids.Count) { Get-Process -Id $servicePids -ErrorAction SilentlyContinue })
    $snapshot = [ordered]@{
        SessionId = $session
        UiProcesses = @($ui | Select-Object @{n='ProcessId';e={$_.Id}}, ProcessName, @{n='StartedUtc';e={if ($_.StartTime) {$_.StartTime.ToUniversalTime().ToString('o')}}})
        Windows = @([SasBluetoothWindows]::Read([uint32[]]@($ui.Id)) | Sort-Object ProcessId,Handle)
        Services = @($services | Sort-Object Name | Select-Object Name, State, ProcessId,
            @{n='StartedUtc';e={
                $owner = $serviceProcesses | Where-Object Id -eq $_.ProcessId | Select-Object -First 1
                if ($owner.StartTime) { $owner.StartTime.ToUniversalTime().ToString('o') } else { $null }
            }})
    }
    $signature = $snapshot | ConvertTo-Json -Depth 5 -Compress
    if ($signature -ne $previous) {
        $snapshot['ObservedUtc'] = [datetime]::UtcNow.ToString('o')
        $snapshot | ConvertTo-Json -Depth 5 -Compress
        $previous = $signature
    }
    if ($timer.Elapsed.TotalSeconds -ge $ObserveSeconds) { break }
    Start-Sleep -Seconds 1
} while ($true)
