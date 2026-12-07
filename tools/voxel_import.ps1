<#
.SYNOPSIS
    One command: MagicaVoxel (or other) export -> normalized, collidable GLB in Godot.

.DESCRIPTION
    Agent-friendly handoff for manually authored voxel/mesh exports. It:
      1. normalizes the export with tools/normalize_asset.py (scale, origin,
         tri budget, -col collider, _Root empty, GLB export)
      2. refreshes Godot imports (headless)

    MagicaVoxel itself is a GUI tool (no CLI here); model/export there, then run
    this script on the exported .obj/.ply/.glb.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\voxel_import.ps1 `
        -Input "C:/Path/To/MagicaVoxel\export\chr_knight.obj" `
        -Name VoxelKnight -Height 1.8

.EXAMPLE
    # non-upright prop, skip Godot import
    powershell -ExecutionPolicy Bypass -File tools\voxel_import.ps1 `
        -Input .\export\crate.obj -Name VoxelCrate -Size 1.0 -SkipImport
#>
param(
    [Parameter(Mandatory = $true)][string]$Input,
    [Parameter(Mandatory = $true)][string]$Name,

    # Scale: pass exactly one. Neither = 1 m on the longest axis.
    [double]$Height = 0,
    [double]$Size = 0,

    [int]$Tris = 12000,
    [int]$ColTris = 300,
    [string]$Category = "Props",

    [switch]$SkipImport,
    [string]$Blender = "C:/Path/To/Blender\blender-5.3.0-windows-x64\blender.exe"
)

$ErrorActionPreference = "Stop"

$tools      = $PSScriptRoot
$sandbox    = Split-Path $tools -Parent
$normalizer = Join-Path $tools "normalize_asset.py"
$glbInfo    = Join-Path $tools "glb_info.py"
$modelsDir  = Join-Path $sandbox "godot\assets\models"
$blendDir   = Join-Path $sandbox "blender\imports"

$py = Join-Path $env:APPDATA "Modly\dependencies\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$Input = (Resolve-Path $Input).Path
if (-not (Test-Path $Blender))   { throw "Blender not found: $Blender" }
if (-not (Test-Path $normalizer)) { throw "normalizer not found: $normalizer" }

if ($Height -le 0 -and $Size -le 0) {
    $Size = 1.0
    Write-Host "No -Height/-Size given: using -Size 1.0 (1 m on the longest axis)." -ForegroundColor Yellow
}

New-Item -ItemType Directory -Force -Path $modelsDir, $blendDir | Out-Null

Write-Host ""
Write-Host "Voxel/mesh import: $Name" -ForegroundColor White
Write-Host "  input: $Input" -ForegroundColor DarkGray
Write-Host ("  scale: {0}" -f $(if ($Height -gt 0) { "$Height m tall" } else { "$Size m longest axis" })) -ForegroundColor DarkGray
Write-Host "  budget: $Tris tris visual / $ColTris tris collider" -ForegroundColor DarkGray

Write-Host ""
Write-Host "[1] Normalize + export GLB" -ForegroundColor Cyan
$argv = @("-b", "--factory-startup", "--python", $normalizer, "--",
          "--input", $Input, "--name", $Name)
if ($Height -gt 0) { $argv += @("--height", $Height) }
else { $argv += @("--size", $Size) }
$argv += @("--tris", $Tris, "--col-tris", $ColTris, "--category", $Category)

$out = & $Blender @argv 2>&1
$line = ($out | Select-String -Pattern "NORMALIZE_JSON " | Select-Object -Last 1)
if (-not $line) {
    $out | Select-Object -Last 40 | Out-Host
    throw "normalize_asset.py produced no summary"
}
$summary = ($line.Line -replace "^.*NORMALIZE_JSON ", "") | ConvertFrom-Json
Write-Host ("    {0}: {1} -> {2} tris, col {3}, dims {4} m" -f `
    $Name, $summary.tris_before, $summary.tris_after, $summary.col_tris, ($summary.dims_m -join " x ")) -ForegroundColor Green

Write-Host ""
Write-Host "[2] Godot import" -ForegroundColor Cyan
if ($SkipImport) {
    Write-Host "    skipped (-SkipImport)" -ForegroundColor DarkGray
} else {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $tools "godot_import.ps1")
    if ($LASTEXITCODE -ne 0) { throw "godot_import.ps1 failed" }
}

Write-Host ""
Write-Host "[3] Verify" -ForegroundColor Cyan
$info = (& $py $glbInfo $summary.glb) | Out-String | ConvertFrom-Json
$info | ConvertTo-Json -Depth 5 | Out-Host

$problems = @()
if (-not $info.has_root) { $problems += "missing _Root empty" }
if ($ColTris -gt 0 -and -not $info.has_col) { $problems += "missing -col node" }
if (-not $info.prims[0].uv) { $problems += "no TEXCOORD_0" }
if ($problems.Count -gt 0) { throw ("verification failed: " + ($problems -join "; ")) }

Write-Host ""
Write-Host "OK  $Name" -ForegroundColor Green
Write-Host ("    glb    {0}  ({1:N1} MB)" -f $summary.glb, ((Get-Item $summary.glb).Length / 1MB)) -ForegroundColor DarkGray
Write-Host ("    blend  {0}" -f $summary.blend) -ForegroundColor DarkGray
Write-Host ("    tris   {0} visual + {1} collider" -f $info.prims[0].tris, (($info.prims | Select-Object -Skip 1 | Measure-Object -Property tris -Sum).Sum)) -ForegroundColor DarkGray
Write-Host ("    dims   {0} m, base Y = {1}" -f ($info.size_m -join " x "), $info.min[1]) -ForegroundColor DarkGray
exit 0
