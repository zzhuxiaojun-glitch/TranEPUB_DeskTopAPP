@echo off
chcp 65001 >nul
title TranEPUB Desktop
echo ================================================
echo   📖 TranEPUB Desktop - 图片转EPUB桌面应用
echo ================================================
echo.
python "%~dp0app.py" %*
if errorlevel 1 (
    echo.
    echo [提示] 如未安装 Python，请先安装 Python 3.10+
    echo        https://www.python.org/downloads/
    pause
)
