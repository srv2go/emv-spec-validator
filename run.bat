@echo off
REM ============================================================
REM ESAVE - EMV Specification Agentic Validation Ecosystem
REM Quick Launch Script for Windows
REM ============================================================

title ESAVE Launcher

echo.
echo  ███████╗███████╗ █████╗ ██╗   ██╗███████╗
echo  ██╔════╝██╔════╝██╔══██╗██║   ██║██╔════╝
echo  █████╗  ███████╗███████║██║   ██║█████╗  
echo  ██╔══╝  ╚════██║██╔══██║╚██╗ ██╔╝██╔══╝  
echo  ███████╗███████║██║  ██║ ╚████╔╝ ███████╗
echo  ╚══════╝╚══════╝╚═╝  ╚═╝  ╚═══╝  ╚══════╝
echo.
echo  EMV Specification Agentic Validation Ecosystem
echo  ============================================
echo.

REM Check if venv exists
if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] Virtual environment not found!
    echo Please run setup.ps1 first.
    pause
    exit /b 1
)

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Check command line arguments
if "%1"=="" goto menu
if "%1"=="ui" goto launch_ui
if "%1"=="validate" goto validate
if "%1"=="chat" goto chat
if "%1"=="health" goto health

:menu
echo Select an option:
echo.
echo   [1] Launch Web UI
echo   [2] Validate Specification
echo   [3] Interactive Chat
echo   [4] Health Check
echo   [5] Exit
echo.
set /p choice="Enter choice (1-5): "

if "%choice%"=="1" goto launch_ui
if "%choice%"=="2" goto validate_prompt
if "%choice%"=="3" goto chat
if "%choice%"=="4" goto health
if "%choice%"=="5" exit /b 0
goto menu

:launch_ui
echo.
echo Starting ESAVE Web UI...
echo Open browser to: http://127.0.0.1:7860
echo Press Ctrl+C to stop.
echo.
python -m esave ui
goto end

:validate_prompt
echo.
set /p filepath="Enter path to specification file: "
if "%filepath%"=="" goto menu
goto validate_file

:validate
shift
set filepath=%1
if "%filepath%"=="" (
    echo [ERROR] Please specify a file path
    exit /b 1
)

:validate_file
echo.
echo Validating: %filepath%
python -m esave validate "%filepath%"
goto end

:chat
echo.
echo Starting interactive chat...
echo Type 'exit' to quit.
echo.
python -m esave chat
goto end

:health
echo.
echo Running health check...
python quick_start.py --health
goto end

:end
echo.
pause
