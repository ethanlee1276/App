"""WHAT A CLUB HAS SAID ABOUT RESTING ITS STARTERS, off the headlines the site already reads (29 December 2026).

A week after a club has won its place its coach is asked one question, and the answer is a headline: "Chiefs to rest
Patrick Mahomes", "Lions won't rest starters in Week 18". The site read none of it: an announced rest reached the picks
only through a line typed into data/nfl_rest_watch.json by hand. This reads ESPN's newsroom (engine/sources/espnnews,
each story tagged with its teams and players) and the headline feeds (web/data/news.json). Nothing new is fetched for
the page: both are read every few minutes already.

WHAT COUNTS. A headline no older than MAX_AGE_S about one of the clubs asked for (each already in, with one game left).
"rest" where it says its STARTERS (stars, regulars) will rest or sit, or says so of one of its healthy first men by name;
"plays" where it says its starters will not be rested, or will play. Nothing else is news here: "put doubts to rest", a
linebacker who will sit, a man with a sore ankle, a suspension, a week off and "won't rest until" all read as a rest
until the check of 29 December 2026, and a report would have printed them as what the club had said. "Could", "may" and
"decides whether" say nothing. A headline naming two clubs is given to the one it names last before the words that say
so. The newest one wins.

WHERE IT GOES. engine/lastgame: what the report says and how likely a rest is. NOT WHICH BETS ARE TAKEN: that needs
QB_REST_NEWS=on (off until the owner has said so): then a club that has said so is treated as one in the hand-kept file.

Standard library only; it fetches nothing itself.
"""
from __future__ import annotations

import os
import re
import time

ENV = "QB_REST_NEWS"
MAX_AGE_S = 6 * 86400
#: The men a club rests, as headlines call them.
_THEM = r"(?:(?:his|their|its|most|many|several|some|all|key|other|of|the|healthy|veteran)\s+)*(?:starters|stars|regulars)\b"
#: ...and that they will.
_WILL = r"(?:will|to|(?:are\s+)?(?:set|expected|going)\s+to)"
#: What a man who is rested does ("sit on", "sit atop", "rest up" are other words).
_DOES = r"(?:sit|rest|be\s+rested)\b(?!\s+(?:on|up|at|down|behind|atop|back|well|first|alone|until)\b)"
_SITS = re.compile(rf"\b(?:rest|sit|bench)(?:s|t?ing)?\s+{_THEM}|\b{_THEM}\s+(?:{_WILL}\s+{_DOES}|(?:are\s+)?(?:resting|sitting)\b"
                   r"(?!\s+(?:on|at|up|down|back)\b))", re.I)
_NOT = (r"\b(?:not|never|won[’']?t|isn[’']?t|aren[’']?t|don[’']?t|doesn[’']?t|wouldn[’']?t|no\s+(?:plans?|intention)|"
        r"rather\s+than|instead\s+of)\b")
_DENIED = re.compile(rf"{_NOT}(?:\s+[\w’'-]+){{0,3}}?\s+(?:rest|sit|bench)(?:t?ing)?,?\s+{_THEM}|"
                     rf"\b{_THEM}\s+(?:[\w’'-]+\s+){{0,2}}?{_NOT}(?:\s+[\w’'-]+){{0,2}}?\s+(?:rest|sit|be\s+rested)\b", re.I)
_PLAYS = re.compile(rf"\b{_THEM}\s+{_WILL}\s+play\b|"
                    rf"\b(?:will|to|plans?\s+to|going\s+to)\s+(?:play|start)\s+{_THEM}", re.I)
#: Between a man's name and what he does, or the verb and his name: other names, and the words that join them.
_NAMES = r"(?:,?\s+(?-i:(?:and|QB|RB|WR|TE|[A-Z][\w.’'-]*)))*?,?\s+"
#: A man out for any other reason, or a rest that is not this week's.
_OTHER = re.compile(r"\b(?:injur\w*|hurt|hamstring|ankle|knee|calf|groin|foot|toe|hip|quad|shoulder|elbow|wrist|"
                    r"finger|thumb|rib\w*|chest|neck|concussion|protocol|illness|ill|sick|personal|suspen\w*|disciplin\w*|"
                    r"missing|violat\w*|surgery|sprain\w*|strain\w*|torn|bye|wild[ -]card|divisional)\b", re.I)
_MAYBE = re.compile(r"\b(?:could|may|might|would|should|whether|if|consider(?:s|ing)?|undecided|weigh(?:s|ing)?|debate|"
                    r"decision on|which|who|will .*\?|fantasy|start[ -]em|free agency|preseason|pro bowl)\b|\?", re.I)


def on() -> bool:
    """Whether a headline alone takes a club's bets off (`restwatch.picture`): off until the owner has said so."""
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def word(title: str) -> str:
    """"rest", "plays" or "" for what one headline says of a club's starters."""
    text = str(title or "")
    if _MAYBE.search(text) or _OTHER.search(text):
        return ""
    if _DENIED.search(text) or _PLAYS.search(text):
        return "plays"
    return "rest" if _SITS.search(text) else ""


def _rested(title: str, name: str, last: bool) -> bool:
    """Whether the headline says ``name``, a healthy first man, will be rested (his last name alone too with ``last``)."""
    if _MAYBE.search(title) or _OTHER.search(title) or re.search(_NOT + r"(?:\s+[\w’'-]+){0,3}?\s+(?:rest|sit)", title, re.I):
        return False
    parts = [re.escape(name)] + ([re.escape(w) for w in name.split()[1:] if len(w) > 3] if last else [])
    who = r"\b(?:" + "|".join(parts) + r")\b"
    return bool(re.search(rf"\b(?:rest|sit)(?:t?ing)?\b{_NAMES}(?:\w+\s+)?{who}", title, re.I) or re.search(
        rf"{who}(?:{_NAMES}|\s+)(?:(?:will|to|(?:is\s+)?(?:set|expected|going)\s+to)\s+(?:{_DOES}|not\s+play\b|"
        rf"be\s+(?:held\s+out|inactive)\b)|won[’']?t\s+play\b)(?!\s+(?:in\s+)?(?:the\s+)?second\b)", title, re.I))


def said(items, clubs: dict, now: float | None = None) -> dict:
    """{club: {"word", "title", "source", "epoch"}} for the clubs a headline has spoken of. ``clubs`` is {code: the
    names of its healthy first men}; ``items`` the headline rows (``title``, ``epoch``, ``source``). Every club's
    nickname is known, so "Eagles to rest starters vs. Bills" is never the Bills' news."""
    from .nflrefs import _nicknames
    now = time.time() if now is None else now
    known = _nicknames()
    names = [(code, re.compile(r"\b" + re.escape(nick) + r"\b", re.I)) for nick, code in known.items()]
    names += [(code, re.compile(r"\b" + re.escape(m) + r"\b", re.I)) for code, men in (clubs or {}).items() for m in men or () if m]
    out: dict = {}
    for r in sorted(items or [], key=lambda x: -float(x.get("epoch") or 0)):
        epoch, title = float(r.get("epoch") or 0), str(r.get("title") or "")
        if not epoch or now - epoch > MAX_AGE_S or epoch - now > 3600:
            continue
        spots = [(m.start(), code) for code, rx in names for m in rx.finditer(title)]
        w, code = word(title), None
        if w:
            at = min(m.start() for rx in (_SITS, _DENIED, _PLAYS) for m in rx.finditer(title))
            # "Coach will rest starters", the story tagged to one club
            who = spots or [(0, known[t.lower()]) for t in r.get("teams") or [] if str(t).lower() in known]
            before = [s for s in who if s[0] < at] if len({c for _i, c in who}) > 1 else []
            code = max(before)[1] if before else who[0][1] if len({c for _i, c in who}) == 1 else None
        else:
            here = {c for _i, c in spots}
            code = next((c for c, men in (clubs or {}).items() for m in men or () if m and _rested(title, m, c in here)), None)
            w = "rest" if code else ""
        if w and code in (clubs or {}):
            out.setdefault(code, {"word": w, "title": title[:200], "source": str(r.get("source") or ""), "epoch": epoch})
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
