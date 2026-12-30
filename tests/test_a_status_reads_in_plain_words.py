"""A ruled-out or doubtful starter reads in plain words on the desk, whatever his platform calls him.

The 2026-12-16 review of the fantasy desks found the to-do list printing each platform's own code after "is":
"Ja'Marr Chase is injury_reserve: start Tee Higgins", and "is ir-r", "is o", "is susp", "is pup-r", "is
suspension". The lineup's chip printed the same codes ("INJURY_RESERVE", "IR-R"). And a starter the desk counts down
because he missed his team's last games read "Puka Nacua is listed: 48% to play" when nobody had listed him.

Now with_week labels a ruled-out man "Out", "IR", "PUP list", "NFI list", "Suspended", "Inactive" or "Reserve"
(the league's own code kept beside it), the to-do list says "is on IR", "is out", "is suspended", and a man counted
down for missed games reads "missed his team's last game".
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import fantasy_lineup as FL                       # noqa: E402
from engine import fantasy_todo as TD                         # noqa: E402
from engine import fantasyweek as FW                          # noqa: E402

SLOTS = ["QB", "RB", "WR"]
#: Every spelling a league hands the desk for a man who will not play, and how the to-do list should say it.
SPELLINGS = {"IR": "on IR", "INJURY_RESERVE": "on IR", "IR-R": "on IR", "Injured Reserve": "on IR",
             "Out": "out", "OUT": "out", "O": "out", "SUSP": "suspended", "Sus": "suspended",
             "SUSPENSION": "suspended", "PUP-R": "on the PUP list", "PUP-P": "on the PUP list",
             "NFI-A": "on the NFI list"}
LABELS = {"Out", "IR", "PUP list", "NFI list", "Suspended", "Inactive", "Reserve"}


def _means(**star):
    return {"Star Back": {"position": "RB", "fp_ppr": 18.0, "_games": 12, **star},
            "Spare Back": {"position": "RB", "fp_ppr": 9.0, "_games": 12},
            "Signal Caller": {"position": "QB", "fp_ppr": 20.0, "_games": 12},
            "Wide Out": {"position": "WR", "fp_ppr": 14.0, "_games": 12}}


ROSTER = [{"player": "Star Back", "position": "RB", "starting": True},
          {"player": "Spare Back", "position": "RB", "starting": False},
          {"player": "Signal Caller", "position": "QB", "starting": True},
          {"player": "Wide Out", "position": "WR", "starting": True}]


def _row(lineup, name):
    return next(r for r in lineup["starters"] + lineup["bench"] if r.get("player") == name)


def test_every_platform_s_out_reads_as_words_on_the_list_and_the_chip():
    for code, words in SPELLINGS.items():
        means = FW.with_week(_means(), {}, [r["player"] for r in ROSTER], statuses={"Star Back": code})
        L = FL.lineup(ROSTER, SLOTS, {}, means)
        week = _row(L, "Star Back")["week"]
        assert week["status"] in LABELS and FW.is_out(week["status"]), (code, week)
        assert week["league_status"] == code, "the league's own code is kept beside the label"
        title = TD.build(lineup=L)[0]["title"]
        assert title == f"Star Back is {words}: start Spare Back", (code, title)


def test_a_status_it_does_not_know_still_reads_as_out():
    assert TD._why_out({"play": 0, "status": "NOT_WITH_TEAM"}) == "out"
    assert FW.out_label("RESERVE") == "Reserve" and FW.is_out("Reserve")


def test_a_man_counted_down_for_missed_games_is_not_called_listed():
    for star, statuses, want in (
            ({"_missed": 1}, None, "Star Back missed his team's last game: 48% to play"),
            ({"_missed": 3}, None, "Star Back missed his team's last 3 games: 19% to play"),
            ({"_missed": 2}, {"Star Back": "Q"},
             "Star Back is questionable and missed his team's last 2 games: 57% to play")):
        roster = [r for r in ROSTER if r["player"] != "Spare Back"]
        means = FW.with_week(_means(**star), {}, [r["player"] for r in roster], statuses=statuses)
        L = FL.lineup(roster, SLOTS, {}, means)
        risks = [t["title"] for t in TD.build(lineup=L) if t["kind"] == "risk"]
        assert risks == [want], (star, statuses, risks)


def test_a_listed_man_still_reads_as_listed():
    week = {"status": "Questionable", "play": 0.65}
    assert TD._why_unsure(week) == "is questionable"
    assert TD._why_unsure({"status": "D", "play": 0.01}) == "is doubtful"
    assert TD._why_unsure({"play": 0.8}) == "is on the injury report", "on the report with no designation"


def test_a_fill_in_and_a_man_who_may_be_rested_read_as_sentences():
    """The two statuses the week's file gives healthy men (fantasyqb, fantasyweek.REST_SAID). The list said "Star Back is
    may be rested: 60% to play" and "is backup to geno smith: 35% to play" (30 December 2026)."""
    for status, want in (("May be rested", "may be rested"), ("Likely to be rested", "is likely to be rested"),
                         ("QUESTIONABLE, may be rested", "is questionable and may be rested"),
                         ("Backup to Geno Smith", "plays only if Geno Smith sits out")):
        lineup = {"starters": [{"player": "Star Back", "position": "RB", "week": {"status": status, "play": 0.6}}], "bench": []}
        titles = [t["title"] for t in TD.build(lineup=lineup) if t["kind"] == "risk"]
        assert titles == [f"Star Back {want}: 60% to play"], (status, titles)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
