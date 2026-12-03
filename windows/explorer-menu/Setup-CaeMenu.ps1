param([switch]$Remove, [string]$Launcher)
$ErrorActionPreference = 'Stop'
$classes = [Microsoft.Win32.Registry]::CurrentUser
$root = 'Software\Classes\'
$verb = '\shell\CAEModelTools.OpenHere'
$targets = [ordered]@{'Directory' = '%1'; 'Directory\Background' = '%V'}
$dest = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'CAE Model Tools\Explorer'
$helper = Join-Path $dest 'Open-CaeHere.ps1'

if ($Remove) {
    foreach ($target in $targets.Keys) { $classes.DeleteSubKeyTree($root + $target + $verb, $false) }
    if ([IO.File]::Exists($helper)) { [IO.File]::Delete($helper) }
    if ([IO.Directory]::Exists($dest) -and [IO.Directory]::GetFileSystemEntries($dest).Length -eq 0) {
        [IO.Directory]::Delete($dest)
    }
    Write-Output 'Removed the Abaqus Explorer menu for this user.'
} else {
    if (-not $Launcher) {
        $paths = @((Join-Path $env:ProgramFiles 'SIMULIA\Commands\abaqus.bat'), 'C:\SIMULIA\Commands\abaqus.bat')
        $paths += @(Get-Command abaqus.bat -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object { $_.Source })
        $Launcher = $paths | Where-Object { [IO.File]::Exists($_) } | Select-Object -First 1
    }
    if (-not $Launcher -or -not [IO.File]::Exists($Launcher) -or [IO.Path]::GetExtension($Launcher) -ne '.bat') {
        throw 'Supply the Abaqus Commands batch file, e.g. install-menu.cmd -Launcher "D:\SIMULIA\Commands\abaqus.bat".'
    }
    $Launcher = (Get-Item -LiteralPath $Launcher).FullName
    [void][IO.Directory]::CreateDirectory($dest)
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Open-CaeHere.ps1') -Destination $helper -Force
    $ps = Join-Path ([Environment]::SystemDirectory) 'WindowsPowerShell\v1.0\powershell.exe'
    foreach ($target in $targets.Keys) {
        $key = $classes.CreateSubKey($root + $target + $verb)
        try {
            $key.SetValue('', 'Open Abaqus/CAE here')
            $key.SetValue('MUIVerb', 'Open Abaqus/CAE here')
            $key.SetValue('Position', 'Top')
            if ($target -eq 'Directory') {
                $key.SetValue('MultiSelectModel', 'Single')
                $key.SetValue('Launcher', $Launcher)
            } else {
                # A background click has zero selected items.
                $key.DeleteValue('MultiSelectModel', $false)
            }
            $command = $key.CreateSubKey('command')
            try {
                $command.SetValue('', ('"{0}" -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File "{1}" -Folder "{2}\."' -f $ps, $helper, $targets[$target]))
            } finally { $command.Dispose() }
        } finally { $key.Dispose() }
    }
    Write-Output "Installed Open Abaqus/CAE here for this user. Launcher: $Launcher"
}
Add-Type -Namespace CaeMenu -Name Shell -MemberDefinition '[System.Runtime.InteropServices.DllImport("shell32.dll")] public static extern void SHChangeNotify(int e, uint f, System.IntPtr a, System.IntPtr b);'
[CaeMenu.Shell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
