@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Setup-CaeMenu.ps1" %*
if errorlevel 1 (
    echo Explorer menu setup failed.
    pause
    exit /b 1
)
exit /b 0
