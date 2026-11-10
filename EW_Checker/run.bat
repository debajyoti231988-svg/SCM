@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo   EW Claim Service-History Checker
echo ============================================

rem --- locate Python ---
set "PY=python"
where python >nul 2>nul
if errorlevel 1 set "PY=py -3"

rem --- install dependencies on first run ---
%PY% -c "import flask,pypdf,openpyxl" >nul 2>nul
if errorlevel 1 (
    echo Installing dependencies (one-time)...
    %PY% -m pip install -r requirements.txt
)

echo.
echo Starting app at http://127.0.0.1:8800
echo Keep this window open. Press Ctrl+C to stop.
echo.
start "" "http://127.0.0.1:8800"
%PY% ew_checker_app.py

pause
