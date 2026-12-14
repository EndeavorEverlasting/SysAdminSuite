// Association-preserving Core Audio kick for connected-but-silent Bluetooth render.
// Opens IAudioClient on the current default render endpoint, shared-mode Initialize,
// brief Start/Stop/Reset. Does not unpair, reset the radio, change defaults, or alter volume.
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasKickAudioEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasKickAudioEnumerator {
    int Placeholder();
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out ISasKickAudioDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasKickAudioDevice {
    [PreserveSig] int Activate(ref Guid iid, uint clsctx, IntPtr parameters,
                              [MarshalAs(UnmanagedType.IUnknown)] out object target);
    [PreserveSig] int OpenPropertyStore(uint access, out IntPtr store);
    [PreserveSig] int GetId(out IntPtr deviceId);
    [PreserveSig] int GetState(out uint state);
}

[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasKickAudioClient {
    [PreserveSig] int Initialize(int shareMode, uint streamFlags, long bufferDuration, long periodicity,
                                 IntPtr format, [In] ref Guid audioSessionGuid);
    [PreserveSig] int GetBufferSize(out uint numBufferFrames);
    [PreserveSig] int GetStreamLatency(out long latency);
    [PreserveSig] int GetCurrentPadding(out uint padding);
    [PreserveSig] int IsFormatSupported(int shareMode, IntPtr format, out IntPtr closestMatch);
    [PreserveSig] int GetMixFormat(out IntPtr deviceFormat);
    [PreserveSig] int GetDevicePeriod(out long defaultPeriod, out long minimumPeriod);
    [PreserveSig] int Start();
    [PreserveSig] int Stop();
    [PreserveSig] int Reset();
}

public sealed class SasBluetoothAudioKickResult {
    public string Schema { get; set; }
    public string Effect { get; set; }
    public string EndpointId { get; set; }
    public uint EndpointState { get; set; }
    public string InitializeHr { get; set; }
    public bool StartedStopped { get; set; }
    public string Error { get; set; }
}

public static class SasBluetoothAudioKick {
    private const uint ClsctxAll = 23;
    private const long OneSecondHns = 10000000;

    public static SasBluetoothAudioKickResult KickDefaultConsoleRender() {
        var result = new SasBluetoothAudioKickResult {
            Schema = "sas.bluetooth.silent-audio-kick/v1",
            Effect = "ASSOCIATION_PRESERVING_IAUDIOCLIENT_OPEN_START_STOP",
            StartedStopped = false
        };
        ISasKickAudioEnumerator enumerator = null;
        ISasKickAudioDevice device = null;
        object clientObj = null;
        IntPtr format = IntPtr.Zero;
        try {
            enumerator = (ISasKickAudioEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
            int hr = enumerator.GetDefaultAudioEndpoint(0, 0, out device);
            Marshal.ThrowExceptionForHR(hr);
            IntPtr rawId;
            Marshal.ThrowExceptionForHR(device.GetId(out rawId));
            try { result.EndpointId = Marshal.PtrToStringUni(rawId); }
            finally { Marshal.FreeCoTaskMem(rawId); }
            uint state;
            Marshal.ThrowExceptionForHR(device.GetState(out state));
            result.EndpointState = state;

            Guid iid = typeof(ISasKickAudioClient).GUID;
            Marshal.ThrowExceptionForHR(device.Activate(ref iid, ClsctxAll, IntPtr.Zero, out clientObj));
            var client = (ISasKickAudioClient)clientObj;
            Marshal.ThrowExceptionForHR(client.GetMixFormat(out format));
            Guid session = Guid.Empty;
            int initHr = client.Initialize(0, 0, OneSecondHns, 0, format, ref session);
            result.InitializeHr = "0x" + initHr.ToString("X8");
            if (initHr == 0) {
                Marshal.ThrowExceptionForHR(client.Start());
                System.Threading.Thread.Sleep(300);
                Marshal.ThrowExceptionForHR(client.Stop());
                Marshal.ThrowExceptionForHR(client.Reset());
                result.StartedStopped = true;
            }
        } catch (Exception ex) {
            result.Error = ex.GetType().Name + ": " + ex.Message;
        } finally {
            if (format != IntPtr.Zero) Marshal.FreeCoTaskMem(format);
            if (clientObj != null && Marshal.IsComObject(clientObj)) Marshal.ReleaseComObject(clientObj);
            if (device != null && Marshal.IsComObject(device)) Marshal.ReleaseComObject(device);
            if (enumerator != null && Marshal.IsComObject(enumerator)) Marshal.ReleaseComObject(enumerator);
        }
        return result;
    }
}
