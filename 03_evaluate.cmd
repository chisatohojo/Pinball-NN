@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python train.py evaluate
) else (
    py -3 train.py evaluate
)
pause
