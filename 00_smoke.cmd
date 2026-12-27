@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python train.py smoke
) else (
    py -3 train.py smoke
)
pause
