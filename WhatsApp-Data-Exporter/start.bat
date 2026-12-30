@echo off
setlocal
cd /d "%~dp0"
if not exist "node_modules" (
  echo Dependencies missing. Run setup-windows.bat first.
  exit /b 1
)
set PATH=%~dp0runtime\node;%PATH%
set PYTHON=%~dp0runtime\python\python.exe
runtime\node\node.exe server.js
