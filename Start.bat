@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ==================================================
echo   NBC 2026 Compliance Checker - Starting
echo ==================================================

if not exist "logs" mkdir "logs"
if not exist "data" mkdir "data"

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python virtual environment...
    where uv >nul 2>&1
    if %errorlevel%==0 (
        uv venv .venv --python 3.13
    ) else (
        python -m venv .venv
    )
    if errorlevel 1 (
        echo ERROR: Failed to create virtual environment. Ensure Python 3.13 is installed.
        pause
        exit /b 1
    )
)

if not exist ".venv\.deps_installed" (
    echo Installing Python dependencies (first run)...
    where uv >nul 2>&1
    if %errorlevel%==0 (
        uv pip install --python .venv\Scripts\python.exe -r backend\requirements.txt
    ) else (
        .venv\Scripts\python.exe -m pip install --upgrade pip
        .venv\Scripts\python.exe -m pip install -r backend\requirements.txt
    )
    if errorlevel 1 (
        echo ERROR: Failed to install dependencies.
        pause
        exit /b 1
    )
    echo ok > ".venv\.deps_installed"
)

powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if %errorlevel%==0 (
    echo NBC Compliance Checker is already running at http://localhost:8000
    if "%NBC_NO_BROWSER%"=="" (
        start "" "http://localhost:8000"
    )
    exit /b 0
)

echo Launching NBC Compliance Checker server on http://localhost:8000 ...
set "PYTHONPATH=%~dp0backend"
start "NBC Compliance Checker Server" /min cmd /c ""%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > "%~dp0logs\server_stdout.log" 2>&1"

set /a tries=0
:waitloop
set /a tries+=1
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } else { exit 1 } } catch { exit 1 }"
if %errorlevel%==0 goto ready
if %tries% geq 20 (
    echo ERROR: Server did not respond in time. Check logs\server_stdout.log and logs\app.log
    exit /b 1
)
timeout /t 1 /nobreak >nul
goto waitloop

:ready
echo Server is ready at http://localhost:8000
if "%NBC_NO_BROWSER%"=="" (
    start "" "http://localhost:8000"
)
echo Run Stop.bat to shut down the server.
exit /b 0
