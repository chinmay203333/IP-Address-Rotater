@echo off
rem Starts tor_rotate.py. Pass an interval in seconds, e.g.  run.bat 60
cd /d "%~dp0"

python -c "import stem, requests, socks" 2>nul
if errorlevel 1 (
    echo Installing requirements...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Failed to install requirements. Is Python installed and on PATH?
        pause
        exit /b 1
    )
)

python tor_rotate.py %*
pause
