"""Which of MLB's rules earn their place: each switched off in turn, on the second half of 2026 (the December audit's
MLB fix #6; the owner's yes, 9 December 2026: "MLB's rules behind a switch each, the off-season job").

docs/MODEL_AUDIT_MLB.md 4.3 could not run the brief's ablation: `engine/mlb/rules.apply_mlb_rules` applied every rule in
one pass. Each rule is behind its own switch now (rules.RULE_KEYS, QB_MLB_RULES_OFF), and this is the read the switches
were for. ONE WALK PER MARKET (engine/mlb/backtest.settled_props_from_logs, the replay `mlb_backtest.py --from-db`
runs), every prop's checks kept beside it, so each variant is the same props with one rule's check set aside:

  * the rules as written (every check must pass), then each rule switched off alone;
  * scored on the props priced at a REAL harvested book line (``basis`` "book"), on games from HELD_FROM (the second
    half of 2026), at FLAT stakes (one unit a pick at its own price), so a rule the stake sizing would zero still counts
    as the pick it would have been;
  * each variant's picks, wins, hit rate, units and return, and the picks it adds or drops against the rules as
    written, with the added picks' own return: a rule earns its place when the picks it refuses lose.

Read-only on the history database; nothing switches itself. Turning a rule off is the owner's, by name, once this read
says it costs money: QB_MLB_RULES_OFF. ``homecheck.py mlbrules``. Standard library only.
"""
from __future__ import annotations

#: The markets replayed (engine/mlb/backtest's walk prices them from the logs).
MARKETS = ("hits", "total_bases", "strikeouts", "home_runs")
#: The held-out half: games on or after this day.
HELD_FROM = "2026-07-01"
#: The rules switched off one at a time (rules.RULE_KEYS less the two that only say where a price can be taken: a game
#: under way, a book no reader can bet).
ABLATE = ("grade", "kelly", "confidence", "edge", "juice", "lineup")


def payout(odds: int) -> float:
    """Units won on one unit at an American price."""
    o = int(odds)
    return o / 100.0 if o > 0 else 100.0 / -o


def picked(checks: list, off=()) -> bool:
    """Whether a prop is a pick with the rules in ``off`` set aside: every other check passed."""
    return all(c.get("passed") for c in checks if c.get("key") not in off)


def score(rows: list) -> dict:
    """``{"n", "wins", "hit", "units", "roi"}`` of ``[(settled, checks)]`` taken as flat one-unit picks; a push risks
    nothing and counts nowhere."""
    n = wins = 0
    units = 0.0
    for s, _c in rows:
        out = s.outcome
        if out is None:
            continue
        n += 1
        if out:
            wins += 1
            units += payout(s.odds)
        else:
            units -= 1.0
    return {"n": n, "wins": wins, "hit": (wins / n) if n else None, "units": round(units, 2),
            "roi": round(units / n, 4) if n else None}


def held(rows: list, since: str = HELD_FROM) -> list:
    """The rows priced at a real book line on games from ``since``."""
    out = []
    for s, c in rows:
        day = str(getattr(s, "key", "") or "").split("|", 1)[0]
        if s.basis == "book" and day >= since:
            out.append((s, c))
    return out


def variants(rows: list, ablate=ABLATE) -> dict:
    """``{"rules as written": score, "<rule> off": {score, "added": score of the picks it adds, "dropped": n}}``."""
    base = [(s, c) for s, c in rows if picked(c)]
    base_ids = {id(s) for s, _c in base}
    out = {"rules as written": score(base)}
    for rule in ablate:
        mine = [(s, c) for s, c in rows if picked(c, (rule,))]
        ids = {id(s) for s, _c in mine}
        v = score(mine)
        v["added"] = score([(s, c) for s, c in mine if id(s) not in base_ids])
        v["dropped"] = sum(1 for s, _c in base if id(s) not in ids)
        out[f"{rule} off"] = v
    return out


def walk(conn, market: str, min_history: int = 6) -> list:
    """One market's walk on the history database at its harvested lines: ``[(settled, checks)]``."""
    from .. import db as _db
    from ..sources.oddsapi import normalize_name
    from .backtest import settled_props_from_logs
    real = {(normalize_name(p), d): q for (p, d), q in _db.closing_odds_by_date(conn, "mlb", market).items()}
    entries = _db.entries_for_market(conn, "mlb", market, min_games=min_history + 1)
    checks: list = []
    settled, _used = settled_props_from_logs(entries, market, min_history=min_history, real_lines=real,
                                             checks=checks, off=())
    return list(zip(settled, checks))


def _line(label: str, v: dict) -> str:
    if not v.get("n"):
        return f"  {label}: no picks"
    s = (f"  {label}: {v['n']} picks, {v['wins']} won ({100.0 * v['hit']:.1f}%), {v['units']:+.2f}u, "
         f"{100.0 * v['roi']:+.1f}% a pick")
    if "added" in v:
        a = v["added"]
        s += (f"; adds {a['n']} ({a['units']:+.2f}u, {100.0 * a['roi']:+.1f}% a pick)" if a.get("n") else "; adds none")
        s += f", drops {v['dropped']}"
    return s


def report(conn, markets=MARKETS, since: str = HELD_FROM) -> list:
    """The read's lines, market by market."""
    out = [f"Each rule switched off alone, on props priced at a real book line, games from {since}, one unit a pick:"]
    for market in markets:
        rows = held(walk(conn, market), since)
        out.append(f"{market} ({len(rows)} priced props):")
        for label, v in variants(rows).items():
            out.append(_line(label, v))
    return out
