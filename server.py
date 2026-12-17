#!/usr/bin/env python3
"""
Wraeclast SovMap – local server for the Conquerors of Wraeclast dashboard (Python standard library only).

* serves index.html
* /api/castles  -> proxy to the official API (avoids CORS, short cache)
* /api/events   -> locally detected captures (from data/events.jsonl)
* /api/history  -> faction history (from data/history.jsonl)
* /api/snapshots?since=T -> full compact states for the replay timeline

A background thread polls the API, stores every new state as a snapshot
and detects ownership changes, even when no browser is open.

Usage:  python3 server.py  [--port 8787] [--interval 30]
"""
import argparse
import json
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

API_URL = "https://web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast"
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
HISTORY = DATA / "history.jsonl"
EVENTS = DATA / "events.jsonl"
LATEST = DATA / "latest.json"
SNAPS = DATA / "snapshots.jsonl"  # full compact state per API update → replay

DATA.mkdir(exist_ok=True)

_lock = threading.Lock()
_cache = {"ts": 0.0, "raw": None}
CACHE_SECONDS = 8  # the API itself sends max-age=8


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_api():
    req = urllib.request.Request(
        API_URL,
        headers={"User-Agent": "conquerors-dashboard/1.0", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return r.read()


def summarize(castles):
    out = {}
    for c in castles:
        f = c.get("faction") or "Unknown"
        s = out.setdefault(f, {"castles": 0, "commanders": 0})
        s["castles"] += 1
        s["commanders"] += int(c.get("commanders") or 0)
    return out


def compact(payload):
    """One line per API update: [index, faction, account, commanders, strength, captured, flags]."""
    return {
        "t": (payload.get("meta") or {}).get("last_update") or now_iso(),
        "c": [[c.get("index"), c.get("faction"), c.get("account"), c.get("commanders"),
               c.get("relative_strength"), c.get("captured"), c.get("flags") or {}]
              for c in payload.get("data") or []],
    }


def append_snapshot(payload):
    with open(SNAPS, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(compact(payload), ensure_ascii=False, separators=(",", ":")) + "\n")


def load_previous():
    if LATEST.exists():
        try:
            return json.loads(LATEST.read_text("utf-8"))
        except Exception:
            return None
    return None


def record(raw):
    """Stores a new state and writes events for ownership changes."""
    try:
        payload = json.loads(raw)
    except Exception:
        return
    castles = payload.get("data") or []
    last_update = (payload.get("meta") or {}).get("last_update")
    prev = load_previous()
    if prev and (prev.get("meta") or {}).get("last_update") == last_update:
        return  # nothing new

    events = []
    if prev:
        old = {c["index"]: c for c in prev.get("data") or []}
        for c in castles:
            o = old.get(c["index"])
            if o is None:
                continue
            if o.get("account") != c.get("account") or o.get("faction") != c.get("faction"):
                events.append({
                    "type": "capture",
                    "detected": now_iso(),
                    "index": c["index"],
                    "captured": c.get("captured"),
                    "from_faction": o.get("faction"),
                    "from_account": o.get("account"),
                    "to_faction": c.get("faction"),
                    "to_account": c.get("account"),
                })
            ofl, nfl = o.get("flags") or {}, c.get("flags") or {}
            if ofl != nfl:
                events.append({
                    "type": "flags",
                    "detected": now_iso(),
                    "index": c["index"],
                    "faction": c.get("faction"),
                    "account": c.get("account"),
                    "from_flags": ofl,
                    "to_flags": nfl,
                })

    if prev and not SNAPS.exists():
        append_snapshot(prev)  # seed the replay with the last known state
    append_snapshot(payload)
    with open(HISTORY, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"t": last_update or now_iso(), "factions": summarize(castles)}) + "\n")
    if events:
        with open(EVENTS, "a", encoding="utf-8") as fh:
            for e in events:
                fh.write(json.dumps(e, ensure_ascii=False) + "\n")
    LATEST.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")
    if events:
        print(f"[{now_iso()}] {len(events)} new events")


def get_castles():
    with _lock:
        if _cache["raw"] and time.time() - _cache["ts"] < CACHE_SECONDS:
            return _cache["raw"]
    raw = fetch_api()
    with _lock:
        _cache.update(ts=time.time(), raw=raw)
        record(raw)
    return raw


def tail_jsonl(path, n):
    if not path.exists():
        return []
    lines = path.read_text("utf-8").splitlines()[-n:]
    out = []
    for ln in lines:
        try:
            out.append(json.loads(ln))
        except Exception:
            pass
    return out


def poller(interval):
    while True:
        try:
            get_castles()
        except Exception as e:  # network error etc. – just keep going
            print(f"[{now_iso()}] poll failed: {e}")
        time.sleep(interval)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):
        pass  # stay quiet

    def _json(self, body, status=200):
        if not isinstance(body, (bytes, bytearray)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path == "/api/castles":
            try:
                return self._json(get_castles())
            except Exception as e:
                prev = load_previous()
                if prev:  # offline fallback: last stored state
                    prev["stale"] = True
                    return self._json(prev)
                return self._json({"error": str(e)}, 502)
        if url.path == "/api/events":
            n = int((q.get("n") or ["200"])[0])
            return self._json(list(reversed(tail_jsonl(EVENTS, n))))
        if url.path == "/api/snapshots":
            since = (q.get("since") or [""])[0]
            n = int((q.get("n") or ["5000"])[0])
            snaps = [s for s in tail_jsonl(SNAPS, n) if s.get("t", "") > since]
            return self._json(snaps)
        if url.path == "/api/history":
            n = int((q.get("n") or ["2000"])[0])
            return self._json(tail_jsonl(HISTORY, n))
        if url.path in ("/", "/index.html", "/dashboard.html"):
            body = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        self.send_error(404)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--interval", type=int, default=30, help="poll interval in seconds")
    args = ap.parse_args()

    threading.Thread(target=poller, args=(args.interval,), daemon=True).start()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Wraeclast SovMap running at http://{args.host}:{args.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
