@echo off
pushd "%~dp0"

set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY if exist "venv\Scripts\python.exe" set "PY=venv\Scripts\python.exe"

if not defined PY (
    echo Virtual environment not found ^(.venv or venv^). Falling back to system Python...
    where py >nul 2>nul && set "PY=py -3"
)
if not defined PY set "PY=python"

%PY% bible_to_freeshow.py

echo.
pause
popd
