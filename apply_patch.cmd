@echo off
rem Apply the zh-CN patch for Mistral Le Chat Desktop.
rem Patches BOTH app.asar (translation injection) and Vibe.exe (ASAR integrity
rem hash), then restarts the app. Running sessions are saved and resumable.
rem Set VIBE_DESKTOP_DIR to override the default install directory.
setlocal
if defined VIBE_DESKTOP_DIR (set "APPDIR=%VIBE_DESKTOP_DIR%") else (set "APPDIR=%LOCALAPPDATA%\Programs\le-chat-desktop")
set "RESDIR=%APPDIR%\resources"
set "WORK=%~dp0"

if not exist "%APPDIR%\Vibe.exe" (
  echo [ERROR] Vibe.exe not found in %APPDIR%
  echo         Set VIBE_DESKTOP_DIR to your install directory and retry.
  pause & exit /b 1
)
if not exist "%WORK%app-patched.asar" (
  echo [ERROR] %WORK%app-patched.asar not found. Run tools\build.py first.
  pause & exit /b 1
)
if not exist "%WORK%Vibe.exe.patched" (
  echo [ERROR] %WORK%Vibe.exe.patched not found. Run tools\patch_exe.py first.
  pause & exit /b 1
)
if not exist "%WORK%app.asar.orig" (
  echo [ERROR] missing backup %WORK%app.asar.orig — cannot proceed safely.
  pause & exit /b 1
)

echo [1/5] Closing Vibe...
taskkill /IM Vibe.exe /F >nul 2>&1
timeout /t 3 /nobreak >nul

echo [2/5] Backing up current files...
copy /Y "%RESDIR%\app.asar" "%WORK%app.asar.prev" >nul
copy /Y "%APPDIR%\Vibe.exe" "%WORK%Vibe.exe.prev" >nul

echo [3/5] Installing patched app.asar...
copy /Y "%WORK%app-patched.asar" "%RESDIR%\app.asar"
if errorlevel 1 goto :rollback

echo [4/5] Installing patched Vibe.exe...
copy /Y "%WORK%Vibe.exe.patched" "%APPDIR%\Vibe.exe"
if errorlevel 1 goto :rollback

echo [5/5] Restarting Vibe...
start "" "%APPDIR%\Vibe.exe"
echo Done. UI follows your saved locale (zh) or the chat page language.
pause
exit /b 0

:rollback
echo [ERROR] copy failed - restoring backups and aborting.
copy /Y "%WORK%app.asar.prev" "%RESDIR%\app.asar" >nul 2>&1
copy /Y "%WORK%Vibe.exe.prev" "%APPDIR%\Vibe.exe" >nul 2>&1
pause & exit /b 1
