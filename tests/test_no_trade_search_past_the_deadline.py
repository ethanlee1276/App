"""A Sleeper league past its trade deadline runs no trade search.

The 2026-12-15 audit closed trades once a league's week is past `settings.trade_deadline`, and the desk did stop
showing them, but it still ran the whole search first and dropped the answer. Measured 2026-12-16 on two 16-man
rosters a rival, that search took 131 seconds for a twelve-team league on the code then live. By mid-December
most leagues are past their deadline, so nearly every desk paid it for nothing. Now the search is not run, and
the desk still says the deadline closed trades.

The real handler, over HTTP, with Sleeper's answers stood in (the harness of test_your_fantasy_lineup_live.py).
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def _desk(settings):
    import rendercheck
    import server
    from engine import db as DB
    from engine import fantasy_trade as FT
    from engine.sources import fetch as F
    sleeper = {
        "league/123456": {"name": "Sunday Crew", "roster_positions": ["QB", "WR", "BN"],
                          "scoring_settings": {"rec": 1, "rec_yd": 0.1, "pass_yd": 0.04}, "settings": settings},
        "league/123456/rosters": [{"roster_id": 1, "owner_id": "111", "players": ["p1", "p2"], "starters": ["p1", "p2"]},
                                  {"roster_id": 2, "owner_id": "222", "players": ["p3", "p4"], "starters": ["p3", "p4"]}],
        "league/123456/users": [{"user_id": "111", "display_name": "fan0"}, {"user_id": "222", "display_name": "Rival"}],
        "players/nfl": {"p1": {"first_name": "Josh", "last_name": "Allen", "position": "QB", "team": "BUF"},
                        "p2": {"first_name": "Ja'Marr", "last_name": "Chase", "position": "WR", "team": "CIN"},
                        "p3": {"first_name": "Joe", "last_name": "Burrow", "position": "QB", "team": "CIN"},
                        "p4": {"first_name": "Tee", "last_name": "Higgins", "position": "WR", "team": "CIN"}},
    }
    searched, kept = [], []

    def fake_fetch(url, cache_name, ttl=0, **kw):
        path = url.split("/v1/", 1)[1]
        if path not in sleeper:
            raise F.DataUnavailable(path)
        return json.dumps(sleeper[path])
    real = (F.fetch_text, DB.connect, FT.generate, server.Handler._remember_lineup_league)
    mem = real[1]
    F.fetch_text = fake_fetch
    DB.connect = lambda *a, **k: mem(":memory:")
    FT.generate = lambda *a, **k: searched.append(1) or []
    server.Handler._remember_lineup_league = lambda self, *a: kept.append(a)
    srv, port = rendercheck._serve()
    try:
        url = f"http://127.0.0.1:{port}/api/leaguedesk?platform=sleeper&league=123456&user=111"
        with urllib.request.urlopen(url, timeout=60) as r:
            got = json.loads(r.read())
    finally:
        srv.shutdown()
        F.fetch_text, DB.connect, FT.generate, server.Handler._remember_lineup_league = real
    return got, len(searched)


def test_past_the_deadline_no_search_runs_and_the_desk_says_why():
    got, searched = _desk({"leg": 15, "trade_deadline": 11})
    assert searched == 0, f"the trade search ran {searched} time(s) for a league past its deadline"
    assert got["trades"] == [] and got["trade_summary"]["closed_after_week"] == 11, got.get("trade_summary")


def test_before_the_deadline_the_search_runs():
    got, searched = _desk({"leg": 10, "trade_deadline": 11})
    assert searched == 1, searched
    assert "closed_after_week" not in got["trade_summary"], got["trade_summary"]


def test_a_league_without_a_deadline_still_trades():
    got, searched = _desk({"leg": 15, "trade_deadline": 99})
    assert searched == 1, searched


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
