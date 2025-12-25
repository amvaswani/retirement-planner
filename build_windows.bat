@echo off
REM ============================================
REM Retirement Planner - Windows Build Script
REM ============================================
REM
REM This script builds a standalone Windows executable.
REM Run this on a Windows machine with Python installed.
REM
REM Prerequisites:
REM   1. Python 3.9+ installed
REM   2. Run: pip install pyinstaller
REM   3. Run: pip install -r requirements.txt
REM
REM ============================================

echo.
echo ============================================
echo   Retirement Planner - Build Script
echo ============================================
echo.

REM Check if Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

REM Check if PyInstaller is installed
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

REM Install dependencies
echo.
echo Installing dependencies...
pip install -r requirements.txt

REM Clean previous builds
echo.
echo Cleaning previous builds...
if exist "build" rmdir /s /q build
if exist "dist" rmdir /s /q dist

REM Build the executable
echo.
echo Building executable... (this may take several minutes)
echo.
pyinstaller RetirementPlanner.spec --clean

REM Check if build succeeded
if exist "dist\RetirementPlanner.exe" (
    echo.
    echo ============================================
    echo   BUILD SUCCESSFUL!
    echo ============================================
    echo.
    echo The executable is located at:
    echo   dist\RetirementPlanner.exe
    echo.
    echo You can now distribute this single file.
    echo Users just double-click to run - no install needed!
    echo.
) else (
    echo.
    echo ============================================
    echo   BUILD FAILED
    echo ============================================
    echo.
    echo Check the error messages above.
    echo.
)

pause
