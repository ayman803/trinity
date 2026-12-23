@echo off
rem Saves your own copies of the five rated engines' programs in your PRIVATE
rem GitHub repository trinity-opponents, for the pool test on GitHub's machines.
rem Create that repository first (private). See Claude's steps of 23 December 2026.
rem Use the full path: on some PCs the PowerShell folder is missing from PATH.
rem Bring this folder up to date first, so the newest scripts run.
git -C "%~dp0." pull --ff-only --quiet
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=pwsh.exe"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0measure\Upload-Opponents.ps1" %*
echo.
pause
