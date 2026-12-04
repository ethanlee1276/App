"""Hockey's defence map: where each club lets its opponents shoot from, measured held out on the shot table before the
Sim Games read it.

Ethan, 2026-12-02: "make sure we're using all the data that we're using for our pick should also be used for the
simulation as well ... there's a lot of good data we have available ... figure out what we're not using, what we are
using, and add what needs to be used and what would make sense".

Every hockey Sim Game shot is one of the shooter's own (engine/simrink draws it from his newest unblocked attempts in
the league's play-by-play), and the defence enters only as its shots on goal against and the goalie in net. The shot
table (nhl_shots: every attempt, how far out it came from, the shooting club and the defending one) can say more:
which defences let their opponents into the crease and the slot and which keep them at the point (the site's own
bands, engine/nhl/charts.BANDS: the crease, the slot, the high slot and circles, the point). That reading, the MAP,
reaches no sim until it predicts attempts it has not seen. Each unblocked attempt (an open net left out), in date
order, is predicted off the days before its own only:

  the spot   his own mix of bands (MIX_PRIOR attempts of the league's mix behind it), tilted by the defence's attempts
             allowed in each band over what its shooters' own mixes expected (``m`` attempts of "as expected" behind
             it), raised to ``w``

and scored in nats an attempt (log-loss) against his own mix alone. The older season picks (m, w) from DEF_PRIORS and
WEIGHTS; the newest season judges it (with one season, its first half picks and its second judges). The map holds
when the judged season gains with its days' sums at z of HOLD_Z or more on MIN_TRIES attempts or more:
engine/ideagate's `rink_verdict` reads the saved verdict (`save`), engine/simrinkboard hands each club its own
factors (`sim_defence`), and engine/simrink draws its opponents' shots from their own spots re-weighted by them. The
level stays the market's: each side's finishing is still solved to the moneyline and the total, so the map moves where
the goals come from and so who scores them, not how many.

NO MAKE READING HERE, ON PURPOSE: a club's goals allowed over expected are mostly its goalie's, and the engine already
plays the goalie in net by his own saves above expected (the starter and the backup are different men); a club's
reading would count him twice. Passer pairs wait as basketball's do: a line's pairs are its shared ice time, which the
engine's lines already play.

    python3 -m engine.rinkfit                  # measure, print
    python3 -m engine.rinkfit --save           # what the Thursday inventions job runs (engine/inventionfit)

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

#: engine/nhl/charts.BANDS, in its order: the crease (under 10 feet), the slot (10 to 20), the high slot and circles
#: (20 to 35), the point (35 and out). The edges are kept here so the engine (engine/simrink) needs no chart module.
BANDS = ("crease", "slot", "high", "point")
BAND_EDGES = (10.0, 20.0, 35.0)
K = len(BANDS)
TABLE = "nhl_shots"
#: A shooter's attempts of the league's mix his own is shrunk toward.
MIX_PRIOR = 40.0
#: The defence's attempts of "as its shooters' own mixes expected" its factor is shrunk toward (a club allows about
#: forty unblocked attempts a game, three thousand a season), and the powers it may be raised to: the pair is picked
#: on the older season and judged on the newest.
DEF_PRIORS = (200.0, 600.0)
WEIGHTS = (0.5, 1.0)
#: The map holds when the judged season gains at z >= HOLD_Z (its days' sums) on at least MIN_TRIES attempts.
HOLD_Z = 2.0
MIN_TRIES = 20000
STORE = "rinkfit.json"
FACTOR_STORE = "rinkfit_factors.json"
VARIANTS = tuple((m, w) for m in DEF_PRIORS for w in WEIGHTS)


def band_of(dist) -> int:
    """The band an attempt ``dist`` feet from the net falls in (BANDS' index)."""
    d = float(dist)
    for i, edge in enumerate(BAND_EDGES):
        if d < edge:
            return i
    return K - 1


def newest_seasons(conn, n: int = 2) -> list:
    """The ``n`` newest seasons on the shot table, newest first ([] with no table)."""
    try:
        return [int(r[0]) for r in conn.execute(f"SELECT DISTINCT season FROM {TABLE} WHERE season IS NOT NULL "
                                                f"ORDER BY season DESC LIMIT {int(n)}")]
    except Exception:                                           # noqa: BLE001 — no table
        return []


def iter_rows(conn, season: int, before: str | None = None):
    """One season's unblocked attempts in date order, ``(date, team, opponent, shooter, band)``, streamed off the
    table; ``before``, its days before one only. An open net, an attempt with no distance and one with no club on
    either side are left out."""
    q = (f"SELECT date, team, opponent, shooter, dist FROM {TABLE} WHERE season = ? "
         f"AND kind IN ('sog', 'goal', 'miss') AND COALESCE(empty_net, 0) = 0 AND dist IS NOT NULL"
         f"{' AND date < ?' if before else ''} ORDER BY date")
    try:
        cur = conn.execute(q, (season, before) if before else (season,))
    except Exception:                                           # noqa: BLE001 — no table: nothing to measure
        return
    names: dict = {}
    for d, t, o, p, dist in cur:
        if not t or not o or not p:
            continue
        try:
            b = band_of(dist)
        except (TypeError, ValueError):
            continue
        yield (names.setdefault(d, str(d or "")), names.setdefault(t, str(t)), names.setdefault(o, str(o)),
               names.setdefault(p, str(p)), b)


def read_rows(conn, seasons=None) -> dict:
    """``{season: [(date, team, opponent, shooter, band), ...]}``, each season in date order (`iter_rows`, held as
    lists: for tests and small tables), its two newest seasons unless ``seasons`` names them."""
    out: dict = {}
    for s in (seasons if seasons is not None else newest_seasons(conn)):
        rows = list(iter_rows(conn, int(s)))
        if rows:
            out[int(s)] = rows
    return out


class Walk:
    """One date-ordered pass over a season's attempts: the running counts, each attempt's prediction off the days
    before its own, the map's gains, and the defences' factors as they stand at the end (`factors`)."""

    def __init__(self, variants=VARIANTS):
        self.variants = tuple(variants)
        self.lt = [0.0] * K                                     # the league's attempts by band
        self.st: dict = {}                                      # (shooter, club): attempts by band
        self.at: dict = {}                                      # defence: (attempts allowed, expected) by band
        self.n = 0
        nv = len(self.variants)
        self.gain = [0.0] * nv                                  # nats saved, every attempt
        self.day_gains = [[] for _ in range(nv)]
        self.days = 0

    def _league(self) -> list:
        tot = sum(self.lt)
        return [(self.lt[b] + 1.0) / (tot + K) for b in range(K)]

    def _shooter(self, key, mix) -> list:
        c = self.st.get(key)
        if c is None:
            return list(mix)
        tot = sum(c)
        return [(c[b] + MIX_PRIOR * mix[b]) / (tot + MIX_PRIOR) for b in range(K)]

    def defence(self, team, mix, m) -> list:
        """The map by band for ``team``'s defence: the attempts it allowed over what its shooters' own mixes
        expected, ``m`` attempts of "as expected" behind each."""
        c = self.at.get(team)
        if c is None:
            return [1.0] * K
        t, et = c
        return [(t[b] + m * mix[b]) / (et[b] + m * mix[b]) for b in range(K)]

    def day(self, tries) -> None:
        """Score every attempt of one day off the counts before it, then count them."""
        if not tries:
            return
        mix = self._league()
        nv = len(self.variants)
        dx = [0.0] * nv
        seen = []
        dcache: dict = {}
        for _d, team, opp, shooter, b in tries:
            q = self._shooter((shooter, team), mix)
            base = -math.log(max(1e-9, q[b]))
            for k, (m, w) in enumerate(self.variants):
                key = (opp, m)
                if key not in dcache:
                    dcache[key] = self.defence(opp, mix, m)
                fx = dcache[key]
                tilt = [q[i] * fx[i] ** w for i in range(K)]
                dx[k] += base + math.log(max(1e-9, tilt[b] / sum(tilt)))
            seen.append((team, opp, shooter, b, q))
        for k in range(nv):
            self.gain[k] += dx[k]
            self.day_gains[k].append(dx[k])
        self.days += 1
        self.n += len(seen)
        for team, opp, shooter, b, q in seen:
            self.lt[b] += 1
            c = self.st.setdefault((shooter, team), [0.0] * K)
            c[b] += 1
            a = self.at.setdefault(opp, ([0.0] * K, [0.0] * K))
            a[0][b] += 1
            for i in range(K):
                a[1][i] += q[i]

    def run(self, rows) -> "Walk":
        """Every attempt of ``rows`` (date order), a day at a time."""
        day, cur = [], None
        for r in rows:
            if r[0] != cur and day:
                self.day(day)
                day = []
            cur = r[0]
            day.append(r)
        self.day(day)
        return self

    def factors(self, m: float) -> dict:
        """``{team: [K]}``: each defence's map as the season stands (`defence`)."""
        mix = self._league()
        return {team: [round(x, 4) for x in self.defence(team, mix, m)] for team in self.at}


def _z(days) -> float:
    """The days' sums' mean over its standard error (0 when there are too few days to say)."""
    d = len(days)
    if d < 5:
        return 0.0
    mu = sum(days) / d
    var = sum((x - mu) ** 2 for x in days) / (d - 1)
    return mu / math.sqrt(var / d) if var > 0 else 0.0


def _read(walk: Walk) -> list:
    n = max(1, walk.n)
    return [{"m": m, "w": w, "gain": round(1000.0 * walk.gain[k] / n, 3), "z": round(_z(walk.day_gains[k]), 2)}
            for k, (m, w) in enumerate(walk.variants)]


def _verdicts(walks: dict, pick_walk: Walk, judge_walk: Walk, how: str) -> dict:
    """Each season's readings and the verdict: the picking walk's best (m, w), judged on the judging walk."""
    picked = max(_read(pick_walk), key=lambda v: v["gain"])
    judged = next(v for v in _read(judge_walk) if v["m"] == picked["m"] and v["w"] == picked["w"])
    holds = judged["gain"] > 0 and judged["z"] >= HOLD_Z and judge_walk.n >= MIN_TRIES
    return {"seasons": {str(s): {"tries": w.n, "map": _read(w)} for s, w in sorted(walks.items())},
            "map": {"m": picked["m"], "w": picked["w"], "gain": judged["gain"], "z": judged["z"],
                    "tries": judge_walk.n, "holds": bool(holds), "how": how}}


def _fresh_gains(w: Walk) -> Walk:
    """``w`` with its counts kept and its gains cleared: what follows is judged on its own attempts only."""
    nv = len(w.variants)
    w.gain, w.day_gains = [0.0] * nv, [[] for _ in range(nv)]
    w.n, w.days = 0, 0
    return w


def measure(seasons_rows: dict) -> dict:
    """The map on ``seasons_rows`` (`read_rows`): ``{"seasons": {season: {"tries", "map": [..]}}, "map": verdict}``;
    the verdict names its (m, w), its gain in nats a thousand attempts and z on the judged season, and whether it
    ``holds``."""
    seasons = sorted(seasons_rows)
    if not seasons:
        return {"seasons": {}, "map": {"holds": False, "why": "no attempts"}}
    walks = {s: Walk().run(seasons_rows[s]) for s in seasons}
    newest = seasons[-1]
    if len(seasons) >= 2:
        return _verdicts(walks, walks[seasons[-2]], walks[newest], f"{seasons[-2]} picks, {newest} judges")
    rows = seasons_rows[newest]
    dates = sorted({r[0] for r in rows})
    cut = dates[len(dates) // 2] if dates else ""
    first = [r for r in rows if r[0] < cut]
    judge = _fresh_gains(Walk().run(first)).run([r for r in rows if r[0] >= cut])
    return _verdicts(walks, Walk().run(first), judge, f"{newest}'s first half picks, its second judges")


def measure_conn(conn) -> dict:
    """`measure` on the box's table, each season streamed (`iter_rows`) rather than held."""
    seasons = sorted(newest_seasons(conn))
    if not seasons:
        return measure({})
    walks = {s: Walk().run(iter_rows(conn, s)) for s in seasons}
    newest = seasons[-1]
    if len(seasons) >= 2:
        return _verdicts(walks, walks[seasons[-2]], walks[newest], f"{seasons[-2]} picks, {newest} judges")
    dates = [r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {TABLE} WHERE season = ? ORDER BY date",
                                        (newest,))]
    cut = str(dates[len(dates) // 2]) if dates else ""
    judge = _fresh_gains(Walk().run(iter_rows(conn, newest, before=cut)))
    judge.run(r for r in iter_rows(conn, newest) if r[0] >= cut)
    return _verdicts(walks, Walk().run(iter_rows(conn, newest, before=cut)), judge,
                     f"{newest}'s first half picks, its second judges")


# ---- the store -------------------------------------------------------------------------------------------------------

def _path(name: str) -> str:
    from . import modelstate
    return modelstate.path(name)


def save(res: dict) -> str:
    p = _path(STORE)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    with open(p, "w") as fh:
        json.dump(res, fh, indent=1)
    return p


def load() -> dict:
    try:
        with open(_path(STORE)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def verdict(res: dict | None = None) -> dict:
    """The saved verdict on the map, or {} when it has not been measured."""
    return ((res if res is not None else load()).get("map")) or {}


def factors(conn, m: float = DEF_PRIORS[0], rows: list | None = None) -> dict:
    """``{team: [K]}``: every defence's map off the newest season's attempts (``rows``, one season's in date order,
    for a test; else the table's), kept on disk against the season's newest day and count, so a sim pass between two
    days' games reads the file instead of walking the season again."""
    if rows is not None:
        return Walk(variants=()).run(rows).factors(m)
    try:
        newest = conn.execute(f"SELECT MAX(season) FROM {TABLE}").fetchone()[0]
        if newest is None:
            return {}
        last, n = conn.execute(f"SELECT MAX(date), COUNT(*) FROM {TABLE} WHERE season = ?", (newest,)).fetchone()
    except Exception:                                           # noqa: BLE001 — no table
        return {}
    key, stamp = f"nhl|{float(m):g}", [int(newest), str(last or ""), int(n or 0)]
    p = _path(FACTOR_STORE)
    try:
        with open(p) as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        kept = {}
    hit = kept.get(key) or {}
    if hit.get("stamp") == stamp:
        return hit.get("factors") or {}
    out = Walk(variants=()).run(iter_rows(conn, int(newest))).factors(m)
    kept[key] = {"stamp": stamp, "factors": out}
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w") as fh:
            json.dump(kept, fh)
    except OSError:
        pass
    return out


def gate_word(res: dict | None = None) -> str:
    """What the hockey sims play under, for the heartbeat: "map", "no" (measured, does not hold) or "unmeasured"."""
    v = verdict(res)
    return "map" if v.get("holds") else ("no" if v else "unmeasured")


def sim_defence(conn, res: dict | None = None, rows: list | None = None) -> dict:
    """``{team: {"mix": [K], "w": w}}``: each defence's map when the map holds (engine/simrinkboard.game_inputs hands
    a club its own, engine/simrink plays it on its opponents' shooters); {} when it does not, and nothing in a sim
    changes."""
    v = verdict(res)
    if not v.get("holds"):
        return {}
    w = float(v.get("w") or 1.0)
    return {team: {"mix": f, "w": w} for team, f in factors(conn, float(v.get("m") or DEF_PRIORS[0]), rows).items()}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--save", action="store_true", help="keep the verdict (engine/ideagate reads it)")
    args = ap.parse_args(argv)
    from . import db as _db
    conn = _db.connect()
    try:
        res = measure_conn(conn)
    finally:
        conn.close()
    v = res.get("map") or {}
    print(f"  nhl map: m {v.get('m')} w {v.get('w')} gain {v.get('gain')} nats/1000 attempts, z {v.get('z')}, "
          f"{v.get('tries')} attempts judged ({v.get('how')}): {'HOLDS' if v.get('holds') else 'does not hold'}")
    if args.save:
        print("  saved", save(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
