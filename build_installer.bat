@echo off
REM ============================================================================
REM MIDI Generator Professional Installer Builder
REM Creates a world-class .exe installer for Windows
REM ============================================================================

setlocal enabledelayedexpansion

REM Color codes for output
set "COLOR_SUCCESS=02"
set "COLOR_ERROR=04"
set "COLOR_INFO=0B"

cls
echo.
echo ============================================================================
echo.        MIDI GENERATOR - Professional Installer Builder
echo.
echo ============================================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    color %COLOR_ERROR%
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.8+ from https://www.python.org
    pause
    exit /b 1
)

REM Check if PyInstaller is installed
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    color %COLOR_INFO%
    echo Installing PyInstaller...
    python -m pip install pyinstaller
)

REM Check if Pillow is installed (for icon handling)
python -m pip show pillow >nul 2>&1
if errorlevel 1 (
    python -m pip install pillow
)

REM Create output directories
if not exist "dist" mkdir dist
if not exist "dist\installer" mkdir dist\installer
if not exist "build" mkdir build

color %COLOR_INFO%
echo.
echo Step 1: Building executable with PyInstaller...
echo.

REM Build the executable
pyinstaller pyinstaller.spec --noconfirm

if errorlevel 1 (
    color %COLOR_ERROR%
    echo ERROR: PyInstaller build failed
    pause
    exit /b 1
)

color %COLOR_SUCCESS%
echo [OK] Executable built successfully

REM Check if Inno Setup is installed
color %COLOR_INFO%
echo.
echo Step 2: Building installer with Inno Setup...
echo.

set "INNO_PATH=C:\Program Files (x86)\Inno Setup 6"
if not exist "%INNO_PATH%" (
    set "INNO_PATH=C:\Program Files\Inno Setup 6"
)

if not exist "%INNO_PATH%" (
    color %COLOR_ERROR%
    echo ERROR: Inno Setup is not installed at %INNO_PATH%
    echo Download from: https://jrsoftware.org/isdl.php
    echo After installation, re-run this script
    pause
    exit /b 1
)

REM Build the installer
"%INNO_PATH%\ISCC.exe" installer.iss

if errorlevel 1 (
    color %COLOR_ERROR%
    echo ERROR: Inno Setup build failed
    pause
    exit /b 1
)

color %COLOR_SUCCESS%
echo [OK] Installer created successfully

REM Display completion information
color %COLOR_SUCCESS%
echo.
echo ============================================================================
echo.        BUILD COMPLETED SUCCESSFULLY!
echo.
echo ============================================================================
echo.
echo Output Files:
echo   - Executable: dist\MIDI-Generator\MIDI-Generator.exe
echo   - Installer: dist\installer\MIDI-Generator-Setup-1.0.0.exe
echo.
echo Next Steps:
echo   1. Test the executable in dist\MIDI-Generator\
echo   2. Test the installer by running Setup .exe
echo   3. (Optional) Sign the installer with a code certificate
echo   4. Upload to your website for customer download
echo.
echo Optional: Code Signing
echo   - Get a certificate from Sectigo, DigiCert, or GlobalSign
echo   - Use SignTool.exe (Windows SDK) to sign the .exe files
echo   - Example: signtool.exe sign /f cert.pfx /p password installer.exe
echo.
echo ============================================================================
echo.

pause

endlocal
