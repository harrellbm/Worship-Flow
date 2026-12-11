@echo off
cd /d "%~dp0"

set "SYS_PY="
where py >nul 2>nul && set "SYS_PY=py -3"
if not defined SYS_PY where python >nul 2>nul && set "SYS_PY=python"

if not defined SYS_PY (
    echo Python 3 was not found on this computer.
    echo Please install Python 3 from python.org or the Microsoft Store, then re-run setup.bat.
    pause
    exit /b 1
)

if not exist "%~dp0venv\Scripts\python.exe" (
    echo Creating virtual environment in "%~dp0venv"...
    %SYS_PY% -m venv "%~dp0venv"
    if errorlevel 1 (
        echo Failed to create virtual environment.
        pause
        exit /b 1
    )
)

echo Installing required packages...
"%~dp0venv\Scripts\python.exe" -m pip install --upgrade pip
"%~dp0venv\Scripts\python.exe" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo Package installation failed.
    pause
    exit /b 1
)

echo.
echo Setup complete! You can now double-click "Launch FreeShow Bible Slides.bat".
pause