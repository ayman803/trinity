# Positions with sides (Scout's request of 11 December 2026,
# scout/2026-12-11-3.md): samples 60,000 middle-game positions (18 to 25
# pieces; from ply 16 on, not in check, spread evenly) from the calibration
# games main played since 27 November (the 1.2.0 engine), each with the
# game's result, the colour Trinity played, the opponent and the game,
# writes them to sprt\coder2\results\calibration-sides.txt and commits that
# file to main as tools/net/data/calibration-sides.txt (about 5 MB).
# The held-out file (heldout-positions.txt) is not touched.
#
# Game files are read from C:\Trinity\sprt\results and from the runner's
# own folder C:\TrinityRunner\repo\sprt\results (read only; stopped runs
# in its "incomplete" folder are left out, and so is a file still being
# written by a running calibration).
# A minute or two. Double-click tools\net\Export-Sides.bat.
#
# Writes only inside sprt\coder2 and the one repository file. Deletes nothing.

param(
    [string]$Branch = "net-quantcheck",   # branch holding the `netloss` engine command
    [int]$Positions = 60000,
    [string]$Pieces = "18-25",
    [string]$Ref = "main",                # whose calibration games
    [string]$Since = "2026-11-27",        # first day (the file names start with the date)
    [string]$RunnerResults = "C:\TrinityRunner\repo\sprt\results",
    [switch]$NoPublish                    # write the file only (for testing)
)

. (Join-Path $PSScriptRoot "net-common.ps1")

try {
    Assert-Tools
    Invoke-Native git @("-C", $script:Root, "fetch", "--prune", "origin")
    $safeRef = $Ref -replace '[^A-Za-z0-9._-]', '_'
    $pattern = "*_calibration_${safeRef}_vs_*.pgn"
    $folders = @((Join-Path (Join-Path $script:Root "sprt") "results"), $RunnerResults)
    $found = @()
    foreach ($folder in $folders) {
        if (-not [IO.Directory]::Exists($folder)) {
            Write-Host "No folder $folder (skipped)."
            continue
        }
        $here = @(Find-Files $folder $pattern)
        Write-Host "$folder : $($here.Count) game files of $Ref"
        $found += $here
    }
    $recent = (Get-Date).AddMinutes(-10)
    $pgns = @()
    $seen = @{}
    foreach ($path in ($found | Sort-Object { [IO.Path]::GetFileName($_) })) {
        $name = [IO.Path]::GetFileName($path)
        if ($path -match '[\\/]incomplete[\\/]') { continue }
        if ($name.Length -lt 10 -or $name.Substring(0, 10) -lt $Since) { continue }
        if ($seen.ContainsKey($name)) { continue }
        if ((Get-Item -LiteralPath $path).LastWriteTime -gt $recent) {
            Write-Host "Left out (written in the last 10 minutes, a calibration may be running): $name"
            continue
        }
        $seen[$name] = $true
        $pgns += $path
    }
    if ($pgns.Count -eq 0) { Stop-WithMessage "No calibration game files of $Ref since $Since were found." }
    Write-Host "Game files used: $($pgns.Count) (of $Ref, since $Since)"
    $exe = Build-NetEngine $Branch
    $file = Join-Path (Get-OutDir "results") "calibration-sides.txt"
    Write-Step "Sampling $Positions positions with $Pieces pieces"
    $inputs = @($pgns | ForEach-Object { "--games=$_" })
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $output = & $exe (@("netloss", "$Positions", "--sides=$file", "--pieces=$Pieces") + $inputs) 2>&1
    $code = $LASTEXITCODE
    $ErrorActionPreference = $old
    if ($code -ne 0) { Stop-WithMessage "export failed: $($output -join "`n")" }
    $output | ForEach-Object { Write-Host $_ }
    $lines = @(Get-Content -LiteralPath $file | Where-Object { $_ -notlike "#*" }).Count
    $sizeMB = [Math]::Round((Get-Item -LiteralPath $file).Length / 1MB, 1)
    if ($lines -lt 1000) { Stop-WithMessage "Only $lines positions were written; not published." }
    if ($NoPublish) {
        Write-Good "Done (not published): $lines positions ($sizeMB MB) in $file"
        exit 0
    }
    $stamp = Get-Date -Format "yyyy-MM-dd"
    $commit = Publish-FileToBranch "main" "tools/net/data/calibration-sides.txt" $file `
        "Positions with sides: $lines from $Ref's calibration games from $Since to $stamp ($Pieces pieces), with result, Trinity's colour, opponent and game (Scout's measurement)"
    Write-Host ""
    Write-Good "Done: $lines positions ($sizeMB MB) committed to main as tools/net/data/calibration-sides.txt (commit $($commit.Substring(0, 10))). Nothing else to do: Scout reads it from there."
} catch {
    Write-UnexpectedError $_
    exit 1
}
