"""A market the Most Likely bar refuses, admitted by its own forward record at real prices (H24, 9 December 2026).

THE OWNER, 9 December 2026: "NCAA college basketball is not getting any most likely picks or game report picks or
parlays or any of that, so go fix that as well." At noon college's board offered the Most Likely board 55 priced props
and showed 12. Every one of its 28 points props was refused for "this market ranks under the bar": the rank store's
walk (engine/rankfit, engine/hoopsreplay.walk) measures college points under likely.MIN_RANK_AUC. That walk ranks at a
trailing-average line at -110 with NO context (no spread, no total, no defence), by its own docstring, where the board
prices each prop with all of it, and college's talent gaps are the widest of any league the board covers.

What the board's own priced college points rows did is a different reading. The looser-gates book (category 'loose',
the near misses the board did not post) had them 44-17 on 9 December (unders 40-14) at the books' prices; the NBA's
points near-misses, under the same bar, went 122-125 on overs. That is a look at a record, not a test, so it is only
what this file's test was written from.

H24, REGISTERED BEFORE ITS ROWS WERE READ: college basketball's points rows that the bar refuses, and that would clear
every other bar the board asks, win above their price. The instrument is the audit's shadow book (engine/shadowbook,
the gap log), which journals every prop offered the board at a FanDuel or DraftKings price with our chance and what the
board did with it ("unranked" for this refusal) and is graded by the journal's own settle pass. The rows read:

  * category 'gap', the league and market registered here, evidence "unranked", decided (won or lost);
  * games on or after the registered date (forward only; the rows before it are the ones this was written beside);
  * our chance at the board's own floor or better (likely.MIN_PROB) and a price no heavier than its cap
    (likely.HEAVIEST_PRICE): the rows the board would have shown but for the rank bar.

At READ_AT decided rows: their hit rate less the mean break-even of their prices, its 95% interval clear of zero, is a
pass; anything else a fail. Kept (STORE) by the settle pass's learners (engine/maintenance), once decided never read
again, as H8's and H9's switches are; a pass admits the market to the Most Likely board from the next build
(likely.rankable), a fail leaves the bar as it stands. QB_LIVE_BAR=off admits nothing whatever the verdict.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import math
import os

#: The registered markets and the first game day each one's test reads (Eastern, the gap log's ``date``).
REGISTERED = {("cbb", "pts"): "2026-12-10"}
#: Decided rows before a verdict.
READ_AT = 150
Z95 = 1.96
#: The verdicts' file (engine/modelstate).
STORE = "h24livebar.json"
SWITCH = "QB_LIVE_BAR"
#: The gap log's word for the refusal this reads (engine/shadowbook.UNRANKED).
UNRANKED = "unranked"


def key(sport: str, market: str) -> str:
    return f"{str(sport or '').lower()}:{str(market or '').lower()}"


def on() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() not in ("off", "0", "false", "no")


def break_even(odds) -> float | None:
    """The chance an American price needs to break even, vig and all; None for no price."""
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if o <= -100:
        return -o / (-o + 100.0)
    if o >= 100:
        return 100.0 / (o + 100.0)
    return None


def rows(sconn, sport: str, market: str, since: str) -> list:
    """The test's rows from the shadow book: ``[{"date", "odds", "ours", "won"}]`` (see the module's docstring)."""
    from . import likely
    out = []
    for r in sconn.execute(
            "SELECT date, odds, hit_prob, status FROM bets WHERE category='gap' AND sport=? AND market=? "
            "AND status IN ('won','lost') AND date >= ? AND LOWER(COALESCE(evidence, '')) LIKE ?",
            (sport, market, since, UNRANKED + "%")):
        date, odds, ours, status = (r[0], r[1], r[2], r[3])
        try:
            o, p = int(odds), float(ours)
        except (TypeError, ValueError):
            continue
        if p < likely.MIN_PROB or o < likely.HEAVIEST_PRICE or break_even(o) is None:
            continue
        out.append({"date": str(date), "odds": o, "ours": p, "won": status == "won"})
    return out


def summarize(rs: list) -> dict:
    """``{"n", "wins", "hit", "be", "margin", "ci", "said"}`` over decided rows (``n`` 0 and nothing else on none)."""
    n = len(rs)
    if not n:
        return {"n": 0}
    wins = sum(1 for r in rs if r["won"])
    hit = wins / n
    be = sum(break_even(r["odds"]) for r in rs) / n
    return {"n": n, "wins": wins, "hit": hit, "be": be, "margin": hit - be,
            "ci": Z95 * math.sqrt(max(hit * (1.0 - hit), 1e-9) / n), "said": sum(r["ours"] for r in rs) / n}


def _pct(x) -> str:
    return f"{100.0 * x:.1f}%"


def verdict(rs: list, read_at: int = READ_AT) -> tuple:
    """``(state, words)``: "waiting" under ``read_at`` decided rows, then "pass" or "fail"."""
    s = summarize(rs)
    if s["n"] < read_at:
        return "waiting", f"waiting: {s['n']} of {read_at} decided rows"
    said = (f"{s['wins']} of {s['n']} won ({_pct(s['hit'])}) against {_pct(s['be'])} to break even at their prices, "
            f"{100.0 * s['margin']:+.1f} ±{100.0 * s['ci']:.1f} points (we said {_pct(s['said'])})")
    if s["margin"] - s["ci"] > 0:
        return "pass", f"passes: {said}; the market joins the Most Likely board from the next build"
    return "fail", f"fails: {said}; the bar stands"


def load() -> dict:
    """The kept verdicts, ``{"sport:market": {"state", "words", "at", "read_on"?}}``; {} before the first read."""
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
    from . import modelstate
    p = modelstate.path(STORE)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(v, fh, indent=1)
    os.replace(tmp, p)
    return p


_CACHE: dict = {"mtime": None, "doc": {}}


def admitted(sport: str, market: str) -> bool:
    """True when the market's kept verdict is a pass (and the switch is on). Asked only of a registered market the
    rank bar refuses, so a build reads the file a handful of times; read again only when it changes."""
    if (str(sport or "").lower(), str(market or "").lower()) not in REGISTERED or not on():
        return False
    from . import modelstate
    try:
        st = os.stat(modelstate.path(STORE))
    except OSError:
        return False
    m = (st.st_mtime_ns, st.st_size)
    if _CACHE["mtime"] != m:
        _CACHE.update(mtime=m, doc=load())
    return (_CACHE["doc"].get(key(sport, market)) or {}).get("state") == "pass"


def refresh(sconn, today: str | None = None) -> dict:
    """Every registered market's test read on the shadow book now and kept; a decided verdict, pass or fail, is kept
    as it is and never read again. Returns the kept verdicts."""
    kept = load()
    at = today or _dt.date.today().isoformat()
    for (sport, market), since in REGISTERED.items():
        k = key(sport, market)
        if (kept.get(k) or {}).get("state") in ("pass", "fail"):
            continue
        state, words = verdict(rows(sconn, sport, market, since))
        v = {"state": state, "words": words, "at": at}
        if state in ("pass", "fail"):
            v["read_on"] = at
        kept[k] = v
    save(kept)
    return kept


def report(sconn=None) -> list:
    """The read's lines (homecheck.py livebar): each registered market's kept verdict and its rows now."""
    out = []
    kept = load()
    for (sport, market), since in REGISTERED.items():
        v = kept.get(key(sport, market)) or {}
        line = f"H24 {sport} {market} (rows from {since}): {v.get('state') or 'not read yet'}"
        if v.get("words"):
            line += f" — {v['words']}"
        out.append(line)
        if sconn is not None:
            s = summarize(rows(sconn, sport, market, since))
            if s["n"]:
                out.append(f"  now: {s['wins']} of {s['n']} won ({_pct(s['hit'])}), {_pct(s['be'])} to break even, "
                           f"{100.0 * s['margin']:+.1f} ±{100.0 * s['ci']:.1f} points, we said {_pct(s['said'])}")
            else:
                out.append("  now: no decided rows yet")
    return out
