# Places manually downloaded Trellis2 "refine" weights into the Modly model dir.
# Usage:  .\modly_place_refine.ps1 [-Source "$env:USERPROFILE\Downloads"]
param(
    [string]$Source = "$env:USERPROFILE\Downloads"
)

$ErrorActionPreference = 'Stop'
$dest = Join-Path $env:APPDATA 'Modly\models\trellis2\refine'

# file name -> expected size in bytes (from HuggingFace) -> relative destination
$files = @(
    @{ Name = 'shape_enc_next_dc_f16c32_fp16.safetensors'; Size = 708909760;  Rel = 'encoders\shape_enc_next_dc_f16c32_fp16.safetensors' },
    @{ Name = 'tex_dec_next_dc_f16c32_fp16.safetensors';   Size = 948502016;  Rel = 'decoders\Stage2\tex_dec_next_dc_f16c32_fp16.safetensors' },
    @{ Name = 'slat_flow_imgshape2tex_dit_1_3B_1024_bf16_Q5_K_M.gguf'; Size = 948650000; Rel = 'texture\slat_flow_imgshape2tex_dit_1_3B_1024_bf16_Q5_K_M.gguf' },
    @{ Name = 'slat_flow_imgshape2tex_dit_1_3B_512_bf16_Q8_0.gguf';    Size = 1426500000; Rel = 'texture\slat_flow_imgshape2tex_dit_1_3B_512_bf16_Q8_0.gguf' }
)

Write-Host "Source: $Source"
Write-Host "Dest  : $dest`n"

foreach ($f in $files) {
    $target = Join-Path $dest $f.Rel
    $hit = Get-ChildItem -Path $Source -Filter $f.Name -Recurse -File -ErrorAction SilentlyContinue |
           Sort-Object Length -Descending | Select-Object -First 1

    if (-not $hit) {
        Write-Host ("MISSING  {0}" -f $f.Name) -ForegroundColor Yellow
        continue
    }

    # Browser downloads may append "(1)"; size check catches partial/HTML files.
    if ($hit.Length -lt 1MB) {
        Write-Host ("BAD      {0}  ({1:N0} bytes - looks like an error page)" -f $f.Name, $hit.Length) -ForegroundColor Red
        continue
    }

    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item $hit.FullName $target -Force
    Write-Host ("OK       {0}  ({1:N1} MB)" -f $f.Rel, ($hit.Length / 1MB)) -ForegroundColor Green
}

Write-Host "`n### resulting tree"
Get-ChildItem $dest -Recurse -File |
    Where-Object { $_.FullName -notmatch '\\\.cache\\' } |
    Select-Object @{n='Path';e={$_.FullName.Replace($dest+'\','')}}, @{n='MB';e={[math]::Round($_.Length/1MB,1)}} |
    Sort-Object Path | Format-Table -AutoSize
