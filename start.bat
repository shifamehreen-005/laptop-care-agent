@echo off
rem Sets up the app the first time, then starts it. Double-click, or run start.bat in a terminal.
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.10 or newer from python.org, then run this again. & pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt || goto failed
.venv\Scripts\python.exe -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo Something went wrong. The message above says what.
pause
exit /b 1
