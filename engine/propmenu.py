"""What the books posted for each game a league's prop pulls bought.

Written 2026-11-14 for college basketball. Its board priced no player props
for two days, and telling "we did not buy" from "we bought and the books had
posted nothing" took a command on the box (runbook PL): the pacer's
decisions are private, and the board's own odds line says only how many
props matched. Ethan's run showed the second: Saturday's 7am pull bought
five games and the books had posted player markets on one of them, ladders
only, where Friday's 6pm pull found them on all five.

This reads the paid pulls' own cached payloads (the files
`oddsapi.fetch_event_odds` writes) and says, per game, how many books
answered, how many standard player markets and how many ladders they
carried, and when the pull was made: a fact about the books' menus, never a
price, so the public board can carry it. A week of these says whether a
league's morning pull buys anything.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import time

#: A pull older than this is about another day's games.
MAX_AGE_H = 20
#: A game whose tip is this far past is over; its menu says nothing now.
PAST_TIP_H = 6
#: At most this many games on the board.
MAX_ROWS = 12


def _tip(raw) -> _dt.datetime | None:
    try:
        return _dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None


def census(sport: str, now: float | None = None, cache_dir: str | None = None) -> list[dict]:
    """One row per game bought in the last MAX_AGE_H hours whose tip is not
    long past, newest pull per game, soonest tip first."""
    from .sources.oddsapi import event_pulls
    now = time.time() if now is None else float(now)
    newest: dict = {}
    # Off the pulls' names (`oddsapi.event_pulls`), never a listing of the paid cache: that listing was nearly all of
    # the 33 seconds the college board spent here on the morning of 28 December. A second's room on the age, which is
    # judged below on the pull's own.
    for path in event_pulls(sport, since=now - MAX_AGE_H * 3600 - 1, cache_dir=cache_dir):
        try:
            mtime = os.path.getmtime(path)
        except OSError:
            continue
        if now - mtime > MAX_AGE_H * 3600:
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        tip = _tip(data.get("commence_time"))
        if tip is not None and tip.timestamp() < now - PAST_TIP_H * 3600:
            continue
        key = (data.get("away_team") or "", data.get("home_team") or "")
        if key in newest and newest[key][0] >= mtime:
            continue
        newest[key] = (mtime, data, tip)
    rows = []
    for (away, home), (mtime, data, tip) in newest.items():
        books = data.get("bookmakers") or []
        keys = {str(m.get("key") or "") for b in books for m in (b.get("markets") or [])}
        player = {k for k in keys if k.startswith(("player_", "batter_", "pitcher_"))}
        ladders = {k for k in player if k.endswith("_alternate")}
        mains = player - ladders
        said = ("player props and ladders" if mains and ladders else
                "player props" if mains else
                "ladders only" if ladders else "no player markets")
        row = {"game": f"{away} @ {home}",
               "tip": tip.strftime("%Y-%m-%dT%H:%MZ") if tip else None,
               "pulled": _dt.datetime.fromtimestamp(mtime, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
               "books": len(books), "player_markets": len(mains), "ladders": len(ladders),
               "posted": said}
        if mains:
            row.update(sides(books, mains))
        rows.append(row)
    rows.sort(key=lambda r: (r["tip"] or "9999", r["game"]))
    return rows[:MAX_ROWS]


def sides(books: list, mains: set) -> dict:
    """How many of a game's standard player props the books quoted on BOTH sides (an Over and an Under at one
    number, at one book) and how many on one side only, and each book's own count: ``{"both_sides": n,
    "one_side": n, "by_book": {book: {"both": n, "over_only": n, "under_only": n}},
    "by_market": {market: {"both": n, "one_side": n}}}``.

    WHY (9 December 2026, the owner: college basketball "is not getting any most likely picks or game report
    picks or parlays"). The 7am pull matched 113 of the college board's props to a book's quote and 15 of them
    to a quote on both sides; a prop with no two-sided quote is "no real book price" to the board
    (`nba_build.best_two_way`) and is never a pick. Whether the other 98 were the books posting one side or our
    pairing losing the other could only be read on the box. A count of sides, never a number or its odds."""
    props: dict = {}
    by_book: dict = {}
    for b in books:
        name = str(b.get("title") or b.get("key") or "?")
        for m in b.get("markets") or []:
            market = str(m.get("key") or "")
            if market not in mains:
                continue
            seen: dict = {}
            for o in m.get("outcomes") or []:
                who, point = o.get("description"), o.get("point")
                side = str(o.get("name") or "").strip().lower()
                if not who or point is None or side not in ("over", "under"):
                    continue
                try:
                    seen.setdefault((str(who), float(point)), set()).add(side)
                except (TypeError, ValueError):
                    continue
            tally = by_book.setdefault(name, {"both": 0, "over_only": 0, "under_only": 0})
            for (who, _point), got in seen.items():
                two = len(got) == 2
                tally["both" if two else "over_only" if "over" in got else "under_only"] += 1
                props[(who, market)] = props.get((who, market), False) or two
    both = sum(1 for v in props.values() if v)
    # PER MARKET (14 December 2026, the owner: "every game report and all parlays and all picks is either just
    # rebounds or assists or steals"): 18 of the NBA's three-point props reached the board on 11 games, where every
    # rostered man's threes are projected. Whether the books quoted the rest on one side only, or not at all, is this
    # count's to say, market by market, from the public board.
    by_market: dict = {}
    for (_who, market), two in props.items():
        t = by_market.setdefault(market, {"both": 0, "one_side": 0})
        t["both" if two else "one_side"] += 1
    return {"both_sides": both, "one_side": len(props) - both,
            "by_book": {k: v for k, v in sorted(by_book.items()) if any(v.values())},
            "by_market": dict(sorted(by_market.items()))}


def summary(rows: list[dict]) -> str:
    """One line: how many bought games carried what."""
    if not rows:
        return "no paid prop pull in the last day"
    with_props = sum(1 for r in rows if r["player_markets"])
    ladders = sum(1 for r in rows if r["ladders"] and not r["player_markets"])
    line = (f"{len(rows)} game(s) bought: {with_props} with player props, {ladders} with ladders only, "
            f"{len(rows) - with_props - ladders} with none")
    both = sum(int(r.get("both_sides") or 0) for r in rows)
    one = sum(int(r.get("one_side") or 0) for r in rows)
    if both or one:
        line += f"; {both} prop(s) quoted on both sides, {one} on one side only"
    return line
