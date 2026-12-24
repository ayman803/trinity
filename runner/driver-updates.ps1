# Windows Update may not install device drivers by itself on the PC
# (Ayman, 24 December 2026, asked "Shall the installer switch off driver
# updates through Windows Update on the PC?": "Switch them off").
# Why: on 19 December 2026 Windows Update replaced the graphics driver with
# an older one (611.02, which supports CUDA 13.3) under a CUDA 13.4 toolkit,
# and the next training start was refused by the card. Nobody saw it for
# four days.
# Two settings, both Windows' own:
#   1. the policy "Do not include drivers with Windows Updates";
#   2. "Device installation settings: No" (Windows does not fetch drivers
#      for devices by itself).
# Drivers are then updated by hand when wanted (the graphics card's through
# the NVIDIA app). What was set before is remembered once in the installer's
# settings file, and Uninstall-Runner puts it back.
# Used by Install-Runner.ps1 and Uninstall-Runner.ps1 (dot-sourced); nothing
# here runs by itself, and no function here throws: a failure is reported
# in the returned text, so it can never stop an install half way.

$script:WuPolicyKey = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
$script:DriverSearchKey = "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\DriverSearching"

# A registry value, or $null when the key or the value is not there.
function Get-DriverUpdateValue([string]$Key, [string]$Name) {
    $p = Get-ItemProperty -Path $Key -Name $Name -ErrorAction SilentlyContinue
    if ($null -eq $p) { return $null }
    return $p.$Name
}

# Switches both settings off. Returns @{ Ok; Text }.
function Set-DriverUpdatesOff([string]$SavedFile) {
    try {
        # Remember what was there, once.
        if ($SavedFile -and (Test-Path -LiteralPath $SavedFile) -and -not (Select-String -LiteralPath $SavedFile -Pattern '^wu_exclude_drivers=' -Quiet)) {
            Add-Content -LiteralPath $SavedFile -Value @(
                "wu_exclude_drivers=$(Get-DriverUpdateValue $script:WuPolicyKey 'ExcludeWUDriversInQualityUpdate')",
                "driver_search_order=$(Get-DriverUpdateValue $script:DriverSearchKey 'SearchOrderConfig')")
        }
        # Only a missing key is made: making one that exists would empty it.
        foreach ($k in @($script:WuPolicyKey, $script:DriverSearchKey)) {
            if (-not (Test-Path -Path $k)) { New-Item -Path $k -Force | Out-Null }
        }
        New-ItemProperty -Path $script:WuPolicyKey -Name "ExcludeWUDriversInQualityUpdate" -Value 1 -PropertyType DWord -Force | Out-Null
        New-ItemProperty -Path $script:DriverSearchKey -Name "SearchOrderConfig" -Value 0 -PropertyType DWord -Force | Out-Null
        $policy = Get-DriverUpdateValue $script:WuPolicyKey "ExcludeWUDriversInQualityUpdate"
        $search = Get-DriverUpdateValue $script:DriverSearchKey "SearchOrderConfig"
        $edition = "Windows"
        try { $edition = "$((Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).Caption)".Trim() } catch { }
        if ($policy -eq 1 -and $search -eq 0) {
            $text = "Driver updates through Windows Update: OFF (set by the installer; $edition)."
            if ($edition -match "Home") { $text += " On a Home edition Windows may not honour the first of the two settings; the second is set as well." }
            return @{ Ok = $true; Text = $text }
        }
        return @{ Ok = $false; Text = "Driver updates through Windows Update could NOT be switched off (the policy reads '$policy', the device setting reads '$search'). Send Claude a screenshot of this window." }
    } catch {
        return @{ Ok = $false; Text = "Driver updates through Windows Update could NOT be switched off: $($_.Exception.Message) Send Claude a screenshot of this window." }
    }
}

# Puts both settings back as the installer found them. $Saved is the
# settings file as a table (name -> text). Returns @{ Ok; Text }.
function Restore-DriverUpdates([hashtable]$Saved) {
    try {
        if (-not $Saved.ContainsKey("wu_exclude_drivers")) {
            return @{ Ok = $true; Text = "Driver updates through Windows Update: never changed by this install; left as they are." }
        }
        $pairs = @(
            @($script:WuPolicyKey, "ExcludeWUDriversInQualityUpdate", "$($Saved['wu_exclude_drivers'])"),
            @($script:DriverSearchKey, "SearchOrderConfig", "$($Saved['driver_search_order'])"))
        foreach ($p in $pairs) {
            if (-not (Test-Path -Path $p[0])) { continue }
            if ($p[2] -match '^\d+$') { New-ItemProperty -Path $p[0] -Name $p[1] -Value ([int]$p[2]) -PropertyType DWord -Force | Out-Null }
            else { Remove-ItemProperty -Path $p[0] -Name $p[1] -ErrorAction SilentlyContinue }
        }
        return @{ Ok = $true; Text = "Driver updates through Windows Update put back as they were before the install." }
    } catch {
        return @{ Ok = $false; Text = "Driver updates through Windows Update could not be put back: $($_.Exception.Message)" }
    }
}
