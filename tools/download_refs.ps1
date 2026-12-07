<#
.SYNOPSIS
    Generic reference downloader. No hardcoded URLs or paths.

.DESCRIPTION
    Downloads files from a manifest into an output folder.
    Manifest JSON format:
      [
        { "url": "https://...", "name": "01_ref.jpg" },
        { "url": "https://...", "name": "02_ref.jpg" }
      ]
    or:
      { "items": [ ...same... ] }

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\download_refs.ps1 `
        -Manifest .\refs.json -OutDir .\refs
#>
param(
    [Parameter(Mandatory = $true)][string]$Manifest,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [switch]$Force
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $Manifest)) { throw "manifest not found: $Manifest" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$raw = Get-Content -Raw -Encoding UTF8 $Manifest
$data = $raw | ConvertFrom-Json
$items = @()
if ($data -is [System.Collections.IEnumerable] -and -not ($data.PSObject.Properties.Name -contains 'items')) {
    $items = @($data)
} elseif ($null -ne $data.items) {
    $items = @($data.items)
} else {
    throw "manifest must be a JSON array or an object with 'items'"
}

$i = 0
foreach ($it in $items) {
    $i++
    $url = [string]$it.url
    $name = [string]$it.name
    if ([string]::IsNullOrWhiteSpace($url)) { throw "item $i missing url" }
    if ([string]::IsNullOrWhiteSpace($name)) {
        $name = [IO.Path]::GetFileName(([uri]$url).AbsolutePath)
        if ([string]::IsNullOrWhiteSpace($name)) { $name = "ref_$i" }
    }
    # sanitize filename
    $name = ($name -replace '[\\/:*?"<>|]', '_')
    $out = Join-Path $OutDir $name
    if ((Test-Path $out) -and -not $Force) {
        Write-Host "skip  $name (exists)"
        continue
    }
    Write-Host "get   $name"
    Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing
    $f = Get-Item $out
    Write-Host ("      {0} KB" -f [math]::Round($f.Length/1KB))
}

Write-Host ("done  {0} item(s) -> {1}" -f $items.Count, $OutDir)