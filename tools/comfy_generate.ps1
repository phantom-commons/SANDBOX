<#
.SYNOPSIS
    Generic ComfyUI concept/image worker wrapper (no hardcoded project values).
#>
param(
    [Parameter(Mandatory=$true)][string]$Workflow,
    [Parameter(Mandatory=$true)][string]$Prompt,
    [Parameter(Mandatory=$true)][string]$Out,
    [string]$Negative = "",
    [int]$Width = 1024,
    [int]$Height = 1024,
    [int]$Seed = 42,
    [int]$Steps = 0,
    [double]$Cfg = 0,
    [string]$Comfy = "http://127.0.0.1:8188",
    [int]$Timeout = 600
)

$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot
$py = "python"
$script = Join-Path $tools "comfy_generate.py"

$argsList = @($script, "--workflow", $Workflow, "--prompt", $Prompt, "--out", $Out, "--width", "$Width", "--height", "$Height", "--seed", "$Seed", "--comfy", $Comfy, "--timeout", "$Timeout")
if (-not [string]::IsNullOrWhiteSpace($Negative)) { $argsList += @("--negative", $Negative) }
if ($Steps -gt 0) { $argsList += @("--steps", "$Steps") }
if ($Cfg -gt 0) { $argsList += @("--cfg", "$Cfg") }

& $py @argsList
if ($LASTEXITCODE -ne 0) { throw "comfy_generate failed (exit $LASTEXITCODE)" }
