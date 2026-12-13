# Positions with sides (Scout's request of 11 December 2026,
# scout/2026-12-11-3.md): samples 60,000 middle-game positions (18 to 25
# pieces; from ply 16 on, not in check, spread evenly) from the calibration
# games main played since 27 November (the 1.2.0 engine), each with the
# game's result, the colour Trinity played, the opponent and the game,
# writes them to sprt\coder2\results\calibration-sides.txt and commits that
# file to main as tools/net/data/calibration-sides.txt (about 5 MB).
# The held-out file (heldout-positions.txt) is not touched.
#
# Since 13 December 2026 (Ayman's decision of that day: "weaker when ahead"
# stays open at slow clocks) the same run also publishes the complete games
# main played at a clock that counts moves to a control (40 moves in 300
# seconds), as tools/net/data/calibration-slow-games.pgn: fifty-move draws
# and stretches of an unchanging score cannot be counted from sampled
# positions. Every game there carries the name of its game file in a
# "Source" tag. A file that has not changed is not published again.
#
# Game files are read from C:\Trinity\sprt\results and from the runner's
# own folder C:\TrinityRunner\repo\sprt\results (read only; stopped runs
# in its "incomplete" folder are left out, and so is a file still being
# written by a running calibration).
# A minute or two. Double-click tools\net\Export-Sides.bat.
#
# Writes only inside sprt\coder2 and the two repository files. Deletes nothing.

param(
    [string]$Branch = "net-quantcheck",   # branch holding the `netloss` engine command
    [int]$Positions = 60000,
    [string]$Pieces = "18-25",
    [string]$Ref = "main",                # whose calibration games
    [string]$Since = "2026-11-27",        # first day (the file names start with the date)
    [string]$RunnerResults = "C:\TrinityRunner\repo\sprt\results",
    [switch]$NoPublish                    # write the files only (for testing)
)

. (Join-Path $PSScriptRoot "net-common.ps1")

# Publishes $File as $RepoPath on main unless main already holds exactly
# that content. Returns the new commit, or $null when nothing changed.
function Publish-IfChanged([string]$RepoPath, [string]$File, [string]$Message) {
    Invoke-Native git @("-C", $script:Root, "fetch", "origin", "main")
    $new = Get-NativeOutput git @("-C", $script:Root, "hash-object", $File)
    $prev = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $old = (& git -C $script:Root rev-parse --verify --quiet "origin/main:$RepoPath" 2>$null) -join ""
    } finally {
        $ErrorActionPreference = $prev
    }
    if ($old -and ($old.Trim() -eq $new)) { return $null }
    return (Publish-FileToBranch "main" $RepoPath $File $Message)
}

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

    # The complete games at a clock that counts moves to a control.
    Write-Step "Collecting the complete slow-clock games"
    $slowFile = Join-Path (Get-OutDir "results") "calibration-slow-games.pgn"
    $parts = New-Object System.Text.StringBuilder
    $slowFiles = 0
    $slowGames = 0
    foreach ($path in $pgns) {
        $text = [IO.File]::ReadAllText($path)
        $clock = [regex]::Match($text, '\[TimeControl "([^"]*)"\]')
        if (-not $clock.Success -or $clock.Groups[1].Value -notlike "*/*") { continue }
        $name = [IO.Path]::GetFileName($path)
        $games = [regex]::Matches($text, '(?m)^\[Event ').Count
        if ($games -eq 0) { continue }
        $tagged = [regex]::Replace($text, '(?m)^(\[Event [^\r\n]*\])(\r?\n)', ('$1$2[Source "' + $name.Replace('$', '$$') + '"]$2'))
        [void]$parts.Append($tagged.TrimEnd())
        [void]$parts.Append("`n`n")
        $slowFiles++
        $slowGames += $games
    }
    if ($slowGames -gt 0) {
        [IO.File]::WriteAllText($slowFile, $parts.ToString(), (New-Object System.Text.UTF8Encoding($false)))
    }
    $slowMB = if ($slowGames -gt 0) { [Math]::Round((Get-Item -LiteralPath $slowFile).Length / 1MB, 1) } else { 0 }
    Write-Host "Slow-clock games: $slowGames in $slowFiles game files ($slowMB MB)"

    if ($NoPublish) {
        Write-Good "Done (not published): $lines positions ($sizeMB MB) in $file; $slowGames slow-clock games in $slowFile"
        exit 0
    }
    $stamp = Get-Date -Format "yyyy-MM-dd"
    $commit = Publish-IfChanged "tools/net/data/calibration-sides.txt" $file `
        "Positions with sides: $lines from $Ref's calibration games from $Since to $stamp ($Pieces pieces), with result, Trinity's colour, opponent and game (Scout's measurement)"
    $sidesNote = if ($commit) { "committed to main (commit $($commit.Substring(0, 10)))" } else { "unchanged since the last run, not published again" }
    $slowNote = "none found"
    if ($slowGames -gt 0) {
        $slowCommit = Publish-IfChanged "tools/net/data/calibration-slow-games.pgn" $slowFile `
            "Slow-clock games: $slowGames complete games of $Ref from $slowFiles game files, $Since to $stamp (Scout's slow-clock count)"
        $slowNote = if ($slowCommit) { "$slowGames games ($slowMB MB) committed to main (commit $($slowCommit.Substring(0, 10)))" } else { "$slowGames games, unchanged since the last run, not published again" }
    }
    Write-Host ""
    Write-Good "Done: $lines positions ($sizeMB MB), tools/net/data/calibration-sides.txt: $sidesNote."
    Write-Good "Done: slow-clock games, tools/net/data/calibration-slow-games.pgn: $slowNote."
    Write-Good "Nothing else to do: Scout reads both from there."
} catch {
    Write-UnexpectedError $_
    exit 1
}
