"""The NHL model: skater and goalie props, and the three game lines.

Ethan, 2026-10-03: "start working on the most likely bet model and the
edge model for NHL. Look into all data and tools we can use for most likely
bets when it comes to goal scorers ... look at all the markets, add in all
that shit."

THE MARKETS (the ones a US book hangs on an NHL game, The Odds API's keys):
  skaters  shots on goal (sog), points, goals, assists, blocked shots
           (blocks), and the anytime goal scorer (anytime_goal — "he
           scores", the same yes/no shape as the anytime touchdown)
  goalies  saves
  games    moneyline (overtime and shootout included), puck line (±1.5),
           total goals (the shootout winner counts as one goal, as books
           grade it)

HOW A SKATER IS PROJECTED. Hockey is a rate game: a player's shots come
from his ice time, so every stat is a per-60 RATE times the minutes he will
play. The rate is his recent games, decay-weighted (RATE_HALF_LIFE games),
shrunk toward his position's league rate by PRIOR_MINUTES of ice time — a
fourth-liner with three hot games does not become a sniper. Minutes are his
recent ice time (TOI_HALF_LIFE). The opponent moves it: how many shots (or
goals) that team allows a game against the league, from its own games,
shrunk toward average and capped at ±OPP_CAP.

THE COUNTS. Goals, assists and points are Poisson in their rate; shots and
blocks are over-dispersed (a negative binomial whose spread comes from the
player's own game-to-game variance, shrunk toward SOG_DISPERSION). The
anytime goal is P(goals ≥ 1) = 1 − e^−λ.

A GOALIE'S SAVES. The probable starter only (the goalie who started most
of his team's last STARTER_WINDOW games — nobody confirms starters this
early, and the card says so). Shots against are his team's recent shots
allowed times the opponent's shot rate; his save rate is shrunk toward the
league by PRIOR_SHOTS. Saves are shots × save rate, with the spread of both,
scaled to the shots a starter faces (SAVES_LEVEL, measured: the pulled
nights and the empty net) and widened to the misses measured
(SAVES_SD_SCALE).

THE GAMES. Each team's goals for and against a game, decay-weighted over
its recent games and shrunk toward the league, give each side an expected
goal count; home ice is HOME_EDGE. Regulation is two Poissons; a tie goes
to overtime/shootout, won by the home side OT_HOME of the time, and adds
one goal to the total. The puck line can only be covered in regulation.

SHOT QUALITY (engine/nhl/xg.py, our own expected goals from the league's
play-by-play). Where the model has a player's shots, his shooting % regresses
toward what his shots were worth rather than a flat position rate; a goal
market reads the 5-on-5 chances the opponent allows a game times how its
starter does against chances (goals allowed ÷ expected); team strength
mixes expected goals for and against into goals for and against
(XG_TEAM_BLEND); and THE POWER PLAY is its own step — a skater on a unit
(PP1/PP2, read from who scores and shoots on it) has the power-play share
of his output moved by the power-play chances tonight's opponent concedes
(pp_factor). With no shot data everything reads as before.

BACK-TO-BACKS. The second night of a back-to-back moves a skater's number
(rest_factor: fewer shots and goals for the tired side, more against it)
and both sides' expected goals (B2B_FACTOR, B2B_OPP_FACTOR); the probable
starter who started last night is not the probable starter — his team's
backup starts 78% of those nights (backup_goalie).

Until 2026-11-05 nothing here was fitted to a backtest: every constant was
a plain prior. The NHL lab (docs/NHL_LAB.md) has since measured the rate
and ice-time memories, the team constants and the back-to-backs on two
held-out seasons, and each one it changed says so beside it; the rest are
still priors, and the record and the walk-forward ranking (engine.rankfit,
which turns each market's Most Likely shelf on by itself) judge them.
Standard library only.
"""
from __future__ import annotations

import math

# MEASURED 2026-11-05 (docs/NHL_LAB.md): three seasons of every NHL box
# score (sportsdataverse's fastRhockey files), each skater-game priced
# walk-forward through skater_projection, fitted on one season and judged
# on the other. A rate reads a longer memory than the first guess (12
# games), ice time a shorter one (6), and both directions agreed:
# ladder log loss 0.42843 -> 0.42652 fitting 2024-25, 0.42394 -> 0.42235
# on 2025-26 held out, every market better.
RATE_HALF_LIFE = 30.0
TOI_HALF_LIFE = 3.0
RECENT_GAMES = 60
#: The shot-quality summaries' window (engine/nhl/xg.board_summaries) —
#: kept at the 40 games they were built on; the lab had no xG to measure.
XG_WINDOW = 40
PRIOR_MINUTES = 120.0
OPP_PRIOR_GAMES = 20.0
OPP_CAP = 0.15
SOG_DISPERSION = 1.25
STARTER_WINDOW = 10
PRIOR_SHOTS = 600.0
LEAGUE_SV = 0.900
HOME_EDGE = 1.04
OT_HOME = 0.52
# MEASURED 2026-11-05 (docs/NHL_LAB.md): the game lines replayed on both
# seasons, each knob swept on one and judged on the other. A team's
# strength was believed far too fast — 15 games of shrinkage became 100
# (each season's best: 70 and 150), its memory 25 games became 40; with
# the back-to-back factors below, moneyline, puck line and totals log loss
# all fell in both seasons (0.63428 -> 0.63077 on 2024-25, 0.63166 ->
# 0.62866 on 2025-26). HOME_EDGE was left alone: one season wanted 1.06,
# the other 1.02, and each choice did worse on the other season.
TEAM_HALF_LIFE = 40.0
TEAM_PRIOR_GAMES = 100.0
MAX_GOALS = 14

# --- Scalpy NHL 1.0 (Ethan, 2026-10-03) -------------------------------------
#: "Volume over finishing": a goal is a SHOT times a shooting percentage, and
#: the percentage is regressed toward his position's league rate by this
#: many shots — 5 goals on 14 shots is not a 35% shooter.
SH_PRIOR_SHOTS = 200.0
#: How far the opposing starter can move a goal-driven market, either way.
#: Goals against = shots against × (1 − save%), so the goalie REPLACES the
#: team goals-against tilt (which already carried him) rather than stacking.
GOALIE_CAP = 0.20
#: Early-season mode: the share of a team's strength taken from THIS season
#: by games played, the rest from last season — "we absolutely cannot look
#: at five games and say Team A is massively better".
SEASON_BLEND = ((6, 0.25), (12, 0.35), (25, 0.50), (29, 0.60))
SEASON_BLEND_LATE = 0.70
#: Second night of a back-to-back: the tired side's expected goals, and
#: its rested opponent's. MEASURED 2026-11-05 on 568 such games (docs/
#: NHL_LAB.md): the tired side scored 0.93 of what the model expected
#: against the rested games' ratio (0.89 in 2024-25, 0.96 in 2025-26), its
#: rested opponent 1.04 (1.05, 1.03) — the first guess, 0.97 on the tired
#: side alone, missed half the effect. Both sides tired: no factor (the two
#: seasons disagreed, 1.00 and 0.92).
B2B_FACTOR = 0.93
B2B_OPP_FACTOR = 1.04
#: A skater's number on the second night of HIS team's back-to-back
#: ("tired", the opponent rested) and against a team on its second night
#: ("opp_tired", his team rested). MEASURED 2026-11-05 on 468,205 priced
#: skater-games: actual ÷ projected against the rested games' ratio, pooled
#: over both seasons, taken at three-quarters strength because the full
#: size fitted on one season overshot the other in one market (goals);
#: three-quarters made every market better in both directions held out.
#: Ice time does not move (1.00) — the legs do: fewer shots and goals for
#: the tired side, more against it, and a tired side blocks more.
B2B_SKATER = {"sog": 0.975, "points": 0.942, "goals": 0.933, "assists": 0.947, "blocks": 1.017}
B2B_SKATER_OPP = {"sog": 1.031, "points": 1.054, "goals": 1.045, "assists": 1.058, "blocks": 0.975}
#: The probable starter who started last night starts again 9% of the time
#: (49 of 527 such nights over two seasons); the team's other goalie — the
#: one with the most of its other recent starts — starts 78% (413 of 527).
BACKUP_B2B_STARTS = 0.78
#: A role is "unstable" when his last 5 games' ice time is this far off the
#: 10 before them, or he dressed in fewer than ROLE_MIN_GAMES of his last 10
#: team games — Scalpy passes the prop.
ROLE_SWING = 0.25
ROLE_MIN_GAMES = 6
#: A probable starter must hold at least this share of his team's last
#: STARTER_WINDOW starts before a saves (or goalie-driven) bet stands.
STARTER_SHARE = 0.60
#: Scalpy's win-first grades, by modeled hit probability. C (2026-10-03)
#: is the band between the board's shared 55% bar and Scalpy's 65% B line —
#: on the board since the NHL floor came down to the other leagues', and
#: graded so a reader can see it is not a B.
GRADES = ((0.75, "A+"), (0.70, "A"), (0.65, "B"), (0.55, "C"))
# --- Shot quality (engine/nhl/xg.py, 2026-10-03) ----------------------------
#: Every number below is a plain prior, written down before any backtest —
#: the walk-forward ranking (engine.rankfit) judges whether they help.
#: A goal-market shooting % is regressed toward the percentage HIS SHOTS
#: WERE WORTH (his expected goals ÷ his shots on goal) instead of his
#: position's flat rate — a net-front tipper and a point shooter do not
#: share a prior. That expected rate is itself shrunk toward the position
#: rate by this many shots on goal.
XSH_PRIOR_SHOTS = 60.0
#: A team's strength reads its goals AND its expected goals: this share of
#: each side's for/against ratio comes from xG (chances are steadier than
#: finishing over a month of games), the rest from goals.
XG_TEAM_BLEND = 0.5
#: A goalie's skill is goals allowed ÷ expected goals faced (below 1 =
#: he stops more than the shots were worth), shrunk toward 1 by this many
#: expected goals of league-average goaltending — about ten games' worth.
GSAX_PRIOR_XGA = 30.0
#: Finishing luck worth naming: goals this far above or below expected.
LUCK_GOALS = 2.5

# --- The power-play role (engine/nhl/xg.power_play, 2026-10-03) ------------
#: Only the power-play share of a skater's output moves with how many
#: power-play chances tonight's opponent concedes (its PP expected goals
#: against a game — penalties taken and penalty kill in one number). The
#: share is his PP points ÷ points (PP attempts ÷ attempts for shots),
#: shrunk toward PP_SHARE_PRIOR by PP_SHARE_PRIOR_N; the opponent's ratio
#: is shrunk toward 1 by PP_OPP_PRIOR_GAMES; the move is capped at PP_CAP.
#: A skater on neither unit is not moved.
PP_SHARE_PRIOR = 0.20
PP_SHARE_PRIOR_N = 5.0
PP_OPP_PRIOR_GAMES = 20.0
PP_CAP = 0.08

#: The prop hierarchy — the most stable market first.
PROP_TIER = {"sog": 1, "saves": 2, "points": 3, "assists": 4, "blocks": 4, "goals": 5, "anytime_goal": 5}

SKATER_MARKETS = ("sog", "points", "goals", "assists", "blocks", "anytime_goal")
GOALIE_MARKETS = ("saves",)
MARKET_LABELS = {"sog": "Shots on Goal", "points": "Points", "goals": "Goals", "assists": "Assists",
                 "blocks": "Blocked Shots", "anytime_goal": "Anytime Goal", "saves": "Saves",
                 "toi": "Time on Ice", "hits": "Hits", "ppg": "Power-Play Goals",
                 "shots_against": "Shots Against", "goals_against": "Goals Against", "started": "Started"}
#: The stat each market's rate is built from (anytime_goal rides goals).
_STAT = {"sog": "sog", "points": "points", "goals": "goals", "assists": "assists",
         "blocks": "blocks", "anytime_goal": "goals"}
#: Which opponent number moves each market: shots allowed, or goals allowed.
_OPP_KIND = {"sog": "sog", "blocks": "sog_for", "points": "goals", "goals": "goals",
             "assists": "goals", "anytime_goal": "goals"}


# --- small maths ----------------------------------------------------------
def _w(i: int, half_life: float) -> float:
    return 0.5 ** (i / half_life)


def poisson_pmf(k: int, lam: float) -> float:
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1))


def nbinom_pmf(k: int, mean: float, disp: float) -> float:
    """Negative binomial by mean and variance/mean ratio (disp > 1); falls
    back to Poisson at disp ≤ 1."""
    if disp <= 1.0001 or mean <= 0:
        return poisson_pmf(k, mean)
    p = 1.0 / disp
    r = mean * p / (1 - p)
    return math.exp(math.lgamma(k + r) - math.lgamma(r) - math.lgamma(k + 1)
                    + r * math.log(p) + k * math.log(1 - p))


def p_over(line: float, mean: float, disp: float = 1.0) -> float:
    """P(count > line) for a half-point (or whole) line; a whole-number
    line's push is excluded from both sides, as books grade it."""
    k_max = int(math.floor(line))
    under = sum(nbinom_pmf(k, mean, disp) for k in range(0, k_max + 1))
    push = nbinom_pmf(k_max, mean, disp) if float(line).is_integer() else 0.0
    over = 1.0 - under
    return over / (1.0 - push) if push < 1 else 0.0


def normal_over(line: float, mean: float, sd: float) -> float:
    if sd <= 0:
        return 1.0 if mean > line else 0.0
    z = (line + (0.5 if float(line).is_integer() else 0.0) - mean) / sd
    return 0.5 * math.erfc(z / math.sqrt(2))


# --- history ----------------------------------------------------------------
def player_games(conn, teams: set | None = None, seasons=None) -> dict:
    """{player: {"team", "position", "games": [per-game dicts, newest first]}}
    from player_game_logs (sport nhl). A traded player's team is his newest.

    KEPT UNTIL ITS ROWS CHANGE (engine/logcache, 2026-11-09): every NHL
    build read every player's games of two seasons here, about a million
    rows and 17 of the board's 25 seconds on the box at 00:56 on 9 November,
    while those rows change about once a day."""
    if seasons:
        from .. import logcache
        out = logcache.memo(conn, "player_games", "nhl", seasons,
                            lambda: _player_games(conn, seasons), code=__file__)
    else:
        out = _player_games(conn, seasons)
    if teams:
        out = {k: v for k, v in out.items() if v["team"] in teams}
    return out


def _player_games(conn, seasons=None) -> dict:
    """`player_games` read off the table, every team's players."""
    q = ("SELECT player, team, opponent, position, home, period, market, value FROM player_game_logs "
         "WHERE sport='nhl'")
    args: list = []
    if seasons:
        q += f" AND season IN ({','.join('?' * len(seasons))})"
        args += list(seasons)
    out: dict = {}
    for r in conn.execute(q + " ORDER BY period DESC", args):
        p = out.setdefault(r[0], {"team": r[1], "position": r[3], "games": {}})
        g = p["games"].setdefault(r[5], {"date": r[5], "team": r[1], "opponent": r[2], "home": r[4]})
        g[r[6]] = float(r[7] or 0)
    for _name, p in out.items():
        games = sorted(p["games"].values(), key=lambda g: g["date"], reverse=True)[:RECENT_GAMES]
        p["games"] = games
        if games:
            p["team"] = games[0]["team"]
    return out


#: THE SHRINK'S TARGET FOR ASSISTS AND POINTS (step AKR, 1 December 2026). A skater's assists and points a minute
#: were shrunk toward his position's league rate by PRIOR_MINUTES (120), which pulls a top-line forward toward the
#: average forward and lets a fourth-liner's short run stand. On five NHL seasons of box scores (2022-2026), each
#: held out, shrinking instead toward the rate of his position's skaters at his ice time (under 12, 12-15, 15-18,
#: 18-21 and 21+ minutes a game) by 300 minutes read the 0.5 line closer in every season, raw as the board prices it:
#: assists by 0.21% to 0.45% of the Brier score and points by 0.11% to 0.25%, the 15+ minute skaters closer too
#: (points tied in 2023), and the squared error closer (assists 0.26% to 0.45%, points 0.13% to 0.21%). Toward his
#: position at 300 or 600 minutes the line read better but the squared error worse (it pulls the stars down). Shots,
#: blocks and goals keep their read. Off without a deploy: ``sudo ./deploy/setenv.sh NHL_TOI_BAND_PRIOR off``.
TOI_BAND_EDGES = (12.0, 15.0, 18.0, 21.0)
BAND_PRIOR_MINUTES = {"assists": 300.0, "points": 300.0}
#: The stats a band's rate is kept for.
BAND_STATS = ("assists", "points")
#: A band's rate is read only past this many minutes of its skaters' ice time; under it his position's rate at
#: PRIOR_MINUTES, as before.
BAND_MIN_MINUTES = 600.0
TOI_BAND_ENV = "NHL_TOI_BAND_PRIOR"


def toi_band(toi) -> int:
    """Which ice-time band ``toi`` minutes a game falls in: 0 under 12, 1 for 12-15, ... 4 for 21 or more."""
    try:
        t = float(toi or 0.0)
    except (TypeError, ValueError):
        t = 0.0
    return sum(1 for edge in TOI_BAND_EDGES if t >= edge)


def toi_band_on() -> bool:
    """Assists and points are shrunk toward skaters at his ice time (step AKR) unless the switch says off."""
    import os
    return os.environ.get(TOI_BAND_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def add_to_bands(acc: dict, grp: str, g: dict) -> None:
    """Add one skater-game to ``acc`` (``{(grp, band): sums}``), in the band of that game's own ice time."""
    t = g.get("toi", 0.0) or 0.0
    if grp == "G" or t <= 0:
        return
    b = acc.setdefault((grp, toi_band(t)), {"toi": 0.0})
    b["toi"] += t
    for s in BAND_STATS:
        b[s] = b.get(s, 0.0) + g.get(s, 0.0)


def band_rates(acc: dict) -> dict:
    """``{grp: {band: {"toi": minutes, stat: per 60}}}`` from `add_to_bands`'s sums."""
    out: dict = {}
    for (grp, band), t in acc.items():
        mins = max(t.get("toi", 0.0), 1.0)
        out.setdefault(grp, {})[band] = {"toi": t.get("toi", 0.0),
                                         **{s: t.get(s, 0.0) / mins * 60.0 for s in BAND_STATS}}
    return out


def league_rates(players: dict) -> dict:
    """Per-60 rates by position group (F, D) for each skater stat, and the
    league save rate — the priors every player is shrunk toward. ``bands``
    holds assists and points a minute by position and ice-time band (AKR)."""
    tot: dict = {}
    bands: dict = {}
    for p in players.values():
        grp = "G" if p["position"] == "G" else ("D" if p["position"] == "D" else "F")
        for g in p["games"]:
            t = tot.setdefault(grp, {"toi": 0.0})
            t["toi"] += g.get("toi", 0.0)
            for s in ("sog", "points", "goals", "assists", "blocks", "saves", "shots_against"):
                t[s] = t.get(s, 0.0) + g.get(s, 0.0)
            add_to_bands(bands, grp, g)
    out = {}
    for grp, t in tot.items():
        mins = max(t["toi"], 1.0)
        out[grp] = {s: t.get(s, 0.0) / mins * 60.0 for s in ("sog", "points", "goals", "assists", "blocks")}
        out[grp]["sh"] = (t.get("goals", 0.0) / t["sog"]) if t.get("sog") else 0.09
    g = tot.get("G") or {}
    out["sv"] = (g.get("saves", 0) / g["shots_against"]) if g.get("shots_against") else LEAGUE_SV
    out["bands"] = band_rates(bands)
    return out


def rate_prior(league: dict, grp: str, stat: str, market: str, toi: float) -> tuple[float, float]:
    """``(prior rate per 60, its weight in minutes)`` a skater's rate is shrunk toward: his position's league rate
    by PRIOR_MINUTES, or for assists and points the rate of his position's skaters at his ice time by
    BAND_PRIOR_MINUTES (step AKR) when that band has BAND_MIN_MINUTES of ice time behind it."""
    prior = (league.get(grp) or {}).get(stat, 0.0)
    if market in BAND_PRIOR_MINUTES and toi_band_on():
        band = (((league.get("bands") or {}).get(grp)) or {}).get(toi_band(toi))
        if band and band.get("toi", 0.0) >= BAND_MIN_MINUTES and stat in band:
            return band[stat], BAND_PRIOR_MINUTES[market]
    return prior, PRIOR_MINUTES


def season_weight(gp: int) -> float:
    """This season's share of a team's strength after ``gp`` games — the
    Scalpy early-season schedule (75/25 the first two weeks, 30/70 by game
    30). The rest is last season."""
    for upto, w in SEASON_BLEND:
        if gp <= upto:
            return w
    return SEASON_BLEND_LATE


def _profile(games: list) -> dict:
    acc = {"gf": [0.0, 0.0], "ga": [0.0, 0.0], "sog_for": [0.0, 0.0], "sog_against": [0.0, 0.0]}
    for i, (gf, ga, sf, sa) in enumerate(games):
        w = _w(i, TEAM_HALF_LIFE)
        for k, v in (("gf", gf), ("ga", ga), ("sog_for", sf), ("sog_against", sa)):
            if v is not None:
                acc[k][0] += w * float(v)
                acc[k][1] += w
    out = {k: (s / wt if wt else None) for k, (s, wt) in acc.items()}
    out["n"] = len(games)
    return out


def team_profiles(conn, seasons=None) -> dict:
    """{team: {"gf", "ga", "sog_for", "sog_against", "n", "gp_season"}} per
    game, decay weighted, from the games table (goals) and the box-score
    shots carried in each game's extra.

    EARLY-SEASON MODE (Scalpy NHL 1.0): the newest season and the one before
    are profiled SEPARATELY and blended by how many games the newest has —
    `season_weight` — so five October games cannot overrule a full season."""
    import json as _json
    q = "SELECT home, away, home_score, away_score, extra, period, season FROM games WHERE sport='nhl' " \
        "AND home_score IS NOT NULL"
    args: list = []
    if seasons:
        q += f" AND season IN ({','.join('?' * len(seasons))})"
        args += list(seasons)
    by: dict = {}
    for home, away, hs, as_, extra, _day, season in conn.execute(q + " ORDER BY period DESC", args):
        try:
            ex = _json.loads(extra or "{}")
        except ValueError:
            ex = {}
        for team, gf, ga, sf, sa in ((home, hs, as_, ex.get("home_sog"), ex.get("away_sog")),
                                    (away, as_, hs, ex.get("away_sog"), ex.get("home_sog"))):
            by.setdefault(team, {}).setdefault(int(season or 0), []).append((float(gf), float(ga), sf, sa))
    newest = max((s for t in by.values() for s in t), default=0)
    out = {}
    for team, per in by.items():
        cur, prior = per.get(newest, []), [g for s in sorted(per, reverse=True) if s != newest for g in per[s]]
        if not prior or not cur:
            prof = _profile(cur or prior)
            prof["gp_season"] = len(cur)
            out[team] = prof
            continue
        a, b, w = _profile(cur), _profile(prior), season_weight(len(cur))
        prof = {k: (w * a[k] + (1 - w) * b[k]) if a[k] is not None and b[k] is not None else (a[k] if a[k] is not None else b[k])
                for k in ("gf", "ga", "sog_for", "sog_against")}
        prof["n"], prof["gp_season"], prof["season_weight"] = a["n"] + b["n"], len(cur), w
        out[team] = prof
    return out


def regressed_sv(p: dict, league: dict) -> float | None:
    """A goalie's save rate over his recent games, shrunk toward the league
    by PRIOR_SHOTS — "never let a three-game hot streak overpower a
    multi-season baseline"."""
    games = [g for g in (p or {}).get("games") or [] if g.get("shots_against", 0) > 0]
    if not games:
        return None
    lsv = league.get("sv", LEAGUE_SV)
    saves = sum(g.get("saves", 0) for g in games)
    shots = sum(g.get("shots_against", 0) for g in games)
    return (saves + lsv * PRIOR_SHOTS) / (shots + PRIOR_SHOTS)


def raw_sv(p: dict, last: int = 15) -> float | None:
    """His plain save rate over his newest ``last`` games in net — the hot
    or cold run Edge Hunter sets against the regressed baseline above."""
    games = [g for g in (p or {}).get("games") or [] if g.get("shots_against", 0) > 0][:last]
    shots = sum(g.get("shots_against", 0) for g in games)
    return sum(g.get("saves", 0) for g in games) / shots if shots else None


def team_sv(players: dict, team: str, league: dict) -> float | None:
    """Every goalie of this team pooled — what the team's goals-against
    already carries, so tonight's starter is measured against it."""
    pool = {"position": "G", "games": [g for p in players.values() if p["position"] == "G"
                                       and p["team"] == team for g in p["games"]]}
    return regressed_sv(pool, league)


def goalie_factor(opp_sv: float | None, league: dict) -> float:
    """How many more (or fewer) goals the opposing starter lets in than a
    league-average one: (1 − his save%) ÷ (1 − league save%), capped."""
    if opp_sv is None:
        return 1.0
    lsv = league.get("sv", LEAGUE_SV)
    f = (1.0 - opp_sv) / max(1.0 - lsv, 1e-6)
    return max(1 - GOALIE_CAP, min(1 + GOALIE_CAP, f))


def _league_avg(teams: dict, key: str) -> float | None:
    vals = [t[key] for t in teams.values() if t.get(key) is not None]
    return sum(vals) / len(vals) if vals else None


def attach_xg(teams: dict, xg_teams: dict | None) -> dict:
    """Each team's expected goals for and against a game (all strengths and
    5-on-5) from engine.nhl.xg.summaries, beside its goals. In place."""
    for team, s in (xg_teams or {}).items():
        t, n = teams.get(team), s.get("games") or 0
        if t is None or not n:
            continue
        t.update(xgf=s["xgf"] / n, xga=s["xga"] / n, xgf_ev=s["xgf_ev"] / n, xga_ev=s["xga_ev"] / n,
                 xg_games=n)
        if s.get("xga_pp") is not None:
            t.update(xgf_pp=s["xgf_pp"] / n, xga_pp=s["xga_pp"] / n)
    return teams


def pp_share(pp: dict | None, market: str) -> float | None:
    """The share of his output that comes on the power play, shrunk."""
    if not pp or market == "blocks":
        return None
    num, den = (pp["pp_iff"], pp["iff"]) if market == "sog" else (pp["pp_points"], pp["points"])
    return (num + PP_SHARE_PRIOR * PP_SHARE_PRIOR_N) / (den + PP_SHARE_PRIOR_N)


def opp_pp_ratio(teams: dict, opponent: str) -> float | None:
    """The power-play chances this opponent concedes a game against the
    league (shrunk toward 1), or None without shot data."""
    t, avg = teams.get(opponent) or {}, _league_avg(teams, "xga_pp")
    if t.get("xga_pp") is None or not avg:
        return None
    n = t.get("xg_games", 0)
    return 1.0 + (t["xga_pp"] / avg - 1.0) * n / (n + PP_OPP_PRIOR_GAMES)


def pp_factor(pp: dict | None, market: str, teams: dict, opponent: str) -> float:
    """1 + (his PP share) × (the opponent's PP ratio − 1), capped; 1 for a
    skater on neither unit or without shot data."""
    share, ratio = pp_share(pp, market), opp_pp_ratio(teams, opponent)
    if share is None or ratio is None or not (pp or {}).get("unit"):
        return 1.0
    return max(1 - PP_CAP, min(1 + PP_CAP, 1.0 + share * (ratio - 1.0)))


def _blend_xg(teams: dict, t: dict, key: str, raw: float) -> float:
    """``raw`` (this side's goals ratio to the league) with XG_TEAM_BLEND of
    its expected-goals ratio mixed in, when both the team and the league
    carry xG — each ratio against its own league average, so the scales
    never mix."""
    xkey = "x" + key
    xavg = _league_avg(teams, xkey)
    if t.get(xkey) is None or not xavg:
        return raw
    return (1 - XG_TEAM_BLEND) * raw + XG_TEAM_BLEND * t[xkey] / xavg


def goalie_skill(g: dict | None) -> float | None:
    """Goals he allowed ÷ the expected goals he faced, shrunk toward 1 by
    GSAX_PRIOR_XGA (None without a record). Below 1 stops more than
    the shots were worth."""
    if not g or not g.get("xga"):
        return None
    return (g["ga"] + GSAX_PRIOR_XGA) / (g["xga"] + GSAX_PRIOR_XGA)


def expected_sh(xp: dict | None, league_sh: float) -> float | None:
    """The shooting percentage his shots on goal were worth (ixG ÷ shots
    on goal), shrunk toward his position's rate by XSH_PRIOR_SHOTS."""
    if not xp or not xp.get("sog"):
        return None
    return (xp["ixg"] + league_sh * XSH_PRIOR_SHOTS) / (xp["sog"] + XSH_PRIOR_SHOTS)


def opp_factor(teams: dict, opponent: str, kind: str) -> float:
    """How much more (or less) of a stat this opponent gives up than the
    league, shrunk toward 1 and capped at ±OPP_CAP."""
    key = {"sog": "sog_against", "goals": "ga", "sog_for": "sog_for", "xga": "xga_ev"}[kind]
    t, avg = teams.get(opponent) or {}, _league_avg(teams, key)
    if not t or t.get(key) is None or not avg:
        return 1.0
    n = t.get("n", 0) if kind != "xga" else t.get("xg_games", 0)
    raw = t[key] / avg
    if kind == "goals":
        raw = _blend_xg(teams, t, "ga", raw)
    shrunk = 1.0 + (raw - 1.0) * n / (n + OPP_PRIOR_GAMES)
    return max(1 - OPP_CAP, min(1 + OPP_CAP, shrunk))


# --- skaters ------------------------------------------------------------------
def rest_factor(market: str, rest: str | None) -> float:
    """A skater's back-to-back multiplier: ``rest`` "tired" (his team's
    second night, the other side rested) or "opp_tired" (the other way
    round); anything else — both rested, both tired, unknown — is 1.0."""
    stat = _STAT.get(market, market)
    if rest == "tired":
        return B2B_SKATER.get(stat, 1.0)
    if rest == "opp_tired":
        return B2B_SKATER_OPP.get(stat, 1.0)
    return 1.0


def rest_of(me_b2b, them_b2b) -> str | None:
    """The ``rest`` label from the two sides' back-to-back flags."""
    if me_b2b and not them_b2b:
        return "tired"
    if them_b2b and not me_b2b:
        return "opp_tired"
    return None


#: HOME ICE FOR A SKATER (step AJW, 30 November 2026). The team model has had home ice (HOME_EDGE) since the start;
#: a skater's own number read his recent games as if every one were on neutral ice. On five NHL seasons of box
#: scores (sportsdataverse, 2022-2026), each held out, his rate times his ice time times
#: ``1 + lift * (home tonight - his rate's home share)`` (the share weighted as the rate is: recency and ice time)
#: was closer in every season for shots on goal (+4.6% at home against away; 0.05% to 0.13% of the squared error),
#: points (+8.3%; 0.01% to 0.19%), assists (+8.2%; 0.02% to 0.11%) and blocked shots (-3.1%: the visitors' shots
#: come to a home side less; 0.01% to 0.04%). Goals tied one season, so goals and the anytime goal read as before.
#: Off without a deploy: ``sudo ./deploy/setenv.sh NHL_HOME_ICE off``.
HOME_SKATER = {"sog": 0.046, "points": 0.083, "assists": 0.082, "blocks": -0.031}
HOME_ENV = "NHL_HOME_ICE"


def home_on() -> bool:
    """A skater's number reads home ice (step AJW) unless the switch says off."""
    import os
    return os.environ.get(HOME_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def home_factor(market: str, home, games: list) -> float:
    """``1 + lift * (home - share)``: ``home`` is 1 tonight at home, 0 on the road (None: unknown, 1.0); ``share`` the
    home share of his rate's games, weighted as the rate is (recency, half-life RATE_HALF_LIFE, times ice time).
    ``games`` newest first, as `skater_projection` reads them."""
    lift = HOME_SKATER.get(market)
    if lift is None or home is None or not home_on():
        return 1.0
    num = den = 0.0
    for i, g in enumerate(games or []):
        h = g.get("home")
        if h is None:
            continue
        w = _w(i, RATE_HALF_LIFE) * float(g.get("toi") or 0.0)
        num += w * (1.0 if h in (1, True, "1") else 0.0)
        den += w
    if den <= 0:
        return 1.0
    return 1.0 + lift * (float(home) - num / den)


#: HIS TEAM'S SHOOTING LUCK (step AKV, 1 December 2026). A skater's assists and points ride on his team's goals, and
#: a team's shooting percentage over a few dozen games is mostly luck: over a skater's rate window it ran 7.9% above or
#: below the team's own long run (one standard deviation). The number read it as his. ``x`` is his team's goals over
#: its shots in the games his rate reads (weighed as the rate is) against the team's own long run (half-life 200
#: games), read against the league's drift that night (every team's last 60 games against its own long run, averaged:
#: league shooting has climbed every season since 2022, so without it the step pulled every number down). On five NHL
#: seasons of box scores (2022-2026), each held out, with the live rate (AKR's ice-time band), his number times
#: ``1 + lift * x`` read the 0.5 line closer in every season for points at every lift from -0.10 to -0.40 and at the
#: lift fitted on the other seasons (about -0.30), all skaters and 15+ minutes, the squared error closer too; for
#: assists at -0.10 to -0.20 (the fitted -0.35 lost 2026). Shipped at -0.30 for points and -0.15 for assists. Shots,
#: goals and blocks read as before (a skater's own finishing already regresses). Off without a deploy:
#: ``sudo ./deploy/setenv.sh NHL_TEAM_SHOOTING off``.
TEAM_SH_LIFT = {"points": -0.30, "assists": -0.15}
TEAM_SH_ENV = "NHL_TEAM_SHOOTING"
#: How long a team's own run is, in its games.
TEAM_SH_LONG_HALF_LIFE = 200.0
#: A team's recent run for the league's drift: its last games, weighed as a skater's rate is.
TEAM_SH_RECENT_GAMES = 60
#: The teams the drift reads: those with this many games behind them.
TEAM_SH_DRIFT_MIN_GAMES = 20
#: The fewest shots (weighed) behind either read before it says anything.
TEAM_SH_MIN_SHOTS = 150.0
#: The bound on the step, as the walks bounded it.
TEAM_SH_CLAMP = (0.5, 1.5)


def team_sh_on() -> bool:
    """Assists and points read his team's shooting luck (step AKV) unless the switch says off."""
    import os
    return os.environ.get(TEAM_SH_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def team_sh_seasons(seasons) -> list:
    """The seasons a team's own long run reads: the board's, and the one before the oldest of them (the walks read
    two to four seasons behind each night)."""
    s = sorted({int(x) for x in (seasons or [])})
    return [s[0] - 1] + s if s else []


def team_shooting(conn, seasons=None) -> dict:
    """``{(team, date): (goals, shots on goal)}``: every team-game's skater goals and shots, summed off
    player_game_logs (the walks' team totals: no shootout goals). Kept until its rows change (engine/logcache)."""
    def _read():
        q = ("SELECT team, period, market, SUM(value) FROM player_game_logs WHERE sport='nhl' "
             "AND market IN ('goals', 'sog')")
        args: list = []
        if seasons:
            q += f" AND season IN ({','.join('?' * len(seasons))})"
            args += list(seasons)
        out: dict = {}
        for team, day, market, total in conn.execute(q + " GROUP BY team, period, market", args):
            g, s = out.get((team, day), (0.0, 0.0))
            out[(team, day)] = (g + float(total or 0.0), s) if market == "goals" else (g, s + float(total or 0.0))
        return out
    if seasons:
        from .. import logcache
        return logcache.memo(conn, "team_shooting", "nhl", seasons, _read, code=__file__)
    return _read()


def attach_team_shooting(teams: dict, tsh: dict | None) -> dict:
    """Each team's goals and shots by game day (``sh_games``), its own long-run shooting percentage (``sh_long``: its
    games newest first, half-life TEAM_SH_LONG_HALF_LIFE), and the league's drift (``sh_drift``, the same on every
    team: each team's last TEAM_SH_RECENT_GAMES games, weighed as a skater's rate is, against its own long run,
    averaged over the teams with TEAM_SH_DRIFT_MIN_GAMES games), beside its profile. In place; a team with no profile
    is left out of the reads but counts in the drift."""
    by: dict = {}
    for (team, day), gs in (tsh or {}).items():
        by.setdefault(team, {})[str(day)] = gs
    longs: dict = {}
    drifts = []
    for team, days in by.items():
        order = sorted(days, reverse=True)
        num = den = rn = rd = 0.0
        for i, day in enumerate(order):
            w = 0.5 ** (i / TEAM_SH_LONG_HALF_LIFE)
            num += w * days[day][0]
            den += w * days[day][1]
            if i < TEAM_SH_RECENT_GAMES:
                r = _w(i, RATE_HALF_LIFE)
                rn += r * days[day][0]
                rd += r * days[day][1]
        long_ = (num / den) if den >= TEAM_SH_MIN_SHOTS else None
        longs[team] = long_
        if long_ and rd and len(order) >= TEAM_SH_DRIFT_MIN_GAMES:
            drifts.append((rn / rd) / long_ - 1.0)
    drift = sum(drifts) / len(drifts) if drifts else 0.0
    for team, days in by.items():
        t = teams.get(team)
        if t is None:
            continue
        t["sh_games"] = days
        t["sh_long"] = longs.get(team)
        t["sh_drift"] = drift
    return teams


def team_sh_read(market: str, games: list, teams: dict, team) -> tuple[float, float | None, float | None]:
    """``(multiplier, window, long)``: ``1 + lift * x``, bounded, with ``x = (window / long) / (1 + drift) - 1``:
    ``window`` the shooting percentage of the team he played for in each of his rate's games (``games`` newest first,
    weighed as the rate is), ``long`` tonight's team's own long run and ``drift`` the league's that night
    (attach_team_shooting). (1.0, None, None) for another market, with the switch off, or without both reads."""
    lift = TEAM_SH_LIFT.get(market)
    if not lift or not team_sh_on() or not teams:
        return 1.0, None, None
    long_ = (teams.get(team) or {}).get("sh_long")
    if not long_:
        return 1.0, None, None
    num = den = 0.0
    for i, g in enumerate(games or []):
        day = (teams.get(g.get("team")) or {}).get("sh_games", {}).get(str(g.get("date")))
        if not day:
            continue
        w = _w(i, RATE_HALF_LIFE)
        num += w * day[0]
        den += w * day[1]
    if den < TEAM_SH_MIN_SHOTS:
        return 1.0, None, long_
    window = num / den
    drift = float((teams.get(team) or {}).get("sh_drift") or 0.0)
    x = (window / long_) / (1.0 + drift) - 1.0
    lo, hi = TEAM_SH_CLAMP
    return max(lo, min(hi, 1.0 + lift * x)), window, long_


#: THE RINK'S SCOREKEEPING FOR BLOCKED SHOTS (step AKW, 1 December 2026). A blocked shot is a call the home rink's
#: scorer makes, and rinks call them differently: a rink's home games (both sides' blocks) against its own team's road
#: games, read against the league's mean of that ratio, ran from about 8% under (Minnesota) to 9% over (Utah) by the
#: end of 2025-26, Montreal high and Boston and Tampa Bay low season after season. A skater's rate already
#: carries the rinks of his recent games (half of them his own), so the number moves by tonight's rink over the rinks
#: of his rate's games, weighed as the rate is. Each rink's ratio reads its home games and its team's road games newest
#: first (half-life RINK_HALF_LIFE games a side) and is shrunk by n / (n + RINK_K), n its home games weighed. On five
#: NHL seasons of box scores (2022-2026), each held out, with the live number (opponent read and home ice included)
#: priced on the board's own curve (his spread), every season read closer at the practice line and a book-like line,
#: all skaters and 15+ minutes, and the squared error, at k = 164 and 246 (82 and 120 lost one cell of 2024 by a hair);
#: it ships at 246, about a quarter of the rink's own read. Shots on goal lost 2024 at every k (and 2026 at most) and
#: read as before. Off without a deploy: ``sudo ./deploy/setenv.sh NHL_RINK_BLOCKS off``.
RINK_MARKETS = ("blocks",)
RINK_ENV = "NHL_RINK_BLOCKS"
#: A side's games (a rink's home games, its team's road games) are weighed by this half-life, newest first.
RINK_HALF_LIFE = 82.0
#: The shrink toward the league: n / (n + RINK_K), n the rink's home games weighed.
RINK_K = 246.0
#: The fewest weighed games on either side before a rink reads.
RINK_MIN_GAMES = 5.0
#: A bound on the step, far outside what the walks saw (0.974 to 1.029 held 98% of their skater-games).
RINK_CLAMP = (0.8, 1.25)


def rink_on() -> bool:
    """Blocked shots read the rink's scorekeeping (step AKW) unless the switch says off."""
    import os
    return os.environ.get(RINK_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def rink_seasons(seasons) -> list:
    """The seasons a rink reads: the board's and the two before the oldest of them (the walks read up to four seasons
    behind each night)."""
    s = sorted({int(x) for x in (seasons or [])})
    return [s[0] - 2, s[0] - 1] + s if s else []


def rink_blocks(conn, seasons=None) -> dict:
    """``{(home team, date): (away team, blocked shots by both sides)}``: every game whose two sides' skaters are both
    logged, summed off player_game_logs. Kept until its rows change (engine/logcache)."""
    return rink_totals(conn, "blocks", seasons)


def rink_totals(conn, market: str, seasons=None) -> dict:
    """``{(home team, date): (away team, both sides' total of ``market``)}`` (`rink_blocks` for any skater count)."""
    def _read():
        q = ("SELECT team, opponent, home, period, SUM(value) FROM player_game_logs WHERE sport='nhl' "
             "AND market=?")
        args: list = [market]
        if seasons:
            q += f" AND season IN ({','.join('?' * len(seasons))})"
            args += list(seasons)
        sides: dict = {}
        for team, opp, home, day, total in conn.execute(q + " GROUP BY team, opponent, home, period", args):
            if not team or not opp or home is None:
                continue
            at_home = home in (1, True, "1")
            key = (team if at_home else opp, str(day))
            s = sides.setdefault(key, {"away": opp if at_home else team})
            s["h" if at_home else "a"] = s.get("h" if at_home else "a", 0.0) + float(total or 0.0)
        return {k: (s["away"], s["h"] + s["a"]) for k, s in sides.items() if "h" in s and "a" in s}
    if seasons:
        from .. import logcache
        return logcache.memo(conn, "rink_blocks" if market == "blocks" else f"rink_{market}", "nhl", seasons, _read,
                             code=__file__)
    return _read()


def rink_factors(games: dict | None, half_life: float = RINK_HALF_LIFE, k: float = RINK_K) -> dict:
    """``{rink: factor}``: each rink's blocked shots (or ``games``' other count) a game at home over its team's a game
    on the road (both sides, newest first, ``half_life`` games a side), against the league's mean of that ratio, shrunk
    by ``n / (n + k)``. A rink without RINK_MIN_GAMES weighed games on both sides is left out (it reads 1.0)."""
    home_by: dict = {}
    road_by: dict = {}
    for (home, day), (away, total) in (games or {}).items():
        home_by.setdefault(home, []).append((day, total))
        road_by.setdefault(away, []).append((day, total))

    def _side(rows):
        num = n = 0.0
        for i, (_day, total) in enumerate(sorted(rows, reverse=True)):
            w = 0.5 ** (i / half_life)
            num += w * total
            n += w
        return num, n
    ratios: dict = {}
    for rink, rows in home_by.items():
        hs, hn = _side(rows)
        rs, rn = _side(road_by.get(rink, []))
        if hn >= RINK_MIN_GAMES and rn >= RINK_MIN_GAMES and rs > 0:
            ratios[rink] = ((hs / hn) / (rs / rn), hn)
    if not ratios:
        return {}
    mean = sum(r for r, _n in ratios.values()) / len(ratios)
    return {rink: 1.0 + (r / mean - 1.0) * n / (n + k) for rink, (r, n) in ratios.items()}


def attach_rinks(teams: dict, factors: dict | None) -> dict:
    """Each rink's factor (``rink_blocks``) beside its team's profile; in place. A rink without a profile is not
    read."""
    for rink, f in (factors or {}).items():
        t = teams.get(rink)
        if t is not None:
            t["rink_blocks"] = f
    return teams


def rink_read(market: str, games: list, teams: dict, team, opponent, home) -> tuple[float, float | None,
                                                                                     float | None]:
    """``(multiplier, tonight, window)``: tonight's rink's factor over the rinks of his rate's games (``games`` newest
    first, weighed as the rate is: recency times ice time), bounded. Tonight's rink is his team's at home, the
    opponent's on the road; a rink without a factor reads 1.0. (1.0, None, None) for another market, with the switch
    off, or with tonight's venue unknown."""
    if market not in RINK_MARKETS or home is None or not rink_on() or not teams:
        return 1.0, None, None

    def _f(rink):
        return float((teams.get(rink) or {}).get("rink_blocks") or 1.0)
    num = den = 0.0
    for i, g in enumerate(games or []):
        h = g.get("home")
        rink = None if h is None else (g.get("team") if h in (1, True, "1") else g.get("opponent"))
        w = _w(i, RATE_HALF_LIFE) * float(g.get("toi") or 0.0)
        num += w * (_f(rink) if rink else 1.0)
        den += w
    if den <= 0:
        return 1.0, None, None
    tonight = _f(team if home in (1, True, "1") else opponent)
    window = num / den
    lo, hi = RINK_CLAMP
    return max(lo, min(hi, tonight / window)), tonight, window


#: THE RINK'S SHOT COUNT ON A GOALIE'S SAVES (step AKZ, 1 December 2026). A shot on goal is the home rink's scorer's
#: call too, and a goalie's saves are the shots he faces less the goals: a rink that counts more shots hands him more
#: saves. The shots he faces are read off two team profiles (his team's shots allowed, the opponent's shots taken),
#: and each profile's games were counted in their own rinks (half of them its team's own). So his shots move by
#: tonight's rink's shot count (both sides' shots at its home games over its team's road games', against the league,
#: newest first at half-life RINK_SOG_HALF_LIFE games a side, shrunk by n / (n + RINK_SOG_K)) over the rinks behind
#: the two profiles, each weighed as `team_profiles` weighs its games. On five NHL seasons of box scores (2022-2026),
#: every start walked through the live saves number (his save rate, both profiles, home ice, the back-to-back, the
#: starter's share and the spread), each season held out, on the board's own curve: at half-life 41 and k = 492 the
#: saves read closer in every season at the practice line and a book-like line, every start and the established
#: starters (30+ games in net), and the squared error (Brier 0.011% to 0.052%, squared error 0.007% to 0.056%); k = 246
#: held too, 82 and 164 lost 2024's squared error. At half-life 82 (the blocks' read) every size lost 2024: a rink's
#: shot counting moves within a season or two (a new scorer), so this read forgets faster (a skater's own shots at
#: half-life 41 still lost 2024 at every size and read as before). The step is small: 90% of starts move 0.3% or less
#: either way. Off without a deploy: ``sudo ./deploy/setenv.sh NHL_RINK_SAVES off``.
RINK_SOG_ENV = "NHL_RINK_SAVES"
RINK_SOG_HALF_LIFE = 41.0
RINK_SOG_K = 492.0
#: A bound on the step, far outside what the walk saw.
RINK_SOG_CLAMP = (0.9, 1.1)


def rink_sog_on() -> bool:
    """A goalie's saves read the rink's shot count (step AKZ) unless the switch says off."""
    import os
    return os.environ.get(RINK_SOG_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def profile_games(conn, seasons=None) -> list:
    """``[(season, date, home, away)]``: every final game `team_profiles` reads, off the games table."""
    q = "SELECT home, away, period, season FROM games WHERE sport='nhl' AND home_score IS NOT NULL"
    args: list = []
    if seasons:
        q += f" AND season IN ({','.join('?' * len(seasons))})"
        args += list(seasons)
    return [(int(season or 0), str(day)[:10], home, away) for home, away, day, season in conn.execute(q, args)
            if home and away]


def sog_rink_reads(rink_games: dict | None, profile_rows: list | None) -> tuple[dict, dict]:
    """``(factors, behind)``: each rink's shot count (`rink_factors` over ``rink_games``, `rink_totals` of the
    skaters' shots, at RINK_SOG_HALF_LIFE and RINK_SOG_K), and for each team the factors of its profile's games' rinks
    (``profile_rows``, `profile_games`) weighed as `team_profiles` weighs those games: the newest season's and the
    rest, each newest first at TEAM_HALF_LIFE, blended by `season_weight`."""
    factors = rink_factors(rink_games, half_life=RINK_SOG_HALF_LIFE, k=RINK_SOG_K)
    by: dict = {}
    for season, day, home, away in profile_rows or []:
        for team in (home, away):
            by.setdefault(team, {}).setdefault(season, []).append((day, home))
    newest = max((x for t in by.values() for x in t), default=0)

    def _avg(gs):
        num = den = 0.0
        for i, (_day, rink) in enumerate(sorted(gs, reverse=True)):
            w = _w(i, TEAM_HALF_LIFE)
            num += w * factors.get(rink, 1.0)
            den += w
        return num / den if den else None
    behind: dict = {}
    for team, per in by.items():
        cur = per.get(newest, [])
        prior = [g for x in sorted(per, reverse=True) if x != newest for g in per[x]]
        a, b = _avg(cur), _avg(prior)
        if a is not None and b is not None:
            w = season_weight(len(cur))
            behind[team] = w * a + (1 - w) * b
        elif a is not None or b is not None:
            behind[team] = a if a is not None else b
    return factors, behind


def attach_sog_rinks(teams: dict, factors: dict | None, behind: dict | None) -> dict:
    """Each team's rink shot count (``rink_sog``) and the read behind its profile (``rink_sog_behind``); in place."""
    for team, t in (teams or {}).items():
        if team in (factors or {}):
            t["rink_sog"] = factors[team]
        if team in (behind or {}):
            t["rink_sog_behind"] = behind[team]
    return teams


def rink_sog_mult(teams: dict, team: str, opponent: str, home) -> float:
    """The shots a goalie faces: tonight's rink's shot count over the rinks behind his team's and the opponent's
    profiles (`attach_sog_rinks`), bounded. 1.0 with the switch off or tonight's venue unknown."""
    if home is None or not rink_sog_on() or not teams:
        return 1.0
    t, o = teams.get(team) or {}, teams.get(opponent) or {}
    rink = t if home in (1, True, "1") else o
    now, bt, bo = rink.get("rink_sog"), t.get("rink_sog_behind"), o.get("rink_sog_behind")
    if now is None and bt is None and bo is None:
        return 1.0
    lo, hi = RINK_SOG_CLAMP
    return round(max(lo, min(hi, float(now or 1.0) / (float(bt or 1.0) * float(bo or 1.0)))), 4)


def skater_projection(p: dict, market: str, league: dict, teams: dict, opponent: str,
                      opp_sv: float | None = None, xp: dict | None = None,
                      opp_skill: float | None = None, pp: dict | None = None,
                      rest: str | None = None, home=None, att_fit: dict | None = None) -> dict | None:
    """{"mean", "disp", "toi", "rate60", "opp", "n", ...} for one skater and
    market. ``opp_sv`` is the opposing probable starter's regressed save%:
    when given, a goal-driven market reads shots allowed × that goalie in
    place of the team's raw goals-against.

    SHOT QUALITY, when the xG model has his shots: ``xp`` is his
    engine.nhl.xg player summary (his finishing regresses toward what his
    shots were worth), and ``opp_skill`` the opposing starter's
    goalie_skill — then a goal-driven market reads the chances that team
    allows (its xG against a game) × how that goalie does against them,
    which replaces both the shots-allowed tilt and the save rate. The
    chances read are 5-on-5; the power play is its own step: ``pp`` is his
    engine.nhl.xg.power_play row, and pp_factor moves only the power-play
    share of his output by the chances the opponent concedes shorthanded.

    ``rest`` (rest_of) is tonight's back-to-back: his number moves by
    rest_factor — measured, docs/NHL_LAB.md.

    ``att_fit`` (engine/nhlattempts.adopted: the box's weekly fit, only once
    it has adopted the read): his shots on goal a minute blend in the read
    off every attempt he took, for shots on goal only."""
    games = [g for g in p["games"] if g.get("toi", 0) > 0]
    if len(games) < 3:
        return None
    stat = _STAT[market]
    grp = "D" if p["position"] == "D" else "F"
    num = den = 0.0
    for i, g in enumerate(games):
        w = _w(i, RATE_HALF_LIFE)
        num += w * g.get(stat, 0.0)
        den += w * g["toi"]
    tn = td = 0.0
    for i, g in enumerate(games[:15]):
        w = _w(i, TOI_HALF_LIFE)
        tn += w * g["toi"]
        td += w
    toi = tn / td
    # The rate's prior: his position's, or for assists and points skaters at his ice time (rate_prior, step AKR).
    prior, prior_minutes = rate_prior(league, grp, stat, market, toi)
    rate60 = (num + prior * prior_minutes / 60.0) / (den + prior_minutes) * 60.0
    att60 = None
    if market == "sog" and att_fit:
        # SHOTS ON GOAL OFF EVERY ATTEMPT (engine/nhlattempts): the box's own fit says how much of it to read.
        from ..nhlattempts import attempts_rate
        att60 = attempts_rate(games, grp, att_fit)
        if att60 is not None:
            w = float(att_fit.get("w") or 0.0)
            rate60 = (1.0 - w) * rate60 + w * att60
    goal_market = market in ("goals", "anytime_goal", "points", "assists")
    if goal_market and opp_skill is not None and (teams.get(opponent) or {}).get("xga_ev") is not None:
        opp = opp_factor(teams, opponent, "xga") * max(1 - GOALIE_CAP, min(1 + GOALIE_CAP, opp_skill))
    elif goal_market and opp_sv is not None:
        opp = opp_factor(teams, opponent, "sog") * goalie_factor(opp_sv, league)
    else:
        opp = opp_factor(teams, opponent, _OPP_KIND[market])
    ppf = pp_factor(pp, market, teams, opponent)
    opp *= ppf
    mean = rate60 * toi / 60.0 * opp
    sh = xsh = None
    if market in ("goals", "anytime_goal"):
        # VOLUME OVER FINISHING: shots per 60 × ice time × a shooting % that
        # is regressed hard toward his position's league rate.
        sog_prior = (league.get(grp) or {}).get("sog", 0.0)
        sn = sd = 0.0
        g_n = s_n = 0.0
        for i, g in enumerate(games):
            w = _w(i, RATE_HALF_LIFE)
            sn += w * g.get("sog", 0.0)
            sd += w * g["toi"]
            g_n += g.get("goals", 0.0)
            s_n += g.get("sog", 0.0)
        sog60 = (sn + sog_prior * PRIOR_MINUTES / 60.0) / (sd + PRIOR_MINUTES) * 60.0
        lsh = (league.get(grp) or {}).get("sh", 0.09)
        xsh = expected_sh(xp, lsh)
        sh = (g_n + (xsh if xsh is not None else lsh) * SH_PRIOR_SHOTS) / (s_n + SH_PRIOR_SHOTS)
        mean = sog60 * toi / 60.0 * sh * opp
        rate60 = sog60 * sh
    rf = rest_factor(market, rest)
    mean *= rf
    # HOME ICE (step AJW): tonight's rink against the home share of his rate's games.
    hf = home_factor(market, home, games)
    mean *= hf
    # HIS TEAM'S SHOOTING LUCK (step AKV): assists and points against his team's finishing over his rate's games.
    tf, t_win, t_long = team_sh_read(market, games, teams, p.get("team"))
    mean *= tf
    # THE RINK'S SCOREKEEPING (step AKW): blocked shots read tonight's rink against the rinks of his rate's games.
    kf, k_now, k_win = rink_read(market, games, teams, p.get("team"), opponent, home)
    mean *= kf
    vals = [g.get(stat, 0.0) for g in games]
    disp = 1.0
    if market in ("sog", "blocks") and len(vals) >= 5:
        m = sum(vals) / len(vals)
        v = sum((x - m) ** 2 for x in vals) / (len(vals) - 1)
        own = (v / m) if m > 0 else SOG_DISPERSION
        k = len(vals) / (len(vals) + 20.0)
        disp = max(1.0, k * own + (1 - k) * SOG_DISPERSION)
    t5 = [g["toi"] for g in games[:5]]
    t10 = [g["toi"] for g in games[5:15]]
    swing = (abs(sum(t5) / len(t5) / (sum(t10) / len(t10)) - 1.0)
             if len(t5) == 5 and len(t10) >= 5 and sum(t10) else 0.0)
    return {"mean": round(mean, 4), "disp": round(disp, 3), "toi": round(toi, 2), "rate60": round(rate60, 3),
            "opp": round(opp, 3), "n": len(games), "recent": vals[:12],
            "sh": round(sh, 4) if sh is not None else None, "toi_swing": round(swing, 3),
            "xsh": round(xsh, 4) if xsh is not None else None,
            "shot_model": "xg" if goal_market and opp_skill is not None
            and (teams.get(opponent) or {}).get("xga_ev") is not None else "shots",
            "pp_unit": (pp or {}).get("unit"), "pp_factor": round(ppf, 3),
            "rest": rest if rf != 1.0 else None, "rest_factor": round(rf, 3),
            "home_factor": round(hf, 3),
            "team_sh_factor": round(tf, 4),
            "team_sh_window": round(t_win, 4) if t_win is not None else None,
            "team_sh_long": round(t_long, 4) if t_long is not None else None,
            "rink_factor": round(kf, 4),
            "rink_tonight": round(k_now, 4) if k_now is not None else None,
            "rink_window": round(k_win, 4) if k_win is not None else None,
            "att_rate60": round(att60, 3) if att60 is not None else None}


def skater_prob(proj: dict, market: str, line: float, side: str) -> float:
    """Our chance of this side, from the projection."""
    if market == "anytime_goal":
        p = 1.0 - math.exp(-proj["mean"])
        return p if str(side).upper() in ("OVER", "YES") else 1.0 - p
    over = p_over(line, proj["mean"], proj["disp"])
    return over if str(side).upper() in ("OVER", "YES") else 1.0 - over


# --- goalies ------------------------------------------------------------------
def probable_starter(players: dict, team: str) -> str | None:
    """The goalie who started most of his team's recent games."""
    starts: dict = {}
    dates: list = []
    for name, p in players.items():
        if p["position"] != "G" or p["team"] != team:
            continue
        for g in p["games"]:
            if g.get("started"):
                dates.append((g["date"], name))
    for _d, name in sorted(dates, reverse=True)[:STARTER_WINDOW]:
        starts[name] = starts.get(name, 0) + 1
    return max(starts, key=starts.get) if starts else None


def backup_goalie(players: dict, team: str, starter: str | None) -> str | None:
    """The goalie who starts when ``starter`` cannot: the most of his
    team's other recent starts (the newest STARTER_WINDOW), else the most
    recent other starter in the three windows before. None when the team
    has started nobody else."""
    team_starts = []
    for n, p in players.items():
        if p["position"] == "G" and p["team"] == team:
            team_starts += [(g["date"], n) for g in p["games"] if g.get("started")]
    team_starts.sort(reverse=True)
    recent = [n for _d, n in team_starts[:STARTER_WINDOW] if n != starter]
    if recent:
        counts: dict = {}
        for n in recent:
            counts[n] = counts.get(n, 0) + 1
        best = max(counts.values())
        return next(n for n in recent if counts[n] == best)   # ties: the more recent
    older = [n for _d, n in team_starts[STARTER_WINDOW:STARTER_WINDOW * 4] if n != starter]
    return older[0] if older else None


def starter_share(players: dict, team: str, name: str) -> float:
    """``name``'s share of his team's last STARTER_WINDOW starts."""
    dates = []
    for n, p in players.items():
        if p["position"] != "G" or p["team"] != team:
            continue
        dates += [(g["date"], n) for g in p["games"] if g.get("started")]
    recent = sorted(dates, reverse=True)[:STARTER_WINDOW]
    return (sum(1 for _d, n in recent if n == name) / len(recent)) if recent else 0.0


def scalpy_grade(prob: float, flags=()) -> str:
    """A+ / A / B / C / Pass by modeled hit probability; any risk flag keeps a
    row out of A+ ("requires stable role ... no major goalie uncertainty")."""
    for bar, label in GRADES:
        if prob >= bar:
            return "A" if (label == "A+" and flags) else label
    return "Pass"


#: THE SAVES MODEL, MEASURED (2026-11-05, docs/NHL_LAB.md): every start of
#: two seasons (5,183) priced walk-forward at a ladder of saves lines, each
#: factor fitted on one season and judged on the other. Two things were
#: wrong in both seasons: the projection ran 5-6% high (0.936 and 0.950 of
#: what happened — a starter does not face every shot his team allows: the
#: nights he is pulled, the empty net), and its spread ran 22% narrow (the
#: misses' squared z averaged 1.55, where an honest spread reads 1.0).
#: Fixed: ladder log loss -0.0107 on 2025-26 with the factors fitted on
#: 2024-25, -0.0214 the other way. A back-to-back moves his shots too (his
#: team on its second night: more against him; the opponent on its second:
#: fewer), at three-quarters of the pooled measurement, as the skaters'.
SAVES_LEVEL = 0.943
SAVES_SD_SCALE = 1.22
B2B_SAVES = 1.036
B2B_SAVES_OPP = 0.974


#: THE SHOTS A GOALIE FACES AT HOME (step AJX, 30 November 2026). His team's shots allowed a game and the opponent's
#: shots taken are both read over home and road games alike, but a side at home faces fewer: on five NHL seasons of
#: box scores (2022-2026), each held out, a team's shots faced read ``1 + lift * (home - 0.5)`` past its recent shots
#: allowed times the opponent's shots taken, with the lift fitted at -0.041 to -0.046 in every fold, and was closer
#: in every season by 0.61% to 1.51% of the squared error. Off without a deploy:
#: ``sudo ./deploy/setenv.sh NHL_HOME_ICE off`` (the skaters' switch, step AJW).
HOME_SHOTS_FACED = -0.044

#: HIS OWN TEAM'S SHOTS ALLOWED, SHRUNK AS THE OPPONENT'S ARE (step AJZ, 30 November 2026). The shots a goalie faces
#: are his team's shots allowed a game times the opponent's shots taken; the opponent's number was always shrunk
#: toward the league by OPP_PRIOR_GAMES (n/(n+20)), his own team's was read raw. On five NHL seasons of box scores,
#: each held out, shrinking his team's the same way read the shots a team faced closer in every season (3.69% of the
#: squared error in 2022, 0.40% in 2023, 0.86% in 2024, 0.50% in 2025, 1.61% this season); 10 and 40 games did too,
#: 80 lost one season. Off without a deploy: ``sudo ./deploy/setenv.sh NHL_OWN_SHOTS_SHRUNK off``.
OWN_SHOTS_ENV = "NHL_OWN_SHOTS_SHRUNK"


def own_shots_shrunk_on() -> bool:
    """His team's shots allowed are shrunk toward the league (step AJZ) unless the switch says off."""
    import os
    return os.environ.get(OWN_SHOTS_ENV, "on").strip().lower() not in ("off", "0", "no", "false")


def own_shots_allowed(teams: dict, team: str) -> float | None:
    """His team's shots allowed a game for the saves read: the profile's number shrunk toward the league's by
    n/(n + OPP_PRIOR_GAMES), as the opponent's shots taken are (`opp_factor`); raw with the switch off."""
    t = teams.get(team) or {}
    own = t.get("sog_against")
    if own is None:
        return None
    avg = _league_avg(teams, "sog_against")
    if not avg or not own_shots_shrunk_on():
        return own
    n = float(t.get("n") or 0)
    return avg + (own - avg) * n / (n + OPP_PRIOR_GAMES)


def goalie_projection(p: dict, league: dict, teams: dict, team: str, opponent: str,
                      rest: str | None = None, home=None) -> dict | None:
    """His saves tonight: shots against × his regressed save rate, scaled
    to what a starter faces (SAVES_LEVEL) with the measured spread
    (SAVES_SD_SCALE). ``rest`` (rest_of) is tonight's back-to-back: "tired"
    is his own team on its second night (more shots against him). ``home``
    (1 at home, 0 on the road) moves the shots he faces (step AJX)."""
    games = [g for g in p["games"] if g.get("shots_against", 0) > 0]
    if len(games) < 3:
        return None
    sv_saves = sum(g.get("saves", 0) for g in games)
    sv_shots = sum(g.get("shots_against", 0) for g in games)
    lsv = league.get("sv", LEAGUE_SV)
    sv = (sv_saves + lsv * PRIOR_SHOTS) / (sv_shots + PRIOR_SHOTS)
    own = own_shots_allowed(teams, team)
    avg = _league_avg(teams, "sog_against") or 30.0
    shots = (own if own is not None else avg) * opp_factor(teams, opponent, "sog_for")
    hf = 1.0 + HOME_SHOTS_FACED * (float(home) - 0.5) if home is not None and home_on() else 1.0
    shots *= hf
    # THE RINK'S SHOT COUNT (step AKZ): tonight's scorer against the scorers behind both teams' shot reads.
    kf = rink_sog_mult(teams, team, opponent, home)
    shots *= kf
    var = shots * SOG_DISPERSION * sv * sv + shots * sv * (1 - sv)
    rf = B2B_SAVES if rest == "tired" else B2B_SAVES_OPP if rest == "opp_tired" else 1.0
    shots_faced = shots * SAVES_LEVEL * rf
    mean = shots_faced * sv
    sd = math.sqrt(var) * SAVES_SD_SCALE * math.sqrt(rf)
    return {"mean": round(mean, 3), "sd": round(sd, 3), "shots": round(shots_faced, 2), "sv": round(sv, 4),
            "n": len(games), "recent": [g.get("saves", 0.0) for g in games[:12]],
            "rest": rest if rf != 1.0 else None, "rest_factor": round(rf, 3), "home_factor": round(hf, 3),
            "rink_sog_factor": kf}


def goalie_prob(proj: dict, line: float, side: str) -> float:
    over = normal_over(line, proj["mean"], proj["sd"])
    return over if str(side).upper() == "OVER" else 1.0 - over


# --- games ------------------------------------------------------------------
def team_lambdas(teams: dict, home: str, away: str, rested: dict | None = None) -> tuple[float, float] | None:
    """Expected regulation goals (home, away). ``rested`` = {team: False}
    marks the second night of a back-to-back: the tired side's goals take
    B2B_FACTOR and its rested opponent's B2B_OPP_FACTOR — an adjustment,
    never a thesis on its own."""
    avg = _league_avg(teams, "gf")
    h, a = teams.get(home), teams.get(away)
    if not avg or not h or not a:
        return None

    ga_avg = _league_avg(teams, "ga") or avg

    def strength(t, key):
        n = t.get("n", 0)
        raw = _blend_xg(teams, t, key, t[key] / (avg if key == "gf" else ga_avg))
        return 1.0 + (raw - 1.0) * n / (n + TEAM_PRIOR_GAMES)
    # Regulation goals: the per-game figures include overtime and shootout
    # goals, about 0.1 a game — taken back out here.
    reg = avg * 0.97
    lh = reg * strength(h, "gf") * strength(a, "ga") * HOME_EDGE
    la = reg * strength(a, "gf") * strength(h, "ga") / HOME_EDGE
    rested = rested or {}
    if rested.get(home) is False and rested.get(away) is not False:
        lh *= B2B_FACTOR
        la *= B2B_OPP_FACTOR
    if rested.get(away) is False and rested.get(home) is not False:
        la *= B2B_FACTOR
        lh *= B2B_OPP_FACTOR
    return lh, la


def game_probs(lh: float, la: float) -> dict:
    """Moneyline, puck line and total-goals distribution from the two means."""
    ph = [poisson_pmf(k, lh) for k in range(MAX_GOALS + 1)]
    pa = [poisson_pmf(k, la) for k in range(MAX_GOALS + 1)]
    home_reg = away_reg = tie = 0.0
    home_by2 = away_by2 = 0.0
    totals: dict = {}
    for i, x in enumerate(ph):
        for j, y in enumerate(pa):
            pr = x * y
            if i > j:
                home_reg += pr
                if i - j >= 2:
                    home_by2 += pr
            elif j > i:
                away_reg += pr
                if j - i >= 2:
                    away_by2 += pr
            else:
                tie += pr
            t = i + j + (1 if i == j else 0)
            totals[t] = totals.get(t, 0.0) + pr
    return {"home_ml": home_reg + tie * OT_HOME, "away_ml": away_reg + tie * (1 - OT_HOME),
            "home_-1.5": home_by2, "away_-1.5": away_by2,
            "home_+1.5": 1.0 - away_by2, "away_+1.5": 1.0 - home_by2,
            "tie": tie, "totals": totals, "lh": lh, "la": la}


def total_over(probs: dict, line: float) -> float:
    over = sum(p for t, p in probs["totals"].items() if t > line)
    push = probs["totals"].get(int(line), 0.0) if float(line).is_integer() else 0.0
    return over / (1.0 - push) if push < 1 else 0.0
