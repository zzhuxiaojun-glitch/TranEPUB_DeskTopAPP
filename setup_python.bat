@echo off
chcp 65001 >nul
title TranEPUB - 安装内置Python

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║   📦 下载并安装内置 Python               ║
echo  ║   安装后无需系统安装Python即可使用        ║
echo  ╚══════════════════════════════════════════╝
echo.

if exist "%~dp0python\python.exe" (
    echo  ✅ 内置 Python 已存在，无需重复安装
    echo.
    "%~dp0python\python.exe" --version
    echo.
    pause
    exit /b 0
)

set "PYVER=3.13.5"
set "PYURL=https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-embed-amd64.zip"
set "DEST=%~dp0python"
set "ZIPFILE=%TEMP%\python-embed.zip"

echo  [1/3] 下载 Python %PYVER% 嵌入式版本...
echo        %PYURL%
echo.

powershell -Command "& { $ProgressPreference='SilentlyContinue'; Invoke-WebRequest -Uri '%PYURL%' -OutFile '%ZIPFILE%' }"

if not exist "%ZIPFILE%" (
    echo  ❌ 下载失败！请检查网络连接
    echo.
    echo  手动下载地址: %PYURL%
    echo  下载后解压到 %DEST% 文件夹
    pause
    exit /b 1
)

echo  [2/3] 解压到 %DEST% ...

mkdir "%DEST%" 2>nul
powershell -Command "& { Expand-Archive -Path '%ZIPFILE%' -DestinationPath '%DEST%' -Force }"

del "%ZIPFILE%" 2>nul

:: Enable import from local directory (modify python313._pth)
echo  [3/3] 配置 Python 路径...
for %%f in ("%DEST%\python*._pth") do (
    echo.>> "%%f"
    echo import site>> "%%f"
    echo ..>> "%%f"
)

echo.
echo  ════════════════════════════════════════════
echo  ✅ 安装完成！
echo.
"%DEST%\python.exe" --version
echo.
echo  现在可以双击 TranEPUB.bat 启动了
echo  ════════════════════════════════════════════
echo.
pause
