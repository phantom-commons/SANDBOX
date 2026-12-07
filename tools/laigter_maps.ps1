<#
.SYNOPSIS
    Generate normal/specular/occlusion/parallax maps from textures via Laigter (CLI).

.DESCRIPTION
    Agent-friendly wrapper around LaigterPortable\laigter.exe. Runs headless
    (--no-gui) and writes maps next to the input or to -OutDir.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\laigter_maps.ps1 `
        -TexInput ..\godot\assets\textures\brick.png -Normal -Occlusion

.EXAMPLE
    # All maps for every image in a folder, only when sources changed
    powershell -ExecutionPolicy Bypass -File tools\laigter_maps.ps1 `
        -TexInput ..\godot\assets\textures -OutDir ..\godot\assets\textures\maps -All -CheckChanges
#>
param(
    [Parameter(Mandatory = $true)][Alias("Input")][string]$TexInput,
    [string]$OutDir = "",
    [switch]$Normal,
    [switch]$Specular,
    [switch]$Occlusion,
    [switch]$Parallax,
    [switch]$All,
    [string]$Preset = "",
    [switch]$NoRecursive,
    [switch]$CheckChanges,
    [string]$Exe = ""
)

$ErrorActionPreference = "Stop"

$tools = $PSScriptRoot
$portable = Split-Path (Split-Path $tools -Parent) -Parent
if (-not $Exe) { $Exe = Join-Path $portable "LaigterPortable\laigter.exe" }

if (-not (Test-Path $Exe)) {
    throw "Laigter executable not found: $Exe"
}

$resolvedInput = (Resolve-Path $TexInput).Path
if ($OutDir) {
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $OutDir = (Resolve-Path $OutDir).Path
}

$anyMap = $Normal -or $Specular -or $Occlusion -or $Parallax
if ($All -or -not $anyMap) {
    $Normal = $true
    $Specular = $true
    $Occlusion = $true
    $Parallax = $true
}

$argv = @("--no-gui", "-d", $resolvedInput)
if ($Normal)    { $argv += "-n" }
if ($Specular)  { $argv += "-c" }
if ($Occlusion) { $argv += "-o" }
if ($Parallax)  { $argv += "-p" }
if ($Preset)    { $argv += @("-r", (Resolve-Path $Preset).Path) }
if ($OutDir)    { $argv += @("-l", $OutDir) }
if ($NoRecursive) { $argv += "--not-recursive" }
if ($CheckChanges) { $argv += "--check-changes" }

Write-Host "Laigter maps" -ForegroundColor Cyan
Write-Host "  exe:   $Exe"
Write-Host "  input: $resolvedInput"
if ($OutDir) { Write-Host "  out:   $OutDir" }
Write-Host ("  maps:  n={0} s={1} o={2} p={3}" -f $Normal, $Specular, $Occlusion, $Parallax)

# laigter.exe is a GUI-subsystem binary: plain & returns immediately with no
# exit code. Start-Process -Wait gives us completion + the real exit code.
$argString = ($argv | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }) -join " "
$proc = Start-Process -FilePath $Exe -ArgumentList $argString -Wait -PassThru -NoNewWindow
$code = $proc.ExitCode
if ($code -ne 0) {
    throw "laigter.exe exited with code $code"
}

Write-Host "OK  maps generated." -ForegroundColor Green
exit 0
