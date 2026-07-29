$backendRoot = $PSScriptRoot
$projectRoot = Split-Path -Parent $backendRoot
$workerScript = Join-Path $projectRoot "run-resource-worker-dev.ps1"
$workerLog = Join-Path $backendRoot "resource-worker.log"
$backendEnv = Join-Path $backendRoot ".env"
$temporaryWorkerPidFile = Join-Path $backendRoot ".curriculum-worker.pid"

# A one-time bulk curriculum import may leave an idle standalone worker alive.
# Stop only that recorded Python process before the managed worker starts.
if (Test-Path -LiteralPath $temporaryWorkerPidFile) {
    foreach ($pidText in Get-Content -LiteralPath $temporaryWorkerPidFile) {
        $temporaryWorkerPid = 0
        if ([int]::TryParse($pidText.Trim(), [ref]$temporaryWorkerPid)) {
            $temporaryWorker = Get-Process -Id $temporaryWorkerPid -ErrorAction SilentlyContinue
            if ($temporaryWorker -and $temporaryWorker.ProcessName -eq "python") {
                Stop-Process -Id $temporaryWorkerPid -Force
            }
        }
    }
    Remove-Item -LiteralPath $temporaryWorkerPidFile -Force -ErrorAction SilentlyContinue
}

Push-Location (Join-Path $backendRoot "docker")
try {
    docker compose --env-file $backendEnv up -d --wait
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
finally {
    Pop-Location
}

Push-Location $projectRoot
try {
    docker compose -f docker-compose.queue.yml up -d --wait
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
finally {
    Pop-Location
}

Set-Location $backendRoot
& (Join-Path $backendRoot ".venv\Scripts\Activate.ps1")

python manage.py migrate
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

# The worker is kept alive for as long as this backend startup script is
# running. Its script checks the embedding model and recovers interrupted or
# orphaned resource jobs before it begins consuming the Redis queue.
Set-Content -LiteralPath $workerLog -Value ""
$workerJob = Start-Job -Name "EduMindResourceWorker" -ArgumentList @(
    $workerScript,
    $projectRoot,
    $workerLog
) -ScriptBlock {
    param($scriptPath, $workingDirectory, $logPath)

    Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
    Set-Location $workingDirectory
    & $scriptPath *>> $logPath
}

Write-Host "PostgreSQL and Redis are running."
Write-Host "Resource worker started. Log: $workerLog"
Write-Host "Starting Django at http://127.0.0.1:8000"

try {
    python manage.py runserver
}
finally {
    if ($workerJob) {
        Stop-Job -Job $workerJob -ErrorAction SilentlyContinue
        Remove-Job -Job $workerJob -Force -ErrorAction SilentlyContinue
    }
}
