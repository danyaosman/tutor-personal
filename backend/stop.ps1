$temporaryWorkerPidFile = Join-Path $PSScriptRoot ".curriculum-worker.pid"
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

Push-Location docker
docker compose down
Pop-Location
