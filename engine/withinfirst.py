"""H8 (docs/AUDIT_2026-12_PLAN.md, registered 9 December 2026): the one board's picks priced above our own chance,
moved one tier down.

Every league's Most Likely book says the same thing on the public record (docs/MODEL_AUDIT_<SPORT>.md, section 4.2):
the picks whose price needs a bigger chance than ours lose, the rest break even or win. That split is the whole
record, read after the fact, so it is where the idea came from, not evidence for it. This is the read that tests it.

The one board journals every row it shows (category ``board``) with its tier as the grade (ledger.BOARD_TIERS), its
price and the chance it showed, so the change can be read without touching the board: each tier as it is, then
re-tiered with every pick whose price needs more than our chance one tier down. "Needs more" is the Record's own rule
(engine/ledger likely_report ``by_price``; engine/likelyboard.mark_price, step AIW): the price's break-even against
the chance journaled, both in whole points. Worth a look has nowhere lower to go, so its above picks stay. Nothing
leaves the list: step AIW's "3, C" keeps every pick. The owner said yes to the change on 9 December 2026, so it is
made the day the test passes (ADOPTED WHEN IT PASSES, below).

THE TEST, as registered: rows for days from REGISTERED on, every league pooled, read once Top pick and Strong hold
FORWARD_N decided rows together. It passes when the re-tiered Top pick's WAP against the price's break-even (+BE) is
above the current Top pick's, and inside Top pick and inside Strong the within picks' +BE is above the above picks'
with the difference's 95% interval clear of zero. History's later half is printed beside it as description only.

Read-only (every query is a SELECT); `python3 homecheck.py withinfirst` prints it on the box. Standard library only.
"""
from __future__ import annotations

import math

#: The day H8 was written down: rows for this day on are the forward test.
REGISTERED = "2026-12-09"
#: Decided Top pick and Strong rows, pooled, before the forward test reads.
FORWARD_N = 1000
#: The one board's tiers, best first, as the journal grades them (ledger.BOARD_TIERS).
TIERS = ("Top pick", "Strong", "Worth a look")
#: One tier down; the last stays where it is.
DOWN = {"Top pick": "Strong", "Strong": "Worth a look", "Worth a look": "Worth a look"}
ABOVE, WITHIN = "above", "within"
Z95 = 1.96


def _points(x: float) -> int:
    """Whole points, half up, as SQLite's ROUND gives them for the Record's split."""
    return int(math.floor(x * 100.0 + 0.5))


def priced(odds, prob) -> str | None:
    """``"above"`` when the price's break-even (its American odds, the margin in them) is more whole points than our
    chance; ``"within"`` otherwise; None without both."""
    from .scoreboard import implied
    needs = implied(odds)
    try:
        p = float(prob)
    except (TypeError, ValueError):
        return None
    if needs is None or p != p:
        return None
    return ABOVE if _points(needs) > _points(p) else WITHIN


def retier(grade, side) -> str:
    """The tier a row would have had with every above pick one tier down."""
    return DOWN.get(grade, grade) if side == ABOVE else grade


def board_rows(conn, sport: str | None = None, since: str | None = None) -> list:
    """Every settled one-board row as a dict: the scoreboard's columns plus ``grade``, ``day`` and ``priced``; only
    the days from ``since`` on when given (the learners' read, which needs the forward rows alone)."""
    from .ledger import day_expr
    cols = {r[1] for r in conn.execute("PRAGMA table_info(bets)")}
    want = ["sport", "status", "odds", "hit_prob", "pnl_units", "stake_units", "side", "line", "closing_line",
            "fair_consensus", "closing_fair", "market", "grade"]
    sel = ", ".join(c if c in cols else f"NULL AS {c}" for c in want)
    q = (f"SELECT {sel}, {day_expr()} AS day FROM bets "
         "WHERE status IN ('won','lost','push') AND category='board'")
    args: list = []
    if sport:
        q += " AND lower(sport)=?"
        args.append(sport)
    if since:
        q += f" AND {day_expr()} >= ?"
        args.append(since)
    cur = conn.execute(q, args)
    names = [d[0] for d in cur.description]
    out = []
    for row in cur.fetchall():
        r = dict(zip(names, tuple(row)))
        r["priced"] = priced(r.get("odds"), r.get("hit_prob"))
        out.append(r)
    return out


def split_history(rows: list) -> tuple:
    """``(earlier, later, first day of the later half)`` of the rows before REGISTERED, cut at the median row's day."""
    hist = sorted((r for r in rows if str(r.get("day") or "") < REGISTERED), key=lambda r: str(r.get("day") or ""))
    if not hist:
        return [], [], None
    cut = str(hist[len(hist) // 2].get("day") or "")
    return ([r for r in hist if str(r.get("day") or "") < cut], [r for r in hist if str(r.get("day") or "") >= cut],
            cut)


def tiers(rows: list) -> dict:
    """``{tier: {"as_is", "re_tiered", "within", "above"}}``, each a ``scoreboard.summarize``."""
    from .scoreboard import summarize
    out = {}
    for t in TIERS:
        here = [r for r in rows if r.get("grade") == t]
        out[t] = {"as_is": summarize(here),
                  "re_tiered": summarize([r for r in rows if retier(r.get("grade"), r.get("priced")) == t]),
                  "within": summarize([r for r in here if r.get("priced") == WITHIN]),
                  "above": summarize([r for r in here if r.get("priced") == ABOVE])}
    return out


def difference(a: dict, b: dict) -> tuple:
    """``(a's +BE less b's, its 95% interval)``, or ``(None, None)`` when either has none."""
    if a.get("wap_be") is None or b.get("wap_be") is None:
        return None, None
    return a["wap_be"] - b["wap_be"], math.hypot(a.get("wap_be_ci") or 0.0, b.get("wap_be_ci") or 0.0)


def verdict(rows: list) -> tuple:
    """``(state, words)`` for the forward rows: ``"waiting"``, ``"pass"`` or ``"fail"``."""
    fwd = [r for r in rows if str(r.get("day") or "") >= REGISTERED]
    n = sum(1 for r in fwd if r.get("grade") in ("Top pick", "Strong") and r.get("status") in ("won", "lost"))
    if n < FORWARD_N:
        return "waiting", f"waiting: {n:,} of {FORWARD_N:,} decided Top pick and Strong rows from {REGISTERED}"
    t = tiers(fwd)
    why = []
    top, top_re = t["Top pick"]["as_is"], t["Top pick"]["re_tiered"]
    if top_re.get("wap_be") is None or top.get("wap_be") is None or not top_re["wap_be"] > top["wap_be"]:
        why.append("the re-tiered Top pick's +BE is not above the current one's")
    for name in ("Top pick", "Strong"):
        d, ci = difference(t[name]["within"], t[name]["above"])
        if d is None or not d - ci > 0:
            why.append(f"{name}: within less above is not clear of zero")
    if why:
        return "fail", "fail: " + "; ".join(why)
    return "pass", (f"pass on {n:,} rows: the board moves its picks priced above our number one tier down "
                    f"(the owner's yes, 9 December 2026; it revises step AIW's \"3, C\")")


def _pts(x, ci=None) -> str:
    if x is None:
        return "—"
    s = f"{100.0 * x:+.1f}"
    return f"{s} ±{100.0 * ci:.1f}" if ci is not None else s


def _block(head: str, rows: list) -> list:
    from .scoreboard import bets_line
    t = tiers(rows)
    out = [head]
    for name in TIERS:
        part = t[name]
        if not part["as_is"].get("n") and not part["re_tiered"].get("n"):
            continue
        out.append("  " + bets_line(f"{name}, as it is", part["as_is"]))
        out.append("  " + bets_line(f"{name}, re-tiered", part["re_tiered"]))
        for side in (WITHIN, ABOVE):
            if part[side].get("n"):
                out.append("    " + bets_line(f"{side}", part[side]))
        d, ci = difference(part["within"], part["above"])
        if d is not None:
            out.append(f"    within less above, +BE: {_pts(d, ci)}")
    return out


def report(conn) -> list:
    rows = board_rows(conn)
    _state, words = verdict(rows)
    out = [f"WITHIN FIRST (H8, registered {REGISTERED}): the one board's tiers as they are, and with every pick priced "
           "above our chance one tier down. +BE: hit rate less the price's break-even; WAP: less the market's fair. "
           "±: 95%.",
           f"  THE TEST (forward rows, every league pooled): {words}"]
    # THE SWITCH, as the settle pass keeps it (`refresh`): what the board does now, whatever this read says.
    kept = load()
    out.append("  THE SWITCH (kept by the settle pass): " + (
        f"on since {kept.get('read_on')}: the board's priced-above Top picks and Strong picks sit a tier down"
        if kept.get("state") == "pass" else f"stays off (the test failed, {kept.get('read_on')})"
        if kept.get("state") == "fail" else "off until the test passes"))
    fwd = [r for r in rows if str(r.get("day") or "") >= REGISTERED]
    if fwd:
        out += _block(f"== forward, from {REGISTERED} · every league", fwd)
    _early, later, cut = split_history(rows)
    if later:
        out += _block(f"== history's later half, {cut} to the day before {REGISTERED} · every league (description, "
                      "not the test)", later)
        for sport in sorted({str(r.get("sport") or "").lower() for r in later if r.get("sport")}):
            mine = tiers([r for r in later if str(r.get("sport") or "").lower() == sport])
            line = []
            for name in ("Top pick", "Strong"):
                part = mine[name]
                d, ci = difference(part["within"], part["above"])
                if part["as_is"].get("n"):
                    line.append(f"{name} n{part['as_is']['n']} within {part['within'].get('n', 0)} "
                                f"{_pts(part['within'].get('wap_be'))} / above {part['above'].get('n', 0)} "
                                f"{_pts(part['above'].get('wap_be'))} (diff {_pts(d, ci)})")
            if line:
                out.append(f"  {sport}: " + " · ".join(line))
    if len(out) == 3:
        out.append("  no settled one-board rows")
    return out


# ---------------------------------------------------------------------------
# ADOPTED WHEN IT PASSES (9 December 2026; the owner, asked whether to move the picks priced above our number down a
# tier: "Yes, I guess, whatever you think", and of every decision that day: "I say yes to everything if you think
# everything improves the site"). The test is read once, the first time the forward rows reach FORWARD_N, by the
# settle pass's learners (engine/maintenance), and its verdict is kept (STORE): "pass" switches the board, "fail"
# leaves it as it is, and either stands, so the test is never read again until it says what was wanted. Until
# then the state is "waiting" and nothing on the board moves. On "pass" each Top pick or Strong pick the board marks
# "Priced above our number" (engine/likelyboard.mark_price) moves one tier down (`apply`): the list keeps every
# pick, the card keeps the tag that says why, the tier's own record is the one it now sits in, and the rows sort the
# board's own way. Once switched, the journal grades the new tiers, so the read printed after is description.
# ---------------------------------------------------------------------------

#: The kept verdict (engine/modelstate).
STORE = "withinfirst.json"
#: The board's own tier keys (engine/likelyboard.TIERS), one down; the last stays.
DOWN_KEY = {"top": "strong", "strong": "look"}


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
    """True once the kept verdict is a pass."""
    return load().get("state") == "pass"


def refresh(conn, today: str | None = None) -> dict:
    """The forward test read on the journal now and kept: ``{"state", "words", "at"}`` (and ``"read_on"`` once it
    has been decided). A decided verdict, pass or fail, is returned as kept and never read again."""
    import datetime as _dt
    kept = load()
    if kept.get("state") in ("pass", "fail"):
        return kept
    state, words = verdict(board_rows(conn, since=REGISTERED))
    v = {"state": state, "words": words, "at": today or _dt.date.today().isoformat()}
    if state in ("pass", "fail"):
        v["read_on"] = v["at"]
    save(v)
    return v


def apply(board: dict, tiers_seen: dict | None = None) -> int:
    """H8 on the one board: each Top pick or Strong pick marked priced above our number one tier down, its label,
    its note and its tier's own record with it; the rows re-sorted and the tiers recounted the board's way. How many
    moved. Never raises: a board it cannot read is left as it was."""
    try:
        from .likelyboard import PRICE_KEY, TIER_LABEL, TIERS as _T, real_rate
        rows = [r for r in board.get("rows") or [] if isinstance(r, dict)]
        n = 0
        for r in rows:
            to = DOWN_KEY.get(r.get("tier"))
            if not to or not r.get(PRICE_KEY):
                continue
            r["tier_was"], r["tier"], r["tier_label"] = r["tier"], to, TIER_LABEL[to]
            r["h8_note"] = f"{TIER_LABEL[to]}, one tier down: the price asks more than our number"
            rate, seen = real_rate(tiers_seen, to)
            if rate is not None:
                r["tier_rate"], r["tier_n"] = rate, seen
            else:
                r.pop("tier_rate", None)
                r.pop("tier_n", None)
            n += 1
        if n:
            rank = {t: i for i, (t, _) in enumerate(_T)}
            board["rows"] = sorted(rows, key=lambda r: (rank.get(r.get("tier"), len(rank)),
                                                        -float(r.get("matchup_strength") or 0),
                                                        -float(r.get("model_prob") or 0)))
            counts = {t: 0 for t, _ in _T}
            for r in board["rows"]:
                if r.get("tier") in counts:
                    counts[r["tier"]] += 1
            board["tiers"] = counts
        return n
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️  H8 tiers not applied: {type(exc).__name__}: {exc}")
        return 0
