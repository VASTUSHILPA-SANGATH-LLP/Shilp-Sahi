@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo Stopping NBC Compliance Checker server...
set "stopped=0"

if exist "data\server.pid" (
    if exist ".venv\Scripts\python.exe" (
        ".venv\Scripts\python.exe" -c "import os, signal, pathlib; p=pathlib.Path('data/server.pid'); pid=int(p.read_text().strip()); os.kill(pid, signal.SIGTERM); print(f'Stopped server PID {pid}.'); p.unlink(missing_ok=True)" 2>nul
        if !errorlevel!==0 set "stopped=1"
    )
    if "!stopped!"=="0" (
        set /p SPID=<"data\server.pid"
        if not "!SPID!"=="" (
            taskkill /PID !SPID! /F >nul 2>&1
            if !errorlevel!==0 (
                echo Stopped server PID !SPID!.
                set "stopped=1"
            )
        )
    )
    del /q "data\server.pid" >nul 2>&1
)

if "!stopped!"=="1" exit /b 0

for /f "tokens=5" %%P in ('netstat -ano -p tcp 2^>nul ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /PID %%P /F >nul 2>&1
    if !errorlevel!==0 (
        echo Stopped listener PID %%P on port 8000.
        set "stopped=1"
    )
)

if "!stopped!"=="0" (
    echo No server listening on port 8000.
)
exit /b 0
