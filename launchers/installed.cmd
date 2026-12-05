@echo off
if not defined SCHROEDINGER_DATA_DIR set "SCHROEDINGER_DATA_DIR=%LOCALAPPDATA%\SchroedingerData"
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "%~dp0..\engine.py" gui
exit /b %errorlevel%
:python
python -X utf8 "%~dp0..\engine.py" gui
exit /b %errorlevel%
