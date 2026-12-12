@echo off
rem Scout's measurement: writes 60,000 middle-game positions from main's calibration games (with result, Trinity's colour, opponent) into the repository. A minute or two.
rem Use the full path: on some PCs the PowerShell folder is missing from PATH.
rem Bring the Trinity folder up to date first, so the newest scripts run.
git -C "%~dp0..\.." pull --ff-only --quiet
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=pwsh.exe"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0exportsides.ps1" %*
echo.
pause
