"""College basketball: tonight's expected margin against the games his numbers come from.

A college player's November numbers came from games his club won by twenty. In January the same club is a small
favourite in its own conference and the same minutes hold fewer assists and rebounds. The site's blowout cut reads
the minutes; nothing read the numbers inside them. This module does:

    rel    = (tonight's margin - the club's mean final margin this season x n / (n + 6)) / 10 - the league's own mean
    assists  x exp(.059 x rel)
    rebounds x exp(.035 x rel)

``tonight's margin`` is the spread on his club's side (plus when it is favoured), ``n`` the club's games this season.

MEASURED on 133,010 games of men who play 20 or more minutes, three college seasons (2024-25, 2025-26, and 2026-27 to
27 December), on top of the site's own minutes cut. Fitted on one season and judged on another, four ways: assists
0.33%, 0.43%, 0.49% and 0.49% closer in squared error, rebounds 0.27%, 0.14%, 0.21% and 0.24%, better every time.
For games from 28 December to 31 January of the two past seasons, a club 12 to 20 points worse off than its usual
night made 0.916 of the assists said before and 0.990 after; rebounds 0.948 before and 0.991 after. Points moved
.016 and did not hold in every season, so they are left as they are, and so are threes. A combo reads its parts.

ON THE PICKS THEMSELVES IT PROVES NOTHING YET. Replayed over the 826 settled college picks of 15 November to
23 December 2026 it moved 317: the error of our chances (log loss) was .68617 without it and .68657 with it; .68323
against .68493 to 8 December, .68950 against .68842 after. The same moves shuffled among the picks did as well 38
times in 100. The box scores say it is right, the picks are too few to say it wins.

It changes which picks and tickets post, so it is OFF until the owner says so: ``QB_CBB_MARGIN=on``.
"""
from __future__ import annotations

import math
import os

ENV = "QB_CBB_MARGIN"
#: {stat: what ten points of margin are worth, in logs}. Measured above; nothing else is read.
SLOPE = {"ast": 0.059, "reb": 0.035}
#: The club's mean margin is read back toward level by this many games.
PRIOR_GAMES = 6.0
#: The most it may move a number, either way.
CAP = 0.20
#: A club counts toward the league's own mean from this many games.
LEAGUE_GAMES = 5
LEAGUES = ("cbb",)


def on() -> bool:
    return str(os.environ.get(ENV, "off")).strip().lower() in ("on", "1", "true", "yes")


def season_start(day: str) -> str:
    """The first of November of the season ``day`` belongs to."""
    y, m = int(str(day)[:4]), int(str(day)[5:7])
    return f"{y if m >= 11 else y - 1}-11-01"


def club_margins(conn, sport: str, day: str) -> dict:
    """``{club: (mean final margin, games)}`` this season before ``day``, with the league's own mean of the shrunk
    figure under ``None``. ``{}`` where the games table has none."""
    rows = conn.execute("SELECT home, away, home_score, away_score FROM games WHERE sport=? AND period>=? AND period<? "
                        "AND home_score IS NOT NULL AND away_score IS NOT NULL",
                        (sport, season_start(day), str(day)[:10])).fetchall()
    total: dict = {}
    for home, away, hs, as_ in rows:
        m = float(hs) - float(as_)
        for club, own in ((home, m), (away, -m)):
            if club:
                s = total.setdefault(club, [0.0, 0])
                s[0] += own
                s[1] += 1
    out = {c: (s / n, n) for c, (s, n) in total.items()}
    known = [shrunk(mean, n) for mean, n in out.values() if n >= LEAGUE_GAMES]
    if known:
        out[None] = (sum(known) / len(known), len(known))
    return out


def shrunk(mean: float, n: int) -> float:
    return mean * n / (n + PRIOR_GAMES)


def against_usual(club: str, spread, favourite: bool, margins: dict):
    """How many points better (plus) or worse (minus) than the club's usual night the market expects tonight, with
    the league's own mean taken out; None without a spread or without the club's games."""
    if spread is None or not margins or club not in margins:
        return None
    try:
        pts = abs(float(spread))
    except (TypeError, ValueError):
        return None
    mean, n = margins[club]
    league = margins.get(None, (0.0, 0))[0]
    return (pts if favourite else -pts) - shrunk(mean, n) + league


def factor(league: str, stat: str, gap, mix: dict | None = None):
    """``(multiplier, note)`` on the projection for a night ``gap`` points off the club's usual."""
    if league not in LEAGUES or gap is None or not on():
        return 1.0, ""
    if stat in SLOPE:
        parts, whole = {stat: 1.0}, 1.0
    else:
        parts = {p: max(0.0, float(v or 0.0)) for p, v in (mix or {}).items()}
        whole = sum(parts.values())
    if whole <= 0 or not any(p in SLOPE for p in parts):
        return 1.0, ""
    m = sum(w * math.exp(SLOPE.get(p, 0.0) * gap / 10.0) for p, w in parts.items()) / whole
    m = round(max(1.0 - CAP, min(1.0 + CAP, m)), 4)
    if abs(m - 1.0) < 0.005:
        return 1.0, ""
    word = "harder" if gap < 0 else "easier"
    return m, (f"The spread makes tonight {abs(gap):.0f} points {word} than his club's usual game this season: "
               f"{(m - 1) * 100:+.0f}% on the projection (measured on three college seasons)")
