"""Our NFL picks and parlay legs, scored by the weather each game was PLAYED in (homecheck `wetpicks`).

The owner, 15 December 2026: "We have had a lot of games recently where we recommend passing yards or something
when it's a super rainy game so maybe we need too use a better and more in depth way of finding weather and seeing
how hard it's actually raining or wind".

The same night built the forward half: the reading says how hard it will rain and gust (engine/sources/nws
`grid_extras`, engine/cfb/wx `pick_hour`), and harsh weather keeps passing and receiving overs off the game's
parlays, the SGPX and the card's seat (engine/weather `harsh`, engine/gameparlays `harsh_over`). This is the look
back: every NFL report pick and every leg of a game's parlays and SGPX tickets the record graded, put in the weather
its game was played in, and the tickets that carried a passing or receiving over through the rain or snow.

THE PLAYED WEATHER is the weather fit's (engine/wxfit, the measurement the weather cuts ship from): the schedule's
roof, kickoff temperature and wind (the history database's games, off nflverse's schedule) and the game book's
kickoff sky, which nflverse's play-by-play carries as text ("Rain Temp: 45° F, Humidity: 90%, Wind: NW 17 mph");
the schedule's numbers win and the sky's fill a blank (`wxfit.conditions`). The sky is read off the season's
play-by-play where the box already keeps it (data/cache/pbp_<season>.csv, engine/sources/nflpbp's copy, a row at a
time) and else off wxfit.py's own cache of skies; nothing is fetched. "Harsh rain" is the guard's line on the
played numbers: rain with 15 mph or more, or at 40°F or colder (weather.HARSH_WIND_MPH, HARSH_TEMP_F).

College is not read: no record of the weather a college game was played in is kept on the box (a board's forecast
goes with the board), so the guard's work there shows in the parlay census going forward (gameparlays.PICK_FATES
"weather").

Read-only: the journal and the history database opened read-only, the cached files read.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from . import weather as W
from . import wxfit as F

LEAGUE = "nfl"
#: The weather a game was played in, in the order the read prints them. "windy" is dry at 15 mph or more; "unknown"
#: an outdoor game whose kickoff sky is not on file, so whether it rained cannot be said.
CLASSES = ("roof", "fair", "windy", "rain", "harsh rain", "snow", "unknown")
#: The classes the guard is for (weather.harsh: rain with wind or cold, or snow), and every wet one.
HARSH = ("harsh rain", "snow")
WET = ("rain",) + HARSH
#: What a pick or a leg is: the guard's markets' overs (gameparlays.harsh_over), their unders, everything else.
KINDS = ("pass/catch over", "pass/catch under", "other")
HEADS = {"pass/catch over": "passing and receiving overs (the markets the guard moves)",
         "pass/catch under": "passing and receiving unders", "other": "everything else"}
#: Team codes the boards and the schedule spell differently (nflverse's, the schedule's, on the right).
ALIASES = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX", "LVR": "LV"}
#: Fewer graded overs than this in the guard's weather and the reading says so instead of judging.
MIN_N = 20
#: How many wet games the read lists, newest first.
SHOW_GAMES = 12
_WEEK = re.compile(r"^(\d{4})-W(\d{1,2})$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def team_code(t) -> str:
    t = str(t or "").strip().upper()
    return ALIASES.get(t, t)


def week_of(date) -> tuple | None:
    """``(season, week)`` off an NFL week label ("2026-W14"), else None."""
    m = _WEEK.match(str(date or "").strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def season_of_day(day) -> int | None:
    """The NFL season an ISO day falls in (January and February are the season before)."""
    d = str(day or "").strip()
    if not _DAY.match(d):
        return None
    year, month = int(d[:4]), int(d[5:7])
    return year - 1 if month <= 2 else year


def kind_of(market, side) -> str:
    if str(market or "").strip().lower() not in W.HARSH_MARKETS:
        return "other"
    return "pass/catch over" if str(side or "").strip().upper().startswith("O") else "pass/catch under"


def played(roof, temp, wind, sky) -> str:
    """The weather a game was played in (CLASSES) off the schedule's roof, kickoff temperature and wind and the game
    book's kickoff sky, the schedule's numbers winning and the sky's filling a blank as `wxfit.conditions` reads them.
    An outdoor game with no sky on file is "unknown": its wind is known, whether it rained is not."""
    if str(roof or "").strip().lower() in ("dome", "closed"):
        return "roof"
    sky = str(sky or "")
    if not sky.strip():
        return "unknown"
    wind, temp = F._f(wind), F._f(temp)
    if wind is None and (m := F._WIND.search(sky)):
        wind = float(m.group(1))
    if temp is None and (m := F._TEMP.search(sky)):
        temp = float(m.group(1))
    precip = F.precip_of(sky)
    if precip == "snow":
        return "snow"
    if precip == "rain":
        hard = (wind is not None and wind >= W.HARSH_WIND_MPH) or (temp is not None and temp <= W.HARSH_TEMP_F)
        return "harsh rain" if hard else "rain"
    return "windy" if wind is not None and wind >= W.HARSH_WIND_MPH else "fair"


# --- the files ------------------------------------------------------------------------------------------------------
def pbp_skies(path) -> dict:
    """``{nflverse game id: kickoff sky}`` off a season's play-by-play CSV, a row at a time: each game's first
    non-empty sky. {} when the file is not there or carries no sky column."""
    out: dict = {}
    p = Path(path)
    if not p.is_file():
        return out
    with open(p, newline="", encoding="utf-8", errors="replace") as fh:
        rdr = csv.reader(fh)
        header = next(rdr, None) or []
        if "game_id" not in header or "weather" not in header:
            return out
        gi, wi = header.index("game_id"), header.index("weather")
        top = max(gi, wi)
        for row in rdr:
            if len(row) > top and row[wi] and row[gi] not in out:
                out[row[gi]] = row[wi]
    return out


def fit_skies(path) -> dict:
    """``{game id: kickoff sky}`` off the weather fit's cache (wxfit.py's data/cache/nfl_game_skies.csv)."""
    p = Path(path)
    if not p.is_file():
        return {}
    with open(p, newline="", encoding="utf-8", errors="replace") as fh:
        return {r.get("game_id") or "": r.get("weather") or "" for r in csv.DictReader(fh)}


def skies(seasons, cache_dir) -> tuple[dict, list]:
    """``({game id: sky}, notes)`` for ``seasons``: the season's cached play-by-play where the box keeps it, the
    weather fit's skies for a season it does not, and a note for a season neither holds. Nothing is fetched."""
    cache_dir = Path(cache_dir)
    out: dict = {}
    notes: list = []
    fit = None
    for s in sorted(seasons):
        got = pbp_skies(cache_dir / f"pbp_{s}.csv")
        if not got:
            if fit is None:
                fit = fit_skies(cache_dir / "nfl_game_skies.csv")
            got = {k: v for k, v in fit.items() if k.startswith(f"{s}_")}
            if got:
                notes.append(f"{s}'s skies from the weather fit's cache (no play-by-play of {s} on file)")
            else:
                notes.append(f"no kickoff sky on file for {s}: its outdoor games read \"unknown\"")
        out.update(got)
    return out, notes


def games(hconn, seasons) -> tuple[dict, dict]:
    """``(by_week, by_day)``: every NFL game of ``seasons`` in the history database, each as a dict of its two clubs,
    roof, kickoff temperature and wind, its day and the id the play-by-play files its sky under, keyed by
    ``(season, week, club)`` and by ``(day, club)``."""
    by_week: dict = {}
    by_day: dict = {}
    seasons = sorted({int(s) for s in seasons})
    if not seasons:
        return by_week, by_day
    q = ("SELECT season, period, home, away, roof, temp, wind, date FROM games WHERE sport=? AND season IN ("
         + ",".join("?" * len(seasons)) + ")")
    for r in hconn.execute(q, [LEAGUE, *seasons]).fetchall():
        try:
            season, week = int(r[0]), int(float(r[1]))
        except (TypeError, ValueError):
            continue
        home, away = team_code(r[2]), team_code(r[3])
        g = {"season": season, "week": week, "home": home, "away": away, "roof": r[4], "temp": r[5],
             "wind": r[6], "day": str(r[7] or ""), "gid": f"{season}_{week:02d}_{away}_{home}"}
        for club in (home, away):
            by_week[(season, week, club)] = g
            if g["day"]:
                by_day[(g["day"], club)] = g
    return by_week, by_day


# --- the record -----------------------------------------------------------------------------------------------------
def report_picks(jconn) -> list:
    """The NFL report picks the record graded, won or lost: week, day, club, player, market, side, the chance we
    said and the units."""
    from .ledger import REPORT_CATEGORY
    cols = {r[1] for r in jconn.execute("PRAGMA table_info(bets)")}
    team = "team" if "team" in cols else "NULL"
    rows = jconn.execute(
        f"SELECT date, game_day, {team}, player, market, side, status, hit_prob, pnl_units FROM bets "
        "WHERE LOWER(sport)=? AND category=? AND status IN ('won','lost')", (LEAGUE, REPORT_CATEGORY)).fetchall()
    return [{"week": week_of(r[0]), "day": str(r[1] or "") if _DAY.match(str(r[1] or "")) else "",
             "team": r[2], "player": r[3], "market": r[4], "side": r[5], "won": r[6] == "won",
             "said": F._f(r[7]), "units": F._f(r[8]) or 0.0} for r in rows]


def tickets(jconn) -> list:
    """The NFL tickets the record counts (parlayledger._graded_tickets: each game's set at its start, won or lost),
    each game's parlays and the SGPX ones, every one with its graded legs."""
    from . import parlayledger as PL
    out = []
    for part, sources in (("game parlays", None), ("SGPX", PL.SGPX_SOURCES)):
        for t in PL._graded_tickets(jconn, sources, sport=LEAGUE):
            legs = jconn.execute("SELECT player, team, market, side, status, p_final FROM parlay_legs "
                                 "WHERE parlay_id=? ORDER BY leg_no", (t["id"],)).fetchall()
            out.append({"part": part, "won": t["status"] == "won", "units": F._f(t.get("pnl_units")) or 0.0,
                        "week": week_of(t.get("date")), "day": t.get("day") or "",
                        "legs": [{"player": l[0], "team": l[1], "market": l[2], "side": l[3],
                                  "status": l[4], "said": F._f(l[5])} for l in legs]})
    return out


def _logged_team(hconn, wk, player, seen: dict):
    """The club a player's own box-score row puts him with that week (a pick journaled without its club)."""
    key = (wk, player)
    if key not in seen:
        r = hconn.execute("SELECT team FROM player_game_logs WHERE sport=? AND season=? AND period=? AND player=? "
                          "LIMIT 1", (LEAGUE, wk[0], f"{wk[1]:03d}", player)).fetchone()
        seen[key] = r[0] if r else None
    return seen[key]


def game_for(item: dict, by_week: dict, by_day: dict, hconn=None, seen: dict | None = None):
    """The game a pick or a leg was played in: its week (or day) and its club, the club off the player's own
    box-score row when the record did not keep it. None when neither finds one."""
    wk, day = item.get("week"), item.get("day") or ""
    team = team_code(item.get("team"))
    if not team and hconn is not None and wk and item.get("player"):
        team = team_code(_logged_team(hconn, wk, item["player"], {} if seen is None else seen))
    if not team:
        return None
    g = by_week.get((wk[0], wk[1], team)) if wk else None
    return g if g is not None else by_day.get((day, team)) if day else None


# --- the read -------------------------------------------------------------------------------------------------------
def _cell():
    return {"w": 0, "l": 0, "said": 0.0, "said_n": 0}


def _add(cell: dict, won: bool, said) -> None:
    cell["w" if won else "l"] += 1
    if said is not None:
        cell["said"] += said
        cell["said_n"] += 1


def read(jconn, hconn, cache_dir) -> dict:
    """Every graded NFL report pick and parlay leg in the weather its game was played in, and each ticket's."""
    picks, tix = report_picks(jconn), tickets(jconn)
    seasons = set()
    for it in picks + [l | {"week": t["week"], "day": t["day"]} for t in tix for l in t["legs"]]:
        s = it["week"][0] if it.get("week") else season_of_day(it.get("day"))
        if s:
            seasons.add(s)
    sky, notes = skies(seasons, cache_dir)
    by_week, by_day = games(hconn, seasons)
    seen: dict = {}
    cls_of: dict = {}

    def where(item):
        g = game_for(item, by_week, by_day, hconn, seen)
        if g is None:
            return None, None
        if g["gid"] not in cls_of:
            cls_of[g["gid"]] = played(g["roof"], g["temp"], g["wind"], sky.get(g["gid"]))
        return g, cls_of[g["gid"]]

    grid = {src: {k: {c: _cell() for c in CLASSES} for k in KINDS} for src in ("report picks", "parlay legs")}
    lost = {"report picks": 0, "parlay legs": 0}
    wet_games: dict = {}
    for p in picks:
        g, c = where(p)
        if g is None:
            lost["report picks"] += 1
            continue
        k = kind_of(p["market"], p["side"])
        _add(grid["report picks"][k][c], p["won"], p["said"])
        if c in WET:
            _add(wet_games.setdefault(g["gid"], {"game": g, "class": c, "over": _cell(), "rest": _cell()})
                 ["over" if k == "pass/catch over" else "rest"], p["won"], p["said"])
    ticks = {part: {"wet over": [0, 0, 0.0], "rest": [0, 0, 0.0]} for part in ("game parlays", "SGPX")}
    for t in tix:
        wet_over = False
        for l in t["legs"]:
            if l["status"] not in ("won", "lost"):
                continue
            g, c = where(dict(l, week=t["week"], day=t["day"]))
            if g is None:
                lost["parlay legs"] += 1
                continue
            k = kind_of(l["market"], l["side"])
            _add(grid["parlay legs"][k][c], l["status"] == "won", l["said"])
            if c in WET:
                _add(wet_games.setdefault(g["gid"], {"game": g, "class": c, "over": _cell(), "rest": _cell()})
                     ["over" if k == "pass/catch over" else "rest"], l["status"] == "won", l["said"])
                wet_over = wet_over or k == "pass/catch over"
        row = ticks[t["part"]]["wet over" if wet_over else "rest"]
        row[0 if t["won"] else 1] += 1
        row[2] += t["units"]
    return {"grid": grid, "tickets": ticks, "lost": lost, "notes": notes, "wet_games": wet_games,
            "n": {"report picks": len(picks), "tickets": len(tix),
                  "parlay legs": sum(1 for t in tix for l in t["legs"] if l["status"] in ("won", "lost"))},
            "unknown_games": sum(1 for c in cls_of.values() if c == "unknown"), "games": len(cls_of)}


def _pooled(res: dict, kind: str, classes) -> dict:
    out = _cell()
    for src in res["grid"].values():
        for c in classes:
            for f in out:
                out[f] += src[kind][c][f]
    return out


def _say(cell: dict) -> str:
    n = cell["w"] + cell["l"]
    if not n:
        return "none"
    said = f", said {cell['said'] / cell['said_n']:.0%}" if cell["said_n"] else ""
    return f"{cell['w']}-{cell['l']} ({cell['w'] / n:.0%}{said})"


def summary(res: dict) -> dict:
    """The guard's markets' overs pooled (report picks and legs): in its weather, in any rain, and in dry or roofed
    games; with the hit rates and what we said."""
    out = {}
    for name, classes in (("harsh", HARSH), ("wet", WET), ("dry", ("roof", "fair", "windy"))):
        c = _pooled(res, "pass/catch over", classes)
        n = c["w"] + c["l"]
        out[name] = {"n": n, "w": c["w"], "l": c["l"], "hit": c["w"] / n if n else None,
                     "said": c["said"] / c["said_n"] if c["said_n"] else None}
    return out


def reading(res: dict) -> str:
    s = summary(res)
    wet, harsh, dry = s["wet"], s["harsh"], s["dry"]
    if not wet["n"]:
        return ("No passing or receiving over of ours was graded in an NFL game played in rain or snow on file, so "
                "there is nothing yet to read; the guard keeps them off a harsh game's parlays from the next build.")
    line = (f"In rain or snow our passing and receiving overs went {wet['w']}-{wet['l']} ({wet['hit']:.0%}"
            + (f" against {wet['said']:.0%} said" if wet["said"] is not None else "") + ")")
    if harsh["n"]:
        line += (f", {harsh['w']}-{harsh['l']} where the rain came with wind or cold or it snowed"
                 + (f" ({harsh['hit']:.0%} against {harsh['said']:.0%})" if harsh["said"] is not None else ""))
    if dry["n"]:
        line += (f"; in dry or roofed games {dry['w']}-{dry['l']} ({dry['hit']:.0%}"
                 + (f" against {dry['said']:.0%}" if dry["said"] is not None else "") + ")")
    line += ". "
    if wet["n"] < MIN_N:
        return line + f"Fewer than {MIN_N} wet ones, too few to judge; the census counts what the guard keeps off."
    short = wet["said"] is not None and wet["hit"] < wet["said"] - 0.08
    if short:
        return line + ("The rain cost them more than we said: the guard keeps them off a harsh game's parlays, the "
                       "SGPX and the card's seat from the next build.")
    return line + ("They held near what we said in the rain; the guard moves only the harsh games' (rain with wind "
                   "or cold, or snow), so it gives up little.")


def report(jconn, hconn, cache_dir) -> list:
    res = read(jconn, hconn, cache_dir)
    n = res["n"]
    out = [f"  read: {n['report picks']} graded report picks and {n['parlay legs']} graded legs on {n['tickets']} "
           f"tickets, in {res['games']} games"
           + (f" ({res['unknown_games']} outdoors with no kickoff sky on file)" if res["unknown_games"] else "")]
    if res["lost"]["report picks"] or res["lost"]["parlay legs"]:
        out.append(f"  no game found for {res['lost']['report picks']} report picks and {res['lost']['parlay legs']} "
                   "legs (no club kept and no box-score row that week, or a club spelled another way)")
    out += [f"  note: {x}" for x in res["notes"]]
    for kind in KINDS:
        out.append(f"  {HEADS[kind]}:")
        for src, by in res["grid"].items():
            cells = [f"{c} {_say(by[kind][c])}" for c in CLASSES if by[kind][c]["w"] + by[kind][c]["l"]]
            out.append(f"    {src:<13} " + ("  ·  ".join(cells) if cells else "none"))
    for part, rows in res["tickets"].items():
        wo, rest = rows["wet over"], rows["rest"]
        out.append(f"  {part}: with a passing or receiving over in a wet game {wo[0]}-{wo[1]} ({wo[2]:+.1f}u); "
                   f"the rest {rest[0]}-{rest[1]} ({rest[2]:+.1f}u)")
    games_ = sorted(res["wet_games"].values(), key=lambda x: (x["game"]["day"], x["game"]["gid"]), reverse=True)
    if games_:
        out.append(f"  the wet games we had picks in, newest first ({min(len(games_), SHOW_GAMES)} of {len(games_)}):")
        for x in games_[:SHOW_GAMES]:
            g = x["game"]
            wx = ", ".join(b for b in (f"{float(g['wind']):.0f} mph" if F._f(g["wind"]) is not None else "",
                                       f"{float(g['temp']):.0f}°F" if F._f(g["temp"]) is not None else "") if b)
            out.append(f"    {g['day'] or g['gid']} {g['away']} @ {g['home']} — {x['class']}"
                       + (f" ({wx})" if wx else "") + f": passing/receiving overs {_say(x['over'])}; "
                       f"the rest {_say(x['rest'])}")
    out.append("  reading: " + reading(res))
    return out
