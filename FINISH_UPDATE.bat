@echo off
setlocal enabledelayedexpansion
title CounterShift - finish update and push

REM ===========================================================================
REM  Put this file INSIDE the CounterShift folder and double-click it.
REM  It replaces the files, VERIFIES they are really new, then commits and pushes.
REM
REM  Run as:  FINISH_UPDATE.bat          normal
REM           FINISH_UPDATE.bat force    also overwrite files that refuse to update
REM ===========================================================================

cd /d "%~dp0"
set "FORCE=%~1"

echo.
echo ============================================================
echo  CounterShift update and push
echo ============================================================
echo  working folder: %CD%
echo.

if not exist "pyproject.toml" (
    echo  ERROR: pyproject.toml not found here.
    echo  This file must sit inside the CounterShift folder, next to pyproject.toml.
    echo  Move it to:  D:\BSCS-SEMESTER-03\AI\project\CounterShift\
    pause
    exit /b 1
)

set "ZIP=%USERPROFILE%\Downloads\CounterShift-latest.zip"
if not exist "%ZIP%" if exist "CounterShift-latest.zip" set "ZIP=%CD%\CounterShift-latest.zip"
if not exist "%ZIP%" (
    echo  ERROR: cannot find CounterShift-latest.zip in Downloads.
    echo  Put it there, then run this again. Nothing has been changed.
    pause
    exit /b 1
)
echo  using zip: %ZIP%
echo.

echo [1/5] replacing files from the zip...
if /i "%FORCE%"=="force" (
    echo       force mode: removing files that the zip will replace
    python -c "import zipfile,pathlib,os; z=zipfile.ZipFile(r'%ZIP%'); [os.remove(n) for n in z.namelist() if os.path.isfile(n) and n not in ('.gitignore','.gitattributes')]"
)
python -m zipfile -e "%ZIP%" .
if errorlevel 1 (
    echo  ERROR: extraction failed.
    pause
    exit /b 1
)
echo       done.

echo.
echo [2/5] verifying the files are genuinely the new versions...
python scripts\verify_build.py
if errorlevel 1 (
    echo.
    echo  STOPPED. The files are present but still the OLD versions.
    echo  Nothing has been committed or pushed, so GitHub is untouched.
    echo.
    echo  Run this instead:
    echo      FINISH_UPDATE.bat force
    pause
    exit /b 1
)

echo.
echo [3/5] committing...
git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo  ERROR: this folder is not a git repository.
    echo  Follow PUSH_TO_GITHUB.md first, then run this again.
    pause
    exit /b 1
)
git add -A
git commit -m "feat: playtest fixes - aim assist, mode cycling, difficulty presets, new HUD"
if errorlevel 1 echo       nothing new to commit (already up to date).

echo.
echo [4/5] pushing to GitHub...
git push origin main
if errorlevel 1 (
    echo.
    echo  Push failed. If it says "Updates were rejected", run:
    echo      git pull --rebase origin main
    echo  then run this file again.
    pause
    exit /b 1
)

echo.
echo [5/5] confirming GitHub matches this folder...
git fetch -q origin
git status -sb | findstr /c:"ahead" >nul
if not errorlevel 1 (
    echo  WARNING: local is still ahead of origin. Push may not have completed.
) else (
    echo       local and origin/main are in sync.
)

echo.
echo ============================================================
echo  DONE. GitHub now has the current build.
echo ============================================================
echo.
echo  Check in a browser:
echo      https://github.com/simra-imran-1/CounterShift/commits/main/
echo  Play it:
echo      python scripts\run_game.py -d medium
echo.
pause
