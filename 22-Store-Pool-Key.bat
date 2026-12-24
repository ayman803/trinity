@echo off
rem Gives the pool test on GitHub's machines READ-ONLY access to your PRIVATE
rem repository trinity-opponents, with a key made on this PC. No browser.
rem (The advisor's note of 23 December 2026: the "Add secret" page on GitHub
rem kept failing.) What it does is written at the top of
rem measure\store_pool_key.py and is shown again before anything changes.
rem Bring this folder up to date first, so the newest tool runs.
git -C "%~dp0." pull --ff-only --quiet

rem Find a Python that really runs (the Windows Store's placeholder does not).
set "PYEXE="
set "PYARG="
python -c "import sys" >nul 2>nul && set "PYEXE=python"
if not defined PYEXE py -3 -c "import sys" >nul 2>nul && set "PYEXE=py" && set "PYARG=-3"
if not defined PYEXE if exist "%USERPROFILE%\anaconda3\python.exe" set "PYEXE=%USERPROFILE%\anaconda3\python.exe"
if not defined PYEXE if exist "%USERPROFILE%\miniconda3\python.exe" set "PYEXE=%USERPROFILE%\miniconda3\python.exe"
if not defined PYEXE if exist "%ProgramData%\anaconda3\python.exe" set "PYEXE=%ProgramData%\anaconda3\python.exe"
if not defined PYEXE if exist "%ProgramData%\miniconda3\python.exe" set "PYEXE=%ProgramData%\miniconda3\python.exe"
if not defined PYEXE (
    echo PROBLEM: Python was not found on this PC. Nothing was changed.
    echo Send this window to Claude as a screenshot.
    echo.
    pause
    exit /b 1
)
"%PYEXE%" %PYARG% "%~dp0measure\store_pool_key.py" %*
echo.
pause
