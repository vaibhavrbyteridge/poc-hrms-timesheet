@echo off
title Teams Compatibility Simulator
color 0B

echo.
echo  ============================================================
echo   Teams Compatibility Simulator
echo   Starting all services...
echo  ============================================================
echo.

set "APP_DIR=%~dp0"
set "PYTHON=%APP_DIR%..\current-project\backend\.venv\Scripts\python.exe"

:: Start Backend API (port 9000)
echo  [1/5] Starting Backend API on port 9000...
start "Teams-Backend" cmd /c "cd /d %APP_DIR% && "%PYTHON%" -m uvicorn backend.main:app --host 0.0.0.0 --port 9000"

:: Start Mock Graph API (port 9001)
echo  [2/5] Starting Mock Graph API on port 9001...
start "Teams-Graph" cmd /c "cd /d %APP_DIR% && "%PYTHON%" -m uvicorn mock_graph.main:app --host 0.0.0.0 --port 9001"

:: Start Mock Entra ID (port 9002)
echo  [3/5] Starting Mock Entra ID on port 9002...
start "Teams-Entra" cmd /c "cd /d %APP_DIR% && "%PYTHON%" -m uvicorn mock_entra.main:app --host 0.0.0.0 --port 9002"

:: Start Bot Service (port 9003)
echo  [4/5] Starting Bot Service on port 9003...
start "Teams-Bot" cmd /c "cd /d %APP_DIR% && "%PYTHON%" -m uvicorn bot.main:app --host 0.0.0.0 --port 9003"

:: Start Frontend (port 3001)
echo  [5/5] Starting Frontend on port 3001...
start "Teams-Frontend" cmd /c "cd /d %APP_DIR%frontend && set PORT=3001 && npm run dev"

echo.
echo  ============================================================
echo   All services starting!
echo  ============================================================
echo.
echo   Frontend:       http://localhost:3001
echo   Backend API:    http://localhost:9000  (Swagger: /docs)
echo   Mock Graph:     http://localhost:9001
echo   Mock Entra:     http://localhost:9002
echo   Bot Service:    http://localhost:9003
echo.
echo  Press any key to stop all services...
pause >nul

:: Kill all started processes
taskkill /FI "WINDOWTITLE eq Teams-Backend*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Teams-Graph*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Teams-Entra*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Teams-Bot*" /F >nul 2>&1
taskkill /FI "WINDOWTITLE eq Teams-Frontend*" /F >nul 2>&1
echo  All services stopped.
