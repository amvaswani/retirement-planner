# Building Retirement Planner for Windows

This guide explains how to create a standalone Windows executable (.exe) that users can run without installing Python or any dependencies.

## What You'll Get

After building, you'll have a single file `RetirementPlanner.exe` (~150-200 MB) that:
- Runs on any Windows 10/11 PC
- No Python installation required
- No internet connection needed
- Just double-click to launch
- Opens automatically in the user's default web browser

## Prerequisites

You need a **Windows computer** to build the Windows executable. The build process requires:

1. **Python 3.9 or higher** - Download from [python.org](https://python.org)
   - During installation, check "Add Python to PATH"

2. **Git** (optional) - To clone the repository

## Build Steps

### Option 1: Using the Build Script (Easiest)

1. Open the `retirement-planner` folder in File Explorer

2. Double-click `build_windows.bat`

   Or right-click `build_windows.ps1` → "Run with PowerShell"

3. Wait for the build to complete (5-10 minutes)

4. Find your executable at: `dist\RetirementPlanner.exe`

### Option 2: Manual Build

Open Command Prompt or PowerShell in the project folder:

```powershell
# Install dependencies
pip install -r requirements.txt
pip install pyinstaller

# Build the executable
pyinstaller RetirementPlanner.spec --clean
```

The executable will be created at `dist\RetirementPlanner.exe`

## Distributing the App

After building, you can distribute the app by:

1. **Direct file share**: Send `RetirementPlanner.exe` via email, USB drive, or cloud storage

2. **Create a ZIP**: Compress the exe for smaller download size
   ```
   Right-click dist\RetirementPlanner.exe → Send to → Compressed folder
   ```

## How Users Run the App

1. Download or receive `RetirementPlanner.exe`

2. Double-click the file

3. If Windows SmartScreen appears:
   - Click "More info"
   - Click "Run anyway"

   (This happens because the app isn't code-signed. It's safe.)

4. A console window opens showing startup progress

5. The app automatically opens in the default web browser

6. To close: Close the browser tab AND the console window

## Troubleshooting

### "Python was not found"
- Install Python from python.org
- Make sure to check "Add Python to PATH" during installation
- Restart Command Prompt after installing

### Build takes a very long time
- First build downloads/compiles many packages
- Subsequent builds are faster
- Ensure you have at least 2GB free disk space

### Antivirus blocks the exe
- PyInstaller-built executables sometimes trigger false positives
- Add an exception for the exe in your antivirus
- This is a known issue with PyInstaller, not a real threat

### App doesn't open in browser
- The app runs on localhost:8501 (or next available port)
- Manually open http://localhost:8501 in any browser
- Check if Windows Firewall is blocking

### "Module not found" errors during build
```powershell
pip install --upgrade streamlit plotly pandas numpy openpyxl pyinstaller
```

## File Sizes

Approximate sizes:
- Source code: ~100 KB
- Built executable: 150-200 MB
- ZIP compressed: ~80-100 MB

The exe is large because it bundles the entire Python runtime plus all libraries.

## Alternative: Smaller Distribution

If the exe is too large, consider:

1. **Streamlit Cloud** (Free): Deploy online, share a URL instead
   - No download needed
   - Users just visit the link
   - See: share.streamlit.io

2. **Docker**: Create a container image
   - Smaller than exe
   - Requires Docker on user's machine

## Technical Details

The build uses:
- **PyInstaller**: Bundles Python + dependencies into exe
- **Spec file**: `RetirementPlanner.spec` configures the build
- **Launcher**: `launcher.py` starts Streamlit server and opens browser

### Customizing the Build

Edit `RetirementPlanner.spec` to:
- Add an icon: `icon='path/to/icon.ico'`
- Change the exe name: `name='MyAppName'`
- Hide console window: `console=False` (not recommended - users can't see errors)
