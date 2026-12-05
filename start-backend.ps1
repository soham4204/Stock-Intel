# Startup script for Backend (FastAPI)
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " Starting Stock Intelligence Platform Backend (FastAPI)..." -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$env:PYTHONPATH = "apps/backend"
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir apps/backend --host 0.0.0.0 --port 8000 --reload

