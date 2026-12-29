"""The game reports' parlays, followed while their games are played (20 November 2026).

Ethan, 2026-11-19: "do any other work and ideas you think will help the site in any way ... ive been coming up
with so many ideas and adding and you havent done any ideas. i just want some help", in the same message that
asks for the parlays to win. A member who played a report's ticket had nowhere to watch it. The Live tab follows
the Edge and Most Likely picks (engine/livepicks.TRACKER_CATEGORIES) and the slips a reader saved
(engine/sliplive.room_tickets); a game report's tickets were neither, so the one bet the site builds for every
game was the one it went quiet on at kickoff.

WHAT IT READS: nothing new is fetched or bought. The tickets are the board's own (`game_parlays`, where a started
game's stay as they stood before the start: engine/reportkeep). Each leg's number is engine/sliplive.live_state,
off the twelve-second scoreboard and the box files the live loop already writes, in every league that has them.

WHAT IT SAYS. For each game under way, and each one that has ended while its tickets are still on the board:
every posted ticket with its legs, the number each has so far, what each still needs in one plain line, and where
the ticket stands (alive with how many legs are in, down to its last leg, won, or lost at the first leg that
missed). A ticket held on paper is not a bet the site offers, so it is not listed.

A MEMBER'S, as the tickets are (`game_parlays` is a paid key, engine/gate): the server gates the endpoint, and a
reader without the membership is told how many tickets are being followed and nothing else (`counts`). Pure
assembly over boards and files the caller names; never raises out of `snapshot`.

EVERY BET A REPORT POSTED, NOT ONLY ITS TICKETS (7 December 2026). Ethan, on the Live tab during Texans at
Steelers: "the game report bets are not showing that they are all live and it's not showing them in parlay format
either so fix that". The tab's report panel listed the picks the record journals (engine/livepicks
REPORT_TRACKER_CATEGORIES), two of that game's, as rows like any other book's: the reads the record passes by (the
NFL's yardage picks, reportbets READ_ONLY) were nowhere, and the game's tickets were in another section near the
top of the tab. A followed game now carries the report's picks too (`picks`: the board's `report_bets`, each pick
once a game, a started game's as its report posted them before the start), each read off the same live files as a
ticket's leg, so the tab draws a game once: its score and clock, every pick the report posted with its number so
far, and every ticket leg by leg (js/report.js liveGameHTML).
"""
from __future__ import annotations

import datetime as _dt
import math
import re
import threading
import time

from . import gameparlays as GP
from . import reportbets as RB
from .slateday import baseball_day
from .sliplive import GAME_MARKETS, SCORER_MARKETS, live_state

#: The board's lists a game's posted tickets sit in, with the kind `gameparlays.card` titles each by, in the
#: order the live tracker lists them (the two-leg tickets lead: the likeliest to still be alive).
LISTS = (("twos", "two"), ("threes", "three"), ("scorers", "scorers"))
#: The live states a ticket is followed in.
FOLLOWED = ("live", "final")
#: EVERY BET FROM THE MOMENT IT IS POSTED (9 December 2026). Ethan: "every single bet that we give out and pick and
#: parlay that we give out on the site needs to be shown on the live page", and the SGPX parlays were not there. A game
#: the live scoreboard lists before its start (its state one of these) is followed too, as "upcoming": its report's
#: picks and tickets as they stand, each leg with its game's start, so the Live tab holds a bet from its posting to
#: its final, not only from the start.
UPCOMING = ("scheduled", "pre")
#: Seconds one snapshot is served for: the scoreboard it reads is written every twelve.
CACHE_S = 8.0
#: Seconds an answer past CACHE_S still answers at once, marked `kept`, while the next one is made behind it
#: (`snapshot`'s ``behind``); an older one is made while the member waits, as every one was before 8 December 2026.
STALE_S = 180.0

_CACHE: dict = {"at": 0.0, "key": None, "doc": None}
#: One making at a time: members who ask together for an answer nobody has made wait for one build, not one each.
_MAKING = threading.Lock()
#: What the makings cost and how often a kept answer was handed out (`status`, the heartbeat's "report_live").
_STATS: dict = {"made": 0, "kept": 0, "took_s": None, "at": None}


def _num(v) -> str:
    return f"{float(v):g}"


def left_the_page(start, now: float | None = None) -> bool:
    """Whether a FINISHED game's night is over: 5 AM Eastern after the slate day it started on (engine/slateday), the
    hour every board and tracker rolls at.

    A FINISHED TICKET LEAVES THE LIVE PAGE (22 December 2026). The owner, on a Monday night, over 48 finished NFL SGPX
    parlays of the weekend's games: "not being tracked live and not disappearing when the game is over". The NFL and
    college scoreboards list a whole week, so a game stayed followed until its week ended, while its box file is
    deleted 36 hours after its last write (livescore_build.PBP_MAX_AGE_S): past that every leg read "not in the box
    score" and every ticket "Alive: no leg in yet", for good. The night's own finals stay, folded, until this hour;
    the Record page has them graded after it. A start that will not read says nothing (False): the game stays."""
    try:
        began = _dt.datetime.fromisoformat(str(start or "").replace("Z", "+00:00"))
        if began.tzinfo is None:
            return False
        from zoneinfo import ZoneInfo
        et = ZoneInfo("America/New_York")
        at = _dt.datetime.fromtimestamp(time.time() if now is None else now, et)
        return baseball_day(at) > baseball_day(began.astimezone(et))
    except Exception:                                            # noqa: BLE001
        return False


def need_words(side: str, line, cur) -> str:
    """A leg in play, in one plain line: how many more an over needs, how many an under can still give up, or
    that it is already decided. A whole-number line pushes at the number, so an over needs one past it. The
    page's own words for a saved slip's leg (js/slip.js needWords), written here for the report's tickets."""
    try:
        line, cur = float(line), float(cur)
    except (TypeError, ValueError):
        return ""
    under = side in ("under", "no")
    if line == 0.5:
        if cur >= 1:
            return "Lost: one already" if under else "Done: has one"
        return "Holding: none yet" if under else "Needs one"
    first, last = math.floor(line) + 1, math.ceil(line) - 1     # the first number an over wins at, the last an under does
    if not under:
        return "Cleared" if cur >= first else f"Needs {_num(first - cur)} more"
    if cur == line:
        return "On the number: a push now, one more loses"
    return "Past the number" if cur > last else f"Can give up {_num(last - cur)} more"


#: A leg's results once it has one: a leg not among them is still to be decided. "void" is a man who did not play.
DECIDED = ("won", "lost", "push", "void")


def standing(legs: list, over: bool = False) -> dict:
    """Where a ticket stands from its legs' results: lost at the first leg that missed, won when every leg that
    counted is in, else alive with how many are in and how many are still to be decided. With ``over`` (every game of
    it has ended) a leg nothing has decided is waiting on the official box, and the words say so: "Alive" and "one
    leg to go" are for a ticket still being played, and ``over`` rides on it for the page's own count.

    A LEG WHOSE MAN DID NOT PLAY COMES OFF (29 December 2026; sliplive SAT_OUT_LEAGUES), and so does one that pushed:
    the ticket stands on the rest, and with fewer than two of them it is void, whatever the one left does. That is how
    the record grades it (parlayledger._grade_ticket); a book makes the one left a single bet, and the words say so."""
    res = [l.get("result") for l in legs]
    lost, won, push, sat = (res.count(r) for r in ("lost", "won", "push", "void"))
    left = sum(1 for r in res if r not in DECIDED)
    count = won + lost + left
    state = ("push" if push == len(legs) else "void" if count < 2 and push + sat else "lost" if lost
             else "alive" if left else "won")
    out = {"state": state, "won": won, "left": left, "of": len(legs)}
    if state == "void":
        out["words"] = ("Void: one leg left is no parlay, and a book settles it as a single bet" if count
                        else "Void: no leg left" if push else "Void: nobody on it played")
    elif state == "lost":
        miss = next(l for l in legs if l.get("result") == "lost")
        out["words"] = f"Lost: {miss.get('player') or 'a leg'} missed"
    elif state == "won":
        rest = "pushed or did not play" if push and sat else "did not play" if sat else "pushed"
        out["words"] = f"Won: {'both' if len(legs) == 2 else 'all ' + str(len(legs))} legs hit" if won == len(legs) \
            else f"Won: {won} of {len(legs)} legs hit, the other{'s' if push + sat > 1 else ''} {rest}"
    elif state == "push":
        out["words"] = "Every leg landed on its number: a push"
    elif over:
        out["over"] = True
        out["words"] = f"Over: {won} of {len(legs) - sat} legs in, waiting on the official result"
    elif left == 1 and len(legs) > 1:
        last = next(l for l in legs if l.get("result") not in DECIDED)
        out["words"] = f"One leg to go: {last.get('player') or 'the last one'}"
    else:
        out["words"] = f"Alive: {won} of {len(legs) - sat} legs in" if won else "Alive: no leg in yet"
    return out


def game_words(market: str, st: dict) -> str:
    """A game bet in play, in one plain line, off the score (sliplive._game_result): a side's margin, and for a
    spread whether it covers ("Up 3, covering by 0.5", "Down 4: needs 2 more to cover"); a moneyline's live chance
    to win where the scoreboard carries one. A total is a number like a prop's (`need_words`). "" with no score."""
    margin = st.get("margin")
    try:
        margin = float(margin)
    except (TypeError, ValueError):
        return ""
    where = f"Up {_num(margin)}" if margin > 0 else f"Down {_num(-margin)}" if margin < 0 else "Level"
    if market == "spread" and st.get("cover_by") is not None:
        cover = float(st["cover_by"])
        if cover > 0:
            return f"{where}, covering by {_num(cover)}"
        if cover == 0:
            return f"{where}: on the number, a push now"
        return f"{where}: needs {_num(math.floor(-cover) + 1)} more to cover"
    wp = st.get("win_prob")
    if market == "moneyline" and isinstance(wp, (int, float)):
        return f"{where}, {round(100 * float(wp))}% to win from here"
    return where


def _leg(sport: str, g: dict, raw: dict, said: dict, fast_dir, now) -> dict:
    market = raw.get("market")
    side = str(raw.get("side") or "").lower()
    # THE TEAM TOO (7 December 2026): a moneyline's or a spread's side is its club against the scoreboard's home
    # (sliplive._game_result); asked without it, every game leg was read as the road team's. The row's player says the
    # name is our own spelling of him, so a man in nobody's line of a finished game sat out (sliplive SAT_OUT_LEAGUES).
    st = live_state({"league": sport, "player": raw.get("player"), "team": raw.get("team"), "market": market,
                     "side": side, "line": raw.get("line"),
                     "row": {"home": g.get("home"), "away": g.get("away"), "player": raw.get("player")}},
                    fast_dir, now) or {}
    line = 0.5 if market in SCORER_MARKETS else raw.get("line")
    out = {"player": raw.get("player") or "", "team": raw.get("team") or "", "pick": said.get("pick") or "",
           "market": market or "", "side": side, "line": line}
    if raw.get("headshot"):
        out["headshot"] = raw["headshot"]
    if raw.get("_game_leg") or market in GAME_MARKETS:
        # A side or a total: the page draws its club's mark or the league's, not a face (js/report.js liveLegHTML).
        out["game_bet"] = True
    cur = st.get("current")
    if cur is not None:
        out["current"] = cur
        if st.get("state") == "live" and not st.get("result"):
            out["need"] = need_words(side, line, cur)
    elif market in GAME_MARKETS and st.get("state") == "live" and not st.get("result"):
        words = game_words(market, st)
        if words:
            out["need"] = words
    if st.get("result"):
        out["result"] = st["result"]
    if st.get("note"):
        out["note"] = st["note"]
    if st.get("state") in UPCOMING and st.get("start"):
        # Not started: when its game is (the page says it in the reader's own time).
        out["start"] = st["start"]
    return out


def _picks_by_game(board: dict | None) -> dict:
    """{"AWAY@HOME": the report's picks on that game}, off the board's `report_bets` (engine/reportbets.attach: each
    pick once a game, in the order its report shows them; a started game's as posted before the start)."""
    out: dict = {}
    for b in (board or {}).get(RB.KEY) or []:
        if not isinstance(b, dict) or not b.get("market"):
            continue
        away, home = b.get("away"), b.get("home")
        if not (away and home):
            a, at, h = str(b.get("game") or "").partition("@")
            away, home = away or (a if at else ""), home or (h if at else "")
        if away and home:
            out.setdefault(f"{away}@{home}", []).append(b)
    return out


def _pick(sport: str, g: dict, b: dict, fast_dir, now) -> dict:
    """One report pick in play, read as a ticket's leg is (`_leg`), with what a reader holding it wants beside
    it: where the report posted it ("Our picks", "Matchup read"…), its price, and whether it is a read the record
    passes by rather than a bet (reportbets READ_ONLY)."""
    market = str(b.get("market") or "")
    game_bet = b.get("kind") == "game" or market in GAME_MARKETS
    words = (str(b.get("pick_label") or "").strip() if game_bet else "") or GP.pick_words(b)
    if game_bet and b.get("team") and not words.startswith(str(b["team"])) and market != "total":
        words = f"{b['team']} {words}"
    if game_bet:
        # A spread's number with the site's own minus sign ("PIT −2.5"), as every other page prints it.
        words = re.sub(r"(?<![\w.])-(?=\d)", "\u2212", words)
    raw = dict(b, player=None if game_bet else b.get("player"))
    out = _leg(sport, g, raw, {"pick": words}, fast_dir, now)
    if out.get("result") == "void":
        out["note"] = "did not play: the bet is void"        # a pick on its own: no ticket to take a leg off
    if game_bet:
        out["player"] = ""
        out["game_bet"] = True
    src = RB.first_source(b)
    if src:
        out["source"] = RB.SOURCE_WORDS[src]
    if b.get("odds") not in (None, ""):
        out["odds"] = b["odds"]
    if b.get("read_only"):
        out["read_only"] = True
    return out


def game_tickets(sport: str, g: dict, fast_dir=None, now: float | None = None, picks=None) -> dict | None:
    """One game's posted tickets with each leg's live number, and the report's ``picks`` on it each read the same
    way (`_pick`; present when there are any), or None when the game is not on the live scoreboard, or has neither
    a posted ticket nor a pick. A game not started yet is "upcoming" (UPCOMING), with its ``start``."""
    if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
        return None
    picks = [b for b in picks or [] if isinstance(b, dict) and b.get("market")]
    if not picks and not any(g.get(key) for key, _kind in LISTS):
        return None
    st = live_state({"league": sport, "row": {"home": g["home"], "away": g["away"]}}, fast_dir, now) or {}
    if st.get("state") in UPCOMING:
        st = dict(st, state="upcoming")
    elif st.get("state") not in FOLLOWED:
        return None
    elif st["state"] == "final" and left_the_page(st.get("start"), now):
        return None
    tickets = []
    for key, kind in LISTS:
        for i, t in enumerate(g.get(key) or []):
            # Numbered among its own size: a game's three-leg touchdown parlays follow its pairs.
            like = [GP.is_td3(o) == GP.is_td3(t) for o in g[key]] if key == "scorers" else [True] * len(g[key])
            n = 1 + sum(like[:i]) if sum(like) > 1 else ""      # the only one of its kind has no number (GP.numbered)
            raw = [l for l in (t or {}).get("legs") or [] if isinstance(l, dict)]
            if not raw:
                continue
            said = GP.card(t, n, kind, sport)
            legs = [_leg(sport, g, l, c, fast_dir, now) for l, c in zip(raw, said["legs"])]
            tickets.append({"kind": kind, "title": said["title"], "chance": round(float(t.get("joint") or 0), 4),
                            "legs": legs, **standing(legs, st["state"] == "final")})
    rows = []
    for b in picks:
        try:
            rows.append(_pick(sport, g, b, fast_dir, now))
        except Exception as exc:                                 # noqa: BLE001
            print(f"  ⚠️ a report pick not read live for {sport} ({type(exc).__name__}: {exc})")
    if not tickets and not rows:
        return None
    out = {"away": g["away"], "home": g["home"], "date": g.get("date") or "", "state": st["state"],
           "clock": st.get("clock") or "", "away_score": st.get("away_score"), "home_score": st.get("home_score"),
           "tickets": tickets}
    if st["state"] == "upcoming" and st.get("start"):
        out["start"] = st["start"]
    if rows:
        out["picks"] = rows
    return out


def sgpx_tickets(sport: str, board: dict | None, fast_dir=None, now: float | None = None) -> dict | None:
    """THE SGPX PARLAYS, LIVE (engine/sgpx, step ACN): every posted SGPX ticket of the board, a window's and the
    day's, as one group the Live tab draws in its own panel (js/report.js liveSgpx), each leg read off its own
    game's live number, with that game ("AWAY@HOME").

    FROM ITS POSTING (9 December 2026; UPCOMING): a ticket was followed only once one of its games was under way, so
    the Live tab showed none of the day's SGPX parlays before the first tip, and Ethan found them missing. Each ticket
    now says where it is (``phase``: "upcoming" before any of its games starts, with the first one's ``start``;
    "live" while any is under way or one is still to come; "final" once every one is over), and the group is "live"
    while any ticket is, "upcoming" while none has started, "final" once all are over. None with no posted ticket.

    A ticket leaves once every game of it is over and the last one's night is (`left_the_page`)."""
    from . import sgpx as SG
    sg = (board or {}).get(SG.KEY)
    if not isinstance(sg, dict):
        return None
    tickets = []
    for e in sg.get("slots") or []:
        if not isinstance(e, dict) or not e.get("posted_at"):
            continue
        for kind in SG.KINDS:
            for n, t in enumerate(e.get(kind) or [], 1):
                raw = [l for l in (t or {}).get("legs") or [] if isinstance(l, dict)]
                if len(raw) < 2:
                    continue
                said = SG.card(t, n, kind, bool(e.get("day")), sport=sport)
                legs, states, starts, nights = [], [], [], []
                for leg, words in zip(raw, said["legs"]):
                    away, _at, home = str(leg.get("sgpx_game") or "").partition("@")
                    g = {"home": leg.get("home") or home, "away": leg.get("away") or away}
                    got = live_state({"league": sport, "row": g}, fast_dir, now) or {}
                    states.append(got.get("state"))
                    if got.get("state") == "final":
                        nights.append(left_the_page(got.get("start"), now))
                    if got.get("state") in UPCOMING and got.get("start"):
                        starts.append(str(got["start"]))
                    legs.append(dict(_leg(sport, g, leg, words, fast_dir, now), game=f"{g['away']}@{g['home']}"))
                # A game the scoreboard has dropped says nothing: a weekend's early game leaves the list first (the
                # second feed keeps a finished one 18 hours), and the ticket it was on is no more alive for it.
                known = [st for st in states if st in FOLLOWED or st in UPCOMING]
                if not known:
                    continue                                     # no leg's game on the scoreboard: not today's
                phase = ("final" if all(st == "final" for st in known)
                         else "upcoming" if not any(st in FOLLOWED for st in known) else "live")
                if phase == "final" and all(nights):
                    continue                                     # its games' night is over: the Record page's now
                ticket = {"kind": "sgpx", "title": said["title"], "chance": round(float(t.get("joint") or 0), 4),
                          "legs": legs, "phase": phase, **standing(legs, phase == "final")}
                if phase == "upcoming" and starts:
                    ticket["start"] = min(starts)
                tickets.append(ticket)
    if not tickets:
        return None
    phases = {t["phase"] for t in tickets}
    state = "live" if "live" in phases else "upcoming" if "upcoming" in phases else "final"
    return {"away": "", "home": "", "date": "", "sgpx": True, "title": "SGPX parlays", "state": state, "clock": "",
            "tickets": tickets}


def league(sport: str, board: dict | None, fast_dir=None, now: float | None = None) -> list:
    """Every followed game of one league's board with its tickets and its report's picks (a game with picks and no
    posted ticket too), the ones still being played first, and its SGPX tickets (`sgpx_tickets`) as one more."""
    gp = (board or {}).get("game_parlays")
    try:
        picks = _picks_by_game(board)
    except Exception as exc:                                     # noqa: BLE001
        print(f"  ⚠️ the report picks not followed live for {sport} ({type(exc).__name__}: {exc})")
        picks = {}
    games, seen = [], set()
    entries = [g for g in (gp.get("games") if isinstance(gp, dict) else None) or [] if isinstance(g, dict)]
    for k, bets in picks.items():
        away, _at, home = k.partition("@")
        if not any(g.get("away") == away and g.get("home") == home for g in entries):
            entries.append({"away": away, "home": home, "date": str(bets[0].get("game_date") or "")})
    for g in entries:
        k = f"{g.get('away')}@{g.get('home')}"
        # A doubleheader's two games share the label: the picks ride the first.
        mine = picks.get(k) if k not in seen else None
        seen.add(k)
        try:
            got = game_tickets(sport, g, fast_dir, now, mine)
        except Exception as exc:                                 # noqa: BLE001
            print(f"  ⚠️ a game's live tickets not read for {sport} ({type(exc).__name__}: {exc})")
            got = None
        if got:
            games.append(got)
    try:
        sg = sgpx_tickets(sport, board, fast_dir, now)
    except Exception as exc:                                     # noqa: BLE001
        print(f"  ⚠️ the SGPX tickets not followed live for {sport} ({type(exc).__name__}: {exc})")
        sg = None
    if sg:
        games.append(sg)
    games.sort(key=lambda x: x["state"] != "live")
    return games


def snapshot(boards, fast_dir=None, now: float | None = None, behind=None) -> dict:
    """``{"at", "leagues": [{"league", "games"}], "live", "tickets", "picks"}``; a league with nothing followed is left
    out. ``boards`` is ``{sport: board}`` or a function that returns it: every member's Live tab asks, the
    scoreboard under the answer is written every twelve seconds, so one answer is served from memory for
    CACHE_S and the boards are only loaded when it has to be made again.

    ANSWERED AT ONCE (8 December 2026). Ethan, on the Live tab during Cowboys at Seahawks: "when you go on this
    page, it takes forever for the parlays too actually load up on the screen". Every answer past CACHE_S was made
    while the member waited: every league's board looked at (parsed again after each build wrote it) and every
    followed game's box file read, and members who asked together each made their own. With ``behind`` (a way to
    run a making in the background and say whether one started: server._behind), an answer up to STALE_S old
    answers at once, marked ``kept``, and the next is made behind it; the page asks again in a few seconds for that
    one (app.js reportLiveAsk). An older answer, or none, is made under one lock, so a second member waits for the
    first one's making, and is handed it."""
    asked = now
    now = time.time() if now is None else now
    where = str(fast_dir or "")
    kept = _CACHE["doc"] if _CACHE["key"] == where else None
    age = now - _CACHE["at"]
    if kept is not None and 0 <= age < CACHE_S:
        return kept
    if kept is not None and behind is not None and 0 <= age < STALE_S:
        behind(lambda: _make(boards, fast_dir, asked))
        _STATS["kept"] += 1
        return dict(kept, kept=True)
    return _make(boards, fast_dir, asked)


def _make(boards, fast_dir=None, now: float | None = None) -> dict:
    """One answer made and kept, under the one lock: one another making finished while this waited is handed back."""
    with _MAKING:
        now = time.time() if now is None else now
        where = str(fast_dir or "")
        if _CACHE["doc"] is not None and _CACHE["key"] == where and 0 <= now - _CACHE["at"] < CACHE_S:
            return _CACHE["doc"]
        began = time.perf_counter()
        loaded = boards() if callable(boards) else boards
        leagues = [{"league": sp, "games": games} for sp, b in (loaded or {}).items()
                   if (games := league(sp, b, fast_dir, now))]
        every = [g for x in leagues for g in x["games"]]
        doc = {"at": int(now), "leagues": leagues, "live": sum(1 for g in every if g["state"] == "live"),
               "tickets": sum(len(g["tickets"]) for g in every),
               "picks": sum(len(g.get("picks") or []) for g in every)}
        _CACHE.update(at=now, key=where, doc=doc)
        _STATS.update(made=_STATS["made"] + 1, took_s=round(time.perf_counter() - began, 3), at=int(time.time()))
        return doc


def forget() -> None:
    """Drop the answer kept in memory (a test's two snapshots of two sets of boards), and its counts."""
    _CACHE.update(at=0.0, key=None, doc=None)
    _STATS.update(made=0, kept=0, took_s=None, at=None)


def status() -> dict:
    """The heartbeat's line (8 December 2026): when the last answer was made and in how many seconds, how many were made
    and how many kept ones were handed out since the start, and what the one in hand follows. Counts only, no bet."""
    doc = _CACHE["doc"] or {}
    return {"at": _STATS["at"], "took_s": _STATS["took_s"], "made": _STATS["made"], "kept": _STATS["kept"],
            "games": sum(len(x.get("games") or []) for x in doc.get("leagues") or []),
            "live": doc.get("live") or 0, "tickets": doc.get("tickets") or 0, "picks": doc.get("picks") or 0}


def counts(doc: dict) -> dict:
    """What a reader without the membership is told: how many tickets and picks are followed in how many games."""
    games = [g for x in doc.get("leagues") or [] for g in x.get("games") or []]
    return {"locked": True, "at": doc.get("at"), "live": doc.get("live") or 0, "games": len(games),
            "tickets": doc.get("tickets") or 0, "picks": doc.get("picks") or 0}
