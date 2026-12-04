@echo off
REM Builds AlbumStudio-Setup.exe on a Windows PC that has Inno Setup installed
REM (free: https://jrsoftware.org/isdl.php). Output: installer\Output\AlbumStudio-Setup.exe
cd /d "%~dp0"
if not exist payload mkdir payload
if not exist "payload\python-3.12.10-amd64.exe" (
  echo Downloading the Python installer that gets bundled...
  powershell -NoProfile -Command "Invoke-WebRequest https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe -OutFile payload\python-3.12.10-amd64.exe"
)
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
  echo Inno Setup 6 was not found. Install it from https://jrsoftware.org/isdl.php and run this again.
  pause
  exit /b 1
)
"%ISCC%" AlbumStudio.iss
if errorlevel 1 (pause & exit /b 1)
echo.
echo Done: %~dp0Output\AlbumStudio-Setup.exe
pause
