<#
.SYNOPSIS
    Refreshes Godot imports for the SANDBOX project without opening the editor UI.

.DESCRIPTION
    Runs Godot headless with --editor --quit so new .glb files from Blender get
    their .import files and .godot/imported artifacts generated.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\godot_import.ps1
#>
param(
    [string]$ProjectPath = (Join-Path (Split-Path $PSScriptRoot -Parent) "godot"),
    [string]$GodotExe = "Godot",
    [switch]$Strict
)

$ErrorActionPreference = "Continue"

if (-not (Test-Path (Join-Path $ProjectPath "project.godot"))) {
    throw "project.godot not found in '$ProjectPath'."
}

$godotResolved = $GodotExe
if (-not (Test-Path $godotResolved)) {
    $cmd = Get-Command $godotResolved -ErrorAction SilentlyContinue
    if (-not $cmd) {
        throw "Godot executable not found at '$GodotExe'. Pass -GodotExe with the full path."
    }
    $godotResolved = $cmd.Source
}

Write-Host "Importing assets in $ProjectPath ..." -ForegroundColor Cyan
$output = & $godotResolved --headless --path $ProjectPath --editor --quit 2>&1
$code = $LASTEXITCODE

$errors = @($output | Where-Object { $_ -match "SCRIPT ERROR|Parse Error" })
$output | Select-Object -Last 20

if ($errors.Count -gt 0) {
    Write-Warning "Godot reported $($errors.Count) script error(s). Check the output above."
    if ($Strict) { exit 1 }
}

Write-Host "Import finished (exit code: $code)." -ForegroundColor Green
exit 0
