"""A receiver or back who plays through a questionable tag is priced under his form (step AJE, 29 November 2026).

Ethan, 29 November: "create new ideas that could help select better picks, better player prop picks". Since step ACA
the board builds a questionable man's props once his club's inactives are posted and he is not on them, and it priced
him as if he were healthy. Measured (hurtfit.py, 2017-2026, the board's base): receivers, tight ends and backs who
played through a questionable tag came in under the base where men on no report did not, catches and receiving yards
in all ten seasons; a quarterback's passing showed nothing. What these hold:

  * the tag counts while he is still listed questionable (or a game-time decision) and once the inactives clear him
    from it; doubtful, out, another team's man of the same name, or no listing count for nothing;
  * the cut is MULT on the four measured markets only (catches, receiving yards, carries, rushing yards), rushing for
    backs only, never a quarterback, never another league, never with QB_PLAYING_HURT off;
  * it is priced in the projection's lineup step, beside the quarterback change, outside the hand-tuned cap, and the
    card says why in words that name no one's pronoun;
  * the fit reads the module's own tags and names, and the fit map says where it lands.

    python3 tests/test_a_player_playing_hurt_comes_in_under_his_form.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import playinghurt as H  # noqa: E402
from engine.models import (DefenseProfile, Game, GameLog, Injury, Prop, SportsbookLine, Team, Weather,  # noqa: E402
                           PASS_YDS, REC_YDS, RECEPTIONS, RUSH_YDS)


def _prop(player="Nico Collins", team="HOU", pos="WR", market=REC_YDS):
    return Prop(player=player, team=team, opponent="TEN", position=pos, market=market,
                logs=[GameLog(w, "x", 60.0) for w in range(1, 6)], career_avg=60.0, vs_opponent_avg=None,
                lines=[SportsbookLine("book", 59.5, -110, -110)], usage_role="wr1")


def _inj(player="Nico Collins", team="HOU", status="QUESTIONABLE", pos="WR"):
    return Injury(player=player, team=team, position=pos, role=pos.lower(), status=status)


def _game(injuries):
    g = Game(home="HOU", away="TEN", weather=Weather())
    g.injuries = list(injuries)
    return g


def test_the_tag_counts_while_listed_and_once_the_inactives_clear_him():
    p = _prop()
    assert H.tag_of(p, [_inj()]) == ("QUESTIONABLE", False)
    assert H.tag_of(p, [_inj(status="GTD")]) == ("GTD", False)
    cleared = _inj()
    cleared.cleared, cleared.status = "QUESTIONABLE", "ACTIVE"
    assert H.tag_of(p, [cleared]) == ("QUESTIONABLE", True), "the inactives clear him to play: he plays hurt"
    for status in ("DOUBTFUL", "OUT", "IR", "ACTIVE"):
        assert H.tag_of(p, [_inj(status=status)]) == ("", False), status
    assert H.tag_of(p, [_inj(team="TEN")]) == ("", False), "another team's man of the same name"
    assert H.tag_of(p, [_inj(player="Someone Else")]) == ("", False)
    assert H.tag_of(_prop(player="D.J. Moore", team="CHI"), [_inj(player="DJ Moore", team="CHI")])[0] == "QUESTIONABLE"
    assert H.tag_of(_prop(player="Marvin Harrison Jr.", team="ARI"), [_inj(player="Marvin Harrison", team="ARI")])[0]
    assert H.tag_of(_prop(team="LAR"), [_inj(team="LA")])[0] == "QUESTIONABLE", "one club, two spellings"


def test_the_cut_reaches_the_measured_markets_and_positions_only():
    g = _game([_inj(), _inj(player="Joe Mixon", pos="RB"), _inj(player="C.J. Stroud", pos="QB")])
    m, why = H.effect(_prop(), g)
    assert m == 0.91 and why == ("Playing hurt: Nico Collins is listed questionable this week, and since 2017 players "
                                 "who played through a questionable tag came in about 12% under their usual "
                                 "receiving yards (measured) (×0.91)"), why
    for word in (" his ", " her ", " he ", " she ", " him "):
        assert word not in f" {why} ", word
    assert H.effect(_prop(market=RECEPTIONS), g)[0] == 0.92
    assert H.effect(_prop(market=RUSH_YDS), g) == (1.0, ""), "rushing was measured for backs"
    assert H.effect(_prop(player="Joe Mixon", pos="RB", market=RUSH_YDS), g)[0] == 0.97
    assert H.effect(_prop(player="Joe Mixon", pos="RB", market="rush_att"), g)[0] == 0.95
    assert H.effect(_prop(player="Joe Mixon", pos="RB", market=RECEPTIONS), g)[0] == 0.92
    assert H.effect(_prop(player="C.J. Stroud", pos="QB", market=PASS_YDS), g) == (1.0, ""), "a quarterback showed nothing"
    assert H.effect(_prop(market="anytime_td"), g) == (1.0, ""), "touchdowns swung too much to act on"
    assert H.effect(_prop(), _game([])) == (1.0, "")
    assert H.effect(_prop(), g, sport="cfb") == (1.0, ""), "measured on the NFL only"
    cleared = _inj()
    cleared.cleared, cleared.status = "QUESTIONABLE", "ACTIVE"
    assert H.effect(_prop(), _game([cleared]))[1].startswith(
        "Playing hurt: Nico Collins was listed questionable this week and is active, and since 2017")
    was = os.environ.get(H.HOLD_ENV)
    os.environ[H.HOLD_ENV] = "off"
    try:
        assert H.effect(_prop(), g) == (1.0, ""), "switched off"
    finally:
        if was is None:
            os.environ.pop(H.HOLD_ENV, None)
        else:
            os.environ[H.HOLD_ENV] = was
    assert H.MULT == {"receptions": 0.92, "rec_yds": 0.91, "rush_att": 0.95, "rush_yds": 0.97}


def test_the_projection_prices_it_in_the_lineup_step():
    from engine.projection import build_projection
    opp = Team(abbr="TEN", name="TEN", defense=DefenseProfile(team="TEN"))
    base = build_projection(_prop(), _game([]), opp)
    now = build_projection(_prop(), _game([_inj()]), opp)
    assert abs(now.mean / base.mean - 0.91) < 1e-6, (now.mean, base.mean)
    steps = {s["key"]: s for s in now.chain["steps"]}
    assert steps["lineup"]["mult"] == 0.91 and "Playing hurt" in steps["lineup"]["why"]
    assert steps["injury"]["mult"] == 1.0, "measured, so outside the hand-tuned cap"
    assert any(r.startswith("Playing hurt: Nico Collins") for r in now.reasons)
    college = build_projection(_prop(), _game([_inj()]), opp, sport="cfb")
    assert "Playing hurt" not in " ".join(college.reasons)


def test_the_fit_reads_the_same_tags_and_the_map_says_where_it_lands():
    src = (ROOT / "hurtfit.py").read_text(encoding="utf-8")
    assert "from engine import playinghurt as H" in src and '"q": tag in H.TAGS' in src
    assert "H._team(r.get(\"team\"))" in src and "H._name(name)" in src
    from engine import wiremap
    row = [r for r in wiremap.FITS if r[0] == "hurtfit"]
    assert row and row[0][1] == "number" and row[0][2] == ("engine.playinghurt",)
    proj = (ROOT / "engine" / "projection.py").read_text(encoding="utf-8")
    assert "lineup_mult = _qb_mult * _mate_mult * _hurt_mult" in proj
    doc = " ".join(H.__doc__.split())
    assert "catches and receiving yards in every one of the ten seasons" in doc and "his carries in eight" in doc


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
