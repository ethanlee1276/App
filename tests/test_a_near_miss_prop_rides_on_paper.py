"""Every league's props that just missed the Edge bar are journaled on paper (step AJN, 30 November 2026).

Baseball's looser-gates sampler has journaled the props that just missed its bar since August, and it answered its
question: 3,577 graded at a flat 0.1u made +2.7%, its unders 1,111-605 where its overs broke even. No other league
had one, so whether the football, basketball and hockey Edge bars sit in the right place could not be read anywhere:
the record grades only what a board posted. Now each build journals the props it priced at a real book and did not
post, whose value at our own chance is no worse than three cents a unit, best first and at most forty a build, flat
0.1u, no dollars, in the same looser-gates book; the record reads it back per league and side. Nothing is promoted.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import ledger

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _src(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read()


def _journal():
    return ledger.connect(os.path.join(tempfile.mkdtemp(), "l.db"))


def _row(player, p, odds=-110, **kw):
    r = {"player": player, "team": "BUF", "market": "receptions", "side": "UNDER", "line": 4.5, "odds": odds,
         "book": "FanDuel", "hit_prob": p, "edge": 0.0, "projection": 4.2, "recommended": False, "has_market": True}
    r.update(kw)
    return r


def _rows(conn, sport="nfl"):
    return [dict(r) for r in conn.execute(
        "SELECT player, market, side, odds, hit_prob, edge, grade, stake_units, stake_dollars, status, category "
        "FROM bets WHERE sport=? ORDER BY id", (sport,))]


def test_only_the_props_a_board_priced_and_did_not_post_are_journaled():
    conn = _journal()
    recs = [
        _row("Posted", 0.60, recommended=True, stake_units=1.0),     # an Edge pick: its own book, not this one
        _row("Gated", 0.55),                                           # +5 cents a unit, held by a gate
        _row("Close", 0.51),                                           # -2.6 cents: inside the floor
        _row("Far", 0.49),                                             # -6.5 cents: past it
        _row("Proxy", 0.56, book="proxy"),                             # no book's price
        _row("Nobook", 0.56, book=""),
        _row("Unpriced", 0.56, has_market=False),
        _row("Scorer", 0.56, market="anytime_td"),                     # the long shots keep their own book
        _row("Started", 0.56, started=True),                           # a game already played
        _row("Held", 0.56, record_hold="the record refused it"),       # on paper already (paperhold)
        _row("Nochance", None),
    ]
    n = ledger.log_prop_near_misses(conn, {"sport": "nfl", "date": "2026-W13", "recommendations": recs})
    got = _rows(conn)
    assert n == 2 and [r["player"] for r in got] == ["Gated", "Close"], got
    for r in got:
        assert r["category"] == "loose" and r["grade"] == ledger.NEAR_GRADE
        assert r["stake_units"] == 0.1 and r["stake_dollars"] == 0.0 and r["status"] == "open"
    gated = got[0]
    assert abs(gated["edge"] - round(ledger.near_ev(0.55, -110), 4)) < 1e-9, "the row keeps its value per unit"


def test_the_best_value_comes_first_and_a_build_is_capped():
    conn = _journal()
    recs = [_row(f"P{i}", 0.50 + i / 100, market="rec_yds") for i in range(6)]
    n = ledger.log_prop_near_misses(conn, {"sport": "nba", "date": "2026-11-30", "recommendations": recs}, limit=2)
    assert n == 2 and [r["player"] for r in _rows(conn, "nba")] == ["P5", "P4"]


def test_a_rebuild_does_not_journal_the_same_prop_twice():
    conn = _journal()
    payload = {"sport": "nhl", "date": "2026-11-30",
               "recommendations": [_row("Skater", 0.56, market="sog", line=2.5)]}
    assert ledger.log_prop_near_misses(conn, payload) == 1
    assert ledger.log_prop_near_misses(conn, payload) == 0
    assert len(_rows(conn, "nhl")) == 1


def test_a_game_already_kicked_off_this_week_is_never_a_near_miss():
    """A board rebuilt after a game can still carry its props, at prices taken in play: refused from kickoff
    through the week, as the Most Likely books refuse them."""
    import datetime as dt
    conn = _journal()
    now = dt.datetime.now(dt.timezone.utc)
    def at(hours):
        return (now + dt.timedelta(hours=hours)).isoformat()
    recs = [_row("Tonight", 0.56, team="BUF"), _row("Sunday", 0.56, team="KC"), _row("Lastweek", 0.56, team="DEN")]
    games = [{"home": "BUF", "away": "MIA", "kickoff": at(5)},
             {"home": "KC", "away": "LV", "kickoff": at(-30)},
             {"home": "DEN", "away": "LAC", "kickoff": at(-24 * 9)}]
    ledger.log_prop_near_misses(conn, {"sport": "nfl", "date": "2026-W13", "games": games, "recommendations": recs})
    got = [r["player"] for r in _rows(conn)]
    assert "Tonight" in got and "Sunday" not in got, got


def test_the_league_is_named_or_nothing_is_written():
    try:
        ledger.log_prop_near_misses(_journal(), {"date": "2026-W13", "recommendations": [_row("A", 0.6)]})
    except ValueError:
        return
    raise AssertionError("a near-miss with no league would be filed where nothing settles it")


def test_the_markets_are_the_ones_every_league_settles_and_never_the_long_shots():
    for m in ("receptions", "rec_yds", "pass_yds", "pts", "reb", "ast", "fg3m", "sog", "points", "assists", "saves"):
        assert m in ledger.NEAR_PROP_MARKETS, m
    assert not (ledger.NEAR_PROP_MARKETS & ledger.LONGSHOT_MARKETS)
    assert ledger.NEAR_EV_FLOOR == -0.03 and ledger.NEAR_PER_BUILD == 40


def test_the_record_reads_each_league_back_by_side():
    conn = _journal()
    rows = [("nba", "reb", "UNDER", "won", 0.0909), ("nba", "reb", "UNDER", "lost", -0.1),
            ("nba", "reb", "UNDER", "won", 0.0909), ("nba", "ast", "OVER", "lost", -0.1),
            ("nfl", "receptions", "UNDER", "push", 0.0)]
    for i, (sp, mk, side, status, pnl) in enumerate(rows):
        conn.execute("INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, "
                     "grade, stake_units, stake_dollars, status, pnl_units, category) "
                     "VALUES ('2026-11-29','t',?,?,?,?,?,4.5,'FanDuel',-110,0.5,'Near miss',0.1,0,?,?,'loose')",
                     (sp, "2026-11-29" if sp == "nba" else "2026-W12", f"P{i}", mk, side, status, pnl))
    conn.commit()
    b = ledger.near_miss_book(conn)
    nba = b["nba"]
    assert (nba["w"], nba["l"], nba["n"]) == (2, 2, 4)
    assert (nba["sides"]["UNDER"]["w"], nba["sides"]["UNDER"]["l"]) == (2, 1)
    assert (nba["sides"]["OVER"]["w"], nba["sides"]["OVER"]["l"]) == (0, 1)
    assert nba["markets"]["reb"]["UNDER"]["net_u"] == round(0.0909 * 2 - 0.1, 2)
    assert abs(nba["sides"]["UNDER"]["roi"] - round((0.0909 * 2 - 0.1) / 0.3, 4)) < 1e-9
    assert b["nfl"]["staked"] == 0.0, "a push risked nothing and stays out of the stake"


def test_every_league_build_journals_its_near_misses():
    for build in ("nfl_build.py", "cfb_build.py", "nhl_build.py", "nba_build.py"):
        assert "ledger.log_prop_near_misses(" in _src(build), build


def test_the_basketball_slate_hands_back_its_gate_misses_and_the_build_keeps_them_off_the_board():
    pipe = _src("engine", "nba", "pipeline.py")
    assert '"near_miss_rows": near_rows' in pipe
    fn = pipe[pipe.index("near_rows = ["):pipe.index('"near_miss_rows": near_rows')]
    for t in ('"listed "', '"in-play"', "record_hold"):
        assert t in fn or t in pipe[pipe.index("_not_bar"):pipe.index("near_rows = [")], t
    build = _src("nba_build.py")
    pop = build.index('near_rows = picks_result.pop("near_miss_rows"')
    assert pop < build.index('out.update(status="slate", **picks_result)'), \
        "the rows must leave the result before it joins the board, or the public file carries them"
    from engine import gate
    assert "near_miss_rows" in gate.PAID_KEYS


def test_the_basketball_rows_come_from_every_gate_miss():
    from engine.hoops import WNBA
    from engine.nba.pipeline import run_nba_slate
    base = {"team": "LV", "opponent": "CHI", "market": "pts", "line": 15.5, "over_odds": -110,
            "under_odds": -110, "book": "FanDuel", "minutes": [30, 29, 31, 28, 30],
            "values": [16, 14, 18, 12, 15], "is_starter": True, "spread": -3.0, "is_favorite": True,
            "rest": "1day", "freshness": 0.5}
    props = [{**base, "player": f"P{i}"} for i in range(6)]
    r = run_nba_slate(props, tune=WNBA)
    rows = r["near_miss_rows"]
    assert len(rows) <= r["counts"]["near_misses"]
    for x in rows:
        assert x["recommended"] is False and x["player"] and x["hit_prob"] is not None and x["odds"]


def test_the_record_page_says_it():
    js = _src("web", "js", "record.js")
    assert "function recNearMissSides(" in js and "recNearMissSides(d.near_miss_book, scope)" in js
    led = _src("engine", "ledger.py")
    assert '"near_miss_book": near_miss_book(conn, since=since)' in led


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
