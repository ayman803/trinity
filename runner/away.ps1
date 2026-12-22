# "Trinity Away" with a "Back by" time (owner with the advisor, 21 December
# 2026). Ayman's desktop button runs this in his own account. It asks one
# question, "Back by what time?", and writes the answer where the runner
# reads it:
#   <RunnerDir>\beacon\away.txt
#     line 1: away
#     line 2 (only with a time): backby yyyy-MM-ddTHH:mm   (his local time)
# With a time, the runner starts a job only if it should be finished by
# then, and Trinity Away is over when that time comes (runner.ps1,
# Test-Away and Get-JobDeadline). Without one: no time limit, as before.
# Why: on 21 December a morning Trinity Away was still in force at 2:20 pm,
# a run of four and a half hours started, and the PC was busy when Ayman
# came back.
#
# The window closes by itself, so no key press afterwards counts as coming
# back. -Answer and -Now are for tests only.

param(
    [string]$RunnerDir = "C:\TrinityRunner",
    [string]$Answer = "<ask>",
    [string]$Now = ""
)

$ErrorActionPreference = "Stop"

# The time Ayman typed, as the next moment the clock shows it. Accepted:
# 4pm, 4 pm, 4:30pm, 4.30 pm, 16:00, 1630, 4 (a bare hour from 1 to 12 is
# taken as whichever of morning and afternoon comes next). $null if it is
# not a time.
function ConvertTo-BackBy([string]$Text, [DateTime]$Clock) {
    $t = ("$Text").Trim().ToLower()
    $t = $t -replace '([ap])\.?\s?m\.?$', '$1m'      # p.m. / p m / pm
    $t = $t -replace '\s+', ' '
    if ($t -notmatch '^(\d{1,2})(?:[:.]?(\d{2}))?\s?(am|pm|a|p)?$') { return $null }
    $hour = [int]$Matches[1]
    $minute = 0
    if ($Matches[2]) { $minute = [int]$Matches[2] }
    $half = "$($Matches[3])"
    if ($minute -gt 59) { return $null }
    $hours = @()
    if ($half) {
        if ($hour -lt 1 -or $hour -gt 12) { return $null }
        $h = $hour % 12
        if ($half.StartsWith("p")) { $h += 12 }
        $hours = @($h)
    } elseif ($hour -ge 13 -or $hour -eq 0) {
        if ($hour -gt 23) { return $null }
        $hours = @($hour)
    } else {
        # 1 to 12 with no am or pm: morning or afternoon, whichever is next.
        $hours = @(($hour % 12), (($hour % 12) + 12))
    }
    $best = $null
    foreach ($h in $hours) {
        $c = $Clock.Date.AddHours($h).AddMinutes($minute)
        if ($c -le $Clock) { $c = $c.AddDays(1) }
        if ($null -eq $best -or $c -lt $best) { $best = $c }
    }
    return $best
}

function Format-Clock([DateTime]$When, [DateTime]$Clock) {
    $day = "today"
    if ($When.Date -gt $Clock.Date) { $day = "tomorrow" }
    $text = $When.ToString("h:mm tt", [Globalization.CultureInfo]::InvariantCulture).ToLower()
    return "$text $day"
}

$clock = Get-Date
if ($Now) { $clock = [DateTime]::ParseExact($Now, "yyyy-MM-ddTHH:mm", [Globalization.CultureInfo]::InvariantCulture) }

Write-Host ""
Write-Host "Trinity Away" -ForegroundColor Cyan
Write-Host ""
Write-Host "Back by what time?"
Write-Host "Type the time and press Enter, for example 4pm or 4:30 pm or 16:00."
Write-Host "If you do not know, just press Enter (no time limit, as before)."
Write-Host ""

$backBy = $null
$tries = 0
while ($true) {
    $tries++
    $typed = $Answer
    if ($Answer -eq "<ask>") { $typed = Read-Host "Back by" }
    if (-not ("$typed").Trim()) { break }
    $backBy = ConvertTo-BackBy $typed $clock
    if ($null -ne $backBy) { break }
    Write-Host "I could not read '$typed' as a time." -ForegroundColor Yellow
    if ($Answer -ne "<ask>" -or $tries -ge 3) {
        Write-Host "No time was set: Trinity Away has no time limit this time." -ForegroundColor Yellow
        break
    }
    Write-Host "Please type it again, for example 4pm or 16:00, or just press Enter for no time limit."
}

$folder = Join-Path $RunnerDir "beacon"
$file = Join-Path $folder "away.txt"
$lines = @("away")
if ($null -ne $backBy) { $lines += ("backby " + $backBy.ToString("yyyy-MM-ddTHH:mm", [Globalization.CultureInfo]::InvariantCulture)) }
try {
    Set-Content -LiteralPath $file -Value $lines -Encoding ASCII
} catch {
    Write-Host ""
    Write-Host "PROBLEM: Trinity Away could not be switched on ($($_.Exception.Message))." -ForegroundColor Red
    Write-Host "Send Claude a screenshot of this window."
    if ($Answer -eq "<ask>") { Start-Sleep -Seconds 60 }
    exit 1
}

Write-Host ""
if ($null -ne $backBy) {
    Write-Host "Away until $(Format-Clock $backBy $clock)." -ForegroundColor Green
    Write-Host "The runner starts a job only if it should be finished by then."
    Write-Host "At that time Trinity Away ends by itself. To change the time, click Trinity Away again."
} else {
    Write-Host "Away, with no time limit." -ForegroundColor Green
    Write-Host "The runner may start a job in about 5 to 10 minutes, whatever its length."
}
Write-Host "Touching the keyboard or mouse from now on ends it. This window closes by itself."
if ($Answer -eq "<ask>") { Start-Sleep -Seconds 15 }
