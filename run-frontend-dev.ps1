param(
    [string]$HostAddress = "localhost",
    [int]$Port = 5173,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$AdditionalArguments
)

$projectRoot = $PSScriptRoot
$viteExecutable = Join-Path $projectRoot "node_modules\vite\bin\vite.js"

if (-not (Test-Path -LiteralPath $viteExecutable)) {
    Write-Error "Vite is not installed. Run 'bun install' from $projectRoot first."
    exit 1
}

$nodeExecutable = $null
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
if ($nodeCommand) {
    $nodeExecutable = $nodeCommand.Source
}

if (-not $nodeExecutable) {
    $bundledNode = Join-Path $env:USERPROFILE ".cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
    if (Test-Path -LiteralPath $bundledNode) {
        $nodeExecutable = $bundledNode
    }
}

if (-not $nodeExecutable) {
    $installedNode = Join-Path $env:ProgramFiles "nodejs\node.exe"
    if (Test-Path -LiteralPath $installedNode) {
        $nodeExecutable = $installedNode
    }
}

if (-not $nodeExecutable) {
    Write-Error "Node.js was not found. Install Node.js 22 or run this project from Codex so its bundled Node runtime is available."
    exit 1
}

Write-Host "Starting EduMind frontend with Node.js at http://${HostAddress}:$Port"
Write-Host "Node executable: $nodeExecutable"

Push-Location $projectRoot
try {
    & $nodeExecutable $viteExecutable dev --host $HostAddress --port $Port @AdditionalArguments
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
