param([switch]$CerrarApp)
# Descargador de vídeos: cierra versiones abiertas o crea los accesos directos
# (escritorio, menú Inicio y el icono ya anclado) con el identificador de la app,
# para que todo se abra en una sola ventana y un solo icono de la barra de tareas.

$ErrorActionPreference = 'Stop'
$AppDir  = $PSScriptRoot
$AppId   = 'DaniGraphic.Descargador'
$Nombre  = 'Descargador de vídeos'
$Desc    = 'Descarga vídeos, audio y miniaturas de redes sociales'

if ($CerrarApp) {
    # Por si la versión abierta era antigua y no entiende «--salir»
    Get-CimInstance Win32_Process -Filter "Name='python.exe' OR Name='pythonw.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match 'descargador\.py|Descargador\.pyw' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    exit 0
}

$code = @'
using System;
using System.Text;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;

namespace DescargadorLnk {
    [ComImport, Guid("000214F9-0000-0000-C000-000000000046"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, uint fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, uint dwReserved);
        void Resolve(IntPtr hwnd, uint fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    public struct PROPERTYKEY {
        public Guid fmtid;
        public uint pid;
    }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    public interface IPropertyStore {
        void GetCount(out uint cProps);
        void GetAt(uint iProp, out PROPERTYKEY pkey);
        void GetValue(ref PROPERTYKEY key, IntPtr pv);
        void SetValue(ref PROPERTYKEY key, IntPtr pv);
        void Commit();
    }

    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    public class CShellLink { }

    public static class Maker {
        [DllImport("shell32.dll")]
        static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);

        public static void Create(string lnk, string target, string args, string workDir,
                                  string icon, string appId, string desc) {
            IShellLinkW link = (IShellLinkW)new CShellLink();
            link.SetPath(target);
            link.SetArguments(args);
            link.SetWorkingDirectory(workDir);
            link.SetIconLocation(icon, 0);
            link.SetDescription(desc);

            IPropertyStore store = (IPropertyStore)link;
            PROPERTYKEY key = new PROPERTYKEY();
            key.fmtid = new Guid("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3");
            key.pid = 5;  // System.AppUserModel.ID
            IntPtr pv = Marshal.AllocCoTaskMem(24);
            IntPtr str = Marshal.StringToCoTaskMemUni(appId);
            try {
                for (int i = 0; i < 24; i++) Marshal.WriteByte(pv, i, 0);
                Marshal.WriteInt16(pv, 0, 31);       // VT_LPWSTR
                Marshal.WriteIntPtr(pv, 8, str);
                store.SetValue(ref key, pv);
                store.Commit();
            } finally {
                Marshal.FreeCoTaskMem(str);
                Marshal.FreeCoTaskMem(pv);
            }
            ((IPersistFile)link).Save(lnk, true);
        }

        public static void Refresh() {
            SHChangeNotify(0x08000000, 0, IntPtr.Zero, IntPtr.Zero);  // SHCNE_ASSOCCHANGED
        }
    }
}
'@

try {
    Add-Type -TypeDefinition $code -Language CSharp

    $pyw      = Join-Path $AppDir 'venv\Scripts\pythonw.exe'
    $launcher = Join-Path $AppDir 'Descargador.pyw'
    $lnkArgs  = '"' + $launcher + '"'
    if (-not (Test-Path $pyw)) { throw "No existe $pyw. Ejecuta instalar.bat." }

    # Icono con nombre único (Windows guarda en caché el icono según la ruta del .ico)
    $dataDir = Join-Path $env:LOCALAPPDATA 'Descargador'
    $ico = Get-ChildItem $dataDir -Filter 'icono_*.ico' -ErrorAction SilentlyContinue |
           Sort-Object LastWriteTime -Descending | Select-Object -First 1
    $icoPath = if ($ico) { $ico.FullName } else { $pyw }

    $desktop  = [Environment]::GetFolderPath('Desktop')
    $programs = [Environment]::GetFolderPath('Programs')
    foreach ($dir in @($desktop, $programs)) {
        [DescargadorLnk.Maker]::Create((Join-Path $dir "$Nombre.lnk"), $pyw, $lnkArgs, $AppDir, $icoPath, $AppId, $Desc)
    }

    # Acceso de la versión anterior (sin tilde): se quita para que no queden dos
    $old = Join-Path $desktop 'Descargador de videos.lnk'
    if (Test-Path -LiteralPath $old) { Remove-Item -LiteralPath $old -Force }

    # Icono ya anclado en la barra de tareas: se rehace en su sitio, sin desanclar
    $pinDir = Join-Path $env:APPDATA 'Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar'
    if (Test-Path $pinDir) {
        $sh = New-Object -ComObject WScript.Shell
        Get-ChildItem $pinDir -Filter '*.lnk' | ForEach-Object {
            $l = $sh.CreateShortcut($_.FullName)
            if (($l.Arguments -match 'descargador\.py|Descargador\.pyw') -or ($_.BaseName -like 'Descargador*')) {
                [DescargadorLnk.Maker]::Create($_.FullName, $pyw, $lnkArgs, $AppDir, $icoPath, $AppId, $Desc)
                Write-Host '      Icono anclado actualizado.'
            }
        }
    }

    [DescargadorLnk.Maker]::Refresh()
    Start-Process -FilePath 'ie4uinit.exe' -ArgumentList '-show' -WindowStyle Hidden -ErrorAction SilentlyContinue
    Write-Host '      Accesos creados en el escritorio y en el menu Inicio.'
    exit 0
}
catch {
    Write-Host ('[ERROR] ' + $_.Exception.Message)
    exit 1
}
