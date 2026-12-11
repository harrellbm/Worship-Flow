@echo off
cd /d "%~dp0"

set "VENV_PY="
if exist "%~dp0.venv\Scripts\python.exe" set "VENV_PY=%~dp0.venv\Scripts\python.exe"
if not defined VENV_PY if exist "%~dp0venv\Scripts\python.exe" set "VENV_PY=%~dp0venv\Scripts\python.exe"

if defined VENV_PY (
    "%VENV_PY%" bible_to_freeshow.py
) else (
    echo Virtual environment not found in "%~dp0" ^(.venv or venv^). Falling back to system Python...
    where py >nul 2>nul
    if %errorlevel%==0 (
        py -3 bible_to_freeshow.py
    ) else (
        python bible_to_freeshow.py
    )
)

echo.
pause