using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public static class SasBluetoothAudio
{
    private static readonly Guid EnumeratorClass = new Guid("bcde0395-e52f-467c-8e3d-c4579291692e");
    private static readonly Guid AudioPropertySet = new Guid("7fa06c40-b8f6-4c7e-8556-e8c33a12e54d");
    private static readonly Guid DeviceContainerKey = new Guid("8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c");
    private const uint Active = 1;
    private const uint Unplugged = 8;
    private const uint AllActivationContexts = 23;

    public static string Run(Guid container, string action)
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

            // The Bluetooth audio driver accepts the one-shot property with GET and no payload.
            foreach (string id in filters)
            {
                IAudioDevice filter;
                enumerator.GetDevice(id, out filter);
                Track(com, filter);
                var control = Activate<IKsControl>(com, filter);
                var request = new KsProperty { Set = AudioPropertySet, Id = action == "connect" ? 0u : 1u, Flags = 1 };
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
