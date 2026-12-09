"""H11's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): each stat's stabilisation point, and
whether a player's rate shrunk toward his position's predicts his next game better than his own average, held out by
season.

Method 1 of docs/METHODS_2026-12.md, empirical-Bayes shrinkage: a player's rate after k games is
(k × his own mean + K × the prior) / (k + K), the prior his position's mean (the season before's, known before this
one starts), K the stat's stabilisation point, the number of games at which his own mean earns half the weight. The
brief names where it matters most: rookies, role changes, college and the WNBA, which is to say the first games of a
season and the thin leagues. Basketball's shooting and rate reads already shrink (engine/nba/shooting, rates);
football's, hockey's and baseball's do not.

THE READ, walk-forward by construction: each player-game is predicted from that player's earlier games of the same
season only (k of them, k >= 1), and K is chosen on the seasons before the one it is judged on (rolling origin: every
season with an earlier one is judged, its K fitted on all the seasons before it). The error is the squared miss of
the next game's value (no line is needed for it); the improvement is shrunk against his own mean (K = 0), by season
and by how many games he had (1-3, 4-10, 11 and up). H11's registered bar is log-loss at the real lines, which needs
the shrunk rate inside the projection: that is the second half, built only if this first half finds a K that helps.

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py shrink` prints it on the box,
on the results database. Standard library only.
"""
from __future__ import annotations

import itertools

REGISTERED = "2026-12-09"
#: The stabilisation points tried, in games; 0 is the player's own mean alone.
GRID = (0, 1, 2, 3, 5, 8, 12, 20, 30, 50, 80)
#: Seasons read, counting back from the newest the league has.
SEASONS_BACK = 4
#: Player-games a market needs in its judged seasons before it is printed.
MIN_N = 500
#: How many games he had before the one predicted.
BUCKETS = (("1-3", 1, 3), ("4-10", 4, 10), ("11+", 11, 10 ** 6))
#: The leagues read, as the results database names them.
SPORTS = ("nfl", "cfb", "nba", "wnba", "cbb", "nhl", "mlb")


def period_key(p) -> tuple:
    """A week "10" after a week "9"; a date in date order (periods are stored as text: teamdex._period_key)."""
    s = str(p or "")
    return (0, int(s), "") if s.isdigit() else (1, 0, s)


def bucket(k: int) -> str:
    for name, lo, hi in BUCKETS:
        if lo <= k <= hi:
            return name
    return BUCKETS[-1][0]


def priors(conn, sport: str, since: int) -> dict:
    """``{(market, season, position): mean}`` and ``{(market, season, ""): the league's mean}``: each season's means,
    the next season's priors."""
    out: dict = {}
    for market, season, pos, mean in conn.execute(
            "SELECT market, season, coalesce(position, ''), AVG(value) FROM player_game_logs WHERE sport=? AND season>=? "
            "AND value IS NOT NULL GROUP BY market, season, coalesce(position, '')", (sport, since - 1)):
        out[(market, int(season), str(pos or ""))] = float(mean)
    for market, season, mean in conn.execute(
            "SELECT market, season, AVG(value) FROM player_game_logs WHERE sport=? AND season>=? AND value IS NOT NULL "
            "GROUP BY market, season", (sport, since - 1)):
        out[(market, int(season), "")] = float(mean)
    return out


def walk(conn, sport: str) -> dict:
    """``{(market, season, bucket, K): [sum of squared misses, n]}`` over every player-game with an earlier game in its
    season and a prior from the season before."""
    row = conn.execute("SELECT MAX(season) FROM player_game_logs WHERE sport=?", (sport,)).fetchone()
    if not row or row[0] is None:
        return {}
    since = int(row[0]) - SEASONS_BACK + 1
    pri = priors(conn, sport, since)
    acc: dict = {}
    cur = conn.execute("SELECT season, player, market, period, coalesce(position, ''), value FROM player_game_logs "
                       "WHERE sport=? AND season>=? AND value IS NOT NULL ORDER BY season, player, market",
                       (sport, since))
    for (season, _player, market), games in itertools.groupby(cur, key=lambda r: (r[0], r[1], r[2])):
        games = sorted(games, key=lambda r: period_key(r[3]))
        season = int(season)
        pos = str(games[0][4] or "")
        prior = pri.get((market, season - 1, pos))
        if prior is None:
            prior = pri.get((market, season - 1, ""))
        if prior is None:
            continue
        total = 0.0
        for k, g in enumerate(games):
            v = float(g[5])
            if k:
                b = bucket(k)
                for K in GRID:
                    guess = (total + K * prior) / (k + K)
                    cell = acc.setdefault((market, season, b, K), [0.0, 0])
                    cell[0] += (v - guess) ** 2
                    cell[1] += 1
            total += v
    return acc


def _sse(acc: dict, market: str, seasons, K: int, buckets=None) -> tuple:
    s = n = 0
    for (m, season, b, k), (e, c) in acc.items():
        if m == market and k == K and season in seasons and (buckets is None or b in buckets):
            s += e
            n += c
    return s, n


def judge(acc: dict, market: str) -> list:
    """Each judged season of ``market``: ``{season, K, raw, shrunk, n, by bucket}``, K fitted on the seasons before."""
    seasons = sorted({s for (m, s, _b, _k) in acc if m == market})
    out = []
    for i, season in enumerate(seasons):
        before = set(seasons[:i])
        if not before:
            continue
        fit = {K: _sse(acc, market, before, K) for K in GRID}
        K = min(GRID, key=lambda k: (fit[k][0] / fit[k][1] if fit[k][1] else float("inf"), k))
        raw_e, n = _sse(acc, market, {season}, 0)
        shr_e, _ = _sse(acc, market, {season}, K)
        if not n:
            continue
        parts = {}
        for name, _lo, _hi in BUCKETS:
            re_, bn = _sse(acc, market, {season}, 0, {name})
            se_, _ = _sse(acc, market, {season}, K, {name})
            if bn:
                parts[name] = (re_ / bn, se_ / bn, bn)
        out.append({"season": season, "K": K, "raw": raw_e / n, "shrunk": shr_e / n, "n": n, "by": parts})
    return out


def _pct(raw: float, shrunk: float) -> str:
    return "—" if not raw else f"{100.0 * (shrunk - raw) / raw:+.1f}%"


def report(conn, sports=SPORTS) -> list:
    out = [f"SHRINK (H11's first half, registered {REGISTERED}): each stat's stabilisation point K (the games at which "
           "a player's own mean earns half the weight against his position's, the season before's), and the next "
           "game's squared miss shrunk against his own mean alone, walk-forward, K fitted on the seasons before the "
           f"one judged. The last {SEASONS_BACK} seasons a league has. Negative is better. No line is read: H11's bar "
           "at the real lines is the second half. Nothing on the site changes."]
    helped = hurt = 0
    for sport in sports:
        try:
            acc = walk(conn, sport)
        except Exception as exc:                             # noqa: BLE001 — a league's table it can't read
            out.append(f"  {sport}: not read ({type(exc).__name__}: {exc})")
            continue
        if not acc:
            continue
        markets = sorted({m for (m, _s, _b, _k) in acc},
                         key=lambda m: -sum(c for (mm, _s, _b, k), (_e, c) in acc.items() if mm == m and k == 0))
        lines = []
        for m in markets:
            js = judge(acc, m)
            if not js or sum(j["n"] for j in js) < MIN_N:
                continue
            last = js[-1]
            every = all(j["shrunk"] < j["raw"] for j in js)
            helped += every
            hurt += not every
            seasons = "; ".join(f"{j['season']} K {j['K']}: {_pct(j['raw'], j['shrunk'])}" for j in js)
            by = ", ".join(f"games {b} {_pct(r, s)} (n {n:,})" for b, (r, s, n) in last["by"].items())
            lines.append(f"  {sport} {m}: stabilises at K {last['K']} · {seasons} · {last['season']} by games "
                         f"played: {by} · every judged season better: {'yes' if every else 'no'}")
        if lines:
            out.append(f"== {sport}")
            out += lines[:30]
    out.insert(1, f"  {helped} market(s) better shrunk in every judged season, {hurt} not")
    return out
