@echo off
start "OBSChatMerger" /MIN py "%~dp0merger.py"
timeout /t 2 /nobreak >nul
set "OBS_DIR=C:\Program Files\obs-studio\bin\64bit"
if not exist "%OBS_DIR%\obs64.exe" set "OBS_DIR=C:\Program Files (x86)\obs-studio\bin\64bit"
if exist "%OBS_DIR%\obs64.exe" (
    powershell -NoProfile -Command "Start-Process '%OBS_DIR%\obs64.exe' -WorkingDirectory '%OBS_DIR%' -Verb RunAs; $t = 0; while ($t -lt 60 -and -not (Get-Process obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })) { Start-Sleep -Seconds 1; $t++ }; while (Get-Process obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 }) { Start-Sleep -Seconds 1 }"
    powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -like '*merger.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
) else (
    echo OBS Multi-Chat is running at http://localhost:8000
    echo Open OBS Studio manually if installed in a custom folder.
    pause
)
exit
