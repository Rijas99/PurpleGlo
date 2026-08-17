@echo off
cd /d "%~dp0"
echo.
echo PurpleGlo robot server  (WebSocket port 12345)
echo Keep this window open while the booth is live.
echo.
python glambot_tcp.py
if errorlevel 1 (
  echo.
  echo glambot_tcp.py failed. Install Python and tick "Add to PATH".
  pause
)
