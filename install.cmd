@echo off
setlocal
set "userDir=%USERPROFILE%"
if defined HOME set "userDir=%HOME%"
set "dest=%userDir%\abaqus_plugins\cae_model_tools"
set "src=%~dp0cae_model_tools"
if not exist "%src%\cae_model_tools_plugin.py" (
    echo Extract the complete package before running install.cmd.
    exit /b 1
)
if not exist "%dest%\icons\" mkdir "%dest%\icons"
if errorlevel 1 goto failed
for %%F in (cae_model_tools_plugin.py cmt_kernel.py cmt_names.py) do (
    copy /Y "%src%\%%F" "%dest%\%%F" >nul
    if errorlevel 1 goto failed
)
for %%F in (implicit_steps explicit_steps rename_rp create_job mesh_all clip_bcs) do (
    copy /Y "%src%\icons\%%F.png" "%dest%\icons\%%F.png" >nul
    if errorlevel 1 goto failed
)
echo Installed CAE Model Tools in "%dest%".
echo Start a new Abaqus/CAE session and open Part or Assembly.
exit /b 0
:failed
echo Installation was incomplete. Check write access to "%dest%" and run install.cmd again.
exit /b 1
