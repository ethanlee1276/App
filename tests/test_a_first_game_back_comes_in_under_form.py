"""A starter's first game back from an injury absence is priced under form (step AJK, 29 November 2026).

Ethan, 29 November: "create new ideas that could help select better picks, better touchdown picks, better player
prop picks". The board priced a player's first game back after missing games hurt as if those games had never
happened. Measured (firstbackfit.py, 2017-2026, against the average game on the board's base): a starter's first
game back after missing two or more of the club's games, on its injury report in one of them, came in under form
in a back's carries and a quarterback's passing (catches too, but most of that is the questionable tag the board
already cuts); touchdowns ran under too, too noisy to price. What these hold:

  * a first game back is two or more of the club's played weeks after the player's last game this season (a bye is
    not a game), with the player listed on the club's weekly report in one of them and three games played before;
    one game missed, a listing in some other week, a listing for another club, last season's games or a game the
    NFL build never stamped count for nothing;
  * the build stamps each game from the season's weekly reports and the board's own logs, keeping a club's weeks to
    the weeks its snap counts say it played;
  * the cut is MULT on the markets that passed only (never catches, receiving yards, rushing yards or touchdowns), for the
    positions measured, a starter's workload only (FLOOR), never another league, never with QB_FIRST_BACK off; the
    projection prices it in the lineup step and the card says why in words that name no one's pronoun;
  * the touchdown row says it as a caveat and keeps its chance;
  * the fit reads the module's own rule, and the fit map says where it lands.

    python3 tests/test_a_first_game_back_comes_in_under_form.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import firstback as FB  # noqa: E402
from engine.models import (DefenseProfile, Game, GameLog, Prop, SportsbookLine, Team, Weather,  # noqa: E402
                           PASS_YDS, REC_YDS, RECEPTIONS, RUSH_YDS)

WEEKS = list(range(1, 10))


def _prop(player="Nico Collins", team="HOU", pos="WR", market=RECEPTIONS, played=(1, 2, 3, 4, 5), value=6.0,
          prior=()):
    logs = [GameLog(w, "x", value) for w in sorted(played, reverse=True)]
    logs += [GameLog(w, "x", value, prior=True) for w in prior]
    return Prop(player=player, team=team, opponent="TEN", position=pos, market=market, logs=logs, career_avg=value,
                vs_opponent_avg=None, lines=[SportsbookLine("book", value - 0.5, -110, -110)], usage_role="wr1")


def _game(listed=None, weeks=WEEKS, team="HOU"):
    g = Game(home=team, away="TEN", weather=Weather())
    g.first_back = {team: {"weeks": list(weeks), "listed": dict(listed or {})},
                    "TEN": {"weeks": list(weeks), "listed": {}}}
    return g


def _switch(value):
    was = os.environ.get(FB.HOLD_ENV)
    if value is None:
        os.environ.pop(FB.HOLD_ENV, None)
    else:
        os.environ[FB.HOLD_ENV] = value
    return was


def test_a_first_game_back_is_two_games_missed_on_the_report():
    me = FB._name("Nico Collins")
    assert FB.missed(_prop(), _game({me: [6]})) == [6, 7, 8, 9], "missed weeks 6-9, listed in week 6"
    assert FB.missed(_prop(played=(1, 2, 3, 4, 5, 6, 7)), _game({me: [8]})) == [8, 9]
    assert FB.missed(_prop(played=(1, 2, 3, 4, 5, 6, 7, 8)), _game({me: [9]})) == [], "one game missed is not two"
    assert FB.missed(_prop(), _game({me: [3]})) == [], "listed only in a week the player played"
    assert FB.missed(_prop(), _game({})) == [], "never on the report: a benching or a suspension, not measured"
    assert FB.missed(_prop(), _game({FB._name("Someone Else"): [6]})) == []
    assert FB.missed(_prop(played=(1, 2)), _game({me: [6]})) == [], "three games played first"
    assert FB.missed(_prop(played=(4, 5), prior=(15, 16, 17)), _game({me: [6]})) == [], "last season's games not counted"
    assert FB.missed(_prop(), _game({me: [6, 7]}, weeks=(1, 2, 3, 4, 5, 7, 9))) == [7, 9], "a bye is not a game"
    assert FB.missed(_prop(), _game({me: [6]}, weeks=(1, 2, 3, 4, 5, 7, 9))) == [], "listed in the bye week only"
    plain = Game(home="HOU", away="TEN", weather=Weather())
    assert FB.missed(_prop(), plain) == [], "a game the NFL build never stamped"
    assert FB.missed(_prop(player="D.J. Moore", team="CHI"), _game({FB._name("DJ Moore"): [7]}, team="CHI")) == [6, 7, 8, 9]
    window = _game({me: [6]})
    window.first_back["HOU"]["played"] = {me: [1, 2, 3, 4, 5, 6, 7, 8, 9]}
    assert FB.missed(_prop(), window) == [], "a row read on fewer games (the partner window) is not a game missed"


def test_the_build_stamps_each_game_from_the_reports_and_the_logs():
    class Slate:
        pass

    s = Slate()
    s.props = [_prop(), _prop(player="Joe Mixon", pos="RB", market=RUSH_YDS, played=WEEKS),
               _prop(player="Calvin Ridley", team="TEN", played=WEEKS)]
    g = Game(home="HOU", away="TEN", weather=Weather())
    g.lineup = {"HOU": {"weeks": [1, 2, 3, 4, 5, 6, 7, 8]}, "TEN": {"weeks": []}}
    s.games = [g]
    rows = [{"season": "2026", "game_type": "REG", "team": "HOU", "week": "6", "full_name": "Nico Collins",
             "report_status": "Out"},
            {"season": "2026", "game_type": "REG", "team": "HOU", "week": "7", "full_name": "Nico Collins",
             "report_status": ""},
            {"season": "2026", "game_type": "REG", "team": "HOU", "week": "10", "full_name": "Nico Collins",
             "report_status": "Questionable"},
            {"season": "2026", "game_type": "POST", "team": "TEN", "week": "6", "full_name": "Calvin Ridley",
             "report_status": "Out"}]
    got = FB.stamp(s, rows, before_week=10)
    assert got == {"HOU": ["Nico Collins"]}, got
    hou = g.first_back["HOU"]
    assert hou["weeks"] == [1, 2, 3, 4, 5, 6, 7, 8], "week 9 in the logs, not in the snap counts: not a game played"
    assert hou["listed"] == {FB._name("Nico Collins"): [6]}, "a blank status and this week's listing are not a game missed"
    assert g.first_back["TEN"]["weeks"] == WEEKS and g.first_back["TEN"]["listed"] == {}
    assert hou["played"][FB._name("Nico Collins")] == [1, 2, 3, 4, 5] and hou["played"][FB._name("Joe Mixon")] == WEEKS
    assert FB.listed_weeks(rows, 10) == {("HOU", FB._name("Nico Collins")): {6}}
    assert FB.listed_weeks([{**rows[0], "team": "LA"}], 10) == {(FB._team("LAR"), FB._name("Nico Collins")): {6}}
    build = (ROOT / "nfl_build.py").read_text(encoding="utf-8")
    i = build.index("_fback.stamp(slate, _reports, args.week)")
    assert build.index("_mates.stamp(slate") < i < build.index("result = run_slate(slate"), \
        "after the lineup, before the slate is priced"


def _back(played=(1, 2, 3, 4, 5, 6), market="rush_att", value=15.0):
    return _prop(player="Joe Mixon", pos="RB", market=market, played=played, value=value)


def test_the_cut_reaches_the_measured_markets_and_starters_only():
    mixon = FB._name("Joe Mixon")
    g = _game({mixon: [7], FB._name("Nico Collins"): [6], FB._name("C.J. Stroud"): [6]})
    m, why = FB.effect(_back(), g, form=15.0)
    assert m == 0.95 and why == ("First game back: Joe Mixon missed the club's last 3 games on its injury report, and "
                                 "since 2017 starters in a first game back came in about 16% under their usual carries "
                                 "(measured) (×0.95)"), why
    for word in (" his ", " her ", " he ", " she ", " him "):
        assert word not in f" {why} ", word
    two = FB.effect(_back(played=(1, 2, 3, 4, 5, 6, 7)), _game({mixon: [8]}), form=15.0)[1]
    assert "missed the club's last two games on its injury report" in two, two
    assert FB.effect(_back(), g, form=8.0) == (1.0, ""), "under a starter's workload: not measured"
    assert FB.effect(_back(), g) == (1.0, ""), "no form, no read"
    assert FB.effect(_back(), g, sport="cfb", form=15.0) == (1.0, ""), "measured on the NFL only"
    assert FB.effect(_prop(), g, form=6.0) == (1.0, ""), "catches: most of it is the questionable tag, already cut"
    assert FB.effect(_prop(market=REC_YDS, value=60.0), g, form=60.0) == (1.0, ""), "receiving yards failed 2024"
    assert FB.effect(_back(market=RUSH_YDS, value=70.0), g, form=70.0) == (1.0, ""), \
        "a back's rushing yards showed nothing the rule would size"
    assert FB.effect(_prop(market="rush_att", value=12.0), g, form=12.0) == (1.0, ""), "carries were read for backs"
    qb = _prop(player="C.J. Stroud", pos="QB", market=PASS_YDS, value=240.0)
    assert FB.effect(qb, g, form=240.0)[0] == 0.90
    assert FB.effect(qb, g, form=150.0) == (1.0, "")
    assert FB.effect(_prop(player="C.J. Stroud", pos="QB", market="pass_cmp", value=22.0), g, form=22.0)[0] == 0.94
    assert FB.effect(_prop(player="C.J. Stroud", pos="QB", market="pass_att", value=34.0), g, form=34.0)[0] == 0.96
    assert FB.effect(_prop(market="anytime_td", value=1.0), g, form=1.0) == (1.0, ""), "touchdowns are not priced"
    was = _switch("off")
    try:
        assert FB.effect(_back(), g, form=15.0) == (1.0, ""), "switched off"
    finally:
        _switch(was)
    assert FB.MULT == {"rush_att": 0.95, "pass_att": 0.96, "pass_cmp": 0.94, "pass_yds": 0.90}
    for market in FB.MULT:
        assert market in FB.MEASURED and market in FB.FLOOR and market in FB.WORDS and market in FB.POSITIONS, market


def test_the_projection_prices_it_in_the_lineup_step():
    from engine.projection import build_projection
    opp = Team(abbr="TEN", name="TEN", defense=DefenseProfile(team="TEN"))
    mixon = FB._name("Joe Mixon")
    base = build_projection(_back(), _game({}), opp)
    now = build_projection(_back(), _game({mixon: [7]}), opp)
    assert abs(now.mean / base.mean - 0.95) < 1e-6, (now.mean, base.mean)
    steps = {s["key"]: s for s in now.chain["steps"]}
    assert steps["lineup"]["mult"] == 0.95 and "First game back" in steps["lineup"]["why"]
    assert any(r.startswith("First game back: Joe Mixon") for r in now.reasons)
    college = build_projection(_back(), _game({mixon: [7]}), opp, sport="cfb")
    assert "First game back" not in " ".join(college.reasons)
    proj = (ROOT / "engine" / "projection.py").read_text(encoding="utf-8")
    assert "lineup_mult = _qb_mult * _mate_mult * _hurt_mult * _back_mult" in proj
    assert "_back_effect(prop, game, sport, form=form.mean)" in proj


def test_the_touchdown_row_says_it_and_keeps_its_chance():
    from engine.touchdowns import td_probability
    opp = Team(abbr="TEN", name="TEN", defense=DefenseProfile(team="TEN"))
    me = FB._name("Nico Collins")
    scorer = _prop(market="anytime_td", value=1.0, played=(1, 2, 3, 4, 5))
    p0, info0 = td_probability(scorer, _game({}), opp, 0.25)
    p1, info1 = td_probability(scorer, _game({me: [6]}), opp, 0.25)
    assert p1 == p0, "measured too noisy to price: the chance is the chance"
    note = ("First game back: Nico Collins missed the club's last 4 games on its injury report. Since 2017 starters in "
            "a first game back scored about 22% fewer touchdowns than in an ordinary game, too noisy to price, so it "
            "is not in this chance")
    assert note in info1["caveats"] and note not in info1["reasons"], info1["caveats"]
    assert not any("First game back" in c for c in info0["caveats"])
    for word in (" his ", " her ", " he ", " she ", " him "):
        assert word not in f" {note} ", word
    quiet = _prop(market="anytime_td", value=0.0, played=(1, 2, 3, 4, 5))
    assert FB.td_note(quiet, _game({me: [6]})) == "", "a player who does not score like a starter"
    assert FB.td_note(_prop(market="anytime_td", value=1.0, pos="QB"), _game({me: [6]})) == "", \
        "a quarterback's touchdowns were not measured"
    was = _switch("off")
    try:
        assert FB.td_note(scorer, _game({me: [6]})) == "", "switched off"
    finally:
        _switch(was)
    src = (ROOT / "engine" / "touchdowns.py").read_text(encoding="utf-8")
    assert "back_mult" not in src and "caveats.append(back_note)" in src


def test_the_fit_reads_the_same_rule_and_the_map_says_where_it_lands():
    src = (ROOT / "firstbackfit.py").read_text(encoding="utf-8")
    assert "from engine import firstback as FB" in src and "len(missed) >= FB.MIN_MISSED" in src
    assert "form < FB.FLOOR.get(market" in src and "HF.one_se(_scaled(" in src and "r = _ratio(train)" in src
    assert "base *= hurt_mult(filed, wk, team, name, pos, market)" in src, "the questionable tag's cut is in the base"
    from engine import wiremap
    row = [r for r in wiremap.FITS if r[0] == "firstbackfit"]
    assert row and row[0][1] == "number" and row[0][2] == ("engine.firstback",)
    assert FB.MIN_MISSED == 2 and FB.MIN_GAMES == 3
    doc = " ".join(FB.__doc__.split())
    assert "OUR OWN PICKS, 2026" in doc and "QB_FIRST_BACK" in doc


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
