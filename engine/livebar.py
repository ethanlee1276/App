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

H24'S SECOND REGISTRATION, ONE SIDE OF A FAMILY OF MARKETS (14 December 2026, `SIDED`): the NBA's points,
points-rebounds-assists, points-rebounds and points-assists UNDERS, the four read as ONE test on the same rows and
bars, the side read from the gap log's own column. A pass admits that side alone (`admitted_sides`, which
likely.from_prop asks of the main line and of every rung); the other side stays under the bar.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import math
import os

#: The registered markets and the first game day each one's test reads (Eastern, the gap log's ``date``).
REGISTERED = {("cbb", "pts"): "2026-12-10"}
#: THE NBA'S NEW MARKETS, ON TRIAL FROM THEIR FIRST NIGHT (registered 14 December 2026, read from 15 December on).
#: The owner: "Add new markets like I've told u before ... Just make sure we are still selecting winning bets. The
#: whole point of our game reports is to give our winning bets and parlays". Field goals made, free throws made and
#: steals + blocks (engine/hoops.TRIAL): bought on a game's pull inside its last six hours (oddsapi.LATE_HOURS),
#: priced by the board, and held off every pick, report and parlay (`on_trial`); the board's gap log journals each
#: one, unranked, at FanDuel's or DraftKings' price. Each market is its own test on the rows and bar above, three
#: questions where H24's points asked one: a market that only hits at its prices passes about one time in forty, so
#: about one time in fourteen one of the three would. A pass admits that market everywhere a market goes from the next
#: build, once every table downstream knows it (`WIRED`); a fail keeps it off for good, and its pull stops buying it
#: (`failed`). Nothing was in view when these were registered: the board has never priced them.
TRIAL_SINCE = "2026-12-15"
TRIAL = frozenset({("nba", "fgm"), ("nba", "ftm"), ("nba", "stl_blk")})
REGISTERED.update({k: TRIAL_SINCE for k in sorted(TRIAL)})
#: THE MARKETS ON TRIAL THAT EVERY TABLE DOWNSTREAM KNOWS: the parlay builder's families, tiers and clash rules (a
#: steals + blocks under beside a steals under is one bet twice), the over/under page's parts, the live tracker and
#: the slip reader. A pass admits only a market named here; one that passes before it is wired waits, said so on the
#: read (`report`), rather than reach a ticket whose rules have never heard of it. All three since 14 December 2026,
#: the night they were registered (tests/test_the_nba_trial_markets_are_wired_before_they_are_admitted.py): the
#: parlay families, tiers and refused pairs (engine/parlays), Most Likely's shelves (engine/boards), the over/under
#: page's parts (engine/overunder), the live tracker (engine/livepicks, proplive, sliplive), the slip reader and
#: grader (engine/slipread, slipgrade), the report's words (engine/reportgrade) and the looser-gates book (ledger).
WIRED: frozenset = TRIAL
#: ONE SIDE OF A FAMILY OF MARKETS, READ AS ONE TEST: the key its verdict is kept under, its league, its markets, the
#: side (the gap log's ``side``) and the first game day it reads.
#:
#: THE NBA'S POINTS UNDERS, REGISTERED 14 DECEMBER 2026 FOR 15 DECEMBER ON. The owner: "it just seems like every game
#: report and all parlays and all picks is either just rebounds or assists or steals so we need too figure out why we
#: are not offering other picks". The NBA board of 14 December offered Most Likely 881 priced props and refused 416 of
#: them for the rank alone: every points, points-rebounds-assists, points-rebounds and points-assists prop (116, 103,
#: 103 and 94), before their ladders were priced (115 of the points props and all 103 PRA props carried one). A
#: report's picks are its tickets' legs (since 3 December), and a leg is no likelier than the book's own price says
#: (gameparlays.book_capped), so the four reach a ticket only where a main line itself clears the leg floor, which a
#: line hung at the player's median almost never does. What was in view when this was registered, none of it the
#: test's rows: the looser-gates book (the near misses, at the books' prices, as the public record read on 14 December)
#: had the four's overs losing, 175-180, 103-96, 116-122 and 93-100 (-4.5%, -0.0%, -7.2% and -7.9%), and their unders
#: winning, 20-9, 27-17, 25-16 and 20-10 (92-52 together; +28.8%, +17.8%, +15.7% and +26.5%). So the side the record
#: leans on is the one read, and the four as ONE test: one question, so no tax for asking four, and four markets'
#: rows reach READ_AT sooner than one's. A family that only hits at its prices passes about one time in forty. The
#: overs stay under the bar. A pass admits the four's unders, main line or rung, to the Most Likely board, and from
#: there to the tickets and reports where a leg clears its floor; engine/recordcheck reads them every night after.
SIDED = {"nba:points_unders": {"sport": "nba", "markets": ("pts", "pra", "pts_reb", "pts_ast"), "side": "UNDER",
                               "since": "2026-12-15"}}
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


def rows(sconn, sport: str, market, since: str, side: str | None = None) -> list:
    """The test's rows from the shadow book: ``[{"date", "odds", "ours", "won"}]`` (see the module's docstring).
    ``market`` is one market, or several read as one (`SIDED`); ``side`` ("UNDER"), when given, keeps its rows alone."""
    from . import likely
    markets = (market,) if isinstance(market, str) else tuple(market)
    out = []
    for r in sconn.execute(
            "SELECT date, odds, hit_prob, status, side FROM bets WHERE category='gap' AND sport=? AND market IN ("
            + ",".join("?" * len(markets)) + ") AND status IN ('won','lost') AND date >= ? "
            "AND LOWER(COALESCE(evidence, '')) LIKE ?",
            (sport, *markets, since, UNRANKED + "%")):
        date, odds, ours, status = (r[0], r[1], r[2], r[3])
        if side and str(r[4] or "").upper() != str(side).upper():
            continue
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


def verdict(rs: list, read_at: int = READ_AT, joins: str = "the market joins") -> tuple:
    """``(state, words)``: "waiting" under ``read_at`` decided rows, then "pass" or "fail"."""
    s = summarize(rs)
    if s["n"] < read_at:
        return "waiting", f"waiting: {s['n']} of {read_at} decided rows"
    said = (f"{s['wins']} of {s['n']} won ({_pct(s['hit'])}) against {_pct(s['be'])} to break even at their prices, "
            f"{100.0 * s['margin']:+.1f} ±{100.0 * s['ci']:.1f} points (we said {_pct(s['said'])})")
    if s["margin"] - s["ci"] > 0:
        return "pass", f"passes: {said}; {joins} the Most Likely board from the next build"
    return "fail", f"fails: {said}; the bar stands"


def _joins(spec: dict) -> str:
    """A sided test's words for what a pass admits: "the pts, pra, pts_reb and pts_ast unders join"."""
    ms = list(spec["markets"])
    named = ms[0] if len(ms) == 1 else ", ".join(ms[:-1]) + " and " + ms[-1]
    return f"the {named} {str(spec['side']).lower()}s join"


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


def _kept() -> dict:
    """The kept verdicts, read again only when the file changes; {} before there is one."""
    from . import modelstate
    try:
        st = os.stat(modelstate.path(STORE))
    except OSError:
        return {}
    m = (st.st_mtime_ns, st.st_size)
    if _CACHE["mtime"] != m:
        _CACHE.update(mtime=m, doc=load())
    return _CACHE["doc"]


def admitted(sport: str, market: str) -> bool:
    """True when the market's kept verdict is a pass (and the switch is on). Asked only of a registered market the
    rank bar refuses, so a build reads the file a handful of times; read again only when it changes."""
    if (str(sport or "").lower(), str(market or "").lower()) not in REGISTERED or not on():
        return False
    return (_kept().get(key(sport, market)) or {}).get("state") == "pass"


def on_trial(sport: str, market: str) -> bool:
    """True for a market on trial (`TRIAL`) whose test has not passed: the build keeps its priced rows off the board's
    rows (every pick, report, parlay and Most Likely row reads those) and hands them to the shadow book's gap log
    alone, and the Edge board's gate refuses it. With the switch off nothing is admitted, so every one stays on trial;
    and a pass admits only a market every table downstream knows (`WIRED`)."""
    k = (str(sport or "").lower(), str(market or "").lower())
    return k in TRIAL and not (k in WIRED and admitted(*k))


def failed(sport: str, market: str) -> bool:
    """True when a registered market's kept verdict is a fail: for a market on trial, the odds pull stops buying it."""
    if (str(sport or "").lower(), str(market or "").lower()) not in REGISTERED:
        return False
    return (_kept().get(key(sport, market)) or {}).get("state") == "fail"


def admitted_sides(sport: str, market: str) -> frozenset:
    """The sides of a market that a `SIDED` test has admitted ({"UNDER"}): empty while none has passed, for a market
    no sided test reads, and with the switch off. Asked, as `admitted` is, of a market the rank bar refuses."""
    s, m = str(sport or "").lower(), str(market or "").lower()
    keys = [k for k, spec in SIDED.items() if spec["sport"] == s and m in spec["markets"]]
    if not keys or not on():
        return frozenset()
    kept = _kept()
    return frozenset(str(SIDED[k]["side"]).upper() for k in keys if (kept.get(k) or {}).get("state") == "pass")


def _tests() -> list:
    """Every test this file reads: ``(key, sport, markets, side, since, joins)``, the registered markets' first."""
    out = [(key(sport, market), sport, (market,), None, since, "the market joins")
           for (sport, market), since in REGISTERED.items()]
    out += [(k, spec["sport"], tuple(spec["markets"]), spec["side"], spec["since"], _joins(spec))
            for k, spec in SIDED.items()]
    return out


def refresh(sconn, today: str | None = None) -> dict:
    """Every registered test read on the shadow book now and kept; a decided verdict, pass or fail, is kept as it is
    and never read again. Returns the kept verdicts."""
    kept = load()
    at = today or _dt.date.today().isoformat()
    for k, sport, markets, side, since, joins in _tests():
        if (kept.get(k) or {}).get("state") in ("pass", "fail"):
            continue
        state, words = verdict(rows(sconn, sport, markets, since, side=side), joins=joins)
        v = {"state": state, "words": words, "at": at}
        if state in ("pass", "fail"):
            v["read_on"] = at
        kept[k] = v
    save(kept)
    return kept


def report(sconn=None) -> list:
    """The read's lines (homecheck.py livebar): each registered test's kept verdict and its rows now."""
    out = []
    kept = load()
    for k, sport, markets, side, since, _w in _tests():
        v = kept.get(k) or {}
        what = " + ".join(markets) + (f" {str(side).lower()}s, read as one" if side else "")
        line = f"H24 {sport} {what} (rows from {since}): {v.get('state') or 'not read yet'}"
        if v.get("words"):
            line += f" — {v['words']}"
        if v.get("state") == "pass" and side is None and (sport, markets[0]) in TRIAL \
                and (sport, markets[0]) not in WIRED:
            line += " — held: not yet wired into the parlays, the over/under page and the live tracker (livebar.WIRED)"
        out.append(line)
        if sconn is not None:
            s = summarize(rows(sconn, sport, markets, since, side=side))
            if s["n"]:
                out.append(f"  now: {s['wins']} of {s['n']} won ({_pct(s['hit'])}), {_pct(s['be'])} to break even, "
                           f"{100.0 * s['margin']:+.1f} ±{100.0 * s['ci']:.1f} points, we said {_pct(s['said'])}")
            else:
                out.append("  now: no decided rows yet")
    return out
