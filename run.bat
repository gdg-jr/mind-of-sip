@echo off
rem Windows launcher: finds (or installs) Python, prepares a private environment once, then starts the app and opens the browser.
setlocal
cd /d "%~dp0"
title SIP Calculator

rem Find a Python 3.9+; if none is found, offer to install one (winget first, then the python.org installer).
call :findpy
if defined PY goto :havepy

echo Python 3 was not found on this computer.
choice /C YN /M "Download and install it now (about 30 MB, only for your user, no admin needed)"
if errorlevel 2 goto :nopython

where winget >nul 2>nul
if not errorlevel 1 (
  echo Installing Python with winget...
  winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
)
call :findpy
if defined PY goto :havepy

echo Downloading the Python installer from python.org...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile '%TEMP%\sip-python-installer.exe'"
if not exist "%TEMP%\sip-python-installer.exe" goto :nopython
echo Installing Python (a progress window will appear)...
"%TEMP%\sip-python-installer.exe" /passive InstallAllUsers=0 PrependPath=1 Include_launcher=0 Include_test=0
del "%TEMP%\sip-python-installer.exe" >nul 2>nul
call :findpy
if not defined PY goto :nopython

:havepy
rem First run only: create a private Python environment in the .venv folder, so nothing is installed system-wide.
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating a private Python environment...
  %PY% -m venv .venv
  if errorlevel 1 goto :err
)

rem Install requirements.txt on the first run, and again when a new version brings a changed requirements.txt (V94): the marker .installed is a copy of the file as it was installed.
fc /b requirements.txt ".venv\.installed" >nul 2>&1
if errorlevel 1 (
  echo Installing the required packages. This takes a minute...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :err
  copy /y requirements.txt ".venv\.installed" >nul
)

echo.
echo Starting SIP Calculator...
echo Keep this window open while you use the app. Use the Close app button in the page to stop it.
echo.
rem Open the page in the browser after a 3 second delay, while the server starts.
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://SIP_Standalone_gdgJr.localhost:8080"
".venv\Scripts\python.exe" run_server.py
if errorlevel 1 (
  echo.
  echo The app stopped with an error. Details are above.
  pause
  exit /b 1
)
exit /b 0

:findpy
rem Sets PY to a working Python 3.9+ (the Microsoft Store stub does not count).
set "PY="
py -3 -c "import sys;sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=py -3" & exit /b 0
python -c "import sys;sys.exit(0 if sys.version_info>=(3,9) else 1)" >nul 2>nul
if not errorlevel 1 set "PY=python" & exit /b 0
rem Just installed? PATH of this window is not refreshed, so look in the usual places.
for %%V in (313 312 311 310 39) do (
  if exist "%LocalAppData%\Programs\Python\Python%%V\python.exe" set PY="%LocalAppData%\Programs\Python\Python%%V\python.exe"
)
exit /b 0

:nopython
echo.
rem Shown when Python is missing and could not be installed.
echo Python 3 is needed and could not be installed automatically.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH"
echo during setup, then double-click run.bat again.
pause
exit /b 1

:err
echo.
rem Shown when creating the environment or installing packages failed.
echo Something went wrong during setup. Please copy the messages above and send them to Claude.
pause
exit /b 1
