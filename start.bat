@echo off
cd /d "%~dp0"
title Temu US Assistant

if not exist "python\python.exe" goto notextracted
if not exist "app.py" goto notextracted

rem ---- fully isolated: ignore any Python/packages already on this PC ----
set PYTHONNOUSERSITE=1
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
set PYTHONHOME=
set PYTHONPATH=
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

rem ---- skip the Streamlit email prompt ----
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  mkdir "%USERPROFILE%\.streamlit" >nul 2>nul
  > "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
  >> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""
)

echo Starting... the browser will open automatically in a few seconds.
echo If it does not, open the "Local URL" address shown below in your browser.
echo Do NOT close this window while using the tool.
echo.
"python\python.exe" -m streamlit run app.py --server.fileWatcherType none
echo.
echo The tool has stopped. If this was not expected, screenshot the lines above and send them to the author.
pause
exit /b 0

:notextracted
echo.
echo [ERROR] Cannot find the "python" folder or app.py next to start.bat.
echo You are probably running it from inside the zip file.
echo Right-click the zip, choose "Extract All", then run start.bat from the extracted folder.
pause
exit /b 1
