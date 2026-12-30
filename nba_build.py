#!/usr/bin/env python3
"""Build the NBA (Scalpy) slate: minutes engine → distributions → clamp →
gate, against real de-vigged prices.

    python3 nba_build.py 2026-01-15 --cached-odds --out web/data/nba.json

Schedule from the free NBA CDN; player history from our own ingested logs
(minutes first — run `python3 ingest.py nba --from ... --to ...` to build
history); prices from The Odds API (budgeted, same pacer as MLB/NFL).
Offseason → an honest status page, not fake picks.
"""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path

from engine.db import connect
from engine.hoops import for_league
from engine.sources.fetch import DataUnavailable
from engine.nba.pipeline import run_nba_slate
from engine import gate


# The markets the slate prices. PRA rides along because it is the WNBA
# spec's headline tier-1 market and it is free — player props bill per
# event, not per market — and it is derived from three columns already
# ingested, so it needs no new feed.
SLATE_MARKETS = ("pts", "reb", "ast", "fg3m", "pra")


def slate_markets(league: str) -> tuple:
    """The markets this league's board prices: the five above, and for the
    NBA the three two-stat combos (`hoops.COMBOS`; Ethan's call,
    2026-10-13) and steals, blocks and turnovers (`hoops.COUNTS`,
    2026-10-14). The WNBA keeps its five — its odds request is its own
    (`oddsapi.SPORT_CONFIG`), and both calls were the NBA's."""
    from engine.hoops import COMBOS, COUNTS, TRIAL
    # And the markets on trial (`hoops.TRIAL`, 14 December 2026): priced, and kept off the board's rows until each
    # one's own record passes (engine/livebar.on_trial).
    return SLATE_MARKETS + (tuple(COMBOS) + COUNTS + TRIAL if league == "nba" else ())


class _Game:
    def __init__(self, home, away, kickoff, home_name="", away_name=""):
        self.home, self.away, self.kickoff = home, away, kickoff
        # The schedule feed's own full team names, carried so the odds
        # adapter can join on them instead of on a hand-written table of
        # abbreviations that disagrees with this feed's.
        self.home_name, self.away_name = home_name, away_name
        self.live = None
        self.spread = None
        self.home_ml = self.away_ml = 0
        self.total = None


class _Prop:
    def __init__(self, player, market, team=""):
        # THE TEAM RIDES ON THE PROP (2026-10-13). The odds index is keyed
        # by name and market across every game on the pull, and
        # `oddsapi._wrong_game` refuses a price from a game the prop's
        # team is not in — but only when the prop names a team, and this
        # one never did, so a man filed under last season's club took
        # whatever game priced his name.
        self.player, self.market, self.team = player, market, team
        self.lines = []


class _Slate:
    def __init__(self, games, props):
        self.games, self.props = games, props


#: OVERTIME COUNTED AT REGULATION (step AJS, 30 November 2026). An overtime game hands its starters five more
#: minutes a period, and the minutes base read them as his role: a man off a double-overtime night projected ten
#: minutes he does not get. Measured on four NBA seasons of ESPN's box scores (2022-2026; 620 of 12,326 team-games
#: went to overtime, and one player-game in five has one in its last five), each season held out: the recency base
#: with each overtime game's minutes scaled to 48/(48 + 5 per overtime) predicted the next game's minutes better in
#: every season (0.14% to 0.34% of the squared error; 0.62% to 1.18% after an overtime game), and points, rebounds
#: and assists with it. The per-minute rate keeps every minute he played.
#:
#: COLLEGE BASKETBALL TOO (step AJT, 30 November 2026): two 20-minute halves, so 200 club minutes a regulation game
#: and 25 more for each five-minute overtime. Five college seasons (2022-2026; 3,281 of 60,850 club-games went to
#: overtime), each held out, in the board's own form (his per-minute rate times the minutes base): the minutes base
#: read closer in every season (0.17% to 0.26% of the squared error), points, rebounds and threes with it, and for
#: the men whose last five held an overtime game every stat in every season. Assists over every game moved by a
#: hair either way (+0.02% to -0.02%). The WNBA's 92 overtime games in five seasons read one season worse: left out.
REGULATION_MINUTES = 240.0
OVERTIME_MINUTES = 25.0
#: Per league: (club minutes in a regulation game, a regulation game's length in minutes).
REGULATION = {"nba": (240.0, 48.0), "cbb": (200.0, 40.0)}
#: Off without a deploy: ``sudo ./deploy/setenv.sh NBA_OVERTIME_AT_REGULATION off`` (both leagues).
OVERTIME_ENV = "NBA_OVERTIME_AT_REGULATION"


#: A YEAR OF GROWTH (step AKA, 30 November 2026). Early in a season a player's per-minute rate (his last twenty
#: games) still holds last season's games, and a college player is a year further on. On five college seasons of box
#: scores (2022-2026), each held out, in the board's form (the minutes base from this season's games, the rate from
#: his last twenty, his games for another club set aside as the roster read does), last season's games read 5% up
#: were closer in every season for points (0.08% to 0.34% of the squared error), rebounds (0.05% to 0.19%), assists
#: (0.07% to 0.20%) and threes (0.003% to 0.17%); 3% did too, 8% lost threes one season. The NBA's were mixed (its
#: players read down, not up, and not in every season): college only. Off without a deploy:
#: ``sudo ./deploy/setenv.sh CBB_YEAR_OF_GROWTH off``.
GROWTH = {"cbb": 1.05}
GROWTH_ENV = "CBB_YEAR_OF_GROWTH"


def growth_for(sport: str) -> float:
    """The measured growth for this league's last-season games in the rate, 1.0 off or unmeasured."""
    import os
    if os.environ.get(GROWTH_ENV, "on").strip().lower() in ("off", "0", "no", "false"):
        return 1.0
    return GROWTH.get(str(sport or "").lower(), 1.0)


def overtime_on() -> bool:
    """Overtime counted at regulation in the minutes base (step AJS) unless the switch says off."""
    import os
    return os.environ.get(OVERTIME_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def regulation_share(club_minutes: float | None, sport: str = "nba") -> float:
    """A regulation game's length / this game's, from its club's total minutes: 1.0 for a regulation game, 48/53 for
    one NBA overtime, 48/58 for two (college's 40/45, 40/50). 1.0 when the club's minutes are unknown or short (a
    missing box row never scales a game up), and when they run past four overtimes (two clubs' rows under one code
    on one day, not one game)."""
    club, length = REGULATION.get(str(sport or "").lower(), REGULATION["nba"])
    if not club_minutes or club_minutes < club + OVERTIME_MINUTES * 0.6:
        return 1.0
    if club_minutes > club + OVERTIME_MINUTES * 4.6:
        return 1.0
    ots = min(4, round((club_minutes - club) / OVERTIME_MINUTES))
    return length / (length + 5.0 * ots) if ots > 0 else 1.0


def player_history(conn, teams: set[str], sport: str = "nba",
                   seasons: list[int] | None = None,
                   roster: dict | None = None,
                   moved: set | None = None) -> dict:
    """{player: {"team", "starter", "minutes": [...], stat: [...]}} newest
    first, last 20 games, for players on tonight's teams.

    ``seasons`` bounds the read. Only 20 games survive the slice no matter
    how many are loaded, so an unbounded query on a backfilled history
    sorts several seasons of rows to throw nearly all of them away — and
    for a player who has not appeared this year it would hand back last
    year's form as if it were current.

    ``roster`` is ``{normalized name: team}`` from the clubs' current
    rosters (`current_teams`). WHERE HE PLAYS NOW (2026-10-13): the logs
    file a man under the club he played for, so on opening night every
    summer move is still under his old team — projected for a game he is
    not in, and priced off whichever game named him. A man the roster
    places keeps only his games FOR THAT CLUB (the spec's reset rule: a
    trade resets the sample), so a new arrival has no prop until he has
    played three games for it — the floor every prop already has. A man
    the roster does not name keeps his history's team: a spelling the two
    feeds disagree on must never cost a player his board. ``moved``
    collects the names whose games for another club were set aside.

    KEPT UNTIL A GAME IS ADDED (engine/logcache, 29 December 2026): two seasons of tonight's clubs were read and built
    again on every build, 19.0 and 6.0 seconds of the NBA's on the box and 9.5 and 7.2 of college's. The answer is
    made from those seasons' rows, tonight's clubs, the rosters and the overtime switch, and each is part of what it
    is kept on.
    """
    import hashlib
    from engine import collegenames, divisions, hoops, logcache, seasons as _seasons
    from engine.sources import oddsapi
    rosters = hashlib.sha1(json.dumps(sorted((roster or {}).items())).encode()).hexdigest()
    hist, gone = logcache.memo(
        conn, "hoops_history", sport, seasons or None,
        lambda: _read_history(conn, teams, sport, seasons, roster),
        code=(__file__, collegenames.__file__, divisions.__file__, hoops.__file__, _seasons.__file__, oddsapi.__file__),
        extra=[sorted(teams), rosters, overtime_on()])
    if moved is not None:
        moved.update(gone)
    return hist


def _read_history(conn, teams: set[str], sport: str, seasons: list[int] | None, roster: dict | None) -> tuple:
    """`player_history` off the table: ``(history, the names whose games for another club were set aside)``."""
    from engine import collegenames, divisions
    from engine.sources.oddsapi import normalize_name
    hist: dict = {}
    moved: set = set()
    # BOTH SPELLINGS OF A CLUB (2026-10-20). ESPN files six NBA clubs its own
    # way (GS, NY, NO, SA, UTAH, WSH) and the ingest wrote those until
    # 2026-10-14, when it moved to the league's codes — the codes tonight's
    # schedule speaks. A season stored before then and not read again
    # would hand the Warriors' players no history at all on opening night.
    # So the NBA asks for every spelling and files each row under the
    # league's code; the WNBA's rows are read as stored, as its board reads.
    canon = (lambda t: divisions.canonical(sport, t or "")) if sport == "nba" else (lambda t: t or "")
    asked = sorted({sp for t in teams for sp in (divisions.spellings(sport, t) if sport == "nba" else [t])})
    q = ("SELECT player, team, position, period, market, value, opponent, home, season "
         "FROM player_game_logs WHERE sport=? AND team IN (%s)"
         % ",".join("?" * len(asked)))
    args: list = [sport, *asked]
    if seasons:
        q += " AND season IN (%s)" % ",".join("?" * len(seasons))
        args += list(seasons)
    rows = conn.execute(q + " ORDER BY period DESC", args).fetchall()
    now_at: dict = {}
    # EACH GAME'S LENGTH, from its club's minutes (step AJS): five men a minute, 240 for a regulation NBA game (200 in
    # college) and 25 more for each overtime. Counted from every row, before a moved man's games are set aside.
    club_minutes: dict = {}
    for r in rows:
        if r["market"] == "min" and r["value"] is not None:
            k = (canon(r["team"]), r["period"])
            club_minutes[k] = club_minutes.get(k, 0.0) + float(r["value"])
    # TWO MEN WITH ONE NAME, BOTH SCHOOLS PLAYING TONIGHT (29 December 2026, college's; engine/collegenames): one
    # history held both men's games. The regular is read, on his own games; a price on the other is refused as any
    # price from a game his team is not in.
    another = collegenames.not_the_regular(rows) if sport == collegenames.SPORT else {}
    for r in rows:
        if roster:
            if r["player"] not in now_at:
                now_at[r["player"]] = roster.get(normalize_name(r["player"]))
            club = now_at[r["player"]]
            if club and divisions.canonical(sport, r["team"]) != club:
                moved.add(r["player"])
                continue
        if r["team"] in another.get(r["player"], ()) and not now_at.get(r["player"]):
            continue
        p = hist.setdefault(r["player"], {"team": canon(r["team"]), "starter": None,
                                          "by_week": {}, "faced": {}, "club": {}})
        wk = p["by_week"].setdefault(r["period"], {})
        wk[r["market"]] = float(r["value"])
        p["club"].setdefault(r["period"], canon(r["team"]))
        # WHO HE PLAYED, AND WHERE: the pick page labels each past game
        # "vs BOS" as every other league's does, and reads his games
        # against tonight's opponent.
        p["faced"].setdefault(r["period"], (canon(r["opponent"]), 1 if r["home"] in (1, True, "1") else 0))
        if p["starter"] is None and r["market"] == "min":
            p["starter"] = r["position"] == "S"
        # WHO STARTED EACH GAME (engine/nba/starters, 2026-11-04): the
        # starting five's news reads his starts over his last ten, and his
        # club's last five from them.
        if r["market"] == "min":
            p.setdefault("started", {})[r["period"]] = r["position"] == "S"
    for p in hist.values():
        weeks = sorted(p["by_week"], reverse=True)[:20]
        p["minutes"] = [p["by_week"][w].get("min", 0.0) for w in weeks]
        # The same minutes with each overtime game counted at regulation length: what the minutes base reads
        # (engine/nba/pipeline, step AJS). The NBA and college (step AJT), the leagues it was measured in.
        if sport in REGULATION and overtime_on():
            p["minutes_regulation"] = [round(m * regulation_share(club_minutes.get((p["club"].get(w), w)), sport), 2)
                                       for m, w in zip(p["minutes"], weeks)]
        p["dates"] = weeks                      # ISO dates, newest first
        # Which of those games are last season's, for the year of growth (step AKA). College only.
        if sport in GROWTH and seasons:
            from engine.seasons import season_of as _season_of
            _cur = max(seasons)
            p["older"] = [_season_of(sport, w) < _cur for w in weeks]
        p["starts"] = [bool((p.get("started") or {}).get(w)) for w in weeks]
        # Each of those games as stored, shot columns and all: the shooting
        # read rebuilds his points and threes from them (engine/nba/shooting).
        p["games"] = [p["by_week"][w] for w in weeks]
        p["opps"] = [p["faced"].get(w, ("", 1))[0] for w in weeks]
        p["homes"] = [p["faced"].get(w, ("", 1))[1] for w in weeks]
        for stat in ("pts", "reb", "ast", "fg3m"):
            p[stat] = [p["by_week"][w].get(stat, 0.0) for w in weeks]
        # PRA is the WNBA spec's headline tier-1 market and it needs no new
        # ingest — it is the sum of three columns we already store. Deriving
        # it here rather than fetching it also guarantees the history and
        # the line refer to the same three numbers.
        p["pra"] = [round(p["pts"][i] + p["reb"][i] + p["ast"][i], 1)
                    for i in range(len(weeks))]
        # The two-stat combos, the same way and for the same reason.
        from engine.hoops import COMBOS, COUNTS, carried
        for combo, (a, b) in COMBOS.items():
            p[combo] = [round(p[a][i] + p[b][i], 1) for i in range(len(weeks))]
        # Steals, blocks and turnovers: only his newest games whose box
        # stored them (`hoops.carried` — a missing row is not a zero), so
        # the list can be shorter than his minutes and lines up with them
        # game for game from the newest.
        if sport == "nba":
            games = [p["by_week"][w] for w in weeks]
            for stat in COUNTS:
                p[stat] = [games[i][stat] for i in range(carried(games, stat))]
            # The markets on trial, the same way (`hoops.TRIAL`): field goals and free throws made off the run of
            # his newest boxes that stored them, steals + blocks only where both parts are on file.
            from engine.hoops import TRIAL_COUNTS, TRIAL_SUMS
            for stat in TRIAL_COUNTS:
                p[stat] = [games[i][stat] for i in range(carried(games, stat))]
            for summed, parts in TRIAL_SUMS.items():
                n = min(carried(games, part) for part in parts)
                p[summed] = [round(sum(games[i][part] for part in parts), 1) for i in range(n)]
        p["season_means"] = season_means(sport, p["by_week"], max(seasons) if seasons else None)
    return hist, sorted(moved)


def season_means(sport: str, by_week: dict, season: int | None) -> dict:
    """``{market: mean}`` over every game of ``season`` in a player's history
    (``by_week``: {ISO date: {market: value}}), before the twenty are cut.

    THE SEASON TILE READS THE SEASON (step AFI, 2026-11-25). A card's Season tile
    averaged the twenty games the model reads, which run into last season in
    the autumn and stop being the season by December. Each market's mean is
    taken over this season's games: a summed market (PRA, the two-stat combos)
    from its parts, a count (steals, blocks, turnovers) over the games whose
    box stored it, never a missing row read as a zero."""
    from engine.hoops import COUNTS, SUMS
    from engine.seasons import season_of
    if season is None:
        return {}
    games = []
    for day, g in by_week.items():
        try:
            if season_of(sport, str(day)[:10]) == season:
                games.append(g)
        except (ValueError, IndexError):
            continue
    if not games:
        return {}
    out: dict = {}
    for stat in ("pts", "reb", "ast", "fg3m"):
        vals = [float(g.get(stat, 0.0) or 0.0) for g in games]
        out[stat] = round(sum(vals) / len(vals), 2)
    for combo, parts in SUMS.items():
        vals = [sum(float(g.get(x, 0.0) or 0.0) for x in parts) for g in games]
        out[combo] = round(sum(vals) / len(vals), 2)
    for stat in COUNTS:
        vals = [float(g[stat]) for g in games if g.get(stat) is not None]
        if vals:
            out[stat] = round(sum(vals) / len(vals), 2)
    return out


def current_teams(league: str, fetch=None, team_ids: dict | None = None) -> tuple[dict, list]:
    """``({normalized name: team}, [clubs that would not load])`` from ESPN's
    current rosters (`espnrosters.fetch_league`, the same six-hour cache the
    Rosters page reads), teams in this league's own abbreviations.

    A name on two rosters is left out — two men, or one caught mid-trade —
    so it can never move anybody; so is a club code the league's own map
    (`divisions.MAPS`) does not hold, because one alias the two feeds
    disagree on would otherwise set aside every game a whole club played.
    ``({}, [])`` when the feed cannot be read: every player then keeps the
    team of his newest game, which is what the board did before it asked."""
    from engine import divisions
    from engine.sources import espnrosters
    from engine.sources.oddsapi import normalize_name
    try:
        feed, missed = (fetch or (lambda: espnrosters.fetch_league(league, team_ids=team_ids)))()
    except Exception:                                       # noqa: BLE001
        return {}, []
    known = set(divisions.MAPS.get(league) or {})
    # College's codes are the scoreboard's own (`espnhoops.team_key`) and
    # are read back exactly as the board holds them: the pro leagues' alias
    # map upper-cases a code, which would turn a small school's
    # ``espn:{id}`` into a key nothing else uses.
    keep_code = league in espnrosters.BY_ID_ONLY
    seen: dict = {}
    out: dict = {}
    for team, people in (feed or {}).items():
        club = team if keep_code else divisions.canonical(league, team)
        for p in people or []:
            k = normalize_name(str(p.get("player") or ""))
            if k:
                seen[k] = seen.get(k, 0) + 1
                out[k] = club
    return ({k: t for k, t in out.items() if seen[k] == 1 and (not known or t in known)},
            list(missed or []))


def club_ids(games: list[dict]) -> dict:
    """``{club code: ESPN team id}`` for the clubs in ``games`` — the ids
    college's scoreboard carries (`espnhoops.parse_scoreboard`), which is
    how its rosters are asked for (`espnrosters.BY_ID_ONLY`)."""
    out: dict = {}
    for g in games or []:
        for side in ("home", "away"):
            if g.get(side) and g.get(f"{side}_id"):
                out[g[side]] = str(g[f"{side}_id"])
    return out


def board_assets(conn, league: str, team_ids: dict | None = None, fetch=None) -> dict:
    """``{player: {espn_id, headshot}}`` — the faces the board's cards wear.

    The stored table (`db.player_assets`, written by the box-score ingest)
    is keyed by sport and name alone. That is safe for a pro league and not
    for college, where Division I's five thousand men include namesakes on
    different schools: the later box score's photo would be the face of
    both. So for college the clubs' own current rosters — tonight's prop
    clubs, read by id on the six-hour cache `current_teams` just filled —
    go over the table, each photo ESPN's for that man on that roster.
    A roster that will not load leaves the table's faces as they were."""
    from engine.db import player_assets
    assets = dict(player_assets(conn, league) or {})
    if league != "cbb" or not team_ids:
        return assets
    from engine.sources import espnrosters
    try:
        feed, _missed = (fetch or (lambda: espnrosters.fetch_league(league, team_ids=team_ids)))()
    except Exception:                                       # noqa: BLE001
        return assets
    for people in (feed or {}).values():
        for p in people or []:
            name, shot = str(p.get("player") or ""), str(p.get("headshot") or "")
            if name and shot:
                # Re-inserted, not updated in place, so a spelling the table
                # also holds is found here first by the normalised join
                # (`pipeline._norm_index` keeps the LAST row per key).
                row = dict(assets.pop(name, None) or {}, headshot=shot)
                assets[name] = row
    return assets


#: ESPN designations that mean he is not playing tonight — the hoops twin of
#: `nhl_build.OUT_STATUSES`, with the NFL's DOUBTFUL (`rules.RULED_OUT`).
#: Anything else listed (Day-To-Day, Questionable, Probable, GTD) is a man
#: who may play: his number stands, and his picks wait for the lineup.
OUT_STATUSES = ("out", "doubtful", "suspension", "suspended", "injured reserve",
                "ir", "out for season", "inactive", "not with team")


#: Why a league's injury board came back with nobody on it this run: the read's error, or "" for a board that read and
#: lists nobody current (10 December 2026: both printed "Injury board unreadable", and the live college board said
#: ``injuries_read: false`` beside a feed that may simply have been quiet).
INJURY_READ_ERROR: dict = {}


def hoops_injuries(league: str, fetch=None) -> dict:
    """``{normalized name: {"player", "status", "injury"}}`` from ESPN's injury
    board for this league — the newest filing per player, no cleared-to-play
    notices; {} when the board cannot be read (a gap on our side, never a
    claim that everybody is healthy).

    THE ONE GAP WORTH MONEY (docs/WNBA_MODEL.md): "There is no availability
    feed for this league ... the model currently cannot see it." The feed
    existed all along — `espninjuries` carries both leagues for the
    Injuries page — and the build never read it. Two names alike keep the
    worse status: holding a healthy namesake costs a pick, missing a hurt
    one costs a bet."""
    from engine.sources import espninjuries as E
    from engine.sources.oddsapi import normalize_name
    try:
        rows = E.parse_injuries((fetch or (lambda: E.fetch_injuries(league)))())
    except Exception as exc:                                # noqa: BLE001
        INJURY_READ_ERROR[league] = f"{type(exc).__name__}: {exc}"[:160]
        return {}
    INJURY_READ_ERROR[league] = ""
    out: dict = {}
    for r in E.drop_stale_returns(E.current_rows(rows)):
        if E.is_return(r):
            continue
        k = normalize_name(str(r.get("player") or ""))
        status = str(r.get("status") or "").strip()
        if not k or not status:
            continue
        prev = out.get(k)
        if prev and prev["status"].lower() in OUT_STATUSES:
            continue
        out[k] = {"player": r["player"], "status": status, "injury": r.get("injury") or "",
                  # The blurb: under ESPN's "Day-To-Day" it keeps the league's own word for the game
                  # (engine/leaguereport.nba_word, step ABU).
                  **({"comment": r["comment"]} if r.get("comment") else {})}
    return out


def college_reports(injuries: dict, games: list, day: str) -> dict:
    """``injuries`` with the conferences' own reports for tonight's games over them (engine/cbbavail), only while
    QB_CBB_AVAIL is on. Never raises: what went wrong is printed and ESPN's list stands."""
    try:
        from engine import cbbavail
        if cbbavail.mode() != "on":
            return injuries
        injuries, n = cbbavail.overlay(injuries, games, day)
        print(f"  College availability reports: {n['schools']} school(s) filed for tonight, {n['listed']} man/men "
              f"listed ({n['out']} out), {n['cleared']} cleared")
    except Exception as exc:                                # noqa: BLE001
        print(f"  ⚠️  college availability reports skipped: {type(exc).__name__}: {exc}")
    return injuries


#: How recently an absent man must have played for his absence to be news:
#: within his club's last few games. One out since February is already in
#: every teammate's recent games, and saying "out tonight" on their cards
#: night after night would be noise dressed as a read.
NEW_ABSENCE_GAMES = 3


def _recent_days(hist: dict) -> dict:
    """{team: the days of its newest NEW_ABSENCE_GAMES games} in the history."""
    recent: dict = {}
    for h in hist.values():
        recent.setdefault(h["team"], set()).update((h.get("by_week") or {}).keys())
    return {t: set(sorted(d, reverse=True)[:NEW_ABSENCE_GAMES]) for t, d in recent.items()}


def absences(hist: dict, injuries: dict) -> dict:
    """``{team: [(player, minutes a game), ...]}`` — tonight's ruled-out men on
    each club who played in one of its last `NEW_ABSENCE_GAMES` games, the
    biggest role first."""
    from engine.sources.oddsapi import normalize_name
    recent = _recent_days(hist)
    out: dict = {}
    for name, h in hist.items():
        inj = injuries.get(normalize_name(name))
        if not inj or inj["status"].strip().lower() not in OUT_STATUSES:
            continue
        if not recent.get(h["team"], set()) & set((h.get("by_week") or {}).keys()):
            continue
        mins = [float(m) for m in (h.get("minutes") or [])[:10]]
        if mins:
            out.setdefault(h["team"], []).append((name, sum(mins) / len(mins)))
    for team in out:
        out[team].sort(key=lambda t: -t[1])
    return out


def maybes(hist: dict, injuries: dict, day: str = "") -> dict:
    """``{team: (player, minutes a game, status word)}``: each club's biggest rotation man who may sit tonight, as a
    basketball report's "If he sits" says him (engine/leaguereport.basketball_maybes, which reads his blurb for the
    game's word: the report's words only, never the board's hold, which reads ESPN's own status)."""
    from engine.leaguereport import basketball_maybes
    return basketball_maybes(hist, injuries, day, _recent_days(hist))


def _team_rows(hist: dict, team: str, since: str) -> list[dict]:
    """The logs' rows for one club from ``since`` on, rebuilt from the history
    already read — `engine.nba.onoff`'s input, with no second query."""
    return [{"team": team, "period": d, "player": name, "market": m, "value": v}
            for name, h in hist.items() if h.get("team") == team
            for d, stats in (h.get("by_week") or {}).items() if d >= since
            for m, v in stats.items()]


def lineup_card(player: str, market: str, team: str, gone: dict, hist: dict,
                cache: dict | None = None) -> dict | None:
    """What a teammate's absence means for this prop, as the teammate card
    every league's pick draws (the NFL's engine/teammates shape: ``{team,
    out, headline, applied, note}``), or None with nobody out.

    EVIDENCE ONLY. The minutes model has a slot for the minutes a vacancy
    opens (`project_minutes(vacancy_minutes=...)`) and nothing fills it:
    moving the number is a pricing change, and redistribution measured by
    `engine/nba/onoff` has not passed the edge test. So the card says who
    is out and what the logs show when he sat — counted only from his first
    game for this club, so the games before he arrived are not "sat"."""
    from engine.nba import onoff
    away = [(n, m) for n, m in (gone or {}).get(team, []) if n != player]
    if not away:
        return None
    names = ", ".join(f"{n} ({m:.0f} min a game)" for n, m in away[:3])
    card = {"team": team, "out": [n for n, _m in away[:3]], "applied": 1.0,
            "headline": f"Out tonight: {names}",
            "note": ("Shown for you. Those minutes go to the rest of the rotation; our minutes "
                     "model does not move for it, and the book's line may already have.")}
    stat = market if market in onoff.STATS else None
    if stat is None:
        return card
    big = away[0][0]
    key = (team, big, stat)
    cache = {} if cache is None else cache
    if key not in cache:
        first = min((hist.get(big) or {}).get("by_week") or {"": None})
        cache[key] = onoff.inheritance(_team_rows(hist, team, first), team, big, stat)
    res = cache[key]
    b = (res.get("beneficiaries") or {}).get(player)
    if res.get("enough") and b:
        label = {"pts": "points", "min": "minutes", "reb": "rebounds", "ast": "assists",
                 "fg3m": "threes"}[stat]
        card["note"] += (f" In the {res['n_out']} games {big} missed, {player} took "
                         f"{b['without']:.0%} of the team's {label}, against {b['with']:.0%} "
                         f"with {big} on the floor ({b['n_without']} and {b['n_with']} games).")
    return card


def vacancy_for(player: str, team: str, gone: dict, hist: dict, listed: dict, k: float,
                tune=None, cache: dict | None = None) -> float:
    """The minutes tonight's absences open for ``player`` (engine/nba/vacancy):
    ``k`` × the ruled-out regulars' usual minutes, shared over his club's
    rotation — the men who played in its last `NEW_ABSENCE_GAMES` games and
    are not ruled out — by the room each has to play more (`vacancy.weight`,
    measured 2026-11-04). 0.0 with ``k`` 0 (the verdict has not held) or
    nobody out, so the slot stays empty."""
    away = (gone or {}).get(team) or []
    if not k or not away:
        return 0.0
    cache = {} if cache is None else cache
    if team not in cache:
        from engine.nba.vacancy import shares
        rotation = _rotation(team, hist, listed, {n for n, _m in away}, tune)
        cache[team] = shares(sum(m for _n, m in away), rotation, k)
    return float(cache[team].get(player) or 0.0)


def _rotation(team: str, hist: dict, listed: dict, out: set, tune=None,
              extra: tuple = ()) -> dict:
    """``{player: base minutes}`` — his club's rotation tonight: the men who
    played in its last `NEW_ABSENCE_GAMES` games and are neither in ``out``
    nor ruled out, with three or more games; plus the men in ``extra``."""
    from engine.nba.minutes import base_minutes, role_minutes
    from engine.hoops import NBA
    days = set()
    for h in hist.values():
        if h.get("team") == team:
            days.update((h.get("by_week") or {}).keys())
    recent = set(sorted(days, reverse=True)[:NEW_ABSENCE_GAMES])
    rotation = {}
    for name, h in hist.items():
        if h.get("team") != team or name in out:
            continue
        if str((listed.get(name) or {}).get("status") or "").strip().lower() in OUT_STATUSES:
            continue
        if name not in extra and not recent & set((h.get("by_week") or {}).keys()):
            continue
        mins = [float(m) for m in (h.get("minutes") or [])]
        if len(mins) < 3:
            continue
        rotation[name] = base_minutes(role_minutes(mins)[0], tune or NBA) or 0.0
    return rotation


# --- THE ROTATION'S NEWS (2026-11-04; engine/nba/minutes, hoops.NBA) ----------
# Measured on two full seasons, each rule's bar written before its run: a
# man's first game back plays light (by how many games he missed), so does
# his second after a longer absence, and a regular's return takes minutes
# back from the men who covered for him. These read who missed what from
# the logs the board already holds.

def club_days(hist: dict, before: str) -> dict:
    """``{team: [the club's game dates before ``before``, newest first]}`` —
    the union of its men's logged games (a club game that none of tonight's
    roster played in is the only one this can miss)."""
    days: dict = {}
    for h in hist.values():
        for d in (h.get("by_week") or {}):
            if str(d) < before:
                days.setdefault(h.get("team"), set()).add(str(d))
    return {t: sorted(ds, reverse=True) for t, ds in days.items()}


def return_read(h: dict, days: list, before: str) -> tuple:
    """``(missed, second_back)`` for one man: how many of his club's games
    in a row he missed before tonight (None for a man with no game for it),
    and whether tonight is his second game back after missing
    `RETURN_MISSED` or more — `engine/nba/minutes.back_multiplier`'s
    inputs. A game he logged with no minutes is a game he missed."""
    from engine.nba.minutes import RETURN_MISSED
    played = {str(d) for d, s in (h.get("by_week") or {}).items()
              if str(d) < before and float((s or {}).get("min", 1.0) or 0.0) > 0}
    if not played or not days:
        return None, False
    missed = 0
    for d in days:
        if d in played:
            break
        missed += 1
    else:
        return None, False
    if missed:
        return missed, False
    run = 0
    for d in days[1:]:
        if d in played:
            break
        run += 1
    else:
        return 0, False
    return 0, run >= RETURN_MISSED


def returning(hist: dict, days_by_team: dict, before: str, listed: dict,
              priced: set) -> dict:
    """``{team: [(player, usual minutes), ...]}`` — tonight's RETURNING
    REGULARS: a man of `RETURN_REGULAR_MIN` or more minutes a game over his
    last ten for the club, back from missing `RETURN_MISSED` or more of its
    games in a row, whom a book prices tonight (the books post a man they
    expect to play) and no injury report rules out."""
    from engine.nba.minutes import RETURN_MISSED, RETURN_REGULAR_MIN
    out: dict = {}
    for name, h in hist.items():
        if name not in priced:
            continue
        if str((listed.get(name) or {}).get("status") or "").strip().lower() in OUT_STATUSES:
            continue
        missed, _second = return_read(h, days_by_team.get(h.get("team")) or [], before)
        if not missed or missed < RETURN_MISSED:
            continue
        mins = [float(m) for m in (h.get("minutes") or [])[:10]]
        if len(mins) < 3 or sum(mins) / len(mins) < RETURN_REGULAR_MIN:
            continue
        out.setdefault(h["team"], []).append((name, round(sum(mins) / len(mins), 1)))
    return out


def return_for(player: str, team: str, back: dict, hist: dict, listed: dict,
               share: float, tune=None, cache: dict | None = None) -> float:
    """The minutes tonight's returning regulars take back from ``player``:
    ``share`` x their usual minutes, split over his club's rotation (the
    returning men counted in it) by each man's base minutes — the vacancy
    rule run backwards (engine/nba/vacancy.shares). 0.0 for a returning
    man himself, with nobody back, or with ``share`` 0."""
    mine = (back or {}).get(team) or []
    if not share or not mine or player in {n for n, _m in mine}:
        return 0.0
    cache = {} if cache is None else cache
    if team not in cache:
        from engine.nba.vacancy import shares
        names = tuple(n for n, _m in mine)
        rotation = _rotation(team, hist, listed, set(), tune, extra=names)
        # By base minutes, as the return was measured (2026-11-04); the
        # vacancy itself shares by room (engine/nba/vacancy.weight).
        cache[team] = shares(sum(m for _n, m in mine), rotation, share, rule="base")
    return float(cache[team].get(player) or 0.0)


def scout_context(player: str, market: str, h: dict, spread, total, rest, missed,
                  gone: dict, back: dict, league: str, season: int, total_norm=None) -> dict:
    """The side-free facts engine/nba/scout's flags read for one prop: his
    club's spread (negative = favoured) and the game total, tonight's rest,
    his last ten in the market and in minutes, his games for the club this
    season, whether he missed its last game, and whether a regular
    teammate sits (24+ minutes a game, ruled out) or returns tonight. The
    league picks whose thresholds and verdicts the flags take, and college
    reads its fast and slow games against the league's usual total."""
    from engine.nba import window as _w
    from engine.nba.minutes import RETURN_REGULAR_MIN
    team = h.get("team")
    games = None
    if season:
        try:
            games = _w.this_season(h.get("dates"), league, season)
        except Exception:                                   # noqa: BLE001
            games = None
    return {"league": league, "total_norm": total_norm,
            "starter": bool(h.get("starter")), "spread": spread, "total": total, "rest": rest,
            "values": [float(v) for v in (h.get(market) or [])[:10]],
            "minutes": [float(m) for m in (h.get("minutes") or [])[:10]],
            "games_season": games, "missed_last": bool(missed),
            "mate_out": any(m >= RETURN_REGULAR_MIN for n, m in (gone or {}).get(team, []) if n != player),
            "mate_back": any(n != player for n, _m in (back or {}).get(team, []))}


def lineup_note(player: str, market: str, team: str, gone: dict, hist: dict,
                cache: dict | None = None) -> str:
    """The teammate card as one sentence, for the Edge card's context."""
    c = lineup_card(player, market, team, gone, hist, cache)
    if not c:
        return ""
    return f"{c['headline']}. {c['note'].replace('Shown for you. ', '')}"


def _ctx_layoff(dates, game_date: str):
    """Days since this player's team last played, for the layoff rule."""
    try:
        from engine.nba.context import layoff_days
        return layoff_days(dates, game_date)
    except Exception:                                       # noqa: BLE001
        return None


def schedule_density(schedule_days: dict, team: str, date: str) -> dict:
    """§6 — how compressed this team's last week has been.

    A ~44-game season inside ~4.5 months makes the WNBA schedule denser
    than the NBA's, and density is the part that survived charter flights:
    raw travel matters less now, games-per-days still matters.
    """
    import datetime as _d
    try:
        d0 = _d.date.fromisoformat(date)
    except ValueError:
        return {"rest": "1day", "games_in_4": 0, "games_in_6": 0, "rest_days": None}
    played = set()
    for offset in range(1, 7):
        day = (d0 - _d.timedelta(days=offset)).isoformat()
        for g in schedule_days.get(day, []):
            if team in (g.get("home"), g.get("away")):
                played.add(offset)
    in_4 = sum(1 for o in played if o <= 3)
    in_6 = sum(1 for o in played if o <= 5)
    # The days since the club's last game, 1 the night before (7: none in
    # the six read), journaled with each pick so the record can be sliced by
    # it (engine/losspatterns.rest_band).
    return {"rest": rest_from(played), "games_in_4": in_4 + 1, "games_in_6": in_6 + 1,
            "rest_days": min(played) if played else 7}


def rest_from(played: set) -> str:
    """A rest category from the days before a game the club played on (1 =
    the night before, up to 6): `schedule_density`'s names, for tonight and
    for every game in a man's history alike (`history_context`)."""
    in_4 = sum(1 for o in played if o <= 3)
    in_6 = sum(1 for o in played if o <= 5)
    if 1 in played:
        return "3in4" if in_4 >= 2 else "b2b_home"
    if in_6 >= 3:
        return "4in6_road"
    if not played:
        return "2plus"
    return "1day"


#: How many of the league's latest finals the scoring norm averages, and
#: the fewest it will read one from (`total_norm`).
NORM_FINALS = 200
NORM_MIN_FINALS = 50


def total_norm(conn, sport: str, date: str):
    """The league's average total over its latest finals before ``date``,
    the norm tonight's total is read against (engine/nba/context.env_factor),
    or None with fewer than NORM_MIN_FINALS stored."""
    try:
        rows = conn.execute("SELECT home_score + away_score FROM games WHERE sport=? AND period < ? "
                            "AND home_score IS NOT NULL AND away_score IS NOT NULL "
                            "AND home_score + away_score > 0 ORDER BY period DESC LIMIT ?",
                            (sport, date, NORM_FINALS)).fetchall()
    except Exception:                                       # noqa: BLE001 — no games table
        return None
    totals = [float(r[0]) for r in rows if r[0] is not None]
    if len(totals) < NORM_MIN_FINALS:
        return None
    return round(sum(totals) / len(totals), 1)


def history_context(conn, sport: str, hist: dict) -> None:
    """Each game in a man's history, as the minutes model needs to read it
    back (engine/nba/minutes.context_norms): his club's final margin in it
    (positive when it won), its rest category and its total (step ALB),
    onto ``hist`` as ``margins``, ``rests`` and ``totals``, aligned with
    his minutes, newest first, None
    where the games table holds no such game. The game is found by its date
    and his opponent, so a man who changed clubs inside the window is read
    against the club he played for. One read of the league's finals."""
    import datetime as _d
    from engine import divisions
    dates = sorted({str(d)[:10] for h in hist.values() for d in h.get("dates") or []})
    if not dates:
        return
    try:
        start = (_d.date.fromisoformat(dates[0]) - _d.timedelta(days=6)).isoformat()
        rows = conn.execute("SELECT period, home, away, home_score, away_score FROM games "
                            "WHERE sport=? AND period BETWEEN ? AND ?", (sport, start, dates[-1])).fetchall()
    except Exception:                                       # noqa: BLE001 — no games table, no context
        return
    canon = (lambda t: divisions.canonical(sport, t or "")) if sport == "nba" else (lambda t: t or "")
    game: dict = {}                      # (club, date) -> (the other club, the club's margin or None, the total)
    played: dict = {}                    # club -> its game dates
    for r in rows:
        day, home, away = str(r[0])[:10], canon(r[1]), canon(r[2])
        margin = total = None
        if r[3] is not None and r[4] is not None:
            margin = float(r[3]) - float(r[4])
            total = float(r[3]) + float(r[4])
        game[(home, day)] = (away, margin, total)
        game[(away, day)] = (home, None if margin is None else -margin, total)
        played.setdefault(home, set()).add(day)
        played.setdefault(away, set()).add(day)
    for h in hist.values():
        margins, rests, totals = [], [], []
        for i, d in enumerate(h.get("dates") or []):
            day = str(d)[:10]
            opps = h.get("opps") or []
            club, margin, total = None, None, None
            if i < len(opps) and (canon(opps[i]), day) in game:
                club, opp_margin, total = game[(canon(opps[i]), day)]
                margin = None if opp_margin is None else -opp_margin
            margins.append(margin)
            totals.append(total)
            if club is None:
                rests.append(None)
                continue
            d0 = _d.date.fromisoformat(day)
            seen = played.get(club, set())
            rests.append(rest_from({o for o in range(1, 7)
                                    if (d0 - _d.timedelta(days=o)).isoformat() in seen}))
        # THE TOTALS HIS GAMES PLAYED AT (step ALB): college points and assists read tonight's total against them.
        h["margins"], h["rests"], h["totals"] = margins, rests, totals


def schedule_fit(density: dict) -> float:
    """0-1 for the §8 grade: a rested team is a clean spot, a team on its
    third game in four nights is not."""
    return {"2plus": 1.0, "1day": 0.85, "b2b_home": 0.55,
            "3in4": 0.4, "4in6_road": 0.35}.get(density.get("rest"), 0.7)


def defense_ratings(conn, sport: str) -> dict:
    """{team: points allowed per game} — the only matchup read the ingested
    data actually supports.

    The spec asks for points allowed PER POSSESSION and is right that
    per-game is pace-polluted. We do not ingest possessions, so this is
    labelled as what it is and scored as a directional input rather than
    the headline — which is also what §6 says to do with small-sample
    defensive splits.
    """
    rows = conn.execute(
        "SELECT home, away, home_score, away_score FROM games "
        "WHERE sport=? AND home_score IS NOT NULL", (sport,)).fetchall()
    agg: dict = {}
    for r in rows:
        agg.setdefault(r["home"], [0.0, 0]);  agg[r["home"]][0] += float(r["away_score"]); agg[r["home"]][1] += 1
        agg.setdefault(r["away"], [0.0, 0]);  agg[r["away"]][0] += float(r["home_score"]); agg[r["away"]][1] += 1
    return {t: round(pa / n, 2) for t, (pa, n) in agg.items() if n >= 5}


def matchup_fit(defense: dict, opponent: str) -> float:
    """0-1: is this a defence worth attacking? Half when we can't tell."""
    if not defense or opponent not in defense:
        return 0.5
    vals = sorted(defense.values())
    rank = sum(1 for v in vals if v < defense[opponent]) / max(1, len(vals) - 1)
    # Leakier defence (higher points allowed) = better spot for an Over.
    return round(0.35 + 0.5 * rank, 3)


#: HOW MANY COLLEGE GAMES A BUILD PRICES PLAYERS FOR — the month's plan's
#: cap on one pull (`oddsplan.PULL_CAP["cbb"]`), so the history read, the
#: props and the paid pull cover the same games. ``QB_CBB_PROP_GAMES`` moves it.
#: EIGHT SINCE STEP AER (25 November 2026; Ethan's decision A, "A, yes more"):
#: five until then, when a game was priced at 13 credits. The feed bills about
#: 9 (`oddsbudget.measured_price`), so eight games a pull are fully funded in
#: every month of the plan (ten would be 91% funded in December); the build's
#: game-night time came down from about 415 seconds (steps AEO to AEQ) to make
#: room for the reads.
CBB_PROP_GAMES = 8


def college_board_games(games: list[dict], cap: int | None = None) -> list[dict]:
    """The college games a build prices players for: the ones still to tip,
    the ranked and power-conference games first (`cbbteams.priority`), at
    most ``cap``.

    WHY NOT EVERY GAME. A college night is 60 to 150 games; the books post
    player props on the ranked teams and the power conferences, and a paid
    pull buys a game at a time (`oddsbudget.EVENT_CREDITS`). The history read
    and the projections follow the same games, so the build's time and the
    month's credits go where a price can exist. A game under way is never
    bought: its pre-game number is gone."""
    import os
    from engine.cbbteams import priority
    if cap is None:
        try:
            cap = int(os.environ.get("QB_CBB_PROP_GAMES", "") or CBB_PROP_GAMES)
        except ValueError:
            cap = CBB_PROP_GAMES
    ahead = [g for g in games or [] if (g.get("state") or "scheduled") == "scheduled"]
    return sorted(ahead, key=priority)[:max(0, cap)]


def college_lookup(games: list[dict]) -> dict:
    """``{loose name: code}`` for joining a book's college team names to the
    slate (`oddsapi._slate_resolver`): each side's full name, school, short
    name and code (`cfbdata.name_key`). Never the bare nickname — a dozen
    Division I schools are the Wildcats."""
    from engine.sources.cfbdata import name_key
    out: dict = {}
    for g in games or []:
        for side in ("home", "away"):
            code = g.get(side)
            if not code:
                continue
            info = g.get(f"{side}_info") or {}
            for variant in (g.get(f"{side}_name"), info.get("name"), info.get("loc"),
                            info.get("short"), info.get("abbr")):
                k = name_key(str(variant or ""))
                if k:
                    out.setdefault(k, code)
    return out


def best_two_way(lines) -> tuple | None:
    """(line, over_odds, under_odds, over_book, under_book): the most-quoted line value (among FanDuel's and
    DraftKings' wherever either posts the prop, `engine.odds.main_number`), best Over and best Under across books.

    EACH SIDE NAMES ITS OWN BOOK (8 December 2026). The card named the Over's book on an Under pick too, beside the
    Under's price from whichever book paid most for it: "DraftKings -105" on a price FanDuel was quoting."""
    by_line: dict = {}
    for ln in lines:
        if ln.over_odds and ln.under_odds:
            by_line.setdefault(ln.line, []).append(ln)
    if not by_line:
        return None
    from engine.odds import bettable_lines, main_number
    line, quotes = main_number(by_line, key=lambda kv: len(kv[1]))
    # The book named here is the one the card tells a reader to go to, so
    # the sharp reference is dropped before the shop — see
    # `engine.odds.bettable_lines`, and the fallback there for a line
    # only the sharp book quotes.
    quotes = bettable_lines(quotes)
    over = max(quotes, key=lambda l: l.over_odds)
    under = max(quotes, key=lambda l: l.under_odds)
    return line, over.over_odds, under.under_odds, over.book, under.book


def diagnose(league: str, date: str) -> None:
    """Why does this board have no props? Answer it with counts, not guesses.

    Every prop here is projected from stored player game logs, and the query
    that finds them is narrow on purpose — this sport, these teams, these
    seasons. Any one of the three failing produces the same symptom: a slate
    with games on it and nothing to bet. From the outside those look
    identical, and from the terminal they were invisible.

    So print each filter and what survives it. The line that drops to zero
    is the answer.
    """
    from engine.seasons import recent_seasons
    if league == "wnba":
        from engine.sources.wnbaespn import fetch_schedule, parse_schedule_day
    elif league == "cbb":
        from engine.sources.cbbespn import fetch_schedule, parse_schedule_day
    else:
        from engine.sources.nbaespn import fetch_schedule, parse_schedule_day

    L = league.upper()
    print(f"\n{L} prop diagnosis for {date}")
    try:
        games = parse_schedule_day(fetch_schedule(), date)
    except DataUnavailable as exc:
        print(f"  Schedule            UNREACHABLE — {exc}")
        print(f"  Nothing downstream can work without it. Fix the feed first.")
        return
    print(f"  Schedule            {len(games)} game(s)"
          + (": " + ", ".join(f"{g['away']}@{g['home']}" for g in games[:6])
             if games else " — nothing scheduled, so no props is correct"))
    if not games:
        return

    teams = {t for g in games for t in (g["home"], g["away"])}
    seasons = recent_seasons(league, date)
    print(f"  Teams tonight       {', '.join(sorted(teams))}")
    print(f"  Seasons queried     {seasons}")

    conn = connect()
    total = conn.execute("SELECT COUNT(*) FROM player_game_logs WHERE sport=?",
                         (league,)).fetchone()[0]
    print(f"  Logs in DB          {total:,} row(s) for {league}")
    if not total:
        print(f"  ✗ No player logs at all. Fix: python3 ingest.py {league} "
              f"--seasons 2021-2026")
        return

    by_season = conn.execute(
        "SELECT season, COUNT(*) n FROM player_game_logs WHERE sport=? "
        "GROUP BY season ORDER BY season", (league,)).fetchall()
    print("    by season         "
          + " · ".join(f"{r['season']}: {r['n']:,}" for r in by_season))
    in_window = sum(r["n"] for r in by_season if r["season"] in seasons)
    if not in_window:
        print(f"  ✗ Logs exist, but NONE in the seasons this board reads "
              f"({seasons}). The ingest and the query disagree about which "
              f"year these games belong to.")
        return

    codes = {r["team"] for r in conn.execute(
        "SELECT DISTINCT team FROM player_game_logs WHERE sport=? "
        "AND season IN (%s)" % ",".join("?" * len(seasons)),
        (league, *seasons))}
    print(f"    team codes seen   {', '.join(sorted(codes))}")
    hit, miss = teams & codes, teams - codes
    print(f"  Team-code match     {len(hit)} of {len(teams)} tonight's teams "
          f"appear in the logs")
    if miss:
        print(f"  ✗ No logs under: {', '.join(sorted(miss))}")
        print(f"    The schedule feed and the ingest are naming the same "
              f"clubs differently, so the query matches nothing. This is a "
              f"code fix, not an ingest — nothing you re-run will help.")
        if not hit:
            return

    hist = player_history(conn, teams, sport=league, seasons=seasons)
    ready = [p for p, h in hist.items() if len(h["minutes"]) >= 3]
    print(f"  Players found       {len(hist)}")
    print(f"  With 3+ games       {len(ready)}")
    print(f"  Props buildable     {len(ready) * len(slate_markets(league))}")
    if not ready and hist:
        print(f"  ✗ Players are in the logs but none has three games in "
              f"{seasons} — too early in the season to project anyone.")
    elif ready and not miss:
        print(f"  ✓ The history is fine. If the board is still empty, the "
              f"props are being built and then filtered — check the gate "
              f"census under \"Where tonight's props died\" on the page.")
    elif ready:
        # Partial match. Saying "the history is fine" here would contradict
        # the ✗ three lines up, and a report that argues with itself is
        # worse than one that says nothing.
        print(f"  ⚠️  Only the matched teams can be priced — tonight's board "
              f"will be missing every player on {', '.join(sorted(miss))}.")


#: How far back to look before calling an empty date the offseason. Wide
#: enough to span an All-Star break, which is the longest gap a running
#: hoops season produces.
LOOKBACK_DAYS = 10


def _recent_slate(args, tune) -> tuple[int, bool]:
    """``(games found, did we manage to look)`` over the days before this.

    THE SECOND VALUE IS THE POINT, and it is the same distinction
    `cfb_build._recent_games` had to learn: "we looked and the league is
    dormant" and "we could not look" are different facts, and only the
    first is the offseason. A fetch that fails must not publish a claim
    about the league on the strength of our own failure.
    """
    import datetime as _d
    try:
        day = _d.date.fromisoformat(args.date)
    except ValueError:
        return 0, False
    # IMPORTED HERE, per league, because `main()` does the same and these
    # names exist nowhere else. The first cut of this function called
    # `parse_schedule_day` as though it were module-level — it is not,
    # and that is the same scoping mistake that had just been fixed one
    # file over. A test caught it; nothing in the source would have.
    league = getattr(args, "league", "nba")
    try:
        if league == "wnba":
            from engine.sources.wnbaespn import (fetch_schedule,
                                                 parse_schedule_day)
        elif league == "cbb":
            from engine.sources.cbbespn import (fetch_schedule,
                                                parse_schedule_day)
        else:
            from engine.sources.nbaespn import (fetch_schedule,
                                                parse_schedule_day)
    except Exception:                                      # noqa: BLE001
        return 0, False
    found, looked = 0, 0
    for n in range(1, LOOKBACK_DAYS + 1):
        past = (day - _d.timedelta(days=n)).isoformat()
        try:
            rows = parse_schedule_day(fetch_schedule(), past)
        except Exception:                                  # noqa: BLE001
            continue
        looked += 1
        found += len(rows or [])
    return found, bool(looked)


def _live_block(g: dict) -> dict | None:
    """The shared `live` shape every other board emits, from `gameStatus`.

    None when the game has not started, because a `live` block that says
    "scheduled" is indistinguishable from one the build forgot to fill —
    and the site's own empty check is what draws the pre-game card.
    """
    # TWO FEED SHAPES, ONE BLOCK. The NBA's CDN speaks numeric
    # `gameStatus` (1 scheduled, 2 live, 3 final); the WNBA path now
    # rides ESPN's scoreboard, whose rows carry a string `state` and a
    # separate running score. This function read only the number — so
    # after the ESPN parser learned to say "live", every WNBA game still
    # arrived here as None-status and rendered as not started. The
    # comment above already says it: nothing carried it the last two
    # inches. This was the second inch.
    status = g.get("status")
    if status == 2 or g.get("state") == "live":
        state = "live"
    elif status == 3 or g.get("state") == "final" or g.get("completed"):
        state = "final"
    else:
        return None
    if state == "final":
        home, away = g.get("home_score"), g.get("away_score")
    else:
        # The running score where the feed carries one (ESPN does;
        # Scalpy's schedule does not). `home_score` stays final-only on
        # the ESPN rows so settlement cannot read a third-quarter score
        # as a result — the live pair is the display copy.
        home = g.get("live_home_score", g.get("home_score"))
        away = g.get("live_away_score", g.get("away_score"))
    return {"state": state, "home_score": home, "away_score": away,
            # ESPN carries a clock ("Q3 4:21"); Scalpy's schedule feed
            # does not, and an invented one is worse than none: the card
            # falls back to the state word rather than printing "Q1
            # 12:00" for a game in the fourth.
            "detail": (g.get("clock") or
                       ("final" if state == "final" else "in progress"))}


def _board_lines_cached(league: str) -> bool:
    """Is a whole-slate game-lines payload on disk to read for free?

    The pacer decides whether to BUY one (`--board-odds`); this decides
    whether there is one to LOOK AT — nfl_build's `_with_board_cache`, for
    the payload `oddsapi.apply_board_lines_to_slate` writes ("lines" tag)."""
    try:
        from engine.sources.fetch import CACHE_DIR
        return (CACHE_DIR / f"odds_board_{league}_lines.json").is_file()
    except Exception:                                         # noqa: BLE001
        return False


#: A Division I school plays about thirty stored games a season, a school from below one to three of them: this many
#: in a season (or either of the two before) puts a school among college basketball's own for the Team shapes radar.
CBB_SHAPE_GAMES = 15


def keep_pregame(out: dict, public_path, date) -> str:
    """A started game keeps the pregame Matchup scan the last board gave it, and the board keeps the league's Team
    shapes, when this build made neither. One line for the build log, "" when nothing was kept; never raises.

    PAST THE LAST TIP (step ADW, 2026-11-24). College basketball's slate section runs only while a game the board
    prices is still to tip (`college_board_games`), and it is where the scan, its player reads and the Team shapes
    are made: at 00:18 on 24 November the board still carried Monday's 46 games and not one tape, read or shape,
    so every finished college game page had lost its Matchup scan and its radar while the NBA's finished games kept
    theirs. Both are pregame things, so the last board's stand: read from the private copy (`gate.board_source`;
    the public one has the reads taken out), the same slate's only, and never over anything this build made."""
    import json as _json
    try:
        from engine.gate import board_source
        with open(board_source(public_path), encoding="utf-8") as fh:
            prev = _json.load(fh)
    except Exception:                                        # noqa: BLE001
        return ""
    if not isinstance(prev, dict) or str(prev.get("date") or "") != str(date or ""):
        return ""
    tapes = {f"{g.get('away')}@{g.get('home')}": g["nba_tape"] for g in prev.get("games") or []
             if isinstance(g, dict) and g.get("nba_tape")}
    reads = prev.get("scan_reads") if isinstance(prev.get("scan_reads"), dict) else {}
    n = nr = 0
    for gd in out.get("games") or []:
        k = f"{gd.get('away')}@{gd.get('home')}"
        kept_tape = False
        if not gd.get("nba_tape") and tapes.get(k):
            gd["nba_tape"] = tapes[k]
            n += 1
            kept_tape = True
        # THE READS ON THEIR OWN (step AHS, 26 November 2026). At 04:41 UTC the college board carried player reads
        # for 3 of the night's 69 games: every game had a tape (the box's own tale of the tape, made for every game),
        # so the tape test above kept nothing and the 63 finished games' reads went with it, while the 3 games still
        # to tip had this build's. A game that has begun keeps the last board's reads when this build made none.
        begun = bool((gd.get("live") or {}).get("state"))
        if reads.get(k) and k not in (out.get("scan_reads") or {}) and (kept_tape or begun):
            out.setdefault("scan_reads", {})[k] = reads[k]
            nr += 1
    shapes = False
    if not out.get("team_shapes") and prev.get("team_shapes"):
        out["team_shapes"] = prev["team_shapes"]
        out["team_shapes_season"] = prev.get("team_shapes_season")
        shapes = True
    if not (n or nr or shapes):
        return ""
    bits = (([f"{n} started game(s)' pregame scan"] if n else [])
            + ([f"{nr} game(s)' player reads"] if nr and nr != n else [])
            + (["the team shapes"] if shapes else []))
    return "Kept from the last board: " + " and ".join(bits)


#: The night's Most Likely board as the page reads it (step ADZ).
LIKELY_KEYS = ("most_likely", "likely_board", "board_shelves", "likely_census")


def keep_likely(out: dict, public_path, date) -> str:
    """The night's Most Likely board, kept past the last tip, when this build made none. One line for the build log,
    "" when nothing was kept; never raises.

    THE PICKS, LIKE THE SCAN (step ADZ, 2026-11-24). After college basketball's last tip its build makes no Most
    Likely board (`likely_census` is the mark of one made), so its Home tab dropped "Qellys' top picks" altogether
    while the NBA's, whose board keeps its night, said the picks were under way or decided. The last board's stands,
    from the private copy, for the same slate only: its picks were chosen and journaled by the build that made it.
    Called just before the publish, after the Pick of the Day and its relock, so nothing that chooses or journals a
    pick reads it."""
    if "likely_census" in out:
        return ""
    import json as _json
    try:
        from engine.gate import board_source
        with open(board_source(public_path), encoding="utf-8") as fh:
            prev = _json.load(fh)
    except Exception:                                        # noqa: BLE001
        return ""
    if not isinstance(prev, dict) or str(prev.get("date") or "") != str(date or "") or "likely_census" not in prev:
        return ""
    for k in LIKELY_KEYS:
        if k in prev:
            out[k] = prev[k]
    n = len(out.get("most_likely") or [])
    return f"Kept from the last board: the night's Most Likely board ({n} pick(s))"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("date", nargs="?",
                    default=datetime.date.today().isoformat())
    ap.add_argument("--odds", action="store_true",
                    help="buy fresh odds for this slate (spends API credits)")
    ap.add_argument("--cached-odds", action="store_true",
                    help="use the odds already on disk — no purchase")
    # The live line on its own budget lane (launch.NBA_LINES_CLOCK /
    # WNBA_LINES_CLOCK): one board pull for the slate while a game is live.
    ap.add_argument("--live-lines", action="store_true",
                    help="pull the in-play line for live games (its own budget lane)")
    # The game lines on their own (launch.NBA_BOARD_CLOCK): the whole slate's
    # moneyline, spread and total in one three-credit request, for a night the
    # props pull is declined. A cached copy is read free on every build.
    ap.add_argument("--board-odds", action="store_true",
                    help="buy the slate's game lines in one request (spends three API credits)")
    ap.add_argument("--out", default="web/data/nba.json")
    # One build, two leagues. The WNBA runs the same Scalpy pipeline on the
    # same JSON shapes from its own CDN; what differs is the tuning (a
    # 40-minute game) and the fact that its tuning has never been fitted to
    # WNBA results — see engine/hoops.py.
    # MEN'S COLLEGE BASKETBALL (2026-11-13) is the third: the same engine on
    # a 40-minute game, Division I's whole night on the scoreboard and its
    # player props on the games worth buying (`college_board_games`).
    ap.add_argument("--league", choices=["nba", "wnba", "cbb"], default="nba")
    ap.add_argument("--diagnose", action="store_true",
                    help="report exactly where this board loses its props "
                         "(schedule teams vs stored logs) and exit")
    args = ap.parse_args()
    if args.diagnose:
        diagnose(args.league, args.date)
        return
    # ONE LINE PER STAGE as the build goes (engine/stageclock), read back by
    # the loop for the heartbeat (boards.nba.stages), as the NFL and college
    # builds do. The NBA build ran 78 seconds of the 8 November cycles and
    # the NHL's 61, with nothing to say where; a mark costs a clock read.
    # The last one prints before the closing summary, which stays the line
    # the loop reports for the build.
    from engine import stageclock as _clock
    _clock.start()
    tune = for_league(args.league)
    # Swap in whatever this league's OWN results can measure. The WNBA
    # shipped inheriting the NBA's margin SD and stat spreads because
    # there was no WNBA sample to fit them against; there is one now, and
    # an inherited number that could be measured is just a wrong number
    # with a good excuse. Anything still unmeasurable keeps the inherited
    # value and says so — this never flips `calibrated`, because fitting
    # constants and earning the right to bet are different claims.
    try:
        from engine.db import connect as _fconn
        from engine.hoops_fit import fitted_tuning, describe
        _fc = _fconn()
        try:
            tune, _fit_report = fitted_tuning(_fc, args.league)
        finally:
            _fc.close()
        if _fit_report["fitted"]:
            print(describe(_fit_report))
        # THE SPREAD THAT FOLLOWS THE PROJECTION (`hoops.NBA.sd_power`): with
        # QB_NBA_SPREAD=1 those markets are priced by it, so the fitted CVs
        # printed above are not read for them — said, not left to be guessed.
        from engine.nba.prob import spread_on as _spread_on
        if _spread_on() and getattr(tune, "sd_power", None):
            print(f"  Spread: {', '.join(sorted(tune.sd_power))} priced by the projection-following "
                  f"spread (QB_NBA_SPREAD=1); their fitted CVs are not read")
    except Exception as exc:  # noqa: BLE001 — a failed fit must not stop a build
        print(f"⚠️  Tuning fit unavailable — using inherited numbers.\n   {exc}")
    _clock.mark("tuning fit")
    # ESPN FOR BOTH LEAGUES (the NBA since 2026-10-14: the league's own CDN
    # answers the box 403 Forbidden for every file — `engine/sources/nbaespn`).
    if args.league == "wnba":
        # ESPN, not the WNBA CDN. The CDN path was written by analogy with
        # the NBA's and never returned JSON on a real machine; this is the
        # endpoint family that already carries NFL scores and the whole
        # college football board here.
        from engine.sources.wnbaespn import fetch_schedule, parse_schedule_day
    elif args.league == "cbb":
        from engine.sources.cbbespn import fetch_schedule, parse_schedule_day
    else:
        from engine.sources.nbaespn import fetch_schedule, parse_schedule_day

    out: dict = {"generated_at": datetime.datetime.now()
                 .isoformat(timespec="seconds"), "date": args.date,
                 "sport": args.league,
                 "generated_from": f"live-{args.league}",
                 "probation": tune.probation,
                 "tuning": {"calibrated": tune.calibrated,
                            "inherited_from": tune.inherited_from,
                            "note": tune.note},
                 "recommendations": [], "game_bets": [], "long_shots": [],
                 "longshot_watch": [], "most_likely": [], "board_shelves": [],
                 "market_scan": {"stale": [], "arbs": [], "middles": [],
                                 "low_holds": [], "longshots": []},
                 "counts": {"props_analyzed": 0, "recommended": 0}}

    try:
        games = parse_schedule_day(fetch_schedule(), args.date)
    except DataUnavailable as exc:
        out.update(status="unreachable", note=str(exc))
        games, yesterday = [], []
    else:
        # NO PRESEASON (NBA readiness, 2026-09-24): starters play half their
        # minutes, so a regular-season projection of a preseason game is an
        # over the model has not earned. The games are dropped before
        # anything prices them; a preseason-only day publishes an honest
        # note, not picks.
        pre = [g for g in games if g.get("preseason")]
        games = [g for g in games if not g.get("preseason")]
        if pre and not games:
            out.update(status="preseason",
                       note=f"{len(pre)} preseason game(s) today — starters play half their "
                            f"minutes, so there are no picks until the regular season.")
        # NO ALL-STAR SIDES (30 December 2026): ESPN lists All-Star Sunday's short games as games of the season, so on
        # 21 February 2027 the board would have held "STARS at WORLD", a report on each, and asked the odds feed for
        # them. The history has left such games out since 17 November (engine/hoopsexhibitions); the board does too.
        from engine import hoopsexhibitions as _exh
        if args.league in _exh.LEAGUES:
            league_games = [g for g in games if _exh.league_game(args.league, g["home"], g["away"])]
            if games and not league_games:
                out.update(status="no games today",
                           note="Only All-Star or exhibition games today, so there are no picks. The regular season "
                                "picks up again after the break.")
            games = league_games
        # SEPARATELY, because on the ESPN path each parse is its own
        # fetch: sharing one try meant yesterday's scoreboard failing
        # threw away a slate that had already been read, and the board
        # published "unreachable" over games it was holding. Yesterday
        # only feeds the back-to-back read — that degrades; the slate
        # does not go down with it.
        try:
            yesterday = parse_schedule_day(
                fetch_schedule(), (datetime.date.fromisoformat(args.date)
                                   - datetime.timedelta(days=1)).isoformat())
        except DataUnavailable:
            yesterday = []

    # The slate's games ride in the JSON like every other board's: it's how
    # the launcher's pacer knows the slate is live, what a refresh costs,
    # and when the pre-game window opens (kickoffs are UTC ISO stamps).
    # `live` RIDES ALONG, and its absence was a real defect. Every other
    # board emits it and the site reads it to draw LIVE and FINAL; this
    # one emitted home/away/date/kickoff only, so on 2026-08-09 at 8pm the
    # WNBA board still showed three games that had finished hours earlier
    # as though they had not started. The feed knew — `gameStatus` is 1
    # scheduled, 2 live, 3 final, and `parse_schedule_day` has always
    # returned it. Nothing carried it the last two inches.
    # A NEUTRAL FLOOR IS NAMED (14 December 2026): the NBA Cup final, a global game, college's tournaments. The card
    # read the home side's city for every game; a neutral game carries the scoreboard's word and its arena.
    out["games"] = [{"home": g["home"], "away": g["away"], "date": args.date,
                     "kickoff": g.get("kickoff", ""),
                     "live": _live_block(g),
                     **({"neutral": True} if g.get("neutral") else {}),
                     **({"venue": dict(g["venue"])} if g.get("neutral") and g.get("venue") else {})}
                    for g in games]
    # COLLEGE: EVERY DIVISION I GAME ON THE SCOREBOARD, THE PLAYERS ON THE
    # GAMES WORTH BUYING. The night's whole slate is the page's scoreboard
    # and its game lines (one three-credit request prices all of it); the
    # player history, the props and the paid player-prop pull are the top
    # games by `cbbteams.priority` (`college_board_games`). The teams' names,
    # colours and logos ride in the board (`cbbespn.teams_from_games`), as
    # college football's do — 365 schools are not a file in the repo.
    all_games = games
    if args.league == "cbb":
        from engine.sources.cbbespn import teams_from_games as _cbb_teams
        _tonight = _cbb_teams(games)
        # EVERY SCHOOL SEEN, tonight's over them: the standings, rosters and
        # team pages name schools tonight's slate does not hold
        # (`cbbteams.cards`), and a rank is tonight's only. The Division I
        # ids are kept too, for the readers that see a school only in a
        # summary, where its conference is not written (`espnhoops.team_key`).
        try:
            from engine import cbbteams as _cbbt
            _cbbt.remember_cards(_tonight)
            _cbbt.remember_ids({t["id"]: c for c, t in _tonight.items()
                                if t.get("id") and t.get("conf")})
            out["teams"] = {**_cbbt.cards(), **_tonight}
        except Exception:                                   # noqa: BLE001
            out["teams"] = _tonight
        for gd, g in zip(out["games"], games):
            gd.update({k: g.get(k) for k in ("home_rank", "away_rank", "home_conf", "away_conf",
                                             "neutral", "conference_game", "broadcast",
                                             "home_name", "away_name")
                       if g.get(k) not in (None, "")})
        games = college_board_games(games)
        out["board_games"] = [f"{g['away']}@{g['home']}" for g in games]
        print(f"College night: {len(all_games)} Division I game(s); props built for the "
              f"{len(games)} game(s) the board prices — "
              + (", ".join(out["board_games"]) or "none still to tip"))

    if all_games and not games and "status" not in out:
        # COLLEGE, EVERY GAME UNDER WAY: the scoreboard is full and no game
        # is left to price players for — a live night, not an empty one.
        out.update(status="slate",
                   note=f"Every {tune.name} game on tonight's board has tipped; "
                        f"the player prices come back with the next slate.")
    if not all_games and "status" not in out:
        # "OFFSEASON" FROM A SINGLE EMPTY DAY IS NOT A FINDING. This
        # asserted it whenever today had no games — no lookback, no
        # evidence — and on 2026-08-31, a Sunday in the middle of a WNBA
        # season that runs into September, the board said the league was
        # out of season because that one date was quiet.
        #
        # `cfb_build` made the same claim and was corrected the same day;
        # it at least looked back ten days first. This one did not look
        # at all. A quiet Monday, a bye, an All-Star break and a finished
        # season all produce zero games, and only the last is what the
        # word means.
        recent, looked = _recent_slate(args, tune)
        if not looked:
            out.update(status="schedule unknown",
                       note=f"No {tune.name} games came back for this date, "
                            f"and the lookback that would say whether the "
                            f"season is running could not be fetched either. "
                            f"That is a gap on our side, not a claim that "
                            f"the league is finished.")
        elif recent:
            out.update(status="no games today",
                       note=f"No {tune.name} games on this date, but the "
                            f"season is running — {recent} game{'' if recent == 1 else 's'} in the "
                            f"last {LOOKBACK_DAYS} days. A quiet date, not "
                            f"the offseason.")
        else:
            out.update(status="offseason",
                       note=f"No {tune.name} games on this date, and none in "
                            f"the last {LOOKBACK_DAYS} days either. The engine "
                            "(minutes model, "
                            "distributions, humility clamp, approval gate) is built "
                            "and tested — it goes live with the schedule.")

    _clock.mark("schedule")
    picks_result = None
    # The markets on trial's priced rows, for the shadow book's gap log alone (engine/livebar.on_trial; set where the
    # board's rows are made). Empty on every path that makes none, so the journal below never misses the name.
    trial_rows: list = []
    trial_props: list = []
    # The slate's gate misses, for the looser-gates book (step AJN); empty on a night with no slate.
    near_rows: list = []
    # The slate's game lines for the Pick of the Day (`potd.game_lines`),
    # filled once the odds are on the slate; empty on a night with none.
    potd_lines: list = []
    # What the game report needs that the board does not carry (engine/
    # leaguereport.nba_meta), filled below once the logs are read.
    _gr_meta: dict = {}
    # College's prop clubs by ESPN id (`club_ids`): its rosters and faces are
    # read by id (`current_teams`, `board_assets`); None for the pro leagues.
    cbb_ids = None
    if games:
        # ITS PARTS ON THE HEARTBEAT (boards.nba.parts): 8 seconds at 10:13
        # on 9 November with nothing to say which read held them.
        import time as _htime
        _ht = _htime.monotonic()
        played_yday = {t for g in yesterday
                       for t in (g["home"], g["away"])}
        # §6 schedule density needs a week of schedule, not just yesterday:
        # "three games in four nights" and "four in six" are the reads that
        # survived charter flights, and one day of lookback cannot see them.
        sched_days: dict = {}
        try:
            _sched = fetch_schedule()
            for _off in range(1, 7):
                _day = (datetime.date.fromisoformat(args.date)
                        - datetime.timedelta(days=_off)).isoformat()
                sched_days[_day] = parse_schedule_day(_sched, _day)
        except DataUnavailable:
            sched_days = {}
        _ht = _clock.lap("history + rosters + injuries", "week's schedule", _ht)
        conn = connect()
        teams = {t for g in games for t in (g["home"], g["away"])}
        # TONIGHT'S SCHEDULE SPOTS (engine/nba/schedspots): the rest bucket
        # the minutes model reads, the trip, the clock, the altitude, and
        # (once the lines are in, below) the blowout watch. Context on the
        # Toolbox; nothing here prices.
        from engine.nba import schedspots as _ss
        out["schedule_spots"] = _ss.spots(games, sched_days, args.date, args.league,
                                          {t: schedule_density(sched_days, t, args.date) for t in teams})
        # This season and last: early in a year a player's most recent 20
        # games run back into the previous season, so one is too few — and
        # six is a different player.
        from engine.seasons import recent_seasons
        # WHO PLAYS WHERE, AND WHO IS HURT (2026-10-13). The clubs' current
        # rosters place each man before his logs are read (`player_history`),
        # and ESPN's injury board — fetched for the Injuries page all along,
        # read by no build — says who sits tonight.
        _ht = _clock.lap("history + rosters + injuries", "schedule spots", _ht)
        # College asks for tonight's prop clubs by the ids the scoreboard
        # carried (`espnrosters.BY_ID_ONLY`), never the 365-school list.
        cbb_ids = club_ids(games) if args.league == "cbb" else None
        roster, roster_missed = (current_teams(args.league, team_ids=cbb_ids) if cbb_ids is not None
                                 else current_teams(args.league))
        _ht = _clock.lap("history + rosters + injuries", "rosters", _ht)
        # TONIGHT'S FIVES (engine/nbafives): off; in look mode, whether ESPN's page names them before the tip. Kept only.
        if args.league == "nba":
            from engine import nbafives as _fives
            if _fives.on():
                try:
                    print(f"  Starting fives looked for: {_fives.look(args.date)}")
                except Exception as exc:                    # noqa: BLE001
                    print(f"  ⚠️  starting fives not looked for: {type(exc).__name__}: {exc}")
        injuries = hoops_injuries(args.league)
        # COLLEGE'S OWN WORDS ON WHO PLAYS (engine/cbbavail): the conferences' reports for tonight's games over
        # ESPN's list, which names nobody. Off until QB_CBB_AVAIL=on; a report that cannot be read costs nothing.
        if args.league == "cbb":
            injuries = college_reports(injuries, games, args.date)
        _ht = _clock.lap("history + rosters + injuries", "injuries", _ht)
        moved: set = set()
        hist = player_history(conn, teams, sport=args.league,
                              seasons=recent_seasons(args.league, args.date),
                              roster=roster, moved=moved)
        _ht = _clock.lap("history + rosters + injuries", "player history", _ht)
        # His games' margins and rest, so tonight's blowout and rest
        # haircuts are read against what his minutes base already holds
        # (engine/nba/minutes.context_norms).
        history_context(conn, args.league, hist)
        _ht = _clock.lap("history + rosters + injuries", "history context", _ht)
        # The league's own recent scoring, the norm tonight's total is read
        # against (engine/nba/context.env_factor).
        norm_total = total_norm(conn, args.league, args.date)
        # THE SCOUT'S LEAGUES (engine/nba/scout.LEAGUES): the NBA and college,
        # each card read by its own league's measured verdicts.
        from engine.nba.scout import LEAGUES as _scout_leagues
        # Which games his minutes base reads at the season's start, as the
        # day's measurement chose (engine/nba/window): this season's alone
        # only once they have read closer, the twenty-game window otherwise.
        from engine.nba import window as _window
        minutes_window = _window.window_for(conn, args.league, args.date)
        # HIS GAMES THIS SEASON before tonight, every club's (engine/nba/context.season_games, step ALG): a man's
        # first ten read the early-season factor. None where the league reads none.
        from engine.nba.context import season_games as _season_games
        early_games = _season_games(conn, args.league, args.date)
        _ht = _clock.lap("history + rosters + injuries", "total norm + minutes window", _ht)
        print(f"  Minutes window      {minutes_window.get('window')} "
              f"({minutes_window.get('n', 0)} games of this season measured)")
        from engine.sources.oddsapi import normalize_name as _nn
        listed = {p: injuries[_nn(p)] for p in hist if _nn(p) in injuries}
        gone = absences(hist, injuries)
        try:
            maybe = maybes(hist, injuries, args.date)
        except Exception as _mbx:                           # noqa: BLE001
            maybe = {}
            print(f"  ⚠️  who may sit tonight skipped: {_mbx}")
        # THE MINUTES THOSE ABSENCES OPEN (engine/nba/vacancy), only once
        # nbavacancy.py's held-out verdict holds; k 0 leaves the slot empty.
        from engine.nba import vacancy as _vac
        _vac_k = _vac.k_for(args.league)
        _vac_cache: dict = {}
        out["availability"] = {
            "rosters_read": bool(roster), "roster_clubs_missed": sorted(roster_missed),
            "moved": sorted(moved),
            # Read is read: a board that answered with nobody current is not a gap (INJURY_READ_ERROR).
            "injuries_read": bool(injuries) or INJURY_READ_ERROR.get(args.league) == "",
            "listed": len(listed),
            "out": sum(1 for i in listed.values() if i["status"].strip().lower() in OUT_STATUSES),
        }
        # THE SECOND LOOK (engine/nba/secondlook, 28 December 2026): each man's numbers tonight from the box scores
        # alone, for the reports' parlays and SGPX to ask (gameparlays.legs_for). It never sees a price, moves no
        # number and never costs a build; the counts say it was made.
        if args.league == "nba":
            from engine.nba import secondlook as _second
            out[_second.KEY] = _look = _second.build(conn, args.date, games, injuries,
                                                     out["availability"]["injuries_read"], roster, OUT_STATUSES)
            out["availability"]["second_look"] = {
                "men": len(_look.get("men") or {}), "news": bool(_look.get("news")),
                "games": [r.get("games", 0) for r in _look.get("read") or []],
                **({"error": _look["error"]} if _look.get("error") else {}),
                **({"off": True} if _look.get("off") else {})}
            print(f"  Second look: {len(_look.get('men') or {})} men read from the box scores"
                  + (f" (⚠️ {_look['error']})" if _look.get("error") else ""))
            _clock.lap("history + rosters + injuries", "second look", _ht)
        # …AND COLLEGE'S (engine/cbbsecondlook, 29 December 2026): off until its replay says it helps (QB_CBB_LOOK).
        elif args.league == "cbb":
            from engine import cbbsecondlook as _second
            if _second.on():
                out[_second.KEY] = _look = _second.build(conn, args.date, games, injuries, OUT_STATUSES)
                out["availability"]["second_look"] = {
                    "men": len(_look.get("men") or {}), **({"error": _look["error"]} if _look.get("error") else {})}
                print(f"  Second look: {len(_look.get('men') or {})} men read from the box scores"
                      + (f" (⚠️ {_look['error']})" if _look.get("error") else ""))
        # An unreadable feed prints as a warning (⚠️), so the journal hears
        # about it once (launch._keep_build_log) instead of never.
        print((f"Rosters: {len(roster)} player(s) placed by the clubs' current rosters"
               + (f" (⚠️ {len(roster_missed)} club(s) would not load)" if roster_missed else ""))
              if roster else
              "⚠️  Rosters unreadable — each player keeps the team of the newest game")
        if moved:
            print(f"  {len(moved)} player(s) in tonight's teams' logs play for another club now; "
                  f"their games for the old one are set aside: {', '.join(sorted(moved)[:8])}"
                  + (" …" if len(moved) > 8 else ""))
        _inj_err = INJURY_READ_ERROR.get(args.league)
        print(f"Injuries: {len(listed)} designation(s) on tonight's players "
              f"({out['availability']['out']} out)" if injuries else
              "Injuries: the board read and lists nobody current" if _inj_err == "" else
              "⚠️  Injury board unreadable" + (f" ({_inj_err})" if _inj_err else "")
              + " — nobody is held for it, and that is a gap")
        _clock.mark("history + rosters + injuries")
        # THE GAME REPORT'S OWN FACTS (engine/leaguereport): who carries each
        # team over his last ten, the injury report's names on each game,
        # and where each defence gives (engine/hoopsdvp). Never fatal. The
        # defence ratings are the matchup scan's too (below).
        _gr_rt, _gr_last = {}, False
        try:
            from engine import hoopsdvp as _gr_dvp
            from engine.leaguereport import nba_meta as _gr_nba_meta
            try:
                _gr_rt, _gr_last = _gr_dvp.board_ratings(conn, args.league, args.date)
            except Exception:                               # noqa: BLE001
                _gr_rt, _gr_last = {}, False
            _gr_meta = _gr_nba_meta(games, hist, listed, _gr_rt, _gr_last,
                                    injuries_read=out["availability"]["injuries_read"])
        except Exception as _grx:                           # noqa: BLE001
            print(f"  ⚠️  game report facts skipped: {_grx}")
        _clock.mark("game report facts")
        # ITS PARTS (boards.nba.parts): 5 seconds at 10:13 on 9 November.
        import time as _otime
        _ot = _otime.monotonic()
        slate = _Slate([_Game(g["home"], g["away"], g["kickoff"],
                              g.get("home_name", ""), g.get("away_name", ""))
                        for g in games], [])
        if args.league == "cbb":
            # The book's college names, joined to the night's schools by the
            # college resolver (`college_lookup`, `oddsapi._slate_resolver`).
            slate.team_lookup = college_lookup(all_games)
            # The night's other games are known, not dropped
            # (`oddsapi.OddsAttachResult.off_board_events`).
            slate.night_pairs = [(g["home"], g["away"]) for g in all_games
                                 if g.get("home") and g.get("away")]
        thin_counts = 0
        from engine.hoops import TRIAL as _TRIAL
        thin_trial = 0
        for player, h in hist.items():
            if len(h["minutes"]) >= 3:
                for stat in slate_markets(args.league):
                    # A count his newest three boxes did not store has no
                    # rate to price (`hoops.carried`): no prop, counted.
                    if len(h.get(stat) or ()) < 3:
                        if stat in _TRIAL:
                            thin_trial += 1
                        else:
                            thin_counts += 1
                        continue
                    slate.props.append(_Prop(player, stat, h["team"]))
        if thin_trial:
            print(f"Markets on trial: {thin_trial} prop(s) not built — fewer than 3 of the player's newest games "
                  f"stored them.")
        if thin_counts:
            print(f"Steals, blocks, turnovers: {thin_counts} prop(s) not built — fewer than 3 of the "
                  f"player's newest games stored them. Last season's: "
                  f"python3 ingest.py {args.league} --seasons 2025 --refresh")

        # Every prop on this board is projected from stored game logs, so an
        # empty history produces an empty board that looks exactly like a
        # quiet night. It is not the same thing at all, and the WNBA hit it:
        # games on the schedule, a live season, and zero props, because the
        # league had never been ingested. Say which of the two it is — here
        # in the terminal, and on the page via `history_gap` below.
        if games and not slate.props:
            # NO `fix` COMMAND IN THE PAYLOAD. This dict is served to the
            # public site, and it used to carry the shell command that
            # repairs the gap — which the page then printed, in a <code>
            # block, to every visitor. Ethan, 2026-08-23: "lets get all
            # the little things like this telling ME what to do off the
            # website since this website is live for anyone to use." The
            # instruction still prints below, in the terminal, where the
            # person who can act on it is standing.
            out["history_gap"] = {
                "teams": sorted(teams),
                "players_found": len(hist),
                "seasons": recent_seasons(args.league, args.date),
            }
            print(f"\n⚠️  {len(games)} {args.league.upper()} game(s) on the "
                  f"schedule and NO props to build.")
            print(f"    Props come from stored player logs, and this database "
                  f"has {len(hist)} player(s) with any history for tonight's "
                  f"teams (a prop needs 3+ games).")
            print(f"    Fix: python3 ingest.py {args.league} "
                  f"--seasons 2021-2026")

        _ot = _clock.lap("slate + odds + line ledger", "props", _ot)
        odds_note = "no odds requested — engine ran with no bettable prices"
        first_basket_quotes: dict = {}      # the NBA's Long Shots market, apart
        doubles_quotes: dict = {}           # and its double-doubles and triple-doubles (engine/nbadoubles)
        if args.odds or args.cached_odds:
            from engine.sources import oddsapi
            try:
                res = oddsapi.apply_odds_to_slate(
                    slate, sport=args.league,
                    cache_only=args.cached_odds and not args.odds)
                first_basket_quotes = getattr(res, "first_basket", None) or {}
                doubles_quotes = getattr(res, "doubles", None) or {}
                odds_note = (f"matched {res.matched} props across "
                             f"{res.events_used} events"
                             + (" (cached)" if res.from_cache else ""))
                # A game the book priced and we failed to place is a whole
                # slate's worth of prices thrown away, and it is invisible
                # downstream — its props land in "no real book price"
                # looking exactly like markets the book never offered.
                # A cached rebuild with no payload for the newly-matched
                # events looks exactly like a rebuild where nothing
                # improved — the events place on the slate and then vanish
                # because nobody ever paid for them. Say which it was.
                if res.cache_misses:
                    odds_note += (f"; {res.cache_misses} matched event(s) "
                                  f"have no cached prices")
                    print(f"\n  {res.cache_misses} event(s) matched the slate "
                          f"but were never paid for, so there are no cached "
                          f"prices to read.\n  Their props stay in 'no real "
                          f"book price' until the next live pull.")
                if res.dropped_events:
                    odds_note += (f"; {len(res.dropped_events)} event(s) "
                                  f"DROPPED — see the odds diagnosis")
                    print(f"\n⚠️  {len(res.dropped_events)} priced event(s) "
                          f"could not be placed on the slate:")
                    for d in res.dropped_events:
                        print(f"    {d['away']} @ {d['home']}  — {d['reason']}"
                              + (f" (unmapped: {', '.join(d['unmapped'])})"
                                 if d.get("unmapped") else "")
                              + (f" (mapped to {'@'.join(d['mapped_to'])})"
                                 if d.get("mapped_to") else ""))
                    print(f"    Every prop in those games is counted under "
                          f"'no real book price'.")
                    # …AND ON THE BOARD, where the odds line's "see the odds diagnosis" can be read without the
                    # box (9 December 2026: college's 7am board, 4 dropped, no way to say which). Names, never a price.
                    out["odds_drops"] = [
                        {k: d[k] for k in ("away", "home", "reason", "unmapped", "mapped_to") if d.get(k)}
                        for d in res.dropped_events[:12]]
                if getattr(res, "off_board_events", 0):
                    odds_note += (f"; {res.off_board_events} more game(s) tonight "
                                  f"not on the props board")
                # A price from a game the player's team is not in, refused
                # (`_Prop.team`) — counted, because a refusal nobody can see
                # looks exactly like a book that never priced him.
                if getattr(res, "wrong_game", 0):
                    odds_note += (f"; {res.wrong_game} price(s) from a game the "
                                  f"player's team is not in, refused")
            except oddsapi.OddsAPIError as exc:
                odds_note = f"odds unavailable: {exc}"

        # THE GAME LINES ON THEIR OWN (2026-10-20, opening night). The only
        # paid pull this board had was the props pull — nineteen credits a
        # game on a small share of the day — so a night the pacer declined
        # it showed no moneyline, spread or total anywhere: Ethan's 76ers @
        # Knicks card read "lines post closer to tip-off" four minutes
        # before tip. The NFL's and college's cheap tier, for basketball:
        # one request for the whole slate (`--board-odds`), read back free
        # from the cache on every build, and never older than a price the
        # event pull already attached (`apply_board_lines_to_slate`). Games
        # under way are left out: the endpoint quotes them in play, and an
        # in-play number is not the game's pre-game line.
        _ot = _clock.lap("slate + odds + line ledger", "prop odds", _ot)
        # The games the night's lines are written to (the board's cards):
        # the props slate's, and college's whole night beside them.
        _line_games = list(slate.games)
        if args.board_odds or _board_lines_cached(args.league):
            try:
                from engine.sources import oddsapi as _boa
                _pre = _Slate([sg for sg, g in zip(slate.games, games)
                               if (g.get("state") or "scheduled") == "scheduled"], [])
                if args.league == "cbb":
                    # EVERY DIVISION I GAME'S LINES IN THE ONE REQUEST: the
                    # props slate's own games (so their spreads and totals
                    # reach the minutes model) and the rest of the night's.
                    _own = {(sg.home, sg.away): sg for sg in slate.games}
                    _pre = _Slate([_own.get((g["home"], g["away"]))
                                   or _Game(g["home"], g["away"], g["kickoff"],
                                            g.get("home_name", ""), g.get("away_name", ""))
                                   for g in all_games
                                   if (g.get("state") or "scheduled") == "scheduled"], [])
                    _pre.team_lookup = slate.team_lookup
                    _line_games = list(slate.games) + [sg for sg in _pre.games if sg not in slate.games]
                if _pre.games:
                    _bres = _boa.apply_board_lines_to_slate(
                        _pre, sport=args.league, cache_only=not args.board_odds)
                    _how = (f"from 1 request (quota remaining {_bres.quota.remaining})"
                            if args.board_odds else "from the cached pull (no request)")
                    print(f"Game lines: {_bres.games_priced} of {len(_pre.games)} game(s) before "
                          f"tip-off {_how} — {_bres.moneylines} moneyline, {_bres.spreads} spread, "
                          f"{_bres.totals} total.")
            except Exception as exc:                        # noqa: BLE001
                print(f"⚠️  game lines unavailable: {exc}")
        _ot = _clock.lap("slate + odds + line ledger", "game lines", _ot)

        # Stale-line scan across every book's quotes — the sampler signal
        # MLB and NFL already journal. It must run HERE: the pipeline only
        # ever sees the best two-way quote, and the scanner needs the field.
        try:
            from engine.marketscan import stale_quotes
            from engine.nba.pipeline import MARKET_LABELS as _ML
            started_teams: set = set()
            now_utc = datetime.datetime.now(datetime.timezone.utc)
            for g in games:
                k = (g.get("kickoff") or "").replace("Z", "+00:00")
                try:
                    if datetime.datetime.fromisoformat(k) <= now_utc:
                        started_teams |= {g["home"], g["away"]}
                except ValueError:
                    pass
            scan_rows = [{
                "player": pr.player, "market": pr.market,
                "market_label": _ML.get(pr.market, pr.market),
                "game_date": args.date, "live": False,
                "warnings": (["Game already started"]
                             if hist.get(pr.player, {}).get("team")
                             in started_teams else []),
                "all_lines": [{"book": ln.book, "line": ln.line,
                               "over_odds": ln.over_odds,
                               "under_odds": ln.under_odds}
                              for ln in pr.lines],
            } for pr in slate.props if pr.lines]
            out["market_scan"] = {"stale": stale_quotes(scan_rows)}
        except Exception:
            out["market_scan"] = {"stale": []}
        _ot = _clock.lap("slate + odds + line ledger", "stale-line scan", _ot)
        # EVERY BOOK'S NUMBER for the men with an open pick and the men on
        # an injury report, kept when it changes (engine/proptape): the line
        # chart with every book on it reads it back (engine/linebooks).
        from engine.proptape import note_for as _tape_note
        print(_tape_note(args.league, slate))
        # WHO THE SPORTSBOOKS TOOK DOWN (engine/hoopsdown): football's and hockey's reports say so, this one only
        # left him out of its reads, and college has no other word on who sits. Said in the report; the board reads it only when switched on.
        _down: dict = {}
        if args.league in ("nba", "cbb"):
            try:
                from engine import hoopsdown as _hd
                _down = _hd.tonight(slate.games, hist, listed)
                _hd.note(args.league, args.date, _down)
                if _hd.on() and any(r["down"] for r in _down.values()):
                    injuries = _hd.overlay(injuries, _down)
                    listed = {p: injuries[_nn(p)] for p in hist if _nn(p) in injuries}
                    gone = absences(hist, injuries)
                out["availability"]["taken_down"] = {k: sum(len(r[k]) for r in _down.values()) for k in ("down", "bare")}
                print(f"  Taken down by every book: {sum(len(r['down']) for r in _down.values())} regular(s); no price "
                      f"though team-mates have one: {sum(len(r['bare']) for r in _down.values())}")
            except Exception as exc:                        # noqa: BLE001
                print(f"  ⚠️  who the books took down skipped: {type(exc).__name__}: {exc}")
        _ot = _clock.lap("slate + odds + line ledger", "prop tape", _ot)

        spread_by_team: dict = {}
        total_by_team: dict = {}
        for g in slate.games:
            if g.spread is not None:
                spread_by_team[g.home] = (float(g.spread), float(g.spread) < 0)
                spread_by_team[g.away] = (-float(g.spread), float(g.spread) > 0)
            if g.total is not None:
                total_by_team[g.home] = float(g.total)
                total_by_team[g.away] = float(g.total)
        # THE GAME LINES, KEPT (engine/lineledger; 2026-11-04). The NFL,
        # college and MLB builds store each game's spread and total as they
        # price it; this one never did, so the graded record could not say
        # which NBA pick sat in a projected shootout or a blowout (the
        # scout's flags, engine/nba/scoutrecord) and nothing held an NBA
        # close to grade a game line on. Free: the numbers are on the slate.
        # The date rides on each row: it is the game's day in the tape's key.
        try:
            from engine import lineledger as _lineledger
            print(_lineledger.record_note(conn, args.league, [
                {"home": g.home, "away": g.away, "date": args.date, "kickoff": g.kickoff,
                 "spread": g.spread, "total": g.total, "home_ml": g.home_ml, "away_ml": g.away_ml}
                for g in slate.games]))
        except Exception as _exc:                             # noqa: BLE001 — telemetry, never the board
            print(f"  ⚠️  {args.league.upper()} line ledger skipped: {_exc}")
        _clock.lap("slate + odds + line ledger", "line ledger", _ot)

        _clock.mark("slate + odds + line ledger")
        # Its parts on the heartbeat (boards.nba.parts), as the college
        # build's: the stage ran 8 seconds of 50 at 09:05 on 9 November.
        import time as _ctime
        _ct = _ctime.monotonic()
        defense = defense_ratings(conn, args.league)
        _ct = _clock.lap("context reads", "defense", _ct)
        density = {t: schedule_density(sched_days, t, args.date) for t in teams}
        _ss.add_spreads(out.get("schedule_spots") or [], spread_by_team)
        # §8 freshness: how recently the price we would bet was actually
        # fetched. There is no availability feed for either league, so this
        # tops out below 1.0 on purpose — and with it the grade, which is
        # why half-Kelly (A+, 90) stays out of reach until one exists.
        fresh = 0.9 if (args.odds and "cached" not in odds_note) else 0.5
        if "unavailable" in odds_note:
            fresh = 0.2

        # Count what gets dropped here. This loop silently discarded every
        # prop without a two-way book price, which is most of them most of
        # the time, and nothing downstream knew the difference between "the
        # model rejected 430 props" and "we never had a price for any of
        # them". On the WNBA board those two produced the identical blank
        # page — 430 props buildable from history, zero priced, no census,
        # no explanation anywhere.
        # Tonight's defences, rated before any prop is priced: the matchup
        # is now read into the projection (engine/hoopsdvp.projection_mult,
        # measured 2026-09-27), not only shown under the pick.
        try:
            from engine import hoopsdvp as _dvp0
            _dvp_rating, _dvp_last = _dvp0.board_ratings(conn, args.league, args.date)
            from engine.seasons import season_of as _season_of
            _dvp_season = _season_of(args.league, args.date)
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  matchup ratings skipped: {exc}")
            _dvp0, _dvp_rating, _dvp_last, _dvp_season = None, {}, True, None
        # THE POINTS A DEFENCE ALLOWED AGAINST THE OFFENSES IT FACED (step AKY): college points read it beside the raw
        # read, met halfway (engine/hoopsdvp.blend_faced); college threes, the tries allowed (step ALF), three quarters.
        try:
            _dvp_faced = _dvp0.board_faced(conn, args.league, args.date, _dvp_last) if _dvp0 else {}
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  faced read skipped: {exc}")
            _dvp_faced = {}
        # THE ARENA'S STAT CREW (step AKX): each college arena read twice (its own side, its visitors), over the
        # board's seasons and the three before them.
        _arena_rd = None
        try:
            from engine.nba import arena as _arena
            from engine.hoopsdvp import part_mix as _arena_mix
            from engine.seasons import recent_seasons as _arena_recent
            if args.league in _arena.ARENA_LEAGUES and _arena.arena_on():
                _arena_rd = _arena.reads(_arena.team_games(
                    conn, args.league, seasons=_arena.arena_seasons(_arena_recent(args.league, args.date))))
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  arena reads skipped: {exc}")
            _arena_rd = None
        _ct = _clock.lap("context reads", "matchup ratings", _ct)
        # SHOOTING, LUCK TAKEN OUT (engine/nba/shooting): every priced
        # player's last 60 games with shot columns, any club, and the
        # league's percentages over the last year — two reads for the slate.
        _shoot_long, _shoot_lg = {}, {}
        try:
            from engine.nba import shooting as _shooting
            if args.league in _shooting.LEAGUES and _shooting.enabled():
                _shoot_long = _shooting.longrun(conn, args.league,
                                                {pp.player: pp.team for pp in slate.props if pp.player in hist})
                _since = (datetime.date.fromisoformat(args.date) - datetime.timedelta(days=365)).isoformat()
                _shoot_lg = _shooting.league_pcts(conn, args.league, since=_since)
                print(f"Shooting read: {len(_shoot_long)} player(s) with shot history; league "
                      + (f"3P% {_shoot_lg['p3']:.1%}, 2P% {_shoot_lg['p2']:.1%}, FT% {_shoot_lg['pf']:.1%}"
                         if _shoot_lg else "percentages from the fallback (too few stored shots)"))
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  shooting read skipped: {exc}")
            _shoot_long, _shoot_lg = {}, {}
        _ct = _clock.lap("context reads", "shooting", _ct)
        # RATES, READ PAST HIS LAST TWENTY (engine/nba/rates, measured
        # 2026-11-04): every priced player's last 60 games, any club, so each
        # rate carries his older games and his role's league rate — one read.
        _rate_long = {}
        try:
            from engine.nba import rates as _rates
            if args.league in _rates.LEAGUES and _rates.enabled():
                _rate_long = _rates.longrun(conn, args.league,
                                            {pp.player: pp.team for pp in slate.props if pp.player in hist})
                print(f"Rates read: {len(_rate_long)} player(s) with their last "
                      f"{_rates.LONG_GAMES} games")
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  rates read skipped: {exc}")
            _rate_long = {}
        _ct = _clock.lap("context reads", "rates", _ct)
        # COLLEGE: TONIGHT'S MARGIN AGAINST HIS CLUB'S USUAL (engine/nba/clubmargin), off until the owner says so.
        from engine.nba import clubmargin as _cm
        _margins: dict = {}
        if args.league in _cm.LEAGUES and _cm.on():
            try:
                _margins = _cm.club_margins(conn, args.league, args.date)
                print(f"Club margins read: {max(0, len(_margins) - 1)} clubs this season")
            except Exception as exc:                        # noqa: BLE001
                print(f"⚠️  club margins skipped: {exc}")
        # THE ROTATION'S NEWS (engine/nba/minutes; measured 2026-11-04): who
        # missed what, from the logs above. A man the books price tonight
        # who missed his club's last two or more is a returning regular
        # (24+ minutes a game) whose minutes come back from the rest.
        from engine.nba.minutes import rotation_on as _rotation_on
        _days = club_days(hist, args.date)
        _vac_share: dict = {}
        _back = returning(hist, _days, args.date, listed, {pp.player for pp in slate.props})
        _ret_cache: dict = {}
        if any(_back.values()):
            print("Returning tonight: " + "; ".join(
                f"{t} {', '.join(n for n, _m in v)}" for t, v in sorted(_back.items()) if v))
        # THE STARTING FIVE'S NEWS (engine/nba/starters, measured 2026-11-04):
        # which of each club's last starting five the injury report rules
        # out tonight, and which returning regulars started before they sat.
        from engine.nba import starters as _starters
        _five = {t: _starters.club_news(t, hist, _days.get(t) or [], gone, _back)
                 for t in sorted({h.get("team") for h in hist.values() if h.get("team")})}
        if any(o or b for o, b in _five.values()):
            print("Starting five's news: " + "; ".join(
                f"{t} " + ", ".join(x for x in (f"out {', '.join(o)}" if o else "",
                                                f"back {', '.join(b)}" if b else "") if x)
                for t, (o, b) in sorted(_five.items()) if o or b)
                  + ("" if _starters.on() else "  (switched off: not applied)"))
        _clock.lap("context reads", "rotation + starting five", _ct)
        _clock.mark("context reads")
        census = {"no_real_price": 0, "no_history": 0}
        props = []
        _onoff_cache: dict = {}
        from engine.odds import consensus_fair
        for prop in slate.props:
            two = best_two_way(prop.lines)
            h = hist.get(prop.player)
            if not h:
                census["no_history"] += 1
                continue
            if not two:
                # A market on trial is bought near tip only (oddsapi.LATE_HOURS), so no price is its norm through the
                # day: not counted, or the board's "no real book price yet" would count it all day.
                if prop.market not in _TRIAL:
                    census["no_real_price"] += 1
                continue
            line, over_odds, under_odds, book, under_book = two
            # THE FIELD'S FAIR AT THIS NUMBER, every book quoting it
            # (engine/odds.consensus_fair), journaled beside the pick as the
            # NFL's and MLB's are: the matched CLV reads it at pick time
            # against the field's close (ledger._bet_clv_matched). The NBA's
            # 145 graded picks on 8 November had none.
            _field = consensus_fair(prop.lines, line)
            spread, fav = spread_by_team.get(h["team"], (0.0, False))
            _opp = next((g["away"] if g["home"] == h["team"] else g["home"]
                         for g in games if h["team"] in (g["home"], g["away"])), "")
            # A combo reads each part's defence, weighted by his own mix of the parts (step AJT).
            _mix = _dvp0.part_mix(h, prop.market) if _dvp0 else None
            _dm, _dn = (_dvp0.projection_mult(args.league, _dvp_rating, _opp, prop.market, mix=_mix)
                        if _dvp0 else (1.0, ""))
            # THE DEFENCES BEHIND HIS BASE (step AJU): college reads his base back to an average schedule, when
            # tonight's defence is rated and the ratings are this season's.
            if _dvp0 and not _dvp_last and _dvp0.rated(_dvp_rating, _opp, prop.market):
                _ds = _dvp0.base_schedule(args.league, _dvp_rating, prop.market, h.get("opps"), h.get("minutes"),
                                          h.get("dates"), _dvp_season, mix=_mix)
                if _ds and abs(_ds - 1.0) >= 0.005:
                    _dm = round(_dm / _ds, 4)
                    _dn = " ".join(x for x in (_dn, _dvp0.schedule_note(
                        _ds, min(len(h.get("minutes") or []), _dvp0.SCHEDULE_GAMES))) if x)
            if _dvp0 and _dvp_faced:
                _fm = _dvp0.faced_mult(args.league, _dvp_faced, _opp, prop.market, h, _dvp_season, _dvp_last)
                _dm2 = _dvp0.blend_faced(_dm, _fm, prop.market)
                if _dm2 != _dm and abs(_dm2 / _dm - 1.0) >= 0.005:
                    _said = f"{(_dm2 / _dm - 1) * 100:+.0f}%"
                    _dn = " ".join(x for x in (_dn, f"Read against the offenses {_opp} faced: {_said} on the "
                                                     f"projection ({_dvp0.faced_words(prop.market)}; measured).")
                                   if x)
                _dm = _dm2
            # HOME COURT (step AJV): 1 at home, 0 away, 0.5 at a neutral site.
            _g = next((g for g in games if h["team"] in (g["home"], g["away"])), None)
            _floor = (None if _g is None else 0.5 if _g.get("neutral") else 1.0 if _g["home"] == h["team"] else 0.0)
            from engine.nba.context import home_factor as _home_factor
            _hm, _hn = _home_factor(args.league, prop.market, _floor, h.get("homes"), h.get("minutes"), mix=_mix)
            # THE ARENA'S STAT CREW (step AKX): college assists and rebounds read tonight's crew against his games'.
            _am, _an = (_arena.arena_factor(args.league, prop.market, _arena_rd,
                                            None if _g is None or _g.get("neutral") else _g["home"],
                                            None if _g is None else (1 if _g["home"] == h["team"] else 0), h,
                                            mix=_mix if _mix is not None else _arena_mix(h, prop.market))
                        if _arena_rd else (1.0, None))
            # A SITTING REGULAR'S POINTS (step AJY): the share of the club's points its ruled-out regulars leave.
            from engine.nba.context import vacated_share as _vacated_share, usage_factor as _usage_factor
            if h["team"] not in _vac_share:
                _vac_share[h["team"]] = _vacated_share(
                    h["team"], [n for n, _m in (gone or {}).get(h["team"], [])], hist, _days.get(h["team"]) or [])
            _vs, _vnames = _vac_share[h["team"]]
            _vnames = [n for n in _vnames if n != prop.player]
            _um, _un = (_usage_factor(args.league, prop.market, _vs, _vnames, mix=_mix)
                        if _vnames else (1.0, None))
            # A SITTING REGULAR'S ASSISTS (step AKB): assists, and rebounds + assists by its assists part, read the
            # share of the club's assists its ruled-out regulars leave. Neither market reads the points step.
            from engine.nba.context import assist_reads as _assist_reads, assist_factor as _assist_factor
            if _assist_reads(args.league, prop.market):
                _ak = (h["team"], "ast")
                if _ak not in _vac_share:
                    _vac_share[_ak] = _vacated_share(
                        h["team"], [n for n, _m in (gone or {}).get(h["team"], [])], hist,
                        _days.get(h["team"]) or [], stat="ast")
                _as, _anames = _vac_share[_ak]
                _anames = [n for n in _anames if n != prop.player]
                _um, _un = (_assist_factor(args.league, prop.market, _as, _anames, mix=_mix)
                            if _anames else (1.0, None))
            _gm, _gn = ((1.0, "") if not _margins else _cm.factor(
                args.league, prop.market,
                _cm.against_usual(h["team"], spread if h["team"] in spread_by_team else None, fav, _margins), _mix))
            _inj = listed.get(prop.player) or {}
            _status = str(_inj.get("status") or "").strip()
            _vac_min = vacancy_for(prop.player, h["team"], gone, hist, listed, _vac_k, tune, _vac_cache)
            _missed, _second = return_read(h, _days.get(h["team"]) or [], args.date)
            _ret_min = return_for(prop.player, h["team"], _back, hist, listed,
                                  getattr(tune, "return_share", 0.0) if _rotation_on() else 0.0,
                                  tune, _ret_cache)
            _mate = lineup_card(prop.player, prop.market, h["team"], gone, hist, _onoff_cache)
            if _mate and _vac_min:
                _mate["note"] = _mate["note"].replace(
                    "our minutes model does not move for it",
                    f"our minutes model gives this player {_vac_min:.1f} more of them (measured held out, "
                    f"nbavacancy.py)")
            props.append({
                "dvp_mult": _dm, "dvp_note": _dn,
                "home_mult": _hm, "home_note": _hn or "",
                "arena_mult": _am, "arena_note": _an or "",
                "usage_mult": _um, "usage_note": _un or "",
                "margin_mult": _gm, "margin_note": _gn,
                # A year of growth: which games are last season's, and the league's measured lift (step AKA).
                "older_games": h.get("older"), "growth": growth_for(args.league),
                "vacancy_minutes": _vac_min,
                # His own return and a regular's (engine/nba/minutes).
                "missed_games": _missed or 0, "second_game_back": bool(_second),
                "return_minutes": _ret_min,
                "return_names": ", ".join(n for n, _m in _back.get(h["team"], []) if n != prop.player),
                # THE SCOUT'S READ (engine/nba/scout): the side-free facts its
                # flags need, so each card — the Edge side here, Most Likely's
                # own side later — names the spots measured to go wrong. The
                # NBA's and college's (2026-11-14), each measured on its own
                # seasons; the WNBA was not measured.
                "scout_ctx": (scout_context(prop.player, prop.market, h,
                                            spread_by_team.get(h["team"], (None,))[0],
                                            total_by_team.get(h["team"]),
                                            density.get(h["team"], {}).get("rest"),
                                            _missed, gone, _back, args.league,
                                            minutes_window.get("season") or 0, total_norm=norm_total)
                              if args.league in _scout_leagues else None),
                # THE INJURY BOARD ON THE PROP: ruled out is a grade-D
                # restriction (no bet, the card says why); listed and
                # playable is held until the lineup confirms, on the Edge
                # board (`evaluate_prop`) and on Most Likely
                # (`likely.admissible` reads `injury_status`). The number
                # itself does not move.
                "injury_status": _status,
                "restriction": _status.lower() in OUT_STATUSES,
                "lineup_note": (f"{_mate['headline']}. {_mate['note'].replace('Shown for you. ', '')}"
                                if _mate else ""),
                "mate_card": _mate,
                # Each game's opponent and home or away, for the pick page.
                "opps": h.get("opps") or [], "homes": h.get("homes") or [],
                "player": prop.player, "team": h["team"],
                "opponent": next((g["away"] if g["home"] == h["team"]
                                  else g["home"] for g in games
                                  if h["team"] in (g["home"], g["away"])), ""),
                "market": prop.market, "line": line,
                "over_odds": over_odds, "under_odds": under_odds,
                # The sharp book's own quotes (oddsapi.SHARP_BOOKS), never
                # shopped: the market the clamp trusts when it priced this
                # prop (engine/nba/prob.sharp_fair, 2026-10-29).
                "sharp_lines": [{"book": ln.book, "line": ln.line, "over_odds": ln.over_odds,
                                 "under_odds": ln.under_odds}
                                for ln in (getattr(prop, "sharp_lines", None) or [])],
                "fair_consensus": round(_field[0], 4) if _field else None,
                "consensus_books": _field[1] if _field else 0,
                "book": book, "under_book": under_book, "minutes": h["minutes"],
                # The same games with overtime counted at regulation, for the minutes base (step AJS).
                "minutes_regulation": h.get("minutes_regulation"),
                "values": h[prop.market], "is_starter": bool(h["starter"]),
                # His season's mean for the Season tile (step AFI): every game
                # of this season, not the twenty the model reads.
                "season_mean": (h.get("season_means") or {}).get(prop.market),
                # Who started each of those games, and his club's starting
                # five's news tonight (engine/nba/starters): himself never
                # counted in either.
                "starts": list(h.get("starts") or []),
                "five_out": len([n for n in _five.get(h["team"], ([], []))[0] if n != prop.player]),
                "five_back": len([n for n in _five.get(h["team"], ([], []))[1] if n != prop.player]),
                # His shots over the same games as his rate, and over his last
                # 60: the read `pipeline.project` rebuilds points and threes
                # from (None when the logs carry too few shot columns).
                "shooting": (_shooting.bundle(h.get("games") or [], _shoot_long.get(prop.player),
                                              _shoot_lg, args.league, market=prop.market)
                             if _shoot_long or _shoot_lg else None),
                # His older games past those twenty and his role (engine/nba/rates).
                "rates": (_rates.bundle(h.get("games") or [], h.get("dates") or [],
                                        _rate_long.get(prop.player), bool(h["starter"]), args.league)
                          if _rate_long else None),
                "spread": spread, "is_favorite": fav,
                # What his history's games carried (`history_context`).
                "margins": h.get("margins"), "rests": h.get("rests"), "totals": h.get("totals"),
                "base_games": (_window.this_season(h.get("dates"), args.league,
                                                   minutes_window.get("season") or 0)
                               if minutes_window.get("window") == "season" else 0),
                # Step ALG: none on file this season is his first game of it.
                "season_games": (early_games.get(prop.player, 0) if early_games is not None else None),
                # The context layer's inputs (engine/nba/context.py):
                # tonight's total prices the scoring environment, and the
                # gap since the team's last logged game prices the
                # first-game-back dip — the World Cup resumption above all.
                "game_total": total_by_team.get(h["team"]),
                "total_norm": norm_total,
                "days_off": _ctx_layoff(h.get("dates"), args.date),
                "rest": density.get(h["team"], {}).get(
                    "rest", "b2b_home" if h["team"] in played_yday else "1day"),
                "rest_days": density.get(h["team"], {}).get(
                    "rest_days", 1 if h["team"] in played_yday else None),
                "density": density.get(h["team"], {}),
                "freshness": fresh,
                "schedule_fit": schedule_fit(density.get(h["team"], {})),
                "matchup_fit": matchup_fit(defense, next(
                    (g["away"] if g["home"] == h["team"] else g["home"]
                     for g in games if h["team"] in (g["home"], g["away"])), "")),
                # No per-prop line-movement feed exists for either league;
                # scoring this neutral is the honest answer, and it is
                # listed as parked rather than quietly assumed favourable.
                "movement_fit": 0.5,
            })

        # §1.3 — the menu's two accounting identities, audited per team
        # and PUBLISHED. Listed points must square with the team total;
        # implied minutes must approach 200. A menu that fails either is
        # named, with the unmoved players the missing production sits on.
        _clock.mark("prop inputs")
        # THE MARKETS ON TRIAL ARE PRICED APART (engine/livebar.on_trial, 14 December 2026). Every pick, report,
        # parlay, ticket and Most Likely row is read off this board's own slate and rows, and so are its census and
        # its counts, so a market whose own record at real prices has not passed leaves the list here: the board is
        # the board it was. Its props are priced on their own below, after the board's rows, for the shadow book's
        # gap log alone. The owner: "Just make sure we are still selecting winning bets."
        from engine.livebar import on_trial as _on_trial
        trial_props = [p for p in props if _on_trial(args.league, p.get("market"))]
        if trial_props:
            props = [p for p in props if not _on_trial(args.league, p.get("market"))]
        try:
            from engine.nba.coherence import menu_audit
            out["menu_audit"] = menu_audit(
                props, [{"home": g.home, "away": g.away,
                         "total": g.total, "spread": g.spread}
                        for g in slate.games], tune)
        except Exception as exc:                            # noqa: BLE001
            print(f"⚠️  menu audit skipped: {exc}")
            out["menu_audit"] = []

        picks_result = run_nba_slate(props, tune=tune, meta={
            "games": len(games), "odds": odds_note,
            "teams_on_b2b": sorted(played_yday & teams),
        })
        # The gate misses, for the looser-gates book (step AJN): journaled below, never published (each row is a
        # priced prop with our chance, as paid as a pick), so they leave the result before it joins the board.
        near_rows = picks_result.pop("near_miss_rows", None) or []
        out.update(status="slate", **picks_result)
        # WHAT THE BOOKS POSTED for each game the league's prop pulls bought
        # (engine/propmenu, 2026-11-14): books, standard player markets,
        # ladders, when it was pulled. A fact about the menus, never a price,
        # so a board with no props says on its face whether we did not buy
        # or the books had posted nothing.
        try:
            from engine import propmenu as _pm
            out["prop_menu"] = _pm.census(args.league)
            print(f"  Prop menus: {_pm.summary(out['prop_menu'])}")
        except Exception as _pmx:                           # noqa: BLE001
            print(f"  ⚠️  prop menus unread: {_pmx}")
        # The build's own drops and the pipeline's, in one table. Without the
        # first two rows an empty board reads as "the model hated everything"
        # when the truth is usually "no book had priced any of it yet".
        out["gate_census"] = {**census, **(picks_result.get("gate_census") or {})}
        # The markets on trial are not counted as built (see `no_real_price` above): the page's "of N built from
        # history" reads the board's own markets.
        out["counts"]["props_built"] = sum(1 for pr in slate.props if pr.market not in _TRIAL)
        _clock.mark("menu audit + pricing")

        # Shared-schema layer: the same slate shape NFL/MLB emit, so the
        # seven shared pages can render NBA. Scalpy's own keys stay put.
        try:
            from engine.nba.pipeline import shared_recommendations
            lines_map = {}
            # The ladders (2026-09-15), same shape, own maps — a rung is
            # never a main line and `_best_rung` reads its own field.
            alt_map, alt_sharp_map = {}, {}
            for pr in slate.props:
                if pr.lines:
                    lines_map[(pr.player, pr.market)] = [
                        {"book": ln.book, "line": ln.line,
                         "over_odds": ln.over_odds, "under_odds": ln.under_odds}
                        for ln in pr.lines]
                for attr, dest in (("alt_lines", alt_map),
                                   ("alt_sharp_lines", alt_sharp_map)):
                    rungs = getattr(pr, attr, None) or []
                    if rungs:
                        dest[(pr.player, pr.market)] = [
                            {"book": ln.book, "line": ln.line,
                             "over_odds": ln.over_odds, "under_odds": ln.under_odds}
                            for ln in rungs]
            dates_map = {name: h.get("dates", []) for name, h in hist.items()}
            # Photos come out of the same box scores that produced the stat
            # history — one table read, no second feed. A player we have
            # never ingested is simply absent and keeps the initials chip.
            recs = shared_recommendations(props, lines_map, dates_map,
                                          tune=tune,
                                          assets=board_assets(conn, args.league, cbb_ids),
                                          alt_map=alt_map,
                                          alt_sharp_map=alt_sharp_map)
            from engine.sources.oddsapi import game_price_stamp as _game_stamp, stamp_player_rows as _stamp_rows
            _stamp_rows(recs, slate.games)                   # how old each price is: the page and the Pick of the Day ask
            # Movement, EVIDENCE-ONLY (§4). The snapshot history has been
            # written for this league all along — apply_odds_to_slate
            # records every paid pull — while the doc said "no per-prop
            # movement history is stored yet" and nothing ever read it.
            # `price=False` stamps line_move, the first mover and the
            # reason/warning, and skips quality.apply_movement: movement
            # rejecting Scalpy picks is a pricing change nobody approved,
            # and on MLB it is vetoing on a still-unmeasured signal (#80).
            try:
                from engine.linemoves import (analyze, annotate_recommendations,
                                              stream_today, todays_rows)
                _today = todays_rows(stream_today())
                _mv = analyze(_today)
                _n_mv = annotate_recommendations(recs, _mv, price=False)
                # Today's tape on every priced pick, for the prop page's
                # own line chart (Ethan, 2026-09-05). Same rows, read once.
                from engine.linemoves import attach_series as _attach_series
                _ns = _attach_series(recs, _today)
                if _ns:
                    print(f"  Line series: {_ns} pick(s) carry today's tape.")
                if _n_mv:
                    print(f"Line movement: stamped on {_n_mv} pick(s), "
                          f"evidence only — nothing re-graded.")
            except Exception:                                # noqa: BLE001
                pass
            # §7's explicit pair flags — mechanisms named, nothing
            # rejected. Basketball has no true incoherence to mirror
            # baseball's; every hoops pair argument runs through pace or
            # usage, and deciding those outweigh the model is pricing.
            try:
                from engine.correlation import flag_hoops_correlations
                _corr = flag_hoops_correlations(recs)
                if _corr["flagged"]:
                    print(f"Correlations: {_corr['flagged']} pair flag(s) "
                          f"named on the card — evidence, nothing rejected.")
            except Exception:                                # noqa: BLE001
                pass
            # THE MATCHUP UNDER EVERY PICK (engine/hoopsdvp, 2026-09-27):
            # what tonight's defence allows a game in this stat and where
            # that ranks — and, measured, read into the projection above.
            try:
                from engine import hoopsdvp as _dvp
                _dvp_rt, _dvp_last = _dvp.board_ratings(conn, args.league, args.date)
                _dvp_n = _dvp.attach(recs, _dvp_rt, _dvp_last, args.league)
                print(f"Matchup cards: {_dvp_n} of {len(recs)} pick(s)"
                      f"{' (last season — too few games this season yet)' if _dvp_last else ''}.")
            except Exception as exc:                         # noqa: BLE001
                print(f"⚠️  matchup cards skipped: {exc}")
            out["recommendations"] = recs
            # SAY HOW MANY FACES JOINED. Ethan ingested 100 of 105 WNBA
            # photos and every card still drew initials, because the
            # lookup matched on a raw name and the two feeds disagree
            # about apostrophes. A stored photo that never reaches a card
            # is invisible from both ends — the ingest reports success and
            # the site just looks plain.
            from engine.nba.pipeline import FACE_JOIN as _fj
            if _fj["want"]:
                print(f"Player faces: {_fj['got']} of {_fj['want']} props "
                      f"matched a stored photo"
                      + ("" if _fj["got"] else
                         "  ← none joined; check the name spellings in "
                         "player_assets"))
            # The markets on trial, priced the board's way (`trial_props`, above) into rows the board never carries:
            # the shadow book's gap log journals them below, the test's one instrument (engine/livebar).
            if trial_props:
                try:
                    trial_rows = shared_recommendations(trial_props, lines_map, dates_map, tune=tune,
                                                        assets=board_assets(conn, args.league, cbb_ids),
                                                        alt_map=alt_map, alt_sharp_map=alt_sharp_map)
                    print(f"  Markets on trial: {len(trial_props)} priced prop(s) kept off the board, "
                          f"{len(trial_rows)} row(s) for the shadow book's gap log alone.")
                except Exception as _tx:                     # noqa: BLE001
                    trial_rows = []
                    print(f"  ⚠️  markets on trial unpriced: {_tx}")
            # MERGED, NOT REPLACED. This assigned a fresh dict and threw
            # away `props_built`, set sixty lines above — the one number
            # that separates "we only had four players' worth of history"
            # from "we built two hundred props and a book priced four".
            # Those need opposite fixes and the page could not tell them
            # apart, which is exactly what the census three hundred lines
            # up was added to prevent: "430 props buildable from history,
            # zero priced, no census, no explanation anywhere."
            #
            # `props_analyzed` counts rows that got a REAL PRICE, so on
            # its own it always looks like the model considered almost
            # nothing.
            out["counts"] = {**(out.get("counts") or {}),
                             **picks_result["counts"],
                             "props_analyzed": len(recs),
                             "recommended": sum(1 for r in recs
                                                if r["recommended"])}
            from engine.marketscan import scan_recommendations
            ms = scan_recommendations(recs)
            ms["stale"] = (out.get("market_scan") or {}).get("stale", [])
            out["market_scan"] = ms
            # Odds attach set spread/total on the slate games after the
            # games list was written — carry them across for game cards.
            # THE MONEYLINES TOO (2026-10-15), as the NHL board carries
            # them: the live page's Game Odds read them, and engine/lineopen
            # keeps a game's last pregame line only when both sides are
            # priced — which is what a settled NBA moneyline closes on
            # (ledger._game_close). 0 is "not offered" and is written as
            # nothing.
            by_pair = {(g.home, g.away): g for g in _line_games}
            for gd in out.get("games", []):
                g = by_pair.get((gd["home"], gd["away"]))
                if g is not None:
                    gd["spread"] = g.spread
                    gd["total"] = g.total
                    gd["home_ml"] = g.home_ml or None
                    gd["away_ml"] = g.away_ml or None
                    gd.update(_game_stamp(g))
        except Exception as exc:
            print(f"⚠️  shared-schema layer skipped: {exc}")

        # THE MATCHUP SCAN (engine/nba/scan, 2026-10-20 — Ethan: "We need
        # offense vs defense ... matchup details ... key matchups and breakout
        # players"): a tale of the tape per game from every team's offence and
        # defence (engine/nba/teams), the key matchups, and a read on every
        # key player — could shine, could struggle, breakout — in the shape
        # the NFL, MLB and NHL scans write. It picks a side for Most Likely
        # (the leans below) and never moves a number. A failure is a line.
        _clock.mark("shared recommendations + ladders")
        _nba_leans: dict = {}
        _nba_lean_report: dict = {}
        try:
            from engine.nba import onoff as _onoff, scan as _nscan, teams as _nteams
            from engine.nba.pipeline import _face as _nface
            from engine.db import player_assets as _passets
            from engine.gamescan import leans_from_reads as _nleans_of
            from engine.sources.oddsapi import normalize_name as _pn
            import time as _stime
            _st = _stime.monotonic()
            _prof = _nteams.board_profiles(conn, args.league, args.date)
            _st = _clock.lap("scan + team profiles", "team profiles", _st)
            _vacancy = {}
            for _t, _away in (gone or {}).items():
                _big = _away[0][0]
                _first = min((hist.get(_big) or {}).get("by_week") or {"": None})
                _vacancy[_t] = {"out": _away, "inherit": _onoff.inheritance(
                    _team_rows(hist, _t, _first), _t, _big, "pts")}
            # IF HE SITS (`maybes`): who took the biggest maybe's points in the games he missed, measured the same way.
            _maybe = {}
            for _t, (_mp, _mm, _mw) in (maybe or {}).items():
                _first = min((hist.get(_mp) or {}).get("by_week") or {"": None})
                _maybe[_t] = {"player": _mp, "mpg": _mm, "status": _mw, "inherit": _onoff.inheritance(
                    _team_rows(hist, _t, _first), _t, _mp, "pts")}
            _st = _clock.lap("scan + team profiles", "vacancy", _st)
            _assets = (board_assets(conn, args.league, cbb_ids) if args.league == "cbb"
                       else _passets(conn, args.league))
            _faces = {n: (_nface(_assets, n) or "") for n in hist}
            _st = _clock.lap("scan + team profiles", "faces", _st)
            _pulled = {_pn(n) for g in slate.games for n in (getattr(g, "pulled_players", None) or [])}
            _ns = _nscan.scan(out.get("games") or [], hist, _prof,
                              dvp=_gr_rt,
                              spots=out.get("schedule_spots"), listed=listed, vacancy=_vacancy,
                              key_players={r.get("player") for r in out.get("recommendations") or []},
                              out_players={n for n in hist if _pn(n) in _pulled},
                              faces=_faces, nights=_prof.get("nights"))
            _st = _clock.lap("scan + team profiles", "scan", _st)
            out["scan_reads"] = _ns["reads"]
            # WHAT THE RESEARCH LOOKED AT, FOR EACH GAME'S REPORT (engine/
            # leaguereport.basketball_research, 2026-11-15; Ethan: "I want our
            # game reports for each game to be scanning for all that type of
            # data and matchup shit"): who took a ruled-out man's points in
            # the games he missed (the inheritance read above), both teams'
            # pace and points against the league's, and the last meeting.
            # Read from what this build already holds; never fatal.
            try:
                from engine.leaguereport import basketball_research as _gr_research
                for _gd in out.get("games") or []:
                    if not _gd.get("home") or not _gd.get("away"):
                        continue
                    _gr_meta.setdefault(f"{_gd['away']}@{_gd['home']}", {}).update(_gr_research(
                        _gd, hist=hist, gone=gone, vacancy=_vacancy, prof=_prof, conn=conn,
                        sport=args.league, day=args.date, maybe=_maybe))
            except Exception as _grx2:                      # noqa: BLE001
                print(f"  ⚠️  the reports' research facts skipped: {_grx2}")
            # WHO PLAYS TONIGHT (engine/nba/whoplays, 29 December 2026): each regular's chance to sit before anybody is
            # named, who returns and for how long, and what a club still plays for in its last ten games. Words for the
            # report alone; no number and no pick moves.
            if args.league == "nba":
                try:
                    from engine.nba import whoplays as _who
                    _whos = _who.report(conn, args.date, out.get("games") or [], listed, {
                        t: [(n, m, return_read(hist[n], _days.get(t) or [], args.date)[0] or 0) for n, m in v]
                        for t, v in _back.items()}, now_at=roster)
                    for _wk, _wv in _whos.items():
                        _gr_meta.setdefault(_wk, {})["who"] = _wv
                    print(f"Who may sit or returns: said of {sum(len(v) for v in _whos.values())} club(s)")
                except Exception as _grx3:                  # noqa: BLE001
                    print(f"  ⚠️  the reports' who-plays facts skipped: {_grx3}")
            _st = _clock.lap("scan + team profiles", "report research", _st)
            for _gd in out.get("games") or []:
                _tp = _ns["tapes"].get(f"{_gd['away']}@{_gd['home']}")
                if _tp:
                    for _side in (_gd["away"], _gd["home"]):
                        _tp["sides"][_side]["injuries"] = sorted(
                            ({"player": p, "status": i.get("status") or "", "injury": i.get("injury") or ""}
                             for p, i in (listed or {}).items() if (hist.get(p) or {}).get("team") == _side),
                            key=lambda r: r["player"])
                    _dw = _down.get(f"{_gd['away']}@{_gd['home']}")
                    if _dw and _dw["down"]:
                        _tp["pulled"] = sorted(_dw["down"])
                    if _dw:                                  # for the report's changes log
                        _gr_meta.setdefault(f"{_gd['away']}@{_gd['home']}", {})["priced"] = sorted(_dw["priced"])
                    _gd["nba_tape"] = _tp
            _nba_leans = _nleans_of(out["scan_reads"])
            _nr = sum(len(v.get("players") or []) for v in _ns["reads"].values())
            print(f"  Matchup scan: {len(_ns['tapes'])} tape(s), {_nr} read(s), {len(_nba_leans)} lean(s) "
                  f"for Most Likely — team numbers {'per 100 possessions' if _prof.get('per100') else 'per game'}"
                  f" ({_prof.get('n', 0)} teams rated)")
            if not _prof.get("per100"):
                print(f"  (pace and per-100 ratings need the shooting columns: python3 ingest.py "
                      f"{args.league} --seasons 2025 --refresh)")
        except Exception as _nsx:                           # noqa: BLE001
            print(f"  ⚠️  NBA matchup scan skipped: {_nsx}")
        # TEAM SHAPES, AS THE NFL'S GAME PAGE DRAWS THEM (2026-11-24; Ethan: "We want all the live pages to match
        # each other ... NFL is kind of like the one we want to go off of"). Five measured axes a side — points
        # scored and allowed, the last five margins, home edge, steadiness — as league percentiles off the scores
        # table, this season blended with last (engine/teamshape). The radar is any league's; the NBA's and the
        # WNBA's are whole leagues. College basketball's scores mix in schools outside Division I, whose one or two
        # games a year would bend every percentile: only games between schools with CBB_SHAPE_GAMES stored finals in
        # a season (engine/teamshape.regulars) count, and only they are ranked.
        if args.league in ("nba", "wnba", "cbb"):
            try:
                from engine import teamshape as _tshape
                from engine.seasons import season_of as _shape_season_of
                _shape_season = _shape_season_of(args.league, args.date)
                _members = (_tshape.regulars(conn, "cbb", _shape_season, CBB_SHAPE_GAMES)
                            if args.league == "cbb" else None)
                _shapes = _tshape.blended_shapes(conn, args.league, _shape_season, members=_members)
                if _shapes:
                    out["team_shapes"] = _shapes
                    out["team_shapes_season"] = _shape_season
                    print(f"  Team shapes: {len(_shapes)} team(s), {_shape_season} blended with {_shape_season - 1}.")
            except Exception as _shx:                       # noqa: BLE001
                print(f"  ⚠️  team shapes skipped: {_shx}")

        _clock.mark("scan + team profiles")
        # THE GAME LINES PINNACLE QUOTED, for the Pick of the Day. This
        # board prices no game market and its Most Likely board carries
        # none (none is measured for basketball), and the day's pick is game
        # lines only — so without these the league could never name one.
        # Off the slate's own prices; the pick's bars all still hold
        # (`potd.game_lines`).
        import time as _mtime
        _mt = _mtime.monotonic()
        try:
            from engine import potd as _potd_gl
            potd_lines = _potd_gl.game_lines(slate.games, args.date, out.get("games"))
        except Exception as exc:                          # noqa: BLE001
            print(f"⚠️  Pick of the Day game lines skipped: {exc}")
        _mt = _clock.lap("most likely board", "pick of the day lines", _mt)

        # THE LIKELIHOOD BOARD, for hoops. Same maker and same one bar
        # as every other league's (likely.admissible), and the same
        # earned-per-market rule: rows appear only for markets
        # engine.rankfit has measured to rank ON THIS BOX — the weekly
        # pass fits wnba/nba wherever their logs are ingested, and until
        # it has, this board is honestly empty with the census saying so.
        try:
            from engine.likely import build as _likely_build
            from engine import boards as _hboards
            _ml_census: dict = {}
            _ml_kinds: dict = {}      # per kind and market — see mlb_build
            # The rows the display caps drop go to the Pick of the Day
            # and nowhere else — popped by `potd.attach`.
            from engine import potd as _potd_keys
            out[_potd_keys.POOL_KEY] = _ml_cut = []
            # THE BOARD THIS BUILD REPLACES, for the hold (likely.HOLD_MARGIN).
            from engine.likely import previous_board as _likely_prev
            _ml_turn: dict = {}
            # The likely legs the −250 cap keeps off — see cfb_build.
            _ml_past_cap: list = []
            # Tonight's box-score table, for the rule that asks it (engine/likelyrules, QB_NBA_LOOK_LIKELY, off).
            from engine import secondlooks as _looks
            out["most_likely"] = _likely_build(
                out.get("recommendations") or [], sport=args.league,
                census=_ml_census, census_by_kind=_ml_kinds, cut=_ml_cut,
                previous=_likely_prev(args.out, args.date), turnover=_ml_turn,
                leans=_nba_leans, lean_report=_nba_lean_report, past_cap=_ml_past_cap,
                look=_looks.tonight(out, args.league))
            _mt = _clock.lap("most likely board", "likely board", _mt)
            out["likely_past_cap"] = _ml_past_cap
            # EVERY READ SAYS WHAT THE BOARD DID WITH IT (engine/gamescan
            # .stamp_picks): his pick on the read's side, the other side, or
            # why there is none — as the NFL's and MLB's reads do.
            if out.get("scan_reads"):
                from engine.gamescan import stamp_picks as _stamp_nba
                _stamp_nba(out["scan_reads"], _nba_lean_report, board=out["most_likely"])
            # EVERY GAME'S MATCHUP PICKS (engine/matchpicks, the NFL's shelf):
            # each read's markets on its side where our number agrees, at a
            # real sportsbook's price — journaled on paper, pooled into the
            # one board below.
            try:
                from engine.matchpicks import build as _mp_build
                out["matchup_picks"] = _mp_build(out.get("games") or [], out.get("scan_reads") or {},
                                                 [], out.get("recommendations") or [], sport=args.league)
                print(f"  Matchup picks: {sum(len(m.get('props') or []) for m in out['matchup_picks'])} "
                      f"across {len(out['matchup_picks'])} game(s)")
            except Exception as _mpx:                       # noqa: BLE001
                print(f"  ⚠️  matchup picks skipped: {_mpx}")
                out["matchup_picks"] = []
            _mt = _clock.lap("most likely board", "scan stamps + matchup picks", _mt)
            out["likely_turnover"] = _ml_turn
            if not out["most_likely"]:
                from engine.rankfit import load as _rank_store
                if not any(k.startswith(f"{args.league}:")
                           for k in _rank_store()):
                    _ml_census["no market measured to rank yet"] = 1
            out["likely_census"] = _ml_census
            out["likely_census_by_kind"] = _ml_kinds
            # FIRST BASKET IS THE NBA'S LONG SHOTS (engine/firstbasket; Ethan,
            # 2026-10-31: "I only want our long shot picks to be stuff like first
            # basket score for NBA ... going after what the data and tools that
            # we have all put together says, not just off of book lines"). Who
            # takes the first shot by both teams' tip records, each player's
            # share of his team's first-three-minute shots, and the picks our
            # chance puts well above the price; unpriced games show our top
            # first scorers with the price that would make each a pick.
            if args.league == "nba":
                try:
                    from engine import firstbasket as _fbk
                    # Never a seat for a man ruled out tonight: his opening
                    # shots go to the men who play (measured, engine/firstbasket).
                    _fb_out = {n for n, inj in (injuries or {}).items()
                               if str((inj or {}).get("status") or "").strip().lower() in OUT_STATUSES}
                    # Tonight's five (engine/firstbasket.five, measured): the
                    # slate's men by club (the current rosters) confirm a
                    # returning starter and keep a man who moved off his old
                    # club's five.
                    _fb = _fbk.board(first_basket_quotes, out.get("games") or [], date=args.date,
                                     why=odds_note, out=_fb_out,
                                     plays={pp.player: pp.team for pp in slate.props if pp.team})
                    # The picks are off since 14 December 2026 (engine/firstbasket.PICKS_ENV): held on the board,
                    # never posted, journaled or called a pick in a report.
                    _fb = _fbk.hold(_fb)
                    out["first_basket"] = _fb
                    out["long_shots"] = _fb["picks"]
                    print(_fbk.report(_fb))
                    # Their faces (engine/boardfaces): the first-basket price
                    # list has no photo (Ethan, 2026-11-04, Achiuwa and
                    # Wiggins drawn as initials).
                    from engine import boardfaces as _bfaces
                    print(f"  First-basket faces: {_bfaces.fill(out, args.league, conn)} row(s) given a photo")
                except Exception as _fbx:                     # noqa: BLE001
                    print(f"  ⚠️  first-basket board skipped: {_fbx}")
                # DOUBLE-DOUBLES AND TRIPLE-DOUBLES, the NBA's second Long Shots market (engine/nbadoubles;
                # Ethan, 2026-12-07: "if we think anyone that game will get a triple double or double double ...
                # like +300 and up"). Our chance from tonight's projections and the shape of his own games
                # (measured on a season the model never saw), against the books' Yes prices; never a man ruled
                # out or doubtful. Its picks join the first basket's on the Long Shots page and in the journal.
                try:
                    from engine import nbadoubles as _dbl
                    from engine.seasons import season_of as _dbl_season_of
                    _dbl_out = {n for n, inj in (injuries or {}).items()
                                if str((inj or {}).get("status") or "").strip().lower() in OUT_STATUSES}
                    _dbl_tag = {n: str((inj or {}).get("status") or "").strip().lower()
                                for n, inj in (injuries or {}).items() if n not in _dbl_out
                                and str((inj or {}).get("status") or "").strip()}
                    # The sides this board already posts (Most Likely, Edge, the matchup picks and reads): a
                    # posted under on a stat that would carry a double holds that double off the picks.
                    from engine import overunder as _ovu
                    _db = _dbl.board(doubles_quotes, out.get("games") or [], out.get("recommendations") or [], hist,
                                     date=args.date, out=_dbl_out, tagged=_dbl_tag,
                                     season=_dbl_season_of(args.league, args.date),
                                     season_of=lambda d: _dbl_season_of(args.league, str(d)[:10]),
                                     against=_ovu.posts(out, args.league))
                    out["doubles"] = _db
                    out["long_shots"] = list(out.get("long_shots") or []) + list(_db["picks"])
                    print(_dbl.report(_db))
                except Exception as _dbx:                     # noqa: BLE001
                    print(f"  ⚠️  double-double board skipped: {_dbx}")
            _mt = _clock.lap("most likely board", "first basket", _mt)
            out["board_guide"] = _hboards.guide(args.league)
            out["board_shelves"] = _hboards.shelves(args.league,
                                                    out["most_likely"])
        except Exception as exc:                          # noqa: BLE001
            print(f"⚠️  likelihood board skipped: {exc}")
        # THE ONE MOST LIKELY BOARD, as the NFL's (engine/likelyboard) —
        # the same cards on every sport's page. Basketball's matchup check
        # reads the projection's measured Matchup step (engine/hoopsdvp,
        # published on each row's chain), as baseball's reads its own.
        from engine import likelyboard as _lb, likelyrules as _lrules
        _lrules.remember(out, args.league, args.out, args.date)
        print(f"  {_lb.attach(out, args.league)}")
        _clock.lap("most likely board", "one board", _mt)
        _clock.mark("most likely board")

        # Journal picks + stale flags under the league that produced them —
        # this build runs as BOTH leagues, and journaling "nba" while the
        # settle sweep below reads args.league filed every WNBA pick where
        # no results ingest could ever find it. Settles from our own
        # ingested boxscores — flags journal even on a no-pick night.
        try:
            from engine import ledger
            lconn = ledger.connect()
            n = 0
            if picks_result["picks"]:
                recs = [{"player": p["player"], "market": p["market"],
                         "side": p["side"], "line": p["line"],
                         "book": p["book"], "odds": p["odds"],
                         "projection": p["projection"],
                         "hit_prob": p["p_final"], "edge": p["edge"],
                         "confidence": round(p["p_final"] * 10, 1),
                         "grade": "Play", "stake_units": p["stake_units"],
                         # The assumption the whole bet rests on (§11.8),
                         # journaled so the loss review can separate a
                         # rotation miss from a shooting night.
                         "proj_minutes": p.get("proj_minutes"),
                         # The field's fair at pick time, for the matched CLV.
                         "fair_consensus": p.get("fair_consensus"),
                         "consensus_books": p.get("consensus_books"),
                         "recommended": True}
                        for p in picks_result["picks"]]
                # Same drawdown circuit-breaker as NFL/MLB: 10u off the
                # journal's peak halves every stake until recovery.
                try:
                    dd = ledger.drawdown_factor(lconn, sport=args.league)
                    if dd < 1.0:
                        from engine.staking import apply_drawdown as _dd_apply
                        _sc, _dr = _dd_apply(recs, dd)
                        print(f"  ⚠️  Drawdown rule active — "
                              f"{args.league.upper()} stakes halved"
                              + (f", {_dr} under the floor and dropped"
                                 if _dr else ""))
                except Exception:
                    pass
                # The Most Likely list rides along, for the shared-side bench (engine/stakeplan SHARED_BENCH).
                n = ledger.log_recommendations(
                    lconn, {"sport": args.league, "date": args.date, "games": out.get("games") or [],
                            "recommendations": recs, "most_likely": out.get("most_likely") or []})
            st = ledger.log_stale_flags(
                lconn, {"sport": args.league, "date": args.date, "games": out.get("games") or [],
                        "market_scan": out.get("market_scan") or {}})
            # The props this board priced and did not post, on paper (ledger.log_prop_near_misses, step AJN).
            _nm_n = ledger.log_prop_near_misses(lconn, {"sport": args.league, "date": args.date,
                                                        "games": out.get("games") or [],
                                                        "recommendations": near_rows})
            if _nm_n:
                print(f"  Looser-gates book: {_nm_n} near-miss prop(s) journaled on paper.")
            # The first-basket picks (Long Shots), on paper at 0.1u like the
            # football boards' first-touchdown picks; graded off the box's
            # shots (engine/firstbasket.settle).
            if out.get("first_basket") or out.get("doubles"):
                _ls_n = ledger.log_longshots(lconn, {"sport": args.league, "date": args.date,
                                                     "games": out.get("games") or [],
                                                     "long_shots": out.get("long_shots") or []})
                if _ls_n:
                    print(f"Long shots (first basket, double-doubles): {_ls_n} pick(s) journaled on paper.")
            # The likelihood board's paper book — hoops joined the board
            # on 2026-08-31, and its markets settle from the same
            # player_game_logs the ingest already writes.
            ml = ledger.log_most_likely(
                lconn, {"sport": args.league, "date": args.date, "games": out.get("games") or [],
                        "most_likely": out.get("most_likely") or []})
            # The matchup picks on paper, as the NFL's and MLB's (matchup_prop).
            from engine.matchpicks import journal_rows as _mp_rows
            _mp_n = ledger.log_most_likely(
                lconn, {"sport": args.league, "date": args.date, "games": out.get("games") or [],
                        "most_likely": _mp_rows(out.get("matchup_picks"), "prop")},
                depth=None, category="matchup_prop", grade_label="Matchup")
            if _mp_n:
                print(f"Matchup picks: {_mp_n} row(s) journaled on paper.")
            # The one board, per tier, on paper (engine/likelyboard).
            from engine import likelyboard as _lb
            _lb_n = _lb.journal(lconn, out, args.league, args.date)
            if _lb_n:
                print(f"Most Likely board: {_lb_n} row(s) journaled on paper.")
            # THE AUDIT'S SHADOW BOOK (engine/shadowbook): the gap log and the Likely Pick of the Day, in their own
            # file beside the journal, so nothing shown, staked or fitted reads them.
            from engine import shadowbook as _shadow
            # The markets on trial ride along for the gap log alone (`trial_rows`, above); the board never carries them.
            _sh_said = _shadow.say(_shadow.journal(dict(out, trial_rows=trial_rows), args.league, args.date))
            if _sh_said:
                print(_sh_said)
            # NOT THE PICK OF THE DAY: it is not on the board yet. It is
            # journaled after `potd.attach`, the relock and the publish —
            # see `ledger.journal_potd` at the end of this build.
            if ml:
                print(f"Most likely: {ml} row(s) journaled.")
            settled = ledger.settle_and_export(lconn, connect(), sport=args.league,
                                               logged=n + st)
            if n or st or settled:
                print(f"Journal: {n} {args.league.upper()} pick(s) + {st} "
                      f"stale flag(s) logged, {settled} settled.")
        except Exception as exc:
            print(f"⚠️  NBA journal skipped: {exc}")
        conn.close()
        _clock.mark("journal + settle")

    # §14: the parlay screen runs over the board that just cleared the
    # singles gates. §7 defers to Scalpy 3.0 for the NBA; §8 tightens the
    # WNBA hard — spread >= 9 kills favourite star props, Tier 3 is banned in
    # any ticket, and cross-game tickets are banned outright.
    # The outside view: what similar past spots actually did, counted off
    # this LEAGUE's own logs (never the other's — a WNBA minute and an NBA
    # minute are different units). Evidence only, never a price input.
    from engine.pipeline import _attach_comps
    out["comps"] = _attach_comps(out.get("recommendations") or [], args.league)
    from engine.parlays import attach
    attach(out, args.league)
    _clock.mark("comps + parlays")

    # The live win-probability track (2026-08-18, Ethan: "we should be
    # showing that for ALL live games") — same wiring as mlb_build and
    # nfl_build: the pull costs one credit for the whole slate and only
    # happens while a game is live; attaching from disk is free.
    try:
        from engine import livelines as _ll
        from engine.sources.oddsapi import NBA_TEAM_ABBR, WNBA_TEAM_ABBR
        _names = WNBA_TEAM_ABBR if args.league == "wnba" else NBA_TEAM_ABBR
        if args.league == "cbb":
            # College's names are the night's own (the board's teams table).
            _names = {t.get("name"): code for code, t in (out.get("teams") or {}).items()
                      if t.get("name")}
        _live_games = [g for g in out.get("games") or []
                       if (g.get("live") or {}).get("state") == "live"]
        if _live_games and (args.odds or args.live_lines):
            _n, _note = _ll.pull_and_record(args.league, _names)
            if _n:
                print(f"  Live line: {_note}")
        _midnight = datetime.datetime.now().replace(
            hour=0, minute=0, second=0, microsecond=0).timestamp()
        _tracked = _ll.attach(out.get("games") or [], args.league,
                              since=_midnight)
        if _tracked:
            print(f"  Live line: charting {_tracked} game(s)")
    except Exception as _exc:                                 # noqa: BLE001
        print(f"  ⚠️  live line tracking unavailable: {_exc}")

    # THE OPEN-BET TRACKER. Every board but MLB's lacked one, so this
    # league's Live tab read "No open bets on today's card" whatever the
    # journal held — and the tab's two panels (edge bets, Most Likely bets)
    # were empty here by construction. Same assembly as mlb_build's block,
    # behind one call (engine/livepicks.attach_tracker); a failure lands in
    # the JSON as `live_picks_error`, where the page can see it.
    from engine.livepicks import attach_tracker as _attach_tracker
    _tn = _attach_tracker(out, args.league)
    # THE PICK OF THE DAY, over the likelihood board this build just
    # assembled (engine/potd). One hook, every sport, so the bar cannot
    # drift between leagues; a failure lands in the JSON.
    from engine import potd as _potd
    # THE EXCHANGE'S FAIR BEFORE THE SELECTOR READS THE ROW. Order is
    # load-bearing: `potd.attach` picks off these rows, so a board
    # priced after the pick was chosen would carry exchange numbers
    # and a pick made without them — which looks like nothing wrong.
    from engine import exchangefair as _xf
    print(_xf.attach_to_board(out, args.league))
    # EVERY VENUE'S PRICE ON EVERY GAME, and the pregame record of them
    # that `engine/crowdfit` measures (engine/crowd). Never raises.
    from engine import crowd as _crowd
    print(_crowd.attach_to_board(out, args.league))
    # THE OPENING LINES, kept and compared (engine/lineopen) — after the crowd
    # hook, whose money split the against-the-money note reads.
    from engine import lineopen as _lo
    print(_lo.attach_to_board(out, args.league))
    # THE PREGAME SCAN AND SHAPES, KEPT PAST THE LAST TIP (`keep_pregame`, step ADW).
    _kept_pre = keep_pregame(out, args.out, args.date)
    if _kept_pre:
        print(f"  {_kept_pre}")
    # THE GAME REPORT (engine/leaguereport; Ethan, 2026-10-20: "I want you
    # too do all of it besides D"): every game written out, the NFL's
    # report in basketball's terms. Last of the game hooks, for the NFL's
    # reason: its market section reads the crowd and the opener.
    # ONE SIMULATOR ON EVERY PAGE (engine/simgameboard.attach_report_sims, 7 December 2026): what the report says of
    # our simulation is the Sim Games' own, the games a member watches; a game they have not played says nothing of one.
    try:
        from engine.simgameboard import attach_report_sims as _report_sims
        _sh, _sg = _report_sims(out.get("games"), args.league)
        print(f"  Sim Games numbers: {_sh} game(s) quote the Sim Games" + (f", {_sg} wait for theirs" if _sg else ""))
    except Exception as _rsx:                                 # noqa: BLE001
        print(f"  ⚠️  Sim Games numbers skipped: {_rsx}")
    from engine import leaguereport as _lgr
    print(f"  {_lgr.attach(out, args.league, meta=_gr_meta, out=args.out)}")
    _pn = _potd.attach(out, args.league, lines=potd_lines)
    if _pn:
        print(_pn)
    if _tn:
        print(f"Open-bet tracker: {_tn}")
    _clock.mark("live lines + tracker + exchange fair + crowd + openers + report")
    # THE WRITE STAGE'S PARTS (2026-11-09), as the NHL and NFL builds name
    # theirs: the same few jobs ran 9 seconds here and 35 there.
    import time as _wtime
    _wt = _wtime.monotonic()
    p = Path(args.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    from engine import ledger as _led
    # THE DAY'S CLAIM OUTRANKS TONIGHT'S BOARD. `potd.build` above
    # chose from the rows on the board just now; if this sport already
    # locked a Pick of the Day today, that one is the day's pick and
    # this puts it back. Read-only, never fatal, and a no-op until a
    # lock exists — see `ledger.relock_potd` and `potd.relock`.
    #
    # IT RUNS BEFORE PUBLISH BECAUSE THE FILE IS THE CARD. The journal
    # is opened further down, long after the board has been written,
    # so a swap made there would never reach the page — which is how
    # the MLB card spent 2026-09-15 showing a below-bar lean while the
    # record held a pick made that morning.
    # THE GAME LINES BESIDE THE BOARD: a pick named from one is found there
    # when a later build re-points the card at the day's lock.
    out["pick_of_the_day"] = _led.relock_potd(
        out.get("pick_of_the_day") or {}, (out.get("most_likely") or []) + potd_lines)
    _wt = _clock.lap("write the board", "relock pick of the day", _wt)
    # HOW CURRENT THE STATS THE MODEL READ ARE (engine/freshness), on the
    # board for the page's banner and the build's self-check.
    from engine import freshness as _fresh
    _fresh.stamp_board(out, str(out.get("sport") or "nba"))
    _wt = _clock.lap("write the board", "freshness", _wt)
    # THE NIGHT'S MOST LIKELY BOARD, KEPT PAST THE LAST TIP (`keep_likely`, step ADZ): after the Pick of the Day and
    # its relock, so nothing that chooses or journals a pick reads it.
    _kept_ml = keep_likely(out, args.out, args.date)
    if _kept_ml:
        print(f"  {_kept_ml}")
    gate.publish(out, p)
    _wt = _clock.lap("write the board", "publish", _wt)
    # The light copy the Home page draws first (engine/lightboard),
    # published the same way so the paywall strips the same keys.
    try:
        from engine import lightboard
        _, _lfull = gate.publish(lightboard.light(out, str(out.get("sport") or "")), lightboard.light_path(p))
        print(lightboard.report(gate.board_source(p), _lfull))
    except Exception as _lexc:                                # noqa: BLE001
        print(f"⚠️  Light board skipped: {_lexc}")
    _wt = _clock.lap("write the board", "light board", _wt)
    # TONIGHT IN FANTASY POINTS (engine/fantasy_daily, 2026-10-27): the
    # board's projections added up, beside it. Never fatal.
    from engine import fantasy_daily as _fd
    print("  " + _fd.build(str(out.get("sport") or args.league), out, p))
    _clock.lap("write the board", "fantasy tonight", _wt)
    _clock.mark("write the board")
    # AND THE PICK OF THE DAY, to its own book — HERE, once it exists and
    # the relock above has re-pointed it at today's lock. The journal
    # block runs before `potd.attach`, so journaling it there recorded
    # nothing on every build from 2026-09-15 to 2026-10-14. Under the
    # league that made it (a WNBA pick goes to the bench's book).
    _jn = _led.journal_potd(out.get("pick_of_the_day") or {})
    if _jn:
        print(_jn)
    # THE NBA CUP (engine/nbacup; Ethan, 2026-10-29: "do all 3"): its groups,
    # the differential tiebreaker and our chances, off the futures board's
    # ratings. The NBA's only, and never at the board's expense.
    if args.league == "nba":
        try:
            from engine import nbacup as _cup
            _cconn = connect()
            try:
                print(f"  {_cup.publish(_cconn, datetime.date.fromisoformat(args.date), out_path=str(Path(args.out).with_name('nba_cup.json')))}")
            finally:
                _cconn.close()
        except Exception as _cx:                              # noqa: BLE001
            print(f"  ⚠️  NBA Cup skipped: {type(_cx).__name__}: {_cx}")
    # THE NCAA TOURNAMENT (engine/ncaarace; Ethan, 2026-11-14: "make it like
    # nba cup ... I want all the features like this is a complete sport"):
    # the field if the season ended today, the bubble, every conference's
    # race and our chances, and from selection Sunday the bracket — college
    # basketball's NBA Cup page. Played out again at most every two hours,
    # and never at the board's expense.
    if args.league == "cbb":
        try:
            from engine import ncaarace as _ncaa
            _nconn = connect()
            try:
                print(f"  {_ncaa.publish(_nconn, datetime.date.fromisoformat(args.date), out_path=str(Path(args.out).with_name('ncaa_race.json')))}")
            finally:
                _nconn.close()
        except Exception as _nx:                              # noqa: BLE001
            print(f"  ⚠️  NCAA race skipped: {type(_nx).__name__}: {_nx}")
    _clock.mark("pick of the day journal + NBA Cup")
    if picks_result:
        c = picks_result["counts"]
        print(f"NBA {args.date}: {c['props_analyzed']} props → "
              f"{c['picks']} pick(s), {c['near_misses']} near-miss(es). "
              f"Wrote {args.out}")
        if picks_result["no_qualifying"]:
            print("No qualifying plays at current lines — correct output, "
                  "not a failure.")
    else:
        print(f"NBA {args.date}: {out['status']}. Wrote {args.out}")


if __name__ == "__main__":
    main()
