# Configura SCM sin detener servicios ni consultar credenciales.
if (-not ('CMWord.ServiceRecovery' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
namespace CMWord {
  public static class ServiceRecovery {
    [StructLayout(LayoutKind.Sequential)]
    private struct Actions {
      public uint Reset; public IntPtr Reboot; public IntPtr Command;
      public uint Count; public IntPtr Items;
    }
    [StructLayout(LayoutKind.Sequential)]
    private struct Flag { public int Enabled; }
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern IntPtr OpenSCManager(string machine, string database, uint access);
    [DllImport("advapi32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern IntPtr OpenService(IntPtr manager, string name, uint access);
    [DllImport("advapi32.dll", EntryPoint="ChangeServiceConfig2W", SetLastError=true)]
    private static extern bool SetActions(IntPtr service, uint level, ref Actions value);
    [DllImport("advapi32.dll", EntryPoint="ChangeServiceConfig2W", SetLastError=true)]
    private static extern bool SetFlag(IntPtr service, uint level, ref Flag value);
    [DllImport("advapi32.dll")] private static extern bool CloseServiceHandle(IntPtr handle);
    public static void Apply(string name) {
      IntPtr manager = OpenSCManager(null, null, 1);
      if (manager == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
      IntPtr service = IntPtr.Zero, items = IntPtr.Zero;
      try {
        // Restart actions require CHANGE_CONFIG (0x2) and START (0x10).
        service = OpenService(manager, name, 0x0012);
        if (service == IntPtr.Zero) throw new Win32Exception(Marshal.GetLastWin32Error());
        items = Marshal.AllocHGlobal(24);
        int[] values = {1, 15000, 1, 30000, 0, 0};
        for (int i=0; i<values.Length; i++) Marshal.WriteInt32(items, i*4, values[i]);
        Actions actions = new Actions {Reset=3600, Count=3, Items=items};
        if (!SetActions(service, 2, ref actions)) throw new Win32Exception(Marshal.GetLastWin32Error());
        Flag flag = new Flag {Enabled=1};
        if (!SetFlag(service, 4, ref flag)) throw new Win32Exception(Marshal.GetLastWin32Error());
      } finally {
        if (items != IntPtr.Zero) Marshal.FreeHGlobal(items);
        if (service != IntPtr.Zero) CloseServiceHandle(service);
        CloseServiceHandle(manager);
      }
    }
  }
}
'@
}

function Set-WordServiceRecovery {
    param([ValidateSet('DsDocServiceSvc','DsConverterSvc','DsProxySvc')][string]$Name)
    [CMWord.ServiceRecovery]::Apply($Name)
}
