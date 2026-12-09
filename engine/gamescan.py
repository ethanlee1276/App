"""The matchup scan: every NFL game, unit by unit and player by player.

Ethan, 2026-09-24, pasting a Falcons @ Packers breakdown they wanted done
for every game: "ranking the defenses and offenses and looking at where
exactly in the defense and offense is good and bad and what players could
shine and what players could hurt". The breakdown ranked each side's
units, set them against each other, walked the injuries to what they
open, named the player-level mismatches (a receiver's profile against the
corners he will see), mapped the game scripts, and ended on the props
worth putting under the microscope.

This module is the first layer: the UNITS. Eight a side, measured from
the play-by-play (engine/sources/nflunits), ranked 1-32:

    overall   EPA per play          success   success rate
    passing   EPA per dropback      rushing   EPA per designed run
    explosive 20+ yd dropbacks and 10+ yd runs, per play
    pressure  sacks + QB hits per dropback (allowed / generated)
    ypc       rushing yards per carry

HOW A RATING IS MADE — the two things the breakdown's model did and a
raw two-game table cannot:

* OPPONENT-ADJUSTED. An offence that opened against two top-five
  defences is not the 30th offence in football. Each game's number is
  moved by how far the opponent's own season sits from the league
  average on the other side of the ball.
* THIS SEASON LEADS, LAST SEASON STAYS IN. Once a team has
  CURRENT_LEADS_GAMES games its rating is CURRENT_SHARE this season and
  the rest last season, for every unit on both sides of the ball; before
  that last season fills in more, by ``games / (games + PRIOR_GAMES)``.
  The card says the split either way (2026-09-25: the blend used to run
  to midseason unsaid, then for an evening ran this season alone).
* MEASURED SINCE 2026-09-27 (scanblendfit.py): the unit ranks no longer
  use that fixed split. This season's share GROWS with its games —
  ``unit_share``: games / (games + UNIT_PRIOR_GAMES), faster for an
  offence under a new starting QB — because a flat 55% from two games
  on leaned on two noisy weeks harder than they predict. New coaches and
  coordinators are named on the card and move nothing: measured, they
  did not make a season's own weeks tell more.

Standard library only; reads the ``team_units`` table and nothing else.
"""

from __future__ import annotations

#: Games of last season a rating leans on before this season's own.
PRIOR_GAMES = 4.0

#: …UNTIL THIS SEASON HAS THIS MANY GAMES, then this season LEADS at
#: CURRENT_SHARE. Ethan, 2026-09-25, on Jets @ Lions going into week 4:
#: "I know for a fact that the Jets defense is ranked better then the
#: lions defense right now ... Make sure we are using up to date
#: information." PRIOR_GAMES alone made week 4's ranks 57% LAST season
#: and nothing on the card said so; for an evening the fix was this
#: season alone. Then, the same night: "just bc players are not doing
#: good right now doesn't mean they are bad and could have done great
#: last season ... 2026 data should outweigh 2025 data by just a tiny bit
#: but 2025 data should def be used." So: this season leads by a little
#: from two games on, last season stays in, and the card says the split
#: (scanTapeHTML). The scan moves no number (engine/scanfit), so this is
#: about what the page claims, not a price.
CURRENT_LEADS_GAMES = 2
#: This season's share of a rating (and of a player's usage) once it has
#: CURRENT_LEADS_GAMES games; last season gets the rest.
CURRENT_SHARE = 0.55

# ── THE TEAM UNITS' SPLIT, MEASURED (scanblendfit.py, 2026-09-27) ────────
# Ethan, after a day of setting it by hand (75/25 for a changed side,
# then 65/35 for new staff, 60/40 when the head coach calls the plays):
# "Idk if anything should be at 75/25. Write the check and do the check
# then change anything that's hurting." The check replays 2022-2025,
# weeks 3-9: blend the weeks so far with last season at share w, score
# it against the team's REST of the season (opponent-adjusted EPA,
# passing, rushing, success; errors in league-sd units). What it found:
#
#   * the best share GROWS with games: 0.26 after 2-3, 0.41 after 4-5,
#     0.59 after 6-8 for an unchanged side — a flat 55% from game two
#     leaned on two noisy weeks harder than they predict;
#   * a new head coach changed nothing (best 0.42, the same as no change);
#   * a new starting QB did: 0.45 after 2-3 games, 0.54 overall;
#   * nothing earned 75%.
#
# games / (games + k) fits it with one number per group — k = 6 for every
# side, 3.5 for an offence under a new starting QB — and on seasons it was
# not fitted on (fit 2022-23, test 2024-25) it beat the hand split by
# 5-10%. Coordinators have no history to measure; since a new head coach
# moved nothing, neither do they. engine/teamchange still names every
# change for the card.
UNIT_PRIOR_GAMES = 6.0
QB_PRIOR_GAMES = 3.5


def unit_share(games: float, has_prior: bool = True, new_qb: bool = False) -> float:
    """This season's share of a team-unit number after ``games`` of it —
    the measured split above; 1.0 with no last season to blend with."""
    if not has_prior:
        return 1.0
    k = QB_PRIOR_GAMES if new_qb else UNIT_PRIOR_GAMES
    return games / (games + k) if games > 0 else 0.0

#: Each unit: (numerator field(s), denominator field, better when higher
#: — from the OFFENCE's point of view; a defence's sense is the reverse).
UNITS = {
    "overall": (("epa",), "plays", True),
    "passing": (("pass_epa",), "dropbacks", True),
    "rushing": (("rush_epa",), "rushes", True),
    "success": (("success",), "plays", True),
    "explosive": (("pass_expl", "rush_expl"), "plays", True),
    "pressure": (("sacks", "hits"), "dropbacks", False),
    "ypc": (("rush_yds",), "rushes", True),
    # 2026-10-04 (engine/sources/nflunits): conversions per third down, and
    # touchdowns per drive that reached the 20. Shown, not priced with.
    "third_down": (("third_conv",), "third_att", True),
    "redzone": (("rz_tds",), "rz_drives", True),
    # 2026-10-08 (engine/sources/nflpbp.depth_zone): yards a target on
    # short (under 10 air yards), intermediate (10-19) and deep (20+)
    # throws — a defence rated against each zone apart, for the receiver
    # whose targets live in one of them. Shown, not priced with.
    "short": (("short_yds",), "short_tgt", True),
    "mid": (("mid_yds",), "mid_tgt", True),
    "deep": (("deep_yds",), "deep_tgt", True),
}

#: How the page names them.
UNIT_LABELS = {"overall": "Overall", "passing": "Passing", "rushing": "Rushing",
               "success": "Success rate", "explosive": "Explosive plays",
               "pressure": "Pressure", "ypc": "Yards per carry",
               "third_down": "Third downs", "redzone": "Red-zone TDs",
               "short": "Short throws", "mid": "Intermediate throws", "deep": "Deep throws"}

#: The depth zones as a card says them, and the targets a receiver needs
#: before his mix is a fact (two games of a starter's work).
DEPTH_WORDS = {"short": "short throws (under 10 air yards)",
               "mid": "intermediate throws (10–19 air yards)",
               "deep": "deep throws (20+ air yards)"}
DEPTH_MIN_TGTS = 10


def _num(row: dict, fields) -> float:
    return sum(float(row.get(f) or 0.0) for f in fields)


def _season_rates(rows: list[dict]) -> dict:
    """{(team, side): {unit: (num, den)}} summed over the rows given."""
    out: dict = {}
    for r in rows:
        key = (r["team"], r["side"])
        cell = out.setdefault(key, {u: [0.0, 0.0] for u in UNITS})
        for u, (fields, den, _) in UNITS.items():
            cell[u][0] += _num(r, fields)
            cell[u][1] += float(r.get(den) or 0.0)
    return out


def _rate(pair) -> float | None:
    n, d = pair
    return n / d if d else None


def _adjusted(rows: list[dict]) -> tuple[dict, dict]:
    """One season's opponent-adjusted rate per (team, side, unit), and the
    number of games each team played.

    A game's number is moved by how far that opponent's season, on the
    other side of the ball, sits from the league's: a pass offence that
    faced a defence allowing 0.10 EPA per dropback less than average is
    credited 0.10. Weighted by the game's own plays."""
    rates = _season_rates(rows)
    league: dict = {}
    for u in UNITS:
        n = sum(c[u][0] for (_t, s), c in rates.items() if s == "off")
        d = sum(c[u][1] for (_t, s), c in rates.items() if s == "off")
        league[u] = n / d if d else 0.0
    games: dict = {}
    acc: dict = {}
    for r in rows:
        team, side, opp = r["team"], r["side"], r.get("opp") or ""
        if side == "off":
            games[team] = games.get(team, 0) + 1
        other = "def" if side == "off" else "off"
        opp_cell = rates.get((opp, other))
        cell = acc.setdefault((team, side), {u: [0.0, 0.0] for u in UNITS})
        for u, (fields, den, _) in UNITS.items():
            d = float(r.get(den) or 0.0)
            if not d:
                continue
            raw = _num(r, fields) / d
            opp_rate = _rate(opp_cell[u]) if opp_cell else None
            shift = (opp_rate - league[u]) if opp_rate is not None else 0.0
            cell[u][0] += (raw - shift) * d
            cell[u][1] += d
    out = {k: {u: _rate(v) for u, v in c.items()} for k, c in acc.items()}
    return out, games


def season_share(games: float, has_prior: bool = True,
                 leads_at: float = CURRENT_LEADS_GAMES, prior_n: float = PRIOR_GAMES) -> float:
    """This season's share of a blended number after ``games`` of it:
    CURRENT_SHARE from ``leads_at`` games on, ramping up to it before
    that, and 1.0 when there is no last season to blend with. Player
    usage and the college units still use it; the NFL team units use the
    measured ``unit_share``."""
    if not has_prior:
        return 1.0
    if games >= leads_at:
        return CURRENT_SHARE
    return min(CURRENT_SHARE, games / (games + prior_n)) if games > 0 else 0.0


def _stamp_now_ranks(out: dict, now: dict, units, higher_of) -> None:
    """Each unit's rank on THIS SEASON ALONE beside the blended one, as
    ``now_rank``. Ethan, 2026-09-27, on the Jets: "how are we ranking the
    Jets defense almost the worst in the league when they are ranked 7th".
    After two games the blended rank is 25% this season (the measured
    forecast of the rest of it, see UNIT_PRIOR_GAMES), so a defence 10th
    this year and 30th last showed as 28th with nothing on the card saying
    what this season alone says. The blend still ranks; this is shown
    beside it. Stamped only where a team's blend leans on last season.

    ``now`` is ``{team: {side: {unit: value}}}`` for this season;
    ``higher_of(unit)`` is True when a higher value is the better offence."""
    for side in ("off", "def"):
        for u in units:
            good_high = higher_of(u) if side == "off" else not higher_of(u)
            have = [(t, ((now.get(t) or {}).get(side) or {}).get(u)) for t in out]
            have = sorted(((t, v) for t, v in have if v is not None),
                          key=lambda tv: -tv[1] if good_high else tv[1])
            ranks = {t: i + 1 for i, (t, _) in enumerate(have)}
            for t in out:
                cell = (out[t].get(side) or {}).get(u)
                if (isinstance(cell, dict) and ranks.get(t) is not None
                        and out[t].get("games") and (out[t].get("blend") or 1.0) < 1.0):
                    cell["now_rank"] = ranks[t]


def ratings_from_rows(current: list[dict], prior: list[dict] | None = None,
                      changes: dict | None = None) -> dict:
    """{team: {"games", "blend", "off": {unit: {"value", "rank"}}, "def": {...}}}.

    The split is ``unit_share`` (measured). ``changes`` is
    engine/teamchange's ``{team: {"off": [reason], "def": [...], "qb":
    ["off"]}}``: an offence under a new starting QB takes this season
    faster; every change's reasons ride on the team as ``changed`` with
    ``blend_off``/``blend_def``, so the card can name them and show which
    split actually moved.

    ``current`` and ``prior`` are `team_units` rows for this season (the
    weeks before the game) and last season. Ranks run 1 = best: the best
    offence gains the most, the best defence allows the least, and for
    pressure the best offensive line allows the fewest while the best
    pass rush generates the most."""
    cur, games = _adjusted(current or [])
    pri, _ = _adjusted(prior or []) if prior else ({}, {})
    teams = sorted({t for t, _ in cur} | ({t for t, _ in pri} if not cur else set()))
    blended: dict = {}
    for team in teams:
        g = games.get(team, 0)
        has_prior = (team, "off") in pri or (team, "def") in pri
        w = unit_share(g, has_prior)
        blended[team] = {"games": g, "blend": round(w, 2)}
        ch = (changes or {}).get(team) or {}
        why = {s: list(ch[s]) for s in ("off", "def") if ch.get(s)}
        qb = set(ch.get("qb") or [])
        if why and has_prior:
            blended[team]["changed"] = why
        for side in ("off", "def"):
            ws = unit_share(g, has_prior, new_qb=side in qb)
            if why and has_prior:
                blended[team][f"blend_{side}"] = round(ws, 2)
            c, p = cur.get((team, side), {}), pri.get((team, side), {})
            vals = {}
            for u in UNITS:
                a, b = c.get(u), p.get(u)
                vals[u] = (a if b is None else b if a is None else ws * a + (1 - ws) * b)
            blended[team][side] = vals
    for side in ("off", "def"):
        for u, (_, _, higher) in UNITS.items():
            good_high = higher if side == "off" else not higher
            have = [(t, blended[t][side][u]) for t in teams if blended[t][side].get(u) is not None]
            have.sort(key=lambda tv: -tv[1] if good_high else tv[1])
            ranks = {t: i + 1 for i, (t, _) in enumerate(have)}
            for t in teams:
                v = blended[t][side].get(u)
                blended[t][side][u] = {"value": None if v is None else round(v, 4),
                                       "rank": ranks.get(t)}
    _stamp_now_ranks(blended, {t: {side: cur.get((t, side)) or {} for side in ("off", "def")}
                               for t in teams},
                     UNITS, lambda u: UNITS[u][2])
    return blended


#: THE RAW SEASON NUMBERS a bettor's breakdown quotes (Ethan brought four
#: Bengals @ Jaguars breakdowns on 2026-10-04; every one had the same table:
#: points scored and allowed a game, rushing yards and yards a carry
#: allowed, third-down rate, red-zone touchdown rate both ways, run rate).
#: This season only, unadjusted, each with its league rank (1 = best for
#: that side). The tale of the tape ranks the opponent-adjusted blend; this
#: is the plain record beside it.
NUMBER_SPECS = (
    # key, label, value(team_sums, games), higher is better
    ("pts_for", "Points scored a game", lambda c, g: c["pf"] / g if g else None, True),
    ("pts_against", "Points allowed a game", lambda c, g: c["pa"] / g if g else None, False),
    # The play-by-play's sums go over the play-by-play's own games (`d_g`),
    # not the final scores': a Monday night score is filed that night and
    # its plays a night or two later, and 9 games of rushing yards over 10
    # games understated both Monday teams (BAL and LAC, 2026-11-18).
    ("rush_allowed", "Rushing yards allowed a game",
     lambda c, g: c["d_rush_yds"] / c["d_g"] if c["d_g"] else None, False),
    ("ypc_allowed", "Yards a carry allowed", lambda c, g: c["d_rush_yds"] / c["d_rushes"] if c["d_rushes"] else None, False),
    ("third_off", "Third-down conversion rate", lambda c, g: c["o_3c"] / c["o_3a"] if c["o_3a"] else None, True),
    ("third_def", "Third-down rate allowed", lambda c, g: c["d_3c"] / c["d_3a"] if c["d_3a"] else None, False),
    ("rz_off", "Red-zone TD rate", lambda c, g: c["o_rzt"] / c["o_rzd"] if c["o_rzd"] else None, True),
    ("rz_def", "Red-zone TD rate allowed", lambda c, g: c["d_rzt"] / c["d_rzd"] if c["d_rzd"] else None, False),
    ("run_rate", "Run rate (runs per play)", lambda c, g: c["o_rush"] / c["o_plays"] if c["o_plays"] else None, None),
    ("sacks", "Sacks a game", lambda c, g: c["d_sacks"] / c["d_g"] if c["d_g"] else None, True),
    # From team_weeks (engine/sources/nflpbp, 2026-10-20): the tempo, the
    # turnovers and the coaching calls the game report writes out. "1st"
    # is the most plays, the quickest snap, the most passing over
    # expected, the fewest giveaways, the most takeaways, the best margin
    # and the most fourth-and-short goes; the pass rates two scores up and
    # down are a habit, not a ranking.
    ("plays_pg", "Plays a game", lambda c, g: c["w_plays"] / c["w_g"] if c["w_g"] else None, True),
    ("pace", "Seconds a snap with the game in the balance",
     lambda c, g: c["w_pace"][0] / c["w_pace"][1] if c["w_pace"][1] else None, False),
    ("proe", "Pass rate over expected", lambda c, g: c["w_proe"][0] / c["w_proe"][1] if c["w_proe"][1] else None, True),
    ("giveaways", "Giveaways a game", lambda c, g: c["giveaways"] / c["t_n"] if c["t_n"] else None, False),
    ("takeaways", "Takeaways a game", lambda c, g: c["takeaways"] / c["t_n"] if c["t_n"] else None, True),
    ("to_margin", "Turnover margin", lambda c, g: c["takeaways"] - c["giveaways"] if c["t_n"] else None, True),
    ("go4_rate", "Go rate on fourth and 2 or less",
     lambda c, g: c["go4_att"] / c["go4_opps"] if c["go4_opps"] >= MIN_GO4_OPPS else None, True),
    ("lead_pass", "Pass rate up 8 or more",
     lambda c, g: c["lead_pass"] / c["lead_plays"] if c["lead_plays"] >= MIN_SCRIPT_PLAYS else None, None),
    ("trail_pass", "Pass rate down 8 or more",
     lambda c, g: c["trail_pass"] / c["trail_plays"] if c["trail_plays"] >= MIN_SCRIPT_PLAYS else None, None),
)

#: The tendency counts summed off team_weeks (engine/sources/nflpbp.
#: TENDENCY_KEYS), kept raw on each team's numbers as ``counts`` so a
#: sentence can say "6 of 7" and not only "86%".
TENDENCY_SUMS = ("giveaways", "takeaways", "go4_opps", "go4_att", "go4_conv",
                 "two_pt_att", "two_pt_conv", "lead_plays", "lead_pass",
                 "trail_plays", "trail_pass")

#: A pass rate two scores up or down needs this many such plays, and a go
#: rate this many fourth-and-shorts, before either is a number at all.
MIN_SCRIPT_PLAYS = 20
MIN_GO4_OPPS = 3


def season_numbers(conn, season: int, before_week: int | None = None) -> dict:
    """``{team: {"games", key: {"value", "rank", "of"}}}`` for this season's
    weeks before ``before_week``, from team_units and the final scores."""
    cells: dict = {}

    def cell(t):
        return cells.setdefault(t, {"pf": 0.0, "pa": 0.0, "g": 0, "d_g": 0, "d_rush_yds": 0.0, "d_rushes": 0,
                                    "o_3a": 0, "o_3c": 0, "d_3a": 0, "d_3c": 0, "o_rzd": 0, "o_rzt": 0,
                                    "d_rzd": 0, "d_rzt": 0, "o_rush": 0, "o_plays": 0, "d_sacks": 0,
                                    "w_g": 0, "w_plays": 0, "w_pace": [0.0, 0], "w_proe": [0.0, 0],
                                    "t_n": 0, **{k: 0 for k in TENDENCY_SUMS}})
    wk = " AND CAST(period AS INTEGER) < ?" if before_week else ""
    args = (int(season),) + ((int(before_week),) if before_week else ())
    try:
        for r in conn.execute("SELECT home, away, home_score, away_score FROM games WHERE sport='nfl' "
                              "AND season=? AND home_score IS NOT NULL" + wk, args):
            h, a = cell(r["home"]), cell(r["away"])
            h["pf"] += r["home_score"]; h["pa"] += r["away_score"]; h["g"] += 1
            a["pf"] += r["away_score"]; a["pa"] += r["home_score"]; a["g"] += 1
        for r in conn.execute("SELECT * FROM team_units WHERE sport='nfl' AND season=?" + wk, args):
            c, side = cell(r["team"]), r["side"]
            v = lambda k: (r[k] if k in r.keys() and r[k] is not None else 0)    # noqa: E731
            if side == "off":
                c["o_3a"] += v("third_att"); c["o_3c"] += v("third_conv")
                c["o_rzd"] += v("rz_drives"); c["o_rzt"] += v("rz_tds")
                c["o_rush"] += v("rushes"); c["o_plays"] += v("plays")
            else:
                c["d_g"] += 1
                c["d_rush_yds"] += v("rush_yds"); c["d_rushes"] += v("rushes")
                c["d_3a"] += v("third_att"); c["d_3c"] += v("third_conv")
                c["d_rzd"] += v("rz_drives"); c["d_rzt"] += v("rz_tds"); c["d_sacks"] += v("sacks")
    except Exception:                                        # noqa: BLE001
        return {}
    try:
        for r in conn.execute("SELECT * FROM team_weeks WHERE sport='nfl' AND season=?" + wk, args):
            keys = r.keys()
            plays = r["plays"] or 0
            if not plays:
                continue
            c = cell(r["team"])
            c["w_g"] += 1
            c["w_plays"] += plays
            for col, acc in (("pace", c["w_pace"]), ("proe", c["w_proe"])):
                if r[col] is not None:
                    acc[0] += r[col] * plays
                    acc[1] += plays
            # A week written before the tendency columns reads NULL: not
            # counted, rather than counted as a week of none.
            if "giveaways" in keys and r["giveaways"] is not None:
                c["t_n"] += 1
                for k in TENDENCY_SUMS:
                    c[k] += r[k] or 0
    except Exception:                                        # noqa: BLE001
        pass                                                 # an old table: the scoreboard numbers stand alone
    out = {t: {"games": c["g"]} for t, c in cells.items()}
    for t, c in cells.items():
        if c["t_n"]:
            out[t]["counts"] = {"weeks": c["t_n"], **{k: c[k] for k in TENDENCY_SUMS}}
    for key, _label, fn, higher in NUMBER_SPECS:
        vals = {t: fn(c, c["g"]) for t, c in cells.items()}
        have = sorted(((t, v) for t, v in vals.items() if v is not None),
                      key=lambda tv: -tv[1] if higher else tv[1])
        n = len(have)
        # A tie shares its rank (1, 2, 2, 4): two teams at +4 are not
        # 5th and 7th.
        rank, prev = 0, None
        for i, (t, v) in enumerate(have):
            if prev is None or round(v, 6) != prev:
                rank, prev = i + 1, round(v, 6)
            out[t][key] = {"value": round(v, 3), "rank": rank if higher is not None else None, "of": n}
    return out


def unit_ratings(conn, season: int, before_week: int | None = None,
                 sport: str = "nfl", changes: dict | None = None) -> dict:
    """The ratings a game in ``season`` week ``before_week`` is priced
    against: this season's weeks before it, blended with last season's."""
    def rows(yr, upto=None):
        q = ("SELECT * FROM team_units WHERE sport=? AND season=?"
             + (" AND CAST(period AS INTEGER) < ?" if upto else ""))
        args = (sport, yr) + ((upto,) if upto else ())
        return [dict(r) for r in conn.execute(q, args)]
    try:
        cur = rows(int(season), before_week)
        pri = rows(int(season) - 1)
    except Exception:                                        # noqa: BLE001
        return {}
    if not cur and not pri:
        return {}
    return ratings_from_rows(cur, pri, changes)


# ═══ THE SCAN: one game, both offences against both defences ═══════════════
#
# What the breakdown did after the units: the injuries walked to what they
# open, each defence's corners and scheme, each offence's pass protection
# against the other's rush, and a read on every player with a prop —
# "breakout candidate", "tough matchup" — with the reasons, then the props
# worth putting under the microscope. Everything below is built from data
# the build already holds; nothing here moves a projection. A reason a
# read gives is shown to the reader; a reason becomes part of the NUMBER
# only once it has been measured against past games (engine/defensevs and
# engine/teammates are the two that have).

#: A defender needs this many targets before his coverage numbers speak.
MIN_TARGETS = 6
#: A corner allowing a passer rating at or above this is the one to attack.
SOFT_RATING = 105.0
#: A unit-vs-unit gap this many ranks wide is called out as an edge.
EDGE_GAP = 10
#: Injury statuses that take a player off the field for this game.
OUT_STATUSES = {"OUT", "IR", "DOUBTFUL", "PUP", "SUSPENDED", "INACTIVE"}

_POS_GROUP = {"WR": "wr", "TE": "te", "RB": "rb", "FB": "rb", "QB": "qb"}
_OL = ("LT", "LG", "C", "RG", "RT")
_CORNERS = ("LCB", "RCB", "NB")
#: A corner's depth-chart spot in words (step AIH, 27 November 2026). The scan, the game plan, the report and the
#: pages said one corner four ways ("LCB", "LCB corner", "left cornerback", "Left corner"); now one.
CORNER_SPOT_WORDS = {"LCB": "left cornerback", "RCB": "right cornerback", "NB": "nickel back"}
#: The rest of the secondary, for a starter listed out at another spot ("LAC's starting safety ...").
_BACK_WORDS = {"CB": "cornerback", "NCB": "nickel back", "SCB": "slot cornerback", "S": "safety",
               "FS": "free safety", "SS": "strong safety", "DB": "defensive back"}
#: The out statuses a sentence says in words ("is ir" read as a typo).
_STATUS_SAID = {"IR": "on injured reserve", "PUP": "on the PUP list"}


def corner_spot(spot) -> str:
    """"left cornerback" for "LCB", "safety" for "S": a defensive back's depth-chart spot in words; "cornerback"
    for no code, and a code with no word as it is."""
    code = str(spot or "").upper().strip()
    return CORNER_SPOT_WORDS.get(code) or _BACK_WORDS.get(code) or (str(spot).strip() if code else "cornerback")


def status_said(status) -> str:
    """"on injured reserve" for "IR", "out" for "OUT": a status as a sentence says it."""
    s = str(status or "").strip()
    return _STATUS_SAID.get(s.upper(), s.lower())


def rating_num(rating) -> str:
    """A passer rating allowed to the charting's one decimal, the way the report and the pages show it: "126.5",
    and "92" for 92.0."""
    return f"{float(rating):.1f}".rstrip("0").rstrip(".")


def rating_said(rating) -> str:
    """The same with its article: "a 126.5", "an 80.4"."""
    w = rating_num(rating)
    return f"{'an' if w.startswith('8') or w.split('.')[0] in ('11', '18') else 'a'} {w}"


def _key(name: str) -> str:
    from .sources.nflscheme import name_key
    return name_key(name)


def _abbr(name: str) -> str:
    """"Drake London" → "D.London", the play-by-play's own spelling."""
    parts = [p for p in (name or "").replace(".", " ").split()
             if p.lower() not in ("jr", "sr", "ii", "iii", "iv", "v")]
    if len(parts) < 2:
        return name or ""
    return f"{parts[0][0]}.{parts[-1]}"


def _status(injuries, team: str, name: str) -> str:
    k = _key(name)
    for i in injuries or []:
        if getattr(i, "team", "") == team and _key(getattr(i, "player", "")) == k:
            return str(getattr(i, "status", "") or "").upper()
    return ""


#: The per-game usage rates a player's read blends across seasons.
USAGE_RATES = ("targets_pg", "tgt_share", "carries_pg", "carry_share", "rec_pg",
               "rec_yds_pg", "rush_yds_pg", "attempts_pg", "snap_pct")


def blend_usage(now: dict, last: dict | None) -> dict:
    """This season's usage table with last season's blended in, player by
    player (matched by name across teams, so a mover keeps his record):
    CURRENT_SHARE this season once he has CURRENT_LEADS_GAMES games, last
    season filling in more before that. Ethan, 2026-09-25: "just bc
    players are not doing good right now doesn't mean they are bad and
    could have done great last season." Each row keeps ``last_season``
    (his rates then) and ``blend`` (this season's share) for the card."""
    by_name: dict = {}
    for (_team, k), u in (last or {}).items():
        prev = by_name.get(k)
        if prev is None or (u.get("games") or 0) > (prev.get("games") or 0):
            by_name[k] = u
    out: dict = {}
    for (team, k), u in (now or {}).items():
        u = dict(u)
        p = by_name.get(k)
        if p and (p.get("games") or 0) and (u.get("games") or 0):
            w = season_share(u["games"], True)
            for f in USAGE_RATES:
                a, b = u.get(f), p.get(f)
                if a is not None and b is not None:
                    u[f] = round(w * float(a) + (1 - w) * float(b), 3 if "share" in f or f == "snap_pct" else 1)
            u["last_season"] = {f: p.get(f) for f in USAGE_RATES if p.get(f) is not None}
            u["last_season"]["games"] = p.get("games")
            u["blend"] = round(w, 2)
        out[(team, k)] = u
    return out


def usage_table(weekly_rows: list[dict], snap_rows: list[dict] | None = None,
                before_week: int | None = None) -> dict:
    """{(team, name_key): per-game usage this season} from nflverse's
    weekly player stats (and snap counts, when given): targets, target
    share, carries and carry share, catches, yards, snap share."""
    team_carries: dict = {}
    out: dict = {}
    for r in weekly_rows or []:
        if (r.get("season_type") or "REG") != "REG":
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except ValueError:
            continue
        if before_week and wk >= before_week:
            continue
        team = r.get("team") or r.get("recent_team") or ""
        name = r.get("player_display_name") or r.get("player_name") or ""
        if not team or not name:
            continue
        f = lambda k: float(r.get(k) or 0) if r.get(k) not in (None, "", "NA") else 0.0  # noqa: E731
        team_carries[(team, wk)] = team_carries.get((team, wk), 0.0) + f("carries")
        u = out.setdefault((team, _key(name)), {
            "name": name, "position": r.get("position") or "", "games": 0, "weeks": [],
            "targets": 0.0, "tgt_share": 0.0, "carries": 0.0, "receptions": 0.0,
            "rec_yds": 0.0, "rush_yds": 0.0, "snap_pct": None,
            "attempts": 0.0, "last_week": 0, "last_attempts": 0.0})
        u["games"] += 1
        u["weeks"].append(wk)
        u["attempts"] += f("attempts")
        if wk >= u["last_week"]:
            u["last_week"], u["last_attempts"] = wk, f("attempts")
        u["targets"] += f("targets")
        u["tgt_share"] += f("target_share")
        u["carries"] += f("carries")
        u["receptions"] += f("receptions")
        u["rec_yds"] += f("receiving_yards")
        u["rush_yds"] += f("rushing_yards")
    snaps: dict = {}
    for r in snap_rows or []:
        if (r.get("game_type") or "REG") != "REG":
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except ValueError:
            continue
        if before_week and wk >= before_week:
            continue
        s = snaps.setdefault((r.get("team") or "", _key(r.get("player") or "")), [0.0, 0])
        s[0] += float(r.get("offense_pct") or 0)
        s[1] += 1
    for (team, k), u in out.items():
        g = max(1, u["games"])
        carries_team = sum(team_carries.get((team, w), 0.0) for w in u["weeks"])
        u.update(targets_pg=round(u["targets"] / g, 1), tgt_share=round(u["tgt_share"] / g, 3),
                 carries_pg=round(u["carries"] / g, 1),
                 carry_share=round(u["carries"] / carries_team, 3) if carries_team else 0.0,
                 rec_pg=round(u["receptions"] / g, 1), rec_yds_pg=round(u["rec_yds"] / g, 1),
                 rush_yds_pg=round(u["rush_yds"] / g, 1), attempts_pg=round(u["attempts"] / g, 1))
        s = snaps.get((team, k))
        if s and s[1]:
            u["snap_pct"] = round(s[0] / s[1], 2)
        del u["weeks"]
    return out


def _defender_of(defenders: dict, team: str, name: str) -> dict:
    """His coverage numbers: by his name, else — when the depth chart and
    PFR spell him differently — the one defender of his team with his last
    name. NYG's nickel is "Dru Phillips" on the depth chart and "Andru
    Phillips" at PFR, and the scan read him as never targeted (14 November,
    the Commanders–Giants scan)."""
    k = _key(name)
    hit = defenders.get((team, k))
    if hit:
        return hit
    last = k.split(" ")[-1] if k else ""
    if not last:
        return {}
    same = [v for (t, kk), v in defenders.items() if t == team and kk.split(" ")[-1] == last]
    return same[0] if len(same) == 1 else {}


def coverage_room(team: str, chart: list[dict], defenders_now: dict,
                  defenders_last: dict | None = None, injuries=None) -> dict:
    """``team``'s corners as the published depth chart lines them up
    (left, right, nickel), each with his status and what he has allowed
    this season (last season beside it), the starters who will not play
    and who steps in, and the weakest starter left — the one an offence
    goes at."""
    spots = {row["position"]: row.get("players") or [] for row in chart or []}
    corners, missing = [], []
    for spot in _CORNERS:
        names = spots.get(spot) or []
        starter = None
        for depth, name in enumerate(names[:3]):
            st = _status(injuries, team, name)
            if st in OUT_STATUSES:
                if depth == 0:
                    missing.append({"name": name, "spot": spot, "status": st})
                continue
            starter = (name, st, depth)
            break
        if not starter:
            continue
        name, st, depth = starter
        k = _key(name)
        now = _defender_of(defenders_now, team, name)
        last = next((v for (_t, kk), v in (defenders_last or {}).items() if kk == k), {})
        corners.append({"name": name, "spot": spot, "status": st,
                        "next_man_up": depth > 0,
                        "targets": int(now.get("targets") or 0),
                        "cmp": int(now.get("cmp") or 0), "yds": int(now.get("yds") or 0),
                        "games": int(now.get("games") or 0),
                        "yds_per_tgt": now.get("yds_per_tgt"), "rating": now.get("rating"),
                        "td": int(now.get("td") or 0),
                        "last": ({"targets": int(last.get("targets") or 0),
                                  "yds_per_tgt": last.get("yds_per_tgt"),
                                  "rating": last.get("rating")} if last else None)})
    rated = [c for c in corners if c["targets"] >= MIN_TARGETS and c["rating"] is not None]
    weakest = max(rated, key=lambda c: c["rating"]) if rated else None
    return {"corners": corners, "missing": missing,
            "weakest": weakest["name"] if weakest and weakest["rating"] >= SOFT_RATING else None}


def _reserved(reserve: dict | None, team: str, name: str) -> str:
    """"on injured reserve" when the roster has him on a reserve list."""
    if not reserve:
        return ""
    from .sources.oddsapi import normalize_name
    return reserve.get((team, normalize_name(name or ""))) or ""


def _pass_rush(team: str, defenders_now: dict, injuries=None, n: int = 3,
               reserve: dict | None = None) -> list[dict]:
    """The defence's leading pass rushers this season, by pressures — the
    men who will play: one on a reserve list is left off and the next man
    named (engine/sources/nflverse.reserve_index)."""
    got = [dict(v, team=team) for (t, _k), v in defenders_now.items() if t == team and v.get("pressures")
           and not _reserved(reserve, team, v.get("name"))]
    got.sort(key=lambda v: -v["pressures"])
    return [{"name": v["name"], "pressures": int(v["pressures"]), "sacks": v["sacks"],
             "status": _status(injuries, team, v["name"])} for v in got[:n]]


#: A reserve-list player the report names: this share of the targets or
#: carries before he went down, or this many pressures or targets in coverage.
RESERVE_TGT, RESERVE_CAR, RESERVE_PRESSURES, RESERVE_COVER = 0.12, 0.25, 8, 20


def reserve_rows(team: str, reserve: dict | None, usage: dict, defenders_now: dict) -> list[dict]:
    """The men of ``team`` on a reserve list who mattered this season: a
    receiver's share of the targets, a back's of the carries, a defender's
    pressures or the targets he covered — most first. Ethan's reports open
    the personnel section on them ("Terry McLaurin, WR, IR — removes the
    WR1"); the weekly injury report never lists them."""
    if not reserve:
        return []
    from .sources.oddsapi import normalize_name
    out = []
    for (t, k), u in (usage or {}).items():
        if t != team:
            continue
        why = reserve.get((team, normalize_name(u.get("name") or "")))
        if not why:
            continue
        tgt, car = float(u.get("tgt_share") or 0), float(u.get("carry_share") or 0)
        if tgt >= RESERVE_TGT or car >= RESERVE_CAR:
            what = (f"{tgt:.0%} of the targets" if tgt >= RESERVE_TGT else f"{car:.0%} of the carries")
            out.append({"player": u.get("name"), "position": u.get("position") or "", "status": why,
                        "what": what, "weight": max(tgt, car)})
    for (t, _k), v in (defenders_now or {}).items():
        if t != team:
            continue
        why = reserve.get((team, normalize_name(v.get("name") or "")))
        if not why:
            continue
        pr, tg = int(v.get("pressures") or 0), int(v.get("targets") or 0)
        if pr >= RESERVE_PRESSURES:
            out.append({"player": v.get("name"), "position": v.get("pos") or "", "status": why,
                        "what": f"{pr} pressures and {v.get('sacks') or 0} sacks", "weight": pr / 40.0})
        elif tg >= RESERVE_COVER:
            out.append({"player": v.get("name"), "position": v.get("pos") or "", "status": why,
                        "what": f"{tg} targets in coverage", "weight": tg / 80.0})
    seen, rows = set(), []
    for r in sorted(out, key=lambda r: -r["weight"]):
        if r["player"] in seen:
            continue
        seen.add(r["player"])
        rows.append({k: r[k] for k in ("player", "position", "status", "what")})
    return rows[:6]


#: The offensive line as the injury report spells its positions.
_OL_REPORT = {"T", "G", "C", "OT", "OG", "OL", "LT", "LG", "RG", "RT"}


def _line_out(team: str, chart: list[dict], injuries=None, recent: dict | None = None) -> list[str]:
    spots = {row["position"]: row.get("players") or [] for row in chart or []}
    out = []
    for pos in _OL:
        names = spots.get(pos) or []
        if names and _status(injuries, team, names[0]) in OUT_STATUSES:
            out.append(f"{names[0]} ({pos})")
    # …AND A STARTER THE CHART HAS ALREADY REPLACED (recent_starters).
    named = {_key(x.rsplit(" (", 1)[0]) for x in out}
    mine = (recent or {}).get(team) or set()
    for i in injuries or []:
        who, pos = getattr(i, "player", "") or "", str(getattr(i, "position", "") or "").upper()
        if (getattr(i, "team", "") == team and who and pos in _OL_REPORT and _key(who) in mine
                and _key(who) not in named
                and str(getattr(i, "status", "") or "").upper() in OUT_STATUSES):
            out.append(f"{who} ({pos})")
            named.add(_key(who))
    return out


#: A player at or above this share of his side's snaps, in at least half
#: the games he played among his team's last STARTER_GAMES, is a starter
#: whatever the depth chart now says.
STARTER_SNAPS = 0.5
STARTER_GAMES = 3


def recent_starters(snap_rows, before_week: int | None = None, games: int = STARTER_GAMES,
                    share: float = STARTER_SNAPS) -> dict:
    """{team: {name key}}: who has been starting, by nflverse's snap counts
    — at least ``share`` of his offense's or defense's snaps in at least
    half of the games he played among his team's last ``games`` before
    ``before_week``.

    THE DEPTH CHART DROPS A MAN THE DAY HE IS HURT, which is when his
    absence is the news, and a lineman has no targets or carries to be
    counted by instead. Ethan's Patriots–Bears research, 2026-10-22: two
    starting interior linemen out (Alijah Vera-Tucker, every snap through
    week 5; Ben Brown) and Romeo Doubs on reserve (64% and 83% of the snaps
    in weeks 4 and 5, 3% in week 6, the game he was hurt in — so "half his
    games", not his average). A depth player who never played half the
    snaps (the Patriots' Channing Canada and Karon Prunty, 5% at most) is
    not one."""
    weeks: dict = {}
    per: dict = {}
    for r in snap_rows or []:
        if (r.get("game_type") or "REG") != "REG":
            continue
        try:
            wk = int(float(r.get("week") or 0))
        except ValueError:
            continue
        team, who = r.get("team") or "", r.get("player") or ""
        if (before_week and wk >= before_week) or not team or not who:
            continue
        weeks.setdefault(team, set()).add(wk)

        def pct(k):
            try:
                return float(r.get(k) or 0)
            except ValueError:
                return 0.0
        per.setdefault((team, _key(who)), {})[wk] = max(pct("offense_pct"), pct("defense_pct"))
    out: dict = {}
    for (team, k), by_week in per.items():
        last = set(sorted(weeks.get(team) or ())[-games:])
        mine = [v for w, v in by_week.items() if w in last]
        if k and mine and 2 * sum(1 for v in mine if v >= share) >= len(mine):
            out.setdefault(team, set()).add(k)
    return out


def _rank(r: dict, side: str, unit: str):
    return ((r or {}).get(side) or {}).get(unit, {}).get("rank")


def _now_rank(r: dict, side: str, unit: str):
    """The unit's rank on this season alone (_stamp_now_ranks), stamped
    where its blend still leans on last season; None where it does not."""
    return ((r or {}).get(side) or {}).get(unit, {}).get("now_rank")


#: How far apart (in places, at least) a unit's blended rank and its rank on
#: this season alone sit before a sentence gives both: a quarter of the
#: league. Ethan, 12 November 2026, the Commanders at the Giants: the report
#: said "the Giants' run defense (30th)", the blend still leaning on last
#: season in November, while the Giants rank 13th on this season alone and
#: the cards under it read this season's yards. The blend still decides
#: every edge, as measured; the words say both, as the tale of the tape does.
NOW_APART = 8


#: Which cards a unit edge speaks for: the run game's backs; the passing
#: game's quarterback and receivers.
EDGE_GROUP = {"rushing": frozenset({"RB", "FB"}), "passing": frozenset({"QB", "WR", "TE"})}
#: The card verdicts that lean each way (_label).
READ_UP, READ_DOWN = frozenset({"good", "breakout"}), frozenset({"tough", "avoid"})


def edge_reads(edge: dict, reads) -> list:
    """The cards a run or pass edge speaks for: the edge's offence, the
    unit's positions. [] for any other unit."""
    group = EDGE_GROUP.get((edge or {}).get("unit"))
    if not group:
        return []
    return [x for x in reads or [] if isinstance(x, dict) and x.get("team") == edge.get("off")
            and str(x.get("pos") or "").upper() in group]


def crossing_reads(edge: dict, reads) -> list:
    """The cards on the edge's offence that read against it: a back read
    tough or avoid under a run edge for his side, a quarterback or receiver
    read good under a pass edge against it. Ethan's Commanders-Giants
    screenshots, 12 November 2026: "room to run for the Commanders" over
    "Rachaad White ... UNFAVORABLE". engine/gamereport says why under the
    edge; engine/boardtruth counts any it did not (CROSSED)."""
    against = READ_DOWN if ((edge or {}).get("gap") or 0) > 0 else READ_UP
    return [x for x in edge_reads(edge, reads) if x.get("read") in against]


def now_said(rank, now, n_teams: int = 32):
    """This season's rank where it sits at least a quarter of the league
    (NOW_APART at the least) from the blended ``rank``; None otherwise."""
    try:
        r, x = int(rank), int(now)
    except (TypeError, ValueError):
        return None
    return x if abs(x - r) >= max(NOW_APART, round((n_teams or 32) * 0.25)) else None


def unit_edges(off_team: str, def_team: str, ratings: dict, teams: int = 32) -> list[dict]:
    """The unit-against-unit gaps for one offence against one defence,
    widest first. Rank 1 is best on both sides, so an offence ranked 5th
    against a defence ranked 28th is a 23-rank edge to the offence."""
    o, d = ratings.get(off_team) or {}, ratings.get(def_team) or {}
    pairs = (("passing", "passing", "passing game"), ("rushing", "rushing", "running game"),
             ("explosive", "explosive", "explosive plays"), ("overall", "overall", "overall"))
    out = []
    for ou, du, label in pairs:
        orank, drank = _rank(o, "off", ou), _rank(d, "def", du)
        if orank is None or drank is None:
            continue
        gap = drank - orank          # > 0: the offence is the better unit
        out.append({"unit": ou, "label": label, "off": off_team, "def": def_team,
                    "off_rank": orank, "def_rank": drank, "gap": gap,
                    "off_now": _now_rank(o, "off", ou), "def_now": _now_rank(d, "def", du)})
    for unit, label in (("pressure", "pass protection vs pass rush"),
                        ("havoc", "ball security vs havoc"),
                        ("line", "run blocking vs the front")):
        a, b = _rank(o, "off", unit), _rank(d, "def", unit)
        if a is not None and b is not None:
            out.append({"unit": unit, "label": label, "off": off_team, "def": def_team,
                        "off_rank": a, "def_rank": b, "gap": b - a,
                        "off_now": _now_rank(o, "off", unit), "def_now": _now_rank(d, "def", unit)})
    out.sort(key=lambda e: -abs(e["gap"]))
    return out


def _weak(rank, n: int = 32) -> bool:
    """In the bottom third of the league: 21st or worse of 32."""
    return bool(rank) and rank >= round(n * 0.65)


def _strong(rank, n: int = 32) -> bool:
    """In the top quarter: 8th or better of 32."""
    return bool(rank) and rank <= max(1, round(n * 0.25))


def _ord(n) -> str:
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


#: The reads, in order. A score is a count of the reasons for and against.
READS = (("breakout", "Breakout candidate"), ("good", "Good matchup"), ("neutral", "Neutral"),
         ("tough", "Tough matchup"), ("avoid", "Avoid"))
#: A lean the defence had no vote in (step ACW): the weather, the points the lines expect, a teammate out.
SPOT_LABELS = {"good": "Good spot", "tough": "Tough spot", "avoid": "Avoid"}


def _label(score: int, volume: bool, lead: bool = False) -> tuple[str, str]:
    """The matchup's verdict from its count: one reason either way leans
    it, two make it strong (a breakout needs the volume to use it).

    THE COUNT IS THE MATCHUP'S ONLY (2026-11-12). Ethan, the Commanders at
    the Giants: the short version said the Giants' run defense ranks 30th,
    "so there is room to run", and the card under it read "Rachaad White
    vs NYG's run defense — UNFAVORABLE", in a game forecast 74% rain. The
    one reason against him was his own share, "only 28% of the carries so
    far", which the card hides because its role line already says it. His
    share is what he is, and the books' line is set on it; it is not the
    defence he faces. It is said (``role``) and it decides a breakout (the
    volume to use a good matchup), but it no longer counts here, so the
    scale stands even: one counted reason leans a read, two make it strong,
    where a starter's share used to stand in for one of them."""
    # ONE RULE FOR EVERY LEAGUE (engine/readlogic, 2026-11-14): a featured
    # player — the volume to use a good spot is the same volume that keeps
    # him on the field in a bad one — is never "avoid".
    from .readlogic import ladder
    key = ladder(score, featured=volume, breakout_ok=volume, good_at=1, breakout_at=2)
    # A lead back (LEAD_CARRY_SHARE) is never "avoid" either.
    if key == "avoid" and lead:
        key = "tough"
    return key, dict(READS)[key]


#: THE LEAD BACK IS NEVER "AVOID" (2026-11-14). Ethan's picks audit (QC)
#: listed Jeremiyah Love, 51% of Arizona's carries, and Purdue's Fame Ijeboi,
#: 43%, as "Avoid". readlogic's rule — a featured player is never "avoid" —
#: reached a back only as a 55% workhorse, while a receiver is featured at 18%
#: of the targets. A back with this share is the lead back: he can read tough,
#: and one reason against him still leans him there (he is not a workhorse),
#: but never avoid. The bar is the share the audit and the touchdown readings
#: already call featured (pickaudit.KEY_CARRY_SHARE, tdscenarios' CARRY_SHARE).
LEAD_CARRY_SHARE = 0.40


#: A QUARTERBACK WHO RUNS (Ethan, 2026-11-12: "we should have QB rushing
#: yards in the matchup report as well"): this many carries or rushing yards
#: a game, and his legs are said on his read and his card.
QB_RUNS_CARRIES, QB_RUNS_YDS = 3.0, 15.0


#: HOW BIG A MEASURED WEATHER STEP HAS TO BE TO COUNT (2026-11-12, the same
#: game). The board's numbers take the measured weather steps
#: (engine/weather: in rain teams run more and a back's carries go up, and
#: receivers' and quarterbacks' yards come down), and the read counted none
#: of them, so a back's card could read against him on a night his carries
#: were priced up. A step this big on his headline market is one reason,
#: either way: the size of a defence-versus-position step at the edge of
#: the league's top or bottom quarter.
WEATHER_STEP = 0.03

#: Each group's headline weather market, and the markets a lean that rests
#: on the weather alone may point at: what engine/weather moves for him.
#: A back's rushing YARDS are not among them, nor his touchdowns: rain adds
#: carries, and per carry he gained less in rain in most seasons
#: (docs/WEATHER_AND_QB_2026-11-06.md), so the extra carries do not
#: reliably add yards.
WEATHER_MARKET = {"rb": "rush_att", "wr": "rec_yds", "te": "rec_yds", "qb": "pass_yds"}
WEATHER_LEAN = {"rb": ("rush_att",), "wr": ("rec_yds", "receptions", "anytime_td"),
                "te": ("rec_yds", "receptions", "anytime_td"), "qb": ("pass_yds", "pass_td")}


def _weather_of(w):
    """A models.Weather from what a board carries: the slate's own object,
    or the dict a built board's game holds. None when there is none."""
    if w is None:
        return None
    if isinstance(w, dict):
        from .models import Weather
        try:
            return Weather(**{k: w[k] for k in ("dome", "temp_f", "wind_mph", "wind_dir",
                                                 "precip_chance", "rain", "snow", "measured",
                                                 "forecast") if k in w and w[k] is not None})
        except TypeError:
            return None
    return w if hasattr(w, "dome") else None


def weather_line(group: str, pos: str, weather) -> tuple[int, str]:
    """(+1 / −1 / 0, sentence): the measured weather step on his headline
    market (engine/weather.evaluate_weather — the numbers the board priced
    him with), when it is WEATHER_STEP or more either way."""
    w = _weather_of(weather)
    market = WEATHER_MARKET.get(group)
    if w is None or not market or getattr(w, "dome", False) or not getattr(w, "measured", False):
        return 0, ""
    from dataclasses import replace
    from .weather import evaluate_weather, precip
    position = (pos or "").upper() or {"rb": "RB", "wr": "WR", "te": "TE", "qb": "QB"}[group]
    try:
        m = float(evaluate_weather(w, position).multipliers.get(market, 1.0))
        calm = float(evaluate_weather(replace(w, wind_mph=0.0), position).multipliers.get(market, 1.0))
    except Exception:                                        # noqa: BLE001
        return 0, ""
    if abs(m - 1.0) < WEATHER_STEP:
        return 0, ""
    kind, p = precip(w)
    sky = [f"{kind} is {p:.0%} likely at kickoff"] if kind else []
    if m < calm - 0.005:
        sky.append(f"the wind is forecast at {float(w.wind_mph or 0):.0f} mph")
    said = (" and ".join(sky) or "the forecast").capitalize()
    # Said of the position, not "his": a reason two of one offence's players
    # share is said once for the group (engine/gamereport._shared).
    words = {"rb": "a back's carries", "wr": "a receiver's yards", "te": "a receiver's yards",
             "qb": "a quarterback's passing yards"}[group]
    if m > 1.0:
        if group == "rb" and kind == "rain":
            return 1, (f"{said}: teams run more in rain and a back keeps the same share, about "
                       f"{round((m - 1) * 100):.0f}% more carries (measured, 2016-2025)")
        return 1, f"{said}: about {round((m - 1) * 100):.0f}% more on {words} (measured, 2016-2025)"
    return -1, f"{said}: about {round((1 - m) * 100):.0f}% off {words} (measured, 2016-2025)"


#: Implied points (from the posted spread and total) that make a
#: scoring spot, and a thin one. The league's average is about 22.5.
POINTS_HIGH, POINTS_LOW = 26.5, 18.5

#: Position words for the defence-vs-position lines.
_POS_WORDS = {"wr": "wide receivers", "te": "tight ends", "rb": "running backs", "qb": "quarterbacks"}


def _allowed_line(allowed: dict | None, stat: str, opp: str, n_default: int = 32):
    """(+1 soft / −1 stingy / 0, sentence) for what ``opp`` gives up in
    one engine/defensevs stat — rank 1 gives up the most."""
    r = (allowed or {}).get(stat) or {}
    rank, n = r.get("rank"), r.get("of") or n_default
    if not rank:
        return 0, ""
    words = D_STAT_WORDS.get(stat, stat)
    verb = "forces" if stat in _FORCED else "gives up"
    pg = r.get("pg")
    per = f" ({pg:.1f} a game)" if isinstance(pg, (int, float)) and pg < 10 else (
        f" ({pg:.0f} a game)" if isinstance(pg, (int, float)) else "")
    q = max(1, round(n * 0.25))
    if rank <= q:
        return 1, f"{opp} {verb} the {_ord(rank)}-most {words}{per}"
    if rank > n - q:
        return -1, f"{opp} {verb} the {_ord(n - rank + 1)}-fewest {words}{per}"
    return 0, ""


#: WHAT A DEFENSE GIVES UP TO HIS OWN POSITION, ALL OF IT (step AHO, 25 November 2026). Ethan, the Packers at the
#: Rams, a fade on Tucker Kraft that read "LA gives up the second-fewest passing yards (198 a game)": "you're not
#: going into specifics about how many passing yards they give up to tight ends, and for receivers you're not going
#: into specifics on how many passing yards they give up to receivers, and same for touchdown props ... how a real
#: sports bettor would use it". Every football read says, after his share, what the defence gives up a game to his
#: position in each stat his bets are on, at any rank: yards, catches, touchdowns (a back's carries too; a passer's
#: yards, completions, attempts, touchdowns and the interceptions it forces). (stat, words).
#:
#: SHOWN, AND COUNTED ONLY WHERE MEASURED. Re-measured that day (`python3 positionfit.py`) on 2022-2025: every
#: receiver and tight end game from week 4 with three games before it and 15+ yards a game, 7,321 games; what he
#: gained against his own average, by the defence's rank in the games before. The defence's passing yards overall,
#: top quarter against bottom quarter, split them 103% / 93% of their usual yards (every season); the position's own
#: number 103% / 94%; counting the position's softest or stingiest third too, as one vote with it, 102% / 94%
#: (weaker in 2024, and wrong-way for receivers that year). Touchdowns allowed to receivers or tight ends split
#: nothing. So the vote stays the overall number (defensevs.MODEL_STAT), and the position's numbers are said in
#: full beside it, never as a reason.
POSITION_STATS = {
    "wr": (("wr_rec_yds", "receiving yards"), ("wr_rec", "catches"), ("wr_td", "touchdowns")),
    "te": (("te_rec_yds", "receiving yards"), ("te_rec", "catches"), ("te_td", "touchdowns")),
    "rb": (("rb_rush_yds", "rushing yards"), ("rb_rush_att", "carries"), ("rb_rec", "catches"),
           ("rb_rec_yds", "receiving yards"), ("rb_td", "touchdowns")),
    # A passer's: his yards, completions and attempts (each a market the board prices), touchdowns and the
    # interceptions the defence forces. His legs have their own line (_ground_line).
    "qb": (("qb_pass_yds", "passing yards"), ("qb_pass_cmp", "completions"), ("qb_pass_att", "pass attempts"),
           ("qb_pass_td", "passing touchdowns"), ("qb_pass_int", "interceptions")),
}
POSITION_PLURAL = {"wr": "wide receivers", "te": "tight ends", "rb": "running backs", "qb": "quarterbacks"}


def _place(rank: int, n: int) -> str:
    """"the most", "the 9th-most", "the 2nd-fewest", "the fewest": a rank of ``n`` (1 gives up the most)."""
    if rank <= (n + 1) / 2:
        return "the most" if rank == 1 else f"the {_ord(rank)}-most"
    low = n - rank + 1
    return "the fewest" if low == 1 else f"the {_ord(low)}-fewest"


def _td_sentence(allowed: dict | None, stat: str, opp: str, plural: str, n_default: int = 32) -> str:
    """"LA gives up the 2nd-fewest touchdowns to tight ends (0.1 a game)": any rank, "" without a rating."""
    r = (allowed or {}).get(stat) or {}
    rank, pg = r.get("rank"), r.get("pg")
    if not rank or not isinstance(pg, (int, float)):
        return ""
    return f"{opp} gives up {_place(int(rank), int(r.get('of') or n_default))} touchdowns to {plural} ({pg:.1f} a game)"


def position_line(group: str, allowed: dict | None, opp: str, n_default: int = 32, skip=()) -> str:
    """"Against tight ends, LA allows 45 receiving yards (the 12th-fewest), 4.3 catches (the 9th-fewest) and 0.1
    touchdowns (the 2nd-fewest) a game — of 32 defenses, over 11 games": what ``opp`` gives up a game to ``group``
    in each of POSITION_STATS, at any rank. A stat in ``skip`` (said already as a counted reason) is left out and
    the line says "also"; "" when the defence has no rating for any of them."""
    stats = [x for x in POSITION_STATS.get(group, ()) if x[0] not in set(skip or ())]
    allows, forces, games, n = [], [], None, n_default
    for stat, words in stats:
        r = (allowed or {}).get(stat) or {}
        rank, pg = r.get("rank"), r.get("pg")
        if not rank or not isinstance(pg, (int, float)):
            continue
        n = int(r.get("of") or n_default)
        games = games or r.get("games")
        num = f"{pg:.1f}" if pg < 10 else f"{pg:.0f}"
        if group == "rb" and stat == "rb_rush_att":
            # The carries beside the yards: what a back gains a carry against this defence.
            yds = ((allowed or {}).get("rb_rush_yds") or {}).get("pg")
            ypc = f"{yds / pg:.1f} yards a carry; " if isinstance(yds, (int, float)) and pg > 0 else ""
            if allows and allows[-1][0] == "rb_rush_yds":
                allows[-1] = ("rb_rush_yds", f"{allows[-1][1]} on {num} carries ({ypc}{_place(int(rank), n)} in "
                                             f"carries)")
            else:
                allows.append((stat, f"{num} carries ({ypc}{_place(int(rank), n)})"))
            continue
        if group == "rb" and stat == "rb_rec_yds" and allows and allows[-1][0] == "rb_rec":
            allows[-1] = ("rb_rec", allows[-1][1].replace(" catches (", f" catches for {num} yards (", 1)
                          .replace(")", f"; {_place(int(rank), n)} in yards)", 1))
            continue
        (forces if stat in _FORCED else allows).append((stat, f"{num} {words} ({_place(int(rank), n)})"))
    if not allows and not forces:
        return ""

    def join(xs):
        xs = [t for _s, t in xs]
        return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}"
    also = "also " if skip and any(st in set(skip) for st, _w in POSITION_STATS.get(group, ())) else ""
    said = []
    if allows:
        said.append(f"{also}allows {join(allows)}")
    if forces:
        said.append(f"forces {join(forces)}")
    over = f", over {games} games" if games else ""
    # "allows A, B and C, and forces D": the comma keeps the two "and"s apart.
    both = ", and " if len(allows) > 1 and forces else " and "
    return f"Against {POSITION_PLURAL.get(group, group)}, {opp} {both.join(said)} a game — of {n} defenses{over}"


#: The words for engine/defensevs.STATS, as a sentence says them.
D_STAT_WORDS = {"qb_pass_yds": "passing yards", "qb_pass_td": "passing touchdowns",
                "qb_pass_att": "pass attempts", "qb_pass_cmp": "completions",
                "qb_pass_int": "interceptions", "rb_rush_att": "carries to running backs",
                "wr_rec_yds": "receiving yards to wide receivers", "wr_rec": "catches to wide receivers",
                "wr_td": "touchdowns to wide receivers", "te_rec_yds": "receiving yards to tight ends",
                "te_rec": "catches to tight ends", "te_td": "touchdowns to tight ends",
                "rb_rush_yds": "rushing yards to running backs", "rb_rec_yds": "receiving yards to running backs",
                "rb_rec": "catches to running backs", "rb_td": "touchdowns to running backs",
                "qb_rush_yds": "rushing yards to quarterbacks"}


#: The model's measured teammate-out markets, in words (engine/teammates).
_MATE_WORDS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_yds": "rushing yards"}


def mate_line(m, kind: str) -> tuple[str, bool]:
    """(sentence, counted) for one teammate out.

    Ethan, 2026-09-25: "if a WR2 or WR1 or sum is out, then other players
    will see higher usage … we need too make sure that being implemented
    and being convayed too the user." The line used to be "Njoku is out —
    his targets are open" beside every receiver on the team, with no
    number and no word on whether the model used it. It now carries, best
    first: what the stats measured when this teammate sat before
    (engine/redistribute's ripple on this player's own prop), what share of
    the team's volume he leaves, and whether our projection counts it
    (engine/teammates, measured over four seasons for a teammate at the
    same position ranked above him).

    ``counted`` is whether the line is a reason FOR the read: the model
    moved his number, or the ripple measured a real rise, or — unmeasured —
    the man out played his position. A shift across positions nobody has
    measured is shown, not counted."""
    if isinstance(m, str):
        return f"{m} is out — those {kind} are open", True
    who, word = m.get("name") or "", kind
    rip, applied = m.get("ripple") or {}, m.get("applied") or {}
    counted_words = ", ".join(f"{(v - 1) * 100:+.0f}% {_MATE_WORDS.get(k, k)}"
                              for k, v in sorted(applied.items()) if v and abs(v - 1) > 1e-9)
    if rip.get("measured"):
        text = rip.get("text") or ""
        moved = (rip.get("delta") or 0) >= 0.02
        counted = moved or bool(counted_words)
    else:
        share, pg = m.get("share"), m.get("per_game")
        size = (f" — {share:.0%} of the {word}" + (f" ({pg:g} a game)" if pg else "") + " to go around"
                if share else "")
        text = f"{who} ({m.get('pos') or '?'}) is out{size}"
        if rip:
            text += "; not enough games without that player to measure who takes them"
        counted = bool(m.get("same_pos")) or bool(counted_words)
    if counted_words:
        text += f" · our projection counts it: {counted_words}"
    elif not counted and not m.get("same_pos"):
        # Only an absence at ANOTHER position is the unmeasured kind; a
        # measured one that did not move says so in its own words above.
        text += " · not in our number: no lift measured across positions"
    return text, counted


def _pct(v) -> str:
    return f"{float(v):.0%}" if v is not None else "—"


def _than_expected(v, nd: int, what: str) -> str:
    """"0.41 more rushing yards a carry than expected", "0.2 fewer …"; a
    figure that rounds to nothing is "right at the expected …" — never
    "-0.0" (2026-10-19)."""
    x = round(float(v), nd)
    if x == 0:
        return f"right at the expected {what}"
    return f"{abs(x):.{nd}f} {'more' if x > 0 else 'fewer'} {what} than expected"


def charting_notes(group: str, opp: str, charting: dict | None, charting_def: dict | None,
                   tracking: dict | None) -> list:
    """The read's charted and tracked lines, in the reader's words.

    ``charting`` is his own FTN season line (engine/sources/ftn.season_tables
    — a receiver's or a passer's), ``charting_def`` the defence he faces,
    ``tracking`` his Next Gen Stats line with ranks (ngs.season_tables).
    Every one of these was measured (chartfit.py, ngsfit.py, 2026-09-28)
    and none moved a projection, so they are notes: what a reader can
    check, never a reason the number moved."""
    out = []
    c, d, t = charting or {}, charting_def or {}, tracking or {}
    # IN PLAIN WORDS (Ethan, 2026-11-15: "the wording in these reports are
    # confusing"): "+0.41 rushing yards over expected a carry, sees 8+ in
    # the box" is said "0.41 more rushing yards a carry than expected … 8 or
    # more defenders near the line"; a figure that rounds to nothing still
    # carries no sign (2026-10-19) — it is "right at expected".
    if group in ("wr", "te"):
        if (c.get("catchable") or 0) >= 8:
            out.append(f"Charting: {c.get('drops', 0)} drop{'s' if c.get('drops', 0) != 1 else ''} on "
                       f"{c['catchable']} catchable balls this season ({_pct(c.get('drops_rate'))}); "
                       f"{_pct(c.get('contested_rate'))} of the targets were contested")
        if t.get("avg_separation") is not None and t.get("n_ranked"):
            out.append(f"Player tracking: {t['avg_separation']:.1f} yards from the nearest defender when "
                       f"the ball arrives ({_ord(t.get('avg_separation_rank'))} of {t['n_ranked']} "
                       f"{'tight ends' if group == 'te' else 'receivers'}), {t['avg_cushion']:.1f} yards "
                       f"of cushion at the snap, and "
                       + _than_expected(t['avg_yac_above_expectation'], 1, "yards after the catch"))
        if d.get("blitz_rate") is not None:
            out.append(f"{opp} blitzes on {_pct(d['blitz_rate'])} of dropbacks this season")
    elif group == "rb":
        if t.get("rush_yards_over_expected_per_att") is not None and t.get("n_ranked"):
            out.append("Player tracking: " + _than_expected(t['rush_yards_over_expected_per_att'], 2,
                                                            "rushing yards a carry")
                       + f" ({_ord(t.get('rush_yards_over_expected_per_att_rank'))} of "
                       f"{t['n_ranked']} running backs); 8 or more defenders were near the line on "
                       f"{t['percent_attempts_gte_eight_defenders']:.0f}% of the carries")
        if d.get("heavy_box_rate") is not None:
            out.append(f"{opp} puts 8 or more defenders near the line on {_pct(d['heavy_box_rate'])} of "
                       f"runs this season" + (f" and 6 or fewer on {_pct(d['light_box_rate'])}"
                                              if d.get("light_box_rate") is not None else ""))
    elif group == "qb":
        if (c.get("attempts") or 0) >= 30:
            iw = c.get("iw", 0)
            out.append(f"Charting: {iw} throw{'s' if iw != 1 else ''} that could have been intercepted "
                       f"in {c['attempts']} attempts ({_pct(c.get('iw_rate'))}); "
                       f"{_pct(c.get('catchable_rate'))} of the throws were catchable, with play "
                       f"action on {_pct(c.get('play_action_rate'))} of dropbacks")
        if t.get("completion_percentage_above_expectation") is not None and t.get("n_ranked"):
            cp = round(float(t["completion_percentage_above_expectation"]), 1)
            rate = ("a completion rate right at expected" if cp == 0 else
                    f"a completion rate {abs(cp):.1f} points {'above' if cp > 0 else 'below'} expected")
            out.append(f"Player tracking: {rate} "
                       f"({_ord(t.get('completion_percentage_above_expectation_rank'))} of "
                       f"{t['n_ranked']} quarterbacks), {t['avg_time_to_throw']:.2f} seconds to throw")
        if d.get("blitz_rate") is not None:
            out.append(f"{opp} blitzes on {_pct(d['blitz_rate'])} of dropbacks this season")
    return out


#: THE MARKETS EACH DEFENCE STAT SPEAKS TO, and the stat a bet on that
#: market is about — the facts a pick page sorts into "backs this bet" and
#: "works against it" (web/js/app.js pickCaseHTML).
_FACT_STATS = {
    "wr": (("rec_yds", "wr_rec_yds"), ("receptions", "wr_rec"), ("anytime_td", "wr_td")),
    "te": (("rec_yds", "te_rec_yds"), ("receptions", "te_rec"), ("anytime_td", "te_td")),
    "rb": (("rush_yds", "rb_rush_yds"), ("rush_att", "rb_rush_att"), ("anytime_td", "rb_td"),
           ("rec_yds", "rb_rec_yds"), ("receptions", "rb_rec")),
    # Each volume market reads the defence's own count of it (2026-10-05):
    # shown, not in the number — the college harness found the opponent
    # worth under a point of AUC on attempts, completions and carries.
    # Interceptions read what the defence forces; in the number where
    # measured (defensevs.TRANSFER_CFB).
    "qb": (("pass_yds", "qb_pass_yds"), ("pass_att", "qb_pass_att"), ("pass_cmp", "qb_pass_cmp"),
           ("pass_td", "qb_pass_td"), ("pass_int", "qb_pass_int"),
           # His legs against what the defence gives up to quarterbacks
           # (2026-10-08): shown, in the number once the box measures it.
           ("rush_yds", "qb_rush_yds")),
}
#: Stats a defence FORCES rather than gives up: the sentence says so.
_FORCED = {"qb_pass_int"}


def rank_fact(allowed: dict | None, stat: str, opp: str, n_default: int = 32):
    """(sign, sentence) for what ``opp`` gives up in one engine/defensevs
    stat, at ANY rank — +1 in the softest third (good for an over), −1 in
    the stingiest third, 0 between. Rank 1 gives up the most."""
    r = (allowed or {}).get(stat) or {}
    rank, n = r.get("rank"), r.get("of") or n_default
    if not rank:
        return 0, ""
    words = D_STAT_WORDS.get(stat, stat)
    verb = "forces" if stat in _FORCED else "gives up"
    pg = r.get("pg")
    per = (f"{pg:.1f}" if pg < 10 else f"{pg:.0f}") if isinstance(pg, (int, float)) else ""
    where = (f"the {_ord(rank)}-most of {n}" if rank <= (n + 1) / 2
             else f"the {_ord(n - rank + 1)}-fewest of {n}")
    text = (f"{opp} {verb} {per} {words} a game — {where}" if per
            else f"{opp} {verb} {where} {words}")
    sign = 1 if rank <= n / 3 else -1 if rank > n * 2 / 3 else 0
    return sign, text


def _ground_line(allowed: dict | None, opp: str, n_default: int = 32) -> str:
    """"NYG gives up 31 rushing yards a game to quarterbacks — the 4th-most
    of 32": what ``opp`` allows a quarterback on the ground, at any rank."""
    r = (allowed or {}).get("qb_rush_yds") or {}
    rank, n, pg = r.get("rank"), r.get("of") or n_default, r.get("pg")
    if not rank or not isinstance(pg, (int, float)):
        return ""
    where = (f"the {_ord(rank)}-most of {n}" if rank <= (n + 1) / 2
             else f"the {_ord(n - rank + 1)}-fewest of {n}")
    return f"{opp} gives up {pg:.0f} rushing yards a game to quarterbacks — {where}"


#: A corner who has allowed a passer rating this low is where picks come
#: from; SOFT_RATING (105) is the other end, the side an offence goes at.
TIGHT_RATING = 75.0


def interception_facts(team: str, opp: str, *, targets: list | None, room: dict | None,
                       charting: dict | None, league_iw: float | None, lean: list) -> list[dict]:
    """THE PATH TO A PICK, as facts under a quarterback's card (Ethan,
    2026-10-05: "knowing who the QB is throwing too the most and also
    knowing who is guarding that person and light the path of if an
    interception bet is good or not"): who he throws to, how tight the
    corners over them have been, and how often his throws deserved to be
    picked (FTN's interception-worthy rate against the league's). Every
    one is SHOWN, not in the number — the number carries the measured
    path (engine/passint: his rate × his attempts × the defence's
    takeaways); these are the facts a reader checks it against, each
    signed from the OVER's side of his interceptions."""
    facts: list[dict] = []
    tops = [(n, sh, pg) for n, sh, pg in (targets or []) if sh]
    if tops:
        words = ", ".join(f"{n} ({sh:.0%}{' of the targets' if i == 0 else ''}{f', {pg:g} a game' if i == 0 and pg else ''})"
                          for i, (n, sh, pg) in enumerate(tops[:3]))
        facts.append({"text": f"Throws most to {words}", "sign": 0, "markets": list(lean) + ["pass_int"],
                      "in_number": False, "kind": "targets"})
    rated = [c for c in (room or {}).get("corners") or []
             if c.get("rating") is not None and int(c.get("targets") or 0) >= MIN_TARGETS]
    if rated:
        tight = min(rated, key=lambda c: c["rating"])
        soft = max(rated, key=lambda c: c["rating"])
        if tight is soft:
            text = (f"{opp}'s {corner_spot(tight['spot'])} {tight['name']} has allowed {rating_said(tight['rating'])} "
                    f"passer rating on {tight['targets']} targets")
        else:
            text = (f"{opp}'s corners: {corner_spot(tight['spot'])} {tight['name']} has allowed "
                    f"{rating_said(tight['rating'])} passer rating on {tight['targets']} targets, "
                    f"{corner_spot(soft['spot'])} {soft['name']} {rating_num(soft['rating'])} "
                    f"on {soft['targets']}")
        sign = 1 if tight["rating"] <= TIGHT_RATING else -1 if soft["rating"] >= SOFT_RATING else 0
        facts.append({"text": text + (" — picks come from coverage this tight" if sign > 0 else
                                      " — a side that soft is where completions go, not picks" if sign < 0 else ""),
                      "sign": sign, "markets": ["pass_int"], "in_number": False, "kind": "coverage"})
    c = charting or {}
    rate = c.get("iw_rate")
    if (c.get("attempts") or 0) >= 30 and rate is not None and league_iw:
        sign = 1 if rate >= league_iw + 0.01 else -1 if rate <= league_iw - 0.01 else 0
        facts.append({"text": f"Interception-worthy throws: {rate:.1%} of the attempts this season "
                              f"(league {league_iw:.1%}) — charted by FTN Data via nflverse, shown beside the number until a "
                              f"held-out run says it belongs inside it",
                      "sign": sign, "markets": ["pass_int"], "in_number": False, "kind": "charting"})
    return facts


def depth_facts(depth: dict | None, opp: str, ratings_def: dict | None, n_teams: int,
                lean: list) -> list[dict]:
    """The one fact a receiver's target depth makes against this defence:
    his biggest zone's share, and the defence's rank there (yards a
    target allowed; rank 1 the stingiest). Nothing until he has
    DEPTH_MIN_TGTS targets with air yards, and nothing without the
    defence's zone rating (a table from before the columns)."""
    d = depth or {}
    if (d.get("targets") or 0) < DEPTH_MIN_TGTS:
        return []
    zones = [z for z in DEPTH_WORDS if d.get(z) is not None]
    if not zones:
        return []
    zone = max(zones, key=lambda z: (float(d.get(z) or 0.0), z == "short"))
    share = float(d.get(zone) or 0.0)
    cell = ((ratings_def or {}).get("def") or {}).get(zone) or {}
    rank, val = cell.get("rank"), cell.get("value")
    if not rank:
        return []
    weak, strong = _weak(rank, n_teams), _strong(rank, n_teams)
    sign = 1 if weak else -1 if strong else 0
    text = (f"{share:.0%} of the targets are {DEPTH_WORDS[zone]}; {opp} ranks {_ord(rank)} of "
            f"{n_teams} against them"
            + (f", allowing {val:.1f} yards a target" if isinstance(val, (int, float)) else ""))
    markets = [m for m in lean if m in ("rec_yds", "receptions", "anytime_td")] or ["rec_yds", "receptions"]
    return [{"text": text, "sign": sign, "markets": markets, "in_number": False, "kind": "depth",
             "zone": zone, "share": round(share, 3)}]


def contact_facts(contact: dict | None, own: dict | None, opp: str) -> list[dict]:
    """What the defence allows a carry before contact (its front) and
    after it (its tackling), ranked, with the back's own yards after
    contact beside it (engine/sources/nflscheme.run_contact, off PFR's
    free rushing rows — the research's "1.73 yards after contact
    allowed, best in the league"). Shown, not in the number."""
    c = contact or {}
    if not c.get("yac_rank") or not c.get("of"):
        return []
    n = int(c["of"])
    rank = int(c["yac_rank"])
    weak, strong = _weak(rank, n), _strong(rank, n)
    sign = 1 if weak else -1 if strong else 0
    text = (f"{opp} allows {c['yac_pc']:.2f} yards after contact a carry ({_ord(rank)}-fewest of {n}) and "
            f"{c['ybc_pc']:.2f} before contact ({_ord(int(c['ybc_rank']))}-fewest)")
    if own and own.get("yac_pc") is not None:
        text += f"; {own['yac_pc']:.2f} after contact a carry"
    if c.get("last_season"):
        text += " — last season’s numbers until it has faced 60 carries"
    return [{"text": text, "sign": sign, "markets": ["rush_yds", "rush_att"], "in_number": False,
             "kind": "contact"}]


def pocket_facts(pocket: dict | None, opp: str, ratings_def: dict | None, n_teams: int) -> list[dict]:
    """His completion rate on throws when he was not hit against when he
    was (engine/nflusage.pocket_split, off the play-by-play — the free
    half of "completion % when kept clean"), and how often this defence
    hits or sacks the passer. Shown, not in the number."""
    pk = pocket or {}
    if pk.get("clean_pct") is None:
        return []
    text = f"Completes {pk['clean_pct']:.0%} of throws when not hit"
    if pk.get("hit_pct") is not None:
        text += f" and {pk['hit_pct']:.0%} when hit"
    if pk.get("league_clean_pct") is not None and pk.get("league_hit_pct") is not None:
        text += f" (league {pk['league_clean_pct']:.0%} / {pk['league_hit_pct']:.0%})"
    cell = ((ratings_def or {}).get("def") or {}).get("pressure") or {}
    rank, val = cell.get("rank"), cell.get("value")
    sign = 0
    if rank:
        weak, strong = _weak(rank, n_teams), _strong(rank, n_teams)
        sign = 1 if weak else -1 if strong else 0
        text += (f"; {opp} hits or sacks the passer on "
                 + (f"{val:.1%} of dropbacks, " if isinstance(val, (int, float)) else "")
                 + f"{_ord(rank)} of {n_teams}")
    return [{"text": text, "sign": sign, "markets": ["pass_yds", "pass_cmp", "pass_att", "pass_td"],
             "in_number": False, "kind": "pocket"}]


def read_facts(group: str, pos: str, team: str, opp: str, *, usage: dict, allowed: dict | None,
               ratings_def: dict, points: float | None, line_words: str, n_teams: int,
               room: dict | None, ratings_off: dict | None = None,
               targets: list | None = None, charting: dict | None = None,
               league_iw: float | None = None, contact: dict | None = None) -> list[dict]:
    """Every matchup fact about this player as a pick page needs it:
    ``{"text", "sign", "markets", "in_number", "kind"}``. ``sign`` is from
    the OVER's side (+1 helps the over); the page flips it for an under.
    ``in_number`` says whether our projection is built on it — so a fact
    that points the other way and was never in the number (measured over
    four seasons and found not to predict, engine/defensevs) reads as
    exactly that, not as the model arguing with itself (Ethan, 2026-10-04:
    "it all feels like it's fighting itself")."""
    from . import defensevs as _D
    facts: list[dict] = []
    if not group:
        return facts
    u = usage or {}
    lean = [m for m, _st in _FACT_STATS.get(group, ())]
    # His role — always part of the number.
    if group in ("wr", "te"):
        share, word = u.get("tgt_share") or 0.0, u.get("share_of") or "targets"
        per = u.get("targets_pg") if word == "targets" else u.get("rec_pg")
        if u.get("games"):
            sign = 1 if share >= 0.22 else -1 if share < 0.12 else 0
            facts.append({"text": f"Gets {share:.0%} of {team}'s {word} ({per or 0:g} a game)",
                          "sign": sign, "markets": lean, "in_number": True, "kind": "role"})
    elif group == "rb":
        cs = u.get("carry_share") or 0.0
        if u.get("games"):
            sign = 1 if cs >= 0.55 else -1 if cs < 0.30 else 0
            facts.append({"text": f"Takes {cs:.0%} of {team}'s carries ({u.get('carries_pg', 0):g} a game)",
                          "sign": sign, "markets": lean, "in_number": True, "kind": "role"})
    # WHERE HIS TARGETS COME FROM, and how the defence does there (the
    # Bucs @ Cowboys research, 2026-10-08: "Lamb works the short and
    # intermediate zones", "Egbuka's deep targets against Porter"): his
    # biggest zone by air yards, against the defence's yards a target in
    # that zone (engine/sources/nflunits). Shown, not in the number.
    if group in ("wr", "te", "rb"):
        facts += depth_facts(u.get("depth"), opp, ratings_def, n_teams, lean)
    if group == "rb":
        facts += contact_facts(contact, u.get("contact"), opp)
    if group == "qb":
        facts += pocket_facts(u.get("pocket"), opp, ratings_def, n_teams)
    # What the defence gives up — the stat our number reads, and the one
    # the bet is literally about where that differs.
    seen: dict = {}
    for market, own in _FACT_STATS.get(group, ()):
        used = _D.model_stat(pos, market) if _D.transfer(pos, market) > 0 else None
        # One visit when the stat in the number IS the stat shown, or the
        # market was listed twice (["pass_yds", "pass_yds"]).
        for stat, in_num in (((used, True),) if used == own else ((used, True), (own, False))):
            if not stat:
                continue
            k = (stat, in_num)
            if k in seen:
                seen[k]["markets"].append(market)
                continue
            sign, text = rank_fact(allowed, stat, opp, n_teams)
            if not text:
                continue
            seen[k] = {"text": text, "sign": sign, "markets": [market], "in_number": in_num,
                       "kind": "defense", "stat": stat}
            facts.append(seen[k])
    # The unit rank (play-by-play EPA): shown, measured flat in the NFL.
    unit_name = "rushing" if group == "rb" else "passing"
    rank = _rank(ratings_def or {}, "def", unit_name)
    if rank:
        sign = 1 if _weak(rank, n_teams) else -1 if _strong(rank, n_teams) else 0
        facts.append({"text": f"{opp}'s {'run' if group == 'rb' else 'pass'} defense ranks {_ord(rank)} of "
                              f"{n_teams} by play-by-play efficiency",
                      "sign": sign, "markets": lean, "in_number": not allowed, "kind": "unit"})
    # THE SITUATIONAL UNITS (2026-10-04): red-zone touchdown rate for a
    # scoring bet, yards a carry for a run bet, the pass rush for a passer.
    def unit_fact(rt, side, unit, words, markets, good_high=True):
        cell = ((rt or {}).get(side) or {}).get(unit) or {}
        rank, val = cell.get("rank"), cell.get("value")
        if not rank:
            return
        weak, strong = _weak(rank, n_teams), _strong(rank, n_teams)
        sign = (1 if strong else -1 if weak else 0) if side == "off" else (1 if weak else -1 if strong else 0)
        facts.append({"text": words(rank, val), "sign": sign, "markets": markets,
                      "in_number": False, "kind": unit})
    td_mk = [m for m in lean if m in ("anytime_td", "pass_td")]
    if td_mk:
        unit_fact(ratings_def, "def", "redzone",
                  lambda r, v: (f"{opp}'s red-zone defense ranks {_ord(r)} of {n_teams}"
                                + (f" — opponents score a touchdown on about {v:.0%} of trips inside its 20"
                                   if isinstance(v, (int, float)) else "")), td_mk)
        unit_fact(ratings_off, "off", "redzone",
                  lambda r, v: (f"{team}'s red-zone offense ranks {_ord(r)} of {n_teams}"
                                + (f" — a touchdown on about {v:.0%} of its trips inside the 20"
                                   if isinstance(v, (int, float)) else "")), td_mk)
    if group == "rb":
        unit_fact(ratings_def, "def", "ypc",
                  lambda r, v: (f"{opp} allows " + (f"{v:.1f} yards a carry, " if isinstance(v, (int, float)) else "")
                                + f"{_ord(r)}-best of {n_teams} against the run"), ["rush_yds", "rush_att"])
    if group == "qb":
        unit_fact(ratings_def, "def", "pressure",
                  lambda r, v: f"{opp}'s pass rush ranks {_ord(r)} of {n_teams} in sacks and hits per dropback",
                  ["pass_yds", "pass_att", "pass_cmp", "pass_td"])
    # WHO IS MISSING FROM THE SECONDARY, AND WHO FILLS IN (the breakdowns'
    # "Jalen Davis on IR moves Dax Hill into the slot"): a starting corner
    # out is a lift for a receiver's over — shown, not in the number.
    if group in ("wr", "te") and room:
        fill = {c["spot"]: c["name"] for c in room.get("corners") or [] if c.get("next_man_up")}
        # A starter on the injury report but not ruled out: the "if Cook
        # sits" line every breakdown carried into its inactives plan.
        for c in room.get("corners") or []:
            st = str(c.get("status") or "").upper()
            if st in ("QUESTIONABLE", "Q", "LIMITED") and not c.get("next_man_up"):
                spot = corner_spot(c["spot"])
                facts.append({"text": f"{opp}'s {spot} {c['name']} is questionable — if that player sits, the backup covers "
                                      f"that side; check the inactives 90 minutes before kickoff",
                              "sign": 0, "markets": ["rec_yds", "receptions"], "in_number": False,
                              "kind": "watch"})
        for m in room.get("missing") or []:
            spot = corner_spot(m["spot"])
            sub = fill.get(m["spot"])
            facts.append({"text": f"{opp}'s starting {spot} {m['name']} is {status_said(m['status'])}"
                                  + (f" — {sub} fills in" if sub else ""),
                          "sign": 1, "markets": ["rec_yds", "receptions", "anytime_td"],
                          "in_number": False, "kind": "secondary"})
    # The points the lines expect his team to score.
    if points is not None:
        sign = 1 if points >= POINTS_HIGH else -1 if points <= POINTS_LOW else 0
        where = f" ({line_words})" if line_words else ""
        facts.append({"text": f"The lines expect {team} to score about {points:.0f}{where}",
                      "sign": sign, "markets": lean, "in_number": True, "kind": "points"})
    if group == "qb":
        facts += interception_facts(team, opp, targets=targets, room=room, charting=charting,
                                    league_iw=league_iw, lean=lean)
    return facts


def player_read(name: str, team: str, opp: str, pos: str, *, usage: dict | None,
                ratings: dict, room: dict | None, scheme: dict | None,
                split: dict | None, tackling: dict | None, line_out: list | None,
                mates_out: list | None, n_teams: int = 32,
                allowed: dict | None = None, points: float | None = None,
                line_words: str = "", charting: dict | None = None,
                charting_def: dict | None = None, tracking: dict | None = None,
                targets: list | None = None, league_iw: float | None = None,
                contact: dict | None = None, weather=None,
                shown_allowed: dict | None = None) -> dict:
    """One player's read against this opponent: a label, the reasons for
    and against it (each a sentence a reader can check), what else the
    scan noticed, and the markets the read points at.

    THE LABEL COUNTS ONLY WHAT WAS MEASURED TO PREDICT (engine/scanfit,
    2026-09-24). Ethan's Saints @ Lions week 1 is the case that showed
    it: the first version counted Detroit's pass-defense EPA (12th — dead
    average) and read Olave, St. Brown, Gibbs and LaPorta all NEUTRAL,
    while ignoring the two things the model actually prices with — what a
    defence gives up in the stat the bet is on (engine/defensevs, at the
    rating MODEL_STAT names) and how many points the lines expect the
    team to score (Detroit: 28, from −7 and 49.5 — the touchdown model's
    own input). Four seasons found no lift in the rest — corners out,
    zone-or-man splits, pressure, missed tackles, unit EPA — so they
    are `notes`: shown, never counted. Where no defence-vs-position
    rating is given (college), the unit ranks stand in, as before.

    Counted, not weighed: every counted reason is one point either way.
    His share of the work is said in ``role`` and never counted (see
    `_label`); the measured weather step on his headline market is
    (`weather_line`)."""
    group = _POS_GROUP.get((pos or "").upper(), "")
    u = usage or {}
    pro, con, notes, role = [], [], [], []
    # EACH REASON'S FAMILY (engine/readlogic): two numbers about one
    # defence are one vote, not two (Ethan, 2026-11-14: "we're kind of
    # judging too many things off too many factors").
    from . import readlogic as RL
    fam: dict = {}

    def said(lst, text, family):
        lst.append(text)
        fam[text] = family
    o, d = ratings.get(team) or {}, ratings.get(opp) or {}
    measured = bool(allowed)
    lean: list = []
    volume = False

    # The position stats said as counted reasons (step AHO): the position line leaves them out.
    counted_pos: set = set()
    own_stats = {st for st, _w in POSITION_STATS.get(group, ())}

    def dvp(market):
        """The model's own matchup line for this market, counted."""
        from . import defensevs as _D
        stat = _D.model_stat((pos or "").upper(), market)
        if not stat or not _D.transfer((pos or "").upper(), market):
            return
        sign, text = _allowed_line(allowed, stat, opp, n_teams)
        # A catcher's number reads the pass defence overall (defensevs.MODEL_STAT): said so, beside what the
        # defence gives up to his own position (step AHO).
        if group in ("wr", "te") and stat == "qb_pass_yds" and text:
            text = text.replace(" passing yards", " passing yards overall", 1)
        if sign and stat in own_stats:
            counted_pos.add(stat)
        if sign > 0:
            said(pro, text, RL.DEFENSE)
        elif sign < 0:
            said(con, text, RL.DEFENSE)

    def scoring():
        if points is None:
            return
        where = f" ({line_words})" if line_words else ""
        if points >= POINTS_HIGH:
            said(pro, f"The lines expect {team} to score about {points:.0f}{where}", RL.POINTS)
        elif points <= POINTS_LOW:
            said(con, f"The lines expect {team} to score only about {points:.0f}{where}", RL.POINTS)

    def unit(side_rank, words, soft_is_pro=True):
        """A unit rank: counted where nothing measured stands in (college),
        a note where it was measured and found flat (the NFL)."""
        if _weak(side_rank, n_teams):
            text = f"{words} ranks {_ord(side_rank)}"
            notes.append(text) if measured else said(pro if soft_is_pro else con, text, RL.DEFENSE)
        elif _strong(side_rank, n_teams):
            text = f"{words} ranks {_ord(side_rank)}"
            notes.append(text) if measured else said(con if soft_is_pro else pro, text, RL.DEFENSE)

    # WHICH SEASONS HIS USAGE IS (blend_usage): said once, with last
    # season's own rate, so a quiet start reads beside what he did before.
    ls = u.get("last_season") or {}
    if ls and u.get("blend") is not None:
        then = (f"{ls.get('tgt_share', 0):.0%} of the targets" if group in ("wr", "te")
                else f"{ls.get('carry_share', 0):.0%} of the carries" if group == "rb"
                else f"{ls.get('attempts_pg', 0):g} attempts a game")
        # IN PLAIN WORDS (step AHO): "Usage is 55% this season, 45% last season" read as a share of the work.
        notes.append(f"Last season: {then} over {ls.get('games', 0)} games — our number weighs this season "
                     f"{u['blend']:.0%} and last season {1 - u['blend']:.0%}")

    if group in ("wr", "te"):
        lean = ["receptions", "rec_yds", "anytime_td"]
        share = u.get("tgt_share") or 0.0
        # College logs catches, not targets (cfb_usage): said as catches.
        word = u.get("share_of") or "targets"
        per = u.get("targets_pg") if word == "targets" else u.get("rec_pg")
        if share >= 0.22:
            volume = True
            role.append(f"Commands {share:.0%} of the {word} ({per or 0:g} a game)")
        elif u.get("games") and share < 0.12:
            role.append(f"Only {share:.0%} of the {word} so far")
        elif share >= 0.18:
            volume = True
        if measured:
            dvp("rec_yds")
        unit(_rank(d, "def", "passing"), f"{opp}'s pass defense")
        scoring()
        for m in (room or {}).get("missing") or []:
            notes.append(f"{m['name']}, {opp}'s starting {corner_spot(m['spot'])}, is {status_said(m['status'])}")
        soft = (room or {}).get("weakest")
        if soft:
            c = next(x for x in room["corners"] if x["name"] == soft)
            notes.append(f"{soft}, {opp}'s {corner_spot(c['spot'])}, has allowed {rating_said(c['rating'])} "
                         f"passer rating on {c['targets']} targets")
        sch, sp = scheme or {}, split or {}
        look = ("zone" if (sch.get("zone") or 0) >= 0.65 else
                "man" if (sch.get("man") or 0) >= 0.35 else None)
        other = {"zone": "man", "man": "zone"}.get(look or "")
        if look and sp.get(look) and sp.get(other):
            (tl, yl), (to, yo) = sp[look], sp[other]
            if tl >= 12 and to >= 8:
                a, b = yl / tl, yo / to
                if b and (a / b >= 1.2 or a / b <= 0.8):
                    notes.append(f"Averaged {a:.1f} yards a target against {look} last season "
                                 f"({b:.1f} against {other}); {opp} played {look} "
                                 f"{sch[look]:.0%} of the time")
        for m in mates_out or []:
            text, counted = mate_line(m, word)
            said(pro, text, RL.TEAMMATES) if counted else notes.append(text)
    elif group == "rb":
        lean = ["rush_yds", "rush_att", "anytime_td"]
        cs = u.get("carry_share") or 0.0
        if cs >= 0.55:
            volume = True
            role.append(f"Takes {cs:.0%} of the carries ({u.get('carries_pg', 0):g} a game)")
        elif u.get("games") and cs < 0.30:
            role.append(f"Only {cs:.0%} of the carries so far")
        if measured:
            dvp("rush_yds")
            dvp("anytime_td")
        rr = _rank(d, "def", "rushing")
        unit(rr, f"{opp}'s run defense")
        # HIS OWN TEAM IS IN HIS NUMBERS (the picks audit, 2026-11-14:
        # Stanford's Micah Ford read "Avoid" on "STAN's run game ranks 99th"
        # and "STAN's run blocking ranks 93rd"). His run game and his line
        # are the same every week; his carries, his yards and the book's
        # line were all made behind them. Said, never counted — the NFL's
        # rule since its numbers were measured.
        own = _rank(o, "off", "rushing")
        if own and own >= round(n_teams * 0.78):
            notes.append(f"{team}'s run game ranks {_ord(own)}")
        scoring()
        # College only: how the lines meet. A front that stuffs runs at
        # the line against a line that cannot get push. The front is the
        # defence he faces, so it votes with the defence (one family),
        # never as a second reason beside its own run-defense rank.
        stuff, push = _rank(d, "def", "stuff"), _rank(o, "off", "line")
        if _strong(stuff, n_teams) and _weak(push, n_teams):
            said(con, f"{opp} stuffs runs at the line ({_ord(stuff)}) and {team}'s "
                      f"run blocking ranks {_ord(push)}", RL.DEFENSE)
        elif _weak(stuff, n_teams) and _strong(push, n_teams):
            said(pro, f"{team}'s run blocking ranks {_ord(push)} against a front "
                      f"that stops few runs at the line ({_ord(stuff)})", RL.DEFENSE)
        mt = (tackling or {}).get(opp)
        if mt is not None and mt >= 0.10:
            notes.append(f"{opp} misses {mt:.0%} of its tackles")
        if (u.get("targets_pg") or 0) >= 3.5:
            lean.append("rec_yds")
            stingy = (_allowed_line(allowed, "rb_rush_yds", opp, n_teams)[0] < 0 if measured
                      else bool(rr and rr <= round(n_teams * 0.31)))
            if stingy:
                said(pro, f"{u['targets_pg']:g} targets a game — a strong run defense pushes "
                          f"the ball to the backs through the air", RL.ROLE)
        for m in mates_out or []:
            text, counted = mate_line(m, "carries")
            said(pro, text, RL.TEAMMATES) if counted else notes.append(text)
    elif group == "qb":
        lean = ["pass_yds", "pass_td", "pass_att", "pass_cmp"]
        volume = True
        if measured:
            dvp("pass_yds")
        unit(_rank(d, "def", "passing"), f"{opp}'s pass defense")
        scoring()
        havoc = _rank(d, "def", "havoc")
        if _strong(havoc, n_teams):
            said(con, f"{opp}'s defense ranks {_ord(havoc)} in havoc — sacks, tackles for loss, takeaways",
                 RL.DEFENSE)
        rush, prot = _rank(d, "def", "pressure"), _rank(o, "off", "pressure")
        if _strong(rush, n_teams) and ((prot and prot >= round(n_teams * 0.62)) or line_out):
            text = (f"{opp}'s pass rush ranks {_ord(rush)}"
                    + (f" and {team} is without {', '.join(line_out)}" if line_out
                       else f" against the {_ord(prot)} pass protection"))
            # The pass rush is the defence he faces: one family with it.
            notes.append(text) if measured else said(con, text, RL.DEFENSE)
        # HIS LEGS (QB_RUNS_CARRIES): his carries and yards a game, and what
        # this defence gives up to quarterbacks on the ground at any rank.
        # Said, never counted: in the NFL that rating measured nothing beyond
        # his own form (engine/defensevs.MODEL_STAT, ("rush_yds", "QB"),
        # 2026-10-09), so the read stays his passing read and leans none of
        # his rushing markets.
        cpg, ypg = float(u.get("carries_pg") or 0), float(u.get("rush_yds_pg") or 0)
        if cpg >= QB_RUNS_CARRIES or ypg >= QB_RUNS_YDS:
            role.append(f"Runs {cpg:g} times a game for {ypg:.0f} yards")
            if measured:
                ground = _ground_line(allowed, opp, n_teams)
            else:
                rr = _rank(d, "def", "rushing")
                ground = f"{opp}'s run defense ranks {_ord(rr)}" if rr else ""
            if ground:
                notes.append(f"On the ground: {ground}")
    # THE WEATHER, as the board priced him (WEATHER_STEP).
    wx_sign, wx_text = weather_line(group, pos, weather)
    if wx_sign > 0:
        said(pro, wx_text, RL.WEATHER)
    elif wx_sign < 0:
        said(con, wx_text, RL.WEATHER)
    if wx_text and group == "rb" and "rec_yds" in lean and wx_sign > 0:
        notes.append("A back's catches come down in rain (receiving yards ×0.79 there, "
                     "measured 2016-2025); the extra is in the carries")
    # ONE VOTE A FAMILY (engine/readlogic.score): the defence he faces is
    # one reason however many of its numbers say the same thing.
    score = RL.score(pro, con, fam)
    key, label = _label(score, volume,
                        lead=group == "rb" and float(u.get("carry_share") or 0.0) >= LEAD_CARRY_SHARE)
    # WHAT CARRIED IT (step ACW): the families of the reasons on the winning side. A lean the defence he faces
    # had no vote in is a SPOT, not a matchup: the wind, the points the lines expect, a teammate out.
    winning0 = pro if score > 0 else con if score < 0 else []
    drivers = sorted({fam.get(t) for t in winning0 if fam.get(t)})
    # NEVER AGAINST HIS POSITION'S OWN NUMBERS (step ACW, 23 November 2026). Ethan, the Bengals at the
    # Commanders: the report said the Bengals give up 76 receiving yards and 6.2 catches a game to tight ends,
    # the 2nd-most, and called Washington's tight end a tough matchup. A pass catcher's count reads the
    # defence's OVERALL pass defence (defensevs.MODEL_STAT: re-measured that morning on 2022-2025, each season
    # held out, the overall number still predicted tight ends' and receivers' yards and catches and what a
    # defence allowed to the position itself did not), and his read leaned tough on the forecast wind alone.
    # The count stands; a read that leans against what this defence gives up to his own position, at the
    # league's ends, is said as mixed and leans neither way, so no card, pick or headline runs against the
    # numbers printed beside it.
    mixed, mixed_with, mixed_was = "", "", ""
    if measured and group in ("wr", "te") and key != "neutral":
        # Re-measured in step AHO (2022-2025, receivers and tight ends against their own average): a defence in
        # the top quarter by passing yards overall but the bottom quarter to his position gave up 89% of a
        # catcher's usual yards (57 games; below his games against a middling position number in every season) —
        # so a lean against the position's number at the league's ends leans neither way. Thirds split it less (94%,
        # 93 games); the other way round (26 games) said nothing either way.
        own_sign, own_text = _allowed_line(allowed, f"{group}_rec_yds", opp, n_teams)
        if own_text and ((own_sign > 0 and key in READ_DOWN) or (own_sign < 0 and key in READ_UP)):
            mixed, mixed_with, mixed_was = own_text, (winning0[0] if winning0 else ""), key
            key, label = "neutral", dict(READS)["neutral"]
            drivers = []
    spot = bool(key in SPOT_LABELS and drivers and RL.DEFENSE not in drivers)
    # WHAT MAKES IT A SPOT, IN ITS OWN WORDS (step AHZ): the card under Who's guarding who said only what the defence
    # gives up ("the 15th-fewest of 32") under FAVORABLE SPOT; it says what carried the read too.
    spot_why = [t for t in winning0 if fam.get(t)] if spot else []
    if spot:
        label = SPOT_LABELS[key]
    # The number his projection reads for this matchup, in words (defensevs.MODEL_STAT), for a card that leans
    # on something else or says mixed: what the defence itself says.
    defense_line = ""
    if measured and group in ("wr", "te", "qb", "rb"):
        from . import defensevs as _D
        head = {"wr": "rec_yds", "te": "rec_yds", "qb": "pass_yds", "rb": "rush_yds"}[group]
        mstat = _D.model_stat((pos or "").upper(), head)
        if mstat:
            defense_line = rank_fact(allowed, mstat, opp, n_teams)[1]
    # His share is said with what was noticed and not counted, first; then what the defence gives up to his
    # position in each stat his bets are on, less what a counted reason says already (step AHO).
    # College football's ratings come in as ``shown_allowed`` (step AHO): said on the card, never a vote, since no
    # college read was measured counting them.
    seen = allowed or shown_allowed
    vs_position = position_line(group, seen, opp, n_teams, skip=counted_pos) if seen else ""
    # His position's touchdowns allowed, as one sentence a touchdown leg can say (step AHO; engine/gameparlays).
    position_td = ""
    if seen and group in ("wr", "te", "rb"):
        position_td = _td_sentence(seen, f"{group}_td", opp, POSITION_PLURAL[group], n_teams)
    notes = role + ([vs_position] if vs_position else []) + notes
    # A LEAN THAT RESTS ON THE WEATHER ALONE points only at the markets the
    # weather moves (WEATHER_LEAN): rain backs a back's carries, never his
    # rushing yards.
    winning = pro if score > 0 else con if score < 0 else []
    if wx_text and winning == [wx_text]:
        lean = [m for m in lean if m in WEATHER_LEAN.get(group, ())]
    # A BACK'S CARRIES ARE HIS ROLE AND THE SCRIPT, NOT THE DEFENCE
    # (engine/readlogic, 2026-11-14): a stingy front takes yards a carry,
    # not the carries, so a read that rests on the defence alone leans his
    # yards and leaves his carries be. The points the lines expect, the
    # rain, or a teammate's carries opening up do move them.
    if group == "rb" and "rush_att" in lean and winning:
        if not {fam.get(t) for t in winning} & {RL.POINTS, RL.WEATHER, RL.TEAMMATES}:
            lean = [m for m in lean if m != "rush_att"]
    # WHAT THE CHARTING AND THE TRACKING SAY (engine/sources/ftn, ngs):
    # shown, never counted — chartfit and ngsfit found no lift in any of it.
    notes += charting_notes(group, opp, charting, charting_def, tracking)
    facts = read_facts(group, pos, team, opp, usage=u, allowed=allowed, ratings_def=d, contact=contact,
                       points=points, line_words=line_words, n_teams=n_teams, room=room,
                       ratings_off=o, targets=targets, charting=charting, league_iw=league_iw)
    # TEAMMATES OUT (engine/teammates, measured): the breakdowns' "Colbie
    # Young out and Iosivas on IR — the Bengals have no WR3" read as a fact
    # for this bet, in the number where the model counted it.
    for m in mates_out or []:
        text, counted = mate_line(m, "carries" if group == "rb" else (u.get("share_of") or "targets"))
        facts.append({"text": text, "sign": 1 if counted else 0, "markets": lean or None,
                      "in_number": bool(counted), "kind": "teammate"})
    return {"player": name, "team": team, "opp": opp, "pos": (pos or "").upper(),
            "read": key, "label": label, "pro": pro, "con": con, "notes": notes, "lean": lean,
            "role": role, "facts": facts,
            # What carried the read, and whether it is a spot or mixed (step ACW).
            **({"drivers": drivers} if drivers else {}), **({"spot": True} if spot else {}),
            **({"spot_why": spot_why} if spot_why else {}),
            **({"mixed": mixed, "mixed_with": mixed_with, "mixed_was": mixed_was} if mixed else {}),
            **({"defense_line": defense_line} if defense_line else {}),
            **({"vs_position": vs_position} if vs_position else {}),
            **({"position_td": position_td} if position_td else {}),
            "usage": {k: u.get(k) for k in ("tgt_share", "targets_pg", "carry_share",
                                            "carries_pg", "rec_yds_pg", "rush_yds_pg",
                                            "snap_pct", "games", "rec_pg", "share_of",
                                            "attempts_pg")
                      if u.get(k) is not None}}


def _opens(inj, team: str, opp: str, ratings: dict, charts: dict, usage: dict) -> str:
    """What one injury opens, in a sentence — conditional for a player
    who may yet play."""
    said = _opens_if_out(inj, team, opp, ratings, charts, usage)
    st = str(getattr(inj, "status", "") or "").upper()
    return f"If that player sits, {said}" if said and st not in OUT_STATUSES else said


def _opens_if_out(inj, team: str, opp: str, ratings: dict, charts: dict, usage: dict) -> str:
    pos = (getattr(inj, "position", "") or "").upper()
    who = getattr(inj, "player", "")
    if pos in ("CB", "NB", "DB", "S", "FS", "SS"):
        out = type("I", (), {"team": team, "player": who, "status": "OUT"})()
        room = coverage_room(team, (charts or {}).get(team) or [], {}, None, [out])
        up = [c["name"] for c in room["corners"] if c["next_man_up"]]
        return (f"{team} loses a starter in coverage"
                + (f": {' and '.join(up)} {'steps' if len(up) == 1 else 'step'} in" if up else "")
                + f", and {opp}'s receivers face the backup")
    if pos in ("T", "G", "C", "OT", "OG", "OL", "LT", "LG", "RG", "RT"):
        rush = _rank(ratings.get(opp) or {}, "def", "pressure")
        return (f"{team}'s pass protection loses a starter"
                + (f" against the league's {_ord(rush)}-ranked pass rush" if rush else ""))
    if pos in ("DE", "DT", "NT", "EDGE", "OLB", "DL", "LB", "ILB", "MLB"):
        return f"{opp}'s blockers face one fewer starter"
    if pos in ("WR", "TE"):
        u = usage.get((team, _key(who))) or {}
        share, word = u.get("tgt_share"), u.get("share_of") or "targets"
        return (f"a {share:.0%} share of {team}'s {word} goes to other players" if share else
                f"{team}'s {word} shift")
    if pos in ("RB", "FB"):
        u = usage.get((team, _key(who))) or {}
        share = u.get("carry_share")
        return (f"a {share:.0%} share of {team}'s carries goes to other players" if share else
                f"{team}'s carries shift")
    if pos == "QB":
        return f"{team} starts a different quarterback"
    return ""


def _face(faces: dict | None, name: str) -> str:
    """A player's headshot from the roster map (nflverse.headshot_map),
    or "" — faces are polish, never a reason a scan fails."""
    if not faces or not name:
        return ""
    from .sources.nflverse import face_for
    try:
        return face_for(faces, name)
    except Exception:                                        # noqa: BLE001
        return ""


#: Each team's players read whether or not they have a prop: the starting
#: quarterback, the backs and the receivers who carry the work.
KEY_BACKS, KEY_TARGETS = 2, 4
KEY_CARRY_SHARE, KEY_TARGET_SHARE, KEY_QB_ATTEMPTS = 0.25, 0.12, 10.0


def top_targets(usage: dict, team: str, n: int = 3) -> list[tuple]:
    """``[(name, target share, targets a game)]`` — who this team throws
    to most, from the usage table, for the quarterback's card."""
    mine = [u for (t, _k), u in (usage or {}).items()
            if t == team and u.get("games") and (u.get("tgt_share") or 0) > 0]
    mine.sort(key=lambda u: -(u.get("tgt_share") or 0))
    return [(u.get("name") or "", float(u.get("tgt_share") or 0), u.get("targets_pg")) for u in mine[:n]]


def league_iw_rate(charting: dict | None) -> float | None:
    """FTN's interception-worthy throws per attempt over every charted
    passer with 30+ attempts — the league line the card reads his against."""
    att = iw = 0.0
    for c in ((charting or {}).get("qbs") or {}).values():
        a = float(c.get("attempts") or 0)
        if a >= 30:
            att += a
            iw += float(c.get("iw") or 0)
    return (iw / att) if att > 0 else None


#: THE ROOM LEFT (step AHW): a ruled-out receiver, tight end or back with this share of the targets, who played in
#: one of his team's last ROOM_FRESH weeks, leaves it to the rest (engine/room, measured 2016-2025). For carries
#: (step AHX) the bar is a lead back's, the "Who steps up" block's (engine/stepup.CARRY_SHARE).
ROOM_SIT, ROOM_FRESH = 0.10, 2
ROOM_SIT_CARRIES = 0.25
#: What each kind of work is read off in the usage table, who may leave it, and its bar.
ROOM_KINDS = {"targets": ("tgt_share", ("wr", "te", "rb"), ROOM_SIT),
              "carries": ("carry_share", ("rb",), ROOM_SIT_CARRIES)}


def room_left(usage: dict, team: str, injuries=None, kind: str = "targets") -> tuple:
    """(the share of ``team``'s targets (or carries) that sits tonight, [names that left it]): its ruled-out players
    who took ROOM_KINDS' bar of that work and played in one of the team's last ROOM_FRESH weeks (`usage`'s
    last_week)."""
    field, groups, bar = ROOM_KINDS[kind]
    out_names = {_key(getattr(i, "player", "")) for i in injuries or []
                 if getattr(i, "team", "") == team and str(getattr(i, "status", "")).upper() in OUT_STATUSES}
    mine = [(k, u) for (t, k), u in (usage or {}).items() if t == team and u.get("games")]
    last = max((u.get("last_week") or 0 for _k, u in mine), default=0)
    sat, names = 0.0, []
    for k, u in mine:
        if k not in out_names or _POS_GROUP.get((u.get("position") or "").upper()) not in groups:
            continue
        share = u.get(field) or 0.0
        if share >= bar and (u.get("last_week") or 0) > last - ROOM_FRESH:
            sat += share
            names.append(u.get("name") or k)
    return min(0.8, sat), names


def _join_names(xs) -> str:
    xs = [x for x in xs if x]
    return xs[0] if len(xs) == 1 else f"{', '.join(xs[:-1])} and {xs[-1]}" if xs else ""


def key_players(usage: dict, teams, injuries=None) -> list[dict]:
    """Prop-shaped rows ({player, team, position}) for each team's key
    players from this season's usage: the quarterback who threw the most
    in his team's latest game, the top KEY_BACKS backs by carry share and
    the top KEY_TARGETS receivers by target share, over the floors above.
    A player ruled out is left off — there is no game to read him for.

    THE NEXT MEN UP (step AHW; Ethan, 26 November, Packers at Rams: "the rams had alot of WR out so obv alot of
    there back ups were going to be used and we didnt mention anything of that"). With Puka Nacua out, Konata
    Mumpfield's 8.7% of the Rams' targets was under the floor and he had no read unless a book priced him. When a
    fresh share sits (`room_left`), a receiver's share is read as his share of the targets LEFT, so the men who
    take the work are read with the rest."""
    out_names = {(getattr(i, "team", ""), _key(getattr(i, "player", "")))
                 for i in injuries or []
                 if str(getattr(i, "status", "")).upper() in OUT_STATUSES}
    rows: list = []
    for team in teams:
        left = 1.0 - room_left(usage, team, injuries)[0]
        left_carries = 1.0 - room_left(usage, team, injuries, "carries")[0]
        mine = [(k, u) for (t, k), u in (usage or {}).items()
                if t == team and (t, k) not in out_names and u.get("games")]
        qbs = [u for _k, u in mine if (u.get("position") or "").upper() == "QB"
               and (u.get("last_attempts") or 0) >= KEY_QB_ATTEMPTS]
        latest = max((u.get("last_week") or 0 for u in qbs), default=0)
        qbs = sorted((u for u in qbs if u.get("last_week") == latest),
                     key=lambda u: -(u.get("last_attempts") or 0))[:1]
        backs = sorted((u for _k, u in mine if _POS_GROUP.get((u.get("position") or "").upper()) == "rb"
                        and (u.get("carry_share") or 0) / max(left_carries, 0.2) >= KEY_CARRY_SHARE),
                       key=lambda u: -(u.get("carry_share") or 0))[:KEY_BACKS]
        catchers = sorted((u for _k, u in mine if _POS_GROUP.get((u.get("position") or "").upper()) in ("wr", "te")
                           and (u.get("tgt_share") or 0) / max(left, 0.2) >= KEY_TARGET_SHARE),
                          key=lambda u: -(u.get("tgt_share") or 0))[:KEY_TARGETS]
        rows += [{"player": u["name"], "team": team, "position": u.get("position") or ""}
                 for u in qbs + backs + catchers]
    return rows


def scan_game(home: str, away: str, *, ratings: dict, charts: dict, defenders_now: dict,
              defenders_last: dict | None = None, tackling: dict | None = None,
              schemes: dict | None = None, splits: dict | None = None,
              usage: dict | None = None, injuries=None, props: list | None = None,
              scheme_season=None, opponent_adjusted: bool = True,
              allowed: dict | None = None, points: dict | None = None,
              line_words: dict | None = None, faces: dict | None = None,
              evidence: list | None = None, pulled: list | None = None,
              charting: dict | None = None, tracking: dict | None = None,
              contact: dict | None = None, recent: dict | None = None,
              weather=None, reserve: dict | None = None, shown_allowed: dict | None = None) -> dict:
    """The whole scan for one game (see the block comment above).

    ``reserve`` is the roster's reserve lists (engine/sources/nflverse
    .reserve_index): {(team, folded name): "on injured reserve"}.

    ``weather`` is the game's forecast (models.Weather, or the dict a
    built board carries): every read counts its measured step.

    ``recent`` is `recent_starters` — {team: {name key}} — who has started
    lately by the snap counts, so a starter the depth chart has already
    replaced is still named when he is out.

    ``evidence`` is every priced row of this game whose teammate-out notes
    a read may quote (`ripples`, `mate_card`) — the props and the Most
    Likely rows; ``props`` alone when absent.

    ``allowed`` is {defence: engine/defensevs ratings} — the model's own
    matchup numbers; ``points`` and ``line_words`` are {team: implied
    points} and {team: "−7 at home, total 49.5"} from the posted lines."""
    usage = usage or {}
    n_teams = max(2, len(ratings or {}))
    gap_bar = max(EDGE_GAP, round(n_teams * 0.3))
    teams = (away, home)
    opp = {away: home, home: away}
    rooms = {t: coverage_room(t, (charts or {}).get(t) or [], defenders_now,
                              defenders_last, injuries) for t in teams}
    lines = {t: _line_out(t, (charts or {}).get(t) or [], injuries, recent) for t in teams}
    edges = unit_edges(away, home, ratings) + unit_edges(home, away, ratings)
    edges = [e for e in edges if abs(e["gap"]) >= gap_bar]
    edges.sort(key=lambda e: -abs(e["gap"]))
    # WHO IS OUT, AND WHAT IT OPENS — starters and anyone the offence leans on.
    starters = {t: {p for row in (charts or {}).get(t) or []
                    for p in (row.get("players") or [])[:3 if row.get("position") == "WR" else 1]}
                for t in teams}
    # A defender who has actually played a part this season counts too —
    # the depth chart drops a player the moment he lands on injured
    # reserve, which is exactly when his absence is the news.
    for (t, _k), v in defenders_now.items():
        if t in starters and ((v.get("targets") or 0) >= MIN_TARGETS or (v.get("pressures") or 0) >= 3):
            starters[t].add(v.get("name") or "")
    by_key = {t: {_key(n) for n in starters[t]} | set((recent or {}).get(t) or ()) for t in teams}
    inj_rows = []
    for i in injuries or []:
        t, st = getattr(i, "team", ""), str(getattr(i, "status", "") or "").upper()
        # A man active after his club's inactives (engine/sources/injuries.clear_the_active, step ACA) stays on
        # the list, so the report says he plays.
        if t not in teams or (st not in OUT_STATUSES | {"QUESTIONABLE"} and not getattr(i, "cleared", None)):
            continue
        who = getattr(i, "player", "")
        used = usage.get((t, _key(who))) or {}
        if _key(who) not in by_key[t] and (used.get("tgt_share") or 0) < 0.12 \
                and (used.get("carry_share") or 0) < 0.3:
            continue
        inj_rows.append({"team": t, "player": who, "position": getattr(i, "position", ""),
                         "status": st,
                         "opens": "" if getattr(i, "cleared", None) else _opens(i, t, opp[t], ratings, charts, usage),
                         "headshot": _face(faces, who),
                         **({"cleared": str(i.cleared)} if getattr(i, "cleared", None) else {})})
    # THE PLAYERS WITH PROPS IN THIS GAME, each read against his opponent —
    # AND EVERY TEAM'S KEY PLAYERS WHETHER OR NOT A BOOK HAS PRICED THEM
    # (key_players; Ethan, 2026-09-25: "really good information we should
    # be showing to the user, no matter if we're displaying a prop for
    # that player").
    seen, reads = set(), []
    pulled_keys = {_key(p) for p in (pulled or [])}
    # THE ROOM LEFT tonight, each team's (step AHW): what share of its targets sits, and who left it; and of its
    # carries (step AHX).
    left_room = {t: room_left(usage, t, injuries) for t in teams}
    left_carries = {t: room_left(usage, t, injuries, "carries") for t in teams}
    for r in list(props or []) + key_players(usage, teams, injuries):
        name, team = r.get("player") or "", r.get("team") or ""
        if team not in teams or not name or (team, name) in seen:
            continue
        seen.add((team, name))
        # NEVER A READ ON A PLAYER WHO IS NOT PLAYING. Ethan, 2026-09-26:
        # Zay Flowers as a touchdown scenario — "this player isn't even
        # playing for this game." `key_players` already skipped the ruled
        # out; a player the books still price (props linger after the news)
        # came in through `props` with his own listing never asked.
        own_status = _status(injuries, team, name)
        if own_status in OUT_STATUSES:
            continue
        # …OR ONE EVERY BOOK HAS TAKEN DOWN (Game.pulled_players): the books
        # move before the report does.
        if _key(name) in pulled_keys:
            continue
        u = usage.get((team, _key(name))) or {}
        pos = r.get("position") or u.get("position") or ""
        group = _POS_GROUP.get(pos.upper(), "")
        mates = []
        # WHAT HIS OWN PROPS KNOW about a teammate out: the measured ripple
        # (engine/redistribute) and the model's applied multiplier
        # (engine/teammates, the `mate_card`), market by market.
        mine = [p for p in (props if evidence is None else evidence) or []
                if p.get("player") == name and p.get("team") == team]
        maybes = []
        for i in injuries or []:
            st = str(getattr(i, "status", "")).upper()
            if getattr(i, "team", "") != team:
                continue
            # NEVER HIS OWN ROW. "DJ Moore (WR) is questionable" was DJ
            # Moore's own teammate line on the droplet, 2026-09-25 (Njoku
            # and Nacua the same, out): a player is not his own teammate.
            if _key(getattr(i, "player", "") or "") == _key(name):
                continue
            if st in ("QUESTIONABLE", "GTD"):
                maybes.append(i)
                continue
            if st not in OUT_STATUSES:
                continue
            ip = (getattr(i, "position", "") or "").upper()
            who = getattr(i, "player", "")
            mu = usage.get((team, _key(who))) or {}
            rec = group in ("wr", "te") and ip in ("WR", "TE") and (mu.get("tgt_share") or 0) >= 0.12
            run = group == "rb" and ip in ("RB", "FB") and (mu.get("carry_share") or 0) >= 0.3
            if not (rec or run):
                continue
            rip = next((x for p in mine for x in (p.get("ripples") or [])
                        if _key(x.get("out") or "") == _key(who)), None)
            applied = {}
            for p in mine:
                c = p.get("mate_card") or {}
                if any(_key(o or "") == _key(who) for o in c.get("out") or []) and c.get("applied") not in (None, 1, 1.0):
                    applied[p.get("market") or ""] = float(c["applied"])
            mates.append({"name": who, "pos": ip, "same_pos": ip == pos.upper(),
                          "share": mu.get("tgt_share") if rec else mu.get("carry_share"),
                          "per_game": mu.get("targets_pg") if rec else mu.get("carries_pg"),
                          "ripple": rip, "applied": applied})
        # A TEAMMATE WHO MAY NOT PLAY (engine/teammates.if_sits): shown, never
        # counted — he may well play — with what our projection does if he sits.
        maybe_lines = []
        for i in maybes:
            ip = (getattr(i, "position", "") or "").upper()
            who = getattr(i, "player", "")
            mu = usage.get((team, _key(who))) or {}
            rec = group in ("wr", "te") and ip in ("WR", "TE") and (mu.get("tgt_share") or 0) >= 0.12
            run = group == "rb" and ip in ("RB", "FB") and (mu.get("carry_share") or 0) >= 0.3
            if not (rec or run):
                continue
            moves = []
            for p in mine:
                sits = (p.get("mate_card") or {}).get("if_sits") or {}
                if any(_key(o or "") == _key(who) for o in sits.get("who") or []):
                    base = float((p.get("mate_card") or {}).get("applied") or 1.0)
                    moves.append(f"{(float(sits['mult']) / base - 1) * 100:+.0f}% "
                                 f"{_MATE_WORDS.get(p.get('market') or '', p.get('market') or '')}")
            share = mu.get("tgt_share") if rec else mu.get("carry_share")
            kind = "targets" if rec else "carries"
            maybe_lines.append(
                f"{who} ({ip}) is questionable — " + (
                    f"if that player sits, our projection moves {', '.join(sorted(set(moves)))}"
                    if moves else f"{share:.0%} of the {kind} ride on it"))
        ch, tr = charting or {}, tracking or {}
        own_chart = ((ch.get("qbs") if group == "qb" else ch.get("receivers")) or {}).get((team, _abbr(name)))
        own_track = ((tr.get("passers") if group == "qb" else tr.get("rushers") if group == "rb"
                      else tr.get("receivers")) or {})
        own_track = next((v for (t, n), v in own_track.items() if t == team and _key(n) == _key(name)), None)
        read = player_read(
            name, team, opp[team], pos, usage=u, ratings=ratings, room=rooms[opp[team]],
            scheme=(schemes or {}).get(opp[team]),
            split=(splits or {}).get((team, _abbr(name))),
            tackling=tackling, line_out=lines[team], mates_out=mates, n_teams=n_teams,
            allowed=(allowed or {}).get(opp[team]), points=(points or {}).get(team),
            line_words=(line_words or {}).get(team, ""),
            charting=own_chart, charting_def=(ch.get("defense") or {}).get(opp[team]),
            tracking=own_track,
            targets=top_targets(usage, team) if group == "qb" else None,
            league_iw=league_iw_rate(ch) if group == "qb" else None,
            shown_allowed=(shown_allowed or {}).get(opp[team]),
            contact=(contact or {}).get(opp[team]), weather=weather)
        read["notes"] = list(read.get("notes") or []) + maybe_lines
        # HIS SHARE OF WHAT IS LEFT (step AHW): when a fifth or more of the team's targets sits tonight, the read says
        # what this player's share comes to among the rest, beside the share the role line says.
        # A back reads the carries that sit when a lead back's do (step AHX), else the targets, as a catcher does.
        vac, gone_names = left_room.get(team) or (0.0, [])
        mine_share, work = u.get("tgt_share") or 0.0, "targets"
        cvac, cgone = left_carries.get(team) or (0.0, [])
        if group == "rb" and cvac >= ROOM_SIT_CARRIES and (u.get("carry_share") or 0.0) > 0:
            vac, gone_names, mine_share, work = cvac, cgone, u.get("carry_share") or 0.0, "carries"
        if vac >= (ROOM_SIT_CARRIES if work == "carries" else 0.20) and group in ("wr", "te", "rb") \
                and mine_share > 0 and _key(name) not in {_key(n) for n in gone_names}:
            read["notes"].append(f"With {_join_names(gone_names)} out, {vac:.0%} of {team}'s {work} sit tonight: "
                                 f"{name} has taken {mine_share:.0%} of them this season, {mine_share / (1 - vac):.0%} "
                                 f"of what is left")
            read["room"] = {"vacated": round(vac, 3), "out": list(gone_names), "kind": work,
                            "left_share": round(mine_share / (1 - vac), 3)}
        # HIS OWN LISTING, when it is short of out: the read assumes he plays.
        if own_status in ("QUESTIONABLE", "GTD"):
            read["notes"].insert(0, f"{name} is listed {own_status.lower()} — this read assumes {name} plays")
            read["own_status"] = own_status
        # HIS FACE, not a helmet (Ethan, 2026-09-25): the prop row's own
        # headshot, else the roster's.
        reads.append(dict(read, headshot=r.get("headshot") or _face(faces, name)))
    order = {k: i for i, (k, _) in enumerate(READS)}
    reads.sort(key=lambda x: (order[x["read"]], -len(x["pro"])))
    # THE PROPS UNDER THE MICROSCOPE: the markets each good read points
    # at, as this board prices them, likeliest first; each says whether
    # it clears the Most Likely bars (65%, no heavier than -250).
    good = {(x["team"], x["player"]): x for x in reads if x["read"] in ("breakout", "good")}
    micro = []
    for r in props or []:
        x = good.get((r.get("team"), r.get("player")))
        if not x or (r.get("market") or "") not in x["lean"]:
            continue
        # Scorer rows carry the model's chance as `model_prob`.
        p = r.get("hit_prob") if r.get("hit_prob") is not None else r.get("model_prob")
        odds = r.get("odds")
        micro.append({"player": r.get("player"), "team": r.get("team"), "market": r.get("market"),
                      "market_label": r.get("market_label") or r.get("market"),
                      "side": r.get("side"), "line": r.get("line"), "odds": odds,
                      "book": r.get("book"), "prob": p, "read": x["read"],
                      "clears": bool(p is not None and p >= 0.65 and odds is not None
                                     and float(odds) >= -250),
                      "edge_pick": bool(r.get("recommended"))})
    micro.sort(key=lambda m: -(m["prob"] or 0))
    return {
        "units": {t: ratings.get(t) for t in teams if ratings.get(t)},
        "edges": edges[:8],
        "coverage": rooms,
        "scheme": {t: (schemes or {}).get(t) for t in teams if (schemes or {}).get(t)},
        "scheme_season": scheme_season,
        # THIS SEASON'S CHARTING (engine/sources/ftn): the blitz and the box
        # from FTN's file, current where the participation file is not.
        "charting": {"season": (charting or {}).get("season"), "weeks": (charting or {}).get("weeks"),
                     "partial": (charting or {}).get("partial"),
                     "defense": {t: ((charting or {}).get("defense") or {}).get(t) for t in teams
                                 if ((charting or {}).get("defense") or {}).get(t)},
                     "offense": {t: ((charting or {}).get("offense") or {}).get(t) for t in teams
                                 if ((charting or {}).get("offense") or {}).get(t)},
                     # EACH WEEK'S BLITZ AND WHO IT FACED, and each side's
                     # scrambling quarterbacks (engine/sources/ftn, 2026-11-14):
                     # the report's angles read them (engine/angles).
                     "defense_weeks": {t: ((charting or {}).get("defense_weeks") or {}).get(t) for t in teams
                                       if ((charting or {}).get("defense_weeks") or {}).get(t)},
                     "scrambles": {t: sorted((v for (tt, _n), v in ((charting or {}).get("scrambles") or {}).items()
                                              if tt == t), key=lambda v: -int(v.get("scrambles") or 0))[:2]
                                   for t in teams}} if charting else None,
        "rush": {t: _pass_rush(t, defenders_now, injuries, reserve=reserve) for t in teams},
        "reserve": {t: reserve_rows(t, reserve, usage, defenders_now) for t in teams},
        "line_out": lines,
        "injuries": inj_rows,
        "players": reads,
        "microscope": micro[:8],
        "method": {"teams": n_teams, "opponent_adjusted": opponent_adjusted},
        # WHO THE BOOKS TOOK DOWN before kickoff, said on the game page.
        "pulled": sorted(pulled or []),
    }


# ═══ THE BUILD HOOK ══════════════════════════════════════════════════════════

def scheme_tables(season: int) -> dict:
    """How each defence covered and how each receiver fared against each
    look, from the newest season nflverse has charted (the participation
    file runs a season behind). A finished season never changes, so it is
    worked out once and kept (engine/modelstate); the current season's is
    re-read when it appears. ``{"season", "defense", "receivers"}``."""
    import json
    import os
    from . import modelstate
    from .sources import nflscheme as N
    from .sources.nflpbp import load_pbp_rows
    for yr in (int(season), int(season) - 1):
        path = modelstate.path(f"scheme_nfl_{yr}.json")
        done = yr < int(season)
        if done and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, ValueError):
                pass
        part = N.load_participation(yr)
        if not part:
            continue
        cols = ("game_id", "play_id", "receiver_player_name", "posteam", "yards_gained", "complete_pass")
        try:
            splits = N.receiver_splits(part, load_pbp_rows(yr, columns=cols))
        except Exception:                                    # noqa: BLE001
            splits = {}
        out = {"season": yr, "defense": N.scheme(part),
               "receivers": {f"{t}|{r}": v for (t, r), v in splits.items()}}
        if done:
            try:
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path + ".tmp", "w", encoding="utf-8") as fh:
                    json.dump(out, fh, separators=(",", ":"))
                os.replace(path + ".tmp", path)
            except OSError:
                pass
        return out
    return {"season": None, "defense": {}, "receivers": {}}


# THE SCAN'S FILE TABLES, KEPT (2026-11-10). The charting table joins FTN's
# file to the season's play-by-play, a 47 MB file read whole to find 23,647
# plays (0.74 of its 0.93 seconds here; with the tracking table, 2.6 seconds
# of the NFL build at 03:18 on 10 November), and both are worked out again
# every build from files the fetch layer refreshes a few times a day. Each
# table is kept beside the models, under its files' sizes and change times,
# the week and the code that makes it. It is used only while every file is
# one the fetch layer would serve as it stands (younger than its own TTL, a
# minute to spare): a file due a refresh is read the plain way, so the read
# that refreshes it still happens, and nothing is kept from it. A table is
# kept only when its files did not change while it was worked out and its
# copy reads back equal to it; a failed read ({}) is never kept. Only a
# build against the production history keeps (`attach_nfl`); everywhere
# else, as before.
_KEEP_SLACK_S = 60


def _fresh_stamp(path, ttl: float):
    """``[size, mtime_ns]`` of a cached feed file younger than its TTL (less
    `_KEEP_SLACK_S`); None for one missing or due a refresh."""
    import os
    import time
    try:
        st = os.stat(path)
    except OSError:
        return None
    if time.time() - st.st_mtime >= ttl - _KEEP_SLACK_S:
        return None
    return [st.st_size, st.st_mtime_ns]


def _pack_tables(tables: dict) -> dict:
    out = {}
    for k, v in tables.items():
        if isinstance(v, dict) and any(isinstance(kk, tuple) for kk in v):
            out[k] = {"__pairs__": [[list(kk), vv] for kk, vv in v.items()]}
        else:
            out[k] = v
    return out


def _unpack_tables(doc: dict) -> dict:
    out = {}
    for k, v in doc.items():
        if isinstance(v, dict) and set(v) == {"__pairs__"}:
            out[k] = {tuple(kk): vv for kk, vv in v["__pairs__"]}
        else:
            out[k] = v
    return out


def _kept_tables(kind: str, season: int, week, files, compute, code) -> dict:
    """`compute()`, or the copy kept from the same files, week and code."""
    import json
    import os
    from . import modelstate, racecache
    stamps = [_fresh_stamp(p, ttl) for p, ttl in files]
    if any(s is None for s in stamps):
        return compute()
    key = racecache.key("scan_table", kind, int(season), week, stamps,
                        [racecache.source_of(f) for f in code])
    path = modelstate.path(f"scan_{kind}_nfl_{int(season)}.json")
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if isinstance(doc, dict) and doc.get("key") == key and isinstance(doc.get("tables"), dict):
            return _unpack_tables(doc["tables"])
    except (OSError, ValueError):
        pass
    out = compute()
    try:
        # {} is the plain read's failure (a table with no plays still has its
        # keys), so it is never kept: the next build reads again.
        if [_fresh_stamp(p, ttl) for p, ttl in files] != stamps or not isinstance(out, dict) or not out:
            return out
        packed = _pack_tables(out)
        text = json.dumps({"key": key, "tables": packed}, separators=(",", ":"))
        if _unpack_tables(json.loads(text)["tables"]) != out:
            return out
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(path + ".tmp", path)
    except (OSError, TypeError, ValueError):
        pass
    return out


def _charting_plain(season: int, week=None) -> dict:
    """FTN's season tables as read; {} when there is no file or the pull fails."""
    try:
        from .sources import ftn as F
        return F.season_tables(season, before_week=week)
    except Exception:                                        # noqa: BLE001
        return {}


def charting_tables(season: int, week=None, keep: bool = False) -> dict:
    """This season's FTN charting to date (engine/sources/ftn.season_tables),
    the shares the scan shows and the reads quote — {} when nflverse has
    no file yet or the pull fails; the scan never fails for it. ``keep``
    (a production build) reuses the copy kept from the same files."""
    if not keep:
        return _charting_plain(season, week)
    from .sources import fetch as FE
    from .sources import ftn as F
    from .sources import nflpbp
    files = [(FE.CACHE_DIR / f"ftn_charting_{int(season)}.csv", F.TTL),
             (FE.CACHE_DIR / f"pbp_{int(season)}.csv", nflpbp.PBP_TTL)]
    return _kept_tables("charting", season, week, files, lambda: _charting_plain(season, week),
                        (F.__file__, nflpbp.__file__, FE.__file__, __file__))


def _tracking_plain(season: int, week=None) -> dict:
    """Next Gen Stats' season tables as read; {} when the pull fails."""
    try:
        from .sources import ngs as NGS
        return NGS.season_tables(season, before_week=week)
    except Exception:                                        # noqa: BLE001
        return {}


def tracking_tables(season: int, week=None, keep: bool = False) -> dict:
    """This season's Next Gen Stats to date with ranks (engine/sources/ngs.
    season_tables) — {} when the pull fails; never a reason a scan fails.
    ``keep`` as `charting_tables`."""
    if not keep:
        return _tracking_plain(season, week)
    from .sources import fetch as FE
    from .sources import ngs as NGS
    files = [(FE.CACHE_DIR / f"ngs_{kind}.csv", NGS.TTL) for kind in NGS.KINDS]
    return _kept_tables("tracking", season, week, files, lambda: _tracking_plain(season, week),
                        (NGS.__file__, FE.__file__, __file__))


def implied_points_row(gd: dict) -> tuple[dict, dict]:
    """`implied_points` from a built board's game row (college's): its
    ``spread`` is the home line (negative: home favoured) and its
    ``total`` the posted total — ({}, {}) when either is missing.

    THE COLLEGE READ NEVER HEARD THE LINES (2026-11-14). `attach_cfb`
    handed `scan_game` no points, so "the lines expect Duke to score about
    21" could not count for or against anyone in a college game — Ethan,
    of Duke at Miami: "the total's high in that game and it's expecting
    both teams to score". The NFL's read has counted them since September."""
    try:
        total, spread = float((gd or {}).get("total")), float((gd or {}).get("spread"))
    except (TypeError, ValueError):
        return {}, {}
    home, away = (gd or {}).get("home"), (gd or {}).get("away")
    if not home or not away or total <= 0:
        return {}, {}
    fmt = lambda x: "pick'em" if x == 0 else f"{x:+g}".replace("-", "−")   # noqa: E731
    return ({home: (total - spread) / 2, away: (total + spread) / 2},
            {home: f"{fmt(spread)} at home, total {total:g}",
             away: f"{fmt(-spread)} on the road, total {total:g}"})


def implied_points(g) -> tuple[dict, dict]:
    """({team: points the lines expect}, {team: the lines in words}) from a
    slate game's POSTED spread and total — ({}, {}) when either is a
    placeholder (models.Game.total_is_posted), because a default 44 is
    not the market's opinion of anything."""
    if g is None or not (getattr(g, "total_is_posted", False) and getattr(g, "spread_is_posted", False)):
        return {}, {}
    total, spread = float(g.total), float(g.spread)          # home spread; negative = home favoured
    fmt = lambda x: "pick'em" if x == 0 else f"{x:+g}".replace("-", "−")   # noqa: E731
    return ({g.home: (total - spread) / 2, g.away: (total + spread) / 2},
            {g.home: f"{fmt(spread)} at home, total {total:g}",
             g.away: f"{fmt(-spread)} on the road, total {total:g}"})


#: WHICH SIDE EACH READ LEANS, for the Most Likely board (likely.READ_SEATS).
#: A player who could shine leans over, one who could struggle leans under;
#: a neutral read leans nowhere. Touchdown markets are left out: a scorer
#: row is always "yes", and "no touchdown" is not a pick this board makes.
LEAN_SIDE = {"breakout": "over", "good": "over", "tough": "under", "avoid": "under"}
#: A read's lean never reaches a count: a "could shine" quarterback is
#: not an OVER on his own interceptions (the sign runs the other way),
#: and the scorer and touchdown counts are their own boards.
_NO_LEAN_MARKETS = ("anytime_td", "pass_td", "pass_int")


def leans_from_reads(scan_reads: dict) -> dict:
    """{(player, team, market): {"side", "read", "label"}} from the reads."""
    out: dict = {}
    for game in (scan_reads or {}).values():
        for x in (game or {}).get("players") or []:
            side = LEAN_SIDE.get(x.get("read"))
            if not side:
                continue
            for m in x.get("lean") or []:
                if m not in _NO_LEAN_MARKETS:
                    out[(x.get("player") or "", x.get("team") or "", m)] = {
                        "side": side, "read": x.get("read"), "label": x.get("label")}
    return out


def td_rows_by_player(result: dict) -> dict:
    """{player: the ranked scorer row} from the touchdown boards the build
    has priced — the value picks and the WHOLE ranked watch (pipeline
    ._long_shots hands the scan every quoted scorer; the page's five is
    sliced later). The highest chance wins when a player is on both."""
    out: dict = {}
    for sec in ("long_shots", "longshot_watch"):
        for r in (result or {}).get(sec) or []:
            if not isinstance(r, dict) or r.get("model_prob") is None:
                continue
            p = r.get("player") or ""
            if p and (p not in out or float(r["model_prob"]) > float(out[p].get("model_prob") or 0)):
                out[p] = r
    return out


def _decimal(odds: int) -> float:
    return 1.0 + (odds / 100.0 if odds > 0 else 100.0 / -odds)


def td_books(row: dict) -> dict:
    """{book: his anytime-touchdown price} off a scorer row's own quotes (`touchdowns.prop_depth` ``all_lines``),
    the better one where a book quotes twice. Step AIE (27 November 2026), from Ethan's own Bears at Lions research,
    which read "Gibbs is −270 at FanDuel and DraftKings, −250 at BetMGM" off the books side by side; the report kept
    one price and one book."""
    out: dict = {}
    for ln in (row or {}).get("all_lines") or []:
        if not isinstance(ln, dict):
            continue
        book = str(ln.get("book") or "").strip()
        try:
            o = int(float(ln.get("over_odds")))
        except (TypeError, ValueError):
            continue
        if not book or book.lower() in ("proxy", "best", "?") or -100 < o < 100:
            continue
        if book not in out or _decimal(o) > _decimal(out[book]):
            out[book] = o
    return out


def stamp_touchdowns(scan_reads: dict, result: dict) -> int:
    """Each read gets his touchdown chance and price (``td``). Ethan,
    2026-09-25: "I'm seeing a lot of good candidates and breakout
    candidates ... but I'm not seeing these people in the anytime
    touchdowns." They were priced — every quoted scorer is — but only the
    top of the ranked list was published, so a 41% tight end had no
    number anywhere. Returns reads stamped."""
    rows = td_rows_by_player(result)
    n = 0
    for game in (scan_reads or {}).values():
        for x in (game or {}).get("players") or []:
            r = rows.get(x.get("player") or "")
            if not r or not r.get("odds"):
                continue
            x["td"] = {"model_prob": round(float(r["model_prob"]), 4), "odds": r.get("odds"),
                       "book": r.get("book") or "",
                       # EVERY BOOK'S PRICE ON HIM (step AIE): the report's touchdown board sets them side by side.
                       **({"books": td_books(r)} if td_books(r) else {}),
                       # HIS BACKFIELD PARTNER BACK (engine/tdpartner, step AIE): what the chance was read over.
                       **({"partner": r["partner_back"]} if r.get("partner_back") else {}),
                       "implied_total": r.get("implied_total"), "rz_chances": r.get("rz_chances"),
                       "rz_before": r.get("rz_before"), "rz_then_implied": r.get("rz_then_implied"),
                       # HIS RED-ZONE WORK AS COUNTS and his real share of his
                       # team's (the game report's "Who gets the ball inside
                       # the 20", 2026-11-15).
                       "goal_line": r.get("goal_line"), "rz_share": r.get("rz_share"),
                       # HIS QUARTERBACK, when the starter is out (engine/qbchange):
                       # the headline, so the scenario says who is throwing.
                       "qb_change": ((r.get("qb_card") or {}).get("headline") or None),
                       # HIS OWN LISTING (injuries.player_injury_status), which
                       # the Most Likely board holds on and the scenarios must.
                       "injury_status": r.get("injury_status") or "",
                       # WHY THAT NUMBER (engine/touchdowns.td_probability):
                       # the implied total, where his share comes from, the
                       # red-zone line, and the caveat when red-zone usage
                       # was inferred. Ethan on Kincaid at 32%, 2026-09-25:
                       # "I want you to double-check that."
                       "why": [str(t) for t in (r.get("reasons") or [])][:5],
                       "caveats": [str(t) for t in (r.get("caveats") or [])][:3]}
            n += 1
    return n


def stamp_picks(scan_reads: dict, report: dict, board: list | None = None) -> int:
    """Each leaned read gets what the Most Likely board did with it —
    ``pick`` (his row on the read's side), ``pick_other_side`` (the board
    has him only the other way) or ``no_pick`` (with our best number on
    the read's side, or None). A read carrying ``td`` (stamp_touchdowns)
    learns whether the board seated that scorer (``td.on_board``).
    Returns reads stamped."""
    seated = {(r.get("player") or "") for r in board or []
              if isinstance(r, dict) and r.get("kind") == "td"}
    n = 0
    for game in (scan_reads or {}).values():
        for x in (game or {}).get("players") or []:
            if isinstance(x.get("td"), dict):
                x["td"]["on_board"] = (x.get("player") or "") in seated
            got = (report or {}).get((x.get("player") or "", x.get("team") or ""))
            if not got:
                continue
            if got["status"] == "pick":
                x["pick"] = got["pick"]
            elif got["status"] == "other_side":
                x["pick_other_side"] = got["pick"]
            else:
                x["no_pick"] = {"best": got.get("best"), "priced": got.get("priced", True),
                                "refused": got.get("refused") or "",
                                **({"bar": got["bar"]} if got.get("bar") is not None else {})}
            n += 1
    return n


def scan_props(result: dict) -> list[dict]:
    """Every priced row the reads can point at: the stat props, and the
    scorer rows the touchdown board carries (the watch shelf, the long
    shots and the Most Likely scorers), once each."""
    rows = list(result.get("recommendations") or [])
    rows += [r for r in (result.get("longshot_watch") or []) + (result.get("long_shots") or [])
             + [x for x in (result.get("most_likely") or []) if x.get("market") == "anytime_td"]]
    seen, out = set(), []
    for r in rows:
        k = (r.get("player"), r.get("market"), str(r.get("side") or "").lower()
             .replace("yes", "over"), r.get("line") if r.get("market") != "anytime_td" else None)
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out


def attach_player_map(usage: dict, table: dict, field: str) -> int:
    """Hang a per-player map keyed (initial, surname, team) — the usage
    maps' key (engine/nflusage) — on each usage row as ``field``.
    Returns how many rows got one."""
    from .fantasy import _short_key
    n = 0
    for (team, _k), u in (usage or {}).items():
        d = (table or {}).get(_short_key(u.get("name") or "", team))
        if d:
            u[field] = d
            n += 1
    return n


def attach_depth(usage: dict, depth: dict) -> int:
    """Each player's target-depth mix (engine/nflusage.depth_mix) on his
    usage row as ``depth``."""
    return attach_player_map(usage, depth, "depth")


def contact_tables(season: int) -> tuple[dict, dict]:
    """(what each defence allows before and after contact, each back's
    own) from PFR's weekly rushing rows: this season where a defence has
    faced CONTACT_MIN_CARRIES, last season's — flagged ``last_season`` —
    where it has not yet. Empty on a failed fetch."""
    from .sources import nflscheme as N
    try:
        now = N.load_pfr_rush(season)
    except Exception:                                        # noqa: BLE001
        now = []
    try:
        last = N.load_pfr_rush(season - 1)
    except Exception:                                        # noqa: BLE001
        last = []
    contact = N.run_contact(now)
    for t, v in N.run_contact(last).items():
        if t not in contact:
            contact[t] = {**v, "last_season": True}
    return contact, N.rushers_contact(now)


def nfl_usage(season: int, week: int, stats=None, last_season=None) -> tuple:
    """``(recent starters, usage)`` as the matchup scan reads them: this
    season's snap counts and weekly stats to the week, last season's
    blended in (`usage_table`, `blend_usage`, `recent_starters`).

    THE SLATE'S TWO SEASONS, NOT A THIRD PARSE (2026-11-10). The scan read
    both weekly stat files again for this ("snaps + weekly usage", 2.3
    seconds of the NFL build at 03:18 on 10 November), the same two files
    the slate had parsed a minute before. ``stats`` and ``last_season`` are
    the slate's own rows when the build hands them over (nflverse
    .build_slate's ``keep``); either one missing is read here, as the scan
    always read it. Nothing here writes into a row."""
    from .sources.nflverse import load_weekly_stats, load_snap_counts

    def _safe(fn, *a):
        try:
            return fn(*a)
        except Exception:                                    # noqa: BLE001
            return []
    snaps = _safe(load_snap_counts, season)
    recent = recent_starters(snaps, before_week=week)
    now = stats if stats is not None else _safe(load_weekly_stats, season)
    last = last_season if last_season is not None else _safe(load_weekly_stats, season - 1)
    usage = blend_usage(usage_table(now, snaps, before_week=week),
                        usage_table(last, _safe(load_snap_counts, season - 1)))
    return recent, usage


def passrun_scan(tab: dict, home: str, away: str, points: dict | None = None) -> dict | None:
    """One game's pass or run (engine/passrun): {"league", "week", "teams": {team: its row and its "read"}}, the
    read off the points the lines expect each side to score; None when the table has neither team."""
    teams = (tab or {}).get("teams") or {}
    if not (teams.get(home) or teams.get(away)):
        return None
    from . import passrun
    pts = points or {}
    out = {}
    for t, o in ((away, home), (home, away)):
        row = dict(teams.get(t) or {})
        if not row:
            continue
        margin = (pts[t] - pts[o]) if pts.get(t) is not None and pts.get(o) is not None else None
        r = passrun.read(tab, t, o, margin)
        if r:
            row["read"] = r
        out[t] = row
    return {"league": tab.get("league"), "week": tab.get("week"), "league_proe": tab.get("league_proe"), "teams": out}


def passrun_split(pr: dict) -> dict:
    """Takes our read off each team's row of a game's pass or run, in place, and returns {team: read}: the rates
    and leans are facts anyone can count and ride on the game; the read is ours and rides `scan_reads`, the
    paid half (engine/gate.PAID_KEYS)."""
    return {t: row.pop("read") for t, row in ((pr or {}).get("teams") or {}).items()
            if isinstance(row, dict) and row.get("read")}


def attach_nfl(result: dict, slate, season: int, week: int, depth_rows=None,
               conn=None, usage_now=None) -> int:
    """Hang a ``scan`` on every game of an NFL board. Reads only what is
    cached or small (the unit table, this season's defender file, the
    weekly stats the build already fetched); a missing input leaves its
    part of the scan empty, never the board. Returns games scanned.
    ``usage_now`` is `nfl_usage`'s answer when the build worked it out
    from the slate's own rows; without it the scan reads its own."""
    from .sources import nflscheme as N
    from .sources.depthcharts import team_charts
    # ITS PARTS ON THE STAGE CLOCK (engine/stageclock.lap), under its own
    # name: the scan was 11.6 and 13.3 of the NFL pricing stage's seconds on
    # 8 November, and it reads a dozen tables before it reads a game. Silent
    # outside a build.
    import time as _time
    from . import stageclock as _clock
    _t = _time.monotonic()
    if conn is None:
        from . import db
        conn = db.connect()
    # WHO IS NOT LAST SEASON'S TEAM (engine/teamchange): a new head coach,
    # starting QB or coordinator tips that side's blend to this season.
    try:
        from .teamchange import nfl_changes
        changes = nfl_changes(season, before_week=week)
    except Exception:                                        # noqa: BLE001
        changes = {}
    ratings = unit_ratings(conn, season, before_week=week, changes=changes)
    _t = _clock.lap("matchup scan", "unit ratings", _t)
    numbers = season_numbers(conn, season, before_week=week)
    _t = _clock.lap("matchup scan", "season numbers", _t)
    # PASS OR RUN (engine/passrun, step AIQ): each team's pass rate, each
    # defense's lean, and the report's read of how often each side throws.
    try:
        from . import passrun as _passrun
        pass_run = _passrun.tables(conn, season, week)
    except Exception:                                        # noqa: BLE001
        pass_run = {}
    _t = _clock.lap("matchup scan", "pass or run", _t)
    # RED-ZONE TRIPS, offence and defence (engine/redzone), for the
    # touchdown scenarios' fifth reading.
    try:
        from .redzone import team_rates as _rz_rates
        rz_teams = _rz_rates(conn, season, before_week=week, changes=changes)
    except Exception:                                        # noqa: BLE001
        rz_teams = {}
    _t = _clock.lap("matchup scan", "red zone", _t)
    charts = team_charts(depth_rows, week)["teams"] if depth_rows else {}
    now_rows = N.load_pfr_def(season)
    defenders_now = N.defenders(now_rows)
    defenders_last = N.defenders(N.load_pfr_def(season - 1))
    tackling = N.team_tackling(now_rows)
    _t = _clock.lap("matchup scan", "depth + defenders", _t)
    sch = scheme_tables(season)
    splits = {tuple(k.split("|", 1)): v for k, v in (sch.get("receivers") or {}).items()}
    _t = _clock.lap("matchup scan", "scheme", _t)
    try:
        from . import logcache as _lc
        _keep = _lc.enabled_for(conn)
    except Exception:                                        # noqa: BLE001
        _keep = False
    charting, tracking = charting_tables(season, week, keep=_keep), tracking_tables(season, week, keep=_keep)
    _t = _clock.lap("matchup scan", "charting + tracking", _t)

    def _safe(fn, *a):
        try:
            return fn(*a)
        except Exception:                                    # noqa: BLE001
            return []
    recent, usage = usage_now if usage_now is not None else nfl_usage(season, week)
    _t = _clock.lap("matchup scan", "snaps + weekly usage", _t)
    try:
        from .nflusage import depth_mix, pocket_split
        attach_depth(usage, depth_mix(conn, season, upto_week=week))
        attach_player_map(usage, pocket_split(conn, season, upto_week=week), "pocket")
    except Exception:                                        # noqa: BLE001
        pass
    _t = _clock.lap("matchup scan", "depth mix + pocket", _t)
    # YARDS BEFORE AND AFTER CONTACT (2026-10-08): what each defence
    # allows, and each back's own, off PFR's free weekly rushing rows.
    contact, own_contact = contact_tables(season)
    for (team, _k), u in usage.items():
        c = own_contact.get((team, N.name_key(u.get("name") or "")))
        if c:
            u["contact"] = c
    _t = _clock.lap("matchup scan", "contact", _t)
    from .sources.nflverse import headshot_map
    faces = _safe(headshot_map, season) or {}
    # WHO IS ON A RESERVE LIST (the roster's own status): never named as a
    # pass rusher, and named in the report's injuries for what he took
    # with him.
    try:
        from .sources.nflverse import reserve_index
        reserve = reserve_index(season)
    except Exception:                                        # noqa: BLE001
        reserve = {}
    _t = _clock.lap("matchup scan", "headshots", _t)
    props = scan_props(result)
    by_pair = {frozenset((g.home, g.away)): g for g in getattr(slate, "games", []) or []}
    # THE MODEL'S OWN MATCHUP NUMBERS, off the slate the board was priced
    # from — the defence-vs-position ratings every prop was multiplied by.
    allowed = {t: getattr(getattr(tm, "defense", None), "ratings", None) or {}
               for t, tm in (getattr(slate, "teams", None) or {}).items()}
    # THE READS AND THE PROPS ARE THE PAID HALF. The units, corners,
    # scheme and injuries are facts anyone can look up, and ride on the
    # game; who we think shines, and at what probability, rides in
    # `scan_reads` — a top-level key on engine/gate.PAID_KEYS, because the
    # paywall's strip does not descend into the rows of `games`.
    reads = result.setdefault("scan_reads", {})
    n = 0
    for gd in result.get("games") or []:
        home, away = gd.get("home"), gd.get("away")
        g = by_pair.get(frozenset((home, away)))
        gprops = [r for r in props if r.get("team") in (home, away)
                  and r.get("opponent") in (home, away)]
        pts, words = implied_points(g)
        scan = scan_game(home, away, ratings=ratings, charts=charts,
                         defenders_now=defenders_now, defenders_last=defenders_last,
                         tackling=tackling, schemes=sch.get("defense") or {},
                         splits=splits, usage=usage,
                         injuries=getattr(g, "injuries", None) or [],
                         props=gprops, scheme_season=sch.get("season"),
                         allowed=allowed, points=pts, line_words=words, faces=faces,
                         evidence=gprops + [r for r in result.get("most_likely") or []
                                            if r.get("team") in (home, away)],
                         charting=charting, tracking=tracking,
                         pulled=getattr(g, "pulled_players", None) or [],
                         contact=contact, recent=recent,
                         weather=getattr(g, "weather", None) or gd.get("weather"),
                         reserve=reserve)
        reads[f"{away}@{home}"] = {"players": scan.pop("players"),
                                   "microscope": scan.pop("microscope")}
        scan["redzone"] = {t: rz_teams[t] for t in (home, away) if t in rz_teams}
        scan["numbers"] = {t: numbers[t] for t in (home, away) if t in numbers}
        pr = passrun_scan(pass_run, home, away, pts)
        if pr:
            # The rates and leans are the season's facts, on the game; our read rides the paid half.
            mine = passrun_split(pr)
            if mine:
                reads[f"{away}@{home}"]["passrun"] = mine
            scan["passrun"] = pr
        gd["scan"] = scan
        n += 1
    _t = _clock.lap("matchup scan", "the games", _t)
    stamp_touchdowns(reads, result)
    # THE GO-TO SCORERS (engine/readlogic rule 3): a read that runs against
    # his team's likeliest scorer says both.
    from .readlogic import mark_scorers
    mark_scorers(reads)
    _clock.lap("matchup scan", "touchdown stamps", _t)
    return n


# ═══ COLLEGE ═════════════════════════════════════════════════════════════════
#
# The same scan for every FBS game, from CFBD's advanced season numbers
# (engine/sources/cfbd.parse_advanced): no defender files and no
# charting exist for college, so the scan is the units, the mismatches
# and a read on every player with a prop. NOT opponent-adjusted — CFBD's
# season table is raw, and a schedule of cupcakes flatters a unit; the
# page says so. Blended with last season by plays, like the NFL's.

#: Plays of last season a college rating leans on: about four games.
CFB_PRIOR_PLAYS = 280.0
#: A college game's plays, one side, as `cfb_ratings` counts games.
CFB_PLAYS_PER_GAME = 70.0

#: Each college unit's sense, from the OFFENCE's point of view.
CFB_UNITS = {"overall": True, "passing": True, "rushing": True, "success": True,
             "explosive": True, "havoc": False, "line": True, "stuff": False}


def cfb_ratings(current: dict, prior: dict | None = None) -> dict:
    """``{team: {"games", "blend", "off": {unit: {"value","rank"}}, "def"}}``
    from `parse_advanced` shapes keyed by the board's own team keys."""
    prior = prior or {}
    teams = sorted(current or prior)
    out: dict = {}
    for t in teams:
        c, p = (current or {}).get(t) or {}, prior.get(t) or {}
        plays = float(c.get("plays") or 0.0)
        # This season leads from two games on, last season stays in —
        # CURRENT_LEADS_GAMES and CURRENT_SHARE, in plays.
        w = season_share(plays, bool(p), leads_at=CURRENT_LEADS_GAMES * CFB_PLAYS_PER_GAME,
                         prior_n=CFB_PRIOR_PLAYS)
        # `games` here is plays over 70, a weight's yardstick and not a
        # count: said as one it read "8 games" for Ball State, Ohio, Kent
        # State and Miami (OH), who had played 11, 11, 11 and 12
        # (2026-11-18). `basis` tells the card to say the split, not it.
        out[t] = {"games": round(plays / CFB_PLAYS_PER_GAME) if plays else 0, "blend": round(w, 2),
                  "basis": "plays"}
        for side in ("off", "def"):
            vals = {}
            for u in CFB_UNITS:
                a, b = (c.get(side) or {}).get(u), (p.get(side) or {}).get(u)
                vals[u] = a if b is None else b if a is None else w * a + (1 - w) * b
            out[t][side] = vals
    for side in ("off", "def"):
        for u, higher in CFB_UNITS.items():
            good_high = higher if side == "off" else not higher
            have = sorted(((t, out[t][side][u]) for t in teams if out[t][side][u] is not None),
                          key=lambda tv: -tv[1] if good_high else tv[1])
            ranks = {t: i + 1 for i, (t, _) in enumerate(have)}
            for t in teams:
                v = out[t][side][u]
                out[t][side][u] = {"value": None if v is None else round(v, 4), "rank": ranks.get(t)}
    _stamp_now_ranks(out, {t: {side: ((current or {}).get(t) or {}).get(side) or {}
                               for side in ("off", "def")} for t in teams},
                     CFB_UNITS, lambda u: CFB_UNITS[u])
    return out


def cfb_chances(current: dict, prior: dict | None = None) -> dict:
    """``{team: {"off", "def", "off_rel", "def_rel", "what"}}`` — scoring
    chances a game (drives reaching the opponent's 40) each offence had and
    each defence allowed, blended with last season by plays the way the
    unit ratings are, each against the league. College's red-zone trips
    (engine/redzone is the NFL's, from play-by-play college does not have).
    Raw, not opponent-adjusted, like the rest of the college scan."""
    prior = prior or {}
    per: dict = {}
    for t in sorted(set(current or {}) | set(prior)):
        c = ((current or {}).get(t) or {}).get("chances") or {}
        p = (prior.get(t) or {}).get("chances") or {}
        row = {}
        for side in ("off", "def"):
            cs, ps = c.get(side) or {}, p.get(side) or {}
            def rate(s):
                opps, plays = s.get("opps"), s.get("plays")
                return None if opps is None or not plays else opps / (plays / CFB_PLAYS_PER_GAME)
            a, b = rate(cs), rate(ps)
            plays = float(cs.get("plays") or 0.0)
            w = season_share(plays, b is not None, leads_at=CURRENT_LEADS_GAMES * CFB_PLAYS_PER_GAME,
                             prior_n=CFB_PRIOR_PLAYS)
            v = a if b is None else b if a is None else w * a + (1 - w) * b
            if v is not None:
                row[side] = round(v, 2)
        if row:
            per[t] = row
    out: dict = {}
    for side in ("off", "def"):
        vals = [r[side] for r in per.values() if side in r]
        mean = sum(vals) / len(vals) if vals else 0.0
        for t, r in per.items():
            if side in r and mean:
                o = out.setdefault(t, {"what": "scoring chances"})
                o[side] = r[side]
                o[f"{side}_rel"] = round(r[side] / mean - 1.0, 3)
    return out


def cfb_usage(conn, season: int) -> dict:
    """``{(team, key): usage}`` for the college scan, from the touchdown
    board's own blended usage table (engine/cfb/tds.merged_usage): carries
    and catches a game, the share of the team's carries, and the share of
    its CATCHES — college box scores log no targets, so the receiving share
    is said as catches (``share_of``) and never passed off as targets."""
    from .cfb.tds import merged_usage, role_of, volume_rows
    _season, usage, why = merged_usage(conn, int(season))
    out: dict = {}
    for team, players in (usage or {}).items():
        # Once the team has played, last season's men with no game yet
        # (mostly graduates) are neither listed nor counted in its shares
        # (cfb.tds.volume_rows, USAGE_PRIOR_GAMES).
        rows = volume_rows(players, why, team)
        car = sum(float(u.get("carries") or 0) for u in rows) or 0.0
        rec = sum(float(u.get("receptions") or 0) for u in rows) or 0.0
        listed = {id(u) for u in rows}
        for _norm, u in players.items():
            name = u.get("player") or ""
            if not name or id(u) not in listed:
                continue
            out[(team, _key(name))] = {
                "name": name, "position": role_of(u), "games": int(u.get("games") or 0),
                "carries_pg": round(float(u.get("carries") or 0), 1),
                "carry_share": round(float(u.get("carries") or 0) / car, 3) if car else 0.0,
                "rec_pg": round(float(u.get("receptions") or 0), 1),
                "tgt_share": round(float(u.get("receptions") or 0) / rec, 3) if rec else 0.0,
                "share_of": "catches",
                "rec_yds_pg": round(float(u.get("rec_yds") or 0), 1),
                "rush_yds_pg": round(float(u.get("rush_yds") or 0), 1)}
    return out


def attach_cfb(out: dict, season: int, resolve, fetch=None, usage: dict | None = None,
               watch: list | None = None, injuries: list | None = None, allowed: dict | None = None) -> int:
    """Hang a ``scan`` on every game of a college board; the reads ride
    in ``scan_reads`` like the NFL's. ``resolve`` maps CFBD's school name
    to the board's team key (cfbdata.resolve_team). Returns games scanned;
    no key or no answer scans nothing and says so to the caller.
    ``allowed`` (engine/cfb/defense.ratings) is what each defence gives up
    to each position: said on every read (step AHO), never counted."""
    if fetch is None:
        from .sources.cfbd import fetch_advanced as fetch
    # WHAT CFBD ANSWERED, ON THE BOARD (2026-11-24): on 24 November no college game carried a scan and nothing said
    # why: a missing key, a refused one and a spent month all read as nothing. `scan_census` says each season's
    # answer (the error's own words, never the key) and how many games were scanned.
    why: dict = {}
    census = out.setdefault("scan_census", {})

    def keyed(year):
        try:
            raw = fetch(year)
        except Exception as exc:                             # noqa: BLE001
            why[str(year)] = f"{type(exc).__name__}: {str(exc)[:200]}"
            return {}
        got = {}
        for school, v in (raw or {}).items():
            k = resolve(school)
            if k:
                got[k] = v
        why[str(year)] = f"{len(got)} of {len(raw or {})} schools read"
        return got
    cur, pri = keyed(int(season)), keyed(int(season) - 1)
    census.update(cfbd=why, games=len(out.get("games") or []), scanned=0)
    if not cur and not pri:
        return 0
    ratings = cfb_ratings(cur, pri)
    chances = cfb_chances(cur, pri)
    reads = out.setdefault("scan_reads", {})
    props = list(out.get("recommendations") or [])
    n = 0
    for gd in out.get("games") or []:
        home, away = gd.get("home"), gd.get("away")
        if home not in ratings or away not in ratings:
            continue
        gprops = [r for r in props if r.get("team") in (home, away)
                  and (r.get("opponent") in (home, away) or not r.get("opponent"))]
        pts, words = implied_points_row(gd)
        scan = scan_game(home, away, ratings=ratings, charts={}, defenders_now={},
                         props=gprops, opponent_adjusted=False, usage=usage or {},
                         injuries=[i for i in injuries or [] if getattr(i, "team", "") in (home, away)],
                         shown_allowed=allowed,
                         pulled=gd.get("pulled_players") or [], weather=gd.get("weather"),
                         points=pts, line_words=words)
        reads[f"{away}@{home}"] = {"players": scan.pop("players"),
                                   "microscope": scan.pop("microscope")}
        # THE SAME FURNITURE THE NFL SCAN CARRIES (Ethan, 2026-09-26: "we
        # want college football and NFL to be on the same level"): how many
        # teams a rank is out of, and the scoring chances each side gets and
        # gives — the touchdown matchup and the scenarios read both.
        scan["n_teams"] = len(ratings)
        rz = {t: chances[t] for t in (home, away) if t in chances}
        if rz:
            scan["redzone"] = rz
        gd["scan"] = scan
        n += 1
    census.update(rated=len(ratings), scanned=n)
    # Every read gets his touchdown chance and price, from the WHOLE ranked
    # scorer list (the page's shelf is sliced later), as attach_nfl does.
    stamp_touchdowns(reads, {"long_shots": out.get("long_shots") or [],
                             "longshot_watch": watch if watch is not None else out.get("longshot_watch") or []})
    # Duke's back at Miami (engine/readlogic rule 3): tough for yards, and
    # still the man Duke's touchdowns go through.
    from .readlogic import mark_scorers
    mark_scorers(reads)
    return n


def backfill(seasons, conn=None) -> dict:
    """Fold whole seasons of play-by-play into ``team_units`` — once for
    last season (the Tuesday refresh keeps this one current). One read
    of each file; ``{season: rows}``."""
    from . import db
    from .sources.nflpbp import load_pbp_rows
    from .sources.nflunits import Units, UNIT_COLS
    conn = conn or db.connect()
    out = {}
    for yr in seasons:
        u = Units()
        for r in load_pbp_rows(int(yr), columns=UNIT_COLS):
            u.add(r)
        out[int(yr)] = db.upsert_team_units(conn, u.rows(int(yr)))
        conn.commit()
    return out


def _main(argv) -> int:
    """``python3 -m engine.gamescan backfill 2025 2026`` · ``show 2026 3 ATL GB``"""
    if len(argv) >= 2 and argv[0] == "backfill":
        for yr, n in backfill([int(a) for a in argv[1:]]).items():
            print(f"  {yr}: {n:,} team-week unit rows")
        return 0
    if len(argv) == 5 and argv[0] == "show":
        from . import db
        season, week, a, b = int(argv[1]), int(argv[2]), argv[3].upper(), argv[4].upper()
        from .teamchange import nfl_changes
        r = unit_ratings(db.connect(), season, before_week=week,
                         changes=nfl_changes(season, before_week=week))
        if not r:
            print("  no unit rows yet — run: python3 -m engine.gamescan backfill "
                  f"{season - 1} {season}")
            return 1
        for t in (a, b):
            x = r.get(t) or {}
            print(f"  {t}  games {x.get('games')}  this season {int((x.get('blend') or 0) * 100)}%")
            for side, why in (x.get("changed") or {}).items():
                print(f"    {side} leans {int((x.get(f'blend_{side}') or 0) * 100)}% this season: {'; '.join(why)}")
            for side in ("off", "def"):
                print(f"    {side}: " + "  ".join(f"{u} {v['rank']}" for u, v in (x.get(side) or {}).items()))
        for e in unit_edges(a, b, r) + unit_edges(b, a, r):
            if abs(e["gap"]) >= EDGE_GAP:
                print(f"  edge: {e['off']} {e['label']} {e['off_rank']} vs {e['def']} {e['def_rank']} ({e['gap']:+d})")
        return 0
    print(_main.__doc__)
    return 2


if __name__ == "__main__":
    import sys
    raise SystemExit(_main(sys.argv[1:]))
