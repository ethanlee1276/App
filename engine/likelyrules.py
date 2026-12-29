"""MOST LIKELY'S RULES THAT WAIT FOR THE OWNER'S WORD (29 December 2026): each its own switch, each off.

The owner: "most likely picks have been struggling ... figure out what works, what doesn't, what we can filter in, filter
out". Every rule here was read on the record before it was written, says so beside its switch, and keeps new picks off the
page only: a pick already posted stays (the main list's hold in engine/likely.build, and `remember` for the picks only the
matchup picks or the touchdown scenarios made), and a pick kept off still goes to the reports' parlays, which ask their own
rules of it. What is kept off is journaled as held back and graded, so each rule goes on being judged.

All the numbers are distinct picks posted since 20 October at the price each was posted at, settled to 27 December;
"early" is to 8 December (the NFL's to week 13), "late" after. About six ways of cutting each league's list were looked at,
so a rule that a shuffle matches one time in ten is a lead, not a finding.
"""
from __future__ import annotations

import os

#: {rule: the league, the switch (off unless it says on), the words the card and the counts give}.
#:
#: look: THE BOX SCORES DO NOT BACK IT (engine/secondlooks). The NBA's list, 7,055 picks at -42.8 units: neither of the
#: look's two numbers backs 2,804 of them at their price, and those made -112.8 (early -38.1, late -74.7); the 4,251 it
#: leaves made +70.0 (early +81.1, late -11.0). Votes shuffled inside a day, a market and a side refused -73.6 on
#: average (25.9), so about a third of the gain is which picks it is. READ AGAIN by a second reader from the box scores
#: up: 2,790 refused at -97.7, the rest +54.9 (a shuffle did as badly 16 times in 100); told nothing about who is out but
#: the last game's absentees, 2,717 at -60.5 and the rest +17.7 (47 in 100). The same day's priced bets that were NOT
#: posted, 55 in 100 or likelier (2,487), split the same way: not backed 992 at -61.5 (-27.3, -34.2), backed 1,471 at
#: +49.7 (+30.7, +18.9), 11 in 100. The NFL's look refuses no worse a pick than it keeps, so the NFL is not here.
#:
#: price: A PLAYER PROP AT NEAR EVEN MONEY OR LONGER. THE BOARD ALREADY DOES MOST OF THIS: since 31 October it asks 60 in
#: 100 of a prop on a number held at or under the books' own (likelyboard.tightened_reason), which a price needing under
#: 60 seldom clears. On paper the rule looks better than it is: of the NFL's 2,591 picks it refuses 259 that made -37.9
#: (47.1 hit, 55.0 needed; early -27.4 on 230, late -10.5 on 29), but 169 of them are weeks 7 and 8, before that, and 86
#: had been held back already and made -27.0. The 173 never held made -10.9, and since week 11 they are 25 at -1.4. Shuffled
#: inside a week, a market and a side, 21 in 100 did as badly. Leave it off.
#:
#: score: A TOUCHDOWN PRICED WELL ABOVE OUR OWN NUMBER. College football's touchdowns, our chance times the price under
#: .90: 477 hit 48.4 where the price needed 52.3 and we said 41.5, -38.7 units (early -27.4, late -11.3); the other 130
#: made +11.3. Shuffled inside a day: 7 to 10 times in 100 as bad. It takes four of every five of the page's touchdowns.
RULES = {"look": ("nba", "QB_NBA_LOOK_LIKELY", "none of our box-score numbers backs it at this price"),
         "price": ("nfl", "QB_NFL_LIKELY_PRICE", "a player prop at close to even money, which has lost for us"),
         "score": ("cfb", "QB_CFB_TD_PRICE", "a touchdown priced well above our own number")}

#: What a price must need before a prop is a Most Likely pick (`price`), and the least our chance times it may be (`score`).
NEEDS = .60
FAIR = .90

#: The picks the published board already carries (`remember`). An underscore key: dropped at the publish (engine/gate).
POSTED = "_likely_posted"


def on(rule: str) -> bool:
    return os.environ.get(RULES[rule][1], "off").strip().lower() in ("on", "1", "yes", "true")


def any_on(sport: str) -> bool:
    return any(on(k) for k, (sp, _env, _w) in RULES.items() if sp == str(sport or "").lower())


def _needs(row: dict):
    try:
        odds = float(row.get("odds"))
    except (TypeError, ValueError):
        return None
    if abs(odds) < 100:
        return None
    return 100. / (odds + 100.) if odds > 0 else -odds / (100. - odds)


def refusal(row: dict, sport: str, look: dict | None = None) -> str | None:
    """Why this new pick is not one, by whichever of the league's rules is on; None: no rule minds it. ``look`` is
    tonight's box-score table (engine/secondlooks.tonight). A row a rule cannot read is another bar's to refuse."""
    sp, market = str(sport or "").lower(), str(row.get("market") or "").lower()
    if (row.get("kind") or "prop") == "game" or not row.get("player"):
        return None
    needs = _needs(row)
    for rule, (league, _env, words) in RULES.items():
        if league != sp or needs is None or not on(rule):
            continue
        if rule == "look":
            from . import secondlooks
            bad = bool(look) and secondlooks.refuses(look, row)
        elif rule == "price":
            bad = market != "anytime_td" and needs < NEEDS - 1e-9
        else:
            try:
                bad = market == "anytime_td" and float(row.get("model_prob")) / needs < FAIR - 1e-9
            except (TypeError, ValueError):
                bad = False
        if bad:
            return words
    return None


def remember(result: dict, sport: str, public_path, date) -> int:
    """The picks the board this build replaces already carries, left on ``result`` for the one board to keep
    (`stamp`): the main list has its own hold, the matchup picks and the touchdown scenarios have none. Read only with a
    rule on. Returns how many."""
    if not any_on(sport) or not public_path:
        return 0
    import json
    from .gate import board_source
    from .lightboard import light_path
    for path in (light_path(public_path), public_path):
        try:
            with open(board_source(path), encoding="utf-8") as fh:
                doc = json.load(fh)
            break
        except (OSError, ValueError, TypeError):
            continue
    else:
        return 0
    if not isinstance(doc, dict) or str(doc.get("date") or "") != str(date or ""):
        return 0
    result[POSTED] = sorted({(str(r.get("player") or ""), str(r.get("market") or ""))
                             for r in (doc.get("likely_board") or {}).get("rows") or [] if isinstance(r, dict)})
    return len(result[POSTED])


def stamp(rows: list, result: dict, sport: str) -> int:
    """Mark (``rule_hold``) the one board's new picks a rule keeps off: those the main list did not make, which asked
    the same as it was built. Each goes to the reports' parlays and the Pick of the Day's pool, where the main list sends
    what it cuts, as it comes off the matchup picks they read. Returns how many."""
    if not any_on(sport):
        return 0
    from . import secondlooks
    from .potd import POOL_KEY
    look = secondlooks.tonight(result, sport)
    posted = {tuple(k) for k in result.get(POSTED) or ()}
    n = 0
    for r in rows:
        if (r.get("locked") or "likely" in (r.get("sources") or ())
                or (str(r.get("player") or ""), str(r.get("market") or "")) in posted):
            continue
        why = refusal(r, sport, look)
        if not why:
            continue
        if isinstance(result.get(POOL_KEY), list):
            result[POOL_KEY].append(dict(r))
        r["rule_hold"] = f"held back: {why}"
        n += 1
    return n
