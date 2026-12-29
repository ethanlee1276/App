"""The best legal lineup under YOUR league's scoring, week by week.

Ethan, 2026-08-15: "since league after draft to optimize line ups each
week."

WHY THIS IS NOT JUST "START YOUR BEST PLAYERS".

Two things make a lineup call league-specific, and a generic ranking gets
both wrong:

  * SCORING. Half-PPR, full PPR and TE-premium do not agree about who to
    start. A twelve-catch, eighty-yard tight end beats a two-catch,
    ninety-yard receiver in one of those leagues and loses in another.
    Six-point passing touchdowns move every quarterback up a tier.
  * SLOTS. A FLEX changes the question from "who is my best receiver" to
    "which of my remaining backs, receivers and tight ends fits the last
    hole best", and a SUPERFLEX makes a second quarterback a starter.

So both come from the league itself — Sleeper hands us `scoring_settings`
and `roster_positions` — and neither is assumed.

HOW A PROJECTION BECOMES *THIS* LEAGUE'S POINTS.

The base is `fp_ppr`, which is nflverse's own PPR total: exactly right for
a PPR league, and already containing the things we cannot rebuild from
parts (passing touchdowns before the 2026-08-15 ingest change, fumbles,
two-point conversions, return yards). Then the DIFFERENCE between this
league's rules and PPR is applied for every component we actually store:

    points = fp_ppr + Σ (league_rate - ppr_rate) × per_game_component

Adding a delta is safe where a component is missing — the term is simply
absent — but it is not HONEST unless the gap is reported, because an
absent term looks exactly like a rule that matches PPR. Every row carries
`exact` and `missing`, and the board says so rather than implying a
precision it does not have.

THE ASSIGNMENT IS SOLVED, NOT GREEDILY FILLED. Filling dedicated slots
first and flexing the leftovers is optimal only when slot eligibility
nests, and it stops being optimal the moment a SUPERFLEX exists: the
right answer can be to put your QB2 in the superflex and your QB1 in the
QB slot, or to bench a running back you would have flexed. This uses a
real maximum-weight assignment, and the tests check it against brute
force on small boards.

Read-only. Every input is handed in.
"""

from __future__ import annotations

#: What nflverse's `fp_ppr` already charges for each component. Deltas are
#: measured against these, so a league that matches PPR gets no adjustment
#: at all and the baseline passes through untouched.
PPR_BASELINE = {
    "rec": 1.0, "rec_yd": 0.1, "rush_yd": 0.1, "pass_yd": 0.04,
    "pass_td": 4.0, "pass_int": -2.0,
    # The two touchdown rates, added 2026-08-15. Every adapter already
    # produced these keys and nothing read them, so a league scoring a
    # rushing touchdown at 4 was scored at PPR's 6 in silence. Listing
    # them here is what makes the difference get applied — or, when the
    # component has not been ingested, REPORTED as missing instead of
    # passing as "agrees with PPR".
    "rush_td": 6.0, "rec_td": 6.0,
}
#: Sleeper's scoring key → the per-game market that scales it.
SCORING_MARKET = {
    "rec": "receptions", "rec_yd": "rec_yds", "rush_yd": "rush_yds",
    "pass_yd": "pass_yds", "pass_td": "pass_td", "pass_int": "pass_int",
    "rush_td": "rush_td", "rec_td": "rec_td",
}
#: Components only a quarterback produces. The ingest stores these for
#: quarterbacks alone, so for anyone else an absent value means zero —
#: which is a fact, not a gap. Rushing and receiving touchdowns are NOT
#: here: quarterbacks rush for plenty of them.
QB_ONLY_COMPONENTS = {"pass_yd", "pass_td", "pass_int"}
#: Slot name → the positions allowed in it. Anything not listed is a
#: bench seat and is never started.
SLOT_ELIGIBILITY = {
    "QB": {"QB"}, "RB": {"RB"}, "WR": {"WR"}, "TE": {"TE"},
    "K": {"K"}, "DEF": {"DEF"}, "DST": {"DEF"},
    "FLEX": {"RB", "WR", "TE"},
    "WRRB_FLEX": {"RB", "WR"},
    "REC_FLEX": {"WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"},
    "SUPERFLEX": {"QB", "RB", "WR", "TE"},
    "IDP_FLEX": set(),
}
BENCH_SLOTS = {"BN", "IR", "TAXI"}
#: A per-game mean under this many games is mostly noise.
MIN_GAMES = 3


# --- what a player is worth in this league ----------------------------------
#: Below this many games a player's own week-to-week spread is a rumour,
#: so his POSITION's pooled spread is used instead. Measured either way —
#: nothing here is a chosen number.
SD_MIN_GAMES = 5


def per_game(conn, season: int, markets=None, *, strict: bool = False) -> dict:
    """``{player: {market: mean, "_games": n, "_sd": spread, "position": pos}}``.

    Averaged over games the player actually appeared in, which is the
    right denominator for a start/sit call — dividing a season by 17 when
    he missed six weeks answers a question nobody asked.

    ``_sd`` IS THE WEEK-TO-WEEK SPREAD, and it exists because a mean on
    its own cannot answer a head-to-head. Two flex plays projected at
    11.0 are the same start until you know one of them has never scored
    under 8 and the other alternates 2 and 20 — which is the whole
    decision when you are a four-point underdog. Measured off the same
    logs, in one pass: population SD of the player's own weekly PPR, and
    for anyone under `SD_MIN_GAMES`, his position's pooled SD, because a
    rookie with two identical games would otherwise report certainty.
    ``_sd_basis`` says which, so a card can never imply a measurement it
    did not make.

    ``strict`` lets a failed read raise instead of answering ``{}`` (or
    without the teams), for `season_means`, which must never keep one.

    KEPT UNTIL THE SEASON'S LOGS CHANGE (2026-12-29). A league desk asked
    for these on every open, two reads over the whole log table for numbers
    that move only when a game is ingested (`season_means` measured the pair
    of seasons at 2.5 seconds on the box). A failed read is never kept.
    """
    if markets is None and not strict:
        from . import logcache
        try:
            return logcache.memo(conn, "fantasy_per_game", "nfl", (int(season),),
                                 lambda: per_game(conn, season, strict=True), code=__file__)
        except Exception:                                     # noqa: BLE001
            pass                 # read below, without strict: the answer this has always given
    markets = tuple(markets or (["fp_ppr"] + list(SCORING_MARKET.values())))
    q = ("SELECT player, position, market, COUNT(*) n, AVG(value) a, "
         "AVG(value*value) aa "
         "FROM player_game_logs WHERE sport='nfl' AND season=? AND market IN "
         "(%s) GROUP BY player, position, market" % ",".join("?" * len(markets)))
    out: dict = {}
    try:
        rows = conn.execute(q, [int(season)] + list(markets)).fetchall()
    except Exception:                                         # noqa: BLE001
        if strict:
            raise
        return {}
    own: dict = {}
    for r in rows:
        who = out.setdefault(r["player"], {"position": (r["position"] or "").upper(),
                                           "_games": 0})
        who[r["market"]] = float(r["a"] or 0.0)
        if r["market"] == "fp_ppr":
            who["_games"] = int(r["n"] or 0)
            # Population variance from the two moments SQLite can group.
            # Clamped at zero: floating point can put a constant series a
            # hair below it, and a negative variance has no square root.
            var = max(0.0, float(r["aa"] or 0.0) - float(r["a"] or 0.0) ** 2)
            own[r["player"]] = var ** 0.5
    # The pooled spread per position, over players with enough of a
    # sample to contribute one.
    pooled: dict = {}
    for name, sd in own.items():
        if int((out.get(name) or {}).get("_games") or 0) >= SD_MIN_GAMES:
            pooled.setdefault((out[name].get("position") or ""), []).append(sd)
    pooled = {pos: sum(v) / len(v) for pos, v in pooled.items() if v}
    for name, who in out.items():
        n = int(who.get("_games") or 0)
        if n >= SD_MIN_GAMES and name in own:
            who["_sd"], who["_sd_basis"] = round(own[name], 2), "own"
        elif who.get("position") in pooled:
            who["_sd"] = round(pooled[who["position"]], 2)
            who["_sd_basis"] = "position"
        else:
            who["_sd"], who["_sd_basis"] = None, "none"
    # HIS TEAM, from his latest game: what tells this week's projection
    # (engine/fantasyweek.with_week) that he is on a bye. A season average
    # carries no calendar, so without it a player whose team is off was
    # worth his average, and the optimiser started him.
    #
    # AND WHETHER HE HAS BEEN PLAYING (2026-12-15): `_missed` is how many of
    # his team's games have been played since his last one. A season average
    # is an average over the games he played, so it says nothing about the
    # four his club has just played without him. The fantasy audit of
    # 2026-12-15 found the desks starting such men at their full average:
    # Puka Nacua at 24.8 a game with no game since Week 9. engine/fantasyweek
    # .with_week reads `_missed` for anyone the week's board does not carry.
    # Not set once the regular season's logs are complete (Week 18 on), so
    # a man rested in Week 18 is not marked absent all offseason. COMPLETE
    # MEANS EVERY CLUB THAT PLAYED WEEK 17 HAS PLAYED WEEK 18, not that the
    # first one has (2026-12-16). Week 18 has Saturday games (2025: CAR-TB
    # and SEA-SF on 3 January), and with the latest week any club had logged
    # taken for the season's, those two ended it a day early and every mark
    # came off for Sunday's lineups: on 2025's logs, 247 men marked at Week
    # 17's end, none that Saturday. Week 17's clubs rather than every club
    # in the logs: no club has a bye in Week 17, and a code seen only early
    # in a season would otherwise keep it open all offseason.
    try:
        last: dict = {}
        club_weeks: dict = {}
        for r in conn.execute(
                "SELECT player, team, period FROM player_game_logs WHERE sport='nfl' AND season=? "
                "AND market='fp_ppr' AND team IS NOT NULL ORDER BY period", [int(season)]):
            if not r["team"]:
                continue
            wk = _week_no(r["period"])
            if wk is not None:
                club_weeks.setdefault(r["team"], set()).add(wk)
            if r["player"] in out:
                out[r["player"]]["team"] = r["team"]
                if wk is not None:
                    last[r["player"]] = wk
        finishing = [w for w in club_weeks.values() if SEASON_LAST_WEEK - 1 in w]
        if not (finishing and all(SEASON_LAST_WEEK in w for w in finishing)):
            for name, wk in last.items():
                played = club_weeks.get(out[name].get("team")) or ()
                out[name]["_missed"] = sum(1 for w in played if w > wk)
    except Exception:                                         # noqa: BLE001
        if strict:
            raise
    return out


#: The regular season's last week. Once a season's logs reach it, nobody
#: is "absent" any more: the season is over, not his availability.
SEASON_LAST_WEEK = 18


def _week_no(period) -> int | None:
    """The week number of an NFL log's period ("015" → 15), or None."""
    try:
        return int(str(period).strip())
    except (TypeError, ValueError):
        return None


def season_means(conn, season: int) -> dict:
    """The fantasy week's season means: last season's `per_game` overlaid by
    this season's (a man with no game yet this season keeps last season's),
    kept between builds until either season's logs change (engine/logcache).

    2.5 of the NFL build's 4-second fantasy week at 01:19 on 10 November, two
    aggregates over the box's whole log table for numbers that change only
    when a game is ingested. A read that fails is never kept: it raises
    inside the kept read, and this answers as the build always did."""
    from . import logcache
    season = int(season)

    def fresh() -> dict:
        return {**per_game(conn, season - 1, strict=True), **per_game(conn, season, strict=True)}

    try:
        return logcache.memo(conn, "fantasy_means", "nfl", (season - 1, season), fresh, code=__file__)
    except Exception:                                         # noqa: BLE001
        return {**per_game(conn, season - 1), **per_game(conn, season)}


def with_board(means: dict, board: list[dict] | None) -> dict:
    """`means` plus a projected fallback for anyone it has never seen.

    THE BUG THIS CLOSES, measured 2026-08-20 on a fixture roster. `per_game`
    reads `player_game_logs`; a player with no rows there is absent from
    `means`, and `league_points` starts from `float(means.get("fp_ppr") or
    0.0)` — so he is worth EXACTLY ZERO POINTS. Consequences, all of them
    live before this:

      * the lineup optimiser benched a first-round rookie running back
        behind a 4.0-point receiver, and reported the lineup as optimal;
      * `fantasy_trade` proposed no deal involving him in either
        direction — giving him away costs nothing by this arithmetic, so
        the rival's side never clears MIN_GAIN and every such trade is
        filtered out before anyone sees it.

    It is the same mistake as a zero in a usage column: an ABSENT
    measurement scored as a measured zero. The difference is that this one
    was not disclosed anywhere, because a benched player looks like a
    judgement rather than a gap.

    The fix is only possible now. The draft board carries a projection for
    precisely these people — rookies and anyone who missed the season are
    placed at the market's own draft rank (engine/draftmarket.py) — and
    `proj` is in the same unit as `fp_ppr`, PPR points per game. So the
    board answers where the logs cannot.

    Two rules that keep this honest:

      * A MEASUREMENT IS NEVER OVERRIDDEN. Only players absent from
        `means` are filled. A projection must not quietly replace a season
        of real games.
      * THE ROW SAYS SO. `_from_board` rides along, `_games` stays 0, and
        `lineup()` lists every player valued this way, so a starting
        eleven built partly on projections cannot be mistaken for one
        built on results.

    Receptions come across too, because the PPR-to-league conversion needs
    them — without it a half-PPR or TE-premium league would adjust a
    board-valued player as though he catches nothing, which is the defect
    already fixed once in the mock draft's scoring.

    Returns a NEW dict; the input is not mutated.
    """
    if not board:
        return means or {}
    out = dict(means or {})
    for r in board or []:
        name = r.get("player")
        if not name or name in out:
            continue
        proj = r.get("proj")
        if not isinstance(proj, (int, float)):
            continue
        row = {"position": (r.get("position") or "").upper(),
               "fp_ppr": float(proj), "_games": 0, "_from_board": True}
        rec = r.get("rec_pg")
        if isinstance(rec, (int, float)):
            row["receptions"] = float(rec)
        out[name] = row
    return out


def league_points(means: dict, scoring: dict) -> dict:
    """One player's per-game points under this league. ``{points, exact, missing}``.

    Starts from the PPR total and adds only the DIFFERENCES this league
    makes. A missing component cannot be adjusted for, and that is
    reported rather than silently treated as "matches PPR".
    """
    base = float((means or {}).get("fp_ppr") or 0.0)
    pos = (means or {}).get("position") or ""
    pts = base
    missing = []
    for key, ppr_rate in PPR_BASELINE.items():
        want = (scoring or {}).get(key)
        if want is None or abs(float(want) - ppr_rate) < 1e-9:
            continue                       # this league agrees with PPR here
        market = SCORING_MARKET[key]
        have = (means or {}).get(market)
        if have is None:
            # A RECEIVER'S PASSING TOUCHDOWNS ARE ZERO, NOT UNKNOWN. The
            # ingest stores the passing markets for quarterbacks only
            # (`NFL_QB_ONLY`), so without this every wide receiver, back
            # and tight end carried `exact: false` and a permanent
            # "could not adjust for: pass_int, pass_td" — seen on CeeDee
            # Lamb the first time a Yahoo league rendered. A warning that
            # fires on every row of the table is one nobody reads, and it
            # would have buried a real gap the day one appeared.
            if key in QB_ONLY_COMPONENTS and pos and pos != "QB":
                continue
            # A KICKER'S AND A TEAM DEFENSE'S CATCHES AND YARDS ARE ZERO, NOT
            # UNKNOWN: their week is scored on its own parts (kicking points,
            # engine/dstproj), never on these.
            if pos in ("K", "DEF"):
                continue
            missing.append(key)
            continue
        pts += (float(want) - ppr_rate) * float(have)
    # TE premium is a bonus PER RECEPTION on top of the reception rate,
    # and it is the single most common reason a generic ranking starts the
    # wrong tight end.
    bonus = (scoring or {}).get("bonus_rec_te")
    if bonus and pos == "TE":
        rec = (means or {}).get("receptions")
        if rec is None:
            missing.append("bonus_rec_te")
        else:
            pts += float(bonus) * float(rec)
    return {"points": round(pts, 2), "exact": not missing,
            "missing": sorted(set(missing)), "base_ppr": round(base, 2)}


# --- the assignment ---------------------------------------------------------
def starting_slots(roster_positions) -> list[str]:
    """The startable slots, in league order. Bench and IR are dropped."""
    return [str(s).upper() for s in (roster_positions or [])
            if str(s).upper() not in BENCH_SLOTS]


def _eligible(slot: str, position: str) -> bool:
    return position in SLOT_ELIGIBILITY.get(slot, set())


def assign(players: list[dict], slots: list[str]) -> dict:
    """Maximum-weight assignment of players to slots. ``{slot index: player}``.

    Kuhn's algorithm run in descending value order, which for a bipartite
    graph gives the maximum-weight matching: taking players best-first and
    augmenting when a seat is contested can only ever improve the total,
    and a player who cannot be seated even by rearranging was worth less
    than everyone already in.

    Not a greedy fill. Filling dedicated slots and flexing the leftovers
    is optimal only while eligibility nests, and a SUPERFLEX breaks that —
    `tests/test_fantasy_lineup.py` checks this against brute force.
    """
    order = sorted(range(len(players)),
                   key=lambda i: -float(players[i].get("points") or 0.0))
    seat: dict = {}                        # slot index -> player index

    def try_seat(pi, seen):
        for si, slot in enumerate(slots):
            if si in seen or not _eligible(slot, players[pi].get("position") or ""):
                continue
            seen.add(si)
            if si not in seat or try_seat(seat[si], seen):
                seat[si] = pi
                return True
        return False

    for pi in order:
        try_seat(pi, set())
    return {si: players[pi] for si, pi in seat.items()}


def _pairing(n: int, k: int, score) -> list:
    """Each of ``n`` newcomers matched to one of ``k`` starters, or to no
    one, each starter used at most once, so that the summed
    ``score(i, j)`` is the largest it can be (``j`` is None for no one).
    Returns, by newcomer, the starter's index or None.

    The Hungarian method (Kuhn-Munkres, with potentials), on whole
    numbers so it is exact. Every newcomer has a column of his own for
    "no one", so a match always exists. Its work grows as the cube of
    the number of changes; trying every pairing grows as its factorial.
    Twelve changes each way take at most 1,872 column scans (24 columns,
    78 steps; 1,080 at worst on 300 random cases), against 479,001,600
    ways to match twelve starters to twelve newcomers.
    `tests/test_a_ruled_out_starter_is_paired_with_his_own_man.py`
    checks it against every pairing on small cases.
    """
    m = k + n
    cost = [[-score(i, j if j < k else None) for j in range(m)] for i in range(n)]
    inf = float("inf")
    u = [0] * (n + 1)
    v = [0] * (m + 1)
    p = [0] * (m + 1)            # column -> the row holding it, 0 for none
    way = [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]
            delta, j1 = inf, 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while j0:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
    got: list = [None] * n
    for j in range(1, k + 1):
        if p[j]:
            got[p[j] - 1] = j - 1
    return got


def lineup(roster: list[dict], roster_positions, scoring: dict,
           means: dict, min_games: int = MIN_GAMES) -> dict:
    """The whole answer: starters, bench, and what each swap is worth.

    ``roster`` is ``[{player, position}]``. Players with too few games are
    kept but flagged — a rookie with two games is not a reason to leave a
    slot empty, and a board that silently drops him looks like it lost
    him.
    """
    slots = starting_slots(roster_positions)
    rows = []
    for r in roster or []:
        name = r.get("player")
        m = (means or {}).get(name) or {}
        pos = (r.get("position") or m.get("position") or "").upper()
        scored = league_points({**m, "position": pos}, scoring)
        rows.append({
            "player": name, "position": pos,
            "points": scored["points"], "exact": scored["exact"],
            "missing": scored["missing"], "base_ppr": scored["base_ppr"],
            "games": int(m.get("_games") or 0),
            "thin": int(m.get("_games") or 0) < min_games,
            # Valued from the draft board rather than from games he
            # played. Distinct from `exact`, which is about whether this
            # LEAGUE's scoring could be applied — a different question.
            "projected": bool(m.get("_from_board")),
            # THIS WEEK, when the desk read it (engine/fantasyweek
            # .with_week): his opponent, matchup, script and why — or that
            # he is on a bye or ruled out, or that the week's board does
            # not carry him and his season average stands in.
            "week": m.get("_week"),
            "basis": ("week" if m.get("_from_week") else
                      "board" if m.get("_from_board") else
                      "season" if m else "none"),
            # WHO HE HAS ACTUALLY GOT IN. Optional, and absent on the
            # platforms whose league read does not carry it — see the
            # `current` block below for what that costs.
            "starting": bool(r.get("starting")),
        })
    seated = assign(rows, slots)
    starters = []
    for si, slot in enumerate(slots):
        p = seated.get(si)
        starters.append({"slot": slot, **(p or {"player": None, "points": 0.0})})
    started = {p["player"] for p in seated.values()}
    bench = sorted((r for r in rows if r["player"] not in started),
                   key=lambda r: -r["points"])

    # WHAT TO CHANGE, against the lineup he has actually got in.
    #
    # THE BUG THIS ENDS, and it is a quiet one. `swaps` used to compare
    # `starters` against `bench` — but `starters` IS `assign`, a
    # maximum-weight matching, so no bench player can beat the starter
    # whose seat he is eligible for: that swap would raise the total and
    # the matching would already have made it. The list was therefore
    # empty by construction, on every roster, forever. Three thousand
    # random rosters produced zero swaps, which is not a coincidence,
    # it is the proof. The desk's "Change these" section could never
    # render, and its fallback — "Nothing to change, this is already the
    # best legal lineup on your roster" — printed every single week. It
    # was TRUE of the lineup we computed and said nothing at all about
    # the lineup he had set, which is the only lineup he can change.
    #
    # So the comparison is now against `starting`: the players he has in
    # right now. Out = someone he is starting who is not in the best
    # lineup. In = someone in the best lineup he has on the bench.
    #
    # HIS TOTAL IS SCORED AT HIS OWN BEST ARRANGEMENT of the players he
    # picked — `assign` again, over that subset — rather than at the
    # slots he literally used, because two of the three platforms do not
    # tell us which slot each starter sits in. That makes `gain_total` a
    # LOWER BOUND on what the change is worth: if he has also mis-slotted
    # someone, he is losing more than this, never less. The note says so.
    have = {r["player"] for r in rows if r.get("starting")}
    current = None
    swaps = []
    if have:
        def _total(names):
            seat = assign([r for r in rows if r["player"] in names], slots)
            return round(sum(p["points"] for p in seat.values()), 2)

        base = _total(have)
        current = {"players": sorted(have), "total": base}
        slot_of = {p["player"]: slots[si] for si, p in seated.items()}
        outs = [r for r in rows if r.get("starting") and r["player"] not in started]
        ins = [p for p in seated.values() if p["player"] not in have]
        # EACH GAIN IS THAT ONE CHANGE, RE-SCORED, and the first draft of
        # this got it wrong in a way worth remembering. Subtracting the
        # benched man's points from the started man's gave 17.0 for a
        # swap actually worth 12.0 — because the player coming out was
        # not the one whose seat the newcomer takes. Seating the whole
        # lineup again with the single move applied answers the question
        # a manager is really asking: if I make THIS change and nothing
        # else, what do I gain?
        #
        # So these do not sum to `gain_total`, and should not: two moves
        # can compete for the same seat. Each row is true on its own; the
        # header total is true about all of them together.
        #
        # WHO COMES OUT FOR WHOM (2026-12-15). The pairs used to be made by
        # sort order — the weakest starter out for the best bench man in —
        # with no look at positions, so a manager whose quarterback was
        # ruled out read "QB One is out: start WR B", then "start QB Two
        # over WR A" (the fantasy audit found a quarterback paired with a
        # skill player in 1,675 of 6,000 swap rows on random rosters). Now
        # every pairing is scored as that one move re-seated, and the
        # largest is taken first, each player used once: the incoming man
        # replaces the starter whose seat he really takes. A tie goes to the
        # starter at his own position, then to the one scoring less.
        #
        # THE PAIRING AS A WHOLE, NOT ONE MOVE AT A TIME (2026-12-16). Taking
        # the largest move first can take the starter another newcomer needs,
        # most often when moves tie, and in a superflex they tie often: a
        # starter at 0.0 can be swapped for anyone. On 3,997 random lineups (the second fantasy review) it
        # wrote 112 rows that LOSE points — "start WR5 over TE0, -11.3"
        # beside "start RB4 over WR1, +9.4", where RB4 over TE0 and WR5 over
        # WR1 are +9.4 and +0.8 — and in 96 lineups it paired a ruled-out
        # quarterback with a skill player while the quarterback coming in
        # replaced someone else. Chosen whole, on those lineups and 15,976
        # more, no row loses points (580 did) and no ruled-out quarterback
        # is left to a skill player that way (462 were). The order:
        #   1. every starter who is not in the best lineup is paired with
        #      someone (an incoming man is left on "no one" only when there
        #      are more of them than starters to replace: he fills an empty
        #      seat);
        #   2. no row loses points, when a pairing can manage that (the
        #      least lost, summed over the rows that lose);
        #   3. then the rows add up to the most points;
        #   4. then the most men replaced at their own position;
        #   5. then, among those, the best newcomer at a position for the
        #      weakest starter at it: with two quarterbacks coming out and
        #      one going in, he replaces the ruled-out one (the smallest sum
        #      of his points times the starter's; the rearrangement rule
        #      makes that "best for weakest");
        #   6. then the big moves as big as they can be and the small ones
        #      small (the largest sum of the rows' squares), so a change
        #      worth 0.7 is shown as 0.7, not hidden inside two moves of
        #      12.3 and 11.0.
        # Each is a whole number, weighted far apart (`weight` below, sized
        # for twenty rows of three hundred points), so the sum ranks them in
        # that order and the Hungarian method finds the best exactly.
        pos_of = {r["player"]: (r.get("position") or "") for r in rows}
        pts_of = {r["player"]: float(r.get("points") or 0.0) for r in rows}
        in_names = [p["player"] for p in ins]
        out_names = [o["player"] for o in outs]
        gain_of = {}
        for i_name in in_names:
            for o_name in out_names + [None]:
                after = set(have) | {i_name}
                if o_name is not None:
                    after.discard(o_name)
                gain_of[(i_name, o_name)] = round(_total(after) - base, 2)
        weight = 10 ** 12

        def _score(i, j):
            i_name = in_names[i]
            o_name = out_names[j] if j is not None else None
            cents = round(gain_of[(i_name, o_name)] * 100)
            kept = min(cents, 0) * weight ** 4 + cents * weight ** 3 + cents * cents
            if o_name is None:
                return kept
            same = int(pos_of.get(o_name) == pos_of.get(i_name))
            spread = -round(pts_of.get(i_name, 0.0) * 100) * round(pts_of.get(o_name, 0.0) * 100)
            return weight ** 5 + kept + same * weight ** 2 + same * spread * weight

        took = _pairing(len(in_names), len(out_names), _score)
        paired: dict = {}
        for i_name, j in zip(in_names, took):
            o_name = out_names[j] if j is not None else None
            # An incoming man with no starter to replace fills a seat that
            # stood empty: "out: null".
            paired[i_name] = (o_name, gain_of[(i_name, o_name)])
        for inp in sorted(ins, key=lambda p: (-paired[p["player"]][1], -float(p.get("points") or 0.0))):
            out_name, gain = paired[inp["player"]]
            swaps.append({"slot": slot_of.get(inp["player"], ""),
                          "out": out_name,
                          "in": inp["player"],
                          "gain": gain})
    return {
        "slots": slots,
        "starters": starters,
        "bench": bench,
        "total": round(sum(s["points"] for s in starters), 2),
        # None, not [], when the platform never told us who he started.
        # An empty list means "nothing to change" and that is a different
        # sentence from "we cannot see your lineup" — the desk prints
        # them apart.
        "current": current,
        "gain_total": (round(sum(s["points"] for s in starters)
                             - current["total"], 2) if current else None),
        "swaps": sorted(swaps, key=lambda s: -s["gain"]),
        "exact": all(r["exact"] for r in rows) if rows else True,
        # Named, not just counted: "three of your starters are projected"
        # is a caveat a manager can act on, a bare flag is not.
        "projected": sorted(r["player"] for r in rows if r.get("projected")),
        "missing": sorted({k for r in rows for k in r["missing"]}),
        "note": ("Scored under your league's own settings, starting from "
                 "nflverse's PPR total and applying only the differences. "
                 "A component we do not store cannot be adjusted for, and "
                 "any that apply are named rather than assumed to match."),
        # WHAT EACH STARTER IS VALUED ON: this week's projection, a bye or
        # an Out (both "week"), his season average because this week's
        # board does not carry him ("season"), or the draft board ("board").
        "basis": {b: n for b in ("week", "season", "board", "none")
                  for n in [sum(1 for s in starters
                                if s.get("player") and s.get("basis") == b)] if n},
    }
