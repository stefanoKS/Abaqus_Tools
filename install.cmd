@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ps=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not "%~2"=="" goto usage
if /I "%~1"=="--local" goto local
if not "%~1"=="" goto usage

echo Downloading the latest Abaqus Tools from stefanoKS/Abaqus_Tools on GitHub...
"%ps%" -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$parent = (Resolve-Path -LiteralPath ([IO.Path]::GetTempPath())).ProviderPath;" ^
  "$work = Join-Path $parent ('AbaqusTools-' + [guid]::NewGuid().ToString('N'));" ^
  "try {" ^
  "  $dir = New-Item -ItemType Directory -Path $work;" ^
  "  $zip = Join-Path $work 'main.zip';" ^
  "  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12;" ^
  "  Invoke-WebRequest -UseBasicParsing -TimeoutSec 60 -Uri 'https://codeload.github.com/stefanoKS/Abaqus_Tools/zip/refs/heads/main' -OutFile $zip;" ^
  "  Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
  "  [IO.Compression.ZipFile]::ExtractToDirectory($zip, $work);" ^
  "  & (Join-Path $work 'Abaqus_Tools-main\windows\Install-Plugins.ps1');" ^
  "} catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }" ^
  "finally { if ($dir -and $dir.FullName -eq $work -and $dir.Parent.FullName -eq $parent.TrimEnd('\')) { Remove-Item -LiteralPath $dir.FullName -Recurse -Force } }"
if errorlevel 1 (
    echo For an offline installation, extract the full package and run install.cmd --local.
    exit /b 1
)
exit /b 0

:local
if not exist "%~dp0windows\Install-Plugins.ps1" (
    echo Offline mode requires the complete extracted ZIP.
    exit /b 1
)
"%ps%" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "%~dp0windows\Install-Plugins.ps1"
exit /b %errorlevel%

:usage
echo Usage: install.cmd [--local]
exit /b 2
