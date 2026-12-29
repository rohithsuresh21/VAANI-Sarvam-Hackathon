@echo off
setlocal
cd /d "%~dp0"
title VAANI - Stranger Test
echo.
echo   VAANI - Voice to action
echo   Starting your private local workspace.
echo.
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, httpx, dotenv, multipart, socksio" >nul 2>nul
if errorlevel 1 (
  echo Installing dependencies. This is done only on the first launch.
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto fail
)
".venv\Scripts\python.exe" scripts\launch_local.py
if errorlevel 1 goto fail
goto end
:fail
echo.
echo Could not start VAANI. Install Python 3.11 or 3.12 and check your internet connection.
echo Then run START-VAANI.cmd again.
pause
:end
endlocal
