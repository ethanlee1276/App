"""The parlay checker's live line: what every book shows for each leg right
now, at the slip's own number, and where the leg's game stands.

Ethan, 2026-10-12: "Obv make sure we are also pulling live line for the
picks that the user puts in the parlay checker".

WHAT "LIVE" MEANS HERE, AND WHAT IT COSTS — nothing new is bought.

* THE PRICE. Every book's quote at the slip's exact number, off the
  private board: each prop row's main line from every book (`all_lines`)
  and the alternate ladders (`alt_lines`), which every public copy and
  Ask's own copy drop (engine/served). That is the latest paid pull, and
  the pacer (engine/oddsbudget) re-prices the NFL through game day — its
  touchpoints, three hours out, at inactives and in the last half hour —
  so the leg says when its price was pulled rather than calling an hour-
  old number "live". A side or a total reads its own game card: the best
  price each side has, the book posting it, the margin taken out.
* THE GAME. State, score and clock from the twelve-second scoreboard
  (`web/data/live_{league}.json`, livescore_build) and each player's line
  from the game's deep file (`web/data/pbp/{league}_{event}.json`), both
  keyless reads the live loop already makes. A leg whose game is over is
  settled off the box score; one in progress says where it stands; an
  over already past its number has won, and an under past it has lost,
  whatever the clock says.

A PROP IN PLAY GETS ITS LIVE CHANCE from engine/proplive (2026-10-12,
Ethan: "live chances for props mid game ... for all sports"): this module
hands it the share of regulation left (`share_left`, the scoreboard's own
clock) and, for baseball, the situation liveprops reads (`situation`).
A moneyline in play reads the live win probability the scoreboard
already carries (engine/livewp).

EVERY LEAGUE THE GRADER READS. Football and basketball come off the
twelve-second loop's scoreboard and deep files; hockey's scores off the
same loop and its skaters' lines off `live_nhl_box.json`, which the loop
writes from the league's own box score (ESPN's hockey box has never been
verified here); baseball off `live_mlb.json` and its deep files, which
live_build writes on its own clock.

Pure assembly over data the caller hands in or files the live loop
writes; the paths are module-level so the suite points them at a temp
directory and never reads the box it runs on.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
#: Where livescore_build writes the scoreboard and the deep files.
FAST_DIR = ROOT / "web" / "data"
#: The leagues the twelve-second loop covers (livescore_build), and
#: baseball's own fast file (live_build).
FAST_LEAGUES = ("nfl", "cfb", "nba", "wnba", "nhl", "cbb")
MLB_FILE = "live_mlb.json"
#: Hockey's skaters, off the league's own box score (livescore_build
#: `nhl_box_pass`), keyed AWAY@HOME in the board's codes.
NHL_BOX_FILE = "live_nhl_box.json"
#: A scoreboard older than this is a stopped loop, not a quiet night — the
#: launcher rewrites it every three minutes even when nothing is on
#: (engine/livepicks.FAST_FRESH_S, the same bar).
FAST_FRESH_S = 15 * 60
#: Books listed per leg, best price first.
MAX_BOOKS = 8
#: The most numbers one read of a player's ladder prices (`ladder_prices`): a slider's range is a few dozen.
LADDER_MAX = 80

#: A leg's number in the box score, by our market key: the stats summed.
#: Football reads `nflpreseason.BOX_MARKETS` (carries are rushing
#: attempts); an anytime touchdown counts rushing and receiving scores,
#: which is what the box carries. A market not here gets no progress.
BOX_STAT = {
    "pass_yds": ("pass_yds",), "pass_td": ("pass_td",), "pass_att": ("pass_att",),
    "pass_cmp": ("pass_cmp",), "pass_int": ("pass_int",), "rush_yds": ("rush_yds",),
    "rush_att": ("carries",), "rec_yds": ("rec_yds",), "receptions": ("receptions",),
    "rush_rec_yds": ("rush_yds", "rec_yds"), "pass_rush_yds": ("pass_yds", "rush_yds"),
    "anytime_td": ("rush_td", "rec_td"),
    "pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "fg3m": ("fg3m",),
    "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"),
    "reb_ast": ("reb", "ast"), "stl": ("stl",), "blk": ("blk",), "tov": ("tov",),
    "fgm": ("fgm",), "ftm": ("ftm",), "stl_blk": ("stl", "blk"),
    # Hockey: engine/sources/nhldata.parse_boxscore's keys. A goalie's
    # saves are his own row's.
    "sog": ("sog",), "points": ("points",), "goals": ("goals",), "assists": ("assists",),
    "blocks": ("blocks",), "saves": ("saves",), "anytime_goal": ("goals",),
    # Baseball: engine/mlb/livestats.box_rows. A pitcher's outs come off
    # his innings ("6.1" is nineteen), below.
    "hits": ("hits",), "total_bases": ("total_bases",), "home_runs": ("home_runs",),
    "strikeouts": ("strikeouts",), "outs": ("outs",),
}

GAME_MARKETS = ("moneyline", "spread", "total")
SCORER_MARKETS = ("anytime_td", "anytime_goal")


def _num(v, default=None):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    return f if f == f else default


def _odds(v) -> int:
    o = int(_num(v, 0) or 0)
    return o if 100 <= abs(o) <= 100000 else 0


def _key(name) -> str:
    from .teammates import _norm
    return _norm(name)


def _iso(ts) -> str | None:
    """An epoch stamp as UTC ISO — the page ages it to the second."""
    t = _num(ts)
    if not t or t <= 0:
        return None
    return (_dt.datetime.fromtimestamp(t, _dt.timezone.utc).isoformat(timespec="seconds")
            .replace("+00:00", "Z"))


def _sharp(book: str) -> bool:
    from .odds import is_sharp_book
    return is_sharp_book(book)


# ---- the price ---------------------------------------------------------------
def quote_index(board: dict) -> dict:
    """``{(player key, market): {"quotes": [(line, book, over, under)],
    "line", "side"}}`` — every book's number on every prop row, main line
    and ladder (a book that hangs one number on both is listed twice, once
    for each). Built once per write of a board (askbot.board_at), BEFORE
    Ask's copy drops the ladders; small, because it keeps the numbers and
    nothing else. A scorer row on the touchdown field adds its own quote."""
    out: dict = {}

    def entry(r):
        return out.setdefault((_key(r.get("player")), r.get("market")),
                              {"quotes": {}, "line": _num(r.get("line")),
                               "side": str(r.get("side") or "").lower()})

    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict) or not r.get("player") or not r.get("market"):
            continue
        e = entry(r)
        # A BOOK'S MAIN LINE AND A RUNG OF ITS LADDER AT THE SAME NUMBER ARE TWO
        # QUOTES (step AAF, 2026-11-21). They were filed under one key, the
        # ladder's last, and a ladder is mostly the over alone ("5+ receptions"),
        # so the main line's under was overwritten by nothing: an under at a
        # number its book also laddered showed no book at all. Found while
        # reading why 35 of the NFL's 165 parlay legs had no book at their
        # number (the one-book line, 20 November); true of a slip's live
        # prices too. Each is kept, and within one of them each side keeps its
        # better price.
        for ladder, lines in ((False, r.get("all_lines")), (True, r.get("alt_lines"))):
            for q in lines or []:
                if not isinstance(q, dict):
                    continue
                book, line = str(q.get("book") or ""), _num(q.get("line"))
                if not book or book.lower() == "proxy" or line is None:
                    continue
                over, under = _odds(q.get("over_odds")), _odds(q.get("under_odds"))
                if not (over or under):
                    continue
                k = (book.lower(), line, ladder)
                was = e["quotes"].get(k)
                if was:
                    over, under = _keep(over, was[2]), _keep(under, was[3])
                e["quotes"][k] = (line, book, over, under)
    for shelf in ("td_field", "longshot_watch", "long_shots"):
        for r in (board or {}).get(shelf) or []:
            if not isinstance(r, dict) or not r.get("player"):
                continue
            r = dict(r, market=r.get("market") or "anytime_td")
            if r["market"] not in SCORER_MARKETS or not _odds(r.get("odds")) or not r.get("book"):
                continue
            e = entry(r)
            e["quotes"].setdefault((str(r["book"]).lower(), 0.5, False), (0.5, str(r["book"]), _odds(r["odds"]), 0))
    for e in out.values():
        e["quotes"] = list(e["quotes"].values())
    return out


def _board_stamp(board: dict | None, game: bool) -> str | None:
    """When the board's prices were pulled: the props' pull, or the game
    lines' own clock where the build stamped one (nfl_build: the two pulls
    are hours apart on a cheap cycle)."""
    st = (board or {}).get("odds_status") or {}
    ts = (st.get("lines_priced_at") or st.get("priced_at")) if game else st.get("priced_at")
    return _iso(ts)


def _better(a: int, b: int) -> bool:
    """Is American price ``a`` better for the bettor than ``b``?"""
    from .slipgrade import to_decimal
    da, db = to_decimal(a), to_decimal(b)
    return bool(da and db and da > db + 1e-9)


def _keep(a: int, b: int) -> int:
    """The better of two prices for one side, or the one there is (0: neither)."""
    if not a or not b:
        return a or b
    return a if _better(a, b) else b


def leg_prices(leg: dict, index: dict | None, board: dict | None = None) -> dict | None:
    """What the books show for this leg right now, at its own number:
    every book's price best first, the best and who has it, the market's
    chance with the margin taken out, where the main line sits now, and
    when it was pulled. None when we hold no price for it."""
    market = leg.get("market")
    if market in GAME_MARKETS:
        return _game_prices(leg, board)
    e = (index or {}).get((_key(leg.get("player")), market))
    if not e:
        return None
    side = leg.get("side")
    under = side in ("under", "no")
    line = 0.5 if market in SCORER_MARKETS else _num(leg.get("line"))
    if line is None:
        return None
    at = [q for q in e["quotes"] if abs(q[0] - line) < 0.01]
    from .odds import devig_two_way
    bettable, fairs, theirs = {}, [], {}
    for _line, book, over, und in at:
        mine = und if under else over
        other = over if under else und
        if over and und:
            f_over, f_under = devig_two_way(over, und)
            if 0.0 < f_over < 1.0:
                fairs.append(f_under if under else f_over)
        if mine and not _sharp(book):
            if book not in bettable or _better(mine, bettable[book]):
                bettable[book] = mine
        if other and not _sharp(book):
            if book not in theirs or _better(other, theirs[book]):
                theirs[book] = other
    books = sorted(({"book": b, "odds": o} for b, o in bettable.items()),
                   key=lambda x: (-_decimal(x["odds"]), x["book"]))
    # An entry pulled for this slip alone (engine/slipodds) carries its own
    # stamp; the board's entries share the pull's.
    out = {"books": books[:MAX_BOOKS], "n": len(books),
           "fair": round(statistics.median(fairs), 4) if fairs else None,
           "as_of": e.get("as_of") or _board_stamp(board, game=False), "any": bool(e["quotes"])}
    if theirs:
        # THE OTHER SIDE AT THE SAME NUMBER, best price first — what a
        # hedge on this leg would be placed at (slipgrade.hedge).
        b, o = max(theirs.items(), key=lambda kv: (_decimal(kv[1]), kv[0]))
        out["other"] = {"book": b, "odds": o}
    if books:
        out["best"], out["book"] = books[0]["odds"], books[0]["book"]
        yours = _odds(leg.get("odds"))
        if yours:
            out["beats_yours"] = _better(books[0]["odds"], yours)
    main = e.get("line")
    if main is not None and market not in SCORER_MARKETS and abs(main - line) >= 0.01:
        out["main_line"] = main
    return out


def ladder_prices(index: dict | None, board: dict | None, player: str, market: str, lo, hi) -> dict | None:
    """What the books show at every number from ``lo`` to ``hi``, a whole number apart, both sides, for one
    player's market: the player page's line slider (step AEY, 25 November 2026). Ethan, circling a player
    page's market chips: "we should be able too adjust the lines and numbers with a slide or something so
    users can see different lines".

    Each number is `leg_prices`' reading, the parlay checker's own: the bettable books best first, how many,
    the market's chance with the margin out where a book hangs both sides, and the other side's best. A
    number no book hangs is left out, so the page says so. No chance of ours at another number: the pick's
    own chance is on the card, and a number away from it is read here as the books price it, nothing more.
    None when we hold no price for the player's market, or the range is not one."""
    if market in GAME_MARKETS:
        return None
    lo, hi = _num(lo), _num(hi)
    if lo is None or hi is None or lo < 0 or hi < lo or hi - lo + 1 > LADDER_MAX:
        return None
    e = (index or {}).get((_key(player), market))
    if not e:
        return None
    lines = []
    for i in range(int(round(hi - lo)) + 1):
        line = round(lo + i, 2)
        at = {"line": line}
        for side in ("over", "under"):
            got = leg_prices({"player": player, "market": market, "side": side, "line": line}, index, board)
            if got and got.get("books"):
                at[side] = {k: got[k] for k in ("books", "n", "fair", "best", "book") if k in got}
        if len(at) > 1:
            lines.append(at)
    return {"player": player, "market": market, "line": e.get("line"), "side": e.get("side"),
            "as_of": _board_stamp(board, game=False), "lines": lines}


def _decimal(odds) -> float:
    from .slipgrade import to_decimal
    return to_decimal(odds) or 0.0


def _game_prices(leg: dict, board: dict | None) -> dict | None:
    """A side or a total off its own game card: the best price the leg's
    side has, the book posting it, and the card's chance with the margin
    out. A card only carries each side's best book (gamebets.attach_books),
    so it lists one."""
    r = leg.get("row") or {}
    if not r or leg.get("found") == "game_read":
        # A side or a total read off the board (engine/slipgame) carries no
        # card of a book's prices — its row is our model's, not a quote.
        return None
    market, team = leg.get("market"), leg.get("team") or ""
    picked = r.get("team") or r.get("pick") or ""
    if market == "total":
        same = str(r.get("side") or "").lower() == leg.get("side")
        odds = r.get("odds") if same else r.get("other_odds")
        book = r.get("over_book") if leg.get("side") == "over" else r.get("under_book")
        book = book or (r.get("book") if same else "")
    elif market == "moneyline":
        home = team == r.get("home")
        odds = r.get("home_odds") if home else r.get("away_odds")
        if not _odds(odds):
            odds = r.get("odds") if picked == team else None
        book = (r.get("home_book") if home else r.get("away_book")) or (r.get("book") if picked == team else "")
        same = picked == team
    else:
        same = picked == team
        odds = r.get("odds") if same else r.get("other_odds")
        book = (r.get("home_book") if team == r.get("home") else r.get("away_book")) or (r.get("book") if same else "")
    fair = _num(r.get("fair_prob"))
    odds = _odds(odds)
    if not odds and fair is None:
        return None
    out = {"books": [{"book": str(book or ""), "odds": odds}] if odds else [], "n": 1 if odds else 0,
           "fair": None if fair is None or r.get("has_market") is False else round(fair if same else 1 - fair, 4),
           "as_of": _board_stamp(board, game=True), "any": bool(odds)}
    other = _game_other(leg, r, same)
    if other:
        out["other"] = other
    if odds:
        out["best"], out["book"] = odds, str(book or "")
        yours = _odds(leg.get("odds"))
        if yours:
            out["beats_yours"] = _better(odds, yours)
    if r.get("price_stale"):
        out["stale"] = True
    return out


def _game_other(leg: dict, r: dict, same: bool) -> dict | None:
    """The other side of a side or a total off its game card, for a hedge:
    the other team's moneyline, the other side of the spread, the other
    side of the total — the card's own best price for it."""
    market = leg.get("market")
    if market == "moneyline":
        home = (leg.get("team") or "") == r.get("home")
        odds = r.get("away_odds") if home else r.get("home_odds")
        book = r.get("away_book") if home else r.get("home_book")
        if not _odds(odds):
            odds = r.get("other_odds") if same else r.get("odds")
            book = book or ("" if same else r.get("book"))
    elif market == "total":
        odds = r.get("other_odds") if same else r.get("odds")
        book = (r.get("under_book") if leg.get("side") == "over" else r.get("over_book")) \
            or ("" if same else r.get("book"))
    else:
        odds = r.get("other_odds") if same else r.get("odds")
        book = (r.get("away_book") if (leg.get("team") or "") == r.get("home") else r.get("home_book")) \
            or ("" if same else r.get("book"))
    odds = _odds(odds)
    return {"book": str(book or ""), "odds": odds} if odds else None


# ---- the game ----------------------------------------------------------------
_FILES: dict = {}
#: The live files kept parsed (`_read`), the one read longest ago dropped first. A night of college basketball follows
#: more games than the 64 this held until 8 December 2026, and it was emptied whole when one more came: every game's
#: box file was then parsed again on the next read of the Live tab's report bets (engine/reportlive), the finished
#: games' too, while the member waited ("it takes forever for the parlays too actually load up on the screen").
FILES_KEPT = 240
#: What a game's deep file is kept for here: its box rows, whether they were written after the game ended
#: (`_whole_box`), and baseball's man at the plate (`_mlb_situation`). The plays, drives and team box it also carries
#: are the game page's, and are not held in memory for this.
DEEP_KEYS = ("players", "current", "live")

#: HE DID NOT PLAY (29 December 2026). A finished game's absent man read "not in the box score" and his ticket went on
#: waiting for the official result with every other leg of it in. These leagues' box scores list every man who played,
#: so one in nobody's line sat out: his leg comes off the ticket, as the record takes it off (engine/ledger's no-show
#: sweep, parlayledger._grade_ticket) and a book does. Our spelling of a man is his box score's (his games are read off
#: the same feed): so it was for all 268 NBA, NHL and college players in the record of 28 December.
SAT_OUT_LEAGUES = ("nba", "wnba", "cbb", "nhl", "mlb")
SAT_OUT_NOTE = "did not play: leg removed"
#: A side with fewer men than this in the box score is one still landing (engine/ledger.SAT_OUT_BOX, the record's bar).
BOX_SIDE = 5
#: Football's box score lists only the men with a stat, so an absent one may have played: the record waits for the file
#: that says (engine/ledger._absent_player_verdict), and the leg says what it waits for.
NO_STAT_NOTE = {"nfl": "no stat line: settles when the snap counts are in",
                "cfb": "no stat line: settles when the official stats are in"}


def _read(path: Path, keep: tuple | None = None):
    """A JSON file, parsed once per write of it; with ``keep``, only those keys of it are held (each path is read
    with one ``keep``)."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    stamp = (st.st_mtime_ns, st.st_size)
    key = str(path)
    hit = _FILES.get(key)
    if hit and hit[0] == stamp:
        # Read again: last to be dropped (a dict keeps its order of entry).
        _FILES[key] = _FILES.pop(key, hit)
        return hit[1]
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if keep and isinstance(data, dict):
        data = {k: data[k] for k in keep if k in data}
    _FILES.pop(key, None)
    while len(_FILES) >= FILES_KEPT:
        try:
            _FILES.pop(next(iter(_FILES)))
        except (StopIteration, KeyError, RuntimeError):
            break
    _FILES[key] = (stamp, data)
    return data


def _fresh(doc: dict | None, path: Path, now: float) -> bool:
    try:
        age = now - os.stat(path).st_mtime
    except OSError:
        return False
    return isinstance(doc, dict) and age <= FAST_FRESH_S


def _teams(leg: dict) -> set:
    """Every name the leg's game might go by on the scoreboard: its row's
    two teams, else the leg's team and opponent, and the card's game label
    ("BUF @ LA", the board's codes) beside them — the label is what a slip
    saved to My Bets still carries a day later, when the board that priced
    it has moved on to the next slate."""
    r = leg.get("row") or {}
    got = {r.get("home"), r.get("away")} - {None, ""}
    if not got:
        got = {leg.get("team") or r.get("team"), leg.get("opponent") or r.get("opponent")} - {None, ""}
        away, at, home = str(leg.get("game") or "").partition(" @ ")
        if at and away.strip() and home.strip():
            got |= {away.strip(), home.strip()}
    return {str(t) for t in got}


def _clock(live: dict, league: str = "") -> str:
    st = live.get("state")
    if st == "final":
        return "Final"
    if st != "live":
        return ""
    detail = str(live.get("detail") or "").strip()
    if detail:
        return detail
    period, clock = live.get("period"), str(live.get("clock") or "").strip()
    if league == "mlb":
        # Baseball's period is already the words ("Top 5th"); the outs
        # are the clock it has.
        outs = live.get("outs")
        return " · ".join(x for x in (str(period or ""),
                                      f"{outs} out" if outs is not None else "") if x)
    mark = "P" if league == "nhl" else "Q"
    label = (str(period) if str(period or "")[:1].isalpha() else f"{mark}{period}") if period else ""
    return " ".join(x for x in (label, clock) if x)


def live_state(leg: dict, fast_dir=None, now: float | None = None) -> dict | None:
    """Where the leg's game stands, off the live loop's own files: the
    state, the score and the clock; for a prop, his number so far from the
    box score; and the leg's result once it has one — an over past its
    number has won and an under past it has lost, live or final. None when
    the league has no fast loop, the loop has stopped, or the game is not
    on it."""
    league = leg.get("league") or leg.get("sport") or ""
    if league == "ufc":
        # A fight, off the live fight feed (engine/slipfight).
        from .slipfight import live_state as _fight
        return _fight(leg, fast_dir, now)
    if league not in FAST_LEAGUES and league != "mlb":
        return None
    now = time.time() if now is None else now
    base = Path(fast_dir or FAST_DIR)
    path = base / (MLB_FILE if league == "mlb" else f"live_{league}.json")
    doc = _read(path)
    if not _fresh(doc, path, now):
        return None
    teams = _teams(leg)
    if not teams:
        return None
    game, same = None, 0
    for g in doc.get("games") or []:
        sides = {str(g.get("home") or ""), str(g.get("away") or "")}
        # Both teams where the leg names two or more, its one team where it
        # names one — a name the scoreboard does not use (the slip's own
        # "Rams") is one of several, never the only one asked for.
        if len(teams & sides) >= min(2, len(teams)):
            same += 1
            # A doubleheader names the same pair twice: the one being
            # played (or the later final) is the leg's.
            if game is None or (g.get("live") or {}).get("state") == "live":
                game = g
    if game is None:
        return None
    live = game.get("live") or {}
    state = str(live.get("state") or "")
    out = {"state": state, "home": game.get("home"), "away": game.get("away"),
           "home_score": live.get("home_score"), "away_score": live.get("away_score"),
           "clock": _clock(live, league), "start": live.get("start_time")}
    if state not in ("live", "final"):
        return out
    if state == "live":
        # What the live chance divides (engine/proplive): the clock's
        # share of regulation, or baseball's inning and outs.
        out["period"], out["clock_raw"] = live.get("period"), live.get("clock")
        from .proplive import share_left
        f = share_left(league, live)
        if f is not None:
            out["share_left"] = round(f, 4)
    market = leg.get("market")
    if market in GAME_MARKETS:
        out.update(_game_result(leg, game, live))
        return out
    keys = BOX_STAT.get(market)
    if not keys:
        return out
    # The box's own spelling of him, or a slip's words for a man we could not name (engine/slipgrade's row has ours).
    ours = league in SAT_OUT_LEAGUES and bool((leg.get("row") or {}).get("player"))
    if league == "nhl":
        deep = _nhl_box(base, game, now)
    else:
        key = game.get("game_pk") if league == "mlb" else game.get("event_id")
        deep = _read(base / "pbp" / f"{league}_{key}.json", DEEP_KEYS)
    row, maybe = _player_row(deep, leg.get("player"), ours)
    if row is None:
        out["note"] = "not in the box score yet" if state == "live" else "not in the box score"
        # One game of the pair on the scoreboard: a man who sat out a doubleheader's first may play its second.
        if state == "final" and same == 1 and not maybe and _whole_box(deep):
            if ours:
                out.update(result="void", note=SAT_OUT_NOTE)
            elif league in NO_STAT_NOTE:
                out["note"] = NO_STAT_NOTE[league]
        return out
    stats = row.get("stats") or {}
    if league == "mlb":
        out["situation"] = _mlb_situation(deep, leg, game, live)
    if "outs" in keys and "outs" not in stats:
        stats = dict(stats, outs=_ip_outs(stats.get("ip")))
    cur = sum(_num(stats.get(k), 0.0) for k in keys)
    out["current"] = round(cur, 1)
    line = 0.5 if market in SCORER_MARKETS else _num(leg.get("line"))
    if line is not None:
        out["result"] = _prop_result(leg.get("side"), line, cur, state)
    return out


def room_tickets(tickets, league: str, home: str, away: str, fast_dir=None,
                 now: float | None = None) -> list:
    """Each saved ticket's legs in ONE game, with where each stands off the
    box (``live_state``): the score's state, his number so far, won or
    lost. The free half of following a slip, for the game chat's "Your
    tickets" (js/chat.js chatDrawTix) — none of the chance, the hedge or
    the cash-out, which are the membership's (server ``_ask_track``)."""
    out = []
    for t in (tickets or [])[:10]:
        if not isinstance(t, dict):
            continue
        legs = []
        all_legs = [x for x in (t.get("legs") or [])[:12] if isinstance(x, dict)]
        for leg in all_legs:
            if str(leg.get("league") or leg.get("sport") or "").lower() != league:
                continue
            if not (_teams(leg) & {home, away}):
                continue
            # A slip read writes OVER as often as over; the result reads lower.
            side = str(leg.get("side") or "").lower()
            st = live_state(dict(leg, league=league, side=side), fast_dir, now) or {}
            if st.get("home") and {st.get("home"), st.get("away")} != {home, away}:
                continue
            legs.append({"player": str(leg.get("player") or leg.get("team") or "")[:60],
                         "market": str(leg.get("market") or "")[:24], "side": str(leg.get("side") or "")[:8],
                         "line": _num(leg.get("line")), "current": st.get("current"),
                         "result": st.get("result"), "state": st.get("state") or "", "note": st.get("note") or ""})
        if legs:
            out.append({"id": str(t.get("id") or "")[:40], "desc": str(t.get("desc") or "")[:160],
                        "legs": legs, "of": len(all_legs)})
    return out


def _nhl_box(base: Path, game: dict, now: float | None = None) -> dict | None:
    """The hockey game's skater rows from the loop's own box file, in the
    shape `_player_stats` reads (a `players` list). A file the loop has
    stopped writing is no box at all."""
    path = Path(base) / NHL_BOX_FILE
    doc = _read(path)
    if not _fresh(doc, path, time.time() if now is None else now):
        return None
    key = f"{game.get('away')}@{game.get('home')}"
    for g in doc.get("games") or []:
        if isinstance(g, dict) and f"{g.get('away')}@{g.get('home')}" == key:
            return g
    return None


def _ip_outs(ip) -> float:
    """Outs recorded off innings pitched as the box writes them: "6.1" is
    six innings and one out, nineteen outs — not 6.1 of anything."""
    txt = str(ip or "").strip()
    if not txt:
        return 0.0
    whole, _, part = txt.partition(".")
    try:
        return float(int(whole or 0) * 3 + int(part or 0))
    except ValueError:
        return 0.0


def _mlb_situation(deep, leg: dict, game: dict, live: dict) -> dict:
    """What engine/mlb/liveprops needs for this leg: his lineup spot, the
    spot of the man at the plate, outs, which side he is on, and for a
    pitcher whether he is still on the mound and how many he has faced.
    Every field is optional; proplive refuses what it cannot price."""
    from .sources.oddsapi import normalize_name
    rows = (deep or {}).get("players") or []
    want = normalize_name(leg.get("player") or "")
    me = next((p for p in rows if isinstance(p, dict)
               and normalize_name(p.get("player") or "") == want), {}) or {}
    batter = normalize_name(((deep or {}).get("current") or {}).get("batter") or "")
    up = next((p for p in rows if isinstance(p, dict) and batter
               and normalize_name(p.get("player") or "") == batter), {}) or {}
    team = str(me.get("team") or "")
    out = {"outs": live.get("outs"), "is_home": team == str(game.get("home") or "")}
    if me.get("spot"):
        out["spot"] = me["spot"]
    if up.get("spot") and str(up.get("team") or "") == team:
        out["batter_spot"] = up["spot"]
    elif team:
        # HIS TEAM IS IN THE FIELD, so the man at the plate is the other
        # side's and his spot says nothing about when this hitter is up.
        # His own side is due the spot after its last completed trip: the
        # team's plate appearances so far, round the nine (a pinch hitter
        # bats in the spot he took, so his trips count in it too).
        from .mlb import liveprops as lp
        due = lp.due_spot((p.get("stats") or {}).get("pa") for p in rows
                          if isinstance(p, dict) and str(p.get("team") or "") == team and p.get("spot"))
        if due:
            out["batter_spot"] = due
    if "on_mound" in me:
        out["on_mound"] = bool(me.get("on_mound"))
    bf = (me.get("stats") or {}).get("bf")
    if bf is not None:
        out["bf"] = bf
    return out


#: Short names that share fewer than three letters with the long one (`_one_first_name`).
SHORT_NAMES = {("mike", "michael"), ("jake", "jacob"), ("joe", "joseph"), ("joey", "joseph"), ("jack", "john"),
               ("jimmy", "james"), ("tom", "thomas"), ("tommy", "thomas"), ("teddy", "theodore"), ("chuck", "charles")}


def _one_first_name(a: str, b: str) -> bool:
    """Whether two first names with one initial can be one man's: an initial alone, one that starts the other ("Nic",
    "Nicolas"), three letters in common ("Nick", "Nicholas"), or a pair of SHORT_NAMES.

    29 December 2026: a slip's leg on Jalen Williams was read off Jaylin Williams' line on a night he sat out. On that
    week's rosters 55 pairs of team mates share a surname and an initial (one each in the NBA, the NHL and MLB, 18 in
    the NFL, 34 in college basketball): all 55 passed for one man, and five do now, none of them the first three
    leagues'. Of the 451 lines of two NFL rosters where a man goes by another first name than his legal one with the
    same initial, 422 are still known for his."""
    lead = os.path.commonprefix([a, b])
    return len(lead) >= min(3, len(a), len(b)) or (a, b) in SHORT_NAMES or (b, a) in SHORT_NAMES


def _player_row(deep, player, ours: bool = False) -> tuple:
    """``(his row of the deep file's box score or None, whether a row there
    might still be his)``, by name as the odds feed writes names
    (oddsapi.normalize_name: accents, suffixes, punctuation).

    A box that writes the short form ("C. McDavid" — the league's own
    hockey box, when the roster file that names him in full is missing)
    is matched on the first initial and the surname, and only when exactly
    one player in the box fits: two Smiths with one initial is a guess.
    Two first names written out have to be able to be one man's
    (`_one_first_name`).

    ``ours``: the name is the box's own spelling of him, so a first name
    the box writes out that is not his is somebody else's (29 December
    2026). Jalen Williams' leg was read off Jaylin Williams' line on any
    night he sat out and Jaylin played, nine of this season's games."""
    if not isinstance(deep, dict) or not player:
        return None, False
    from .sources.oddsapi import normalize_name
    want = normalize_name(player)
    rows = [p for p in deep.get("players") or [] if isinstance(p, dict)]
    for p in rows:
        if normalize_name(p.get("player") or "") == want:
            return p, False
    parts = want.split()
    # Our own mark on the second of two men with one name ("Elias Pettersson (D)", engine/nhlnames): the short form does
    # not say which of them it is.
    marked = ours and parts[-1:] != [] and parts[-1].startswith("(")
    if marked:
        parts = parts[:-1]
    if len(parts) < 2:
        return None, False
    first, last = parts[0][:1], parts[-1]
    fits = []
    for p in rows:
        got = normalize_name(p.get("player") or "").split()
        if len(got) >= 2 and got[-1] == last and got[0][:1] == first and (
                len(got[0]) == 1 if ours else _one_first_name(parts[0], got[0])):
            fits.append(p)
    return (fits[0], False) if len(fits) == 1 and not marked else (None, bool(fits))


def _player_stats(deep, player) -> dict | None:
    """The numbers on his row (`_player_row`), or None when no one row is his."""
    row, _maybe = _player_row(deep, player)
    return None if row is None else row.get("stats") or {}


def _whole_box(box) -> bool:
    """A finished game's whole box score: written after the game ended (a copy from its last minutes misses the man who
    came on in them) and with at least BOX_SIDE men on each side."""
    if not isinstance(box, dict) or (box.get("state") or (box.get("live") or {}).get("state")) != "final":
        return False
    sides: dict = {}
    for p in box.get("players") or []:
        side = str(p.get("side") or p.get("team") or "") if isinstance(p, dict) else ""
        if side:
            sides[side] = sides.get(side, 0) + 1
    return sum(n >= BOX_SIDE for n in sides.values()) >= 2


def _prop_result(side, line: float, cur: float, state: str) -> str | None:
    over = side in ("over", "yes")
    if cur > line:
        return "won" if over else "lost"      # past the number: settled either way
    if state != "final":
        return None
    if abs(cur - line) < 1e-9:
        return "push"
    return "lost" if over else "won"


def _game_result(leg: dict, game: dict, live: dict) -> dict:
    hs, as_ = _num(live.get("home_score")), _num(live.get("away_score"))
    if hs is None or as_ is None:
        return {}
    market, state = leg.get("market"), live.get("state")
    home = (leg.get("team") or "") == game.get("home")
    out: dict = {}
    if market == "total":
        tot = hs + as_
        out["current"] = tot
        line = _num(leg.get("line"))
        if line is not None:
            out["result"] = _prop_result(leg.get("side"), line, tot, state)
        return out
    margin = (hs - as_) if home else (as_ - hs)
    out["margin"] = margin
    if market == "spread":
        line = _num(leg.get("line"), 0.0)
        cover = margin + line
        out["cover_by"] = cover
        if state == "final":
            out["result"] = "won" if cover > 0 else "lost" if cover < 0 else "push"
        return out
    if state == "final":
        out["result"] = "won" if margin > 0 else "lost" if margin < 0 else "push"
        return out
    wp = live.get("win_prob") or {}
    p = _num(wp.get("home_win_prob"))
    if p is not None:
        out["win_prob"] = round(p if home else 1.0 - p, 4)
    return out


class Live:
    """What the grader asks per leg: ``prices(leg, board)`` and
    ``state(leg)``. The server builds one from the price indexes Ask's
    loader keeps (askbot.prices_at) and the live loop's directory; a test
    builds one from fixtures."""

    #: What a fresh pull for this slip did (engine/slipodds.FreshLive), for
    #: the card; None when nothing was pulled or asked for.
    report = None

    def __init__(self, indexes: dict | None = None, fast_dir=None, now: float | None = None):
        self.indexes = indexes or {}
        self.fast_dir = fast_dir
        self.now = now
        # A board with no book's price on any prop (a pull that did not
        # land, a quota spent) says nothing about one prop being taken
        # down; its props get no price line rather than that alarm.
        self.priced = {lg: any(e.get("quotes") for e in (idx or {}).values())
                       for lg, idx in self.indexes.items()}

    def prepare(self, legs: list, boards: dict) -> None:
        """Called once with every priced leg before any is asked about. The
        latest pull is all this class reads, so there is nothing to do;
        engine/slipodds.FreshLive buys a fresh price here on an upload."""

    def prices(self, leg: dict, board: dict | None = None) -> dict | None:
        league = leg.get("league") or ""
        if (league or leg.get("sport")) == "ufc":
            return None                  # no book's price index for a fight
        if leg.get("market") not in GAME_MARKETS and not self.priced.get(league):
            return None
        try:
            return leg_prices(leg, self.indexes.get(league), board)
        except Exception:                                      # noqa: BLE001
            return None

    def state(self, leg: dict) -> dict | None:
        try:
            return live_state(leg, self.fast_dir, self.now)
        except Exception:                                      # noqa: BLE001
            return None
