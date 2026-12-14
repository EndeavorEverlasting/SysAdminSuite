// Read-only Windows Core Audio endpoint and render-meter probe.
// No playback, service, radio, pairing, default-device or volume changes.
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasAudioEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAudioEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int flow, uint mask, out IntPtr devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out ISasAudioDevice device);
    [PreserveSig] int GetDevice([MarshalAs(UnmanagedType.LPWStr)] string id, out ISasAudioDevice device);
    [PreserveSig] int RegisterEndpointNotificationCallback(IntPtr callback);
    [PreserveSig] int UnregisterEndpointNotificationCallback(IntPtr callback);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAudioDevice {
    [PreserveSig] int Activate(ref Guid iid, uint clsctx, IntPtr parameters,
                              [MarshalAs(UnmanagedType.IUnknown)] out object target);
    [PreserveSig] int OpenPropertyStore(uint access, out IntPtr store);
    [PreserveSig] int GetId(out IntPtr deviceId);
    [PreserveSig] int GetState(out uint state);
}

[ComImport, Guid("C02216F6-8C67-4B5B-9D00-D008E73E0064"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAudioMeter {
    [PreserveSig] int GetPeakValue(out float peak);
    [PreserveSig] int GetMeteringChannelCount(out uint count);
    [PreserveSig] int GetChannelsPeakValues(uint count, IntPtr peakValues);
    [PreserveSig] int QueryHardwareSupport(out uint mask);
}

public sealed class SasAudioEndpointReading {
    public string Role { get; set; }
    public string EndpointId { get; set; }
    public uint State { get; set; }
    public float? Peak { get; set; }
    public string Error { get; set; }
}

public static class SasBluetoothAudioPath {
    // CLSCTX_ALL: in-process or local server, no native effect authorization.
    private const uint ClsctxAll = 23;

    public static SasAudioEndpointReading[] Capture() {
        var readings = new List<SasAudioEndpointReading>();
        ISasAudioEnumerator enumerator = null;
        try {
            enumerator = (ISasAudioEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
            for (int role = 0; role < 3; role++) {
                var item = new SasAudioEndpointReading();
                item.Role = role == 0 ? "Console" : role == 1 ? "Multimedia" : "Communications";
                ISasAudioDevice device = null;
                object meter = null;
                try {
                    int hr = enumerator.GetDefaultAudioEndpoint(0, role, out device);
                    Marshal.ThrowExceptionForHR(hr);
                    IntPtr rawId;
                    Marshal.ThrowExceptionForHR(device.GetId(out rawId));
                    try { item.EndpointId = Marshal.PtrToStringUni(rawId); }
                    finally { Marshal.FreeCoTaskMem(rawId); }
                    uint state;
                    Marshal.ThrowExceptionForHR(device.GetState(out state));
                    item.State = state;
                    Guid iid = typeof(ISasAudioMeter).GUID;
                    Marshal.ThrowExceptionForHR(device.Activate(ref iid, ClsctxAll, IntPtr.Zero, out meter));
                    float peak;
                    Marshal.ThrowExceptionForHR(((ISasAudioMeter)meter).GetPeakValue(out peak));
                    item.Peak = peak;
                } catch (Exception ex) {
                    item.Error = ex.GetType().Name + ": " + ex.Message;
                } finally {
                    if (meter != null && Marshal.IsComObject(meter)) Marshal.ReleaseComObject(meter);
                    if (device != null && Marshal.IsComObject(device)) Marshal.ReleaseComObject(device);
                }
                readings.Add(item);
            }
        } catch (Exception ex) {
            readings.Add(new SasAudioEndpointReading { Role = "Enumerator", Error = ex.GetType().Name + ": " + ex.Message });
        } finally {
            if (enumerator != null && Marshal.IsComObject(enumerator)) Marshal.ReleaseComObject(enumerator);
        }
        return readings.ToArray();
    }
}
