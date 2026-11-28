@echo off
rem Restore the original (unpatched) app.asar + Vibe.exe and restart.
setlocal
if defined VIBE_DESKTOP_DIR (set "APPDIR=%VIBE_DESKTOP_DIR%") else (set "APPDIR=%LOCALAPPDATA%\Programs\le-chat-desktop")
set "RESDIR=%APPDIR%\resources"
set "WORK=%~dp0"

if not exist "%WORK%app.asar.orig" (
  echo [ERROR] backup %WORK%app.asar.orig not found.
  pause & exit /b 1
)

echo [1/3] Closing Vibe...
taskkill /IM Vibe.exe /F >nul 2>&1
timeout /t 3 /nobreak >nul

echo [2/3] Restoring original files...
copy /Y "%WORK%app.asar.orig" "%RESDIR%\app.asar"
if exist "%WORK%Vibe.exe.orig" (copy /Y "%WORK%Vibe.exe.orig" "%APPDIR%\Vibe.exe") else (copy /Y "%WORK%Vibe.exe.prev" "%APPDIR%\Vibe.exe" >nul)

echo [3/3] Restarting Vibe...
start "" "%APPDIR%\Vibe.exe"
echo Done. Original version restored.
pause
