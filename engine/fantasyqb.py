"""The quarterback a club starts this week, when the prop board has no line for him.

THE HOLE (30 December 2026). The board is built from each club's two busiest passers of the season
(sources/nflverse.top_players_for_week), so a third man who has the job now is not on it, and Fantasy is made of the
board. In week 17 three clubs of 32 had no quarterback on the page at all (Atlanta's Daniel Jones, Philadelphia's
Tanner McKee, Pittsburgh's Drew Allar), and nobody stood behind the Jets' questionable starter, although the page's own
"most added" list named two of the four. A week later clubs that are already in rest their starters.

WHO. The first man on the club's depth chart who is not ruled out, or the one the build's own quarterback watch names
(engine/qbchange: the chart, then the reporters). When the week's file has the starter but he may not play, the next
man on the chart is added at the chance he is needed.

HIS NUMBER. A season average is a poor guide to a fill-in: most of them have one or two starts, and it counts the games
he came in late. His own starts this season (START_ATT passes or more), pulled toward what fill-ins usually do as if
they had PULL more games of it. Fitted on 783 such starts of 2015-2024 (a club's second passer in his first five
starts, or a third man), then held out on 2025 and 2026: on the 175 who had a season average it misses by 6.2 points a
game and the average by 7.9 (1.7 better, standard error 0.4).

Fantasy only: nothing here reaches the prop board, a pick or a parlay."""
from __future__ import annotations

#: Passes in a game that make it a start of his.
START_ATT = 15
#: Games of the usual fill-in his own starts are pulled by (2015-2024: the miss is flat from 4 to 8, lowest at 5).
PULL = 5
#: The usual fill-in's day over those starts of 2015-2024: 13.2 points.
USUAL = {"pass_yds": 209.3, "pass_td": 1.10, "pass_int": 0.92, "rush_yds": 14.5, "rush_td": 0.13}
#: The injury report's words that take a man off the chart for this week.
RULED = {"OUT", "IR", "DOUBTFUL", "SUSPENDED", "SUS", "PUP", "NFI", "INACTIVE", "RESERVE"}


def order(rows, week: int, pos: tuple = ("QB",)) -> dict:
    """``{team: [quarterbacks, first to last]}`` off the depth charts, or the men at another position (`KICKS`)."""
    from .sources.depthcharts import team_charts
    out: dict = {}
    for team, chart in ((team_charts(rows, week) if rows else {}).get("teams") or {}).items():
        for line in chart:
            if line.get("position") in pos:
                out[team] = list(line.get("players") or [])
    return out


#: The place kicker's name on the two schemas of the charts.
KICKS = ("PK", "K")


def kick(doc: dict, charts: dict, faces=None) -> list:
    """One kicker a club, the man first on its depth chart, and the names that changed. The board's kicker is the man
    with the most kicks this season, so on 29 December 2026 four clubs of 32 were wrong: Harrison Butker for Kansas City
    and Dominic Zvada for the Giants, who no longer kick, and two men each for Washington and Atlanta. The new man takes
    his club's number: 2015-2026, 455 games by a club's second kicker, 6.7 points a game where the club had scored 6.7."""
    from .backtest import _norm
    said = {(v.get("team"), _norm(n)): (v.get("status") or "").upper() for n, v in ((doc or {}).get("listed") or {}).items()}
    changed, players = [], list((doc or {}).get("players") or [])
    for team, men in sorted((charts or {}).items()):
        have = [p for p in players if p.get("position") == "K" and p.get("team") == team]
        now = next((m for m in men if said.get((team, _norm(m)), "") not in RULED), None)
        if not have or not now:
            continue
        his = next((p for p in have if _same(p["player"], now)), None)
        if his is None:
            his = have[0]
            his.update(player=now, headshot=(faces(now) if faces else "") or "", status="", practice="", injury="",
                       play=1.0, play_source="", expected=his.get("ppr"),
                       reasons=[{"key": "kick", "why": "Kicks for the club now" + (
                           ": first on its depth chart" if now == men[0] else "")}])
        elif len(have) == 1:
            continue
        players = [p for p in players if p is his or p not in have]
        changed.append((team, his["player"]))
    if changed:
        doc["players"] = sorted(players, key=lambda r: (-float(r.get("expected") or 0), r["player"]))
    return changed


def spelled(conn, season: int, name: str) -> str:
    """The game logs' own spelling of a name the depth chart writes another way (Anthony Richardson Sr.)."""
    from .backtest import _norm
    hits = [r[0] for r in conn.execute("SELECT DISTINCT player FROM player_game_logs WHERE sport='nfl' "
                                       "AND market='pass_att' AND season=?", (int(season),)) if _norm(r[0]) == _norm(name)]
    return hits[0] if len(hits) == 1 else name


def starts(conn, season: int, name: str) -> tuple:
    """(how many starts he has this season, his totals in them by part)."""
    marks, name = ("pass_att", *USUAL), spelled(conn, season, name)
    games: dict = {}
    for r in conn.execute("SELECT period, market, value FROM player_game_logs WHERE sport='nfl' AND player=? AND season=? "
                          f"AND market IN ({','.join('?' * len(marks))})", (name, int(season), *marks)):
        games.setdefault(r[0], {})[r[1]] = float(r[2] or 0.0)
    own = [g for g in games.values() if g.get("pass_att", 0.0) >= START_ATT]
    return len(own), {k: sum(g.get(k, 0.0) for g in own) for k in USUAL}


def line(n: int, totals: dict) -> dict:
    """His day as the starter: his own starts pulled toward the usual fill-in's by PULL games."""
    return {k: (float((totals or {}).get(k) or 0.0) + PULL * USUAL[k]) / (n + PULL) for k in USUAL}


def _same(a: str, b: str) -> bool:
    """One man under two spellings of his first name: the chart's Joshua Dobbs, the board's Josh Dobbs."""
    from .backtest import _norm
    x, y = _norm(a), _norm(b)
    return x == y or (x.split()[-1:] == y.split()[-1:] and x[:1] == y[:1])


def _row(name: str, team: str, game: dict, n: int, totals: dict, *, play: float, source: str, status: str,
         why: str, face: str = "") -> dict:
    from . import fantasyweek as fw
    comp = {k: round(v, 2) for k, v in line(n, totals).items()}
    comp["rec_td"] = 0.0
    # Said as what was counted: a long day off the bench counts, so "his 2 starts" was untrue of Cade Klubnik (none).
    own = (f"Our number comes from the {'one game' if n == 1 else f'{n} games'} he threw {START_ATT} passes or more in this "
           "season, and what fill-in quarterbacks usually score" if n else
           f"He has not thrown {START_ATT} passes in a game this season, so our number is what fill-in quarterbacks usually score")
    row = {"player": name, "team": team, "opponent": (game or {}).get("opponent"), "position": "QB", "headshot": face,
           "proj": comp, "volume": {}, "half": 0.0, "standard": 0.0, "play": round(play, 4), "play_source": source,
           "status": status, "practice": "", "injury": "", "td_prob": None, "td_quoted": False, "matchup": None,
           "script": None, "reasons": [{"key": "qb", "why": f"{why}. {own}"}], "missing": [],
           "sources": {k: "his long days this season" if n else "the usual fill-in" for k in comp}, "stand_in": n}
    if game and (game.get("date") or game.get("kickoff")):
        home = bool(game.get("home"))
        row["game"] = {"date": game.get("date"), "kickoff": game.get("kickoff"),
                       "home": team if home else game.get("opponent"), "away": game.get("opponent") if home else team}
    fw._rescore(row)
    return row


def add(doc: dict, charts: dict, changes: dict | None, read, faces=None) -> list:
    """Put the missing quarterbacks on the week's file and return them. ``read(name)`` is `starts` for a man;
    ``faces(name)`` his photo. A club whose file already has a man sure to play is left alone."""
    from .backtest import _norm
    from .fantasyweek import play_chance
    listed = (doc or {}).get("listed") or {}
    said = {(v.get("team"), _norm(n)): v.get("status") or "" for n, v in listed.items()}
    have: dict = {}
    for p in (doc or {}).get("players") or []:
        if p.get("position") == "QB":
            have.setdefault(p.get("team"), []).append(p)
    new = []
    for team, game in sorted(((doc or {}).get("teams") or {}).items()):
        mine = have.get(team) or []
        if any(float(p.get("play") or 0) >= 1 for p in mine):
            continue
        def out(n):
            return said.get((team, _norm(n)), "").upper() in RULED
        named = ((changes or {}).get(team) or {}).get("replacement")
        men = [n for n in ([named] if named else []) + [m for m in (charts or {}).get(team) or []
                                                       if not (named and _same(m, named))] if not out(n)]
        if not men:
            continue
        first = next((p for p in mine if _same(p["player"], men[0])), None)
        if first is None and not any(0 < float(p.get("play") or 0) for p in mine):
            status = said.get((team, _norm(men[0])), "").upper()
            play, source = play_chance(status)
            n, totals = read(men[0])
            top = _same(men[0], next(iter((charts or {}).get(team) or []), ""))      # else the watch named him, or the first is out
            first = _row(men[0], team, game, n, totals, play=play, source=source, status=status,
                         why="First on the depth chart this week" if top else "Expected to start this week",
                         face=(faces(men[0]) if faces else "") or "")
            new.append(first)
        doubt = first or max(mine, key=lambda p: float(p.get("play") or 0))
        if not 0 < float(doubt.get("play") or 0) < 1:
            continue
        nxt = next((m for m in men if not _same(m, doubt["player"]) and not any(_same(m, p["player"]) for p in mine)), None)
        if nxt:
            n, totals = read(nxt)
            new.append(_row(nxt, team, game, n, totals, play=1.0 - float(doubt["play"]),
                            source=f"chance {doubt['player']} sits out", status=f"Backup to {doubt['player']}",
                            why=f"Plays only if {doubt['player']} sits out", face=(faces(nxt) if faces else "") or ""))
    if new:
        doc["players"] = sorted(list(doc["players"]) + new, key=lambda r: (-float(r.get("expected") or 0), r["player"]))
    return new
