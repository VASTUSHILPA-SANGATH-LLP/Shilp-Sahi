@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "scripts\generate_daily_report.py" --hours 24
) else (
    python "scripts\generate_daily_report.py" --hours 24
)
if %ERRORLEVEL% NEQ 0 (
    echo Failed to generate daily report.
    pause
    exit /b 1
)
echo Done! Report saved inside daily_reports\
explorer "%~dp0daily_reports"
