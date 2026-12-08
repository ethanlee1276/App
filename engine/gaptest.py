"""The gap test on the journal's history (the December audit's brief, docs/QELLYS_FULL_AUDIT_PROMPT.md section 4.6).

"Bucket the rows by our chance minus the price's: -10 to -5, -5 to 0, 0 to +5, +5 to +10. Split the buckets by market
and by each market's measured AUC. In each bucket, read the hit rate against the price-said rate." Hypothesis H1 in
docs/AUDIT_2026-12_PLAN.md, written before this ran: modest positive gaps on markets with a measured AUC of 0.70 or
more win above price.

THE ROWS ARE THE MOST LIKELY BOOKS' (category likely, likely_live and the one board's board), settled, each pick once
(a pick the list and the board both journaled is one bet). Our chance is the one the page showed (`hit_prob`); the
price's is the market's de-vigged fair at pick time for the pick's own side (`fair_consensus` is the over's, so an
under's is one less it, `scoreboard.fair_of`); the gap is the first less the second. A row with no fair is counted
and left out of the test.

HELD OUT BY DATE. Each league's rows split at their median day: the earlier half says which bucket and market group
looks like a lever, the later half judges it. A bucket whose WAP holds in both, interval clear of zero in the later
half, is the case for letting those rows rank higher (in shadow first); one that does not is written down and the
check kept.

SELECTED ROWS. These are picks the board chose, which is not the whole pool: the shadow book's gap log
(engine/shadowbook) keeps every row the board was offered, from 9 December on, for the same buckets unselected.

`homecheck.py gaptest` prints it. Read-only.
"""
from __future__ import annotations

BOOKS = ("likely", "likely_live", "board")
BUCKETS = ((-0.10, -0.05, "-10 to -5"), (-0.05, 0.0, "-5 to 0"), (0.0, 0.05, "0 to +5"), (0.05, 0.10, "+5 to +10"))
AUC_BANDS = ((0.70, None, "AUC 0.70+"), (0.60, 0.70, "AUC 0.60-0.70"), (None, 0.60, "under 0.60 or none"))
POSITIVE = ("0 to +5", "+5 to +10")


def bucket(gap) -> str | None:
    try:
        g = round(float(gap), 6)
    except (TypeError, ValueError):
        return None
    for lo, hi, label in BUCKETS:
        if lo <= g < hi or (hi == BUCKETS[-1][1] and g == hi):
            return label
    return None


def auc_band(auc) -> str:
    try:
        a = float(auc)
    except (TypeError, ValueError):
        return AUC_BANDS[-1][2]
    for lo, hi, label in AUC_BANDS:
        if (lo is None or a >= lo) and (hi is None or a < hi):
            return label
    return AUC_BANDS[-1][2]


def rows(conn) -> list:
    """The Most Likely books' settled picks, each once, as dicts with ``gap``, ``bucket`` and ``day``."""
    from .ledger import day_expr
    from .scoreboard import fair_of
    have = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "date", "player", "market", "side", "line", "status", "odds", "hit_prob", "pnl_units",
            "stake_units", "fair_consensus", "closing_line", "closing_fair", "category", "ts"]
    sel = ", ".join(c if c in have else f"NULL AS {c}" for c in want)
    marks = ",".join("?" * len(BOOKS))
    seen, out = set(), []
    for r in conn.execute(f"SELECT {sel}, {day_expr()} AS day FROM bets WHERE status IN ('won','lost','push') "
                          f"AND category IN ({marks}) ORDER BY ts, rowid", BOOKS):
        d = dict(r) if hasattr(r, "keys") else dict(zip(want + ["day"], r))
        key = (str(d["sport"]).lower(), d["date"], d["player"], d["market"], str(d["side"] or "").upper(), d["line"])
        if key in seen:
            continue
        seen.add(key)
        fair = fair_of(d)
        try:
            ours = float(d["hit_prob"])
        except (TypeError, ValueError):
            ours = None
        d["sport"] = key[0]
        d["gap"] = None if fair is None or ours is None else ours - fair
        d["bucket"] = bucket(d["gap"]) if d["gap"] is not None else None
        out.append(d)
    return out


def halves(rs: list) -> tuple:
    """(earlier, later): split at the median day, every row of a day on one side."""
    days = sorted({str(r["day"] or "") for r in rs if r["day"]})
    if len(days) < 2:
        return rs, []
    cut = days[len(days) // 2]
    return [r for r in rs if str(r["day"] or "") < cut], [r for r in rs if str(r["day"] or "") >= cut]


def _short(s: dict) -> str:
    from .scoreboard import _pct, _pts
    if not s.get("n"):
        return "—"
    return (f"n {s['n']} hit {_pct(s.get('hit'))} fair {_pct(s.get('fair'))} "
            f"WAP {_pts(s.get('wap'), s.get('wap_ci'))} {s['units']:+.1f}u")


def report(conn, aucs=None) -> list:
    """The test, league by league. ``aucs`` maps (sport, market) to the measured AUC (default: this box's store,
    `likely.rank_auc`)."""
    from .scoreboard import summarize
    if aucs is None:
        from .likely import rank_auc

        def aucs_of(sport, market):
            return rank_auc(sport, market)
    else:
        def aucs_of(sport, market):
            return aucs.get((sport, market))
    rs = rows(conn)
    out = ["GAP TEST — the Most Likely books' settled picks by our chance less the market's fair (4.6)",
           f"  {len(rs)} picks; {sum(1 for r in rs if r['gap'] is not None)} with a fair; "
           f"{sum(1 for r in rs if r['bucket'])} inside ten points"]
    for sport in sorted({r["sport"] for r in rs}):
        mine = [r for r in rs if r["sport"] == sport and r["bucket"]]
        if not mine:
            continue
        early, late = halves(mine)
        span = sorted({str(r["day"]) for r in mine if r["day"]})
        out += ["", f"== {sport.upper()} ({len(mine)} picks, {span[0] if span else '?'} to {span[-1] if span else '?'}"
                    + (f"; the later half from {min(str(r['day']) for r in late)}" if late else "") + ")",
                f"  {'bucket':<11} {'all':<52} | {'earlier half':<52} | later half"]
        for _lo, _hi, label in BUCKETS:
            parts = [summarize([r for r in grp if r["bucket"] == label]) for grp in (mine, early, late)]
            out.append(f"  {label:<11} " + " | ".join(f"{_short(s):<52}" for s in parts).rstrip())
        for _lo, _hi, band in AUC_BANDS:
            sel = [r for r in mine if r["bucket"] in POSITIVE and auc_band(aucs_of(sport, r["market"])) == band]
            if not sel:
                continue
            e, l_ = halves(sel)
            out.append(f"  0 to +10, {band:<18} " + " | ".join(
                _short(summarize(g)) for g in (sel, e, l_)))
        markets = sorted({r["market"] for r in mine if r["bucket"] in POSITIVE},
                         key=lambda m: -sum(1 for r in mine if r["market"] == m and r["bucket"] in POSITIVE))
        for m in markets[:8]:
            sel = [r for r in mine if r["market"] == m and r["bucket"] in POSITIVE]
            a = aucs_of(sport, m)
            out.append(f"    {m:<14} AUC {'—' if a is None else f'{float(a):.2f}'}  {_short(summarize(sel))}")
    return out
