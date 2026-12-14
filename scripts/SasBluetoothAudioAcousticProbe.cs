// Read-only acoustic discriminator: compare default-render peak vs default-capture peak.
// Nonzero render + near-zero capture while a tone plays supports connected-but-silent
// (speaker-side / RF path) vs host-not-rendering. Not operator audible witness.
using System;
using System.Runtime.InteropServices;
using System.Threading;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasAcousticEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcousticEnumerator {
    int Placeholder();
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out ISasAcousticDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcousticDevice {
    [PreserveSig] int Activate(ref Guid iid, uint clsctx, IntPtr parameters,
                              [MarshalAs(UnmanagedType.IUnknown)] out object target);
}

[ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAcousticMeter {
    [PreserveSig] int GetPeakValue(out float peak);
}

public sealed class SasBluetoothAudioAcousticProbeResult {
    public string Schema { get; set; }
    public string Effect { get; set; }
    public float RenderMedian { get; set; }
    public float CaptureMedian { get; set; }
    public string Classification { get; set; }
    public string NextGate { get; set; }
    public string Error { get; set; }
}

public static class SasBluetoothAudioAcousticProbe {
    private static float Peak(int flow) {
        var en = (ISasAcousticEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
        ISasAcousticDevice device;
        Marshal.ThrowExceptionForHR(en.GetDefaultAudioEndpoint(flow, 0, out device));
        object meter;
        Guid iid = typeof(ISasAcousticMeter).GUID;
        Marshal.ThrowExceptionForHR(device.Activate(ref iid, 23, IntPtr.Zero, out meter));
        float peak;
        Marshal.ThrowExceptionForHR(((ISasAcousticMeter)meter).GetPeakValue(out peak));
        return peak;
    }

    private static float Median(float[] values) {
        Array.Sort(values);
        int n = values.Length;
        if (n == 0) return 0f;
        if ((n % 2) == 1) return values[n / 2];
        return 0.5f * (values[(n / 2) - 1] + values[n / 2]);
    }

    public static SasBluetoothAudioAcousticProbeResult Probe(int samples, int delayMs) {
        var result = new SasBluetoothAudioAcousticProbeResult {
            Schema = "sas.bluetooth.silent-audio-acoustic-probe/v1",
            Effect = "LOCAL_READ_ONLY"
        };
        try {
            if (samples < 4) samples = 4;
            if (delayMs < 10) delayMs = 10;
            var render = new float[samples];
            var capture = new float[samples];
            for (int i = 0; i < samples; i++) {
                render[i] = Peak(0);
                capture[i] = Peak(1);
                Thread.Sleep(delayMs);
            }
            result.RenderMedian = Median(render);
            result.CaptureMedian = Median(capture);
            if (result.RenderMedian >= 0.02f && result.CaptureMedian < 0.02f) {
                result.Classification = "HOST_RENDERING_ACOUSTIC_SILENT";
                result.NextGate = "PHYSICAL_SPEAKER_POWER_OR_MODE_CYCLE";
            } else if (result.RenderMedian < 0.02f) {
                result.Classification = "HOST_NOT_RENDERING";
                result.NextGate = "ENSURE_VOLUME_THEN_KICK_THEN_MEDIA_RESTART";
            } else {
                result.Classification = "ACOUSTIC_ENERGY_DETECTED_OR_AMBIGUOUS";
                result.NextGate = "OPERATOR_AUDIBLE_WITNESS";
            }
        } catch (Exception ex) {
            result.Error = ex.GetType().Name + ": " + ex.Message;
            result.Classification = "PROBE_FAILED";
            result.NextGate = "RECONCILE_PROBE_FAILURE";
        }
        return result;
    }
}
