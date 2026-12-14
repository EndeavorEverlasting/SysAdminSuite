// Ensure default console render endpoint is unmuted and at a usable scalar volume.
// Association-preserving; does not unpair, reset radio, or change the default device.
using System;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
internal class SasVolEnumeratorClass { }

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasVolEnumerator {
    int Placeholder();
    [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out ISasVolDevice device);
}

[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasVolDevice {
    [PreserveSig] int Activate(ref Guid iid, uint clsctx, IntPtr parameters,
                              [MarshalAs(UnmanagedType.IUnknown)] out object target);
}

[ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
internal interface ISasAudioEndpointVolume {
    int RegisterControlChangeNotify(IntPtr notify);
    int UnregisterControlChangeNotify(IntPtr notify);
    int GetChannelCount(out uint count);
    int SetMasterVolumeLevel(float levelDb, Guid eventContext);
    int SetMasterVolumeLevelScalar(float level, Guid eventContext);
    int GetMasterVolumeLevel(out float levelDb);
    int GetMasterVolumeLevelScalar(out float level);
    int SetChannelVolumeLevel(uint channel, float levelDb, Guid eventContext);
    int SetChannelVolumeLevelScalar(uint channel, float level, Guid eventContext);
    int GetChannelVolumeLevel(uint channel, out float levelDb);
    int GetChannelVolumeLevelScalar(uint channel, out float level);
    int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, Guid eventContext);
    int GetMute(out bool mute);
}

public sealed class SasBluetoothAudioEnsureVolumeResult {
    public string Schema { get; set; }
    public string Effect { get; set; }
    public bool BeforeMute { get; set; }
    public float BeforeScalar { get; set; }
    public bool AfterMute { get; set; }
    public float AfterScalar { get; set; }
    public bool Changed { get; set; }
    public string Error { get; set; }
}

public static class SasBluetoothAudioEnsureVolume {
    public static SasBluetoothAudioEnsureVolumeResult Ensure(float minimumScalar) {
        var result = new SasBluetoothAudioEnsureVolumeResult {
            Schema = "sas.bluetooth.silent-audio-ensure-volume/v1",
            Effect = "ASSOCIATION_PRESERVING_UNMUTE_AND_MINIMUM_SCALAR"
        };
        try {
            if (minimumScalar < 0.1f) minimumScalar = 0.1f;
            if (minimumScalar > 1.0f) minimumScalar = 1.0f;
            var en = (ISasVolEnumerator)Activator.CreateInstance(Type.GetTypeFromCLSID(new Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")));
            ISasVolDevice device;
            Marshal.ThrowExceptionForHR(en.GetDefaultAudioEndpoint(0, 0, out device));
            object obj;
            Guid iid = typeof(ISasAudioEndpointVolume).GUID;
            Marshal.ThrowExceptionForHR(device.Activate(ref iid, 23, IntPtr.Zero, out obj));
            var vol = (ISasAudioEndpointVolume)obj;
            bool mute; float scalar; Guid ctx = Guid.Empty;
            Marshal.ThrowExceptionForHR(vol.GetMute(out mute));
            Marshal.ThrowExceptionForHR(vol.GetMasterVolumeLevelScalar(out scalar));
            result.BeforeMute = mute;
            result.BeforeScalar = scalar;
            if (mute) {
                Marshal.ThrowExceptionForHR(vol.SetMute(false, ctx));
                result.Changed = true;
            }
            if (scalar < minimumScalar) {
                Marshal.ThrowExceptionForHR(vol.SetMasterVolumeLevelScalar(minimumScalar, ctx));
                result.Changed = true;
            }
            Marshal.ThrowExceptionForHR(vol.GetMute(out mute));
            Marshal.ThrowExceptionForHR(vol.GetMasterVolumeLevelScalar(out scalar));
            result.AfterMute = mute;
            result.AfterScalar = scalar;
        } catch (Exception ex) {
            result.Error = ex.GetType().Name + ": " + ex.Message;
        }
        return result;
    }
}
