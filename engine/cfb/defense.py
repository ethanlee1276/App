"""What each college defence gives up to each position — from our own logs.

Ethan, 2026-09-23, after the NFL got its matchup model: "go do the same
work you just did for nfl but for CFB."

`engine/cfb/props._game_objects` gave every college defence a LEAGUE
AVERAGE profile, on the grounds that college "has no equivalent ingest".
It has: every stored player game (`player_game_logs`, sport 'cfb') names
its opponent and carries the player's roster position, which is exactly
what engine/defensevs rates the NFL from. This turns those rows into the
same per-game shape and hands them to the same code.

TWO COLLEGE RULES.

  * FBS AGAINST FBS ONLY. A Group-of-Five school's day against an FCS
    team is not a measurement of either defence, and an FCS team plays
    one or two stored games a year — enough to drag the league average
    and never enough to rate. A school counts as FBS when it has
    FBS_MIN_GAMES stored games in this season or either of the two
    before it.
  * NOTHING BEFORE THE FIRST GAME. In week one there is no current
    season to rate, and last season's defence has lost a quarter of its
    players to the portal; the card would claim a matchup it cannot see.
    From the first game on, the current season is shrunk toward last
    season's rating by defensevs.SHRINK_GAMES — the same shrink the NFL
    uses, and the college fit was flat across 6, 12 and 20 games.

How much of a rating reaches one player, per market and position, is
measured by `python3 cfbdefensefit.py` (engine/cfb/defensefit.py) and
lives in defensevs.TRANSFER_CFB.
"""
from __future__ import annotations

import datetime as _dt

from .. import defensevs as D

#: Stored games in a season for a school to count as FBS.
FBS_MIN_GAMES = 8

#: `player_game_logs` market -> the nflverse column defensevs reads.
COLUMN = {"rec_yds": "receiving_yards", "receptions": "receptions", "rush_yds": "rushing_yards",
          "pass_yds": "passing_yards", "pass_td": "passing_tds", "rec_td": "receiving_tds",
          "rush_td": "rushing_tds", "carries": "carries", "pass_att": "attempts",
          # The volume markets and interceptions (2026-10-05): rated for the
          # card; interceptions in the number (defensevs.TRANSFER_CFB).
          "pass_cmp": "completions", "pass_int": "passing_interceptions"}


def fbs_teams(conn, season: int) -> set:
    """Schools with FBS_MIN_GAMES stored games in this season or the two before."""
    out: set = set()
    for s in (season, season - 1, season - 2):
        counts: dict = {}
        for r in conn.execute("SELECT home, away FROM games WHERE sport='cfb' AND season=?", (s,)):
            for t in (r[0], r[1]):
                counts[t] = counts.get(t, 0) + 1
        out |= {t for t, n in counts.items() if n >= FBS_MIN_GAMES}
    return out


def _week(first: str, period: str) -> int:
    try:
        return (_dt.date.fromisoformat(str(period)[:10]) - _dt.date.fromisoformat(str(first)[:10])).days // 7 + 1
    except ValueError:
        return 0


def wide_rows(conn, season: int, before: str | None = None, fbs: set | None = None) -> list[dict]:
    """One row per player-game in the nflverse shape defensevs reads, FBS
    against FBS, played before ``before`` (an ISO date) when it is given."""
    fbs = fbs_teams(conn, season) if fbs is None else fbs
    q = ("SELECT period, player, team, opponent, position, market, value FROM player_game_logs "
         "WHERE sport='cfb' AND season=? AND market IN (%s)" % ",".join("?" * len(COLUMN)))
    args: list = [int(season), *COLUMN]
    if before:
        q += " AND period < ?"
        args.append(str(before)[:10])
    rows: dict = {}
    for r in conn.execute(q, args):
        team, opp = r[2], r[3]
        if team not in fbs or opp not in fbs:
            continue
        row = rows.setdefault((r[0], r[1], team), {
            "player_id": f"{r[1]}|{team}", "player_display_name": r[1], "position": (r[4] or "").upper(),
            "opponent_team": opp, "team": team, "season_type": "REG", "period": r[0]})
        row[COLUMN[r[5]]] = float(r[6] or 0.0)
    if not rows:
        return []
    first = min(r["period"] for r in rows.values())
    out = []
    for row in rows.values():
        row["week"] = _week(first, row["period"])
        if row["week"] > 0:
            out.append(row)
    return out


def ratings(conn, season: int, before: str | None = None) -> dict:
    """{school: {stat: rating}} for tonight: this season's games before
    ``before``, shrunk toward last season's. Empty before the first game.

    KEPT UNTIL ITS ROWS CHANGE (engine/logcache, 2026-11-09): 5.6 seconds of
    the college build's slate at 08:35 on 9 November, every build. Keyed on
    the two seasons' logs, the day it stops before and the schools counted
    as FBS (read off the games table, cheaply, on every call)."""
    import hashlib
    from .. import logcache
    season = int(season)
    fbs = fbs_teams(conn, season)
    extra = {"before": str(before)[:10] if before else None,
             "fbs": hashlib.sha1("|".join(sorted(fbs)).encode()).hexdigest()}
    return logcache.memo(conn, "cfb_defense", "cfb", (season - 1, season),
                         lambda: _ratings(conn, season, before, fbs),
                         code=(__file__, D.__file__), extra=extra)


def _ratings(conn, season: int, before, fbs: set) -> dict:
    """`ratings`, read from the table, each rating in `defensevs.FACED_W_CFB` carrying its ``faced`` read beside its
    ``factor`` (`faced_from_rows`, step ALE)."""
    now = wide_rows(conn, season, before, fbs)
    if not now:
        return {}
    last = wide_rows(conn, season - 1, None, fbs)
    prior = D.ratings(last, 99) if last else None
    out = D.ratings(now, 99, prior=prior)
    for team, got in faced_from_rows(now, tuple(D.FACED_W_CFB)).items():
        for stat, v in got.items():
            r = (out.get(team) or {}).get(stat)
            if r is not None:
                r["faced"] = round(v, 4)
    return out


#: THE OFFENSES A DEFENCE FACED (step ALE). An offense's own level a game so far this season is shrunk toward the
#: league's by this many games (college basketball's AKY used the same).
OFFENSE_SHRINK = 8.0
#: Games of faced evidence before a defence carries a faced read at all.
FACED_MIN_GAMES = 3


def faced_from_rows(rows: list[dict], stats=("rb_rush_yds",), shrink: float = D.SHRINK_GAMES) -> dict:
    """``{defence: {stat: faced factor}}`` from `wide_rows`' rows of one season: walked a date at a time, each game's
    total allowed to the stat's position over that offense's own level a game BEFORE the date (shrunk toward the
    league's by OFFENSE_SHRINK games); a defence's read is the mean of those over the league's mean of them, shrunk
    toward 1 by ``games / (games + shrink)``, from FACED_MIN_GAMES games. A college defence's yards allowed carry its
    schedule; this reads them against the offenses that gained them."""
    games: dict = {}
    for r in rows or []:
        g = D.GROUP_OF.get(str(r.get("position") or "").upper())
        if not g:
            continue
        slot = games.setdefault((str(r.get("period") or "")[:10], str(r.get("team") or ""),
                                 str(r.get("opponent_team") or "")), {})
        for stat in stats:
            group, cols, _words = D.STATS[stat]
            if group == g:
                slot[stat] = slot.get(stat, 0.0) + sum(D._f(r, c) for c in cols)
    by_day: dict = {}
    for (day, off, dfn), got in games.items():
        if off and dfn and got:
            by_day.setdefault(day, []).append((off, dfn, got))
    off_tot: dict = {}
    lg = {st: [0.0, 0] for st in stats}
    acc: dict = {}
    for day in sorted(by_day):
        todays = by_day[day]
        for off, dfn, got in todays:
            for st, v in got.items():
                if not lg[st][1]:
                    continue
                league = lg[st][0] / lg[st][1]
                t, n = off_tot.get(off, {}).get(st, (0.0, 0))
                level = (t + OFFENSE_SHRINK * league) / (n + OFFENSE_SHRINK)
                if level > 0:
                    a = acc.setdefault(dfn, {}).setdefault(st, [0.0, 0])
                    a[0] += v / level
                    a[1] += 1
        for off, _dfn, got in todays:
            for st, v in got.items():
                o = off_tot.setdefault(off, {}).setdefault(st, [0.0, 0])
                o[0] += v
                o[1] += 1
                lg[st][0] += v
                lg[st][1] += 1
    out: dict = {}
    for st in stats:
        tot = sum(a[st][0] for a in acc.values() if st in a)
        cnt = sum(a[st][1] for a in acc.values() if st in a)
        if not cnt or tot <= 0:
            continue
        league = tot / cnt
        for dfn, a in acc.items():
            if st in a and a[st][1] >= FACED_MIN_GAMES:
                t, n = a[st]
                out.setdefault(dfn, {})[st] = 1.0 + ((t / n) / league - 1.0) * n / (n + shrink)
    return out
