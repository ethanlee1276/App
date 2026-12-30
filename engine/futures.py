"""Season-long futures — division, conference, title, and projected wins.

A futures price is a claim about a whole season, and the honest way to
price one is to play the season out. This module simulates every game that
has not been played yet, many thousands of times, and counts how often each
outcome happens. Nothing here reads a book price: the probability comes
from the schedule and the ratings, which is what "based on what could
genuinely happen" has to mean if it means anything.

**Why futures are worth modelling at all.** They are the market a book
prices earliest and revisits least — a division number posted in March can
sit untouched through a July injury. A model that replays the remaining
schedule every night is comparing against a quote that may be months stale.
That is the edge argument, and it is a real one.

**And why they are the market least likely to hold a sure thing.** The
horizon is months, the variance compounds across a whole season, and the
stake is locked up the entire time. A 68% division favourite loses roughly
one season in three, and it will not feel like variance when it happens.
Nothing in this file will ever return a certainty, and any page built on it
should not imply one.

WHAT IS SIMULATED, AND WHAT IS ASSUMED
--------------------------------------
Each remaining fixture is one Bernoulli draw whose probability comes from
the two teams' net ratings plus home advantage. Then:

* wins accumulate per trial, so projected wins is a distribution, not a
  point;
* division winners are the most wins in each division, ties broken at
  random — a coin flip is the honest model of a tiebreaker we do not
  simulate;
* the playoff field is filled per the league's own shape (division winners
  first where the league seeds that way, then the best remaining records);
* the bracket is re-simulated game by game with the same win probability,
  so a title number is the product of real matchups rather than a
  seeding-strength fudge.

Assumed, and stated because each one is a place the number can be wrong:
ratings are static for the rest of the season (no injuries, no trades, no
regression), every game is independent, and home advantage is one constant
per sport rather than per venue.

PRESEASON IS A PRIOR, NOT A PROJECTION
--------------------------------------
Before a season starts there are no games to rate this year's teams on, so
the ratings come from last season and the simulation is 100% prior. Those
numbers are real arithmetic on stale inputs, and ``prior_weight`` reports
exactly how much of each answer rests on them so a page can say so. By week
three of a season it is mostly this year's evidence; in August it is none
of it.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .divisions import group_of, has_divisions

#: Points of scoring margin worth one home game, per sport. Measured
#: elsewhere in this repo for the game-bet models and reused rather than
#: re-derived, so a futures number and a moneyline cannot disagree about
#: what home advantage is worth.
HOME_EDGE = {"nfl": 1.8, "mlb": 0.20, "nba": 2.4, "wnba": 2.2, "cfb": 2.5, "nhl": 0.20,
             "cbb": 3.0}

#: Margin-to-probability slope. A rating gap of this many points is one
#: logistic unit — i.e. about 73% to win. Per sport because a run and a
#: point are not the same size of thing.
MARGIN_SCALE = {"nfl": 7.0, "mlb": 1.35, "nba": 8.5, "wnba": 8.0, "cfb": 10.0, "nhl": 1.4,
                "cbb": 9.0}

# Hockey (2026-10-03). A goal of margin is a big thing: a club a goal a
# game better than an average one wins about two in three, which a slope of
# 1.4 gives; home ice is worth about 0.2 of a goal (home teams win ~54%).
#: Leagues whose table is POINTS, not wins: two for a win, one for a loss
#: past regulation. About OT_SHARE of NHL games go past sixty minutes.
POINTS_SPORTS = {"nhl"}
OT_SHARE = 0.23


@dataclass(frozen=True)
class LeagueShape:
    """How a league decides who plays for the title."""
    name: str
    #: Playoff berths per conference.
    berths: int = 6
    #: Do division winners take guaranteed seeds? MLB and the NFL yes; the
    #: NBA seeds a conference purely on record and its divisions decide
    #: nothing at all, which is why its p_division is reported as trivia
    #: rather than as a market.
    divisions_seed: bool = True
    #: Seeds that skip the first round.
    byes: int = 0
    #: Games per playoff series. One means single elimination.
    series_len: int = 1
    #: Games in the final. One is a neutral-site game (the Super Bowl);
    #: more is a series, the better regular season holding home advantage.
    final_len: int = 1
    #: Seeds that play in for the last two places, below and around the
    #: berths: the NBA's four (7 v 8 for the seventh seed, 9 v 10, then
    #: 7-8's loser v 9-10's winner for the eighth). Zero: none.
    play_in: int = 0
    #: Does each round re-pair the survivors by seed (the NFL, MLB) or is
    #: the bracket fixed from the first round (the NBA, the NHL)?
    reseed: bool = True


SHAPES = {
    "nfl": LeagueShape("NFL", berths=7, divisions_seed=True, byes=1),
    "mlb": LeagueShape("MLB", berths=6, divisions_seed=True, byes=2,
                       series_len=5, final_len=7),
    # THE LEAGUES' OWN FORMATS (2026-11-17, for the NBA's and the NHL's
    # playoff race pages). Both brackets are fixed from the first round —
    # 1 v 8's winner meets 4 v 5's, never "the lowest seed left" — and the
    # NBA's seventh and eighth seeds come out of the play-in. Played as a
    # reseeded top eight, the race page would have drawn one bracket and
    # priced another.
    "nba": LeagueShape("NBA", berths=8, divisions_seed=False, series_len=7,
                       final_len=7, play_in=4, reseed=False),
    "wnba": LeagueShape("WNBA", berths=4, divisions_seed=False, series_len=5,
                        final_len=7),
    # Eight a conference: the top three of each division, then two wild
    # cards (`_nhl_bracket`), every round best of seven, the bracket fixed.
    "nhl": LeagueShape("NHL", berths=8, divisions_seed=True, series_len=7,
                       final_len=7, reseed=False),
    # The College Football Playoff: twelve of everybody, the top four resting. Only for a season not begun
    # (futures_build.build): once one is, its page is the playoff race's own run, which names the twelve as they are named.
    "cfb": LeagueShape("CFB", berths=12, divisions_seed=False, byes=4),
}



def rounds_left(still: list, rounds: list) -> dict:
    """What the Futures page's two columns hold in a playoff: the last two of ``rounds`` ((heading, key), in order) that
    a team in ``still`` has yet to reach. A round all of them have reached is no news, and its column stands blank."""
    left = [(name, k) for name, k in rounds if any((t.get(k) or 0) < 1.0 for t in still)][-2:]
    left += [(" ", None)] * (2 - len(left))
    return {"labels": {"proj": "Seed", "div": left[0][0], "po": left[1][0]},
            "columns": {"proj": "seed", "div": left[0][1], "po": left[1][1]}}


#: An eight-team conference bracket in playing order, by seed index:
#: 1 v 8 and 4 v 5 feed one semifinal, 2 v 7 and 3 v 6 the other.
BRACKET_8 = (0, 7, 3, 4, 1, 6, 2, 5)

#: Division places that make the NHL playoffs before the wild cards.
NHL_DIVISION_BERTHS = 3


@dataclass
class Fixture:
    home: str
    away: str


@dataclass
class TeamOutlook:
    team: str
    conference: str = ""
    division: str = ""
    wins: int = 0
    losses: int = 0
    played: int = 0
    remaining: int = 0
    rating: float = 0.0
    proj_wins: float = 0.0
    proj_wins_lo: float = 0.0      # 10th percentile of the simulated season
    proj_wins_hi: float = 0.0      # 90th
    p_division: float = 0.0
    p_playoffs: float = 0.0
    p_conference: float = 0.0
    p_title: float = 0.0

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        for k in ("proj_wins", "proj_wins_lo", "proj_wins_hi"):
            d[k] = round(d[k], 1)
        for k in ("p_division", "p_playoffs", "p_conference", "p_title"):
            d[k] = round(d[k], 4)
        d["rating"] = round(d["rating"], 3)
        return d


def win_prob(sport: str, rating_home: float, rating_away: float,
             neutral: bool = False) -> float:
    """P(home wins), from the two net ratings and home advantage.

    A logistic on the margin difference. Clamped away from 0 and 1 because
    a season simulation that treats any game as certain will report a
    certainty at the end of it, and there is no such thing.
    """
    edge = 0.0 if neutral else HOME_EDGE.get(sport, 2.0)
    scale = MARGIN_SCALE.get(sport, 7.0)
    margin = (rating_home - rating_away) + edge
    p = 1.0 / (1.0 + math.exp(-margin / scale))
    return min(0.99, max(0.01, p))


def _seed_field(shape: LeagueShape, table: dict, teams: list[str],
                sport: str, rng) -> list[str]:
    """One conference's playoff field, in seed order.

    Division winners first when the league seeds that way — a 9-win
    division champion outranking a 10-win wildcard is a real feature of the
    NFL and MLB, and a model that sorted purely on record would price it
    away.
    """
    def rec(t):                       # wins, then a coin flip for ties
        return (-table[t], rng.random())

    if sport == "nhl" and has_divisions(sport):
        tb = {t: rng.random() for t in teams}

        def key(t):
            return (-table[t], tb[t])
        order = _nhl_bracket(sport, teams, key)
        return sorted(order, key=key) if order else sorted(teams, key=key)[:shape.berths]
    if shape.divisions_seed and has_divisions(sport):
        by_div: dict[str, list[str]] = {}
        for t in teams:
            by_div.setdefault(group_of(sport, t)[1], []).append(t)
        champs = sorted((sorted(v, key=rec)[0] for v in by_div.values()),
                        key=rec)
        rest = sorted((t for t in teams if t not in set(champs)), key=rec)
        return (champs + rest)[:shape.berths]
    return sorted(teams, key=rec)[:shape.berths]


def _nhl_bracket(sport: str, teams: list[str], key) -> list[str] | None:
    """One NHL conference's first round in playing order — [D1, wild card,
    D2, D3] for each division, the division winner with the better record
    drawing the lower wild card — or None when the conference is not two
    divisions of at least three (a partial table).

    ``key`` orders clubs best first (points, then the trial's tiebreak), so
    every sort in one trial agrees about who is ahead of whom.
    """
    by_div: dict[str, list[str]] = {}
    for t in teams:
        by_div.setdefault(group_of(sport, t)[1], []).append(t)
    if len(by_div) != 2:
        return None
    tops = [sorted(v, key=key)[:NHL_DIVISION_BERTHS] for v in by_div.values()]
    if any(len(v) < NHL_DIVISION_BERTHS for v in tops):
        return None
    taken = {t for v in tops for t in v}
    wild = sorted((t for t in teams if t not in taken), key=key)[:2]
    if len(wild) < 2:
        return None
    first, second = sorted(tops, key=lambda v: key(v[0]))
    return [first[0], wild[1], first[1], first[2],
            second[0], wild[0], second[1], second[2]]


def _play_in(sport: str, top: list[str], ratings: dict, rng) -> list[str]:
    """The NBA's play-in, on a conference's top ten in seed order: 7 hosts
    8 and the winner is the seventh seed; 9 hosts 10; 7-8's loser hosts
    9-10's winner for the eighth. Returns the eight, in seed order."""
    if len(top) < 10:
        return top[:8]
    s7, s8, s9, s10 = top[6:10]

    def game(home, away):
        return home if rng.random() < win_prob(sport, ratings.get(home, 0.0),
                                               ratings.get(away, 0.0)) else away
    seventh = game(s7, s8)
    eighth = game(s8 if seventh == s7 else s7, game(s9, s10))
    return top[:6] + [seventh, eighth]


def _conference_field(sport: str, shape: LeagueShape, table: dict,
                      members: list[str], ratings: dict, rng):
    """(field in seed order, fixed bracket in playing order or None, the
    clubs that played in) for one conference in one trial."""
    if shape.reseed:
        return _seed_field(shape, table, members, sport, rng), None, ()
    tb = {t: rng.random() for t in members}

    def key(t):
        return (-table[t], tb[t])
    if sport == "nhl" and has_divisions(sport):
        order = _nhl_bracket(sport, members, key)
        if order:
            return sorted(order, key=key), order, ()
        return sorted(members, key=key)[:shape.berths], None, ()
    seeded = sorted(members, key=key)
    played_in: tuple = ()
    if shape.play_in:
        extra = shape.play_in // 2
        top = seeded[:shape.berths + extra]
        played_in = tuple(top[shape.berths - extra:])
        field = _play_in(sport, top, ratings, rng)
    else:
        field = seeded[:shape.berths]
    order = [field[i] for i in BRACKET_8] if len(field) == 8 else None
    return field, order, played_in


def _run_fixed(sport: str, shape: LeagueShape, order: list[str],
               ratings: dict, rng, key) -> str:
    """Play a fixed bracket down to one club: neighbours meet, then their
    winners, never re-paired. The better regular season holds home
    advantage in every series (``key``, best first)."""
    alive = list(order)
    while len(alive) > 1:
        nxt = []
        for i in range(0, len(alive) - 1, 2):
            a, b = sorted(alive[i:i + 2], key=key)
            nxt.append(_play_series(sport, a, b, ratings, shape.series_len, rng))
        if len(alive) % 2:
            nxt.append(alive[-1])
        alive = nxt
    return alive[0]


def _play_series(sport: str, a: str, b: str, ratings: dict, best_of: int,
                 rng) -> str:
    """Winner of a series between two teams. ``a`` holds home advantage.

    Home games alternate rather than all sitting with the higher seed,
    which is how every league here actually does it and is worth a real
    couple of points of series probability.
    """
    need = best_of // 2 + 1
    wa = wb = 0
    g = 0
    while wa < need and wb < need:
        home_is_a = g % 2 == 0 if best_of > 1 else True
        ra = ratings.get(a, 0.0)
        rb = ratings.get(b, 0.0)
        p = (win_prob(sport, ra, rb) if home_is_a
             else 1.0 - win_prob(sport, rb, ra))
        if rng.random() < p:
            wa += 1
        else:
            wb += 1
        g += 1
    return a if wa > wb else b


def _run_bracket(sport: str, shape: LeagueShape, field: list[str],
                 ratings: dict, rng) -> str:
    """Play a seeded bracket down to one team. Returns the winner."""
    alive = list(field)
    byes = min(shape.byes, max(0, len(alive) - 1))
    while len(alive) > 1:
        resting, playing = alive[:byes], alive[byes:]
        nxt = []
        # Highest surviving seed meets the lowest, as every one of these
        # leagues reseeds or brackets to.
        while len(playing) > 1:
            hi, lo = playing.pop(0), playing.pop()
            nxt.append(_play_series(sport, hi, lo, ratings,
                                    shape.series_len, rng))
        nxt += playing                       # odd field — one walks through
        alive = resting + sorted(nxt, key=lambda t: field.index(t))
        byes = 0
    return alive[0]


def simulate(sport: str, ratings: dict, records: dict,
             fixtures: list, trials: int = 20000,
             seed: int | None = 7, banked_points: dict | None = None) -> dict:
    """Play the rest of the season ``trials`` times.

    ``ratings``  {team: net rating}
    ``records``  {team: (wins, losses)} already banked this season
    ``fixtures`` remaining games, home/away

    Seeded by default so two runs of the same board agree. A futures page
    whose numbers jitter by a point every refresh reads as noise even when
    the model is stable, and nobody can tell a real move from the sampler.

    WHY 20,000 AND NOT MORE. Measured on a realistic 30-team MLB board with
    780 games left, re-seeding and reading the spread — that spread IS the
    sampler error, since nothing else changes between runs:

        trials     title prob sd (mean / worst team)   seconds/run
         5,000            0.143pp / 0.496pp                0.8
        20,000            0.077pp / 0.359pp                3.8
       100,000            0.037pp / 0.186pp               18.0

    Five times the work halves the noise, exactly as 1/sqrt(N) promises. The
    reason not to spend it is the other column. Nudging each team's rating by
    ±0.03 — LESS uncertainty than our ratings actually carry, about one win
    in a hundred and ten — moves the same probabilities by 0.216pp on
    average and 0.970pp at worst. At a still-modest ±0.08 it is 0.555pp and
    2.399pp.

    So model error is three to seven times the sampler error at 20,000, and
    raising trials sharpens the fourth significant figure of a number whose
    second is uncertain. It would also take a four-sport build from about 15
    seconds to 72. If these numbers ever need revisiting, revisit them when
    the RATINGS get better, not when the CPU does.

    A POINTS LEAGUE (POINTS_SPORTS — hockey): the table that seeds the
    playoffs is points, two for a win and one for the loser of a game that
    went past regulation (OT_SHARE of them). ``banked_points`` {team:
    points so far} carries the overtime losses already banked; wins are
    still counted and reported, and each team also gets projected points
    with their 10th-90th band.
    """
    rng = random.Random(seed)
    played_n = {t: sum(records.get(t, (0, 0))) for t in records}
    fixture_n: dict[str, int] = {}
    for f in fixtures:
        fixture_n[f.home] = fixture_n.get(f.home, 0) + 1
        fixture_n[f.away] = fixture_n.get(f.away, 0) + 1
    # A TEAM WITH NO SEASON IS NOT IN THE SIMULATION.
    #
    # Nothing played and nothing left is not a 0-win team, it is a team we
    # know nothing about — a stale abbreviation, a relocation, a feed that
    # named one side differently. Left in, it entered its division on level
    # terms with everyone else, took the division on the random tiebreak
    # whenever its rivals were also empty, and then won the bracket on its
    # rating. Measured on a partial fixture list: a team with zero games
    # came out FIRST by title probability.
    teams = sorted(t for t in set(records) | set(fixture_n)
                   if played_n.get(t, 0) or fixture_n.get(t, 0))
    if not teams:
        return {"teams": [], "trials": 0, "sport": sport}
    fixtures = [f for f in fixtures if f.home in set(teams) and f.away in set(teams)]
    shape = SHAPES.get(sport) or LeagueShape(sport.upper())

    pts_league = sport in POINTS_SPORTS
    base = {t: records.get(t, (0, 0))[0] for t in teams}
    base_pts = {t: (banked_points or {}).get(t, 2 * base[t]) for t in teams}
    pts_seen: dict[str, list[int]] = {t: [] for t in teams}
    rem = {t: 0 for t in teams}
    for f in fixtures:
        rem[f.home] = rem.get(f.home, 0) + 1
        rem[f.away] = rem.get(f.away, 0) + 1

    # Precompute each fixture's probability once — it does not change
    # between trials, and this loop is the whole cost of the module.
    probs = [(f.home, f.away,
              win_prob(sport, ratings.get(f.home, 0.0), ratings.get(f.away, 0.0)))
             for f in fixtures]

    conf_of = {t: (group_of(sport, t)[0] if has_divisions(sport) else "") for t in teams}
    by_conf: dict[str, list[str]] = {}
    for t in teams:
        by_conf.setdefault(conf_of[t], []).append(t)

    wins_seen: dict[str, list[int]] = {t: [] for t in teams}
    n_div = {t: 0 for t in teams}
    n_po = {t: 0 for t in teams}
    n_conf = {t: 0 for t in teams}
    n_title = {t: 0 for t in teams}
    n_playin = {t: 0 for t in teams}

    for _ in range(trials):
        wins = dict(base)
        pts = dict(base_pts)
        for home, away, p in probs:
            won, lost = (home, away) if rng.random() < p else (away, home)
            wins[won] += 1
            if pts_league:
                pts[won] += 2
                if rng.random() < OT_SHARE:
                    pts[lost] += 1
        for t in teams:
            wins_seen[t].append(wins[t])
            if pts_league:
                pts_seen[t].append(pts[t])
        table = pts if pts_league else wins

        # Division winners — reported for every league that has divisions,
        # even where they no longer gate a playoff seed.
        if has_divisions(sport):
            by_div: dict[str, list[str]] = {}
            for t in teams:
                by_div.setdefault(group_of(sport, t), []).append(t)
            for members in by_div.values():
                best = sorted(members, key=lambda t: (-table[t], rng.random()))[0]
                n_div[best] += 1

        champs = []
        for _conf, members in by_conf.items():
            field, order, played_in = _conference_field(sport, shape, table, members,
                                                        ratings, rng)
            for t in played_in:
                n_playin[t] += 1
            for t in field:
                n_po[t] += 1
            if not field:
                continue
            if order:
                w = _run_fixed(sport, shape, order, ratings, rng, lambda t: -table[t])
            else:
                w = _run_bracket(sport, shape, field, ratings, rng)
            n_conf[w] += 1
            champs.append(w)
        if len(champs) >= 2:
            a, b = champs[0], champs[1]
            if shape.final_len > 1:
                # A series: the better regular season holds home advantage.
                if table[b] > table[a]:
                    a, b = b, a
                n_title[_play_series(sport, a, b, ratings, shape.final_len, rng)] += 1
            else:
                # A single game at a neutral site (the Super Bowl).
                p = win_prob(sport, ratings.get(a, 0.0), ratings.get(b, 0.0),
                             neutral=True)
                n_title[a if rng.random() < p else b] += 1
        elif len(champs) == 1:
            n_title[champs[0]] += 1

    out = []
    extra: dict[str, dict] = {}
    for t in teams:
        w, l = records.get(t, (0, 0))
        seq = sorted(wins_seen[t])
        if pts_league:
            ps = sorted(pts_seen[t])
            extra[t] = {"points": base_pts[t], "proj_points": round(sum(ps) / len(ps), 1),
                        "proj_points_lo": ps[int(0.10 * (len(ps) - 1))],
                        "proj_points_hi": ps[int(0.90 * (len(ps) - 1))]}
        if shape.play_in:
            # Finished seventh to tenth: into the play-in, whatever came of it.
            extra.setdefault(t, {})["p_playin"] = round(n_playin[t] / trials, 4)
        out.append(TeamOutlook(
            team=t,
            conference=conf_of[t],
            division=(group_of(sport, t)[1] if has_divisions(sport) else ""),
            wins=w, losses=l, played=w + l, remaining=rem.get(t, 0),
            rating=ratings.get(t, 0.0),
            proj_wins=sum(seq) / len(seq),
            proj_wins_lo=seq[int(0.10 * (len(seq) - 1))],
            proj_wins_hi=seq[int(0.90 * (len(seq) - 1))],
            p_division=n_div[t] / trials,
            p_playoffs=n_po[t] / trials,
            p_conference=n_conf[t] / trials,
            p_title=n_title[t] / trials,
        ))
    out.sort(key=lambda o: (-o.p_title, -o.p_conference, -o.proj_wins))
    return {
        "sport": sport, "trials": trials,
        "teams": [dict(o.as_dict(), **extra.get(o.team, {})) for o in out],
        "points_league": pts_league,
        "divisions_seed": shape.divisions_seed,
        "berths": shape.berths,
        "play_in": shape.play_in,
        # How much of this rests on games that have not been played. 1.0 in
        # the preseason, falling as the year goes; a page that does not say
        # this is presenting a prior as a projection.
        "prior_weight": round(_prior_weight(records, rem), 3),
    }


@dataclass
class SeasonTotal:
    """A player's projected season total, as a distribution."""
    player: str
    team: str = ""
    market: str = ""
    banked: float = 0.0            # what he already has
    games_played: int = 0
    games_left: int = 0
    per_game: float = 0.0
    availability: float = 1.0      # share of his team's games he actually plays
    mean: float = 0.0
    sd: float = 0.0
    p_over: float = 0.0            # at ``line``, when one is supplied
    line: float | None = None

    def as_dict(self) -> dict:
        d = dict(self.__dict__)
        for k in ("banked", "mean", "sd", "per_game"):
            d[k] = round(d[k], 2)
        d["availability"] = round(d["availability"], 3)
        d["p_over"] = round(d["p_over"], 4)
        return d


def season_total(banked: float, per_game: float, per_game_sd: float,
                 games_left: int, availability: float = 1.0,
                 line: float | None = None) -> SeasonTotal:
    """Where a season total lands, given a rate and the games left to play.

    Each remaining game contributes the player's per-game number when he
    plays and nothing when he does not, so availability enters the variance
    as well as the mean. That second part is the one worth having: a
    35-a-game scorer who misses a quarter of the season is not the same bet
    as one who plays every night at 26, even though the means match.

        E[game]   = a * mu
        Var[game] = a * (sd^2 + mu^2) - (a * mu)^2

    Summed over the remaining games and added to what is already banked.
    Normal by the central limit theorem, which is fair for a season made of
    dozens of games and would not be for one made of three.
    """
    a = min(1.0, max(0.0, availability))
    n = max(0, int(games_left))
    e_g = a * per_game
    var_g = max(0.0, a * (per_game_sd ** 2 + per_game ** 2) - e_g ** 2)
    mean = banked + n * e_g
    sd = math.sqrt(n * var_g)
    st = SeasonTotal(player="", banked=banked, games_left=n,
                     per_game=per_game, availability=a, mean=mean, sd=sd,
                     line=line)
    if line is not None:
        st.p_over = p_over_total(mean, sd, line)
    return st


def p_over_total(mean: float, sd: float, line: float) -> float:
    """P(season total > line) under the normal approximation.

    With no variance left — the season is over — this is a fact rather than
    a forecast, and it answers 1 or 0 instead of dividing by zero.
    """
    if sd <= 1e-9:
        return 1.0 if mean > line else 0.0
    z = (line - mean) / sd
    p = 1.0 - 0.5 * (1.0 + math.erf(z / math.sqrt(2)))
    return min(0.999, max(0.001, p))


def _prior_weight(records: dict, remaining: dict) -> float:
    """Share of the season still unplayed, across the league."""
    played = sum(w + l for w, l in records.values())
    left = sum(remaining.values()) / 2.0            # each fixture has two sides
    total = played + left
    return (left / total) if total else 1.0
