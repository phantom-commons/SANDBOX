param(
    [Parameter(Mandatory=$true, Position=0)][string]$Command,
    [string]$Job = "",
    [string]$Run = "",
    [string]$Gate = "",
    [string]$Key = "",
    [string]$Value = "",
    [string]$RunDir = "",
    [string[]]$Param = @()
)

$ErrorActionPreference = "Stop"
$tools = $PSScriptRoot
$py = "python"
$script = Join-Path $tools "orchestrator.py"

$argsList = @($script, $Command)
switch ($Command) {
    "init" {
        if (-not $Job) { throw "init requires -Job" }
        $argsList += @("--job", $Job)
        if ($RunDir) { $argsList += @("--run-dir", $RunDir) }
        foreach ($p in $Param) { $argsList += @("--param", $p) }
    }
    "status" { if (-not $Run) { throw "status requires -Run" }; $argsList += @("--run", $Run) }
    "run-next" { if (-not $Run) { throw "run-next requires -Run" }; $argsList += @("--run", $Run) }
    "approve" {
        if (-not $Run) { throw "approve requires -Run" }
        if (-not $Gate) { throw "approve requires -Gate" }
        $argsList += @("--run", $Run, "--gate", $Gate)
    }
    "set" {
        if (-not $Run) { throw "set requires -Run" }
        if (-not $Key) { throw "set requires -Key" }
        $argsList += @("--run", $Run, "--key", $Key, "--value", $Value)
    }
    default { throw "unknown command: $Command (init|status|run-next|approve|set)" }
}

& $py @argsList
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
