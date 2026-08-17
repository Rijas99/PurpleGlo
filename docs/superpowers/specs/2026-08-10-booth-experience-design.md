# Basketball Robot Booth Experience — Design

# Status: Approved 2026-08-10

**Date:** 2026-08-10  
**Status:** Approved  
**Scope:** Visitor web UI + game orchestration over existing `glambot_tcp.py` WebSocket

---

## Goal

Tablet-friendly booth experience on the same LAN as the robot PC:

1. Registration (optional fields) → Game page  
2. Start Game only when robot is confirmed at home  
3. 60s random pattern show, then auto Free Home and return to start  
4. Soft Stop / E-Stop always reachable  
5. Hidden developer console with full pattern tester controls  

Do **not** rewrite the robot JSON protocol. Prefer small server additions only if needed for game orchestration; otherwise orchestrate from the browser using existing commands.

---

## Assets

From `UI/_File/_File/`:

| Asset | Path |
|-------|------|
| Background video | `Media/BG.mp4` (~14 MB) |
| Logos | `Images/logo.png`, `Images/Logo Icon - With Glow.png`, `Media/Purpleglo Logo with black glow.png` |

All visitor pages share the same shell: full-bleed muted looping `BG.mp4` + logo branding + high-contrast controls.

**Tablet note:** Serve pages over HTTP from the PC (not `file://`) so video and WebSocket behave reliably. Video is local — network load is WebSocket only; video stutter is a device/decode issue, not robot traffic.

---

## Pages (separate HTML)

| Page | File | Role |
|------|------|------|
| Start | `index.html` | Registration + entry |
| Game | `game.html` | Start Game, timer, safety, orchestration |
| Dev console | `console.html` | Current `pattern_tester.html` capability (patterns, poses, TEST ALL, host) |

Shared: `css/booth.css`, `js/ws.js` (connection + reconnect), `js/storage.js` (localStorage).

Copy/reference UI media under something like `assets/` for clean relative URLs.

---

## Page 1 — Start (`index.html`)

- Full-screen BG video: `autoplay` `muted` `loop` `playsinline`
- Branding (PurpleGlo / hoop logo)
- Fields (not mandatory): Name, Email, Mobile
- **Submit** → save to localStorage → navigate to `game.html`
- Empty submit still allowed (guest session)
- Soft corner affordance only on game/console (or all pages) for dev unlock — see Dev console

### Local storage schema

```json
{
  "name": "",
  "email": "",
  "mobile": "",
  "savedAt": "ISO-8601",
  "sessions": [ { "name": "", "email": "", "mobile": "", "savedAt": "..." } ]
}
```

Keep last ~50 sessions in an array; overwrite oldest if needed. No server upload in this phase.

---

## Page 2 — Game (`game.html`)

### Visible UI

- Same BG video shell
- Large **Start Game** button
- Countdown / remaining time (60s) while playing
- Status line (e.g. “Waiting for home…”, “Playing: SWAY”, “Returning home…”)
- **Soft Stop** (amber) — always enabled when connected
- **E-Stop** (red) — always enabled when connected
- Connection dot + optional host field (default `192.168.4.10`)

### Home gate (Start enable rule)

- `atHome = false` after connect, after Soft Stop / E-Stop / game end until Free Home (or Home) **COMPLETED**
- **Start Game disabled** until `atHome === true`
- Operator uses **Free Home** from Dev console (or Home) before first visitor if needed after boot
- Listening for server replies: `FREE_HOME COMPLETED` or `HOME COMPLETED` → `atHome = true` and enable Start
- Any pattern `started` / movement / emergency / stop → `atHome = false` and disable Start until home again

### Game start

When Start is pressed and `atHome`:

1. Persist optional form snapshot already saved on Submit (or refresh session timestamp)
2. Set `gameActive = true`, start **60s** wall-clock timer
3. Disable Start for the duration
4. Begin pattern loop (below)
5. Do **not** auto Free Home at start — home was already required to enable Start

### Pattern pool (random)

Only these commands (existing server keys):

| UI name | Command |
|---------|---------|
| Rise-Dip | `risedip` |
| Sway | `sway` |
| Cross | `cross` |
| Triangle | `triangle` |
| Bottom Curve 3D | `bottomcurve` |

### Pattern loop (while time remaining and game active)

1. Pick a pattern uniformly at random from the pool  
2. Pick repeat count randomly: **1 or 2**  
3. Send command; wait for `COMPLETED` or `FAILED OR INTERRUPTED`  
4. If still active and time left and repeat count remaining, send **same** pattern again and wait  
5. Else go to step 1 with a new random pick  
6. Do not queue ahead — one command at a time (server rule)

Avoid immediately repeating the exact same pattern for the *next* pick when possible (soft shuffle), but not required for v1.

### Timer expiry (hard stop path)

When remaining time hits 0:

1. Send `stop` (hard interrupt)
2. Wait for `STOP COMPLETED` (or short timeout)
3. Send `freehome`
4. Wait for `FREE_HOME COMPLETED` or failure (operator may use console on failure — accepted)
5. `gameActive = false`, navigate to `index.html`

### Soft Stop

1. If game active or movement running: send `stop`
2. Wait for stop acknowledgement (best effort)
3. Send `freehome`
4. On Free Home COMPLETED (or after timeout): navigate to `index.html`
5. Start remains disabled until home COMPLETED (if still on game page during wait)

### E-Stop

1. Send `e`
2. Show emergency banner
3. Do **not** auto Free Home (requires Release + Free Home from console — existing server policy)
4. Disable Start until `FREE_HOME`/`HOME` COMPLETED after release/home cycle
5. Prefer staying on game page with clear “use console / release then Free Home” hint; corner unlock to console

### WebSocket

- Protocol: existing plain-text commands on `ws://<host>:12345`
- Auto-reconnect every ~3s if dropped
- On disconnect mid-game: stop local timer orchestration, show error, keep Stop/E-Stop attempts if reconnect succeeds; do not assume robot state
- Prefer single shared socket helper used by game + console

---

## Page 3 — Dev console (`console.html`)

- Port of current `pattern_tester.html` (patterns, single poses, TEST ALL, host, log, Stop / E / Release)
- Unlocked by **corner multi-tap** (e.g. top-left, 5 taps within 2s) from game or start page → `console.html`
- From console, Free Home / Home used to arm Start on game page (operator workflow after boot)
- Keep `pattern_tester.html` as alias or replace with redirect to `console.html` to avoid duplication (implementation choice)

---

## Server (`glambot_tcp.py`)

**Preferred:** no new robot motion APIs — browser orchestrates `stop`, `freehome`, and pattern commands.

**Optional small additions** (only if needed during implementation):

- Ensure `freehome` / `bottomcurve` remain registered (already present)
- No change to boot sanitize / home-after-release rules

Game logic lives in `game.html` / shared JS so booth timing stays adjustable without robot redeploys beyond reconnect.

---

## Safety summary

| Control | Behavior |
|---------|----------|
| Start | Disabled until home confirmed |
| Soft Stop | Always reachable → stop → Free Home → start page |
| E-Stop | Always reachable → emergency; no auto-home |
| Timer end | Hard stop → Free Home → start page |
| Speed | Existing pattern speeds (30% test defaults) unchanged unless operator changes later |

---

## Out of scope (this phase)

- Cloud / CRM upload of leads  
- Score / basketball detection / hoop sensors  
- Changing pattern coordinates  
- Unity TCP client changes  

---

## Acceptance criteria

1. Tablet on same LAN opens start page with looping muted BG video and logos  
2. Optional form saves locally; Submit opens game page  
3. Start Game disabled until Free Home or Home COMPLETED over WebSocket  
4. 60s game runs random patterns from the five-command pool, 1–2 repeats each  
5. Timer end: stop → freehome → return to start  
6. Soft Stop: stop → freehome → return to start  
7. E-Stop always available; Start blocked until home again  
8. Corner multi-tap opens developer console with full tester controls  
9. WebSocket reconnects after drop; no multi-command queueing  

---

## Open implementation notes (non-blocking)

- Exact corner tap region and tap count (default: top-left, 5 taps / 2s)  
- Whether `pattern_tester.html` redirects to `console.html`  
- HTTP static server one-liner for booth PC (document in README later)
