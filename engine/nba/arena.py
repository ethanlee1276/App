"""THE ARENA'S STAT CREW (step AKX, 1 December 2026).

An assist and a rebound are calls the home arena's stat crew makes, and college crews make them very differently;
the home court's league-wide lift (engine/nba/context.home_factor, step AJV: college assists 12.9% more at home) is
the average of them, not each one. Each arena is read twice, walked over every logged game in date order:

* its OWN SIDE: the home club's assists (rebounds) in its home games over that club's level on the road (its road
  games, every road crew, newest first at half-life HALF_LIFE games), and
* its VISITORS: the visiting club's numbers there over the visitors' own road level,

each read over the arena's home games (newest first, half-life HALF_LIFE), against the league's mean of that read,
shrunk by ``n / (n + k)`` (n its home games weighed). A player's rate already carries the arenas of his recent games
(half of them his own), so his number moves by tonight's read (his own side's at home, the host's visitor read on the
road) over the reads of his twenty games, weighed by his minutes in each. PRA moves by its assists and rebounds parts,
weighted by his own mix of the parts (as AJV and the matchup read a combo).

Measured on five college seasons of ESPN's box scores (2022-2026), every player-game walked through the board's own
projection, each season held out, with the board's home court (AJV) and its matchup read (engine/hoopsdvp, college's
schedule-weighted base included) on both sides: assists at k = 82 read closer in every season at the practice line
and a book-like line, every priced player-game and the 20+ minute regulars alike, on the board's curve today and
after the count switch (Brier 0.011% to 0.23%), the squared error 0.07% to 0.38% closer (k = 41 and 164 held too);
rebounds at k = 164 likewise (Brier 0.002% to 0.06%, squared error 0.005% to 0.085%; 82 held too, 20 and 41 lost
2022 by a hair); PRA through its parts by his mix, at those two sizes, held every check (0.003% to 0.045%; 0.006% to
0.071%). Each read alone held every check for assists at k = 82, and the two together read closer than either. 2022,
with no arena history behind it, moved least. The NBA's crews did not hold once its
matchup read was on both sides (an arena's visitor read is mostly the home club's defense, which that read already
carries): the NBA reads as before. Off without a deploy: ``sudo ./deploy/setenv.sh CBB_ARENA off``.

POINTS READ THE ARENA TOO (step AKY, 1 December 2026). A point is no crew's call; what a college arena's points read
carries is the building and its club: each club's own edge at home past the league's home court, and how visitors
score there across seasons (a pack-line program holds visitors down year after year, which this season's matchup
read only learns as its games come in). The same two reads on the same walk, with home court and the matchup read
(the defences' points read halfway against the offenses they faced: engine/hoopsdvp, step AKY) on both sides: at
k = 164 closer in every season at the practice line and the book-like line, every priced player-game and the regulars
alike, on the board's curve today and after the count switch (Brier 0.003% to 0.054%), the squared error 0.006% to
0.088% closer; k = 82 held too, 41 lost 2022's regulars at the book-like line by a hair and 20 lost more (with the
raw matchup read alone 41 to 164 held). Through PRA, points lost 2022's book-like line at every size (by 0.001% to
0.010%), so PRA still moves by its assists and rebounds only. Threes did not read the arena: at every size each
check lost one to five of the five seasons, with the matchup read's tries on both sides; they read as before.
"""
from __future__ import annotations

ARENA_LEAGUES = ("cbb",)
ARENA_ENV = "CBB_ARENA"
#: Each stat's shrink toward the league: ``n / (n + k)``, n the arena's home games weighed.
ARENA_K = {"ast": 82.0, "reb": 164.0, "pts": 164.0}
STATS = tuple(ARENA_K)
#: A side's games (a club's road games, an arena's home games) are weighed by this half-life, newest first.
HALF_LIFE = 82.0
#: The fewest weighed games behind a club's road level, or an arena's read, before it says anything.
MIN_GAMES = 5.0
#: His rate's games: the newest twenty, weighed by his minutes in each, as the walks read them.
WINDOW = 20
#: A bound on the step, far outside what the walks saw.
CLAMP = (0.75, 1.33)
#: The seasons an arena reads: the board's and up to this many before the oldest of them (the walks read up to four
#: seasons behind each night; fewer seasons on file only shrink the reads harder).
EXTRA_SEASONS = 3
#: The combos read through their parts, weighed by his mix of all of them; only these parts move (points through PRA
#: did not hold every season: step AKY).
_COMBO = {"pra": ("pts", "reb", "ast")}
COMBO_READS = ("ast", "reb")
_WORDS = {"ast": "assists", "reb": "rebounds", "pts": "points"}


def arena_on() -> bool:
    """College props read the arena's stat crew (step AKX) unless the switch says off."""
    import os
    return os.environ.get(ARENA_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def arena_seasons(seasons) -> list:
    """The board's seasons and the EXTRA_SEASONS before the oldest of them."""
    s = sorted({int(x) for x in (seasons or [])})
    return [s[0] - i for i in range(EXTRA_SEASONS, 0, -1)] + s if s else []


def team_games(conn, sport: str, seasons=None) -> dict:
    """``{(day, club): {"home": 1 or 0, "opp": opponent, "ast": assists, "reb": rebounds, "pts": points}}``: every
    club-game's assists, rebounds and points (its players' logged numbers summed), off player_game_logs. Kept until
    its rows change (engine/logcache)."""
    def _read():
        q = ("SELECT period, team, opponent, home, market, SUM(value) FROM player_game_logs WHERE sport=? "
             "AND market IN ('ast', 'reb', 'pts')")
        args: list = [sport]
        if seasons:
            q += f" AND season IN ({','.join('?' * len(seasons))})"
            args += list(seasons)
        out: dict = {}
        for day, team, opp, home, market, total in conn.execute(
                q + " GROUP BY period, team, opponent, home, market", args):
            if not team or not opp or home is None:
                continue
            g = out.setdefault((str(day)[:10], team), {"home": 1 if home in (1, True, "1") else 0, "opp": opp,
                                                       "ast": 0.0, "reb": 0.0, "pts": 0.0})
            g[market] = g.get(market, 0.0) + float(total or 0.0)
        return out
    if seasons:
        from .. import logcache
        return logcache.memo(conn, "arena_games", sport, seasons, _read, code=__file__)
    return _read()


def reads(games: dict | None) -> dict:
    """``{"own": {arena: {stat: factor}}, "visitors": {arena: {stat: factor}}}``: each arena's two reads (see the
    module), walked over ``games`` (`team_games`) in date order. A game counts once both clubs are logged with one at
    home; an arena or a club short of MIN_GAMES weighed games is not read."""
    by_day: dict = {}
    for (day, team), g in (games or {}).items():
        if g.get("home") != 1:
            continue
        other = (games or {}).get((day, g.get("opp")))
        if other is None or other.get("home") != 0:
            continue
        by_day.setdefault(day, []).append((team, g["opp"], g, other))
    dec = 0.5 ** (1.0 / HALF_LIFE)
    road: dict = {}
    acc: dict = {"own": {}, "visitors": {}}
    for day in sorted(by_day):
        for home, away, gh, ga in sorted(by_day[day], key=lambda x: (x[0], x[1])):
            for club, g, kind in ((home, gh, "own"), (away, ga, "visitors")):
                lv = road.get(club)
                if lv and lv[1] >= MIN_GAMES:
                    a = acc[kind].setdefault(home, [dict.fromkeys(STATS, 0.0), 0.0])
                    for s in STATS:
                        level = lv[0][s] / lv[1]
                        a[0][s] = a[0][s] * dec + (float(g.get(s) or 0.0) / level if level > 0 else 1.0)
                    a[1] = a[1] * dec + 1.0
            lv = road.setdefault(away, [dict.fromkeys(STATS, 0.0), 0.0])
            for s in STATS:
                lv[0][s] = lv[0][s] * dec + float(ga.get(s) or 0.0)
            lv[1] = lv[1] * dec + 1.0
    out: dict = {}
    for kind, tab in acc.items():
        rat = {t: ({s: v[0][s] / v[1] for s in STATS}, v[1]) for t, v in tab.items() if v[1] >= MIN_GAMES}
        mean = {s: (sum(x[0][s] for x in rat.values()) / len(rat)) if rat else 0.0 for s in STATS}
        out[kind] = {t: {s: (1.0 + (x[0][s] / mean[s] - 1.0) * x[1] / (x[1] + ARENA_K[s])) if mean[s] else 1.0
                         for s in STATS} for t, x in rat.items()}
    return out


def _read(rd: dict, arena, home, stat: str) -> float:
    if not arena:
        return 1.0
    kind = "own" if home in (1, True, "1") else "visitors"
    return float(((rd.get(kind) or {}).get(arena) or {}).get(stat) or 1.0)


def arena_factor(league: str, market: str, rd: dict | None, tonight_arena, tonight_home, hist: dict | None,
                 mix: dict | None = None) -> tuple[float, str | None]:
    """``(multiplier, note or None)``: tonight's read over the minutes-weighted reads of his newest WINDOW games, for
    assists, rebounds and points, and PRA through its assists and rebounds by his ``mix`` (`COMBO_READS`; its points
    part reads 1). ``tonight_arena`` is the home club tonight
    (None at a neutral site or unknown: no read), ``tonight_home`` 1 at home and 0 on the road; ``hist`` his history
    (`nba_build.player_history`: dates, homes, opps, minutes newest first, and his club by date)."""
    if (str(league or "").lower() not in ARENA_LEAGUES or not arena_on() or not rd or not tonight_arena
            or tonight_home is None or not isinstance(hist, dict)):
        return 1.0, None
    if market in ARENA_K:
        weights, read = {market: 1.0}, (market,)
    elif market in _COMBO and mix:
        weights, read = {p: max(0.0, float(mix.get(p) or 0.0)) for p in _COMBO[market]}, COMBO_READS
    else:
        return 1.0, None
    total = sum(weights.values())
    if total <= 0:
        return 1.0, None
    rows = list(zip(hist.get("dates") or [], hist.get("homes") or [], hist.get("opps") or [],
                    hist.get("minutes") or []))[:WINDOW]
    clubs = hist.get("club") or {}
    per: dict = {}
    for s in read:
        if not weights.get(s):
            continue
        num = den = 0.0
        for day, home, opp, mins in rows:
            try:
                m = float(mins or 0.0)
            except (TypeError, ValueError):
                continue
            if m <= 0:
                continue
            arena = (clubs.get(day) or hist.get("team")) if home in (1, True, "1") else opp
            num += m * _read(rd, arena, home, s)
            den += m
        if den <= 0:
            return 1.0, None
        per[s] = _read(rd, tonight_arena, tonight_home, s) / (num / den)
    if not per:
        return 1.0, None
    mult = sum(w * per.get(p, 1.0) for p, w in weights.items()) / total
    lo, hi = CLAMP
    mult = round(max(lo, min(hi, mult)), 4)
    if abs(mult - 1.0) < 0.005:
        return 1.0, None
    said = ", ".join(f"{_WORDS[s]} {(v - 1) * 100:+.0f}%" for s, v in per.items())
    home = tonight_home in (1, True, "1")
    if "pts" in per:
        where = "his own arena" if home else "this arena"
        return mult, (f"Arena: {where} against the arenas of his recent games — {said} — "
                      f"{(mult - 1) * 100:+.0f}% on the projection (measured: college arenas differ in points past "
                      f"home court and the matchup)")
    where = "this arena's crew" if home else "the home crew here"
    return mult, (f"Arena: {where} against the crews of his recent games — {said} — {(mult - 1) * 100:+.0f}% on the "
                  f"projection (measured: college stat crews count assists and rebounds differently)")
