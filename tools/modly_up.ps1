# Starts the Modly FastAPI backend headlessly (the desktop app never spawns it
# on this machine) and records the port where the CLI/MCP look for it.
# The process is created through WMI so it survives the terminal being closed.
# Usage:  .\modly_up.ps1 [-Port 8765]
param([int]$Port = 8765)

$ErrorActionPreference = 'Stop'
$root = Join-Path $env:APPDATA 'Modly'
$bat  = Join-Path $PSScriptRoot 'modly_backend.bat'

# already running?
try {
    $h = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 3
    Write-Host "already up: $($h.status) on $Port" -ForegroundColor Green
    Set-Content (Join-Path $root 'api-port') -Value $Port -NoNewline
    exit 0
} catch { }

$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine      = "cmd.exe /c `"$bat`""
    CurrentDirectory = (Split-Path $PSScriptRoot)
}
if ($r.ReturnValue -ne 0) { throw "WMI Create failed: $($r.ReturnValue)" }

for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Milliseconds 1000
    try {
        $h = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/health" -TimeoutSec 2
        Set-Content (Join-Path $root 'api-port') -Value $Port -NoNewline
        Write-Host "up: $($h.status) on $Port (pid $($r.ProcessId))" -ForegroundColor Green
        exit 0
    } catch { }
}

Write-Host "backend did not come up; last stderr:" -ForegroundColor Red
Get-Content (Join-Path $env:TEMP 'opencode\modly_api.err') -Tail 25 -ErrorAction SilentlyContinue
exit 1
