using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using System.Runtime.InteropServices;

public static class SasBluetoothAudio
{
    private static readonly Guid EnumeratorClass = new Guid("bcde0395-e52f-467c-8e3d-c4579291692e");
    private static readonly Guid AudioPropertySet = new Guid("7fa06c40-b8f6-4c7e-8556-e8c33a12e54d");
    private static readonly Guid DeviceContainerKey = new Guid("8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c");
    private const uint Active = 1;
    private const uint Unplugged = 8;
    private const uint AllActivationContexts = 23;

    // Status is read-only. Effects must use the watchdog's guarded entrypoint.
    public static string Run(Guid container, string action)
    {
        if (action != "status") return "HOLD_UNGUARDED_AUDIO_EFFECT";
        return RunCore(container, action, null);
    }

    public static string RunGuardedConnect(Guid container, string[] holdPaths)
    {
        if (container == Guid.Empty || holdPaths == null || holdPaths.Length != 2)
            return "HOLD_INVALID_CONNECT_SCOPE";
        return RunCore(container, "connect", holdPaths);
    }

    private static string RunCore(Guid container, string action, string[] holdPaths)
    {
        var com = new Stack<object>();
        try
        {
            var enumerator = Track(com, (IAudioEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(EnumeratorClass)));
            IAudioCollection collection;
            enumerator.EnumAudioEndpoints(0, Active | Unplugged, out collection);
            Track(com, collection);
            uint count;
            collection.GetCount(out count);
            bool active = false;
            var filters = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            for (uint index = 0; index < count; index++)
            {
                IAudioDevice endpoint;
                collection.Item(index, out endpoint);
                Track(com, endpoint);
                if (ReadContainer(com, endpoint) != container) continue;

                var topology = Activate<ITopology>(com, endpoint);
                IConnector connector;
                topology.GetConnector(0, out connector);
                Track(com, connector);
                string filterId;
                connector.GetDeviceIdConnectedTo(out filterId);
                if (String.IsNullOrEmpty(filterId) ||
                    filterId.IndexOf("BTHENUM", StringComparison.OrdinalIgnoreCase) < 0) continue;

                uint state;
                endpoint.GetState(out state);
                active |= state == Active;
                filters.Add(filterId);
            }
            if (filters.Count == 0) return "AUDIO_RENDER_NOT_ENUMERATED";
            if (action == "status") return active ? "AUDIO_RENDER_ACTIVE" : "AUDIO_RENDER_UNPLUGGED";
            if (action != "connect" && action != "disconnect") throw new ArgumentException("Invalid audio action");
            if ((action == "connect") == active) return active ? "AUDIO_RENDER_ACTIVE" : "AUDIO_RENDER_UNPLUGGED";

            // One exact native filter only. No automatic disconnect/bounce.
            if (action != "connect" || filters.Count != 1) return "HOLD_AMBIGUOUS_AUDIO_FILTER";
            foreach (string id in filters)
            {
                IAudioDevice filter;
                enumerator.GetDevice(id, out filter);
                Track(com, filter);
                var control = Activate<IKsControl>(com, filter);
                var request = new KsProperty { Set = AudioPropertySet, Id = action == "connect" ? 0u : 1u, Flags = 1 };
                // This is the final native effect seam, after target resolution.
                // Both fresh quiet observations and input epoch must qualify.
                string gate = SasAudioMaintenanceGate.Check(holdPaths);
                if (gate != "QUIET_RESUME_CANDIDATE") return gate;
                uint returned;
                int hr = control.KsProperty(ref request, (uint)Marshal.SizeOf(typeof(KsProperty)), IntPtr.Zero, 0, out returned);
                Marshal.ThrowExceptionForHR(hr);
            }
            return action == "connect" ? "AUDIO_RECONNECT_REQUESTED" : "AUDIO_DISCONNECT_REQUESTED";
        }
        catch (COMException error)
        {
            return "AUDIO_CONTROL_HRESULT=0x" + error.HResult.ToString("X8");
        }
        finally
        {
            while (com.Count > 0) Marshal.ReleaseComObject(com.Pop());
        }
    }

    private static T Track<T>(Stack<object> objects, T instance)
    {
        objects.Push(instance);
        return instance;
    }

    private static T Activate<T>(Stack<object> objects, IAudioDevice device)
    {
        Guid id = typeof(T).GUID;
        object instance;
        device.Activate(ref id, AllActivationContexts, IntPtr.Zero, out instance);
        objects.Push(instance);
        return (T)instance;
    }

    private static Guid ReadContainer(Stack<object> objects, IAudioDevice device)
    {
        IPropertyStore store;
        device.OpenPropertyStore(0, out store);
        Track(objects, store);
        var key = new PropertyKey { Format = DeviceContainerKey, Id = 2 };
        PropVariant value;
        store.GetValue(ref key, out value);
        try
        {
            return value.Type == 72 && value.Pointer != IntPtr.Zero
                ? (Guid)Marshal.PtrToStructure(value.Pointer, typeof(Guid)) : Guid.Empty;
        }
        finally { PropVariantClear(ref value); }
    }

    [DllImport("ole32.dll")]
    private static extern int PropVariantClear(ref PropVariant value);

    [StructLayout(LayoutKind.Sequential)]
    private struct PropertyKey { public Guid Format; public uint Id; }

    [StructLayout(LayoutKind.Sequential)]
    private struct PropVariant
    {
        public ushort Type, Reserved1, Reserved2, Reserved3;
        public IntPtr Pointer, Extra;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct KsProperty { public Guid Set; public uint Id, Flags; }

    [ComImport, Guid("a95664d2-9614-4f35-a746-de8db63617e6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IAudioEnumerator
    {
        void EnumAudioEndpoints(int flow, uint states, out IAudioCollection devices);
        void GetDefaultAudioEndpoint(int flow, int role, out IAudioDevice device);
        void GetDevice([MarshalAs(UnmanagedType.LPWStr)] string id, out IAudioDevice device);
    }

    [ComImport, Guid("0bd7a1be-7a1a-44db-8397-cc5392387b5e"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IAudioCollection { void GetCount(out uint count); void Item(uint index, out IAudioDevice device); }

    [ComImport, Guid("d666063f-1587-4e43-81f1-b948e807363f"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IAudioDevice
    {
        void Activate(ref Guid id, uint context, IntPtr parameters, [MarshalAs(UnmanagedType.IUnknown)] out object instance);
        void OpenPropertyStore(uint mode, out IPropertyStore store);
        void GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
        void GetState(out uint state);
    }

    [ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPropertyStore
    {
        void GetCount(out uint count);
        void GetAt(uint index, out PropertyKey key);
        void GetValue(ref PropertyKey key, out PropVariant value);
    }

    [ComImport, Guid("2a07407e-6497-4a18-9787-32f79bd0d98f"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ITopology
    {
        void GetConnectorCount(out uint count);
        void GetConnector(uint index, out IConnector connector);
    }

    [ComImport, Guid("9c2c4058-23f5-41de-877a-df3af236a09e"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IConnector
    {
        void GetConnectorType(out int type);
        void GetDataFlow(out int flow);
        void ConnectTo(IConnector connector);
        void Disconnect();
        void IsConnected([MarshalAs(UnmanagedType.Bool)] out bool connected);
        void GetConnectedTo(out IConnector connector);
        void GetConnectorIdConnectedTo([MarshalAs(UnmanagedType.LPWStr)] out string id);
        void GetDeviceIdConnectedTo([MarshalAs(UnmanagedType.LPWStr)] out string id);
    }

    [ComImport, Guid("28f54685-06fd-11d2-b27a-00a0c9223196"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IKsControl
    {
        [PreserveSig]
        int KsProperty(ref KsProperty property, uint size, IntPtr data, uint dataSize, out uint returned);
    }
}

// SAS #610 consumer adapter for MoonWake #1052/#1240. This is a local
// audio-maintenance exclusion, not an independent grant of OS authority.
// Only counts/states are read; no audio capture, playback, keys, or content.
public sealed class SasAudioMaintenanceObservation
{
    public bool Known { get; set; }
    public int Session { get; set; }
    public uint Epoch { get; set; }
    public long IdleMs { get; set; }
    public long SampledMs { get; set; }
    public string Audio { get; set; }
}

public static class SasAudioMaintenanceGate
{
    private const long IdleFloorMs = 3000, FreshMs = 500, ConfirmMs = 200, QuietDwellMs = 3000;
    public static long NowMs() { return (long)(Stopwatch.GetTimestamp() * (1000.0 / Stopwatch.Frequency)); }

    // Pure non-authorizing predicate: native caller owns target/authority and lock.
    public static string Decide(SasAudioMaintenanceObservation first, SasAudioMaintenanceObservation second,
                                long now, bool held)
    {
        if (held) return "HOLD_OPERATOR_OR_INTENT";
        if (first == null || second == null || !first.Known || !second.Known ||
            first.Session <= 0 || first.Session != second.Session)
            return "HOLD_SESSION_OR_AUDIO_UNKNOWN";
        if (first.Audio != "QUIET" || second.Audio != "QUIET") return "HOLD_AUDIO_RED_ZONE";
        if (first.SampledMs < 0 || second.SampledMs < first.SampledMs ||
            second.SampledMs - first.SampledMs < ConfirmMs ||
            second.SampledMs - first.SampledMs > FreshMs + ConfirmMs ||
            now < second.SampledMs || now - second.SampledMs > FreshMs)
            return "HOLD_STALE_AUDIO_OBSERVATION";
        if (first.Epoch != second.Epoch || first.IdleMs < IdleFloorMs || second.IdleMs < IdleFloorMs)
            return "HOLD_OPERATOR_ACTIVE";
        return "QUIET_RESUME_CANDIDATE";
    }

    private static bool Held(string[] paths)
    {
        if (paths == null || paths.Length != 2) return true;
        foreach (string path in paths)
        {
            if (String.IsNullOrEmpty(path) || !Path.IsPathRooted(path)) return true;
            try { File.GetAttributes(path); return true; }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
            catch { return true; }
        }
        return false;
    }

    public static string Check(string[] paths)
    {
        try
        {
            if (Held(paths)) return "HOLD_OPERATOR_OR_INTENT";
            var first = Observe();
            long beforeWait = NowMs();
            if (!first.Known) return "HOLD_SESSION_OR_AUDIO_UNKNOWN";
            if (first.Audio != "QUIET") return "HOLD_AUDIO_RED_ZONE";
            if (first.IdleMs < IdleFloorMs) return "HOLD_OPERATOR_ACTIVE";
            if (beforeWait < first.SampledMs || beforeWait - first.SampledMs > FreshMs)
                return "HOLD_STALE_AUDIO_OBSERVATION";
            // A quiet snapshot is not an inactivity window. Require a sampled
            // quiet dwell and invalidate it on any new input, stream or unknown.
            long quietSince = first.SampledMs;
            var prior = first;
            do
            {
                Thread.Sleep((int)ConfirmMs);
                var next = Observe();
                string disposition = Decide(prior, next, NowMs(), Held(paths));
                if (disposition != "QUIET_RESUME_CANDIDATE") return disposition;
                prior = next;
            } while (prior.SampledMs - quietSince < QuietDwellMs);
            return "QUIET_RESUME_CANDIDATE";
        }
        catch { return "HOLD_SESSION_OR_AUDIO_UNKNOWN"; }
    }

    private static SasAudioMaintenanceObservation Observe()
    {
        var result = new SasAudioMaintenanceObservation { Audio = "UNKNOWN" };
        long start = NowMs();
        try
        {
            int session = InteractiveSession();
            if (session <= 0) return result;
            uint epoch, idle;
            if (!Input(out epoch, out idle)) return result;
            // Query every active render AND capture endpoint, including
            // non-default routes. An active stream is busy even at zero peak.
            string audio = AudioState();
            uint finalEpoch, finalIdle;
            if (InteractiveSession() != session || !Input(out finalEpoch, out finalIdle) ||
                finalEpoch != epoch) return result;
            long finish = NowMs();
            if (finish - start > FreshMs || audio == "UNKNOWN") return result;
            result.Known = true;
            result.Session = session;
            result.Epoch = epoch;
            result.IdleMs = finalIdle;
            result.SampledMs = finish;
            result.Audio = audio;
        }
        catch { }
        return result;
    }

    private static int InteractiveSession()
    {
        int session;
        using (var process = Process.GetCurrentProcess()) { session = process.SessionId; }
        // Local interactive console only. Locked/secure/remote/unknown = HOLD.
        if (session <= 0 || (uint)session != WTSGetActiveConsoleSessionId()) return -1;
        IntPtr desktop = OpenInputDesktop(0, false, 1);
        if (desktop == IntPtr.Zero) return -1;
        try
        {
            var name = new StringBuilder(256);
            uint required;
            if (!GetUserObjectInformation(desktop, 2, name, (uint)(name.Capacity * 2), out required))
                return -1;
            return String.Equals(name.ToString(), "Default", StringComparison.OrdinalIgnoreCase) ? session : -1;
        }
        finally { CloseDesktop(desktop); }
    }

    private static bool Input(out uint epoch, out uint idle)
    {
        var info = new LastInput { Size = (uint)Marshal.SizeOf(typeof(LastInput)) };
        epoch = idle = 0;
        if (!GetLastInputInfo(ref info)) return false;
        epoch = info.Tick;
        idle = unchecked((uint)Environment.TickCount - epoch);
        return idle <= Int32.MaxValue;
    }

    private static string AudioState()
    {
        var com = new Stack<object>();
        try
        {
            var e = Keep(com, (IEndpointEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(
                new Guid("bcde0395-e52f-467c-8e3d-c4579291692e"))));
            for (int flow = 0; flow <= 1; flow++)
            {
                IEndpointCollection endpoints;
                e.EnumAudioEndpoints(flow, 1, out endpoints);
                Keep(com, endpoints);
                uint count; endpoints.GetCount(out count);
                if (flow == 0 && count == 0) return "UNKNOWN";
                for (uint i = 0; i < count; i++)
                {
                    IEndpoint endpoint;
                    endpoints.Item(i, out endpoint);
                    Keep(com, endpoint);
                    var manager = Activate<ISessionManager>(com, endpoint);
                    ISessionEnumerator sessions; manager.GetSessionEnumerator(out sessions);
                    Keep(com, sessions);
                    int n; sessions.GetCount(out n);
                    if (n < 0) return "UNKNOWN";
                    for (int j = 0; j < n; j++)
                    {
                        ISession session; sessions.GetSession(j, out session); Keep(com, session);
                        int state; session.GetState(out state);
                        if (state == 1) return flow == 0 ? "RENDER_ACTIVE" : "CAPTURE_ACTIVE";
                        if (state != 0 && state != 2) return "UNKNOWN";
                    }
                    // Also reject positive render peak (including non-default
                    // output); peak zero never overrides an active session.
                    if (flow == 0)
                    {
                        float peak; Activate<IMeter>(com, endpoint).GetPeakValue(out peak);
                        if (Single.IsNaN(peak) || Single.IsInfinity(peak) || peak < 0 || peak > 1) return "UNKNOWN";
                        if (peak > 0) return "RENDER_ACTIVE";
                    }
                }
            }
            // A point-in-time Core Audio enumeration is not a guarantee of
            // exhaustive stream coverage (including new/exclusive streams).
            // The caller may use this as a local exclusion only; full native
            // conformance and protected-session arbitration are separate gates.
            return "QUIET";
        }
        catch { return "UNKNOWN"; }
        finally
        {
            while (com.Count > 0)
            {
                object item = com.Pop();
                if (item != null && Marshal.IsComObject(item)) Marshal.ReleaseComObject(item);
            }
        }
    }

    private static T Keep<T>(Stack<object> objects, T item) where T : class
    {
        if (item == null) throw new InvalidOperationException("Missing audio observation interface");
        objects.Push(item); return item;
    }
    private static T Activate<T>(Stack<object> objects, IEndpoint endpoint)
    {
        Guid iid = typeof(T).GUID; object obj;
        endpoint.Activate(ref iid, 23, IntPtr.Zero, out obj);
        return (T)Keep(objects, obj);
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct LastInput { public uint Size, Tick; }
    [DllImport("user32.dll")] [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetLastInputInfo(ref LastInput info);
    [DllImport("kernel32.dll")] private static extern uint WTSGetActiveConsoleSessionId();
    [DllImport("user32.dll")] private static extern IntPtr OpenInputDesktop(uint flags, [MarshalAs(UnmanagedType.Bool)] bool inherit, uint access);
    [DllImport("user32.dll", EntryPoint="GetUserObjectInformationW", CharSet=CharSet.Unicode)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetUserObjectInformation(IntPtr handle, int index, StringBuilder value, uint size, out uint required);
    [DllImport("user32.dll")] [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool CloseDesktop(IntPtr desktop);

    [ComImport, Guid("a95664d2-9614-4f35-a746-de8db63617e6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IEndpointEnumerator { void EnumAudioEndpoints(int flow, uint states, out IEndpointCollection devices); }
    [ComImport, Guid("0bd7a1be-7a1a-44db-8397-cc5392387b5e"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IEndpointCollection { void GetCount(out uint count); void Item(uint index, out IEndpoint endpoint); }
    [ComImport, Guid("d666063f-1587-4e43-81f1-b948e807363f"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IEndpoint
    {
        void Activate(ref Guid iid, uint context, IntPtr parameters, [MarshalAs(UnmanagedType.IUnknown)] out object instance);
    }
    [ComImport, Guid("77aa99a0-1bd6-484f-8bc7-2c654c9a9b6f"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ISessionManager
    {
        void GetAudioSessionControl(ref Guid session, uint flags, out IntPtr control);
        void GetSimpleAudioVolume(ref Guid session, uint flags, out IntPtr volume);
        void GetSessionEnumerator(out ISessionEnumerator sessions);
    }
    [ComImport, Guid("e2f5bb11-0570-40ca-acdd-3aa01277dee8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ISessionEnumerator { void GetCount(out int count); void GetSession(int index, out ISession session); }
    [ComImport, Guid("f4b1a599-7266-4319-a8ca-e70acb11e8cd"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface ISession { void GetState(out int state); }
    [ComImport, Guid("c02216f6-8c67-4b5b-9d00-d008e73e0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMeter { void GetPeakValue(out float peak); }
}
