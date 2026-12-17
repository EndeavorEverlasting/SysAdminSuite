// Acoustic loopback sensor: default render meter vs default capture (microphone) meter.
// Bridges "Windows renders a signal" and "the room actually hears it" (#580).
// Opens a shared-mode capture stream only so the microphone meter is live; no audio is stored.
using System;
using System.Runtime.InteropServices;
using System.Threading;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasAcEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int flow, uint mask, out IntPtr devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out ISasAcDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcDevice {
    [PreserveSig] int Activate(ref Guid iid, uint clsctx, IntPtr parameters,
                              [MarshalAs(UnmanagedType.IUnknown)] out object target);
    [PreserveSig] int OpenPropertyStore(uint access, out IntPtr store);
    [PreserveSig] int GetId(out IntPtr deviceId);
    [PreserveSig] int GetState(out uint state);
}

[ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcMeter { [PreserveSig] int GetPeakValue(out float peak); }

[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcClient {
    [PreserveSig] int Initialize(int shareMode, uint flags, long duration, long period, IntPtr format, IntPtr session);
    [PreserveSig] int GetBufferSize(out uint frames);
    [PreserveSig] int GetStreamLatency(out long latency);
    [PreserveSig] int GetCurrentPadding(out uint padding);
    [PreserveSig] int IsFormatSupported(int shareMode, IntPtr format, out IntPtr closest);
    [PreserveSig] int GetMixFormat(out IntPtr format);
    [PreserveSig] int GetDevicePeriod(out long def, out long min);
    [PreserveSig] int Start();
    [PreserveSig] int Stop();
}

public sealed class SasAcousticWindow {
    public string RenderEndpointId { get; set; }
    public string CaptureEndpointId { get; set; }
    public float[] Render { get; set; }
    public float[] Capture { get; set; }
    public string Error { get; set; }
}

public static class SasAcousticAudioProbe {
    private const uint ClsctxAll = 23;

    private static ISasAcDevice Default(ISasAcEnumerator e, int flow) {
        ISasAcDevice d;
        Marshal.ThrowExceptionForHR(e.GetDefaultAudioEndpoint(flow, 1, out d));
        return d;
    }

    private static string Id(ISasAcDevice d) {
        IntPtr raw; Marshal.ThrowExceptionForHR(d.GetId(out raw));
        try { return Marshal.PtrToStringUni(raw); } finally { Marshal.FreeCoTaskMem(raw); }
    }

    private static T Activate<T>(ISasAcDevice d) {
        Guid iid = typeof(T).GUID; object o;
        Marshal.ThrowExceptionForHR(d.Activate(ref iid, ClsctxAll, IntPtr.Zero, out o));
        return (T)o;
    }

    public static SasAcousticWindow Sample(int samples, int intervalMs) {
        var w = new SasAcousticWindow { Render = new float[samples], Capture = new float[samples] };
        ISasAcClient capture = null;
        try {
            var e = (ISasAcEnumerator)new SasAcEnumeratorClass();
            var render = Default(e, 0);
            var mic = Default(e, 1);
            w.RenderEndpointId = Id(render);
            w.CaptureEndpointId = Id(mic);
            capture = Activate<ISasAcClient>(mic);
            IntPtr fmt; Marshal.ThrowExceptionForHR(capture.GetMixFormat(out fmt));
            try { Marshal.ThrowExceptionForHR(capture.Initialize(0, 0, 2000000, 0, fmt, IntPtr.Zero)); }
            finally { Marshal.FreeCoTaskMem(fmt); }
            Marshal.ThrowExceptionForHR(capture.Start());
            var renderMeter = Activate<ISasAcMeter>(render);
            var micMeter = Activate<ISasAcMeter>(mic);
            Thread.Sleep(200);
            for (int i = 0; i < samples; i++) {
                float r, c;
                Marshal.ThrowExceptionForHR(renderMeter.GetPeakValue(out r));
                Marshal.ThrowExceptionForHR(micMeter.GetPeakValue(out c));
                w.Render[i] = r; w.Capture[i] = c;
                Thread.Sleep(intervalMs);
            }
        } catch (Exception ex) {
            w.Error = ex.GetType().Name + ": " + ex.Message;
        } finally {
            if (capture != null) { capture.Stop(); Marshal.ReleaseComObject(capture); }
        }
        return w;
    }
}
