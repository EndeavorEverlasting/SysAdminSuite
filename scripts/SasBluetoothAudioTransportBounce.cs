// Association-preserving A2DP/ACL bounce for connected-but-silent Classic speakers.
// Disconnects the Bluetooth link without unpairing, then forces service discovery reconnect.
// Bypasses restore no-op when Windows already reports Connected. Never touches the shared
// radio power state or non-matching devices (mouse/keyboard stay untouched).
using System;
using System.Linq;
using System.Runtime.InteropServices;
using System.Threading.Tasks;
using Windows.Devices.Bluetooth;
using Windows.Devices.Enumeration;
using Windows.Foundation;

public sealed class SasBluetoothAudioTransportBounceResult
{
    public string Schema { get; set; }
    public string Effect { get; set; }
    public string Status { get; set; }
    public string ExactName { get; set; }
    public string DeviceIdPresent { get; set; }
    public string BluetoothAddressHex { get; set; }
    public string BeforeConnection { get; set; }
    public string AfterDisconnect { get; set; }
    public string ReconnectDiscovery { get; set; }
    public string AfterReconnect { get; set; }
    public uint DisconnectWin32 { get; set; }
    public string Error { get; set; }
    public bool Unpair { get; set; }
    public bool RadioReset { get; set; }
}

public static class SasBluetoothAudioTransportBounce
{
    [StructLayout(LayoutKind.Sequential)]
    private struct BLUETOOTH_FIND_RADIO_PARAMS
    {
        public uint dwSize;
    }

    [StructLayout(LayoutKind.Explicit)]
    private struct BLUETOOTH_ADDRESS
    {
        [FieldOffset(0)] public ulong ullLong;
    }

    [DllImport("bthprops.cpl", SetLastError = true)]
    private static extern IntPtr BluetoothFindFirstRadio(ref BLUETOOTH_FIND_RADIO_PARAMS pbtfrp, out IntPtr phRadio);

    [DllImport("bthprops.cpl", SetLastError = true)]
    private static extern bool BluetoothFindRadioClose(IntPtr hFind);

    [DllImport("bthprops.cpl", SetLastError = true)]
    private static extern uint BluetoothDisconnectDevice(IntPtr hRadio, ref BLUETOOTH_ADDRESS pAddress);

    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool CloseHandle(IntPtr hObject);

    private static async Task<T> WaitFor<T>(IAsyncOperation<T> operation, int timeoutMs)
    {
        var task = operation.AsTask();
        if (await Task.WhenAny(task, Task.Delay(timeoutMs)) == task) return await task;
        operation.Cancel();
        throw new TimeoutException("BLUETOOTH_NATIVE_OPERATION_TIMEOUT");
    }

    private static DeviceInformation FindExact(string exactName)
    {
        string[] selectors = {
            BluetoothDevice.GetDeviceSelectorFromPairingState(true),
            BluetoothDevice.GetDeviceSelector(),
            "System.Devices.Aep.ProtocolId:=\"{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}\""
        };
        foreach (var selector in selectors)
        {
            var devices = WaitFor(DeviceInformation.FindAllAsync(selector), 15000).GetAwaiter().GetResult();
            var matches = devices.Where(d => d.Name == exactName).ToArray();
            if (matches.Length == 1) return matches[0];
            if (matches.Length > 1) throw new InvalidOperationException("AMBIGUOUS_NAME");
        }
        return null;
    }

    private static uint DisconnectAddress(ulong bluetoothAddress)
    {
        var addr = new BLUETOOTH_ADDRESS { ullLong = bluetoothAddress };
        var findParams = new BLUETOOTH_FIND_RADIO_PARAMS { dwSize = (uint)Marshal.SizeOf(typeof(BLUETOOTH_FIND_RADIO_PARAMS)) };
        IntPtr hRadio;
        IntPtr hFind = BluetoothFindFirstRadio(ref findParams, out hRadio);
        if (hFind == IntPtr.Zero || hRadio == IntPtr.Zero)
            throw new InvalidOperationException("RADIO_HANDLE_UNAVAILABLE win32=" + Marshal.GetLastWin32Error());
        try { return BluetoothDisconnectDevice(hRadio, ref addr); }
        finally
        {
            CloseHandle(hRadio);
            BluetoothFindRadioClose(hFind);
        }
    }

    public static SasBluetoothAudioTransportBounceResult BounceExactClassic(string exactName)
    {
        return BounceExactClassicOrAddress(exactName, null);
    }

    public static SasBluetoothAudioTransportBounceResult BounceExactClassicOrAddress(string exactName, string optionalAddressHex)
    {
        var result = new SasBluetoothAudioTransportBounceResult
        {
            Schema = "sas.bluetooth.silent-audio-transport-bounce/v1",
            Effect = "ASSOCIATION_PRESERVING_ACL_DISCONNECT_RECONNECT",
            ExactName = exactName,
            Unpair = false,
            RadioReset = false,
            DeviceIdPresent = "NO"
        };
        try
        {
            if (string.IsNullOrWhiteSpace(exactName) && string.IsNullOrWhiteSpace(optionalAddressHex))
            {
                result.Status = "EXACT_NAME_OR_ADDRESS_REQUIRED";
                result.Error = "EXACT_NAME_OR_ADDRESS_REQUIRED";
                return result;
            }

            string deviceId = null;
            ulong address = 0;
            DeviceInformation info = null;
            if (!string.IsNullOrWhiteSpace(exactName))
            {
                info = FindExact(exactName);
            }
            if (info != null)
            {
                deviceId = info.Id;
                result.DeviceIdPresent = "YES";
                using (var probe = WaitFor(BluetoothDevice.FromIdAsync(info.Id), 10000).GetAwaiter().GetResult())
                {
                    if (probe == null)
                    {
                        result.Status = "CLASSIC_DEVICE_ACCESS_UNAVAILABLE";
                        result.Error = "CLASSIC_DEVICE_ACCESS_UNAVAILABLE";
                        return result;
                    }
                    address = probe.BluetoothAddress;
                    result.BluetoothAddressHex = address.ToString("X12");
                    result.BeforeConnection = probe.ConnectionStatus.ToString();
                }
            }
            else if (!string.IsNullOrWhiteSpace(optionalAddressHex))
            {
                var hex = optionalAddressHex.Trim().Replace(":", "").Replace("-", "");
                address = Convert.ToUInt64(hex, 16);
                result.BluetoothAddressHex = address.ToString("X12");
                result.BeforeConnection = "UNKNOWN_ADDRESS_FALLBACK";
                result.DeviceIdPresent = "ADDRESS_FALLBACK";
            }
            else
            {
                result.Status = "TARGET_NOT_OBSERVED";
                result.Error = "TARGET_NOT_OBSERVED";
                return result;
            }

            result.DisconnectWin32 = DisconnectAddress(address);
            if (result.DisconnectWin32 != 0)
            {
                result.Status = "DISCONNECT_FAILED";
                result.Error = "BluetoothDisconnectDevice=" + result.DisconnectWin32;
                return result;
            }

            Task.Delay(2000).GetAwaiter().GetResult();

            if (deviceId == null)
            {
                // Address-only path: disconnect done; host audio stack should renegotiate on next render.
                result.AfterDisconnect = "DISCONNECT_ISSUED_ADDRESS_FALLBACK";
                result.ReconnectDiscovery = "ADDRESS_FALLBACK_NO_RFCOMM";
                result.AfterReconnect = "UNVERIFIED";
                result.Status = "TRANSPORT_BOUNCE_COMPLETED_AWAITING_AUDIBLE_WITNESS";
                return result;
            }

            using (var again = WaitFor(BluetoothDevice.FromIdAsync(deviceId), 10000).GetAwaiter().GetResult())
            {
                if (again == null)
                {
                    result.Status = "RECONNECT_DEVICE_UNAVAILABLE";
                    result.Error = "RECONNECT_DEVICE_UNAVAILABLE";
                    return result;
                }
                result.AfterDisconnect = again.ConnectionStatus.ToString();
                var discovery = WaitFor(again.GetRfcommServicesAsync(BluetoothCacheMode.Uncached), 15000)
                    .GetAwaiter().GetResult();
                foreach (var service in discovery.Services) service.Dispose();
                result.ReconnectDiscovery = "RFCOMM_DISCOVERY=" + discovery.Error;
                Task.Delay(1500).GetAwaiter().GetResult();
                result.AfterReconnect = again.ConnectionStatus.ToString();
            }

            result.Status = "TRANSPORT_BOUNCE_COMPLETED_AWAITING_AUDIBLE_WITNESS";
            return result;
        }
        catch (Exception ex)
        {
            result.Status = "TRANSPORT_BOUNCE_FAILED";
            result.Error = ex.GetType().Name + ": " + ex.Message;
            return result;
        }
    }
}
