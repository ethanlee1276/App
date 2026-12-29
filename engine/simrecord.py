"""The Sim Game's record: each game's last pregame simulation, graded against what happened.

Ethan, 2026-12-01: "we need to add in a record for the simulated games and record all that data too too see
what we get right and wrong and make sure our sims are learning too get better and more accurate".

A game's simulation file is kept as it stood at kickoff (simgame_build: a game under way or over is never
played again), so the record grades the pregame game, never one fitted to the result. One row a game:

  * the game: who the sim made the favourite and how sure it was (a Brier score on the winner, the cover
    and the total), how far its average margin and total were from the final, and where the final fell in
    the sim's own spread of margins and totals (``pit``: the share of simulated games below it; over many
    games these spread evenly from 0 to 1 when the sim's spread of outcomes is the right width);
  * each player's simulated range beside his real line: inside the 10th-90th band or not (eight in ten
    should be), and how far the median and the average were;
  * each touchdown chance, each of our picks and each posted parlay the file counted, graded: the share
    of simulated games that came in beside what really happened, so the sim's counts can be measured
    against our own chances.

``summary`` rolls the rows up for the page and for `engine/simfit`, which fits the engine's shapes to them.
Pure functions here; simrecord_build.py reads the files, the finals and the box scores.
"""

from __future__ import annotations

import re
from statistics import NormalDist

from . import simgame as S

#: A player's lines the record grades (engine/simgame STAT_NAMES), named as the game logs name them.
GRADED = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rush_td",
          "targets", "receptions", "rec_yds", "rec_td")
#: The volumes and yards the summary reads a player's band on (the touchdowns and turnovers are counts of
#: a few, whose 10th-90th band is mostly a single number and says little about its width).
BAND_STATS = ("pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds", "targets", "receptions", "rec_yds")
#: STATS A LEAGUE'S GAME LOGS DO NOT CARRY, SO A LINE IN THEM IS NOT A ZERO (15 December 2026). College box scores
#: name no targets (engine/cfb/lineup: "with NFL targets and snap counts, and college logs neither"), which is why
#: the board's own college inputs take them from the route chart's table instead, or from a man's catches over the
#: league's catch rate (engine/simgameboard._cfb_rows, CFB_CATCH). The record graded them against a log holding
#: none, so `float(got.get("targets") or 0.0)` made every college receiver's real targets a nought: on 15 December
#: the live site's check read the CFB sims "leaning off" on RB, TE and WR targets over 151 lines — sims 1.08, 1.64
#: and 3.39 against a real 0.00 no receiver has ever had — and that noise sat on top of the finding under it, the
#: league's passing volume running at about half the real. A stat named here is left ungraded for that league, as
#: baseball's are by the rule below (`mlb`: its logs carry the markets a man's props were built on).
NO_LOG = {"cfb": ("targets",)}

#: A board market's stats, summed (engine/simgame PROP_STATS), by the names the logs carry.
MARKET_STATS = {"pass_yds": ("pass_yds",), "pass_att": ("pass_att",), "pass_cmp": ("pass_cmp",),
                "pass_td": ("pass_td",), "pass_int": ("pass_int",), "receptions": ("receptions",),
                "rec_yds": ("rec_yds",), "rush_att": ("rush_att",), "rush_yds": ("rush_yds",),
                "rush_rec_yds": ("rush_yds", "rec_yds"), "pass_rush_yds": ("pass_yds", "rush_yds"),
                "anytime_td": ("rush_td", "rec_td")}
#: HOCKEY'S (engine/simrink, 2026-12-02): a skater's goals, assists, points, shots on goal, blocks, power-play goals,
#: penalty minutes and minutes, a goalie's saves, shots and goals against, as the NHL logs name them; the band read on
#: the shots, blocks, saves and minutes; the board's markets (an anytime goal: one or more).
GRADED += ("goals", "assists", "points", "sog", "blocks", "ppg", "pim", "toi", "saves", "shots_against",
           "goals_against")
BAND_STATS += ("sog", "blocks", "saves", "shots_against", "toi")
MARKET_STATS.update({"sog": ("sog",), "goals": ("goals",), "assists": ("assists",), "points": ("points",),
                     "blocks": ("blocks",), "saves": ("saves",), "anytime_goal": ("goals",),
                     "goals_against": ("goals_against",), "shots_against": ("shots_against",)})
#: BASKETBALL'S (engine/simcourt, 2026-12-02): a player's minutes, points, rebounds, assists, threes, steals,
#: blocks and turnovers, as the NBA logs name them; the band read on the minutes, points, rebounds and assists; the
#: board's markets (its combos the sums of their parts).
GRADED += ("min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov")
BAND_STATS += ("min", "pts", "reb", "ast")
MARKET_STATS.update({"pts": ("pts",), "reb": ("reb",), "ast": ("ast",), "fg3m": ("fg3m",), "stl": ("stl",),
                     "blk": ("blk",), "tov": ("tov",), "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"),
                     "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast")})
#: BASEBALL'S (engine/simdiamond, 2026-12-02): only what the MLB logs carry of a game (engine/ingest MLB_BOX_MARKETS):
#: a hitter's hits, total bases, home runs and plate appearances, a pitcher's outs and strikeouts. A simulated line
#: the logs do not carry (a hitter's walks or runs, a pitcher's earned runs) is never graded, as a missing number
#: would read as a zero. The band is read on the total bases, the plate appearances, the outs and the strikeouts.
MLB_GRADED = ("hits", "total_bases", "home_runs", "pa", "outs", "strikeouts_pitched")
BAND_STATS += ("total_bases", "pa", "outs", "strikeouts_pitched")
#: A simulated line's name in the logs where the two differ: a pitcher's strikeouts are the sim's
#: strikeouts_pitched (a hitter's own are its strikeouts), the logs' strikeouts.
LOG_NAME = {"strikeouts_pitched": "strikeouts"}
MARKET_STATS.update({"hits": ("hits",), "total_bases": ("total_bases",), "home_runs": ("home_runs",),
                     "strikeouts": ("strikeouts",), "outs": ("outs",), "pitcher_outs": ("outs",)})
#: The markets a one-or-more chance is graded on.
ANYTIME = ("anytime_td", "anytime_goal")
#: A DOUBLE-DOUBLE OR A TRIPLE-DOUBLE (engine/nbadoubles, the NBA's Long Shots; simcourt.COUNTED): ten or more in two
#: (three) of these, read off the box only when its points, rebounds and assists are all there (ledger._counted_rows).
COUNTED = {"double_double": 2, "triple_double": 3}
COUNTED_STATS = ("pts", "reb", "ast", "stl", "blk")


_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _result(x: float) -> float:
    return 1.0 if x > 0 else 0.0 if x < 0 else 0.5


def _r(x, n: int = 4):
    return None if x is None else round(float(x), n)


def margin_pit(sim: dict, margin: int) -> float | None:
    """The share of the simulated games whose home margin fell below the real one, half of those level
    with it (``margin_hist``: margins of -30 to 30, the ends holding everything past them)."""
    hist = sim.get("margin_hist") or []
    n = sum(hist)
    # football's margins run -30 to 30, hockey's -6 to 6 (engine/simrink), baseball's -8 to 8 (engine/simdiamond):
    # the ends hold everything past them
    half = (len(hist) - 1) // 2
    if len(hist) not in (61, 13, 17) or not n:
        return None
    m = max(-half, min(half, int(margin)))
    return round((sum(hist[:m + half]) + 0.5 * hist[m + half]) / n, 4)


def total_pit(sim: dict, total: int) -> float | None:
    """The same for the total, off its three-point buckets (a bucket's games spread evenly across it)."""
    rows = sim.get("total_hist") or []
    if rows and not isinstance(rows[0], (list, tuple)):
        # hockey's: a count for each total (0 to 12, the last holding everything past it), half of the real one's
        n = sum(rows)
        if not n:
            return None
        t = max(0, min(len(rows) - 1, int(total)))
        return round((sum(rows[:t]) + 0.5 * rows[t]) / n, 4)
    n = sum(c for _b, c in rows)
    if not n:
        return None
    below = 0.0
    for b, c in rows:
        if total >= b + 3:
            below += c
        elif total >= b:
            below += c * ((total - b) + 0.5) / 3.0
    return round(below / n, 4)


def name_key(name) -> str:
    return S.name_key(name)


def _actual(lines: dict, stats, name):
    got = lines.get(name_key(name))
    if got is None:
        return None
    return sum(float(got.get(s) or 0.0) for s in stats)


def grade_leg(leg: dict, lines: dict):
    """1 when a pick or a parlay's leg came in, 0 when it missed, 0.5 on a push; None when its player has no
    line in the box score (he did not play) or the market is not one the logs carry."""
    need = COUNTED.get(str(leg.get("market") or ""))
    if need:
        got = lines.get(name_key(leg.get("player")))
        if got is None or any(got.get(s) is None for s in COUNTED_STATS[:3]):
            return None
        tens = sum(1 for s in COUNTED_STATS if float(got.get(s) or 0.0) >= 10)
        return 1.0 if (tens >= need) != (str(leg.get("side") or "over").lower() in ("under", "no")) else 0.0
    stats = MARKET_STATS.get(str(leg.get("market") or ""))
    if not stats:
        return None
    v = _actual(lines, stats, leg.get("player"))
    if v is None:
        return None
    try:
        line = float(leg.get("line")) if leg.get("line") is not None else 0.5
    except (TypeError, ValueError):
        return None
    if leg.get("market") in ANYTIME:
        v = 1.0 if v > 0 else 0.0
    if v == line:
        return 0.5
    under = str(leg.get("side") or "over").lower() in ("under", "no")
    return 1.0 if (v < line if under else v > line) else 0.0


#: A GOALIE THE SIMS DID NOT START IS NOT GRADED ON HIS LINES (8 December 2026). A hockey side's backup plays a sim
#: game only when its starter is pulled, so his range is a reliever's: about nothing. Graded beside a real night he
#: came on in relief, or started because the sims' starter sat, it read as a save total far over his range, and a
#: pulled starter's as one under; the record's saves ran 20% under and 24% over their ranges on 55 lines, and the
#: learning step would have widened every starter's saves (a priced market) for it at 150. A goalie with a share of
#: the sims' starts (`starts`, engine/simrink) under this is left out; no book prices a backup's saves.
GOALIE_STARTS_MIN = 0.5


def grade_players(sim: dict, lines: dict) -> tuple[list, list]:
    """Each played player's simulated lines beside his real ones, and each touchdown chance beside whether he
    scored. A player with no line in the box score did not play and is left out, and so is a goalie the sims did not
    start (GOALIE_STARTS_MIN), and so is a stat the league's own logs never carry (`NO_LOG`)."""
    rows, tds = [], []
    league = str(sim.get("league") or "nfl")
    mlb = league == "mlb"
    graded = MLB_GRADED if mlb else GRADED
    # A STAT THE LEAGUE'S LOGS DO NOT CARRY IS NOT A ZERO (15 December 2026): college football's box scores carry no
    # targets, so every college receiver graded "0 targets" and the live check read its sims as leaning off the real
    # ones (WR targets: sims 3.39, real 0 over 71 lines). Two sessions fixed it the same morning; the merge keeps the
    # league's own list (`NO_LOG`), so a pro whose line lacks a stat his league's logs carry still grades a zero, and
    # `uncarried` for the lines graded before it.
    unlogged = NO_LOG.get(league) or ()
    floor = sim.get("on_floor") or {}
    for p in sim.get("players") or []:
        got = lines.get(name_key(p.get("name")))
        if got is None:
            continue
        # a man the sims sit in some of their games: his line over the ones he gets on in, for the readings that set
        # it beside a night he played (`as_played`)
        share, played = floor.get(str(p.get("i"))) or (1.0, {})
        if p.get("pos") == "G" and p.get("starts") is not None and float(p["starts"]) < GOALIE_STARTS_MIN:
            continue
        for st, q in (p.get("lines") or {}).items():
            if st not in graded or not isinstance(q, dict):
                continue
            if mlb and LOG_NAME.get(st, st) not in got:
                # a baseball player's logs carry the markets his props were built on: one not on file is not a zero
                continue
            if LOG_NAME.get(st, st) in unlogged:
                # a stat this league's logs never carry (`NO_LOG`): an absent line is not a real nought
                continue
            row = {"name": p["name"], "side": p.get("side"), "pos": p.get("pos"), "stat": st,
                   "p10": q.get("p10"), "p50": q.get("p50"), "p90": q.get("p90"), "mean": q.get("mean"),
                   "actual": float(got.get(LOG_NAME.get(st, st)) or 0.0)}
            if p.get("target_min") is not None:
                # his minutes the sims were pulled to (engine/simcourt): the learning step reads starters and the
                # bench apart (simfit.fit_league's roles), 8 December 2026
                row["target_min"] = p["target_min"]
            if st in played:
                row["on"] = [share, *played[st]]
            rows.append(row)
        if p.get("td") is not None and p.get("pos") != "QB":
            scored = float(got.get("rush_td") or 0.0) + float(got.get("rec_td") or 0.0)
            tds.append({"name": p["name"], "side": p.get("side"), "p": p["td"], "hit": 1.0 if scored > 0 else 0.0})
        elif p.get("goal") is not None:
            # a hockey skater's chance of a goal, graded the same way
            tds.append({"name": p["name"], "side": p.get("side"), "p": p["goal"],
                        "hit": 1.0 if float(got.get("goals") or 0.0) > 0 else 0.0})
        elif p.get("homer") is not None and "home_runs" in got:
            # a hitter's chance of a home run (engine/simdiamond), graded the same way
            tds.append({"name": p["name"], "side": p.get("side"), "p": p["homer"],
                        "hit": 1.0 if float(got.get("home_runs") or 0.0) > 0 else 0.0})
        elif p.get("dd") is not None and all(got.get(s) is not None for s in COUNTED_STATS[:3]):
            # a basketball player's chance of a double-double (engine/simcourt), graded the same way (8 December 2026)
            tens = sum(1 for s in COUNTED_STATS if float(got.get(s) or 0.0) >= 10)
            tds.append({"name": p["name"], "side": p.get("side"), "p": p["dd"], "hit": 1.0 if tens >= 2 else 0.0})
    return rows, tds


def grade_defense(sim: dict, lines: dict) -> list:
    """Each defender's expected tackles (his share of his side's, times the plays the other side's runs and
    catches make, times the combined tackles a run or catch brings: as the page draws them) beside his real
    tackles. A sim from before it carried its rate reads today's."""
    out = []
    ro = sim.get("roster") or []
    rate = float(sim.get("tackle_rate") or S.TACKLES_PER_PLAY * S.LISTED_TACKLES)
    for side, defs in enumerate(sim.get("defense") or []):
        tot = sum(float(d[1]) for d in defs) or 0.0
        if not tot:
            continue
        opp = [p for p in sim.get("players") or [] if p.get("side") != side]
        plays = sum(float(((p.get("lines") or {}).get(s) or {}).get("mean") or 0.0)
                    for p in opp for s in ("rush_att", "receptions"))
        for d in defs:
            if not (0 <= int(d[0]) < len(ro)):
                continue
            got = lines.get(name_key(ro[int(d[0])][0]))
            if got is None:
                continue
            out.append({"name": ro[int(d[0])][0], "side": side,
                        "expect": round(float(d[1]) / tot * plays * rate, 2),
                        "actual": float(got.get("tackles_ast") or 0.0)})
    return out


def unplayed_minutes(sim: dict, lines: dict) -> dict:
    """``{side: [men, minutes]}``: the men a basketball game's sims gave minutes (their mean) who have no line in the
    box score, so did not play, and those minutes, by side; {} for a game whose players carry no minutes line. The
    graded lines are the men who played, so minutes the sims spread to men who sat run every graded line low
    (college basketball's record ran over its ranges, 8 December 2026: simfit's `unplayed` says by how much). Where
    the sims kept who gets on (``on_floor``), a third number: the minutes a right sim gives men who then sit, each
    man's times the share of the sims he sits out. Only what runs over it is the sims' own (29 December 2026)."""
    out: dict = {}
    floor = sim.get("on_floor")
    for p in sim.get("players") or []:
        q = (p.get("lines") or {}).get("min")
        if not isinstance(q, dict):
            continue
        v = q.get("mean") if q.get("mean") is not None else q.get("p50")
        if v is None:
            continue
        o = out.setdefault(str(p.get("side") or ""), [0, 0.0, 0.0] if floor else [0, 0.0])
        if floor:
            o[2] += float(v) * (1.0 - (floor.get(str(p.get("i"))) or (1.0,))[0])
        if lines.get(name_key(p.get("name"))) is None:
            o[0] += 1
            o[1] = round(o[1] + float(v), 1)
    return {side: o[:2] + [round(x, 1) for x in o[2:]] for side, o in out.items()}


def grade_game(sim: dict, final: dict, lines: dict | None = None, key: str = "") -> dict:
    """A finished game's row. ``final``: {"away": points, "home": points}; ``lines``: {name_key(player):
    {market: value}} off the game's box score, both clubs (None while it has not landed: the game's own
    numbers are graded first, the players when their lines arrive)."""
    a, h = int(final["away"]), int(final["home"])
    margin, total = h - a, a + h
    sp, tl = float(sim.get("spread") or 0.0), float(sim.get("total") or 0.0)
    pw = float(sim.get("p_home_win") or 0.5)
    pc, po = float(sim.get("p_home_cover") or 0.5), float(sim.get("p_over") or 0.5)
    won, cov, over = _result(margin), _result(margin + sp), _result(total - tl)
    pts = sim.get("points") or {}
    med = sim.get("median") or {}
    sim_margin = float(pts.get("home") or 0.0) - float(pts.get("away") or 0.0)
    row = {
        "key": key, "date": sim.get("date"), "away": sim.get("away"), "home": sim.get("home"), "spread": sp,
        "total": tl, "version": sim.get("version"), "trials": sim.get("trials"), "built_at": sim.get("built_at"),
        "final": {"away": a, "home": h},
        "sim": {"p_home_win": _r(pw), "p_home_cover": _r(pc), "p_over": _r(po),
                "points": {"away": _r(pts.get("away"), 2), "home": _r(pts.get("home"), 2)},
                "median": {k: med.get(k) for k in ("away", "home", "margin", "total")},
                "margin_sd": sim.get("margin_sd")},
        # the winner the sim made the favourite came in (None on a tie), and the Brier scores
        "winner": None if margin == 0 else (pw >= 0.5) == (margin > 0),
        "brier": {"win": _r((pw - won) ** 2), "cover": None if cov == 0.5 else _r((pc - cov) ** 2),
                  "over": None if over == 0.5 else _r((po - over) ** 2)},
        "err": {"margin": _r(sim_margin - margin, 2),
                "total": _r(float(pts.get("home") or 0.0) + float(pts.get("away") or 0.0) - total, 2),
                "typical_margin": None if med.get("margin") is None else int(med["margin"]) - margin,
                "typical_total": None if med.get("total") is None else int(med["total"]) - total},
        "pit": {"margin": margin_pit(sim, margin), "total": total_pit(sim, total)},
        # the stretch the players' ranges were shown with (engine/simfit), so the next fit reads them unstretched
        "fit": dict(sim.get("fit") or {}),
    }
    if lines:
        players, tds = grade_players(sim, lines)
        row["players"], row["tds"] = players, tds
        gone = unplayed_minutes(sim, lines)
        if gone:
            row["unplayed"] = gone
        row["defense"] = grade_defense(sim, lines)
        props = []
        for pr in sim.get("props") or []:
            g = grade_leg(pr, lines)
            if g is not None:
                # the price and whether the game's likeliest script is a losing one for it (engine/losepaths, from 9
                # December 2026) are kept for H20's read (engine/losepathread)
                props.append({k: pr.get(k) for k in ("player", "market", "side", "line", "hit_prob", "hit", "push",
                                                     "kind", "odds", "against_likeliest")} | {"result": g})
        row["props"] = props
        # the one-story tickets, graded as a book settles a parlay: a missed leg loses it, a pushed one drops out, and
        # every leg pushed is no result (H21, engine/storyread)
        story = []
        for t in (sim.get("story") or {}).get("tickets") or []:
            res = [grade_leg(leg, lines) for leg in t.get("legs") or []]
            if not res or any(r is None for r in res):
                continue
            result = 0.0 if 0.0 in res else 1.0 if 1.0 in res else None
            story.append({"n": t.get("n"), "joint": t.get("joint"), "in_script": t.get("in_script"),
                          "apart": t.get("apart"), "result": result})
        if story:
            row["story"] = story
        parlays = []
        for t in sim.get("parlays") or []:
            res = [grade_leg(l, lines) for l in t.get("legs") or []]
            if not res or any(r is None for r in res):
                continue
            # a pushed leg drops out, as a book settles it; every leg pushed is no result
            live = [r for r in res if r != 0.5]
            won = None if not live else float(all(r == 1.0 for r in live))
            parlays.append({"kind": t.get("kind"), "n": t.get("n"), "joint": t.get("joint"), "hit": t.get("hit"),
                            "apart": t.get("apart"), "result": won})
        row["parlays"] = parlays
        # THE BUILDER'S LINKED PAIRS (2026-12-02): did the two legs the sims said ride together come in together?
        # A pair with a leg the box score cannot grade, or a pushed leg, is no result.
        linked = []
        for pr in sim.get("pair_legs") or []:
            ra, rb = grade_leg(pr.get("a") or {}, lines), grade_leg(pr.get("b") or {}, lines)
            if ra is None or rb is None or 0.5 in (ra, rb):
                continue
            linked.append({"together": pr.get("together"), "apart": pr.get("apart"),
                           "result": float(ra == 1.0 and rb == 1.0)})
        row["linked"] = linked
    row["shown"] = {k: [int(v[0]), int(v[1])] for k, v in (sim.get("shown") or {}).items()
                    if isinstance(v, (list, tuple)) and len(v) == 2}
    # the sims' own odds on each score shown (simgame.score_odds) and on their likeliest scores (_likely_p)
    row["odds"] = {k: [float(v[0]), float(v[1])] for k, v in (sim.get("score_odds") or {}).items()
                   if isinstance(v, (list, tuple)) and len(v) == 2}
    row["likely_p"] = _likely_p(sim)
    # and each likeliest score's own chance, so the every-score count can add a game's chances once a score
    row["likely_ps"] = _likely_ps(sim)
    # and what the other tiles should come to: one of the scores shown hit or close, the typical game's miss
    row["exp"] = _exp_of(sim)
    t = _typical(row)
    if t is not None:
        # the typical game's own miss on the margin and the total (the one typical score)
        row["err"]["typical_margin"] = (t[1] - t[0]) - margin
        row["err"]["typical_total"] = (t[0] + t[1]) - total
    row["likely"] = [[int(f[0]), int(f[1])] for f in (sim.get("finals") or [])[:LIKELY_SHOWN]
                     if isinstance(f, (list, tuple)) and len(f) >= 2]
    return row


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def scores(summary_doc: dict | None) -> dict:
    """The record's headline scores for the heartbeat (simgame_build.note_pass, simgameboard.STATE_KEYS), numbers only:
    the graded games and, where there are any, the sims' Brier score beside ours on the same graded picks [picks,
    sims, ours], on our posted parlays [tickets, sims, ours, the legs apart] and on the builder's linked pairs [pairs,
    the sims' together, the legs apart]. Read off the public heartbeat, it says whether the sims have begun to beat
    our number before anything could move on it. {} when nothing is graded."""
    s = summary_doc or {}
    if not s.get("games"):
        return {}
    out = {"games": s.get("games")}
    p, t, lk = s.get("props") or {}, s.get("parlays") or {}, s.get("linked") or {}
    if p.get("scored") and p.get("brier_sim") is not None and p.get("brier_ours") is not None:
        out["props"] = [p["scored"], p["brier_sim"], p["brier_ours"]]
    if t.get("scored") and t.get("brier_sim") is not None:
        out["parlays"] = [t["scored"], t.get("brier_sim"), t.get("brier_ours"), t.get("brier_apart")]
    if lk.get("n") and lk.get("brier_together") is not None:
        out["linked"] = [lk["n"], lk["brier_together"], lk.get("brier_apart")]
    # the final score tracker (8 December): [games, called exactly by our final, by one of every score shown, close]
    sc = s.get("score") or {}
    ev = sc.get("every") or {}
    if ev.get("n"):
        out["finals"] = [ev["n"], sc.get("exact"), ev.get("exact"), ev.get("close")]
    return out


#: THE FINAL SCORE TRACKER (3 December 2026; Ethan: "I want too specifically have a final score tracker for all sport so
#: we can see if we ever get the final score right"). Each graded game's typical score (the sims' median of each side)
#: against the real final: right to the point, both sides within each league's CLOSE of it, the winner, and the miss.
#: CLOSE is about a third of a side's game-to-game spread: a field goal in football, a basket and a half in basketball,
#: a goal or a run.
SCORE_CLOSE = S.SCORE_CLOSE
#: The game page lists this many of the sims' likeliest final scores (simgame.js: ``sim.finals.slice(0, 6)``).
LIKELY_SHOWN = 6
#: THE TRACKER GAME BY GAME (7 December 2026; Ethan: "you should be able too click on all of these and it shows all the
#: scores it missed and what the scores actually were"). The newest SCORE_GAMES graded games, each with its real final,
#: its typical score, every sim game its page showed and its likeliest scores, so each tile and each kind of sim game
#: on the page opens on its own games (simgame.js scoreTrackHTML).
SCORE_GAMES = 100


def _score_games(rows: list) -> list:
    """The graded games as the tracker lists them, newest first (``rows`` come so), at most SCORE_GAMES: each
    ``{"d": date, "a": away, "h": home, "f": [away, home] the real final, "t": the typical score, "s": {kind: [away,
    home]} each sim game shown}``, a part the game was not graded with left out."""
    out = []
    for r in rows:
        f = r.get("final") or {}
        try:
            g = {"d": r.get("date"), "a": r.get("away"), "h": r.get("home"), "f": [int(f["away"]), int(f["home"])]}
        except (KeyError, TypeError, ValueError):
            continue
        t = _typical(r)
        if t is not None:
            g["t"] = t
        odds = {str(k): [round(float(v[0]), 4), round(float(v[1]), 4)] for k, v in sorted((r.get("odds") or {}).items())
                if isinstance(v, (list, tuple)) and len(v) == 2}
        if odds:
            g["o"] = odds
        shown = {str(k): [int(v[0]), int(v[1])] for k, v in sorted((r.get("shown") or {}).items())
                 if isinstance(v, (list, tuple)) and len(v) == 2}
        if shown:
            g["s"] = shown
        out.append(g)
        if len(out) >= SCORE_GAMES:
            break
    return out


def shown_finals(doc: dict) -> dict:
    """Each game the page plays (its kinds: the typical game, the upset, the nail-biter...) and its final score,
    ``{kind: [away, home]}``."""
    out = {}
    for kind, g in (doc.get("replays") or {}).items():
        try:
            out[kind] = [int(g["away"]), int(g["home"])]
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _typical(r: dict):
    """ONE TYPICAL SCORE (7 December 2026; Ethan: "the typical score we say we recommended is different from the
    typical score the sim produces"). A graded game's typical score is the final of the typical game its page played
    (its "shown" typical, kept since 3 December), the score the list's card and the game's page say; each side's own
    median, which no one game need ever score, only for a game kept before. ``[away, home]`` or None."""
    t = (r.get("shown") or {}).get("typical")
    if isinstance(t, (list, tuple)) and len(t) == 2:
        try:
            return [int(t[0]), int(t[1])]
        except (TypeError, ValueError):
            pass
    m = (r.get("sim") or {}).get("median") or r.get("typical") or {}
    try:
        return [int(m["away"]), int(m["home"])]
    except (KeyError, TypeError, ValueError):
        return None


def _exp_of(sim: dict) -> dict:
    """The sims' own expectations for the tiles a game's odds do not cover (simgame.score_expect): ``{"any": [exact,
    close], "miss": points}``, a part the file did not carry left out."""
    e = sim.get("score_exp") or {}
    out = {}
    a = e.get("any") if isinstance(e, dict) else None
    if isinstance(a, (list, tuple)) and len(a) == 2:
        try:
            out["any"] = [float(a[0]), float(a[1])]
        except (TypeError, ValueError):
            pass
    m = e.get("miss") if isinstance(e, dict) else None
    if isinstance(m, (int, float)) and not isinstance(m, bool):
        out["miss"] = float(m)
    return out


def _likely_p(sim: dict):
    """How often the sims' own games ended on one of the LIKELY_SHOWN likeliest scores (their counts over the games
    played): what the likeliest-scores tile should come to. None where the counts were not kept."""
    try:
        n = int(sim.get("trials") or 0)
        got = [int(f[2]) for f in (sim.get("finals") or [])[:LIKELY_SHOWN]
               if isinstance(f, (list, tuple)) and len(f) >= 3]
    except (TypeError, ValueError):
        return None
    return round(sum(got) / n, 4) if n and got else None


def _likely_ps(sim: dict):
    """Each of the LIKELY_SHOWN likeliest scores' own chance in the sims' games (its count over the games played), in
    the list's order: what the every-score count adds for a score no sim game shown carries. None where the counts were
    not kept."""
    try:
        n = int(sim.get("trials") or 0)
        got = [int(f[2]) for f in (sim.get("finals") or [])[:LIKELY_SHOWN]
               if isinstance(f, (list, tuple)) and len(f) >= 3]
    except (TypeError, ValueError):
        return None
    return [round(c / n, 6) for c in got] if n and got else None


#: THE SIM GAMES' SCORES, NOT THE LIKELIEST LIST (9 December 2026; the owner, over the Sim Games record: "we shouldn't
#: have so many likley scores on top of all of our sim scores, that's too many, obv we will win one of them so get rid
#: of 'our 6 likliest' and just keep the regular sim game scores"). Six likeliest finals beside every sim game's score
#: made a game "called" whenever any of a dozen scores landed: hockey's count read 24 of 51 games called exactly with
#: our final right in 2. The record counts our final and each sim game its page played; the six likeliest finals stay
#: on each game's page as the sims' spread of finals and on each graded game's row, and are counted nowhere.
def game_scores(r: dict) -> list:
    """Every sim game's final score a graded game's page showed, ``[(source, [away, home]), ...]``: our final first
    (``typical``, the typical game's), then each other sim game its page played (``upset``, ``defense``,
    ``blowout``...)."""
    out = []
    t = _typical(r)
    if t is not None:
        out.append(("typical", t))
    for k, v in sorted((r.get("shown") or {}).items()):
        if k == "typical" or not (isinstance(v, (list, tuple)) and len(v) == 2):
            continue
        try:
            out.append((str(k), [int(v[0]), int(v[1])]))
        except (TypeError, ValueError):
            continue
    return out


def called_by(r: dict, within: int):
    """``(exact, close)``: the sources (game_scores) whose score was the real final, and those with both teams within
    ``within`` of it, each source once in the page's order; None before the final is in or where the game showed no
    score."""
    f = r.get("final") or {}
    try:
        fa, fh = int(f["away"]), int(f["home"])
    except (KeyError, TypeError, ValueError):
        return None
    scores = game_scores(r)
    if not scores:
        return None
    exact = list(dict.fromkeys(src for src, (a, h) in scores if a == fa and h == fh))
    close = list(dict.fromkeys(src for src, (a, h) in scores if abs(a - fa) <= within and abs(h - fh) <= within))
    return exact, close


def _every_p(r: dict):
    """The sims' own chance that one of the sim games' scores a game showed is its final: each distinct score's chance
    (from its odds) added, as different scores never both land. None unless every score carries one."""
    odds = r.get("odds") or {}
    chance: dict = {}
    shown = dict(r.get("shown") or {})
    t = _typical(r)
    if t is not None and "typical" not in shown:
        shown["typical"] = t
    for k, v in shown.items():
        try:
            key = (int(v[0]), int(v[1]))
        except (TypeError, ValueError, IndexError):
            continue
        o = odds.get(k)
        if isinstance(o, (list, tuple)) and len(o) == 2:
            chance[key] = float(o[0])
        else:
            chance.setdefault(key, None)
    if not chance or None in chance.values():
        return None
    return sum(chance.values())


#: EVERY FINAL SCORE WE SHOWED, ONE COUNT (8 December 2026; Ethan: "We missed the typical final score, but we did get
#: the defensive battle final score correct because I bet that and I won that ... I don't want to record just the
#: typical final score getting correct, but we need to record every single final score, and if we get any of those
#: correct"). A game is called when ANY score its page showed was the final.
def _every_score(rows: list, within: int) -> dict:
    """``{"every": {...}}`` over the graded games that showed a score: ``n`` those games, ``exact`` and ``close`` the
    games one of their scores called (to the point; both teams within ``within``): our final or another sim game's
    (the upset, the defensive battle, the blowout...); ``by`` each source's own count of
    exact calls; ``hits`` the newest games called [date, away, home, away score, home score, [sources]]; ``priced`` and
    ``exp_exact`` what the sims' own odds said the exact count would come to, over the games whose every score carries
    its chance. {} before a game is graded."""
    ev = {"n": 0, "exact": 0, "close": 0, "by": {}, "hits": []}
    exp = [0, 0.0]
    for r in rows:
        got = called_by(r, within)
        if got is None:
            continue
        exact, close = got
        ev["n"] += 1
        if exact:
            ev["exact"] += 1
            for src in exact:
                ev["by"][src] = ev["by"].get(src, 0) + 1
            f = r["final"]
            ev["hits"].append([r.get("date"), r.get("away"), r.get("home"), int(f["away"]), int(f["home"]), exact])
        if close:
            ev["close"] += 1
        p = _every_p(r)
        if p is not None:
            exp[0] += 1
            exp[1] += p
    if not ev["n"]:
        return {}
    # the rows come newest first: the newest calls
    ev["hits"] = ev["hits"][:20]
    if exp[0]:
        ev["priced"], ev["exp_exact"] = exp[0], round(exp[1], 4)
    return {"every": ev}


def score_track(rows: list, league: str = "nfl") -> dict | None:
    """``{"n", "exact", "close", "within", "side_miss", "winner", "exact_games"}`` over the graded games whose typical
    score was kept: ``exact`` both sides to the point, ``close`` both within ``within`` (SCORE_CLOSE), ``side_miss``
    the average miss on one side's score, ``winner`` the typical score's winner the real one, ``exact_games`` each
    game called to the point [date, away, home, away score, home score]. None before a game is graded."""
    within = SCORE_CLOSE.get(_sport(league), 3)
    out = {"n": 0, "exact": 0, "close": 0, "within": within, "winner": 0, "exact_games": []}
    miss = []
    # what the sims said of their own typical score, over the games that carry it (score_odds, 7 December)
    exp = [0, 0.0, 0.0]
    # and of its winner: the share of the sims' games the typical game's winner won
    wexp = [0, 0.0]
    # and of its miss on a side's score, beside the real miss over the same games (score_exp, 7 December)
    mexp = [0, 0.0, 0.0]
    for r in rows:
        f, t = r.get("final") or {}, _typical(r)
        try:
            fa, fh = int(f["away"]), int(f["home"])
        except (KeyError, TypeError, ValueError):
            continue
        if t is None:
            continue
        ta, th = t
        out["n"] += 1
        odds = (r.get("odds") or {}).get("typical")
        if isinstance(odds, (list, tuple)) and len(odds) == 2:
            exp[0] += 1
            exp[1] += float(odds[0])
            exp[2] += float(odds[1])
        p = (r.get("sim") or {}).get("p_home_win")
        if isinstance(p, (int, float)) and not isinstance(p, bool) and th != ta:
            wexp[0] += 1
            wexp[1] += float(p) if th > ta else 1.0 - float(p)
        da, dh = abs(ta - fa), abs(th - fh)
        miss += [da, dh]
        m = (r.get("exp") or {}).get("miss")
        if isinstance(m, (int, float)) and not isinstance(m, bool):
            mexp[0] += 1
            mexp[1] += float(m)
            mexp[2] += (da + dh) / 2
        if da == 0 and dh == 0:
            out["exact"] += 1
            out["exact_games"].append([r.get("date"), r.get("away"), r.get("home"), fa, fh])
        if da <= within and dh <= within:
            out["close"] += 1
        if (th > ta) == (fh > fa) and th != ta and fh != fa:
            out["winner"] += 1
    if not out["n"]:
        return None
    out["side_miss"] = round(sum(miss) / len(miss), 2)
    if exp[0]:
        out["priced"], out["exp_exact"], out["exp_close"] = exp[0], round(exp[1], 2), round(exp[2], 2)
    if wexp[0]:
        out["win_priced"], out["exp_winner"] = wexp[0], round(wexp[1], 2)
    if mexp[0]:
        # the average the sims expected over the games that carry it, and the real one over those same games
        out["miss_priced"], out["exp_miss"] = mexp[0], round(mexp[1] / mexp[0], 2)
        out["miss_of_priced"] = round(mexp[2] / mexp[0], 2)
    out.update(_every_score_shown(rows, within))
    out.update(_every_score(rows, within))
    out["games"] = _score_games(rows)
    return out


def _every_score_shown(rows: list, within: int) -> dict:
    """EVERY SCORE WE SHOW (3 December 2026; Ethan: "we show like 6 different sims so we need too be tracking every
    score we reccomend and see if we guess any of them"). Besides the typical score, a game's page plays a game of
    each kind (the typical game, the upset, the nail-biter, the shootout, the defensive battle, the blowout...).
    ``shown``: per kind, how many games it was shown in, called exactly and close; ``any_exact``/``any_close`` the
    games one of them called; ``hits`` each [date, away, home, away score, home score, kind]. The likeliest finals
    are not counted (game_scores)."""
    sh = {"n": 0, "any_exact": 0, "any_close": 0, "kinds": {}, "hits": []}
    # the sims' own chance that one of the games shown lands exactly: their scores differ, so the chances add (a score
    # two kinds share counted once); a game only where every score shown carries its odds. Since score_exp (7
    # December) a game says it itself, and its chance that one of them comes close (those overlap, so only the sims'
    # own games can count it)
    any_exp = [0, 0.0]
    close_exp = [0, 0.0]
    for r in rows:
        f = r.get("final") or {}
        try:
            fa, fh = int(f["away"]), int(f["home"])
        except (KeyError, TypeError, ValueError):
            continue
        shown = r.get("shown") or {}
        if shown:
            sh["n"] += 1
            exact = close = False
            odds = r.get("odds") or {}
            for kind, (a, h) in sorted(shown.items()):
                k = sh["kinds"].setdefault(kind, {"n": 0, "exact": 0, "close": 0})
                k["n"] += 1
                o = odds.get(kind)
                if isinstance(o, (list, tuple)) and len(o) == 2:
                    k["priced"] = k.get("priced", 0) + 1
                    k["exp_exact"] = round(k.get("exp_exact", 0.0) + float(o[0]), 4)
                    k["exp_close"] = round(k.get("exp_close", 0.0) + float(o[1]), 4)
                if a == fa and h == fh:
                    k["exact"] += 1
                    exact = True
                    sh["hits"].append([r.get("date"), r.get("away"), r.get("home"), fa, fh, kind])
                if abs(a - fa) <= within and abs(h - fh) <= within:
                    k["close"] += 1
                    close = True
            sh["any_exact"] += exact
            sh["any_close"] += close
            both = (r.get("exp") or {}).get("any")
            if isinstance(both, (list, tuple)) and len(both) == 2:
                any_exp[0] += 1
                any_exp[1] += float(both[0])
                close_exp[0] += 1
                close_exp[1] += float(both[1])
            else:
                by_score = {}
                for kind, (a, h) in shown.items():
                    o = odds.get(kind)
                    if isinstance(o, (list, tuple)) and len(o) == 2:
                        by_score[(a, h)] = float(o[0])
                    else:
                        by_score.setdefault((a, h), None)
                if by_score and None not in by_score.values():
                    any_exp[0] += 1
                    any_exp[1] += sum(by_score.values())
    out = {}
    if sh["n"]:
        sh["hits"] = sh["hits"][:20]                    # the rows come newest first: the newest
        if any_exp[0]:
            sh["priced"], sh["exp_exact"] = any_exp[0], round(any_exp[1], 4)
        if close_exp[0]:
            sh["close_priced"], sh["exp_close"] = close_exp[0], round(close_exp[1], 4)
        out["shown"] = sh
    return out


def summary(rows: list, league: str = "nfl", version=None) -> dict:
    """The record rolled up: the games (winner, Brier scores, misses, where finals fell in the sim's spread),
    the players' bands, the touchdown chances, the picks and the parlays, and the defenders' tackles. ``version``: the
    league's engine now, whose games alone say who the sims run off (`as_played`); None reads every game's."""
    games = [r for r in rows if r.get("final")]
    decided = [r for r in games if r.get("winner") is not None]
    out = {"games": len(games),
           "winner": {"right": sum(1 for r in decided if r["winner"]), "of": len(decided)},
           "brier": {k: _mean([r["brier"].get(k) for r in games]) for k in ("win", "cover", "over")},
           "abs_err": {k: _mean([abs(r["err"][k]) for r in games if r["err"].get(k) is not None])
                       for k in ("margin", "total", "typical_margin", "typical_total")},
           "bias": {k: _mean([r["err"][k] for r in games if r["err"].get(k) is not None]) for k in ("margin", "total")}}
    track = score_track(games, league)
    if track:
        out["score"] = track
    # where the finals fell in the sim's own spread: a tenth of games in each tenth when its width is right
    for k in ("margin", "total"):
        pits = [r["pit"][k] for r in games if r.get("pit", {}).get(k) is not None]
        if pits:
            deciles = [0] * 10
            for p in pits:
                deciles[min(9, int(p * 10))] += 1
            out.setdefault("pit", {})[k] = {"n": len(pits), "deciles": deciles,
                                           "inside_80": round(sum(1 for p in pits if 0.1 <= p <= 0.9) / len(pits), 4)}
    players = [p for r in games for p in r.get("players") or []]
    # a stat the box scores never carried (`uncarried`) has no band, leans nowhere and runs no man off
    skip = uncarried(players)
    if players:
        by: dict = {}
        for p in players:
            if p["stat"] not in BAND_STATS or p.get("p10") is None or p["stat"] in skip:
                continue
            b = by.setdefault(p["stat"], {"n": 0, "inside": 0, "below": 0, "above": 0, "err50": 0.0, "bias": 0.0})
            b["n"] += 1
            v = p["actual"]
            if v < p["p10"]:
                b["below"] += 1
            elif v > p["p90"]:
                b["above"] += 1
            else:
                b["inside"] += 1
            b["err50"] += abs(v - p["p50"])
            b["bias"] += float(p["mean"]) - v
        out["players"] = {s: {"n": b["n"], "inside": round(b["inside"] / b["n"], 4),
                              "below": round(b["below"] / b["n"], 4), "above": round(b["above"] / b["n"], 4),
                              "median_miss": round(b["err50"] / b["n"], 2), "bias": round(b["bias"] / b["n"], 2)}
                          for s, b in sorted(by.items()) if b["n"]}
    tds = [t for r in games for t in r.get("tds") or []]
    if tds:
        out["tds"] = {"n": len(tds), "brier": _mean([(t["p"] - t["hit"]) ** 2 for t in tds]),
                      "said": _mean([t["p"] for t in tds]), "scored": _mean([t["hit"] for t in tds])}
    props = [p for r in games for p in r.get("props") or [] if p.get("result") in (0.0, 1.0)]
    if props:
        # each one's score (Brier: the average squared miss) on the same picks, the ones both priced ("scored")
        both = [p for p in props if p.get("hit") is not None and p.get("hit_prob") is not None]
        out["props"] = {"n": len(props), "won": _mean([p["result"] for p in props]),
                        "sim": _mean([p.get("hit") for p in props]), "ours": _mean([p.get("hit_prob") for p in props]),
                        "scored": len(both),
                        "brier_sim": _mean([(float(p["hit"]) - p["result"]) ** 2 for p in both]),
                        "brier_ours": _mean([(float(p["hit_prob"]) - p["result"]) ** 2 for p in both])}
        # STAT BY STAT AND SIDE BY SIDE (2026-12-02): the same two scores on each stat's scored picks and each side's,
        # where the sims would have to beat our number before they could move a pick of that kind
        for field, key in (("market", "by_market"), ("side", "by_side")):
            groups: dict = {}
            for p in both:
                k = str(p.get(field) or "").lower()
                if k:
                    groups.setdefault(k, []).append(p)
            out["props"][key] = {k: {"n": len(ps), "won": _mean([p["result"] for p in ps]),
                                     "brier_sim": _mean([(float(p["hit"]) - p["result"]) ** 2 for p in ps]),
                                     "brier_ours": _mean([(float(p["hit_prob"]) - p["result"]) ** 2 for p in ps])}
                                 for k, ps in sorted(groups.items())}
    tickets = [t for r in games for t in r.get("parlays") or [] if t.get("result") is not None]
    if tickets:
        # the posted tickets scored the same way: the sims' share (every leg in one game), our posted chance, and
        # the legs' own shares multiplied ("apart", as if one leg said nothing of another)
        both = [t for t in tickets if None not in (t.get("hit"), t.get("joint"), t.get("apart"))]
        out["parlays"] = {"n": len(tickets), "won": _mean([t["result"] for t in tickets]),
                          "sim": _mean([t.get("hit") for t in tickets]),
                          "apart": _mean([t.get("apart") for t in tickets]),
                          "ours": _mean([t.get("joint") for t in tickets]),
                          "scored": len(both),
                          "brier_sim": _mean([(float(t["hit"]) - t["result"]) ** 2 for t in both]),
                          "brier_ours": _mean([(float(t["joint"]) - t["result"]) ** 2 for t in both]),
                          "brier_apart": _mean([(float(t["apart"]) - t["result"]) ** 2 for t in both])}
    pairs = [x for r in games for x in r.get("linked") or [] if x.get("together") is not None
             and x.get("apart") is not None]
    if pairs:
        # the builder's pairs: how often both came in, beside the sims' together and the legs apart, each scored
        out["linked"] = {"n": len(pairs), "both": _mean([x["result"] for x in pairs]),
                         "together": _mean([x["together"] for x in pairs]),
                         "apart": _mean([x["apart"] for x in pairs]),
                         "brier_together": _mean([(float(x["together"]) - x["result"]) ** 2 for x in pairs]),
                         "brier_apart": _mean([(float(x["apart"]) - x["result"]) ** 2 for x in pairs])}
    dfs = [d for r in games for d in r.get("defense") or []]
    if dfs:
        out["defense"] = {"n": len(dfs), "expect": _mean([d["expect"] for d in dfs]),
                          "actual": _mean([d["actual"] for d in dfs]),
                          "abs_err": _mean([abs(d["expect"] - d["actual"]) for d in dfs])}
    if players:
        now = as_played(games, version)
        roles = lean_by_role([p for r in now for p in r["players"] if p.get("stat") not in skip])
        if roles:
            out["lean_by_role"] = roles
        off = [x for x in _players_off_all(now) if x.get("stat") not in skip]
        if off:
            out["players_off"] = off[:OFF_KEEP]
            # how many in all, past the OFF_KEEP named, and each stat's split (`off_by_stat`): what the heartbeat can
            # carry without a name (`off_counts`)
            out["players_off_n"] = len(off)
            out["players_off_by_stat"] = off_by_stat(off)
    return out


#: WHERE THE SIMS RUN OFF A MAN'S OWN NIGHTS (14 December 2026). The owner: "there's been multiple Lions sim games
#: where it's had Jared Goff at like 6 rush attempts with like 30 rushing yards. But if you look at any of his games,
#: he's not running like that ... figure out where any other issues like that could be popping up for all sports".
#: The record graded every player's range against his real line, and rolled the lines up by stat alone: a passer's
#: carries counted in with every back's, so the stat read about right (the NFL's carries: 8.8% under the range and
#: 9.5% over it on 147 lines, 14 December) while one kind of man could run far off his own. Two readings now:
#:   * `lean_by_role`: each band stat's lean (real less simulated, the average) by position, read from ROLE_MIN_N lines;
#:   * `players_off`: each man whose simulated line ran off his real one in OFF_MIN_GAMES graded games or more, by
#:     at least his stat's OFF_FLOOR and OFF_SHARE of his line, and further than luck takes a right sim (below).
#: Numbers for the record (members') and counts for the heartbeat (`off_counts`); the live check says when there are
#: any (engine/livecheck._sims). Nothing here moves a simulation.
#:
#: WHAT A RIGHT SIM SHOWS TOO (29 December 2026). The first rule asked for twice the spread of the man's own few nights,
#: beside his average over every simulated game. Set against nights drawn from the very same sims (four games of real
#: clubs a league, two of made-up ones for hockey, 1,500 plays of each), it named 70 to 204 men and stats in a league of
#: the NBA's size (from 3 games a man to 20, when three men in ten read low on minutes), 136 to 31 in the NFL's and 88
#: to 4 in the NHL's. The health page had 70, 96 and 66 on 28 December, and they read as the sims' misses. A man's real
#: nights are the ones he played, and the average counted the sims he never got on in; and three nights close together
#: make a small spread. So:
#:   * a night is set beside the sims he gets on in (`as_played`);
#:   * the spread is the larger of his nights' own and the simulated range's (`_spreads_of`);
#:   * the bar rises with how many men and stats are read (`off_bar`), so luck alone names about OFF_LUCK in a league.
#: The same right sims: 0 to 2 named in any league. Real misses still show: with every man doing 1.6 times what the sims
#: say, 112 to 454 of the NBA's, 89 to 485 of the NFL's and 457 to 566 of the NHL's; at 1.3 times, 28 to 65, 22 to 60
#: and 7 to 20.
ROLE_MIN_N = 20

OFF_MIN_GAMES = 3
OFF_SHARE = 0.3
OFF_Z = 3.0
OFF_LUCK = 1.0
OFF_KEEP = 12
#: The 90th percentile of the standard normal: half a 10th-to-90th range in its own spreads.
_Z90 = 1.2815515655446004
#: A basketball night graded before the sims kept who got on (`on_floor`): a man whose minutes' 10th, with the learned
#: stretch taken out, is under this sat in a tenth of the sims or more. Of 205 NBA and college men the 105 who did read
#: 0.06 or less there, the other 100 3.9 or more (29 December 2026).
SAT_MIN = 1.0
#: The least gap worth a name, a stat at a time (about a third of a typical man's game-to-game spread).
OFF_FLOOR = {"pass_att": 4.0, "pass_cmp": 3.0, "pass_yds": 30.0, "rush_att": 1.5, "rush_yds": 10.0, "targets": 1.5,
             "receptions": 1.2, "rec_yds": 12.0, "sog": 0.8, "blocks": 0.6, "saves": 4.0, "shots_against": 4.0,
             "toi": 2.5, "min": 4.0, "pts": 3.0, "reb": 1.5, "ast": 1.2, "total_bases": 0.6, "pa": 0.6, "outs": 2.0,
             "strikeouts_pitched": 1.0}


#: A stat whose every graded line (ROLE_MIN_N of them or more) came out zero while the sims put it at UNCARRIED_SIM or
#: more a line on average is one the league's box scores do not carry (college football's targets), not a real run of
#: zeros: a sim right at one a line sees a zero line about a third of the time, twenty in a row about one in a billion.
#: A stat that is mostly zero in the sims as well (a power-play goal) is never read as uncarried.
UNCARRIED_SIM = 1.0


def uncarried(players: list, min_n: int = ROLE_MIN_N) -> set:
    """The stats the league's box scores do not carry, read off graded lines (UNCARRIED_SIM): graded as a zero before
    `grade_players` left such a stat out (15 December 2026: college football's targets). The record's bands, its
    leans, its men off, its page and the learned ranges (engine/simfit) leave them out. Never raises."""
    seen: dict = {}
    for p in players or []:
        if not isinstance(p, dict):
            continue
        try:
            v = float(p.get("actual"))
        except (TypeError, ValueError):
            continue
        sim = _sim_of(p)
        n = seen.setdefault(str(p.get("stat") or ""), [0, 0, 0.0, 0])
        n[0] += 1
        n[1] += 1 if v != 0 else 0
        if sim is not None:
            n[2] += sim
            n[3] += 1
    return {st for st, (n, nonzero, total, k) in seen.items()
            if st and n >= min_n and not nonzero and k and total / k >= UNCARRIED_SIM}


def _sim_of(p: dict):
    """A graded line's simulated middle: its average, else its median."""
    v = p.get("mean") if p.get("mean") is not None else p.get("p50")
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def as_played(games: list, version=None) -> list:
    """The graded games with each man's night set beside the sims he plays in, for the two readings below: his average
    and spread over the games he gets on in (``on``, engine/simcourt.on_floor) in place of those over every game. A
    basketball night from before the sims kept that is left out where he sat in a tenth of them or more (SAT_MIN), and
    a passer's where the sims did not start him (his median game throws no pass), as a goalie's is when he is graded
    (GOALIE_STARTS_MIN). ``version``: only the games that engine played, so a fixed fault is not read for weeks after.
    The rows themselves are never changed: the ranges the record shows and the sims learn from read them as they are."""
    out = []
    for r in games or []:
        if version is not None and r.get("version") != version:
            continue
        players = r.get("players") or []
        width = float((r.get("fit") or {}).get("min") or 1.0)
        away = set()
        for p in players:
            lo, mid = p.get("p10"), p.get("p50")
            if lo is None or mid is None or p.get("on"):
                continue
            if p.get("stat") == "min":
                sat = float(lo) <= 0 or float(mid) - (float(mid) - float(lo)) / width < SAT_MIN
            else:
                sat = p.get("stat") == "pass_att" and p.get("pos") == "QB" and float(mid) <= 0
            if sat:
                away.add((p.get("name"), p.get("side")))
        out.append(dict(r, players=[dict(p, mean=p["on"][1], sd=p["on"][2]) if p.get("on") else p
                                    for p in players if (p.get("name"), p.get("side")) not in away]))
    return out


def _spreads_of(p: dict) -> tuple:
    """A graded line's simulated spread for a real line under it and for one over it: its own where kept
    (`as_played`), else its 10th to 90th as a normal's, or that side's half of it where it is the longer (a receiver's
    yards run further over his middle than under it)."""
    try:
        if p.get("sd") is not None:
            return float(p["sd"]), float(p["sd"])
        lo, mid, hi = float(p["p10"]), float(p["p50"]), float(p["p90"])
    except (KeyError, TypeError, ValueError):
        return 0.0, 0.0
    whole = (hi - lo) / (2 * _Z90)
    return max(whole, (mid - lo) / _Z90), max(whole, (hi - mid) / _Z90)


def off_bar(read: int) -> float:
    """How many spreads off a man has to be to be named, with ``read`` men and stats read: the point luck passes about
    OFF_LUCK times in that many (3.4 at the NBA's 1,300, 3.9 at college basketball's 10,000), OFF_Z at the least."""
    return max(OFF_Z, NormalDist().inv_cdf(1.0 - OFF_LUCK / (2.0 * read))) if read > OFF_LUCK else OFF_Z


def lean_by_role(players: list) -> dict:
    """``{stat: {position: {"n", "sim", "real", "lean"}}}`` over the graded lines of the band stats, a position read
    from ROLE_MIN_N lines or more: the simulated and real averages and the real less the simulated."""
    acc: dict = {}
    for p in players or []:
        st = p.get("stat")
        sim = _sim_of(p)
        if st not in OFF_FLOOR or sim is None:
            continue
        try:
            real = float(p.get("actual"))
        except (TypeError, ValueError):
            continue
        a = acc.setdefault(st, {}).setdefault(str(p.get("pos") or "?"), [0, 0.0, 0.0])
        a[0] += 1
        a[1] += sim
        a[2] += real
    out: dict = {}
    for st, by in sorted(acc.items()):
        rows = {pos: {"n": n, "sim": round(s / n, 2), "real": round(r / n, 2), "lean": round((r - s) / n, 2)}
                for pos, (n, s, r) in sorted(by.items()) if n >= ROLE_MIN_N}
        if rows:
            out[st] = rows
    return out


def players_off(games: list) -> list:
    """The men the sims run off: ``[{"name", "pos", "stat", "games", "sim", "real", "lean", "z", "last"}]``, the
    largest by its spread first, OFF_KEEP of them (see OFF_FLOOR)."""
    return _players_off_all(as_played(games))[:OFF_KEEP]


def off_by_stat(off: list) -> dict:
    """``{stat: {"low": n, "high": n}}`` over the men the sims run off: ``low`` where the sims' line sat under his real
    one (the lean real less simulated above zero), ``high`` over it.

    A COUNT THAT CAN SAY WHERE (14 December 2026). The heartbeat's first reading had hockey and college basketball at
    twelve men off each, OFF_KEEP's twelve: how many more, and in which stat, only the members' record could say."""
    out: dict = {}
    for row in off or []:
        st = str(row.get("stat") or "?")
        side = "low" if float(row.get("lean") or 0.0) > 0 else "high"
        e = out.setdefault(st, {"low": 0, "high": 0})
        e[side] += 1
    return dict(sorted(out.items()))


def _players_off_all(games: list) -> list:
    """Every man the sims run off (`players_off`), the largest by its spread first, none left out. ``games``: as
    `as_played` sets them."""
    acc: dict = {}
    for r in games or []:
        for p in r.get("players") or []:
            st, sim = p.get("stat"), _sim_of(p)
            if st not in OFF_FLOOR or sim is None or not p.get("name"):
                continue
            try:
                real = float(p.get("actual"))
            except (TypeError, ValueError):
                continue
            a = acc.setdefault((name_key(p["name"]), st), {"name": p["name"], "pos": p.get("pos"), "d": [],
                                                           "sim": [], "real": [], "under": [], "over": [],
                                                           "last": ""})
            a["d"].append(real - sim)
            under, over = _spreads_of(p)
            a["under"].append(under ** 2)
            a["over"].append(over ** 2)
            a["sim"].append(sim)
            a["real"].append(real)
            a["last"] = max(a["last"], str(r.get("date") or ""))
    out = []
    read = {k: a for k, a in acc.items() if len(a["d"]) >= OFF_MIN_GAMES}
    bar = off_bar(len(read))
    for (_k, st), a in read.items():
        n = len(a["d"])
        lean = sum(a["d"]) / n
        sim, real = sum(a["sim"]) / n, sum(a["real"]) / n
        floor = OFF_FLOOR[st]
        sd = max((sum((d - lean) ** 2 for d in a["d"]) / (n - 1)) ** 0.5,
                 (sum(a["over" if lean > 0 else "under"]) / n) ** 0.5, floor / 2.0)
        z = lean / (sd / n ** 0.5)
        if abs(lean) < floor or abs(lean) < OFF_SHARE * max(abs(sim), abs(real), floor) or abs(z) < bar:
            continue
        out.append({"name": a["name"], "pos": a["pos"], "stat": st, "games": n, "sim": round(sim, 2),
                    "real": round(real, 2), "lean": round(lean, 2), "z": round(z, 2), "last": a["last"]})
    out.sort(key=lambda x: (-abs(x["z"]), x["name"], x["stat"]))
    return out


def off_counts(summary_doc: dict | None) -> dict:
    """For the heartbeat, numbers only: how many men the sims run off (`players_off`) and how many positions' stats
    lean past their floor by OFF_SHARE of the line (`lean_by_role`). {} when neither has any."""
    s = summary_doc or {}
    roles = 0
    # WHICH POSITIONS (14 December 2026): college football's first reading was "9 position stats lean", and only the
    # members' record said which. Each leaning one goes up as ``{stat: {position: [lines, simulated, real]}}``, the
    # averages its lean is read from: numbers and a position, never a name (a passer's carries, say, as the owner
    # found the Lions' sims running theirs).
    leaning: dict = {}
    for st, by in (s.get("lean_by_role") or {}).items():
        floor = OFF_FLOOR.get(st, 0.0)
        for pos, row in by.items():
            if abs(row["lean"]) >= max(floor / 2.0, OFF_SHARE * max(abs(row["sim"]), abs(row["real"]))):
                roles += 1
                leaning.setdefault(str(st), {})[str(pos)] = [int(row.get("n") or 0), row.get("sim"), row.get("real")]
    out = {}
    if s.get("players_off"):
        try:
            found = int(s.get("players_off_n") or 0)
        except (TypeError, ValueError):
            found = 0
        out["players"] = max(found, len(s["players_off"]))
        by = s.get("players_off_by_stat")
        if isinstance(by, dict) and by:
            # each stat's men, under and over their real lines: a count, never a name
            out["by_stat"] = {str(st): {"low": int((v or {}).get("low") or 0), "high": int((v or {}).get("high") or 0)}
                              for st, v in sorted(by.items()) if isinstance(v, dict)}
    if roles:
        out["roles"] = roles
        out["roles_by"] = {st: dict(sorted(by.items())) for st, by in sorted(leaning.items())}
    return out


def public_row(row: dict, league: str = "nfl") -> dict:
    """A graded game as the public record shows it: the teams, the sim's favourite and its chance, its typical
    final, the real final, and whether it named the winner; ``called`` the sim games' scores its page showed that were
    the final (game_scores' sources: "typical" our final, a sim game's kind) and ``near`` those with both teams within
    the league's SCORE_CLOSE. The players' lines stay in the members' copy."""
    s = row.get("sim") or {}
    got = called_by(row, SCORE_CLOSE.get(_sport(league), 3)) or ([], [])
    return {"date": row.get("date") if _DAY.match(str(row.get("date") or "")) else None,
            "away": row.get("away"), "home": row.get("home"), "spread": row.get("spread"), "total": row.get("total"),
            "p_home_win": s.get("p_home_win"), "typical": dict(zip(("away", "home"), _typical(row) or (None, None))),
            "final": row.get("final"), "winner": row.get("winner"),
            "shown_exact": [k for k, v in sorted((row.get("shown") or {}).items())
                            if row.get("final") and list(v) == [row["final"].get("away"), row["final"].get("home")]],
            "called": got[0], "near": got[1]}


# --- the store: each game's last pregame simulation, then its grade ------------------------------------------------
#: Beside the private boards (gate.FULL_DIR), paid as the simulations are:
#: `sim_record/<league>/<day>_<AWAY>_<HOME>.json.gz`.
DIR = "sim_record"
#: The roll-up the Sim Games page reads (members'), beside the games' own files. Not under their prefix: one a league
#: (record_name), the NFL's this.
RECORD_NAME = "nfl_simrecord.json"


def record_name(league: str = "nfl") -> str:
    return f"{_sport(league)}_simrecord.json"
#: How long a graded game may wait for its players' box score before it is graded on the score alone for good.
LOOKBACK_DAYS = 10
#: What the record keeps of a game's file: its numbers, not the three replays the page draws. The matchups
#: (``coverage``: each receiver's corner and the lift it gave him) are kept so the record can say, once enough
#: games are graded, whether a soft corner's receivers beat their sims more than a stingy one's.
KEEP_KEYS = ("version", "trials", "away", "home", "spread", "total", "implied", "points", "median", "score_odds",
             "score_exp", "p_home_win",
             "p_tie", "p_ot", "p_home_cover", "p_push", "p_over", "p_first", "margin_mean", "margin_sd", "margin_hist",
             "total_hist", "finals", "players", "roster", "defense", "tackle_rate", "coverage", "eff", "props",
             "parlays", "key", "date", "kickoff", "built_at",
             # the parlay builder's linked pairs, their legs spelled out (simgame.pair_legs): graded for whether the
             # pairs the sims said ride together did
             "pair_legs",
             # the one-story tickets (engine/losepaths.story, 9 December 2026): a shadow test, graded beside the
             # posted tickets (H21)
             "story",
             # basketball's men who sit some of the sims out: their lines over the games they get on in (`as_played`)
             "on_floor",
             # the stretch each learned stat's lines were given (engine/simfit): the next fit reads the ranges as the
             # engine played them
             "fit",
             # hockey's (engine/simrink): the shootout, regulation's result, the first period, the empty net, the
             # comeback, the market it was anchored to, the units, the goalies and the shots targets
             "league", "p_so", "p_reg", "p_first_period", "p_en", "p_comeback", "market", "units", "goalie_factor",
             "sog_target", "vol",
             # basketball's (engine/simcourt): the first half and quarter, the pace, a tie after regulation
             "first_half", "first_quarter", "pace", "p_reg_tie",
             # baseball's (engine/simdiamond): the run line, extra innings, the first inning and the first five, the
             # hits, and which game of a doubleheader it was
             "run_line", "p_under", "p_extras", "p_nrfi", "first_five", "hits", "game_number")
_CLUB = re.compile(r"^[A-Z0-9]{2,6}$")
#: The box score's markets the record reads (a player's lines, the defenders' tackles, and baseball's: its pitchers'
#: strikeouts are the logs' strikeouts).
LINE_MARKETS = tuple(dict.fromkeys(GRADED + ("tackles_ast",)
                                   + tuple(LOG_NAME.get(s, s) for s in MLB_GRADED)))


def _sport(league) -> str:
    return league if league in ("cfb", "nhl", "nba", "cbb", "mlb", "wnba") else "nfl"


def leg_of(sim: dict) -> int:
    """Which game of the day's pair it is: 1, or a doubleheader's later game (baseball's ``game_number``)."""
    try:
        return max(1, int(sim.get("game_number") or 1))
    except (TypeError, ValueError):
        return 1


def path_for(where, day: str, away: str, home: str, league: str = "nfl", leg: int = 1):
    """`<day>_<AWAY>_<HOME>.json.gz`; a doubleheader's later game `<day>_<AWAY>_<HOME>_G<n>.json.gz`."""
    from pathlib import Path
    if not (_DAY.match(str(day or "")) and _CLUB.match(str(away or "")) and _CLUB.match(str(home or ""))):
        return None
    tail = f"_G{int(leg)}" if int(leg or 1) > 1 else ""
    return Path(where) / DIR / _sport(league) / f"{day}_{away}_{home}{tail}.json.gz"


def _read(path):
    import gzip
    import json
    try:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            doc = json.load(fh)
        return doc if isinstance(doc, dict) else None
    except (OSError, ValueError, EOFError):
        return None


def _write(path, doc: dict) -> bool:
    import gzip
    import json
    import os
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8") as fh:
            json.dump(doc, fh, separators=(",", ":"))
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def save_pregame(where, doc: dict, inputs: dict | None = None, league: str = "nfl") -> bool:
    """A game's simulation as it stands before kickoff, kept for its grade (simgame_build, each time the game is
    played again before it starts: the last one before kickoff is the one graded). Its inputs are kept beside it,
    so a later engine can play the same game from the same numbers (engine/simfit). Never raises, and never fails
    quietly (the December audit's section 3): a game it cannot keep is said in the build's log with the mark the bug
    scan reads, since every read on the kept sims (the record, H13, H20, H21) would otherwise just hold one game
    fewer."""
    try:
        p = path_for(where, str(doc.get("date") or ""), doc.get("away"), doc.get("home"), league, leg_of(doc))
        if p is None:
            return _not_kept(league, doc, "no date or club to file it under")
        sim = {k: doc.get(k) for k in KEEP_KEYS if k in doc}
        sim["shown"] = shown_finals(doc)
        return _write(p, {"sim": sim, "inputs": inputs, "graded": None}) or _not_kept(league, doc, "the write failed")
    except Exception as exc:                                  # noqa: BLE001
        return _not_kept(league, doc, type(exc).__name__)


def _not_kept(league: str, doc: dict, why: str) -> bool:
    """Say a pregame sim was not kept (the ⚠️ the bug scan reads off the build's log); always False."""
    print(f"  ⚠️ simrecord: the {league} pregame sim for {doc.get('away') or doc.get('a')} at "
          f"{doc.get('home') or doc.get('b')} ({doc.get('date')}) was not kept: {why}")
    return False


_LEG_ID = re.compile(r"-G(\d+)$")


def _leg_of_id(game_id) -> int:
    """A baseball row's game of the day off its id: "-G2" ends a doubleheader's second game's (engine/ingest)."""
    m = _LEG_ID.search(str(game_id or ""))
    return int(m.group(1)) if m else 1


def _mlb_final(conn, sim: dict, day) -> dict | None:
    """Baseball's final: its row is named AWAY@HOME (a doubleheader's later game "-G<n>") and filed under its day,
    read on the simulation's day first, then a day either side."""
    import datetime as _dt
    leg = leg_of(sim)
    want = f"{sim.get('away')}@{sim.get('home')}" + (f"-G{leg}" if leg > 1 else "")
    for k in (0, -1, 1):
        row = conn.execute("SELECT season, period, home_score, away_score FROM games WHERE sport='mlb' AND game_id=? "
                           "AND period=? AND home_score IS NOT NULL AND away_score IS NOT NULL",
                           (want, str(day + _dt.timedelta(days=k)))).fetchone()
        if row is not None:
            return {"away": int(row[3]), "home": int(row[2]), "season": int(row[0]), "period": str(row[1]),
                    "leg": leg}
    return None


def final_for(conn, sim: dict, league: str = "nfl") -> dict | None:
    """The game's final score off the games table: {"away", "home", "season", "period"}, or None while it is not in.
    A row is matched by its clubs and, when it carries one, a date within a day of the simulation's (a football row
    may carry none: then its season must be the simulation's)."""
    import datetime as _dt
    try:
        day = _dt.date.fromisoformat(str(sim.get("date"))[:10])
    except ValueError:
        return None
    if _sport(league) == "mlb":
        return _mlb_final(conn, sim, day)
    season = day.year if day.month > 2 else day.year - 1
    if _sport(league) in ("nhl", "nba", "cbb", "wnba"):
        from .seasons import season_of
        season = season_of(_sport(league), str(day))
    rows = conn.execute("SELECT season, period, date, home_score, away_score FROM games WHERE sport=? AND home=? "
                        "AND away=? AND home_score IS NOT NULL AND away_score IS NOT NULL AND season=?",
                        (_sport(league), sim.get("home"), sim.get("away"), season)).fetchall()
    best = None
    for season_, period, date, hs, as_ in rows:
        # hockey's and basketball's rows file the day as their period: a pair that meets twice at one rink or
        # court in a season reads only the night simulated
        date = date or (period if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(period or "")) else None)
        if date:
            try:
                if abs((_dt.date.fromisoformat(str(date)[:10]) - day).days) > 1:
                    continue
            except ValueError:
                continue
        elif best is not None:
            continue
        best = {"away": int(as_), "home": int(hs), "season": int(season_), "period": str(period)}
        if date:
            break
    return best


def lines_for(conn, final: dict, home: str, away: str, league: str = "nfl") -> dict | None:
    """Every player's real line in the game, both clubs: {name_key: {market: value}}. The official rows when the
    game has them, else the provisional box score's (engine/boxsettle: never both on disk for a game). None while
    neither has landed."""
    marks = ",".join("?" * len(LINE_MARKETS))
    if _sport(league) in ("nhl", "nba", "cbb", "wnba"):
        # a hockey or basketball game's logs are filed under its day; a home-and-home's other night never reads as
        # this one's
        import datetime as _dt
        try:
            day = _dt.date.fromisoformat(str(final.get("date") or final["period"])[:10])
        except ValueError:
            return None
        rows = []
        for k in (0, -1, 1):
            rows = conn.execute(f"SELECT player, market, value, game_id FROM player_game_logs WHERE sport=? "
                                f"AND period=? AND team IN (?,?) AND opponent IN (?,?) AND market IN ({marks})",
                                (_sport(league), str(day + _dt.timedelta(days=k)), home, away, home, away,
                                 *LINE_MARKETS)).fetchall()
            if rows:
                break
    elif _sport(league) == "mlb":
        # baseball's logs are filed under the game's day; a doubleheader's later game's ids end "-G<n>"
        leg = int(final.get("leg") or 1)
        rows = conn.execute(f"SELECT player, market, value, game_id FROM player_game_logs WHERE sport='mlb' "
                            f"AND period=? AND team IN (?,?) AND opponent IN (?,?) AND market IN ({marks})",
                            (str(final["period"]), home, away, home, away, *LINE_MARKETS)).fetchall()
        rows = [r for r in rows if _leg_of_id(r[3]) == leg]
    elif league == "cfb":
        # college files a game under its day (a night game's logs a day either side of the schedule's, step AHV)
        import datetime as _dt
        try:
            day = _dt.date.fromisoformat(str(final.get("date") or final["period"])[:10])
        except ValueError:
            return None
        days = [str(day + _dt.timedelta(days=k)) for k in (-1, 0, 1)]
        rows = conn.execute(f"SELECT player, market, value, game_id FROM player_game_logs WHERE sport='cfb' "
                            f"AND season=? AND period IN (?,?,?) AND team IN (?,?) AND opponent IN (?,?) "
                            f"AND market IN ({marks})",
                            (final["season"], *days, home, away, home, away, *LINE_MARKETS)).fetchall()
    else:
        # the week as a number: the box writes it "013", a schedule file "13"
        rows = conn.execute(f"SELECT player, market, value, game_id FROM player_game_logs WHERE sport='nfl' "
                            f"AND season=? AND CAST(period AS INTEGER)=? AND team IN (?,?) AND opponent IN (?,?) "
                            f"AND market IN ({marks})",
                            (final["season"], int(final["period"]), home, away, home, away, *LINE_MARKETS)).fetchall()
    if not rows:
        return None
    official = any(not str(g or "").endswith("-box") for _p, _m, _v, g in rows)
    out: dict = {}
    for player, market, value, gid in rows:
        if official and str(gid or "").endswith("-box"):
            continue
        out.setdefault(name_key(player), {})[market] = float(value or 0.0)
    return out or None


def grade_pass(conn, where, today=None, league: str = "nfl") -> dict:
    """Every kept game whose final is in, graded (and graded again when its players' box score lands, within
    LOOKBACK_DAYS of the game). Returns the counts for the build's line. Never raises on one game."""
    import datetime as _dt
    from pathlib import Path
    today = today or _dt.date.today()
    counts = {"graded": 0, "players": 0, "waiting": 0}
    base = Path(where) / DIR / _sport(league)
    for p in sorted(base.glob("*.json.gz")) if base.is_dir() else []:
        try:
            day = _dt.date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        if day > today:
            continue
        doc = _read(p)
        if not doc or not isinstance(doc.get("sim"), dict):
            continue
        g = doc.get("graded")
        if g and (g.get("players") is not None or (today - day).days > LOOKBACK_DAYS):
            continue
        sim = doc["sim"]
        try:
            final = final_for(conn, sim, league)
            if final is None:
                counts["waiting"] += 1
                continue
            lines = lines_for(conn, final, sim.get("home"), sim.get("away"), league)
            if g and lines is None:
                continue
            doc["graded"] = grade_game(sim, final, lines, key=p.name[:-8])
            doc["graded_at"] = _dt.datetime.now().isoformat(timespec="seconds")
        except Exception:                                     # noqa: BLE001
            continue
        if _write(p, doc):
            counts["graded"] += 1
            counts["players"] += 1 if lines else 0
    return counts


def rows(where, league: str = "nfl") -> list:
    """Every graded game's row, newest first."""
    from pathlib import Path
    base = Path(where) / DIR / _sport(league)
    out = []
    for p in sorted(base.glob("*.json.gz"), reverse=True) if base.is_dir() else []:
        doc = _read(p)
        if doc and isinstance(doc.get("graded"), dict):
            g = doc["graded"]
            if "likely" not in g:
                # graded before the likeliest scores were graded (3 December): the kept file has them
                g = dict(g, likely=[[int(f[0]), int(f[1])] for f in ((doc.get("sim") or {}).get("finals") or [])
                                    [:LIKELY_SHOWN] if isinstance(f, (list, tuple)) and len(f) >= 2])
            if "likely_p" not in g:
                # graded before the sims' own odds were kept (7 December): the likeliest scores' counts are there
                g = dict(g, likely_p=_likely_p(doc.get("sim") or {}))
            if "likely_ps" not in g:
                # and each one's own (8 December, the every-score count)
                g = dict(g, likely_ps=_likely_ps(doc.get("sim") or {}))
            out.append(g)
    return out


#: The games the page lists under the record, newest first.
PAGE_GAMES = 40


#: A finished game's own page lists its players' real lines beside their ranges for as long as the page is kept
#: (simgame_build.KEEP_DAYS days after the game): each row [name, side, stat, p10, p50, p90, real], band stats only.
LINE_DAYS = 3


def _num(v):
    """A real line as the page says it: 26 for 26.0, one decimal otherwise (ice time)."""
    v = float(v)
    return int(v) if v.is_integer() else round(v, 1)


def record_doc(where, league: str = "nfl", today=None, version=None) -> dict:
    """The record the Sim Games page reads: the roll-up, and the newest games one line each; a game whose page is
    still kept (LINE_DAYS) carries its graded players' lines beside their ranges ("lines"), and our graded picks and
    posted parlays beside the sims' shares ("picks", "parlays"). ``version``: the league's engine now (`summary`)."""
    import datetime as _dt
    today = today or _dt.date.today()
    got = rows(where, league)
    skip = uncarried([p for r in got for p in r.get("players") or []])
    games = []
    for r in got[:PAGE_GAMES]:
        line = public_row(r, league)
        line.update({"brier": r.get("brier"), "err": r.get("err"), "pit": r.get("pit")})
        try:
            kept = (today - _dt.date.fromisoformat(str(r.get("date") or "")[:10])).days <= LINE_DAYS
        except ValueError:
            kept = False
        bands = [p for p in r.get("players") or [] if p["stat"] in BAND_STATS and p.get("p10") is not None
                 and p["stat"] not in skip]
        if bands:
            line["inside"] = [sum(1 for p in bands if p["p10"] <= p["actual"] <= p["p90"]), len(bands)]
            if kept:
                line["lines"] = [[p.get("name"), p.get("side"), p["stat"], p["p10"], p["p50"], p["p90"],
                                  _num(p["actual"])] for p in bands]
        if kept:
            # our graded picks and posted parlays on the game, each beside the sims' share and our own chance: picks
            # [player, market, side, line, ours, sims, result, kind], parlays [kind, n, ours, sims, apart, result]
            picks = [[p.get("player"), p.get("market"), p.get("side"), p.get("line"), p.get("hit_prob"), p.get("hit"),
                      p["result"], p.get("kind")] for p in r.get("props") or [] if p.get("result") in (0.0, 0.5, 1.0)]
            if picks:
                line["picks"] = picks
            tickets = [[t.get("kind"), t.get("n"), t.get("joint"), t.get("hit"), t.get("apart"), t["result"]]
                       for t in r.get("parlays") or [] if t.get("result") is not None]
            if tickets:
                line["parlays"] = tickets
        tds = r.get("tds") or []
        if tds:
            line["tds"] = {"said": round(sum(t["p"] for t in tds), 2), "scored": int(sum(t["hit"] for t in tds))}
        games.append(line)
    return {"league": _sport(league), "built_at": _dt.datetime.now().isoformat(timespec="seconds"),
            "summary": summary(got, league, version), "games": games}
