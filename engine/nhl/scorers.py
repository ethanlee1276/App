"""Goal scorers: the NHL's Long Shots (7 December 2026).

Ethan: "NHL should have long shots as well. The long shots for NHL would be goal scorers. So guessing the correct
goal scorer. We have a lot of data to use for that, and if we're missing data, we need to add more data and more tools
to find better picks for NHL as well."

The anytime goal scorer was priced on the board all along (engine/nhl/model: his shots a game over his ice time, his
finishing pulled hard toward what his shots were worth, the opposing goalie and defence, his power-play unit, rest
and home ice), but only ever as an Edge or Most Likely row, and those took his "no": 400 of the record's 401 graded
goal picks were unders. The Long Shots tab said hockey had none. This is the board of his "yes":

  * every skater with a "to score" price on file (the anytime scorer, or his goals over 0.5): our chance, the best
    price a reader can take and what that price says, the market's own fair chance, and the reasons the board gives;
  * OUR CHANCE IS THE BOARD'S, said the board's way: the projection's goals as a chance (``1 - e^-goals``, the
    model's own curve), pulled toward the market's fair chance by the haircut every hockey prop gets
    (engine/betting.temper_edge) and the record's selection haircut (apply_selection). Nothing here moves a number
    the other boards show;
  * A PICK is a price our chance beats by MIN_EV or more inside ODDS (plus money: the favourites' scorers are not
    long shots, and past +1000 a defenceman's chance is too small for our number to separate from noise), from a
    skater whose role is steady (no `scalpy_pass`) and whose raw number sits within the board's credible distance of
    the market's (engine/betting.MAX_CREDIBLE_EDGE: a bigger gap is read as the model's error, as on every hockey
    prop), PER_GAME a game and LIMIT on the board, ranked by expected return, never by price. Each is journaled on paper at 0.1u like the football and basketball long shots, and
    graded off his goals in the box score (engine/ledger.settle_from_history: anytime_goal, over 0.5);
  * OUR NUMBERS BEFORE THE PRICES: a skater with no "to score" price on file yet is listed by our chance with the
    price that would make him a pick (`need_odds`), OURS_PER_GAME a game, never a pick and never journaled;
  * FANDUEL OR DRAFTKINGS (engine/odds.MAIN_BOOKS, 8 December 2026): the price is theirs, whichever pays more,
    wherever either quotes him (`yes_price`), and a skater neither posts shows the field's price but is never a pick.
"""
from __future__ import annotations

import math
import os

MARKET = "anytime_goal"
LABEL = "Anytime Goal"
GRADE = "Goal Scorer"
#: The price window a pick sits in (American odds).
ODDS = (120, 1000)
#: The expected return a pick needs at the best price a reader can take, the least chance we call a pick, and the
#: most (a number past it is a hole in the inputs, not a read: no skater scores in two games of three).
MIN_EV = 0.10
MIN_PROB = 0.12
MAX_PROB = 0.65
#: Picks a game and on the board; our likeliest unpriced scorers shown a game.
PER_GAME = 2
LIMIT = 10
OURS_PER_GAME = 3
#: The paper stake each pick is journaled at.
STAKE = 0.1
#: The rows listed on the page beside the picks.
ROWS_SHOWN = 12
#: Each game's priced skaters kept for its game report (`by_game`, leaguereport.nhl_scorers), likeliest first, and
#: the fields each carries: the slate's twelve leave most games without a row.
BY_GAME_ROWS = 8
GAME_KEYS = ("player", "team", "position", "prob", "odds", "book", "implied", "ev", "fair_odds", "need_odds")


#: A LONG PRICE IS BELIEVED OVER OUR NUMBER (29 December 2026; off until the owner says yes). Between the season's
#: start and 28 December the 99 goal-scorer long shots at +400 or longer scored 6 times (6.1%) where the price needed
#: 13.4% and we said about 16%: -49.7% at the price (standard error 20 points). It is choosing them that does it: over
#: every man in the league our 15% is a real 15%, but the men we put clearly above a long price are the ones we have
#: wrong, and weighed beside the price over 1,090 priced scorers our number adds nothing (weight -1.2, and the price
#: 2.0). So with QB_NHL_LONG_PRICE on, a man at LONG_PRICE or longer is given the market's own fair chance, and he is a
#: pick only if that pays, which at one book's price it does not.
PRICE_ENV = "QB_NHL_LONG_PRICE"
LONG_PRICE = 400


def price_on() -> bool:
    return os.environ.get(PRICE_ENV, "off").strip().lower() in ("on", "1", "true", "yes")


def chance(goals: float) -> float:
    """His chance to score at least once, from the goals the projection expects (the model's curve,
    engine/nhl/model.skater_prob)."""
    try:
        g = max(0.0, float(goals))
    except (TypeError, ValueError):
        return 0.0
    return 1.0 - math.exp(-g)


def _decimal(odds: int) -> float:
    return 1.0 + (odds / 100.0 if odds > 0 else 100.0 / -odds)


def implied(odds: int) -> float:
    return 1.0 / _decimal(int(odds))


def expected_return(prob: float, odds: int) -> float:
    return float(prob) * _decimal(int(odds)) - 1.0


def fair_odds(prob: float) -> int | None:
    """The American price at which ``prob`` breaks even."""
    p = float(prob or 0.0)
    if not 0.0 < p < 1.0:
        return None
    d = 1.0 / p
    return int(round((d - 1.0) * 100.0)) if d >= 2.0 else int(round(-100.0 / (d - 1.0)))


def need_odds(prob: float) -> int | None:
    """The shortest price that makes ``prob`` a pick: MIN_EV at it, never shorter than the window's floor. None when
    nothing inside ODDS would do it, or the chance is outside MIN_PROB..MAX_PROB."""
    p = float(prob or 0.0)
    if p < MIN_PROB or p > MAX_PROB:
        return None
    d = (1.0 + MIN_EV) / p
    am = max(int(math.ceil(round((d - 1.0) * 100.0, 6))) if d >= 2.0 else ODDS[0], ODDS[0])
    return am if am <= ODDS[1] else None


def yes_price(all_lines) -> tuple[int, str] | None:
    """(the best "to score" price a reader can take, its book) off a prop row's quotes at 0.5: the sharp book's only
    where no other book quoted it (engine/odds.bettable_lines' rule)."""
    from engine.odds import is_sharp_book
    quotes = []
    for q in all_lines or []:
        try:
            if abs(float(q.get("line")) - 0.5) > 1e-9 or not q.get("over_odds"):
                continue
            odds = int(q["over_odds"])
        except (TypeError, ValueError, KeyError):
            continue
        if abs(odds) < 100:
            continue
        quotes.append((odds, str(q.get("book") or "")))
    if not quotes:
        return None
    takeable = [q for q in quotes if not is_sharp_book(q[1])] or quotes
    # and FanDuel's or DraftKings' price wherever either quotes him (engine/odds.MAIN_BOOKS, 8 December 2026)
    from engine.odds import main_first
    takeable = main_first(takeable, book=lambda q: q[1])
    return max(takeable, key=lambda q: q[0])


def _yes_row(rec: dict) -> dict | None:
    """One prop row (the anytime scorer, or goals at 0.5) read on his "yes", or None."""
    from engine.betting import apply_selection, temper_edge
    if rec.get("market") not in (MARKET, "goals"):
        return None
    try:
        if abs(float(rec.get("line") or 0.5) - 0.5) > 1e-9:
            return None
        goals = float(rec.get("projection"))
        fair = float(rec.get("fair_prob"))
    except (TypeError, ValueError):
        return None
    got = yes_price(rec.get("all_lines"))
    if not got:
        return None
    odds, book = got
    over = str(rec.get("side") or "").upper() in ("OVER", "YES")
    fair_yes = fair if over else 1.0 - fair
    raw = chance(goals)
    win, _edge, credible = temper_edge(raw, fair_yes, book)
    win, _edge = apply_selection(win, win - fair_yes, "nhl")
    if price_on() and int(odds) >= LONG_PRICE:
        win = min(win, fair_yes)
    return {"goals": goals, "raw": raw, "prob": win, "fair": fair_yes, "odds": int(odds), "book": book,
            "credible": bool(credible)}


def _when(games: list) -> dict:
    out = {}
    for g in games or []:
        for t in (g.get("home"), g.get("away")):
            if t:
                out[t] = g
    return out


def board(recs: list, games: list, date: str = "", goal_proj: dict | None = None) -> dict:
    """{"rows": every skater with a "to score" price, our chance and the price's, likeliest first; "picks": the
    value picks (`pick`); "games": games priced; "quoted": rows; "ours": each skater with no price yet by our chance,
    with the price that would make him a pick; "ours_games": games listed there; "why": the reader's line when
    nothing is priced}.

    ``recs`` are the board's priced prop rows (nhl_build.price_slate); ``games`` the board's games (home, away,
    date, kickoff); ``goal_proj`` ({player: {"goals", "team", "opponent", "toi", "headshot"}}) every skater the
    board projected tonight, for the unpriced list."""
    by_team = _when(games)
    best: dict = {}
    for rec in recs or []:
        y = _yes_row(rec)
        if y is None:
            continue
        key = (rec.get("player"), rec.get("team"))
        if key in best and best[key][1]["odds"] >= y["odds"]:
            continue
        best[key] = (rec, y)
    rows, priced_games = [], set()
    for (player, team), (rec, y) in best.items():
        g = by_team.get(team) or {}
        home, away = g.get("home") or "", g.get("away") or ""
        opp = rec.get("opponent") or (away if team == home else home)
        game = f"{away}@{home}" if home and away else ""
        priced_games.add(game)
        p, odds = float(y["prob"]), y["odds"]
        imp, ev = implied(odds), expected_return(p, odds)
        toi = rec.get("proj_minutes")
        lead = (f"{y['goals']:.2f} goals expected" + (f" in {toi:.0f} minutes" if toi else "")
                + f" · {p:.0%} to score by our numbers")
        rows.append({
            "player": player, "team": team, "opponent": opp, "position": rec.get("position") or "",
            "headshot": rec.get("headshot") or "", "market": MARKET, "market_label": LABEL,
            "side": "OVER", "line": 0.5, "game": game, "matchup": f"{away} @ {home}" if game else "",
            "game_date": g.get("date") or rec.get("game_date") or date, "game_kickoff": g.get("kickoff") or "",
            "odds": odds, "book": y["book"], "prob": round(p, 4), "model_prob": round(p, 4),
            "raw_prob": round(y["raw"], 4), "fair_prob": round(y["fair"], 4),
            "implied": round(imp, 4), "implied_prob": round(imp, 4),
            "ev": round(ev, 4), "ev_per_unit": round(ev, 4), "projection": round(y["goals"], 3),
            "expected_opportunities": f"{y['goals']:.2f}", "credible": y["credible"],
            "role_note": rec.get("scalpy_pass") or "", "flags": list(rec.get("scalpy_flags") or []),
            "recent_values": rec.get("recent_values") or [],
            "primary_reason": lead, "reasons": _reasons(rec, y, p, imp, ev)})
    rows.sort(key=lambda r: (-r["prob"], r["player"]))
    picks = pick([dict(r) for r in rows])
    for r in picks:
        r["grade"] = GRADE
        r["edge"] = round(r["prob"] - r["implied"], 4)
        r["stake_units"] = STAKE
    for r in rows:
        r["fair_odds"] = fair_odds(r["prob"])
        r["need_odds"] = need_odds(r["prob"])
        r["priced"] = True
    ours, ours_games = _ours(goal_proj or {}, {r["player"] for r in rows}, by_team, date)
    picked = {(r["player"], r["team"]) for r in picks}
    by_game: dict = {}
    for r in rows:
        g = r.get("game") or ""
        if g and len(by_game.setdefault(g, [])) < BY_GAME_ROWS:
            by_game[g].append({**{k: r[k] for k in GAME_KEYS if r.get(k) not in (None, "")},
                               "pick": (r["player"], r["team"]) in picked})
    out = {"rows": rows[:ROWS_SHOWN], "picks": picks, "games": len(priced_games - {""}), "quoted": len(rows),
           "by_game": by_game, "ours": ours, "ours_games": ours_games, "market": MARKET, "label": LABEL,
           "window": list(ODDS), "min_ev": MIN_EV}
    if not rows:
        out["why"] = ("No “to score” prices are on file for tonight’s games yet; books post them the day of "
                      "the game. Below, who scores by our numbers and the price that would make each one a pick.")
    return out


def _reasons(rec: dict, y: dict, p: float, imp: float, ev: float) -> list:
    """The board's own reasons for his number (ice time, finishing, shot quality, the goalie, the power play), then
    ours against the price's."""
    keep = ("Ice time", "Finishing", "Shot quality", "Goalie impact", "Power play", "Game script", "Rest",
            "Team finishing", "Risk factors")
    said = [str(x) for x in (rec.get("reasons") or []) if str(x).startswith(keep)]
    said.append(f"Our chance {p:.1%} against {imp:.1%} in the price ({ev:+.0%} expected return); the market’s own "
                f"fair chance, vig out, is {y['fair']:.1%}.")
    return said[:7]


def pick(rows: list, per_game: int = PER_GAME, limit: int = LIMIT) -> list:
    """The board: priced skaters our chance puts clearly above the price, inside ODDS, from a steady role, ranked by
    expected return (never by price), PER_GAME a game and LIMIT in all."""
    cands = []
    for r in rows:
        try:
            odds, p = int(r["odds"]), float(r["prob"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (ODDS[0] <= odds <= ODDS[1]) or not (MIN_PROB <= p <= MAX_PROB):
            continue
        if r.get("role_note") or not r.get("credible", True):
            continue
        if expected_return(p, odds) < MIN_EV:
            continue
        # FanDuel's or DraftKings' price, or no pick (engine/odds.MAIN_BOOKS, 8 December 2026)
        from engine.odds import takes_main
        if not takes_main(r.get("book")):
            continue
        cands.append(r)
    cands.sort(key=lambda r: (-expected_return(float(r["prob"]), int(r["odds"])), -float(r["prob"]), r["player"]))
    out, seen = [], {}
    for r in cands:
        g = r.get("game") or ""
        if seen.get(g, 0) >= per_game:
            continue
        seen[g] = seen.get(g, 0) + 1
        out.append(r)
        if len(out) >= limit:
            break
    return out


def _ours(goal_proj: dict, priced: set, by_team: dict, date: str) -> tuple[list, int]:
    """Each game's likeliest scorers with no price on file, by our raw chance, with the price that would make each a
    pick. Never a pick: a pick needs a price."""
    per: dict = {}
    for player, gp in (goal_proj or {}).items():
        if player in priced or not isinstance(gp, dict):
            continue
        team = gp.get("team") or ""
        g = by_team.get(team)
        if not g:
            continue
        p = chance(gp.get("goals") or 0.0)
        if p <= 0:
            continue
        game = f"{g.get('away')}@{g.get('home')}"
        per.setdefault(game, []).append({
            "player": player, "team": team, "opponent": gp.get("opponent") or "",
            "headshot": gp.get("headshot") or "", "market": MARKET, "market_label": LABEL, "game": game,
            "matchup": f"{g.get('away')} @ {g.get('home')}", "game_date": g.get("date") or date,
            "game_kickoff": g.get("kickoff") or "", "prob": round(p, 4),
            "projection": round(float(gp.get("goals") or 0.0), 3),
            "fair_odds": fair_odds(p), "need_odds": need_odds(p), "priced": False})
    out, n = [], 0
    for game in sorted(per, key=lambda k: (str((per[k][0] or {}).get("game_kickoff") or ""), k)):
        top = sorted(per[game], key=lambda r: (-r["prob"], r["player"]))[:OURS_PER_GAME]
        if top:
            n += 1
            out.extend(top)
    return out, n


#: ONE VERDICT A PLAYER (8 December 2026; Ethan, 7 December: "make sure it doesn't conflict other information"). A
#: goal-scorer pick comes off the board when another post of ours says he will not score: a Most Likely or Edge pick
#: on his goals (or his points) under, a game report read that fades him, a matchup pick under — as the NBA's
#: double-doubles are held by an under on a stat that would carry them (engine/nbadoubles.held_by).
def hold(out: dict) -> list:
    """Takes the board's picks off where a post of ours says he will not score (engine/overunder.posts and
    open_sides; the long shots' own posts left out), each held pick carrying ``held_by``. Updates the board's
    ``goal_scorers`` (its picks, ``held``, and the by_game rows' pick marks) and ``long_shots`` in place; returns
    the picks it held."""
    from .. import overunder as OU
    gs = (out or {}).get("goal_scorers") or {}
    picks = [p for p in gs.get("picks") or [] if isinstance(p, dict)]
    if not picks:
        return []
    said = OU.posts(out, "nhl")
    keep, held = [], []
    for p in picks:
        mine = [x for x in said.get(OU._norm(p.get("player"))) or [] if x.get("where") != "longshot"]
        sides, fixed = OU.open_sides(mine, str(p.get("team") or ""), "goals")
        if "over" in sides:
            keep.append(p)
            continue
        p["held_by"] = [x["words"] for x in fixed][:2]
        held.append(p)
    if held:
        gone = {(p.get("player"), p.get("team")) for p in held}
        gs["picks"] = keep
        gs["held"] = list(gs.get("held") or []) + held
        for rows in (gs.get("by_game") or {}).values():
            for r in rows:
                if (r.get("player"), r.get("team")) in gone:
                    r["pick"] = False
        out["long_shots"] = [r for r in out.get("long_shots") or []
                             if not isinstance(r, dict) or (r.get("player"), r.get("team")) not in gone]
    return held


def report(b: dict) -> str:
    """The build log's line."""
    if not b.get("quoted"):
        return (f"  Goal scorers: no “to score” prices on this pull; our top scorers listed unpriced for "
                f"{b.get('ours_games', 0)} game(s)")
    return (f"  Goal scorers: {b['quoted']} priced skater(s) across {b['games']} game(s); {len(b['picks'])} pick(s) "
            f"our chance puts {MIN_EV:.0%}+ above the price (+{ODDS[0]} to +{ODDS[1]})")
