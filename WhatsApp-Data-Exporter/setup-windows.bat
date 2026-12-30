@echo off
setlocal
cd /d "%~dp0"
if not exist "runtime\node\node.exe" (
  echo Downloading portable Node.js 22 for Windows...
  if not exist runtime mkdir runtime
  curl.exe -fL "https://nodejs.org/dist/v22.14.0/node-v22.14.0-win-x64.zip" -o runtime\node.zip
  if errorlevel 1 exit /b 1
  tar.exe -xf runtime\node.zip -C runtime
  if errorlevel 1 exit /b 1
  ren runtime\node-v22.14.0-win-x64 node
  del runtime\node.zip
)
if not exist "runtime\python\python.exe" (
  echo Downloading portable Python 3.12.8...
  if not exist runtime mkdir runtime
  mkdir runtime\python 2>nul
  curl.exe -fL "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip" -o runtime\python-embed.zip
  if errorlevel 1 exit /b 1
  tar.exe -xf runtime\python-embed.zip -C runtime\python
  if errorlevel 1 exit /b 1
  del runtime\python-embed.zip
  mkdir runtime\python\Lib\site-packages 2>nul
  echo Lib\site-packages>>runtime\python\python312._pth
  echo import site>>runtime\python\python312._pth
  curl.exe -fL "https://bootstrap.pypa.io/get-pip.py" -o runtime\python\get-pip.py
  if errorlevel 1 exit /b 1
  runtime\python\python.exe runtime\python\get-pip.py --no-warn-script-location
  if errorlevel 1 exit /b 1
  del runtime\python\get-pip.py
)
set PATH=%~dp0runtime\node;%PATH%
runtime\python\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
runtime\node\npm.cmd install
if errorlevel 1 exit /b 1
echo Setup complete. Run start.bat.
