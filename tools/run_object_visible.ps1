<#
.SYNOPSIS
    Run the generic object-folder pipeline in a VISIBLE console window so you
    can watch progress live, instead of hiding in the agent's background shell.

.DESCRIPTION
    Opens a new PowerShell window (stays open when done) running:
        object_folder_chain.py <Folder> [--dry-run]
    Output streams to the window and is also Tee'd to a log file the agent
    can poll:
        SANDBOX/renders/object_runs/visible_run.log

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\run_object_visible.ps1 `
        -Folder C:/Path/To/testhands_trellis

.EXAMPLE
    # board + staging only, no GPU work:
    powershell -ExecutionPolicy Bypass -File tools\run_object_visible.ps1 `
        -Folder C:/Path/To/testgenmesh -DryRun
#>
param(
    [Parameter(Mandatory = $true)][string]$Folder,
    [switch]$DryRun,
    [string]$ExtraArgs = ""
)

$ErrorActionPreference = "Stop"
$sandbox = Split-Path $PSScriptRoot -Parent
$py = Join-Path $env:APPDATA "Modly\dependencies\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$logDir = Join-Path $sandbox "renders\object_runs"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$log = Join-Path $logDir "visible_run.log"

$dry = if ($DryRun) { " --dry-run" } else { "" }
$runner = Join-Path $env:TEMP "opencode\run_object_visible_runner.ps1"
$runnerBody = @(
    "Set-Location '$sandbox'",
    "& '$py' tools/object_folder_chain.py '$Folder'$dry $ExtraArgs 2>&1 | Tee-Object -FilePath '$log'",
    "Write-Host ''",
    "Write-Host 'Finished (exit ' + `$LASTEXITCODE + '). Close this window when done.' -ForegroundColor Cyan",
    "Write-Host 'Log: $log'"
) -join "`r`n"
[IO.File]::WriteAllText($runner, $runnerBody, [Text.UTF8Encoding]::new($false))

Start-Process powershell -WindowStyle Normal -ArgumentList @(
    "-NoExit", "-ExecutionPolicy", "Bypass", "-File", $runner
)
Write-Host "Visible console launched for: $Folder"
Write-Host "Log: $log"
