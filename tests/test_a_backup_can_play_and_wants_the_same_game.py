"""A parlay's backup is a man who can play, and who does best in the same game as the legs he would join (29 December 2026;
engine/gameparlays.backups, stands_beside).

Every posted parlay names, for each of its legs, the one to take if that man is out. It was the likeliest leg left that
could stand on the ticket at all: another bet on the very man who is out, a man listed as questionable himself, or the
other side's back beside a back who wants his own side ahead, which the ticket's own card would then warn of. What these
hold:

  * a man's backup is another man, never his own other bet;
  * a man on the injury report gives way to the next likeliest who is not, and one who is only listed as probable does not;
  * a back who does best with the other side ahead gives way, by the measured numbers (engine/scriptodds) where the league
    has them, by the game script each needs where it has none;
  * with nobody like that left, the likeliest that fits stands, as before: a leg is never left without a backup it had;
  * the tickets themselves, their legs and their prices do not move.

    python3 tests/test_a_backup_can_play_and_wants_the_same_game.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

from engine import gameparlays as GP                                # noqa: E402
from engine import scriptodds as K                                  # noqa: E402

GAME = {"home": "DET", "away": "NYG", "date": "2026-12-28", "spread": -7.0, "total": 50.5}


def _leg(player, team, market, line, p, pos, status="", side="OVER"):
    return {"player": player, "team": team, "opponent": "NYG" if team == "DET" else "DET", "home": "DET", "away": "NYG",
            "position": pos, "market": market, "side": side, "line": line, "odds": -200, "book": "FanDuel", "p": p,
            "game_date": "2026-12-28", **({"injury_status": status} if status else {})}


GIBBS = _leg("Jahmyr Gibbs", "DET", "rush_yds", 64.5, .66, "RB")
NABERS = _leg("Malik Nabers", "NYG", "receptions", 4.5, .69, "WR")
SKAT = _leg("Cam Skattebo", "NYG", "rush_yds", 44.5, .68, "RB")
LIKELY = _leg("Isaiah Likely", "NYG", "receptions", 2.5, .64, "TE")


def _names(ticket, pool, sport="nfl", game=GAME):
    return {b["for"]: b["leg"]["player"] for b in GP.backups(sport, {"legs": ticket}, pool, game)}


def test_a_back_who_wants_the_other_side_ahead_gives_way():
    # Nabers out: the likeliest leg left is Skattebo's yards, which do best with New York ahead; Gibbs' with Detroit.
    assert K.apart_words("nfl", [GIBBS, SKAT], K.shares("nfl", GAME)) and not K.apart_words("nfl", [NABERS, SKAT], K.shares("nfl", GAME))
    got = _names([GIBBS, NABERS], [GIBBS, NABERS, SKAT, LIKELY])
    assert got == {"Malik Nabers": "Isaiah Likely", "Jahmyr Gibbs": "Cam Skattebo"}, got
    assert not GP.stands_beside("nfl", SKAT, [GIBBS], GAME) and GP.stands_beside("nfl", SKAT, [NABERS, LIKELY], GAME)
    # Two catchers on opposite sides are not set against each other by the numbers, whatever the rule of thumb said.
    williams = _leg("Jameson Williams", "DET", "rec_yds", 39.5, .62, "WR")
    assert GP.PULL_APART in GP.pair_link("nfl", NABERS, williams, GAME)[3] and GP.stands_beside("nfl", williams, [NABERS], GAME)
    was = os.environ.get(K.SWITCH)
    os.environ[K.SWITCH] = "off"
    try:
        assert not GP.stands_beside("nfl", williams, [NABERS], GAME), "with no numbers the script each needs decides"
    finally:
        os.environ.pop(K.SWITCH) if was is None else os.environ.__setitem__(K.SWITCH, was)


def test_a_man_on_the_injury_report_gives_way():
    for status, want in (("QUESTIONABLE", "Darius Slayton"), ("GTD", "Darius Slayton"), ("probable", "Isaiah Likely"), ("ACTIVE", "Isaiah Likely")):
        likely = dict(LIKELY, injury_status=status)
        slayton = _leg("Darius Slayton", "NYG", "rec_yds", 24.5, .61, "WR")
        got = _names([GIBBS, NABERS], [GIBBS, NABERS, likely, slayton])
        assert got["Malik Nabers"] == want, (status, got)


def test_with_nobody_better_the_likeliest_that_fits_stands():
    hurt = dict(LIKELY, injury_status="QUESTIONABLE")
    assert _names([GIBBS, NABERS], [GIBBS, NABERS, SKAT, hurt])["Malik Nabers"] == "Cam Skattebo", "the likeliest of the two"
    assert _names([GIBBS, NABERS], [GIBBS, NABERS]) == {}, "and none is made up"


def test_a_mans_backup_is_never_another_bet_on_him():
    # "If Jahmyr Gibbs is out: Jahmyr Gibbs over 3.5 receptions", his likeliest other bet, said nothing to anybody.
    catches = _leg("Jahmyr Gibbs", "DET", "receptions", 3.5, .74, "RB")
    assert _names([GIBBS, NABERS], [GIBBS, NABERS, catches, LIKELY]) == {"Jahmyr Gibbs": "Isaiah Likely", "Malik Nabers": "Isaiah Likely"}
    assert _names([GIBBS, NABERS], [GIBBS, NABERS, catches]) == {}


def test_basketball_reads_the_injury_report_too():
    g = {"home": "BOS", "away": "MIA", "date": "2026-12-28", "spread": -6.5, "total": 228.5}
    one = lambda n, t, m, l, p, **k: dict(_leg(n, t, m, l, p, "F"), home="BOS", away="MIA", opponent="MIA" if t == "BOS" else "BOS", **k)  # noqa: E731
    a, b = one("Bam Adebayo", "MIA", "reb", 8.5, .68), one("Jaylen Brown", "BOS", "pts", 21.5, .66)
    c, d = one("Derrick White", "BOS", "ast", 3.5, .67, injury_status="QUESTIONABLE"), one("Payton Pritchard", "BOS", "ast", 3.5, .61)
    assert _names([a, b], [a, b, c, d], "nba", g) == {"Bam Adebayo": "Payton Pritchard", "Jaylen Brown": "Payton Pritchard"}


def test_the_tickets_do_not_move():
    H = __import__("test_how_a_pick_holds_up_in_each_kind_of_game")
    was = GP.backups
    now = H._night()[1]
    GP.backups = lambda *a, **k: []
    try:
        old = H._night()[1]
    finally:
        GP.backups = was
    bare = lambda x: json.dumps({k: [{q: v for q, v in t.items() if q != "backups"} for t in x.get(k) or []]      # noqa: E731
                                 for k in ("threes", "twos", "scorers")}, default=str, sort_keys=True)
    assert bare(now) == bare(old) and all(t["backups"] for k in ("threes", "twos") for t in now[k])


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
