@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m ops.pipeline
if errorlevel 1 goto failed
pause
exit /b 0
:failed
echo Pipeline failed. See docs\pipeline.md for troubleshooting.
pause
exit /b 1
