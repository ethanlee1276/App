"""Every game's card goes as deep as a featured game's (engine/gamereport.card_deep_on, 15 December 2026).

The owner: "I feel like every NFL game should get the feature treatment because we're just kind of limiting all the
other games and not limiting the Lions game and Thursday nights and Monday nights ... go hard on Sundays too on all
games ... every other sport should also get the featured treatment where they all get a deeper research ... and
bigger reports". The research a report reads was already the same for every game; a featured game's treatment was
the deeper card (CARD_MAX_FEATURED picks against CARD_MAX). These hold:

  * a Sunday NFL game, an NBA game and a hockey game each rank CARD_MAX_FEATURED picks where they have them;
  * the seats past CARD_MAX go to bets the record trusts only: a doubted pick (a quarterback's pass-attempt over, an
    NBA steals under, a pick far above the book) or a read takes one of the first CARD_MAX seats where a game has
    too few bets, as before, never a deeper one, and a featured game's card is held to the same;
  * QB_CARD_DEEP=off puts every card back as it was (featured games deep, doubted picks last; the rest CARD_MAX);
  * the featured tags stay the owner's three, for their own record and the switch's fallback (no game wears a
    badge since 15 December: tests/test_the_featured_games_keep_their_own_record.py).

Run directly: `python3 tests/test_every_game_gets_the_featured_card.py`
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", "/tmp")

from engine import featured                      # noqa: E402
from engine import gamereport as GR             # noqa: E402

SRC = (ROOT / "engine" / "gamereport.py").read_text(encoding="utf-8")


def _row(player, p, odds, market="receptions", side="OVER", line=3.5, team="NYG", opp="WAS"):
    return {"player": player, "team": team, "opponent": opp, "market": market, "side": side, "line": line,
            "odds": odds, "model_prob": p, "bettable": True, "kind": "prop"}


def _card(rows, sport="nfl", featured_=False, teams=("NYG", "WAS")):
    c = SimpleNamespace(result={"likely_board": {"rows": rows}}, teams=teams, featured=featured_, sport=sport)
    return [r["player"] for r in GR._card_rows(c)]


NFL = [_row(f"Catcher {i}", 0.70 - i * 0.01, -200) for i in range(8)]
NBA = [_row(f"Big {i}", 0.70 - i * 0.01, -200, market="reb", line=8.5, team="BOS", opp="NYK") for i in range(8)]
NHL = [_row(f"Skater {i}", 0.70 - i * 0.01, -200, market="points", side="UNDER", line=0.5, team="TOR", opp="MTL")
       for i in range(8)]


def _off(fn):
    os.environ[GR.CARD_DEEP_ENV] = "off"
    try:
        return fn()
    finally:
        os.environ.pop(GR.CARD_DEEP_ENV, None)


def test_a_sunday_game_and_every_league_rank_six():
    assert GR.CARD_MAX == 4 and GR.CARD_MAX_FEATURED == 6 and GR.card_deep_on()
    assert _card(NFL) == [f"Catcher {i}" for i in range(6)], "a Sunday NFL game, no tag"
    assert _card(NBA, sport="nba", teams=("BOS", "NYK")) == [f"Big {i}" for i in range(6)]
    assert _card(NHL, sport="nhl", teams=("TOR", "MTL")) == [f"Skater {i}" for i in range(6)]
    assert _card(NFL[:3]) == ["Catcher 0", "Catcher 1", "Catcher 2"], "a game shows the bets it has, no more"


def test_the_deeper_seats_go_to_bets_the_record_trusts():
    arm = _row("Volume Arm", 0.72, -230, market="pass_att", line=32.5)               # gameparlays.QB_VOLUME_LEGS
    rows = [arm] + NFL[:5]
    assert _card(rows) == [f"Catcher {i}" for i in range(5)], "five trusted bets, the doubted pick stays off"
    assert _card(rows, featured_=True) == [f"Catcher {i}" for i in range(5)], "a featured card is held to the same"
    # Where a game has too few bets, a doubted pick still takes one of the first four seats, last, as before.
    assert _card([arm] + NFL[:2]) == ["Catcher 0", "Catcher 1", "Volume Arm"]
    steal = _row("Pickpocket", 0.74, -210, market="stl", side="UNDER", line=1.5, team="BOS", opp="NYK")
    assert _card([steal] + NBA[:5], sport="nba", teams=("BOS", "NYK")) == [f"Big {i}" for i in range(5)]
    assert _card([steal] + NBA[:3], sport="nba", teams=("BOS", "NYK")) == ["Big 0", "Big 1", "Big 2", "Pickpocket"]


def test_the_switch_puts_every_card_back_as_it_was():
    arm = _row("Volume Arm", 0.72, -230, market="pass_att", line=32.5)
    assert _off(lambda: _card(NFL)) == [f"Catcher {i}" for i in range(4)]
    assert _off(lambda: _card(NBA, sport="nba", teams=("BOS", "NYK"))) == [f"Big {i}" for i in range(4)]
    assert _off(lambda: _card([arm] + NFL[:5], featured_=True)) == [f"Catcher {i}" for i in range(5)] + ["Volume Arm"]
    assert not _off(GR.card_deep_on)


def test_the_featured_tags_stay_the_owners_three():
    assert featured.TAGS == ("lions", "thursday", "monday")
    assert featured.tags("nfl", "2026-12-20", "13:00", "CAR", "CIN") == [], "a Sunday game is no featured game"
    assert featured.tags("nfl", "2026-12-21", "20:15", "KC", "NE") == ["monday"]
    for words in ("I feel like every NFL game should get", "the feature treatment", "55 of 85 (64.7%)",
                  "155 of 238 (65.1%)", "34-68 at\n#: +28.51u", "Switch: QB_CARD_DEEP=off"):
        assert words in SRC, words


if __name__ == "__main__":
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
