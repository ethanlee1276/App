"""Basketball's defence by zone, measured held out on the shot table before the Sim Games read it.

Ethan, 2026-12-02: "make sure we're using all the data that we're using for our pick should also be used for the
simulation as well ... there's a lot of good data we have available ... figure out what we're not using, what we are
using, and add what needs to be used and what would make sense".

Every basketball Sim Game shot meets one number for the defence (engine/simcourt: the effective shooting it allows).
The shot table (nba_shots, cbb_shots: every field-goal try, its zone, made or not, the shooter's club and the
defence's) can say more: which defences give up the rim and which the corner three (the MAKE reading), and which
zones they push shooters into (the MIX reading). Neither reaches a sim until it predicts tries it has not seen. Each
try, in date order, is predicted off the days before its own only:

  the make   his own rate in the zone (MAKE_PRIOR tries of the league's rate behind it), times the defence's factor
             in the zone (its makes allowed over what its shooters' own rates expected, ``m`` tries of "as expected"
             behind it) raised to ``w``
  the zone   his own mix (MIX_PRIOR tries of the league's mix behind it), tilted by the defence's tries allowed in
             each zone over what its shooters' own mixes expected (``m`` behind it) raised to ``w``

and scored in nats a try (log-loss) against the plain reading, his own rate and mix alone. The older season picks each
reading's (m, w) from DEF_PRIORS and WEIGHTS; the newest season judges it (with one season, its first half picks and
its second judges). A reading holds in a league when the judged season gains with its days' sums at z of HOLD_Z or
more on MIN_TRIES tries or more: engine/ideagate's `court_verdict` reads the saved verdict (`save`), and
engine/simcourtboard folds a holding reading's factors (`factors`) into each side's shooters.

PASSER PAIRS ARE NOT MEASURED HERE, ON PURPOSE: the table's pairs (who set up whom) are mostly two men's shared
minutes, and the engine already picks the passer from the four on the floor, so a tilt read off the table would count
the shared minutes twice. They wait for the lineups (the play-by-play's substitutions, not stored).

    python3 -m engine.courtfit                  # measure both leagues, print
    python3 -m engine.courtfit --save           # what the Thursday inventions job runs (engine/inventionfit)

Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

#: engine/simcourt.ZONES, in its order: at the rim, the rest of the paint, mid-range, the corner three, above the break.
ZONES = ("ra", "paint", "mid", "corner3", "above3")
ZONE_INDEX = {z: i for i, z in enumerate(ZONES)}
TABLES = {"nba": "nba_shots", "cbb": "cbb_shots"}
#: A shooter's tries of the league's rate (the make) and mix (the zone) his own are shrunk toward.
MAKE_PRIOR = 40.0
MIX_PRIOR = 60.0
#: The defence's tries of "as its shooters' own rates expected" its factor is shrunk toward, and the powers it may be
#: raised to: each reading's pair is picked on the older season and judged on the newest.
DEF_PRIORS = (300.0, 1000.0)
WEIGHTS = (0.5, 1.0)
#: A reading holds when the judged season gains at z >= HOLD_Z (its days' sums) on at least MIN_TRIES tries.
HOLD_Z = 2.0
MIN_TRIES = 20000
#: A make chance is kept inside these.
P_FLOOR, P_CEIL = 0.005, 0.995
STORE = "courtfit.json"
FACTOR_STORE = "courtfit_factors.json"
VARIANTS = tuple((m, w) for m in DEF_PRIORS for w in WEIGHTS)


def newest_seasons(conn, league: str = "nba", n: int = 2) -> list:
    """The league's ``n`` newest seasons on its shot table, newest first ([] with no table)."""
    table = TABLES.get(str(league or "nba"))
    try:
        q = f"SELECT DISTINCT season FROM {table} ORDER BY season DESC LIMIT {int(n)}"
        return [int(r[0]) for r in conn.execute(q)] if table else []
    except Exception:                                           # noqa: BLE001 — no table
        return []


def iter_rows(conn, league: str, season: int, before: str | None = None):
    """One season's tries in date order, ``(date, team, opponent, shooter, zone index, made)``, streamed off the
    table (a college season is several hundred thousand tries: never held whole); ``before``, its days before one
    only. Tries with no zone or no defence are left out."""
    table = TABLES.get(str(league or "nba"))
    if not table:
        return
    q = (f"SELECT date, team, opponent, player, zone, made FROM {table} WHERE season = ? "
         f"AND kind IN ('2pt', '3pt'){' AND date < ?' if before else ''} ORDER BY date")
    try:
        cur = conn.execute(q, (season, before) if before else (season,))
    except Exception:                                           # noqa: BLE001 — no table: nothing to measure
        return
    names: dict = {}
    for d, t, o, p, z, mk in cur:
        zi = ZONE_INDEX.get(str(z or ""))
        if zi is None or not t or not o or not p:
            continue
        # one string for each repeated name and day, so a season walked whole costs its counts, not its rows
        yield (names.setdefault(d, str(d or "")), names.setdefault(t, str(t)), names.setdefault(o, str(o)),
               names.setdefault(p, str(p)), zi, 1 if mk else 0)


def read_rows(conn, league: str = "nba", seasons=None) -> dict:
    """``{season: [(date, team, opponent, shooter, zone index, made), ...]}``, each season in date order (`iter_rows`,
    held as lists: for tests and small tables; the box's runs stream them, `measure_conn`): its two newest seasons
    unless ``seasons`` names them."""
    out: dict = {}
    for s in (seasons if seasons is not None else newest_seasons(conn, league)):
        rows = list(iter_rows(conn, league, int(s)))
        if rows:
            out[int(s)] = rows
    return out


class Walk:
    """One date-ordered pass over a season's tries: the running counts, each try's predictions off the days before
    its own, the readings' gains, and the defences' factors as they stand at the end (`factors`)."""

    def __init__(self, variants=VARIANTS):
        self.variants = tuple(variants)
        self.lt, self.lm = [0.0] * 5, [0.0] * 5                # the league's tries and makes, by zone
        self.st: dict = {}                                      # shooter: [tries by zone, makes by zone]
        self.at: dict = {}                                      # defence: tries, makes, expected makes and tries
        self.n = 0
        nv = len(self.variants)
        self.make_gain, self.mix_gain = [0.0] * nv, [0.0] * nv  # nats saved, every try
        self.make_days, self.mix_days = [[] for _ in range(nv)], [[] for _ in range(nv)]
        self.days = 0

    # -- the readings, off the counts as they stand --
    def _league(self):
        tot = sum(self.lt)
        rate = [(self.lm[z] + 1.0) / (self.lt[z] + 2.0) for z in range(5)]
        mix = [(self.lt[z] + 1.0) / (tot + 5.0) for z in range(5)]
        return rate, mix

    def _shooter(self, key, rate, mix):
        c = self.st.get(key)
        if c is None:
            return list(rate), list(mix)
        t, m = c
        tot = sum(t)
        own = [(m[z] + MAKE_PRIOR * rate[z]) / (t[z] + MAKE_PRIOR) for z in range(5)]
        q = [(t[z] + MIX_PRIOR * mix[z]) / (tot + MIX_PRIOR) for z in range(5)]
        return own, q

    def defence(self, team, rate, mix, m):
        """(make factor, mix factor) by zone for ``team``'s defence: what it allowed over what its shooters' own
        rates and mixes expected, ``m`` tries of "as expected" behind each."""
        c = self.at.get(team)
        if c is None:
            return [1.0] * 5, [1.0] * 5
        t, mk, em, et = c
        fm = [(mk[z] + m * rate[z]) / (em[z] + m * rate[z]) for z in range(5)]
        fx = [(t[z] + m * mix[z]) / (et[z] + m * mix[z]) for z in range(5)]
        return fm, fx

    # -- one day --
    def day(self, tries) -> None:
        """Score every try of one day off the counts before it, then count them."""
        if not tries:
            return
        rate, mix = self._league()
        nv = len(self.variants)
        dm, dx = [0.0] * nv, [0.0] * nv
        seen = []
        dcache: dict = {}
        for _d, team, opp, shooter, z, made in tries:
            own, q = self._shooter((shooter, team), rate, mix)
            p = min(P_CEIL, max(P_FLOOR, own[z]))
            base_make = -math.log(p if made else 1.0 - p)
            base_mix = -math.log(max(1e-9, q[z]))
            for k, (m, w) in enumerate(self.variants):
                key = (opp, m)
                if key not in dcache:
                    dcache[key] = self.defence(opp, rate, mix, m)
                fm, fx = dcache[key]
                pv = min(P_CEIL, max(P_FLOOR, own[z] * fm[z] ** w))
                dm[k] += base_make + math.log(pv if made else 1.0 - pv)
                tilt = [q[i] * fx[i] ** w for i in range(5)]
                dx[k] += base_mix + math.log(max(1e-9, tilt[z] / sum(tilt)))
            seen.append((team, opp, shooter, z, made, own[z], q))
        for k in range(nv):
            self.make_gain[k] += dm[k]
            self.mix_gain[k] += dx[k]
            self.make_days[k].append(dm[k])
            self.mix_days[k].append(dx[k])
        self.days += 1
        self.n += len(seen)
        for team, opp, shooter, z, made, exp_make, q in seen:
            self.lt[z] += 1
            self.lm[z] += made
            c = self.st.setdefault((shooter, team), ([0.0] * 5, [0.0] * 5))
            c[0][z] += 1
            c[1][z] += made
            a = self.at.setdefault(opp, ([0.0] * 5, [0.0] * 5, [0.0] * 5, [0.0] * 5))
            a[0][z] += 1
            a[1][z] += made
            a[2][z] += exp_make
            for i in range(5):
                a[3][i] += q[i]

    def run(self, rows) -> "Walk":
        """Every try of ``rows`` (date order), a day at a time."""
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
        """``{team: {"make": [5], "mix": [5]}}``: each defence's factors as the season stands (`defence`)."""
        rate, mix = self._league()
        out = {}
        for team in self.at:
            fm, fx = self.defence(team, rate, mix, m)
            out[team] = {"make": [round(x, 4) for x in fm], "mix": [round(x, 4) for x in fx]}
        return out


def _z(days) -> float:
    """The days' sums' mean over its standard error (0 when there are too few days to say)."""
    d = len(days)
    if d < 5:
        return 0.0
    mu = sum(days) / d
    var = sum((x - mu) ** 2 for x in days) / (d - 1)
    return mu / math.sqrt(var / d) if var > 0 else 0.0


def _read(walk: Walk, kind: str) -> list:
    gains, days = (walk.make_gain, walk.make_days) if kind == "make" else (walk.mix_gain, walk.mix_days)
    n = max(1, walk.n)
    return [{"m": m, "w": w, "gain": round(1000.0 * gains[k] / n, 3), "z": round(_z(days[k]), 2)}
            for k, (m, w) in enumerate(walk.variants)]


def _verdicts(walks: dict, pick_walk: Walk, judge_walk: Walk, how: str) -> dict:
    """Each season's readings and both verdicts: the picking walk's best (m, w), judged on the judging walk."""
    out: dict = {"seasons": {str(s): {"tries": w.n, "make": _read(w, "make"), "mix": _read(w, "mix")}
                             for s, w in sorted(walks.items())}}
    for kind in ("make", "mix"):
        picked = max(_read(pick_walk, kind), key=lambda v: v["gain"])
        judged = next(v for v in _read(judge_walk, kind) if v["m"] == picked["m"] and v["w"] == picked["w"])
        holds = judged["gain"] > 0 and judged["z"] >= HOLD_Z and judge_walk.n >= MIN_TRIES
        out[kind] = {"m": picked["m"], "w": picked["w"], "gain": judged["gain"], "z": judged["z"],
                     "tries": judge_walk.n, "holds": bool(holds), "how": how}
    return out


def _judge(rows_before, rows_after) -> Walk:
    """A walk whose counts run through both parts, its gains the second part's tries only."""
    w = Walk().run(rows_before)
    nv = len(w.variants)
    w.make_gain, w.mix_gain = [0.0] * nv, [0.0] * nv
    w.make_days, w.mix_days = [[] for _ in range(nv)], [[] for _ in range(nv)]
    w.n, w.days = 0, 0
    return w.run(rows_after)


def measure(seasons_rows: dict) -> dict:
    """The two readings on ``seasons_rows`` (`read_rows`): ``{"seasons": {season: {"tries", "make": [..],
    "mix": [..]}}, "make": verdict, "mix": verdict}``; each verdict names its (m, w), its gain in nats a thousand
    tries and z on the judged season, and whether it ``holds``."""
    seasons = sorted(seasons_rows)
    if not seasons:
        return {"seasons": {}, "make": {"holds": False, "why": "no tries"}, "mix": {"holds": False, "why": "no tries"}}
    walks = {s: Walk().run(seasons_rows[s]) for s in seasons}
    newest = seasons[-1]
    if len(seasons) >= 2:
        return _verdicts(walks, walks[seasons[-2]], walks[newest], f"{seasons[-2]} picks, {newest} judges")
    rows = seasons_rows[newest]
    dates = sorted({r[0] for r in rows})
    cut = dates[len(dates) // 2] if dates else ""
    first = [r for r in rows if r[0] < cut]
    return _verdicts(walks, Walk().run(first), _judge(first, [r for r in rows if r[0] >= cut]),
                     f"{newest}'s first half picks, its second judges")


def measure_conn(conn, league: str) -> dict:
    """`measure` on the box's table, each season streamed (`iter_rows`) rather than held."""
    seasons = sorted(newest_seasons(conn, league))
    if not seasons:
        return measure({})
    walks = {s: Walk().run(iter_rows(conn, league, s)) for s in seasons}
    newest = seasons[-1]
    if len(seasons) >= 2:
        return _verdicts(walks, walks[seasons[-2]], walks[newest], f"{seasons[-2]} picks, {newest} judges")
    table = TABLES[str(league)]
    dates = [r[0] for r in conn.execute(f"SELECT DISTINCT date FROM {table} WHERE season = ? ORDER BY date",
                                        (newest,))]
    cut = str(dates[len(dates) // 2]) if dates else ""
    judge = Walk().run(iter_rows(conn, league, newest, before=cut))
    nv = len(judge.variants)
    judge.make_gain, judge.mix_gain = [0.0] * nv, [0.0] * nv
    judge.make_days, judge.mix_days = [[] for _ in range(nv)], [[] for _ in range(nv)]
    judge.n, judge.days = 0, 0
    judge.run(r for r in iter_rows(conn, league, newest) if r[0] >= cut)
    return _verdicts(walks, Walk().run(iter_rows(conn, league, newest, before=cut)), judge,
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


def verdict(league: str, kind: str, res: dict | None = None) -> dict:
    """A league's saved verdict on one reading ("make" or "mix"), or {} when it has not been measured."""
    return ((((res if res is not None else load()).get(str(league)) or {}).get(kind)) or {})


def factors(conn, league: str = "nba", m: float = DEF_PRIORS[0], rows: list | None = None) -> dict:
    """``{team: {"make": [5], "mix": [5]}}``: every defence's factors off the newest season's tries (``rows``, one
    season's in date order, for a test; else the table's), kept on disk against the season's newest day and count, so
    a sim pass between two days' games reads the file instead of walking the season again."""
    if rows is not None:
        return Walk(variants=()).run(rows).factors(m)
    table = TABLES.get(str(league or "nba"))
    if not table:
        return {}
    try:
        newest = conn.execute(f"SELECT MAX(season) FROM {table}").fetchone()[0]
        if newest is None:
            return {}
        last, n = conn.execute(f"SELECT MAX(date), COUNT(*) FROM {table} WHERE season = ?", (newest,)).fetchone()
    except Exception:                                           # noqa: BLE001 — no table
        return {}
    key, stamp = f"{league}|{float(m):g}", [int(newest), str(last or ""), int(n or 0)]
    p = _path(FACTOR_STORE)
    try:
        with open(p) as fh:
            kept = json.load(fh)
    except (OSError, ValueError):
        kept = {}
    hit = kept.get(key) or {}
    if hit.get("stamp") == stamp:
        return hit.get("factors") or {}
    out = Walk(variants=()).run(iter_rows(conn, league, int(newest))).factors(m)
    kept[key] = {"stamp": stamp, "factors": out}
    try:
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
        with open(p, "w") as fh:
            json.dump(kept, fh)
    except OSError:
        pass
    return out


def gate_word(league: str, res: dict | None = None) -> str:
    """What a league's sims play under, for the heartbeat: "make+mix", "make", "mix", "no" (measured, neither
    holds) or "unmeasured"."""
    res = res if res is not None else load()
    held = [k for k in ("make", "mix") if verdict(league, k, res).get("holds")]
    if held:
        return "+".join(held)
    return "no" if any(verdict(league, k, res) for k in ("make", "mix")) else "unmeasured"


def sim_defence(conn, league: str, res: dict | None = None, rows: list | None = None) -> dict:
    """``{team: {"make": [5] or None, "mix": [5] or None, "w_make": w, "w_mix": w}}``: each defence's factors for
    the readings that hold in ``league`` (engine/simcourtboard.game_inputs hands a club its own, engine/simcourt plays
    them on its opponents' shooters); {} when neither holds, and nothing in a sim changes."""
    res = res if res is not None else load()
    held = {k: v for k in ("make", "mix") for v in [verdict(league, k, res)] if v.get("holds")}
    if not held:
        return {}
    by_m = {}
    out: dict = {}
    for kind, v in held.items():
        m = float(v.get("m") or DEF_PRIORS[0])
        if m not in by_m:
            by_m[m] = factors(conn, league, m, rows=rows)
        for team, f in by_m[m].items():
            d = out.setdefault(team, {"make": None, "mix": None, "w_make": 1.0, "w_mix": 1.0})
            d[kind] = f[kind]
            d[f"w_{kind}"] = float(v.get("w") or 1.0)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--save", action="store_true", help="keep the verdicts (engine/ideagate reads them)")
    ap.add_argument("--league", action="append", choices=sorted(TABLES), help="one league (default: both)")
    args = ap.parse_args(argv)
    from . import db as _db
    conn = _db.connect()
    res = {}
    try:
        for lg in args.league or sorted(TABLES):
            r = measure_conn(conn, lg)
            res[lg] = r
            for kind in ("make", "mix"):
                v = r.get(kind) or {}
                print(f"  {lg} {kind}: m {v.get('m')} w {v.get('w')} gain {v.get('gain')} nats/1000 tries, "
                      f"z {v.get('z')}, {v.get('tries')} tries judged ({v.get('how')}): "
                      f"{'HOLDS' if v.get('holds') else 'does not hold'}")
    finally:
        conn.close()
    if args.save:
        # one league measured alone keeps the other's saved verdict (2026-12-07)
        print("  saved", save({**load(), **res} if args.league else res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
