@echo off
start "OBSChatMerger" /MIN py "C:\OBSChat\merger.py"
timeout /t 3 /nobreak >nul
set "OBS_DIR=C:\Program Files\obs-studio\bin\64bit"
if not exist "%OBS_DIR%\obs64.exe" set "OBS_DIR=C:\Program Files (x86)\obs-studio\bin\64bit"
powershell -NoProfile -Command "Start-Process '%OBS_DIR%\obs64.exe' -ArgumentList '--host-rules=\"MAP *.googlevideo.com 127.0.0.1\"' -WorkingDirectory '%OBS_DIR%' -Verb RunAs; $t = 0; while ($t -lt 60 -and -not (Get-Process obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 })) { Start-Sleep -Seconds 1; $t++ }; while (Get-Process obs64 -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 }) { Start-Sleep -Seconds 1 }"
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'python.exe' -or $_.Name -eq 'py.exe') -and $_.CommandLine -like '*merger.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
exit