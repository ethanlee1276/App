"""WHICH PICKS CARRY A STAKE — one rule, read by the record and by every new bet.

Ethan, 2026-10-31: "I feel like we're winning a lot of bets, but not winning
money. And we're still down ROI. We're still down units ... We need to find
what bets and what unit bets ... works best for our ROI to be positive and
our units to be positive, and then we need to implement that, and then also
update our current record on the site and the current ROI and units on the
site with the respected units and ROI ... we're going to use for our new
bets."

WHAT THE RECORD SAYS (tools/stake_study.py reruns every number from the
public receipts, /api/record/receipts.csv; docs/STAKES.md has the tables).
Every graded pick of the headline record, 2026-08-06 to 2026-10-31:

  * THE MOST LIKELY HALF WINS BETS AND LOSES MONEY. 4,582-2,953 (60.8%) and
    −17.4 units (−1.4%), because it paid −162 on average, where 61.8% only
    breaks even. Its chances are honest — it said 61.8% and hit 60.8% — but
    they do not beat the price: at flat stakes the picks we called 5-10%
    better than the price made −3.8%, the ones we called worse −2.0%. A
    board chosen for how LIKELY a pick is pays the juice on every pick.
  * THE EDGE HALF MAKES MONEY ON ITS LADDER. 691-723 and +13.9 units
    (+1.85%) at the price ladder's stakes; flat 1u on the same picks makes
    +0.15%, because the ladder puts less on the long prices that lost. The
    NFL's Edge picks made +16.1u (+5.1%) and were positive in both halves of
    the sample.
  * NOTHING ADAPTIVE HELD UP. Walked forward one day at a time — each day's
    rule read only from the days before it — staking the segments that had
    been winning, sizing up the leagues with the best record, or dropping
    the markets that had been losing all did WORSE than flat stakes (−1.5% to
    −5.0% against −2.3%): the winners of one fortnight were not the winners
    of the next. What held up is structural, so the rule below is structural.

THE RULE (v4, from 2026-10-31), per league:

  * EDGE PICKS ARE STAKED on the price ladder (engine/staking: −110 is 1u,
    −200 1.25u, +200 0.64u, never under 0.35u). A league's Edge book stops
    being staked when it is clearly losing — EDGE_STOP: 100 graded at
    z ≤ −2.0, the bar `ledger.LIVE_STOP_*` already held the staked Most
    Likely board to — and is staked again once it climbs back above z −1.0.
  * NOTHING LONGER THAN +130 CARRIES A STAKE (EDGE_MAX_ODDS). The record's
    Edge picks at +131 or longer hit 37.6% where we said 42.9% and the price
    itself said 41.1% (293 picks: MLB, the NBA and the NFL, every one of
    them losing; −9.6 units on 105 staked), and the longer the price the
    wider the miss (+201 and up hit 17.6% against the price's 23.3%). It is
    the favourite-longshot bias, the oldest finding in betting markets: long
    prices pay less than their odds say, and a model's long-shot chances run
    high with them. The picks at +100 to +130 made +23.8 units. A pick past
    the cap still posts, is graded and is tracked on paper; it carries no
    units and is left out of its league's evidence, which judges the picks
    the rule would stake.
  * MOST LIKELY PICKS ARE TRACKED, NOT STAKED: every pick still posts, is
    graded and counts toward the board's hit rate. A league's Most Likely
    book is staked once it proves it beats the price — LIKELY_GO: 200 graded
    at z ≥ +2.0, the bar the stale-line book had to clear before it risked a
    penny — and goes back to paper at z ≤ 0.

TWO MARKETS ON THE BENCH (MKTBENCH1, 2026-11-18). Ethan, asked whether the two
Edge markets that had lost all season should keep their stakes — the NFL's
quarterback completions, 44-53 and −11.9 units, and the NBA's points, 63-71
and −10.2 units — or be benched: "bench and learn". The walk-forward study
above found that dropping losing markets as a RULE did worse, so the rule
does not do it by itself; these two are benched by name (MARKET_BENCH), from
the day he said so. A benched market's Edge picks still post, are journaled
on paper and graded, so the record keeps learning on them, and they carry no
stake and are left out of their league's evidence (as a pick past the price
cap is). Its own record from the day of the bench is kept apart, and the
market is staked again by itself once MARKET_RELEASE_N of its picks graded
since then have made money at flat stakes. The board says "Tracked · no
stake" on each (`stamp_tracked`).

THE SIDE BOTH LISTS TOOK (step AJG, from 2026-11-30): an NFL or NBA Edge pick on
the player, market and side one of that day's Most Likely picks also took is
benched the same way (SHARED_BENCH has the record behind it), and lifts itself
the same way.

THE SIDE A PICK TAKES (step AJI, for games from 2026-12-01): an NFL, NBA or
college Edge player prop is staked at its ladder size times 1.25 for an under
and 0.75 for an over (SIDE_TILT has the record behind it); game lines are not
touched.

AN ALTERNATE LINE IN THE NBA (step AJJ, for games from 2026-12-01): an NBA Most
Likely pick on an alternate line rides on paper; the main line is where that
book has paid (ALT_PAPER).

THE RECORD AT THESE STAKES is `staked_reports`: every graded pick of the
headline record, at the stake it carried if this rule had it staked on the
day it was made, and at nothing if not — each day's decision read only from
the days before it, so nothing in it knows what happened next. It is the
record the site leads with from 2026-10-31. The picks themselves are the
same picks, made in public at the time; only which of them carried units is
decided by today's rule, and the record as placed (every pick at the stake
it carried, Most Likely included) stays beside it on the page.

Standard library only.
"""
from __future__ import annotations

import datetime as _dt
import math
import re

#: The rule's name and the day it took over the record.
VERSION = "v4"
SINCE = "2026-10-31"
LABEL = "Staked picks — Edge on the price ladder, Most Likely tracked"

EDGE_CATS = ("main", "paper")
LIKELY_CATS = ("likely", "likely_live", "board")

#: A league's Edge book stops at `z` once it has `n` graded, and comes back
#: above `back`.
EDGE_STOP = {"n": 100, "z": -2.0, "back": -1.0}
#: A league's Most Likely book is staked once it has `n` graded at `z`, and
#: goes back to paper at `off`.
LIKELY_GO = {"n": 200, "z": 2.0, "off": 0.0}
#: The longest price an Edge pick is staked at (American odds). Longer is
#: tracked on paper — the module docstring has the record behind it.
EDGE_MAX_ODDS = 130

#: THE MARKETS ON THE BENCH (MKTBENCH1; Ethan, 2026-11-18: "bench and learn").
#: Each league's Edge picks in the market carry no stake from ``since``, and
#: are tracked on paper; ``words`` is the market as the page says it.
MARKET_BENCH = ({"sport": "nfl", "market": "pass_cmp", "since": "2026-11-18", "words": "quarterback completions",
                 "was": "44-53, -11.9 units"},
                {"sport": "nba", "market": "pts", "since": "2026-11-18", "words": "points",
                 "was": "63-71, -10.2 units"},
                # Ethan's answer to decision 16 (21 November): "bench them". The NFL's quarterback
                # pass attempts: its Edge picks 21-26, -4.0 units; its Most Likely overs hit 45 of 85
                # at prices that needed 64%, its legs 20 of 41 (gameparlays.QB_VOLUME_LEGS, step AAQ).
                {"sport": "nfl", "market": "pass_att", "since": "2026-11-21", "words": "quarterback pass attempts",
                 "was": "21-26, -4.0 units"},
                # Under decision 19 ("do whatever you think. All I want is picks that win the most on there", 24
                # November), the rule Ethan set for its two sister markets: the NFL's carries. Its Edge picks 40-46,
                # -6.7 units (11% lost on the stake); over 544 same-day picks in every book it said 58.8% and hit
                # 50.2% (engine/losspatterns, p = 0.00003), its overs said 57.6% and hit 47.2%; and the line moved
                # against it on 76% of its Edge picks before the start. Benched 25 November, Wednesday night's Packers at the Rams first.
                {"sport": "nfl", "market": "rush_att", "since": "2026-11-25", "words": "carries",
                 "was": "40-46, -6.7 units"})
#: A benched market is staked again once this many of its picks graded since
#: the bench have made money at flat stakes.
MARKET_RELEASE_N = 60

#: THE SIDE BOTH LISTS TOOK (step AJG, 29 November 2026; under decision 19, "do whatever you think. All I want is
#: picks that win the most on there"). An Edge pick on the player, market and side one of that day's Most Likely picks
#: also took carries no stake: our number leaned so far the same way that the side made both lists, and in the record
#: those Edge picks had no edge. The NFL's, at the stakes this rule gives (no benched market, nothing past +130): 48-55
#: (47% where the prices said 53%), -6.6 units, where its other Edge picks went 192-132, +40.5 units — both halves of
#: the season the same way. The NBA's: 47-49, +0.1 units, where the rest went 120-104, +27.7. College's (22-17, +2.7)
#: and baseball's (8-5) were too few to call and keep their stakes. Like a benched market: still posted, journaled on
#: paper and graded; its own record since kept apart, and staked again once MARKET_RELEASE_N graded since make money
#: at flat stakes. Off without a deploy: ``sudo ./deploy/setenv.sh QB_SHARED_BENCH off``.
SHARED_BENCH = {"sports": ("nfl", "nba"), "since": "2026-11-30", "words": "Edge picks on a side Most Likely also took",
                "was": {"nfl": "48-55, -6.6 units, where its other Edge picks went 192-132, +40.5",
                        "nba": "47-49, +0.1 units, where its other Edge picks went 120-104, +27.7"}}
#: The books a shared side is read from: the Most Likely list itself (not the one board's tiers).
SHARED_CATS = ("likely", "likely_live")
SHARED_ENV = "QB_SHARED_BENCH"


def shared_on() -> bool:
    """The shared-side bench is on unless QB_SHARED_BENCH says off."""
    import os
    return os.environ.get(SHARED_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def pick_key(row) -> tuple | None:
    """``(player, market, side)`` folded, the side a pick took; None without a player or a market."""
    if not isinstance(row, dict):
        return None
    player = " ".join(str(row.get("player") or "").lower().split())
    market = str(row.get("market") or "").strip().lower()
    if not player or not market:
        return None
    return (player, market, str(row.get("side") or "OVER").strip().upper())


def likely_sides(rows) -> set:
    """The sides a list of Most Likely rows took (`pick_key`)."""
    return {k for k in (pick_key(r) for r in rows or []) if k is not None}


def _shared(half, row: dict, day: str, likely: set, shares: dict) -> dict | None:
    """The shared-side bench in force for this Edge row on ``day`` (`replay`'s ``shares``), or None: an Edge pick in
    a league SHARED_BENCH names, on or after its day and no later than the night it was lifted, on a side one of that
    day's Most Likely picks in the same league took (``likely`` holds ``(sport,) + pick_key``)."""
    if half != "edge" or not shared_on():
        return None
    sp = str(row.get("sport") or "").lower()
    b = shares.get(sp)
    if b is None or day < b["since"] or (b["released"] and day > b["released"]):
        return None
    k = pick_key(row)
    return b if k is not None and (sp,) + k in likely else None


def _paper_likely(half, row: dict, day: str) -> bool:
    """A Most Likely row the journal put on paper (category "likely", not "likely_live") in a league whose book is
    staked, from ALT_PAPER's day (step AJJ): the journal decided it carries no stake, so the staked record agrees.
    Before the day the record reads as it always has."""
    if half != "likely" or str(row.get("category") or "") != "likely":
        return False
    return str(row.get("sport") or "").lower() in ALT_PAPER["sports"] and day >= ALT_PAPER["since"]


def shared_benched(sport, _plan: dict | None = None, today=None) -> dict | None:
    """Is this league's shared-side bench in force now (SHARED_BENCH)? The bench, or None. The stored plan says
    when it has been lifted; before it says anything, a bench whose day has come is in force."""
    sp = str(sport or "").lower()
    if sp not in SHARED_BENCH["sports"] or not shared_on():
        return None
    day = today if isinstance(today, str) else (today or _dt.date.today()).isoformat()
    if day < SHARED_BENCH["since"]:
        return None
    got = ((_plan or {}).get(sp) or {}).get("shared_bench") or {}
    return None if got.get("released") else SHARED_BENCH



#: THE SIDE A PICK TAKES SIZES ITS STAKE (step AJI, 29 November 2026; the stake rule's own brief, Ethan on 31
#: October: "find what bets and what unit bets ... works best for our ROI ... and then we need to implement that").
#: Books shade their overs, because the public bets overs, so at the same price and the same edge from our number an
#: under is the better bet. On the Edge picks this rule stakes (no benched market, no shared side, nothing past
#: +130) the NFL's overs made +11.7% at flat stakes and its unders +23.1%; the NBA's -1.2% and +16.5%; college's
#: -10.0% and +18.8%. Staking unders at 1.25 times the ladder and overs at 0.75 would have done better in 16 of the 18
#: half-months since August across four leagues, baseball's included (left out here: its season is over and its two
#: sides were close). For a game from 1 December, in the leagues it names, an Edge player prop's stake is the
#: ladder's times its side's factor; game lines are never touched, and nothing before the day is restated. Off
#: without a deploy: ``sudo ./deploy/setenv.sh QB_SIDE_TILT off``.
SIDE_TILT = {"sports": ("nfl", "nba", "cfb"), "since": "2026-12-01", "factor": {"UNDER": 1.25, "OVER": 0.75}}
SIDE_TILT_ENV = "QB_SIDE_TILT"
#: The rows a tilt never touches: game lines, whose sides are teams or a game's total.
SIDE_TILT_SKIP = ("moneyline", "spread", "total", "team_total", "game_total", "puck_line", "run_line")
#: The words a tilted stake carries on its card (`stake_basis`), plain and with no one's pronoun.
SIDE_TILT_WORDS = {"UNDER": "×1.25 for an under: our Edge unders have paid more than our overs this season",
                   "OVER": "×0.75 for an over: our Edge overs have paid less than our unders this season"}


def side_tilt_on() -> bool:
    """The side tilt is on unless QB_SIDE_TILT says off."""
    import os
    return os.environ.get(SIDE_TILT_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _as_day(v) -> str:
    """``YYYY-MM-DD`` from a date, a datetime or an ISO string; "" for anything else (a week key, nothing)."""
    if isinstance(v, (_dt.date, _dt.datetime)):
        return v.isoformat()[:10]
    v = str(v or "")[:10]
    return v if len(v) == 10 and v[4] == "-" and v[7] == "-" and v[:4].isdigit() else ""


def _row_day(row: dict, today=None) -> str:
    """The game's own day for a row (its ``game_date``, else a calendar ``date``), else the board's own day
    (``today``); "" when nothing says one, and a row with no day keeps the ladder's stake."""
    for k in ("game_date", "date"):
        got = _as_day(row.get(k))
        if got:
            return got
    return _as_day(today)


def side_factor(sport, row, today=None) -> float:
    """The stake multiplier SIDE_TILT gives this Edge row: its side's factor, on a player prop in a league the tilt
    names, for a game on or after its day; 1.0 for another league, a game line, an earlier game, or switched off."""
    if not isinstance(row, dict) or not side_tilt_on():
        return 1.0
    if str(sport or "").lower() not in SIDE_TILT["sports"]:
        return 1.0
    if str(row.get("market") or "").lower() in SIDE_TILT_SKIP or str(row.get("bet_type") or "").lower() in SIDE_TILT_SKIP:
        return 1.0
    day = _row_day(row, today)
    if not day or day < SIDE_TILT["since"]:
        return 1.0
    return float(SIDE_TILT["factor"].get(str(row.get("side") or "").strip().upper(), 1.0))


def tilt_stakes(payload, sport, today=None) -> int:
    """Scale each Edge player prop's stake by its side's factor (`side_factor`), ONCE: a row carries ``side_tilt``
    after, and a row that has it is left alone, so the journal and the publish can both ask, in either order, and a
    board read back from disk is never tilted twice. ``payload`` is a board (its "recommendations") or a list of
    rows; a board's own ``date`` is the day for a row that carries none. The card says why (`stake_basis`).
    Returns how many rows changed."""
    rows = payload.get("recommendations") if isinstance(payload, dict) else payload
    if today is None and isinstance(payload, dict):
        today = payload.get("date")
    n = 0
    for r in rows or []:
        if not isinstance(r, dict) or "side_tilt" in r:
            continue
        f = side_factor(sport, r, today)
        if f == 1.0:
            continue
        try:
            stake = float(r.get("stake_units") or 0)
        except (TypeError, ValueError):
            continue
        if stake <= 0:
            continue
        r["side_tilt"] = f
        r["stake_units"] = round(stake * f, 2)
        words = SIDE_TILT_WORDS.get(str(r.get("side") or "").strip().upper(), "")
        basis = str(r.get("stake_basis") or "").strip()
        r["stake_basis"] = f"{basis}, {words}" if basis else f"{r['stake_units']:g}u, {words}"
        n += 1
    return n


#: AN ALTERNATE LINE CARRIES NO STAKE ON THE NBA'S MOST LIKELY BOOK (step AJJ, 29 November 2026; decision 19, "do
#: whatever you think. All I want is picks that win the most on there"). The NBA's staked Most Likely book makes its
#: money on the book's main line: its picks at the main line made +3.4% on 505 units staked (+17.2 units) where its
#: picks at a safer alternate line made -0.1% on 407 (-0.4), the main line ahead in each of the three half-months it
#: has been staked, because an alternate ladder carries a bigger hold than the main line. Staked on the main line
#: only, the book would have made the same money (+20.7 units against +20.2) on 44% less, +4.0% against +2.2%. For
#: games from 1 December an NBA Most Likely pick on an alternate line still posts and is graded, on paper, and its
#: card says so; the list itself does not change. Off without a deploy: ``sudo ./deploy/setenv.sh QB_ALT_LINE_PAPER
#: off``.
ALT_PAPER = {"sports": ("nba",), "since": "2026-12-01"}
ALT_PAPER_ENV = "QB_ALT_LINE_PAPER"


def alt_paper_on() -> bool:
    """The alternate-line rule is on unless QB_ALT_LINE_PAPER says off."""
    import os
    return os.environ.get(ALT_PAPER_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def alt_papered(sport, row, today=None) -> bool:
    """Does ALT_PAPER keep this Most Likely row off stakes? An alternate-line pick (``rung`` "alt") in a league the
    rule names, for a game on or after its day; never a main-line pick, a game row, another league, a row with no
    day, or with QB_ALT_LINE_PAPER off."""
    if not isinstance(row, dict) or not alt_paper_on():
        return False
    if str(sport or "").lower() not in ALT_PAPER["sports"] or str(row.get("rung") or "") != "alt":
        return False
    day = _row_day(row, today)
    return bool(day) and day >= ALT_PAPER["since"]


def stamp_alt_paper(payload, sport, today=None) -> int:
    """Mark ``alt_unstaked`` on each Most Likely row ALT_PAPER keeps off stakes, so its card says so whichever ran
    first, the journal or the publish. Returns how many were marked."""
    if not isinstance(payload, dict):
        return 0
    if today is None:
        today = payload.get("date")
    n = 0
    for r in payload.get("most_likely") or []:
        if isinstance(r, dict) and not r.get("alt_unstaked") and alt_papered(sport, r, today):
            r["alt_unstaked"] = True
            n += 1
    return n

#: How many of the record's newest staked picks ride with the report, and
#: with each league's (the first screen downloads them all).
RECENT = 60
RECENT_SPORT = 30


def half_of(category) -> str | None:
    """"edge", "likely", or None for a book outside the headline."""
    c = str(category or "")
    if c in EDGE_CATS:
        return "edge"
    if c in LIKELY_CATS:
        return "likely"
    return None


def priced_out(half, odds) -> bool:
    """An Edge pick at a longer price than EDGE_MAX_ODDS: tracked, never
    staked, and left out of its league's evidence. A price that cannot be
    read is not priced out (the journal refuses those before they get here)."""
    if half != "edge":
        return False
    try:
        return int(float(odds)) > EDGE_MAX_ODDS
    except (TypeError, ValueError):
        return False


def _bench(half, row: dict, day: str, benches: dict) -> dict | None:
    """The market bench in force for this row on ``day`` (`replay`'s
    ``benches``), or None: an Edge pick in a benched market, on or after the
    bench began and no later than the night it was lifted."""
    if half != "edge":
        return None
    b = benches.get((str(row.get("sport") or "").lower(), str(row.get("market") or "").lower()))
    if b is None or day < b["since"] or (b["released"] and day > b["released"]):
        return None
    return b


def market_benched(sport, market, _plan: dict | None = None, today=None) -> dict | None:
    """Is this league's market on the bench now (MARKET_BENCH)? Its bench, or
    None. The stored plan (`plan_from`) says when a bench has been lifted;
    before it says anything, a bench whose day has come is in force."""
    sp, mk = str(sport or "").lower(), str(market or "").lower()
    b = next((x for x in MARKET_BENCH if x["sport"] == sp and x["market"] == mk), None)
    if b is None:
        return None
    day = today if isinstance(today, str) else (today or _dt.date.today()).isoformat()
    if day < b["since"]:
        return None
    got = ((((_plan or {}).get(sp) or {}).get("benched_markets")) or {}).get(mk) or {}
    return None if got.get("released") else b


def stamp_tracked(payload: dict, sport, _plan: dict | None = None, today=None) -> int:
    """Mark ``tracked`` on each Edge pick of a board that carries no stake —
    past the price cap (EDGE_MAX_ODDS), in a benched market, or on a side the
    board's own Most Likely list also took (SHARED_BENCH) — so its card says
    "Tracked · no stake" instead of a stake nobody places. Returns how many
    were marked."""
    if not isinstance(payload, dict):
        return 0
    if _plan is None:
        try:
            from . import ledger as L
            _plan = L.stake_plan()
        except Exception:                                    # noqa: BLE001
            _plan = {}
    likely = likely_sides(payload.get("most_likely"))
    shared = shared_benched(sport, _plan, today) if likely else None
    n = 0
    for key in ("recommendations", "game_bets"):
        for r in payload.get(key) or []:
            if not isinstance(r, dict):
                continue
            if priced_out("edge", r.get("odds")) or (
                    key == "recommendations" and market_benched(sport, r.get("market"), _plan, today)) or (
                    key == "recommendations" and shared and pick_key(r) in likely):
                r["tracked"] = True
                n += 1
    return n


def sort_day(day) -> str:
    """A day that sorts: an NFL week label ("2026-W08") becomes that week's
    Sunday. Week 1's Thursday is the first Thursday after Labor Day."""
    d = str(day or "")
    m = re.fullmatch(r"(\d{4})-W(\d{1,2})", d)
    if not m:
        return d[:10]
    y, w = int(m.group(1)), int(m.group(2))
    sept1 = _dt.date(y, 9, 1)
    labor = sept1 + _dt.timedelta(days=(0 - sept1.weekday()) % 7)
    return (labor + _dt.timedelta(days=6 + 7 * (w - 1))).isoformat()


def _decimal(odds) -> float:
    o = int(odds)
    return 1.0 + (o / 100.0 if o > 0 else 100.0 / abs(o))


def flat_return(odds, status) -> float | None:
    """One unit's profit: won, lost, push (0), or None for anything else."""
    s = str(status or "")
    if s == "push":
        return 0.0
    try:
        d = _decimal(odds)
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    if s == "won":
        return d - 1.0
    if s == "lost":
        return -1.0
    return None


class Book:
    """One league's half of the record, at flat stakes: the evidence the rule
    reads. Pushes are not decisions and are not counted."""
    __slots__ = ("n", "s", "ss")

    def __init__(self):
        self.n, self.s, self.ss = 0, 0.0, 0.0

    def add(self, x: float) -> None:
        self.n += 1
        self.s += x
        self.ss += x * x

    def roi(self) -> float:
        return self.s / self.n if self.n else 0.0

    def z(self) -> float:
        if self.n < 2:
            return 0.0
        m = self.s / self.n
        var = (self.ss - self.n * m * m) / (self.n - 1)
        return m / math.sqrt(var / self.n) if var > 0 else 0.0


def decide(half: str, staked: bool | None, book: Book) -> bool:
    """Is this half of this league staked on the next day, given yesterday's
    answer (None before the first) and its record so far?"""
    if half == "edge":
        on = True if staked is None else staked
        if book.n >= EDGE_STOP["n"]:
            z = book.z()
            if on and z <= EDGE_STOP["z"]:
                return False
            if not on and z > EDGE_STOP["back"]:
                return True
        return on
    on = False if staked is None else staked
    if book.n >= LIKELY_GO["n"]:
        z = book.z()
        if not on and z >= LIKELY_GO["z"]:
            return True
        if on and z <= LIKELY_GO["off"]:
            return False
    return on


def why(half: str, staked: bool, book: Book) -> str:
    """The reader's sentence for one league's half, as it stands."""
    rec = (f"{book.n} graded, {book.roi():+.1%} at flat stakes (z {book.z():+.2f})"
           if book.n else "nothing graded yet")
    if half == "edge":
        if staked:
            return f"staked on the price ladder, nothing longer than +{EDGE_MAX_ODDS} — {rec}"
        return (f"tracked, not staked — clearly losing ({rec}); staked again above "
                f"z {EDGE_STOP['back']:+.1f}")
    if staked:
        return f"staked — it has beaten the price: {rec}"
    need = (f"{LIKELY_GO['n'] - book.n} more graded" if book.n < LIKELY_GO["n"]
            else f"z {LIKELY_GO['z']:+.1f}")
    return (f"tracked for its hit rate, not staked — {rec}; staked once it beats the "
            f"price ({need})")


def replay(rows: list) -> tuple[list, dict]:
    """Walk the record forward a day at a time.

    ``rows`` are dicts with ``day``, ``sport``, ``category``, ``odds`` and
    ``status``, in any order. Returns ``(flags, state)``: ``flags[i]`` is
    whether rows[i] carried a stake on its day — its half of its league
    staked, decided from the days before it only, and its price inside
    EDGE_MAX_ODDS; ``state`` is {(half, sport): {"staked", "book"}} after the
    last day — what the rule says for the next pick. A pick past the price
    cap is in neither a league's evidence nor its stakes; nor is one in a
    benched market (MARKET_BENCH), whose own record since the bench is kept
    apart and lifts it (MARKET_RELEASE_N graded, making money at flat stakes)
    from the next day. The benches ride in ``state`` under ("bench", sport)
    keys, {market: {"since", "released", "book"}}."""
    order = sorted(range(len(rows)), key=lambda i: (sort_day(rows[i].get("day")),))
    flags = [False] * len(rows)
    staked: dict = {}
    books: dict = {}
    shares = {sp: {"since": SHARED_BENCH["since"], "released": None, "book": Book()} for sp in SHARED_BENCH["sports"]}
    benches = {(b["sport"], b["market"]): {"since": b["since"], "released": None, "book": Book()}
               for b in MARKET_BENCH}
    i = 0
    while i < len(order):
        d = sort_day(rows[order[i]].get("day"))
        j = i
        while j < len(order) and sort_day(rows[order[j]].get("day")) == d:
            j += 1
        day = order[i:j]
        # The sides that day's Most Likely picks took, per league (SHARED_BENCH).
        likely = {(str(rows[k].get("sport") or "").lower(),) + pk for k in day
                  if str(rows[k].get("category") or "") in SHARED_CATS for pk in (pick_key(rows[k]),) if pk}
        for k in day:
            r = rows[k]
            h = half_of(r.get("category"))
            if h is None:
                continue
            key = (h, str(r.get("sport") or "").lower())
            if key not in staked or staked[key] is None:
                staked[key] = decide(h, None, books.setdefault(key, Book()))
            flags[k] = (bool(staked[key]) and not priced_out(h, r.get("odds"))
                        and _bench(h, r, d, benches) is None and _shared(h, r, d, likely, shares) is None
                        and not _paper_likely(h, r, d))
        for k in day:
            r = rows[k]
            h = half_of(r.get("category"))
            if h is None or priced_out(h, r.get("odds")):
                continue
            x = flat_return(r.get("odds"), r.get("status"))
            if x is None or str(r.get("status")) == "push":
                continue
            b = _bench(h, r, d, benches)
            if b is not None:
                b["book"].add(x)                 # the benched market's own record, apart
                continue
            sh = _shared(h, r, d, likely, shares)
            if sh is not None:
                sh["book"].add(x)                # the shared sides' own record, apart
                continue
            books.setdefault((h, str(r.get("sport") or "").lower()), Book()).add(x)
        # The next day's answer, from everything graded up to tonight.
        for key, book in books.items():
            staked[key] = decide(key[0], staked.get(key), book)
        for b in list(benches.values()) + list(shares.values()):
            if not b["released"] and b["book"].n >= MARKET_RELEASE_N and b["book"].roi() > 0:
                b["released"] = d
        i = j
    state = {key: {"staked": bool(staked.get(key, key[0] == "edge")), "book": book}
             for key, book in books.items()}
    for sp, b in shares.items():
        state[("shared", sp)] = b
    for (sp, mk), b in benches.items():
        state.setdefault(("bench", sp), {})[mk] = b
    return flags, state


def _blank() -> dict:
    return {"settled": 0, "wins": 0, "losses": 0, "pushes": 0, "units_staked": 0.0,
            "net_units": 0.0, "_be": 0.0, "_be_n": 0, "_price": 0.0, "tracked": 0}


def _add(t: dict, r: dict, stake: float) -> None:
    status = str(r.get("status") or "")
    t["settled"] += 1
    t["wins"] += status == "won"
    t["losses"] += status == "lost"
    t["pushes"] += status == "push"
    if status != "push":
        t["units_staked"] += stake
        try:
            d = _decimal(r.get("odds"))
            t["_be"] += 1.0 / d
            t["_be_n"] += 1
            t["_price"] += float(r.get("odds"))
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    t["net_units"] += float(r.get("pnl_units") or 0.0) * (1.0 if stake else 0.0)


def _finish(t: dict) -> dict:
    out = {k: v for k, v in t.items() if not k.startswith("_")}
    dec = t["wins"] + t["losses"]
    out["units_staked"] = round(t["units_staked"], 2)
    out["net_units"] = round(t["net_units"], 2)
    out["roi"] = (t["net_units"] / t["units_staked"]) if t["units_staked"] else None
    out["win_rate"] = (t["wins"] / dec) if dec else None
    out["breakeven"] = (t["_be"] / t["_be_n"]) if t["_be_n"] else None
    out["avg_price"] = round(t["_price"] / t["_be_n"]) if t["_be_n"] else None
    return out


def report(rows: list, sport: str | None = None, recent: int = RECENT,
           replayed: tuple | None = None) -> dict:
    """The record at the rule's stakes, from settled headline rows.

    ``rows`` carry ``day``, ``sport``, ``category``, ``odds``, ``status``,
    ``stake_units`` and ``pnl_units`` (and whatever a recent row should
    show). The replay always runs over every league — each league's rule is
    its own, but the same walk serves every page — and ``sport`` narrows the
    totals. ``replayed`` is a `replay` already run over these rows."""
    flags, state = replayed if replayed is not None else replay(rows)
    tot, halves, curve, staked_rows = _blank(), {"edge": _blank(), "likely": _blank()}, {}, []
    placed = _blank()
    sp = str(sport or "").lower()
    for r, on in zip(rows, flags):
        if sp and str(r.get("sport") or "").lower() != sp:
            continue
        h = half_of(r.get("category"))
        if h is None:
            continue
        stake = float(r.get("stake_units") or 0.0) if on else 0.0
        _add(placed, r, float(r.get("stake_units") or 0.0))
        if not on:
            tot["tracked"] += 1
            halves[h]["tracked"] += 1
            continue
        _add(tot, r, stake)
        _add(halves[h], r, stake)
        d = sort_day(r.get("day"))
        c = curve.setdefault(d, {"date": d, "day_u": 0.0, "n": 0, "w": 0, "l": 0, "staked": 0.0})
        c["day_u"] += float(r.get("pnl_units") or 0.0)
        c["n"] += 1
        c["w"] += r.get("status") == "won"
        c["l"] += r.get("status") == "lost"
        if r.get("status") != "push":
            c["staked"] += stake
        staked_rows.append(r)
    cum, pts = 0.0, []
    for d in sorted(curve):
        c = curve[d]
        cum += c["day_u"]
        pts.append({**c, "day_u": round(c["day_u"], 2), "cum_u": round(cum, 2),
                    "staked": round(c["staked"], 2)})
    staked_rows.sort(key=lambda r: (sort_day(r.get("day")), r.get("id") or 0), reverse=True)
    out = _finish(tot)
    out.update({"rule": VERSION, "since": SINCE, "label": LABEL,
                "by_half": {h: _finish(t) for h, t in halves.items()},
                "as_placed": {k: v for k, v in _finish(placed).items()
                              if k in ("settled", "wins", "losses", "pushes", "units_staked",
                                       "net_units", "roi", "win_rate")}})
    return {"overall": out, "curve": pts,
            "recent": [_recent(r) for r in staked_rows[:max(0, int(recent))]],
            "plan": plan_from(state, sport)}


RECENT_KEYS = ("date", "sport", "player", "market", "side", "line", "odds", "grade",
               "status", "pnl_units", "hit_prob", "stake_units", "book", "category")


def _recent(r: dict) -> dict:
    out = {k: r.get(k) for k in RECENT_KEYS if k in r}
    out["date"] = r.get("day") or r.get("date")
    return out


def plan_from(state: dict, sport: str | None = None) -> dict:
    """{sport: {"edge": {...}, "likely": {...}}} — what the rule stakes next."""
    out: dict = {}
    sp = str(sport or "").lower()
    for (h, s), v in sorted(state.items()):
        if sp and s != sp:
            continue
        if h == "shared":
            # The shared-side bench (SHARED_BENCH): its record since, and whether it has been lifted.
            out.setdefault(s, {})["shared_bench"] = shared_words(s, v)
            continue
        if h == "bench":
            # The benched markets (MARKET_BENCH): each one's record since its
            # bench, and whether it has been lifted.
            for mk, b in sorted(v.items()):
                out.setdefault(s, {}).setdefault("benched_markets", {})[mk] = bench_words(s, mk, b)
            continue
        b = v["book"]
        out.setdefault(s, {})[h] = {"staked": v["staked"], "n": b.n,
                                    "roi": round(b.roi(), 4), "z": round(b.z(), 2),
                                    "why": why(h, v["staked"], b)}
    return out


def shared_words(sport: str, b: dict) -> dict:
    """The shared-side bench as the plan stores it and the page says it."""
    book = b.get("book") or Book()
    day = _dt.date.fromisoformat(b["since"])
    since = f"{day.day} {day.strftime('%B')}"
    rec = (f"{book.n} graded since, {book.roi():+.1%} at flat stakes" if book.n else "nothing graded since yet")
    was = (SHARED_BENCH.get("was") or {}).get(sport, "no edge")
    if b.get("released"):
        why_ = f"{sport.upper()} {SHARED_BENCH['words']}: staked again after {b['released']} — {rec}"
    else:
        why_ = (f"{sport.upper()} {SHARED_BENCH['words']}: tracked, not staked, since {since} (they went {was}) — "
                f"{rec}; staked again once {MARKET_RELEASE_N} graded since make money at flat stakes")
    return {"since": b["since"], "released": b.get("released"), "n": book.n, "roi": round(book.roi(), 4),
            "words": SHARED_BENCH["words"], "why": why_}


def bench_words(sport: str, market: str, b: dict) -> dict:
    """A benched market as the plan stores it and the page says it."""
    meta = next((x for x in MARKET_BENCH if x["sport"] == sport and x["market"] == market), {})
    book = b.get("book") or Book()
    words = meta.get("words") or market
    day = _dt.date.fromisoformat(b["since"])
    since = f"{day.day} {day.strftime('%B')}"
    rec = (f"{book.n} graded since, {book.roi():+.1%} at flat stakes" if book.n else "nothing graded since yet")
    if b.get("released"):
        why_ = f"{sport.upper()} {words}: staked again after {b['released']} — {rec}"
    else:
        why_ = (f"{sport.upper()} {words}: tracked, not staked, since {since} (it was {meta.get('was', 'losing')}) — "
                f"{rec}; staked again once {MARKET_RELEASE_N} graded since make money at flat stakes")
    return {"since": b["since"], "released": b.get("released"), "n": book.n, "roi": round(book.roi(), 4),
            "words": words, "why": why_}


# --- the journal (engine/ledger) ---------------------------------------------------
def headline_rows(conn, since: str | None = None) -> list:
    """Every settled, staked row of the headline record (the books
    `ledger.POOLED_BOOKS` names, each pick once), oldest first, benched
    leagues out — the rows `ledger.lab_rows` serves the strategy lab."""
    from . import ledger as L
    books, bargs = L.books_sql(L.POOLED_BOOKS)
    q = (f"SELECT id, {L.day_expr()} AS day, date, sport, category, player, market, side, "
         "line, odds, grade, status, pnl_units, stake_units, hit_prob, book FROM bets "
         f"WHERE status IN ('won','lost','push') AND stake_units > 0 AND {books}")
    args: list = list(bargs)
    if since:
        q += f" AND {L.day_expr()} >= ?"
        args.append(since)
    ex = tuple(str(x).lower() for x in L.BENCHED_SPORTS)
    if ex:
        q += f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})"
        args += list(ex)
    q += " ORDER BY id"
    return [dict(r) for r in conn.execute(q, args)]


#: The temp table the staked picks' ids go into, for `ledger.performance`,
#: `pnl_curve` and `recent_settled` (their ``only_ids``).
IDS_TABLE = "temp.staked_ids"


def _open_staked(conn, state: dict, sport: str | None = None) -> int:
    """Open picks the rule stakes now: their half of their league staked,
    and an Edge pick's price inside EDGE_MAX_ODDS."""
    from . import ledger as L
    books, bargs = L.books_sql(L.POOLED_BOOKS)
    q = (f"SELECT LOWER(sport) AS sp, category, CAST(odds AS INTEGER) > ? AS long, COUNT(*) AS n "
         f"FROM bets WHERE status='open' AND stake_units > 0 AND {books}")
    args: list = [EDGE_MAX_ODDS] + list(bargs)
    if sport:
        q += " AND LOWER(sport)=?"
        args.append(str(sport).lower())
    n = 0
    for r in conn.execute(q + " GROUP BY LOWER(sport), category, long", args):
        h = half_of(r["category"])
        if h is None or L.is_benched(r["sp"]) or (h == "edge" and r["long"]):
            continue
        v = state.get((h, r["sp"]))
        if (v["staked"] if v else h == "edge"):
            n += int(r["n"] or 0)
    return n


def staked_reports(conn, sports=(), since: str | None = None) -> dict:
    """{"overall", "curve", "recent", "plan", "by_sport": {sport: the same}}
    — one read of the journal and one walk for the whole export.

    The totals are `ledger.performance` over the picks the rule staked —
    every field the Record page reads (CLV, streak, the splits), the same
    arithmetic as every other record on the page — with the rule's own
    counts beside them: how many picks were tracked and not staked, each
    half's share, and the record as placed."""
    from . import ledger as L
    rows = headline_rows(conn, since)
    replayed = replay(rows)
    flags, state = replayed
    conn.execute("CREATE TEMP TABLE IF NOT EXISTS staked_ids (id INTEGER PRIMARY KEY)")
    conn.execute(f"DELETE FROM {IDS_TABLE}")
    conn.executemany(f"INSERT OR IGNORE INTO {IDS_TABLE} (id) VALUES (?)",
                     [(r["id"],) for r, on in zip(rows, flags) if on and r.get("id") is not None])

    def one(sport=None) -> dict:
        light = report(rows, sport, recent=0, replayed=replayed)
        perf = L.performance(conn, sport, category=L.POOLED_BOOKS, since=since,
                             only_ids=IDS_TABLE)
        lo = light["overall"]
        perf.update({"rule": VERSION, "since": SINCE, "label": LABEL,
                     "tracked": lo["tracked"], "by_half": lo["by_half"],
                     "as_placed": lo["as_placed"],
                     "open": _open_staked(conn, state, sport)})
        return {"overall": perf,
                "curve": L.pnl_curve(conn, sport, since=since, category=L.POOLED_BOOKS,
                                     only_ids=IDS_TABLE),
                "recent": L.recent_settled(conn, L.RECENT_LIMIT if sport is None else RECENT_SPORT,
                                           category=L.POOLED_BOOKS, sport=sport, since=since,
                                           only_ids=IDS_TABLE),
                "plan": light["plan"]}

    out = one()
    out["by_sport"] = {sp: one(sp) for sp in sports}
    return out


def plan(conn=None) -> dict:
    """What the rule stakes next, per league — {sport: {"edge", "likely"}}.

    Read from the whole headline record (`headline_rows` since the record's
    epoch), so the answer is the record's own. A journal that cannot be read
    answers {} and every caller treats that as "the defaults": Edge staked,
    Most Likely tracked."""
    own = conn is None
    try:
        if own:
            from . import ledger as L
            conn = L.connect()
        from . import ledger as L
        _flags, state = replay(headline_rows(conn, getattr(L, "RECORD_EPOCH", None)))
        return plan_from(state)
    except Exception:                                         # noqa: BLE001
        return {}
    finally:
        if own and conn is not None:
            try:
                conn.close()
            except Exception:                                 # noqa: BLE001
                pass


def promoted(*sports) -> dict:
    """A plan with these leagues' Most Likely books staked (and their Edge
    books, as by default) — the shape `plan` returns, for a caller that sets
    the answer rather than reading it off the record: a test, or
    `python3 -m engine.stakeplan --promote nba`."""
    return {str(s).lower(): {"edge": {"staked": True}, "likely": {"staked": True}}
            for s in sports}


def store(conn, plan_: dict) -> None:
    """Keep ``plan_`` where the journal reads it (ledger.STAKE_PLAN_KEY)."""
    import json as _json
    from . import ledger as L
    L.set_cfg(conn, L.STAKE_PLAN_KEY, _json.dumps(plan_ or {}, sort_keys=True))


def likely_staked(sport, conn=None, _plan: dict | None = None) -> bool:
    """Does this league's Most Likely book carry stakes now? False until it
    clears LIKELY_GO."""
    p = _plan if _plan is not None else plan(conn)
    return bool(((p.get(str(sport or "").lower()) or {}).get("likely") or {}).get("staked"))


def edge_staked(sport, conn=None, _plan: dict | None = None) -> bool:
    """Does this league's Edge book carry stakes now? True unless EDGE_STOP."""
    p = _plan if _plan is not None else plan(conn)
    e = (p.get(str(sport or "").lower()) or {}).get("edge")
    return True if e is None else bool(e.get("staked"))


def main(argv=None) -> int:
    """Print what the rule stakes next, per league, from the journal."""
    import argparse
    import json as _json
    ap = argparse.ArgumentParser(description="The stake rule's answer per league (v4).")
    ap.add_argument("--json", action="store_true", help="print the plan as JSON")
    a = ap.parse_args(argv)
    p = plan()
    if a.json:
        print(_json.dumps(p, indent=2, sort_keys=True))
        return 0
    if not p:
        print("no graded picks on the record yet — Edge staked, Most Likely tracked")
        return 0
    for sport, halves in sorted(p.items()):
        for h in ("edge", "likely"):
            if h in halves:
                print(f"  {sport.upper():5s} {'Edge' if h == 'edge' else 'Most Likely':12s} "
                      f"{halves[h].get('why', '')}")
    return 0


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(main())
