"""A GAME'S NBA PARLAYS FROM EVERY KIND OF BET THE BOX SCORES BACK (29 December 2026). ON since that day's evening.

The owner: "It seems like we're only cycling through like the same 3 picks for NBA, so we need to expand more if
possible. If we know it'll make money if the data's correct." It was built switched off, replayed twice by two readers
(below), and turned on on those words: it made money in both replays, level with the rules without it at any book's prices
and ahead of them at FanDuel's and DraftKings', never by more than luck could give.

WHY THERE WERE THREE KINDS. From 14 to 27 December 52% of the NBA's parlay legs were rebounds overs and 33% assists
overs (33% and 25% before), and a report's picks are its parlays' legs. Three rules did it together:
  * on 14 and 15 December the unders on steals, blocks and rebounds plus assists came off every ticket
    (gameparlays.RECORD_OFF_LEGS): 26% of the legs until then;
  * an over and an under never share an NBA ticket (gameparlays.pair_link: one "needs a fast game", the other "a slow
    game"), and with those gone an under on rebounds, assists or threes had nobody to ride with;
  * the parlays take the shortest prices first, and those are nearly always a stepped-down rebounds or assists over.

WHAT THIS DOES, for the NBA alone, behind one switch:
  * a leg is any bet at a price from about -110 to -250 that at least one of the second look's two box-score numbers
    puts at or above what its price needs (engine/nba/secondlook). No 60% floor, and no shortest price first;
  * the unders on steals, blocks and rebounds plus assists ride again WHERE THE LOOK BACKS THEM (RIDES);
  * points, and the sums with points in them, are left off as overs (POINTS);
  * an over and an under may share a ticket (NO_CLASH);
  * the six tickets are mixed (TWIN, SAME, MAN): two legs of one kind on a ticket, or a kind or a man already on the
    game's other tickets, costs a ticket its place when an equal one is there.

WHAT IT WOULD HAVE DONE, replayed on the NBA props we priced and settled, 16 November to 27 December 2026, each day's look
reading only the days before it, at the legs' own prices, two- and three-leg tickets together:
  * as posted: 1,550, 33.2% won where the prices needed 37.3%, -176 units (+24 to 8 December, -200 after);
  * the rules in force without this, the second look on: 1,442, 33.8% against 32.4%, +56 (+126, then -70);
  * this: 1,634, 35.1% against 33.0%, +75 (+97, then -22), with 5.7 kinds of bet a game where 3.7 were posted.
A same-game price 10% under the legs multiplied on two legs and 15% on three turns that into -137 (-348 as posted).
Which of a pool's tickets are chosen is luck worth 60 units either way, so the pools were also set against each other
with the order drawn at random, 25 times, game by game: this one made +4.4% a ticket where the rules in force made -2.2%,
6.5 points better, give or take 5.0 (+2.7 and +10.6 by half). Most of that is the points overs left off (7.6 points, give
or take 3.3, up in both halves); the kinds let back in are level. So this is variety that costs nothing we can measure,
not a new edge. With the look's votes shuffled among the same day's bets on the same market and side, 40 times, it made
-37 on average and +57 at best.

READ AGAIN BY A SECOND READER the same day, with his own walk of the box scores, his own list of priced bets and this
site's own build, switch off and on:
  * at any book: off 1,360 at 33.9% against 31.5%, +84; on 1,642 at 34.0% against 31.9%, +79 (+55, then +24). Level: the
    +56 above was one draw of the same luck. Two-leg tickets +80, three-leg ones -1;
  * at FanDuel's and DraftKings' prices alone, as the site bets now: off 1,012, +28; on 1,362, +107 (+83, then +23);
  * where the look is not told who sits out that night: off +28, on -11;
  * every ticket each pool could make, averaged a game, so nothing hangs on which were chosen: 10.0 points a ticket better
    than off (give or take 4.7), all of it the points overs left off (9.3, give or take 3.8);
  * votes shuffled 27 times: -63 on average, +53 at best.

NEVER FEWER PARLAYS. Where this leaves a place empty, the game's own next ticket takes it, and a night with no look, or
a game it cannot fill at all, posts what it would have posted.

SWITCH: on; QB_NBA_WIDER=off on the box takes it back to the rules in force without it. Hooks: two marked lines in engine/gameparlays (`legs_for`, `from_report`). A ticket already
posted never changes (gameparlays.hold_posted).

Standard library only.
"""
from __future__ import annotations

import itertools
import os
from math import log

ENV = "QB_NBA_WIDER"
#: Points, and every sum with points in it: no over on them rides. Backed by the look or not they lose. 20 October to
#: 27 December, with a vote: near even money 1,096 at -8.0% (-0.2% to 8 December, -12.2% after), at short prices 77 at
#: -26.8% (-5.7%, -52.2%). gameparlays.WINNING_LEGS lets them ride while the reports' own record of them wins; here they
#: wait for a better number.
POINTS = ("pts", "pra", "pts_reb", "pts_ast")
#: Kept off every ticket by the record (gameparlays.RECORD_OFF_LEGS), and back where the look backs them. 20 October to
#: 27 December with a vote: steals unders at short prices 476, 70.8% won where they needed 67.5%, +5.1% (+5.9%, +2.2%),
#: and 235 with none -7.8%; blocks unders 227, +6.2% (+13.7%, then -12.6% on 65); rebounds plus assists unders 903, +1.0%
#: (+1.6%, -0.2%). Threes overs stay off: 151 at -2.7%, 88 of them a line one play settles.
RIDES = (("stl", "UNDER"), ("blk", "UNDER"), ("reb_ast", "UNDER"))
#: DOES AN OVER NEED ANOTHER GAME THAN AN UNDER DOES? Not in the NBA. Each man's result against a line near his own
#: number, paired with every other man's of the same game, 2023-24 to December 2026: 155,864 pairs of teammates and
#: 175,595 of opponents. The two go over together no more often than by chance: the correlation is within 0.016 of
#: nothing for every pair of rebounds, assists, threes, steals and blocks (points with a teammate's assists, 0.036). A
#: second reader's count, 162,353 and 182,375 pairs, had the same but for a man's assists with a teammate's threes, 0.04. So
#: such a pair is counted as unrelated.
NO_CLASH = 0.0
#: What a ticket gives up, in the score `tickets` counts in (PRICE times the log of what its legs' prices need): a second
#: leg of one kind and side on it, each earlier use of a leg's kind and side in the game, each earlier use of its man, and
#: one club's legs alone. Eight sets of these were replayed and none was better than another by more than luck: they are
#: chosen for the mix they give, not for the money.
TWIN, SAME, MAN, CLUB = .3, .05, .05, .1
PRICE = .5
#: The likeliest legs a game's tickets are made from (gameparlays.MAX_POOL's job), a man's parlays in a game, and how
#: many of the game's tickets one leg rides before the last step (gameparlays.GAME_CAP_USES).
POOL, MEN = 14, 3
#: The step for a place nothing else fills: a leg on as many of the six as it takes, never the same ticket twice (it was
#: posted twice, or three times, in 5 of 281 games since 16 November: two legs in common is a two-leg ticket whole).
EMPTY = ((4, 1), (6, 1), (6, 2))


def on(sport: str) -> bool:
    """Is it in force for this league: the NBA's alone, and on unless the box's switch says off."""
    return str(sport or "").lower() == "nba" and os.environ.get(ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def kind(leg: dict) -> tuple:
    """A leg's market and side: ("reb", "OVER")."""
    return str(leg.get("market") or "").lower(), "OVER" if str(leg.get("side") or "").upper() in ("OVER", "YES", "Y") else "UNDER"


def backed(look: dict | None, leg: dict) -> bool:
    """At least one of the look's two numbers puts this bet at or above what its price needs."""
    from . import secondlook
    return bool(look and secondlook.votes(look, leg))


def rides(sport: str, leg: dict, look: dict | None) -> bool:
    """Does a leg the record keeps off every ticket ride after all (RIDES)? Never an NBA prop one play settles."""
    if not on(sport) or kind(leg) not in RIDES:
        return False
    from ..gameparlays import one_play_leg
    return not one_play_leg(sport, leg) and backed(look, leg)


def may_ride(look: dict | None, leg: dict) -> bool:
    """A leg this module's tickets take: backed, and no over on points."""
    m, side = kind(leg)
    return not (m in POINTS and side == "OVER") and not leg.get("_unlisted") and backed(look, leg)


def link(sport: str, a: dict, b: dict, game: dict | None) -> tuple:
    """gameparlays.pair_link's answer, but an over beside an under counts as unrelated (NO_CLASH) where that was the only
    thing between them."""
    from .. import gameparlays as G, parlays
    got = G.pair_link(sport, a, b, game)
    if got[0] or str(a.get("player") or "_a") == str(b.get("player") or "_b"):
        return got
    if G.script_need(a, game)["points"] * G.script_need(b, game)["points"] >= 0:
        return got
    return got if parlays.relate(sport, a, b).verdict in ("kill", "duplicate") else (True, NO_CLASH, "", "")


def _need(leg: dict) -> float:
    """What the leg's price needs to break even."""
    o = float(leg["odds"])
    return -o / (100. - o) if o < 0 else 100. / (100. + o)


def tickets(sport: str, game: dict, legs: list, books=None, held: dict | None = None, sizes=(3, 2), steps=None) -> dict:
    """{3: [legs, ...], 2: [legs, ...]}: up to three of each, best first. ``held``: the game's tickets already standing,
    {3: ..., 2: ...}, which take their places first and count against what the rest may repeat. ``sizes``: the ones to
    choose. ``steps``: how many tickets a leg may ride and how many legs two tickets of a size may share, tightest first.
    A leg is its man, market and side: his next line up is the same bet (gameparlays._cap_key), so no two tickets differ
    by a line alone."""
    from .. import gameparlays as G
    pool = sorted(legs, key=lambda l: (-_need(l), str(l.get("player") or "")))[:POOL]
    worth = {id(l): PRICE * log(_need(l)) for l in pool}
    rank = books or (lambda t: 0)
    fits: dict = {}
    for a, b in itertools.combinations(pool, 2):
        fits[id(a), id(b)] = link(sport, a, b, game)[0]
    out: dict = {3: [], 2: []}
    uses, men, kinds = {}, {}, {}

    def took(size, c):
        out[size].append(list(c))
        for l in c:
            for d, k in ((uses, G._cap_key(l)), (men, l.get("player")), (kinds, kind(l))):
                d[k] = d.get(k, 0) + 1
    for size in (3, 2):
        for t in (held or {}).get(size) or []:
            took(size, t)
    for size in sizes:
        low = G._size_spec(size, sport)["long"]
        cands = []
        for c in itertools.combinations(pool, size):
            if not all(fits[id(a), id(b)] for a, b in itertools.combinations(c, 2)):
                continue
            p = 1.
            for l in c:
                p *= float(l["p"])
            if p < low:
                continue
            ks = [kind(l) for l in c]
            base = (sum(worth[id(l)] for l in c) - TWIN * (size - len(set(ks)))
                    - (CLUB if len({l.get("team") for l in c}) == 1 else 0.))
            cands.append((rank({"legs": list(c)}), base, c, {G._cap_key(l) for l in c}, ks))
        # A leg on two of the game's six, and two tickets of a size one leg in common at most; then more in common; then,
        # for a place still empty, a leg on three (gameparlays.GAME_CAP_USES, LAST_USES).
        for most, common in steps or ((G.GAME_CAP_USES, 1), (G.GAME_CAP_USES, size - 1), (G.LAST_USES, size - 1)):
            common = min(common, size - 1)
            while len(out[size]) < 3:
                best = None
                for br, base, c, ids, ks in cands:
                    if any(uses.get(i, 0) >= most for i in ids) or any(men.get(l.get("player"), 0) >= MEN + most - 2 for l in c):
                        continue
                    if any(len(ids & {G._cap_key(l) for l in o}) > common for o in out[size]) or (
                            size == 2 and most < G.LAST_USES and any(ids <= {G._cap_key(l) for l in o} for o in out[3])):
                        continue
                    s = (-br, base - SAME * sum(kinds.get(k, 0) for k in ks)
                         - MAN * sum(men.get(l.get("player"), 0) for l in c))
                    if best is None or s > best[0]:
                        best = (s, c)
                if best is None:
                    break
                took(size, best[1])
    return out


#: Said on a ticket with an over and an under in it, where a ticket says what game it needs.
ANY_GAME = "any kind of game: its overs and its unders do not pull against each other"


def _ticket(sport: str, game: dict, legs: list, pool: list) -> dict | None:
    """The legs as a ticket in the board's words (gameparlays.ticket), with its backups."""
    from .. import gameparlays as G
    memo = {(G._leg_id(a), G._leg_id(b)): link(sport, a, b, game) for a, b in itertools.combinations(legs, 2)}
    t = G.ticket(sport, legs, game, memo)
    if not t:
        return None
    if len({G.script_need(l, game)["points"] for l in legs} - {0}) > 1:
        t.update(script=ANY_GAME, need_points=0)
    t["backups"] = [{"for": b["for"], "leg": G.slim(b["leg"])} for b in G.backups(sport, t, pool, game)]
    t["legs"] = [G.slim(l) for l in t["legs"]]
    return t


def choose_wider(board: dict, sport: str, game: dict, made3: dict, made2: dict | None, legs: list,
                 posted: dict | None = None, books=None) -> int:
    """The game's three- and two-leg parlays chosen from every kind of bet the look backs, in place in ``made3`` and
    ``made2`` (gameparlays.tickets_of's answers): how many it placed. Where it leaves a place empty the game's own next
    ticket takes it, and what the game would have posted stands where it cannot be read, which is said."""
    try:
        from .. import gameparlays as G
        look = G.second_look(board, sport)
        pool = [l for l in legs or [] if may_ride(look, l)]
        if len(pool) < 3:
            return 0
        full = (posted or {}).get(G.POSTED_TICKETS) or {}
        spots = {3: (made3, "threes"), 2: (made2, "twos")}
        held = {n: [t["legs"] for t in full.get(k) or [] if len(t.get("legs") or []) == n] for n, (_m, k) in spots.items()}
        placed = 0
        for n, (made, key) in spots.items():
            if not made:
                continue
            # The game's own tickets, and apart from them the ones that ride a leg past the cap: those come last of all,
            # unless they are posted already.
            seats, was, late = G.places(key, sport), [], []
            stood = {G.ident({"legs": h}) for h in held[n]}
            for t in made.get(key) or []:
                (late if G.ident(t) in (made.get("past_cap") or ()) and G.ident(t) not in stood else was).append(t)
            stands = [t for t in was if G.ident(t) in stood]
            # THE TWO-LEG TICKETS ARE CHOSEN AROUND THE THREE-LEG ONES THAT STAND, not the ones first thought of: a place
            # the game's own ticket took back counts too, or one leg rode five of the six (found on review, 29 December).
            beside = {3: held[3], 2: held[2]} if n == 3 else {3: [t["legs"] for t in made3.get("threes") or []], 2: held[2]}
            got = tickets(sport, game, pool, books, beside, (n,))[n][len(held[n]):]
            new = [t for t in (_ticket(sport, game, c, pool) for c in got) if t]
            mine = (stands + new)[:seats]
            for most in (G.MAX_USES, G.LAST_USES):
                for t in was:
                    if len(mine) < min(len(was), seats) and G.ident(t) not in {G.ident(o) for o in mine} \
                            and G._fits_beside(mine, t, most):
                        mine.append(t)
            # ALWAYS THREE: a thin game still short takes its own legs once more, whatever they ride already (EMPTY). With
            # the unders back a game's three-leg tickets can use up what its two-leg ones were made of: 2 games of about
            # 270 since 16 November posted fewer two-leg tickets with the switch on than off.
            for c in tickets(sport, game, pool, books, {**beside, n: [t["legs"] for t in mine]}, (n,), EMPTY)[n][len(mine):] \
                    if len(mine) < seats and G.always_three_on() else ():
                t = _ticket(sport, game, c, pool)
                if t:
                    new.append(t)
                    mine.append(t)
            for t in late:
                if len(mine) < seats and G._fits_beside(mine, t, G.LAST_USES):
                    mine.append(t)
            if not new or len(mine) < min(len(was) + len(late), seats):
                continue
            made[key] = mine
            fills = [t.get("fill") for t in mine]
            made.update(filled=sum(bool(t.get("filled")) for t in mine), board_filled=fills.count("board"),
                        props_filled=fills.count("props"))
            placed += len([t for t in new if t in mine])
        return placed
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the NBA's wider parlays not chosen for {(game or {}).get('away')}@{(game or {}).get('home')} "
              f"({type(exc).__name__}: {exc}): posted as without them")
        return 0
