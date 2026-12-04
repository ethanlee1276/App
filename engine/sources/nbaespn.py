"""The NBA from ESPN — a thin league binding over :mod:`espnhoops`, as
:mod:`wnbaespn` is the WNBA's.

WHY (2026-10-14, the evening Ethan got home): the league's own CDN
(`nbadata`, cdn.nba.com) answers the box with 403 Forbidden, for every
file and every User-Agent, while ESPN answers 200:

    403  staticData/scheduleLeagueV2.json        (three agents, same answer)
    403  liveData/playbyplay/playbyplay_….json
    200  site.api.espn.com …/basketball/nba/scoreboard

So the NBA board had read "unreachable" with no games, and the nightly
results ingest that settles NBA picks had nothing to read, six days before
opening night. The history backfill (`ingest.py nba`) has ridden ESPN all
along; the board's schedule and the nightly results now do too.

THE CLUBS ARE THE LEAGUE'S OWN CODES. ESPN spells six of them its own way
(GS, NY, NO, SA, UTAH, WSH); the odds feed, the club rosters and the board
key on the league's (GSW, NYK, NOP, SAS, UTA, WAS). `divisions.canonical`
holds that table, and the schedule rows here carry the league's codes so
tonight's games meet their prices and their rosters.
"""

from __future__ import annotations

from .. import divisions
from . import espnhoops as _h

LEAGUE = "nba"


def _club(team: str) -> str:
    return divisions.canonical(LEAGUE, team)


def fetch_schedule(ttl: int = 21600) -> dict:
    return _h.fetch_schedule(ttl=ttl)


def parse_schedule_day(_schedule: dict, date: str) -> list[dict]:
    """One day's games in the shape `nba_build` reads (`espnhoops`), the
    clubs in the league's codes, the preseason marked so the build drops
    it before anything is priced."""
    rows = _h.parse_schedule_day(_schedule, date, league=LEAGUE)
    for g in rows:
        g["home"], g["away"] = _club(g["home"]), _club(g["away"])
    return rows


#: BALLDONTLIE'S ROWS (3 December 2026; Ethan's screenshot: "Games through Wed, Dec 2 are played, but our data isn't
#: all in yet"). ESPN has refused the box since 2 December 17:40Z, and the NBA's own CDN since 14 October, so the
#: nightly NBA results stopped at 1 December: the boards built without the last night, and the sims had no final to
#: be graded on. When ESPN's scoreboard refuses a day, its finals come from BALLDONTLIE (the licensed feed the live
#: scores already read, engine/sources/balldontlie) and, where the key's plan answers ``nba/v1/stats``, its players'
#: lines. Its rows carry this prefix on their game id, and a day ESPN answers again takes them off before its own go
#: in, so a night is never counted twice.
BDL_ID = "bdl-"
#: BALLDONTLIE's stat names for the box-score markets the NBA stores (nbadata.NBA_MARKETS).
BDL_STATS = {"pts": "pts", "reb": "reb", "ast": "ast", "fg3m": "fg3m", "stl": "stl", "blk": "blk", "tov": "turnover",
             "fgm": "fgm", "fga": "fga", "fg3a": "fg3a", "ftm": "ftm", "fta": "fta", "oreb": "oreb"}


def _minutes(v) -> float:
    s = str(v or "").strip()
    if not s:
        return 0.0
    try:
        if ":" in s:
            m, sec = s.split(":", 1)
            return round(float(m) + float(sec) / 60.0, 2)
        return float(s)
    except ValueError:
        return 0.0


def bdl_rows(date: str, games: list, stats: list) -> tuple[list, list]:
    """(game rows, player-log rows) for one date off BALLDONTLIE's finals (`balldontlie.games`, normalized) and its
    ``nba/v1/stats`` rows, in the shapes `espnhoops.ingest_day` stores, the clubs in the league's codes."""
    from ..seasons import season_of
    season = season_of(LEAGUE, date)
    grows, prows, sides = [], [], {}
    for g in games or []:
        if g.get("state") != "final" or g.get("home_score") is None or g.get("away_score") is None:
            continue
        home, away = _club(g.get("home") or ""), _club(g.get("away") or "")
        if not home or not away:
            continue
        gid = f"{BDL_ID}{g.get('id')}"
        sides[str(g.get("id"))] = (gid, home, away)
        grows.append({"sport": LEAGUE, "season": season, "period": date, "game_id": gid, "home": home, "away": away,
                      "home_score": int(g["home_score"]), "away_score": int(g["away_score"]), "spread": 0.0,
                      "total": None, "roof": "indoor", "surface": "hardwood", "temp": None, "wind": None,
                      "extra": None})
    for r in stats or []:
        game = sides.get(str((r.get("game") or {}).get("id")))
        team = _club(str((r.get("team") or {}).get("abbreviation") or ""))
        pl = r.get("player") or {}
        name = f"{pl.get('first_name') or ''} {pl.get('last_name') or ''}".strip()
        mins = _minutes(r.get("min"))
        if game is None or not name or team not in game[1:] or mins <= 0:
            continue
        gid, home, away = game
        vals = {"min": mins, **{m: r.get(k) for m, k in BDL_STATS.items()}}
        for market, value in vals.items():
            if value is None:
                continue
            prows.append({"sport": LEAGUE, "season": season, "period": date, "game_id": gid, "player": name,
                          "team": team, "opponent": away if team == home else home,
                          "position": str(pl.get("position") or ""), "home": 1 if team == home else 0,
                          "market": market, "value": float(value)})
    return grows, prows


def _bdl_day(conn, date: str, result: dict) -> dict:
    """A day ESPN refused, off BALLDONTLIE: its finals, and its players' lines where the plan answers. Never raises;
    what it could not read is said in ``skipped``."""
    from .. import db
    from . import balldontlie as _bdl
    try:
        games = _bdl.games(LEAGUE, [date])
    except Exception as exc:                                  # noqa: BLE001
        result["skipped"].append(f"nba balldontlie games {date}: {exc}")
        return result
    stats: list = []
    if any(g.get("state") == "final" for g in games):
        try:
            stats = _bdl.pages(f"{LEAGUE}/v1/stats", {"dates": [date]})
        except Exception as exc:                              # noqa: BLE001
            result["skipped"].append(f"nba balldontlie stats {date}: {exc} (finals only)")
    grows, prows = bdl_rows(date, games, stats)
    result["games"] = db.upsert_games(conn, grows)
    result["player_logs"] = db.upsert_player_logs(conn, prows)
    result["source"] = "balldontlie"
    return result


def _espn_finals(conn, date: str):
    """How many of ESPN's own rows for the date carry a final score (None when the table cannot say)."""
    try:
        return conn.execute("SELECT COUNT(*) FROM games WHERE sport=? AND period=? AND game_id NOT LIKE ? "
                            "AND home_score IS NOT NULL", (LEAGUE, date, BDL_ID + "%")).fetchone()[0]
    except Exception:                                         # noqa: BLE001
        return None


def _drop_unplayed_twins(conn, date: str) -> None:
    """ESPN's score-less rows for a date BALLDONTLIE filed finals for, the same two clubs: the stale scoreboard's
    stand-ins, so a game is filed once (and graded off its final)."""
    try:
        conn.execute("DELETE FROM games WHERE sport=? AND period=? AND home_score IS NULL AND game_id NOT LIKE ? "
                     "AND (home, away) IN (SELECT home, away FROM games WHERE sport=? AND period=? "
                     "AND game_id LIKE ?)", (LEAGUE, date, BDL_ID + "%", LEAGUE, date, BDL_ID + "%"))
        conn.commit()
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  nba {date}: ESPN's unplayed rows not cleared ({exc})")


def ingest_day(conn, date: str, scores_only: bool = False) -> dict:
    """One date's finals and player logs (the nightly results, the settle
    pass), as the history backfill stores them: ESPN's, else BALLDONTLIE's
    (`_bdl_day`) while ESPN refuses the box.

    A REFUSED SCOREBOARD CAN STILL ANSWER (3 December). The fetcher serves
    its last copy when ESPN refuses, and the copy of 2 December's scoreboard
    was taken before tip-off: every game unplayed, no score, no box. ESPN
    had "answered" with eleven games, so BALLDONTLIE was never asked and the
    NBA's pages said for a day that the data wasn't all in. A past day ESPN
    filed no final for is read from BALLDONTLIE too."""
    import datetime as _dt
    res = _h.ingest_day(conn, date, league=LEAGUE, scores_only=scores_only)
    refused = [s for s in res.get("skipped") or [] if "scoreboard" in s]
    stale = (not refused and not res.get("player_logs") and date < _dt.date.today().isoformat()
             and _espn_finals(conn, date) == 0)
    if (refused and not res.get("games")) or stale:
        out = _bdl_day(conn, date, {"games": 0, "player_logs": 0, "assets": 0, "skipped": [],
                                    "espn": refused[0] if refused else "ESPN filed no final for the day"})
        if out.get("games"):
            _drop_unplayed_twins(conn, date)
            return out
        if stale:
            return dict(res, skipped=(res.get("skipped") or []) + out["skipped"])
        out["skipped"] = refused + out["skipped"]
        return out
    if res.get("games") and (res.get("player_logs") or _espn_finals(conn, date)):
        # ESPN answered for the day with its finals: BALLDONTLIE's stand-in rows for it come off, so the night
        # counts once
        # COMMITTED, AND ONLY WHEN THERE IS A ROW TO CLEAR (4 December 2026). The delete ran with no commit, so the
        # settle pass's long-lived connection held the history database's write lock, and from the evening of 3
        # December every board build failed "database is locked" at db.connect.
        try:
            if conn.execute("SELECT 1 FROM games WHERE sport=? AND period=? AND game_id LIKE ? LIMIT 1",
                            (LEAGUE, date, BDL_ID + "%")).fetchone():
                for table in ("games", "player_game_logs"):
                    conn.execute(f"DELETE FROM {table} WHERE sport=? AND period=? AND game_id LIKE ?",
                                 (LEAGUE, date, BDL_ID + "%"))
                conn.commit()
        except Exception as exc:                              # noqa: BLE001
            try:
                conn.rollback()
            except Exception:                                 # noqa: BLE001
                pass
            res.setdefault("skipped", []).append(f"nba balldontlie rows {date} not cleared: {exc}")
    return res
