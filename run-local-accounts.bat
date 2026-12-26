@echo off
rem V76: start the app on THIS PC in accounts mode, using your own local MySQL (for testing before the server gets the new version).
rem Needs a file local-db.bat next to this one (copy local-db.example.bat and fill in your test database). Run run.bat once first, so the private Python environment exists.
setlocal
cd /d "%~dp0"
title SIP Calculator (accounts test)
if not exist local-db.bat (
  echo local-db.bat not found. Copy local-db.example.bat to local-db.bat and put your test database address in it.
  pause & exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Run run.bat once first, so the private Python environment is created.
  pause & exit /b 1
)
call local-db.bat
set SIP_ACCOUNTS=1
set SIP_SIGNUP=open
rem Install anything new in requirements.txt (the database packages). Quick when nothing is missing.
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 ( echo Package install failed. & pause & exit /b 1 )
echo.
echo Starting in ACCOUNTS mode with the database from local-db.bat ...
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://SIP_Standalone_gdgJr.localhost:8080"
".venv\Scripts\python.exe" run_server.py
if errorlevel 1 ( echo. & echo The app stopped with an error. Details are above. & pause & exit /b 1 )
exit /b 0
