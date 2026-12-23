@echo off
setlocal
set "HAI_OPEN_BROWSER=1"
cd /d "%~dp0"
title Job Match - Tencent Cloud HAI
if not exist ".venv-hai\Scripts\python.exe" (
  call scripts\hai.cmd inspect
  call scripts\hai.cmd prepare || goto failed
)
".venv-hai\Scripts\python.exe" -c "from app.hai import configured; raise SystemExit(0 if configured() else 1)"
if errorlevel 1 (
  choice /m "Download Tencent Hunyuan-4B-Instruct from ModelScope into this folder now? Approx. 8.45 GB"
  if errorlevel 2 goto web
  if errorlevel 1 call scripts\hai.cmd download || goto failed
)
echo If no browser opens after startup, go to http://127.0.0.1:8010/ in the remote desktop browser.
call scripts\hai.cmd demo
if errorlevel 1 goto failed
exit /b 0
:failed
echo Keep the error message above for troubleshooting.
choice /m "Try the basic web interface without a GPU self-test"
if errorlevel 2 exit /b 1
:web
echo Open http://127.0.0.1:8010/ in the remote desktop browser.
call scripts\hai.cmd web
pause
