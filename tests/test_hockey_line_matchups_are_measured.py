"""Hockey's line matchups, measured off the shift charts the box keeps (engine/nhlmatchups; 8 December 2026).

The sims send each side's lines out by their own ice time; coaches match lines. Before the sims pair anything, the
box measures how much more often a line meets the other side's same line than chance, off every shift chart it
keeps. What these hold:

  * a night where both benches roll the same lines at the same time reads every line meeting its own number;
  * a night where the two rotations drift apart reads chance;
  * the job runs on Wednesdays and changes nothing.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import db as D                                 # noqa: E402
from engine import nhlmatchups as NM                       # noqa: E402

#: A line's shift in a cycle (seconds): line one out longest.
SHIFTS = (50, 45, 40, 35)


def _clock(s):
    return f"{int(s) // 60:02d}:{int(s) % 60:02d}"


def _team(code, offset=0, cycle_stretch=0):
    rows = []
    cycle = sum(SHIFTS) + cycle_stretch
    for per in (1, 2, 3):
        t = -offset
        while t < 1200:
            at = t
            for line, length in enumerate(SHIFTS):
                s, e = max(0, at), min(1200, at + length)
                if e > s:
                    for k in range(3):
                        rows.append({"typeCode": 517, "firstName": f"{code}{line + 1}", "lastName": "LCR"[k],
                                     "teamAbbrev": code, "startTime": _clock(s), "endTime": _clock(e),
                                     "period": per})
                at += length
            t += cycle
    return rows


def _setup(games):
    d = Path(tempfile.mkdtemp())
    conn = D.connect(str(d / "h.db"))
    logs = []
    for code in ("HOM", "AWY"):
        for line in range(4):
            for k in range(3):
                logs.append({"sport": "nhl", "season": 2025, "period": "2025-12-01", "game_id": "1",
                             "player": f"{code}{line + 1} {'LCR'[k]}", "team": code, "opponent": "X",
                             "position": "LCR"[k], "home": 1,
                             "market": "toi", "value": 15.0})
    D.upsert_player_logs(conn, logs)
    conn.commit()
    for gid, payload in games.items():
        (d / f"nhl_shifts_{gid}.json").write_text(json.dumps({"data": payload}))
    return conn, d


def test_benches_that_roll_together_meet_line_for_line():
    conn, d = _setup({"1": _team("HOM") + _team("AWY"), "2": _team("HOM") + _team("AWY")})
    doc = NM.measure(conn, cache_dir=d)
    assert doc["games"] == 2 and doc["seconds"] > 6000
    assert all(x > 2.5 for x in doc["own_over_chance"]), doc
    m = doc["matrix"]
    assert sum(m[i][j] for i in range(4) for j in range(4) if i != j) == 0, "never a line against another"
    assert "times chance" in NM.verdict(doc)


def test_rotations_that_drift_apart_read_chance():
    conn, d = _setup({"1": _team("HOM") + _team("AWY", offset=37, cycle_stretch=11),
                      "2": _team("HOM") + _team("AWY", offset=91, cycle_stretch=23)})
    doc = NM.measure(conn, cache_dir=d)
    assert doc["games"] == 2
    assert 0.6 <= doc["diagonal_over_chance"] <= 1.4, doc


def test_no_chart_kept_says_so_and_the_week_runs_it():
    conn, d = _setup({})
    doc = NM.measure(conn, cache_dir=d)
    assert doc["games"] == 0 and "no kept chart" in NM.verdict(doc)
    mt = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert '+ _spawn_module("engine.nhlmatchups", log))' in mt


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
