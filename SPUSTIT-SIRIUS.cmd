@echo off
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
if exist ".venv\Scripts\python.exe" goto venv
if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" goto existing
where python >nul 2>nul
if not errorlevel 1 goto fallback
where py >nul 2>nul
if errorlevel 1 goto fallback
py -3 -B -X utf8 launch_sirius.py %*
goto finish
:venv
".venv\Scripts\python.exe" -B -X utf8 launch_sirius.py %*
goto finish
:existing
"%LOCALAPPDATA%\Programs\Python\Python310\python.exe" -B -X utf8 launch_sirius.py %*
goto finish
:fallback
python -B -X utf8 launch_sirius.py %*
:finish
if errorlevel 1 pause
