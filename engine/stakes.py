"""THE NFL'S LAST WEEK: a club already in the playoffs takes its first men off early (28 December 2026).

The owner: "it needs to realize what teams have clinched their division, clinched a seed ... and know that starters are
going to be rested ... So we need to keep that in mind with our bets as well."

WHAT ELEVEN SEASONS SAY (2015 to 2025, box scores and snap counts, each man against his own usual line, held against
ordinary weeks). In the last week, on a club certain of the playoffs, its FIRST MEN (the quarterback, the first back, the
first receiver, the first tight end) go over 11.9 points less often (standard error 2.8): 12.0 in 2015 to 2020, 11.7 in
2021 to 2025, and in every market of theirs (passing yards 14.5, completions 16.6, a back's rushing 18.0, a first
receiver's catches 10.4, a tight end's yards 11.3). Even the 57 clubs least likely to rest anybody: 8.4 (3.2).
WHAT THEY DO NOT SAY, so there is no rule for it: the second receiver (+10.0 on catches), the second back (+2.3) and the
third receiver (+6.7) lose nothing; the week before the last costs a club already in nothing (+1.7, 3.0); a club already
out plays on as usual (+1.2, 2.1). Touchdowns fall only where the place cannot move any more: 8 scored where 12.3 were due.

SO, for a club certain of the playoffs in its last regular game (`final_week`):
  * no over on its first men: not on the Edge or Most Likely board, not on a report's picks or parlays, not on SGPX or
    the Over/Under page (`no_over`); their unders stay (they gained 7.4 points);
  * no touchdown bet on them where its seed is settled or its coach has said they sit.

CERTAIN MEANS PROVED: `certain` needs no tiebreaker (two proofs, engine/restwatch), and named 97 of the 110 clubs that
were in before the last week of those seasons, none of them wrongly; the rest are ties, which the playoff page's own
search settles (engine/clinch) where it has been built (`raced`).

SWITCH: QB_FINAL_WEEK=off (on by the owner's word, 28 December 2026: "Yes to everything if it makes shit better").
Standard library only.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ENV = "QB_FINAL_WEEK"
RACE_PATH = Path("web/data/nfl_race.json")
WILD_CARDS = 3
#: A man's place in his club's order: his last eight games for it, five at least (how the study placed him), among
#: those who played one of its last three.
FORM_GAMES, MIN_GAMES, LATELY = 8, 5, 3
#: What each position is placed by.
USE = {"QB": ("pass_att",), "RB": ("carries", "targets"), "WR": ("targets",), "TE": ("targets",)}
SAME = {"FB": "RB", "HB": "RB"}
TOUCHDOWNS = ("anytime_td", "first_td", "last_td", "rush_td", "rec_td", "pass_td", "multi_td")
WORDS = {"division": "has won its division", "berth": "is already in the playoffs"}


def on() -> bool:
    return os.environ.get(ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def _name(who) -> str:
    from .sources.oddsapi import normalize_name
    return normalize_name(str(who or ""))


def certain(teams: dict, divisions: dict) -> dict:
    """{club: "division" or "berth"} proved from the points alone (2 a win, 1 a tie), whatever the ties do. ``teams`` is
    `restwatch.standings`' table (``pts`` now, ``max_pts`` at best), ``divisions`` {club: (conference, division)}.

    THE DIVISION: no rival in it can still reach its points. A PLACE: count the clubs of its conference that can still
    reach its points. Each division with one of them in it is won by one of them (or by this club), and takes no wild
    card; so when what is left over is fewer than the wild cards, this club has one."""
    out = {}
    for t, s in teams.items():
        if not s.get("played") or t not in divisions:
            continue
        near = [r for r in teams if r != t and r in divisions and divisions[r][0] == divisions[t][0]
                and teams[r]["max_pts"] >= s["pts"]]
        if not any(divisions[r] == divisions[t] for r in near):
            out[t] = "division"
        elif len(near) - len({divisions[r] for r in near}) < WILD_CARDS:
            out[t] = "berth"
    return out


def raced(season: int, path=None) -> dict:
    """What the playoff page has proved, the ties included: {club: {"in", "division", "out", "seed"}}, or {} when there
    is no page for this season. A proof never goes stale: a club in stays in."""
    try:
        page = json.loads(Path(path or RACE_PATH).read_text(encoding="utf-8"))
        if int(page.get("season") or 0) != int(season):
            return {}
        return {t: v for t, v in (page.get("settled") or {}).items() if isinstance(v, dict)}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def order(conn, season: int, clubs, out=(), least: int = 1) -> dict:
    """{club: {position: [(what he is given a game, name, name key), ...], most first}} by `USE` over each man's last
    FORM_GAMES for the club, the men in ``out`` left aside: those with ``least`` games who played one of its last
    LATELY (a second quarterback plays when he is needed, so with ``least`` 1 any one of this season's counts)."""
    clubs = sorted(set(clubs))
    if not clubs:
        return {}
    marks = sorted({m for ms in USE.values() for m in ms})
    weeks: dict = {}
    men: dict = {}
    for r in conn.execute(
            "SELECT player, team, position, period, market, value FROM player_game_logs WHERE sport='nfl' AND season=? "
            f"AND team IN ({','.join('?' * len(clubs))}) AND market IN ({','.join('?' * len(marks))})",
            (int(season), *clubs, *marks)):
        pos = SAME.get(str(r[2] or "").upper(), str(r[2] or "").upper())
        if pos not in USE:
            continue
        weeks.setdefault(r[1], set()).add(str(r[3]))
        m = men.setdefault((r[1], _name(r[0])), {"pos": pos, "name": r[0], "weeks": {}})
        if r[4] in USE[pos]:
            m["weeks"][str(r[3])] = m["weeks"].get(str(r[3]), 0.0) + float(r[5] or 0)
        else:
            m["weeks"].setdefault(str(r[3]), 0.0)
    gone = {_name(n) for n in out}
    rooms: dict = {}
    for (club, who), m in men.items():
        played = sorted(m["weeks"], reverse=True)
        lately = played[0] >= sorted(weeks[club], reverse=True)[:LATELY][-1]
        if who in gone or len(played) < least or not (lately or (least == 1 and m["pos"] == "QB")):
            continue
        last = played[:FORM_GAMES]
        rooms.setdefault(club, {}).setdefault(m["pos"], []).append((sum(m["weeks"][w] for w in last) / len(last),
                                                                    m["name"], who))
    for room in rooms.values():
        for rows in room.values():
            rows.sort(key=lambda r: (-r[0], r[2]))
    return rooms


def first_men(conn, season: int, clubs, out=()) -> dict:
    """{club: {a man (engine name key): his position}}: the first man of each position by what he is given
    (`USE`), the men in ``out`` left aside (whoever steps in is the first man then, as in the study)."""
    return {club: {rows[0][2]: pos for pos, rows in room.items() if rows[0][0] > 0}
            for club, room in order(conn, season, clubs, out, MIN_GAMES).items()}


def final_week(conn, season: int, teams: dict, sure: dict, race: dict | None = None, announced=(), out=()) -> dict:
    """{club: {"why": "division" or "berth", "men": {name key: position}, "names": [as printed], "settled": bool}} for the clubs in ``sure``
    with one regular game left. ``settled``: its seed cannot move (the race's proof) or its coach has said they sit."""
    if not on():
        return {}
    last = {t: w for t, w in (sure or {}).items() if (teams.get(t) or {}).get("remaining") == 1}
    men, names = first_men(conn, season, last, out), {}
    for t, room in order(conn, season, last, out, MIN_GAMES).items():
        names[t] = [rows[0][1] for rows in room.values() if rows[0][0] > 0]
    return {t: {"why": w, "men": men[t], "names": names.get(t) or [],
                "settled": bool(t in announced or ((race or {}).get(t) or {}).get("seed"))}
            for t, w in last.items() if men.get(t)}


def no_over(final: dict | None, bet: dict) -> str:
    """Why this bet is not taken in the last week, in a reader's words, or "": an over on a first man of a club in
    ``final`` (`final_week`), a touchdown of his only where its place is settled."""
    club = (final or {}).get(str(bet.get("team") or "").upper())
    if not club or _name(bet.get("player")) not in (club.get("men") or {}):
        return ""
    if str(bet.get("side") or "Over").strip().upper().startswith(("U", "NO")):
        return ""
    if str(bet.get("market") or "").lower() in TOUCHDOWNS and not club.get("settled"):
        return ""
    return (f"{str(bet['team']).upper()} {WORDS.get(club.get('why'), WORDS['berth'])} and this is its last game of the "
            f"regular season. In the last 11 seasons, overs on the first-choice players of a team already in hit 12 "
            f"points less often than usual in that game")


def hold(rows: list, final: dict | None) -> int:
    """The Edge board's half: a first man's row carries why his over is not taken (``no_over``, which the Most Likely
    board reads: his under alone may be listed), and a recommended over comes off it. How many came off."""
    n = 0
    for r in rows if final else ():
        why = no_over(final, dict(r, side="Over"))
        if not why:
            continue
        r["no_over"] = why
        if r.get("recommended") and no_over(final, r):
            r["recommended"], r["grade"] = False, "Pass"
            r.setdefault("reasons", []).insert(0, why)
            n += 1
    return n


def clear(rows, final: dict | None) -> list:
    """``rows`` without the bets the rule does not take."""
    return [r for r in rows or [] if not (final and isinstance(r, dict) and no_over(final, r))]


def reads(scan: dict | None, final: dict | None) -> int:
    """The matchup scan's half, once the matchup picks are chosen: a first man's read keeps its words and loses the over
    it would have told a reader to take (``matchup_pick``), with why on the read (``read_no_pick``, which the page and
    the report print as "No pick"). How many came off."""
    n = 0
    for game in (scan or {}).values() if final else ():
        for x in (game.get("players") or []) if isinstance(game, dict) else ():
            mp = x.get("matchup_pick") if isinstance(x, dict) else None
            why = no_over(final, dict(mp, player=mp.get("player") or x.get("player"),
                                      team=mp.get("team") or x.get("team"))) if isinstance(mp, dict) else ""
            if why:
                x["read_no_pick"] = dict(x.pop("matchup_pick"), why=why)
                n += 1
    return n


def of_board(board: dict) -> dict:
    """The clubs the rule is about on a built board ({} for every other league and every other week)."""
    pic = (board or {}).get("playoff_picture")
    return (pic.get("final_week") or {}) if isinstance(pic, dict) and on() else {}
