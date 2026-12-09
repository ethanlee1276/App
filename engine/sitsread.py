"""What the market does to a basketball team's line when one of its top three regulars sits (the What-if Sim's
measurement, 9 December 2026).

THE OWNER SAID YES to idea 2 (docs/IDEAS.md), the What-if Sim on the box's idle lane, the NBA first: "if X sits,
re-sim the game", for each game's top three players. The NFL's version already plays (engine/simgameboard
.sits_inputs): a questionable starting quarterback's game is played again with the backup, and the team's line moves by
what the market measured when a usual starter sat (tools/qb_sits_study.py: 3.03 points behind a downgrade over 250
first starts, a control beside it). Basketball's sims play each side to the points its line implies too
(engine/simcourt.Match), so the same question has to be answered before a basketball game can be played without a
man: by how much does the close move a team's points when he sits? A guess there would be the sim's number for the
whole game.

THE READ, on the box's own tape and box scores (read-only):

  * A team's implied points: the closing total over two, less half the home side's closing spread for the home team
    and plus it for the visitors (engine/hoopscal.pregame_closes, engine/simclose.total_closes: the last price taken
    before the tip, the sharp book's where it quoted).
  * Its TOP THREE before a game: the three men with the most minutes a game over its previous ten (five at least), at
    MIN_MINUTES a game or more.
  * A FIRST ABSENCE: one of the three plays the team's previous game, has no minutes in this one, and plays for the
    team again within its next ten (so a trade or a season ended is not read as a night off). One of the three out at
    a time; two together are counted apart and not read.
  * THE MOVE: the team's implied points that night against the mean of its last (up to) four games with all three
    playing. The CONTROL is the same difference on a night all three play after a night all three played: the
    method's own drift (the schedule, regression to the mean). The opponent's own move rides beside it.
  * By the absent man's place in the three (first, second, third by minutes), each with its count, mean and standard
    error; the control's beside them.

What a What-if Sim may move a team's line by is this read's to say, place by place, once its counts are enough; this
module only reads. ``homecheck.py sits``. Standard library only.
"""
from __future__ import annotations

import math

#: The leagues read (the NBA first; college and the WNBA ride the same box scores and tape).
LEAGUES = ("nba", "cbb", "wnba")
#: A man is one of the team's top three at this many minutes a game or more, over its last LOOK_BACK games.
MIN_MINUTES = 24.0
LOOK_BACK = 10
MIN_PRIOR = 5
#: Games he must play again within, for a missed game to be a night off.
RETURN_WITHIN = 10
#: The baseline: the team's last games with all three playing.
BASE_GAMES = 4


def _team_games(conn, sport: str, season: int) -> dict:
    """``{team: [date, ...]}`` in date order: every played game of the season."""
    out: dict = {}
    for p, h, a in conn.execute("SELECT period, home, away FROM games WHERE sport=? AND season=? "
                                "AND home_score IS NOT NULL AND away_score IS NOT NULL", (sport, season)):
        d = str(p)[:10]
        out.setdefault(h, []).append((d, a, True))
        out.setdefault(a, []).append((d, h, False))
    return {t: sorted(set(v)) for t, v in out.items()}


def _minutes(conn, sport: str, season: int) -> dict:
    """``{(date, team): {player: minutes}}`` off the box scores."""
    out: dict = {}
    for p, team, player, v in conn.execute("SELECT period, team, player, value FROM player_game_logs WHERE sport=? "
                                           "AND season=? AND market='min'", (sport, season)):
        try:
            m = float(v or 0)
        except (TypeError, ValueError):
            continue
        out.setdefault((str(p)[:10], team), {})[player] = m
    return out


def implied(closes_spread: dict, closes_total: dict) -> dict:
    """``{(date, team): points}`` from each game's closing spread (the home side's number) and total."""
    out = {}
    for key in set(closes_spread) & set(closes_total):
        d, home, away = key
        s = (closes_spread.get(key) or {}).get("spread")
        t = closes_total.get(key)
        if s is None or t is None:
            continue
        out[(d, home)] = (float(t) - float(s)) / 2.0
        out[(d, away)] = (float(t) + float(s)) / 2.0
    return out


def _top_three(mins: dict, team: str, prior: list) -> list:
    """The team's top three by minutes a game over ``prior`` (its last LOOK_BACK dates), each at MIN_MINUTES."""
    tot: dict = {}
    for d in prior:
        for p, m in (mins.get((d, team)) or {}).items():
            tot[p] = tot.get(p, 0.0) + m
    n = len(prior) or 1
    ranked = sorted(((p, t / n) for p, t in tot.items()), key=lambda x: -x[1])
    return [p for p, avg in ranked[:3] if avg >= MIN_MINUTES]


def _played(mins: dict, d: str, team: str, p: str) -> bool:
    return (mins.get((d, team)) or {}).get(p, 0.0) > 0.0


def moves(games: dict, mins: dict, imp: dict) -> dict:
    """``{"sat": {1: [(move, opp_move)], 2: [...], 3: [...]}, "control": [(move, opp_move)], "two_out": n}``."""
    out = {"sat": {1: [], 2: [], 3: []}, "control": [], "two_out": 0}
    for team, sched in games.items():
        dates = [d for d, _o, _h in sched]
        opp_of = {d: o for d, o, _h in sched}
        for i in range(MIN_PRIOR, len(dates)):
            d = dates[i]
            if (d, team) not in imp:
                continue
            prior = dates[max(0, i - LOOK_BACK):i]
            top = _top_three(mins, team, prior)
            if len(top) < 3:
                continue
            prev = dates[i - 1]
            out_now = [p for p in top if not _played(mins, d, team, p)]
            if any(not _played(mins, prev, team, p) for p in top):
                continue                                   # a first night out, or a control, follows a full night
            base = [imp[(x, team)] for x in reversed(dates[:i])
                    if (x, team) in imp and all(_played(mins, x, team, p) for p in top)][:BASE_GAMES]
            if not base:
                continue
            move = imp[(d, team)] - sum(base) / len(base)
            opp = opp_of.get(d)
            opp_move = None
            if opp and (d, opp) in imp:
                odates = [x for x, _o, _h in games.get(opp, []) if x < d]
                obase = [imp[(x, opp)] for x in reversed(odates) if (x, opp) in imp][:BASE_GAMES]
                if obase:
                    opp_move = imp[(d, opp)] - sum(obase) / len(obase)
            if not out_now:
                out["control"].append((move, opp_move))
                continue
            if len(out_now) > 1:
                out["two_out"] += 1
                continue
            p = out_now[0]
            later = dates[i + 1:i + 1 + RETURN_WITHIN]
            if not any(_played(mins, x, team, p) for x in later):
                continue                                   # gone, not sitting
            out["sat"][top.index(p) + 1].append((move, opp_move))
    return out


def stat(xs: list) -> dict | None:
    """``{"n", "mean", "se"}`` of a list of numbers, or None for none."""
    xs = [float(x) for x in xs if x is not None]
    n = len(xs)
    if not n:
        return None
    mean = sum(xs) / n
    se = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1) / n) if n > 1 else None
    return {"n": n, "mean": round(mean, 2), "se": None if se is None else round(se, 2)}


def read(conn, sport: str, seasons: list) -> dict:
    """The read for one league over ``seasons``: ``{"sat": {1: {"team", "opp"}, ...}, "control": {...},
    "two_out": n, "seasons": [...]}``."""
    from .hoopscal import pregame_closes
    from .simclose import total_closes
    imp = implied(pregame_closes(conn, sport), total_closes(conn, sport))
    agg = {"sat": {1: [], 2: [], 3: []}, "control": [], "two_out": 0}
    for season in seasons:
        got = moves(_team_games(conn, sport, season), _minutes(conn, sport, season), imp)
        for k in (1, 2, 3):
            agg["sat"][k] += got["sat"][k]
        agg["control"] += got["control"]
        agg["two_out"] += got["two_out"]

    def both(rows):
        return {"team": stat([m for m, _o in rows]), "opp": stat([o for _m, o in rows])}
    return {"sat": {k: both(v) for k, v in agg["sat"].items()}, "control": both(agg["control"]),
            "two_out": agg["two_out"], "seasons": list(seasons)}


def _says(s) -> str:
    if not s:
        return "none"
    se = f" ±{s['se']:.2f}" if s.get("se") is not None else ""
    return f"{s['mean']:+.2f}{se} (n {s['n']})"


def report(conn, leagues=LEAGUES, seasons=None) -> list:
    """The read's lines, every league with a tape: this season and the last (``seasons`` to name others)."""
    from .seasons import recent_seasons
    import datetime as _dt
    out = []
    named = seasons
    for sport in leagues:
        try:
            seasons = list(named) if named is not None else recent_seasons(sport, _dt.date.today().isoformat())
        except Exception:                                    # noqa: BLE001
            seasons = []
        r = read(conn, sport, seasons)
        out.append(f"{sport.upper()} (seasons {', '.join(map(str, r['seasons'])) or 'none'}): a team's implied points "
                   f"on the first night one of its top three sits, against its last {BASE_GAMES} with all three")
        for k, label in ((1, "first by minutes"), (2, "second"), (3, "third")):
            s = r["sat"][k]
            out.append(f"  {label} sits: team {_says(s['team'])}; the opponent {_says(s['opp'])}")
        c = r["control"]
        out.append(f"  control, all three play: team {_says(c['team'])}; the opponent {_says(c['opp'])}")
        out.append(f"  two of the three out together (not read): {r['two_out']}")
    return out
