<#
.SYNOPSIS
    One command: reference image -> game-ready, textured, collidable GLB in Godot.

.DESCRIPTION
    Runs the full local AI asset chain and verifies each stage:
      1. start the Modly backend (headless)
      2. TRELLIS.2 generate            (geometry only)
      3. normalize a visual-only copy  (scale, origin, tri budget, NO collider)
      4. TRELLIS.2 refine              (UV unwrap + baked texture on that copy)
      5. normalize the textured mesh   (re-attach a clean -col collider + root)
      6. Godot headless import
      7. verify the GLB (tris, UVs, textures, -col, _Root)

    Why the two normalizes: the refine node loads its input with
    trimesh.load(force="mesh"), which merges a "-col" proxy into the visual mesh.
    Exporting a visual-only mesh first, then adding the collider afterwards,
    keeps the collider out of the texture bake and out of the final surface.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\asset_chain.ps1 `
        -Image renders\godot\mq_front.png -Name AI_Mannequin -Height 1.8

.EXAMPLE
    # geometry only, no texture pass, 1 m prop
    powershell -ExecutionPolicy Bypass -File tools\asset_chain.ps1 `
        -Image .\crate.png -Name Crate -Size 1.0 -NoTexture
#>
param(
    [Parameter(Mandatory = $true)][string]$Image,
    [Parameter(Mandatory = $true)][string]$Name,

    # Scale: pass exactly one. Neither = 1 m on the longest axis (printed).
    [double]$Height = 0,
    [double]$Size = 0,

    [int]$Tris = 12000,
    [int]$ColTris = 300,
    [string]$Category = "Props",

    [string]$Collection = "aitest",
    [ValidateSet("512", "1024", "1024_cascade", "1536_cascade")][string]$Pipeline = "512",
    [int]$Remesh = 512,
    [string]$Quant = "Q4_K_M",
    [int]$SsSteps = 25,
    [int]$SlatSteps = 25,

    [switch]$NoTexture,
    [int]$TextureSize = 2048,
    [int]$TextureSteps = 12,

    [switch]$SkipImport,
    [int]$TimeoutSec = 3600,

    [string]$Blender = "blender"
)

$ErrorActionPreference = "Stop"

$tools      = $PSScriptRoot
$sandbox    = Split-Path $tools -Parent
$api        = "http://127.0.0.1:8765"
$workspace  = Join-Path $env:APPDATA "Modly\workspace"
$modelsDir  = Join-Path $sandbox "godot\assets\models"
$blendDir   = Join-Path $sandbox "blender\imports"
$normalizer = Join-Path $tools "normalize_asset.py"
$glbInfo    = Join-Path $tools "glb_info.py"
$stage      = Join-Path $env:TEMP "opencode\asset_chain\$Name"

$py = Join-Path $env:APPDATA "Modly\dependencies\venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
function Step([int]$n, [string]$text) {
    Write-Host ""
    Write-Host ("[{0}] {1}" -f $n, $text) -ForegroundColor Cyan
}

function Note([string]$text) { Write-Host "    $text" -ForegroundColor DarkGray }

function Write-JsonFile([string]$path, $object) {
    $json = $object | ConvertTo-Json -Compress
    [IO.File]::WriteAllText($path, $json, [Text.UTF8Encoding]::new($false))
}

function Wait-ModlyJob([string]$JobId, [string]$Label) {
    $started  = Get-Date
    $deadline = $started.AddSeconds($TimeoutSec)
    $peak     = 0
    $lastPct  = -1
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 5
        try { $s = Invoke-RestMethod -Uri "$api/generate/status/$JobId" -TimeoutSec 10 }
        catch { continue }   # backend busy / transient; keep waiting

        try {
            $mem = [int]((& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits |
                          Select-Object -First 1))
            if ($mem -gt $peak) { $peak = $mem }
        } catch { }

        if ($s.status -eq "done") {
            $elapsed = (Get-Date) - $started
            Write-Host ("    {0}: done in {1:mm\:ss}, peak VRAM {2} MB" -f $Label, $elapsed, $peak) -ForegroundColor Green
            return $s
        }
        if ($s.status -in @("error", "cancelled")) {
            throw "$Label $($s.status): $($s.error)"
        }
        if ($s.progress -ne $lastPct) {
            Write-Host ("    {0}: {1,3}%  {2}" -f $Label, $s.progress, $s.step)
            $lastPct = $s.progress
        }
    }
    throw "$Label timed out after $TimeoutSec s"
}

function Resolve-WorkspaceOutput([string]$Url) {
    if ($Url -like "/workspace/*") {
        $rel = $Url.Substring("/workspace/".Length) -replace "/", "\"
        return (Join-Path $workspace $rel)
    }
    return $Url
}

function Invoke-Normalize([string]$InputPath, [string]$OutDir, [int]$ColTris, [switch]$NoBlend, [switch]$NoUv) {
    $argv = @("-b", "--factory-startup", "--python", $normalizer, "--",
              "--input", $InputPath, "--name", $Name)
    if ($Height -gt 0) { $argv += @("--height", $Height) }
    elseif ($Size -gt 0) { $argv += @("--size", $Size) }
    $argv += @("--tris", $Tris, "--col-tris", $ColTris, "--category", $Category)
    if ($OutDir) { $argv += @("--out-dir", $OutDir) }
    if ($NoBlend) { $argv += "--no-blend" }
    if ($NoUv) { $argv += "--no-uv" }

    $out = & $Blender @argv 2>&1
    $line = ($out | Select-String -Pattern "NORMALIZE_JSON " | Select-Object -Last 1)
    if (-not $line) {
        $out | Select-Object -Last 30 | Out-Host
        throw "normalize_asset.py produced no summary"
    }
    $summary = ($line.Line -replace "^.*NORMALIZE_JSON ", "") | ConvertFrom-Json
    if ($null -ne $summary.budget_ok -and -not $summary.budget_ok) {
        throw ("TRIS_BUDGET_EXCEEDED: {0} tris > {1} (target {2})" -f `
            $summary.tris_after, [int]($Tris * 1.15), $Tris)
    }
    Write-Host ("    {0}: {1} -> {2} tris, col {3}, dims {4} m" -f `
        $Name, $summary.tris_before, $summary.tris_after, $summary.col_tris, ($summary.dims_m -join " x "))
    return $summary
}

function Invoke-Info([string]$Path) {
    return (& $py $glbInfo $Path) | Out-String | ConvertFrom-Json
}

function Submit-Generate([string]$ParamsFile) {
    $resp = & curl.exe -s -X POST "$api/generate/from-image" `
        -F "image=@$Image" `
        -F "model_id=trellis2/generate" `
        -F "collection=$Collection" `
        -F "remesh=quad" `
        -F "enable_texture=false" `
        -F "texture_resolution=1024" `
        -F "params=<$ParamsFile"
    $job = ($resp | ConvertFrom-Json).job_id
    if (-not $job) { throw "generate submit failed: $resp" }
    return $job
}

function Submit-Refine([string]$ParamsFile) {
    $resp = & curl.exe -s -X POST "$api/generate/from-image" `
        -F "image=@$Image" `
        -F "model_id=trellis2/refine" `
        -F "collection=$Collection" `
        -F "remesh=none" `
        -F "params=<$ParamsFile"
    $job = ($resp | ConvertFrom-Json).job_id
    if (-not $job) { throw "refine submit failed: $resp" }
    return $job
}

# --------------------------------------------------------------------------- #
# preflight
# --------------------------------------------------------------------------- #
$Image = (Resolve-Path $Image).Path
if (-not (Test-Path $Blender)) {
    $cmd = Get-Command $Blender -ErrorAction SilentlyContinue
    if ($cmd) {
        $Blender = $cmd.Source
    } else {
        throw "Blender not found: $Blender. Pass -Blender with the full path."
    }
}
if (-not (Test-Path $normalizer)) { throw "normalizer not found: $normalizer" }

if ($Height -le 0 -and $Size -le 0) {
    $Size = 1.0
    Write-Host "No -Height/-Size given: using -Size 1.0 (1 m on the longest axis)." -ForegroundColor Yellow
}

New-Item -ItemType Directory -Force -Path $stage, $modelsDir, $blendDir,
    (Join-Path $workspace $Collection) | Out-Null

Write-Host ""
Write-Host "Asset chain: $Name" -ForegroundColor White
Note "image      $Image"
Note "scale      $(if ($Height -gt 0) { "$Height m tall" } else { "$Size m longest axis" })"
Note "budget     $Tris tris visual / $ColTris tris collider"
Note "generate   $Pipeline, remesh $Remesh, $Quant, $SsSteps/$SlatSteps steps"
Note "texture    $(if ($NoTexture) { 'skipped' } else { "${TextureSize}px, $TextureSteps steps" })"

# --------------------------------------------------------------------------- #
Step 1 "Modly backend"
# --------------------------------------------------------------------------- #
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $tools "modly_up.ps1")
if ($LASTEXITCODE -ne 0) { throw "backend did not start" }

# --------------------------------------------------------------------------- #
Step 2 "Generate geometry"
# --------------------------------------------------------------------------- #
$genParams = Join-Path $stage "generate.json"
Write-JsonFile $genParams ([ordered]@{
    pipeline_type     = $Pipeline
    gguf_quant        = $Quant
    remesh_resolution = $Remesh
    ss_steps          = $SsSteps
    slat_steps        = $SlatSteps
    seed              = -1
})

$job = Submit-Generate $genParams
Note "job $job"
$status = Wait-ModlyJob $job "generate"
$raw = Resolve-WorkspaceOutput $status.output_url
if (-not (Test-Path $raw)) { throw "generate output missing: $raw" }

$rawCopy = Join-Path $blendDir ("{0}_raw.glb" -f $Name)
Copy-Item $raw $rawCopy -Force
$info = Invoke-Info $raw
Note ("raw: {0} tris, {1:N1} MB -> {2}" -f $info.total_tris, ((Get-Item $raw).Length / 1MB), $rawCopy)

# --------------------------------------------------------------------------- #
# Texture path: normalize visual only, refine, then normalize again.
# NoTexture path: normalize once, with the collider.
# --------------------------------------------------------------------------- #
if ($NoTexture) {
    Step 3 "Normalize (geometry only run)"
    $final = Invoke-Normalize -InputPath $rawCopy -ColTris $ColTris
    $finalGlb = $final.glb
}
else {
    Step 3 "Normalize a visual-only copy for the texture pass"
    $visualDir = Join-Path $stage "visual"
    $visual = Invoke-Normalize -InputPath $rawCopy -OutDir $visualDir -ColTris 0 -NoBlend -NoUv
    $visualSrc = $visual.glb
    if (-not (Test-Path $visualSrc)) { throw "visual-only GLB missing: $visualSrc" }

    # The refine node resolves mesh_path relative to WORKSPACE_DIR.
    $meshName = "{0}_visual.glb" -f $Name
    Copy-Item $visualSrc (Join-Path $workspace "$Collection\$meshName") -Force
    $vinfo = Invoke-Info $visualSrc
    if ($vinfo.has_col) { throw "visual-only GLB still contains a -col node" }
    Note ("visual: {0} tris, col node: no, UV: {1}" -f $vinfo.total_tris, ($vinfo.prims[0].uv))

    Step 4 "Texture (TRELLIS.2 refine)"
    $refParams = Join-Path $stage "refine.json"
    Write-JsonFile $refParams ([ordered]@{
        mesh_path          = "$Collection/$meshName"
        texture_resolution = 1024
        texture_size       = $TextureSize
        texture_steps      = $TextureSteps
        seed               = -1
    })
    $job = Submit-Refine $refParams
    Note "job $job"
    $status = Wait-ModlyJob $job "texture"
    $textured = Resolve-WorkspaceOutput $status.output_url
    if (-not (Test-Path $textured)) { throw "texture output missing: $textured" }

    $texCopy = Join-Path $blendDir ("{0}_textured_raw.glb" -f $Name)
    Copy-Item $textured $texCopy -Force
    $tinfo = Invoke-Info $texCopy
    Note ("textured: {0} tris, {1} image(s), UV: {2}" -f $tinfo.total_tris, $tinfo.images, ($tinfo.prims[0].uv))
    if ($tinfo.images -lt 1) { throw "refine produced no textures" }

    Step 5 "Normalize the textured mesh and attach the collider"
    $final = Invoke-Normalize -InputPath $texCopy -ColTris $ColTris
    $finalGlb = $final.glb
}

# --------------------------------------------------------------------------- #
Step 6 "Godot import"
# --------------------------------------------------------------------------- #
if ($SkipImport) {
    Note "skipped (-SkipImport)"
}
else {
    & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $tools "godot_import.ps1")
    if ($LASTEXITCODE -ne 0) { throw "godot_import.ps1 failed" }
}

# --------------------------------------------------------------------------- #
Step 7 "Verify"
# --------------------------------------------------------------------------- #
$info = Invoke-Info $finalGlb
$info | ConvertTo-Json -Depth 5 | Out-Host

$problems = @()
if (-not $info.has_root) { $problems += "missing _Root empty" }
if ($ColTris -gt 0 -and -not $info.has_col) { $problems += "missing -col node" }
if (-not $NoTexture -and $info.images -lt 1) { $problems += "textures were lost" }
if (-not $info.prims[0].uv) { $problems += "no TEXCOORD_0" }
if ($problems.Count -gt 0) {
    throw ("verification failed: " + ($problems -join "; "))
}

Write-Host ""
Write-Host "OK  $Name" -ForegroundColor Green
Note ("glb    {0}  ({1:N1} MB)" -f $finalGlb, ((Get-Item $finalGlb).Length / 1MB))
Note ("blend  {0}" -f $final.blend)
Note ("tris   {0} visual + {1} collider" -f $info.prims[0].tris, ($info.prims | Select-Object -Skip 1 | Measure-Object -Property tris -Sum).Sum)
Note ("dims   {0} m (x, height, depth), base at Y = {1}" -f ($info.size_m -join " x "), $info.min[1])
Note ("stage  {0}" -f $stage)
