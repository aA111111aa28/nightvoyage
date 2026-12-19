@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo   Night Voyage Worldbook - Android APK signer
echo ============================================================
echo.
echo   Need: an existing keystore (made with keytool or Android Studio).
echo   When asked for Keystore: drag your keystore file into this window, press Enter.
echo   Then type keystore password and key password (hidden).
echo   Output folder: dist\
echo.
if not "%~1"=="" goto :withargs
echo Tip: if you do not have a keystore yet, open docs\ANDROID-BUILD.md section 5.1 first.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "android\scripts\sign_android_apk.ps1"
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
  echo Signing did NOT finish. Read the message above.
) else (
  echo Done. Signed APK is in the dist folder (name ends with -signed.apk).
)
echo.
pause
exit /b %RC%
:withargs
powershell -NoProfile -ExecutionPolicy Bypass -File "android\scripts\sign_android_apk.ps1" %*
exit /b %ERRORLEVEL%
