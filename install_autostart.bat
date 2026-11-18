@echo off
rem Installs the TorRotate logon task. Double-click once per computer.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_autostart.ps1"
pause
