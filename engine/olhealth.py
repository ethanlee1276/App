"""A team short two or more of its five starting offensive linemen (step AJC, 29 November 2026).

Ethan, 29 November 2026: "We need to go deeper into team balance and knowing the team health ... everyone's human,
so they all have their own chemistry". The offensive line is the one unit that plays as five: each man blocks with
the two beside him, they call one protection and pass stunts off to each other. One backup is absorbed; two are not.

WHAT WAS MEASURED (olhealthfit.py: nflverse's snap counts, injury reports, weekly rosters and closing lines; fitted
on 2016-2025, 2026 kept apart as the season none of it saw):

  * THE FIVE: a team's starting line is the five linemen with the most snaps over its last STARTER_GAMES games, each
    a regular there (STARTER_SNAPS of the snaps in at least half the games he played of them: gamescan's rule).
  * SHORT: SHORT_AT or more of the five out, as the board knows it once the inactives are in: on a reserve list, or
    listed out, doubtful, suspended or inactive (OUT).
  * One out is nothing: 619-617 against the closing spread.
  * Two or more out, the opponent's line not also short: covered 98-121 (44.7%), below half in nine seasons of ten
    (2016 went 9-8), and 4-7 in 2026. Won outright 37.1% where the closing moneyline, its margin taken out, said
    42.2% (224 games); as the favorite, 56.5% where it said 67.8% (62).
  * IT IS A LEAN, NOT PROVEN, and so it moves nothing by itself. The bar written for it (no fitted season above half,
    2026 below) failed by 2016's one game; pooled, the cover is 1.6 standard errors under half (1.7 with 2026). Counted
    after the fact — every lineman who did not play, which the books could not all have known — it was stronger:
    43.9% in 387 games, under half in every season, 43.2% with the team's own quarterback playing.
  * Their players: passing came in about 5% under form and top receivers' yards about 4%, short of the bar in the
    held-out seasons (as oloutfit.py found in October), so no player's number moves. Totals: no effect.

WHAT IT DOES:
  * SAYS: every card of the game carries the line (`card_note`), and the report says the record (`record_words`).
  * HOLDS ONLY WHEN SWITCHED ON (HOLD_ENV, off): then no moneyline or spread pick backs a short team whose opponent
    is not short (`backs_short`) — the Most Likely board refuses the row (engine/likely.from_game_bet), so the report
    cards and the parlays drawn from it never carry it, and the Edge book's game line goes to information
    (engine/pipeline._game_bets). Ethan's decision (docs/WHEN_YOU_ARE_HOME.md, step AJC):
    ``sudo ./deploy/setenv.sh QB_SHORT_LINE_HOLD on``.

Standard library only; reads what the build already has (snap counts, the injury report, the reserve lists).
"""
from __future__ import annotations

from collections import defaultdict

#: The positions nflverse's snap counts give an offensive lineman.
OL_POSITIONS = frozenset({"T", "G", "C", "OT", "OG", "OL"})
FIVE = 5
#: The games a team's starting five is read from, and a regular's share of the snaps (gamescan.recent_starters').
STARTER_GAMES = 3
STARTER_SNAPS = 0.5
#: How many of the five out make a line short.
SHORT_AT = 2
#: An injury status that means he will not play (gamescan.OUT_STATUSES: the inactives arrive as OUT).
OUT = frozenset({"OUT", "IR", "DOUBTFUL", "PUP", "SUSPENDED", "INACTIVE"})

#: What olhealthfit.py measured, 29 November 2026 — the words the report says (`record_words`).
MEASURED = {"since": 2016, "covered": 98, "failed": 121, "seasons_below": 9, "seasons_n": 10,
            "unseen_covered": 4, "unseen_failed": 7, "won": 0.371, "market": 0.422,
            "fav_won": 0.565, "fav_market": 0.678, "fav_games": 62}
#: The hold's switch: off until Ethan says it goes on (WHAT IT DOES above). Read on every build, so no deploy.
HOLD_ENV = "QB_SHORT_LINE_HOLD"


def hold_on() -> bool:
    """True once QB_SHORT_LINE_HOLD is on: the picks stop backing a short line."""
    import os
    return os.environ.get(HOLD_ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def _team(t) -> str:
    from .divisions import canonical
    return canonical("nfl", str(t or ""))


def _name(n) -> str:
    from .sources.oddsapi import normalize_name
    return normalize_name(str(n or ""))


def starting_five(snap_rows, before_week: int | None = None) -> dict:
    """``{team: [name, ...]}``: each team's five starting offensive linemen before ``before_week`` (every week when
    None), best first — the five linemen with the most snaps over the team's last STARTER_GAMES games, each a
    regular there. A man hurt three games ago and out since is no longer one of them: the five are who has been
    starting, so a long absence is already in the line the books have priced."""
    weeks: dict = defaultdict(set)
    share: dict = defaultdict(dict)
    names: dict = {}
    for r in snap_rows or []:
        if str(r.get("game_type") or "REG") != "REG":
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except (TypeError, ValueError):
            continue
        team = _team(r.get("team"))
        if not team or (before_week is not None and wk >= before_week):
            continue
        weeks[team].add(wk)
        if str(r.get("position") or "").upper() not in OL_POSITIONS:
            continue
        who = str(r.get("player") or "")
        k = _name(who)
        if not k:
            continue
        try:
            pct = float(r.get("offense_pct") or 0)
        except (TypeError, ValueError):
            pct = 0.0
        share[(team, k)][wk] = max(pct, share[(team, k)].get(wk, 0.0))
        names[(team, k)] = who
    out: dict = {}
    for team, wks in weeks.items():
        last = sorted(wks)[-STARTER_GAMES:]
        if len(last) < STARTER_GAMES:
            continue
        ranked = []
        for (t, k), by_week in share.items():
            if t != team:
                continue
            mine = [by_week[w] for w in last if by_week.get(w, 0.0) > 0]
            if not mine or 2 * sum(1 for v in mine if v >= STARTER_SNAPS) < len(mine) or max(mine) < STARTER_SNAPS:
                continue
            ranked.append((-sum(mine), names[(t, k)]))
        if ranked:
            out[team] = [n for _s, n in sorted(ranked)[:FIVE]]
    return out


def out_of(team: str, five: list, injuries=None, reserve: dict | None = None) -> list:
    """Which of ``team``'s five will not play: listed OUT on the injury report (an Injury, or a dict with
    ``player``/``team``/``status``), or on a reserve list (engine/sources/nflverse.reserve_index, keyed
    (team, folded name))."""
    t = _team(team)
    listed: dict = {}
    for i in injuries or []:
        get = i.get if isinstance(i, dict) else (lambda k, _i=i: getattr(_i, k, None))
        if _team(get("team")) != t:
            continue
        listed[_name(get("player"))] = str(get("status") or "").strip().upper()
    res = {(_team(k[0]), k[1]) for k in (reserve or {})} if reserve else set()
    gone = []
    for who in five or []:
        k = _name(who)
        if listed.get(k) in OUT or (t, k) in res:
            gone.append(who)
    return gone


def short_lines(teams, five: dict, injuries=None, reserve: dict | None = None) -> dict:
    """``{team: [names out]}`` for each of ``teams`` with SHORT_AT or more of its five out."""
    out = {}
    for team in teams or []:
        gone = out_of(team, (five or {}).get(_team(team)) or [], injuries, reserve)
        if len(gone) >= SHORT_AT:
            out[team] = gone
    return out


def stamp(games, five: dict, reserve: dict | None = None) -> dict:
    """Each game's ``short_lines`` (``{team: [names out]}``, empty when neither line is short), from its own injury
    report; returns every short team's names."""
    every = {}
    for g in games or []:
        sl = short_lines((getattr(g, "home", ""), getattr(g, "away", "")), five,
                         getattr(g, "injuries", None) or [], reserve)
        try:
            g.short_lines = sl
        except AttributeError:
            continue
        every.update(sl)
    return every


def backs_short(team, home, away, lines: dict | None) -> bool:
    """True for a pick that backs ``team`` when its line is short and the other side's is not: the side measured to
    lose. Both short is no lean (olhealthfit: 3-3; counted after the fact, 20-20)."""
    if not lines or not team:
        return False
    t = _team(team)
    short = {_team(k) for k, v in lines.items() if v and len(v) >= SHORT_AT}
    other = _team(away) if t == _team(home) else _team(home) if t == _team(away) else ""
    return t in short and bool(other) and other not in short


#: The hold, said once (the Most Likely census, the Edge card's warning).
HOLD_WHY = "its offensive line is short two or more of its five starters"


def mark_cards(cards, games, info_only) -> int:
    """Every game card of a game with a short line carries ``short_lines`` and the line (`card_note`) among its
    warnings, which the Most Likely row it becomes keeps. With the hold on, a recommended moneyline or spread card
    backing the short team against a line that is not short goes to information (``info_only(card, why)``, the
    pipeline's own demotion). Returns how many cards it held."""
    by_pair = {frozenset((getattr(g, "home", ""), getattr(g, "away", ""))): g for g in games or []}
    held = 0
    for d in cards or []:
        g = by_pair.get(frozenset((d.get("home"), d.get("away"))))
        short = getattr(g, "short_lines", None) or {}
        if not short:
            continue
        d["short_lines"] = {t: list(v) for t, v in short.items()}
        d["warnings"] = list(d.get("warnings") or []) + [card_note(t, v) for t, v in sorted(short.items())]
        if (hold_on() and d.get("recommended") and str(d.get("bet_type") or "") in ("moneyline", "spread")
                and backs_short(d.get("team"), d.get("home"), d.get("away"), short)):
            info_only(d, f"Held: {HOLD_WHY}.")
            held += 1
    return held


def _join(names: list) -> str:
    names = [str(n) for n in names if n]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


_COUNT = {2: "Two", 3: "Three", 4: "Four", 5: "All five"}


def card_note(team: str, names: list) -> str:
    """The line a card of the game carries: "Two of NE's five starting offensive linemen are out (A and B)."."""
    n = len(names or [])
    return f"{_COUNT.get(n, str(n))} of {team}'s five starting offensive linemen are out ({_join(names)})."


def record_words(m: dict | None = None, held: bool | None = None) -> str:
    """What the record says, in sentences the report puts after the line itself; the last one says what we do."""
    m = m or MEASURED
    n = m["covered"] + m["failed"]
    s = (f"Since {m['since']}, teams missing two or more of their five starting linemen covered the closing spread "
         f"{m['covered']} times in {n} ({m['covered'] / n:.0%}) when the other team's line was not also short: under "
         f"half in {_WORDS.get(m['seasons_below'], m['seasons_below'])} seasons of "
         f"{_WORDS.get(m['seasons_n'], m['seasons_n'])}, and {m['unseen_covered']} times in "
         f"{m['unseen_covered'] + m['unseen_failed']} this season. As favorites they won {m['fav_won']:.0%} of the "
         f"time where the moneyline said {m['fav_market']:.0%}.")
    if hold_on() if held is None else held:
        return s + " So we do not back them on the moneyline or the spread; their players' numbers stay as they are."
    return s + (" That leans against them, but it is short of what we require before it changes a pick, so our "
                "numbers and picks stay as they are.")


_WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
          10: "ten", 11: "eleven"}
