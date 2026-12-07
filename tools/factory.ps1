<#
.SYNOPSIS
    General-purpose local pipeline runner ("factory"). No hardcoded business values.

.DESCRIPTION
    Runs a JSON pipeline/job definition. Pipelines are data: steps + params.
    This is the missing orchestration layer so agents/scripts can reuse the same
    local route without embedding project-specific values.

    Step types:
      - command : runs a PowerShell command string (with {{param}} substitution)
      - ps1     : runs a PowerShell script file with named arguments

    Pipeline/job JSON shape (minimal):
    {
      "name": "my_job",
      "params": { "Name": "Demo", "Image": "C:/path/in.png" },
      "steps": [
        { "id": "build", "type": "ps1", "script": "tools/something.ps1",
          "args": { "Name": "{{Name}}", "Image": "{{Image}}" } },
        { "id": "note", "type": "command", "command": "Write-Output 'done {{Name}}'" }
      ]
    }

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\factory.ps1 -Job factory\jobs\space_character.json

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File tools\factory.ps1 -Pipeline factory\pipelines\asset_3d.json -Param Name=Crate -Param Image=C:\refs\crate.png
#>
param(
    [string]$Job = "",
    [string]$Pipeline = "",
    [string[]]$Param = @(),
    [switch]$DryRun,
    [switch]$ContinueOnError,
    [switch]$NoCache
)

$ErrorActionPreference = "Stop"

$tools   = $PSScriptRoot
$sandbox = Split-Path $tools -Parent

function Fail([string]$msg) { throw "factory: $msg" }
function Info([string]$msg) { Write-Host $msg -ForegroundColor Cyan }
function Note([string]$msg) { Write-Host "    $msg" -ForegroundColor DarkGray }
function Warn([string]$msg) { Write-Host "    WARN: $msg" -ForegroundColor Yellow }

function Get-StepCacheKey($step) {
    $argsMap = @{}
    if ($null -ne $step.args) {
        foreach ($p in $step.args.PSObject.Properties) { $argsMap[$p.Name] = $p.Value }
    }
    $payload = [ordered]@{
        id   = $(if ($null -ne $step.id) { [string]$step.id } else { "" })
        type = $(if ($null -ne $step.type) { [string]$step.type } else { "command" })
        args = $argsMap
    }
    $json = $payload | ConvertTo-Json -Depth 20
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $hash = $sha.ComputeHash($bytes)
    $hex = @()
    foreach ($b in $hash) { $hex += $b.ToString("x2") }
    return ($hex -join "")
}

function Read-StepCache([string]$key) {
    $cacheDir = Join-Path $sandbox "factory\cache"
    $cachePath = Join-Path $cacheDir ($key + ".json")
    if (-not (Test-Path $cachePath)) { return $null }
    try { return (Get-Content -Raw -Encoding UTF8 $cachePath | ConvertFrom-Json) } catch { return $null }
}

function Write-StepCache([string]$key, $entry) {
    $cacheDir = Join-Path $sandbox "factory\cache"
    if (-not (Test-Path $cacheDir)) { New-Item -ItemType Directory -Force -Path $cacheDir | Out-Null }
    $entry | ConvertTo-Json -Depth 20 | Set-Content -Encoding UTF8 (Join-Path $cacheDir ($key + ".json"))
}

function Read-JsonFile([string]$path) {
    if (-not (Test-Path $path)) { Fail "file not found: $path" }
    $raw = Get-Content -Raw -Encoding UTF8 $path
    if ([string]::IsNullOrWhiteSpace($raw)) { Fail "empty JSON file: $path" }
    return $raw | ConvertFrom-Json
}

function Resolve-LocalPath([string]$base, [string]$value) {
    if ([string]::IsNullOrWhiteSpace($value)) { return $value }
    if ([IO.Path]::IsPathRooted($value)) { return $value }
    return (Join-Path $base $value)
}

function Merge-Params($baseParams, [string[]]$overrides) {
    $map = @{}
    if ($null -ne $baseParams) {
        foreach ($p in $baseParams.PSObject.Properties) { $map[$p.Name] = [string]$p.Value }
    }
    foreach ($o in $overrides) {
        if ($o -match '^([^=]+)=(.*)$') { $map[$Matches[1]] = $Matches[2] }
        else { Fail "invalid -Param '$o' (expected Key=Value)" }
    }
    return $map
}

function Expand-Template([string]$text, [hashtable]$vars) {
    if ($null -eq $text) { return $text }
    $out = $text
    foreach ($k in $vars.Keys) {
        $out = $out.Replace("{{$k}}", [string]$vars[$k])
    }
    return $out
}

function Expand-Object($value, [hashtable]$vars) {
    if ($null -eq $value) { return $null }
    if ($value -is [string]) { return Expand-Template $value $vars }
    if ($value -is [System.Collections.IEnumerable] -and -not ($value -is [string])) {
        $list = @()
        foreach ($item in $value) { $list += ,(Expand-Object $item $vars) }
        return $list
    }
    if ($value -is [psobject]) {
        $copy = [ordered]@{}
        foreach ($p in $value.PSObject.Properties) { $copy[$p.Name] = Expand-Object $p.Value $vars }
        return [pscustomobject]$copy
    }
    return $value
}

function Get-RequiredParams($obj) {
    $req = @()
    if ($null -ne $obj.required) { foreach ($r in $obj.required) { $req += [string]$r } }
    return $req
}

# ---- load definition ----
if ([string]::IsNullOrWhiteSpace($Job) -and [string]::IsNullOrWhiteSpace($Pipeline)) {
    Fail "provide -Job <file.json> or -Pipeline <file.json>"
}

$defPath = if (-not [string]::IsNullOrWhiteSpace($Job)) { Resolve-LocalPath $sandbox $Job } else { Resolve-LocalPath $sandbox $Pipeline }
$def = Read-JsonFile $defPath
$vars = Merge-Params $def.params $Param

# built-in vars
$vars["SANDBOX"] = $sandbox
$vars["TOOLS"] = $tools
$vars["FACTORY"] = (Join-Path $sandbox "factory")
$vars["RUNS"] = (Join-Path $sandbox "factory\runs")

foreach ($r in (Get-RequiredParams $def)) {
    if (-not $vars.ContainsKey($r) -or [string]::IsNullOrWhiteSpace([string]$vars[$r])) {
        Fail "missing required param: $r"
    }
}

$runId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_" + (($def.name | ForEach-Object { $_ }) -join "")
if ([string]::IsNullOrWhiteSpace($runId)) { $runId = (Get-Date -Format "yyyyMMdd_HHmmss") + "_run" }
$runId = ($runId -replace '[^A-Za-z0-9_\-]', '_')
$runDir = Join-Path (Join-Path $sandbox "factory\runs") $runId
New-Item -ItemType Directory -Force -Path $runDir | Out-Null

Info "Factory run: $($def.name)"
Note "def: $defPath"
Note "run: $runDir"
if ($DryRun) { Note "DRY RUN (no commands executed)" }

$results = @()
$stepIndex = 0
foreach ($step in $def.steps) {
    $stepIndex++
    $id = if ($null -ne $step.id) { [string]$step.id } else { "step_$stepIndex" }
    $type = if ($null -ne $step.type) { [string]$step.type } else { "command" }
    $enabled = $true
    if ($null -ne $step.enabled) { $enabled = [bool]$step.enabled }
    if (-not $enabled) {
        Warn "skip disabled step: $id"
        $results += [pscustomobject]@{ id=$id; type=$type; status="skipped" }
        continue
    }

    $cacheKey = Get-StepCacheKey $step
    $cacheHit = $false
    if (-not $DryRun -and -not $NoCache) {
        $cache = Read-StepCache $cacheKey
        if ($null -ne $cache -and $cache.status -eq "ok") { $cacheHit = $true }
    }

    if ($cacheHit) {
        Info ("[{0}/{1}] {2} ({3} --cache hit)" -f $stepIndex, @($def.steps).Count, $id, $type)
        Note "skipped (cache hit): $id"
        $results += [pscustomobject]@{ id=$id; type=$type; status="ok"; seconds=0; cache="hit"; error="" }
        continue
    }

    Info ("[{0}/{1}] {2} ({3})" -f $stepIndex, @($def.steps).Count, $id, $type)
    $started = Get-Date
    $status = "ok"
    $errMsg = ""

    try {
        switch ($type) {
            "command" {
                $cmd = Expand-Template ([string]$step.command) $vars
                if ([string]::IsNullOrWhiteSpace($cmd)) { Fail "step '$id' missing command" }
                Note $cmd
                if (-not $DryRun) {
                    $global:LASTEXITCODE = 0
                    Invoke-Expression $cmd
                    if ($LASTEXITCODE -ne 0) { throw "command exited with code $LASTEXITCODE" }
                }
            }
            "ps1" {
                $script = Expand-Template ([string]$step.script) $vars
                if ([string]::IsNullOrWhiteSpace($script)) { Fail "step '$id' missing script" }
                $scriptPath = Resolve-LocalPath $sandbox $script
                if (-not (Test-Path $scriptPath)) { Fail "step '$id' script not found: $scriptPath" }
                $argList = @()
                if ($null -ne $step.args) {
                    foreach ($p in $step.args.PSObject.Properties) {
                        $val = Expand-Object $p.Value $vars
                        if ($val -is [bool]) {
                            if ($val) { $argList += "-$($p.Name)" }
                        }
                        elseif ($null -ne $val -and -not [string]::IsNullOrWhiteSpace([string]$val)) {
                            $s = [string]$val
                            if ($s -ieq "true") { $argList += "-$($p.Name)" }
                            elseif ($s -ieq "false") { }
                            else {
                                $argList += "-$($p.Name)"
                                $argList += $s
                            }
                        }
                    }
                }
                Note ("& " + $scriptPath + " " + ($argList -join " "))
                if (-not $DryRun) {
                    & $scriptPath @argList
                    if ($LASTEXITCODE -ne 0) { throw "script exited with code $LASTEXITCODE" }
                }
            }
            default { Fail "unknown step type '$type' for step '$id'" }
        }
    }
    catch {
        $status = "error"
        $errMsg = $_.Exception.Message
        Write-Host ("    ERROR: " + $errMsg) -ForegroundColor Red
        $results += [pscustomobject]@{ id=$id; type=$type; status=$status; seconds=[math]::Round(((Get-Date)-$started).TotalSeconds,2); error=$errMsg }
        if (-not $ContinueOnError) { break }
        continue
    }

    $elapsed = [math]::Round(((Get-Date)-$started).TotalSeconds,2)
    Note ("ok (${elapsed}s)")
    Write-StepCache $cacheKey ([pscustomobject]@{ key=$cacheKey; status="ok"; step=$id; finished=(Get-Date).ToString("o") })
    $results += [pscustomobject]@{ id=$id; type=$type; status=$status; seconds=$elapsed; error=$errMsg }
}

$run = [pscustomobject]@{
    name = $def.name
    def = $defPath
    time = (Get-Date).ToString("o")
    dryRun = [bool]$DryRun
    params = $vars
    results = $results
}
$runPath = Join-Path $runDir "run.json"
$run | ConvertTo-Json -Depth 20 | Set-Content -Encoding UTF8 $runPath

$failed = @($results | Where-Object { $_.status -eq "error" }).Count
$cacheHits = @($results | Where-Object { $_.cache -eq "hit" }).Count
Info ""
if ($failed -gt 0) {
    Write-Host ("Factory finished with errors ($failed failed). Run log: $runPath") -ForegroundColor Red
    exit 1
} else {
    Write-Host ("Factory finished OK. Run log: $runPath") -ForegroundColor Green
}
if ($cacheHits -gt 0) { Info "cache hits: $cacheHits" }
