<#
.SYNOPSIS
    General mesh repair/cleanup. No hardcoded project values.

.DESCRIPTION
    Modes:
      gentle - keep UVs/textures: remove loose parts, merge verts, recalc normals, fill small holes
      game   - gentle + optional decimate
      print  - watertight/manifold via voxel remesh (destroys UVs/textures)

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\repair_mesh.ps1 -Input in.glb -Output out.glb -Mode game -TargetTris 12000
#>
param(
    [Parameter(Mandatory=$true)][string]$Input,
    [Parameter(Mandatory=$true)][string]$Output,
    [ValidateSet("gentle","game","print")][string]$Mode = "gentle",
    [int]$TargetTris = 0,
    [double]$VoxelSize = 0.01,
    [switch]$KeepAllParts,
    [string]$Blender = "C:/Path/To/Blender\blender-5.3.0-windows-x64\blender.exe"
)

$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot
if (-not (Test-Path $Input)) { throw "input not found: $Input" }
if (-not (Test-Path $Blender)) { throw "blender not found: $Blender" }

$script = Join-Path $tools "repair_mesh_blender.py"
$argsList = @("--background", "--python", $script, "--", "--input", $Input, "--output", $Output, "--mode", $Mode, "--target-tris", "$TargetTris", "--voxel-size", "$VoxelSize")
if ($KeepAllParts) { $argsList += "--keep-all-parts" }

& $Blender @argsList
if ($LASTEXITCODE -ne 0) { throw "repair_mesh failed (exit $LASTEXITCODE)" }
Write-Host "Repaired: $Output" -ForegroundColor Green
