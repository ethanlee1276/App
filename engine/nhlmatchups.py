"""Who plays against whom in hockey: the matchups measured off the shift charts the box keeps (8 December 2026).

The hockey sims put each side's lines on the ice by their own ice time and never ask who the other side sent out
(engine/simrink: a unit's attempts read the attacking unit only). Coaches match lines, the home coach with the last
change most of all, so a top line may face the other top line far more often than chance. Whether it does, and how
much, is the first thing to measure before the sims pair anything (docs/SIM_DATA_AUDIT.md, hockey's line matchups).

THE DATA IS ALREADY ON THE BOX. The board reads each team's newest games' shift charts for its lines
(engine/nhl/lines) and keeps every chart it reads for thirty days (engine/sources/nhlshifts: data/cache/
nhl_shifts_<game>.json). Here every kept chart is read again: each side's forward lines that night (engine/nhl/lines,
off the night's own shifts, line one the most ice), then each second of regulation, which of the home side's lines
and which of the visitors' were out (two of a line's three forwards on the ice). The seconds both were out fill a
matrix, and each cell is set beside what chance alone would give it (its row's share times its column's).

``measure`` returns the matrix and how much more often each line meets its own number than chance; ``main`` saves it
(data/cache/nhl_matchups.json) and prints one line for the heartbeat (the Wednesday batch, engine/maintenance). It
measures and changes nothing.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "cache"
OUT_PATH = CACHE / "nhl_matchups.json"
LINES = 4
REG_S = 3600


def positions(conn, since: str | None = None) -> dict:
    """{player: position} off the NHL logs from ``since`` on (a kept chart is thirty days old at most)."""
    q, args = "SELECT player, position FROM player_game_logs WHERE sport='nhl' AND position != ''", []
    if since:
        q += " AND period >= ?"
        args.append(since)
    return {name: pos for name, pos in conn.execute(q + " ORDER BY period", args)}


def _on(lines: list, team: dict) -> list:
    """Per second of regulation, the forward line (0-based, by ice time) with two of its three on the ice, or -1."""
    count = [[0] * REG_S for _ in lines]
    for i, grp in enumerate(lines):
        for name in grp["players"]:
            for s, e in team.get(name) or []:
                for t in range(max(0, int(s)), min(REG_S, int(e))):
                    count[i][t] += 1
    out = [-1] * REG_S
    for t in range(REG_S):
        for i in range(len(lines)):
            if count[i][t] >= 2:
                out[t] = i
                break
    return out


def game_matrix(shifts: dict, pos: dict, home: str | None = None) -> list | None:
    """The night's LINES x LINES seconds, home lines down, visitors across (``home``: the home side's code; the
    first side listed when not given). None when a side has fewer than LINES lines."""
    from .nhl import lines as L
    teams = list(shifts)
    if len(teams) != 2:
        return None
    if home in teams:
        teams = [home] + [t for t in teams if t != home]
    sides = []
    for t in teams:
        ln = L.build([shifts[t]], pos).get("forwards") or []
        if len(ln) < LINES:
            return None
        sides.append(_on(ln[:LINES], shifts[t]))
    m = [[0] * LINES for _ in range(LINES)]
    for a, b in zip(*sides):
        if a >= 0 and b >= 0:
            m[a][b] += 1
    return m


def measure(conn, cache_dir: Path | None = None, homes: dict | None = None) -> dict:
    """Every kept chart's matrix summed, and each line's meeting with its own number over chance."""
    import datetime as _dt
    from .sources.nhlshifts import parse_shifts
    pos = positions(conn, (_dt.date.today() - _dt.timedelta(days=75)).isoformat() if cache_dir is None else None)
    tot = [[0] * LINES for _ in range(LINES)]
    games = 0
    for f in sorted(Path(cache_dir or CACHE).glob("nhl_shifts_*.json")):
        try:
            shifts = parse_shifts(json.loads(f.read_text()))
        except (OSError, ValueError):
            continue
        gid = f.stem.rsplit("_", 1)[-1]
        m = game_matrix(shifts, pos, (homes or {}).get(gid))
        if m is None:
            continue
        games += 1
        for i in range(LINES):
            for j in range(LINES):
                tot[i][j] += m[i][j]
    n = sum(map(sum, tot))
    out = {"games": games, "seconds": n, "matrix": tot}
    if not n:
        return out
    rows = [sum(r) / n for r in tot]
    cols = [sum(tot[i][j] for i in range(LINES)) / n for j in range(LINES)]
    out["own_over_chance"] = [round(tot[i][i] / (rows[i] * cols[i] * n), 3) if rows[i] * cols[i] else None
                              for i in range(LINES)]
    diag = sum(tot[i][i] for i in range(LINES))
    exp = sum(rows[i] * cols[i] for i in range(LINES)) * n
    out["diagonal_over_chance"] = round(diag / exp, 3) if exp else None
    return out


def verdict(doc: dict) -> str:
    if not doc.get("seconds"):
        return f"nhl matchups: no kept chart read ({doc.get('games', 0)} games)"
    own = ", ".join(f"F{i + 1} {x}" for i, x in enumerate(doc["own_over_chance"]))
    return (f"nhl matchups: {doc['games']} games; a line meets the other side's same line {own} times chance "
            f"(all four together {doc['diagonal_over_chance']})")


def main(argv=None) -> int:
    from .db import DEFAULT_DB, read_only
    try:
        conn = read_only(DEFAULT_DB)
    except Exception as exc:                              # noqa: BLE001
        print(f"nhl matchups: no history ({type(exc).__name__}: {exc})")
        return 0
    doc = measure(conn)
    tmp = OUT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1))
    os.replace(tmp, OUT_PATH)
    print(verdict(doc))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
