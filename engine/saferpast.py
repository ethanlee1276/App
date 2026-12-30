"""THE SAFER PARLAYS AT THE BOOKS' REAL PAST PRICES (29 December 2026). A read the owner runs on the box, by hand:

    python3 -m engine.saferpast nfl

Under each of a game's two- and three-leg parlays the reports show a safer version: the same players at easier numbers
(engine/saferlines). Played back over 2,218 of our parlays it landed 51 times in 100 where ours landed 36. Whether it
MAKES MONEY is not known: the box keeps no easier number's price past its night, so the prices in that test were worked
out, and three ways of working them out moved the answer by 6 points of return. That is what decides whether the reports'
own parlays should be the safer kind, which the owner asked for on 29 December ("Our game reports is not doing stuff like
that ... use this example as a way to learn and build and grow and do better for our game reports"). The journal has kept
the real price of each one since that day, and needs weeks to say anything.

The odds feed sells the past: every game's list of easier numbers as FanDuel and DraftKings had it at a minute that is
gone (the-odds-api.com's v4 guide, "historical event odds"; player props and their alternate lines since May 2023). So
this buys each game's list at the minute its parlays went up, builds the safer version from it with the page's own rule
(saferlines.version), reads it off what each man really did, and sets it beside the parlay it would have stood under.

WHAT IT COSTS. A past list is 10 credits a kind of bet a game, and the day's games 1 credit. It says how many that comes
to and asks before it spends any, and stops at --budget by the feed's own count of what is left. Everything it buys is
kept (a past price never changes), so a second run costs nothing.

WHAT IT IS NOT. It changes no pick, parlay or record: the journal is opened read-only. Every price is a single's: a book
pays less for a parlay from one game than its legs multiplied (parlays.BEST_CASE_SGP_TAX and WORST_CASE_SGP_TAX: two legs 4
to 15% less, three 12 to 30%), the same share off both kinds, and it says the return after the smallest of those too. A
game's parlays share players, so the give or take counts games, not parlays."""
from __future__ import annotations

import argparse
import datetime as _dt
import math
import sys
import time

#: What the feed bills: 10 credits a market a game for a past list (two books are one region), 1 for the day's games.
LADDER_CREDITS, GAMES_CREDITS = 10, 1
#: The month's plan leaves little spare (engine/oddsplan), so a run stops here unless it is told otherwise. From 16 November
#: to 28 December the NFL comes to about 1,750 (436 parlays, 85 games), college football to 1,780, the NBA to 6,160 and
#: hockey to 7,760.
DEFAULT_BUDGET = 2500
#: The first day the reports' parlays were built the way they are now, as every replay of 28 and 29 December took it.
SINCE = "2026-11-16"
BOOKS = ["fanduel", "draftkings"]
KINDS = ("two", "three")
WORDS = {"two": "two-leg", "three": "three-leg"}
#: The leagues whose clubs are on file under the feed's own names (oddshistory.teams_for); college basketball's are not.
SPORTS = ("nfl", "cfb", "nba", "nhl")


def tickets(conn, sport: str, since: str = SINCE, until: str = "") -> list:
    """The league's graded two- and three-leg parlays the record counts, from ``since`` to ``until`` (days, both in):
    each its journal row with ``kind``, ``day``, and its ``legs`` in order (``p`` our chance at the leg)."""
    from . import parlayledger as PL
    from .gameparlays import SOURCES
    out = [t for t in PL._graded_tickets(conn, {k: SOURCES[k] for k in KINDS}, since=since, sport=sport)
           if not until or t["day"] <= until]
    by: dict = {}
    ids = [t["id"] for t in out]
    for i in range(0, len(ids), 500):
        part = ids[i:i + 500]
        for r in conn.execute("SELECT parlay_id, leg_no, player, team, market, side, line, odds, book, p_final AS p, "
                              f"actual, status FROM parlay_legs WHERE parlay_id IN ({','.join('?' * len(part))}) "
                              "ORDER BY parlay_id, leg_no", part).fetchall():
            by.setdefault(r["parlay_id"], []).append(dict(r))
    return [dict(t, legs=by.get(t["id"]) or []) for t in out]


def _utc(ts: str) -> str:
    """A journal stamp (the box's own clock, no zone on it) as the feed wants it."""
    return _dt.datetime.fromisoformat(str(ts)).astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:00Z")


def asks(sport: str, tix: list) -> dict:
    """``{(day, "AWAY@HOME"): {"at", "keys"}}``: what to buy for each game: the minute the last of its parlays went up,
    and the feed's names for the easier numbers of its legs' kinds of bet. A game whose legs have none is left out."""
    from .sources.oddsapi import SPORT_CONFIG
    ladder = {market: key for key, market in (SPORT_CONFIG[sport].get("alternates") or {}).items()}
    out: dict = {}
    for t in tix:
        keys = {ladder[l["market"]] for l in t["legs"] if l["market"] in ladder}
        if keys and t.get("ts") and "@" in str(t.get("grade") or ""):
            e = out.setdefault((t["day"], t["grade"]), {"at": "", "keys": set()})
            e["at"] = max(e["at"], _utc(t["ts"]))
            e["keys"] |= keys
    return {k: {"at": e["at"], "keys": sorted(e["keys"])} for k, e in sorted(out.items())}


def cost(want: dict) -> int:
    """The credits ``want`` (`asks`) comes to."""
    return (sum(LADDER_CREDITS * len(e["keys"]) for e in want.values())
            + GAMES_CREDITS * len({day for day, _game in want}))


def index_of(body: dict, sport: str, legs: list) -> dict:
    """One game's past list as the page's rule reads a board's prices (sliplive.quote_index), with each leg's own posted
    price beside it: a leg with no easier number keeps its own, where its book had it."""
    from . import sliplive
    from .sources.oddsapi import SPORT_CONFIG, parse_event_lines, parse_event_players
    alt = SPORT_CONFIG[sport].get("alternates") or {}
    names = parse_event_players(body, alt)
    rows = [{"player": names.get(k) or k[0], "market": k[1],
             "alt_lines": [{"book": q.book, "line": q.line, "over_odds": q.over_odds, "under_odds": q.under_odds}
                           for q in lines]}
            for k, lines in parse_event_lines(body, alt).items()]
    for l in legs:
        side = "over_odds" if str(l["side"] or "").upper() in ("OVER", "YES") else "under_odds"
        rows.append({"player": l["player"], "market": l["market"],
                     "all_lines": [{"book": l["book"], "line": l["line"], side: l["odds"]}]})
    return sliplive.quote_index({"recommendations": rows})


def buy(sport: str, want: dict, tix: list, budget: int, log=print) -> tuple:
    """``({(day, game): index}, spent, {why: games})``: each game's past list bought, or read back where it was bought
    before; ``spent`` by the feed's own count of what is left (None where it gave none)."""
    from .oddsbudget import load
    from .sources import oddshistory as oh
    from .sources.oddsapi import OddsAPIError
    teams = oh.teams_for(sport)
    legs: dict = {}
    for t in tix:
        legs.setdefault((t["day"], t["grade"]), []).extend(t["legs"])
    # EVERY DROP IN WHAT IS LEFT, ADDED UP. The count taken once at the start and once now read nothing spent where the
    # month turned over in between, or a second key came in, and one the site was writing at that moment read as no count
    # at all: 1,605 credits went on a budget of 500 (a made-up feed, both ways).
    count: dict = {"left": None, "spent": None}

    def spent():
        now = load()
        if now.last_seen_iso:
            count["spent"] = (count["spent"] or 0) + max(0, (count["left"] or now.remaining) - now.remaining)
            count["left"] = now.remaining
        return count["spent"]

    for wait in (0.5, 1.0, 0):
        if spent() is None:                                  # the site writes that file as it buys: once more, a moment later
            time.sleep(wait)
    if budget and count["left"] is None:
        return {}, None, {"left alone: what is left of the month could not be read, so no budget could be kept": len(want)}

    out: dict = {}
    missed: dict = {}
    listed: dict = {}
    for (day, game), e in want.items():
        def miss(why):
            missed[why] = missed.get(why, 0) + 1
        need = LADDER_CREDITS * len(e["keys"]) + (GAMES_CREDITS if day not in listed else 0)
        if budget and (spent() or 0) + need > budget:
            miss("left for another run: the budget was reached")
            continue
        try:
            if day not in listed:
                got = oh.fetch_historical_events(sport, min(x["at"] for k, x in want.items() if k[0] == day)).data
                listed[day] = got if isinstance(got, list) else []
            away, home = game.split("@", 1)
            # The next of them, where the two clubs meet twice in the days the feed lists.
            ev = min((v for v in listed[day] if teams.get(v.get("home_team")) == home
                      and teams.get(v.get("away_team")) == away), key=lambda v: str(v.get("commence_time")), default=None)
            if ev is None:
                miss("not on the feed's list of that day's games")
                continue
            if str(ev.get("commence_time") or "9") <= e["at"]:
                miss("already under way when its parlays were filed")
                continue
            body = oh.fetch_historical_event_odds(str(ev["id"]), sport, e["at"], markets=e["keys"], books=BOOKS).data
        except OddsAPIError as exc:
            miss(f"refused by the feed ({str(exc)[:60]})")
            continue
        if not isinstance(body, dict) or not body.get("bookmakers"):
            miss("no easier numbers on file at that minute")
            continue
        out[(day, game)] = index_of(body, sport, legs.get((day, game)) or [])
        if len(out) % 20 == 0:
            log(f"  {len(out)} of {len(want)} games, {spent() if spent() is not None else 'unknown'} credits so far")
    return out, spent(), missed


def replay(tix: list, indexes: dict) -> tuple:
    """``(rows, without)``: each parlay with a safer version at those prices, both graded (``posted`` and ``safer`` =
    (won, decimal price)), and how many had a list and no safer version on it."""
    from . import parlayledger as PL
    from . import saferlines as SL
    rows, without = [], 0
    for t in tix:
        index = indexes.get((t["day"], t["grade"]))
        if index is None or len(t["legs"]) < 2:
            continue
        v = SL.version(t["legs"], index, t["modeled_joint"], t["independent_joint"])
        if v is None:
            without += 1
            continue
        status, dec = PL.safer_verdict([dict(l, safer_line=m["line"], safer_odds=m["odds"])
                                        for l, m in zip(t["legs"], v["legs"])])
        if status not in ("won", "lost"):
            continue
        own = 1.0
        for l in t["legs"]:
            if l["status"] in ("won", "lost"):
                own *= PL._dec_of(l["odds"]) or 1.0
        rows.append({"game": (t["day"], t["grade"]), "kind": t["kind"], "chance": v["joint"], "book": v["book"],
                     "posted": (t["status"] == "won", own), "safer": (status == "won", dec)})
    return rows, without


def _net(side: tuple, cut: float = 0.0) -> float:
    won, dec = side
    return dec * (1.0 - cut) - 1.0 if won else -1.0


def _give(rows: list, value) -> float:
    """The give or take of ``value``'s mean over ``rows``, its parlays counted a game at a time."""
    mean = sum(map(value, rows)) / len(rows)
    by: dict = {}
    for r in rows:
        by[r["game"]] = by.get(r["game"], 0.0) + value(r) - mean
    g = len(by)
    return math.sqrt(sum(x * x for x in by.values()) * g / (g - 1)) / len(rows) if g > 1 else 0.0


def summary(rows: list) -> dict:
    """{"n", "games", "won", "price", "net", "cut_net", "chance", "gap", "give"} for ``rows`` (`replay`): each pair
    (as posted, safer); ``gap`` the safer one's return over the posted one's, ``give`` its give or take."""
    from .parlays import BEST_CASE_SGP_TAX
    n = len(rows)
    out = {"n": n, "games": len({r["game"] for r in rows}), "chance": sum(r["chance"] for r in rows) / n}
    for key in ("won", "price", "net", "cut_net"):
        out[key] = tuple(
            sum(r[side][0] if key == "won" else r[side][1] if key == "price" else
                _net(r[side], BEST_CASE_SGP_TAX[3 if r["kind"] == "three" else 2] if key == "cut_net" else 0.0)
                for r in rows) / n for side in ("posted", "safer"))
    out["gap"] = out["net"][1] - out["net"][0]
    out["give"] = _give(rows, lambda r: _net(r["safer"]) - _net(r["posted"]))
    lost: dict = {}
    for r in rows:
        x = lost.setdefault(r["game"], [True, True])
        x[0], x[1] = x[0] and not r["posted"][0], x[1] and not r["safer"][0]
    out["none_won"] = tuple(sum(x[i] for x in lost.values()) / len(lost) for i in (0, 1))
    return out


def report(sport: str, tix: list, rows: list, without: int, missed: dict, spent=None) -> list:
    """What the run found, a line each."""
    days = sorted(t["day"] for t in tix)
    out = [f"THE SAFER PARLAYS AT REAL PAST PRICES: the {sport.upper()}, {days[0]} to {days[-1]}" if days else
           f"THE SAFER PARLAYS AT REAL PAST PRICES: no graded {sport.upper()} parlays there",
           f"  {len(tix)} graded two- and three-leg parlays. {len(rows)} have a safer version at FanDuel's or "
           f"DraftKings' own prices when they went up; {without} had no easier number at either."]
    out += [f"  {n} game{'' if n == 1 else 's'} {why}." for why, n in sorted(missed.items())]
    for name, part in [(WORDS[k], [r for r in rows if r["kind"] == k]) for k in KINDS] + [("both", rows)]:
        if len(part) < 2:
            continue
        s = summary(part)
        out.append(f"  {name}, {s['n']} parlays in {s['games']} games:")
        for i, side in enumerate(("as posted", "safer")):
            out.append(f"    {side:<9}  won {100 * s['won'][i]:.0f} of 100 at x{s['price'][i]:.2f}: "
                       f"{100 * s['net'][i]:+.1f}% at the legs' prices multiplied, {100 * s['cut_net'][i]:+.1f}% after "
                       f"the smallest cut a book takes" + (f" (we would have said {100 * s['chance']:.0f} of 100)" if i else ""))
        out.append(f"    the safer ones came out {abs(100 * s['gap']):.1f} points of return "
                   f"{'better' if s['gap'] >= 0 else 'worse'}, give or take {100 * s['give']:.1f}")
    if len(rows) > 1:
        a, b = summary(rows)["none_won"]
        out.append(f"  Games where every one of those parlays lost: {100 * a:.0f} of 100 as posted, {100 * b:.0f} of 100 as "
                   f"the safer version.")
        out.append("  A gap under twice its give or take can be luck.")
    if spent is not None:
        out.append(f"  The month's credits went down by {spent:,} while this ran (the site's own pulls in that time included).")
    return out


def main(argv=None, conn=None, ask=input, log=print) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m engine.saferpast", description=__doc__.split("\n", 1)[0])
    ap.add_argument("sport", choices=SPORTS)
    ap.add_argument("--from", dest="since", default=SINCE, help=f"first day (default {SINCE})")
    ap.add_argument("--to", dest="until", default="", help="last day (default: the newest graded)")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help="stop after about this many credits (0: no stop)")
    ap.add_argument("--dry-run", action="store_true", help="say what it would cost and buy nothing")
    ap.add_argument("--yes", action="store_true", help="do not ask before spending")
    a = ap.parse_args(argv)
    own = conn is None
    if own:
        import sqlite3
        from . import ledger
        try:
            conn = sqlite3.connect(f"file:{ledger.DEFAULT_DB}?mode=ro", uri=True)
        except sqlite3.Error as exc:
            log(f"The bet journal would not open: {exc}")
            return 1
        conn.row_factory = sqlite3.Row
    try:
        tix = tickets(conn, a.sport, a.since, a.until)
    finally:
        if own:
            conn.close()
    want = asks(a.sport, tix)
    most = cost(want)
    log(f"{len(tix)} graded {a.sport.upper()} parlays from {a.since}, {len(want)} games: about {most:,} credits if none "
        f"of it was bought before" + (f", stopping at {a.budget:,}" if a.budget and a.budget < most else "") + ".")
    if a.dry_run or not want:
        return 0
    if not a.yes:
        from .oddsbudget import load
        log(f"The month has {load().remaining:,} credits left.")
        if str(ask("Spend them? [y/N] ")).strip().lower() not in ("y", "yes"):
            log("Nothing was spent.")
            return 0
    indexes, spent, missed = buy(a.sport, want, tix, a.budget, log)
    rows, without = replay(tix, indexes)
    for line in report(a.sport, tix, rows, without, missed, spent):
        log(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
