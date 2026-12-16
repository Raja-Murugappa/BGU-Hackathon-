@echo off
call "%~dp0ports.bat"
set VITE_API_URL=http://127.0.0.1:%BACKEND_PORT%
cd /d "%~dp0frontend"
if not exist node_modules call npm install
call npm run dev -- --port %FRONTEND_PORT%
pause
