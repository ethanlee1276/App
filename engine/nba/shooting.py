"""Shooting regressed: points and threes rebuilt from shot volume.

Ethan, 2026-11-04: "work on the nba most likely and edge bets ... find and
invent more tools and data ... to make better picks."

THE MEASUREMENT (2026-11-04, the NBA lab). Two full seasons of the league's
own play-by-play (2024-25 and 2025-26, every game; engine/nba/stints rebuilt
each and its box scores matched every final), every player-game with 10+
minutes and 5+ earlier games for his club: his rate times the minutes he
actually played, against what he did. The constants were chosen on 2024-25
and judged on 2025-26, which they never saw:

* **Threes** as his three-point ATTEMPTS a minute over the same games as
  his rate, times a 3P% read over his last 60 games and shrunk toward the
  league's by 250 attempts: error 1.68% lower than threes a minute
  (16,248 player-games; this module itself, judged the same way).
* **Points** as twos, threes and free throws a minute, each make rate
  shrunk the same way (twos by 150 attempts, threes by 250, free throws by
  50): error 0.99% lower than points a minute. A simple "he's shooting
  above his norm" discount managed 0.47%.

WHY IT WORKS. Attempts are a player's role and his coach's choice; makes
are that plus luck. Twenty games is about 100 threes for a starter, and a
3P% over 100 attempts swings ±5 points on luck alone, so a rate that counts
makes carries last month's luck straight into tonight's number. The
attempts carry over; the luck regresses. A board priced on raw makes calls
a hot shooter's over an edge the market has already discounted.

Pure functions plus two reads of `player_game_logs` (the columns the
ingest has stored since 2026-10-20). Anything missing returns None, and the
projection keeps its raw rate: no claim beats a guessed one.
"""

from __future__ import annotations

import os

#: The box-score columns a shot read needs, per game.
SHOT_KEYS = ("fgm", "fga", "fg3m", "fg3a", "ftm", "fta")

#: Attempts of the league's percentage a player's own record is shrunk
#: toward (measured, 2024-25 fit, 2025-26 test).
K2, K3, KF = 150.0, 250.0, 50.0
#: His long-run record: his last this-many games, any club, any season.
LONG_GAMES = 60
#: The league's own percentages over both lab seasons, used when the logs
#: cannot give a current one (2024-25 / 2025-26: 36.0% and 36.0% from
#: three, 54.5% and 55.0% on twos, 78.0% and 78.3% at the line).
LEAGUE_FALLBACK = {"p3": 0.360, "p2": 0.548, "pf": 0.781}
#: College's, 2025-26's Division I box scores: a shorter three, and fewer
#: of everything made, than the NBA's.
LEAGUE_FALLBACK_BY = {"nba": LEAGUE_FALLBACK, "cbb": {"p3": 0.338, "p2": 0.519, "pf": 0.722}}
#: A recent window where fewer of his minutes than this carry shot
#: columns is too thin a volume read; the raw rate stands.
MIN_SHOT_SHARE = 0.8
#: The markets whose projection the read moves: points and threes, and
#: the combos that hold points (only their points part moves).
POINTS_COMBOS = ("pra", "pts_reb", "pts_ast")
MOVED = ("pts", "fg3m") + POINTS_COMBOS
#: Leagues measured. The WNBA was not (its own percentages, its own lab).
#: College basketball was, on its own five seasons (2026-11-13,
#: docs/CBB_LAB.md: points 0.4-0.5% closer, threes 1.2-1.3%, every judged
#: season), against its own percentages (`LEAGUE_FALLBACK_BY` until the
#: box's logs can say).
LEAGUES = ("nba", "cbb")
#: What each league's read says it was measured to do, on the pick.
MEASURED = {"nba": {"fg3m": "1.68%", "pts": "0.99%"}, "cbb": {"fg3m": "1.2%", "pts": "0.5%"}}


#: A MAN NEW TO HIS CLUB (29 December 2026). His rate reads his games for this club alone, so until he has twenty the
#: shots a minute above rest on a handful of nights: a trade's first weeks, a summer move's first two months, a college
#: transfer's whole autumn. His old club's last twenty games' shots join them at a tenth of a minute for each minute.
#: Measured on ESPN's box scores, this module's own read with and without it, his games four to twenty for a new club,
#: at the minutes he played; the tenth was the choice for points of every season but the one judged, in both leagues:
#:
#:                                         points                          threes
#:     NBA, 8,610 games of 434 men         1.7% closer (1.3 to 2.4)        1.5% closer (0.9 to 2.3)
#:       his fourth to sixth game          5.0%                            4.3%
#:     college, 60,709 games of 3,795      1.3% closer (1.0 to 1.7)        1.2% closer (0.7 to 1.7)
#:       his fourth to sixth game          3.8%                            3.3%
#:
#: closer in every season (2022-23 to 27 December 2026), 5.3 to 13 standard errors by man. His MINUTES are left alone:
#: the old club's told nothing his first three games for the new one had not. Rebounds, assists, steals and blocks read
#: any club already (engine/nba/rates).
#: On this season's settled picks for such men, those it moved toward by over 3% hit 52.5% of 101 in the NBA and 57.1%
#: of 35 in college (54.6 and 52.9 needed), those it moved against 42.2% of 64 and 44.4% of 45 (54.0 and 52.2 needed).
#: Those picks prove nothing: counted by man the two sides differ by 0.7 (NBA) and 1.0 (college) standard errors, and moves
#: dealt out at random do as well 16 and 25 times in 100. The box scores are the evidence.
#: OFF until the owner says so (``QB_HOOPS_NEW_CLUB=on``): it can change which picks post.
NEW_CLUB_ENV, NEW_CLUB_W, NEW_CLUB_GAMES = "QB_HOOPS_NEW_CLUB", 0.1, 20


def new_club_on() -> bool:
    return os.environ.get(NEW_CLUB_ENV, "off").strip().lower() in ("on", "1", "true", "yes")


def enabled() -> bool:
    """On unless ``QB_NBA_SHOOTING=0`` — the switch the box's replay uses to
    measure the board with and without it (`nbashootfit.py`)."""
    return os.environ.get("QB_NBA_SHOOTING", "1").strip() not in ("0", "off", "false", "no")


def shrunk(made: float, att: float, k: float, league: float) -> float:
    """His make rate with ``k`` attempts of the league's added."""
    return (made + k * league) / (att + k)


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def game_shots(g: dict) -> dict | None:
    """One stored game's shot columns, or None when any is missing."""
    out = {}
    for k in SHOT_KEYS:
        v = _num((g or {}).get(k))
        if v is None:
            return None
        out[k] = v
    return out


def sums(games: list, wts: list | None = None) -> dict:
    """Totals over games that carry their shot columns, with the minutes
    and points of exactly those games; each game times its weight in
    ``wts`` when given (engine/nba/recency.weights, step AKD)."""
    tot = dict.fromkeys(SHOT_KEYS + ("min", "pts"), 0.0)
    tot["games"] = 0
    for i, g in enumerate(games or []):
        s = game_shots(g)
        if s is None:
            continue
        w = 1.0 if wts is None else (wts[i] if i < len(wts) else 0.0)
        for k, v in s.items():
            tot[k] += w * v
        tot["min"] += w * float(_num(g.get("min")) or 0.0)
        tot["pts"] += w * float(_num(g.get("pts")) or 0.0)
        tot["games"] += 1
    return tot


def bundle(recent: list, longrun: list, league: dict | None = None, league_key: str = "nba",
           market: str | None = None) -> dict | None:
    """What a prop carries for the read: ``{"recent": sums, "long": sums,
    "league": pcts}`` — ``recent`` the games his rate is read from (his
    newest first, each a stored game ``{market: value}``), ``longrun`` his
    last LONG_GAMES games any club. None when there is nothing to read."""
    if not recent:
        return None
    r = sums(recent)
    mins = sum(float(_num((g or {}).get("min")) or 0.0) for g in recent)
    if r["games"] == 0 or mins <= 0 or r["min"] < MIN_SHOT_SHARE * mins:
        return None
    lg = dict(LEAGUE_FALLBACK_BY.get(league_key, LEAGUE_FALLBACK))
    lg.update({k: v for k, v in (league or {}).items() if k in lg and v})
    # His old club's shots (`NEW_CLUB_W`): the long run's games past the ones his rate reads.
    old = (sums((longrun or [])[r["games"]:r["games"] + NEW_CLUB_GAMES])
           if new_club_on() and len(recent) < NEW_CLUB_GAMES else None)
    # His shot volume leans to his newest games as his rate does (engine/nba/recency, step AKD): the rebuilt and the
    # raw rate both read the weighted twenty, so the multiplier swaps like for like. The long-run percentages do not.
    from . import recency as _recency
    hl = _recency.half_life(league_key, market or "pts")
    if hl:
        r = sums(recent, _recency.weights([(g or {}).get("min") for g in recent], hl))
    out = {"recent": r, "long": sums(longrun or recent), "league": lg}
    if old and old["min"] > 0:
        out["old_club"] = old
    return out


def structural(read: dict) -> dict | None:
    """Per-minute points and threes rebuilt from volume and shrunk makes:
    ``{"pts", "fg3m", "p2", "p3", "pf", "p3_recent"}``, or None."""
    if not read:
        return None
    r, lr, lg = read["recent"], read["long"], read["league"]
    if r["min"] <= 0:
        return None
    o = read.get("old_club") or {}
    vol = {k: r[k] + NEW_CLUB_W * o[k] for k in ("fga", "fg3a", "fta", "min")} if o else r
    a2 = (vol["fga"] - vol["fg3a"]) / vol["min"]
    a3 = vol["fg3a"] / vol["min"]
    af = vol["fta"] / vol["min"]
    p3 = shrunk(lr["fg3m"], lr["fg3a"], K3, lg["p3"])
    p2 = shrunk(lr["fgm"] - lr["fg3m"], lr["fga"] - lr["fg3a"], K2, lg["p2"])
    pf = shrunk(lr["ftm"], lr["fta"], KF, lg["pf"])
    return {"pts": 2 * a2 * p2 + 3 * a3 * p3 + af * pf, "fg3m": a3 * p3,
            "p2": p2, "p3": p3, "pf": pf,
            "p3_recent": (r["fg3m"] / r["fg3a"]) if r["fg3a"] else None,
            "pts_raw": r["pts"] / r["min"], "fg3m_raw": r["fg3m"] / r["min"]}


def projection_mult(stat: str, rate: float, read: dict | None,
                    league_key: str = "nba") -> tuple[float, str]:
    """``(multiplier, note)`` on a projection whose per-minute rate is
    ``rate``: the rebuilt rate over the raw one, from the same games. For
    a combo only its points part is rebuilt. (1.0, "") when the read is
    off, unmeasured for this league or market, or missing."""
    if (stat not in MOVED or league_key not in LEAGUES or not enabled()
            or not rate or rate <= 0):
        return 1.0, ""
    s = structural(read)
    if not s:
        return 1.0, ""
    if stat == "fg3m":
        if s["fg3m_raw"] <= 0 and s["fg3m"] <= 0:
            return 1.0, ""
        new = s["fg3m"]
        raw = s["fg3m_raw"]
        if raw <= 0:
            return 1.0, ""
        m = new / raw
        lately = s["p3_recent"]
        note = (f"Threes read as attempts times the 3P% over the last {LONG_GAMES} games "
                f"({s['p3']:.1%} shrunk toward the league's), not recent makes"
                + (f" — {lately:.1%} lately" if lately is not None else "")
                + f" (measured: {MEASURED.get(league_key, MEASURED['nba'])['fg3m']} closer on a season it never saw)")
    else:
        if s["pts_raw"] <= 0:
            return 1.0, ""
        # Swap the points part of the rate: raw points out, rebuilt in.
        new_rate = rate - s["pts_raw"] + s["pts"] if stat != "pts" else s["pts"]
        base_rate = rate if stat != "pts" else s["pts_raw"]
        if base_rate <= 0 or new_rate <= 0:
            return 1.0, ""
        m = new_rate / base_rate
        note = (f"Points read from shot volume at long-run percentages "
                f"(2s {s['p2']:.1%}, 3s {s['p3']:.1%}, FTs {s['pf']:.1%}, shrunk toward the league's), "
                f"not recent makes (measured: {MEASURED.get(league_key, MEASURED['nba'])['pts']} closer on a "
                f"season it never saw)")
    if read.get("old_club"):
        # "Before those" and not "for the last team": a man back at the club he left, or back from a whole season out,
        # has older games for this same one past the two seasons his rate reads.
        note += (f"; the player has only {read['recent']['games']} recent games for this team, so the shots taken before "
                 "those count too, at a tenth (measured: closer in every season)")
    m = round(m, 4)
    if abs(m - 1.0) < 0.005:
        return 1.0, ""
    return m, note


def longrun(conn, sport: str, players, n: int = LONG_GAMES, before: str | None = None) -> dict:
    """`_longrun`, kept between builds while the league's logs and the
    slate's names hold (engine/logcache, 2026-11-09): every priced player's
    last games for his shot columns, 4.4 seconds of the NBA build's context
    reads at 09:34 on 9 November, read again on every build of the same
    slate. Keyed on every season of the league, the names asked for (a
    digest) and ``before``. ``players`` as ``{name: his school}`` is
    college's (`_longrun`)."""
    names = sorted({p for p in players if p})
    if not names:
        return {}
    import hashlib
    from .. import collegenames, logcache
    asked = players if sport == collegenames.SPORT and isinstance(players, dict) else names
    said = [f"{p}@{asked[p]}" for p in names] if asked is players else names
    return logcache.memo(conn, f"nba_shooting_long{int(n)}", sport, None,
                         lambda: _longrun(conn, sport, asked, n, before), code=__file__,
                         extra={"names": hashlib.sha1("\n".join(said).encode()).hexdigest(),
                                "before": before})


def _longrun(conn, sport: str, players, n: int = LONG_GAMES, before: str | None = None) -> dict:
    """``{player: [stored games, newest first]}`` — his last ``n`` games with
    shot columns, any club, any season (``before`` an ISO date to read
    history as of then). One query for every name asked.

    COLLEGE'S NAMESAKES (29 December 2026, engine/collegenames): asked as
    ``{name: his school}``, another school's man with his name is never read
    as him."""
    from .. import collegenames
    names = sorted({p for p in players if p})
    if not names:
        return {}
    apart = (collegenames.apart(conn, players)
             if sport == collegenames.SPORT and isinstance(players, dict) else {})
    out: dict = {}
    q = ("SELECT player, period, market, value, team FROM player_game_logs WHERE sport=? "
         "AND market IN (%s) AND player IN (%s)" % (",".join("?" * (len(SHOT_KEYS) + 2)),
                                                     ",".join("?" * len(names))))
    args = [sport, *SHOT_KEYS, "min", "pts", *names]
    if before:
        q += " AND period < ?"
        args.append(before)
    games: dict = {}
    for r in conn.execute(q, args):
        if apart and r[4] in apart.get(r[0], ()):
            continue
        games.setdefault(r[0], {}).setdefault(str(r[1]), {})[r[2]] = r[3]
    for p, by_day in games.items():
        days = sorted(by_day, reverse=True)
        out[p] = [by_day[d] for d in days if game_shots(by_day[d]) is not None][:n]
    return out


def _shot_sums(conn, sport: str, since: str | None = None, season=None, null_season: bool = False) -> dict:
    """``{market: total}`` of the shot columns, off the table: every season, one season, or the rows filed with no
    season; from ``since`` (an ISO date) when given."""
    q = ("SELECT market, SUM(value) FROM player_game_logs WHERE sport=? "
         "AND market IN (%s)" % ",".join("?" * len(SHOT_KEYS)))
    args: list = [sport, *SHOT_KEYS]
    if null_season:
        q += " AND season IS NULL"
    elif season is not None:
        q += " AND season=?"
        args.append(int(season))
    if since:
        q += " AND period >= ?"
        args.append(since)
    return {r[0]: float(r[1] or 0.0) for r in conn.execute(q + " GROUP BY market", args)}


def _league_shots(conn, sport: str, since: str | None = None) -> dict:
    """The shot columns' totals from ``since``, each season's kept on its own for the day's window (step AEI, 24
    November 2026: college basketball summed a year of every player's shots on every build, about 44 seconds of
    its "context reads", for percentages a night barely moves). A night's rows read this season's again; the
    totals are the one read's, sums of whole makes and tries."""
    from .. import logcache
    if not since or not logcache.enabled_for(conn):
        return _shot_sums(conn, sport, since)
    seasons, nulls = logcache.stored_seasons(conn, sport)
    parts = [_shot_sums(conn, sport, since, null_season=True)] if nulls else []
    parts += [logcache.memo(conn, "nba_shot_sums", sport, [s],
                            lambda s=s: _shot_sums(conn, sport, since, season=s),
                            code=__file__, extra={"since": str(since)}) for s in seasons]
    tot: dict = {}
    for part in parts:
        for k, v in part.items():
            tot[k] = tot.get(k, 0.0) + float(v)
    return tot


def league_pcts(conn, sport: str, since: str | None = None) -> dict:
    """The league's 2P%, 3P% and FT% from the stored logs (``since`` an ISO
    date), or {} when there are too few shots to say."""
    tot = _league_shots(conn, sport, since)
    if tot.get("fg3a", 0) < 5000 or tot.get("fga", 0) < 20000 or tot.get("fta", 0) < 5000:
        return {}
    return {"p3": tot["fg3m"] / tot["fg3a"],
            "p2": (tot["fgm"] - tot["fg3m"]) / (tot["fga"] - tot["fg3a"]),
            "pf": tot["ftm"] / tot["fta"]}
