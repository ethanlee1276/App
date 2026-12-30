"""Asked for our record, Ask tells it the way the Record page does (30 December 2026).

Found by reading what each look-up hands the model, on the site's own record file of that night:

  * "what's your record?" got the picks we stake alone, 4,298-3,014, under a page that leads with 7,332-8,636: those,
    the game reports' own picks, every game's parlays and the SGPX. Of hockey, which stakes nothing yet, it got 0-0;
  * "how did you do last night?" got the edge and Most Likely journals pooled, 122-67 and +0.17u, a number no page
    shows, and nothing of the 179 report picks and 312 parlays that settled that night;
  * "which parlays hit last night?" could not be answered at all, and a parlay's kind reached Ask under its key
    ("sgpx_td"), a goal scorer as "over 0.5 Anytime Goal";
  * every league's parlay table was 9,000 characters, more than an answer holds, so the whole of it was cut away.

What these hold, on a journal exported by the site's own code: the number is the page's own sum (js/app.js
everythingTotals, run here), and says what it is made of; a night is its three books, never added together; "today"
before 5 AM is the evening just played; the rows behind a number can be read, the parlays too; and the card under the
answer is the league's that was asked about.

    python3 tests/test_ask_tells_the_record_by_its_books.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from engine import askbot as AB, askcards as AC, ledger as L, parlayledger as PL  # noqa: E402
from engine.streak import eastern_today  # noqa: E402

APP = (ROOT / "web/js/app.js").read_text(encoding="utf-8")
ASK_JS = (ROOT / "web/js/ask.js").read_text(encoding="utf-8")
TODAY = eastern_today()


def AGO(n: int) -> str:
    return (dt.date.fromisoformat(TODAY) - dt.timedelta(days=n)).isoformat()


_INS = ("INSERT OR IGNORE INTO bets (ts, sport, date, game_day, player, market, side, line, odds, hit_prob, grade, stake_units, "
        "stake_dollars, status, category, pnl_units) VALUES ('t',?,?,?,?,?,?,?,-110,0.6,'',?,0,?,?,?)")


def _pick(conn, player, status, *, sport="nba", day=None, cat="main", market="fg3m", side="OVER", line=2.5):
    stake = 1.0 if cat == "main" else 0.1
    day = day or AGO(1)
    conn.execute(_INS, (sport, day, day, player, market, side, line, stake, status, cat,
                        round(stake * 100 / 110, 4) if status == "won" else -stake))


def _parlay(conn, source, status, legs, *, sport="nba", day=None, dec=3.5, chance=0.3, game="BOS@NYK"):
    day = day or AGO(1)
    n = conn.execute("SELECT COUNT(*) FROM parlays").fetchone()[0]
    cur = conn.execute("INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, source, status, "
                       "pnl_units, notional_units, at_start, assumed_dec, modeled_joint) "
                       "VALUES (?,?,?,?,'same_game',?,?,?,?,?,1.0,1,?,?)",
                       (f"{day}T12:00:00", sport, day, f"k{n}", len(legs), game, source, status,
                        round(dec - 1, 2) if status == "won" else -1.0, dec, chance))
    for i, (player, market, side, line, st, actual) in enumerate(legs, start=1):
        conn.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, status, actual) "
                     "VALUES (?,?,?,?,?,?,?,?,?)", (cur.lastrowid, i, player, "BOS", market, side, line, st, actual))
        _pick(conn, player, st, sport=sport, day=day, cat=PL.PARLAY_LEG_CATEGORY, market=market, side=side, line=line)


GOAL = lambda who, st="won", n=1: (who, "anytime_goal", "OVER", 0.5, st, n)  # noqa: E731


def _journal(path=":memory:"):
    """Last night: four edge bets 3-1, five Most Likely picks 3-2 (two of them hockey's), three report picks of the
    reports' own 1-2, and six parlays, three of which landed. Ten days ago an edge bet lost; two months ago another."""
    conn = L.connect(str(path))
    PL.ensure_schema(conn)
    for who, st in (("Edge A", "won"), ("Edge B", "won"), ("Edge C", "won"), ("Edge D", "lost")):
        _pick(conn, who, st)
    for who, st, sp in (("Likely A", "won", "nba"), ("Likely B", "won", "nba"), ("Likely C", "lost", "nba"),
                        ("Puck A", "won", "nhl"), ("Puck B", "lost", "nhl")):
        _pick(conn, who, st, cat="likely", sport=sp, market="points" if sp == "nhl" else "ast", line=0.5 if sp == "nhl" else 4.5)
    for who, st in (("Report A", "won"), ("Report B", "lost"), ("Report C", "lost")):
        _pick(conn, who, st, cat="report", market="reb", side="UNDER", line=7.5)
    _parlay(conn, "game_three", "won", [("Tatum", "pts", "OVER", 25.5, "won", 31), ("White", "ast", "OVER", 3.5, "won", 5),
                                        ("Towns", "reb", "OVER", 9.5, "won", 12)], dec=6.0, chance=0.16)
    _parlay(conn, "game_two", "lost", [("Brown", "pts", "OVER", 22.5, "won", 30), ("Hart", "reb", "OVER", 7.5, "lost", 7)], dec=2.9)
    _parlay(conn, "sgpx_props", "lost", [("Brunson", "pts", "OVER", 24.5, "lost", 12), ("Jokic", "reb", "OVER", 11.5, "lost", 9),
                                         ("White", "ast", "OVER", 3.5, "won", 5)], dec=7.0, game="SGPX BOS@NYK, DEN@LAL")
    _parlay(conn, "game_td", "won", [GOAL("Matthews"), GOAL("Nylander")], sport="nhl", dec=8.0, chance=0.12, game="MTL@TOR")
    _parlay(conn, "sgpx_td", "won", [GOAL("Stone"), GOAL("Nazar"), GOAL("Smith")], sport="nhl", dec=41.15, chance=0.0255,
            game="SGPX SJS@CGY, VGK@CHI")
    _parlay(conn, "game_two", "lost", [GOAL("Bedard", "lost", 0), ("CHI", "spread", "OVER", 1.5, "lost", None)], sport="nhl", dec=3.1)
    _pick(conn, "Old Edge", "lost", day=AGO(10))
    _pick(conn, "Older Edge", "lost", day=AGO(60) if AGO(60) >= L.RECORD_EPOCH else L.RECORD_EPOCH)
    conn.commit()
    return conn


_DIR = Path(tempfile.mkdtemp(prefix="ask-record-"))
_CONN = _journal(_DIR / "ledger.db")
L.export_json(_CONN, str(_DIR / "record.json"))
_CONN.close()
RECORD = json.loads((_DIR / "record.json").read_text(encoding="utf-8"))


def ask(**kw) -> dict:
    keep, AB.LEDGER_DB = AB.LEDGER_DB, str(_DIR / "ledger.db")
    try:
        return AB.our_record(data_dir=_DIR, **kw)
    finally:
        AB.LEDGER_DB = keep


# --- the number ------------------------------------------------------------------------------------
def _page(base: dict, parts: dict):
    """The Record page's own sum of a base and its parts (js/app.js everythingTotals), run in node."""
    i = APP.index("const EVERYTHING_PARTS = [")
    j = APP.index("function recordRibbonsHTML(")
    out = subprocess.run(["node", "-e", APP[i:j] + f"\nprocess.stdout.write(JSON.stringify(everythingTotals({json.dumps(base)}, "
                          f"{json.dumps(parts)})));"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    return json.loads(out.stdout)


def test_the_number_it_leads_with_is_the_pages_own_sum():
    got = ask()["all_bets"]
    # 3-3 staked, 1-2 of the reports' own, 2 of 4 game parlays and 1 of 2 SGPX.
    assert (got["settled"], got["wins"], got["losses"]) == (15, 7, 8), got
    bar = f"; their prices needed {100 * RECORD['staked']['overall']['breakeven']:.1f}%; our chances had said 60.0%"
    assert got["made_of"] == {"the picks we stake": "3-3 (50.0%), -0.27u" + bar, "the game reports' own picks": "1-2 (33.3%), -0.11u",
                              "game parlays": "2 of 4 landed (50.0%), +10.00u", "SGPX parlays": "1 of 2 landed (50.0%), +39.15u"}, got
    assert got["hit_rate"] == "46.7%" and "no other list holds" in ask()["made_of_note"]
    assert "take price" in ask()["units_note"] and "not a book's quote" in ask()["units_note"]
    nba = ask(sport="nba")["nba_bets"]
    assert (nba["wins"], nba["losses"]) == (5, 7), nba
    if not shutil.which("node"):
        return
    for mine, src in ((got, RECORD), (nba, RECORD["by_sport"]["nba"])):
        page = _page(src["staked"]["overall"], src["everything"])
        assert {k: mine[k] for k in ("settled", "wins", "losses", "pushes")} == {k: page[k] for k in ("settled", "wins", "losses", "pushes")}
        assert abs(mine["net_units"] - page["net_units"]) < 0.011 and abs(mine["roi"] - page["roi"]) < 0.0001, (mine, page)


def test_a_league_that_stakes_nothing_leads_with_its_most_likely_picks_as_its_page_does():
    assert not RECORD["by_sport"]["nhl"]["staked"]["overall"]["settled"], "the fixture's hockey stakes nothing"
    nhl = ask(sport="nhl")["nhl_bets"]
    assert (nhl["wins"], nhl["losses"]) == (3, 2) and nhl["made_of"]["the Most Likely picks"].startswith("1-1"), nhl
    every = ask()
    assert every["by_league"]["nhl"].startswith("3-2 (60.0%)") and every["by_league"]["nba"].startswith("5-7 "), every["by_league"]
    assert every["by_league_note"].startswith("NHL stakes nothing yet: its line counts its Most Likely picks"), \
        "why the leagues do not add up to the main record"


def test_the_last_thirty_days_are_the_record_asked_abouts():
    every, nba = ask(), ask(sport="nba")
    assert every["last_30_days"]["wins"] == 7 and every["last_30_days"]["losses"] == 7, "the older edge bet is outside"
    assert (nba["nba_last_30_days"]["wins"], nba["nba_last_30_days"]["losses"]) == (5, 6), nba["nba_last_30_days"]


# --- a night --------------------------------------------------------------------------------------
def test_a_night_is_told_book_by_book_and_never_added_together():
    got = ask(window="yesterday")["by_book"]
    assert got["window"] == "yesterday" and got["date"] == AGO(1), got
    assert got["game_reports"]["picks"] == "1-2 (33.3%), -0.11u", got
    assert got["game_reports"]["game_parlays"] == "2 of 4 landed (50.0%), +10.00u", got
    assert got["game_reports"]["sgpx_parlays"] == "1 of 2 landed (50.0%), +39.15u", got
    # The page's own strip adds the two kinds of parlay (js/record.js recNightWords), so this does.
    assert got["game_reports"]["every_parlay_together"].startswith("3 of 6 landed (50.0%)"), got
    assert got["most_likely"] == "3-2 (60.0%), +0.07u" and got["edge_bets"] == "3-1 (75.0%), +1.73u", got
    assert "never added together" in got["how_to_read"]
    pooled = next(d for d in RECORD["pooled"]["curve"] if d["date"] == AGO(1))
    assert (pooled["w"], pooled["l"]) == (6, 3) and "6-3" not in json.dumps(ask(window="yesterday")), \
        "the two journals pooled, a number no page shows"
    nhl = ask(sport="nhl", window="yesterday")["by_book"]
    assert nhl["game_reports"]["game_parlays"] == "1 of 2 landed (50.0%), +6.00u" and "edge_bets" not in nhl, nhl


def test_a_nights_parlays_say_whether_it_was_a_normal_night():
    got = _asked_of(_big(), date=AGO(7))["by_book"]["game_reports"]
    assert got["every_parlay_together"] == ("32 of 120 landed (26.7%); our chances said about 40, and a normal night lands 28 to 52"), got
    week = _asked_of(_big(), window="last_7_days")["by_book"]["game_reports"]["every_parlay_together"]
    assert week.endswith("our chances said about 281"), week
    assert "normal night" not in week, "a range is one night's"


def test_a_window_does_not_write_over_the_headlines_month():
    got = ask(window="last_30_days")
    assert got["by_book"]["from"] == AGO(30) and got["by_book"]["edge_bets"].startswith("3-2 "), got["by_book"]
    assert got["last_30_days"] == ask()["last_30_days"], "the record's own thirty days stay beside it"
    season = ask(window="season")["by_book"]
    assert season["edge_bets"] == "3-3 (50.0%), -0.27u" and season["to"] == AGO(1), season


def test_one_day_by_its_date():
    assert ask(date=AGO(10))["by_book"] == {"date": AGO(10), "edge_bets": "0-1 (0.0%), -1.00u",
                                            "how_to_read": ask(date=AGO(10))["by_book"]["how_to_read"]}
    assert "nothing of ours has settled" in ask(date=AGO(5))["by_book"]["note"]
    assert ask(date="2025-11-02")["by_book"]["note"].startswith("before our record, which starts 2026-08-06")
    assert "by_book" not in ask(date="last Tuesday"), "not a date: no day is guessed"


def test_today_before_five_in_the_morning_is_the_evening_just_played():
    at = lambda day, hour: dt.datetime.fromisoformat(f"{day}T{hour:02d}:30:00+00:00")  # noqa: E731
    # 3:30 AM and 8:30 PM Eastern, by the clock of the world (five hours on, in December).
    night, evening = at("2026-12-30", 8), at("2026-12-31", 1)
    assert AB._window_days("today", now=night) == ("2026-12-29", "2026-12-29")
    assert AB._window_days("yesterday", now=night) == ("2026-12-29", "2026-12-29")
    assert AB._window_days("today", now=evening) == ("2026-12-30", "2026-12-30")
    assert AB._window_days("last_7_days", now=evening) == ("2026-12-23", "2026-12-30")
    assert AB._window_days("season", now=evening)[0] == ""


# --- the rows behind a number ------------------------------------------------------------------------
def test_which_parlays_hit_last_night():
    got = ask(window="yesterday", bets=True, book="parlays", result="won")
    rows = got["settled_bets"]
    assert got["settled_bets_matching"] == 3 == len(rows) and AGO(1) in got["settled_bets_are"], got
    assert rows[0] == ("NHL SGPX three-leg goal-scorer parlay, SJS@CGY, VGK@CHI: landed at +4015, our chance 3 in 100: "
                       "Stone to score a goal; Nazar to score a goal; Smith to score a goal"), "the longest price first"
    assert rows[1].startswith("NHL two-leg goal-scorer parlay, MTL@TOR: landed at +700"), rows[1]
    assert rows[2].endswith("White over 3.5 Assists; Towns over 9.5 Rebounds"), rows[2]
    assert not any("Missed" in r for r in rows)
    lost = ask(window="yesterday", book="parlays", result="lost")["settled_bets"]
    assert len(lost) == 3 and lost[0].startswith("NBA two-leg parlay, BOS@NYK: lost") \
        and lost[0].endswith("Missed: Hart over 7.5 Rebounds (7)"), "the nearest miss first, and by how much"
    assert "CHI +1.5" in " ".join(lost), "a side to cover is said by its number"
    assert len(ask(sport="nba", window="yesterday", book="parlays")["settled_bets"]) == 3, "one league's"
    assert ask(sport="nba", window="season", book="parlays")["settled_bets_are"].count(AGO(1)) == 1, \
        "a longer window is its newest night"


def test_the_report_picks_most_likely_and_edge_bets_each_have_their_rows():
    lost = ask(window="yesterday", book="report_picks", result="lost")
    assert lost["settled_bets"] == [f"{AGO(1)} NBA: Report {x} under 7.5 Rebounds (-110): lost, -0.10u" for x in "CB"], lost
    assert ask(window="yesterday", book="most_likely")["settled_bets_matching"] == 5
    edge = ask(book="edge", bets=True)
    assert edge["settled_bets_matching"] == 6 and edge["settled_bets"][0].startswith(f"{AGO(1)} NBA: Edge D"), edge
    assert not any("Likely" in x or "Report" in x for x in edge["settled_bets"])
    assert ask(date=AGO(10), book="edge")["settled_bets_matching"] == 1, "a day is that day alone, not that day on"
    # With no book named, the page's own list: the edge bets and the Most Likely picks; one day is that day alone.
    both = ask(bets=True, date=AGO(10))
    assert both["settled_bets"] == [f"{AGO(10)} NBA: Old Edge over 2.5 3-Pointers Made (-110): lost, -1.00u"], both
    assert ask(bets=True)["settled_bets_matching"] == 11


def test_a_bet_is_said_as_people_say_it():
    say = AB._bet_words
    assert say({"player": "Shane Pinto", "market": "anytime_goal", "side": "OVER", "line": 0.5}) == "Shane Pinto to score a goal"
    assert say({"player": "Bo Horvat", "market": "anytime_goal", "side": "UNDER", "line": 0.5}) == "Bo Horvat not to score a goal"
    assert say({"player": "GB", "market": "moneyline", "side": "OVER", "line": 0.5}) == "GB to win"
    assert say({"player": "CAM", "market": "spread", "side": "OVER", "line": -31.5}) == "CAM -31.5"
    assert say({"player": "Jaylen Brown", "market": "double_double", "side": "OVER", "line": 0.5}) == "Jaylen Brown Double-double"
    assert say({"player": "Derrick White", "market": "ast", "side": "OVER", "line": 3.0}) == "Derrick White over 3 Assists"


# --- the whole record ---------------------------------------------------------------------------------
KINDS = ("two", "three", "scorers", "scorers3", "sgpx2_props", "sgpx_props", "sgpx2_td", "sgpx_td",
         "sgpx_day2_props", "sgpx_day_props", "sgpx_day2_td", "sgpx_day_td")


def _big() -> dict:
    """The size the file has after a season: every league with every kind of parlay, forty-five nights of them."""
    tally = lambda n, w, u: {"settled": n, "wins": w, "losses": n - w, "pushes": 0, "net_units": u, "units_staked": n, "roi": u / n}  # noqa: E731
    kind = {"graded": 415, "wins": 143, "losses": 272, "net_units": 84.21, "chance": 0.2612, "one_away": 133,
            "legs": {"graded": 1040, "won": 655},
            "since_rules": {"from": "2026-11-19", "wins": 120, "graded": 340, "net_units": 61.4, "chance": 0.27, "open": 9}}
    days = [{"date": AGO(n), "day_u": 3.0, "n": 200, "w": 70 + n, "l": 130 - n,
             "parts": {"picks": {"n": 80, "w": 45, "l": 35, "u": 0.4}, "parlays": {"n": 90, "w": 20 + n, "l": 70 - n, "u": 4.5},
                       "sgpx": {"n": 30, "w": 5, "l": 25, "u": -2.0}},
             "night": {"n": 120, "w": 25 + n, "open": 0, "said": 40.2, "lo": 28, "hi": 52, "long": 0.02 + n / 1000}}
            for n in range(44, 0, -1)]
    every = {"report_own": {**tally(1180, 715, -5.05), "curve": []}, "game_parlays": {**tally(5745, 1780, 559.63), "curve": []},
             "sgpx": {**tally(1731, 539, 248.55), "curve": []}}
    src = {"staked": {"overall": tally(7312, 4298, 86.82), "curve": [{"date": AGO(1), "w": 8, "l": 9, "day_u": -0.62}]},
           "pooled": {"overall": tally(25962, 15656, 34.36), "likely": tally(22451, 13901, -49.38)}, "everything": every}
    lgs = ("nfl", "cfb", "mlb", "nba", "nhl", "cbb")
    bands = [{"lo": a, "hi": b, "n": 6031, "actual": 0.5845} for a, b in ((.3, .45), (.45, .6), (.6, .75), (.75, 1.01))]
    grades = {g: {"w": 2995, "l": 1704, "net_u": -15.151599999999547}
              for g in ("Our picks", "Matchup read", "Breakout candidate", "Fade", "Good spot", "Graded before")}
    return {"record_epoch": "2026-08-06", **src, "by_sport": {k: src for k in lgs},
            "likely": {**tally(18405, 11733, -34.8), "bands": bands},
            "likely_by_sport": {k: {**tally(6320, 4043, 5.05), "bands": bands} for k in lgs},
            "report": {**tally(5329, 3405, -15.04), "by_grade": grades},
            "report_by_sport": {k: {**tally(1200, 800, -3.1), "by_grade": grades} for k in lgs},
            "game_parlay_record": {k: {x: kind for x in KINDS} for k in lgs},
            "report_calendar": {k: {"days": days} for k in ("all", *lgs)}, "likely_calendar": {k: {"days": days} for k in ("all", *lgs)},
            "potd": tally(124, 65, -10.57), "potd_by_sport": {k: tally(20, 10, -1.0) for k in lgs},
            "potd_recent": [{"date": "2026-W16", "day": AGO(2), "sport": "nfl", "player": "Jahmyr Gibbs", "market": "rush_yds",
                             "side": "OVER", "line": 80.5, "odds": -112, "status": "lost"},
                            {"date": AGO(3), "sport": "nhl", "player": "Mark Stone", "market": "anytime_goal", "side": "OVER",
                             "line": 0.5, "odds": 170, "status": "won"}],
            "longshots": {**tally(1304, 126, -23.1), "by_sport": {"nfl": {"n": 204, "w": 24, "net_u": 1.16}}},
            "overunder": tally(4208, 2406, -16.8), "overunder_by_sport": {"nba": tally(1830, 1010, -9.31)}}


def _asked_of(rec: dict, **kw) -> dict:
    d = Path(tempfile.mkdtemp(prefix="ask-big-"))
    (d / "record.json").write_text(json.dumps(rec), encoding="utf-8")
    return AB.our_record(data_dir=d, **kw)


def test_the_whole_record_is_never_cut_to_fit():
    rec, room = _big(), AB.TOOL_ROOM["our_record"]
    for kw in ({}, {"sport": "nba"}, {"window": "yesterday"}, {"sport": "nfl", "window": "last_7_days"}):
        out = _asked_of(rec, **kw)
        text = AB.fit(out, room)
        assert len(text) <= room and "not_all_shown" not in json.loads(text), (kw, len(json.dumps(out)))
    kinds = _asked_of(rec)["game_report_parlays"]
    assert len(kinds) == 12 and kinds["SGPX day three-leg touchdown or goal-scorer parlay"] == (
        "858 of 2490 landed (34%, our chances said 26%), +505.26u, 798 lost by one leg"), kinds
    nba = _asked_of(rec, sport="nba")["game_report_parlays"]
    assert nba["three-leg parlay"] == (
        "143 of 415 landed (34%, our chances said 26%), +84.21u, 133 lost by one leg, 655 of 1040 legs right; since the rebuild "
        "on 2026-11-19: 120 of 340 landed (35%, our chances said 27%), +61.40u, 9 still waiting on their games"), nba
    assert not any("_" in k for k in kinds) and not any("_" in k for k in nba), "no key of ours for a name"
    shown = _asked_of(rec)["game_report_picks_by_where_the_report_showed_them"]
    assert shown["Fade"] == "2995-1704 (63.7%), -15.15u", shown


def test_the_best_and_the_worst_night_and_the_longest_shot():
    got = _asked_of(_big())["parlay_nights"]
    assert got == {"best_against_our_chances": f"{AGO(44)}: 69 of 120 parlays landed, our chances said about 40, +2.50u",
                   "worst_against_our_chances": f"{AGO(1)}: 26 of 120 parlays landed, our chances said about 40, +2.50u",
                   "longest_shot_that_landed": f"{AGO(1)}: we gave it 2.1 in 100"}, got
    few = _big()
    few["report_calendar"]["all"]["days"] = few["report_calendar"]["all"]["days"][-4:]
    assert "parlay_nights" not in _asked_of(few), "four nights are too few to call one the best"


def test_a_hit_rate_stands_beside_the_bar_its_prices_set_and_the_closing_line():
    """"Do you beat the closing line?", "is 58% any good?": both are on the Record page, and Ask was handed neither."""
    rec = _big()
    rec["staked"]["overall"].update(breakeven=0.5861, said=0.5799, process={"good": 2260, "flat": 2536, "bad": 1199})
    rec["by_sport"]["nhl"] = {"staked": {}, "pooled": {"likely": {**rec["pooled"]["likely"], "breakeven": 0.6322,
                                                                  "process": {"good": 9, "flat": 1, "bad": 4}}}}
    got = _asked_of(rec)
    assert got["all_bets"]["made_of"]["the picks we stake"] == (
        "4298-3014 (58.8%), +86.82u; their prices needed 58.6%; our chances had said 58.0%")
    assert got["against_the_closing_line"] == ("the picks we stake, 5995 with a closing price: 2260 were taken at better than it "
                                               "closed, 1199 at worse, 2536 the same")
    nhl = _asked_of(rec, sport="nhl")
    assert nhl["most_likely_board"]["its_prices_needed"] == "63.2%" and nhl["most_likely_board"]["hit_rate"] == "61.9%", nhl
    assert nhl["against_the_closing_line"].startswith("the Most Likely picks, 14 with a closing price: 9 were taken"), nhl


def test_the_records_kept_apart_are_told_apart():
    got = _asked_of(_big())["kept_apart_from_all_bets"]
    assert got["pick_of_the_day"]["wins"] == 65 and got["long_shots"]["losses"] == 1178 and got["over_under_page"]["wins"] == 2406
    assert got["pick_of_the_day"]["newest"] == [f"{AGO(2)} NFL: Jahmyr Gibbs over 80.5 Rushing Yards (-112): lost",
                                                f"{AGO(3)} NHL: Mark Stone to score a goal (+170): won"], got
    nfl = _asked_of(_big(), sport="nfl")["kept_apart_from_all_bets"]
    assert nfl["pick_of_the_day"]["newest"] == got["pick_of_the_day"]["newest"][:1] and nfl["long_shots"] == {
        "settled": 204, "wins": 24, "losses": 180, "net_units": 1.16} and "over_under_page" not in nfl, nfl


# --- what the answer may say of it -------------------------------------------------------------------------
def test_a_true_sentence_about_the_record_is_never_struck_out():
    """engine/numcheck takes a sentence about our record out of an answer when the data does not hold its numbers. "Our
    record is 7,332-8,636" was read as 332-8 and 636, so the question asked most came back "I can't state that figure"."""
    from engine import numcheck
    keep = lambda text, **kw: numcheck.scrub(text, {"lookups": [_asked_of(_big(), **kw)]},  # noqa: E731
                                             only=numcheck.about_our_record)[0] == text
    for text in ("Our record is 7,332-8,636 (45.9%), up 889.95 units.", "Our staked picks are 4,298–3,014 for +86.8 units.",
                 "We've hit 1,780 of 5,745 game parlays, 31%, and 539 of 1,731 SGPX."):
        assert keep(text), text
    assert not keep("Our record is 7,333-8,636.") and not keep("Our picks have hit 61.2% this season.")
    assert keep("Last night our report picks went 45-35 (56.3%) and we landed 21 of 90 game parlays.", window="yesterday")
    src = (ROOT / "engine/askbot.py").read_text(encoding="utf-8")
    assert '"guide": SITE_GUIDE},\n            only=numcheck.about_our_record)' in src, "what the guide says of our picks is ours"


# --- the card and the tool --------------------------------------------------------------------------------
def test_the_card_is_the_league_asked_about_and_says_what_it_counts():
    nba = AC.record_card(ask(sport="nba", window="last_30_days"))
    assert (nba["wins"], nba["losses"], nba["league"]) == (5, 7, "NBA"), nba
    assert nba["last_30"] == {"wins": 5, "losses": 6, "net_units": nba["last_30"]["net_units"]}, nba
    assert "at our take price, not a book’s" in nba["counts"]
    every = AC.record_card(ask())
    assert every["wins"] == 7 and "league" not in every, every
    ufc = AC.record_card({"league": "ufc", "ufc_bets": {"settled": 49, "wins": 20, "losses": 29}, "all_bets": {"settled": 9, "wins": 5}})
    assert ufc["wins"] == 20 and "counts" not in ufc, "a record of single picks needs no such line"
    if not shutil.which("node"):
        return
    i = ASK_JS.index("const ASK_CARD = {")
    j = ASK_JS.index("/* WHAT TO ASK NEXT", i)
    js = ("const escapeHtml=(x)=>String(x==null?'':x);const escapeAttr=escapeHtml;\n" + ASK_JS[i:j]
          + f"\nprocess.stdout.write(JSON.stringify([{json.dumps(nba)},{json.dumps(every)}].map((c) => ASK_CARD.record(c))));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    a, b = [" ".join(re.sub(r"<[^>]+>", " ", h).split()) for h in json.loads(out.stdout)]
    assert a.startswith("Our NBA record since 2026-08-06 5–7") and "Last 30 days: 5–6" in a and a.endswith("not a book’s."), a
    assert b.startswith("Our record since") and "7–8" in b, b
    # Units before the ROI, thousands with their comma, and no number broken over two lines.
    assert b.index(" units ") < b.index(" ROI "), b
    big = subprocess.run(["node", "-e", js.replace(json.dumps(every), json.dumps({**every, "wins": 7332, "losses": 8636, "units": 889.95}))],
                         capture_output=True, text=True, timeout=60)
    assert "7,332–8,636" in big.stdout and "+890.0u" in big.stdout, big.stdout[-400:]
    css = (ROOT / "web/css/ask.css").read_text(encoding="utf-8")
    assert "white-space: nowrap" in css[css.index(".ask-rec b {"):].split("}")[0]


def test_the_tool_says_how_to_ask_for_them():
    tool = next(t for t in AB.TOOLS if t["name"] == "our_record")
    props = tool["input_schema"]["properties"]
    assert props["book"]["enum"] == list(AB.RECORD_BOOKS) and "YYYY-MM-DD" in props["date"]["description"]
    said = tool["description"]
    for words in ("the number the Record page leads with", "never added together", "book parlays, result won", "Pick of the Day"):
        assert words in said, words


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as exc:                                    # noqa: BLE001
            import traceback
            fails += 1
            print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
            traceback.print_exc(limit=4)
    print(f"\n{len(tests) - fails} tests passed." if not fails else f"\n{fails} failed.")
    sys.exit(1 if fails else 0)
