@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0import-seeds.ps1" %*
echo.
pause
