"""The game reports' tickets read by Best Parlays tier and by version (docs/PARLAY_AUDIT_2026-12.md; H9 and H10 in
docs/AUDIT_2026-12_PLAN.md, both registered 9 December 2026).

Two things the public record showed after the fact, each registered before this read was built:

  * H9, THE TOP TIER OVER-CLAIMS. On the Best Parlays page the Top tier's two-leg tickets hit 50 of 131 (38%) where
    they claimed 48%, while Strong and Worth a look hit above their claims. The tier a ticket wore when its game
    started is journaled (`parlays.tier`, parlayledger TIER_KINDS), so the read is: each tier's hit against the
    chance we gave it, at the start, by kind.
  * H10, THE LOCK HOLDS. Before 21 November a game's tickets were rebuilt as lines and news moved; the record counts
    the set standing at the start (`at_start = 1`) and keeps every earlier version (`at_start = 0`), and in the NBA
    the replaced three-leg versions hit 17% where we said about 30%. Since that evening a posted ticket is posted
    again exactly as posted until its game starts (gameparlays.hold_posted, step ABB: the lock), so the versions a
    reader could bet and lose on should be gone. The read is: kept against replaced, by league and kind, before and
    after the lock, and the replaced ones by how long before their game's last kept version they were journaled (a
    stand-in for the start, which the table does not keep).

THE TESTS, as registered: forward rows only (games from REGISTERED on). H9 reads once the Top tier holds FORWARD_TOP
decided tickets, every league and kind pooled: it holds when Top's hit less what we said is below zero with its 95%
interval clear of it, and Strong's is above Top's. H10 reads once FORWARD_ALL tickets are decided: it holds when the
replaced versions are under MAX_REPLACED_SHARE of them (the lock keeps what was posted). History is printed as
description: it is where both ideas came from, split at the lock.

Units are at our take price unless a book's quote was logged (`quoted_dec`), and the read says how many were. Read-
only (every query a SELECT); `python3 homecheck.py tickets` prints it on the box. Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import math

REGISTERED = "2026-12-09"
FORWARD_TOP = 150
#: Decided tickets from REGISTERED on before H10 reads, and the share of them replaced before their start it allows.
FORWARD_ALL = 300
MAX_REPLACED_SHARE = 0.05
#: The first whole day under the lock (gameparlays.hold_posted, step ABB, the evening of 21 November 2026).
LOCK_SINCE = "2026-11-22"
#: The game reports' own kinds (engine/gameparlays.SOURCES), in the page's order.
KINDS = (("two", "game_two"), ("three", "game_three"), ("scorers", "game_td"))
TIERS = (("top", "Top"), ("strong", "Strong"), ("look", "Worth a look"))
#: Hours before the game's last kept version a replaced one was journaled.
LEAD_BUCKETS = ((0.0, 3.0, "under 3 hours"), (3.0, 12.0, "3 to 12 hours"), (12.0, 48.0, "12 to 48 hours"),
                (48.0, None, "48 hours or more"))
Z95 = 1.96


def _ts(v):
    try:
        t = _dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t.replace(tzinfo=None) if t.tzinfo is None else t.astimezone(_dt.timezone.utc).replace(tzinfo=None)


def rows(conn) -> list:
    """Every decided game-report ticket: dicts with its league, day, kind, tier, whether it stood at the start, the
    chance we gave it, its result, units, whether a book's price was logged, and when it was journaled."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(parlays)")}
    want = ["id", "sport", "date", "grade", "source", "at_start", "tier", "modeled_joint", "status", "pnl_units",
            "quoted_dec", "ts"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    kinds = {src: k for k, src in KINDS}
    cur = conn.execute(f"SELECT {sel} FROM parlays WHERE status IN ('won','lost') AND source IN "
                       f"({','.join('?' * len(kinds))})", tuple(kinds))
    names = [d[0] for d in cur.description]
    out = []
    for r in cur.fetchall():
        d = dict(zip(names, tuple(r)))
        d["kind"] = kinds.get(d["source"])
        d["sport"] = str(d.get("sport") or "").lower()
        out.append(d)
    _leads(out)
    return out


def _leads(rs: list) -> None:
    """Each replaced version's hours before its game's last kept version was journaled (``lead_h``), where the game
    kept one."""
    last: dict = {}
    for r in rs:
        if r.get("at_start") == 1:
            t = _ts(r.get("ts"))
            k = (r["sport"], str(r.get("grade") or ""), str(r.get("date") or ""))
            if t is not None and (k not in last or t > last[k]):
                last[k] = t
    for r in rs:
        if r.get("at_start") == 1:
            continue
        t = _ts(r.get("ts"))
        end = last.get((r["sport"], str(r.get("grade") or ""), str(r.get("date") or "")))
        if t is not None and end is not None and end >= t:
            r["lead_h"] = (end - t).total_seconds() / 3600.0


def summarize(rs: list) -> dict:
    """``{n, wins, hit, said, gap, ci, units, quoted}``: hit less the mean chance we gave, with 1.96 standard errors of
    a hit rate under those chances."""
    n = len(rs)
    out = {"n": n, "units": round(sum(float(r.get("pnl_units") or 0.0) for r in rs), 2),
           "quoted": sum(1 for r in rs if r.get("quoted_dec") is not None)}
    if not n:
        return out
    wins = sum(1 for r in rs if r.get("status") == "won")
    ps = [float(r["modeled_joint"]) for r in rs if r.get("modeled_joint") is not None]
    out.update(wins=wins, hit=wins / n)
    if ps:
        out["said"] = sum(ps) / len(ps)
        out["gap"] = out["hit"] - out["said"]
        out["ci"] = Z95 * math.sqrt(sum(p * (1.0 - p) for p in ps)) / len(ps)
    return out


def forward(rs: list) -> list:
    return [r for r in rs if str(r.get("date") or "") >= REGISTERED]


def h9(rs: list) -> tuple:
    """``(state, words)`` for H9 on the forward tickets that stood at the start."""
    kept = [r for r in forward(rs) if r.get("at_start") == 1]
    top = summarize([r for r in kept if r.get("tier") == "top"])
    if top["n"] < FORWARD_TOP:
        return "waiting", f"waiting: {top['n']} of {FORWARD_TOP} decided Top tickets from {REGISTERED}"
    strong = summarize([r for r in kept if r.get("tier") == "strong"])
    if top.get("gap") is None or strong.get("gap") is None:
        return "waiting", "waiting: no chance journaled on the tickets"
    if top["gap"] + top["ci"] < 0 and strong["gap"] > top["gap"]:
        return "holds", (f"holds on {top['n']} Top tickets: hit {_pct(top['hit'])} against {_pct(top['said'])} said "
                         f"({_pts(top['gap'], top['ci'])}); Strong {_pts(strong['gap'])}. The tier's class check is the "
                         "owner's to change, shadow first")
    return "fails", (f"fails on {top['n']} Top tickets: {_pts(top['gap'], top['ci'])} against Strong's "
                     f"{_pts(strong['gap'])}")


def h10(rs: list) -> tuple:
    """``(state, words)`` for H10 on the forward tickets: is what was posted what was kept?"""
    fwd = forward(rs)
    rep = [r for r in fwd if r.get("at_start") == 0]
    if len(fwd) < FORWARD_ALL:
        return "waiting", f"waiting: {len(fwd)} of {FORWARD_ALL} decided tickets from {REGISTERED} ({len(rep)} replaced)"
    share = len(rep) / len(fwd)
    if share < MAX_REPLACED_SHARE:
        return "holds", f"holds: {len(rep)} of {len(fwd)} replaced before their start ({share:.1%}); the lock keeps what was posted"
    return "fails", (f"fails: {len(rep)} of {len(fwd)} replaced before their start ({share:.1%}): the lock is not keeping "
                     "what was posted")


def _pct(x) -> str:
    return "—" if x is None else f"{100.0 * x:.1f}%"


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    s = f"{100.0 * x:+.1f}"
    return f"{s} ±{100.0 * ci:.1f}" if ci is not None else s


def line(label: str, s: dict) -> str:
    if not s.get("n"):
        return f"{label}: none decided"
    q = f", {s['quoted']} at a book's quote" if s.get("quoted") else ""
    return (f"{label}: n {s['n']} · hit {_pct(s.get('hit'))} · we said {_pct(s.get('said'))} · hit less said "
            f"{_pts(s.get('gap'), s.get('ci'))} · units {s['units']:+.2f} at our take price{q}")


def _block(head: str, rs: list) -> list:
    out = [head]
    kept = [r for r in rs if r.get("at_start") == 1]
    for key, label in TIERS:
        part = [r for r in kept if r.get("tier") == key]
        if part:
            out.append("  " + line(f"{label}, every kind", summarize(part)))
            for kind, _src in KINDS:
                sub = [r for r in part if r["kind"] == kind]
                if sub:
                    out.append("    " + line(kind, summarize(sub)))
    for sport in sorted({r["sport"] for r in rs if r["sport"]}):
        mine = [r for r in rs if r["sport"] == sport]
        for kind, _src in KINDS:
            k = [r for r in mine if r["kind"] == kind and r.get("at_start") == 1]
            rep = [r for r in mine if r["kind"] == kind and r.get("at_start") == 0]
            if k or rep:
                out.append(f"  {sport} {kind}: " + line("at the start", summarize(k)) + " | "
                           + line("replaced before it", summarize(rep)))
    for label, part in (("before the lock", [r for r in rs if str(r.get("date") or "") < LOCK_SINCE]),
                        (f"since the lock ({LOCK_SINCE})", [r for r in rs if str(r.get("date") or "") >= LOCK_SINCE])):
        rp = [r for r in part if r.get("at_start") == 0]
        if part:
            out.append(f"  {label}: {len(rp)} of {len(part)} replaced before their start · "
                       + line("replaced", summarize(rp)))
    rep = [r for r in rs if r.get("at_start") == 0 and r.get("lead_h") is not None]
    if rep:
        parts = []
        for lo, hi, label in LEAD_BUCKETS:
            b = summarize([r for r in rep if r["lead_h"] >= lo and (hi is None or r["lead_h"] < hi)])
            if b.get("n"):
                parts.append(f"{label} n{b['n']} hit {_pct(b.get('hit'))} said {_pct(b.get('said'))} "
                             f"({_pts(b.get('gap'))})")
        out.append("  replaced versions by how long before the game's last kept one: " + " | ".join(parts))
    return out


def report(conn) -> list:
    rs = rows(conn)
    _s9, w9 = h9(rs)
    _s10, w10 = h10(rs)
    out = [f"TICKETS (H9 and H10, registered {REGISTERED}): the game reports' tickets by Best Parlays tier and by "
           "version. Hit less said: the hit rate less the chance we gave, ±95%. Units at our take price (not money) "
           "unless a book's quote was logged.",
           f"  H9, the Top tier over-claims: {w9}",
           f"  H10, the lock keeps what was posted: {w10}"]
    fwd = forward(rs)
    if fwd:
        out += _block(f"== forward, games from {REGISTERED}", fwd)
    hist = [r for r in rs if str(r.get("date") or "") < REGISTERED]
    if hist:
        out += _block(f"== history, before {REGISTERED} (description: where both ideas came from)", hist)
    if not rs:
        out.append("  no decided game-report tickets")
    return out
