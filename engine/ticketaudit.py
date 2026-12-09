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

H9'S CLASS CHECK IN SHADOW, AND ITS SWITCH (9 December 2026; the owner, of every decision that day: "I say yes to
everything if you think everything improves the site"). Every ticket is tiered as its game starts both by the page's
checks (`tier`) and by H9's class check (`tier_h9`: a two-leg ticket classed as a three-leg one is, Pop or better;
engine/gameparlays `h9_loose`). The switch reads on the day H9 is decided: it passes when H9 holds and the shadow's
Top tickets, on the same forward games, hit less said above the page's Top with their 95% interval reaching zero; it
fails otherwise. The verdict is kept (STORE) and read by the settle pass's learners (engine/maintenance), and on a
pass the page ranks by H9's check from the next build. A decided verdict is never read again.

Units are at our take price unless a book's quote was logged (`quoted_dec`), and the read says how many were. Read-
only (every query a SELECT; the switch's verdict is a file); `python3 homecheck.py tickets` prints it on the box.
Standard library only.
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
    want = ["id", "sport", "date", "grade", "source", "at_start", "tier", "tier_h9", "modeled_joint", "status",
            "pnl_units", "quoted_dec", "ts"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    kinds = {src: k for k, src in KINDS}
    cur = conn.execute(f"SELECT {sel} FROM parlays WHERE status IN ('won','lost') AND source IN "
                       f"({','.join('?' * len(kinds))})", tuple(kinds))
    names = [d[0] for d in cur.description]
    from .parlayledger import ticket_day
    out = []
    for r in cur.fetchall():
        d = dict(zip(names, tuple(r)))
        d["kind"] = kinds.get(d["source"])
        d["sport"] = str(d.get("sport") or "").lower()
        # ITS CALENDAR DAY, NEVER ITS LABEL'S TEXT (10 December 2026). The NFL files a ticket under its week
        # ("2026-W14"), which as text sorts after every December day: the forward and since-the-lock splits took the
        # NFL's whole season, so H10 read "187 of 868 replaced" (every one an NFL ticket, most from before the lock;
        # the other leagues 0 of 2,111) and H9's forward count carried the NFL's whole season.
        d["day"] = ticket_day(d)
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


def _day(r: dict) -> str:
    """A ticket's calendar day: its ``day`` where `rows` set it, else `parlayledger.ticket_day` of its date and its
    journal time (a caller's own rows)."""
    d = r.get("day")
    if d is None:
        from .parlayledger import ticket_day
        d = ticket_day({"date": r.get("date"), "ts": r.get("ts")})
    return str(d or "")


def forward(rs: list) -> list:
    """The tickets of games from REGISTERED on, by their calendar day (`_day`)."""
    return [r for r in rs if _day(r) >= REGISTERED]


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


def switch(rs: list) -> tuple:
    """``(state, words)`` for H9's class check (`tier_h9`): "waiting" until H9 is decided, then "pass" when H9 holds
    and the shadow's Top, on the same forward tickets, hits less said above the page's Top with its interval
    reaching zero, and "fail" otherwise."""
    s9, w9 = h9(rs)
    if s9 == "waiting":
        return "waiting", f"waiting on H9 ({w9})"
    kept = [r for r in forward(rs) if r.get("at_start") == 1]
    top = summarize([r for r in kept if r.get("tier") == "top"])
    shadow = summarize([r for r in kept if r.get("tier_h9") == "top"])
    if s9 != "holds":
        return "fail", f"fails: H9 did not hold ({w9}); the page keeps its class check"
    if shadow.get("gap") is None:
        return "fail", "fails: no shadow tier journaled on the forward tickets; the page keeps its class check"
    if shadow["gap"] > top["gap"] and shadow["gap"] + shadow["ci"] >= 0:
        return "pass", (f"passes: the shadow's Top, {shadow['n']} tickets, hit less said {_pts(shadow['gap'], shadow['ci'])} "
                        f"against the page's {_pts(top['gap'], top['ci'])}; two-leg tickets class by Pop or better "
                        "from the next build")
    return "fail", (f"fails: the shadow's Top, {shadow['n']} tickets, hit less said {_pts(shadow['gap'], shadow['ci'])} "
                    f"against the page's {_pts(top['gap'], top['ci'])}; the page keeps its class check")


#: The switch's kept verdict (engine/modelstate).
STORE = "h9class.json"


def load() -> dict:
    """The kept verdict, or {} before the settle pass first read it."""
    import json
    from . import modelstate
    try:
        with open(modelstate.path(STORE)) as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def save(v: dict) -> str:
    import json
    import os
    from . import modelstate
    p = modelstate.path(STORE)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(v, fh, indent=1)
    os.replace(tmp, p)
    return p


def adopted() -> bool:
    """True once the switch's kept verdict is a pass."""
    return load().get("state") == "pass"


def refresh(conn, today: str | None = None) -> dict:
    """The switch read on the journal now and kept: ``{"state", "words", "at"}`` (and ``"read_on"`` once decided).
    A decided verdict, pass or fail, is returned as kept and never read again."""
    kept = load()
    if kept.get("state") in ("pass", "fail"):
        return kept
    state, words = switch(rows(conn))
    v = {"state": state, "words": words, "at": today or _dt.date.today().isoformat()}
    if state in ("pass", "fail"):
        v["read_on"] = v["at"]
    save(v)
    return v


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
    for key, label in TIERS:
        part = [r for r in kept if r.get("tier_h9") == key]
        if part:
            out.append("  " + line(f"{label} by H9's class check (shadow), every kind", summarize(part)))
    for sport in sorted({r["sport"] for r in rs if r["sport"]}):
        mine = [r for r in rs if r["sport"] == sport]
        for kind, _src in KINDS:
            k = [r for r in mine if r["kind"] == kind and r.get("at_start") == 1]
            rep = [r for r in mine if r["kind"] == kind and r.get("at_start") == 0]
            if k or rep:
                out.append(f"  {sport} {kind}: " + line("at the start", summarize(k)) + " | "
                           + line("replaced before it", summarize(rep)))
    for label, part in (("before the lock", [r for r in rs if _day(r) < LOCK_SINCE]),
                        (f"since the lock ({LOCK_SINCE})", [r for r in rs if _day(r) >= LOCK_SINCE])):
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
    kept = load()
    ws = kept.get("words") if kept.get("state") in ("pass", "fail") else switch(rs)[1]
    out = [f"TICKETS (H9 and H10, registered {REGISTERED}): the game reports' tickets by Best Parlays tier and by "
           "version. Hit less said: the hit rate less the chance we gave, ±95%. Units at our take price (not money) "
           "unless a book's quote was logged.",
           f"  H9, the Top tier over-claims: {w9}",
           f"  H9's class check (two-leg tickets by Pop or better, in shadow): {ws}",
           f"  H10, the lock keeps what was posted: {w10}"]
    fwd = forward(rs)
    if fwd:
        out += _block(f"== forward, games from {REGISTERED}", fwd)
    hist = [r for r in rs if _day(r) < REGISTERED]
    if hist:
        out += _block(f"== history, before {REGISTERED} (description: where both ideas came from)", hist)
    if not rs:
        out.append("  no decided game-report tickets")
    return out
