@echo off
chcp 65001 >con
cls
title TranEPUB Desktop v1.0
cd /d "%~dp0"

if exist "python\python.exe" (
    set "PYTHON=python\python.exe"
    goto :run
)

for /f "delims=" %%i in ('where py 2^>con') do (
    set "PYTHON=py"
    goto :run
)

for /f "delims=" %%i in ('where python 2^>con') do (
    set "PYTHON=python"
    goto :run
)

echo  Python not found! Run setup_python.bat or install Python 3.10+
pause
exit /b 1

:run
"%PYTHON%" app_gui.py %*

if errorlevel 1 (
    echo.
    echo  If you see "No module named tkinter", your Python may not include tkinter.
    echo  Falling back to Web UI mode...
    echo.
    "%PYTHON%" app.py %*
)

pause
