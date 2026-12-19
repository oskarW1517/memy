@echo off
echo Meme Engine Dashboard
echo ====================
echo.

cd /d "%~dp0"

if not exist venv\Scripts\python.exe (
    echo Virtual environment not found. Creating...
    python -m venv venv
    echo Installing dependencies...
    venv\Scripts\pip install -r requirements.txt
)

echo Starting dashboard on http://127.0.0.1:5057
echo Press Ctrl+C to stop
echo.

venv\Scripts\python.exe launcher.py dashboard --port 5057

pause