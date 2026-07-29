$env:PYTHONPATH = "E:\EduMindFront&Back\tutor-personal\backend\.venv\Lib\site-packages"
Set-Location "E:\EduMindFront&Back\tutor-personal\backend"
& "C:\Users\acer\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" manage.py check_embedding_model
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
& "C:\Users\acer\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" manage.py runserver 127.0.0.1:8000 --noreload > "E:\EduMindFront&Back\tutor-personal\backend-server.log" 2>&1
