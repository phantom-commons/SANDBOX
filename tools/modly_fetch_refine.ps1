# Robust Trellis2 "refine" weight fetcher.
# Bypasses huggingface_hub/xet entirely: plain curl per file, resumable, aborts
# stalled transfers (speed-limit/speed-time) and retries them.
# Usage:  .\modly_fetch_refine.ps1
$ErrorActionPreference = 'Stop'

$repo = 'Aero-Ex/Trellis2-GGUF'
$base = "https://huggingface.co/$repo/resolve/main"
$dest = Join-Path $env:APPDATA 'Modly\models\trellis2\refine'
$curl = "$env:SystemRoot\System32\curl.exe"

# relative path, exact size in bytes (from the HF API)
$files = @(
    @{ Rel = 'pipeline.json';                                                Size = 4186 },
    @{ Rel = 'encoders/shape_enc_next_dc_f16c32_fp16.json';                  Size = 653 },
    @{ Rel = 'encoders/shape_enc_next_dc_f16c32_fp16.safetensors';           Size = 708797208 },
    @{ Rel = 'decoders/Stage2/tex_dec_next_dc_f16c32_fp16.json';             Size = 705 },
    @{ Rel = 'decoders/Stage2/tex_dec_next_dc_f16c32_fp16.safetensors';      Size = 948458812 },
    @{ Rel = 'texture/slat_flow_imgshape2tex_dit_1_3B_512_bf16.json';        Size = 458 },
    @{ Rel = 'texture/slat_flow_imgshape2tex_dit_1_3B_1024_bf16.json';       Size = 458 },
    @{ Rel = 'texture/slat_flow_imgshape2tex_dit_1_3B_1024_bf16_Q5_K_M.gguf'; Size = 948694304 },
    @{ Rel = 'texture/slat_flow_imgshape2tex_dit_1_3B_512_bf16_Q8_0.gguf';   Size = 1426451744 },
    @{ Rel = 'Vision/preprocessor_config.json';                              Size = 584 },
    @{ Rel = 'Vision/dinov3-vitl16-pretrain-lvd1689m.safetensors';           Size = 1212559808 }
)

foreach ($f in $files) {
    $target = Join-Path $dest ($f.Rel -replace '/', '\')
    $part = "$target.part"
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null

    if ((Test-Path $target) -and (Get-Item $target).Length -eq $f.Size) {
        Write-Host ("SKIP  {0} (complete)" -f $f.Rel)
        continue
    }

    Write-Host ("GET   {0}  ({1:N1} MB)" -f $f.Rel, ($f.Size / 1MB))

    # --retry-all-errors + speed guard: a hung socket is killed and resumed.
    & $curl -L --fail --silent --show-error `
        --retry 10 --retry-all-errors --retry-delay 3 `
        --connect-timeout 20 --speed-limit 8192 --speed-time 30 `
        -C - -o $part "$base/$($f.Rel)"
    $code = $LASTEXITCODE

    if ((Test-Path $part) -and (Get-Item $part).Length -eq $f.Size) {
        Move-Item $part $target -Force
        Write-Host ("OK    {0}" -f $f.Rel) -ForegroundColor Green
    }
    else {
        $have = if (Test-Path $part) { (Get-Item $part).Length } else { 0 }
        Write-Host ("FAIL  {0} (curl exit {1}, have {2:N1}/{3:N1} MB)" -f $f.Rel, $code, ($have / 1MB), ($f.Size / 1MB)) -ForegroundColor Red
    }
}

Write-Host "`n### result"
$missing = 0
foreach ($f in $files) {
    $target = Join-Path $dest ($f.Rel -replace '/', '\')
    if (-not (Test-Path $target) -or (Get-Item $target).Length -ne $f.Size) { $missing++ }
}
if ($missing -eq 0) {
    $total = (Get-ChildItem $dest -Recurse -File | Measure-Object Length -Sum).Sum
    Write-Host ("ALL COMPLETE  ({0:N2} GB)" -f ($total / 1GB)) -ForegroundColor Green
} else {
    Write-Host ("$missing file(s) still incomplete - rerun this script to resume") -ForegroundColor Yellow
}
