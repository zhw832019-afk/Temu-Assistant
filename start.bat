@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
if exist "python\python.exe" goto portable
if exist ".venv\Scripts\python.exe" goto run
py -3 -m venv .venv || python -m venv .venv || goto error
:run
".venv\Scripts\python.exe" -c "import streamlit,requests,pandas,openpyxl,tabulate,PIL,ddgs" >nul 2>&1
if errorlevel 1 ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto error
".venv\Scripts\python.exe" -m streamlit run app.py --server.address=127.0.0.1 --server.fileWatcherType=none
if errorlevel 1 goto error
exit /b 0
:portable
"python\python.exe" -m streamlit run app.py --server.address=127.0.0.1 --server.fileWatcherType=none
if errorlevel 1 goto error
exit /b 0
:error
echo Install Python 3.12 or 3.14 from python.org and check your internet connection.
echo See README.md for manual setup. If the port is busy, stop the other instance first.
pause
exit /b 1
