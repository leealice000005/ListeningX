@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  where python >nul 2>&1
  if %errorlevel%==0 (
    set "PY=python"
  ) else (
    echo 请先安装 Python 3.10 或更新版本：
    echo https://www.python.org/downloads/
    echo 安装时勾选 Add python.exe to PATH，然后重新双击本文件。
    pause
    exit /b 1
  )
)

echo ListeningX 正在启动。浏览器若暂时打不开，等两秒再刷新。
start "" cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8765/"
%PY% -m ab_trainer
if errorlevel 1 pause
