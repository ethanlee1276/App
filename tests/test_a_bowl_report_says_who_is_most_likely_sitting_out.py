"""A bowl report names the season's leaders no sportsbook has a price on; a playoff game is a normal game.

Measured (engine/cfb/bowls): healthy leaders sit out about one ordinary bowl in four and one playoff game in fourteen,
and this season 28 of the 31 no book had a price on, with prices up on their team-mates, did not play. Held here: which
men count as leaders, who is named, what is said when the books have not posted yet, that a playoff game says the
opposite, and that a real report carries the lines.

Run directly: ``python3 tests/test_a_bowl_report_says_who_is_most_likely_sitting_out.py``
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine.cfb import bowls as B                          # noqa: E402

DAYS = [f"2026-{m:02d}-{d:02d}" for m, d in ((9, 5), (9, 12), (9, 19), (9, 26), (10, 3), (10, 10), (10, 17), (10, 24),
                                             (11, 7), (11, 14))]
BOWL = {"home": "ASU", "away": "WASH", "season_type": 3, "notes": "Example Bowl"}
PLAYOFF = {**BOWL, "notes": "College Football Playoff Quarterfinal at the Rose Bowl"}


def _man(role, days=DAYS, **per_game):
    return {"role": role, "games": {d: dict(per_game) for d in days}}


def _team():
    return {"Sam Passer": _man("QB", pass_att=30.0, rush_att=9.0), "Back Up": _man("QB", DAYS[:2], pass_att=8.0),
            "Al Runner": _man("RB", rush_att=15.0, receptions=1.0), "Bo Runner": _man("RB", rush_att=6.0),
            "Reed Harris": _man("WR", receptions=6.0), "Cam'ron Lacy": _man("WR", receptions=4.0),
            "Ty End": _man("TE", receptions=3.0), "Hurt Man": _man("WR", DAYS[:7], receptions=9.0)}


def test_a_bowl_and_a_playoff_game_are_told_apart_by_what_espn_bills_them_as():
    assert B.kind(BOWL) == "bowl" and B.kind(PLAYOFF) == "playoff"
    assert B.kind({**BOWL, "notes": ""}) == "", "a postseason game with no billing is not guessed"
    assert B.kind({**BOWL, "season_type": 2}) == "" and B.kind({}) == ""


def test_the_leaders_are_the_men_still_playing_at_the_seasons_end():
    got = B.leaders(_team(), DAYS)
    assert got == [("quarterback", "Sam Passer"), ("leading rusher", "Al Runner"), ("second back", "Bo Runner"),
                   ("second receiver", "Reed Harris"), ("third receiver", "Cam'ron Lacy")], got
    assert B.leaders(_team(), DAYS[:5]) == [], "five games is not a season"


def test_a_leader_no_book_has_a_price_on_is_named():
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer", "Al Runner", "Camron Lacy", "Ty End", "Bo Runner"])
    assert [x["player"] for x in r["unpriced"]] == ["Reed Harris"], r
    said = B.say(r)
    assert said == ["Most likely not playing: Reed Harris (second receiver). No sportsbook has a price on him, with prices "
                    "up on 5 of the team's players. In this season's bowls 28 of 31 healthy leaders left off like that "
                    "did not play"], said
    assert B.short(r, "Arizona State").startswith("Arizona State most likely plays this bowl without Reed Harris")


def test_a_man_the_school_already_lists_out_is_not_said_twice():
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer", "Al Runner", "Camron Lacy", "Bo Runner"], out=["Reed Harris"])
    assert r["unpriced"] == [], r


def test_before_the_prices_are_up_nobody_is_named():
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer"])
    assert r["unpriced"] == [] and "have not posted" in B.say(r)[0] and B.short(r, "x") == "", (r, B.say(r))


def test_a_playoff_game_says_the_starters_play_and_names_nobody():
    r = B.read(PLAYOFF, _team(), DAYS, ["Sam Passer", "Al Runner", "Bo Runner"])
    assert "healthy starters play" in B.say(r)[0] and B.short(r, "x") == "", r


def test_the_report_carries_it():
    from engine import gamereport as G
    g = {"home": "ASU", "away": "WASH", "date": "2026-12-30", "scan": {}}
    reads = B.reads([BOWL], {"ASU": _team(), "WASH": _team()}, {"ASU": DAYS, "WASH": DAYS},
                    [["Sam Passer", "Al Runner", "Bo Runner", "Camron Lacy"]])
    names = {"ASU": "Arizona State", "WASH": "Washington"}
    c = G.Ctx(g, {"bowl_reads": reads, "games": [g]}, names=names, sport="cfb")
    text = str(G.sec_injuries(c))
    assert text.count("Most likely not playing: Reed Harris") == 2, text
    assert "who plays in this bowl" in text
    assert "most likely plays this bowl without" in str(G.sec_short(c, {})), G.sec_short(c, {})
    reads = B.reads([PLAYOFF], {"ASU": _team(), "WASH": _team()}, {"ASU": DAYS, "WASH": DAYS}, [["Sam Passer"]])
    text = str(G.sec_injuries(G.Ctx(g, {"bowl_reads": reads, "games": [g]}, names=names, sport="cfb")))
    assert text.count("A playoff game, so healthy starters play") == 1, text


def test_the_build_makes_the_read_from_the_names_the_pull_priced():
    src = open(os.path.join(ROOT, "cfb_build.py"), encoding="utf-8").read()
    assert 'games[i]["priced_men"] = sorted(_who)' in src
    assert 'out["bowl_reads"] = _bowls.reads(games, _su_players, _su_days,' in src


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
