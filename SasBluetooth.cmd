@echo off
setlocal
if /I "%~1"=="certify-full" (
  powershell.exe -Mta -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Invoke-SasBluetoothFullLifecycleCert.ps1" %*
  exit /b %errorlevel%
)
powershell.exe -Mta -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\SasBluetooth.ps1" %*
exit /b %errorlevel%
