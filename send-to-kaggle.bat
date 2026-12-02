@echo off
setlocal EnableExtensions
rem ===================================================================
rem  SEND TO KAGGLE: packs the planned video (code, the media it uses,
rem  the plan) into ONE zip to upload to Kaggle, where it renders on
rem  Kaggle's machine (even with this laptop closed).
rem
rem  Usage:  send-to-kaggle.bat                 (the most recent video)
rem          send-to-kaggle.bat husky-greyhound (a project by name)
rem
rem  The steps on kaggle.com are at the top of render_on_kaggle.ipynb
rem  and printed below.
rem ===================================================================
cd /d "%~dp0"

set "PY=tools\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo tools\.venv not found. See SETUP.md.
  goto :end
)

if "%~1"=="" (
  "%PY%" -I tools\render\cloud_pack.py --kaggle
) else (
  "%PY%" -I tools\render\cloud_pack.py --kaggle --project "%~1"
)
if errorlevel 1 goto :end

echo.
echo  NEXT, on kaggle.com:
echo   1. Create ^> New Dataset ^> drag in the -render.zip ^> keep Private ^> Create
echo   2. Create ^> New Notebook ^> File ^> Import Notebook ^> render_on_kaggle.ipynb
echo   3. Right panel: Add Input ^> your dataset. Accelerator: None. Internet: On.
echo   4. Save Version ^> Save ^& Run All (Commit) ^> Save. You can close the laptop.
echo   5. When it shows a green tick: open the version ^> Output ^> download the .mp4

:end
echo.
pause
