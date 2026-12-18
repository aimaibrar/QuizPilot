@echo off
cd /d "%~dp0"
echo ============================================
echo   QuizPilot - Smart Quiz System
echo   Starting server on http://127.0.0.1:5000
echo   Keep this window open while using the app.
echo   Press Ctrl+C to stop the server.
echo ============================================
start "" http://127.0.0.1:5000
python -m waitress --host=127.0.0.1 --port=5000 --threads=16 --call app:create_app
pause
