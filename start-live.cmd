@echo off
setlocal
cd /d "%~dp0"
docker --context desktop-linux info >nul 2>&1
if errorlevel 1 (
  echo Start Docker Desktop in Linux container mode, then run this launcher again.
  pause
  exit /b 1
)
docker --context desktop-linux compose -f compose.live.yaml up --build -d --wait --wait-timeout 100
if errorlevel 1 (
  echo Check Docker Desktop and local ports 8010, 3100 and 9095.
  pause
  exit /b 1
)
echo CloudScope Live is running. Open http://127.0.0.1:8010
echo Grafana is at http://127.0.0.1:3100
echo Run stop-live.cmd when finished. This window can be closed.
if /i not "%~1"=="--quiet" pause
