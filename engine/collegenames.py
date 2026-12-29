"""College basketball's namesakes: which schools' games under one name are one man's (29 December 2026).

The game logs (player_game_logs) name a man and carry no number for him, so every reader that asks for "his games" by
name gets every man's who has it. The pros' names are unique (engine/sources/nflverse and engine/nhlnames hold the few
that were not); Division I's are not: 36 names were on two schools' rosters on 28 December 2026, and at both Kansas
and UCLA plays a Trent Perry, 5 minutes a game at one and 30 at the other.

THE RULE. A college player plays for one school a season, so a name in two schools' games of the SAME season is two
men (ESPN's own ids say so for 116 of the 117 such pairs in the 2026-27 boxes). A name whose other school is another
season's is one man who transferred, as far as the logs can tell. A pro does change clubs within a season, so none of
this is asked of the NBA or the WNBA.

Who reads it: the Sim Games (engine/simcourtboard.player_games: each man in his own school's sims), the board's
histories (nba_build.player_history: one man's games, never the two together) and its longer reads of his shooting
and his rates (engine/nba/shooting, engine/nba/rates). Standard library only.
"""
from __future__ import annotations

SPORT = "cbb"


def schools(conn, names, seasons=None) -> dict:
    """``{name: {school: (the seasons he played there, his last day there)}}`` for ``names``, off every school's logs
    (his minutes' rows alone: one a game), of ``seasons`` or of every season stored."""
    names = sorted({n for n in names if n})
    years = [int(s) for s in seasons or ()]
    out: dict = {}
    for k in range(0, len(names), 400):
        chunk = names[k:k + 400]
        q = (f"SELECT player, team, season, MAX(period) FROM player_game_logs WHERE sport=? AND market='min' "
             f"AND player IN ({','.join('?' * len(chunk))})"
             + (f" AND season IN ({','.join('?' * len(years))})" if years else "") + " GROUP BY player, team, season")
        for player, team, season, day in conn.execute(q, [SPORT, *chunk, *years]):
            at = out.setdefault(player, {})
            seen, last = at.get(team) or (frozenset(), "")
            at[team] = (seen | {season}, max(last, str(day or "")))
    return out


def another_mans(at: dict, team: str) -> set:
    """The schools of ``at`` (`schools`) whose man is not the one who plays at ``team``: each has the name's games in
    a season he played there."""
    mine = (at.get(team) or (frozenset(), ""))[0]
    return {s for s, (seen, _last) in at.items() if s != team and seen & mine}


def transferred(at: dict, team: str) -> bool:
    """Whether the man of the name who played at ``team`` plays for another school now: one with the name's later
    games and none in a season he played here."""
    last = (at.get(team) or (frozenset(), ""))[1]
    other = another_mans(at, team)
    return any(day > last for s, (_seen, day) in at.items() if s != team and s not in other)


def apart(conn, whose: dict, seasons=None) -> dict:
    """``{name: the schools whose games are another man's}`` for ``whose`` ({name: his school}); a name with one
    school's games, or a transfer's, has none and is left out."""
    at = schools(conn, whose, seasons)
    out = {n: another_mans(at.get(n) or {}, t) for n, t in whose.items()}
    return {n: s for n, s in out.items() if s}


def not_the_regular(rows) -> dict:
    """``{name: the schools whose rows are another man's}`` for a reader that holds ONE man a name (the board's
    history), off its own ``rows`` (game-log rows with ``player``, ``team``, ``season``, ``market`` and ``value``).
    The man it holds is the regular: of a name two of the rows' schools have in one season, the one who plays the
    most minutes in the name's newest season. The other's price is then a price from a game his school is not in,
    which the board refuses."""
    mins: dict = {}
    for r in rows:
        if r["market"] == "min":
            at = mins.setdefault(r["player"], {}).setdefault(r["season"], {})
            at[r["team"]] = at.get(r["team"], 0.0) + float(r["value"] or 0.0)
    out = {}
    for name, by_season in mins.items():
        if max(len(at) for at in by_season.values()) < 2:
            continue
        newest = by_season[max(by_season)]
        at: dict = {}
        for season, teams in by_season.items():
            for t in teams:
                at[t] = (at.get(t, (frozenset(), ""))[0] | {season}, "")
        out[name] = another_mans(at, max(sorted(newest), key=lambda t: newest[t]))
    return out
