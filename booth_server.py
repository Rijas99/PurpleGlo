#!/usr/bin/env python3
"""PurpleGlo booth static server + durable guest log on disk.

Serves the booth UI and writes every guest to:
  data/guests.json
  data/guests.csv

Browser cache clears do not delete these files.
"""

from __future__ import annotations

import csv
import json
import threading
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
JSON_PATH = DATA_DIR / "guests.json"
CSV_PATH = DATA_DIR / "guests.csv"
PORT = 8765

COLS = [
    "id",
    "event",
    "name",
    "email",
    "mobile",
    "savedAt",
    "startedAt",
    "endedAt",
    "score",
    "endReason",
    "played",
]

_lock = threading.Lock()


def ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def read_guests() -> list:
    ensure_data_dir()
    if not JSON_PATH.exists():
        return []
    try:
        data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def write_guests(rows: list) -> None:
    ensure_data_dir()
    JSON_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    with CSV_PATH.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLS, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            out = {k: row.get(k, "") for k in COLS}
            if isinstance(out.get("played"), bool):
                out["played"] = "true" if out["played"] else "false"
            writer.writerow(out)


def upsert_guest(entry: dict) -> dict:
    if not isinstance(entry, dict):
        raise ValueError("guest must be an object")
    gid = str(entry.get("id") or "").strip()
    if not gid:
        raise ValueError("guest id required")

    with _lock:
        rows = read_guests()
        updated = None
        for i, row in enumerate(rows):
            if row and str(row.get("id") or "") == gid:
                merged = dict(row)
                merged.update(entry)
                rows[i] = merged
                updated = merged
                break
        if updated is None:
            rows.insert(0, entry)
            updated = entry
        write_guests(rows)
        return updated


class BoothHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")

    def _json(self, code: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self._cors()
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._cors()
        self.end_headers()

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/guests":
            with _lock:
                rows = read_guests()
            self._json(HTTPStatus.OK, {"ok": True, "guests": rows, "path": str(JSON_PATH)})
            return
        if path in ("/api/guests.csv", "/data/guests.csv"):
            with _lock:
                if not CSV_PATH.exists():
                    write_guests(read_guests())
                raw = CSV_PATH.read_bytes() if CSV_PATH.exists() else b"id,event,name,email,mobile,savedAt,startedAt,endedAt,score,endReason,played\n"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="purpleglo-guests.csv"')
            self.send_header("Content-Length", str(len(raw)))
            self._cors()
            self.end_headers()
            self.wfile.write(raw)
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in ("/api/guest", "/api/guests"):
            self.send_error(HTTPStatus.NOT_FOUND, "Not found")
            return
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
            entry = payload.get("guest", payload)
            saved = upsert_guest(entry)
            self._json(HTTPStatus.OK, {"ok": True, "guest": saved, "file": str(JSON_PATH)})
        except Exception as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})

    def log_message(self, fmt: str, *args) -> None:
        # Keep console readable during events.
        msg = fmt % args
        if "/api/" in msg or "code 404" in msg:
            super().log_message(fmt, *args)


def main() -> None:
    ensure_data_dir()
    if not JSON_PATH.exists():
        write_guests([])
    server = ThreadingHTTPServer(("0.0.0.0", PORT), BoothHandler)
    print()
    print("PurpleGlo booth server")
    print(f"  UI:     http://localhost:{PORT}/")
    print(f"  Guests: {JSON_PATH}")
    print(f"  CSV:    {CSV_PATH}")
    print(f"  API:    http://localhost:{PORT}/api/guests")
    print()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
