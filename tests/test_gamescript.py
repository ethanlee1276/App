"""One game script, said one way, on every page.

Ethan, 2026-09-02: "conflicting data with our most likely page and the
fantasy game script page … lions vs saint, ur showing it to be a heavy RB
running game for the lions but then recommending Goffs over passing
yards. Also we should b showing the game script under the player props
too."

Detroit −7 at 49.5 is the worked case throughout: implied 28.25 / 21.25,
the Fantasy page's "Favorite runs", +7% TD equity for a Lions
back — and, since 2026-10-12, NO tilt on Goff's passing volume or his
receivers' targets: the spread tilt was measured again on the board's
current base and retired (engine/matchup.SCRIPT_COEF_PASS's note), and the
card says so.

SINCE 2026-12-29 the words are what twelve NFL and five college seasons
show (the note at the top of engine/gamescript): a big favorite's backs run
for more than their usual, a big underdog's for less, and no team throws
more because it is a big underdog. College has its own numbers and its own
high total, 56, where the NFL's 47 called 82% of its games high-scoring.
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import gamescript as G
from engine import fantasy as F
from engine import likely as L


class _Game:
    def __init__(self, home, away, spread, total):
        self.home, self.away, self.spread, self.total = home, away, spread, total


def test_the_lions_saints_read_by_hand():
    d = G.describe(-7.0, 49.5, "DET", "NO")
    assert d["home_implied"] == 28.2 and d["away_implied"] == 21.2   # 24.75 ± 3.5, rounded
    assert d["favorite"] == "DET"
    assert d["archetype"] == "Favorite runs"
    assert d["confidence"] == "high — favorites this size win ~79%"


def test_the_same_table_the_fantasy_page_uses():
    assert F.SCRIPT_ARCHETYPES is G.ARCHETYPES
    for (t, s), (name, _) in G.ARCHETYPES.items():
        total = 50.0 if t == "high" else 40.0
        spread = -10.0 if s == "big" else -1.5
        assert G.describe(spread, total)["archetype"] == name


def test_each_sideline_reads_its_own_role():
    det = G.for_team(-7.0, 49.5, "DET", "NO", "DET")
    no = G.for_team(-7.0, 49.5, "DET", "NO", "NO")
    assert det["role"] == "favorite" and det["team_spread"] == -7.0
    assert no["role"] == "underdog" and no["team_spread"] == 7.0
    assert det["team_implied"] == 28.2 and no["team_implied"] == 21.2
    assert det["lean"].startswith("usually ahead late: its backs run for about 6% more than usual")
    assert no["lean"].startswith("usually behind late: its backs run for about 5% less than usual")
    assert no["lean"].endswith("and it doesn't throw more")
    assert G.for_team(0.5, 45.0, "A", "B", "A")["role"] == "pick'em"


def test_no_script_says_a_team_that_trails_throws_more():
    """It said so until 2026-12-29 ("expected to trail and throw — pass
    volume up, the run shelved"; "underdog WRs get garbage-time targets").
    Measured, a big underdog's attempts are its usual (−0.7% ±1.4 in the
    NFL, 0.0% ±1.1 in college) and its receivers gain less."""
    from engine.gameplan import script_lines
    for sport in ("nfl", "cfb"):
        for spread in (-24.0, -10.0, -6.5, -3.0, -0.5, 0.0, 2.5, 7.0, 17.0):
            for total in (38.5, 46.5, 47.0, 52.5, 56.0, 66.5):
                d = G.describe(spread, total, "DET", "NO", sport)
                said = [d["read"], d["archetype"]] + script_lines(
                    {"home": "DET", "away": "NO", "spread": spread, "total": total}, sport)[1]
                said += [G.for_team(spread, total, "DET", "NO", t, sport)["lean"] for t in ("DET", "NO")]
                for s in said:
                    assert not re.search(r"garbage|shelved|trail and throw|pass volume up|dog throws|unstartable",
                                         s), (sport, spread, total, s)
                    assert "throw more" not in s or "doesn't throw more" in s, s


def test_college_is_read_by_colleges_own_numbers():
    # The same line, two leagues: 49.5 is a high total in the NFL (one game in three is) and a low one in college.
    nfl, cfb = (G.describe(-7.0, 49.5, "UGA", "NO", s) for s in ("nfl", "cfb"))
    assert nfl["archetype"] == "Favorite runs" and cfb["archetype"] == "Floor, no ceiling", (nfl, cfb)
    assert G.describe(-3.0, 55.5, sport="cfb")["archetype"] == "Nobody's good"
    assert G.describe(-3.0, 56.0, sport="cfb")["archetype"] == "Everyone eats"
    assert "79%" in nfl["confidence"] and "86%" in cfb["confidence"]
    fav, dog = (G.for_team(-14.0, 60.0, "UGA", "NO", t, "cfb")["lean"] for t in ("UGA", "NO"))
    assert "about 9% more" in fav and "about 13% less" in dog and "about 5% less" in dog, (fav, dog)
    # A card and a prop are told their league: the same college prop says college's numbers.
    row = G.for_prop(_Game("UGA", "NO", -14.0, 50.0), "NO", "rush_yds", "RB", "cfb")
    assert row["archetype"] == "Floor, no ceiling" and "about 13% less" in row["summary"], row["summary"]
    assert "five seasons of logs" not in row["applied"] and "our college number reads" in row["applied"], row["applied"]
    # The parlays read a college game's scoring at the same number, and a slip or board without a league is the NFL's.
    from engine.gameparlays import HIGH_TOTAL
    assert {k: G.high_total(k) for k in ("nfl", "cfb")} == {k: HIGH_TOTAL[k] for k in ("nfl", "cfb")}
    assert G.high_total(None) == G.high_total("") == G.HIGH_TOTAL == 47.0


def test_a_college_games_plan_and_report_are_told_their_league():
    """A finished college report checks "high-scoring" at 56 points, not the
    NFL's 47, and its plan's lines are college's numbers."""
    from types import SimpleNamespace
    from engine import gameplan as P, gamereport as R, reportfacts as RF
    g = {"home": "UGA", "away": "NO", "spread": -9.5, "total": 58.5, "kickoff": "2026-11-14T20:00:00Z", "scan": {"home": {}}}
    for sport, cut, up in (("nfl", 47.0, 6), ("cfb", 56.0, 9)):
        plan = P.plan_for(g, {}, [], [], None, sport)
        lines = next(s for s in plan["steps"] if s["key"] == "line")["lines"]
        assert lines[1].startswith(f"UGA is usually ahead late: its backs run for about {up}% more"), lines
        sec = R.sec_scripts(SimpleNamespace(plan=plan, sport=sport, g=g, home="UGA", away="NO", sim={}))
        claim = next(b["claim"] for b in sec["blocks"] if b.get("claim"))
        assert (claim["scoring"], claim["shape"], claim["cut"], claim["fav"]) == ("high", "big", cut, "UGA"), claim
        # 50 points and a big win: as read in the NFL, short of a high-scoring college game.
        got = RF._script(claim, 14.0, 36.0, g, {})
        assert (got["status"], "not the high-scoring game read (56 or more)" in got["words"]) == \
            (("split", True) if sport == "cfb" else ("right", False)), got


def test_the_words_and_the_measurement_beside_them_are_one_set_of_numbers():
    """The leans' numbers are the table's at the top of the module, rounded:
    neither can be changed without the other."""
    table = {}
    for name, key in (("favorite's backs, rushing", "run_up"), ("underdog's backs, rushing", "run_down"),
                      ("underdog's receivers, yards", "catch_down"), ("underdog's pass attempts", "att")):
        m = re.search(re.escape(name) + r"\s+([+-]?[\d.]+)% \+/-[\d.]+\s+([+-]?[\d.]+)% \+/-", G.__doc__)
        assert m, name
        table[key] = [float(x) for x in m.groups()]
    for i, sport in enumerate(("nfl", "cfb")):
        up, down, catch, _ = G.MOVES[sport]
        assert (up, -down, -catch) == tuple(round(table[k][i]) for k in ("run_up", "run_down", "catch_down")), sport
        assert abs(table["att"][i]) < 1, "attempts level: the words say it doesn't throw more"


def test_the_card_says_what_the_projection_actually_did():
    """The tilt on the card is the projection's own: since 2026-10-12 the
    spread moves no passing volume (measured and retired), so Goff's card
    says no tilt is applied and why, on both sidelines; the rush market
    still says plainly that none is applied; the touchdown model's own
    script slopes are untouched."""
    g = _Game("DET", "NO", -7.0, 49.5)
    goff = G.for_prop(g, "DET", "pass_yds", "QB")
    assert goff["tilt"] == 1.0
    assert "an underdog quarterback does not throw for more" in goff["applied"]
    assert goff["archetype"] == "Favorite runs"
    assert goff["summary"].startswith("Favorite runs. DET favorite by 7")
    carr = G.for_prop(g, "NO", "pass_yds", "QB")
    assert carr["tilt"] == 1.0 and "measured" in carr["applied"]
    for m in ("pass_att", "pass_cmp"):
        assert G.for_prop(g, "NO", m, "QB")["tilt"] == 1.0
    olave = G.for_prop(g, "NO", "receptions", "WR")
    assert olave["tilt"] == 1.0 and "adds nothing to the targets" in olave["applied"]
    gibbs = G.for_prop(g, "DET", "rush_yds", "RB")
    assert gibbs["tilt"] == 1.0 and "no script tilt is applied" in gibbs["applied"]
    # Both halves of the card at once: his team's backs do run for more in such games, and the number doesn't add it,
    # because his form and the defense he meets already hold it (the card said there was no relationship at all).
    assert "about 6% more than usual" in gibbs["summary"] and "the spread adds nothing to his yards" in gibbs["applied"]
    assert "no usable relationship" not in gibbs["summary"]
    td = G.for_prop(g, "DET", "anytime_td", "RB")
    assert abs(td["tilt"] - 1.07) < 1e-9 and "+7% TD equity" in td["applied"]
    wr = G.for_prop(g, "DET", "anytime_td", "WR")
    assert abs(wr["tilt"] - 0.972) < 1e-9


def test_the_tilt_matches_the_matchup_module_constant():
    """The card and the projection read one set (SCRIPT_MARKETS), so they
    cannot drift: put a market back in it and the card follows the
    projection's own formula; take it out and both say 1.0."""
    from engine import matchup as M
    for m in ("pass_yds", "rec_yds", "receptions"):
        assert m not in M.SCRIPT_MARKETS
        assert G.projection_tilt(-7.0, m)[0] == 1.0
    saved = M.SCRIPT_MARKETS
    try:
        M.SCRIPT_MARKETS = frozenset({"receptions"})
        for spread in (-14.0, -7.0, -3.0, 0.0, 3.0, 10.0):
            mult, _ = G.projection_tilt(spread, "receptions")
            want = max(M.SCRIPT_CLAMP[0], min(M.SCRIPT_CLAMP[1], 1.0 + M.SCRIPT_COEF_PASS * spread))
            assert abs(mult - want) < 1e-9
    finally:
        M.SCRIPT_MARKETS = saved


def test_no_line_means_no_script_not_a_guess():
    assert G.describe(None, 44.0) is None
    assert G.describe(-3.0, 0.0) is None
    assert G.for_prop(_Game("A", "B", -3.0, 0.0), "A", "pass_yds") is None
    assert G.for_prop(None, "A", "pass_yds") is None


def test_every_football_prop_row_carries_the_script():
    from engine.pipeline import run_slate
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = run_slate(os.path.join(here, "data", "sample_slate.json"))
    rows = out["recommendations"]
    assert rows
    with_script = [r for r in rows if r.get("game_script")]
    assert len(with_script) == len(rows), "a prop row has no game_script"
    r = with_script[0]
    for key in ("archetype", "read", "line", "team", "role", "team_implied",
                "opp_implied", "lean", "tilt", "applied", "summary", "confidence"):
        assert key in r["game_script"], key
    # the archetype on the row is the archetype the Fantasy page would name
    g = next(x for x in out["games"] if x["home"] in (r["team"], r["opponent"]))
    assert r["game_script"]["archetype"] == G.describe(g["spread"], g["total"])["archetype"]


def test_a_college_board_tells_the_script_its_league():
    """cfb_build prices its props through the same `pipeline.price_props`,
    which stamped every row with the NFL's numbers until 2026-12-29."""
    from engine.data_loader import load_slate
    from engine.pipeline import price_props
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    slate = os.path.join(here, "data", "sample_slate.json")
    said = {s: [r["game_script"]["summary"] for r in price_props(load_slate(slate), sport=s) if r.get("game_script")]
            for s in ("nfl", "cfb")}
    assert said["nfl"] and said["cfb"]
    assert any("% more than usual" in s or "% less than usual" in s for s in said["cfb"]), said["cfb"]
    for sport, (up, down, _, _) in G.MOVES.items():
        for s in said[sport]:
            for n, way in re.findall(r"its backs run for about (\d+)% (more|less)", s):
                assert int(n) == (up if way == "more" else down), (sport, s)


def test_the_most_likely_rows_carry_the_same_script():
    row = {"player": "P", "team": "DET", "opponent": "NO", "market": "receptions",
           "market_label": "receptions", "side": "over", "line": 5.5,
           "book": "DK", "odds": -110, "hit_prob": 0.62, "fair_prob": 0.52,
           "projection": 6.1, "ev_per_unit": 0.03, "has_market": True,
           "reasons": ["because"], "recent_values": [5, 7, 6],
           "date": "2026-09-13", "model_prob": 0.62,
           "game_script": {"archetype": "Favorite runs"}}
    got = L.from_prop(row, lambda m: True)
    assert got["game_script"]["archetype"] == "Favorite runs"
    assert L.from_watch(row)["game_script"]["archetype"] == "Favorite runs"


def test_the_page_renders_it_in_three_places():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    js = open(os.path.join(here, "web", "js", "app.js"), encoding="utf-8").read()
    assert "function scriptChip(r)" in js and "function scriptCardHTML(r)" in js
    assert "${scriptChip(r)}" in js                 # the board card
    assert "${scriptCardHTML(r)}" in js             # the prop page
    assert "const gs = r.game_script || {};" in js and "gs.lean" in js   # the Most Likely card


def test_a_low_total_is_never_called_a_shootout():
    """Found 2026-10-12 grading a parlay: WAS by 3.5 at 41.5 read "favored in
    a shootout — everyone eats", which gameplan.script_sign scored as every
    over backed. A low, close game says so and backs no side. A high one backs
    the passing game and a touchdown, and since 2026-12-29 no back's yards:
    measured, they come out about as usual there (+1.0% ±2.6 for the
    favorite's backs, −4.6% ±2.6 for the underdog's)."""
    from engine.gameplan import script_sign
    low = G.for_team(-3.5, 41.5, "WAS", "NYG", "WAS")
    assert low["archetype"] == "Nobody's good"
    assert "shootout" not in low["lean"] and "eats" not in low["lean"], low["lean"]
    assert low["lean"] == "in a low-scoring, close game: its yards and catches come out about as usual"
    assert all(script_sign(low["lean"], m) == 0 for m in ("rush_yds", "pass_yds", "receptions"))
    high = G.for_team(-3.5, 52.5, "WAS", "NYG", "WAS")
    assert high["lean"] == "in a high-scoring, close game: its passing game does a little better than usual"
    assert [script_sign(high["lean"], m) for m in ("receptions", "pass_yds", "anytime_td", "rush_yds")] == [1, 1, 1, 0]
    dog = G.for_team(-3.5, 41.5, "WAS", "NYG", "NYG")
    assert dog["lean"] == low["lean"] and (dog["role"], low["role"]) == ("underdog", "favorite"), \
        "a close game does the same to both sides; the role beside the lean says who is favored"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
