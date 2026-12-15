"""THE NBA'S THREES: OUR NUMBER AGAINST THE MAKES (15 December 2026).

The 15 December board (08:30 ET, after the NBA's count markets were refitted on the narrower curve, engine/nba/prob
COUNT_SPREAD): of the threes props quoted both ways, the 12-point clamp skipped 21, our over 39.7 points above the
market's on average (the board's skips_by_market fg3m over_gap +0.397), where on 14 December it skipped 97 at +22.2.
A count curve at the Poisson floor puts an over 1.5 at about 54% for a man we make 1.8 threes, and 85% takes about
3.0: a gap that wide is our number (the projection), not the curve around it. Threes overs ride no ticket since
15 December (engine/gameparlays.RECORD_OFF_LEGS) and the clamp keeps the widest off the board, so what it costs is the
threes the owner asked for on the reports (14 December), not money.

This reads every settled NBA threes pick in the bet journal, once a pick (one man, night, side and line journaled in
several books counts once): our projection beside what he made, by side, by how high we put him and before and after
the narrower curve went on, with what we said beside what hit. Read-only (homecheck `threes`). A journal it cannot
read is one line saying so.
"""
from __future__ import annotations

SPORT = "nba"
MARKET = "fg3m"
SINCE = "2026-11-01"
#: The day the NBA's count switch went on (engine/nba/switches `count`, the heartbeat's nba_switches.count.since).
NARROW_FROM = "2026-12-15"
#: How high we put him, in threes.
BUCKETS = ((0.0, 1.5), (1.5, 2.5), (2.5, 3.5), (3.5, None))


def rows(conn, sport: str = SPORT, market: str = MARKET, since: str = SINCE) -> list:
    """Each settled pick once: {date, player, side, line, projection, hit_prob, actual, won}."""
    got = conn.execute(
        "SELECT date, player, UPPER(COALESCE(side, '')), line, projection, hit_prob, actual, status FROM bets "
        "WHERE sport=? AND market=? AND status IN ('won', 'lost') AND actual IS NOT NULL AND projection IS NOT NULL "
        "AND date >= ? ORDER BY date, player, id", (sport, market, since)).fetchall()
    seen, out = set(), []
    for day, player, side, line, proj, said, actual, status in got:
        try:
            r = {"date": str(day or "")[:10], "player": str(player or ""), "side": side, "line": float(line),
                 "projection": float(proj), "hit_prob": None if said is None else float(said),
                 "actual": float(actual), "won": status == "won"}
        except (TypeError, ValueError):
            continue
        k = (r["date"], r["player"].lower(), side, r["line"])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def _mean(xs: list):
    return sum(xs) / len(xs) if xs else None


def _se(xs: list):
    if len(xs) < 2:
        return None
    m = _mean(xs)
    return (sum((x - m) ** 2 for x in xs) / (len(xs) - 1) / len(xs)) ** 0.5


def line_of(label: str, rs: list) -> str:
    """One slice: how many, our projection against the makes (with its standard error), our number against the
    line, and what we said against what hit."""
    if not rs:
        return f"  {label}: none"
    gap = [r["projection"] - r["actual"] for r in rs]
    over_line = [r["projection"] - r["line"] for r in rs]
    said = [r["hit_prob"] for r in rs if r["hit_prob"] is not None]
    won = sum(1 for r in rs if r["won"])
    se = _se(gap)
    text = (f"  {label}: {len(rs)} picks; we projected {_mean([r['projection'] for r in rs]):.2f} threes a man, they "
            f"made {_mean([r['actual'] for r in rs]):.2f} (ours {_mean(gap):+.2f}"
            + (f" ± {se:.2f}" if se is not None else "") + f"); our number {_mean(over_line):+.2f} off the line")
    if said:
        text += f"; we said {_mean(said):.1%}, {won} of {len(rs)} hit ({won / len(rs):.1%})"
    return text


def report(conn, sport: str = SPORT, market: str = MARKET, since: str = SINCE) -> list:
    """The read's lines (see the module's words)."""
    head = (f"THREES: the {sport.upper()}'s settled {market} picks since {since}, each once: our projection against "
            f"what he made")
    try:
        rs = rows(conn, sport, market, since)
    except Exception as exc:                                 # noqa: BLE001
        return [head, f"  the bet journal could not be read ({type(exc).__name__}: {exc})"]
    if not rs:
        return [head, "  none settled"]
    out = [head, line_of("every pick", rs)]
    for side in ("OVER", "UNDER"):
        out.append(line_of(f"{side.lower()}s", [r for r in rs if r["side"] == side]))
    out.append(line_of(f"before {NARROW_FROM} (the fitted spread)", [r for r in rs if r["date"] < NARROW_FROM]))
    out.append(line_of(f"from {NARROW_FROM} (the narrower curve)", [r for r in rs if r["date"] >= NARROW_FROM]))
    for lo, hi in BUCKETS:
        label = f"we projected {lo:g} to {hi:g}" if hi is not None else f"we projected {lo:g} or more"
        out.append(line_of(label, [r for r in rs if r["projection"] >= lo and (hi is None or r["projection"] < hi)]))
    return out
