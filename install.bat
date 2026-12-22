@echo off
title OBS Multi-Chat Dependency Installer
echo Installing required Python packages...
py -m pip install --upgrade pip
py -m pip install -r "%~dp0requirements.txt"
echo.
echo Done! You can now run Start_OBS.bat or merger.py.
pause
