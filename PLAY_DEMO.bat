@echo off
REM Boss cycles all four modes on a timer - good first look, no fighting needed.
title CounterShift - mode demo
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\run_game.py --bot-demo %*
) else (
    python scripts\run_game.py --bot-demo %*
)

if errorlevel 1 (
    echo.
    echo Something went wrong - run:  python scripts\doctor.py
    pause
)
