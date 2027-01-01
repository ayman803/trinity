# Tries the dose test's file making (tools/net/kb16.ps1, Get-OwnData with
# -OwnCopies 2; Session, 1 January 2027) on small made-up files, before the
# PC is asked to: 4 "Leela" parts and 4 files "of her own", K 325 and 624.
# The function's own text is used; only its spare-room figures are made
# small, because a test machine has less disk than the PC.
#   pwsh -NoProfile -File measure/owndata_test.ps1   (Linux: no compression)
# On Windows the files are really compressed by compact.exe and read back.
$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
. (Join-Path $repoRoot "scripts/common.ps1")
$script:Root = $repoRoot
$script:Out = Join-Path ([IO.Path]::GetTempPath()) "owndata-test-$PID"
New-Item -ItemType Directory -Force -Path (Join-Path $script:Out "data") | Out-Null
$bad = 0
function Check([string]$What, $Got, $Want) {
    $ok = ("$Got" -eq "$Want"); if (-not $ok) { $script:bad++ }
    Write-Host ("{0} {1}: '{2}'{3}" -f $(if ($ok) { "ok " } else { "BAD" }), $What, $Got, $(if ($ok) { "" } else { ", wanted '$Want'" }))
}
$dir = Join-Path $script:Out "data"
# gen <out> <K> <count> <first id>: a record holds its id, a score, a result that fits K, and zeros.
# count <out files...>: how often each id of her own (from 1,000,000,000) occurs, and how far apart.
$rs = @'
use std::io::Write;
fn main() {
    let a: Vec<String> = std::env::args().collect();
    if a[1] == "gen" {
        let (k, n, first): (f64, u64, u64) = (a[3].parse().unwrap(), a[4].parse().unwrap(), a[5].parse().unwrap());
        let mut s = first.wrapping_mul(0x9E3779B97F4A7C15) | 1;
        let mut next = || { s ^= s >> 12; s ^= s << 25; s ^= s >> 27; (s.wrapping_mul(0x2545F4914F6CDD1D) >> 11) as f64 / (1u64 << 53) as f64 };
        let mut o = std::io::BufWriter::new(std::fs::File::create(&a[2]).unwrap());
        for i in 0..n {
            let score = ((next() - 0.5) * 2000.0) as i16;
            let p = 1.0 / (1.0 + 10f64.powf(-f64::from(score) / k));
            let mut r = [0u8; 32];
            r[0..8].copy_from_slice(&(first + i).to_le_bytes());
            for b in &mut r[8..17] { *b = (next() * 256.0) as u8; }
            r[24..26].copy_from_slice(&score.to_le_bytes());
            r[26] = if next() < p { 2 } else { 0 };
            o.write_all(&r).unwrap();
        }
    } else {
        let mut seen = std::collections::HashMap::new();
        let (mut leela, mut early) = (0u64, 0u64);
        for (f, name) in a[2..].iter().enumerate() {
            let d = std::fs::read(name).unwrap();
            let n = d.len() / 32;
            let (mut ours, mut first_half) = (0u64, 0u64);
            for (i, r) in d.chunks_exact(32).enumerate() {
                let id = u64::from_le_bytes(r[0..8].try_into().unwrap());
                if id < 1_000_000_000 { leela += 1; continue; }
                ours += 1; if i < n / 2 { first_half += 1; }
                seen.entry(id).or_insert_with(Vec::new).push(f);
            }
            if (first_half as f64 / ours as f64 - 0.5).abs() < 0.02 { early += 1; }
        }
        let twice = seen.values().filter(|v| v.len() == 2 && v[0] != v[1]).count();
        println!("leela {leela} own {} twice-in-two-files {twice} evenly-strewn-files {early}", seen.len());
    }
}
'@
$src = Join-Path $script:Out "gen.rs"; Set-Content -Path $src -Value $rs
$gen = Join-Path $script:Out "gen$($script:ExeSuffix)"
Invoke-Native rustc @("--edition", "2021", "-O", "-o", $gen, $src)
$leela = @(1..4 | ForEach-Object { Join-Path $dir "big-$_.data" })
1..4 | ForEach-Object { Invoke-Native $gen @("gen", $leela[$_ - 1], "325", $(if ($_ -eq 4) { "260000" } else { "400000" }), "$(400000 * ($_ - 1))") }
1..4 | ForEach-Object { Invoke-Native $gen @("gen", (Join-Path $dir "turn0-big-$_.data"), "624", "80000", "$(1000000000 + 80000 * ($_ - 1))") }

$kb16 = Join-Path $repoRoot "tools/net/kb16.ps1"
$ast = [System.Management.Automation.Language.Parser]::ParseFile($kb16, [ref]$null, [ref]$null)
$text = ($ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq "Get-OwnData" }, $true))[0].Extent.Text
# The mixer's source is next to kb16.ps1; here the function runs from another folder.
$text = $text.Replace('(Join-Path $PSScriptRoot "mix.rs")', "'$(Join-Path $repoRoot 'tools/net/mix.rs')'")
foreach ($p in @(@('/ 1GB) + 52', '/ 1GB) + 1'), @('/ 1GB) + 35', '/ 1GB) + 1'), @('-lt $next + 32', '-lt $next * 0 + $script:TestSpare'))) {
    if (-not $text.Contains($p[0])) { Write-Host "BAD the function no longer holds '$($p[0])'"; $bad++ }
    $text = $text.Replace($p[0], $p[1])
}
function Get-OutDir([string]$Name) { $d = Join-Path $script:Out $Name; New-Item -ItemType Directory -Force -Path $d | Out-Null; return $d }
function Write-Step([string]$Text) { Write-Host "==> $Text" }
function Stop-WithMessage([string]$Text) { throw $Text }
. ([scriptblock]::Create($text))

$script:TestSpare = 0.01
$one = @(Get-OwnData $leela $dir 52)
Check "one copy: folder" (Split-Path (Split-Path $one[0]) -Leaf) "blend"
Check "one copy: contents" (Get-NativeOutput $gen (@("count") + $one)).Trim() "leela 1460000 own 320000 twice-in-two-files 0 evenly-strewn-files 4"
$two = @(Get-OwnData $leela $dir 52 2)
Check "two copies: folder" (Split-Path (Split-Path $two[0]) -Leaf) "blend2"
Check "two copies: contents" (Get-NativeOutput $gen (@("count") + $two)).Trim() "leela 1460000 own 320000 twice-in-two-files 320000 evenly-strewn-files 4"
Check "the sources are untouched" ((Get-ChildItem $dir | Measure-Object Length -Sum).Sum) (32 * (1460000 + 320000))
$note = Get-Content (Join-Path (Split-Path $two[0]) "blend.txt")
Check "the note names the mix" @($note | Where-Object { $_ -like "MIX: 0.6 million of her own among 2.1 million positions (30.5%), each of hers 2 time(s)" }).Count 1
if ($script:OnWindows) {
    Check "the note names four compressions" @($note | Where-Object { $_ -like "*: compressed, *" }).Count 4
    $listing = (& compact.exe $two[0] | Out-String)
    Write-Host $listing
    if ($listing -match '([\d.,]+) to 1') {
        $ratio = [double]::Parse($Matches[1].Replace(",", "."), [Globalization.CultureInfo]::InvariantCulture)
        Check "the file really shrank (at least 1.2 to 1)" ($ratio -ge 1.2) "True"
    } else { Write-Host "BAD no ratio printed by compact.exe"; $bad++ }
}
$stamp = (Get-Item $two[0]).LastWriteTimeUtc
$again = @(Get-OwnData $leela $dir 52 2)
Check "a later part uses the files as they are" ((Get-Item $again[0]).LastWriteTimeUtc -eq $stamp) "True"
# An interrupted start: the note is missing, one file is half done.
Remove-Item (Join-Path (Split-Path $two[0]) "blend.txt"), $two[2], $two[3]
Set-Content -Path "$($two[2]).part" -Value "broken"
$again = @(Get-OwnData $leela $dir 52 2)
Check "after an interrupted start: contents" (Get-NativeOutput $gen (@("count") + $again)).Trim() "leela 1460000 own 320000 twice-in-two-files 320000 evenly-strewn-files 4"
# Too little room: it deletes its own files and stops.
Remove-Item (Join-Path (Split-Path $two[0]) "blend.txt")
$script:TestSpare = 1e9
$said = ""
try { [void](Get-OwnData $leela $dir 52 2) } catch { $said = "$_" }
Check "no room: says so" ($said -like "-OwnCopies 2: only * GB free after 1 of 4*") "True"
Check "no room: its files are gone" @($two | Where-Object { Test-Path $_ }).Count 0
Check "no room: the one-copy files stay" @($one | Where-Object { Test-Path $_ }).Count 4
Remove-Item -LiteralPath $script:Out -Recurse -Force
Write-Host "wrong: $bad"
if ($bad -gt 0) { exit 1 }
