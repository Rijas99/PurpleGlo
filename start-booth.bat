@echo off
cd /d "%~dp0"
echo.
echo PurpleGlo booth
echo.
echo LIVE (robot + tablet layout on this PC):
echo   http://localhost:8765/index.html?preview=1
echo TABLET (same Wi-Fi):
echo   http://THIS-PC-IP:8765/
echo GUEST LIST:
echo   http://localhost:8765/events.html
echo ROBOT CONSOLE:
echo   http://localhost:8765/console.html
echo.
echo Guest data is saved on this PC:
echo   data\guests.json
echo   data\guests.csv
echo.
echo Also run start-robot.bat if the arm should move.
echo.
python booth_server.py
if errorlevel 1 (
  echo.
  echo booth_server.py failed. Guest files will NOT be saved.
  echo Install Python and tick "Add to PATH", then run this again.
  pause
)
