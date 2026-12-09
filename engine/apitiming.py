"""How long the site's answers take, route by route: the p50 and p95 of each one's last answers.

The December 2026 audit (docs/QELLYS_FULL_AUDIT_PROMPT.md, section 3: "p95 latency per endpoint (add timing where
there's none)"). Every /api/ answer already says its own time in a Server-Timing header (server.py `_send`: `all`,
`cpu`, `proc`), which a reader's browser sees and nothing on the box kept. This keeps the last KEEP answers' times
for each route in memory and the heartbeat carries their p50, p95 and slowest (launch.py, `api`), so a slow route is
a number on the public heartbeat and a warning in the live check (engine/livecheck `_api`), not a feeling.

WHAT A ROUTE IS. `/api/` and the word after it; a league's own routes keep the league and their word
(`/api/nba/recommendations`). A player's name, a game's id or a file name never rides: `/api/player/<slug>` counts
under `/api/player`, `/api/board/nba.json` under `/api/board`. Names and milliseconds only; nothing about who asked.

Memory only, since the process started (`since`): a restart starts the count again. Never raises into an answer.
"""
from __future__ import annotations

import math
import threading
import time
from collections import deque

#: The answers kept for each route, newest last.
KEEP = 400
#: The routes the heartbeat names, the busiest first.
TOP = 24
#: The leagues whose routes keep their second word.
LEAGUES = frozenset({"nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl", "ufc"})

_lock = threading.Lock()
_times: dict = {}
_count: dict = {}
_since = time.time()


def route_of(path: str) -> str:
    """The route an answer counts under, or "" for a path outside /api/."""
    parts = [p for p in str(path or "").split("?", 1)[0].split("#", 1)[0].split("/") if p]
    if len(parts) < 2 or parts[0] != "api":
        return ""
    head = parts[1].lower()
    if head in LEAGUES and len(parts) > 2 and parts[2].replace("_", "").isalpha():
        return f"/api/{head}/{parts[2].lower()}"
    return f"/api/{head}" if head.replace("_", "").replace("-", "").isalpha() else "/api/?"


def record(path: str, ms: float) -> None:
    """One answer's time. Never raises."""
    try:
        route = route_of(path)
        if not route:
            return
        v = float(ms)
        if v != v or v < 0:
            return
        with _lock:
            dq = _times.get(route)
            if dq is None:
                dq = _times[route] = deque(maxlen=KEEP)
            dq.append(v)
            _count[route] = _count.get(route, 0) + 1
    except Exception:  # noqa: BLE001 — a measurement never costs an answer
        return


def _rank(sorted_ms: list, q: float) -> float:
    """The nearest-rank quantile of an ascending list: the value at rank ceil(q * N)."""
    if not sorted_ms:
        return 0.0
    k = max(0, min(len(sorted_ms) - 1, math.ceil(q * len(sorted_ms)) - 1))
    return sorted_ms[k]


def summary(top: int = TOP) -> dict:
    """``{"since": epoch, "routes": {route: {"n", "kept", "p50", "p95", "max"}}}``: every answer counted since the
    process started (``n``), and the quantiles of the last ``kept`` (at most KEEP), the busiest ``top`` routes."""
    with _lock:
        snap = {r: (list(dq), _count.get(r, 0)) for r, dq in _times.items()}
    busiest = sorted(snap.items(), key=lambda kv: (-kv[1][1], kv[0]))[:top]
    routes = {}
    for route, (vals, n) in busiest:
        vals.sort()
        routes[route] = {"n": n, "kept": len(vals), "p50": round(_rank(vals, 0.50)), "p95": round(_rank(vals, 0.95)),
                         "max": round(vals[-1]) if vals else 0}
    return {"since": int(_since), "routes": routes}


def reset() -> None:
    """Forget every answer (tests)."""
    global _since
    with _lock:
        _times.clear()
        _count.clear()
        _since = time.time()
