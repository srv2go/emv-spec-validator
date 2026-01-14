@echo off
REM ESAVE Quick Start Script
REM This script provides a simple way to start ESAVE on Windows

setlocal EnableDelayedExpansion

echo.
echo ============================================================
echo     ESAVE - EMV Specification Agentic Validation Ecosystem
echo     Quick Start
echo ============================================================
echo.

REM Check if virtual environment exists
if exist ".venv\Scripts\activate.bat" (
    echo [INFO] Activating virtual environment...
    call .venv\Scripts\activate.bat
) else if exist "venv\Scripts\activate.bat" (
    echo [INFO] Activating virtual environment...
    call venv\Scripts\activate.bat
) else (
    echo [WARN] Virtual environment not found. Running with system Python.
    echo [INFO] Run setup.ps1 first to create the virtual environment.
)

REM Check command line argument
if "%1"=="" goto :menu
if "%1"=="ui" goto :ui
if "%1"=="cli" goto :cli
if "%1"=="demo" goto :demo
if "%1"=="chat" goto :chat
if "%1"=="validate" goto :validate
if "%1"=="status" goto :status
goto :menu

:menu
echo What would you like to do?
echo.
echo   1. Launch Web UI
echo   2. Run Demo/Test
echo   3. Start Chat Mode
echo   4. Check System Status
echo   5. Exit
echo.
set /p choice="Enter your choice (1-5): "

if "%choice%"=="1" goto :ui
if "%choice%"=="2" goto :demo
if "%choice%"=="3" goto :chat
if "%choice%"=="4" goto :status
if "%choice%"=="5" goto :end
echo Invalid choice. Please try again.
goto :menu

:ui
echo.
echo [INFO] Starting ESAVE Web UI...
echo [INFO] Open browser to: http://127.0.0.1:7860
echo [INFO] Press Ctrl+C to stop
echo.
python -m esave.cli ui
goto :end

:demo
echo.
echo [INFO] Running ESAVE Demo...
echo.
python demo.py
goto :end

:chat
echo.
echo [INFO] Starting ESAVE Chat Mode...
echo [INFO] Type 'exit' to quit
echo.
python -m esave.cli chat
goto :end

:status
echo.
echo [INFO] Checking System Status...
echo.
python -m esave.cli status
goto :end

:validate
if "%2"=="" (
    echo [ERROR] Please provide a specification file path
    echo Usage: start.bat validate ^<path-to-spec^>
    goto :end
)
echo.
echo [INFO] Validating specification: %2
echo.
python -m esave.cli validate "%2"
goto :end

:cli
echo.
echo [INFO] Running CLI command...
shift
python -m esave.cli %*
goto :end

:end
echo.
pause
