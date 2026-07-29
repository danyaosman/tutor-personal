$projectRoot = $PSScriptRoot
Set-Location $projectRoot
docker compose -f docker-compose.queue.yml up -d
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "Redis is running. Starting the resource worker..."
& (Join-Path $projectRoot "run-resource-worker-dev.ps1")
