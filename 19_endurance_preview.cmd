@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 (
    py -3 -m phase21.release preview %*
) else (
    python -m phase21.release preview %*
)
if errorlevel 1 pause
