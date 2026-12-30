"""THE NFL'S LAST WEEK: how likely a club already in the playoffs is to rest its first men, and who plays instead
(29 December 2026). The owner: "the best decisions for picks and the best data and predictions we could have".

engine/stakes says which clubs are in with one game left and takes no over on their first men. This says two things
more, for the reports and the Fantasy page, and moves no pick:

HOW LIKELY (`chance`). The 110 clubs certain of a playoff place before their last game, 2015 to 2025; 33 rested their
first men. Three things tell them apart: the seed cannot move any more (21 of 32 rested; 12 of 78 where it could), the
week off in the first round is still open to it (2 of 39), and the betting line: a club favoured by four points less
than its earlier lines say (`ratings`) has told somebody. Each season judged by a fit on the other ten: AUC 0.896
(0.731 without the line), log loss 0.363 against 0.611 for the plain 3 in 10. Fitted on 2015 to 2020 and judged on
2021 to 2025, 0.899; the other way round, 0.943. What it said and what happened: 4% said, 4% did (48 clubs); 17%, 10%
(21); 34%, 50% (10); 63%, 70% (10); 84%, 81% (21).

WHO PLAYS INSTEAD (`MEN`, `AFTER`). What each man got in those 33 games, against the same man's last eight and what is
usual of that (500 ordinary club-games of weeks 12 to 15). Held out by halves of the eleven seasons, the typical miss of
a projection that takes the chance and the share into account against one that does not, all 110 clubs:
  the quarterback's throws 16.0 to 12.0; the first back's carries 9.5 to 7.1; the first receiver's targets 4.5 to 3.7;
  the first tight end's 3.5 to 3.0; the second quarterback's throws 14.8 to 11.9; the fifth receiver's targets 2.5 to
  2.2. Better in both halves, each of them.
FLAT, so not used: the second back (6.7 to 6.7), the third and fourth receivers, the second and third tight ends. The
second receiver gets about half as much (2.7 targets for 4.9) in the pooled games, but 4.0 in the first half of the
seasons and 1.7 in the second, so nothing is claimed of him. The third back's carries (4.8 to 4.6) are said, not used.

Standard library only.
"""
from __future__ import annotations

import math

#: The chance's parts: the start, the seed settled, the week off still open, a point of the line's shortfall.
START, LOCKED, BYE_OPEN, GAP = -1.86, 1.08, -0.75, 0.27
#: …and without a betting line.
NO_LINE = (-1.07, 1.67, -1.66)
#: The shortfall is read between these (the study's own range).
GAP_RANGE = (-6.0, 14.0)
#: His coach has said they sit: every one of the study's clubs whose first men were announced out sat them, but news can
#: name one man of four.
ANNOUNCED = 0.95
#: …or that they play: read no higher than this. Not measured (no season's headlines are on file), and still a chance:
#: a coach who says so in the week has taken his men off at half time.
PLAYS = 0.15
#: A club's earlier lines count half as much every four weeks, and lean this much toward level.
HALF_LIFE, LEAN = 4.0, 0.6
#: What a first man gets when his club rests him, against an ordinary game of his (33 clubs; both halves of the seasons
#: beside it): throws 0.12 (0.15, 0.09), carries 0.08 (0.07, 0.10), a first receiver's targets 0.31 (0.18, 0.44), a
#: first tight end's 0.25 (0.33, 0.18).
MEN = {"QB": 0.12, "RB": 0.08, "WR": 0.31, "TE": 0.25}
#: What the men behind them got in those games: throws and yards, carries and yards, targets and yards.
AFTER = {"QB2": (20.4, 127.0), "RB2": (7.4, 33.0), "RB3": (5.5, 28.0), "WR4": (3.2, 17.0), "WR5": (3.3, 21.0)}
#: WHAT HIS FANTASY WEEK IS WORTH if his club rests its first men, against his usual one (30 December 2026; every club
#: already in before its last game, 2015 to 2025, by `chance`). The first man of a position scored next to nothing (0.00
#: to 0.01, whichever season is left out), though he gets a few throws or targets (`MEN`): a man who leaves after a
#: drive scores no touchdown. The second back, receiver and tight end got 0.36 of a usual week; the third man loses
#: nothing. Fitted on the seasons before 2025 and judged on it, the typical miss a man where the chance was 10% or more:
#: 14 first men 12.2 points off the usual week, 6.8 off `MEN`, 5.9 off this; 12 second men 5.5, then 5.0. Each season
#: held out in turn, at 25% or more: first men 0.6 better than `MEN` (standard error 0.2; 0.65 in 2015-20 and 0.54 since),
#: second men 0.9 better than no mark-down (0.25; 0.4 and 1.6).
WORTH = {"men": 0.0, "second": 0.36}
#: Below this a club is said to be playing on as usual (4 of 69 rested where the chance read under it).
LOW, HIGH = 0.25, 0.60


def _logit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def chance(locked: bool, bye_open: bool, gap: float | None = None, announced: bool = False) -> float:
    """The chance, 0 to 1, that a club already in rests its first men in its last game."""
    if announced:
        return ANNOUNCED
    if gap is None:
        a, b, c = NO_LINE
        return _logit(a + b * bool(locked) + c * bool(bye_open))
    lo, hi = GAP_RANGE
    return _logit(START + LOCKED * bool(locked) + BYE_OPEN * bool(bye_open) + GAP * max(lo, min(hi, float(gap))))


def ratings(games: list, week: int) -> tuple[dict, float]:
    """({club: points better than an average club}, points for being at home) off the betting lines of the weeks before
    ``week``: ``games`` are (week, home, away, points the home side was favoured by). ({}, 0.0) with too few."""
    rows = [g for g in games if g[0] < week]
    clubs = sorted({t for g in rows for t in g[1:3]})
    if len(rows) < 2 * len(clubs) or not clubs:
        return {}, 0.0
    at, n = {t: i for i, t in enumerate(clubs)}, len(clubs)
    m = [[0.0] * (n + 2) for _ in range(n + 1)]
    for i in range(n):
        m[i][i] = LEAN
    m[n][n] = 1e-6
    for wk, home, away, by in rows:
        w = 0.5 ** ((week - 1 - wk) / HALF_LIFE)
        row = ((at[home], 1.0), (at[away], -1.0), (n, 1.0))
        for i, a in row:
            for j, b in row:
                m[i][j] += w * w * a * b
            m[i][n + 1] += w * w * a * float(by)
    for i in range(n + 1):                                    # elimination, the largest row first
        p = max(range(i, n + 1), key=lambda r: abs(m[r][i]))
        m[i], m[p] = m[p], m[i]
        for r in range(i + 1, n + 1):
            f = m[r][i] / m[i][i]
            if f:
                for c in range(i, n + 2):
                    m[r][c] -= f * m[i][c]
    x = [0.0] * (n + 1)
    for i in range(n, -1, -1):
        x[i] = (m[i][n + 1] - sum(m[i][c] * x[c] for c in range(i + 1, n + 1))) / m[i][i]
    return {t: x[at[t]] for t in clubs}, x[n]


def shortfall(rated: tuple[dict, float], club: str, home: str, away: str, spread: float) -> float | None:
    """Points by which ``club`` is favoured less than its earlier lines say (``spread``: the home side's, below 0 when
    favoured)."""
    power, at_home = rated
    if home not in power or away not in power:
        return None
    due = power[home] - power[away] + at_home
    return (due + float(spread)) if club == home else -(due + float(spread))


def _lines(conn, season: int) -> list:
    """(week, home, away, points the home side was favoured by) of the season's played games."""
    out = []
    for wk, home, away, spread in conn.execute(
            "SELECT period, home, away, spread FROM games WHERE sport='nfl' AND season=? AND home_score IS NOT NULL "
            "AND spread IS NOT NULL", (int(season),)):
        digits = "".join(c for c in str(wk).split("W")[-1] if c.isdigit())
        if digits:
            out.append((int(digits), home, away, -float(spread)))
    return out


def second_passer(depth_rows, week: int) -> dict:
    """{club: the man this week's depth chart lists second at quarterback}, as the chart prints his name."""
    from .sources.depthcharts import team_charts
    try:
        chart = team_charts(depth_rows or [], week)["teams"]
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  the depth chart's second quarterbacks not read ({type(exc).__name__}: {exc})")
        return {}
    return {club: men[1] for club, rows in chart.items() for men in [r["players"] for r in rows if r["position"] == "QB"]
            if len(men) > 1}


def read(conn, picture: dict, games: list, race: dict | None = None, depth_rows=None, out=(), news=(),
         listed=(), board=None) -> dict:
    """{club: what its last game holds} for the clubs in ``picture``'s ``final_week`` (engine/restwatch), {} in every
    other week. ``games`` are the board's (home, away, spread, whether a book has posted it); ``race`` the playoff
    page's proofs (`stakes.raced`). Each: ``chance``, ``announced``, ``why`` it is in, ``seed`` where that is settled,
    ``said`` {word, title, source} where a headline in ``news`` settles it (engine/restnews; ``listed`` the men on the
    injury report, whose absence is no rest), ``open`` while the week off is still there to win, ``gap`` points short of
    its earlier lines, ``men`` [{player, pos}], ``second`` the back, receiver and tight end next behind them, and
    ``next`` [{player, role, volume, yards}] in order of the ball they got in such games. ``board``: the week ``games``
    are of, which the calendar turns; the picture's own turns when the last score of the week before is read."""
    from . import stakes
    from .restwatch import LAST_WEEK
    final = (picture or {}).get("final_week") or {}
    # (on the Monday that ends week 17 most clubs have one game left too, and the board is still last Sunday's)
    week = int(board or (picture or {}).get("week") or 0)
    if not final or week < LAST_WEEK:
        return {}
    season = int(picture["season"])
    rated = ratings(_lines(conn, season), week)
    rooms = stakes.order(conn, season, final, out)
    regulars = stakes.order(conn, season, final, out, stakes.MIN_GAMES)
    second, gone = second_passer(depth_rows, week) if depth_rows else {}, {stakes._name(n) for n in out}
    hurt = {stakes._name(n) for n in listed} | gone
    heard = {}
    if news:
        from . import restnews
        heard = restnews.said(news, {c: [n for n in f.get("names") or [] if stakes._name(n) not in hurt]
                                     for c, f in final.items()})
    got = {}
    for club, f in final.items():
        proved = (race or {}).get(club) or {}
        seed = proved.get("seed")
        # (with nothing proved, the playoff page not built, nobody is told what the club can still win)
        still = bool(proved) and not seed and not proved.get("top") and not proved.get("no_top")
        gap = next((shortfall(rated, club, g["home"], g["away"], g["spread"]) for g in games or []
                    if club in (g.get("home"), g.get("away")) and g.get("posted") and g.get("spread") is not None), None)
        told = heard.get(club) or {}
        announced = club in (picture.get("announced") or []) or told.get("word") == "rest"
        p = chance(bool(seed), still, gap, announced)
        if told.get("word") == "plays":
            p = min(p, PLAYS)
        men, behind = [], []
        for pos, rows in (rooms.get(club) or {}).items():
            men += [{"player": name, "pos": pos} for _u, name, key in rows if key in f["men"]]
            rest = [(name, key) for _u, name, key in rows if key not in f["men"]]
            if pos == "QB" and second.get(club) and stakes._name(second[club]) not in gone | set(f["men"]):
                rest = [(second[club], "")]
            first = 1 + (len(rest) < len(rows) if pos != "QB" else 1)
            behind += [{"player": name, "role": f"{pos}{n}", "volume": AFTER[f"{pos}{n}"][0], "yards": AFTER[f"{pos}{n}"][1]}
                       for n, (name, _k) in enumerate(rest, first) if f"{pos}{n}" in AFTER]
        slot = ("QB", "RB", "WR", "TE")
        two = [{"player": rows[1][1], "pos": pos} for pos, rows in (regulars.get(club) or {}).items()
               if pos != "QB" and len(rows) > 1 and rows[0][2] in f["men"]]
        got[club] = {"chance": round(p, 3), "announced": announced, "said": told or None,
                     "why": f["why"], "seed": seed, "open": still, "known": bool(proved), "gap": None if gap is None else round(gap, 1),
                     "men": sorted(men, key=lambda m: slot.index(m["pos"])),
                     "second": sorted(two, key=lambda m: slot.index(m["pos"])),
                     "next": sorted(behind, key=lambda m: slot.index(m["role"][:2]))}
    return got


def of_games(slate_games) -> list:
    """The slate's games as `read` takes them."""
    return [{"home": g.home, "away": g.away, "spread": g.spread, "posted": bool(getattr(g, "spread_measured", False))}
            for g in slate_games or []]


def share(last: dict | None, club: str, player: str) -> float:
    """What part of an ordinary game of his a first man should be counted on for in ``last`` (`read`): 1.0 for everyone
    else."""
    from . import stakes
    row = (last or {}).get(str(club or "").upper()) or {}
    who = stakes._name(player)
    for m in row.get("men") or []:
        if stakes._name(m["player"]) == who:
            return round(1.0 - row["chance"] * (1.0 - MEN[m["pos"]]), 4)
    return 1.0


def worth(last: dict | None, club: str, player: str) -> float:
    """What part of his usual fantasy points to count on (`WORTH`): 1.0 for everyone a rest does not touch."""
    from . import stakes
    row = (last or {}).get(str(club or "").upper()) or {}
    who = stakes._name(player)
    for part, left in WORTH.items():
        if any(stakes._name(m["player"]) == who for m in row.get(part) or []):
            return round(1.0 - row["chance"] * (1.0 - left), 4)
    return 1.0


def resting(last: dict | None, club: str, player: str) -> bool:
    """Whether he is a first man of a club in ``last`` (`read`) that may well rest him: said, or `LOW` or likelier."""
    row = (last or {}).get(str(club or "").upper()) or {}
    return bool(row) and row["chance"] >= LOW and share(last, club, player) < 1.0


# --- the words ------------------------------------------------------------------------------------------------------
ROLES = {"QB": "quarterback", "RB": "running back", "WR": "receiver", "TE": "tight end"}
#: What the man behind gets, said: in the 33 games in which a club rested its first men.
GETS = {"QB": "threw {v:.0f} passes for {y:.0f} yards", "RB": "had {v:.0f} carries for {y:.0f} yards",
        "WR": "had {v:.0f} targets and {y:.0f} yards"}
IN = {"division": "have won their division", "berth": "are already in the playoffs"}


def _and(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def say(row: dict, name: str) -> list:
    """The report's sentences on one club (``row`` of `read`, ``name`` as the report calls it, "The Bills"): how likely
    its first men are to sit and why, who they are, and who gets the ball if they do."""
    # What speaks for a rest and what against it, each on its own side of the "because".
    rest, play = [], []
    if row.get("seed"):
        rest.append(f"their place is settled as the number {row['seed']} seed")
    elif row.get("open"):
        play.append("they can still win the week off in the first round")
    elif row.get("known", True):
        play.append("their place in the order can still move")
    gap = row.get("gap")
    if gap is not None and gap >= 3.0:
        rest.append(f"the betting line rates them {gap:.0f} points below what their earlier games say")
    elif gap is not None and row.get("seed"):
        play.append("the betting line rates them about as high as their earlier games say" if gap > -3.0 else
                    f"the betting line rates them {-gap:.0f} points above what their earlier games say")
    up, down = (rest, play) if row["chance"] >= LOW else (play, rest)
    why = (f", because {_and(up)}" if up else "") + (f", though {_and(down)}" if down else "")
    head = f"{name} {IN[row['why']]}, and this is their last game of the regular season. "
    told = row.get("said") or {}
    by = f" ({told['source'] + ': ' if told.get('source') else ''}{chr(8220)}{told['title']}{chr(8221)})" if told else ""
    if row.get("announced"):
        head += f"They have said they will rest first-choice players{by}"
    elif told.get("word") == "plays":
        head += f"They have said their first-choice players will play{by}, though a team can still take them off early"
    else:
        word = ("We expect them to rest their first-choice players" if row["chance"] >= HIGH else
                "They may rest their first-choice players" if row["chance"] >= LOW else
                "We expect their first-choice players to play")
        head += f"{word}: we put the chance of a rest at {100 * row['chance']:.0f}%{why}"
    out = [head]
    men = [m["player"] for m in row.get("men") or []]
    if row["chance"] < LOW or not men:
        return out
    out.append(f"If they rest them, {_and(men)} would leave early or not play. In the 33 games since 2015 in which a team did "
               "this, its quarterback threw 3 passes on average and its first running back had 1 carry")
    parts: dict = {}
    for m in row.get("next") or []:
        parts.setdefault((m["role"][:2], m["volume"], m["yards"]), []).append(m["player"])
    said = [f"{_and(who)} (a {ROLES[pos]} in this "
            f"spot {GETS[pos].format(v=v, y=y)})" for (pos, v, y), who in parts.items()]
    if said:
        out.append("The ball would go to " + "; ".join(said))
    out.append("Our projections and simulations of this game count on the first-choice players for all of it, and we "
               "take no over on them")
    return out


def short(row: dict, name: str) -> str:
    """The same in one sentence, for the report's short version: "" where the first men are expected to play."""
    men = [m["player"] for m in row.get("men") or []]
    if row["chance"] < LOW or not men:
        return ""
    if row.get("announced"):
        return (f"{name} have said they will rest first-choice players, with their place in the playoffs won: "
                f"{_and(men)} may play little or not at all")
    return (f"{name} have their place in the playoffs won and may rest {_and(men)}: we put the chance at "
            f"{100 * row['chance']:.0f}%")


def card_note(row: dict, player: str) -> str:
    """What the card of a first man who may be rested opens on."""
    head = (f"{player}'s team has said it will rest first-choice players" if row.get("announced") else
            f"{player} may be rested: his team is already in the playoffs, and we put the chance at "
            f"{100 * (row.get('chance') or 0):.0f}%")
    return f"{head}. This read only holds if he plays his usual part"


#: How the note on a pick begins (`warn_picks` finds its own again on a pick carried from build to build).
PICK_NOTE = "This team may rest its starters: "


def warn_picks(result: dict) -> int:
    """Every pick on a first man who may be rested says so (its page's notes), and one that went up before the news and
    stays up as posted says that instead of "no book is quoting this number". No pick is added, moved or taken off.
    How many carry it."""
    last, n = (result or {}).get("last_game") or {}, 0
    rows = [*(result.get("most_likely") or []), *((result.get("likely_board") or {}).get("rows") or []),
            *(result.get("recommendations") or []), *(result.get("long_shots") or []),
            *(result.get("longshot_watch") or [])]
    for r in {id(r): r for r in rows if isinstance(r, dict) and r.get("player")}.values():
        kept = [w for w in r.get("warnings") or [] if not str(w).startswith(PICK_NOTE)]
        if resting(last, r.get("team"), r.get("player")):
            row = last[str(r["team"]).upper()]
            under = str(r.get("side") or "").strip().lower() in ("under", "no")
            kept.insert(0, PICK_NOTE + ("it has said so" if row.get("announced") else
                                        f"we put the chance at {100 * row['chance']:.0f}%")
                        + (f". If {r['player']} never comes on, the bet is usually given back" if under else
                           f". {r['player']} could be taken off early or not play"))
            if r.get("locked") and not under:
                r["lock_note"] = ("Since this went up, his team has clinched its place and may rest him. Shown as "
                                  "posted.")
            n += 1
        if kept or r.get("warnings"):
            r["warnings"] = kept
    return n
