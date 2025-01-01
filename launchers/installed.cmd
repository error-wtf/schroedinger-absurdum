@echo off
if not defined SCHROEDINGER_DATA_DIR set "SCHROEDINGER_DATA_DIR=%LOCALAPPDATA%\SchroedingerData"
if "%~1"=="" goto gui
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "%~dp0..\engine.py" %*
exit /b %errorlevel%
:python
python -X utf8 "%~dp0..\engine.py" %*
exit /b %errorlevel%
:gui
call "%~f0" gui
exit /b %errorlevel%
