"""A SECOND LOOK AT A COLLEGE BASKETBALL PICK, from the box scores alone (29 December 2026; asked through engine/secondlooks).

It never sees a price. It makes two numbers for a man's line on points, rebounds, assists and threes:

  * PLAIN: his minutes this season (his last five, his last ten and all of them), times his rate a minute (his last forty
    games, last season's counted a third), times what tonight's opponent allows;
  * FITTED: the same three things and his start, his trend in minutes, his last game and the home floor, on lines fitted to
    every Division I man's games of 2024-25 and 2025-26 with 15 minutes or more in him.

On this season's games to 27 December, never seen by the fit, the fitted number misses by less than the plain one on all
four stats (points 4.763 against 4.780 a man-game, rebounds 1.886 and 1.896, assists 1.245 and 1.251, threes .909 and .912).

A bet gets a VOTE from each number that puts it at or above what its price needs; one with NONE is refused.

WHAT IT WOULD HAVE DONE (this file run over 820 settled college props, 15 November to 23 December 2026, each day read from
the games before it):
  * everything we posted: no votes 405, 47.7% hit where 55.5% was needed, -61.4 units; one or two votes 414, 59.2% against
    54.7%, +35.2 units. MOST OF THAT IS OVERS AGAINST UNDERS (it backs one over in nine and nine unders in ten): +74 of its
    +102 between the two piles comes back when the votes are shuffled among the same day's bets on the same market and
    side. Beyond that it did well on bets we never posted: shuffled votes did as well 2 times in 100 over everything, 22
    in 100 over the bets we posted and 83 in 100 over the parlays' legs (counted again, 29 December, by a second reader);
  * the legs our parlays rode, which are what it would refuse: no votes 69 at +1.1 units (+0.1 to 8 December, +0.9 after);
    one or two votes 174 at +7.4 (+8.2 and -0.8). It would have refused legs that paid their way.
So it is OFF. What it does say, worth asking again at 500 ridden legs: set beside the price, its number carries weight
(.50, error .22) where our own college chance carries none (.04, error .59).

IT CAN LEAVE A GAME SHORT, and nothing fills the gap yet: on a made-up game with eight priced men, all three three-leg
parlays stood in 60 of 60 tries with two men refused, 30 of 60 with four and none with six. Settle that before it goes on.

SWITCH: QB_CBB_LOOK=on. Off by default; no build reads or keeps anything of it while it is off.

Standard library only; two reads of `player_game_logs`.
"""
from __future__ import annotations

import datetime as dt
import os
from math import exp, log

ENV = "QB_CBB_LOOK"
KEY = "_second_look"

STATS = ("pts", "reb", "ast", "fg3m")
#: The average man's rate a minute (2024-25 and 2025-26, 15 minutes or more), 60 minutes of it in every man's own.
USUAL = {"pts": .3844, "reb": .1571, "ast": .0708, "fg3m": .0408}
USUAL_MIN = 60.
#: Each line, in the order `numbers` builds it: Poisson, ridge 5 toward the plain number.
B = {"pts": (-.206, 1.065, .934, -.079, -.225, .064, .060, .048),
     "reb": (-.184, 1.053, .919, -.212, -.143, .093, .062, .042),
     "ast": (-.062, 1.046, .999, .018, -.131, .040, .073, .107),
     "fg3m": (-.045, 1.101, .774, -.057, -.313, .016, .058, .037)}
#: How wide each stat runs around its number: variance = a x mean^c (the same games).
SPREAD = {"pts": (5.1522, .8103), "reb": (1.3037, 1.0735), "ast": (1.2230, 1.0525), "fg3m": (1.2386, 1.2920)}
#: Fewer games than this this season and a man has no look.
MIN_GAMES = 3
#: Games of the league's average in what an opponent allows.
ALLOWS_K = 8.


def on() -> bool:
    return os.environ.get(ENV, "off").strip().lower() in ("on", "1", "yes", "true")


def numbers(now: list, before: list, allows: dict, home: float) -> dict | None:
    """{"min", a stat: [the fitted number, the plain one]} for a man tonight, or None with too few games this season.
    ``now`` and ``before`` are this season's games and last season's, newest first, each {"min", the stats, "starter"};
    ``allows`` is the opponent's share of the league's average; ``home`` is .5 at home, -.5 away, 0 on a neutral floor."""
    now = [g for g in now if g.get("min")]
    if len(now) < MIN_GAMES:
        return None

    def mean(xs):
        return sum(xs) / len(xs)
    m5, ms = mean([g["min"] for g in now[:5]]), mean([g["min"] for g in now])
    mins = .60 * m5 + .25 * mean([g["min"] for g in now[:10]]) + .15 * ms
    starts = mean([1. if g.get("starter") else 0. for g in now[:5]])
    seen = ([(g, 1.) for g in now] + [(g, .35) for g in before if g.get("min")])[:40]
    weight = [w * .5 ** (i / 25.) for i, (_g, w) in enumerate(seen)]
    total = sum(w * g["min"] for w, (g, _s) in zip(weight, seen)) + USUAL_MIN
    out = {"min": round(mins, 1)}
    for k in STATS:
        rate = (sum(w * (g.get(k) or 0.) for w, (g, _s) in zip(weight, seen)) + USUAL[k] * USUAL_MIN) / total
        a = max(.2, float(allows.get(k) or 1.))
        x = (1., log(max(rate * mins, .05)), log(a), log(max(mins, 4.) / 30.), log(max(m5, 2.) / max(ms, 2.)), starts,
             (now[0]["min"] - mins) / 10., home)
        out[k] = [round(exp(sum(b * v for b, v in zip(B[k], x))), 3), round(rate * mins * a, 3)]
    return out


def read(conn, date: str, games: list) -> tuple[dict, dict]:
    """({(man, team): [this season's games, last season's]}, {team: {stat: its share of what the league's teams allow}}) of
    tonight's teams, from the games before ``date``. A man who changed schools reads this season alone: last season's rows
    are his old school's, and the fit's third of a weight on them is lost."""
    from .seasons import season_of
    from .sources.oddsapi import normalize_name
    day = str(date)[:10]
    season = season_of("cbb", day)
    teams = sorted({t for g in games or [] for t in (g.get("home"), g.get("away")) if t})
    men: dict = {}
    marks = ",".join("?" * len(STATS))
    for i in range(0, len(teams), 100):
        some = teams[i:i + 100]
        for r in conn.execute(
                "SELECT season, period, player, team, position, market, value FROM player_game_logs WHERE sport='cbb' "
                f"AND season IN (?,?) AND period<? AND market IN ('min',{marks}) AND team IN ({','.join('?' * len(some))})",
                [season, season - 1, day, *STATS, *some]):
            g = men.setdefault((normalize_name(str(r[2])), r[3]), ({}, {}))[0 if int(r[0]) == season else 1]
            g = g.setdefault(str(r[1])[:10], {"starter": r[4] == "S"})
            g[r[5]] = float(r[6] or 0.)
    men = {k: [[g[d] for d in sorted(g, reverse=True)] for g in v] for k, v in men.items()}
    gave: dict = {}
    for team, market, total, n in conn.execute(
            f"SELECT opponent, market, SUM(value), COUNT(DISTINCT period) FROM player_game_logs WHERE sport='cbb' "
            f"AND season=? AND period<? AND market IN ({marks}) GROUP BY opponent, market", [season, day, *STATS]):
        gave.setdefault(market, {})[team] = (float(total or 0.), int(n or 0))
    allows: dict = {t: {} for t in teams}
    for k, got in gave.items():
        games_seen = sum(n for _s, n in got.values())
        usual = sum(s for s, _n in got.values()) / games_seen if games_seen else 0.
        for t in teams:
            s, n = got.get(t, (0., 0))
            if usual > 0:
                allows[t][k] = ((s + ALLOWS_K * usual) / (n + ALLOWS_K)) / usual
    return men, allows


def build(conn, date: str, games: list, injuries: dict | None = None, out_statuses=("out", "doubtful")) -> dict:
    """What the board carries for tonight (`KEY`): {"men": {a man: {"team", "min", a stat: [fitted, plain]}}}. Never raises:
    {"men": {}, "error": ...} where it could not be made, and nothing is refused."""
    if not on():
        return {"men": {}, "off": True}
    try:
        dt.date.fromisoformat(str(date)[:10])
        men, allows = read(conn, date, games)
        side = {}
        for g in games or []:
            flat = bool(g.get("neutral"))
            side[g.get("home")] = (g.get("away"), 0. if flat else .5)
            side[g.get("away")] = (g.get("home"), 0. if flat else -.5)
        gone = {n for n, i in (injuries or {}).items()
                if str((i or {}).get("status") or "").strip().lower() in out_statuses}
        out: dict = {}
        for (who, team), (now, before) in men.items():
            if who in gone:
                continue
            opp, home = side[team]
            got = numbers(now, before, allows.get(opp) or {}, home)
            # Two men of one name on tonight's teams: the look cannot tell which a bet is on, so it says nothing of either.
            if got:
                out[who] = None if who in out else dict(got, team=team)
        return {"men": {k: v for k, v in out.items() if v}}
    except Exception as exc:                                 # noqa: BLE001 — said on the board, and nothing is refused
        return {"men": {}, "error": f"{type(exc).__name__}: {exc}"[:160]}


def votes(table: dict | None, bet: dict) -> int | None:
    """How many of the two numbers put this bet at or above what its price needs: 0, 1 or 2. None where the look has
    nothing to say: a man it does not know, a market it does not read, no price."""
    from .nba.secondlook import over
    from .sources.oddsapi import normalize_name
    stat = str(bet.get("market") or "").lower()
    got = (((table or {}).get("men") or {}).get(normalize_name(str(bet.get("player") or ""))) or {}).get(stat)
    side = str(bet.get("side") or "").upper()
    try:
        line, odds = float(bet.get("line")), float(bet.get("odds"))
    except (TypeError, ValueError):
        return None
    if stat not in STATS or not got or side not in ("OVER", "UNDER") or abs(odds) < 100:
        return None
    needs = 100. / (odds + 100.) if odds > 0 else -odds / (100. - odds)
    a, c = SPREAD[stat]
    n = 0
    for mean in got:
        o, push = over(line, mean, max(a * max(mean, .05) ** c, mean))
        o = o / max(1e-9, 1. - push)
        n += (o if side == "OVER" else 1. - o) >= needs
    return n


def refuses(table: dict | None, bet: dict) -> bool:
    """A bet neither number backs. False with the look off, and where it has nothing to say."""
    return bool(table) and on() and votes(table, bet) == 0
