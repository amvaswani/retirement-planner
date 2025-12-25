# ============================================
# Retirement Planner - Windows Build Script (PowerShell)
# ============================================
#
# This script builds a standalone Windows executable.
# Run this on a Windows machine with Python installed.
#
# Usage: Right-click and "Run with PowerShell"
#    or: powershell -ExecutionPolicy Bypass -File build_windows.ps1
#
# ============================================

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Retirement Planner - Build Script" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host ""

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "Found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Python is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Python 3.9+ from https://python.org" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Check/Install PyInstaller
Write-Host ""
Write-Host "Checking PyInstaller..." -ForegroundColor Yellow
$pyinstallerCheck = python -c "import PyInstaller" 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing PyInstaller..." -ForegroundColor Yellow
    pip install pyinstaller
}

# Install dependencies
Write-Host ""
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

# Clean previous builds
Write-Host ""
Write-Host "Cleaning previous builds..." -ForegroundColor Yellow
if (Test-Path "build") { Remove-Item -Recurse -Force "build" }
if (Test-Path "dist") { Remove-Item -Recurse -Force "dist" }

# Build the executable
Write-Host ""
Write-Host "Building executable... (this may take several minutes)" -ForegroundColor Yellow
Write-Host ""

pyinstaller RetirementPlanner.spec --clean

# Check if build succeeded
if (Test-Path "dist\RetirementPlanner.exe") {
    $fileSize = (Get-Item "dist\RetirementPlanner.exe").Length / 1MB
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Green
    Write-Host "  BUILD SUCCESSFUL!" -ForegroundColor Green
    Write-Host "============================================" -ForegroundColor Green
    Write-Host ""
    Write-Host "The executable is located at:" -ForegroundColor White
    Write-Host "  dist\RetirementPlanner.exe" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "File size: $([math]::Round($fileSize, 1)) MB" -ForegroundColor White
    Write-Host ""
    Write-Host "You can now distribute this single file." -ForegroundColor White
    Write-Host "Users just double-click to run - no install needed!" -ForegroundColor White
    Write-Host ""
} else {
    Write-Host ""
    Write-Host "============================================" -ForegroundColor Red
    Write-Host "  BUILD FAILED" -ForegroundColor Red
    Write-Host "============================================" -ForegroundColor Red
    Write-Host ""
    Write-Host "Check the error messages above." -ForegroundColor Yellow
    Write-Host ""
}

Read-Host "Press Enter to exit"
