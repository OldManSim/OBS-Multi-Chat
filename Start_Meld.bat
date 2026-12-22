@echo off
cd /d "%~dp0"
start "OBS Multi-Chat Server" /min py merger.py
timeout /t 2 /nobreak >nul
if exist "%LOCALAPPDATA%\Programs\MeldStudio\MeldStudio.exe" (
    start "" "%LOCALAPPDATA%\Programs\MeldStudio\MeldStudio.exe"
) else (
    echo Meld Studio not found at default path. Launch Meld Studio manually!
    pause
)
