#!/usr/bin/env python3
"""Three-leg touchdown parlays post on a football report only when the game's total is high enough for them
(engine/gameparlays TD3_TOTAL, td3_bar; 27 December 2026).

The owner: "we should have 3-leg touchdown parlays posting for the game reports as long as the over-under makes sense
... figure out what the median is for that". The NFL's is 44.5, where three scorers went from 4.0% of games to 8.0%.

  * under the bar, or with no total, a game posts its touchdown pairs alone; at the bar and over, three-leg ones too;
  * college's bar is the median of its stored totals, and it posts none until it has enough of them;
  * they keep a record of their own, are named and numbered on their own, and change neither the pairs nor the SGPX;
  * a posted one stays as posted when the total falls, and one is added beside pairs already posted.

Run: python3 tests/test_three_leg_touchdown_parlays_by_total.py
"""
import copy
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
# THREE OF EACH, AS THIS FILE'S RULES WERE WRITTEN: since the owner's yes of 28 December 2026 engine/parlayplan says how
# many a game posts and which stay off (tests/test_fewer_parlays_where_the_record_says_so.py holds that).
import os as _plan_os                                                                       # noqa: E402
for _rule in ("QB_ONE_PAIR", "QB_FEWER_PARLAYS", "QB_NO_DAY_TD", "QB_NO_BOWL_TD", "QB_NO_ARGUED_LEGS",
              "QB_LIKELIEST_LEGS"):
    _plan_os.environ[_rule] = "off"
from engine import gameparlays as GP                                                     # noqa: E402
from engine import parlayledger as PL                                                    # noqa: E402
from engine import reportoutcome as RO                                                   # noqa: E402
from engine import sgpx as SG                                                            # noqa: E402


def _game(total, sport="nfl"):
    b = __import__("test_each_game_gets_its_parlays").board()
    for g in b["games"]:
        g["total"] = total
    gp = GP.build(b, sport)
    return gp, gp["games"][0]


def _ids(ts):
    return [GP.ident(t) for t in ts]


def test_the_total_decides():
    for total, want in ((38.5, False), (44.0, False), (44.5, True), (56.5, True), (None, False)):
        pairs, trios = GP.scorer_split(_game(total)[1]["scorers"])
        assert len(pairs) == 3 and bool(trios) is want, (total, len(pairs), len(trios))
        assert len(trios) <= GP.TD3_PER_GAME
        for t in trios:
            assert len({l["player"] for l in t["legs"]}) == 3 and all(l["market"] == "anytime_td" for l in t["legs"])
        assert [t["joint"] for t in trios] == sorted((t["joint"] for t in trios), reverse=True), "the likeliest first"
    assert not GP.td3_fits("nhl", {"total": 60}) and not GP.td3_fits("nba", {"total": 240}), "football's alone"
    os.environ[GP.TD3_ENV] = "off"
    try:
        assert not GP.scorer_split(_game(56.5)[1]["scorers"])[1], "the switch"
    finally:
        del os.environ[GP.TD3_ENV]


def test_colleges_bar_is_its_own_median():
    with tempfile.TemporaryDirectory() as tmp:
        def store(name, rows):
            p = Path(tmp) / name
            c = sqlite3.connect(p)
            c.execute("CREATE TABLE games (sport TEXT, season INTEGER, total REAL)")
            c.executemany("INSERT INTO games VALUES (?,?,?)", rows)
            c.commit()
            c.close()
            return p
        old = [("cfb", 2020, 70.0)] * 900
        full = store("full.db", old + [("cfb", 2025 + i % 2, 40.0 + i % 25) for i in range(400)] + [("cfb", 2026, None)])
        assert GP.td3_median("cfb", full) == 52.0, GP.td3_median("cfb", full)
        few = store("few.db", [("cfb", 2026, 50.0)] * 20)
        assert GP.td3_median("cfb", few) is None, "too few to say"
        assert GP.td3_median("cfb", Path(tmp) / "none.db") is None


def test_they_keep_a_record_of_their_own():
    gp, x = _game(56.5)
    pairs, trios = GP.scorer_split(x["scorers"])
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    PL.log_game_parlays(conn, gp, "nfl", "2099-W10")
    got = conn.execute("SELECT source, n_legs, count(*) n FROM parlays WHERE source LIKE 'game_td%' "
                       "GROUP BY source, n_legs ORDER BY source").fetchall()
    assert [tuple(r) for r in got] == [("game_td", 2, len(pairs)), ("game_td3", 3, len(trios))], [tuple(r) for r in got]
    assert "game_td3" in PL.NO_ROW_VOID_SOURCES and "game_td3" in PL.TWO_LEG_CATS, "graded as the others are"
    conn.execute("UPDATE parlays SET status='lost', pnl_units=-1, at_start=1 WHERE source='game_td'")
    conn.execute("UPDATE parlays SET status='won', pnl_units=9, at_start=1 WHERE source='game_td3'")
    rec = PL.game_parlay_record(conn)["nfl"]
    assert rec["scorers"]["wins"] == 0 and rec["scorers3"]["wins"] == len(trios), "never mixed with the pairs"
    marks = RO.tickets(conn, "nfl", "2099-W10", "NYG", "WAS")["scorers"]
    assert [len(t["legs"]) for t in marks] == [2] * len(pairs) + [3] * len(trios), "a finished game lists both"


def test_the_sgpx_is_as_it_was():
    legs = lambda x: {l["player"] for l in SG.legs_of(x, "tds", "nfl")}                       # noqa: E731
    x = _game(56.5)[1]
    only = dict(x, scorers=GP.scorer_split(x["scorers"])[0])
    assert legs(x) == legs(only)
    extra = copy.deepcopy(GP.scorer_split(x["scorers"])[1][0])
    extra["legs"][0]["player"] = "Only On A Trio"
    assert legs(dict(x, scorers=x["scorers"] + [extra])) == legs(only), "a scorer no pair carries rides no SGPX"


def test_a_posted_one_stays_and_one_joins_posted_pairs():
    high, low = _game(56.5)[1], _game(38.5)[1]
    posted = lambda x: {GP.POSTED_TICKETS: {k: copy.deepcopy(x.get(k) or []) for k in GP.LOCK_KINDS}}   # noqa: E731
    now = copy.deepcopy(low)
    GP.hold_posted(now, posted(high), "nfl")
    assert _ids(now["scorers"]) == _ids(high["scorers"]), "the total fell after they posted"
    now = copy.deepcopy(high)
    GP.hold_posted(now, posted(low), "nfl")
    pairs, trios = GP.scorer_split(now["scorers"])
    assert _ids(pairs) == _ids(low["scorers"]), "three pairs, as posted"
    assert trios, "beside them"


def test_the_report_gives_them_a_section_of_their_own():
    from types import SimpleNamespace
    from engine import gamereport as GR
    gp, x = _game(56.5)
    real, GR._game_parlays = GR._game_parlays, lambda c: x
    try:
        sec = GR.sec_parlays(SimpleNamespace(sport="nfl", result={"game_parlays": gp}))
    finally:
        GR._game_parlays = real
    kinds = {b["kind"]: b["items"] for b in sec["blocks"] if b.get("type") == "parlays"}
    assert len(kinds["scorers"]) == 3 and kinds["scorers3"][0]["title"] == "Three-leg touchdown parlay 1", list(kinds)
    assert any("miss far more often than they hit" in str(b.get("text")) for b in sec["blocks"])


def test_each_is_named_and_numbered():
    x = _game(56.5)[1]
    t = GP.scorer_split(x["scorers"])[1][0]
    c = GP.card(t, 1, "scorers", "nfl")
    assert c["title"] == "Three-leg touchdown parlay 1" and "Both" not in c.get("rule_note", ""), c
    assert GP.card(x["scorers"][0], 1, "scorers", "nfl")["title"] == "Touchdown pair 1"
    for f in ("report.js", "bestparlays.js", "reportpicks.js", "record.js"):
        assert "hree-leg touchdown parlay" in (ROOT / "web" / "js" / f).read_text(encoding="utf-8"), f


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("  ok ", name)
    print(f"\n{n} tests passed.")
