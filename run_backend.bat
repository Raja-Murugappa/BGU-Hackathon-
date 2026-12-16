@echo off
call "%~dp0ports.bat"
netstat -ano | findstr /r /c:"127\.0\.0\.1:%BACKEND_PORT% .*LISTENING" >nul
if not errorlevel 1 (
  echo Port %BACKEND_PORT% is already used by another program. Close it, or change ports.bat.
  pause
  exit /b 1
)
cd /d "%~dp0backend"
if not exist .venv (
  py -3.11 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
if not exist .env copy .env.example .env
.venv\Scripts\python -m uvicorn main:app --reload --port %BACKEND_PORT%
pause
