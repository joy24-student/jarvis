@echo off
title JARVIS MARK XXXIX - Windows Installer Bootstrapper
color 0A
cls
echo ======================================================================
echo           J.A.R.V.I.S. MARK XXXIX - AUTOMATED SYSTEM INSTALLER        
echo ======================================================================
echo.
echo Launching PowerShell Installer Engine...
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer.ps1"

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [ERROR] Installation failed or was cancelled by user.
    pause
    exit /b %ERRORLEVEL%
)

echo.
echo ======================================================================
echo [SUCCESS] Installation finished successfully! Launching JARVIS...
echo ======================================================================
pause
