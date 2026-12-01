@echo off
setlocal EnableExtensions
rem ===================================================================
rem  BACKUP: copies D:\YT-Channel (media library + project files) to a
rem  backup folder, for example your Google Drive folder.
rem  Only new or changed files are copied. Nothing is ever deleted
rem  from the backup.
rem
rem  Usage:  backup-media.bat                  (asks once, then remembers)
rem          backup-media.bat "G:\My Drive\dog-backup"   (choose a folder)
rem ===================================================================

set "SRC=D:\YT-Channel"
set "ENGINE=%SRC%\dog-channel\dog-video-engine"
set "SAVED=%~dp0backup-target.txt"

rem Finished renders in out\ are big (several GB) and can be rebuilt from
rem the project plus the library. Change to yes to back them up too.
set "INCLUDE_RENDERS=no"

rem ---- pick the backup folder ----
set "DEST="
if not "%~1"=="" set "DEST=%~1"
if not defined DEST if exist "%SAVED%" set /p DEST=<"%SAVED%"
if not defined DEST (
  echo Where should the backup go?
  echo Example for Google Drive:  G:\My Drive\dog-backup
  set /p DEST=Backup folder:
)
if not defined DEST (
  echo No folder given. Nothing copied.
  goto :end
)
rem strip quotes the user may have typed
set "DEST=%DEST:"=%"
> "%SAVED%" echo %DEST%

if not exist "%DEST%" mkdir "%DEST%"
if not exist "%DEST%" (
  echo Could not create "%DEST%". Is Google Drive running?
  goto :end
)

set "TARGET=%DEST%\YT-Channel"
set "LOG=%DEST%\backup-log.txt"

echo.
echo ===================================================================
echo  BACKUP: D:\YT-Channel  --^>  %TARGET%
echo  Renders included: %INCLUDE_RENDERS%
echo  Log: %LOG%
echo ===================================================================
echo.

rem Left out on purpose:
rem   node_modules, .venv, .git   - reinstalled from GitHub and SETUP.md
rem   cache\tmp, render-bundle, proxies - temporary, rebuilt automatically
rem   .env                         - your keys stay in your key PDF, not in Drive
set "XDIRS=node_modules .venv venv .git __pycache__ .pytest_cache "%ENGINE%\cache\tmp" "%ENGINE%\cache\render-bundle" "%ENGINE%\cache\proxies" "%ENGINE%\public\media""
if /i not "%INCLUDE_RENDERS%"=="yes" set "XDIRS=%XDIRS% "%ENGINE%\out""

robocopy "%SRC%" "%TARGET%" /E /FFT /R:2 /W:5 /MT:8 /NP /NDL /XJ /XD %XDIRS% /XF .env backup-target.txt /TEE /LOG+:"%LOG%"
set "RC=%ERRORLEVEL%"

echo.
if %RC% GEQ 8 (
  echo BACKUP HAD ERRORS ^(code %RC%^). Some files were not copied - see %LOG%
) else if %RC% EQU 0 (
  echo BACKUP DONE. Nothing new to copy - the backup was already up to date.
) else (
  echo BACKUP DONE. New and changed files were copied.
)

:end
echo.
pause
endlocal
