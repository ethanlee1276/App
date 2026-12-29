"""The board's self-check reads the game reports' picks, their parlays, the SGPX tickets and each game's sim.

9 December 2026, the December audit's section 7 (docs/QELLYS_FULL_AUDIT_PROMPT.md: "Make contradictions.py check
that the report's picks, its parlays and the sim never disagree inside one game"). engine/contradictions read the
Edge picks, Most Likely, the one board, the matchup picks and the plans; a report's pick, a ticket's leg and an SGPX
leg were not in it. What is held here:
  * a report pick over and a report parlay leg under on one player's line is BOTH WAYS, and so is an SGPX leg against
    either;
  * a leg carries no chance of its own here (a ticket's leg can be held to the book's by design), so one bet is never
    called "two numbers" over a leg;
  * a kept started game's report bets are not called STARTED (engine/reportkeep keeps them on purpose);
  * with the kept sims, a report pick, a ticket's leg or an SGPX leg whose game's sim puts the median well across the
    line is SIM AGAINST; one within the gap is not;
  * a pick against its player's read is one bet to look at, however many cards and tickets it is on (29 December
    2026: the NFL's count read 27 with one game left to play); not one whose card or ticket says so, not one of a game
    that has started, not another club's man with his name, and not a touchdown or an interception.

Run directly: `python3 tests/test_the_self_check_reads_the_reports_parlays_sgpx_and_the_sim.py`
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import contradictions as C  # noqa: E402
from engine import simsignature as SS  # noqa: E402

NOW = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)
PAST = "2026-12-09T17:00:00Z"


def _leg(who, team, market, side, line, p=0.66, **kw):
    return {"player": who, "team": team, "market": market, "side": side, "line": line, "odds": -150, "p": p, **kw}


BOARD = {
    "date": "2026-12-09",
    "report_bets": [dict(_leg("Jaylen Brown", "BOS", "pts", "OVER", 24.5), model_prob=0.62, kickoff=PAST),
                    dict(_leg("Trae Young", "ATL", "ast", "OVER", 10.5), model_prob=0.60)],
    "game_parlays": {"games": [{"away": "BOS", "home": "ATL", "twos": [
        # Under 23.5 beside the report's over 24.5 cannot both win (an under at 26.5 would be a window, not this).
        {"legs": [_leg("Jaylen Brown", "BOS", "pts", "UNDER", 23.5), _leg("Jalen Johnson", "ATL", "reb", "OVER", 9.5)],
         "joint": 0.4}], "threes": [], "scorers": []}]},
    "sgpx": {"slots": [{"posted_at": "2026-12-09T16:00:00Z", "props": [
        {"legs": [_leg("Trae Young", "ATL", "ast", "UNDER", 9.5), _leg("Jayson Tatum", "BOS", "pts", "OVER", 27.5)],
         "joint": 0.35}]}]},
}


def test_report_picks_parlay_legs_and_sgpx_legs_are_read_against_each_other():
    found = C.scan(BOARD, now=NOW)
    both = [f for f in found if f["kind"] == "BOTH WAYS"]
    who = sorted(f["player"] for f in both)
    assert who == ["Jaylen Brown", "Trae Young"], found
    assert not [f for f in found if f["kind"] == "TWO NUMBERS"], "a leg carries no chance of its own"
    assert not [f for f in found if f["kind"] == "STARTED"], "a kept started game's report bets are kept on purpose"
    boards = {e["board"] for e in C.entries(BOARD)}
    assert {"Report picks", "Report parlays", "SGPX"} <= boards


def test_the_games_sim_is_held_against_them():
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        (base / "nba").mkdir()
        sim = {"sim": {"away": "BOS", "home": "ATL", "players": [
            {"name": "Jaylen Brown", "lines": {"pts": {"p50": 19.0}}},       # well under the 24.5 the report took over
            {"name": "Jalen Johnson", "lines": {"reb": {"p50": 9.0}}},       # under the 9.5 by less than the gap
            {"name": "Jayson Tatum", "lines": {"pts": {"p50": 30.0}}}]}}     # with the SGPX leg's over
        with gzip.open(base / "nba" / "2026-12-09_BOS_ATL.json.gz", "wt", encoding="utf-8") as fh:
            json.dump(sim, fh)
        sims = SS.Sims(base, sport="nba")
        found = C.scan(BOARD, now=NOW, sims=sims)
    against = [f for f in found if f["kind"] == "SIM AGAINST"]
    assert [f["player"] for f in against] == ["Jaylen Brown"], against
    assert "the game's sim puts his median at 19" in against[0]["text"]


READ = {"player": "Stefon Diggs", "team": "WAS", "read": "tough", "label": "Tough matchup",
        "lean": ["receptions", "rec_yds"]}
DIGGS = dict(_leg("Stefon Diggs", "WAS", "rec_yds", "OVER", 29.5, p=0.62), market_label="Receiving Yards",
             sgpx_game="WAS@NYG")


def _against_its_read(said=False, read=READ, pick=DIGGS, **game):
    """A board with one pick against its player's read everywhere a board can carry it: the Most Likely list, the
    report's card, two of the game's parlays and an SGPX ticket. ``said``: each of them says so, in the words the
    site writes. The game is tonight's (8:15 PM Eastern, seven hours after NOW)."""
    from engine import gameparlays as GP
    from engine import sgpx as S
    leg = dict(pick, read_against={"read": read["read"], "label": read["label"], "side": "under"})
    mate = _leg("Malik Nabers", "NYG", "receptions", "OVER", 4.5, sgpx_game="WAS@NYG")
    own, his, ours = GP.read_against_words(leg, own=True), GP.read_against_words(leg), S._against(leg, {})
    ticket = lambda words: {"legs": [pick, mate], "joint": 0.4,                                # noqa: E731
                            "caveats": ["Malik Nabers is listed questionable"] + ([words] if said else [])}
    card = {"bet": dict({k: pick[k] for k in ("player", "team", "market", "line")}, side="over"),
            "why": ([own] if said else []) + ["Role: 22% of the targets"]}
    return {"date": "2026-12-09",
            "games": [dict({"away": "WAS", "home": "NYG", "date": "2026-12-09", "kickoff": "20:15"}, **game)],
            "scan_reads": {"WAS@NYG": {"players": [read]}},
            "most_likely": [dict(pick, model_prob=0.62, **({"matchup_warning": "x"} if said else {}))],
            "game_reports": [{"game": "WAS@NYG", "away": "WAS", "home": "NYG", "sections": [
                {"key": "facts", "blocks": [{"type": "p", "text": "x"}, {"type": "list", "items": ["y"]}]},
                {"key": "card", "blocks": [{"type": "picks", "items": [card]}]}]}],
            "report_bets": [dict(pick, model_prob=0.62, game="WAS@NYG", away="WAS", home="NYG")],
            "game_parlays": {"games": [{"away": "WAS", "home": "NYG", "twos": [ticket(his)], "threes": [ticket(his)],
                                        "scorers": []}]},
            "sgpx": {"slots": [{"posted_at": "2026-12-09T16:00:00Z", "props": [ticket(ours)]}]}}


def _reads_against(board):
    return [f["text"] for f in C.scan(board, now=NOW) if f["kind"] == "READ vs PICK"]


def test_a_pick_against_its_read_is_one_bet_however_many_places_show_it():
    assert _reads_against(_against_its_read()) == [
        "read “Tough matchup” (unders) but Most Likely: over 29.5 rec_yds (62%) (5 places on the board)"]
    # A second number on him is a second bet; a pick on the read's own side, or on a market it does not lean, is none.
    b = _against_its_read()
    b["most_likely"] += [dict(DIGGS, line=34.5), dict(DIGGS, side="UNDER", line=60.5), dict(DIGGS, market="rush_yds")]
    assert _reads_against(b)[1:] == ["read “Tough matchup” (unders) but Most Likely: over 34.5 rec_yds"]


def test_a_card_or_a_ticket_that_says_so_is_not_counted():
    b = _against_its_read(said=True)
    assert _reads_against(b) == [], "the reader is told, on every one of them"
    # …and each place that keeps quiet still is.
    slot, game, item = b["sgpx"]["slots"][0]["props"][0], b["game_parlays"]["games"][0], \
        b["game_reports"][0]["sections"][1]["blocks"][0]["items"][0]
    for holder, key, board in ((slot, "caveats", "SGPX"), (game["twos"][0], "caveats", "Report parlays"),
                               (item, "why", "Report picks")):
        was, holder[key] = holder[key], []
        got = _reads_against(b)
        assert len(got) == 1 and f"but {board}: over 29.5 rec_yds" in got[0] and "places" not in got[0], got
        # Words about somebody else on the ticket say nothing of him.
        if board != "Report picks":
            holder[key] = ["Malik Nabers over 4.5 receptions goes against this report's tough matchup for Nabers: x"]
            assert _reads_against(b) == got
        holder[key] = was
    assert _reads_against(b) == []


def test_a_started_games_picks_are_not_read_against_reads_made_since():
    # (A list that posts fresh lets a started game's picks go, so the Most Likely row is off this board.)
    def left(kept=(), **game):
        b = _against_its_read(**game)
        b["most_likely"] = []
        for k in kept:
            (b["game_reports"] if k == "report" else b["game_parlays"]["games"])[0]["kept"] = "2026-12-09T17:00:00Z"
        return _reads_against(b)
    assert len(left()) == 1 and "(4 places on the board)" in left()[0], "tonight's game is still to start"
    assert left(live={"state": "live"}) == [] == left(live={"state": "final"})
    assert left(kickoff="12:00") == [] == left(date="2026-12-06"), "an hour ago, and on Sunday"
    assert left(kept=["report"]) == [] == left(kept=["parlays"]), "the report is the one from before the start"


def test_another_clubs_man_a_touchdown_and_an_interception_are_none():
    tackles = dict(DIGGS, player="Byron Young", team="LAR", market="tackles_assists", line=3.5)
    read = dict(READ, player="Byron Young", team="PHI", lean=["tackles_assists"])
    assert _reads_against(_against_its_read(read=read, pick=tackles)) == [], "the Eagles' Byron Young is the tough one"
    assert len(_reads_against(_against_its_read(read=dict(read, team="LAR"), pick=tackles))) == 1
    for blank in (dict(read, team=None), dict(read, team="")):
        assert len(_reads_against(_against_its_read(read=blank, pick=tackles))) == 1, "no club to tell them apart by"
    # Two men of one name, each against his own read at one number, are two bets.
    b = _against_its_read(read=read, pick=tackles)
    b["scan_reads"]["WAS@NYG"]["players"].append(dict(read, team="LAR"))
    b["most_likely"].append(dict(tackles, team="PHI"))
    assert len(_reads_against(b)) == 2
    # No read leans a touchdown or an interception (gamescan._NO_LEAN_MARKETS), whatever its list of markets says.
    for m in ("anytime_td", "pass_td", "pass_int"):
        assert _reads_against(_against_its_read(read=dict(READ, lean=[m]), pick=dict(DIGGS, market=m))) == [], m


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
