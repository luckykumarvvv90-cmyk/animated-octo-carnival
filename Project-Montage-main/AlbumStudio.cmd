@echo off
REM Launcher used by the Desktop / Start Menu shortcut. Starts Album Studio; if the one-time
REM downloads are missing or were interrupted it finishes them first (no manual steps).
cd /d "%~dp0"
title Album Studio
if exist "python\python.exe" (set "PYBOOT=python\python.exe") else (set "PYBOOT=py -3")

if not exist ".venv\Scripts\python.exe" goto :setup
".venv\Scripts\python.exe" install.py --check >nul 2>nul
if errorlevel 1 goto :setup
goto :start

:setup
echo Finishing the one-time setup (downloads the AI tools)...
%PYBOOT% install.py
if errorlevel 1 (
  echo.
  echo Setup did not finish. Open Album Studio again to resume - finished downloads are kept.
  pause
  exit /b 1
)

:start
".venv\Scripts\python.exe" "src\app.py" --db "cache\project_full.db" --exports "exports" --spreads "exports\spreads.json" --crops "exports\crops.json" --rendered-dir "exports\rendered_spreads" --out-pdf "exports\album.pdf"
if errorlevel 1 pause
