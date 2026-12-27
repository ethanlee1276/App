"""The scoreboard: every product's wins above price, by league, window and price band (docs/QELLYS_FULL_AUDIT_PROMPT.md
section 1; `python3 homecheck.py scoreboard` prints it on the box).

THE NUMBER. Wins above price (WAP) is a set of graded picks' hit rate less the chance their prices gave them. Two
prices are read, because they answer two questions:

  * the market's fair chance (`fair_consensus`, the field's de-vigged chance at pick time, journaled for the over, so
    an under's is one less it): "did we know what would happen better than the market did?" (the brief's WAP);
  * the posted price's break-even (its raw implied chance, the vig in): "did the picks win more often than they had
    to?", which is what the Record's "the price said" has always been (engine/recap `_implied`). A hit rate equal to
    it is about break-even; equal to the fair chance, it loses the vig.

Each line carries its interval (1.96 standard errors of a hit rate under the price's own chances, summed pick by
pick), its units at the prices taken, its ROI, and its CLV two ways: in line points (`ledger._bet_clv`) and in
probability points, the field against the field (`ledger._bet_clv_matched`). A band line follows: -250 to -181,
-180 to -141, -140 to -111, -110 to +110, and plus money.

THE PARLAYS AND SGPX are read off their own tables (engine/parlayledger): tickets and legs, the leg hit rate, what
independent legs at that rate would have hit, the joint we claimed, the units SPLIT BY THEIR PRICE'S BASIS (a ticket
with a quoted book price, `quoted_dec`, against one graded at our own take price, which is not money), the same legs
bet as singles, and the legs that lost the most tickets.

Read-only: every query is a SELECT, and the caller opens the journal `mode=ro`. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import math

#: The windows, newest first: days back from today (Eastern), or None for the whole record (ledger.RECORD_EPOCH on).
WINDOWS = (("7d", 7), ("30d", 30), ("record", None))
#: American-odds bands (inclusive): heavier than -250 is off every board (likely.admissible) and reads "heavier".
BANDS = (("-250..-181", -250, -181), ("-180..-141", -180, -141), ("-140..-111", -140, -111),
         ("-110..+110", -110, 110), ("plus", 111, 100000))
#: The journal's products: a label, its categories, and the grade a row needs (the one board journals its tier as
#: the grade, ledger.BOARD_TIERS).
PRODUCTS = (
    ("Most Likely", ("likely", "likely_live"), None),
    ("ML board, Top pick", ("board",), "Top pick"),
    ("ML board, Strong", ("board",), "Strong"),
    ("ML board, Worth a look", ("board",), "Worth a look"),
    ("Edge, staked", ("main",), None),
    ("Edge, paper", ("paper",), None),
    ("Report picks", ("report",), None),
    ("Pick of the Day", ("potd",), None),
    ("Long Shots", ("longshot",), None),
    ("Over/Under", ("overunder",), None),
)
#: The parlays' sources (engine/parlayledger), each kind its own line.
PARLAY_KINDS = (
    ("game 3-leg", "game_three"), ("game 2-leg", "game_two"), ("TD pairs", "game_td"),
    ("TD 3-leg", "game_td3"),
    ("SGPX props", "sgpx_props"), ("SGPX TD", "sgpx_td"), ("SGPX day props", "sgpx_day_props"),
    ("SGPX day TD", "sgpx_day_td"), ("SGPX 2-leg props", "sgpx2_props"), ("SGPX 2-leg TD", "sgpx2_td"),
)
Z95 = 1.96


def implied(odds) -> float | None:
    """The raw implied chance of American odds (the vig in): the price's break-even."""
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if not o or -100 < o < 100:
        return None
    return 100.0 / (o + 100.0) if o > 0 else -o / (100.0 - o)


def band(odds) -> str | None:
    """The price band of American odds, "heavier" past -250, None for no price."""
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if o < -250:
        return "heavier"
    for label, lo, hi in BANDS:
        if lo <= o <= hi:
            return label
    return None


def fair_of(row) -> float | None:
    """The market's fair chance for the bet's own side: `fair_consensus` is the over's."""
    fc = _get(row, "fair_consensus")
    try:
        fc = float(fc)
    except (TypeError, ValueError):
        return None
    if not 0.0 < fc < 1.0:
        return None
    return 1.0 - fc if str(_get(row, "side") or "OVER").upper() == "UNDER" else fc


def _get(row, key):
    try:
        return row[key]
    except (KeyError, IndexError):
        return None


def since_of(days, now=None) -> str | None:
    """The first calendar day (Eastern) of a window `days` long ending today, or None for the whole record. Today is
    the Pick of the Day's (`potd.slate_day`, America/New_York with its daylight saving), so a window starts on the
    same day all year; ``now`` is naive UTC or aware."""
    if days is None:
        return None
    from .potd import slate_day
    today = _dt.date.fromisoformat(slate_day(now))
    return (today - _dt.timedelta(days=days - 1)).isoformat()


def summarize(rows) -> dict:
    """One set of settled picks: n, hit, we said, the price's break-even and the market's fair, WAP against each with
    its 95% interval, units, ROI and CLV. Pushes count in units only."""
    from .ledger import _bet_clv, _bet_clv_matched
    decided = [r for r in rows if _get(r, "status") in ("won", "lost")]
    n = len(decided)
    out = {"n": n, "pushes": sum(1 for r in rows if _get(r, "status") == "push")}
    units = sum(float(_get(r, "pnl_units") or 0.0) for r in rows)
    staked = sum(float(_get(r, "stake_units") or 0.0) for r in decided)
    out["units"] = round(units, 2)
    out["roi"] = round(units / staked, 4) if staked else None
    if not n:
        return out
    won = [1.0 if _get(r, "status") == "won" else 0.0 for r in decided]
    out["hit"] = sum(won) / n
    said = [float(_get(r, "hit_prob")) for r in decided if _get(r, "hit_prob") is not None]
    out["said"] = sum(said) / len(said) if said else None
    be = [(w, implied(_get(r, "odds"))) for w, r in zip(won, decided)]
    be = [(w, p) for w, p in be if p is not None]
    if be:
        out["breakeven"] = sum(p for _, p in be) / len(be)
        out["wap_be"], out["wap_be_ci"] = _gap(be)
    fair = [(w, fair_of(r)) for w, r in zip(won, decided)]
    fair = [(w, p) for w, p in fair if p is not None]
    out["fair_cover"] = len(fair) / n
    if fair:
        out["fair"] = sum(p for _, p in fair) / len(fair)
        out["wap"], out["wap_ci"] = _gap(fair)
    clv = [c for c in (_bet_clv(r) if _get(r, "closing_line") is not None else None for r in decided)
           if c is not None]
    out["clv_line"] = sum(clv) / len(clv) if clv else None
    clvp = [c for c in (_bet_clv_matched(r) for r in decided) if c is not None]
    out["clv_pts"] = sum(clvp) / len(clvp) if clvp else None
    return out


def _gap(pairs) -> tuple:
    """(hit rate less the mean chance, 1.96 standard errors of the hit rate under those chances)."""
    m = len(pairs)
    gap = sum(w for w, _ in pairs) / m - sum(p for _, p in pairs) / m
    se = math.sqrt(sum(p * (1.0 - p) for _, p in pairs)) / m
    return gap, Z95 * se


def bands_of(rows) -> list:
    """`summarize` for each price band that has a settled pick, in BANDS order ("heavier" last)."""
    out = []
    for label in [b[0] for b in BANDS] + ["heavier"]:
        part = [r for r in rows if band(_get(r, "odds")) == label]
        s = summarize(part)
        if s["n"]:
            out.append((label, s))
    return out


def bets_rows(conn, cats, grade=None, since=None, sport=None) -> list:
    """The journal's settled rows of one product (its categories, its grade), from a calendar day on."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line", "closing_line",
            "fair_consensus", "closing_fair", "market"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    q = (f"SELECT {sel} FROM bets WHERE status IN ('won','lost','push') "
         f"AND category IN ({','.join('?' * len(cats))})")
    args: list = list(cats)
    if grade is not None:
        q += " AND grade=?"
        args.append(grade)
    if since:
        q += f" AND {day_expr()} >= ?"
        args.append(since)
    if sport:
        q += " AND lower(sport)=?"
        args.append(sport)
    return conn.execute(q, args).fetchall()


def parlay_summary(conn, source: str, since=None, sport=None) -> dict | None:
    """One kind of ticket's settled record: tickets, ticket and leg hit rates, what independent legs at the leg rate
    would have hit, the joint we claimed, units by their price's basis, the same legs as singles, and the leg
    markets that lost the most tickets. None when the parlay tables are absent."""
    have = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "parlays" not in have:
        return None
    q = "SELECT * FROM parlays WHERE source=? AND status IN ('won','lost')"
    args: list = [source]
    if sport:
        q += " AND lower(sport)=?"
        args.append(sport)
    tickets = conn.execute(q, args).fetchall()
    if since:
        # BY ITS CALENDAR DAY, NEVER ITS LABEL'S TEXT (10 December 2026): an NFL ticket filed under its week
        # ("2026-W14") sorts after every December day as text, so `date >= since` put the NFL's whole season in the
        # 7-day and 30-day windows (497 three-leg tickets in each, the same as the record's).
        from .parlayledger import ticket_day
        tickets = [t for t in tickets if ticket_day(t) >= since]
    out = {"tickets": len(tickets)}
    if not tickets:
        return out
    won = sum(1 for t in tickets if t["status"] == "won")
    out["hit"] = won / len(tickets)
    lw = sum(int(t["legs_won"] or 0) for t in tickets)
    ll = sum(int(t["legs_lost"] or 0) for t in tickets)
    out["leg_hit"] = lw / (lw + ll) if lw + ll else None
    sizes = [int(t["n_legs"] or 0) for t in tickets if t["n_legs"]]
    if out["leg_hit"] is not None and sizes:
        out["independent"] = sum(out["leg_hit"] ** k for k in sizes) / len(sizes)
    claims = [float(t["modeled_joint"]) for t in tickets if t["modeled_joint"] is not None]
    out["claimed"] = sum(claims) / len(claims) if claims else None
    real = [t for t in tickets if t["quoted_dec"] is not None]
    take = [t for t in tickets if t["quoted_dec"] is None]
    out["units_quoted"] = round(sum(float(t["pnl_units"] or 0.0) for t in real), 2)
    out["n_quoted"] = len(real)
    out["units_take_price"] = round(sum(float(t["pnl_units"] or 0.0) for t in take), 2)
    singles = [float(t["singles_pnl_units"]) for t in tickets if t["singles_pnl_units"] is not None]
    out["singles_units"] = round(sum(singles), 2) if singles else None
    lost_ids = [t["id"] for t in tickets if t["status"] == "lost"]
    killers: dict = {}
    if lost_ids and "parlay_legs" in have:
        for i in range(0, len(lost_ids), 500):
            part = lost_ids[i:i + 500]
            for r in conn.execute(f"SELECT market, side FROM parlay_legs WHERE status='lost' AND parlay_id IN "
                                  f"({','.join('?' * len(part))})", part):
                k = f"{(r['market'] or '?')} {(r['side'] or '').lower()}".strip()
                killers[k] = killers.get(k, 0) + 1
    out["killers"] = sorted(killers.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    return out


def _pct(x) -> str:
    return "—" if x is None else f"{100.0 * x:.1f}%"


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    s = f"{100.0 * x:+.1f}"
    return f"{s} ±{100.0 * ci:.1f}" if ci is not None else s


def bets_line(label: str, s: dict) -> str:
    """One product line in the Record's language, plus the two WAPs."""
    if not s.get("n"):
        return f"{label}: no settled picks"
    roi = "" if s.get("roi") is None else f" (ROI {100.0 * s['roi']:+.1f}%)"
    clv = []
    if s.get("clv_line") is not None:
        clv.append(f"{s['clv_line']:+.2f} line")
    if s.get("clv_pts") is not None:
        clv.append(f"{100.0 * s['clv_pts']:+.1f} pts")
    return (f"{label}: n {s['n']} · hit {_pct(s.get('hit'))} · we said {_pct(s.get('said'))} · "
            f"fair {_pct(s.get('fair'))} (on {_pct(s.get('fair_cover'))}) WAP {_pts(s.get('wap'), s.get('wap_ci'))} · "
            f"break-even {_pct(s.get('breakeven'))} +BE {_pts(s.get('wap_be'), s.get('wap_be_ci'))} · "
            f"units {s['units']:+.2f}{roi} · CLV {' / '.join(clv) if clv else '—'}")


def band_line(parts) -> str:
    return "    by price: " + " | ".join(
        f"{label} n{s['n']} hit {_pct(s.get('hit'))} WAP {_pts(s.get('wap'))} +BE {_pts(s.get('wap_be'))} "
        f"{s['units']:+.1f}u" for label, s in parts)


def parlay_line(label: str, s: dict) -> str:
    if not s or not s.get("tickets"):
        return f"{label}: no settled tickets"
    kill = ", ".join(f"{k} {n}" for k, n in s.get("killers") or []) or "—"
    singles = "—" if s.get("singles_units") is None else f"{s['singles_units']:+.2f}u"
    return (f"{label}: tickets {s['tickets']} hit {_pct(s.get('hit'))} · legs {_pct(s.get('leg_hit'))} · "
            f"independent legs would hit {_pct(s.get('independent'))} · we claimed {_pct(s.get('claimed'))} · "
            f"units at a book's quote {s['units_quoted']:+.2f} ({s['n_quoted']} tickets), at our take price "
            f"{s['units_take_price']:+.2f} (not money) · same legs as singles {singles} · lost most to: {kill}")


def report(conn, now=None, sports=None) -> list:
    """Every line: per league (and all leagues), per window, each product and each kind of ticket."""
    if sports is None:
        sports = sorted({str(r[0]).lower() for r in conn.execute(
            "SELECT DISTINCT sport FROM bets WHERE status IN ('won','lost','push') AND sport IS NOT NULL")})
    lines = ["WAP: hit rate less the market's fair chance at pick time (de-vigged; on: the share of picks that "
             "carry it). +BE: hit rate less the posted price's break-even (the vig in; the Record's \"the price "
             "said\"). ±: 95%. Units at the prices taken."]
    for sport in [None] + list(sports):
        name = sport or "all leagues"
        for wname, days in WINDOWS:
            since = since_of(days, now)
            head = f"== {name} · {wname}" + (f" (from {since})" if since else " (the whole record)")
            body = []
            for label, cats, grade in PRODUCTS:
                rows = bets_rows(conn, cats, grade, since, sport)
                s = summarize(rows)
                if not s["n"]:
                    continue
                body.append(bets_line(label, s))
                parts = bands_of(rows)
                if parts:
                    body.append(band_line(parts))
            for label, src in PARLAY_KINDS:
                ps = parlay_summary(conn, src, since, sport)
                if ps and ps.get("tickets"):
                    body.append(parlay_line(label, ps))
            if body:
                lines.append(head)
                lines += body
    return lines
