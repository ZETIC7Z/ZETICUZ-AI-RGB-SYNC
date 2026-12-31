@echo off
title Fix Qualcomm QCA61x4 + Echo Dot-6TN Bluetooth Audio
echo ==================================================================
echo   Deep Fix: QCA61x4 BtFilter.sys + BTAGService + A2DP Sink
echo ==================================================================
echo.

net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo [1/6] Stopping Bluetooth Audio Gateway Service (prevents A2DP stall)...
sc stop BTAGService >nul 2>&1
sc config BTAGService start= demand >nul

echo [2/6] Switching QCA61x4 Bluetooth from legacy oem1.inf (BtFilter.sys) to native Windows stack...
pnputil /delete-driver oem1.inf /uninstall /force

echo [3/6] Removing BtFilter upper/lower filter from QCA61x4 enum key...
powershell -NoProfile -Command "Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Enum\USB\VID_0CF3&PID_E301' -ErrorAction SilentlyContinue | ForEach-Object { Remove-ItemProperty -Path $_.PSPath -Name UpperFilters,LowerFilters -ErrorAction SilentlyContinue }"

echo [4/6] Disabling reverse A2DP SNK (0000110A) conflict on Echo Dot-6TN...
powershell -NoProfile -Command "Get-PnpDevice | Where-Object { $_.InstanceId -match '0000110A-0000-1000-8000-00805F9B34FB' } | Disable-PnpDevice -Confirm:$false -ErrorAction SilentlyContinue"

echo [5/6] Setting DisableAbsoluteVolume=1 ^& rescanning Bluetooth hardware...
reg add "HKLM\SYSTEM\ControlSet001\Control\Bluetooth\Audio\AVRCP\CT" /v DisableAbsoluteVolume /t REG_DWORD /d 1 /f >nul
pnputil /scan-devices

echo [6/6] Restarting Bluetooth ^& Windows Audio services...
net stop Audiosrv /y >nul 2>&1
net stop AudioEndpointBuilder /y >nul 2>&1
net stop bthserv /y >nul 2>&1
net start bthserv >nul 2>&1
net start AudioEndpointBuilder >nul 2>&1
net start Audiosrv >nul 2>&1

echo.
echo ==================================================================
echo   DONE! Now toggle Bluetooth OFF and ON (or reconnect Echo Dot-6TN)
echo   and test YouTube / Musify!
echo ==================================================================
pause
