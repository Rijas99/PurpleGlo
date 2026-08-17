# PurpleGlo booth — how to run

This is a web app. Keep this folder together. Do not rename files inside.

## Start (event PC)

1. Install Python and tick **Add to PATH**.
2. Double-click **`start-booth.bat`** — leave that window open.
3. Double-click **`start-robot.bat`** — leave that window open too (needed for the arm).
4. Open the booth in a browser. Do **not** double-click `index.html`.

| What | URL |
| --- | --- |
| Live on this PC (tablet layout + robot) | http://localhost:8765/index.html?preview=1 |
| Tablet on booth Wi-Fi | http://THIS-PC-IP:8765/ |
| Guest list | http://localhost:8765/events.html |
| Robot console | http://localhost:8765/console.html |

`?demo=1` is UI-only. The robot will not move.

On the tablet: open the tablet URL, then **Add to Home Screen** so it launches fullscreen.

## Guest data (this PC, not the browser)

When someone taps **Continue**, the row is written immediately to:

- `data\guests.json`
- `data\guests.csv`

Killing the server and starting it again does **not** clear those files.

If Continue cannot write to disk, the game will not start and you will see an alert. That means `start-booth.bat` is not running, or the page was not opened from `http://localhost:8765/`.

View / export: http://localhost:8765/events.html

## Robot

Default WebSocket host is `192.168.4.10` port `12345`. Change it in the console if this PC is the robot host.

Restart on the game page sends: **stop → release (`r`) → home (`h`)**.
