@echo off
rem Claude Brain installer: double-click, or run from any terminal. Options are passed on (see install.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
if "%~1"=="" pause
