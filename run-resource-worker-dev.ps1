$projectRoot = $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"
$pythonExecutable = "C:\Users\acer\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

$env:PYTHONPATH = Join-Path $backendRoot ".venv\Lib\site-packages"
$env:DJANGO_SETTINGS_MODULE = "edu.settings"
$env:TOKENIZERS_PARALLELISM = "false"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
Set-Location $backendRoot

& $pythonExecutable manage.py check_embedding_model
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $pythonExecutable manage.py requeue_stale_resource_jobs --minutes 0 --include-queued
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $pythonExecutable -m dramatiq ai_tutor.tasks --processes 1 --threads 1 --queues resource_processing
