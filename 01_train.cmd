@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python train.py train
) else (
    py -3 train.py train
)
pause
