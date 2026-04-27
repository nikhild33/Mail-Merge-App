@echo off
setlocal EnableDelayedExpansion
title Mail Merge - Starting...
color 0A

:: ============================================================
::  MAIL MERGE APPLICATION - LAN Server Launcher
::  Double-click this file to start the server.
::  Press Ctrl+C in this window to stop the server.
:: ============================================================

:: Move to the folder where this bat file is located
cd /d "%~dp0"

echo.
echo  ============================================================
echo    MAIL MERGE APPLICATION
echo  ============================================================
echo.


:: ------------------------------------------------------------
:: STEP 1 — Check Python is installed
:: ------------------------------------------------------------
echo  [1/6] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    color 0C
    echo.
    echo  [ERROR] Python is not installed or not on PATH.
    echo.
    echo  Please install Python 3.12 from:
    echo  https://www.python.org/downloads/
    echo.
    echo  During installation, make sure to check:
    echo  "Add Python to PATH"
    echo.
    pause
    exit /b 1
)
for /f "tokens=*" %%v in ('python --version 2^>^&1') do echo         Found: %%v


:: ------------------------------------------------------------
:: STEP 2 — Check LibreOffice (needed for PDF export + preview)
:: ------------------------------------------------------------
echo.
echo  [2/6] Checking LibreOffice installation...
where soffice >nul 2>&1
if errorlevel 1 (
    color 0E
    echo.
    echo  [WARNING] LibreOffice is NOT installed on this PC.
    echo.
    echo  Without LibreOffice:
    echo    - Downloading documents as PDF will NOT work
    echo    - Template preview panel will NOT work
    echo    - All other features (fill form, generate DOCX,
    echo      send email, merge history) work fine.
    echo.
    echo  To enable PDF and preview, install LibreOffice from:
    echo  https://www.libreoffice.org/download/
    echo.
    echo  Press any key to continue starting the server anyway...
    pause >nul
    color 0A
) else (
    for /f "tokens=*" %%v in ('soffice --version 2^>^&1') do echo         Found: %%v
)


:: ------------------------------------------------------------
:: STEP 3 — Set up virtual environment (only first time)
:: ------------------------------------------------------------
echo.
echo  [3/6] Checking virtual environment...

if not exist "envv\Scripts\python.exe" (
    echo         Virtual environment not found. Creating one...
    python -m venv envv
    if errorlevel 1 (
        color 0C
        echo.
        echo  [ERROR] Failed to create virtual environment.
        echo  Make sure Python 3.12 is installed properly.
        pause
        exit /b 1
    )
    echo         Virtual environment created successfully.
) else (
    echo         Virtual environment found.
)

:: Activate virtual environment
call envv\Scripts\activate.bat


:: ------------------------------------------------------------
:: STEP 4 — Install / update dependencies
:: ------------------------------------------------------------
echo.
echo  [4/6] Installing dependencies (this may take a moment)...
pip install -r requirements.txt --quiet --disable-pip-version-check
if errorlevel 1 (
    color 0C
    echo.
    echo  [ERROR] Failed to install dependencies.
    echo  Check your internet connection and try again.
    pause
    exit /b 1
)
echo         Dependencies ready.


:: ------------------------------------------------------------
:: STEP 5 — Run database migrations
:: ------------------------------------------------------------
echo.
echo  [5/6] Running database migrations...
python manage.py migrate --run-syncdb >nul 2>&1
if errorlevel 1 (
    color 0C
    echo.
    echo  [ERROR] Database migration failed.
    pause
    exit /b 1
)
echo         Database ready.


:: ------------------------------------------------------------
:: STEP 6 — Collect static files
:: ------------------------------------------------------------
echo.
echo  [6/6] Collecting static files...
python manage.py collectstatic --noinput >nul 2>&1
if errorlevel 1 (
    color 0C
    echo.
    echo  [ERROR] Static file collection failed.
    pause
    exit /b 1
)
echo         Static files ready.


:: ------------------------------------------------------------
:: Detect LAN IP address
:: ------------------------------------------------------------
set LAN_IP=
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /i "IPv4" ^| findstr /v "127.0.0.1" ^| findstr /v "Autoconfiguration"') do (
    if not defined LAN_IP (
        set LAN_IP=%%a
        set LAN_IP=!LAN_IP: =!
    )
)

if not defined LAN_IP (
    set LAN_IP=YOUR-PC-IP
)


:: ------------------------------------------------------------
:: Launch the server
:: ------------------------------------------------------------
echo.
echo  ============================================================
echo.
echo    Server is RUNNING!
echo.
echo    Open on THIS computer   :  http://localhost:8002
echo    Open on OFFICE network  :  http://!LAN_IP!:8002
echo.
echo    Share the office network link with your colleagues.
echo.
echo    To STOP the server — close this window or press Ctrl+C
echo.
echo  ============================================================
echo.

title Mail Merge Server - Running on http://!LAN_IP!:8002

python serve.py

:: If server stops unexpectedly, pause so user can read the error
echo.
echo  Server has stopped.
pause