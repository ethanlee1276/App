"""A game report says one verdict a player (7 December 2026).

Ethan: "We have a lot of data in the game reports that'll say one person will do good, and then somewhere else will
say it'll do bad, or the top picks for the game will be different." A report spoke for a player from two places: its
matchup read (the defense against his position, his role, his form: "Breakout candidate", "Fade") and its picks (its
card holds the board's best pick a player). Step ACZ settled a read whose only pick from us went the other way; a
read that also carried a pick on its own side stayed a breakout candidate beside a card taking his under, and the
parlays, built from every pick the report shows, could take both sides of him. What holds (gamereport.one_verdict):

  * the card's pick on a player is the report's verdict on him: a read leaning against it is mixed (neutral, its
    reason and the card's pick side by side), its own side's picks go with it, and it leaves the breakout list;
  * a read that agrees with the card's pick stands, as does a read on a player the card has no pick on, unless our
    Most Likely pick the other way is at least as likely as the pick on its own side;
  * every league's report runs it first (`finish`), and QB_ONE_VERDICT=off leaves the reads as they were.

    python3 tests/test_a_report_says_one_verdict_a_player.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import breakouts as BO                    # noqa: E402
from engine import gamereport as GR                   # noqa: E402

SRC = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")


def _row(player="Jay Star", market="pts", side="UNDER", line=25.5, p=0.66, team="BOS", **kw):
    r = {"player": player, "team": team, "opponent": "MIA" if team == "BOS" else "BOS", "market": market,
         "market_label": market, "side": side, "line": line, "odds": -150, "book": "DraftKings", "model_prob": p,
         "tier": "Top"}
    r.update(kw)
    return r


def _read(read="breakout", player="Jay Star", **kw):
    r = {"player": player, "team": "BOS", "opp": "MIA", "pos": "", "read": read, "label": "Breakout spot",
         "pro": ["MIA allows the 2nd-most points a game (119.4)"], "con": ["MIA allows the fewest rebounds (40.2)"],
         "notes": [], "lean": ["pts"], "usage": {"mpg": 34.0}}
    r.update(kw)
    return r


def _ctx(reads, rows):
    return SimpleNamespace(reads=reads, result={"likely_board": {"rows": rows}}, teams=("MIA", "BOS"),
                           featured=False, sport="nba", away="MIA", home="BOS")


def test_a_read_against_the_cards_pick_takes_the_cards_side():
    card = _row(market="pts", side="UNDER", line=25.5, p=0.66)
    x = _read(matchup_pick=_row(market="reb", side="OVER", line=8.5, p=0.61),
              pick=_row(market="ast", side="OVER", line=5.5, p=0.58))
    assert GR.one_verdict(_ctx([x], [card])) == 1
    assert x["read"] == "neutral" and x["label"] == "Neutral" and x["mixed_was"] == "breakout"
    assert x["mixed"] == "MIA allows the 2nd-most points a game (119.4)"
    assert x["mixed_pick"]["side"] == "UNDER" and x["mixed_pick"]["market"] == "pts"
    assert "matchup_pick" not in x and "pick" not in x, "the read's own side's picks go with it"
    assert GR.mixed_line(x).startswith("The numbers point both ways: MIA allows the 2nd-most points a game (119.4), "
                                       "but our number takes Under 25.5 pts")
    # off the breakout list, so the big-day line and Players to watch never name him for a big day
    other = _read(player="Al Wing")
    names = [i["player"] for b in BO.blocks([x, other]) if b.get("type") == "verdicts" for i in b["items"]]
    assert names == ["Al Wing"], names


def test_a_fade_against_the_cards_over_is_settled_on_its_own_reason():
    x = _read("tough", label="Tough matchup", pick=_row(market="reb", side="UNDER", line=8.5, p=0.6))
    GR.one_verdict(_ctx([x], [_row(market="pts", side="OVER", line=21.5, p=0.7)]))
    assert x["read"] == "neutral" and x["mixed"] == "MIA allows the fewest rebounds (40.2)" and "pick" not in x


def test_a_read_that_agrees_or_has_no_card_pick_stands():
    same = _read(matchup_pick=_row(market="reb", side="OVER", line=8.5, p=0.61))
    alone = _read(player="Al Wing", matchup_pick=_row(player="Al Wing", market="reb", side="OVER", p=0.61))
    n = GR.one_verdict(_ctx([same, alone], [_row(market="pts", side="OVER", line=24.5, p=0.64)]))
    assert n == 0 and same["read"] == "breakout" and alone["read"] == "breakout" and "matchup_pick" in same
    # a neutral read leans nowhere, so nothing to settle
    flat = _read("neutral")
    assert GR.one_verdict(_ctx([flat], [_row()])) == 0 and flat["read"] == "neutral"


def test_with_no_card_pick_the_likelier_of_our_picks_wins():
    other = _row(player="Al Wing", market="pts", side="UNDER", line=18.5, p=0.66)
    weaker = _read(player="Al Wing", matchup_pick=_row(player="Al Wing", market="reb", side="OVER", p=0.58),
                   pick_other_side=other)
    assert GR.one_verdict(_ctx([weaker], [])) == 1 and weaker["read"] == "neutral"
    assert weaker["mixed_pick"]["side"] == "UNDER"
    stronger = _read(player="Al Wing", matchup_pick=_row(player="Al Wing", market="reb", side="OVER", p=0.71),
                     pick_other_side=other)
    assert GR.one_verdict(_ctx([stronger], [])) == 0 and stronger["read"] == "breakout"


def test_the_switch_and_every_leagues_report_runs_it_first():
    x = _read(matchup_pick=_row(market="reb", side="OVER", line=8.5, p=0.61))
    os.environ["QB_ONE_VERDICT"] = "off"
    try:
        assert GR.one_verdict(_ctx([x], [_row()])) == 0 and x["read"] == "breakout"
    finally:
        os.environ.pop("QB_ONE_VERDICT", None)
    i = SRC.index("def finish(c: Ctx, sections_fns, short_fn) -> dict:")
    body = SRC[i:SRC.index("    built = {}", i)]
    assert body.rstrip().endswith("one_verdict(c)"), "settled before any section says a player"
    assert "return finish(c, fns, short)" in (ROOT / "engine" / "leaguereport.py").read_text(encoding="utf-8")
    # a fault leaves the reads as they were
    assert GR.one_verdict(SimpleNamespace(reads=[x])) == 0 and x["read"] == "breakout"


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
