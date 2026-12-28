@echo off
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONUTF8=1
python -c "import sys;sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 (
    py -3 -c "from phase24.status import request_pause;request_pause()" %*
) else (
    python -c "from phase24.status import request_pause;request_pause()" %*
)
if errorlevel 1 pause
