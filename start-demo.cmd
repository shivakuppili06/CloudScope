@echo off
setlocal
cd /d "%~dp0"
set "CLOUDSCOPE_MODE=demo"
set "CLOUDSCOPE_HOST=127.0.0.1"
set "AWS_EC2_METADATA_DISABLED=true"
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, boto3" >nul 2>&1
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
echo CloudScope free local demo
echo Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.11 or newer, the installation above and availability of port 8000.
pause
exit /b 1
