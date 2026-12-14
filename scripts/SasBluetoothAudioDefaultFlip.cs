// Briefly flip default render roles to an alternate active endpoint, then back to the
// exact target friendly-name match. Association-preserving A2DP renegotiation aid.
// Does not unpair, reset the radio, mute, or change volume.
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9")]
internal class SasPolicyConfigClient { }

[ComImport, Guid("F8679F50-850A-41CF-9C72-430F290290C8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasPolicyConfig {
    int P01(); int P02(); int P03(); int P04(); int P05(); int P06(); int P07(); int P08(); int P09(); int P10();
    [PreserveSig] int SetDefaultEndpoint([MarshalAs(UnmanagedType.LPWStr)] string deviceId, int role);
}

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasFlipEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasFlipEnumerator {
    [PreserveSig] int EnumAudioEndpoints(int dataFlow, uint stateMask, out ISasFlipCollection devices);
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out ISasFlipDevice endpoint);
    [PreserveSig] int GetDevice([MarshalAs(UnmanagedType.LPWStr)] string id, out ISasFlipDevice device);
}

[ComImport, Guid("0BD7A1BE-7A1A-44DB-8397-CC5392387B5E"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasFlipCollection {
    [PreserveSig] int GetCount(out uint count);
    [PreserveSig] int Item(uint index, out ISasFlipDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasFlipDevice {
    int ActivatePlaceholder();
    [PreserveSig] int OpenPropertyStore(uint access, out ISasFlipPropertyStore store);
    [PreserveSig] int GetId([MarshalAs(UnmanagedType.LPWStr)] out string id);
    [PreserveSig] int GetState(out uint state);
}

[ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasFlipPropertyStore {
    int CountPlaceholder(); int AtPlaceholder();
    [PreserveSig] int GetValue(ref SasFlipPropertyKey key, out SasFlipPropVariant value);
}

[StructLayout(LayoutKind.Sequential)]
internal struct SasFlipPropertyKey { public Guid fmtid; public uint pid; }

[StructLayout(LayoutKind.Sequential)]
internal struct SasFlipPropVariant {
    public ushort vt, w1, w2, w3;
    public IntPtr p;
}

public sealed class SasBluetoothAudioDefaultFlipResult {
    public string Schema { get; set; }
    public string Effect { get; set; }
    public string TargetName { get; set; }
    public string AlternateName { get; set; }
    public string Status { get; set; }
    public string Error { get; set; }
}

public static class SasBluetoothAudioDefaultFlip {
    public static SasBluetoothAudioDefaultFlipResult FlipToAlternateThenBack(string exactFriendlySubstring) {
        var result = new SasBluetoothAudioDefaultFlipResult {
            Schema = "sas.bluetooth.silent-audio-default-flip/v1",
            Effect = "ASSOCIATION_PRESERVING_DEFAULT_RENDER_FLIP_AND_RESTORE",
            Status = "NOT_RUN"
        };
        try {
            var en = (ISasFlipEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
            ISasFlipCollection col;
            Marshal.ThrowExceptionForHR(en.EnumAudioEndpoints(0, 1, out col));
            uint n; Marshal.ThrowExceptionForHR(col.GetCount(out n));
            string targetId = null, altId = null, targetName = null, altName = null;
            var key = new SasFlipPropertyKey { fmtid = new Guid("a45c254e-df1c-4efd-8020-67d146a850e0"), pid = 14 };
            for (uint i = 0; i < n; i++) {
                ISasFlipDevice d; Marshal.ThrowExceptionForHR(col.Item(i, out d));
                ISasFlipPropertyStore store; Marshal.ThrowExceptionForHR(d.OpenPropertyStore(0, out store));
                SasFlipPropVariant pv; Marshal.ThrowExceptionForHR(store.GetValue(ref key, out pv));
                string name = Marshal.PtrToStringUni(pv.p);
                string id; Marshal.ThrowExceptionForHR(d.GetId(out id));
                if (name != null && name.IndexOf(exactFriendlySubstring, StringComparison.OrdinalIgnoreCase) >= 0) {
                    targetId = id; targetName = name;
                } else if (altId == null && name != null &&
                           name.IndexOf("Lenovo USB Audio", StringComparison.OrdinalIgnoreCase) >= 0) {
                    altId = id; altName = name;
                }
            }
            result.TargetName = targetName;
            result.AlternateName = altName;
            if (targetId == null) { result.Status = "TARGET_MISSING"; return result; }
            if (altId == null) { result.Status = "ALTERNATE_MISSING"; return result; }
            var pol = (ISasPolicyConfig)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("870AF99C-171D-4F9E-AF0D-E63DF40C2BC9")));
            for (int role = 0; role < 3; role++) Marshal.ThrowExceptionForHR(pol.SetDefaultEndpoint(altId, role));
            System.Threading.Thread.Sleep(1500);
            for (int role = 0; role < 3; role++) Marshal.ThrowExceptionForHR(pol.SetDefaultEndpoint(targetId, role));
            result.Status = "FLIPPED_AND_RESTORED";
        } catch (Exception ex) {
            result.Status = "FAILED";
            result.Error = ex.GetType().Name + ": " + ex.Message;
        }
        return result;
    }
}
