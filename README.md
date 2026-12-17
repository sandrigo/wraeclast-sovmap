# Wraeclast SovMap

Live sovereignty map for the Path of Exile 2 league **Conquerors of Wraeclast**, built on the public castle API
(`https://web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast`).

## Deploy on Vercel

Import this repository in Vercel, no settings needed (no build step, framework preset "Other").

* `index.html` is the whole app (HTML, CSS, JS, embedded map image)
* `api/castles.js` is a serverless proxy for the API (the API sends no CORS headers); the CDN caches it for 10 s
* On Vercel, history, replay frames and the event log are stored in each visitor's browser (localStorage)
  and only grow while the page is open

## Run locally

```bash
./start.sh            # opens http://127.0.0.1:8787
# or: python3 server.py --port 8787 --interval 30
```

Only Python 3 is required, no packages. The local server also records in the background, even with no browser open:
`data/snapshots.jsonl` (full state per API update, used by the replay), `data/history.jsonl` (faction history),
`data/events.jsonl` (ownership and flag changes), `data/latest.json` (last state, offline fallback).

`index.html` also opens directly by double-click. Live data then only works through a CORS proxy
(*Filters → Data source*), or drop a saved API JSON file onto the page.

## Features

* **Map**: each castle owns a Voronoi territory with realm borders, province lines, roads and animated front lines
* **Map modes**: Realm · Capture age · Commanders · Strength · Threat (heat colouring with scale)
* **Replay timeline**: scrub or play back every recorded API update (← → and space work too)
* **My Realm**: set your account and faction to highlight your castles (★), with toasts, desktop notifications
  and a war horn when you lose or win a castle, come under attack, or (optionally) your faction loses one
* **War Room**: most vulnerable castles of a faction and the best targets next to it (heuristic scores)
* **Activity**: captures per hour over the last 48 h, captures by hour of day, castles per faction over time
* Balance of power, recent captures, live log, leaderboard, deep link `/#43`

Known flag names so far: `UnderAttack`. Anything containing "blood"/"moon" is treated as Blood Moon.

Block coordinates are atlas positions, not geography. The Wraeclast map underlay is decorative only.

## Disclaimer

Wraeclast SovMap is an unofficial, fan-made tool. It is not affiliated with, endorsed, sponsored or approved by
Grinding Gear Games. Path of Exile, Wraeclast and all related names, logos and artwork are trademarks or property
of Grinding Gear Games. Castle data comes from the public Conquerors of Wraeclast API and may be delayed or incomplete.
