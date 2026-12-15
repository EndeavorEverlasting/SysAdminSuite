using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Windows.Devices.Bluetooth;
using Windows.Devices.Enumeration;
using Windows.Foundation;

public static class SasBluetoothPairing
{
    public sealed class StableMatchWindow
    {
        private string lastId;
        private int samples;
        public bool Observe(string[] ids)
        {
            if (ids.Length != 1) { lastId = null; samples = 0; return false; }
            samples = ids[0] == lastId ? samples + 1 : 1;
            lastId = ids[0];
            return samples >= 12;
        }
    }
    public sealed class Mapping
    {
        public string Name { get; set; }
        public string DeviceId { get; set; }
        public bool Paired { get; set; }
        public bool? Connected { get; set; }
        public string State { get; set; }
    }

    public sealed class Endpoint
    {
        public string DeviceId { get; set; }
        public bool Paired { get; set; }
        public bool? Connected { get; set; }
        public bool? Present { get; set; }
        public bool CanPair { get; set; }
    }

    private const string ClassicProtocol = "e0cbf06c-cd8b-4647-bb8a-263b43f0f974";
    private const string LowEnergyProtocol = "bb7bb05e-5972-42b5-94fc-76eaa7084d49";
    private const string ProtocolProperty = "System.Devices.Aep.ProtocolId";
    private const string ConnectedProperty = "System.Devices.Aep.IsConnected";
    private const string PresentProperty = "System.Devices.Aep.IsPresent";

    private sealed class BluetoothWatch : IDisposable
    {
        private readonly DeviceWatcher watcher;
        private readonly Dictionary<string, DeviceInformation> devices =
            new Dictionary<string, DeviceInformation>(StringComparer.OrdinalIgnoreCase);

        public BluetoothWatch()
        {
            watcher = DeviceInformation.CreateWatcher(
                "(" + ProtocolProperty + ":=\"{" + ClassicProtocol + "}\" OR "
                    + ProtocolProperty + ":=\"{" + LowEnergyProtocol + "}\")",
                new[] { ProtocolProperty, ConnectedProperty, PresentProperty, "System.Devices.Aep.DeviceAddress" },
                DeviceInformationKind.AssociationEndpoint);
            watcher.Added += (sender, device) => { lock (devices) devices[device.Id] = device; };
            watcher.Updated += (sender, update) =>
            {
                lock (devices)
                {
                    DeviceInformation device;
                    if (devices.TryGetValue(update.Id, out device)) device.Update(update);
                }
            };
            watcher.Removed += (sender, update) => { lock (devices) devices.Remove(update.Id); };
            watcher.Start();
        }

        public T Read<T>(Func<IEnumerable<DeviceInformation>, T> read)
        {
            if (watcher.Status == DeviceWatcherStatus.Aborted)
                throw new InvalidOperationException("BLUETOOTH_ENUMERATION_ABORTED");
            lock (devices) return read(devices.Values.Where(d => IsProtocol(d, ClassicProtocol)
                || IsProtocol(d, LowEnergyProtocol)));
        }

        public void Dispose()
        {
            if (watcher.Status == DeviceWatcherStatus.Started ||
                watcher.Status == DeviceWatcherStatus.EnumerationCompleted)
                watcher.Stop();
        }
    }

    private static bool IsProtocol(DeviceInformation device, string protocol)
    {
        object value;
        return device.Properties.TryGetValue(ProtocolProperty, out value)
            && String.Equals(Convert.ToString(value).Trim('{', '}'), protocol, StringComparison.OrdinalIgnoreCase);
    }

    private static bool? ReadFlag(DeviceInformation device, string property)
    {
        object value;
        return device.Properties.TryGetValue(property, out value) && value is bool ? (bool?)value : null;
    }

    private static bool MatchesId(DeviceInformation device, string id)
    {
        return String.Equals(device.Id, id, StringComparison.OrdinalIgnoreCase);
    }

    public static async Task<Mapping[]> List()
    {
        using (var watch = new BluetoothWatch())
        {
            await Task.Delay(4000);
            return watch.Read(devices => devices.Where(d => d.Pairing.IsPaired).Select(d =>
            {
                bool? connected = ReadFlag(d, ConnectedProperty);
                return new Mapping { Name = d.Name, DeviceId = d.Id, Paired = true,
                    Connected = connected, State = connected == true ? "PAIRED_CONNECTED"
                        : connected == false ? "PAIRED_DISCONNECTED" : "PAIRED_CONNECTION_UNKNOWN" };
            }).ToArray());
        }
    }

    public static async Task<Endpoint> Observe(string id)
    {
        using (var watch = new BluetoothWatch())
        {
            await Task.Delay(4000);
            return watch.Read(devices =>
            {
                var device = devices.SingleOrDefault(d => MatchesId(d, id));
                return device == null ? null : new Endpoint { DeviceId = device.Id,
                    Paired = device.Pairing.IsPaired, CanPair = device.Pairing.CanPair,
                    Connected = ReadFlag(device, ConnectedProperty), Present = ReadFlag(device, PresentProperty) };
            });
        }
    }

    private static async Task<T> WaitFor<T>(IAsyncOperation<T> operation, int timeoutMs)
    {
        var task = operation.AsTask();
        if (await Task.WhenAny(task, Task.Delay(timeoutMs)) == task) return await task;
        operation.Cancel();
        throw new TimeoutException("BLUETOOTH_NATIVE_OPERATION_TIMEOUT");
    }

    public static async Task<string> Reconnect(string id)
    {
        using (var watch = new BluetoothWatch())
        {
            await Task.Delay(4000);
            var device = watch.Read(devices => devices.SingleOrDefault(d => MatchesId(d, id)));
            if (device == null || !device.Pairing.IsPaired) return "SAVED_PAIRED_ENDPOINT_NOT_OBSERVED";
            if (ReadFlag(device, ConnectedProperty) == true) return "ALREADY_CONNECTED";

            if (IsProtocol(device, LowEnergyProtocol))
            {
                using (var target = await WaitFor(BluetoothLEDevice.FromIdAsync(device.Id), 10000))
                {
                    if (target == null) return "LE_DEVICE_ACCESS_UNAVAILABLE";
                    var result = await WaitFor(target.GetGattServicesAsync(BluetoothCacheMode.Uncached), 15000);
                    foreach (var service in result.Services) service.Dispose();
                    return "GATT_DISCOVERY=" + result.Status;
                }
            }

            using (var target = await WaitFor(BluetoothDevice.FromIdAsync(device.Id), 10000))
            {
                if (target == null) return "CLASSIC_DEVICE_ACCESS_UNAVAILABLE";
                var result = await WaitFor(target.GetRfcommServicesAsync(BluetoothCacheMode.Uncached), 15000);
                foreach (var service in result.Services) service.Dispose();
                return "RFCOMM_DISCOVERY=" + result.Error;
            }
        }
    }

    public static Task<string> Run(string exactName) { return RunExact(exactName, null); }

    public static Task<string> RunExact(string exactName, string exactId)
    {
        return Pair(exactName, exactId, false);
    }

    public static Task<string> PairSaved(string id)
    {
        if (String.IsNullOrWhiteSpace(id)) throw new ArgumentException("SAVED_DEVICE_ID_REQUIRED");
        return Pair(null, id, true);
    }

    private static async Task<string> Pair(string exactName, string exactId, bool requirePresent, string expectedAddress = null)
    {
        using (var watch = new BluetoothWatch())
        {
            var stability = new StableMatchWindow();
            for (int attempt = 0; attempt < 80; attempt++)
            {
                var matches = watch.Read(devices => devices.Where(d =>
                    (exactName == null || d.Name == exactName)
                    && (String.IsNullOrEmpty(exactId) || MatchesId(d, exactId))
                    && (expectedAddress == null || HasExactClassicAddress(d, expectedAddress))
                    && (!requirePresent || ReadFlag(d, PresentProperty) == true)).ToArray());
                if (matches.Length > 1) return "AMBIGUOUS_NAME_USE_WINDOWS_UI";
                // The same ID must remain the sole match for about three seconds.
                if (stability.Observe(matches.Select(d => d.Id).ToArray()))
                {
                    var found = matches[0];
                    if (!requirePresent) Console.WriteLine("TARGET_FOUND=" + found.Name);
                    if (found.Pairing.IsPaired) return "ALREADY_PAIRED";
                    if (!found.Pairing.CanPair) return "TARGET_NOT_PAIRABLE";
                    var custom = found.Pairing.Custom;
                    custom.PairingRequested += (sender, request) =>
                    {
                        if (request.PairingKind == DevicePairingKinds.ConfirmOnly)
                            request.Accept();
                    };
                    try
                    {
                        return "PAIRING_RESULT=" + (await WaitFor(custom.PairAsync(DevicePairingKinds.ConfirmOnly), 30000)).Status;
                    }
                    catch (TimeoutException)
                    {
                        return "PAIRING_TIMEOUT_REQUIRES_INSPECTION";
                    }
                }
                await Task.Delay(250);
            }
            return "TARGET_NOT_DISCOVERED";
        }
    }

    // Separate complete-repair primitives. No authorization is inferred by
    // exposing these methods; only the interactive, scoped host cert runner
    // may dispatch them after its independent approval/baseline gates.
    public sealed class ExactClassicCandidate
    {
        public string DeviceId { get; set; }
        public string Name { get; set; }
        public string Address { get; set; }
        public bool Paired { get; set; }
        public bool? Present { get; set; }
        public bool CanPair { get; set; }
    }

    private const string DeviceAddressProperty = "System.Devices.Aep.DeviceAddress";

    private static string CanonicalAddress(string raw)
    {
        if (String.IsNullOrWhiteSpace(raw) ||
            !System.Text.RegularExpressions.Regex.IsMatch(raw,
                @"\A(?:[0-9A-Fa-f]{12}|(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|(?:[0-9A-Fa-f]{2}-){5}[0-9A-Fa-f]{2})\z"))
            return null;
        return raw.Replace(":", "").Replace("-", "").ToUpperInvariant();
    }

    private static bool HasExactClassicAddress(DeviceInformation d, string expected)
    {
        object value;
        return IsProtocol(d, ClassicProtocol) &&
            d.Properties.TryGetValue(DeviceAddressProperty, out value) &&
            String.Equals(CanonicalAddress(Convert.ToString(value)),
                CanonicalAddress(expected), StringComparison.Ordinal);
    }

    private static ExactClassicCandidate ToExactCandidate(DeviceInformation d)
    {
        object raw;
        d.Properties.TryGetValue(DeviceAddressProperty, out raw);
        return new ExactClassicCandidate { DeviceId = d.Id, Name = d.Name,
            Address = CanonicalAddress(Convert.ToString(raw)),
            Paired = d.Pairing.IsPaired, Present = ReadFlag(d, PresentProperty),
            CanPair = d.Pairing.CanPair };
    }

    public static async Task<ExactClassicCandidate> InspectExactClassic(
        string exactName, string expectedId, string expectedAddress)
    {
        if (String.IsNullOrWhiteSpace(exactName) ||
            CanonicalAddress(expectedAddress) == null)
            throw new ArgumentException("EXACT_CLASSIC_IDENTITY_REQUIRED");
        using (var watch = new BluetoothWatch())
        {
            await Task.Delay(4000);
            return watch.Read(devices =>
            {
                var matches = devices.Where(d => d.Name == exactName &&
                    HasExactClassicAddress(d, expectedAddress) &&
                    (String.IsNullOrEmpty(expectedId) || MatchesId(d, expectedId)))
                    .ToArray();
                if (matches.Length > 1)
                    throw new InvalidOperationException("AMBIGUOUS_CLASSIC_TARGET");
                return matches.Length == 1 ? ToExactCandidate(matches[0]) : null;
            });
        }
    }

    public static async Task<string> UnpairExactClassic(
        string exactName, string exactId, string expectedAddress)
    {
        if (String.IsNullOrWhiteSpace(exactId) ||
            CanonicalAddress(expectedAddress) == null)
            throw new ArgumentException("BOUND_EXACT_TARGET_REQUIRED");
        using (var watch = new BluetoothWatch())
        {
            await Task.Delay(4000);
            var matches = watch.Read(devices => devices.Where(d =>
                d.Name == exactName && MatchesId(d, exactId) &&
                HasExactClassicAddress(d, expectedAddress)).ToArray());
            if (matches.Length != 1) return "EXACT_TARGET_NOT_UNIQUE_OR_MISSING";
            if (!matches[0].Pairing.IsPaired) return "ALREADY_UNPAIRED_NOT_CERTIFIED";
            try
            {
                var result = await WaitFor(matches[0].Pairing.UnpairAsync(), 30000);
                return "UNPAIR_RESULT=" + result.Status;
            }
            catch (TimeoutException)
            {
                return "UNPAIR_TIMEOUT_EFFECT_UNKNOWN";
            }
        }
    }

    public static async Task<ExactClassicCandidate> DiscoverFreshExactClassic(
        string exactName, string expectedAddress)
    {
        if (String.IsNullOrWhiteSpace(exactName) ||
            CanonicalAddress(expectedAddress) == null)
            throw new ArgumentException("EXACT_CLASSIC_IDENTITY_REQUIRED");
        using (var watch = new BluetoothWatch())
        {
            var stable = new StableMatchWindow();
            for (int i = 0; i < 80; i++)
            {
                var matches = watch.Read(devices => devices.Where(d =>
                    d.Name == exactName && HasExactClassicAddress(d, expectedAddress) &&
                    ReadFlag(d, PresentProperty) == true && !d.Pairing.IsPaired).ToArray());
                if (matches.Length > 1)
                    throw new InvalidOperationException("AMBIGUOUS_CLASSIC_DISCOVERY");
                if (stable.Observe(matches.Select(d => d.Id).ToArray()))
                    return ToExactCandidate(matches[0]);
                await Task.Delay(250);
            }
            return null;
        }
    }

    public static Task<string> PairFreshExactClassic(
        string exactName, string exactId, string expectedAddress)
    {
        if (String.IsNullOrWhiteSpace(exactName) || String.IsNullOrWhiteSpace(exactId) ||
            CanonicalAddress(expectedAddress) == null)
            throw new ArgumentException("BOUND_EXACT_TARGET_REQUIRED");
        return Pair(exactName, exactId, true, expectedAddress);
    }
}
