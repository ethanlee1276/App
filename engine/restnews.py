"""WHAT A CLUB HAS SAID ABOUT RESTING ITS STARTERS, off the headlines the site already reads (29 December 2026).

A week after a club has won its place its coach is asked one question, and the answer is a headline: "Chiefs to rest
Patrick Mahomes", "Lions won't rest starters in Week 18". The site read none of it: an announced rest reached the picks
only through a line typed into data/nfl_rest_watch.json by hand. This reads ESPN's newsroom (engine/sources/espnnews,
each story tagged with its teams and players) and the headline feeds (web/data/news.json). Nothing new is fetched for
the page: both are read every few minutes already.

WHAT COUNTS. A headline no older than MAX_AGE_S about one of the clubs asked for (each already in, with one game left):
"rest" where it says its men will be rested or sit, "plays" where it says they will not be. "Could", "may" and "decides
whether" say nothing and are left alone. A headline naming two clubs is given to the one it names last before the words
that say so. The newest one wins.

WHERE IT GOES. engine/lastgame: what the report says and how likely a rest is. NOT WHICH BETS ARE TAKEN: that needs
QB_REST_NEWS=on (off until the owner has said so): then a club that has said so is treated as one in the hand-kept file.

Standard library only; it fetches nothing itself.
"""
from __future__ import annotations

import os
import re
import time

from .sources.espninjuries import DENIED, RESTED

ENV = "QB_REST_NEWS"
MAX_AGE_S = 6 * 86400
_SITS = re.compile(
    r"\b(?:will|to|set to|expected to|going to)\s+(?:sit|rest|be rested|be benched)\b(?!\s+(?:of|on|up|at|down|behind|"
    r"atop|assured)\b)(?!\s+in\s+(?!week\b|(?:the\s+)?(?:season\s+|regular-season\s+)?finale))(?!\s+out\s+(?!week|the|sunday|saturday|vs|against|season|regular|finale))|"
    r"\b(?:stars|starters|regulars|quarterback|qb)\s+(?:resting|sitting)\b(?!\s+(?:on|at|up|down)\b)|"
    r"\brest(?:s|ing)?\s+(?:(?:his|their|its|most|many|several|some|all|key|of|the|healthy)\s+)*(?:starters|stars|regulars)\b", re.I)
#: A healthy first man who "won't play" is being rested; of a hurt one it is an injury, so these count only beside the
#: name of a first man the injury report does not list.
_MAN = re.compile(r"\b(?:to|will)\s+(?:not\s+play|be\s+held\s+out|be\s+inactive)\b|\bwon[’']?t\s+play\b|\bheld out\b", re.I)
_PLAYS = re.compile(
    r"\b(?:starters|regulars|stars)(?:\s+(?:will|to|are going to|expected to|set to))?\s+play\b(?!\s*ers)|"
    r"\b(?:will|to|plans? to|going to)\s+(?:play|start)\s+(?:(?:his|their|its|healthy|all|the)\s+)*(?:starters|regulars)\b", re.I)
_MAYBE = re.compile(r"\b(?:could|may|might|would|should|whether|if|consider(?:s|ing)?|undecided|weigh(?:s|ing)?|debate|"
                    r"decision on|which|who|will .*\?|fantasy|start[ -]em|free agency|preseason|pro bowl)\b|\?", re.I)


def on() -> bool:
    """Whether a headline alone takes a club's bets off (`restwatch.picture`): off until the owner has said so."""
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def word(title: str) -> str:
    """"rest", "plays", "man" (`_MAN`) or "" for one headline."""
    text = str(title or "")
    if _MAYBE.search(text):
        return ""
    if DENIED.search(text) or _PLAYS.search(text):
        return "plays"
    return "rest" if _SITS.search(text) or RESTED.search(text) else "man" if _MAN.search(text) else ""


def said(items, clubs: dict, now: float | None = None) -> dict:
    """{club: {"word", "title", "source", "epoch"}} for the clubs a headline has spoken of. ``clubs`` is {code: the
    names of its healthy first men}; ``items`` the headline rows (``title``, ``epoch``, ``source``). Every club's
    nickname is known, so "Eagles to rest starters vs. Bills" is never the Bills' news."""
    now = time.time() if now is None else now

    def spell(words):
        return re.compile(r"\b(?:" + "|".join(re.escape(w) for w in words if w) + r")\b", re.I)
    from .nflrefs import _nicknames
    men = {code: spell(m) if m else None for code, m in (clubs or {}).items()}
    names = [(code, rx) for code, rx in men.items() if rx]
    known = _nicknames()
    names += [(code, spell((nick,))) for nick, code in known.items()]
    out: dict = {}
    for r in sorted(items or [], key=lambda x: -float(x.get("epoch") or 0)):
        epoch, title = float(r.get("epoch") or 0), str(r.get("title") or "")
        if not epoch or now - epoch > MAX_AGE_S or epoch - now > 3600:
            continue
        w = word(title)
        if not w:
            continue
        at = min((m.start() for rx in (_SITS, RESTED, DENIED, _PLAYS, _MAN) for m in rx.finditer(title)), default=len(title))
        spots = [(m.start(), code) for code, rx in names for m in rx.finditer(title)]
        if not spots:                                         # "Allen rests" with the story tagged to one club
            spots = [(0, known[t.lower()]) for t in r.get("teams") or [] if str(t).lower() in known]
        before = [s for s in spots if s[0] < at] if len({c for _i, c in spots}) > 1 else []
        code = max(before)[1] if before else spots[0][1] if len({c for _i, c in spots}) == 1 else None
        if code not in men or (w == "man" and not (men[code] and men[code].search(title))):
            continue
        out.setdefault(code, {"word": "rest" if w == "man" else w,
                              "title": title[:200], "source": str(r.get("source") or ""), "epoch": epoch})
    return out


def headlines(news_path: str = "web/data/news.json") -> list:
    """Every NFL headline on hand: ESPN's newsroom and the feeds' file. What cannot be read is said and left out."""
    from .newsqb import load_headlines
    rows = load_headlines(news_path, "nfl")
    try:
        from .sources import espnnews
        rows = rows + (espnnews.fetch("nfl") or [])
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  ESPN's newsroom not read for rests ({type(exc).__name__}: {exc})")
    return rows
