<#
.SYNOPSIS
    General-purpose LOD generator. No hardcoded project values.

.DESCRIPTION
    Imports a GLB into Blender, produces decimated LOD copies, exports GLBs + manifest.
    Collision meshes (*-col) are kept but not decimated.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\make_lods.ps1 `
        -Input .\godot\assets\models\Crate.glb -Name Crate -Levels "12000,6000,1500"
#>
param(
    [Parameter(Mandatory=$true)][string]$Input,
    [Parameter(Mandatory=$true)][string]$Name,
    [string]$OutDir = "",
    [string]$Levels = "12000,6000,2000",
    [string]$Blender = "C:/Path/To/Blender\blender-5.3.0-windows-x64\blender.exe"
)

$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot

if (-not (Test-Path $Input)) { throw "input not found: $Input" }
if (-not (Test-Path $Blender)) { throw "blender not found: $Blender" }
if ([string]::IsNullOrWhiteSpace($OutDir)) {
    $OutDir = Join-Path (Split-Path $Input -Parent) ($Name + "_lods")
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$script = Join-Path $tools "make_lods_blender.py"
if (-not (Test-Path $script)) { throw "missing script: $script" }

& $Blender --background --python $script -- --input $Input --outdir $OutDir --name $Name --levels $Levels
if ($LASTEXITCODE -ne 0) { throw "make_lods failed (exit $LASTEXITCODE)" }

Write-Host "LODs written to: $OutDir" -ForegroundColor Green
