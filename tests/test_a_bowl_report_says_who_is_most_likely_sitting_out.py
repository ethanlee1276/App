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
    assert said == ["Most likely not playing: Reed Harris (second receiver). No sportsbook we read has a price on him so far, "
                    "with prices up on 5 of the team's players. In this season's bowls about nine in ten leaders left "
                    "off like that did not play"], said
    assert B.short(r, "Arizona State").startswith("Arizona State most likely plays this bowl without Reed Harris")


def test_when_every_leader_has_a_price_it_says_so_with_the_fair_count():
    """The study first counted 28 of 31 and 139 of 151. A bet on a man who does not play is voided and leaves no price in our
    file, so four of the 28 most likely had one: nine in ten, both ways round, is what can be said."""
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer", "Al Runner", "Camron Lacy", "Bo Runner", "Reed Harris"])
    assert r["unpriced"] == [], r
    assert B.say(r) == ["The sportsbooks have a price on every one of the season's leaders not already listed out. In this "
                        "season's bowls about nine in ten men like that played"], B.say(r)


def test_a_man_the_school_already_lists_out_is_not_said_twice():
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer", "Al Runner", "Camron Lacy", "Bo Runner"], out=["Reed Harris"])
    assert r["unpriced"] == [], r


def test_before_the_prices_are_up_nobody_is_named():
    r = B.read(BOWL, _team(), DAYS, ["Sam Passer"])
    assert r["unpriced"] == [] and "too few prices" in B.say(r)[0] and B.short(r, "x") == "", (r, B.say(r))


def test_a_playoff_game_says_the_starters_play_and_names_nobody():
    r = B.read(PLAYOFF, _team(), DAYS, ["Sam Passer", "Al Runner", "Bo Runner"])
    assert "so the starters play" in B.say(r)[0] and B.short(r, "x") == "", r


def test_the_report_carries_it():
    from engine import gamereport as G
    g = {"home": "ASU", "away": "WASH", "date": "2026-12-30", "scan": {}}
    reads = B.reads([BOWL], {"ASU": _team(), "WASH": _team()}, {"ASU": DAYS, "WASH": DAYS},
                    [["Sam Passer", "Al Runner", "Bo Runner", "Camron Lacy"]])
    names = {"ASU": "Arizona State", "WASH": "Washington"}
    c = G.Ctx(g, {B.KEY: reads, "games": [g]}, names=names, sport="cfb")
    text = str(G.sec_injuries(c))
    assert text.count("Most likely not playing: Reed Harris") == 2, text
    assert "who plays in this bowl" in text
    assert "most likely plays this bowl without" in str(G.sec_short(c, {})), G.sec_short(c, {})
    reads = B.reads([PLAYOFF], {"ASU": _team(), "WASH": _team()}, {"ASU": DAYS, "WASH": DAYS}, [["Sam Passer"]])
    text = str(G.sec_injuries(G.Ctx(g, {B.KEY: reads, "games": [g]}, names=names, sport="cfb")))
    assert text.count("A playoff game, so the starters play") == 1, text


def test_the_build_makes_the_read_from_the_names_the_pull_priced():
    src = open(os.path.join(ROOT, "cfb_build.py"), encoding="utf-8").read()
    assert 'games[i]["priced_men"] = sorted(_who.union(' in src
    assert 'out[_bowls.KEY] = _bowls.reads(games, _su_players, _su_days,' in src


def test_a_man_with_only_a_ladder_or_a_first_touchdown_price_is_priced():
    """The pull itself, on one saved payload: he is on the board's list, so "no sportsbook has a price on him" is true."""
    import datetime as dt
    import cfb_build as C
    from engine.sources import oddsapi
    soon = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5)).strftime("%Y-%m-%dT%H:%MZ")

    def market(key, man, name="Over"):
        return {"key": key, "outcomes": [{"name": name, "description": man, "point": 40.5, "price": -110}]}
    payload = {"id": "e1", "bookmakers": [{"key": "fanduel", "title": "FanDuel", "markets": [
        market("player_rush_yds", "Al Runner"), market("player_reception_yds_alternate", "Reed Harris"),
        market("player_1st_td", "Ty End", "Yes")]}]}
    games = [{**BOWL, "game_id": "1", "kickoff": soon}]
    was = oddsapi.fetch_event_odds, oddsapi.event_cache_age
    try:
        oddsapi.fetch_event_odds, oddsapi.event_cache_age = (lambda *a, **k: (payload, {})), (lambda *a, **k: 60.0)
        C.attach_player_quotes(games, {"1": {"event_id": "e1"}}, True, cap=0)
    finally:
        oddsapi.fetch_event_odds, oddsapi.event_cache_age = was
    assert games[0]["priced_men"] == ["Al Runner", "Reed Harris", "Ty End"], games


def test_the_reads_never_leave_with_a_board():
    """They are the member's report's: a free reader's copy of the board must not carry who sits (engine/gate)."""
    from pathlib import Path
    from engine import gate
    d = Path(tempfile.mkdtemp())
    (d / "web").mkdir()
    was, gate.FULL_DIR = gate.FULL_DIR, d / "full"
    try:
        for path in gate.publish({"date": "2026-12-30", "games": [], B.KEY: {"ASU": {"unpriced": ["Reed Harris"]}}},
                                 d / "web" / "cfb.json"):
            assert "Reed Harris" not in Path(path).read_text(), path
    finally:
        gate.FULL_DIR = was


def test_a_team_with_no_leader_to_speak_of_says_nothing():
    r = B.read(BOWL, _team(), DAYS[:5], ["Sam Passer", "Al Runner", "Bo Runner", "Ty End"])
    assert r["kind"] == "bowl" and B.say(r) == [], "five games in, nobody is a season's leader: no line, and no heading"
    everyone = B.read(BOWL, _team(), DAYS, list(_team()))
    assert "every one of the season's leaders not already listed out" in B.say(everyone)[0], B.say(everyone)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
