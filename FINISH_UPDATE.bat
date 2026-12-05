@echo off
setlocal
title CounterShift - finish update and push

REM ===========================================================================
REM  Put this file INSIDE the CounterShift folder and double-click it.
REM  It updates the files, checks them, then commits and pushes. Nothing else.
REM ===========================================================================

cd /d "%~dp0"

echo.
echo ============================================================
echo  CounterShift update and push
echo ============================================================
echo  working folder: %CD%
echo.

if not exist "pyproject.toml" (
    echo  ERROR: pyproject.toml not found here.
    echo.
    echo  You are in the wrong folder. This file must sit inside the
    echo  CounterShift folder, next to pyproject.toml and configs\.
    echo.
    echo  Move FINISH_UPDATE.bat into:
    echo      D:\BSCS-SEMESTER-03\AI\project\CounterShift\
    echo  and double-click it again.
    echo.
    pause
    exit /b 1
)

set "ZIP=%USERPROFILE%\Downloads\CounterShift-latest.zip"
if not exist "%ZIP%" (
    if exist "CounterShift-latest.zip" set "ZIP=%CD%\CounterShift-latest.zip"
)
if not exist "%ZIP%" (
    echo  NOTE: no CounterShift-latest.zip in Downloads.
    echo        Skipping the file update and just committing what is here.
    echo.
    goto verify
)

echo [1/4] updating files from the zip...
python -m zipfile -e "%ZIP%" .
if errorlevel 1 (
    echo  ERROR: could not extract the zip.
    pause
    exit /b 1
)
echo       done.

:verify
echo.
echo [2/4] checking for the new files...
set "MISSING="
if not exist "scripts\calibrate_difficulty.py" set "MISSING=scripts\calibrate_difficulty.py"
if not exist "PLAY.bat" set "MISSING=%MISSING% PLAY.bat"
if not exist "countershift\render\hud.py" set "MISSING=%MISSING% countershift\render\hud.py"

if not "%MISSING%"=="" (
    echo  STILL MISSING:%MISSING%
    echo.
    echo  The update did not land. Stop here and send this text to Simra
    echo  instead of pushing, so GitHub does not get a half-updated build.
    pause
    exit /b 1
)
echo       all present.

echo.
echo [3/4] committing...
git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo  ERROR: this folder is not a git repository.
    echo  Follow PUSH_TO_GITHUB.md first, then run this again.
    pause
    exit /b 1
)

git add -A
git commit -m "feat: playtest fixes - aim assist, mode cycling, difficulty presets, new HUD"
if errorlevel 1 (
    echo       nothing new to commit - files were already up to date.
)

echo.
echo [4/4] pushing to GitHub...
git push origin main
if errorlevel 1 (
    echo.
    echo  Push failed. If it says "Updates were rejected", run:
    echo      git pull --rebase origin main
    echo  then double-click this file again.
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  DONE. GitHub now has the latest build.
echo ============================================================
echo.
echo  Check it in a browser:
echo      https://github.com/simra-imran-1/CounterShift
echo.
echo  Play it:
echo      python scripts\run_game.py -d medium
echo.
pause
