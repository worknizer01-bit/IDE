@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js 20+ is required. Install an approved Node.js runtime or use a portable Node distribution.
  exit /b 1
)
if not exist "runtime\python\python.exe" (
  echo Downloading portable Python 3.12.8 (no administrator installation required)...
  if not exist runtime mkdir runtime
  if not exist runtime\python mkdir runtime\python
  curl.exe -fL "https://www.python.org/ftp/python/3.12.8/python-3.12.8-embed-amd64.zip" -o runtime\python-embed.zip
  if errorlevel 1 exit /b 1
  tar.exe -xf runtime\python-embed.zip -C runtime\python
  if errorlevel 1 exit /b 1
  del runtime\python-embed.zip
  if not exist runtime\python\Lib\site-packages mkdir runtime\python\Lib\site-packages
  echo Lib\site-packages>>runtime\python\python312._pth
  echo import site>>runtime\python\python312._pth
  curl.exe -fL "https://bootstrap.pypa.io/get-pip.py" -o runtime\python\get-pip.py
  if errorlevel 1 exit /b 1
  runtime\python\python.exe runtime\python\get-pip.py --no-warn-script-location
  if errorlevel 1 exit /b 1
  del runtime\python\get-pip.py
)
runtime\python\python.exe -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
npm install
if errorlevel 1 exit /b 1
echo Setup complete. Run start.bat to launch the dashboard.
