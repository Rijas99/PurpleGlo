# Booth Experience Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build visitor start/game pages plus a corner-unlocked developer console over the existing WebSocket robot server, using the UI folder video and logos.

**Architecture:** Static HTML/CSS/JS served from the booth PC. Browser orchestrates existing commands (`stop`, `e`, `freehome`, pattern keys). Shared `ws.js` + `storage.js` + `booth.css`. No robot protocol rewrite.

**Tech Stack:** HTML5, CSS, vanilla JS, WebSocket to `glambot_tcp.py` port 12345, localStorage.

## Global Constraints

- Pattern speeds stay at existing 30% defaults in server
- Start Game disabled until `HOME COMPLETED` or `FREE_HOME COMPLETED`
- Game pool only: `risedip`, `sway`, `cross`, `triangle`, `bottomcurve`
- Timer end: hard `stop` → `freehome` → `index.html`
- Soft Stop: `stop` → `freehome` → `index.html`
- E-Stop: `e` only (no auto freehome)
- BG video: muted, loop, playsinline, autoplay
- Form fields optional; save locally
- Corner unlock: top-left, 5 taps / 2s → `console.html`
- No external JS libraries

## File structure

| Path | Responsibility |
|------|----------------|
| `assets/media/BG.mp4` | Copied background video |
| `assets/images/*` | Copied logos |
| `css/booth.css` | Shared booth shell styles |
| `js/storage.js` | localStorage sessions |
| `js/ws.js` | WebSocket connect/reconnect/send/onMessage |
| `js/dev-unlock.js` | Corner multi-tap → console |
| `index.html` | Registration start page |
| `game.html` | Game + safety + orchestration |
| `console.html` | Dev pattern tester (from pattern_tester) |
| `pattern_tester.html` | Redirect to console.html |

---

### Task 1: Assets + shared CSS/JS

- [ ] Copy UI media into `assets/`
- [ ] Create `css/booth.css` (video shell, forms, game, safety)
- [ ] Create `js/storage.js`, `js/ws.js`, `js/dev-unlock.js`
- [ ] Verify assets exist and paths resolve

### Task 2: Start page (`index.html`)

- [ ] Build registration UI with BG video + logos
- [ ] Submit saves session and navigates to `game.html`
- [ ] Wire corner unlock

### Task 3: Game page (`game.html`)

- [ ] UI: Start, timer, status, Soft Stop, E-Stop, connection
- [ ] Home gate from WS messages
- [ ] 60s random pattern loop (1–2 repeats)
- [ ] Timer end + Soft Stop paths
- [ ] Corner unlock

### Task 4: Console + redirect

- [ ] Create `console.html` from pattern_tester (shared assets optional)
- [ ] Redirect `pattern_tester.html` → `console.html`
- [ ] Smoke: open pages via `python -m http.server`

---
