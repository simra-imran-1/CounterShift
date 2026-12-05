@echo off
REM Double-click this to play. Works with or without a .venv in this folder.
title CounterShift
cd /d "%~dp0"

REM Any arguments are passed through, for example:
REM     PLAY.bat --easy       (450 HP boss, 160 HP you)
REM     PLAY.bat --hard       (900 HP boss, 100 HP you)
REM     PLAY.bat --boss-hp 500
REM     PLAY.bat --bot-demo   (boss cycles all four modes)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\run_game.py %*
) else (
    python scripts\run_game.py %*
)

if errorlevel 1 (
    echo.
    echo ---------------------------------------------------------------
    echo The game exited with an error. The message above says why.
    echo Run this for a full diagnosis:  python scripts\doctor.py
    echo ---------------------------------------------------------------
    pause
)
