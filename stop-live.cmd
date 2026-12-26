@echo off
setlocal
cd /d "%~dp0"
docker --context desktop-linux compose -f compose.live.yaml stop
if errorlevel 1 (
  echo Could not stop CloudScope Live. Check Docker Desktop.
  pause
  exit /b 1
)
echo CloudScope Live stopped. Prometheus history is retained locally.
