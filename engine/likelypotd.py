"""S1, the Likely Pick of the Day, made each league's Pick of the Day once its registered test passes (the owner's
yes, 9 December 2026), or before that if the owner switches it on (OWNER_SWITCH).

WHY (16 December 2026). The owner: "the pick of the day record is not what it should be. It needs to be hitting
more. We need to be making better selections for picks." The Pick of the Day (engine/potd) takes a game line that a
sharp book's de-vigged price says FanDuel or DraftKings has priced 2% or more too long. Its claims averaged 55.1% at an
average price of -118, whose break-even is 54.2%: it is built to be close to a coin flip with a small edge. On the
public record of 16 December it is 39-40, -6.17u; its closing-line value is -0.34 points on 22 picks; moneylines
16-26, -14.48u. The Likely Pick of the Day (engine/shadowbook, category ``potd_likely`` in shadow.db) is each league's
first row on the one board priced -200 to +120 at FanDuel or DraftKings. On paper since 8 December it was 20 won,
7 lost, 3 riding on the heartbeat of 16 December, and replayed on the journal's Most Likely history it beat the Pick
of the Day on the same days in six of seven leagues, by wins above the price's break-even (docs/AUDIT_2026-12_REPORT.md,
H2: NBA +9.5 +/- 13.8 points against -13.4 +/- 20.7; no interval clear of zero).

THE TEST, AS REGISTERED (docs/AUDIT_2026-12_PLAN.md, S1, 8 December 2026, before any forward row): the first READ_AT
settled shadow picks, every league pooled, in the order their games were played. It passes when their wins above the
price's break-even (WAP) are above zero and their units are no fewer than the Pick of the Day's on the same
league-days; both are printed with their 95% intervals, neither interval has to clear. Read each time the settle chore
grades the shadow book (launch._run_autosettle, `refresh_files`; never inside the journal's own pass, which the shadow
book keeps out of) and kept (STORE), as H8's verdict is (engine/withinfirst): "pass" makes the Likely Pick of the Day
every league's Pick of the Day from the next build (engine/potd.attach), "fail" leaves the Pick of the Day as it is,
and either stands without being read again. Until then the state is "waiting" and nothing a reader sees moves.

THE OWNER'S SWITCH. OWNER_SWITCH puts it on before the test reads, for the owner to decide on the forward record and
the replay. The owner turned it on on 16 December 2026 (below). With it on, the test still reads, as description: the
Pick of the Day on the same days is then the Likely pick itself. The Likely picks are journaled in the Pick of the
Day's book under their own grade (ledger.LIKELY_POTD_GRADE), so the record shows the two eras apart.

The fight card keeps its own Pick of the Day (LEAGUES): it has no one board for the rule to read.

Read-only on the journal and the shadow file (every query is a SELECT); `python3 homecheck.py shadow` prints the
test's state. Standard library only.
"""
from __future__ import annotations

import math

#: The owner's switch: True makes the Likely Pick of the Day every league's Pick of the Day before its test reads.
#: ON SINCE 16 DECEMBER 2026, the owner, shown the forward record (20-7, 3 riding) and the replay: "Yeah switch too
#: the likley picks and update any picks of the day too show those instead". A league that journaled its pick for the
#: day before the switch reached the box keeps that pick for that day (`potd.relock`): the record holds it, and the
#: owner's standing rule is that a Pick of the Day stays once it is made.
OWNER_SWITCH = True
#: Settled shadow picks, every league pooled, before the test reads (S1's registered sample).
READ_AT = 120
#: The leagues the switch changes: every league with a one board (engine/likelyboard). The fight card has none.
LEAGUES = ("nfl", "cfb", "mlb", "nba", "wnba", "nhl", "cbb")
#: The kept verdict (engine/modelstate).
STORE = "likelypotd.json"
Z95 = 1.96
WAITING, PASS, FAIL, OWNER = "waiting", "pass", "fail", "owner"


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
    return load().get("state") == PASS


#: The environment's word, read before the switch and the verdict: "off" runs the game-line Pick of the Day, "on" the
#: Likely one. For a process that must run one path whatever is committed: a test of the game-line path (and any build
#: it runs as its own process), or the box, if the owner ever wants the switch off without waiting for a push.
SWITCH_ENV = "QB_LIKELY_POTD"


#: NO PICK OF THE DAY OFF AN OLD PRICE. OFF: it changes which pick goes up, so it waits for the owner's word (True here,
#: or QB_POTD_FRESH_PRICE=on on the box). The rule is written down since 14 October 2026 (docs/PICK_OF_THE_DAY.md, "the
#: price is older than the freshness bar", potd.STALE_PRICE) and lived in the selector the Likely pick took over from on
#: 16 December, which never asked. With the month's credits gone, a fixture NBA board put a Pick of the Day on the record
#: off a price 40 hours old (30 December). On, such a row is passed over for the next one, and a day of nothing but old
#: prices names no pick until fresh ones come in. An ordinary day is as before: hoops and hockey buy at 7am, noon and
#: 6pm Eastern, football at 7, noon, 3 and 6, so no daytime price reaches six hours.
FRESH_PRICE_ONLY = False
FRESH_PRICE_ENV = "QB_POTD_FRESH_PRICE"


def fresh_price_only() -> bool:
    """Is the switch above on, here or in the environment?"""
    import os
    said = os.environ.get(FRESH_PRICE_ENV, "").strip().lower()
    return said in ("on", "1", "true", "yes") or (FRESH_PRICE_ONLY and said not in ("off", "0", "false", "no"))


def on(sport: str | None = None) -> bool:
    """Is the Likely Pick of the Day the Pick of the Day (for ``sport``, when given)? Never raises."""
    import os
    if sport is not None and str(sport or "").strip().lower() not in LEAGUES:
        return False
    said = os.environ.get(SWITCH_ENV, "").strip().lower()
    if said in ("off", "0", "false", "no"):
        return False
    if said in ("on", "1", "true", "yes"):
        return True
    try:
        return bool(OWNER_SWITCH) or adopted()
    except Exception:                                          # noqa: BLE001
        return False


def _get(r, key):
    try:
        return r[key]
    except (KeyError, IndexError, TypeError):
        return None


def sample(sconn) -> list:
    """The first READ_AT settled Likely picks, every league pooled, in the order their games were played (then the
    order they were written)."""
    from .ledger import day_expr
    from .shadowbook import POTD_CATEGORY
    return sconn.execute(
        f"SELECT *, {day_expr()} AS dday FROM bets WHERE category=? AND status IN ('won','lost','push') "
        f"ORDER BY dday, ts, id LIMIT ?", (POTD_CATEGORY, READ_AT)).fetchall()


def same_days(mconn, rows) -> list:
    """The Pick of the Day's settled rows on the league-days of ``rows``."""
    from .ledger import day_expr
    days = sorted({(str(_get(r, "sport") or "").lower(), str(_get(r, "dday") or "")) for r in rows
                   if _get(r, "dday")})
    out = []
    for sport in sorted({s for s, _ in days}):
        mine = [d for s, d in days if s == sport]
        marks = ",".join("?" * len(mine))
        out += mconn.execute(
            f"SELECT *, {day_expr()} AS dday FROM bets WHERE category='potd' AND lower(sport)=? "
            f"AND status IN ('won','lost','push') AND {day_expr()} IN ({marks})", (sport, *mine)).fetchall()
    return out


def units_gap(rows, potd) -> tuple:
    """(the Likely picks' units less the Pick of the Day's on the same league-days, 1.96 standard errors of that
    difference), paired by league-day: a day the Pick of the Day named nothing counts it 0."""
    by: dict = {}
    for r in rows:
        k = (str(_get(r, "sport") or "").lower(), str(_get(r, "dday") or ""))
        by.setdefault(k, [0.0, 0.0])[0] += float(_get(r, "pnl_units") or 0.0)
    for r in potd:
        k = (str(_get(r, "sport") or "").lower(), str(_get(r, "dday") or ""))
        if k in by:
            by[k][1] += float(_get(r, "pnl_units") or 0.0)
    d = [a - b for a, b in by.values()]
    n = len(d)
    if not n:
        return 0.0, 0.0
    mean = sum(d) / n
    var = sum((x - mean) ** 2 for x in d) / (n - 1) if n > 1 else 0.0
    return sum(d), Z95 * math.sqrt(var * n)


def read(sconn, mconn) -> dict:
    """The test on the rows there are now: ``{"state", "words", "n", ...}``, the numbers beside the words."""
    from .scoreboard import summarize
    rows = sample(sconn)
    n = len(rows)
    if n < READ_AT:
        return {"state": WAITING, "n": n, "words": f"waiting: {n} of {READ_AT} settled Likely picks"}
    s = summarize(rows)
    potd = same_days(mconn, rows) if mconn is not None else []
    p = summarize(potd)
    gap, gap_ci = units_gap(rows, potd)
    wap, wap_ci = s.get("wap_be"), s.get("wap_be_ci") or 0.0
    ok_wap = wap is not None and wap > 0.0
    ok_units = s["units"] >= p["units"]
    state = PASS if ok_wap and ok_units else FAIL
    words = (f"{'passed' if state == PASS else 'failed'} on the first {READ_AT} settled Likely picks: "
             f"wins above the price {_pts(wap)} +/- {_pts(wap_ci, sign=False)} "
             f"({'above' if ok_wap else 'not above'} zero); units {s['units']:+.2f} against the Pick of the Day's "
             f"{p['units']:+.2f} on the same league-days ({'no fewer' if ok_units else 'fewer'}), "
             f"difference {gap:+.2f} +/- {gap_ci:.2f}")
    return {"state": state, "n": n, "words": words, "wap_be": wap, "wap_be_ci": wap_ci, "units": s["units"],
            "potd_units": p["units"], "units_gap": round(gap, 2), "units_gap_ci": round(gap_ci, 2),
            "hit": s.get("hit"), "breakeven": s.get("breakeven"), "potd_n": p["n"]}


def _pts(x, sign=True) -> str:
    if x is None:
        return "n/a"
    v = float(x) * 100.0
    return f"{v:+.1f} points" if sign else f"{abs(v):.1f}"


def refresh(sconn, mconn, today: str | None = None) -> dict:
    """The test read on the rows there are now and kept: ``{"state", "words", "at"}`` (and ``"read_on"`` once it has
    been decided). A decided verdict, pass or fail, is returned as kept and never read again. With the owner's switch
    on, the read is returned as description and nothing is kept."""
    import datetime as _dt
    kept = load()
    if kept.get("state") in (PASS, FAIL):
        return kept
    got = read(sconn, mconn)
    at = today or _dt.date.today().isoformat()
    if OWNER_SWITCH:
        return {**got, "state": OWNER, "words": "on by the owner's switch; the test reads as description: "
                + got["words"], "at": at}
    v = {"state": got["state"], "words": got["words"], "at": at}
    if got["state"] in (PASS, FAIL):
        v["read_on"] = at
    save(v)
    return v


def refresh_files(today: str | None = None) -> dict:
    """`refresh` on the shadow file and the journal, both opened read-only: what the settle chore calls once the
    shadow book has graded (launch._run_autosettle), so the test reads on the grades just written. Never raises; {}
    when either file is not there yet."""
    import os
    import sqlite3
    from . import ledger, shadowbook
    try:
        spath, mpath = str(shadowbook.path()), str(ledger.DEFAULT_DB)
        if not (os.path.exists(spath) and os.path.exists(mpath)):
            return {}
        sconn = sqlite3.connect(f"file:{spath}?mode=ro", uri=True)
        mconn = sqlite3.connect(f"file:{mpath}?mode=ro", uri=True)
        sconn.row_factory = mconn.row_factory = sqlite3.Row
        try:
            return refresh(sconn, mconn, today)
        finally:
            sconn.close()
            mconn.close()
    except Exception as exc:                                   # noqa: BLE001
        return {"state": "error", "words": f"{type(exc).__name__}: {exc}"}


def report(sconn, mconn) -> list:
    """`homecheck.py shadow`'s lines for the switch: whether it is on, the kept verdict and the test read now."""
    kept = load()
    now = read(sconn, mconn) if sconn is not None else {"words": "no shadow file yet"}
    return ["", f"THE LIKELY PICK OF THE DAY AS THE PICK OF THE DAY (engine/likelypotd; S1's test at {READ_AT} settled)",
            f"  on: {'yes, by the owner' if OWNER_SWITCH else 'yes, its test passed' if adopted() else 'no'}"
            f" (leagues: {', '.join(LEAGUES)})",
            f"  kept verdict: {kept.get('state') or 'none yet'}{' (' + kept['words'] + ')' if kept.get('words') else ''}",
            f"  read now: {now.get('words')}"]
