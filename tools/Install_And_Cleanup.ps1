$ErrorActionPreference = 'Continue'
$log = 'D:\ZETICUZ-AI-RGB-SYNC\tools\install_log.txt'
"=== ZETICUZ AI RGB SYNC v1.2.1 Install & Cleanup ($(Get-Date)) ===" | Out-File $log -Encoding utf8

# 1. Stop running instances
Get-Process -Name 'ZETICUZ-AI-RGB-SYNC','AlienRGBStudio','AWCC*' -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Seconds 1

# 2. Silently install v1.2.1 to C:\Program Files\ZETICUZ AI RGB SYNC + Desktop shortcut + Auto-start
$setup = 'D:\AlienRGBStudio\installer\ZETICUZ-AI-RGB-SYNC-Setup-v1.2.1.exe'
if (Test-Path $setup) {
    "Installing $setup ..." | Add-Content $log
    $p = Start-Process -FilePath $setup -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS="desktopicon,autostart"' -Wait -PassThru
    "Installer ExitCode: $($p.ExitCode)" | Add-Content $log
} else {
    "ERROR: Setup not found at $setup" | Add-Content $log
}

# 3. Remove Alienware Command Center (MSI / Appx / Services)
"Removing Alienware Command Center..." | Add-Content $log
Get-Service | Where-Object { $_.Name -match 'AWCC|AlienFX|AlienwareOn' } | ForEach-Object {
    Stop-Service $_.Name -Force -ErrorAction SilentlyContinue
    Set-Service $_.Name -StartupType Disabled -ErrorAction SilentlyContinue
    "Disabled service: $($_.Name)" | Add-Content $log
}
Get-AppxPackage -AllUsers *AlienwareCommandCenter* -ErrorAction SilentlyContinue | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue
Get-AppxPackage -AllUsers *AWCC* -ErrorAction SilentlyContinue | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue

# Uninstall classic MSI Alienware Command Center via UninstallString from registry
$regPaths = @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
)
$awcc = Get-ItemProperty $regPaths -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -like '*Alienware Command Center*' }
foreach ($item in $awcc) {
    "Found AWCC: $($item.DisplayName) ($($item.PSChildName))" | Add-Content $log
    if ($item.PSChildName -match '^\{[0-9A-Fa-f\-]+\}$') {
        $up = Start-Process 'msiexec.exe' -ArgumentList "/x $($item.PSChildName) /qn /norestart" -Wait -PassThru
        "msiexec /x $($item.PSChildName) ExitCode: $($up.ExitCode)" | Add-Content $log
    }
}

# 4. Clean up old temporary dev files in D:\AlienRGBStudio (keep clean Git repo in D:\ZETICUZ-AI-RGB-SYNC)
Remove-Item 'D:\AlienRGBStudio\*.bak','D:\AlienRGBStudio\*bak','D:\AlienRGBStudio\_*.py' -Force -ErrorAction SilentlyContinue
"Cleaned temporary dev files in D:\AlienRGBStudio" | Add-Content $log

# 5. Launch installed app from Program Files
$installedExe = 'C:\Program Files\ZETICUZ AI RGB SYNC\ZETICUZ-AI-RGB-SYNC.exe'
if (Test-Path $installedExe) {
    "Installed EXE verified: $installedExe" | Add-Content $log
    Start-Process -FilePath $installedExe -WorkingDirectory 'C:\Program Files\ZETICUZ AI RGB SYNC'
    "Launched installed app!" | Add-Content $log
} else {
    "WARNING: Installed EXE not found at $installedExe" | Add-Content $log
}
"=== DONE ===" | Add-Content $log
