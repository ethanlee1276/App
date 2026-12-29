"""WHAT A GAME'S PARLAYS LEFT OFF, AND WHY, AND WHO IS NEXT (29 December 2026).

The research the owner bet the Giants at Lions game with ended on the bets it had turned down, each with its reason
("Goff completions: a 20.3 average over his last 10, an injured line and expert splits make it a coin-flip"), and named
a man to put in for another. The owner bet the parlay both ways and both came in: "Our game reports is not doing stuff
like that ... use this example as a way to learn and build and grow and do better for our game reports." Seven bets of
our own Most Likely list on that game won with no parlay carrying them, and the report never said why.

The answers were always there. `gameparlays._picks_census` settles what became of every bet as a parlay leg and the
heartbeat counts them; this module asks it about the bets of the game its two- and three-leg parlays do not carry, and
says the answer in words. A line a man, men on none of our picks:

  * BACKUP, then NEXT UP (`SPARES` at most): a bet the parlays' own cards name as the one to take when a man on them is
    out (gameparlays.backups), for the same men, so the two places say one thing; then one no card names that clears a
    leg's own bar (gameparlays.LEG_FLOOR) and fits beside the legs it would join, with whose place it can take;
  * LEFT OFF (`LEFT` at most): a bet we would otherwise like (`TEMPTING` or better by our own number, or held back on
    the Most Likely page) and the one thing that kept it off: a market we stopped betting, the weather, a rule of ours,
    our own Edge pick on the other side, box scores that do not back the price, too heavy a price.

  * LEFT OFF, a football game's scorers (`SCORERS` at most): one the books rate likelier than a man on its touchdown
    parlays, and which of our touchdown checks kept him off them (gameparlays.research), our own chance beside the price's.
    The same research again: "Avoid Skattebo TDs, because Jameis Winston takes the short goal-line carries." NOT A BAD BET
    FOR IT: our Most Likely page's football scorers on days with touchdown parlays, to 28 December: the ones a parlay used
    scored 49.0 times in 100 where their prices needed 52.3 (453), the ones left off 45.3 against 44.5 (139). So the line
    says why and what the price asks, and nothing more.

A bet with no reason worth a line is not listed: most of a board's props are only less likely than the legs that went.

DOES THE CHOICE MEAN ANYTHING? Yes, and it is worth saying what was passed on. The player props of our Most Likely lists
on days with parlays, 20 October to 28 December, scorers apart: the ones a parlay used won 66.6 in 100 where their
prices needed 67.3 (3,428, -1.1%); another bet on a man a parlay used, 61.8 against 63.5 (2,135, -2.5%); a man none used,
61.9 against 64.7 (3,805, -4.2%). In every league but baseball, whose season was over, the used ones did better.

NOT A PICK. Nothing here is bet, staked, journaled or graded in a record, and nothing that posts reads it. Its items
carry their bet as ``off``, never ``bet`` or ``pick``, and stand in a block of their own (``left``), so no list of picks
finds them; a finished game's page marks each right or wrong off the same results its picks are marked by.

Off without a deploy: ``sudo ./deploy/setenv.sh QB_LEFT_OFF off``."""
from __future__ import annotations

import os
import re

SWITCH = "QB_LEFT_OFF"
#: The section's length: a reader wants the few that nearly rode, not the board again.
SPARES, LEFT, SCORERS = 2, 4, 2
#: Our own number from which a bet we left off is worth explaining: a parlay leg's bar (gameparlays.LEG_FLOOR).
TEMPTING = 0.60
#: Lines at most for one reason, so four men of one rule do not fill the list.
A_REASON = 2

#: What kept a bet off, by the rule's own key (gameparlays.OFF_PARLAY_WORDS), short enough for a card. The numbers are
#: the rules' own, measured where each is set.
RULES = {
    "qb_rush_over": "Most of these runs are scrambles, and nobody can count on those.",
    "qb_rush_att_under": "A few scrambles break an under on a quarterback's carries, so none rides our parlays.",
    "backup_back": "Not the first back: under 8 carries a game, so one slow half ends it.",
    "new_qb": "A new starting quarterback with too few passes to judge, so no catches from that side.",
    # ONE_PLAY_LEGS (step AAM): 337 legs, 62% at prices of 66-68%.
    "one_play": "One play settles it. Bets like it landed 62 times in 100 at prices that needed about 67.",
    # QB_VOLUME_LEGS (step AAQ): the NFL's 20 of 41 at prices that needed 69%.
    "qb_volume_over": "Overs on how often a quarterback throws have landed about half the time for us.",
    # RECORD_OFF_LEGS, RECORD_OFF_BANDS (14 and 15 December).
    "record_off": "Bets like it have landed less often on our parlays than we said they would.",
}


def on() -> bool:
    return os.environ.get(SWITCH, "on").strip().lower() not in ("off", "0", "no", "false")


def _ours(row: dict) -> float | None:
    """Our own chance for a board row: the page's where it has one, else the priced prop's."""
    for k in ("model_prob", "hit_prob"):
        try:
            v = float(row.get(k))
        except (TypeError, ValueError):
            continue
        if 0.0 < v < 1.0:
            return v
    return None


def rows_of(board: dict, game: dict) -> dict:
    """{bet: its row} for every player bet of this game the board prices, the page's own row where two lists hold it: the
    one board's (its tiers, then what it held back), the Most Likely list, the rows its seats dropped, every priced prop."""
    from . import gameparlays as G
    from .potd import POOL_KEY
    lb = board.get("likely_board") or {}
    out: dict = {}
    for rows in (lb.get("rows"), lb.get("held"), board.get("most_likely"), board.get(POOL_KEY), board.get("recommendations")):
        for r in rows or []:
            if isinstance(r, dict) and r.get("player") and G._player_pick(r) and r.get("line") is not None \
                    and r.get("odds") not in (None, "") and r.get("market") not in G._TD and G._game_of(r, [game]):
                out.setdefault(G._pick_key(r), r)
    return out


def stands_in(sport: str, leg: dict, tickets: list, game: dict) -> list:
    """The men of these parlays whose place this leg can take: on every parlay a man rides, it fits beside the rest by the
    rule the parlays' own backups go by (gameparlays.stands_beside)."""
    from .gameparlays import stands_beside
    men: dict = {}
    for legs in tickets:
        for i, l in enumerate(legs):
            men.setdefault(str(l.get("player") or ""), []).append(legs[:i] + legs[i + 1:])
    return [m for m, rests in men.items() if m and all(stands_beside(sport, leg, rest, game) for rest in rests)]


def _pc(p) -> str:
    return f"{int(100 * float(p) + 0.5)}"


def _names(men: list) -> str:
    return men[0] if len(men) == 1 else f"{', '.join(men[:-1])} or {men[-1]}"


def _stop(s: str) -> str:
    s = str(s or "").strip()
    return s + ("" if not s or s[-1] in ".!?" else ".")


def held_words(note) -> str:
    """Why the Most Likely page holds a pick back, off its own note (engine/likelyboard), the reason alone."""
    note = str(note or "").split("held back: ", 1)[-1].split("on paper, not posted: ", 1)[-1]
    return note.split(" \u2014 our rule records", 1)[0].strip()


def reason(got: dict, row: dict, look: dict | None = None, listed: bool = False, least: float | None = None,
           apart: bool = False) -> str:
    """The one thing that kept this bet off, in words, from its census answer (``got``) and its row; "" for one that
    says nothing a reader could use. ``listed``: it is on our Most Likely page; ``least``: the least likely leg used;
    ``apart``: no pick's place is one it could take (`stands_in`)."""
    from . import gameparlays as G
    from .likely import HEAVIEST_PRICE
    fate, how = got.get("fate"), got.get("how")
    if fate == "no_parlay":
        return "Tackles, sacks and kicks never ride our parlays."
    if fate == "benched" and isinstance(how, dict):
        won, _, units = str(how.get("was") or "").partition(", ")
        lost = units.lstrip("-\u2212").strip()
        return f"We stopped betting {how.get('words')}: ours went {won}" + (f" and lost {lost}." if lost else ".")
    if fate == "not_winning":
        return "Bets like it ride our parlays only while they are winning, and right now they are not."
    if fate == "weather":
        said = _stop(how)
        return f"{said[:1].upper()}{said[1:]} We keep passing and catching overs off parlays in that."
    if fate == "our_rule":
        return RULES.get(str(how or ""), "")
    if fate == "argued":
        return ("Our own Edge page bets the other side of it." if how == "edge" else
                "Only our matchup read likes it, and that alone is not enough for a parlay.")
    if fate == "not_backed":
        from . import secondlooks
        said = secondlooks.says(look, row)
        return "" if said is None else (f"The box scores make it {_pc(said[0])} in 100 at best, and the price needs "
                                        f"{_pc(said[1])}.")
    if fate == "last_week":
        return "This team's playoff place is safe, so its first men may be rested in the last week."
    if fate == "refused_unreliable":
        return "Our chances on this kind of bet have not held up, so we rank it and do not bet it."
    if fate == "refused_price":
        try:
            odds = int(float(row.get("odds")))
        except (TypeError, ValueError):
            return ""
        return (f"Too heavy a price: {str(odds).replace('-', chr(0x2212))}, and we stop at "
                f"{str(HEAVIEST_PRICE).replace('-', chr(0x2212))}.") if odds < HEAVIEST_PRICE else ""
    if fate == "refused_edge":
        return "Our number is far above the books', and when that happens they are usually right."
    if row.get("tier") == "held" and held_words(row.get("held_note")):
        return f"Our Most Likely page holds it back: {_stop(held_words(row['held_note']))}"
    if got.get("p") is None:
        return ""
    if fate == "low":
        return (f"Once our record and the book's price are counted it lands about {_pc(got['p'])} in 100. A leg needs "
                f"{_pc(G.FILL_LEG_FLOOR)}.")
    if fate in ("strong", "fill") and listed and least and got["p"] < least:
        return "On our Most Likely page, but every leg we used lands more often."
    return "On our Most Likely page, but it does not fit beside our picks." if fate == "strong" and listed and apart else ""


def _needs(odds) -> float | None:
    """How often a bet at this price has to win to break even."""
    from .twoleg import _dec
    dec = _dec(odds)
    return 1.0 / dec if dec else None


def scorer_reason(leg: dict, read: dict | None, game: dict, sport: str, used: list) -> str:
    """Which of our touchdown checks kept this scorer off the game's touchdown parlays, in the order they are asked
    (gameparlays.research_scorers); "" for one that passes them all, or that we have no read on."""
    from . import gameparlays as G
    from .matchpicks import RED_ZONE_CHANCES
    if not read:
        return ""
    if read.get("read") == "avoid":
        return "Our matchup scan says to avoid this one."
    got = G.research(leg, read, game, sport)
    if not got:
        return ""
    if not got["red_zone"]:
        rz, bar = (read.get("td") or {}).get("rz_chances"), min(RED_ZONE_CHANCES)
        rz = leg.get("rz_chances") if rz is None else rz
        near = rz is not None and f"{float(rz):.1f}" == f"{bar:.1f}"                # (0.87 beside "ask for 0.9")
        return "" if rz is None else (f"{'Just under' if near else 'About'} {float(rz):.1f} chances in the red zone expected. Our "
                                      f"touchdown parlays ask for {bar:g}.")
    # A GAME SHORT OF THREE FILLS WITH STAND-INS (gameparlays.stand_ins: fewer points than a parlay asks for, or under its
    # floor). Where one rides, that bar is not what kept this man off, so he is measured against the men who do ride; level
    # with one of them, no reason is given. (The scan's "avoid" and the red zone hold for a stand-in too.)
    least = min((int(l["research"]) for l in used if l.get("research") is not None), default=None)
    behind = least is not None and got["score"] < least
    if got["score"] < G.RESEARCH_MIN:
        if least is not None and least < G.RESEARCH_MIN and not behind:
            return ""
        # The one thing against him, where there is one: a side that trails, a strong defence at his position (the league's
        # best third: 18th of 32 is nobody's reason).
        pts = got["points"]
        against = next((x for x in got["head"] if pts.get("script", 0) < 0 and "underdog" in x), "") \
            or next((x for x in got["head"] for r in [re.search(r"defense ranks (\d+)\w* of (\d+)", x)]
                     if r and 3 * int(r[1]) <= int(r[2])), "")
        bar = f"a parlay asks for {G.RESEARCH_MIN}" if least is None or least >= G.RESEARCH_MIN else "every scorer we used has more"
        return (f"{got['score']} of {G.RESEARCH_MAX} points on our touchdown checks, and {bar}."
                + (f" {_stop(against[:1].upper() + against[1:])}" if against else ""))
    # In the whole numbers a reader sees: "we say 25" beside "ours start at 25" would be no reason at all.
    mine, floor = int(_pc(leg.get("p") or 0.0)), int(_pc(G.SCORER_FLOOR.get(sport, 0.25)))
    lowest = min((int(_pc(l["p"])) for l in used if l.get("p")), default=floor)
    if mine < floor and (lowest >= floor or mine < lowest):
        return ("A longer shot by our own number. Our touchdown parlays start at " + f"{floor} in 100." if lowest >= floor
                else "A longer shot by our own number than every scorer we used.")
    return f"{got['score']} of {G.RESEARCH_MAX} points on our touchdown checks, and every scorer we used has more." if behind else ""


def scorers(board: dict, sport: str, game: dict, x: dict, told=(), now=None) -> list:
    """The likely scorers this game's touchdown parlays leave off and why, the books' likeliest first. Football only:
    hockey's goal scorers are taken by their chance alone. ``told``: the men who have a line already."""
    from . import gameparlays as G
    from .gameresults import bet_of, norm
    from .gamereport import _odds_word
    used = [l for t in x.get("scorers") or [] if isinstance(t, dict) for l in t.get("legs") or [] if isinstance(l, dict)]
    if sport not in G.RESEARCH_SPORTS or not used:
        return []
    asks = [n for n in (_needs(l.get("odds")) for l in used) if n]
    seen, reads = set(told) | {norm(str(l.get("player") or "")) for l in used}, G.reads_by_player(board)
    mine = {k: [r for r in board.get(k) or [] if isinstance(r, dict) and G._game_of(r, [game])]      # (this game's rows alone:
            for k in ("td_field", "longshot_watch", "most_likely", "recommendations")}               #  a Saturday has 60 games)
    legs = [(l, _needs(l.get("odds"))) for l in G.scorer_legs(dict(board, **mine), sport, now, floor=0.0)]
    out = []
    for leg, need in sorted(legs, key=lambda v: (-(v[1] or 0.0), str(v[0].get("player")))):
        if len(out) == SCORERS or not asks or not need or need <= min(asks):
            break
        man = norm(str(leg.get("player") or ""))
        why = "" if man in seen else scorer_reason(leg, reads.get((G._key(leg.get("player")), leg.get("team") or "")), game, sport,
                                                   used)
        if not why:
            continue
        seen.add(man)
        out.append({"player": str(leg.get("player") or ""), "team": str(leg.get("team") or ""), "pos": str(leg.get("position") or ""),
                    "headshot": str(leg.get("headshot") or ""), "title": G.pick_words(leg),
                    "price": " ".join(w for w in (str(leg.get("book") or ""), _odds_word(leg.get("odds"))) if w), "label": "Left off",
                    "why": f"{why} We say {_pc(leg['p'])} in 100, and the price needs {_pc(need)}.", "off": bet_of(leg)})
    return out


def items(board: dict, sport: str, game: dict, seated=(), now=None) -> list:
    """The section's lines, who stands in first; ``seated`` names the men on the report's card. [] with none, for a game
    without a parlay, before its parlays have posted, or once it is under way."""
    from . import gameparlays as G
    from .gameresults import bet_of, norm
    from .gamereport import _odds_word
    from .twoleg import _market_word
    sport = str(sport or "").lower()
    x = G.for_game(board, game.get("home"), game.get("away"))
    if not isinstance(x, dict) or x.get("post_at") or x.get("kept"):
        return []
    tickets = [[l for l in t.get("legs") or [] if isinstance(l, dict)]
               for kind in ("threes", "twos") for t in x.get(kind) or [] if isinstance(t, dict)]
    taken = {norm(str(n or "")) for n in seated} | {norm(str(l.get("player") or "")) for legs in tickets for l in legs}
    rows = {k: r for k, r in rows_of(board, game).items() if k[0] and k[0] not in taken} if tickets else {}
    if not rows:
        return scorers(board, sport, game, x, (), now)
    each: dict = {}
    G._picks_census(board, sport, game, list(rows.values()), now=now, each=each)
    legs = {G._pick_key(l): l for l in G._board_legs(board, sport, now) if G._game_of(l, [game])}
    look = G.second_look(board, sport)
    listed = {G._pick_key(r) for r in board.get("most_likely") or [] if isinstance(r, dict)}

    def line(r: dict, label: str, why: str, **more) -> dict:
        return {"player": str(r.get("player") or ""), "team": str(r.get("team") or ""), "pos": str(r.get("position") or ""),
                "headshot": str(r.get("headshot") or ""),
                "title": G.pick_words(dict(r, market_label=r.get("market_label") or _market_word(r.get("market")))),
                "price": " ".join(w for w in (str(r.get("book") or ""), _odds_word(r.get("odds"))) if w),
                "label": label, "why": why, **more, "off": bet_of(r)}

    # WHO STANDS IN: the parlays' own backups, then a leg by every rule that no card names, of a man fit to play. The Most
    # Likely page's first, as the parlays take them (a prop the board never picked has landed less often as a leg:
    # gameparlays.FILL_OTHER_FLOOR), and of those the ones that can take anybody's place, then the likeliest.
    out, men, held = [], set(), {k for k, r in rows.items() if r.get("tier") == "held"}
    n_men = len({str(l.get("player") or "") for t in tickets for l in t})
    fit = [k for k in rows if k in legs and str(legs[k].get("injury_status") or rows[k].get("injury_status") or "").strip().upper()
           in G.STAND_IN_OK]
    backs: dict = {}
    for t in [t for kind in ("threes", "twos") for t in x.get(kind) or [] if isinstance(t, dict)]:
        for b in t.get("backups") or []:
            who = backs.setdefault(G._pick_key(b.get("leg") or {}), [])
            who += [str(b["for"])] if b.get("for") and str(b["for"]) not in who else []
    swaps = {k: stands_in(sport, legs[k], tickets, game) for k in fit
             if k not in held and (each.get(k) or {}).get("fate") == "strong"}
    named = sorted((k for k in fit if backs.get(k)), key=lambda k: (-len(backs[k]), -float(legs[k]["p"]), k[0], k[1]))
    for k in named + sorted(swaps, key=lambda k: (k not in listed, len(swaps[k]) < n_men, -float(legs[k]["p"]), k[0], k[1])):
        if len(out) == SPARES:
            break
        who = backs.get(k) or swaps.get(k)
        if k[0] in men or not who:
            continue
        men.add(k[0])
        everyone = len(who) == n_men and n_men > 1
        why = (f"On our parlays' cards as the backup if {'any of our players' if everyone else _names(who)} is out." if backs.get(k) else
               f"Clears our bar for a parlay leg, and fits in place of {'any of our players' if everyone else _names(who)}.")
        # (Its chance as the parlays' cards say it: the leg's.)
        out.append(line(rows[k], "Backup" if backs.get(k) else "Next up", why, chance=round(float(legs[k]["p"]), 4), tone="up"))
    # WHAT WE LEFT OFF, our own likeliest first.
    left, told, least = [], {}, min((float(l.get("p") or 1.0) for t in tickets for l in t), default=None)
    for k in sorted(rows, key=lambda k: (-(_ours(rows[k]) or 0.0), k[0], k[1])):
        if len(left) == LEFT:
            break
        r, got = rows[k], each.get(k) or {}
        if k[0] in men or not ((_ours(r) or 0.0) >= TEMPTING or k in held):
            continue
        why = "" if swaps.get(k) else reason(got, r, look, k in listed, least, k in swaps)
        fate = "held" if k in held and got.get("fate") in ("strong", "fill", "low") else got.get("fate")
        if not why or told.get(fate, 0) >= A_REASON:
            continue
        men.add(k[0])
        told[fate] = told.get(fate, 0) + 1
        left.append(line(r, "Left off", why))
    return out + left + scorers(board, sport, game, x, men, now)


NOTE = "These are not picks: none of them is on this report's parlays or counts in its record."


def blocks(got: list) -> list:
    """The section's blocks for those lines."""
    return [{"type": "left", "items": got}, {"type": "note", "text": NOTE}] if got else []


def hint(got: list) -> str:
    """What the folded section's title says: "1 backup, 1 next up, 3 left off"."""
    n = {w: sum(1 for v in got if v.get("label") == w) for w in ("Backup", "Next up", "Left off")}
    return ", ".join(f"{n[w]} {'backups' if w == 'Backup' and n[w] > 1 else w.lower()}" for w in n if n[w])


def text(block: dict) -> list:
    """The block's lines in the copied report."""
    return [f"  \u2022 {v['title']}" + (f" ({v['price']})" if v.get("price") else "")
            + (f", {_pc(v['chance'])}%" if v.get("chance") else "") + f" [{v['label']}]: {v['why']}"
            for v in block.get("items") or []]
