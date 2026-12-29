"""Trades worth proposing, and an honest answer about acceptance.

Ethan, 2026-08-15: "Have a trade generator to generate trades and know if
they will m be accepted or not."

THE FIRST HALF IS BUILDABLE AND IS BUILT. THE SECOND HALF IS NOT, YET,
and the difference matters enough to put at the top of the file.

WHAT A TRADE IS WORTH IS A REAL QUESTION WITH A REAL ANSWER. A player's
value to a team is not his ranking — it is what he adds to that team's
best legal STARTING LINEUP. A third good tight end is worth almost
nothing to a roster that starts one, and the same man is worth ten points
a week to the team with a hole there. So every trade here is scored by
re-optimising BOTH lineups with the players swapped and taking the
difference. That is why it can find the deal where each side genuinely
improves: not because value was invented, but because the same player is
worth different amounts to different rosters.

"WILL THEY ACCEPT" IS NOT FITTABLE TODAY, and any percentage this file
printed would be invented. Acceptance is a fact about a person — whether
they read their messages, whether they like the player, whether they are
tanking — and this repo has never stored a single proposed trade, let
alone an accepted or rejected one. There is nothing to fit on.

What CAN be said, and is:

  * whether the deal improves THEIR starting lineup, computed the same
    way as ours. A trade that helps only one side is not a trade, it is a
    request;
  * how lopsided it is, so a proposal that wins by thirty points a week
    can be labelled as the insult it will be received as;
  * whether it fills a hole they actually have.

Those three are what actually decide a real-life accept, and they are
measured rather than guessed. `acceptance_odds` deliberately does not
exist. `log_proposal` does — every proposal written down, so that after a
season of them the question becomes answerable from evidence instead of
from a plausible-sounding number.

Read-only over its inputs; the proposal log is one append per proposal.
"""

from __future__ import annotations

import heapq
import json
import time
from itertools import combinations
from pathlib import Path

from . import fantasy_lineup as fl

#: Weekly starting-lineup points a side must GAIN for the deal to be worth
#: proposing at all. Below this it is noise dressed as a trade, and
#: sending it costs goodwill you will want later.
MIN_GAIN = 0.75
#: Above this gap between the two sides' gains, the deal reads as a
#: fleece however politely it is worded. Not a rule against proposing it —
#: a label, so it is sent knowingly.
LOPSIDED = 4.0
#: How many players may move each way. Three-for-three trades are mostly
#: a way to launder one bad player, and the search space explodes.
MAX_PER_SIDE = 2
#: Proposals kept per rival, best first.
PER_TEAM = 3
#: This thread's own processor seconds one search may take. Measured 29 December 2026 on a machine faster than the
#: site's: twelve teams of 16 men 0.15 s, twelve of 30 0.75, thirty-two of 46 about 5, so only the largest leagues reach
#: it. The rivals left are named in `summary`, never passed over in silence.
SEARCH_SECONDS = 4.0

LOG_PATH = Path("data") / "fantasy_trades.jsonl"


def _lineup_value(roster: list[dict], slots, scoring: dict,
                  means: dict) -> float:
    """One roster's best legal starting total. The unit of value here.

    Scored without the `starting` flags. The best lineup's total does not
    depend on who he has in, and with the flags `lineup()` also works out
    every change to his set lineup, each one a re-seating, only for this
    to throw them away, once per roster per candidate (2026-12-16)."""
    return fl.lineup(_bare(roster), slots, scoring, means)["total"]


def _bare(rows) -> list[dict]:
    """The rows without their `starting` flags."""
    return [{k: v for k, v in r.items() if k != "starting"} for r in rows or []]


def _seating(slots, scoring: dict, means: dict):
    """``(read, total)``: a roster row as ``(minus his points in hundredths, his seat mark)``, and what a roster's best
    legal lineup scores, in hundredths, from such pairs best first. The same number as `_lineup_value`, a hundred times
    over, without seating anyone.

    `fl.assign` takes men best first and seats each one a seat can still be found for, by moving the others round.
    Whether one can is a question about counts and not about men, because a slot asks for a position and nothing else:
    a set of men fits exactly when, for every group of positions, there are at least as many seats that take one of them
    as there are men who play one (Hall's theorem). So the men seated are read off a count by position, and each count is
    ruled on once. Whole hundredths, because `lineup()` rounds every man and every total to them."""
    takes = [fl.SLOT_ELIGIBILITY.get(s, set()) for s in fl.starting_slots(slots)]
    places = sorted(set().union(*takes))
    wide = (len(takes) + 1).bit_length()                       # room for one more man than there are seats
    mark = {pos: 1 << (wide * i) for i, pos in enumerate(places)}
    ones = (1 << wide) - 1
    groups = [([wide * i for i in range(len(places)) if m >> i & 1],
               sum(1 for t in takes if any(m >> i & 1 and pos in t for i, pos in enumerate(places))))
              for m in range(1, 1 << len(places))]
    known: dict = {}

    def fits(count: int) -> bool:
        hit = known.get(count)
        if hit is None:
            hit = known[count] = all(sum(count >> at & ones for at in shifts) <= seats for shifts, seats in groups)
        return hit

    def read(r: dict) -> tuple:
        m = (means or {}).get(r.get("player")) or {}
        pos = (r.get("position") or m.get("position") or "").upper()
        return -round(100 * fl.league_points({**m, "position": pos}, scoring)["points"]), mark.get(pos, 0)

    def total(pairs) -> int:
        count, out, left = 0, 0, len(takes)
        for minus, seat in pairs:
            if seat and fits(count + seat):
                count += seat
                out -= minus
                left -= 1
                if not left:
                    break
        return out

    return read, total


def _combos(roster: list[dict], k: int) -> list[tuple]:
    """Every k-sized bundle from a roster, as tuples of rows.

    General rather than hand-unrolled for k of 1 and 2 — the first cut
    was, and it returned an empty list for k of 3 instead of failing,
    which would have made `MAX_PER_SIDE = 3` look like "no trades exist".
    """
    return list(combinations(roster or [], k))


def evaluate(mine: list[dict], theirs: list[dict], give: tuple, get: tuple,
             slots, scoring: dict, means: dict) -> dict:
    """Score one specific swap for BOTH sides.

    Both lineups are re-optimised from scratch after the swap, which is
    the only way to see that the same player is worth ten points to one
    roster and nothing to the other.
    """
    give_names = {r["player"] for r in give}
    get_names = {r["player"] for r in get}
    my_after = [r for r in mine if r["player"] not in give_names] + list(get)
    their_after = [r for r in theirs if r["player"] not in get_names] + list(give)
    return _deal(give, get,
                 _lineup_value(my_after, slots, scoring, means) - _lineup_value(mine, slots, scoring, means),
                 _lineup_value(their_after, slots, scoring, means) - _lineup_value(theirs, slots, scoring, means))


def _deal(give, get, my_gain: float, their_gain: float) -> dict:
    """One swap as the page reads it, from what it does to each side's total. The labels are read off the numbers the
    page prints: a deal worth 14.9 to each side is even, whatever the thirteenth decimal says (2026-12-29)."""
    my_gain, their_gain = round(my_gain, 2), round(their_gain, 2)
    gap = round(abs(my_gain - their_gain), 2)
    return {
        "give": [r["player"] for r in give],
        "get": [r["player"] for r in get],
        "my_gain": my_gain,
        "their_gain": their_gain,
        "both_gain": my_gain >= MIN_GAIN and their_gain >= MIN_GAIN,
        # NOT a probability. The size of the imbalance, named so a
        # proposal that will read as an insult can be sent knowingly.
        "gap": gap,
        "lopsided": gap >= LOPSIDED,
        "favours": ("me" if my_gain > their_gain else
                    "them" if their_gain > my_gain else "even"),
    }


def generate(mine: list[dict], rosters: dict, slots, scoring: dict,
             means: dict, max_per_side: int = MAX_PER_SIDE,
             per_team: int = PER_TEAM, statuses: dict | None = None) -> list[dict]:
    """Every trade worth proposing, best first, across every rival roster.

    ``rosters`` is ``{team label: [{player, position}]}``. Only deals
    where BOTH starting lineups improve are returned — a trade that helps
    one side is a request, and sending those is how a league stops
    reading your messages.

    ``statuses`` are the league's injury statuses by name. A man out for
    weeks (`long_out`) is in no trade on either side (2026-12-15).
    """
    if statuses:
        mine = tradeable(mine, statuses)
        rosters = {label: tradeable(rows, statuses) for label, rows in (rosters or {}).items()}
    clock = time.thread_time
    began = clock()
    read, total = _seating(slots, scoring, means)
    sizes = range(1, max_per_side + 1)
    need = round(100 * MIN_GAIN)
    my_side = _side(mine, sizes, read, total)
    out = Deals()
    for label, theirs in (rosters or {}).items():
        if clock() - began > SEARCH_SECONDS:
            out.unsearched.append(label)
            continue
        found = _with_one(my_side, _side(theirs, sizes, read, total), total, need, per_team)
        for deal in found:
            deal["with"] = label
        out.extend(found)
    out.sort(key=lambda t: -(t["my_gain"] + t["their_gain"]))
    return out


class Deals(list):
    """`generate`'s answer: the deals, and the rivals its time ran out before."""

    def __init__(self, deals=()):
        super().__init__(deals)
        self.unsearched: list[str] = []


def _side(roster, sizes, read, total) -> dict:
    """One roster, read once for every deal it is part of: its total, its men worth zero or more, and every bundle it
    could send beside the roster without it, all best first."""
    rows = [(r, read(r)) for r in roster or []]
    before = total(sorted(pair for _r, pair in rows))
    bundles = []
    for size in sizes:
        for men in _combos(rows, size):
            names = {r["player"] for r, _pair in men}
            bundles.append({"men": [r for r, _pair in men], "size": size, "sent": [pair for _r, pair in men],
                            "left": sorted(pair for r, pair in rows if r["player"] not in names)})
    return {"before": before, "bundles": bundles, "worth": sorted(pair for _r, pair in rows if pair[0] <= 0)}


def _with_one(me: dict, them: dict, total, need: int, keep: int) -> list[dict]:
    """The ``keep`` best deals with one rival, best first, every one lifting both lineups by ``need`` hundredths.

    EVERY DEAL IS RULED ON; FEW ARE SCORED (2026-12-29). A lineup after a deal scores no more than its roster with the
    newcomers added and nobody gone, which is one number a bundle, known before any deal is tried. It counts only men
    worth zero or more: `lineup()` seats a man under zero where nobody else can play, so giving him away can raise a
    total, and a bound that counted him would rule out a good deal. A deal whose bound is short on either side, or whose
    two bounds together fall short of the ``keep``-th best deal found so far, cannot be in the answer. The likeliest are
    tried first, so that mark rises early.

    The order of the answer is the full search's: by what both sides gain, then by how even it is, then by the order the
    bundles are written in."""
    gives = [(total(sorted(them["worth"] + [x for x in g["sent"] if x[0] <= 0])) - them["before"], i, g)
             for i, g in enumerate(me["bundles"])]
    gets = [(total(sorted(me["worth"] + [x for x in g["sent"] if x[0] <= 0])) - me["before"], i, g)
            for i, g in enumerate(them["bundles"])]
    gives = sorted((x for x in gives if x[0] >= need), key=lambda x: (-x[0], x[1]))
    gets = sorted((x for x in gets if x[0] >= need), key=lambda x: (-x[0], x[1]))
    mine, theirs = me["before"], them["before"]
    best: list[int] = []                                       # the ``keep`` best sums so far, the least first
    bar = 2 * need
    found = []
    for lifts_them, gi, give in gives:
        for lifts_me, ti, get in gets:
            if lifts_me + lifts_them < bar:
                break                                          # and so do all after it
            my_gain = total(sorted(give["left"] + get["sent"])) - mine
            if my_gain < need or my_gain + lifts_them < bar:
                continue
            their_gain = total(sorted(get["left"] + give["sent"])) - theirs
            if their_gain < need or my_gain + their_gain < bar:
                continue
            deal = _deal(give["men"], get["men"], my_gain / 100, their_gain / 100)
            found.append(((-(deal["my_gain"] + deal["their_gain"]), deal["gap"],
                           (give["size"], get["size"], gi, ti)), deal))
            heapq.heappush(best, my_gain + their_gain)
            if len(best) > keep:
                heapq.heappop(best)
            if len(best) == keep:
                bar = max(bar, best[0])
    found.sort(key=lambda x: x[0])
    return [deal for _order, deal in found[:keep]]


#: League statuses that put a man out for weeks, not for one game. A trade
#: is the rest of the season's question, so he is worth nothing to it: the
#: 2026-12-15 audit found the desk proposing deals built on a rival's
#: injured-reserve back at his full season average.
LONG_OUT_HEADS = ("IR", "PUP", "NFI", "SUS", "SUSP", "SUSPENSION", "SUSPENDED",
                  "INJURY", "INJURED")


def long_out(status) -> bool:
    """True for injured reserve, PUP, NFI or a suspension, on any platform's
    spelling (Sleeper "IR", ESPN "INJURY_RESERVE", Yahoo "IR-R", "SUSP")."""
    s = str(status or "").strip().upper().replace("-", "_").replace(" ", "_")
    return bool(s) and s.split("_")[0] in LONG_OUT_HEADS


def tradeable(rows: list, statuses: dict | None) -> list:
    """The roster rows a trade may name: nobody out for weeks. Left out
    rather than valued at zero, or he rides along as a free throw-in."""
    return [r for r in rows or [] if not long_out((statuses or {}).get(r.get("player")))]


def deadline_passed(week, deadline) -> int | None:
    """The league's trade-deadline week when the league is past it, else None.

    ``deadline`` is Sleeper's ``settings.trade_deadline``, a week number
    (99, or nothing, for a league without one). Trades close once the week
    being played is past it. Before 2026-12-15 nothing read it, and the desk
    kept proposing trades through the playoffs."""
    try:
        week, deadline = int(week or 0), int(deadline or 0)
    except (TypeError, ValueError):
        return None
    if 1 <= deadline < 18 and week > deadline:
        return deadline
    return None


def summary(trades: list[dict]) -> dict:
    """What the page prints above the list, including what it cannot say."""
    return {
        "count": len(trades or []),
        "best": (trades or [None])[0],
        "acceptance_note": (
            "There is no acceptance probability here and will not be one "
            "until it can be measured. Whether a manager says yes is a "
            "fact about a person, and this app has never stored a single "
            "proposed trade — so a percentage would be invented. What is "
            "shown instead is measured: whether THEIR starting lineup "
            "improves too, by how much, and whether the deal is lopsided "
            "enough to read as an insult. Log the ones you send and the "
            "question becomes answerable from evidence." + _left_out(trades)),
    }


def _left_out(trades) -> str:
    """The rivals a search ran out of time for, in one sentence, or "" when it reached them all."""
    left = list(getattr(trades, "unsearched", ()))
    if not left:
        return ""
    named = left[0] if len(left) == 1 else ", ".join(left[:-1]) + " and " + left[-1]
    return f" This league is very large, so no trades were tried with {named} this time."


def log_proposal(trade: dict, sent: bool = False, outcome: str = "",
                 path: str | Path | None = None) -> bool:
    """Write one proposal down. This is what makes acceptance fittable.

    ``outcome`` is free text the user fills in later — "accepted",
    "rejected", "countered", "ignored". Nothing here interprets it yet,
    on purpose: the first job is to HAVE the rows, and a scoring rule
    invented before the data exists is the thing this file refuses to do.
    """
    if not trade:
        return False
    f = Path(path or LOG_PATH)
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": round(time.time(), 3), "sent": bool(sent),
               "outcome": str(outcome or ""),
               "with": trade.get("with"), "give": trade.get("give"),
               "get": trade.get("get"), "my_gain": trade.get("my_gain"),
               "their_gain": trade.get("their_gain")}
        with f.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
        return True
    except OSError:
        return False


def load_proposals(path: str | Path | None = None) -> list[dict]:
    """Every logged proposal, oldest first. Bad lines are skipped."""
    f = Path(path or LOG_PATH)
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def acceptance_evidence(path: str | Path | None = None) -> dict:
    """What the log can support SO FAR. Usually: not enough to say anything.

    Deliberately reports the count first and a rate only when there is
    enough of one to mean something. The bar is stated here rather than
    chosen later, for the same reason the preseason fit's bar is.
    """
    rows = [r for r in load_proposals(path) if r.get("sent")]
    graded = [r for r in rows if r.get("outcome") in
              ("accepted", "rejected", "countered", "ignored")]
    yes = sum(1 for r in graded if r.get("outcome") == "accepted")
    enough = len(graded) >= 20
    return {
        "sent": len(rows), "graded": len(graded), "accepted": yes,
        "enough": enough,
        "rate": round(yes / len(graded), 3) if enough and graded else None,
        "note": ("A rate needs at least 20 graded proposals; below that it "
                 "is a number about four people's moods."
                 if not enough else
                 "Measured from proposals you logged and graded yourself."),
    }
