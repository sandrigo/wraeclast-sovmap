#!/usr/bin/env bash
# Starts Wraeclast SovMap locally and opens it in the browser.
cd "$(dirname "$0")"
PORT="${PORT:-8787}"
( sleep 1; xdg-open "http://127.0.0.1:$PORT" >/dev/null 2>&1 || open "http://127.0.0.1:$PORT" >/dev/null 2>&1 ) &
exec python3 server.py --port "$PORT" "$@"
