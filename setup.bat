@echo off
pushd "%~dp0"

set "SYS_PY="
where py >nul 2>nul && set "SYS_PY=py -3"
if not defined SYS_PY where python >nul 2>nul && set "SYS_PY=python"

if not defined SYS_PY (
    echo Python 3 was not found on this computer.
    echo Please install Python 3 from python.org or the Microsoft Store, then re-run setup.bat.
    goto :fail
)

rem Create the virtual environment, or rebuild it if it no longer runs (e.g. copied from another PC)
"venv\Scripts\python.exe" -c "import sys" >nul 2>nul
if errorlevel 1 (
    echo Creating virtual environment...
    %SYS_PY% -m venv --clear venv
    if errorlevel 1 (
        echo Failed to create virtual environment.
        goto :fail
    )
)

echo Installing required packages...
"venv\Scripts\python.exe" -m pip install --upgrade pip
"venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo Package installation failed.
    goto :fail
)

echo.
echo Setup complete! You can now double-click "bible_to_freeshow.bat".
pause
popd
exit /b 0

:fail
pause
popd
exit /b 1
