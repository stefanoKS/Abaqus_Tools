param([Parameter(Mandatory=$true)][string]$Folder)
$ErrorActionPreference = 'Stop'
try {
    $folderPath = [IO.Path]::GetFullPath($Folder)
    if (-not [IO.Directory]::Exists($folderPath)) { throw "Folder unavailable: $folderPath" }
    $key = 'HKEY_CURRENT_USER\Software\Classes\Directory\shell\CAEModelTools.OpenHere'
    $launcher = [Microsoft.Win32.Registry]::GetValue($key, 'Launcher', '')
    if (-not [IO.File]::Exists($launcher)) { throw 'Run the Explorer menu installer again to locate Abaqus.' }

    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = [IO.Path]::Combine([Environment]::SystemDirectory, 'cmd.exe')
    $start.WorkingDirectory = [Environment]::SystemDirectory
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    # Keep paths in the child environment. pushd also accepts UNC shares.
    $start.EnvironmentVariables['CMT_CAE_FOLDER'] = $folderPath
    $start.EnvironmentVariables['CMT_CAE_LAUNCHER'] = $launcher
    $start.Arguments = '/d /v:off /s /c "pushd "%CMT_CAE_FOLDER%" && "%CMT_CAE_LAUNCHER%" cae"'
    $process = [Diagnostics.Process]::Start($start)
    $process.Dispose()
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Open Abaqus/CAE here')
    exit 1
}
