<#
.SYNOPSIS
    Generic PureRef board builder wrapper (no hardcoded project values).
#>
param(
    [Parameter(Mandatory = $true)][string]$Source,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Title = "",
    [int]$RowWidth = 16000,
    [int]$Gap = 80,
    [switch]$Preview
)

$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot
$root = Split-Path $tools -Parent
$py = Join-Path $root "..\mcp\pureref-flamtiwork\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

# Resolve PureRef.exe for the MCP server (env var wins, then portable installs).
if (-not $env:PUREREF_EXE) {
    $candidates = @(
        "C:\Program Files\PureRef\PureRef.exe",
        (Join-Path $root "..\PureRef\PureRef-2.1.4_x64\PureRef.exe")
    )
    foreach ($cand in $candidates) {
        if (Test-Path $cand) { $env:PUREREF_EXE = $cand; break }
    }
    if (-not $env:PUREREF_EXE) {
        $found = Get-ChildItem -Path (Join-Path $root "..\PureRef") -Recurse -Filter PureRef.exe -ErrorAction SilentlyContinue |
                 Where-Object { $_.FullName -notmatch 'crashpad' } | Select-Object -First 1
        if ($found) { $env:PUREREF_EXE = $found.FullName }
    }
}

$argsList = @(
    (Join-Path $tools "build_ref_board.py"),
    "build",
    "--source", $Source,
    "--out", $Out,
    "--row-width", "$RowWidth",
    "--gap", "$Gap"
)
if (-not [string]::IsNullOrWhiteSpace($Title)) { $argsList += @("--title", $Title) }
if ($Preview) { $argsList += "--preview" }

& $py @argsList
if ($LASTEXITCODE -ne 0) { throw "build_ref_board failed (exit $LASTEXITCODE)" }
