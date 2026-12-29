"""Every pick a build writes down says how long before its game it was written.

Found 29 December 2026 on the proof page (web/data/witness.json), which lists each sealed pick with the minutes from its
writing to its game: half the NBA's picks of the last 45 days had none (11,814 of 23,794), a third of college football's
(2,801 of 8,869), half of college basketball's (816 of 1,678) and a fifth of the NHL's (3,291 of 16,193). Two causes:

* the journal works the minutes out from the games of the board it is handed, and the NBA's and college football's builds
  handed it their picks without the games;
* the near-miss book and the stale-line flags never wrote the minutes down at all.

It is more than a missing number. The same start time is how the journal refuses a pick on a game under way
(`ledger.in_play_reason`), so a row with no clock of its own, handed over without its games, was never asked.

Standard library only; runs on Python 3.9.
"""

import ast
import datetime as dt
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger as L                                 # noqa: E402

#: The journal's writers that read the start off the games they are handed.
WRITERS = ("log_recommendations", "log_longshots", "log_most_likely", "log_prop_near_misses", "log_stale_flags")


def _iso(minutes):
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _journal():
    return L.connect(str(Path(tempfile.mkdtemp()) / "l.db"))


def _games(minutes):
    return [{"home": "ATL", "away": "DET", "kickoff": _iso(minutes), "date": "2026-12-29"}]


def _prop(**kw):
    """A row as the NBA's build hands it over: the man, the market and the price, and no clock."""
    return dict({"player": "Test Guard", "team": "ATL", "market": "reb", "side": "OVER", "line": 5.5, "book": "fanduel",
                 "odds": -110, "projection": 6.4, "hit_prob": 0.60, "edge": 0.05, "confidence": 6.0, "grade": "Play",
                 "stake_units": 1.0, "recommended": True}, **kw)


def _payload(minutes, **kw):
    return dict({"sport": "nba", "date": "2026-12-29", "games": _games(minutes)}, **kw)


def _minutes(conn):
    return [r[0] for r in conn.execute("SELECT lead_min FROM bets ORDER BY id")]


#: Each writer with one row that has no clock, as a build hands it.
CASES = {
    "log_recommendations": lambda m: _payload(m, recommendations=[_prop()]),
    "log_most_likely": lambda m: _payload(m, most_likely=[_prop(model_prob=0.62)]),
    "log_prop_near_misses": lambda m: _payload(m, recommendations=[_prop(recommended=False, has_market=True)]),
    "log_stale_flags": lambda m: _payload(m, market_scan={"stale": [_prop(
        consensus=0.55, gap_pts=4.0, live=False, started=False)]}),
}


def test_every_writer_puts_the_minutes_down():
    for name, make in CASES.items():
        conn = _journal()
        assert getattr(L, name)(conn, make(90)) == 1, name
        got = _minutes(conn)
        assert len(got) == 1 and got[0] is not None and 88 <= got[0] <= 91, (name, got)


def test_a_game_under_way_is_refused_by_every_writer():
    for name, make in CASES.items():
        conn = _journal()
        assert getattr(L, name)(conn, make(-20)) == 0 and _minutes(conn) == [], name


def test_a_board_with_no_start_time_still_writes_its_pick():
    """No clock anywhere is not a reason to lose a pick: it is written with the minutes left empty, never guessed."""
    for name, make in CASES.items():
        conn = _journal()
        assert getattr(L, name)(conn, dict(make(90), games=[])) == 1 and _minutes(conn) == [None], name


def test_the_sealed_copy_carries_them_too():
    conn = _journal()
    L.log_prop_near_misses(conn, CASES["log_prop_near_misses"](90))
    L.log_recommendations(conn, _payload(45, recommendations=[_prop(player="Other Guard")]))
    assert L.seal_forecasts(conn) == 2
    got = [r[0] for r in conn.execute("SELECT lead_min FROM forecast_log ORDER BY seq")]
    assert 88 <= got[0] <= 91 and 43 <= got[1] <= 46, got


def _handed(path):
    """[(line, writer, keys)]: every journal call in a build that hands over a payload written out in place."""
    out = []
    for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        name = getattr(getattr(n, "func", None), "attr", "")
        if isinstance(n, ast.Call) and name in WRITERS and len(n.args) > 1 and isinstance(n.args[1], ast.Dict):
            out.append((n.lineno, name, [getattr(k, "value", None) for k in n.args[1].keys]))
    return out


def test_every_build_hands_the_journal_its_games():
    seen = {}
    for path in sorted(ROOT.glob("*_build.py")):
        for line, name, keys in _handed(path):
            seen.setdefault(path.name, []).append(name)
            assert "games" in keys, f"{path.name}:{line} hands {name} no games, so its picks have no start time"
    for build in ("nba_build.py", "cfb_build.py", "nfl_build.py", "mlb_build.py", "nhl_build.py"):
        assert "log_most_likely" in seen.get(build, ()), (build, seen.get(build))
    assert len(seen["nba_build.py"]) >= 5 and len(seen["cfb_build.py"]) >= 7, seen


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
