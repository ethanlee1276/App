"""A player who plays through a questionable tag: his catches, yards and carries come in under his form (step AJE,
29 November 2026).

Ethan, 29 November 2026: "create new ideas that could help select better picks, better player prop picks". A man
listed questionable who plays is playing hurt. Since step ACA the board builds his props once his club's inactives
are posted and he is not on them (engine/sources/injuries.clear_the_active keeps the old tag as ``cleared``), and
from then on it priced him as if he were healthy: his own tag moved nothing.

WHAT WAS MEASURED, before anything was built (hurtfit.py, every receiver's and back's game 2017-2026 from his fourth
game, against the board's base: his form, his last season, the defence step):

  * Receivers, tight ends and backs who played through a questionable tag came in further under the base than men
    on no report: catches and receiving yards in every one of the ten seasons, a back's rushing yards in all ten,
    his carries in eight. Pooled (MEASURED): catches 0.892 of the base where men on no report made 0.985;
    receiving yards 0.863 against 0.980; carries 0.937 against 1.004; rushing yards 0.893 against 1.008. A
    quarterback's passing showed nothing (0.99 against 0.99), so he is left alone.
  * The cut each market takes (MULT) is sized by the house's one-standard-error rule on three of 2022-2025 and
    scored on the fourth: it improved every held-out season in all four markets (rushing yards' 2023 fold chose no
    cut) and every unseen one (2017-2021, 2026) for catches, receiving yards and rushing yards; carries came out
    slightly worse in two of the five unseen seasons (2017 and 2020, about a tenth of a percent; the bar allows
    two). The cut is smaller than the gap because a single game swings far more than the gap.
  * OUR OWN PICKS, 2026: 33 of 3,673 graded NFL picks were on a man tagged questionable that week (overs on
    receivers 5-6 where we said 64%). Too few to judge either way: books take most of those props down, and the
    board held them until the inactives. Since step ACA the cleared man's props are built, so the record will see
    more of them.
  * Touchdowns lean the same way (about a tenth fewer than his rate said, pooled) but swing too much season to season
    to act on, so the touchdown model is left alone.

WHAT IT DOES: in the projection's lineup step (engine/projection, outside the hand-tuned cap, beside the quarterback
change and a teammate out), an NFL receiver, tight end or back still listed questionable or a game-time decision,
or cleared to play from one by the inactives, has MULT taken off his catches, receiving yards, carries and rushing
yards, with a reason line on the card. Off without a deploy: ``sudo ./deploy/setenv.sh QB_PLAYING_HURT off``.

Standard library only.
"""
from __future__ import annotations

#: The multiplier each measured market takes (hurtfit.py: 1 + the cut fitted on 2022-2025).
MULT = {"receptions": 0.92, "rec_yds": 0.91, "rush_att": 0.95, "rush_yds": 0.97}
#: The positions each market reaches, as the fit read them (a quarterback showed nothing; rushing was read for backs).
_BACKS = frozenset({"RB", "HB", "FB"})
POSITIONS = {"receptions": frozenset({"WR", "TE"}) | _BACKS, "rec_yds": frozenset({"WR", "TE"}) | _BACKS,
             "rush_att": _BACKS, "rush_yds": _BACKS}
#: The designations that count, as the board spells them (a game-time decision is a questionable tag by another name).
TAGS = frozenset({"QUESTIONABLE", "GTD"})
#: What the fit found, said on the card: actual over the base, pooled 2017-2026, tagged against on no report.
MEASURED = {"receptions": (0.892, 0.985), "rec_yds": (0.863, 0.980), "rush_att": (0.937, 1.004),
            "rush_yds": (0.893, 1.008)}
#: Off without a deploy: ``sudo ./deploy/setenv.sh QB_PLAYING_HURT off``.
HOLD_ENV = "QB_PLAYING_HURT"
#: The words a market takes on the card.
WORDS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_att": "carries", "rush_yds": "rushing yards"}


def on() -> bool:
    """The cut is on unless QB_PLAYING_HURT says off."""
    import os
    return os.environ.get(HOLD_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _team(t) -> str:
    from .divisions import canonical
    return canonical("nfl", str(t or ""))


def _name(n) -> str:
    """The board's folded name with its spaces dropped too, so "D.J. Moore" and "DJ Moore" are one man (his team
    keeps two men of one name apart)."""
    from .sources.oddsapi import normalize_name
    return normalize_name(str(n or "")).replace(" ", "")


def tag_of(prop, injuries) -> tuple:
    """``(tag, cleared)``: his questionable tag this week ("QUESTIONABLE" or "GTD", else "") and whether the
    inactives have cleared him to play from it (engine/sources/injuries.clear_the_active)."""
    who, team = _name(getattr(prop, "player", "")), _team(getattr(prop, "team", ""))
    for inj in injuries or []:
        if _name(getattr(inj, "player", "")) != who:
            continue
        if team and getattr(inj, "team", "") and _team(getattr(inj, "team", "")) != team:
            continue
        status = str(getattr(inj, "status", "") or "").upper()
        if status in TAGS:
            return status, False
        if status == "ACTIVE" and str(getattr(inj, "cleared", "") or "").upper() in TAGS:
            return str(inj.cleared).upper(), True
    return "", False


def effect(prop, game, sport: str = "nfl") -> tuple:
    """(multiplier, reason) for one prop: MULT for an NFL receiver's or back's measured market when he plays through
    a questionable tag, else (1.0, "")."""
    if str(sport or "nfl") != "nfl" or not on():
        return 1.0, ""
    market = getattr(prop, "market", "")
    mult = MULT.get(market)
    if mult is None or str(getattr(prop, "position", "") or "").upper() not in POSITIONS[market]:
        return 1.0, ""
    tag, cleared = tag_of(prop, getattr(game, "injuries", None))
    if not tag:
        return 1.0, ""
    tagged, plain = MEASURED[market]
    gap = round((1 - tagged / plain) * 100)
    how = "listed questionable" if tag == "QUESTIONABLE" else "a game-time decision"
    who = getattr(prop, "player", "") or "The player"
    now = f"{who} was {how} this week and is active" if cleared else f"{who} is {how} this week"
    return mult, (f"Playing hurt: {now}, and since 2017 players who played through a questionable tag came in about "
                  f"{gap}% under their usual {WORDS[market]} (measured) (×{mult:.2f})")
