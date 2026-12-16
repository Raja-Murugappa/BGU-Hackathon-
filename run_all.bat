@echo off
call "%~dp0ports.bat"
start "StartupBridge backend" cmd /k call "%~dp0run_backend.bat"
start "StartupBridge frontend" cmd /k call "%~dp0run_frontend.bat"
timeout /t 6 >nul
start http://127.0.0.1:%FRONTEND_PORT%
