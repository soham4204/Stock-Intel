@echo off
echo ==========================================================
echo  Launching Indian Stock Intelligence Platform
echo ==========================================================

start "StockIntel Backend (FastAPI)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start-backend.ps1"
timeout /t 3 /nobreak >nul
start "StockIntel Frontend (Next.js)" powershell -NoExit -ExecutionPolicy Bypass -File "%~dp0start-frontend.ps1"

echo.
echo Both servers are launching in separate windows!
echo - Backend will be ready at: http://localhost:8000/docs
echo - Frontend will be ready at: http://localhost:3000
echo.
pause

