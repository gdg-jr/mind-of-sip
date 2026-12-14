@echo off
setlocal
cd /d "%~dp0"
title SIP Calculator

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
if not exist ".venv\Scripts\python.exe" (
  echo First run: creating a private Python environment...
  %PY% -m venv .venv
  if errorlevel 1 goto :err
)

if not exist ".venv\.installed" (
  echo First run: installing the required packages. This takes a minute...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :err
  echo ok> ".venv\.installed"
)

echo.
echo Starting SIP Calculator...
echo Keep this window open while you use the app. Use the Close app button in the page to stop it.
echo.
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
echo Python 3 is needed and could not be installed automatically.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH"
echo during setup, then double-click run.bat again.
pause
exit /b 1

:err
echo.
echo Something went wrong during setup. Please copy the messages above and send them to Claude.
pause
exit /b 1
