#Requires -RunAsAdministrator
# Removes Alienware Command Center (ZETICUZ AI RGB SYNC replaces it). Safe to run; skips what isn't installed.
Get-AppxPackage *AlienwareCommandCenter* -AllUsers | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue
Get-AppxPackage *AWCC* -AllUsers | Remove-AppxPackage -AllUsers -ErrorAction SilentlyContinue
Get-Package -Name "Alienware Command Center*" -ErrorAction SilentlyContinue | Uninstall-Package -ErrorAction SilentlyContinue
Get-Service | Where-Object { $_.Name -match 'AWCC|AlienFX|AlienwareOn' } | ForEach-Object { Stop-Service $_ -Force -ErrorAction SilentlyContinue; Set-Service $_.Name -StartupType Disabled -ErrorAction SilentlyContinue }
Write-Host "Done. Reboot recommended."
