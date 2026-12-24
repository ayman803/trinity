# Harmless test job for the runner: reports who it runs as, what it can
# see, and whether the tools and the graphics card work for this account.
# Writes nothing outside the runner's own folders.

$ErrorActionPreference = "Continue"
Write-Host "HELLO from $env:USERNAME on $env:COMPUTERNAME at $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
Write-Host "Working folder: $(Get-Location)"
$drive = [IO.DriveInfo]::new([IO.Path]::GetPathRoot((Get-Location).Path))
Write-Host "Free disk: $([Math]::Floor($drive.AvailableFreeSpace / 1GB)) GB"
foreach ($tool in @("git", "cargo", "rustc")) {
    $cmd = Get-Command $tool -ErrorAction SilentlyContinue
    if ($cmd) { Write-Host "$tool : $((& $tool --version 2>&1) -join ' ')" } else { Write-Host "$tool : NOT FOUND" }
}
$smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($smi) { Write-Host "GPU: $((& nvidia-smi -L 2>&1) -join ' ')" } else { Write-Host "GPU: nvidia-smi not found" }
Write-Host "CUDA_PATH: $env:CUDA_PATH"

# The graphics driver, the CUDA toolkit and Windows' own record of driver
# changes and restarts, as THIS account sees them (added 23 December 2026:
# the card refused the trainer with "unsupported PTX version" and nobody
# could see the driver's version from the reports; referee's verdict of
# 7:27 pm). Everything here only reads. No user or computer name is
# printed: of nvidia-smi's table only the one line with the versions, of a
# restart only the program that asked for it.
function Show-Line([string]$Text) { Write-Host ($Text -replace '\\Users\\[^\\;]+', '\Users\<user>') }
if ($smi) {
    try {
        $head = @(& nvidia-smi 2>&1 | Where-Object { "$_" -match 'Driver Version' } | Select-Object -First 1)
        if ($head.Count -gt 0) { Write-Host ("GPU driver: " + ((("$($head[0])" -replace '[|]', ' ') -replace '\s+', ' ').Trim())) }
        else { Write-Host "GPU driver: nvidia-smi printed no line with 'Driver Version'" }
    } catch { Write-Host "GPU driver: could not be read ($($_.Exception.Message))" }
}
try {
    foreach ($v in @(Get-CimInstance Win32_VideoController -ErrorAction Stop | Where-Object { "$($_.Name)" -match 'NVIDIA' })) {
        $dated = if ($v.DriverDate) { ([datetime]$v.DriverDate).ToString("yyyy-MM-dd") } else { "?" }
        Write-Host "GPU driver, Windows' own record: version $($v.DriverVersion), dated $dated"
    }
} catch { Write-Host "GPU driver, Windows' own record: could not be read ($($_.Exception.Message))" }
foreach ($e in @(Get-ChildItem Env: | Where-Object { $_.Name -like "CUDA_PATH*" } | Sort-Object Name)) { Show-Line "toolkit setting $($e.Name): $($e.Value)" }
$pathDirs = @("$env:PATH" -split ';' | Where-Object { $_ })
$named = @($pathDirs | Where-Object { $_ -match 'CUDA|NVIDIA' })
Write-Host "Search path: $($pathDirs.Count) folders, $($named.Count) naming CUDA or NVIDIA (in the order Windows looks):"
foreach ($d in $named) { Show-Line "  $d" }
# The files the trainer needs from the toolkit, where Windows would find them first.
foreach ($pattern in @("nvrtc64*.dll", "nvcc.exe")) {
    $hits = @()
    foreach ($d in $pathDirs) {
        try { if (Test-Path -LiteralPath $d) { $hits += @(Get-ChildItem -LiteralPath $d -Filter $pattern -File -ErrorAction SilentlyContinue) } } catch { }
    }
    if ($hits.Count -eq 0) { Write-Host "on the search path, ${pattern}: none" }
    foreach ($h in @($hits | Select-Object -First 4)) { Show-Line ("on the search path, ${pattern}: $($h.FullName) (file version $($h.VersionInfo.FileVersion), dated $($h.LastWriteTime.ToString('yyyy-MM-dd')))") }
}
try {
    $searcher = (New-Object -ComObject Microsoft.Update.Session).CreateUpdateSearcher()
    $count = $searcher.GetTotalHistoryCount()
    $rows = @()
    if ($count -gt 0) { $rows = @($searcher.QueryHistory(0, [Math]::Min($count, 400))) }
    $drivers = @($rows | Where-Object { "$($_.Title)" -match 'NVIDIA|Display' } | Sort-Object Date -Descending | Select-Object -First 8)
    Write-Host "Windows Update history: $($rows.Count) entries read; naming NVIDIA or Display: $($drivers.Count) (newest first; result 2 means installed)"
    foreach ($r in $drivers) { Write-Host ("  {0}  result {1}  {2}" -f $r.Date.ToLocalTime().ToString("yyyy-MM-dd HH:mm"), [int]$r.ResultCode, $r.Title) }
    $since = (Get-Date).AddDays(-21)
    $late = @($rows | Where-Object { $_.Date.ToLocalTime() -ge $since -and "$($_.Title)" -notmatch 'Defender|Security Intelligence|NVIDIA|Display' } | Sort-Object Date -Descending | Select-Object -First 10)
    Write-Host "Other entries of the last 21 days (not counting the virus scanner's daily ones): $($late.Count) shown"
    foreach ($r in $late) { Write-Host ("  {0}  result {1}  {2}" -f $r.Date.ToLocalTime().ToString("yyyy-MM-dd HH:mm"), [int]$r.ResultCode, $r.Title) }
} catch { Write-Host "Windows Update history: could not be read by this account ($($_.Exception.Message))" }
# Starts, shutdowns and restarts of the last 3 days, in the words of the
# desktop button "Trinity Power-History" (the same file, read only).
try {
    $powerScript = Join-Path (Split-Path -Parent $PSScriptRoot) "Power-History.ps1"
    if (Test-Path -LiteralPath $powerScript) {
        . $powerScript
        $events = @(Get-WinEvent -FilterHashtable @{ LogName = "System"; Id = 12, 13, 41, 86, 109, 1001, 1074, 6005, 6006, 6008; StartTime = (Get-Date).AddDays(-3) } -ErrorAction SilentlyContinue)
        Write-Host "Starts and shutdowns in the last 3 days (Windows' System log), oldest first:"
        Show-PowerHistory $events 16
    } else { Write-Host "Starts and shutdowns: Power-History.ps1 is not beside this job" }
} catch { Write-Host "Starts and shutdowns: could not be read by this account ($($_.Exception.Message))" }
# The runner account must NOT be able to write to Ayman's folder, including
# subfolders that keep their own permissions.
$writable = 0
foreach ($dir in @("C:\Trinity", "C:\Trinity\sprt", "C:\Trinity\sprt\opponents", "C:\Trinity\sprt\results", "C:\Trinity\data")) {
    if (-not (Test-Path -LiteralPath $dir)) { continue }
    $probe = Join-Path $dir "runner-write-test.txt"
    try {
        Set-Content -LiteralPath $probe -Value "test" -ErrorAction Stop
        Remove-Item -LiteralPath $probe -ErrorAction SilentlyContinue
        Write-Host "WRITE CHECK: $dir is WRITABLE for this account (should not be!)"
        $writable++
    } catch {
        Write-Host "WRITE CHECK: $dir is read-only for this account (good)"
    }
}
if ($writable -gt 0) { exit 2 }
foreach ($l in @("data", "checkpoints", "syzygy")) {
    Write-Host "link $l : $(if (Test-Path $l) { 'readable' } else { 'missing' })"
}
exit 0
