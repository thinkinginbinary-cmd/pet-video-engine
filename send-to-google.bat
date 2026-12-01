@echo off
setlocal EnableExtensions
rem ===================================================================
rem  SEND TO GOOGLE: copies the planned video (code, the media it uses,
rem  the plan) into your Google Drive, so it renders on Google Colab
rem  instead of this laptop.
rem
rem  Usage:  send-to-google.bat                 (the most recent video)
rem          send-to-google.bat husky-greyhound (a project by name)
rem
rem  Then: open render_on_colab.ipynb in the Drive folder with
rem  Google Colab and press Run all.
rem ===================================================================
cd /d "%~dp0"

set "PY=tools\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo tools\.venv not found. See SETUP.md.
  goto :end
)

if "%~1"=="" (
  "%PY%" -I tools\render\cloud_pack.py
) else (
  "%PY%" -I tools\render\cloud_pack.py --project "%~1"
)

:end
echo.
pause
