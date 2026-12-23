# Shared helpers for Trinity's Windows scripts.
# Written for Windows PowerShell 5.1 (built into Windows 10); also runs on
# PowerShell 7 on Linux, which is how these scripts are tested.

$ErrorActionPreference = "Stop"
$script:OnWindows = ($env:OS -eq "Windows_NT")
# Note: PowerShell variable names ignore case, so never name another
# script-level variable $exesuffix / $root / $work.
$script:ExeSuffix = if ($script:OnWindows) { ".exe" } else { "" }
$script:Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
# How results name this machine: its processor, not its Windows name
# (results are public).
function Get-MachineLabel {
    try {
        $cpu = (Get-CimInstance Win32_Processor -ErrorAction Stop | Select-Object -First 1).Name
        if ($cpu) { return ($cpu -replace '\s+', ' ').Trim() }
    } catch { }
    if (Test-Path -LiteralPath "/proc/cpuinfo") {
        $line = Get-Content -LiteralPath "/proc/cpuinfo" | Where-Object { $_ -match '^model name' } | Select-Object -First 1
        if ($line) { return (($line -split ':', 2)[1] -replace '\s+', ' ').Trim() }
    }
    return "unknown processor"
}
$script:Work = Join-Path $script:Root "sprt"   # all downloads and builds live here (ignored by git)

# Pinned downloads (update deliberately).
$script:FastchessVersion = "v1.8.2-alpha"
$script:FastchessUrl = "https://github.com/Disservin/fastchess/releases/download/$($script:FastchessVersion)/fastchess-windows-x86-64.zip"
$script:BookName = "UHO_Lichess_4852_v1.epd"
$script:BulletRev = "c004ebf04025edf91c6ccac47e72d561062a46b5"

# Older Windows PowerShell defaults to TLS 1.0, which GitHub refuses.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12 } catch { }

# Tools installed by rustup live here; make sure this session can find them
# even if the window was opened before Rust was installed.
$cargoBin = Join-Path $HOME ".cargo/bin"
if ((Test-Path $cargoBin) -and -not (($env:PATH -split [IO.Path]::PathSeparator) -contains $cargoBin)) {
    $env:PATH = $cargoBin + [IO.Path]::PathSeparator + $env:PATH
}

function Write-Step([string]$Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Write-Good([string]$Text) { Write-Host $Text -ForegroundColor Green }
function Write-Warn([string]$Text) { Write-Host $Text -ForegroundColor Yellow }

function Stop-WithMessage([string]$Text) {
    Write-Host ""
    Write-Host "PROBLEM: $Text" -ForegroundColor Red
    throw "stopped"
}

# Run a program (git, cargo, ...) and stop if it fails. Native programs
# write progress to stderr, which must not be treated as an error.
function Invoke-Native {
    param([Parameter(Mandatory)][string]$Program, [string[]]$Arguments = @())
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        # Out-Host: show the output, but never return it as a function result.
        & $Program @Arguments | Out-Host
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
    if ($code -ne 0) {
        Stop-WithMessage "'$Program $($Arguments -join ' ')' failed (exit code $code)."
    }
}

# Same, but return the program's output as text.
function Get-NativeOutput {
    param([Parameter(Mandatory)][string]$Program, [string[]]$Arguments = @())
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & $Program @Arguments 2>$null
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
    if ($code -ne 0) {
        Stop-WithMessage "'$Program $($Arguments -join ' ')' failed (exit code $code)."
    }
    return ($out -join "`n").Trim()
}

# Report an unexpected error with enough detail to find its cause.
function Write-UnexpectedError($ErrorRecord) {
    if ($ErrorRecord.Exception.Message -eq "stopped") { return }
    Write-Host "Unexpected error: $($ErrorRecord.Exception.Message)" -ForegroundColor Red
    Write-Host "Where: $($ErrorRecord.InvocationInfo.PositionMessage)" -ForegroundColor Red
    Write-Host "Trace: $($ErrorRecord.ScriptStackTrace)" -ForegroundColor DarkGray
    Write-Host "Please send a screenshot of this window to Claude." -ForegroundColor Yellow
}

# How many games / worker threads to run at once on this machine.
# The main 20-thread desktop uses 14 (leaves room for normal use); smaller
# machines such as laptops use one less than their number of physical cores,
# so engines never fight over a core (which would cause losses on time).
function Get-DefaultConcurrency {
    $logical = [Environment]::ProcessorCount
    if ($logical -ge 20) { return 14 }
    $physical = $null
    try {
        $physical = (Get-CimInstance Win32_Processor -ErrorAction Stop | Measure-Object -Property NumberOfCores -Sum).Sum
    } catch { }
    if (-not $physical) { $physical = [Math]::Max(1, [int]($logical / 2)) }
    return [Math]::Max(1, $physical - 1)
}

function Test-Command([string]$Name) {
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Assert-Tools {
    if (-not (Test-Command "git")) { Stop-WithMessage "Git is not installed. See GUIDE.md, step 1." }
    if (-not (Test-Command "cargo")) { Stop-WithMessage "Rust is not installed. Double-click 1-Setup.bat first." }
    if ($script:Root -match "\s") {
        Stop-WithMessage "The Trinity folder path contains a space ($($script:Root)). Please move it to a path without spaces, e.g. C:\Trinity."
    }
}

function Save-Download([string]$Url, [string]$Path) {
    Write-Host "Downloading $Url"
    $old = $ProgressPreference
    $ProgressPreference = "SilentlyContinue"   # the progress bar makes downloads very slow in PS 5.1
    try {
        Invoke-WebRequest -Uri $Url -OutFile $Path -UseBasicParsing
    } finally {
        $ProgressPreference = $old
    }
}

# ---------------------------------------------------------------------------
# Keeping the PC awake.
#
# Two layers, both using Windows' standard SetThreadExecutionState call:
#  1. This window's own thread tells Windows "the system is required"
#     (ES_CONTINUOUS | ES_SYSTEM_REQUIRED) for as long as the job runs.
#  2. A background thread repeats a one-off "system is busy" signal every
#     30 seconds, which resets the idle-sleep countdown.
# (The engine itself also does (1) while generating data.)
# Nothing is changed permanently: when the job ends, or the window is
# closed, Windows automatically drops these requests and its normal sleep
# timer applies again. The screen may still turn off.
#
# This prevents *sleep*. It cannot stop a Windows Update restart, so we warn
# when an update restart is already pending.
# ---------------------------------------------------------------------------
$script:ES_CONTINUOUS = [uint32]"0x80000000"
$script:ES_SYSTEM_REQUIRED = [uint32]1
if ($script:OnWindows) {
    Add-Type -Namespace TrinityPower -Name Native -MemberDefinition @"
[System.Runtime.InteropServices.DllImport("kernel32.dll")]
public static extern uint SetThreadExecutionState(uint esFlags);
"@
}

function Test-RestartPending {
    if (-not $script:OnWindows) { return $false }
    return (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired") -or
        (Test-Path "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending")
}

function Start-KeepAwake {
    if (-not $script:OnWindows) { return $null }
    if (Test-RestartPending) {
        Write-Warn "WARNING: Windows has installed updates and is waiting to restart."
        Write-Warn "It may restart the PC during this job. To be safe: close this window, restart"
        Write-Warn "the PC, then start again. (Or pause updates: Settings > Update & Security.)"
        $answer = Read-Host "Type C and press Enter to continue anyway, or just press Enter to stop"
        if ($answer -ne "C" -and $answer -ne "c") { throw "stopped" }
    }
    $prev = [TrinityPower.Native]::SetThreadExecutionState($script:ES_CONTINUOUS -bor $script:ES_SYSTEM_REQUIRED)
    if ($prev -eq 0) { Write-Warn "Windows refused the keep-awake request; the PC might sleep." }

    $log = Join-Path $script:Work "keep-awake-error.txt"
    $ps = [PowerShell]::Create()
    [void]$ps.AddScript({
        param($LogFile)
        try {
            while ($true) {
                [void][TrinityPower.Native]::SetThreadExecutionState([uint32]1)
                Start-Sleep -Seconds 30
            }
        } catch {
            Set-Content -Path $LogFile -Value $_.Exception.Message
        }
    }).AddArgument($log)
    [void]$ps.BeginInvoke()
    Write-Host "(Sleep is blocked while this runs; normal sleep resumes automatically when finished.)" -ForegroundColor DarkGray
    return $ps
}

function Stop-KeepAwake($Handle) {
    if ($null -ne $Handle) {
        try { $Handle.Stop(); $Handle.Dispose() } catch { }
        try { [void][TrinityPower.Native]::SetThreadExecutionState($script:ES_CONTINUOUS) } catch { }
        Write-Host "(Normal sleep settings are active again.)" -ForegroundColor DarkGray
    }
}

# ---------------------------------------------------------------------------
# Building the engine.
# ---------------------------------------------------------------------------

# Build Trinity from a git ref (branch or commit) into sprt\engines and
# return the path of the executable. Builds are cached by commit. $Cpu is
# the processor level to build for: "native" (this PC, fastest) or, for
# example, "x86-64-v2" (the release build for older processors).
function Build-Trinity {
    param([Parameter(Mandatory)][string]$Ref, [string]$Cpu = "native", [string]$Features = "")
    $sha = Get-NativeOutput git @("-C", $script:Root, "rev-parse", "--short=10", $Ref)
    $safe = ($Ref -replace "^origin/", "") -replace "[^A-Za-z0-9._-]", "_"
    $engines = Join-Path $script:Work "engines"
    New-Item -ItemType Directory -Force -Path $engines | Out-Null
    $cpuTag = if ($Cpu -eq "native") { "" } else { "-$Cpu" }
    if ($Features) { $cpuTag += "-$Features" }   # for example "tune": search settings as UCI options
    $enginePath = Join-Path $engines "trinity-$safe-$sha$cpuTag$($script:ExeSuffix)"
    if (Test-Path $enginePath) {
        Write-Host "Using cached build of $Ref ($sha)."
        return $enginePath
    }
    Write-Step "Building $Ref ($sha$(if ($cpuTag) { ", for $Cpu" }))"
    $tree = Join-Path $script:Work "build-$safe"
    if (Test-Path $tree) {
        Invoke-Native git @("-C", $script:Root, "worktree", "remove", "--force", $tree)
    }
    Invoke-Native git @("-C", $script:Root, "worktree", "prune")
    Invoke-Native git @("-C", $script:Root, "worktree", "add", "--detach", $tree, $sha)
    try {
        $oldFlags = $env:RUSTFLAGS
        $env:RUSTFLAGS = "-C target-cpu=$Cpu"
        $featureArgs = if ($Features) { @("--features", $Features) } else { @() }
        Invoke-Native cargo (@("build", "--release", "--manifest-path", (Join-Path $tree "Cargo.toml"),
            "--target-dir", (Join-Path $script:Work "target")) + $featureArgs)
    } finally {
        $env:RUSTFLAGS = $oldFlags
    }
    $built = Join-Path (Join-Path (Join-Path $script:Work "target") "release") "trinity$($script:ExeSuffix)"
    Copy-Item $built $enginePath -Force
    Invoke-Native git @("-C", $script:Root, "worktree", "remove", "--force", $tree)
    return $enginePath
}

# Run `bench` and return the node count (the build's "fingerprint").
function Get-BenchNodes([string]$ExePath) {
    $out = Get-NativeOutput $ExePath @("bench")
    if ($out -match "(\d+) nodes (\d+) nps") { return $Matches[1] }
    Stop-WithMessage "bench failed for $ExePath : $out"
}

# ---------------------------------------------------------------------------
# Downloads used for testing.
# ---------------------------------------------------------------------------
# Find files by name below a folder.
function Find-Files([string]$Dir, [string]$Pattern) {
    if (-not [IO.Directory]::Exists($Dir)) { return @() }
    try {
        return [IO.Directory]::GetFiles($Dir, $Pattern, [IO.SearchOption]::AllDirectories)
    } catch {
        Stop-WithMessage "Could not search the folder '$Dir': $($_.Exception.Message)"
    }
}

function Find-File([string]$Dir, [string]$Name) {
    $all = @(Find-Files $Dir $Name)
    if ($all.Count -gt 0) { return $all[0] }
    return $null
}

function Get-Fastchess {
    $dir = Join-Path $script:Work "tools"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    # The places the release zip unpacks to.
    $candidates = @(
        (Join-Path (Join-Path $dir "fastchess-windows-x86-64") "fastchess$($script:ExeSuffix)"),
        (Join-Path $dir "fastchess$($script:ExeSuffix)")
    )
    foreach ($c in $candidates) { if (Test-Path -LiteralPath $c) { return $c } }
    if (-not $script:OnWindows) { Stop-WithMessage "Put a fastchess binary in $dir (automatic download is Windows-only)." }
    Write-Step "Downloading fastchess (the program that runs test matches)"
    $zip = Join-Path $dir "fastchess.zip"
    Save-Download $script:FastchessUrl $zip
    Expand-Archive -Path $zip -DestinationPath $dir -Force
    Remove-Item $zip
    foreach ($c in $candidates) { if (Test-Path -LiteralPath $c) { return $c } }
    Stop-WithMessage "fastchess.exe not found after download (looked in $($candidates -join ', '))."
}

# Books come from the official Stockfish book collection.
function Get-OpeningBook([string]$BookFile = $script:BookName) {
    $dir = Join-Path $script:Work "books"
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    $book = Join-Path $dir $BookFile
    if (Test-Path $book) { return $book }
    Write-Step "Downloading the opening book $BookFile"
    $zip = "$book.zip"
    Save-Download "https://github.com/official-stockfish/books/raw/master/$BookFile.zip" $zip
    Expand-Archive -Path $zip -DestinationPath $dir -Force
    Remove-Item $zip
    if (-not (Test-Path $book)) { Stop-WithMessage "Opening book not found after download." }
    return $book
}

# Bring the local copy of the repository up to date with GitHub.
# Author of the network commits the scripts publish (GitHub's private
# address for the owner's account, never a personal e-mail address).
$script:CommitIdentity = @("-c", "user.name=ayman803", "-c", "user.email=7761579+ayman803@users.noreply.github.com")

function Update-Repository {
    # Under the PC job runner the code is pinned to an approved commit.
    if ($env:TRINITY_NO_UPDATE) { return }
    Write-Step "Getting the latest code from GitHub"
    Invoke-Native git @("-C", $script:Root, "fetch", "--prune", "origin")
    $branch = Get-NativeOutput git @("-C", $script:Root, "rev-parse", "--abbrev-ref", "HEAD")
    $dirty = Get-NativeOutput git @("-C", $script:Root, "status", "--porcelain", "--untracked-files=no")
    if ($branch -eq "main" -and -not $dirty) {
        Invoke-Native git @("-C", $script:Root, "merge", "--ff-only", "origin/main")
    } else {
        Write-Warn "Your folder is not a clean copy of 'main', so it was not updated (tests still use GitHub's latest code)."
    }
}

# ---------------------------------------------------------------------------
# Housekeeping: free disk space and remove leftovers at the start of a run.
# ---------------------------------------------------------------------------
$script:MinFreeGB = 120

function Show-DiskSpace {
    $drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot($script:Root))
    $freeGB = [Math]::Round($drive.AvailableFreeSpace / 1GB)
    Write-Host "Free disk space on $($drive.Name): $freeGB GB"
    if ($freeGB -lt $script:MinFreeGB) {
        Write-Warn "WARNING: less than $($script:MinFreeGB) GB free. Training data needs 32 GB per billion positions plus about 52 GB while it is shuffled (the 4-billion big network: about 180 GB)."
        Write-Warn "Free some space (for example empty the Recycle Bin, or delete old files in Downloads) before long runs."
    }
}

function Remove-Leftover([string]$Path) {
    if (Test-Path -LiteralPath $Path) {
        Write-Host "Removing leftover $Path"
        Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# Temporary files that only exist while a run is in progress: if one is
# found at the start, an earlier run was interrupted.
function Clear-TempFiles {
    $prepared = Join-Path (Join-Path $script:Root "data") "prepared"
    if ((Test-Path -LiteralPath $prepared) -and -not $env:TRINITY_RESULTS_DIR) {   # runner: see Invoke-Housekeeping
        foreach ($d in [IO.Directory]::GetDirectories($prepared, "*.tmp")) { Remove-Leftover $d }   # shuffle temp folders
        foreach ($name in @("combined.data", "leela-combined.data", "leela-fresh-raw.data", "drill-mix.data", "drill-shuffled.data")) {
            Remove-Leftover (Join-Path $prepared $name)
        }
        foreach ($f in [IO.Directory]::GetFiles($prepared, "leela-?.data")) { Remove-Leftover $f }  # conversion parts
        foreach ($f in [IO.Directory]::GetFiles($prepared, "big-*.raw")) { Remove-Leftover $f }  # unshuffled big-network parts
    }
    foreach ($pattern in @("publish-*", "trainer-src")) {
        foreach ($d in [IO.Directory]::GetDirectories($script:Work, $pattern)) {
            & git -C $script:Root worktree remove --force $d 2>$null | Out-Null
            Remove-Leftover $d
        }
    }
    & git -C $script:Root worktree prune 2>$null | Out-Null
}

# The checkpoint folder holding main's network, or $null.
function Get-MainCheckpoint {
    $mainNet = Join-Path (Join-Path $script:Root "nets") "default.nnue"
    if (-not (Test-Path -LiteralPath $mainNet)) { return $null }
    $mainHash = (Get-FileHash -LiteralPath $mainNet -Algorithm SHA256).Hash
    foreach ($q in (Find-Files (Join-Path $script:Root "checkpoints") "quantised.bin")) {
        if ((Get-FileHash -LiteralPath $q -Algorithm SHA256).Hash -eq $mainHash) { return (Split-Path $q -Parent) }
    }
    return $null
}

# Keep every checkpoint of the run that made main's network (Coder 2
# compares training runs at the same superbatch) and the newest few;
# delete older checkpoints.
function Remove-OldCheckpoints([int]$Keep = 4) {
    $dir = Join-Path $script:Root "checkpoints"
    if (-not (Test-Path -LiteralPath $dir)) { return }
    $main = Get-MainCheckpoint
    $mainRun = if ($main) { (Split-Path $main -Leaf) -replace "-\d+$", "" } else { $null }
    $all = @(Get-ChildItem -LiteralPath $dir -Directory | Sort-Object LastWriteTime -Descending)
    $i = 0
    foreach ($c in $all) {
        $i++
        # The 1024 run ("big1024") is the reference for Coder 2's comparisons:
        # never deleted, even after another network replaces it in main.
        if ($c.Name -like "*big1024*") { continue }
        if ($i -le $Keep -or ($mainRun -and ($c.Name -replace "-\d+$", "") -eq $mainRun)) { continue }
        Remove-Leftover $c.FullName
    }
}

# Converted Leela blocks: once main's network was trained on the fresh
# block (a "-fresh" checkpoint), the original block is no longer needed.
function Remove-OldLeelaBlocks {
    $prepared = Join-Path (Join-Path $script:Root "data") "prepared"
    $original = Join-Path $prepared "leela-shuffled.data"
    $fresh = Join-Path $prepared "leela-fresh.data"
    $main = Get-MainCheckpoint
    if ($main -and ((Split-Path $main -Leaf) -like "*-fresh-*") -and (Test-Path -LiteralPath $fresh)) {
        Remove-Leftover $original
    }
}

# Called at the start of every script.
function Invoke-Housekeeping([switch]$Training) {
    Show-DiskSpace
    Clear-TempFiles
    # Under the job runner, data and checkpoints are Ayman's folders reached
    # read-only through links: tidying them is his scripts' job, not the runner's.
    if ($Training -and -not $env:TRINITY_RESULTS_DIR) {
        Remove-OldCheckpoints
        Remove-OldLeelaBlocks
    }
}

# Under the PC job runner (CLAUDE.md, "PC job runner") results go to the
# separate repository trinity-results instead: $env:TRINITY_RESULTS_DIR is
# a clone of it kept by the runner, whose key cannot write to trinity.
# $Files maps paths to text, $Copies maps paths to files to copy.
# A git command that talks to GitHub, tried up to four times with a pause
# between. Two results were played and then not saved in December 2026
# because one such command met "Connection was reset".
function Invoke-GitOnline([string[]]$GitArgs, [string[]]$BeforeRetry = @()) {
    for ($try = 1; ; $try++) {
        $old = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & git @GitArgs | Out-Host
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $old
        }
        if ($code -eq 0) { return }
        if ($try -ge 4) { Stop-WithMessage "'git $($GitArgs -join ' ')' failed four times (exit code $code)." }
        Write-Warn "GitHub did not take 'git $($GitArgs[2..($GitArgs.Count - 1)] -join ' ')' (try $try of 4). Trying again in $(20 * $try) seconds."
        Start-Sleep -Seconds (20 * $try)
        if ($BeforeRetry.Count -gt 0) {
            # For a push: someone else may have saved in between.
            $ErrorActionPreference = "Continue"
            try { & git @BeforeRetry | Out-Host } finally { $ErrorActionPreference = $old }
        }
    }
}

function Publish-ToResultsRepo([string]$Message, [hashtable]$Files, [hashtable]$Copies = @{}) {
    $dir = $env:TRINITY_RESULTS_DIR
    Invoke-GitOnline @("-C", $dir, "pull", "-q", "--rebase", "origin", "main")
    foreach ($path in $Files.Keys) {
        $full = Join-Path $dir $path
        New-Item -ItemType Directory -Force -Path (Split-Path $full) | Out-Null
        Set-Content -Path $full -Value $Files[$path]
        Invoke-Native git @("-C", $dir, "add", $path)
    }
    foreach ($path in $Copies.Keys) {
        $full = Join-Path $dir $path
        New-Item -ItemType Directory -Force -Path (Split-Path $full) | Out-Null
        Copy-Item -LiteralPath $Copies[$path] -Destination $full -Force
        Invoke-Native git @("-C", $dir, "add", $path)
    }
    Invoke-Native git ($script:CommitIdentity + @("-C", $dir, "commit", "-q", "-m", $Message))
    Invoke-GitOnline @("-C", $dir, "push", "-q", "origin", "HEAD:main") @("-C", $dir, "pull", "-q", "--rebase", "origin", "main")
    Write-Good "Saved in trinity-results: $(@($Files.Keys) + @($Copies.Keys) -join ', ')"
}

# Commit files to main on GitHub through a temporary worktree (so the main
# folder's own state does not matter). $Files maps repository paths to text.
function Publish-RepoFiles([string]$Message, [hashtable]$Files) {
    if ($env:TRINITY_RESULTS_DIR) { Publish-ToResultsRepo $Message $Files; return }
    $tree = Join-Path $script:Work "publish-files"
    if (Test-Path $tree) { Invoke-Native git @("-C", $script:Root, "worktree", "remove", "--force", $tree) }
    Invoke-Native git @("-C", $script:Root, "worktree", "prune")
    Invoke-Native git @("-C", $script:Root, "fetch", "origin", "main")
    Invoke-Native git @("-C", $script:Root, "worktree", "add", "--detach", $tree, "origin/main")
    try {
        foreach ($path in $Files.Keys) {
            $full = Join-Path $tree $path
            New-Item -ItemType Directory -Force -Path (Split-Path $full) | Out-Null
            Set-Content -Path $full -Value $Files[$path]
            Invoke-Native git @("-C", $tree, "add", $path)
        }
        Invoke-Native git ($script:CommitIdentity + @("-C", $tree, "commit", "-m", $Message))
        Invoke-Native git @("-C", $tree, "push", "origin", "HEAD:main")
        Write-Good "Saved on GitHub: $($Files.Keys -join ', ')"
    } finally {
        Invoke-Native git @("-C", $script:Root, "worktree", "remove", "--force", $tree)
    }
}
