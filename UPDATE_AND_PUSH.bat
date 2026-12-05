@echo off
setlocal
title CounterShift - update and push
color 0F

REM ===========================================================================
REM  1. Download this file, leave it in your Downloads folder.
REM  2. Double-click it. That's it.
REM
REM  It finds CounterShift-latest.zip in Downloads, replaces the old files in the
REM  project folder, checks the files are really new, then commits and pushes.
REM ===========================================================================

set "PROJECT=D:\BSCS-SEMESTER-03\AI\project\CounterShift"
set "ZIP=%USERPROFILE%\Downloads\CounterShift-latest.zip"

echo.
echo ==============================================================
echo    CounterShift - update and push
echo ==============================================================
echo.

if not exist "%PROJECT%\pyproject.toml" (
    echo   PROBLEM: cannot find the project folder.
    echo.
    echo   I looked in:
    echo       %PROJECT%
    echo.
    echo   If your folder is somewhere else, right-click this file,
    echo   choose Edit, and change the line that starts with "set PROJECT="
    echo.
    pause
    exit /b 1
)
echo   project folder found.

if not exist "%ZIP%" (
    echo.
    echo   PROBLEM: cannot find the zip.
    echo.
    echo   I looked for:
    echo       %ZIP%
    echo.
    echo   Download CounterShift-latest.zip from the chat first, and make
    echo   sure it lands in your Downloads folder. Do NOT unzip it.
    echo.
    pause
    exit /b 1
)
echo   zip found.

cd /d "%PROJECT%"

echo.
echo   [1 of 4]  replacing old files...
python -c "import zipfile,os,sys; z=zipfile.ZipFile(r'%ZIP%'); [os.remove(n) for n in z.namelist() if os.path.isfile(n) and n not in ('.gitignore','.gitattributes')]; print('          cleared', len(z.namelist()), 'files')"
python -m zipfile -e "%ZIP%" .
if errorlevel 1 (
    echo   PROBLEM: could not unzip. Nothing was changed.
    pause
    exit /b 1
)
echo           done.

echo.
echo   [2 of 4]  checking the files are the new ones...
python scripts\verify_build.py
if errorlevel 1 (
    echo.
    echo   PROBLEM: files are still old. Nothing was sent to GitHub.
    echo   Send this screen to Simra.
    echo.
    pause
    exit /b 1
)

echo.
echo   [3 of 4]  saving the changes...
git add -A
git commit -m "feat: playtest fixes - aim assist, mode cycling, difficulty presets, new HUD" >nul 2>&1
echo           saved.

echo.
echo   [4 of 4]  sending to GitHub...
git push origin main
if errorlevel 1 (
    echo.
    echo   PROBLEM: GitHub rejected the push.
    echo   Run these two lines, then double-click this file again:
    echo.
    echo       cd /d "%PROJECT%"
    echo       git pull --rebase origin main
    echo.
    pause
    exit /b 1
)

echo.
echo ==============================================================
echo    DONE - GitHub has the latest version.
echo ==============================================================
echo.
echo    Look here to confirm:
echo    https://github.com/simra-imran-1/CounterShift/commits/main/
echo.
echo    You can close this window.
echo.
pause
