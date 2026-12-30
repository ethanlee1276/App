#!/usr/bin/env python3
"""Build the futures board for one sport, or all of them.

    python3 futures_build.py mlb
    python3 futures_build.py all
    python3 futures_build.py all --odds        # one credit per sport, weekly

Its own build, on its own cadence, for one measured reason: a full MLB
season at twenty thousand trials takes 3.6 seconds, and four sports on the
60-second refresh loop would spend fourteen seconds of every minute
re-answering a question whose answer moves over weeks. Futures are the
slowest thing on this site. Once a day is generous.

``--odds`` is the only part that can spend, at one credit per sport, and the
cache TTL is a week so running it daily still only reaches the wire on the
seventh day. Without the flag the board is built entirely from keyless
feeds and whatever prices are already cached.
"""

from __future__ import annotations

import datetime as _dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine import db as hist_db                        # noqa: E402
from engine import futuresdata as FD                    # noqa: E402
from engine import gate

SPORTS = ("nfl", "mlb", "cfb", "nba", "nhl")
#: …and men's college basketball (2026-11-14), whose season is the NCAA
#: tournament race's own run (engine/ncaarace): this build only reads the
#: race last built and, with --odds, pulls the title prices — one credit. Not
#: in SPORTS, so the loop's daily rebuild (launch._run_futures) leaves it to
#: the college build, which writes it beside every race.
EXTRA = ("cbb",)

#: Season-total markets worth publishing per sport — the ones a book posts
#: futures on and our logs already carry. CFB is absent on purpose: there
#: are no college player logs in this database, and inventing a projection
#: from nothing is the one thing a futures page must not do.
SEASON_MARKETS = {
    "mlb": [("home_runs", "Home runs"), ("hits", "Hits"),
            ("total_bases", "Total bases"), ("strikeouts", "Strikeouts (P)")],
    "nfl": [("rush_yds", "Rushing yards"), ("rec_yds", "Receiving yards"),
            ("pass_yds", "Passing yards"), ("receptions", "Receptions")],
    "nba": [("pts", "Points"), ("reb", "Rebounds"), ("ast", "Assists")],
    "nhl": [("goals", "Goals"), ("points", "Points"), ("assists", "Assists"), ("saves", "Saves (G)")],
    "cfb": [],
}

#: How many names per market. A futures page is a shortlist, not a
#: leaderboard — the whole board's season totals is a database dump.
PER_MARKET = 12

#: The two sentences every futures surface inherits. A constant rather than
#: an inline literal so there is exactly one wording to keep honest, and so
#: it can be asserted on as a value instead of grepped for in source that
#: happens to wrap it across three string literals.
DOCTRINE = (
    "Every number here comes from simulating the rest of the season "
    "thousands of times, not from reading a price. Futures are the market a book "
    "posts earliest and revisits least, which is where the edge argument "
    "comes from — and the market least likely to hold a sure thing, because "
    "the horizon is months and the stake is tied up for all of it.")

OUT = ROOT / "web" / "data"


def build(sport: str, conn, trials: int = 20000, live_odds: bool = False) -> dict:
    if sport == "cbb":
        from engine import ncaarace
        return ncaarace.futures_from_race(str(OUT / "ncaa_race.json"), live_odds=live_odds)
    race = None
    if sport == "cfb":
        # THE PLAYOFF PAGE'S OWN RUN, from the season's first Saturday to its champion (engine/cfprace.futures_payload).
        # Then the season to come, as soon as its schedule is out; until it is, the page says who won.
        from engine import cfprace
        race = cfprace.futures_from_race(str(OUT / "cfp_race.json"), live_odds=live_odds)
        if race and not race["champion"]:
            return race
    out = FD.project(conn, sport, trials=trials, live_odds=live_odds)
    if race and not out.get("fixtures_remaining"):
        return race
    if sport == "cfb":
        # College football has no divisions, and this run knows no conferences: a chance at either would be made up.
        board = (gate.full_board("cfb.json") or {}).get("teams") or {}
        for t in out["teams"]:
            t.update(p_division=None, p_conference=None, name=(board.get(t["team"]) or {}).get("nick") or t["team"])
        out.update(labels={"group": "Conf", "div": "Playoff", "po": " "}, columns={"div": "p_playoffs", "po": None})
    left = out.pop("games_left", {}) or {}
    markets = []
    # With the regular season played out nothing is left to project, and the logs go on through the playoffs: a season's
    # total would grow with every round.
    for market, label in SEASON_MARKETS.get(sport, []) if any(left.values()) else []:
        try:
            rows = FD.player_season_totals(conn, sport, market,
                                           season=out.get("season"),
                                           team_games_left=left,
                                           limit=PER_MARKET)
        except Exception:                              # noqa: BLE001
            rows = []
        if rows:
            markets.append({"market": market, "label": label, "players": rows})
    out["season_totals"] = markets
    out["generated_at"] = _dt.datetime.now().isoformat(timespec="seconds")
    # Said once, in DOCTRINE, so every surface that renders this inherits
    # it rather than each one inventing its own wording.
    out["doctrine"] = DOCTRINE
    return out


#: A club's chances here, and what its league's race page calls them.
CHANCES = (("p_division", "division"), ("p_playoffs", "playoffs"), ("p_conference", "conference"), ("p_title", "title"))
#: How the page says a season is played out where the race page's numbers are used.
RACE_HOW = (
    "Each remaining game is one draw from the two teams' ratings plus home advantage. The division, playoff and title "
    "chances are the playoff page's own: the league's real tiebreakers, and 100% or 0% only for what the records already "
    "prove. Assumed, and worth knowing: ratings hold for the rest of the season, with no injuries, trades or regression; "
    "every game is independent; and home advantage is one constant per sport.")
#: And in the NFL's playoffs.
PLAYOFF_HOW = (
    "The field is set, so only the bracket is left. Each game still to play is one draw from the two clubs' ratings plus "
    "home advantage, the Super Bowl on a neutral field. The chances are the playoff page's own, with every result so far "
    "kept: 100% and 0% are only for what has happened. Assumed, and worth knowing: ratings hold through the playoffs, "
    "with no injuries.")


def as_the_race_says(sport: str, data: dict) -> dict:
    """``data`` with each club's chances as its league's race page prints them.

    The owner, 28 December 2026: "We're showing teams have a 100% clinch chance when they actually don't". The race
    page proves who is in and who is out (engine/clinch); this run only counts how often it happened, by simpler
    tiebreakers, so a club that was in in every one of 20,000 seasons read "100%" here and ">99%" there. ONE CHANCE,
    ONE NUMBER: the race's, where the league has a race of this season; and in a league without one, this run's own
    share stops short of 100% while there is a game left to play. A board that is its race's own run already says so."""
    from engine.clinch import NEAR
    if data.get("race_built"):
        return data
    race = gate.full_board(f"{sport}_race.json") or {}
    if race.get("season") != data.get("season"):
        race = {}
    said = race.get("chances") if isinstance(race.get("chances"), dict) else {}
    for t in data.get("teams") or []:
        his = said.get(t.get("team")) or {}
        for ours, its in CHANCES:
            if t.get(ours) is None:
                continue
            if his.get(its) is not None:
                t[ours] = his[its]
            elif data.get("fixtures_remaining"):
                t[ours] = min(NEAR, t[ours])
        if t.get("title_implied") is not None and t.get("p_title") is not None:
            t["title_edge_pts"] = round((t["p_title"] - t["title_implied"]) * 100, 1)
    if said:
        data["how"], data["trials"] = RACE_HOW, race.get("sims") or data.get("trials")
        data["teams"].sort(key=lambda t: -(t.get("p_title") or 0))
    br = race.get("bracket") or {}
    if sport == "nfl" and br.get("set"):
        # IN THE PLAYOFFS the schedule this run reads is played out, and the page said "0 games left to play". Its columns
        # were settled too: the division, "Playoff 100%", and wins that could not change. They are the rounds left now, for
        # the clubs still in it (with a champion: for all fourteen, how far each one went).
        from engine.futures import rounds_left
        from engine.nflrace import bracket_games
        from engine.teamdex import label
        won, clubs = br.get("champion"), data["teams"]
        for t in clubs:
            his = said.get(t["team"]) or {}
            t["seed"], t["p_conf_final"] = his.get("seed"), his.get("championship")
        clubs.sort(key=lambda t: (-(t.get("p_title") or 0), -(t.get("p_conference") or 0), -(t["p_conf_final"] or 0),
                                  t["seed"] or 99, t["team"]))
        still = [t for t in clubs if (t["seed"] if won else t.get("p_title"))]
        data.update(
            fixtures_remaining=sum(not g["done"] for g in bracket_games(br)), champion=won, note="", how=PLAYOFF_HOW,
            rows_shown=len(still), **rounds_left(still, [("Conf final", "p_conf_final"), ("Super Bowl", "p_conference")]),
            sub=(f"the {race['season']} season is over: the {label(won, 'nfl').split()[-1]} won the Super Bowl." if won else
                 f"each club’s chance to get there, over {race.get('sims') or 0:,} simulated playoffs."))
    return data


def publish(sport: str, data: dict, conn) -> str:
    """Write a futures board through the gate, and for a league whose race
    page is played off the same run (engine/seasonrace: the NBA's and the
    NHL's playoff races), that race too, first: the board says its chances
    as the race does (`as_the_race_says`). Returns the race's log line, or
    "" for a league without one. The one writer both this command and the
    refresh loop's daily rebuild use, so neither can skip the paywall or
    leave the race a day behind its board.

    THE NFL'S RACE TOO (29 December 2026). Its own board writes it on every
    build, but there is no NFL board to build while no game is on the
    schedule: between two playoff rounds, and from the Super Bowl on, when
    the last result and the champion would never have landed. This runs once
    a day and within the hour of a final; a race nothing has moved is kept."""
    from engine import nflrace, seasonrace
    said = ""
    try:
        if sport in seasonrace.SPORTS:
            said = seasonrace.publish(sport, data, conn, OUT)
        elif sport == "nfl":
            said = nflrace.publish(_dt.date.today(), out_path=str(OUT / "nfl_race.json"))
    except Exception as exc:                           # noqa: BLE001
        said = f"{sport.upper()} playoff race: not built ({type(exc).__name__}: {exc})"
    data = as_the_race_says(sport, data)
    gate.publish(data, OUT / f"futures_{sport}.json")
    return said


def main(argv: list[str]) -> None:
    args = [a for a in argv[1:] if not a.startswith("--")]
    live = "--odds" in argv
    trials = 20000
    for a in argv[1:]:
        if a.startswith("--trials="):
            trials = int(a.split("=", 1)[1])
    want = SPORTS + EXTRA if (not args or args[0] == "all") else [args[0]]
    conn = hist_db.connect()
    OUT.mkdir(parents=True, exist_ok=True)
    for sport in want:
        if sport not in SPORTS + EXTRA:
            print(f"  ✗ {sport}: not a futures sport")
            continue
        try:
            data = build(sport, conn, trials=trials, live_odds=live)
        except Exception as exc:                       # noqa: BLE001
            print(f"  ✗ {sport.upper()}: {exc}")
            continue
        race = publish(sport, data, conn)
        n = len(data.get("teams") or [])
        priced = data.get("priced", 0)
        note = data.get("note") or ""
        print(f"  {sport.upper():>4}: {n} team(s), {data.get('fixtures_remaining', 0)} "
              f"game(s) left, {priced} priced"
              + (f"  — {note}" if note else "")
              + (f"\n        prices: {data['price_note']}" if data.get("price_note") else "")
              + (f"\n        {race}" if race else ""))
    conn.close()


if __name__ == "__main__":
    main(sys.argv)
