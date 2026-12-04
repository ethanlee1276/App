"""Each pass in the Sim Game runs a route: the receiver's own, against how the defense covers.

Ethan, 2026-12-01: "Make sure we are using the route charts and shit for each player too too kinds guess what routes
players can be running and shit like that. And we can go more in depth on that and look at defense and how they
guard certain players and teams as a whole."

THE DATA is the route chart's (engine/targets: every NFL target, its air yards and third of the field, caught or not,
the yards after the catch, and for the seasons nflverse charted, the route the league charted and the coverage):

  * the league's routes, by who runs them (wide receivers, tight ends, backs): how often each is thrown, how deep,
    how often it is caught, the yards after the catch, and how often it is picked off (``league``);
  * each receiver's own routes over the charted seasons, and the depth of his targets this season and last
    (``players``): this season has no charted routes (nflverse has not published 2026's), so a receiver's depth
    this season tilts the routes the league's charting gives a player of his kind;
  * each defense's targets against it, by depth: how often a throw there is caught and the yards it gains
    (``defense``), so an offense leans a little toward where the defense gives up the most, and the throws there
    come off better.

THE ENGINE (engine/simgame) draws the route a target runs from that mix (`table`), then the depth of the throw, the
catch and the yards after it, each from the route; the receiver's own catch rate and yards a catch (the numbers the
board's projections set, engine/simgame._pull_players) are kept: the routes only decide how they are made. Each pass
is recorded with its route and how far the ball travelled, and the field draws the receiver running it.
"""

from __future__ import annotations

import math

#: The thirteen routes the league charts, as engine/targets stores them.
ROUTES = ("QUICK OUT", "HITCH/CURL", "GO", "SCREEN", "IN/DIG", "DEEP OUT", "SHALLOW CROSS/DRAG", "SLANT", "POST",
          "SWING", "CORNER", "WHEEL", "TEXAS/ANGLE")
#: As the play's words say them ("Lamb runs a post").
ROUTE_WORDS = ("quick out", "hitch", "go route", "screen", "dig", "deep out", "drag", "slant", "post", "swing",
               "corner", "wheel", "angle")
#: Depth bands by air yards, engine/targets.DEPTHS: behind the line, 0-9, 10-19, 20+.
BANDS = ("behind", "short", "mid", "deep")
GROUPS = ("WR", "TE", "RB")
#: Each route's band where the league's own numbers are missing (the charted means put each here).
ROUTE_BAND = {"QUICK OUT": "short", "HITCH/CURL": "short", "GO": "deep", "SCREEN": "behind", "IN/DIG": "mid",
              "DEEP OUT": "mid", "SHALLOW CROSS/DRAG": "short", "SLANT": "short", "POST": "deep", "SWING": "behind",
              "CORNER": "mid", "WHEEL": "mid", "TEXAS/ANGLE": "short"}
#: THE THROW'S DEPTH ON A ROUTE (2026-12-03). The game drew a route's air yards on a bell curve of its mean and spread,
#: cut at three spreads, and caught a deep ball on it as often as a short one. The 2025 regular season's charted
#: targets (nflverse participation's routes against play-by-play's air yards, 16,894) run long to the right on most
#: routes (a hitch's skew 1.67, a post's 1.00, a go's 0.31), and on every deep route the ball is caught less often the
#: deeper it goes: the logit of the catch moves CATCH_DEPTH per spread deeper (a post's -0.44, a go's -0.27, so a go
#: caught averages 22.8 yards in the air where the go thrown averages 24.7). The game draws each route's depth skewed
#: by DEPTH_SKEW (engine/simgame._depth_table) and moves its catch by CATCH_DEPTH; a route with too few charted
#: targets to say (the wheel's 147, the angle's 139) is drawn unskewed and caught by CATCH_DEPTH_ELSE, the deep
#: routes' middle.
DEPTH_SKEW = {"QUICK OUT": 0.41, "HITCH/CURL": 1.67, "GO": 0.31, "SCREEN": 2.00, "IN/DIG": 0.23, "DEEP OUT": 0.52,
              "SHALLOW CROSS/DRAG": 0.40, "SLANT": 1.30, "POST": 1.00, "SWING": 2.42, "CORNER": 0.42}
CATCH_DEPTH = {"QUICK OUT": -0.12, "HITCH/CURL": -0.20, "GO": -0.27, "SCREEN": 0.0, "IN/DIG": -0.03,
               "DEEP OUT": -0.17, "SHALLOW CROSS/DRAG": -0.33, "SLANT": -0.06, "POST": -0.44, "SWING": -0.33,
               "CORNER": -0.14}
CATCH_DEPTH_ELSE = -0.25
#: Each route's own depth shape, read off the route chart where it has SHAPE_MIN charted targets or more: its air
#: yards over the charted seasons (every position), standardized, at SHAPE_P (`_shape`). The game draws between them
#: (engine/simgame._shape_table) and falls back to DEPTH_SKEW's gamma without one. A gamma of the route's skew still
#: threw the 2025 league's routes 40 yards in the air on 1.09% of charted targets (the league's 1.64%: a post is two
#: throws, a dig's and a shot's); the routes' own shapes threw 1.37% and caught 0.77% of catches there (the league's
#: 0.60%, 0.67% and 0.94% in 2024, 2025 and 2026).
SHAPE_P = (0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7,
           0.75, 0.8, 0.85, 0.9, 0.95, 0.975, 0.99, 0.995, 0.998)
SHAPE_MIN = 300
#: Pseudo-targets: a receiver's own routes and depths, and a defense's, count against the league's this much.
OWN_K, BAND_K, DEF_K = 15.0, 20.0, 60.0
#: How hard an offense leans toward the depth a defense gives up the most at (a power on its yards a target there,
#: against the league's), and how much better the throws there come off.
LEAN, DEF_CATCH = 0.5, 1.0

_BAND_SQL = ("CASE WHEN air_yards IS NULL THEN '' WHEN air_yards < 0 THEN 'behind' WHEN air_yards < 10 THEN 'short' "
             "WHEN air_yards < 20 THEN 'mid' ELSE 'deep' END")


def group(position) -> str:
    p = str(position or "").upper()
    if p == "TE":
        return "TE"
    if p in ("RB", "FB", "HB"):
        return "RB"
    return "WR"


def read(conn, teams, season: int) -> dict:
    """Everything the routes need for a slate, read once: {"league", "players": {team: {player: {"routes", "bands",
    "sides"}}}, "defense": {team: {band: [targets, caught, yards]}}, "base": {band: [targets, caught, yards]}}. {}
    without the table (a database the route chart was never built on)."""
    teams = sorted({str(t) for t in teams if t})
    try:
        conn.execute("SELECT 1 FROM targets LIMIT 1")
    except Exception:                                         # noqa: BLE001
        return {}
    charted = (season - 2, season - 1, season)
    league: dict = {}
    q = ("SELECT position, route, COUNT(*), AVG(air_yards), AVG(air_yards * air_yards), AVG(complete), "
         "AVG(CASE WHEN complete = 1 THEN yac END), AVG(interception) FROM targets WHERE sport='nfl' AND route != '' "
         "AND air_yards IS NOT NULL AND season IN (?,?,?) GROUP BY position, route")
    for pos, route, n, air, air2, catch, yac, intr in conn.execute(q, charted):
        if route not in ROUTES or not n:
            continue
        g = league.setdefault(group(pos), {}).setdefault(route, [0, 0.0, 0.0, 0.0, 0.0, 0.0])
        # pooled by count across the positions a group takes in
        m = g[0] + n
        for k, v in ((1, air), (2, air2), (3, catch), (4, yac), (5, intr)):
            g[k] = (g[k] * g[0] + float(v or 0.0) * n) / m
        g[0] = m
    for g in league.values():
        for route, v in g.items():
            sd = math.sqrt(max(1.0, v[2] - v[1] * v[1]))
            g[route] = [v[0], round(v[1], 2), round(sd, 2), round(v[3], 4), round(v[4], 2), round(v[5], 4)]
    if not league:
        return {}
    depths: dict = {}
    q = ("SELECT route, air_yards FROM targets WHERE sport='nfl' AND route != '' AND air_yards IS NOT NULL "
         "AND season IN (?,?,?)")
    for route, a in conn.execute(q, charted):
        if route in ROUTES:
            depths.setdefault(route, []).append(float(a))
    shape = {r: _shape(xs) for r, xs in depths.items() if len(xs) >= SHAPE_MIN}
    players: dict = {}
    if teams:
        marks = ",".join("?" * len(teams))
        q = (f"SELECT team, player, route, {_BAND_SQL}, season, COUNT(*) FROM targets WHERE sport='nfl' "
             f"AND season IN (?,?,?) AND team IN ({marks}) GROUP BY team, player, route, 4, season")
        for team, player, route, band, s, n in conn.execute(q, (*charted, *teams)):
            p = players.setdefault(team, {}).setdefault(player, {"routes": {}, "bands": {}})
            if route in ROUTES:
                p["routes"][route] = p["routes"].get(route, 0) + int(n)
            # this season's depth and last season's, the newer counting double
            if band in BANDS and int(s) >= season - 1:
                p["bands"][band] = p["bands"].get(band, 0) + int(n) * (2 if int(s) == season else 1)
        # the third of the field each is thrown to (the offense's left, middle, right), weighted the same way: the
        # side of the defense whose corner meets him (engine/simgame, who's guarding who)
        q = (f"SELECT team, player, side, season, COUNT(*) FROM targets WHERE sport='nfl' AND season IN (?,?) "
             f"AND team IN ({marks}) AND side IN ('L','M','R') GROUP BY team, player, side, season")
        try:
            sides = conn.execute(q, (season - 1, season, *teams)).fetchall()
        except Exception:                                     # noqa: BLE001 (a table built before the column)
            sides = []
        for team, player, side, s, n in sides:
            p = players.setdefault(team, {}).setdefault(player, {"routes": {}, "bands": {}})
            sd = p.setdefault("sides", {})
            sd[side] = sd.get(side, 0) + int(n) * (2 if int(s) == season else 1)
    defense: dict = {}
    base: dict = {}
    q = (f"SELECT opponent, {_BAND_SQL}, season, COUNT(*), SUM(complete), SUM(yards) FROM targets WHERE sport='nfl' "
         f"AND season IN (?,?) GROUP BY opponent, 2, season")
    for team, band, s, n, caught, yards in conn.execute(q, (season - 1, season)):
        if band not in BANDS:
            continue
        w = 1.0 if int(s) == season else 0.5
        for d in (defense.setdefault(team, {}), base):
            v = d.setdefault(band, [0.0, 0.0, 0.0])
            v[0] += w * n
            v[1] += w * float(caught or 0)
            v[2] += w * float(yards or 0)
    defense = {t: v for t, v in defense.items() if t in teams}
    rnd = lambda d: {b: [round(x, 1) for x in v] for b, v in d.items()}  # noqa: E731
    return {"league": league, "players": players, "defense": {t: rnd(v) for t, v in defense.items()}, "base": rnd(base),
            "pressure": pressure(conn, teams, season), "shape": shape}


def _shape(xs) -> list:
    """A route's air yards standardized (mean 0, spread 1), at SHAPE_P."""
    xs = sorted(xs)
    n = len(xs)
    mu = sum(xs) / n
    sd = math.sqrt(max(1e-9, sum((x - mu) ** 2 for x in xs) / n))
    out = []
    for p in SHAPE_P:
        q = p * (n - 1)
        lo = int(q)
        hi = min(n - 1, lo + 1)
        out.append(round((xs[lo] + (xs[hi] - xs[lo]) * (q - lo) - mu) / sd, 3))
    return out


def pressure(conn, teams, season: int) -> dict:
    """Each side's dropbacks off the passing table (engine/passes): how often its passer is sacked and picked off,
    and how often its defense sacks and picks the other side's, this season and last (the older at half weight):
    {"league": [dropbacks, sacks, throws, interceptions], "teams": {team: {"off": [...], "def": [...]}},
    "qbs": {passer: [...]}}. {} without the table."""
    try:
        rows = conn.execute("SELECT team, opponent, player, season, COUNT(*), SUM(kind = 'sack'), "
                            "SUM(kind = 'pass'), SUM(COALESCE(interception, 0)) FROM passes WHERE sport='nfl' "
                            "AND season IN (?,?) AND kind IN ('pass', 'sack') GROUP BY team, opponent, player, season",
                            (season - 1, season)).fetchall()
    except Exception:                                         # noqa: BLE001
        return {}
    league, by_team, qbs = [0.0] * 4, {}, {}
    want = set(teams)
    for team, opp, player, s, n, sk, th, ints in rows:
        w = 1.0 if int(s) == season else 0.5
        v = [w * float(n or 0), w * float(sk or 0), w * float(th or 0), w * float(ints or 0)]
        for acc in [league] + ([by_team.setdefault(team, {}).setdefault("off", [0.0] * 4)] if team in want else []) \
                + ([by_team.setdefault(opp, {}).setdefault("def", [0.0] * 4)] if opp in want else []) \
                + ([qbs.setdefault(player, [0.0] * 4)] if team in want else []):
            for k in range(4):
                acc[k] += v[k]
    if not league[0]:
        return {}
    r1 = lambda v: [round(x, 1) for x in v]  # noqa: E731
    return {"league": r1(league), "teams": {t: {k: r1(v) for k, v in d.items()} for t, d in by_team.items()},
            "qbs": {p: r1(v) for p, v in qbs.items() if v[0] >= 20}}


#: Pseudo-dropbacks a passer's or a defense's sacks count against the league's, and pseudo-throws for picks.
SACK_K, INT_K = 150.0, 400.0


def rates(press: dict, team: str, opp: str, passer: str, sack0: float, int0: float) -> tuple:
    """(sack chance, interception chance) for ``team``'s dropbacks against ``opp``: the engine's league rates
    (``sack0``, ``int0``) moved by how often this passer (his own dropbacks, else his team's) is sacked and picked
    off and how often this defense sacks and picks, each against the league's and shrunk toward it."""
    lg = (press or {}).get("league")
    if not lg or not lg[0] or not lg[2]:
        return sack0, int0
    s_lg, i_lg = lg[1] / lg[0], lg[3] / lg[2]
    teams = press.get("teams") or {}
    off = (press.get("qbs") or {}).get(passer) or (teams.get(team) or {}).get("off")
    dfn = (teams.get(opp) or {}).get("def")

    def ratio(v, sk: bool) -> float:
        if not v:
            return 1.0
        if sk:
            return ((v[1] + SACK_K * s_lg) / (v[0] + SACK_K)) / s_lg if s_lg else 1.0
        return ((v[3] + INT_K * i_lg) / (v[2] + INT_K)) / i_lg if i_lg else 1.0
    s = min(2.0, max(0.5, ratio(off, True) * ratio(dfn, True)))
    i = min(2.0, max(0.5, ratio(off, False) * ratio(dfn, False)))
    return round(sack0 * s, 5), round(int0 * i, 5)


def for_game(data: dict, home: str, away: str, names: dict) -> dict | None:
    """The part of `read` one game plays from: the league's routes, each side's receivers (``names``: {team: set of
    the receivers the game holds}) and each side's defense with the league's base. None without the data."""
    if not data or not data.get("league"):
        return None
    players = {t: {p: v for p, v in ((data.get("players") or {}).get(t) or {}).items() if p in (names.get(t) or ())}
               for t in (home, away)}
    press = data.get("pressure") or {}
    keep = {"league": press.get("league"), "teams": {t: (press.get("teams") or {}).get(t) or {} for t in (home, away)},
            "qbs": {p: v for p, v in (press.get("qbs") or {}).items()
                    if any(p in (names.get(t) or ()) for t in (home, away))}} if press else {}
    return {"league": data["league"], "players": players, "base": data.get("base") or {},
            "defense": {t: (data.get("defense") or {}).get(t) or {} for t in (home, away)}, "pressure": keep,
            "shape": data.get("shape") or {}}


def _sig(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def table(routes: dict, team: str, opp: str, player: str, position: str, catch: float, ypc: float) -> list | None:
    """One receiver's routes, as the game draws them: [(route index, cumulative chance, air yards mean, air yards
    spread, catch chance, yards-after-catch mean, interception factor)], made so that across his routes he catches
    ``catch`` of his targets for ``ypc`` yards a catch (the receiver's own numbers stay his). None without data."""
    if not routes:
        return None
    lg = (routes.get("league") or {}).get(group(position)) or (routes.get("league") or {}).get("WR")
    if not lg:
        return None
    tot = sum(v[0] for v in lg.values())
    if not tot:
        return None
    prior = {r: v[0] / tot for r, v in lg.items()}
    own = ((routes.get("players") or {}).get(team) or {}).get(player) or {}
    mine = own.get("routes") or {}
    n_own = sum(mine.values())
    p = {r: (mine.get(r, 0) + OWN_K * prior[r]) / (n_own + OWN_K) for r in prior}
    # his depth: the share of his targets in each band against his kind's, tilting the routes that live there
    band_of = {r: _band(v[1]) for r, v in lg.items()}
    kind = {b: sum(prior[r] for r in prior if band_of[r] == b) for b in BANDS}
    bands = own.get("bands") or {}
    n_b = sum(bands.values())
    lam = 1.0 if n_own < 10 else 0.5
    for r in p:
        b = band_of[r]
        if kind.get(b):
            share = (bands.get(b, 0) + BAND_K * kind[b]) / (n_b + BAND_K)
            p[r] *= (share / kind[b]) ** lam
    # the defense: lean toward the depth it gives up the most at
    base = routes.get("base") or {}
    dfn = (routes.get("defense") or {}).get(opp) or {}
    def_ypt, def_catch = {}, {}
    for b in BANDS:
        bv, dv = base.get(b), dfn.get(b)
        if not bv or not bv[0]:
            def_ypt[b] = def_catch[b] = 1.0
            continue
        ypt0, c0 = bv[2] / bv[0], bv[1] / bv[0]
        n = dv[0] if dv else 0.0
        ypt = ((dv[2] if dv else 0.0) + DEF_K * ypt0) / (n + DEF_K)
        cr = ((dv[1] if dv else 0.0) + DEF_K * c0) / (n + DEF_K)
        def_ypt[b] = ypt / ypt0 if ypt0 > 0 else 1.0
        def_catch[b] = _logit(cr) - _logit(c0)
    for r in p:
        p[r] *= max(0.5, min(2.0, def_ypt[band_of[r]])) ** LEAN
    s = sum(p.values())
    if s <= 0:
        return None
    order = [r for r in ROUTES if r in p]
    probs = [p[r] / s for r in order]
    base_logit = [_logit(lg[r][3]) + DEF_CATCH * def_catch[band_of[r]] for r in order]
    # his catch rate kept: one shift on every route's catch chance
    target = min(max(float(catch or 0.64), 0.2), 0.95)
    lo, hi = -6.0, 6.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if sum(q * _sig(x + mid) for q, x in zip(probs, base_logit)) < target:
            lo = mid
        else:
            hi = mid
    delta = (lo + hi) / 2
    cs = [_sig(x + delta) for x in base_logit]
    # his yards a catch kept: first the yards after it, then the depth if that is not enough
    w = [q * c for q, c in zip(probs, cs)]
    sw = sum(w) or 1.0
    air = sum(wi * lg[r][1] for wi, r in zip(w, order)) / sw
    yac = sum(wi * max(0.5, lg[r][4]) for wi, r in zip(w, order)) / sw
    want = max(2.0, float(ypc or 11.0))
    s_yac = min(2.5, max(0.3, (want - air) / yac)) if yac > 0 else 1.0
    rest = want - air - s_yac * yac
    s_air = min(1.6, max(0.6, 1.0 + rest / air)) if air > 1.0 else 1.0
    intr = sum(q * lg[r][5] for q, r in zip(probs, order)) or 1.0
    out, acc = [], 0.0
    for q, r, c in zip(probs, order, cs):
        acc += q
        v = lg[r]
        out.append((ROUTES.index(r), round(acc, 6), round(v[1] * s_air, 2), round(max(1.0, v[2]), 2), round(c, 4),
                    round(max(0.5, v[4]) * s_yac, 2), round(v[5] / intr, 3)))
    out[-1] = out[-1][:1] + (1.0,) + out[-1][2:]
    return out


def _band(air: float) -> str:
    if air < 0:
        return "behind"
    if air < 10:
        return "short"
    if air < 20:
        return "mid"
    return "deep"
