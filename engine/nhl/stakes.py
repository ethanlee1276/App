"""THE NHL'S LAST WEEKS: what a club is still playing for, and who sits because of it (29 December 2026).

The owner: "knowing where we are in the seasons and who's going to be used and who's not and who's clinched and who's
not". The NFL's rule is engine/stakes, the NBA's engine/nba/stakes; this is hockey's.

WHERE A CLUB STANDS is proved off the points alone, whatever the games left bring (`engine/seasonrace.proved`, the
playoff page's own proof; 84 games a club from 2026-27): "in", "out", or still racing.

MEASURED on the four full seasons 2022-23 to 2025-26, 5,248 games, each man who had played one of his club's last three:

    WHO SITS. A first man (a forward who runs 17.5 minutes, a defenceman 21) of a club already in: 29% of 317 in its last
    game (15, 26, 33 and 39% by season), 14% of 511 with two or three left, 7% of 568 with four to six, 4 to 5% before
    that; on any other club 3 to 5%, and a club that is out sits its first men no more than usual (4% of 301).
    THE NET. The goalie who started most of the last twenty starts two of three rested nights and one of three on the
    second night of a back-to-back (847); for a club already in, 42% of its last games (36).
    HIS MINUTES, if he plays, on a club whose season is settled either way: a first man .95 of what he would run in the
    last game and .98 with two or three left, a fourth-line man 1.13 and 1.05. Made on three seasons and tried on the
    fourth, the squared error of the last three games' minutes went 6.66 to 6.46, 6.25 to 6.29, 6.43 to 5.80 and 6.78 to
    5.94: better in three of four.

FLAT, so not read: more than three games left, what a man makes of a minute (goals, points, shots) at any point of the
run-in, a club still racing, the first night after the holiday break (6.23 goals a game in 56 games, 5.99 around it), a
week or more off (5.59 in 49), a third game in four nights, a trip's fourth game or later, and a traded man's minutes.

What it does: the game report says where each club stands (`words`, engine/leaguereport.nhl_facts), and the second look
(engine/nhl/secondlook, off) reads the minutes (`minutes`). It holds no pick.
"""
from __future__ import annotations

#: The report says it from this many games left (tonight's counted); men sit, and minutes move, only in the last three.
SAID, LAST = 10, 3
#: A first man's minutes and a fourth-line man's, as (forward, defenceman).
FIRST, FOURTH = (17.5, 21.), (13., 16.)
#: (his part, whether it is the last game) -> his minutes against what he would run.
RUN = {("first", True): .95, ("first", False): .98, ("fourth", True): 1.13, ("fourth", False): 1.05}


def standing(conn, season: int, today: str = "") -> dict:
    """{club: {"state": "in", "out" or "", "left": its games left with tonight's}} for each club in its last `SAID`
    games. {} before that."""
    from .. import seasonrace, standings
    rows = [r for r in standings.team_rows(standings.compute(conn, "nhl", season, today or None)) if r.get("team")]
    left = {r["team"]: seasonrace.SEASON_GAMES["nhl"] - int(r.get("games") or 0) for r in rows}
    if not any(0 < n <= SAID for n in left.values()):
        return {}
    facts = seasonrace.proved("nhl", rows, left)
    return {t: {"state": "in" if facts[t]["in"] else "out" if facts[t]["out"] else "", "left": n}
            for t, n in left.items() if 0 < n <= SAID}


def minutes(stand: dict | None, toi: float, defence: bool) -> float:
    """What to multiply his minutes by tonight: 1.0 unless his club's season is settled and it is in its last three."""
    if not stand or not stand.get("state") or not 0 < int(stand.get("left") or 0) <= LAST:
        return 1.
    d = 1 if defence else 0
    part = "first" if toi >= FIRST[d] else "fourth" if toi < FOURTH[d] else ""
    return RUN.get((part, stand["left"] == 1), 1.)


def words(stand: dict | None) -> str:
    """The report's line for a club, after its name and a colon, or ""."""
    if not stand:
        return ""
    n, state = int(stand.get("left") or 0), stand.get("state")
    if not 0 < n <= SAID:
        return ""
    when = "this is its last game of the regular season" if n == 1 else f"{n} games left, tonight's counted"
    if state == "in":
        if n == 1:
            return (f"already in the playoffs, and {when}. Clubs in that spot sat about 3 in 10 of their top forwards and "
                    "defencemen, where 1 in 30 is usual, and often rested the first goalie")
        if n <= LAST:
            return (f"already in the playoffs, with {when}. Clubs in that spot sat about 1 in 7 of their top forwards and "
                    "defencemen, where 1 in 30 is usual")
        return f"already in the playoffs, with {when}"
    if state == "out":
        return f"out of the playoff race, {'and' if n == 1 else 'with'} {when}. Clubs in that spot rarely rest their best men"
    return f"still playing for its place, {'and' if n == 1 else 'with'} {when}"
