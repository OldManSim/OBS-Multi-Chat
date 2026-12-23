@echo off
start "OBSChatMerger" /MIN py "%~dp0merger.py"
timeout /t 3 /nobreak >nul
start "" "C:\Program Files\Meld Studio\MeldStudio.exe"
exit
