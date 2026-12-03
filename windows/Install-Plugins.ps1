# Install the plug-in files supplied by this copy of the repository.
$ErrorActionPreference = 'Stop'
$sourceRoot = Split-Path -Parent $PSScriptRoot
$userDir = if ($env:HOME) { $env:HOME } else { $env:USERPROFILE }
$destination = [IO.Directory]::CreateDirectory((Join-Path $userDir 'abaqus_plugins'))

$files = @(
    'cae_model_tools\cae_model_tools_plugin.py'
    'cae_model_tools\cmt_kernel.py'
    'cae_model_tools\cmt_names.py'
    'cae_model_tools\cmt_toolbox.py'
    'cae_model_tools\cmt_results.py'
    'cae_model_tools\cmt_xlsx.py'
    'nx_step_part\nx_step_part_plugin.py'
    'nx_step_part\nx_step_import.py'
    'nx_step_part\nx_step_frames.py'
    'nx_step_part\step_part.png'
)
$icons = 'implicit_steps', 'explicit_steps', 'create_rp', 'rename_rp', 'edit_parts',
         'create_job', 'mesh_all', 'empty_sets', 'empty_bcs', 'copy_bcs', 'clip_bcs',
         'friction_properties', 'library_sections', 'plot_ur', 'export_ur'
$files += $icons | ForEach-Object { "cae_model_tools\icons\$_.png" }

# The lock is released by Windows even if the installer process exits unexpectedly.
$mutex = [Threading.Mutex]::new($false, 'Local\AbaqusTools-PluginInstaller')
$locked = $false
$stage = $null
$keepBackup = $false
try {
    try { $locked = $mutex.WaitOne(60000) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another Abaqus Tools installation is still running. Try again when it finishes.' }

    # Stage on the destination volume so each replacement can be made atomically.
    $stage = New-Item -ItemType Directory -Path (Join-Path $destination.FullName ('.cmt-' + [guid]::NewGuid().ToString('N')))
    $plan = foreach ($file in $files) {
        $next = Join-Path $stage.FullName ([IO.Path]::GetRandomFileName() + '.new')
        [IO.File]::Copy((Join-Path $sourceRoot $file), $next)
        [pscustomobject]@{
            Next = $next
            Target = Join-Path $destination.FullName $file
            Backup = $next + '.bak'
        }
    }

    $applied = [Collections.Stack]::new()
    try {
        foreach ($item in $plan) {
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($item.Target))
            if ([IO.File]::Exists($item.Target)) {
                [IO.File]::Replace($item.Next, $item.Target, $item.Backup)
            } else {
                [IO.File]::Move($item.Next, $item.Target)
            }
            $applied.Push($item)
        }
    } catch {
        while ($applied.Count) {
            $item = $applied.Pop()
            try {
                if ([IO.File]::Exists($item.Backup)) {
                    [IO.File]::Copy($item.Backup, $item.Target, $true)
                } else {
                    [IO.File]::Delete($item.Target)
                }
            } catch {
                $keepBackup = $true
                Write-Warning "Could not restore $($item.Target). Recovery files are in $($stage.FullName)."
            }
        }
        throw
    }
    Write-Host "Installed CAE Model Tools and Import STEP Part with CSYS in $($destination.FullName)."
    Write-Host 'Start a new Abaqus/CAE session to load the plug-ins.'
} finally {
    try {
        if ($stage -and !$keepBackup -and $stage.Parent.FullName -eq $destination.FullName -and $stage.Name -match '^\.cmt-[0-9a-f]{32}$') {
            Remove-Item -LiteralPath $stage.FullName -Recurse -Force
        }
    } finally {
        if ($locked) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}
