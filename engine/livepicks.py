"""Live picks — journaled PRE-GAME picks whose games are now in progress.

The pre-game model never recommends an in-play bet (its projections assume
a full game of opportunity), so once first pitch passes, a recommended
pick vanishes from the board — even though it was placed and is live right
now. This module brings those picks back as a TRACKER: the open journal
rows for today's slate, matched to their (live) games, with the player's
current stat line where the boxscore provides one.

Nothing here creates a bet. It answers "how are the bets we already made
doing?" — the question every bettor asks the moment the game starts.

Pure assembly; the callers supply journal rows, the slate's games and
recommendations, and (optionally) live per-player stats.
"""

from __future__ import annotations

from .ledger import LIKELY_BOOKS, LIKELY_LIVE_CATEGORY
from .sources.oddsapi import normalize_name

#: Where `livescore_build` writes `live_{league}.json` every twelve seconds
#: while anything is on. Module-level so a test can point it at a temp dir;
#: the suite must never read the box it runs on.
FAST_DIR = "web/data"
#: A fast file older than this is a stopped loop, not a quiet evening
#: (`_live_scores_refresher` writes every 3 minutes even when idle), and a
#: stopped loop must not pin a phase on anything.
FAST_FRESH_S = 15 * 60
_PHASE_RANK = {"scheduled": 0, "live": 1, "final": 2}
#: The leagues whose boards take the fast scoreboard's phase (`fast_live_overlay`).
FAST_LEAGUES = ("nfl", "cfb", "nba", "wnba", "cbb", "nhl")


def fast_live_overlay(sport: str, games: list, fast_dir=None,
                      now: float | None = None) -> int:
    """Paint the fast scoreboard's state onto the board's games. Returns
    how many games moved.

    Ethan, 2026-09-14, 10:51pm, Broncos at Chiefs in the third quarter,
    every bet on the Live tab reading UPCOMING: "Chief game is live right
    now yet we are still showing upcoming for all these bets."

    The tracker takes a bet's phase from `game["live"]` on the BOARD, and
    the launched NFL build never overlays live state (it does not pass
    `--live`; MLB's build fetches its own). So a football board built at
    9:30pm said every game was scheduled, and every bet under it said
    UPCOMING until the page's own promotion caught it — which is the
    twelve-second scoreboard the game cards beside those bets were
    already drawing from. The build now reads the same file, so the
    phase is right in the JSON itself and not only after the page fixes
    it.

    FORWARD ONLY, like the page: scheduled to live, live to final. A fast
    file that says less than the board already knows changes nothing.
    Matched on away@home, the key the page merges on; the fast file
    writes the league's own codes (`livescores._side_key`) for exactly
    this reason.
    """
    import datetime as _dt
    import json
    import time
    from pathlib import Path
    # Hockey joined on 2026-11-17: its board's phase came only from its own
    # build (nhl_build._live_block), minutes behind the scoreboard beside it.
    # Baseball's build reads its own live feed and is never painted here.
    if sport not in FAST_LEAGUES:
        return 0
    path = Path(fast_dir or FAST_DIR) / f"live_{sport}.json"
    try:
        blob = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    try:
        stamp = _dt.datetime.fromisoformat(
            str(blob.get("generated_at") or "").replace("Z", "+00:00"))
        age = (now if now is not None else time.time()) - stamp.timestamp()
    except (TypeError, ValueError):
        return 0
    if age > FAST_FRESH_S:
        return 0
    by = {f"{g.get('away')}@{g.get('home')}": (g.get("live") or {})
          for g in (blob.get("games") or []) if isinstance(g, dict)}
    moved = 0
    for g in games or []:
        lv = by.get(f"{g.get('away')}@{g.get('home')}")
        if not lv or lv.get("state") not in ("live", "final"):
            continue
        have = (g.get("live") or {}).get("state") or "scheduled"
        if _PHASE_RANK.get(lv["state"], 0) < _PHASE_RANK.get(have, 0):
            continue
        fresh = {k: lv[k] for k in ("state", "home_score", "away_score",
                                     "period", "clock", "detail")
                 if k in lv}
        g["live"] = {**(g.get("live") or {}), **fresh}
        moved += 1
    return moved

TEAM_MARKETS = {"moneyline", "spread", "team_total"}

#: Labels for the markets `engine.models.MARKET_LABELS` does not name —
#: the game markets and the baseball and basketball props — so a tracker
#: row never prints a market KEY. Ethan, 2026-09-15, 4:41am, an unmapped
#: row reading "Isiah Pacheco OVER 0.5 anytime_td": a row the board no
#: longer carries took its label from the journal, and the journal keeps
#: keys. `market_label` below asks the models table first.
TRACKER_LABELS = {
    "moneyline": "Moneyline", "total": "Game Total", "spread": "Spread",
    "team_total": "Team Total",
    "hits": "Hits", "total_bases": "Total Bases", "home_runs": "Home Runs",
    "strikeouts": "Strikeouts", "outs": "Outs Recorded",
    "points": "Points", "rebounds": "Rebounds", "assists": "Assists",
    "threes": "3-Pointers", "pra": "Pts + Reb + Ast",
    "pts_reb": "Pts + Reb", "pts_ast": "Pts + Ast", "reb_ast": "Reb + Ast",
    "double_double": "Double-Double", "triple_double": "Triple-Double",
    "stl": "Steals", "blk": "Blocks", "tov": "Turnovers",
    "fgm": "Field Goals Made", "ftm": "Free Throws Made", "stl_blk": "Steals + Blocks",
}


def market_label(market: str, sport: str | None = None) -> str:
    """A human label for a market key, whatever board it came from.

    Baseball's spread is a run line and says so; every other sport calls
    it a spread. An unknown key comes back as it is, which is still
    better than a blank.
    """
    from .models import MARKET_LABELS
    m = str(market or "")
    if m == "spread" and sport == "mlb":
        return "Run Line"
    # …and then the site's one vocabulary (engine/markets), which names what the basketball and hockey journals keep
    # (`pts`, `fg3m`, `sog`). The owner's Live tab, 14 December: "Alex Sarr OVER 0.5 fg3m", a started game's row
    # whose board object had gone, so its label came from here, and here knew "threes" but not the journal's key.
    from .markets import WORDS
    return MARKET_LABELS.get(m) or TRACKER_LABELS.get(m) or WORDS.get(m) or m


def _live_prob(bet, market, side, line, current, game, live, progress,
               rec_means, pitching, out=None):
    """The bet's win probability right now, or None.

    NONE IS A REAL ANSWER HERE and is returned far more often than a
    number. Every input this needs can be missing — the game may not be
    live, the boxscore may not name the hitter, total bases may be on the
    board without the hits and home-run means that give it a shape — and
    in each case the honest output is no number, not a number computed
    from a stand-in.

    MONEYLINE is the one market that does NOT go through the model here.
    Its answer is already sitting on the game: `livelines` pulls the live
    de-vigged price for the whole slate for one credit, so for a
    moneyline the market's own number is both cheaper and better than
    anything we could infer, and using ours instead would be inventing a
    disagreement with a price we already paid for.

    SPREAD and TOTAL still get nothing, and it is NOT a cost problem any
    more — both markets are pulled now. It is the alternate-line problem:
    the live market quotes them at ITS number, not ours. A bet on −1.5
    gets no answer from a live price on −0.5, and Over 8.5 gets none from
    a market that has moved to 10.5. Converting between the two needs the
    dispersion of final results around a live line, which nothing here has
    a sample of. `live_market` carries where the market sits instead,
    which is a fact rather than a forecast.
    """
    if (live or {}).get("state") != "live":
        return None
    if market == "moneyline":
        # The live market, de-vigged, from the chart already on the card.
        t = (game or {}).get("line_track") or {}
        p_home = t.get("now")
        if p_home is None:
            return None
        pick_home = bet.get("player") == game.get("home")
        p = float(p_home) / 100.0
        return p if pick_home else 1.0 - p
    if market in TEAM_MARKETS or market == "total":
        return None
    try:
        from .mlb import liveprops as lp
    except Exception:                                         # noqa: BLE001
        return None

    name = normalize_name(bet.get("player", ""))
    stat = (progress or {}).get(name) or {}
    sit = (live or {}).get("situation") or {}
    inning, half = sit.get("inning"), sit.get("half")
    if not inning:
        return None
    is_home = (bet.get("team") or "") == game.get("home") \
        or stat.get("side") == "home"

    if market in lp.PITCHER_MARKETS:
        # A pitcher who has left the game cannot add to his line. That is
        # not an estimate — it is the whole prop, settled, and it is the
        # single most useful thing this can say about a strikeout bet.
        still_in = name in (pitching or set())
        # He works against the OTHER team's remaining outs.
        opp_outs = lp.outs_left(inning, half, sit.get("outs", 0),
                                is_home=not is_home,
                                home_score=live.get("home_score"),
                                away_score=live.get("away_score"))
        # His OWN pen's measured workload stretches the leash: a manager
        # with nobody available rides the starter longer, which is more
        # batters faced and more chances at the strikeout number. Same
        # function and same reading the pre-game outs model uses.
        own_pen = (game.get("bullpen_fatigue") or {}).get(
            bet.get("team") or ("home" if is_home else ""))
        if own_pen is None:
            own_pen = (game.get("bullpen_fatigue") or {}).get(
                game.get("home") if is_home else game.get("away"))
        left = lp.bf_left(opp_outs, stat.get("bf", 0),
                          own_pen_score=own_pen) if still_in else 0.0
        if out is not None:
            # The sweat page's sentence: "~9 batters left" or "pitcher
            # done". Rounded here so two surfaces cannot round apart.
            out["opp_left"] = round(float(left), 1)
            out["opp_unit"] = "BF"
            out["still_in"] = bool(still_in)
        mean = (rec_means.get(name) or {}).get("strikeouts")
        bf_seen = float(stat.get("bf") or 0)
        if mean is None or bf_seen <= 0:
            # Without a rate there is no forecast — but a finished outing
            # still has a definite answer, and withholding it because the
            # projection is missing would hide the certain case behind the
            # uncertain one.
            if left <= 0 and current is not None:
                return 1.0 if ((current > line) == (side != "UNDER")) else 0.0
            return None
        # Strikeouts per batter faced, from tonight's own projection over
        # the batters a starter is expected to face.
        return lp.pitcher_probability(float(mean) / lp.STARTER_BF, line,
                                      side, current or 0.0, left)

    if market == "outs" and current is not None and pitching:
        # A starter's outs (29 December 2026): no chance is worked out while he is in the game, and none is needed once
        # he is out of it. He gets no more, so the bet is decided. With no outs yet, a man the box score does not list
        # as pitching may be the one who has not taken the mound (the bottom of the first), so nothing is said; a
        # number landed on exactly is a push, the grading's to call.
        still_in = name in pitching
        if not still_in and (current <= 0 or current == line):
            return None
        if out is not None:
            out["still_in"] = bool(still_in)
        return None if still_in else (1.0 if ((current > line) == (side != "UNDER")) else 0.0)
    if market not in lp.HITTER_MARKETS:
        return None
    spot = stat.get("spot")
    # WHO IS AT THE PLATE, AND WHOSE. His teammate's spot says where the
    # queue stands; the other side's batter says nothing about it, and
    # until 2026-10-13 was counted anyway — every hitter's chance read off
    # the opposition's order for half of each inning. In the field, his
    # side is due the spot after its own completed trips (the parlay
    # checker's arithmetic, now shared as liveprops.due_spot).
    my_side = stat.get("side") or ("home" if is_home else "away")
    at_bat = (progress or {}).get(normalize_name(sit.get("batter", ""))) or {}
    if at_bat.get("spot") and at_bat.get("side", my_side) == my_side:
        at_bat_spot = at_bat.get("spot")
    else:
        at_bat_spot = lp.due_spot(r.get("pa") for r in (progress or {}).values()
                                  if isinstance(r, dict) and r.get("side") == my_side and r.get("spot"))
    if not spot or not at_bat_spot:
        return None
    rates = lp.rates_for(market, rec_means.get(name) or {}, spot)
    if rates is None:
        return None

    # WHICH PITCHER THE REST OF HIS NIGHT IS AGAINST. The rates come from a
    # whole-game projection, and that projection has the opposing pen's
    # factor baked flat across it — a blend of the innings he faces the
    # starter and the innings he faces relievers. Live, that blend is
    # knowable: the opposing starter is either still out there or he is
    # not. `pen_rebase` divides the pen bonus back out while he is in and
    # applies it at reliever strength once he is gone.
    opp = game.get("away") if is_home else game.get("home")
    opp_starter = ((game.get("pitchers") or {}).get(
        "away" if is_home else "home") or {}).get("name", "")
    # None, not False, when the starter is not named: we cannot tell who is
    # pitching, and `pen_rebase` leaves the projection alone rather than
    # adjusting it on a missing field.
    facing_pen = (normalize_name(opp_starter) not in (pitching or set())
                  if opp_starter else None)
    shift = lp.pen_rebase(
        _mlb_pen_multiplier(game, opp),
        facing_pen=facing_pen)
    rates = lp.scale_rates(rates, shift)

    team_outs = lp.outs_left(inning, half, sit.get("outs", 0), is_home,
                             live.get("home_score"), live.get("away_score"))
    pa_left = lp.remaining_pa(spot, at_bat_spot, team_outs)
    if out is not None:
        out["opp_left"] = round(float(pa_left), 1)
        out["opp_unit"] = "PA"
    return lp.hitter_probability(rates, market, line, side,
                                 current or 0.0, pa_left)


def _live_market(market, game, live, bet=None):
    """The market's current number for a spread or total bet, or None.

    ORIENTED TO THE BET'S OWN TEAM. `livelines` stores the HOME spread,
    which is the feed's convention; a journaled spread is signed for
    whichever side was taken. Handing an away bet the home number puts the
    comparison on the wrong side of zero — "market now −0.5, you have
    +1.5" reads as a huge move when nothing happened.

    Deliberately NOT converted into a probability. A bettor holding Over
    8.5 while the live market has moved to 10.5 has learned something real
    and exact; dressing it up as a win chance needs the one conversion
    this module refuses to guess at.
    """
    if (live or {}).get("state") != "live" or market not in ("spread", "total"):
        return None
    t = (game or {}).get("line_track") or {}
    if market == "total":
        now = t.get("total")
        return None if now is None else float(now)
    now = t.get("spread")
    if now is None:
        return None
    pick_home = (bet or {}).get("player") == (game or {}).get("home")
    return float(now) if pick_home else -float(now)


def _mlb_pen_multiplier(game, opponent) -> float:
    """The whole-game opposing-pen factor this projection already carries.

    Returns 1.0 when the build did not measure a pen — an unmeasured pen
    contributed nothing to the projection, so there is nothing to take
    back out, and assuming otherwise would move a number on the strength
    of a missing input.
    """
    if not opponent:
        return 1.0
    try:
        from .mlb.bullpen import pen_multiplier
    except Exception:                                         # noqa: BLE001
        return 1.0
    return pen_multiplier(
        rank=(game.get("bullpen_rank") or {}).get(opponent),
        fatigue=(game.get("bullpen_fatigue") or {}).get(opponent))


def assemble_live_picks(open_bets: list[dict], recommendations: list[dict],
                        games: list[dict],
                        progress: dict | None = None,
                        longshots: list[dict] | None = None,
                        identity: dict | None = None,
                        pitching: set | None = None,
                        sport: str | None = None) -> list[dict]:
    """One row per open journaled pick whose game is LIVE right now.

    ``sport``: names the league for the one label that differs by it
    (`market_label`: a baseball spread is a run line).

    ``progress``: {normalized player name: {market: current value}} from
    engine.mlb.livestats — optional; rows render without it.

    ``longshots``: the Long Shots board. A player prop is placed on the
    field by looking its name up in the recommendations, and long shots are
    NOT in that list — they are a separate board with its own bucket in the
    journal. Without them here, every home-run bet the site recommends maps
    to nothing and reports itself as unmapped, which is how a full night of
    live long shots renders as an empty tracker.

    ``identity``: {player: {team, headshot}} from engine.rosters.identity_map
    — who a player IS, independent of tonight's prices. THIS IS THE ONE
    SOURCE HERE THAT SURVIVES FIRST PITCH, and the reason it had to exist
    is below.

    ``pitching``: normalized names of whoever is currently on the mound,
    from engine.mlb.livestats.current_pitchers. A starter absent from it
    has finished, which turns his strikeout prop from a forecast into a
    settled fact.
    """
    progress = progress or {}
    rec_idx = {(normalize_name(r.get("player", "")), r.get("market", "")): r
               for r in recommendations}
    # The main board wins a collision: if the same player+market is on both,
    # the main row is the one carrying the staked bet's context.
    for r in (longshots or []):
        rec_idx.setdefault(
            (normalize_name(r.get("player", "")), r.get("market", "")), r)

    # THREE PLACES TO LOOK, IN DESCENDING ORDER OF WHAT THEY KNOW.
    #
    # Ethan, 2026-08-13, on a Live Now screenshot: "it says it couldnt map
    # the game AND its not showing the heashshots of the players." Both
    # symptoms, one cause — a row was placed on the field ONLY by an exact
    # (player, market) hit on tonight's board, and the face was taken from
    # that same row, so a miss cost the game AND the photo together.
    #
    # And the board is precisely the thing that does not survive first
    # pitch. A book pulls its pre-game pitcher markets when the game goes
    # live; that prop then has no row tonight, no matter how correctly it
    # was journaled two hours earlier. Every unmapped name in his
    # screenshot was a pitcher (strikeouts, outs) and every mapped one a
    # hitter on the home-run board, which is the fingerprint of market
    # availability rather than of name matching.
    #
    # The page's own footnote already promised the opposite behaviour — "a
    # bet stays here until it settles, even if the pick later drops off
    # Tonight's Picks because prices moved" — so this was the mapping
    # contradicting the design, not the design being unclear.
    #
    # 1. exact (player, market): the full context — team, opponent, leg,
    #    face, and the ONLY row allowed to name this bet's market.
    # 2. the same player on ANY market tonight: he is in a game and it is
    #    the same game whatever he is priced for.
    # 3. the identity map: the club he plays for, from the league's own
    #    roster feed. Needs no board at all.
    player_idx: dict[str, dict] = {}
    for r in list(recommendations) + list(longshots or []):
        player_idx.setdefault(normalize_name(r.get("player", "")), r)
    id_idx = {normalize_name(k): v for k, v in (identity or {}).items()}

    # TONIGHT'S OWN PROJECTIONS, per player per market. The live
    # probability is built from these rather than from a fresh model run,
    # so the number on the tracker and the number that priced the bet come
    # from one source. Both boards are read: a home-run long shot is not on
    # the main list, and its mean is exactly what its live probability
    # needs. The main board wins a collision, matching `rec_idx` above.
    rec_means: dict[str, dict] = {}
    for r in list(longshots or []) + list(recommendations):
        proj = r.get("projection")
        if proj is None:
            continue
        rec_means.setdefault(normalize_name(r.get("player", "")), {})[
            r.get("market", "")] = float(proj)

    def _game_for(team, opp=None, gn=0):
        matches = []
        for g in games:
            pair = {g.get("home"), g.get("away")}
            if team not in pair or (opp is not None and opp not in pair):
                continue
            if gn and g.get("game_number") and gn != g.get("game_number"):
                continue
            matches.append(g)
        # Doubleheader without an explicit leg (team-level bets): the LIVE
        # leg is the one being tracked; a final/scheduled sibling isn't.
        live = [g for g in matches
                if ((g.get("live") or {}).get("state")) == "live"]
        return (live or matches or [None])[0]

    def _face(b):
        """This player's photo, from whichever source still has one.

        Deliberately independent of whether the bet could be placed on a
        game: not knowing which field a man is on is no reason to stop
        knowing what he looks like, and the unmapped rows losing their
        faces is half of what Ethan reported.

        Returns "" for anything that is not a player prop. `player` holds
        a team ABBREVIATION on a moneyline and "AWAY@HOME" on a game
        total, so a name lookup there is a lookup for a player who does
        not exist — and any hit would be a collision, not a face.
        """
        m = b.get("market", "")
        if m in TEAM_MARKETS or m == "total":
            return ""
        n = normalize_name(b.get("player", ""))
        for src in (rec_idx.get((n, b.get("market", ""))),
                    player_idx.get(n), id_idx.get(n)):
            face = (src or {}).get("headshot") or ""
            if face:
                return face
        return ""

    def _unmapped(b, face=""):
        """An open bet the current board can't place — NEVER drop it: the
        section's count must always match the Record's, and a bet we can't
        map is a fact worth showing, not hiding."""
        return {
            "player": b.get("player"), "market": b.get("market", ""),
            "market_label": market_label(b.get("market", ""), sport),
            "side": (b.get("side") or "OVER").upper(),
            "line": float(b.get("line") or 0),
            "odds": b.get("odds"), "stake_units": b.get("stake_units") or 0,
            # The book it was placed at and the chance it was recorded at,
            # so its pick page can be drawn as the bet as placed (the
            # mapped row below carries both too).
            "book": b.get("book") or "", "pregame_prob": b.get("hit_prob"),
            "current": None, "status": "unmapped", "phase": "upcoming",
            # Present and empty, not absent. A bet we could not place on a
            # game has no live probability by definition, and every row
            # carrying the same keys is what stops a consumer from having
            # to know which shape it got.
            "live_prob": None, "live_market": None,
            "team": "", "headshot": face, "game": {},
            "category": b.get("category", "main"),
            # When the bet was placed (the journal's UTC stamp) and the
            # day it is filed under. Ethan, 2026-09-05, on twenty riding
            # college bets: "check to see if these picks ... are old or
            # new" — a row that says when it was placed answers that
            # itself. Present and empty on a row the journal never
            # stamped, for the reason live_prob is.
            "placed_at": b.get("ts") or "",
            "date": b.get("date") or "",
        }

    out = []
    for b in open_bets:
        market = b.get("market", "")
        rec = where = None
        if market in TEAM_MARKETS:
            g = _game_for(b.get("player"))
        elif market == "total":
            key = b.get("player", "")           # journaled as AWAY@HOME
            g = next((x for x in games
                      if f"{x.get('away', '')}@{x.get('home', '')}" == key), None)
        else:
            n = normalize_name(b.get("player", ""))
            rec = rec_idx.get((n, market))
            # `rec` stays EXACT-MARKET ONLY below this line. It is the row
            # that gets to say "Home Runs 0.5+", and a cross-market match
            # would relabel a strikeouts bet with a home-run market label —
            # trading an honest "unmapped" for a confident wrong one.
            # Placement is a different question, so it gets its own answer.
            where = rec or player_idx.get(n) or id_idx.get(n)
            if where is None:
                out.append(_unmapped(b, _face(b)))
                continue
            g = _game_for(where.get("team"), where.get("opponent"),
                          where.get("game_number") or 0)
        if not g:
            out.append(_unmapped(b, _face(b)))
            continue
        live = g.get("live") or {}
        state = live.get("state") or "scheduled"
        phase = state if state in ("live", "final") else "upcoming"

        current = None
        if market not in TEAM_MARKETS and market != "total":
            current = (progress.get(normalize_name(b.get("player", ""))) or {}) \
                .get(market)
        side = (b.get("side") or "OVER").upper()
        line = float(b.get("line") or 0)
        hs, as_ = live.get("home_score"), live.get("away_score")

        # Every open bet gets a phase and, where the numbers exist, a
        # verdict-in-waiting. FINAL games grade provisionally on the spot
        # (official settle still happens overnight from ingested results).
        status = "upcoming"
        if phase == "live":
            status = "tracking"
            if current is None and hs is not None and as_ is not None:
                # Team markets track from the live score, same as the books
                # do. Moneyline has no stat to bar — the score line says it.
                pick_home = b.get("player") == g.get("home")
                if market == "total":
                    current = float(hs) + float(as_)
                elif market == "team_total":
                    current = float(hs if pick_home else as_)
                elif market == "spread":
                    current = float(hs - as_) if pick_home else float(as_ - hs)
            # Early verdicts only where the number can't come back down:
            # player stats and run totals only ever go UP, so an over can
            # lock in and an under can die mid-game. A spread margin swings
            # both ways, so it tracks without ever locking.
            if current is not None and market not in ("spread", "moneyline"):
                if side == "OVER" and current > line:
                    status = "cleared"          # an over can lock in early…
                elif side == "UNDER" and current > line:
                    status = "busted"           # …and an under can die early
        elif phase == "final":
            actual = current
            if actual is None and hs is not None and as_ is not None:
                # Team markets grade from the final score.
                pick_home = b.get("player") == g.get("home")
                if market == "moneyline":
                    actual = 1.0 if ((hs > as_) == pick_home) else 0.0
                    side, line = "OVER", 0.5
                elif market == "total":
                    actual = float(hs) + float(as_)
                elif market == "spread":
                    actual = float(hs - as_) if pick_home else float(as_ - hs)
                elif market == "team_total":
                    actual = float(hs if pick_home else as_)
            if actual is None:
                status = "final_pending"        # no stat line available yet
            elif actual == line:
                status = "push_pending"
            else:
                won = (actual > line) == (side == "OVER")
                status = "won_pending" if won else "lost_pending"
                current = actual
        sweat: dict = {}
        live_prob = _live_prob(b, market, side, line, current, g,
                               live, progress, rec_means, pitching,
                               out=sweat)
        # A BET WITH NO CHANCES LEFT IS NOT STILL RUNNING. The status
        # buckets above only knew one way for a bet to die — the stat
        # passing the line the wrong way — so a starter pulled two
        # strikeouts short read "tracking · needs 2 more" for the rest of
        # the night. He is not getting them; there is nobody left for him
        # to face. Same for a hitter whose last turn through the order has
        # gone by. The probability already knows this, and it is the only
        # thing that does, so it is what says so.
        if status == "tracking" and live_prob == 0.0:
            status = "dead"
        out.append({
            "player": b.get("player"), "market": market,
            "market_label": (rec or {}).get("market_label")
                or market_label(market, sport),
            "side": side, "line": line,
            "odds": b.get("odds"), "stake_units": b.get("stake_units") or 0,
            "current": current, "status": status, "phase": phase,
            # WHAT THE BET IS WORTH RIGHT NOW. Ethan, 2026-08-14: "Are we
            # able to track the win probability of bets we have made live
            # too?" Not from the book — props vanish from the board at
            # first pitch and cost per game to ask for — but from what the
            # player has banked against what he has left to bank it in.
            # None whenever any input is missing; see engine/mlb/liveprops.
            "live_prob": live_prob,
            # The sentence ingredients the sweat page needs beside the
            # number: how much opportunity is left ("~2 PA left"), and
            # for a pitcher whether he is still out there at all. Empty
            # when the probability itself was unreachable.
            "opp_left": sweat.get("opp_left"),
            "opp_unit": sweat.get("opp_unit"),
            "still_in": sweat.get("still_in"),
            # Pregame baseline, for the arrow: what the model thought at
            # journal time. Straight off the bet row; None on old rows.
            "pregame_prob": b.get("hit_prob"),
            # And the book it was placed at: the Live row's tap opens the
            # bet as placed — its side, its line, this price at this book
            # (ridingAttrs), never another line of the same stat.
            "book": b.get("book") or "",
            # Where the market's own number sits right now, for the two
            # markets that carry a line. A fact, not a forecast — see
            # `_live_prob` on why these get no probability.
            "live_market": _live_market(market, g, live, b),
            # Which journal bucket this came from. The same player can hold a
            # bet in two buckets at once — a long shot and a stale-line flag
            # on the same homer — so name + market alone does not identify a
            # row, and anything reconciling this list against the journal
            # will silently mismatch without it.
            "category": b.get("category", "main"),
            # See `_unmapped`: when it was placed, and the day it is
            # filed under (the game's own date is in `game`).
            "placed_at": b.get("ts") or "",
            "date": b.get("date") or "",
            "team": (where or {}).get("team", b.get("player", "")),
            # The face, for the tracker's identity column. Only a prop has
            # one — a team market's `player` field holds an ABBREVIATION,
            # and a game total's holds "AWAY@HOME" — which is why this asks
            # the sources rather than inventing a lookup for every row.
            "headshot": _face(b),
            "game": {"home": g.get("home"), "away": g.get("away"),
                     "game_number": g.get("game_number", 1),
                     "doubleheader": g.get("doubleheader", False),
                     "date": g.get("date", ""), "kickoff": g.get("kickoff", ""),
                     "state": state,
                     "period": live.get("period", ""),
                     "home_score": hs, "away_score": as_,
                     # At-bat / outs / runners strip, when the feed has it.
                     "situation": live.get("situation")},
        })
    # Live action first (good news leads), then finals awaiting the official
    # settle, then tonight's not-yet-started bets.
    order = {"cleared": 0, "tracking": 1, "busted": 2, "dead": 2,
             "won_pending": 3, "push_pending": 4, "lost_pending": 5,
             "final_pending": 6, "upcoming": 7, "unmapped": 8}
    out.sort(key=lambda r: (order.get(r["status"], 7), -(r["stake_units"] or 0)))
    return out


# --- the tracker for every board, not just baseball's -------------------------
#: The journal columns the tracker reads. `hit_prob` is the pre-game
#: number a row shows until a live one exists; `category` is what splits
#: the Live tab's two panels.
TRACKER_COLS = ("player, market, side, line, odds, stake_units, date, "
                "category, book, hit_prob, ts")

#: 'likely' rides along since 2026-09-05 — Ethan: "the most likley bets
#: should also show in the live page ... one for edge bets, and one for
#: most likley bets." The watchlist ('longshot_watch') stays out: it is a
#: calibration sample, often 100+ names, and would bury the bets placed.
#:
#: BOTH HALVES OF THE MOST LIKELY BOOK, READ OFF THE LEDGER. On
#: 2026-09-19 the board started staking real money and its rows moved
#: to `likely_live`; this tuple still said `likely`, so every staked
#: most-likely bet vanished from the Live tab at first pitch. MLB — the
#: league staked longest — showed none at all; the NFL showed only the
#: rows the breaker had demoted back to paper. Ethan, 2026-09-21: "Seems
#: like we are not showing all most likely bets when the bets are live."
#: It is the same one-tuple omission the Pick of the Day note below
#: describes, and the cure is the same: the list is DERIVED from
#: `ledger.LIKELY_BOOKS` rather than retyped, so the next half of that
#: book cannot be forgotten here.
#:
#: AND THE ONE BOARD'S BOOK. Since 2026-09-26 the Most Likely page draws
#: the one board (engine/likelyboard), which journals every pick it posts
#: to its own book — category `board`, the tier as the grade — so the
#: record by tier is its own. The tracker still read the two books the
#: Most Likely SHELVES journal to, so a board pick that came from the
#: matchup picks, the touchdown scenarios or the bold list — anything the
#: old shelves did not also post — was on the page before kickoff and
#: gone from the Live tab after it. Ethan, 2026-09-28, PHI@CHI in the
#: first quarter: "We are definitely missing bets on the most likely live
#: bets here." The third time one tuple has hidden a book from this tab.
BOARD_BOOK = "board"
#: Every book the Live tab's Most Likely panel draws from.
LIVE_LIKELY_BOOKS = tuple(LIKELY_BOOKS) + (BOARD_BOOK,)
TRACKER_CATEGORIES = ("main", "longshot") + LIVE_LIKELY_BOOKS

#: ONE ROW PER WAGER. A pick the old shelves posted AND the board posted
#: is journaled twice — once in each book, each graded on its own — and a
#: tracker built from both would draw it twice. The row kept is the one
#: that says the most: staked money first, then the Most Likely book's
#: paper row, then the board's copy.
_BOOK_RANK = {LIKELY_LIVE_CATEGORY: 0, "likely": 1, BOARD_BOOK: 2}


def _wager_key(r: dict) -> tuple:
    try:
        line = round(float(r.get("line") or 0), 1)
    except (TypeError, ValueError):
        line = r.get("line")
    return (normalize_name(str(r.get("player") or "")), r.get("market") or "",
            str(r.get("side") or "").upper(), line)


def one_row_per_wager(rows: list[dict]) -> list[dict]:
    """``rows`` with each Most Likely wager once (see `_BOOK_RANK`).

    Only the Most Likely panel's books are folded; an edge bet and a Most
    Likely pick on the same line are two products and both stay. Order is
    kept — the survivor sits where the first copy of its wager sat."""
    first: dict = {}
    winner: dict = {}
    for i, r in enumerate(rows):
        cat = r.get("category")
        if cat not in _BOOK_RANK:
            continue
        k = _wager_key(r)
        first.setdefault(k, i)
        if k not in winner or _BOOK_RANK[cat] < _BOOK_RANK[rows[winner[k]]["category"]]:
            winner[k] = i
    slot = {first[k]: winner[k] for k in first}
    out = []
    for i, r in enumerate(rows):
        if r.get("category") not in _BOOK_RANK:
            out.append(r)
        elif i in slot:
            out.append(rows[slot[i]])
    return out

#: THE PICK OF THE DAY IS NOT IN THE LIST ABOVE, and it is tracked all
#: the same — separately, under `live_potd`, because it is not an open
#: bet among others.
#:
#: Ethan, 2026-09-16, on the Live tab: "The live page does not show the
#: pick of the day when it’s live." It did not, and the reason was one
#: tuple: the day’s headline pick journals to its own book
#: (`ledger.POTD_CATEGORY`), and the only query the tracker ran asked for
#: the other three. The one bet the whole front page is named after was
#: the one bet that vanished at first pitch.
#:
#: ADDING "potd" TO THE TUPLE ABOVE WOULD HAVE DRAWN IT TWICE. The pick
#: comes off the Most Likely board, so the same wager is already in the
#: journal under `likely`; one list built from both books shows a reader
#: the same ticket in two rows and makes the tab’s own count disagree
#: with the journal. Its own key, drawn as its own card, is both the
#: honest shape and the one the product asks for.
POTD_TRACKER_CATEGORIES = ("potd",)

#: THE GAME REPORTS' OWN PICKS, TRACKED ON THEIR OWN (step AAS, 21 November
#: 2026). Ethan: "on the live page, how we're able to see our most likely
#: bets and edge bets that are live and how those bets are doing while
#: they're live, we should be able to see the same for game report bets,
#: and parlays". A report's parlays were followed leg by leg (engine/
#: reportlive, the tab's "Our report parlays, live"); its picks journal to a
#: book of their own (engine/reportbets.CATEGORY) that this tracker never
#: read, so they went quiet at kickoff. ITS OWN KEY, `live_report`, for the
#: Pick of the Day's reason above: a report's card pick is a Most Likely pick
#: too, and one list built from both books would draw the same wager twice
#: in one panel. The same assembly and the same live overlay as every other
#: row; each row says where in its report it was posted (`report_sources`).
REPORT_TRACKER_CATEGORIES = ("report",)

#: THE OVER/UNDER PAGE'S PICKS, LIVE (8 December 2026; engine/overunder.CATEGORY). Ethan: "new features needs too use
#: all of our data and wrap into everything". Their own key, `live_overunder`, for the report picks' reason above: a
#: player's line the page takes may be a Most Likely or a report pick too, on the same side (the page never takes the
#: other one), and one list built from those books would draw the same wager twice in one panel.
OVERUNDER_TRACKER_CATEGORIES = ("overunder",)


def report_sources(conn, sport: str, rows: list[dict]) -> list[dict]:
    """``rows`` with each report pick's place in its report as ``source``:
    the journal's grade for the book ("Our picks", "Matchup read",
    "Breakout candidate", "Fade"; "Report pick" before 20 November). The
    tracker's columns are every book's, and only this one files a place
    under its grade, so it is read here. A row the journal cannot name is
    left as it is."""
    marks = ",".join("?" * len(REPORT_TRACKER_CATEGORIES))
    try:
        found = [dict(r) for r in conn.execute(
            "SELECT player, market, side, line, date, grade FROM bets WHERE status='open' "
            f"AND sport=? AND category IN ({marks})", (sport, *REPORT_TRACKER_CATEGORIES))]
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️ the report picks' places not read ({type(exc).__name__}: {exc})")
        return rows
    where = {_wager_key(r) + (str(r.get("date") or ""),): str(r.get("grade") or "") for r in found}
    for row in rows:
        source = where.get(_wager_key(row) + (str(row.get("date") or ""),))
        if source:
            row["source"] = source
    return rows


def shift_day(date: str, days: int) -> str:
    """An ISO date moved by ``days``; anything else comes back unchanged.

    NFL journals its card as a WEEK LABEL — '2026-W01' — because a slate
    there is seven days, not one (`ledger._hist_where`). There is no
    neighbouring day to a week, so the label is returned as it is and the
    caller asks for no neighbours. Date arithmetic rather than string
    arithmetic, for the reason `mlb_build._shift_day` was written: the
    31st plus one is the 1st of the next month.

    THE SHAPE IS CHECKED BEFORE THE PARSE. `date.fromisoformat` accepts
    an ISO week ('2026-W01' is the Monday of week 1) on Python 3.11+, so
    the label the NFL journals would have parsed, shifted to a Sunday,
    and asked the journal for a date no bet carries. The first run of
    the test caught it.
    """
    import datetime as _d
    import re
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(date or "")):
        return date
    try:
        return (_d.date.fromisoformat(date) + _d.timedelta(days=days)).isoformat()
    except (TypeError, ValueError):
        return date


def open_bets_for(conn, sport: str, date: str,
                  categories=None) -> tuple[list[dict], list[dict]]:
    """``(today, near)`` — this sport's open journaled bets on the card,
    and on the neighbouring days.

    THE WINDOW IS THE LESSON FROM THE MLB TRACKER. A row is stamped with
    its GAME's date, so a late first pitch is filed under tomorrow in
    UTC; a query for today alone never sees it. Today's rows are shown
    mapped or not, so the section's count reconciles with the Record's;
    a neighbour's row is shown only if it lands on a game on this card.

    ``categories`` names which journal books to read; the default is the
    Live tab's three. The Pick of the Day passes its own
    (`POTD_TRACKER_CATEGORIES`) so it can be tracked without being mixed
    into the open-bet list — see that constant for why the two are not
    one query.
    """
    cats = tuple(categories) if categories else TRACKER_CATEGORIES
    where = ("status='open' AND sport=? AND category IN "
             + "(" + ",".join("?" * len(cats)) + ")")
    args = (sport, *cats)
    today = [dict(r) for r in conn.execute(
        f"SELECT {TRACKER_COLS} FROM bets WHERE {where} AND date=?",
        (*args, date))]
    near_dates = [d for d in (shift_day(date, -1), shift_day(date, 1))
                  if d != date]
    near: list[dict] = []
    if near_dates:
        marks = ",".join("?" * len(near_dates))
        near = [dict(r) for r in conn.execute(
            f"SELECT {TRACKER_COLS} FROM bets WHERE {where} "
            f"AND date IN ({marks})", (*args, *near_dates))]
    return today, near


#: The most live games one build will fetch a box score for — the same
#: budget `livescore_build.PLAYS_MAX_GAMES` keeps for the play feed, for
#: the same reason: a college Saturday can have thirty in progress and
#: this box has OOM-killed under less. Past the cap a bet keeps its row
#: and loses only its live number; the note says so.
PROGRESS_MAX_GAMES = 8


def espn_progress(league: str, games: list[dict]) -> tuple[dict, str]:
    """``({normalized player: {market: value}}, note)`` for every live
    game on a football or hoops board, from ESPN's game summary.

    THE SAME SHAPE `engine.mlb.livestats.parse_live_stats` HANDS THE MLB
    TRACKER, so `assemble_live_picks` reads a Kelce receiving line the
    way it reads a Judge hit line: `current` fills in, an over past its
    number reads "cleared", an under past it "busted".

    WHERE THE PAYLOAD COMES FROM, AND UNDER WHICH NAME. The fast
    scoreboard (`livescores.fetch_rows`, cached 30 s and shared with
    `livescore_build`) names each live game's ESPN event id in the
    board's own vocabulary, so a board game joins on `(away, home)`. The
    summary is then fetched through `espnplays.fetch_summary` — the
    play feed's fetch, cached 30 s under `espn_{league}_live_{event}`
    — and NOT through the league's own `fetch_boxscore`/`fetch_summary`,
    whose caches are a month long because a final never changes. A
    mid-game snapshot written under one of those names would be read
    back by the settlement ingest as the final, and grade every bet in
    that game against the third quarter.

    WHAT READS IT is the parser each league already trusts for its
    finals: `nflpreseason.parse_boxscore` (labels, not positions),
    `cfbdata.parse_summary` (which also derives `anytime_td`) and
    `espnhoops.parse_summary` (names, not positions). Nothing here
    parses a payload a second way.

    A GAME THAT FAILS COSTS ITS OWN NUMBERS AND NOTHING ELSE; the
    scoreboard failing costs every number, and the note says which.
    """
    from .sources.livescores import ESPN_SCOREBOARD, fetch_rows
    if league not in ESPN_SCOREBOARD:
        return {}, ""
    live = [g for g in games if (g.get("live") or {}).get("state") == "live"]
    if not live:
        return {}, ""
    try:
        ids = {(r["away"], r["home"]): r["event_id"]
               for r in fetch_rows(league, ttl=30)}
    except Exception as exc:                                  # noqa: BLE001
        return {}, f"live stats: scoreboard unreachable — {exc}"
    from .sources import espnplays
    out: dict[str, dict] = {}
    got = failed = missing = 0
    for g in live[:PROGRESS_MAX_GAMES]:
        eid = ids.get((g.get("away"), g.get("home")))
        if not eid:
            missing += 1
            continue
        try:
            payload = espnplays.fetch_summary(league, eid)
            for name, stats in _box_rows(league, payload, g):
                out.setdefault(normalize_name(name), {}).update(stats)
            got += 1
        except Exception:                                     # noqa: BLE001
            failed += 1
    skipped = max(0, len(live) - PROGRESS_MAX_GAMES)
    note = f"live stats: {got} of {len(live)} live game(s)"
    if failed:
        note += f", {failed} feed(s) unreachable"
    if missing:
        note += f", {missing} not on the scoreboard"
    if skipped:
        note += f", {skipped} past the {PROGRESS_MAX_GAMES}-game cap"
    return out, note


def _box_rows(league: str, payload: dict, game: dict):
    """``(player, {market: value})`` pairs from one summary, by league."""
    if league == "nfl":
        from .sources.nflpreseason import parse_boxscore
        rows = parse_boxscore(payload, {"home": game.get("home"),
                                        "away": game.get("away")})
        for r in rows:
            yield r["player"], {r["market"]: float(r["value"])}
        return
    if league == "cfb":
        from .sources.cfbdata import parse_summary
    else:
        from .sources.espnhoops import parse_summary
    for r in parse_summary(payload):
        stats = {k: float(v) for k, v in (r.get("stats") or {}).items()}
        if league == "nba":
            stats.update(_doubles_so_far(stats))
        yield r["player"], stats


def _doubles_so_far(stats: dict) -> dict:
    """{"double_double", "triple_double": 1.0 once he has it, else 0.0} from his box so far (engine/nbadoubles: two,
    or three, of points, rebounds, assists, steals and blocks at ten or more) — the Long Shots' doubles tracked as
    an over 0.5, cleared the moment he gets there. {} until points, rebounds and assists are all on the box."""
    from .nbadoubles import MARKETS, recorded
    if not all(k in stats for k in ("pts", "reb", "ast")):
        return {}
    return {mk: 1.0 if recorded(stats, mk) else 0.0 for mk in MARKETS}


def attach_tracker(result: dict, sport: str, conn=None,
                   progress: dict | None = None,
                   identity: dict | None = None,
                   fetcher=None, fast_dir=None) -> str:
    """Put the open-bet tracker on a league board: ``live_picks`` and
    ``open_elsewhere``, or ``live_picks_error``. Returns a line for the
    build log, or "" when there was nothing to say.

    WHY THIS EXISTS. `mlb_build.py` has assembled the tracker inline
    since the Live tab shipped, boxscore progress and all; NFL, CFB, NBA
    and WNBA never built one, so `renderLivePicks` — which reads the
    VIEWED sport's board — told a reader "No open bets on today's card"
    on every football and hoops tab while the journal held open bets in
    that sport. Ethan asked for the Live tab to carry both the edge bets
    and the Most Likely bets; on four of five boards it carried neither.

    THE SAME ASSEMBLY, THE SAME ARITHMETIC. `assemble_live_picks` places a
    row by the board's recommendations and games — it was never
    baseball-specific, it was only ever called from one place. Team
    markets track from the live score it already reads; player props
    track from ``progress`` — fetched by `espn_progress` when the caller
    passes None, or handed in — and show the pre-game number when no
    live line exists (`current` stays None, which the page renders as
    "tracking"). ``fetcher`` replaces `espn_progress` for a test; it is
    never what decides whether a live number is shown. A progress fetch
    that fails costs the live numbers and not the tracker: the rows
    still ship, with the note saying why they have no `current`. The
    MLB block is left exactly as it
    is: it carries a boxscore fetch, the pitcher set and the identity
    map that this helper takes as arguments, and moving it would be a
    refactor wearing a fix's clothes.

    ``open_elsewhere`` is every open EDGE bet across every sport minus
    the edge rows shown here — the count the masthead prints, so the two
    reconcile (`mlb_build` learned that on 2026-08-09). Likely rows are
    on the tracker but not in that count, so they are not subtracted
    either.

    A FAILURE IS WRITTEN INTO THE BOARD, not only printed: the launcher
    swallows build output, and a tracker that died silently reads as a
    night with no bets.
    """
    # A READER, AND IT WAITS ITS TURN ONCE (Ethan's Live tab, 2026-10-04:
    # "Open-bet tracker hit an error this build: database is locked"). The
    # tracker only SELECTs, but it opened the journal with `ledger.connect`,
    # whose first call in a process runs the schema script and the column
    # probes — writes, queued behind the settler's write lock past the busy
    # timeout. `ledger.read_only` takes no schema locks (db.read_only says
    # why it exists: this exact error, 2026-09-15). A lock that still lands
    # — a checkpoint, a long settle — gets one more try before it is
    # written onto the board.
    import sqlite3 as _sqlite3
    import time as _time
    for attempt in range(1 + TRACKER_LOCK_RETRIES):
        try:
            return _attach_tracker_once(result, sport, conn, progress, identity, fetcher, fast_dir)
        except _sqlite3.OperationalError as exc:
            if "locked" not in str(exc).lower() or attempt == TRACKER_LOCK_RETRIES:
                result["live_picks_error"] = str(exc)
                return f"tracker error: {exc}"
            _time.sleep(TRACKER_LOCK_WAIT_S)
    return ""


#: One retry, a few seconds apart, for a lock the busy timeout outlasted.
TRACKER_LOCK_RETRIES = 1
TRACKER_LOCK_WAIT_S = 5.0


def _attach_tracker_once(result, sport, conn, progress, identity, fetcher, fast_dir) -> str:
    import sqlite3 as _sqlite3
    try:
        from . import ledger as _ledger
        own = conn is None
        if own:
            conn = _ledger.read_only()
        try:
            date = str(result.get("date") or "")
            today, near = open_bets_for(conn, sport, date)
            recs = result.get("recommendations") or []
            games = result.get("games") or []
            # The twelve-second scoreboard, before anything reads a
            # phase off these games — see `fast_live_overlay`.
            fast_live_overlay(sport, games, fast_dir=fast_dir)
            shots = result.get("long_shots") or []
            prog_note = ""
            if progress is None:
                try:
                    progress, prog_note = (fetcher or espn_progress)(sport, games)
                except Exception as exc:                      # noqa: BLE001
                    progress, prog_note = {}, f"live stats unavailable: {exc}"
            rows = assemble_live_picks(today, recs, games, progress, shots,
                                       identity, sport=sport)
            rows += [r for r in assemble_live_picks(near, recs, games,
                                                    progress, shots, identity,
                                                    sport=sport)
                     if r["status"] != "unmapped"]
            rows = one_row_per_wager(rows)
            result["live_picks"] = rows
            # THE DAY'S HEADLINE PICK, TRACKED ON ITS OWN. Read from its
            # own book and published under its own key, so the Live tab
            # can lead with it while the open-bet list below stays the
            # list of open bets. Same assembly, same arithmetic, same
            # live overlay — nothing here knows it is special except
            # which query found it.
            potd_today, potd_near = open_bets_for(
                conn, sport, date, POTD_TRACKER_CATEGORIES)
            potd_rows = assemble_live_picks(potd_today, recs, games, progress,
                                            shots, identity, sport=sport)
            potd_rows += [r for r in assemble_live_picks(
                potd_near, recs, games, progress, shots, identity,
                sport=sport) if r["status"] != "unmapped"]
            result["live_potd"] = potd_rows
            # THE GAME REPORTS' OWN PICKS, under their own key for the same
            # reason (REPORT_TRACKER_CATEGORIES, step AAS).
            rep_today, rep_near = open_bets_for(
                conn, sport, date, REPORT_TRACKER_CATEGORIES)
            rep_rows = assemble_live_picks(rep_today, recs, games, progress,
                                           shots, identity, sport=sport)
            rep_rows += [r for r in assemble_live_picks(
                rep_near, recs, games, progress, shots, identity,
                sport=sport) if r["status"] != "unmapped"]
            result["live_report"] = report_sources(conn, sport, rep_rows)
            # THE OVER/UNDER PAGE'S PICKS, under their own key too (OVERUNDER_TRACKER_CATEGORIES).
            ou_today, ou_near = open_bets_for(
                conn, sport, date, OVERUNDER_TRACKER_CATEGORIES)
            ou_rows = assemble_live_picks(ou_today, recs, games, progress,
                                          shots, identity, sport=sport)
            ou_rows += [r for r in assemble_live_picks(
                ou_near, recs, games, progress, shots, identity,
                sport=sport) if r["status"] != "unmapped"]
            result["live_overunder"] = ou_rows
            all_open = conn.execute(
                "SELECT COUNT(*) FROM bets WHERE status='open' "
                "AND category IN ('main','longshot') "
                "AND stake_units > 0").fetchone()[0]
            # EDGE ROWS ARE EVERYTHING NOT IN THE MOST LIKELY BOOK — both
            # halves of it. Counting `likely_live` as edge here made the
            # "open elsewhere" figure go negative and clamp to zero.
            edge_shown = sum(1 for r in rows
                             if r.get("category") not in LIVE_LIKELY_BOOKS)
            result["open_elsewhere"] = max(0, all_open - edge_shown)
        finally:
            if own:
                conn.close()
    except _sqlite3.OperationalError as exc:
        if "locked" in str(exc).lower():
            raise                                # the caller waits and tries again
        result["live_picks_error"] = str(exc)
        return f"tracker error: {exc}"
    except Exception as exc:                                  # noqa: BLE001
        result["live_picks_error"] = str(exc)
        return f"tracker error: {exc}"
    result.pop("live_picks_error", None)
    rows = result["live_picks"]
    potd = result.get("live_potd") or []
    report = result.get("live_report") or []
    if not rows and not potd and not report:
        return ""
    n_live = sum(1 for r in rows if r["phase"] == "live")
    n_likely = sum(1 for r in rows if r.get("category") in LIVE_LIKELY_BOOKS)
    note = (f"{len(rows)} on this card ({n_live} live"
            + (f", {n_likely} likely" if n_likely else "") + ")")
    if potd:
        # NAMED IN THE LOG, because a Pick of the Day that stops being
        # tracked is invisible everywhere else: the card still draws
        # from the board and the journal still holds the row.
        note += (f"; pick of the day tracked ({potd[0]['status']}"
                 + (f", {potd[0]['phase']}" if potd[0]["phase"] != "upcoming"
                    else "") + ")")
    if report:
        # The game reports' own picks (step AAS), counted apart: a card pick
        # is a Most Likely pick too, so it is in the count above as well.
        note += (f"; {len(report)} report pick{'' if len(report) == 1 else 's'} tracked ("
                 f"{sum(1 for r in report if r['phase'] == 'live')} live)")
    if result["open_elsewhere"]:
        note += f", {result['open_elsewhere']} open on other boards"
    if prog_note:
        note += f"; {prog_note}"
    return note
