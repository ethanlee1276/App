#!/usr/bin/env python3
"""Per-sport standings + postseason bracket → web/data/standings_<sport>.json.

Both come out of the games table this site already fills, so they cannot
disagree with the boards beside them: a record here and a record on a
matchup card are the same rows counted twice.

Two things are kept separate on purpose. The STANDINGS are regular season
only — counting playoff results there showed a 14-3 team as 17-4 and gave
almost every club a losing streak, because the last thing most teams do is
lose a playoff game. The BRACKET is postseason only, drawn from games that
were actually played, and it stays empty until they are.

Usage:
    python3 standings_build.py
    python3 standings_build.py --sport nba --season 2025
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path

from engine import divisions, playoffs, pressure, standings
from engine.db import connect
from engine.seasons import season_of, window as window_of

SPORTS = ("nfl", "mlb", "nba", "wnba", "cfb", "nhl", "cbb")
#: How long after a season's window opens an empty table is shown as every
#: club at 0-0 (the league's own table not out yet, no final on file).
ZERO_TABLE_DAYS = 14
OUT_DIR = Path("web/data")


def cfb_conferences() -> dict:
    """``{team: conference}`` from what the college build just wrote: the
    playoff race's conference tables (every FBS school, off the season's own
    scoreboards), with the board's slate over them.

    134 programs realigning every summer is not a static fact, so it is
    read from the payload rather than kept in a table that is wrong by
    September. A missing slate simply means no conference grouping — the
    standings still render, under one heading.

    THE SLATE ALONE NAMES WHO PLAYS THIS WEEK (30 December 2026: six schools
    of 138), so in bowl season the page was one heading over 240 teams.
    """
    out: dict[str, str] = {}
    try:
        race = json.loads((OUT_DIR / "cfp_race.json").read_text(encoding="utf-8"))
        out = {r["team"]: conf for conf, rows in (race.get("standings") or {}).items() for r in rows}
        out.update({t: "FBS Independents" for t in race.get("independents") or ()})
    except (OSError, ValueError, AttributeError, KeyError, TypeError) as exc:
        print(f"college conferences: the race page's tables could not be read ({type(exc).__name__}); the slate's only.")
    # cfb.json. This read `cfb_recommendations.json` — a file no builder
    # has ever written — so the except below caught it every single time
    # and CFB standings have been rendering under one heading instead of
    # grouped by conference since the day this shipped. The soft failure
    # documented above is exactly what hid it.
    p = OUT_DIR / "cfb.json"
    try:
        blob = json.loads(p.read_text())
    except (OSError, ValueError):
        return out
    for g in blob.get("games") or []:
        for side in ("home", "away"):
            team = g.get(side)
            conf = g.get(f"{side}_conference") or g.get(f"{side}_conf")
            if team and conf:
                out[team] = conf
    return out


def cbb_conferences() -> dict:
    """``{school code: conference}`` from the college basketball board — the
    conference ids its scoreboard carried, named (`cbbteams.conference`).
    The standings feed's own tables fill in every school the board has not
    seen (`_live_table`), and a missing board costs only this map."""
    from engine import cbbteams
    try:
        blob = json.loads((OUT_DIR / "cbb.json").read_text())
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for code, t in ((blob.get("teams") or {}).items()):
        conf = cbbteams.conference((t or {}).get("conf"))
        if code and conf:
            out[code] = conf
    return out


def _live_table(sport: str, season: int, confs: dict | None):
    """``(table, error)`` — the league's own standings, or why not.

    Failure is a STRING, not a silence. A page that quietly falls back to
    counting our own rows looks identical to one reading the league's
    table, and that is precisely the confusion this whole change exists to
    end. Any exception counts: an unreachable host, a moved envelope and a
    parser that returned nothing are all "we do not have the league's
    numbers", and all of them must fall back rather than blank the page.
    """
    try:
        from engine.sources import leaguestandings
        rows = leaguestandings.fetch(sport, season)
        if not rows:
            return None, "the standings feed answered with no teams"
        if sport in leaguestandings.GROUPED_BY_FEED:
            # Each school under the conference table ESPN filed it in, named
            # as the board names it (`cbbteams.conference_of_feed`: one ACC,
            # never an "ACC" and an "acc"); a school the board has seen keeps
            # the board's own conference.
            from engine import cbbteams
            confs = {**{r["team"]: cbbteams.conference_of_feed(r.get("group_id"), r.get("group_name"),
                                                               r.get("group"))
                        for r in rows if r.get("group")},
                     **(confs or {})}
        table = standings.from_feed(sport, rows, season, conferences=confs)
        if not table.get("groups"):
            return None, "no fetched team matched our division table"
        return table, ""
    except Exception as exc:                        # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _race(sport: str, out_dir: Path, day: str) -> dict | None:
    """The league's playoff race file beside this one, when there is one from today, yesterday or the day before."""
    try:
        race = json.loads((Path(out_dir) / f"{sport}_race.json").read_text(encoding="utf-8"))
        old = (datetime.date.fromisoformat(day) - datetime.date.fromisoformat(str(race.get("date")))).days
    except (OSError, ValueError, AttributeError):
        return None
    return race if 0 <= old <= 2 else None


def _seeds_by(table: dict, race: dict | None) -> str:
    """Whose order the places are in, for the words above them: the race page's ("race", the league's tiebreakers) or our
    own ("table"); and "set" when the race file has no game left to play: from 11 January 2027 the NFL's places are who is
    in, five days before the first playoff game, and the page still said "If the season ended today"."""
    from engine import standings
    if not table.get("projected_seeds"):
        return ""
    if not standings._race_places(table, race):
        return "table"
    return "set" if race.get("games_left") == 0 else "race"


def _field(sport: str, season: int, out_dir: Path) -> dict | None:
    """The college playoff's teams and nights, off the race page's file beside this one, once its field is set (None
    before, and for every other league): what tells a playoff game from a bowl (engine/playoffs._rounds)."""
    name = {"cfb": "cfp_race.json", "cbb": "ncaa_race.json"}.get(sport)
    try:
        race = json.loads((Path(out_dir) / name).read_text(encoding="utf-8")) if name else {}
        b = race.get("bracket") or {}
        if race.get("season") != season or not b.get("set"):
            return None
        seeds = b.get("seeds") or ()
        return {"teams": [s["team"] if isinstance(s, dict) else s for s in seeds],
                "nights": b.get("nights") or race.get("nights") or {}}
    except (OSError, ValueError, AttributeError, KeyError, TypeError):
        return None


def build(sport: str, season: int | None = None,
          today: str | None = None, out_dir: Path = OUT_DIR) -> dict:
    day = today or datetime.date.today().isoformat()
    waiting = False
    if season is None:
        season = season_of(sport, day)
        # season_of LABELS DATES, and that is a different question from
        # "which season does the standings page show". A date in the
        # offseason gap belongs to the season that just finished — right
        # for keying a game row, and exactly wrong here: through August
        # 2026 this page fetched the league's FINAL 2025 table and the
        # completed 2025 playoff bracket and presented them as the
        # current state of the league. Ethan, 2026-08-24, with the site
        # live: "we are showing the 2025 rankings still but we should
        # just show that we are still waiting on 2026 season."
        #
        # So once the resolved season's window has closed, the page's
        # season is the UPCOMING one. An explicit --season still shows
        # any year, finished or not — asking for 2025 means 2025.
        _, prev_end = window_of(sport, season)
        if day > prev_end:
            season += 1
    start, _ = window_of(sport, season)
    waiting = day < start
    # WHEN THE POSTSEASON STARTS, from the league (engine/playoffs.POST_START):
    # the constant was one year's date, and a Wild Card opener filed a day
    # early counts in the regular-season table and is missing from the
    # bracket. Unreachable means the constant stands, said in the log.
    if sport == "mlb":
        try:
            from engine.mlb.sources.mlbstats import season_dates
            first = (season_dates(season) or {}).get("post_start")
            if first:
                playoffs.set_post_start("mlb", season, first)
                print(f"MLB {season}: postseason from {first} (league calendar).")
        except Exception as exc:                                # noqa: BLE001
            print(f"MLB {season}: postseason start from the constant "
                  f"({playoffs.post_start('mlb', season)}) — calendar unreachable: {exc}")
    conn = connect()
    try:
        confs = (cfb_conferences() if sport == "cfb"
                 else cbb_conferences() if sport == "cbb" else None)
        # HOW MANY TEAMS THE MAP COVERED, carried out to the caller so the
        # build log can say it. Silence is what let this break twice: the
        # docstring above records the first time (a filename no builder
        # ever wrote), and `except: return {}` swallowed that for as long
        # as it lasted. `_live_table` forty lines down states the rule
        # this now follows — "Failure is a STRING, not a silence."
        conf_seen = len(confs or {})
        if waiting:
            # DO NOT ASK THE FEED FOR A SEASON NOBODY HAS PLAYED. Some
            # feeds 404, some return last season relabelled, some return
            # thirty-two 0-0 rows — and every one of those would put a
            # table on the page where "waiting" is the honest answer.
            # compute() over an unplayed season is empty by construction,
            # which routes the page to its note.
            table = standings.compute(conn, sport, season=season, today=day,
                                      conferences=confs)
            table["feed_error"] = ""
            # THE SEASON THAT FINISHED STAYS UP THROUGH THE OFFSEASON (Ethan,
            # 2026-11-19, asked whether a league's final standings table
            # should stay up during its offseason: "Yes"). The page still
            # waits on the season ahead, as on 2026-08-24; the one before
            # it rides beside the wait under its own key, labelled final,
            # and never as the current state of the league.
            final = _final_table(conn, sport, season - 1, day, confs, out_dir)
        else:
            table = _played_table(conn, sport, season, day, start, confs)
            final = None
        bracket = playoffs.bracket(conn, sport, season=season, today=day, field=_field(sport, season, out_dir))
        # Ethan, 2026-09-05: "under pressure data for teams, like clutch
        # win % and reliability % and comeback % and choke %". Counted
        # from the same finished games as the table, on the same
        # connection; last season's numbers, said so, until this one
        # has four games a team (engine/pressure.py).
        under_pressure = pressure.team_pressure(conn, sport, season)
    finally:
        conn.close()

    teams = sum(len(g["teams"]) for g in table["groups"])
    table["bracket"] = bracket
    # A projected seeding is worth showing and worth labelling. It is not
    # the bracket — it is what the bracket WOULD be, and the page has to
    # be able to tell the two apart at a glance.
    race = _race(sport, out_dir, day)
    table["projected_seeds"] = (
        [] if bracket["started"] or not teams
        else standings.conference_seeds(table, race))
    table["seeds_by"] = _seeds_by(table, race)
    table["team_count"] = teams
    table["note"] = "" if teams else _empty_note(sport, season, day)
    # Said as data, not only prose: the page labels the header off this
    # instead of announcing "2026 regular season" over an empty table.
    table["season_wait"] = bool(waiting and not teams)
    table["first_games"] = start if waiting else ""
    table["opens"] = _opens(sport, season) if waiting else ""
    if teams and table.get("source") == "computed":
        # Said on the page, not just in the log: these are OUR counted
        # games, which is a weaker claim than the league's own table.
        table["note"] = _counted_note(table)
    if final and not teams:
        table["final"] = final
        table["note"] += f" Until then, the {final['season']} season as it finished."
    # The football unit rankings ride the same payload — derived from the
    # table's own rows, so they cannot disagree with it, and absent for
    # sports/seasons where they'd be a claim about nothing.
    ur = standings.unit_rankings(table)
    if ur:
        table["unit_rankings"] = ur
    if under_pressure:
        table["pressure"] = under_pressure
    if sport == "cfb":
        table["conf_map"] = conf_seen
    return table


def _played_table(conn, sport: str, season: int, day: str, start: str,
                  confs: dict | None) -> dict:
    """A season that has opened: the league's own table, or our count of it."""
    # THE LEAGUE'S OWN TABLE FIRST. Counting our ingested games answers a
    # different question, and on a partially-ingested season it answers it
    # wrongly enough to reorder a division — which is what Ethan was looking
    # at. The count stays as the fallback, and the payload says which one ran.
    table, feed_error = _live_table(sport, season, confs)
    from engine.sources.leaguestandings import GROUPED_BY_FEED
    if table is not None and sport in GROUPED_BY_FEED:
        table = standings.with_own_points(table, standings.compute(conn, sport, season=season, today=day))
    if table is None:
        table = standings.compute(conn, sport, season=season,
                                  today=day, conferences=confs)
        table["feed_error"] = feed_error
        # THE SEASON HAS OPENED AND NOTHING IS PLAYED YET (the box,
        # 2026-10-03: NHL inside its window, four days before the first
        # puck, the league's table empty and ours too). Every club IS 0-0 —
        # that is this season's table, and the page shows the league's
        # alignment at zero instead of a blank. ONLY AT THE START: two weeks
        # in, an empty count means a missing ingest, not an unplayed season,
        # and 0-0 would be a lie over every game already played.
        opened = (datetime.date.fromisoformat(day)
                  - datetime.date.fromisoformat(start)).days
        if (not table.get("groups") and divisions.has_divisions(sport)
                and 0 <= opened <= ZERO_TABLE_DAYS):
            table = standings.zero_table(sport, season)
            table["feed_error"] = feed_error
    return standings.fbs_only(table, confs) if sport == "cfb" else table


def _counted_note(table: dict) -> str:
    """What a table counted from our own finals says above itself."""
    return ("Counted from the "
            f"{table.get('games_counted', 0)} finished game(s) we have "
            f"ingested — the league's own standings feed was unavailable"
            + (f" ({table['feed_error']})" if table.get("feed_error") else "")
            + ". Records here can differ from the league's until the ingest "
              "catches up.")


#: What the offseason page keeps of the season that finished.
FINAL_KEYS = ("season", "groups", "source", "games_counted", "score_label", "order_note", "feed_error")


def _final_table(conn, sport: str, season: int, day: str, confs: dict | None, out_dir: Path = OUT_DIR) -> dict | None:
    """The finished ``season`` as it ended — its table, and its postseason
    when one was played — or None when nothing of it is on file.

    Asked of the league's feed for THAT season by number, as `--season`
    always could: the wait never asks the feed for the season ahead
    (tests/test_season_wait.py), and a finished season asked for by its own
    year is history, not last season relabelled."""
    try:
        start, end = window_of(sport, season)
    except ValueError:
        return None
    if day <= end:
        return None
    table = _played_table(conn, sport, season, day, start, confs)
    teams = sum(len(g["teams"]) for g in table.get("groups") or [])
    if not teams or table.get("source") == "alignment":
        return None
    out = {k: table[k] for k in FINAL_KEYS if k in table}
    out["team_count"] = teams
    if table.get("source") == "computed":
        out["note"] = _counted_note(table)
    bracket = playoffs.bracket(conn, sport, season=season, today=day, field=_field(sport, season, out_dir))
    if bracket.get("started"):
        out["bracket"] = bracket
    return out


#: WHEN EACH LEAGUE'S SEASON OPENS, the way a person says it (FRESH1,
#: 2026-11-17). A season window (engine/seasons) opens early on purpose, to
#: take in spring training and the preseason, so its first day is a bound
#: and never an opening day: the MLB page read "first games 2027-03-01" and
#: the WNBA's "first games 2027-04-25", dates on which no game that counts
#: is played, printed as a date off a file. The part of the month each
#: league has opened in for years is what the page can stand behind.
OPENS = {"mlb": "late March", "nba": "late October", "wnba": "May", "cfb": "late August",
         "nfl": "early September", "nhl": "late September or early October", "cbb": "early November"}


def _opens(sport: str, season: int) -> str:
    """"late March 2027": when the waited-on season opens ("" for a league with no usual time)."""
    return f"{OPENS[sport]} {season}" if sport in OPENS else ""


def _empty_note(sport: str, season: int, day: str) -> str:
    """Why the table is empty — and only offer an ingest that can work.

    "Run the ingest" is the wrong advice for a season nobody has played
    yet. It would download nothing, exit clean, and leave you assuming
    something is broken.
    """
    from engine.seasons import window
    try:
        start, _end = window(sport, season)
    except ValueError:
        start = ""
    if start and day < start:
        opens = _opens(sport, season)
        return (f"The {season} {sport.upper()} season has not started yet"
                + (f". It opens in {opens}. " if opens else f" — first games {start}. ")
                + "Standings and the playoff picture fill in here as the season is played.")
    return (f"No finished {sport.upper()} games on file for {season}. "
            f"Standings are counted from our own results: "
            f"python3 ingest.py {sport} --seasons {season}")


def write(sport: str, out_dir: Path = OUT_DIR, season: int | None = None,
          today: str | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    blob = build(sport, season, today, out_dir)
    # Atomic (audit F-12): a poll mid-write must never read half a file.
    dest = out_dir / f"standings_{sport}.json"
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    tmp.write_text(json.dumps(blob, indent=2))
    os.replace(tmp, dest)
    return blob


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="", help="one sport (default: all)")
    ap.add_argument("--season", type=int, default=None)
    ap.add_argument("--out", default=str(OUT_DIR))
    args = ap.parse_args()

    for sport in ([args.sport] if args.sport else SPORTS):
        b = write(sport, Path(args.out), args.season)
        bits = [f"{b['team_count']} teams", f"{b['games_counted']} games",
                f"season {b['season']}"]
        if b["bracket"]["started"]:
            bits.append(f"bracket: {len(b['bracket']['rounds'])} round(s)")
        if b.get("final"):
            bits.append(f"the {b['final']['season']} final table beside the wait "
                        f"({b['final']['team_count']} teams, {b['final'].get('source', '')})")
        print(f"Standings {sport.upper()}: " + ", ".join(bits)
              + (f" — {b['note']}" if b["note"] else "")
              # WHY THE LEAGUE'S TABLE WAS NOT USED, on the line itself.
              + (f" [league feed: {b['feed_error']}]" if b.get("feed_error") else ""))
        # A COLLEGE TABLE UNDER ONE HEADING IS A 188-ROW WALL. Measured in
        # Chromium at 390x844 on 2026-09-10: one "League" card, 10,430px,
        # 12.4 phone screens, 71% of the page — and the conference chips
        # that would cut it never draw, because they need more than two
        # groups. Whenever the map is empty this says so, with the reason
        # it is empty being the next thing worth looking at.
        # Warned on the SYMPTOM, not the input. When the league's own
        # feed answers it carries each team's conference itself and the
        # map is only an override, so an empty map is harmless there —
        # warning on it would cry wolf on every good build. One group is
        # the thing a reader actually meets.
        if sport == "cfb" and len(b.get("groups") or []) < 2:
            print(f"  ! college standings are ONE group of "
                  f"{b['team_count']} teams — the conference chips need "
                  f"more than two and cannot draw, so this is one card a "
                  f"reader scrolls. conference map covered "
                  f"{b.get('conf_map', 0)} team(s); cfb_conferences() "
                  f"reads web/data/cfb.json and wants "
                  f"home_conference/home_conf on each game.")


if __name__ == "__main__":
    main()
