@echo off
cd /d "%~dp0"
echo ==== Public share mode ====
echo Anyone with the link + password can use this tool and spend YOUR API quota.
set /p TEMU_TOOL_PASSWORD=Set an access password for the public link: 
if "%TEMU_TOOL_PASSWORD%"=="" (
  echo Password cannot be empty.
  pause
  exit /b 1
)
if not exist "cloudflared.exe" (
  echo.
  echo cloudflared.exe not found in this folder.
  echo 1. Open https://github.com/cloudflare/cloudflared/releases/latest
  echo 2. Download cloudflared-windows-amd64.exe
  echo 3. Rename it to cloudflared.exe and put it in this folder, then run this file again.
  pause
  exit /b 1
)
set PYTHONNOUSERSITE=1
set PYTHONUTF8=1
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
start "Temu tool server" "python\python.exe" -m streamlit run app.py --server.headless true --server.port 8501 --server.fileWatcherType none
timeout /t 8 >nul
echo.
echo Look for a line like  https://xxxx.trycloudflare.com  below - that is your public link.
echo Keep both windows open. Close them to stop sharing.
cloudflared.exe tunnel --url http://localhost:8501
pause
