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
    [PreserveSig] int Reset();
    [PreserveSig] int SetEventHandle(IntPtr handle);
    [PreserveSig] int GetService(ref Guid iid, [MarshalAs(UnmanagedType.IUnknown)] out object service);
}

[ComImport, Guid("F294ACFC-3146-4483-A7BF-ADDCA7C260E2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcRenderClient {
    [PreserveSig] int GetBuffer(uint frames, out IntPtr data);
    [PreserveSig] int ReleaseBuffer(uint frames, uint flags);
}

public sealed class SasAcousticWindow {
    public string RenderEndpointId { get; set; }
    public string CaptureEndpointId { get; set; }
    public float[] Render { get; set; }
    public float[] Capture { get; set; }
    public string Error { get; set; }
    public long ToneFramesWritten { get; set; }
    public int ToneRate { get; set; }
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

    public static SasAcousticWindow Sample(int samples, int intervalMs) { return Sample(samples, intervalMs, 0, 0f); }

    // Tone is rendered by this process through a shared WASAPI stream on the default render
    // endpoint, refilled every sample, so the render meter and the room see the same signal.
    // (System.Media.SoundPlayer was measured on 2026-12-16 to leave the BT render meter at zero.)
    public static SasAcousticWindow Sample(int samples, int intervalMs, double toneHz, float amplitude) {
        var w = new SasAcousticWindow { Render = new float[samples], Capture = new float[samples] };
        ISasAcClient capture = null, player = null;
        try {
            var e0 = (ISasAcEnumerator)new SasAcEnumeratorClass();
            ISasAcRenderClient feed = null; int channels = 0, rate = 0, kind = 0; uint frames = 0; long phase = 0;
            if (toneHz > 0) {
                player = Activate<ISasAcClient>(Default(e0, 0));
                IntPtr pf; Marshal.ThrowExceptionForHR(player.GetMixFormat(out pf));
                try {
                    ushort tag = (ushort)Marshal.ReadInt16(pf, 0); channels = Marshal.ReadInt16(pf, 2);
                    rate = Marshal.ReadInt32(pf, 4); int bits = Marshal.ReadInt16(pf, 14);
                    bool isFloat = tag == 3 || (tag == 0xFFFE && Marshal.ReadInt32(pf, 24) == 3);
                    kind = (isFloat && bits == 32) ? 1 : (!isFloat && bits == 16) ? 2 : 0;
                    if (kind == 0) throw new NotSupportedException("TONE_FORMAT_UNSUPPORTED tag=" + tag + " bits=" + bits);
                    Marshal.ThrowExceptionForHR(player.Initialize(0, 0, 3000000, 0, pf, IntPtr.Zero));
                } finally { Marshal.FreeCoTaskMem(pf); }
                Marshal.ThrowExceptionForHR(player.GetBufferSize(out frames));
                Guid rid = typeof(ISasAcRenderClient).GUID; object svc;
                Marshal.ThrowExceptionForHR(player.GetService(ref rid, out svc));
                feed = (ISasAcRenderClient)svc;
            }
            Action fill = () => {
                if (feed == null) return;
                uint pad; Marshal.ThrowExceptionForHR(player.GetCurrentPadding(out pad));
                uint n = frames - pad; if (n == 0) return;
                IntPtr buf; Marshal.ThrowExceptionForHR(feed.GetBuffer(n, out buf));
                for (uint f = 0; f < n; f++, phase++) {
                    double v = amplitude * Math.Sin(2 * Math.PI * toneHz * phase / rate);
                    for (int ch = 0; ch < channels; ch++) {
                        int idx = (int)(f * channels + ch);
                        if (kind == 1) Marshal.WriteInt32(buf, idx * 4, BitConverter.ToInt32(BitConverter.GetBytes((float)v), 0));
                        else Marshal.WriteInt16(buf, idx * 2, (short)(v * 32767));
                    }
                }
                Marshal.ThrowExceptionForHR(feed.ReleaseBuffer(n, 0)); w.ToneFramesWritten = phase; w.ToneRate = rate;
            };
            if (player != null) { fill(); Marshal.ThrowExceptionForHR(player.Start()); }
            for (int warm = 0; player != null && warm < 30; warm++) { Thread.Sleep(100); fill(); } // BT A2DP stream start latency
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
            fill(); Thread.Sleep(intervalMs); fill();
            int toneSamples = (int)(samples * 0.7); // tail stays quiet so the room floor is measured too
            for (int i = 0; i < samples; i++) {
                if (i < toneSamples) fill();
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
            if (player != null) { player.Stop(); Marshal.ReleaseComObject(player); }
        }
        return w;
    }
}
