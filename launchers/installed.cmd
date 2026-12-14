@echo off
if not defined SCHROEDINGER_DATA_DIR set "SCHROEDINGER_DATA_DIR=%LOCALAPPDATA%\SchroedingerData"
if "%~1"=="" goto gui
if /I "%~1"=="gui" goto gui_args
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "%~dp0..\engine.py" %*
exit /b %errorlevel%
:python
python -X utf8 "%~dp0..\engine.py" %*
exit /b %errorlevel%
:gui
where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw -3 -X utf8 "%~dp0..\engine.py" gui
    exit /b 0
)
where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw -X utf8 "%~dp0..\engine.py" gui
    exit /b 0
)
call "%~f0" gui
exit /b %errorlevel%
:gui_args
where pyw >nul 2>nul
if not errorlevel 1 (
    start "" pyw -3 -X utf8 "%~dp0..\engine.py" %*
    exit /b 0
)
where pythonw >nul 2>nul
if not errorlevel 1 (
    start "" pythonw -X utf8 "%~dp0..\engine.py" %*
    exit /b 0
)
where py >nul 2>nul
if errorlevel 1 goto python
py -3 -X utf8 "%~dp0..\engine.py" %*
exit /b %errorlevel%
