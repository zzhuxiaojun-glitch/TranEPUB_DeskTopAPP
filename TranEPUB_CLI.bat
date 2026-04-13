@echo off
chcp 65001 >nul
title TranEPUB CLI

:: Find Python
if exist "%~dp0python\python.exe" (
    set "PYTHON=%~dp0python\python.exe"
) else (
    where py >nul 2>&1
    if %errorlevel%==0 ( set "PYTHON=py" ) else ( set "PYTHON=python" )
)

if "%~1"=="" (
    echo.
    echo  TranEPUB CLI - 命令行模式
    echo  ─────────────────────────────────────
    echo.
    echo  用法:
    echo    TranEPUB_CLI.bat "图片文件夹路径"
    echo    TranEPUB_CLI.bat "图片文件夹路径" --batch
    echo    TranEPUB_CLI.bat "压缩包.zip"
    echo.
    echo  参数:
    echo    -o, --output DIR    输出目录（默认同目录）
    echo    -a, --author NAME   作者名
    echo    -d, --dir rtl^|ltr   翻页方向（默认rtl）
    echo    -b, --batch         批量：每个子文件夹→一个EPUB
    echo.
    echo  示例:
    echo    TranEPUB_CLI.bat "C:\manga\作品A"
    echo    TranEPUB_CLI.bat "C:\manga\合集" --batch --author "作者"
    echo    TranEPUB_CLI.bat "C:\manga\作品.zip" -o "C:\output"
    echo.
    pause
    exit /b 0
)

%PYTHON% "%~dp0app.py" --cli %*
