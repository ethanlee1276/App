"""NHL schedule, finals and box scores from the league's own free API.

Ethan, 2026-10-03: "We want to get at least three years worth of NHL data
on the website ... every single feature we have for NFL and college
football and MLB for NHL as well."

Endpoints (api-web.nhle.com, keyless — the JSON nhl.com itself renders):
  * ``/v1/score/{date}``                 → that day's games, state and score
  * ``/v1/gamecenter/{id}/boxscore``     → every skater's and goalie's line
  * ``/v1/player/{id}/landing``          → a player's full name and headshot

THE NAME, LOOKED UP ONCE. The box score names a skater "C. McDavid"; every
sportsbook names him "Connor McDavid", and the odds join is by name. So the
full name comes from the player's own page, once per player, and is kept in
``player_assets`` (``espn_id`` carries the league's id — the column every
sport files its own id under) so a backfill asks for each player once, not
once per game.

WHAT IS STORED, per game, in ``player_game_logs`` (sport ``nhl``, keyed by
the real date like the other daily sports):
  skaters  goals, assists, points, sog (shots on goal), blocks, hits, ppg
           (power-play goals), toi (minutes), anytime_goal (1 if he scored)
  goalies  saves, shots_against, goals_against, toi, started (1/0)
and a ``games`` row per game with the final score (finals only — a live
score never lands here; see ``FINAL``). Preseason (game type 1) and the
All-Star game are never stored; regular season (2) and playoffs (3) are.

Parsers are pure and fixture-tested; fetches degrade with DataUnavailable.
This sandbox cannot reach the API, so ``probe`` exists for the box: it
fetches one of each and reports the shape, before a backfill is trusted.
"""
from __future__ import annotations

import json

from .. import wholefile
from ..nhlnames import own_name
from .fetch import fetch_json, DataUnavailable, copy_is_early, reads, row_by_row

API = "https://api-web.nhle.com/v1"
#: Game types kept: regular season and playoffs. 1 is preseason, 4 the
#: All-Star game — neither is anyone's form.
KEEP_TYPES = (2, 3)
#: States a game is over in. "OFF" is the API's settled final.
FINAL = ("OFF", "FINAL")
SKATER_MARKETS = ("goals", "assists", "points", "sog", "blocks", "hits", "ppg", "toi", "anytime_goal",
                  "plus_minus", "pim")
#: The skater columns the box score carried all along and the rows began
#: keeping on 2026-11-17 (Ethan: "the player page is missing a bunch of
#: data"): a page's +/- and PIM. `backfill_lines` fills the games before.
LATER_MARKETS = ("plus_minus", "pim")
#: How old a final's cached box score may be when a fill reads it: a final
#: does not change.
FINAL_BOX_TTL = 365 * 86400
GOALIE_MARKETS = ("saves", "shots_against", "goals_against", "toi", "started")


def fetch_score(date: str, ttl: int = 1800) -> dict:
    return fetch_json(f"{API}/score/{date}", f"nhl_score_{date}.json", ttl=ttl, good=reads(
        lambda page: [g for g in parse_score_day(page) if g["type"] and g["home"] and g["away"]], "games"))


def fetch_boxscore(game_id, ttl: int = 30 * 86400) -> dict:
    return fetch_json(f"{API}/gamecenter/{game_id}/boxscore", f"nhl_box_{game_id}.json", ttl=ttl)


def fetch_player(pid, ttl: int = 90 * 86400) -> dict:
    return fetch_json(f"{API}/player/{pid}/landing", f"nhl_player_{pid}.json", ttl=ttl)


def fetch_roster(team: str, ttl: int = 6 * 3600) -> dict:
    return fetch_json(f"{API}/roster/{team}/current", f"nhl_roster_{team}.json", ttl=ttl)


#: Every club, by the feed's own abbreviation — the roster pull's walk list.
TEAMS = ("ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA",
         "LAK", "MIN", "MTL", "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJS",
         "STL", "TBL", "TOR", "UTA", "VAN", "VGK", "WPG", "WSH")
#: Where the day's rosters are kept for the board (nhl_build reads it to put
#: a traded player on his new team before he has played a game for it).
ROSTER_FILE = "nhl_rosters.json"


def _txt(v) -> str:
    """The API wraps names as {"default": "..."}; take the text either way."""
    if isinstance(v, dict):
        return str(v.get("default") or "")
    return str(v or "")


def parse_toi(t) -> float:
    """'18:42' → 18.7 minutes."""
    try:
        m, s = str(t or "").split(":")
        return round(int(m) + int(s) / 60.0, 2)
    except ValueError:
        return 0.0


@row_by_row("games")
def parse_score_day(payload: dict) -> list[dict]:
    """The day's games: id, type, state, teams, start, and the final score
    only when the game is over (a live score is never a result)."""
    out = []
    for g in (payload or {}).get("games") or []:
        state = str(g.get("gameState") or "")
        home, away = g.get("homeTeam") or {}, g.get("awayTeam") or {}
        final = state in FINAL
        out.append({
            "game_id": str(g.get("id") or ""),
            "type": int(g.get("gameType") or 0),
            "state": state,
            "final": final,
            "start": str(g.get("startTimeUTC") or ""),
            "home": str(home.get("abbrev") or ""), "away": str(away.get("abbrev") or ""),
            "home_name": _txt(home.get("name")), "away_name": _txt(away.get("name")),
            "home_score": float(home["score"]) if final and home.get("score") is not None else None,
            "away_score": float(away["score"]) if final and away.get("score") is not None else None,
            "home_sog": home.get("sog"), "away_sog": away.get("sog"),
            "ended_in": str(((g.get("periodDescriptor") or {}).get("periodType")) or
                            ((g.get("gameOutcome") or {}).get("lastPeriodType")) or ""),
            # THE RUNNING SCORE, for the live card only — under its own
            # names so settlement can never read a second-period score.
            "live": state in ("LIVE", "CRIT"),
            "live_home_score": home.get("score"), "live_away_score": away.get("score"),
            "clock": _clock(g) if state in ("LIVE", "CRIT") else "",
        })
    return out


def _clock(g: dict) -> str:
    """"P2 12:34", "OT 3:10" or "2nd INT" off the score feed."""
    pd = g.get("periodDescriptor") or {}
    num, kind = pd.get("number"), str(pd.get("periodType") or "")
    clock = g.get("clock") or {}
    label = kind if kind in ("OT", "SO") else (f"P{num}" if num else "")
    if clock.get("inIntermission"):
        return f"{label} INT".strip()
    return f"{label} {clock.get('timeRemaining') or ''}".strip()


def _saves(g: dict) -> tuple[float, float]:
    """(saves, shots against): the newer integer fields, or the older
    'saveShotsAgainst' string ("27/29")."""
    if g.get("saves") is not None and g.get("shotsAgainst") is not None:
        return float(g["saves"]), float(g["shotsAgainst"])
    ssa = str(g.get("saveShotsAgainst") or "")
    if "/" in ssa:
        a, b = ssa.split("/", 1)
        try:
            return float(a), float(b)
        except ValueError:
            pass
    return 0.0, 0.0


@row_by_row()                 # a box that cannot be read whole is that game waiting, never a man who did not play
def parse_boxscore(box: dict) -> list[dict]:
    """One row per player who dressed: id, team, opponent, home, position,
    and the stat line (skater or goalie)."""
    box = box or {}
    teams = {"homeTeam": box.get("homeTeam") or {}, "awayTeam": box.get("awayTeam") or {}}
    stats = box.get("playerByGameStats") or {}
    rows = []
    for side in ("homeTeam", "awayTeam"):
        team = str(teams[side].get("abbrev") or "")
        opp = str(teams["awayTeam" if side == "homeTeam" else "homeTeam"].get("abbrev") or "")
        block = stats.get(side) or {}
        for group in ("forwards", "defense"):
            for p in block.get(group) or []:
                goals = float(p.get("goals") or 0)
                rows.append({
                    "pid": str(p.get("playerId") or ""), "short": _txt(p.get("name")),
                    "team": team, "opponent": opp, "home": side == "homeTeam",
                    "position": str(p.get("position") or ("D" if group == "defense" else "F")),
                    "goalie": False,
                    "goals": goals, "assists": float(p.get("assists") or 0),
                    "points": float(p.get("points") if p.get("points") is not None
                                    else goals + float(p.get("assists") or 0)),
                    "sog": float(p.get("sog") if p.get("sog") is not None else p.get("shots") or 0),
                    "blocks": float(p.get("blockedShots") or 0), "hits": float(p.get("hits") or 0),
                    "ppg": float(p.get("powerPlayGoals") or 0), "toi": parse_toi(p.get("toi")),
                    "anytime_goal": 1.0 if goals >= 1 else 0.0,
                    "plus_minus": float(p.get("plusMinus") or 0), "pim": float(p.get("pim") or 0),
                })
        for g in block.get("goalies") or []:
            sv, sa = _saves(g)
            toi = parse_toi(g.get("toi"))
            if not toi and not sa:
                continue                       # dressed as the backup, never played
            rows.append({
                "pid": str(g.get("playerId") or ""), "short": _txt(g.get("name")),
                "team": team, "opponent": opp, "home": side == "homeTeam",
                "position": "G", "goalie": True,
                "saves": sv, "shots_against": sa, "goals_against": float(g.get("goalsAgainst") or 0),
                "toi": toi, "started": 1.0 if g.get("starter") else 0.0,
            })
        name_starter(rows, team)
    return rows


def name_starter(rows: list[dict], team: str) -> None:
    """A side always has a starter. A box that flags none of its goalies
    (2026-11-18: Connor Hellebuyck's seven games read GS 0, Andrei
    Vasilevskiy's 351 saves six starts) names the one with the most time in
    net: the starter whenever one goalie played, and almost always when two
    did. A box that flags one is believed (engine/nhlstarts repairs the
    games stored before this)."""
    mine = [r for r in rows if r.get("goalie") and r.get("team") == team]
    if mine and not any(r.get("started") for r in mine):
        max(mine, key=lambda r: r.get("toi") or 0.0)["started"] = 1.0


def parse_player(landing: dict) -> dict:
    """{"name": "Connor McDavid", "headshot": url, "position": "C"}."""
    p = landing or {}
    first, last = _txt(p.get("firstName")), _txt(p.get("lastName"))
    return {"name": f"{first} {last}".strip(), "headshot": str(p.get("headshot") or ""),
            "position": str(p.get("position") or "")}


@row_by_row()
def parse_roster(payload: dict, team: str) -> list[dict]:
    """[{pid, name, position, headshot, team}] from /roster/{team}/current."""
    out = []
    for group in ("forwards", "defensemen", "goalies"):
        for p in (payload or {}).get(group) or []:
            name = own_name(p.get("id"), f"{_txt(p.get('firstName'))} {_txt(p.get('lastName'))}".strip())
            if not name or not p.get("id"):
                continue
            inches, pounds = p.get("heightInInches"), p.get("weightInPounds")
            where = ", ".join(x for x in (_txt(p.get("birthCity")),
                                          _txt(p.get("birthStateProvince")) or str(p.get("birthCountry") or "")) if x)
            out.append({"pid": str(p["id"]), "name": name, "team": team,
                        "position": str(p.get("positionCode") or ("G" if group == "goalies" else "")),
                        "headshot": str(p.get("headshot") or ""),
                        # The bio ESPN's roster table prints, as the league files it.
                        "number": p.get("sweaterNumber") if isinstance(p.get("sweaterNumber"), int) else None,
                        "shoots": str(p.get("shootsCatches") or ""),
                        "height": f"{inches // 12}'{inches % 12}\"" if isinstance(inches, int) and inches else None,
                        "weight": f"{pounds} lb" if isinstance(pounds, int) and pounds else None,
                        "born": str(p.get("birthDate") or ""), "birthplace": where})
    return out


def fetch_league_rosters(teams=TEAMS, fetch=None) -> tuple[dict, list]:
    """({team: [people]}, [teams that would not load]) — every club's current
    roster off the same six-hour cache the nightly face refresh fills."""
    fetch = fetch or fetch_roster
    out, missed = {}, []
    for team in teams:
        try:
            out[team] = parse_roster(fetch(team), team)
        except DataUnavailable:
            missed.append(team)
    return out, missed


def refresh_rosters(conn, date: str, teams=TEAMS, fetch=fetch_roster, out_dir=None) -> dict:
    """THE FACES, KEPT CURRENT (Ethan, 2026-10-03: "make sure we are pulling
    all the up to date headshots for nhl"). A headshot was stored the first
    time a player was seen and never asked for again — and the league's
    photo address carries the SEASON and the TEAM, so every trade and every
    new season left a face behind. One roster call per club (32 a day)
    re-states every current player's photo, and the day's rosters are kept
    in ROSTER_FILE for the board. A club whose call fails, or answers with
    nobody on it, keeps yesterday's."""
    import json as _json
    from pathlib import Path as _P
    from .. import db
    rows, roster, failed = [], {}, []
    for team in teams:
        try:
            players = parse_roster(fetch(team), team)
        except DataUnavailable:
            failed.append(team)
            continue
        if not players:                 # a club has players: the page changed or came empty, and yesterday's stands
            failed.append(team)
            continue
        roster[team] = [{"name": p["name"], "pid": p["pid"], "position": p["position"]} for p in players]
        rows += [{"sport": "nhl", "player": p["name"], "espn_id": p["pid"], "headshot": p["headshot"],
                  "seen": date} for p in players]
    before = {r[0]: r[1] for r in conn.execute(
        "SELECT player, headshot FROM player_assets WHERE sport='nhl'")}
    db.upsert_player_assets(conn, rows)
    changed = sum(1 for r in rows if r["headshot"] and before.get(r["player"]) != r["headshot"])
    if roster:
        d = _P(out_dir) if out_dir else _P(__file__).resolve().parents[2] / "data"
        d.mkdir(parents=True, exist_ok=True)
        path = d / ROSTER_FILE
        old = {}
        try:
            old = _json.loads(path.read_text()).get("teams") or {}
        except (OSError, ValueError):
            pass
        old.update(roster)
        wholefile.put(path, _json.dumps({"date": date, "teams": old}))
    # Two men on today's rosters under one name: each needs his own (engine/nhlnames.OWN_NAME).
    ids: dict = {}
    for r in rows:
        ids.setdefault(r["player"], set()).add(r["espn_id"])
    return {"teams": len(roster), "players": len(rows), "faces_changed": changed, "failed": failed,
            "shared": sorted(name for name, who in ids.items() if len(who) > 1)}


def load_rosters(max_age_days: int = 3, path=None) -> dict:
    """{player: team} from ROSTER_FILE when it is recent; {} otherwise, and
    the board then goes by each player's last game as before."""
    import datetime as _dt
    import json as _json
    from pathlib import Path as _P
    p = _P(path) if path else _P(__file__).resolve().parents[2] / "data" / ROSTER_FILE
    try:
        d = _json.loads(p.read_text())
        age = (_dt.date.today() - _dt.date.fromisoformat(d["date"])).days
    except (OSError, ValueError, KeyError):
        return {}
    if age > max_age_days:
        return {}
    return {own_name(pl.get("pid"), pl["name"]): team for team, players in (d.get("teams") or {}).items()
            for pl in players}


def full_names(conn, pids: set, fetch=fetch_player) -> dict:
    """{pid: (full name, headshot)} — from player_assets first, the league's
    player page for anyone not yet seen. A failed lookup is simply absent."""
    out: dict = {}
    want = {p for p in pids if p}
    if not want:
        return out
    marks = ",".join("?" * len(want))
    try:
        for r in conn.execute(f"SELECT espn_id, player, headshot FROM player_assets WHERE sport='nhl' "
                              f"AND espn_id IN ({marks})", tuple(want)):
            out[str(r[0])] = (own_name(r[0], r[1]), r[2])
    except Exception:                                    # noqa: BLE001
        pass
    for pid in want - set(out):
        try:
            info = parse_player(fetch(pid))
        except DataUnavailable:
            continue
        if info["name"]:
            out[pid] = (own_name(pid, info["name"]), info["headshot"])
    return out


def season_of_game(game_id, date: str) -> int:
    """The season a game is filed under: the one its league id names
    (2026020001 is the first game of the season that opened in 2026; the
    id is the season's first year, the game's kind, then its number), and
    its date's (`seasons.season_of`) only when there is no such id. FINALS2,
    2026-11-19: the 2026-27 season opened on 29 September and its first eight
    games went under 2025 by the date."""
    s = str(game_id or "").strip()
    if len(s) == 10 and s.isdigit() and s[4:6] in ("01", "02", "03", "04"):
        return int(s[:4])
    from ..seasons import season_of
    return season_of("nhl", date)


def log_rows(players: list[dict], names: dict, date: str, season: int | None = None) -> list[dict]:
    """player_game_logs rows, one per market, for one game's players. A
    player whose full name could not be found is left out rather than
    filed under a short name no book will ever quote. ``season`` is the
    game's own (`season_of_game`); without one, its date's."""
    if season is None:
        from ..seasons import season_of
        season = season_of("nhl", date)
    out = []
    for p in players:
        name = (names.get(p["pid"]) or (None,))[0]
        if not name:
            continue
        for market in (GOALIE_MARKETS if p["goalie"] else SKATER_MARKETS):
            out.append({"sport": "nhl", "season": season, "period": date,
                        "game_id": f"{name}-{date}", "player": name, "team": p["team"],
                        "opponent": p["opponent"], "position": p["position"],
                        "home": 1 if p["home"] else 0, "market": market, "value": p[market]})
    return out


#: A DAY'S SCORES ARE CACHED HALF AN HOUR, AND A FINAL SHOULD NOT WAIT
#: THAT LONG (2026-10-13). Ethan: "It should not take a day for all bets to
#: settle." The settle asks for a date's finals every few minutes, and a
#: copy read during the third period answered "in play" for thirty minutes
#: after the horn. When the copy on disk has a game that started in the
#: last day and is not final, the day is read again, at most this often.
RECENT_TTL = 120
RECENT_HOURS = 24


def owed_finals(games: list, now=None) -> bool:
    """A game in this copy that started within RECENT_HOURS and is not
    final yet."""
    import datetime as _d
    now = now or _d.datetime.now(_d.timezone.utc)
    for g in games:
        if g.get("final"):
            continue
        try:
            start = _d.datetime.fromisoformat(str(g.get("start") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if start.tzinfo is None:
            start = start.replace(tzinfo=_d.timezone.utc)
        if now - _d.timedelta(hours=RECENT_HOURS) <= start <= now:
            return True
    return False


def ingest_day(conn, date: str, scores_only: bool = False, fetch_box=fetch_boxscore,
               fetch_day=fetch_score, fetch_person=fetch_player, fetch_pbp=None) -> dict:
    """Store one date's finals and, unless ``scores_only``, every player's
    line. Shape matches the other daily sports' ingesters (ingest._walk_days)."""
    from .. import db
    result: dict = {"games": 0, "player_logs": 0, "assets": 0, "skipped": []}
    try:
        games = [g for g in parse_score_day(fetch_day(date)) if g["type"] in KEEP_TYPES]
        if fetch_day is fetch_score and owed_finals(games):
            games = [g for g in parse_score_day(fetch_score(date, ttl=RECENT_TTL))
                     if g["type"] in KEEP_TYPES]
    except DataUnavailable as exc:
        result["skipped"].append(f"nhl scores {date}: {exc}")
        return result
    grows, prows, arows = [], [], []
    for g in games:
        if not g["home"] or not g["away"]:
            continue
        season = season_of_game(g["game_id"], date)
        grows.append({
            "sport": "nhl", "season": season, "period": date,
            "game_id": f"{g['away']}@{g['home']}", "home": g["home"], "away": g["away"],
            "home_score": g["home_score"], "away_score": g["away_score"],
            "spread": 0.0, "total": None, "roof": "dome", "surface": "ice",
            "temp": None, "wind": None, "date": date,
            "extra": json.dumps({"nhl_id": g["game_id"], "type": g["type"], "ended_in": g["ended_in"],
                                 "home_sog": g["home_sog"], "away_sog": g["away_sog"], "start": g["start"]}),
        })
        if scores_only or not g["final"] or not g["game_id"]:
            continue
        try:
            # A copy taken before the league finished correcting the day is asked for once more (`copy_is_early`).
            again = ({"ttl": 0} if fetch_box is fetch_boxscore
                     and copy_is_early(f"nhl_box_{g['game_id']}.json", date) else {})
            players = parse_boxscore(fetch_box(g["game_id"], **again))
        except DataUnavailable as exc:
            result["skipped"].append(f"nhl box {g['game_id']}: {exc}")
            continue
        names = full_names(conn, {p["pid"] for p in players}, fetch=fetch_person)
        prows += log_rows(players, names, date, season)
        # EVERY SHOT TOO (engine/sources/nhlpbp): where it came from and what
        # kind, for the expected-goals model. One more call per final; a
        # play-by-play that will not load costs the shots, not the game.
        from . import nhlpbp
        result["shots"] = result.get("shots", 0) + nhlpbp.ingest_game(
            conn, g["game_id"], date, season,
            **({"fetch": fetch_pbp} if fetch_pbp else {}))
        arows += [{"sport": "nhl", "player": n, "espn_id": pid, "headshot": h, "seen": date}
                  for pid, (n, h) in names.items() if n]
    result["games"] = db.upsert_games(conn, grows)
    result["player_logs"] = db.upsert_player_logs(conn, prows)
    result["assets"] = db.upsert_player_assets(conn, arows)
    if result["games"] or result["player_logs"]:
        db.log_ingest(conn, "nhl", "slate", date, result["games"] + result["player_logs"])
    return result


def backfill_lines(conn, season: int, fetch_box=fetch_boxscore, fetch_person=fetch_player) -> dict:
    """The LATER_MARKETS for a season's finals stored before the rows kept
    them: each final whose clubs have no penalty-minutes row on its date
    reads its box score again (the cached copy, FINAL_BOX_TTL) and stores
    those columns alone, under the day ingest's own keys (`log_rows`).
    Returns {"games", "rows", "skipped"}; a game already filled costs one
    indexed query."""
    from .. import db
    out: dict = {"games": 0, "rows": 0, "skipped": []}
    finals = conn.execute("SELECT period, home, away, extra FROM games WHERE sport='nhl' AND season=? "
                          "AND home_score IS NOT NULL ORDER BY period", (int(season),)).fetchall()
    for period, home, away, extra in finals:
        if conn.execute("SELECT 1 FROM player_game_logs WHERE sport='nhl' AND market=? AND period=? "
                        "AND team IN (?, ?) LIMIT 1", (LATER_MARKETS[-1], period, home, away)).fetchone():
            continue
        try:
            nhl_id = (json.loads(extra or "{}") or {}).get("nhl_id")
        except (TypeError, ValueError):
            nhl_id = None
        if not nhl_id:
            continue
        try:
            players = [p for p in parse_boxscore(fetch_box(nhl_id, ttl=FINAL_BOX_TTL)) if not p["goalie"]]
        except DataUnavailable as exc:
            out["skipped"].append(f"nhl box {nhl_id}: {exc}")
            continue
        names = full_names(conn, {p["pid"] for p in players}, fetch=fetch_person)
        rows = [r for r in log_rows(players, names, str(period), season_of_game(nhl_id, str(period)))
                if r["market"] in LATER_MARKETS]
        if rows:
            out["rows"] += db.upsert_player_logs(conn, rows)
            out["games"] += 1
    conn.commit()
    return out


def schedule_day(date: str, fetch_day=fetch_score) -> list[dict]:
    """Tonight's games for the board: every kept game on the date, live or
    not, with its start (UTC) and team names."""
    return [g for g in parse_score_day(fetch_day(date)) if g["type"] in KEEP_TYPES
            and g["home"] and g["away"]]


def probe(date: str = "2025-10-08") -> list[dict]:
    """Fetch one of each endpoint and report what came back — run on the
    box before a backfill is trusted (this sandbox cannot reach the API)."""
    out = []
    try:
        day = fetch_score(date, ttl=0)
        games = parse_score_day(day)
        out.append({"label": f"scores {date}", "ok": bool(games),
                    "detail": f"{len(games)} game(s); first {games[0]['away']}@{games[0]['home']} "
                              f"state {games[0]['state']}" if games else "no games"})
    except DataUnavailable as exc:
        return [{"label": f"scores {date}", "ok": False, "detail": str(exc)}]
    final = next((g for g in games if g["final"]), None)
    if final:
        try:
            rows = parse_boxscore(fetch_boxscore(final["game_id"], ttl=0))
            sk = [r for r in rows if not r["goalie"]]
            gk = [r for r in rows if r["goalie"]]
            out.append({"label": f"boxscore {final['game_id']}", "ok": bool(sk and gk),
                        "detail": f"{len(sk)} skaters, {len(gk)} goalies; "
                                  f"shots on goal summed {sum(r['sog'] for r in sk):.0f}, "
                                  f"saves summed {sum(r['saves'] for r in gk):.0f}"})
            if sk:
                info = parse_player(fetch_player(sk[0]["pid"], ttl=0))
                out.append({"label": f"player {sk[0]['pid']}", "ok": bool(info["name"]),
                            "detail": f"{sk[0]['short']!r} → {info['name']!r}, "
                                      f"headshot {'yes' if info['headshot'] else 'no'}"})
        except DataUnavailable as exc:
            out.append({"label": "boxscore", "ok": False, "detail": str(exc)})
        # The play-by-play the xG model is built from (engine/sources/nhlpbp).
        try:
            from . import nhlpbp
            shots = nhlpbp.parse_shots(nhlpbp.fetch_pbp(final["game_id"], ttl=0))
            located = [s for s in shots if s["dist"] > 0]
            goals = sum(s["is_goal"] for s in shots)
            out.append({"label": f"play-by-play {final['game_id']}", "ok": bool(located),
                        "detail": f"{len(shots)} attempts ({goals} goals), "
                                  f"{sum(1 for s in shots if s['shooter'])} with a named shooter, "
                                  f"{sum(1 for s in shots if s['strength'] == 'PP')} on the power play; "
                                  f"first: {shots[0]['shot_type'] or '?'} from {shots[0]['dist']} ft"
                                  if shots else "no attempts parsed"})
        except DataUnavailable as exc:
            out.append({"label": "play-by-play", "ok": False, "detail": str(exc)})
    # POWER-PLAY ICE TIME (X3): the league's stats host, if it answers with
    # a ppTimeOnIce per player per game, gives the power-play role in
    # minutes; until it is seen here, the role is read from who scores
    # and shoots on the power play (engine/nhl/xg.power_play).
    try:
        rows = (fetch_pp_toi(date, ttl=0).get("data") or [])
        first = rows[0] if rows else {}
        out.append({"label": f"power-play ice time {date}", "ok": "ppTimeOnIce" in first,
                    "detail": (f"{len(rows)} player-game row(s); keys: {', '.join(sorted(first)[:14])}"
                               if rows else "no rows")})
    except Exception as exc:                             # noqa: BLE001 — one probe line, never the probe
        out.append({"label": "power-play ice time", "ok": False, "detail": f"{type(exc).__name__}: {exc}"})
    # LINE COMBINATIONS (Y4): one final's shift chart from the stats host —
    # shifts read, players on each side, and a sample shift.
    if final:
        try:
            from . import nhlshifts
            sh = nhlshifts.parse_shifts(nhlshifts.fetch_shifts(final["game_id"], ttl=0))
            n = sum(len(v) for t in sh.values() for v in t.values())
            out.append({"label": f"shift charts {final['game_id']}", "ok": bool(n),
                        "detail": (f"{n} shifts, " + ", ".join(f"{t} {len(v)} players" for t, v in sorted(sh.items()))
                                   if n else "no shifts parsed")})
        except Exception as exc:                         # noqa: BLE001 — one probe line, never the probe
            out.append({"label": "shift charts", "ok": False, "detail": f"{type(exc).__name__}: {exc}"})
    # ANNOUNCED STARTING GOALIES (X4): ESPN's scoreboard for today, since
    # starters are only named on a game day. Names the sides it found and,
    # when none, what a competitor carries — the field may simply be empty
    # before teams announce.
    try:
        import datetime as _dt
        from . import nhlstarters
        today = _dt.date.today().isoformat()
        board = nhlstarters.fetch_scoreboard(today, ttl=0)
        named = nhlstarters.parse_probables(board)
        comp = next((c for ev in board.get("events") or [] for c in (ev.get("competitions") or [])), {})
        side = (comp.get("competitors") or [{}])[0]
        out.append({"label": f"starting goalies {today}", "ok": bool(named),
                    "detail": (", ".join(f"{t} {v['name']} ({v['status']})" for t, v in sorted(named.items()))
                               if named else f"{len(board.get('events') or [])} game(s), none named yet; "
                               f"a side carries: {', '.join(sorted(side)[:16])}")})
    except Exception as exc:                             # noqa: BLE001 — one probe line, never the probe
        out.append({"label": "starting goalies", "ok": False, "detail": f"{type(exc).__name__}: {exc}"})
    return out


STATS_API = "https://api.nhle.com/stats/rest/en"


def fetch_club_season(team: str, season: int, ttl: int = 86400) -> dict:
    """One club's whole regular season (``season`` = the year it starts)."""
    code = f"{season}{season + 1}"
    return fetch_json(f"{API}/club-schedule-season/{team}/{code}", f"nhl_club_{team}_{code}.json", ttl=ttl)


#: States the league marks a game finished with.
FINAL_STATES = {"OFF", "FINAL"}


def remaining_fixtures(season: int, teams, fetch=None, today: str | None = None) -> list[tuple[str, str]]:
    """Every unplayed regular-season game as (home, away), from each club's
    season schedule — deduplicated by game id, since each game appears on
    both clubs' pages. A club whose page will not load is skipped (its
    games still arrive from its opponents' pages).

    A GAME BEFORE TODAY IS NOT LEFT (2026-11-18). Each club's page is cached
    a day, so a page read the morning before still listed that night's games
    as to come, counted in the table and played again in the simulation. A
    game dated before today's Eastern day is played, whatever a cached page
    says; one with no date is kept. (The 2026-27 season is 84 games a club,
    1,344 in all: 346 played and 998 left on 19 November. The race's 338
    played was eight short, its opening-week games filed under 2025:
    `reseason`, FINALS2.)"""
    fetch = fetch or fetch_club_season
    if today is None:
        import datetime as _dt
        from zoneinfo import ZoneInfo
        today = _dt.datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    seen: dict = {}
    for team in sorted(teams):
        try:
            payload = fetch(team, season)
        except DataUnavailable:
            continue
        for g in (payload or {}).get("games") or []:
            if int(g.get("gameType") or 0) != 2 or str(g.get("gameState") or "") in FINAL_STATES:
                continue
            day = str(g.get("gameDate") or "")[:10]
            if day and day < today:
                continue
            home = str(((g.get("homeTeam") or {}).get("abbrev")) or "")
            away = str(((g.get("awayTeam") or {}).get("abbrev")) or "")
            if home and away and g.get("id"):
                seen[g["id"]] = (home, away)
    return list(seen.values())


def days_owed(conn, season: int, today: str, teams=TEAMS, fetch=None) -> list[str]:
    """THE GAMES WITH NO ROW AT ALL (FINALS1, 2026-11-18). Fourteen clubs read
    one final short of the standings on 17 November with no open row on their
    schedule: the game was never stored, so nothing said a day owed a final.
    Each club's season page (`fetch_club_season`, cached a day, read every day
    already by the futures) lists every game it has played; a finished game
    with no final on file names its day. The days, oldest first, before
    ``today``. A club whose page will not load is skipped (its games still
    arrive from its opponents' pages)."""
    fetch = fetch or fetch_club_season
    done: dict = {}
    for team in sorted(teams):
        try:
            payload = fetch(team, season)
        except DataUnavailable:
            continue
        for g in (payload or {}).get("games") or []:
            if int(g.get("gameType") or 0) not in KEEP_TYPES or str(g.get("gameState") or "") not in FINAL_STATES:
                continue
            day = str(g.get("gameDate") or "")[:10]
            home = str(((g.get("homeTeam") or {}).get("abbrev")) or "")
            away = str(((g.get("awayTeam") or {}).get("abbrev")) or "")
            if day and day < today and home and away:
                done[(day, home, away)] = True
    if not done:
        return []
    have = {(str(p), str(h), str(a)) for p, h, a in conn.execute(
        "SELECT period, home, away FROM games WHERE sport='nhl' AND home_score IS NOT NULL AND period >= ?",
        (min(d for d, _h, _a in done),)).fetchall()}
    return sorted({d for (d, h, a) in done if (d, h, a) not in have})


def reseason(conn) -> dict:
    """EVERY GAME UNDER THE SEASON IT BELONGS TO (FINALS2, 2026-11-19). The
    2026-27 season opened on 29 September, and the date put its first eight
    games (Chicago at Vegas and four more that night, Pittsburgh's 7-0 at
    Philadelphia and two more the next) under 2025: fifteen clubs one game
    short of the league's table, the race simulating from 338 games of 346,
    and their players' season lines a game short. Nothing read them again,
    since each was on file with its final (`days_owed`). A game whose row is
    under another season than the one its league id names
    (`season_of_game`) moves there, its players' lines that night with it,
    and every shot goes under its game's season; a copy already under the
    right season keeps its place and the stray goes. Cheap enough to run
    every night: one read of the league's game rows. Returns the rows moved
    {"games", "lines", "shots"}."""
    moved = {"games": 0, "lines": 0, "shots": 0}
    rows = conn.execute("SELECT season, period, game_id, home, away, extra FROM games "
                        "WHERE sport='nhl'").fetchall()
    for season, period, game_id, home, away, extra in rows:
        try:
            nhl_id = (json.loads(extra or "{}") or {}).get("nhl_id")
        except (TypeError, ValueError, AttributeError):
            nhl_id = None
        right = season_of_game(nhl_id, str(period))
        if season is None or int(season) == right:
            continue
        old = int(season)
        key = ("nhl", old, period, game_id)
        moved["games"] += conn.execute(
            "UPDATE OR IGNORE games SET season=? WHERE sport=? AND season=? AND period=? AND game_id=?",
            (right, *key)).rowcount
        conn.execute("DELETE FROM games WHERE sport=? AND season=? AND period=? AND game_id=?", key)
        sides = ("nhl", old, period, home, away)
        moved["lines"] += conn.execute(
            "UPDATE OR IGNORE player_game_logs SET season=? WHERE sport=? AND season=? AND period=? "
            "AND team IN (?, ?)", (right, *sides)).rowcount
        conn.execute("DELETE FROM player_game_logs WHERE sport=? AND season=? AND period=? AND team IN (?, ?)",
                     sides)
    moved["shots"] = conn.execute(
        "UPDATE nhl_shots SET season = game_id / 1000000 WHERE game_id >= 1000000000 "
        "AND season IS NOT game_id / 1000000").rowcount
    conn.commit()
    return moved


def fetch_pp_toi(date: str, ttl: int = 86400) -> dict:
    """Every skater's ice time by strength for one date's games, from the
    league's stats host (probe-only until its shape is confirmed on the box)."""
    from urllib.parse import quote
    exp = quote(f'gameDate<="{date} 23:59:59" and gameDate>="{date}"')
    return fetch_json(f"{STATS_API}/skater/timeonice?isAggregate=false&isGame=true&start=0&limit=100"
                      f"&cayenneExp={exp}", f"nhl_toi_{date}.json", ttl=ttl)
