@echo off
setlocal
cd /d "%~dp0"
title Album Studio - one-time install

set "PY="
call :findpy
if defined PY goto :run

echo Python was not found on this PC. Installing Python 3.12 with winget (one time)...
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
call :findpy
if defined PY goto :run

echo.
echo Python was installed, but this window cannot see it yet.
echo Close this window and double-click Install_AlbumStudio.bat again.
pause
exit /b 1

:run
%PY% install.py %*
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" echo The install did not finish. Run this file again - finished downloads are kept.
pause
exit /b %RC%

:findpy
set "PY="
py -3 -c "import sys" >nul 2>nul && set "PY=py -3"
if defined PY exit /b 0
python -c "import sys" >nul 2>nul && set "PY=python"
exit /b 0
