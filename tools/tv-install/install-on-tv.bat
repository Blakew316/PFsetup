@echo off
setlocal enabledelayedexpansion
rem PF Fireworks - install the TV app on a Google TV / Android TV box over Wi-Fi (Windows).
rem
rem One-time on the TV box:
rem   Settings > System > About > click "Android TV OS build" 7 times (turns on Developer options)
rem   Settings > System > Developer options > turn on "USB debugging" / "Network debugging"
rem   Note the box's IP address: Settings > Network ^& Internet > (your Wi-Fi) > IP address
rem
rem Then double-click this file.
cd /d "%~dp0"
set "PKG=com.processorfreedom.pffireworks"
set "APK="
for %%F in (PF-Fireworks*.apk) do if not defined APK set "APK=%%F"
if not defined APK ( echo No PF-Fireworks .apk found next to this script. & pause & exit /b 1 )

where adb >nul 2>nul
if errorlevel 1 (
  echo Installing Android platform tools ^(adb^)...
  winget install --id Google.PlatformTools -e --accept-source-agreements --accept-package-agreements
  echo.
  echo Close this window and double-click install-on-tv.bat again so Windows finds adb.
  pause & exit /b 0
)

set /p IP=TV box IP address (for example 192.168.1.50): 
for /f "tokens=1 delims=:" %%A in ("%IP%") do set "IP=%%A"

echo.
echo Connecting to the TV at %IP% ...  (accept the prompt on the TV, tick "Always allow")
set "OK="
for /l %%i in (1,1,30) do (
  if not defined OK (
    adb connect %IP%:5555 >nul 2>nul
    for /f %%S in ('adb -s %IP%:5555 get-state 2^>nul') do if "%%S"=="device" set "OK=1"
    if not defined OK timeout /t 2 /nobreak >nul
  )
)
if not defined OK ( echo Couldn't connect. Check the IP address and that Network debugging is on. & pause & exit /b 1 )

echo.
echo Installing %APK% ...
adb -s %IP%:5555 install -r -g "%APK%"
if errorlevel 1 ( echo Install failed. & pause & exit /b 1 )

echo.
echo Allowing PF Fireworks to open when the box turns on...
adb -s %IP%:5555 shell appops set %PKG% SYSTEM_ALERT_WINDOW allow >nul 2>nul
adb -s %IP%:5555 shell pm grant %PKG% android.permission.READ_MEDIA_VIDEO >nul 2>nul
adb -s %IP%:5555 shell pm grant %PKG% android.permission.READ_EXTERNAL_STORAGE >nul 2>nul

echo.
echo Starting PF Fireworks...
adb -s %IP%:5555 shell monkey -p %PKG% -c android.intent.category.LEANBACK_LAUNCHER 1 >nul 2>nul
adb disconnect %IP%:5555 >nul 2>nul

echo.
echo Done. The TV now shows PF Fireworks.
echo Next: scan the pairing code on the TV with the merchant's phone camera.
pause
