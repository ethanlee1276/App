"""The Sim Game's inputs, read off the NFL board, the game logs and the injury report.

engine/simgame plays a game from two teams' profiles, the line, and the board's own projections; this
module gathers them for every priced game on the board (simgame_build.py runs it):

  * the line: each game's spread and total (the home line, as the board stores it);
  * each team's profile: engine/playsim's, its last LOOKBACK games of logs, with each player's
    position from the logs, the kicker who has kicked for it lately and his rate;
  * WHO IS NOT PLAYING: a player the injury report lists out, doubtful, on injured reserve or
    suspended is taken off, and so is anyone who has not played in his team's last ABSENT_GAMES games
    unless the board prices him (gone, hurt and unlisted, or cut); the quarterback is the one the board
    prices passing for, else the depth chart's replacement (`qb_changes`), else the profile's;
  * the board's projections for the markets the game plays, and its touchdown chances (`td_field`);
  * each named player's headshot, where the board carries one.

A game's file name and its inputs' key are here too: a game is played again only when its key moves.
"""

from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

#: The markets the game reads a projection from.
PROJ_MARKETS = ("pass_att", "pass_cmp", "pass_yds", "pass_int", "receptions", "rec_yds", "rush_att", "rush_yds")
#: An injury report status that means he does not play.
OUT_STATUSES = ("out", "doubtful", "injured reserve", "ir", "suspended", "pup", "physically unable to perform",
                "non-football injury", "nfi", "reserve")
#: A profile player missing from this many of his team's newest games is not in the game, unless the
#: board prices him.
ABSENT_GAMES = 3
#: The leagues the Sim Game plays (simgame_build --league): the NFL, and since 2026-12-02 college football, the NHL,
#: the NBA, college basketball, the UFC (its bouts read and graded by their own modules: engine/simfightboard,
#: engine/simfightrecord; its files under this module's prefix, kept_files), MLB and the WNBA.
LEAGUES = ("nfl", "cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba")
#: The file a game is kept in, under data/built (members only, served at /api/board/<name>): one prefix a league.
PREFIX = "nfl_sim_"


def league_of(league) -> str:
    return league if league in LEAGUES else "nfl"


def prefix(league: str = "nfl") -> str:
    return f"{league_of(league)}_sim_"


def file_name(game: dict, league: str = "nfl") -> str:
    """``<league>_sim_<date>_<away>_<home>.json``, a doubleheader's later game ``..._<home>_G<n>.json`` (baseball's
    ``game_number``); only letters, digits and dashes, so the name can never be anything but a file in the members'
    folder."""
    date = re.sub(r"[^0-9-]", "", str(game.get("date") or ""))[:10]
    away = re.sub(r"[^A-Za-z0-9]", "", str(game.get("away") or ""))[:6].upper()
    home = re.sub(r"[^A-Za-z0-9]", "", str(game.get("home") or ""))[:6].upper()
    try:
        leg = int(game.get("game_number") or 1)
    except (TypeError, ValueError):
        leg = 1
    return f"{prefix(league)}{date}_{away}_{home}{f'_G{leg}' if 1 < leg < 10 else ''}.json"


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    """Everything a game is played from, to the precision that changes what is shown: the line to the
    half point, the profiles and projections to two places."""
    def rnd(x):
        if isinstance(x, float):
            return round(x, 2)
        if isinstance(x, dict):
            return {str(k): rnd(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
        if isinstance(x, (list, tuple)):
            return [rnd(v) for v in x]
        return x
    core = dict(inputs)
    core["spread"] = round(float(inputs.get("spread") or 0) * 2) / 2
    core["total"] = round(float(inputs.get("total") or 0) * 2) / 2
    core.pop("faces", None)
    blob = json.dumps([version, trials, rnd(core)], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


_SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


#: Letters NFKD leaves whole, with no mark to take off: the ones a European name carries.
_FOLD = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ð": "d", "ß": "ss",
                       "æ": "ae", "Æ": "Ae", "œ": "oe", "Œ": "Oe", "þ": "th", "Þ": "Th", "ı": "i"})


def _norm(name) -> str:
    """A name to match on: lower case, letters and digits, a trailing Jr./III dropped (the injury report
    and the logs disagree on those).

    ACCENTS FOLDED, NOT DROPPED (2026-12-02; Ethan: "you are still using players in the simulation that are injured
    ... make sure we never run into that issue again for any sport"). The injury report and the logs spell one man
    two ways (ESPN's "Nikola Jokic", the stats feed's "Nikola Jokić"), and the old rule dropped the accented letter
    outright ("nikolajoki" against "nikolajokic"), so a man listed out under one spelling played on under the
    other: every league's readers match through this one."""
    folded = unicodedata.normalize("NFKD", str(name or "").translate(_FOLD))
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    words = re.sub(r"[^a-z0-9 ]", "", folded.lower().replace(".", " ")).split()
    while len(words) > 1 and words[-1] in _SUFFIX:
        words.pop()
    return "".join(words)


#: TWO MEN, ONE NAME (29 December 2026). The list of who is out was a list of names, with no club: the Browns'
#: linebacker Justin Jefferson was listed out on 27 December, and the Vikings' receiver, healthy, was left out of the
#: Vikings' sims with nothing on the page to say so. Ten names were on two NFL clubs that week. A name men of two clubs
#: carry on the league's own rosters (`two_clubs`, web/data/rosters_<league>.json) is now out only at the club the
#: report lists it for, kept in the list as "name@CLUB"; `out_at` reads one club's part. Every other name is out
#: wherever he is, as before: a man traded while hurt is listed at his new club and still in his old one's games.
def club_code(code) -> str:
    """A club's code as the roster file spells it (_CLUB)."""
    code = str(code or "").upper()
    return _CLUB.get(code, code)


def at_club(name, code) -> str:
    """How an out list keeps a man who is out at one club only."""
    return f"{_norm(name)}@{club_code(code)}"


def out_at(out, code) -> set:
    """One club's part of an out list: the names out wherever they are, and the ones out at this club alone."""
    end = "@" + club_code(code)
    return {n for n in out or () if "@" not in n} | {n[:-len(end)] for n in out or () if n.endswith(end)}


def two_clubs(rosters: dict | None) -> dict:
    """``{name: {club, ...}}``: each name that men of two clubs carry on the league's rosters file, {} without one."""
    seen: dict = {}
    for code, club in ((rosters or {}).get("teams") or {}).items():
        for p in (club or {}).get("players") or []:
            k = _norm((p or {}).get("player"))
            if k:
                seen.setdefault(k, set()).add(club_code(code))
    return {k: clubs for k, clubs in seen.items() if len(clubs) > 1}


def club_names(league: str) -> dict:
    """``{club's full name: code}``: the injury report's spelling of a club to the boards' (engine/teamdex)."""
    from .teamdex import name_map
    return {full: club_code(code) for full, code in name_map(league_of(league)).items()}


def players_in(doc: dict | None, two: dict | None = None) -> list:
    """The players a game's file plays, as an out list names them: by normalised name, a name two clubs share with his
    own club's code beside it (`at_club`), so launch._sim_out_pending never takes him for the other man."""
    codes, got = ((doc or {}).get("away"), (doc or {}).get("home")), set()
    for r in (doc or {}).get("roster") or []:
        if isinstance(r, (list, tuple)) and r and r[0]:
            k, side = _norm(r[0]), r[1] if len(r) > 1 and r[1] in (0, 1) else None
            got.add(at_club(k, codes[side]) if side is not None and codes[side] and k in (two or {}) else k)
    return sorted(got)


def others_of(doc: dict | None, two: dict | None, league: str = "nfl") -> dict:
    """``{name: [club, ...]}`` for the file's players whose name another club's man carries too: his clubs, by the full
    names the injury report uses. The page checks the file against the report as it stands (web/js/simgame.js
    ruledOutNow) and leaves those clubs' rows alone."""
    mine: dict = {}
    for key in players_in(doc, two):
        k, _at, club = key.partition("@")
        if club:
            mine.setdefault(k, set()).add(club)
    full = club_names(league) if mine else {}
    return {k: sorted(n for n, code in full.items() if code in two[k] - clubs) for k, clubs in mine.items()}


def out_players(injuries: dict | None, league: str = "nfl", two: dict | None = None) -> set:
    """The league's players the injury report says will not play, by normalised name: every word OUT_WORDS holds
    (2026-12-02: the NFL's words alone missed hockey's "Long-Term Injured Reserve", baseball's "10-Day IL" and
    "60-Day IL" and ESPN's "Suspension"). ``two`` (`two_clubs`): a name in it is out at the club its row names, "name@
    CLUB". Not handed in (the launcher's own look at the report), each man is written both ways, so a file's players
    are found however `players_in` wrote them."""
    rows = ((injuries or {}).get("sports") or {}).get(league_of(league)) or []
    codes, out = club_names(league) if rows else {}, set()
    for r in rows:
        if not isinstance(r, dict) or not r.get("player") or not _status_in(r.get("status"), OUT_WORDS):
            continue
        k, club = _norm(r["player"]), codes.get(str(r.get("team") or ""))
        if club and (two is None or club in (two.get(k) or ())):
            out.add(at_club(k, club))
        if two is None or not club or club not in (two.get(k) or ()):
            out.add(k)
    return out


def ruled_out(doc: dict | None, out: set) -> list:
    """The players a game's file plays whom ``out`` now names (its ``roster``, every league's ``[name, side, ...]``):
    a file played before they were ruled out. simgame_build plays such a game again before any other change, and the
    page says so until it has."""
    if not out:
        return []
    sides = [out_at(out, (doc or {}).get(side)) for side in ("away", "home")]
    return sorted({str(r[0]) for r in (doc or {}).get("roster") or [] if isinstance(r, (list, tuple)) and r
                   and _norm(r[0]) in (sides[r[1]] if len(r) > 1 and r[1] in (0, 1) else out)})


#: THE GAME'S WEATHER (2026-12-02; Ethan: "if there's rain reported for that day or heavy wind or snow or whatever, we
#: will show that on the field ... and being a factor in the sims"): the board's kickoff forecast (engine/nflwx, the
#: college board's engine/cfb/wx) as the sim plays it (engine/simgame.weather_of): under a roof, nothing; else the
#: hour's temperature, wind and chance of rain, rain or snow when that chance is PRECIP_LIKELY or more (the boards' own
#: rule, engine/nflwx: snow at or below FREEZING_F). The NFL's mild-day prior (``measured`` False) is no forecast: such
#: a game, like one the forecasts do not reach yet, plays in the league's usual air.
PRECIP_LIKELY, FREEZING_F = 0.6, 32.0


def weather_input(w) -> dict | None:
    """A board game's ``weather`` as the sim's inputs carry it, or None."""
    if not isinstance(w, dict):
        return None
    if w.get("dome"):
        return {"dome": True}
    if "measured" in w and not w.get("measured"):
        return None
    try:
        temp, wind = float(w["temp_f"]), float(w["wind_mph"])
    except (KeyError, TypeError, ValueError):
        return None
    p = float(w.get("precip_chance") or 0.0)
    likely = p >= PRECIP_LIKELY
    snow = bool(w.get("snow")) or (likely and temp <= FREEZING_F)
    rain = (bool(w.get("rain")) or (likely and temp > FREEZING_F)) and not snow
    return {"temp_f": round(temp), "wind_mph": round(max(wind, 0.0)), "precip_chance": round(p, 2), "rain": rain,
            "snow": snow}


#: INJURIES ON THE PAGE (2026-12-02; Ethan: "If they are questionable but looking like they will play, then we include
#: them in the sim but if they are on IR or confirmed out then we don't use them ... a little warning saying injuries
#: may vary"). Every league's sim already plays without a man listed out, doubtful, on injured reserve or suspended
#: (each reader's out_players) and with a man listed questionable, probable or day-to-day. The file names both, off the
#: board's own injury rows for the game (`injury_note`), so the page can say who.
OUT_WORDS = ("out", "doubtful", "injured reserve", "ir", "il", "injured list", "7-day il", "10-day il", "15-day il",
             "60-day il", "ltir", "long-term injured reserve", "long term injured reserve", "suspended", "suspension",
             "pup", "physically unable to perform", "non-football injury", "nfi", "reserve", "inactive",
             "not with team", "out for season", "out indefinitely", "g league")
LISTED_WORDS = ("questionable", "probable", "day-to-day", "day to day", "game-time decision", "gtd")
#: The most names a list on the page holds, a side.
INJURY_NOTE_MAX = 8


#: Words that rule a man out wherever they stand in his status (2026-12-03; Ethan: Puka Nacua, out for the season,
#: still played in the Rams' sim: the injury report read him "on a reserve list", which starts with none of OUT_WORDS).
OUT_ANYWHERE = ("reserve", "suspended", "suspension", "inactive", "out for season", "out for the season",
                "season ending", "out indefinitely", "not with team", "injured list", "pup", "pup list", "nfi",
                "non football injury")
#: The roster file's club codes where they differ from the board's (nflverse's "LA" for the Rams).
_CLUB = {"LAR": "LA", "STL": "LA", "WSH": "WAS", "JAC": "JAX", "LVR": "LV", "OAK": "LV", "SD": "LAC"}


def reserve_list(league: str, season) -> dict:
    """``{(club, folded name): words}``: the NFL's reserve lists off the roster file (engine/sources/nflverse
    .reserve_index), {} for another league or when the roster cannot be read. 3 December (Ethan): Puka Nacua, on
    injured reserve for the season, still played in the Rams' sim and the page did not list him out: the weekly
    injury report the sims read never carries a man on a reserve list."""
    if league != "nfl" or not season:
        return {}
    try:
        from .sources.nflverse import reserve_index
        return dict(reserve_index(int(season)) or {})
    except Exception:                                        # noqa: BLE001
        return {}


def kickers_of(mine: dict) -> list:
    """``[(name, rate)]``, the newest first: the men who kick for a club, off its part of `team_logs`."""
    return mine.get("kickers") or ([(mine["kicker"], mine.get("kick_rate"))] if mine.get("kicker") else [])


def reserve_rows(reserve: dict | None, logs: dict, codes) -> list:
    """The injury rows (``injury_rows``' shape) of each man on his club's reserve list who played for it in the logs
    the sims read, by the logs' own spelling of his name: the sims play without him and the page lists him out.

    THE DEFENCE AND THE KICKER TOO (29 December 2026): those games hold who threw, ran and caught, so a defender or a
    kicker put on injured reserve was never found, and the sim credited him with tackles or had him kick. The
    defenders who played lately and the men who kick for the club (`team_logs`) are looked up beside them."""
    if not reserve:
        return []
    by = {(club_code(t), _norm(n)): w for (t, n), w in reserve.items()}
    rows = []
    for code in codes:
        mine, seen = logs.get(code) or {}, set()
        names = [p for _s, _w, g in mine.get("games") or [] for p in g]
        names += [p for p, v in (mine.get("defenders") or {}).items() if v.get("recent")]
        names += [p for p, _rate in kickers_of(mine)]
        for p in names:
            k = _norm(p)
            if k in seen:
                continue
            seen.add(k)
            if (club_code(code), k) in by:
                rows.append({"player": p, "team": code, "status": by[(club_code(code), k)], "cleared": False})
    return rows


def _words(text) -> str:
    """Lower case, every run of other characters one space ("Reserve/Injured" and "IR-R" read as words)."""
    return " ".join(re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).split())


def _status_in(status, words) -> bool:
    s = _words(status)
    if any(s == w or s.startswith(w + " ") for w in map(_words, words)):
        return True
    return words is OUT_WORDS and bool(s) and any(f" {w} " in f" {s} " for w in OUT_ANYWHERE)


def injury_rows(raw: dict | None) -> list:
    """The board's injury rows for one game, ``[{player, team, status, cleared}]``: an NFL or college game's scan
    (engine/gamescan: each side's starters and real contributors, a man active after his club's inactives marked
    cleared), a basketball or hockey game's tape (``{team: {"injuries": [{player, status}]}}``)."""
    rows = []
    for r in ((raw or {}).get("scan") or {}).get("injuries") or []:
        if isinstance(r, dict) and r.get("player"):
            rows.append({"player": str(r["player"]), "team": str(r.get("team") or ""),
                         "status": str(r.get("status") or ""), "cleared": bool(r.get("cleared"))})
    for team, side in ((raw or {}).get("tape") or {}).items():
        for r in (side or {}).get("injuries") or [] if isinstance(side, dict) else []:
            if isinstance(r, dict) and r.get("player"):
                rows.append({"player": str(r["player"]), "team": str(team),
                             "status": str(r.get("status") or r.get("injury_status") or ""), "cleared": False})
    return rows


def injury_note(raw: dict | None, roster: list | None, codes: tuple, extra: list | None = None,
                two: dict | None = None) -> dict:
    """``{"out": [[player, team, status]], "in": [[player, team, status]]}``: each listed man the game's sims play
    without (out, doubtful, on injured reserve, suspended), and each listed man they play (questionable, probable,
    day-to-day, or active after the inactives: "active"), off `injury_rows`. ``roster``: the file's ([name, side, ...],
    side 0 the away club, 1 the home), ``codes``: (away, home). ``two`` (`two_clubs`): a name in it is each club's own
    man, so one side's row is never read as the other side's man."""
    def key(name, club):
        k = _norm(name)
        return at_club(k, club) if club_code(club) in ((two or {}).get(k) or ()) else k
    in_game = {}
    for r in roster or []:
        try:
            in_game[key(r[0], codes[int(r[1])])] = codes[int(r[1])]
        except (TypeError, ValueError, IndexError):
            continue
    out, listed, seen = [], [], set()
    for r in injury_rows(raw) + list(extra or []):           # extra: reserve_rows, the reserve lists' men
        k = key(r["player"], r["team"])
        if not k or k in seen:
            continue
        seen.add(k)
        if r["cleared"] or _status_in(r["status"], LISTED_WORDS):
            if k in in_game:
                listed.append([r["player"], in_game[k], "active" if r["cleared"] else r["status"].strip().lower()])
        elif _status_in(r["status"], OUT_WORDS) and k not in in_game:
            out.append([r["player"], r["team"], r["status"].strip().lower()])
    return {"out": out[:2 * INJURY_NOTE_MAX], "in": listed[:2 * INJURY_NOTE_MAX]}


def board_games(board: dict) -> list:
    """The priced games: ``[{home, away, spread, total, date, kickoff, state}]``, soonest first."""
    out = []
    for g in (board or {}).get("games") or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
            continue
        if g.get("spread") is None or g.get("total") is None:
            continue
        try:
            spread, total = float(g["spread"]), float(g["total"])
        except (TypeError, ValueError):
            continue
        if total <= 0:
            continue
        state = str(((g.get("live") or {}).get("state")) or "pre")
        if state.lower() in ("scheduled", "pregame", "upcoming"):
            state = "pre"                                 # college's board's word for it
        item = {"home": g["home"], "away": g["away"], "spread": spread, "total": total,
                "date": str(g.get("date") or ""), "kickoff": str(g.get("kickoff") or ""), "state": state}
        # college's board names who it pulled from the game and the passer it expects to start (and any change)
        pulled = [str(n) for n in g.get("pulled_players") or [] if n]
        if pulled:
            item["pulled"] = pulled
        qbr = g.get("qb_read") if isinstance(g.get("qb_read"), dict) else {}
        starters = {g[side]: str((qbr.get(side) or {}).get("starter")) for side in ("home", "away")
                    if isinstance(qbr.get(side), dict) and (qbr.get(side) or {}).get("starter")}
        if starters:
            item["starters"] = starters
        changes = [{"team": c.get("team"), "starter": c.get("starter"), "replacement": c.get("replacement")}
                   for c in g.get("qb_cards") or [] if isinstance(c, dict) and c.get("replacement")]
        if changes:
            item["qb_changes"] = changes
        rooms = coverage_rooms(g)
        if rooms:
            item["coverage"] = rooms
        wx = weather_input(g.get("weather"))
        if wx:
            item["weather"] = wx
        out.append(item)
    # the slate's corners together: what a corner allows when he has allowed little yet
    seen, base = set(), [0.0, 0.0, 0.0]
    for g in out:
        for team, cs in (g.get("coverage") or {}).items():
            for c in cs:
                if (team, c[0]) not in seen:
                    seen.add((team, c[0]))
                    base = [base[0] + c[2], base[1] + c[3], base[2] + c[4]]
    for g in out:
        if g.get("coverage"):
            g["cb_base"] = base
    out.sort(key=lambda g: (g["date"], g["kickoff"]))
    return out


#: The corners the game report's "Who's guarding who" lines up (engine/gamescan.coverage_room).
CORNER_SPOTS = ("LCB", "RCB", "NB")


def coverage_rooms(game: dict) -> dict:
    """``{defense: [[name, spot, targets, completions, yards]]}``: each side's corners as the game's scan lines them
    up off the published depth chart, the left and right corners and the nickel, each with what he has allowed this
    season (engine/gamescan.coverage_room). {} for a game the board has not scanned."""
    rooms = ((game.get("scan") or {}).get("coverage") or {}) if isinstance(game, dict) else {}
    out = {}
    for team, room in rooms.items() if isinstance(rooms, dict) else ():
        cs = []
        for c in (room or {}).get("corners") or [] if isinstance(room, dict) else []:
            if not isinstance(c, dict) or not c.get("name") or c.get("spot") not in CORNER_SPOTS:
                continue
            try:
                cs.append([str(c["name"]), c["spot"], int(c.get("targets") or 0), int(c.get("cmp") or 0),
                           int(c.get("yds") or 0)])
            except (TypeError, ValueError):
                continue
        if cs:
            out[team] = cs
    return out


#: THE BOOK'S LINE IN THE SIMS (2026-12-03; Ethan, with a screenshot of an NBA Sim Game: "We can use book lines I
#: feel like as well too get a general guess of each score and player lines"). The scores were already the book's: each
#: side's points average what its spread and total imply. Each priced player was played to the board's projection,
#: the engine's own number before the board weighs it against the book: the board posts a chance pulled toward the
#: book's fair one (engine/betting.temper_edge's share by market tier, the NBA's humility clamp), because most of a
#: big disagreement with a book is the model's error. The record says the same: over 2,159 graded picks the posted
#: chance scored a Brier of 0.2462 against the book's own 0.2470 and still ran high where it was surest (57% said,
#: 52% came in), and over 20,170 settled picks the result ran back toward the line on both sides (the Overs fell
#: short of our number, the Unders came in over it). So a priced player now plays to the number the posted chance
#: implies: the projection moved toward the line by the share of the gap the posted chance keeps, read off the row's
#: own two chances at its line (`posted`). False plays every man to the raw projection again.
SIM_POSTED = True


def _probit(p: float) -> float:
    """The standard normal's quantile (Acklam's rational approximation, |error| < 1.2e-9)."""
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    if p < 0.02425:
        q = (-2.0 * math.log(p)) ** 0.5
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0)
    if p > 1.0 - 0.02425:
        return -_probit(1.0 - p)
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)


def posted(r: dict):
    """A prop row's number for the sims: its projection, moved toward the book's line by as much as the board moved
    its chance (SIM_POSTED). Under a normal curve about the projection, the engine's own chance at the line (the row's
    ``raw_prob``; an NBA row's ``sim_raw_prob``) says how many spreads the projection sits from it, and the posted
    chance (``hit_prob``) how many the posted number does: m = line + (projection - line) * z(posted) / z(raw). The
    same where the two chances agree;
    toward the line by the share the board keeps; past the projection where the book leans further the same way than
    the engine (a juiced Over). A row without both chances, or one whose projection sits on its line (the ratio has
    nothing to stand on), keeps its projection. None when the row has no projection."""
    try:
        v = float(r.get("projection"))
    except (TypeError, ValueError):
        return None
    if not SIM_POSTED:
        return v
    raw = r.get("raw_prob") if r.get("raw_prob") is not None else r.get("sim_raw_prob")   # the NBA pipeline's name
    try:
        line, post, raw = float(r.get("line")), float(r.get("hit_prob")), float(raw)
    except (TypeError, ValueError):
        return v
    if not (0.0 < post < 1.0 and 0.0 < raw < 1.0):
        return v
    if str(r.get("side") or "").strip().upper().startswith(("U", "NO")):
        post, raw = 1.0 - post, 1.0 - raw
    z_raw = _probit(raw)
    if abs(z_raw) < 0.1 or (v - line) * z_raw <= 0.0:
        return v
    k = max(-2.0, min(2.0, _probit(post) / z_raw))
    return round(max(0.0, line + (v - line) * k), 3)


def projections(board: dict) -> dict:
    """``{team: {player: {market: projection}}}`` from the board's prop rows (one number a player and
    market: the rows of one prop at different lines share it): the number the posted chance implies (`posted`)."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict) or r.get("market") not in PROJ_MARKETS:
            continue
        v = posted(r)
        if v is None:
            continue
        if v <= 0 and r.get("market") != "pass_int":
            continue
        if _status_in(r.get("injury_status"), OUT_WORDS):
            continue
        out.setdefault(r.get("team"), {}).setdefault(r.get("player"), {}).setdefault(r["market"], v)
    return out


#: The passing rows a book hangs on the man it expects to start.
PASS_ROWS = ("pass_att", "pass_yds", "pass_cmp", "pass_int")
#: A college throw's yards (the 2026 logs: 396,159 on 53,604), to weigh a man priced on yards alone against one
#: priced on throws.
YDS_A_THROW = 7.4

#: College's sims seat only a passer a book prices, else the starter the board names (`team_inputs` has the measure).
#: On since 22 December 2026, with the owner's OK: the sims are one of the reads behind the Over/Under page's picks
#: (engine/overunder.lean_sims), so it can change which college picks that page posts, and the Simplified View's and
#: the live tracker's copies of them. It came WITH college's engine version 23 (simgame.LEAGUE_VERSION), so the ranges
#: the sims learned from games the wrong passer started are not laid over the right ones: turned off, the version
#: moves again.
CFB_BOOKED_ONLY = True


def booked(board: dict | None) -> dict:
    """``{team: {player: {market}}}``: the prop rows a book prices. College's board carries a row for every man with
    four games on file, at our own proxy line until a book hangs one (engine/cfb/props.build_props: ``has_market``
    False), so its rows alone say nothing of who plays or who starts (`team_inputs`)."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if isinstance(r, dict) and r.get("has_market") is not False and r.get("player") and r.get("market"):
            out.setdefault(r.get("team"), {}).setdefault(r["player"], set()).add(r["market"])
    return out


def td_chances(board: dict) -> dict:
    """``{team: {player: chance}}``: the touchdown model's anytime chance for each quoted scorer."""
    out: dict = {}
    for r in (board or {}).get("td_field") or []:
        if not isinstance(r, dict):
            continue
        try:
            p = float(r.get("model_prob"))
        except (TypeError, ValueError):
            continue
        if 0 < p < 1 and not _status_in(r.get("injury_status"), OUT_WORDS):
            out.setdefault(r.get("team"), {}).setdefault(r.get("player"), p)
    return out


def faces(board: dict) -> dict:
    """``{player: headshot url}`` from every row that carries one."""
    out = {}
    for key in ("recommendations", "td_field", "most_likely"):
        for r in (board or {}).get(key) or []:
            if isinstance(r, dict) and r.get("player") and r.get("headshot"):
                out.setdefault(r["player"], r["headshot"])
    return out


#: A defender's lines, as the box stores them (engine/ingest NFL_DEFENSE_MARKETS, and tackles with assists, the
#: market the board prices), and the short name each is read under.
DEF_MARKETS = {"tackles_ast": "tk", "tackles_solo": "solo", "def_sacks": "sk", "def_int": "int", "def_pd": "pd",
               "def_tfl": "tfl", "def_qb_hits": "qbh", "def_ff": "ff"}
#: A defender's rates read over his team's newest games (a game he missed counts as a game with nothing).
DEF_GAMES = 8
#: A receiver's catch rate and yards a catch by position, his own shrunk toward them (the 2025-26 charted
#: targets: wide receivers 0.619 and 12.8, tight ends 0.714 and 10.2, backs 0.779 and 7.4).
POS_RATES = {"WR": (0.619, 12.8), "TE": (0.714, 10.2), "RB": (0.779, 7.4), "FB": (0.779, 7.4)}
#: College's, off the 2025 play file's 85,379 named targets and the season's rosters (cfbfastR): wide receivers 0.639
#: and 12.7, tight ends 0.721 and 10.6, backs 0.756 and 8.0.
CFB_POS_RATES = {"WR": (0.639, 12.7), "TE": (0.721, 10.6), "RB": (0.756, 8.0), "FB": (0.756, 8.0)}
#: The most defenders a team takes the field with in the Sim Game's box score.
DEF_MAX = 24


def defenders(conn, teams, seasons) -> dict:
    """``{team: {player: {"tk", "solo", "sk", "int", "pd", "tfl", "qbh", "ff": a game's, "recent": bool}}}``.

    Each team's defenders as its newest DEF_GAMES games had them: the Sim Game credits its tackles, sacks,
    interceptions and passes defended to them in these proportions (engine/simgame.credit_defense).
    ``recent``: he played in one of the team's newest ABSENT_GAMES."""
    teams = sorted(set(teams))
    if not teams:
        return {}
    q = ("SELECT team, player, market, value, season, period FROM player_game_logs WHERE sport='nfl'"
         " AND market IN (%s) AND season IN (%s) AND team IN (%s)" % (
             ",".join("?" * len(DEF_MARKETS)), ",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    rows: dict = {}
    for team, player, market, value, season, period in conn.execute(q, [*DEF_MARKETS, *seasons, *teams]):
        try:
            k = (int(season), int(period))
        except (TypeError, ValueError):
            continue
        rows.setdefault(team, []).append((k, player, DEF_MARKETS[market], float(value or 0.0)))
    out = {}
    for t, rs in rows.items():
        keys = sorted({k for k, *_ in rs})
        window, newest = set(keys[-DEF_GAMES:]), set(keys[-ABSENT_GAMES:])
        n = max(1, len(window))
        per: dict = {}
        for k, player, short, v in rs:
            if k not in window:
                continue
            d = per.setdefault(player, {m: 0.0 for m in DEF_MARKETS.values()} | {"recent": False})
            d[short] += v
            if k in newest:
                d["recent"] = True
        out[t] = {p: {m: (round(v / n, 4) if m != "recent" else v) for m, v in d.items()} for p, d in per.items()}
    return out


#: COLLEGE'S LOGS (2026-12-02): a college game is filed under its day ("2026-11-29"), not a week, so the day is read
#: as a number (20261129) for the profile's order; its receivers' targets are the route chart's (the play file names
#: every target from 2025 on, engine/targets.CfbTargets), and where a game has none on file, his catches over the
#: league's catch rate a named target (CFB_CATCH, the 2025 play file's 0.671; 0.609 a throw, a throw naming nobody
#: counted).
CFB_CATCH = 0.671


def _cfb_rows(conn, teams, seasons) -> list:
    """College's (season, day as a number, team, player, market, value) rows, as playsim.load_rows reads the NFL's,
    targets from the route chart beside them."""
    from . import playsim
    marks_s, marks_t = ",".join("?" * len(seasons)), ",".join("?" * len(teams))
    markets = (*playsim.MARKETS, playsim.CARRIES)
    q = ("SELECT season, period, team, player, market, value FROM player_game_logs WHERE sport='cfb' AND market IN (%s)"
         " AND season IN (%s) AND team IN (%s)" % (",".join("?" * len(markets)), marks_s, marks_t))
    out, seen = [], set()
    for season, period, team, player, market, value in conn.execute(q, [*markets, *seasons, *teams]):
        day = _day_num(period)
        if day is None or value is None:
            continue
        out.append((int(season), day, team, player, market, value))
        if market == "receptions":
            seen.add((day, team, player))
    try:
        rows = conn.execute("SELECT season, period, team, player, COUNT(*) FROM targets WHERE sport='cfb' AND season IN"
                            " (%s) AND team IN (%s) GROUP BY season, period, team, player" % (marks_s, marks_t),
                            [*seasons, *teams]).fetchall()
    except Exception:                                         # noqa: BLE001 — a store without the route chart
        rows = []
    charted = set()
    for season, period, team, player, n in rows:
        day = _day_num(period)
        if day is not None:
            out.append((int(season), day, team, player, "targets", float(n)))
            charted.add((day, team, player))
    # a game the chart does not hold: his catches over the league's catch rate
    for season, day, team, player, market, value in list(out):
        if market == "receptions" and float(value or 0) > 0 and (day, team, player) not in charted:
            out.append((season, day, team, player, "targets", round(float(value) / CFB_CATCH, 2)))
    return out


def _day_num(period):
    try:
        return int(str(period or "")[:10].replace("-", ""))
    except ValueError:
        return None


def team_logs(conn, teams, seasons, league: str = "nfl") -> dict:
    """``{team: {"games": playsim team games, "positions": {player: pos}, "kicker": name, "kick_rate": p,
    "kickers": [(name, rate), ...], "defenders": defenders()}}``. College's (``league="cfb"``) are read off its days,
    with no defenders (its logs keep none). ``kickers``: the newest first (``kicker``, whoever kicked last), then any
    other man who kicked in the games the club's profile reads (playsim.LOOKBACK), the one to turn to when the first
    is ruled out (`team_inputs`); a man who last kicked for it before those is nobody's stand-in."""
    from . import playsim
    teams = sorted(set(teams))
    cfb = league_of(league) == "cfb"
    rows = _cfb_rows(conn, teams, seasons) if cfb else playsim.load_rows(conn, "nfl", seasons, teams)
    tg = playsim.team_games(rows)
    q = ("SELECT team, player, position, season, period FROM player_game_logs WHERE sport=? AND season IN (%s)"
         " AND team IN (%s)" % (",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    pos: dict = {}
    for team, player, position, season, period in conn.execute(q, [league_of(league), *seasons, *teams]):
        if position:
            try:
                k = (int(season), _day_num(period) if cfb else int(period))
            except (TypeError, ValueError):
                continue
            if k[1] is None:
                continue
            cur = pos.setdefault(team, {}).get(player)
            if cur is None or k >= cur[0]:
                pos[team][player] = (k, position)
    last = ("MAX(season * 100000000 + CAST(REPLACE(SUBSTR(period, 1, 10), '-', '') AS INTEGER))" if cfb
            else "MAX(season * 100 + CAST(period AS INTEGER))")
    q = ("SELECT team, player, market, SUM(value), %s FROM player_game_logs"
         " WHERE sport=? AND market IN ('fg_att', 'fg_made') AND season IN (%s) AND team IN (%s)"
         " GROUP BY team, player, market" % (last, ",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    kick: dict = {}
    for team, player, market, total, last_ in conn.execute(q, [league_of(league), *seasons, *teams]):
        k = kick.setdefault(team, {}).setdefault(player, {"fg_att": 0.0, "fg_made": 0.0, "last": 0})
        k[market] = float(total or 0)
        k["last"] = max(k["last"], int(last_ or 0))
    defs = {} if cfb else defenders(conn, teams, seasons)
    league_rate = 0.767 if cfb else 0.845
    out = {}
    for t in teams:
        kk, games = kick.get(t) or {}, tg.get(t) or []
        first = games[-playsim.LOOKBACK:][0] if games else (0, 0)
        since = first[0] * (100000000 if cfb else 100) + first[1]
        kickers = []
        for p in sorted(kk, key=lambda p: (kk[p]["last"], kk[p]["fg_att"]), reverse=True):
            if kickers and kk[p]["last"] < since:
                break
            # his rate, shrunk to the league's over twenty kicks (college's 0.767, the 2025 play file's)
            kickers.append((p, (kk[p]["fg_made"] + league_rate * 20) / (kk[p]["fg_att"] + 20) if kk[p]["fg_att"]
                            else None))
        kicker, rate = kickers[0] if kickers else (None, None)
        out[t] = {"games": games, "positions": {p: v[1] for p, v in (pos.get(t) or {}).items()},
                  "kicker": kicker, "kick_rate": rate, "kickers": kickers, "defenders": defs.get(t) or {}}
    return out


def _recent_players(games: list, n: int) -> set:
    seen = set()
    for _s, _w, g in games[-n:]:
        seen |= set(g)
    return seen


def team_inputs(code: str, logs: dict, proj: dict, out: set, qb_changes: list | None = None,
                league: str = "nfl", starter: str | None = None, books: dict | None = None) -> dict | None:
    """One team's profile for the game, with the players who are not in it taken off. ``starter``: the passer the
    board expects (college's ``qb_read``) when it prices none. ``books``: the team's men a book prices (`booked`),
    college's; None, and every projected man is taken for one.

    THE BOOK'S MAN, NOT EVERY MAN WE HAVE A ROW FOR (22 December 2026). College's sims gave its passers 13.2 throws a
    line against 25.1 real (47 lines, the heartbeat of 21 December). Its board rows every passer with four games on
    file, hurt, benched or beaten out, at a proxy line, and the one with the most throws a game was seated here as
    the man "the board prices", so the starter it had named (``qb_read``) was never asked for. Replayed on the last
    twenty December games with the board's own rows: the man who threw most started for 21 of 40 sides, 14.2 throws a
    line against 26.4; read this way, 35 of 40 and 19.5 against 25.9 (nearer, still short). WHAT IS LEFT IS THE SEAT, NOT
    THE THROWS (29 December 2026): 70 games from 14 November on, played from the logs before each with the man who
    really started seated, gave him 27.9 throws against 27.3 real and his side 30.0 against 29.4 (140 sides). The same rows kept
    receivers and backs in the game who had stopped playing (`_in_the_game`). Switched by CFB_BOOKED_ONLY."""
    from . import playsim
    games, out = logs.get("games") or [], out_at(out, code)
    prof = playsim.profile(games)
    if not prof:
        return None
    priced = set(proj or {}) if books is None else set(books)
    recent = _recent_players(games, ABSENT_GAMES)

    def playing(name: str) -> bool:
        if _norm(name) in out:
            return False
        return name in priced or name in recent

    # the quarterback: the one the board prices passing for, else the depth chart's replacement; never a man ruled out
    pos_of = logs.get("positions") or {}
    qb = prof["qb"]
    if books is None:
        passers = sorted(((v.get("pass_att") or v.get("pass_yds") or 0.0, p) for p, v in (proj or {}).items()
                          if (v.get("pass_att") or v.get("pass_yds")) and _norm(p) not in out), reverse=True)
    else:
        # the men a book prices to throw, in throws (his yards over YDS_A_THROW where he has no attempts row), and
        # one ruled out or pulled gives way to the next
        passers = sorted(((v.get("pass_att") or v.get("pass_yds") / YDS_A_THROW, p) for p, v in (proj or {}).items()
                          if (v.get("pass_att") or v.get("pass_yds")) and _norm(p) not in out
                          and books.get(p, set()).intersection(PASS_ROWS)), reverse=True)
    if passers:
        qb = passers[0][1]
    elif starter and _norm(starter) not in out:
        qb = starter
    else:
        for c in qb_changes or []:
            if isinstance(c, dict) and c.get("team") == code and c.get("replacement") and c.get("starter") == qb:
                qb = c["replacement"]
                break
        if _norm(qb) in out:
            # HE IS OUT AND NOBODY NAMES WHO STARTS (29 December 2026): whoever threw most in his club's newest game
            # with a passer who is not out, back over the games the profile reads. The newest game alone was read
            # before, so a starter who had thrown every pass of it was seated though the report had him out, and so
            # was a relief man who was out himself. With nobody, the engine seats a passer with no name (its
            # "<CLUB> QB", at the league's rates): the page never shows a man the report rules out.
            qb = None
            for _s, _w, g in reversed(games[-playsim.LOOKBACK:]):
                threw = [(st["pass_att"], p) for p, st in g.items() if st.get("pass_att") and _norm(p) not in out
                         and (pos_of.get(p) or "QB") == "QB"]
                if threw:
                    qb = max(threw)[1]
                    break
    # A RECEIVER'S RATES AGAINST HIS OWN POSITION'S. The profile shrinks every man's catch rate and yards a catch
    # toward one league-wide prior (0.64, 11.0), which lifted a back's (the league's backs: 0.78 and 7.4 a catch)
    # by near two yards a catch: the record's backtest had backs 5.8 receiving yards a game over. Each is shrunk
    # toward his own position's instead (the 2025-26 charted targets), with the profile's weights.
    raw: dict = {}
    for _s, _w, g in games[-playsim.LOOKBACK:]:
        for p, st in g.items():
            if st.get("targets"):
                r = raw.setdefault(p, [0.0, 0.0, 0.0])
                r[0] += st["targets"]
                r[1] += st.get("receptions", 0.0)
                r[2] += st.get("rec_yds", 0.0)
    receivers = {}
    for p, v in prof["receivers"].items():
        if not playing(p):
            continue
        v = dict(v)
        if p in raw:
            t, c, y = raw[p]
            rates = CFB_POS_RATES if league_of(league) == "cfb" else POS_RATES
            cp, yp = rates.get(pos_of.get(p) or "WR", rates["WR"])
            v["catch"] = (c + cp * playsim.CATCH_PRIOR[1]) / (t + playsim.CATCH_PRIOR[1])
            v["ypc"] = (y + yp * playsim.YPC_PRIOR[1]) / (c + playsim.YPC_PRIOR[1])
        receivers[p] = v
    rushers = {p: dict(v) for p, v in prof["rushers"].items() if playing(p) or p == qb}
    if qb not in rushers and qb in prof["rushers"]:
        rushers[qb] = dict(prof["rushers"][qb])
    # THE PASSER'S OWN CARRIES A GAME. The profile's shares are each man's in the games he played, scaled down
    # together when they sum past one (a backfield that changed hands), which took the passer's down with his
    # backs': Mahomes read 1.5 carries a game where he had 2.8, Allen 5.4 where he had 7.3. His share is his
    # carries over his team's in the games he threw in, and the others share what is left.
    mine = [(sum(st.get("rush_att", 0.0) for st in g.values()), g[qb].get("rush_att", 0.0))
            for _s, _w, g in games[-playsim.LOOKBACK:] if g.get(qb, {}).get("pass_att")]
    team_c = sum(t for t, _m in mine)
    if team_c and qb in rushers:
        share = min(0.6, sum(m for _t, m in mine) / team_c)
        rest = sum(v["share"] for p, v in rushers.items() if p != qb)
        if rest > 1.0 - share:
            for p, v in rushers.items():
                if p != qb:
                    v["share"] *= (1.0 - share) / rest
        rushers[qb]["share"] = share
    # the defence: who played lately and is not out, its busiest tacklers first
    dfs = sorted(((p, v) for p, v in (logs.get("defenders") or {}).items() if v.get("recent") and _norm(p) not in out),
                 key=lambda pv: -pv[1].get("tk", 0.0))[:DEF_MAX]
    # THE SECOND PASSER (engine/simgame QB_EXIT, 2026-12-03): the one who threw the club's other passes in its recent
    # games, a passer by his position where the logs say it, who is not out; none, and the game seats a stand-in
    thrown: dict = {}
    for _s, _w, g in games[-playsim.LOOKBACK:]:
        for p, st in g.items():
            if p != qb and st.get("pass_att") and (pos_of.get(p) or "QB") == "QB" and _norm(p) not in out:
                thrown[p] = thrown.get(p, 0.0) + float(st["pass_att"])
    qb2 = max(thrown, key=lambda p: (thrown[p], p)) if thrown else None
    # the kicker: the newest of his club's who is not out (`team_logs`), else a man with no name (the engine's
    # "<CLUB> kicker", at the league's rate)
    kicker, rate = next((k for k in kickers_of(logs) if _norm(k[0]) not in out), (None, None))
    doc = {"qb": qb, "qb2": qb2, "pass_att": prof["pass_att"], "rush_att": prof["rush_att"],
           "receivers": receivers, "rushers": rushers, "positions": logs.get("positions") or {},
           "kicker": kicker, "kick_rate": rate,
           "defenders": {p: {m: v[m] for m in DEF_MARKETS.values()} for p, v in dfs}}
    if league_of(league) == "cfb":
        # its pace: the league's snaps a team-game over its own (a college box's carries hold its sacks)
        from . import simgame
        snaps = float(prof["pass_att"]) + float(prof["rush_att"])
        if snaps > 20:
            doc["tempo"] = round(simgame.SNAPS["cfb"] / snaps, 3)
    return doc


def _in_the_game(proj: dict, team: dict, books: dict, games: list) -> dict:
    """College's projections without the men our own rows alone would put in the game: the engine seats every man it is
    handed a projection for (engine/simgame.Match), so one no book prices who missed his team's last ABSENT_GAMES
    games came back at a full share, and a benched passer came back as a runner. A passer who does not start keeps
    only what a book prices. On the same twenty games a receiver's line went from 2.09 simulated catches to 2.29
    (3.25 real), where the right passer alone had left it under the old read's 2.17."""
    recent = _recent_players(games, ABSENT_GAMES)
    pos = team.get("positions") or {}
    threw = {p for _s, _w, g in games for p, st in g.items() if st.get("pass_att")}
    keep = {}
    for p, v in proj.items():
        if p == team.get("qb"):
            keep[p] = v
        elif pos.get(p) == "QB" or v.get("pass_att") or v.get("pass_yds") or (p in threw and not pos.get(p)):
            mine = {m: x for m, x in v.items() if m in books.get(p, ())}
            if mine:
                keep[p] = mine
        elif p in books or p in recent:
            keep[p] = v
    return keep


def game_inputs(game: dict, logs: dict, proj: dict, tds: dict, out: set, board: dict | None = None,
                routes: dict | None = None, league: str = "nfl", starters: dict | None = None) -> dict | None:
    """The inputs engine/simgame.run plays one game from, or None when a team has no profile. ``routes``: the
    slate's route chart data (engine/simroutes.read), the game's part of it kept beside the teams. College's
    (``league="cfb"``): the players its board pulled from the game are out too, its expected passers start, and
    the game is played by college's rules. ``starters``: {team: passer} the board prices none for, who starts
    (the if-he-sits version's backup, `sits_inputs`)."""
    cfb = league_of(league) == "cfb"
    if cfb and game.get("pulled"):
        out = set(out) | {_norm(n) for n in game["pulled"]}
    changes = (game.get("qb_changes") or []) if cfb else (board or {}).get("qb_changes")
    books = booked(board) if cfb and board and CFB_BOOKED_ONLY else None
    teams = {}
    for code in (game["home"], game["away"]):
        t = team_inputs(code, logs.get(code) or {}, proj.get(code) or {}, out, changes, league,
                        (starters or {}).get(code) or ((game.get("starters") or {}).get(code) if cfb else None),
                        **({} if books is None else {"books": books.get(code) or {}}))
        if t is None:
            return None
        teams[code] = t
    gone = {c: out_at(out, c) for c in teams}
    keep_proj = {c: {p: v for p, v in (proj.get(c) or {}).items() if _norm(p) not in gone[c]} for c in teams}
    if books is not None:
        keep_proj = {c: _in_the_game(keep_proj[c], teams[c], books.get(c) or {}, (logs.get(c) or {}).get("games") or [])
                     for c in teams}
    keep_td = {c: {p: v for p, v in (tds.get(c) or {}).items() if _norm(p) not in gone[c]} for c in teams}
    doc = {"home": game["home"], "away": game["away"], "spread": game["spread"], "total": game["total"],
           "teams": teams, "proj": keep_proj, "td": keep_td}
    if game.get("weather"):
        doc["weather"] = dict(game["weather"])
    if cfb:
        doc["league"] = "cfb"
    if routes:
        from . import simroutes
        names = {c: set(teams[c].get("receivers") or {}) | set(keep_proj.get(c) or {}) | {teams[c].get("qb")}
                 for c in teams}
        part = simroutes.for_game(routes, game["home"], game["away"], names)
        if part:
            doc["routes"] = part
    # who's guarding who: each defense's corners (the game report's), the slate's corners beside them
    cov = {t: v for t, v in (game.get("coverage") or {}).items() if t in teams and v}
    if cov:
        doc["coverage"] = cov
        doc["cb_base"] = game.get("cb_base")
    return doc


# ---- IF HE SITS (2026-12-02) ----------------------------------------------------------------------------------------
#: WHAT THE LINE DOES WHEN A TEAM'S USUAL QUARTERBACK SITS. Measured on nflverse's closing lines and starting
#: quarterbacks, the 2016-2025 regular seasons (tools/qb_sits_study.py): a team's implied points (the total and the
#: spread), less its opponent's defence and the home field, against its own last four games with its usual starter.
#: Behind a backup the board calls a downgrade (engine/qbfit.tier_of: his yards an attempt under 90% of the
#: starter's, or under 50 attempts), the first start took 3.03 ± 0.19 points off his team's (250 games; between 1.9
#: and 3.8 in each of the ten seasons; the control, the usual starter starting again: +0.11 ± 0.03); the opponent's
#: moved +0.23 ± 0.16 (control −0.06: left alone), and those teams then scored 0.53 ± 0.56 points under their line
#: (the move was the right size). Behind a backup as good as the starter: +0.23 ± 0.25 (140 games), no move.
SITS_POINTS = {"downgrade": -3.0, "similar": 0.0}
#: The file an if-he-sits version is kept in: its own prefix, so the list, the sweep of played games and the record
#: never take it for a game of its own (kept_files).
SITS_PREFIX = "nfl_simsits_"


def sits_file_name(game: dict, team: str) -> str:
    """``nfl_simsits_<date>_<away>_<home>_<team>.json``: the game played as if ``team``'s starter sits."""
    base = file_name(game, "nfl")[len(prefix("nfl")):-len(".json")]
    code = re.sub(r"[^A-Za-z0-9]", "", str(team or ""))[:6].upper()
    return f"{SITS_PREFIX}{base}_{code}.json"


def sits_kept(full_dir) -> list:
    return sorted(Path(full_dir).glob(SITS_PREFIX + "*.json")) if Path(full_dir).is_dir() else []


def sits_line(game: dict, team: str, move: float) -> tuple[float, float]:
    """(spread, total) with ``team``'s implied points moved by ``move``, the other side's held (the measured
    move: SITS_POINTS). The spread is the home line, as the board stores it."""
    from .simgame import implied_points
    home, away = implied_points(float(game["spread"]), float(game["total"]))
    if team == game.get("home"):
        home += move
    else:
        away += move
    return round(away - home, 2), round(home + away, 2)


def _scaled_td(p: float, ratio: float) -> float:
    """An anytime touchdown chance with its team's scoring scaled by ``ratio`` (a Poisson count's rate)."""
    p = min(max(float(p), 0.0), 0.999)
    return round(1.0 - (1.0 - p) ** max(ratio, 0.0), 4)


def sits_inputs(game: dict, scen: dict, logs: dict, proj: dict, tds: dict, out: set, board: dict | None = None,
                routes: dict | None = None):
    """``(inputs, meta)`` for the game played as if ``scen``'s starter sits (engine/qbscenario: a starter listed
    questionable or a game-time decision), or None when it cannot be (no backup, a tier the line move was not
    measured for, a team without a profile). The board's own if-he-sits change, played: the backup starts and the
    starter is out; each receiver's catches and yards move by the board's measured effect behind a downgrade
    (engine/qbchange.EFFECT) and the backup's own lean between his targets (engine/qblean); the team's implied
    points move by SITS_POINTS, its touchdown chances with them, and the other side's line holds."""
    from types import SimpleNamespace
    from . import qbchange, qblean
    team, starter, repl = scen.get("team"), scen.get("starter"), scen.get("replacement")
    tier = scen.get("tier")
    if not team or not starter or not repl or tier not in SITS_POINTS or team not in (game.get("home"),
                                                                                        game.get("away")):
        return None
    move = SITS_POINTS[tier]
    spread, total = sits_line(game, team, move)
    from .simgame import implied_points
    was = implied_points(float(game["spread"]), float(game["total"]))
    now = implied_points(spread, total)
    side = 0 if team == game.get("home") else 1
    ratio = now[side] / was[side] if was[side] > 0 else 1.0
    gone = _norm(starter)
    pos = (logs.get(team) or {}).get("positions") or {}
    ch = {"tier": tier, "lean": scen.get("lean")} if scen.get("lean") else {"tier": tier}
    mine = {}
    for p, v in (proj.get(team) or {}).items():
        if _norm(p) == gone:
            continue
        v = dict(v)
        for m in ("receptions", "rec_yds"):
            if v.get(m):
                prop = SimpleNamespace(market=m, position=pos.get(p) or "", player=p)
                v[m] = round(float(v[m]) * qbchange.EFFECT.get((m, prop.position, tier), 1.0)
                             * qblean.multiplier(ch, prop), 3)
        mine[p] = v
    proj2 = dict(proj, **{team: mine})
    tds2 = dict(tds, **{team: {p: _scaled_td(v, ratio) for p, v in (tds.get(team) or {}).items()
                               if _norm(p) != gone}})
    game2 = dict(game, spread=spread, total=total)
    inputs = game_inputs(game2, logs, proj2, tds2, set(out) | {gone}, board, routes, "nfl", starters={team: repl})
    if inputs is None or (inputs.get("teams") or {}).get(team, {}).get("qb") != repl:
        return None
    meta = {"team": team, "starter": starter, "replacement": repl, "status": scen.get("status"), "tier": tier,
            "headline": scen.get("headline"), "points": move, "spread": spread, "total": total,
            "was": {"spread": game["spread"], "total": game["total"]}}
    if scen.get("news"):
        # said beside the version, never in what it is played from (a new blurb is no reason to play it again)
        meta["news"] = scen["news"]
    return inputs, meta


#: The most picks a game's file counts.
MAX_PROPS = 30


def game_props(board: dict, game: dict) -> list:
    """The board's picks on one game, for the simulation to count: every Most Likely row and every
    staked Edge pick whose team plays in it, once each (player, market, side, line)."""
    teams = {game.get("home"), game.get("away")}
    out, seen = [], set()
    for key, kind in (("most_likely", "likely"), ("recommendations", "edge")):
        for r in (board or {}).get(key) or []:
            if not isinstance(r, dict) or r.get("team") not in teams:
                continue
            if kind == "edge" and not r.get("recommended"):
                continue
            k = (r.get("player"), r.get("market"), str(r.get("side") or "").lower(), r.get("line"))
            if k in seen:
                continue
            seen.add(k)
            out.append({"player": r.get("player"), "team": r.get("team"), "market": r.get("market"),
                        "side": r.get("side"), "line": r.get("line"), "hit_prob": r.get("hit_prob"),
                        "odds": r.get("odds"), "kind": kind})
            if len(out) >= MAX_PROPS:
                return out
    return out


#: The most priced props a game's parlay builder carries: each is a bit a game played (1,250 bytes in 10,000 games).
MAX_LEGS = 120


def game_legs(board: dict, game: dict, scorers: bool = True) -> list:
    """Every priced prop on one game, for the Sim Game page's parlay builder (simgame.leg_bits): each board row whose
    team plays in it (the priced props, then, with ``scorers``, football's anytime touchdowns), once each (player,
    market, line), as ``{player, team, market, line}``; the side is the reader's to pick. A player listed out or
    doubtful is left off, as the projections leave him."""
    teams = {game.get("home"), game.get("away")}
    rows = [(r, r.get("market"), r.get("line")) for r in (board or {}).get("recommendations") or []
            if isinstance(r, dict)]
    if scorers:
        rows += [(r, "anytime_td", 0.5) for r in (board or {}).get("td_field") or [] if isinstance(r, dict)]
    out, seen = [], set()
    for r, market, line in rows:
        if r.get("team") not in teams or not market or not r.get("player"):
            continue
        if _status_in(r.get("injury_status"), OUT_WORDS):
            continue
        try:
            line = float(line)
        except (TypeError, ValueError):
            continue
        k = (r["player"], market, line)
        if k in seen:
            continue
        seen.add(k)
        out.append({"player": r["player"], "team": r.get("team"), "market": market, "line": line})
        if len(out) >= MAX_LEGS:
            break
    return out


#: The build's last pass, counted (no picks, no names): the heartbeat publishes it as "simgame"
#: (launch._simgame_public), so whether the box is playing the week's games reads off the public beat.
STATE = Path(__file__).resolve().parent.parent / "data" / "cache" / "simgame.json"


def state_path(league: str = "nfl") -> Path:
    """The pass's counts, a league each (the NFL's STATE; the other leagues' beside it)."""
    lg = league_of(league)
    return STATE if lg == "nfl" else STATE.with_name(f"simgame_{lg}.json")
STATE_KEYS = ("at", "result", "played", "kept", "under_way", "left", "missing", "removed", "seconds", "files",
              "parlays", "graded", "record", "graded_at",
              # where a pass's time went (2026-12-02: the NHL's first pass took 167.6 s for one game): the seconds
              # read before the first game (the board, the history, every game's inputs) and a game's own, on average
              "read_s", "game_s",
              # the sim lane's own (2026-12-02): when the soonest game it left for later starts (UTC, start_utc), so the
              # lane plays that league next; of the games it played, how many had no file and how many were played
              # again from moved inputs; and the pass's own CPU seconds beside its seconds on the clock (on the box a
              # pass niced below the builds gets what they leave)
              "next", "new", "moved", "cpu_s",
              # what the record taught the sims (engine/simfit.note, 2026-12-02): the graded games and lines the
              # league's fit read and each stat whose range width moved off 1 — numbers only
              "learned",
              # the NFL's if-he-sits versions (2026-12-02, sits_inputs): played this pass, left for the next, and on
              # file for a starter still unsure
              "sits", "sits_left", "sits_files",
              # the record's headline scores (engine/simrecord.scores): the sims' Brier beside ours on the same graded
              # picks, posted parlays and linked pairs — numbers only
              "score",
              # who the sims run off his own nights and the positions whose stats lean (engine/simrecord.off_counts,
              # 14 December 2026) — numbers only
              "off",
              # what the pass held and why it played what it did (simgame_build.order, 2026-12-02): the games whose
              # inputs had only drifted, kept as they stand, and the games played by reason ({"new": 2, "drift": 1})
              "held", "why",
              # the read's own parts in seconds (2026-12-02: college basketball's read was 150 s of a 563 s pass): the
              # board's file, the history (logs, shots, each player's rates) and every game's inputs and key; and the
              # budget the pass had (launch._sim_budget)
              "read_parts", "budget",
              # A MAN RULED OUT SINCE HIS GAME WAS PLAYED (2026-12-02, Puka Nacua in a Rams sim after his surgery): the
              # games the pass found playing one (played again before any other change), how many of them its budget
              # left for later (the league then never sits a round out: launch._sim_out_pending), and how many such
              # men the inputs still play (a reader's miss; their names stay in the pass's own state file) — counts
              "outs", "out_left", "out_kept_n",
              # basketball's defence by zone (engine/courtfit, 2026-12-02): which readings the pass's games played
              # under ("make+mix", "make", "mix", "no": measured and neither holds, "unmeasured") — words only
              "zones",
              # how far basketball's finals land from their closing lines (engine/simclose, 2026-12-07): the margin's
              # and the total's spread, tails and counts, the number the sims' scores answer to — no picks
              "closes")


def players_path(league: str = "nfl") -> Path:
    """Every player each of the league's current files plays, by normalised name (simgame_build writes it after each
    pass, beside the pass's state; launch._sim_out_pending reads it against the injury report): never published."""
    return state_path(league).with_name(f"simplayers_{league_of(league)}.json")


def start_utc(g: dict) -> str:
    """When a game starts, in UTC ("2026-12-07T18:00Z"), however its board wrote it: an ISO time (the NHL's, the
    NBA's, college basketball's, the UFC card's) or a clock time on its date in Eastern time (the NFL's and college
    football's "13:00"). "" when it cannot be read."""
    kick, day = str(g.get("kickoff") or ""), str(g.get("date") or "")
    try:
        if "T" in kick:
            t = dt.datetime.fromisoformat(kick.replace("Z", "+00:00"))
            t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
        else:
            hh, mm = kick.split(":")[:2]
            local = dt.datetime.fromisoformat(day).replace(hour=int(hh), minute=int(mm))
            try:
                from zoneinfo import ZoneInfo
                t = local.replace(tzinfo=ZoneInfo("America/New_York"))
            except Exception:                                 # noqa: BLE001 — no zone data: Eastern standard time
                t = local.replace(tzinfo=dt.timezone(dt.timedelta(hours=-5)))
        return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    except (ValueError, TypeError):
        return ""


#: A game's posted tickets as the board keeps them (engine/gameparlays LOCK_KINDS): its three-leg and
#: two-leg parlays and its touchdown pairs.
PARLAY_KINDS = ("threes", "twos", "scorers")


def game_parlays(board: dict, game: dict) -> list:
    """The game's posted parlays, for the simulation to count: each ticket the board posts on it
    (engine/gameparlays), its legs as posted and the board's own chance for it. Nothing before they
    post: a game's lists are held off the board until its POST_LEAD (gameparlays.hold_until_post) and
    never change after (the lock, step ABB), so a game is played again once, when they post."""
    gp = (board or {}).get("game_parlays")
    games = gp.get("games") if isinstance(gp, dict) else None
    out = []
    for x in games or []:
        if not isinstance(x, dict) or x.get("home") != game.get("home") or x.get("away") != game.get("away"):
            continue
        if x.get("date") and game.get("date") and str(x["date"])[:10] != str(game["date"])[:10]:
            continue
        for kind in PARLAY_KINDS:
            for i, t in enumerate(x.get(kind) or []):
                legs = [l for l in (t.get("legs") or []) if isinstance(l, dict)] if isinstance(t, dict) else []
                if len(legs) < 2 or (kind == "scorers" and len(legs) == 3):
                    continue                 # its three-leg touchdown parlays (gameparlays.TD3_TOTAL) are not counted
                out.append({"kind": kind, "n": i + 1, "joint": t.get("joint"),
                            "legs": [{k: l.get(k) for k in ("player", "team", "market", "side", "line", "p")
                                      if l.get(k) is not None} for l in legs]})
        break
    return out


def parlays_key(tickets) -> str:
    """The posted tickets' mark on a game's key: "" with none, so a game whose parlays have not posted
    keeps the key it had."""
    if not tickets:
        return ""
    blob = json.dumps([[t.get("kind"), t.get("n"), [[l.get("player"), l.get("market"), str(l.get("side") or "").lower(),
                                                     l.get("line")] for l in t.get("legs") or []]] for t in tickets],
                      sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


def kept_files(full_dir, league: str = "nfl") -> list:
    return sorted(Path(full_dir).glob(prefix(league) + "*.json")) if Path(full_dir).is_dir() else []


# ---- one simulator on every page ------------------------------------------------------------------------------------

#: ONE SIMULATOR ON EVERY PAGE (7 December 2026; Ethan: "it seems like the sims is misconstruing informations and we are
#: not showing the same info"). A football game's report and its page's replay panel quoted the drive simulator
#: (engine/drivesim: the posted lines alone, 4,000 games, "drive by drive") while the Sim Games page shows the
#: play-by-play sims' own 10,000 games, so one game carried two "our simulation" chances to win, cover and go over.
#: The board now quotes the game's kept Sim Games file wherever it says what our simulation found (`report_sim`, in the
#: drive simulator's shape the report and the page already read), and says nothing of a simulation for a game the
#: Sim Games have not played yet. The drive simulator still keeps its own journal for its reconciliation.
REPORT_SIM_BUCKETS = ((15, None), (8, 14), (1, 7), (-7, -1), (-14, -8), (None, -15))


#: Football's sims keep a game's home margin as 61 counts, -30 to 30 (engine/simgame.payload); the football report's
#: scripts and one-score and blowout shares read them. The other leagues' sims are quoted by their headline numbers.
FOOTBALL = ("nfl", "cfb")


#: THE SIMS' OWN SCORERS (7 December 2026): a hockey game's sims count every priced skater's goal as the games went
#: (the builder's legs, simgame.leg_bits), so its report can say how often each scored in them beside our chance and
#: the price's. The likeliest SCORER_SHARES are kept.
SCORER_SHARES = 24


def scorer_shares(doc: dict | None, trials: int) -> dict:
    """{player: the share of the games played in which he scored} off a kept hockey file's ``legs`` (his anytime goal,
    or his goals over 0.5), the likeliest SCORER_SHARES. {} for a file without them."""
    out: dict = {}
    if not isinstance(doc, dict) or trials <= 0:
        return out
    for row in doc.get("legs") or []:
        try:
            player, market, line, over = row[0], row[2], row[3], row[4]
            if market not in ("anytime_goal", "goals") or not player:
                continue
            if abs(float(0.5 if line is None else line) - 0.5) > 1e-9:
                continue
            hits = bin(int.from_bytes(base64.b64decode(over), "little")).count("1") if over else 0
        except (TypeError, ValueError, IndexError):
            continue
        out.setdefault(str(player), round(hits / trials, 4))
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))[:SCORER_SHARES])


#: The football sims' own touchdown scorers kept for a report (both teams): its touchdown board shows ten.
FOOTBALL_SCORER_SHARES = 40


def football_scorer_shares(doc: dict | None) -> dict:
    """{player: the share of the games played in which he scored a touchdown, running or catching} off a kept
    football file's ``players`` (simgame.summary: each one's ``td``; a passer's throws are not his touchdowns, as a
    book's anytime touchdown counts them), the likeliest FOOTBALL_SCORER_SHARES. {} for a file without them."""
    out: dict = {}
    if not isinstance(doc, dict):
        return out
    for row in doc.get("players") or []:
        if not isinstance(row, dict) or not row.get("name"):
            continue
        try:
            v = float(row.get("td"))
        except (TypeError, ValueError):
            continue
        if 0.0 <= v <= 1.0:
            out.setdefault(str(row["name"]), round(v, 4))
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0]))[:FOOTBALL_SCORER_SHARES])


#: The basketball sims' own double-doubles kept for a report (both teams): its double-double board shows ten.
DOUBLE_SHARES = 24


def double_shares(doc: dict | None) -> dict:
    """{player: {"double_double": share, "triple_double": share}} off a kept NBA file's ``players`` (simcourt: each
    one's ``dd`` and ``td``, the share of the games played in which he got there), the likeliest DOUBLE_SHARES by
    double-double. {} for a file without them."""
    out: dict = {}
    if not isinstance(doc, dict):
        return out
    for row in doc.get("players") or []:
        if not isinstance(row, dict) or not row.get("name"):
            continue
        try:
            dd, td = float(row.get("dd")), float(row.get("td") or 0.0)
        except (TypeError, ValueError):
            continue
        if 0.0 <= td <= dd <= 1.0:
            out.setdefault(str(row["name"]), {"double_double": round(dd, 4), "triple_double": round(td, 4)})
    ranked = sorted(out.items(), key=lambda kv: (-kv[1]["double_double"], kv[0]))[:DOUBLE_SHARES]
    return dict(ranked)


def report_sim(doc: dict | None, league: str = "nfl") -> dict | None:
    """What a report and a game page say of our simulation, off one kept Sim Games file: the drive simulator's shape
    (engine/drivesim.summary: ``trials``, ``p_home_win``, ``cover``, ``cover_push``, ``over``, ``margin_sd``, and in
    football ``one_score``, ``blowout`` and ``margin_hist`` in its six buckets of the home side's margin), the
    ``spread`` and ``total`` the games were played at, ``source`` "simgame" and the ``league``. None for a file without
    its counts."""
    if not isinstance(doc, dict):
        return None
    lg = league_of(league)
    try:
        n = int(doc.get("trials") or 0)
        p_home = float(doc["p_home_win"])
    except (KeyError, TypeError, ValueError):
        return None
    if n <= 0:
        return None

    def num(k):
        try:
            return round(float(doc[k]), 4) if doc.get(k) is not None else None
        except (TypeError, ValueError):
            return None
    out = {"source": "simgame", "league": lg, "trials": n, "p_home_win": round(p_home, 4),
           "cover": num("p_home_cover"), "cover_push": num("p_push"), "over": num("p_over"),
           "margin_sd": num("margin_sd"), "spread": num("spread"), "total": num("total")}
    if lg in FOOTBALL:
        try:
            hist = [int(c or 0) for c in doc.get("margin_hist") or []]
        except (TypeError, ValueError):
            return None
        if len(hist) != 61 or not sum(hist):
            return None
        tot = float(sum(hist))
        by = {m - 30: c for m, c in enumerate(hist)}

        def share(pred) -> float:
            return round(sum(c for m, c in by.items() if pred(m)) / tot, 4)
        out.update(one_score=share(lambda m: abs(m) <= 8), blowout=share(lambda m: abs(m) >= 14),
                   margin_hist=[share(lambda m, lo=lo, hi=hi: (lo is None or m >= lo) and (hi is None or m <= hi))
                                for lo, hi in REPORT_SIM_BUCKETS])
        out["scorers"] = football_scorer_shares(doc) or None
    if lg == "nhl":
        out["scorers"] = scorer_shares(doc, n) or None
    if lg == "nba":
        out["doubles"] = double_shares(doc) or None
    return {k: v for k, v in out.items() if v is not None}


def attach_report_sims(games: list, league: str = "nfl", full_dir=None) -> tuple[int, int]:
    """Each game's ``sim`` from its kept Sim Games file (`report_sim`), in place; a game the Sim Games have not played
    has none, whatever an earlier step stamped there. (games with the Sim Games' numbers, games left without). Never
    raises: a game whose file cannot be read is left without."""
    from . import gate
    d = Path(full_dir) if full_dir else gate.FULL_DIR
    have = gone = 0
    for g in games or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
            continue
        s = None
        try:
            s = report_sim(json.loads((d / file_name(g, league)).read_text()), league)
        except (OSError, ValueError, TypeError):
            s = None
        if s:
            g["sim"] = s
            have += 1
        elif g.pop("sim", None) is not None:
            gone += 1
    return have, gone
