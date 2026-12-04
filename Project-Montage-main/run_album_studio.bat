@echo off
REM Double-click launcher for Album Studio. First run: installs everything automatically
REM (Python packages, llama.cpp, the lightweight AI models). Later runs just start the app and
REM resume your last project. Add --fresh to the python line below to start from a blank project.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call "Install_AlbumStudio.bat"
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" install.py --check >nul 2>nul
if errorlevel 1 ".venv\Scripts\python.exe" install.py
".venv\Scripts\python.exe" "src\app.py" --db "cache\project_full.db" --exports "exports" --spreads "exports\spreads.json" --crops "exports\crops.json" --rendered-dir "exports\rendered_spreads" --out-pdf "exports\album.pdf"
pause
