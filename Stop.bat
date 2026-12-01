@echo off
setlocal
cd /d "%~dp0"

echo Stopping NBC Compliance Checker server...
powershell -NoProfile -Command "$conns = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue; if ($conns) { foreach ($c in $conns) { Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue; Write-Host ('Stopped PID ' + $c.OwningProcess) } } else { Write-Host 'No server listening on port 8000.' }"
exit /b 0
