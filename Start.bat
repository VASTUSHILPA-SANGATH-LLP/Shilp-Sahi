@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==================================================
echo   NBC 2026 Compliance Checker - Starting
echo ==================================================

if not exist "logs" mkdir "logs"
if not exist "data" mkdir "data"

if exist ".venv\Scripts\python.exe" goto check_deps
echo [1/4] Creating Python virtual environment...
where uv >nul 2>&1
if !errorlevel!==0 (
    uv venv .venv --python 3.13 --system-site-packages
) else (
    python -m venv .venv --system-site-packages
)
if !errorlevel! neq 0 (
    echo ERROR: Failed to create virtual environment. Ensure Python 3.13 is installed.
    pause
    exit /b 1
)

:check_deps
echo [2/4] Verifying Python dependencies...
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, pydantic, fitz, openpyxl, pandas, ezdxf, yaml, httpx, multipart" >nul 2>&1
if !errorlevel!==0 goto check_running

echo Installing Python dependencies - first run...
where uv >nul 2>&1
if !errorlevel!==0 (
    uv pip install --python ".venv\Scripts\python.exe" -r backend\requirements.txt
) else (
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
)
if !errorlevel! neq 0 (
    echo ERROR: Failed to install dependencies. Check internet connection or Python 3.13 setup.
    pause
    exit /b 1
)

:check_running
echo [3/4] Checking if server is already running...
".venv\Scripts\python.exe" -c "import sys, httpx; r=httpx.Client(trust_env=False).get('http://127.0.0.1:8000/api/health', timeout=2.0); sys.exit(0 if r.status_code==200 else 1)" >nul 2>&1
if !errorlevel!==0 (
    echo NBC Compliance Checker is already running at http://localhost:8000
    if "%NBC_NO_BROWSER%"=="" start "" "http://localhost:8000"
    exit /b 0
)

echo [4/4] Starting server at http://localhost:8000 ...
set "PYTHONPATH=%~dp0backend"
start "NBC Compliance Checker Server" /min cmd /c ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > logs\server_stdout.log 2>&1"

set /a tries=0
:waitloop
set /a tries+=1
".venv\Scripts\python.exe" -c "import sys, httpx; r=httpx.Client(trust_env=False).get('http://127.0.0.1:8000/api/health', timeout=2.0); sys.exit(0 if r.status_code==200 else 1)" >nul 2>&1
if !errorlevel!==0 goto ready
if !tries! geq 20 (
    echo ERROR: Server did not respond in time.
    if exist "logs\server_stdout.log" type "logs\server_stdout.log"
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -c "import time; time.sleep(1)"
goto waitloop

:ready
echo Server is ready at http://localhost:8000
if "%NBC_NO_BROWSER%"=="" start "" "http://localhost:8000"
echo Run Stop.bat to shut down the server.
exit /b 0
