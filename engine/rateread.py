"""H18's first half (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): do opponent-adjusted team ratings with
recency carry anything the market's spread and total don't?

Method 8 of docs/METHODS_2026-12.md, team strength done properly in each sport. The books run ratings too, so the
question is never whether ours predict the score (they will) but whether they predict what the market's number
misses. Each league's played games, in date order, feed one online rating per team (`run`):

    the home margin = home edge + rating(home) − rating(away);   the total = base + pace(home) + pace(away),

each updated after every game by K times its miss (an exponentially weighted least squares, so recent games count
most and every rating is earned against the opponents actually played), carried into a new season at CARRY. K is the
one setting, chosen on the seasons before the one judged (rolling origin), never on it. The market's implied margin is
minus its spread (the home side's number, as engine/simclose reads it), its total the closing total, both from
engine/gamemarket.market: the game row's published close for football, the build tape's last pre-start price for
basketball, and a total only for hockey and baseball, whose puck and run lines sit at 1½ whatever the game.

CORRECTED 10 DECEMBER 2026, before any verdict was drawn. As first shipped the read took every league's market off the
game row, and five leagues' rows hold a placeholder there (spread 0.0, total NULL or a slate's default): the 00w paste's
"17 of 36 clear" was a team rating measured against a pick'em in basketball, hockey and baseball, and is withdrawn.
The tape covers only the seasons the builds ran, so a league whose seasons before the one judged hold no close fits w
walking forward through the judged season instead: each game judged with w fitted on the games with a close before
it, the first WARM of them only fitting (``fit`` says which: "seasons before" or "games before"). K is still chosen on
the seasons before, which needs no market.

THE TEST, as registered: per league and season judged, the market's number plus w × (ours − the market's), w fitted
on the seasons before (least squares through the origin on the market's misses), against the market's number alone:
mean absolute error on the judged season, paired, with its 95% interval. A w near zero says our ratings know nothing
the market doesn't; a blend that lowers the error with its interval clear of zero is the case for a game-line read.
The basketball game lines were measured once before (no real slope, docs and task notes of December); this asks it
of every league, the totals too.

Nothing a reader sees changes. Read-only (every query is a SELECT); `python3 homecheck.py ratings` prints it on the
box, on the results database. Standard library only.
"""
from __future__ import annotations

import math

REGISTERED = "2026-12-09"
#: The update rates tried, as a share of each game's miss.
GRID = (0.01, 0.02, 0.04, 0.06, 0.08, 0.12, 0.16, 0.24)
#: How much of a team's rating carries into a new season.
CARRY = 0.6
#: Seasons read, counting back from the newest the league has.
SEASONS_BACK = 5
#: Judged games a league-season needs before it is printed.
MIN_N = 100
#: Games with a close that only fit w, judged by none, where no season before the judged one holds a close.
WARM = 50
SPORTS = ("nfl", "cfb", "nba", "wnba", "cbb", "nhl", "mlb")
Z95 = 1.96


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if v != v else v


def _key(r: dict) -> tuple:
    p = str(r.get("period") or "")
    return (r["season"], str(r.get("date") or "") or (f"{int(p):04d}" if p.isdigit() else p), str(r.get("game_id") or ""))


def games(conn, sport: str) -> list:
    """Every played game of the league's last SEASONS_BACK seasons, in date order: ``{season, home, away, margin,
    total, mkt_margin, mkt_total}`` (the market's None where engine/gamemarket stores no spread or total)."""
    from .gamemarket import market
    row = conn.execute("SELECT MAX(season) FROM games WHERE sport=?", (sport,)).fetchone()
    if not row or row[0] is None:
        return []
    cols = {r[1] for r in conn.execute("PRAGMA table_info(games)")}
    date = "date" if "date" in cols else "NULL AS date"
    cur = conn.execute(f"SELECT season, period, game_id, home, away, home_score, away_score, spread, total, {date} "
                       "FROM games WHERE sport=? AND season>=? AND home_score IS NOT NULL AND away_score IS NOT NULL",
                       (sport, int(row[0]) - SEASONS_BACK + 1))
    names = [d[0] for d in cur.description]
    close = market(conn, sport)
    out = []
    for t in cur.fetchall():
        r = dict(zip(names, t))
        hs, as_ = _num(r.get("home_score")), _num(r.get("away_score"))
        if hs is None or as_ is None or not r.get("home") or not r.get("away"):
            continue
        sp, tot = close(r)
        r.update(season=int(r["season"]), margin=hs - as_, total=hs + as_,
                 mkt_margin=-sp if sp is not None else None, mkt_total=tot)
        out.append(r)
    out.sort(key=_key)
    return out


def run(gs: list, k: float, carry: float = CARRY) -> list:
    """Each game's pre-game prediction ``(ours margin, ours total)`` from the ratings built on the games before it,
    then the ratings updated by ``k`` times the misses. A new season carries ``carry`` of each rating."""
    rating: dict = {}
    pace: dict = {}
    edge, base = 0.0, None
    season = None
    out = []
    for g in gs:
        if g["season"] != season:
            if season is not None:
                rating = {t: v * carry for t, v in rating.items()}
                pace = {t: v * carry for t, v in pace.items()}
            season = g["season"]
        if base is None:
            base = g["total"]
        h, a = g["home"], g["away"]
        pm = edge + rating.get(h, 0.0) - rating.get(a, 0.0)
        pt = base + pace.get(h, 0.0) + pace.get(a, 0.0)
        out.append((pm, pt))
        em, et = g["margin"] - pm, g["total"] - pt
        rating[h] = rating.get(h, 0.0) + k * em / 2
        rating[a] = rating.get(a, 0.0) - k * em / 2
        edge += k * em / 20
        pace[h] = pace.get(h, 0.0) + k * et / 2
        pace[a] = pace.get(a, 0.0) + k * et / 2
        base += k * et / 20
    return out


def _mae(pairs: list) -> float | None:
    return sum(abs(a - b) for a, b in pairs) / len(pairs) if pairs else None


def judge(gs: list, what: str = "margin") -> list:
    """Each season with seasons before it: ``{season, k, n, ours, market, blend, w, fit, diff, ci}``, mean absolute
    errors on the games with the market's number; ``k`` fitted on the seasons before only, ``w`` too where they hold
    WARM games with a close (``fit`` "seasons before"), else walking forward through the judged season from what
    they hold (``fit`` "games before": each game's w from the closes of the days before its own, ``w`` the last)."""
    mkt = "mkt_" + what
    idx = 0 if what == "margin" else 1
    runs = {k: run(gs, k) for k in GRID}
    seasons = sorted({g["season"] for g in gs})
    out = []
    for i, s in enumerate(seasons):
        before = set(seasons[:i])
        if not before:
            continue
        # (the first season's games warm the ratings; only later seasons choose k)
        fit_rows = [j for j, g in enumerate(gs) if g["season"] in before and g["season"] != seasons[0]]
        if not fit_rows:
            fit_rows = [j for j, g in enumerate(gs) if g["season"] in before]
        k = min(GRID, key=lambda kk: (_mae([(runs[kk][j][idx], gs[j][what]) for j in fit_rows]), kk))
        pred = runs[k]
        prior = [j for j in fit_rows if gs[j][mkt] is not None]
        sxx = sum((pred[j][idx] - gs[j][mkt]) ** 2 for j in prior)
        sxy = sum((pred[j][idx] - gs[j][mkt]) * (gs[j][what] - gs[j][mkt]) for j in prior)
        judged = [j for j, g in enumerate(gs) if g["season"] == s and g[mkt] is not None]
        if len(prior) >= WARM:
            fit = "seasons before"
            ws = [sxy / sxx if sxx else 0.0] * len(judged)
        else:
            # THE TAPE'S LEAGUES: no season before holds enough closes, so w walks forward, each game's from the
            # closes of the days before its own (a day's games never fit one another), the first WARM fitting only
            fit, seen, day, pend, kept, ws = "games before", len(prior), None, [], [], []
            for j in judged:
                d = _key(gs[j])[1]
                if d != day:
                    for x, y in pend:
                        sxx, sxy, seen = sxx + x * x, sxy + x * y, seen + 1
                    pend, day = [], d
                if seen >= WARM:
                    kept.append(j)
                    ws.append(sxy / sxx if sxx else 0.0)
                pend.append((pred[j][idx] - gs[j][mkt], gs[j][what] - gs[j][mkt]))
            judged = kept
        if not judged:
            continue
        ours = [abs(pred[j][idx] - gs[j][what]) for j in judged]
        market = [abs(gs[j][mkt] - gs[j][what]) for j in judged]
        blend = [abs(gs[j][mkt] + w * (pred[j][idx] - gs[j][mkt]) - gs[j][what]) for j, w in zip(judged, ws)]
        diffs = [b - m for b, m in zip(blend, market)]
        n = len(diffs)
        d = sum(diffs) / n
        sd = math.sqrt(sum((x - d) ** 2 for x in diffs) / (n - 1)) if n > 1 else 0.0
        out.append({"season": s, "k": k, "n": n, "ours": sum(ours) / n, "market": sum(market) / n,
                    "blend": sum(blend) / n, "w": ws[-1], "fit": fit, "diff": d,
                    "ci": Z95 * sd / math.sqrt(n) if n > 1 else None})
    return out


def _line(j: dict) -> str:
    ci = f" ±{j['ci']:.3f}" if j["ci"] is not None else ""
    beats = "yes" if j["ci"] is not None and j["diff"] + j["ci"] < 0 else "no"
    walk = " from the games before, now" if j.get("fit") == "games before" else ""
    return (f"{j['season']} (n {j['n']:,}, K {j['k']}): ours {j['ours']:.2f} · market {j['market']:.2f} · blend "
            f"{j['blend']:.2f} (w{walk} {j['w']:+.2f}; less the market {j['diff']:+.3f}{ci}; clear: {beats})")


def report(conn, sports=SPORTS) -> list:
    out = [f"RATINGS (H18's first half, registered {REGISTERED}): one online rating per team (the home margin) and one "
           "pace (the total), each updated by K times every game's miss, a new season carrying "
           f"{CARRY:.0%}; K and the blend's weight w fitted on the seasons before the one judged (w on the games "
           "before, where no season before holds the closes). Mean absolute error on the judged season's games with "
           "the market's close: ours, the market's, and the market's plus w × (ours − the market's). A w near zero: "
           "our ratings know nothing the market doesn't. ±: 95%. Corrected 10 December 2026: the first paste's "
           "basketball, hockey and baseball rows judged against a placeholder, not a close, and are withdrawn. "
           "Nothing on the site changes."]
    from .gamemarket import source
    clear = tested = 0
    for sport in sports:
        try:
            gs = games(conn, sport)
        except Exception as exc:                             # noqa: BLE001
            out.append(f"  {sport}: not read ({type(exc).__name__}: {exc})")
            continue
        if len({g["season"] for g in gs}) < 2:
            continue
        n_m = sum(g["mkt_margin"] is not None for g in gs)
        n_t = sum(g["mkt_total"] is not None for g in gs)
        out.append(f"== {sport}: the market is {source(sport)}; a close for {n_m:,} spreads and {n_t:,} totals of "
                   f"{len(gs):,} played games")
        lines = []
        for what in ("margin", "total"):
            for j in judge(gs, what):
                if j["n"] < MIN_N:
                    continue
                tested += 1
                clear += j["ci"] is not None and j["diff"] + j["ci"] < 0
                lines.append(f"  {sport} {what} " + _line(j))
        out += lines or [f"  no season with {MIN_N} judged games beside a close yet"]
    out.insert(1, f"  {clear} of {tested} league-season reads where the blend is clear of the market's own number")
    return out
