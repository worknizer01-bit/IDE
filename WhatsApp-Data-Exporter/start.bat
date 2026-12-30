@echo off
setlocal
cd /d "%~dp0"
if not exist "node_modules" (
  echo Dependencies missing. Run setup-windows.bat first.
  exit /b 1
)
set PYTHON=%~dp0runtime\python\python.exe
npm start
