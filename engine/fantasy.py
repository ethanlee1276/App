"""Fantasy football engine — volume is predictive, efficiency is noise.

Points are the OUTPUT: a lagging indicator contaminated by touchdown luck
and one 60-yard catch. The INPUT is opportunity — targets, carries, and
their share of the team's work — and that's what carries into next week.
Every view here is a different read of the same stored usage rows:

* **usage board** — each player's share of team targets/carries, framed as
  the spec demands: last week vs 4-week average vs season. The DELTA is
  where the money is; a riser at 42% beats a flat 60%.
* **buy-low / sell-high** — expected points from pure volume (league-wide
  value per target and per carry, fit from our own data each season)
  against actual PPR scoring. Big overshoot = likely to cool; big
  undershoot = usage says production is coming. Sustainable-band caveat
  applied: good players legitimately beat volume, so small gaps are noise.
* **game scripts** — Vegas is the input: implied team totals from
  spread/total, the four archetypes, and confidence that SCALES with
  spread size (7+ favorites win ~79%; a 2-point spread predicts nothing).

Data: the nflverse usage rows ingested alongside player logs. Offseason
shows the last completed season, labeled as such.
"""

from __future__ import annotations

from .statmath import clamp

USAGE_MIN_WEEKS = 4
BOARD_LIMIT = 60
SUSTAINABLE_PPG = 1.5          # gap within this band is skill/noise, not signal
# THE ONE TABLE, moved to engine/gamescript on 2026-09-02 so the prop
# card, the Most Likely page and this page say the same thing about
# the same number (Ethan: "conflicting data with our most likely
# page and the fantasy game script page"). Imported, not copied.
from .gamescript import ARCHETYPES as SCRIPT_ARCHETYPES  # noqa: E402


def latest_season(conn) -> int | None:
    row = conn.execute(
        "SELECT MAX(season) FROM player_game_logs WHERE sport='nfl' "
        "AND market='targets'").fetchone()
    return int(row[0]) if row and row[0] is not None else None


def usage_freshness(season: int, today: str | None = None) -> dict | None:
    """None when the ingested season is current; {have, expected} when it
    lags. "Current" means the season season_of() puts today in — during
    the offseason gap that is the season that just finished, which is
    exactly the season a usage board SHOULD be built from.

    Exists because latest_season() answers "what is the newest season we
    have" and nothing asked "is that the newest season there IS". On a
    box whose NFL ingest stopped in 2022, the draft kit kept projecting
    Tom Brady forward each August and calling it last season's usage
    (Ethan, 2026-08-24)."""
    import datetime as _dt

    from .seasons import season_of
    day = today or _dt.date.today().isoformat()
    expected = season_of("nfl", day)
    if season is None or season >= expected:
        return None
    return {"have": int(season), "expected": int(expected)}


def _weekly(conn, season: int) -> dict:
    """{player: {"team", "position", "weeks": {wk: {market: value}}}} plus
    {(team, wk): {market: team total}} in one pass.

    READ ONCE, AND KEPT UNTIL A GAME OF THE SEASON IS ADDED (engine/logcache). One build of the page asked for these
    rows seven times and for `_pbp_weekly`'s three (29 December 2026: 3.3 of the build's 4.2 seconds here, on a history
    of 3.2 million rows; the step took 59.0 and 44.2 seconds on the box)."""
    from . import logcache
    return logcache.memo(conn, "fantasy_weekly", "nfl", (season,), lambda: _read_weekly(conn, season), code=__file__)


def _read_weekly(conn, season: int) -> dict:
    """`_weekly`'s rows, read off the log."""
    players: dict[str, dict] = {}
    teams: dict[tuple, dict] = {}
    for r in conn.execute(
            "SELECT player, team, opponent, position, period, market, value "
            "FROM player_game_logs WHERE sport='nfl' AND season=? AND market "
            "IN ('targets','carries','receptions','air_yards','fp_ppr')",
            (season,)):
        wk = r["period"]
        p = players.setdefault(r["player"], {"team": r["team"],
                                             "position": r["position"],
                                             "weeks": {}, "_team_wk": "", "clubs": {}})
        # HIS TEAM IS HIS LATEST GAME'S (2026-12-15). The rows come in no
        # order, so "the last row read" was any week's team, and a man traded
        # in October could be filed under the club he left.
        if r["team"] and str(wk) >= p["_team_wk"]:
            p["team"], p["_team_wk"] = r["team"], str(wk)
        # And each week's club, so a week's share is of the club he played
        # for that week (`usage_board`, 2026-12-16).
        if r["team"]:
            p["clubs"][wk] = r["team"]
        p["weeks"].setdefault(wk, {})[r["market"]] = float(r["value"])
        t = teams.setdefault((r["team"], wk), {})
        t[r["market"]] = t.get(r["market"], 0.0) + float(r["value"])
    return {"players": players, "teams": teams}


def club_last_week(data: dict) -> dict:
    """{club: the latest week it has a game logged}, from `_weekly`'s rows."""
    out: dict = {}
    for team, wk in data["teams"]:
        if team and str(wk) > out.get(team, ""):
            out[team] = str(wk)
    return out


def games_through(data: dict) -> dict:
    """{"week": the latest week at least half the clubs have played, "ahead":
    how many games of the week after it are in}, from `_weekly`'s rows.

    What the panels' "Games through Week N" can say. Until 2026-12-16 it was
    the latest week of any row on the board, so from Thursday night to Sunday
    afternoon it named a week only Thursday's two clubs had played (the
    review that day: "Games through Week 14" over 52 rows from Week 13, 5
    from 12 and 3 from Thursday's game)."""
    weeks = sorted((_int_week(w) or 0 for w in club_last_week(data).values()), reverse=True)
    if not weeks or not weeks[0]:
        return {"week": None, "ahead": 0}
    week = weeks[(len(weeks) - 1) // 2]
    return {"week": week or None, "ahead": (sum(1 for w in weeks if w > week) + 1) // 2}


def _int_week(period) -> int | None:
    """"014" → 14; None when the period is not a week number."""
    try:
        return int(str(period))
    except (TypeError, ValueError):
        return None


def _share(part: float, whole: float) -> float | None:
    return part / whole if whole > 0 else None


def weeks_ingested(data: dict) -> int:
    """How many distinct weeks of the season the usage rows cover."""
    return len({wk for p in data["players"].values() for wk in p["weeks"]})


def week_floor(data: dict, floor: int = USAGE_MIN_WEEKS) -> int:
    """The weeks a player must have before a board reads him: the
    stability floor, OR every week the season has played so far,
    whichever is smaller.

    Ethan, 2026-09-14, the Monday after Week 1: "the fantasy pages
    including the calendar is completely empty." USAGE_MIN_WEEKS is
    four, and every board applied it as an absolute — so from the first
    Sunday to the fourth, no player in the league qualified for usage,
    buy/sell, the draft kit or the calendar that reads it, and the
    whole room sat on "No usage rows for this season yet" beside a
    full Week 1 file. Four weeks is the right bar once four weeks
    exist; before that the bar is what the season has, and every row
    carries `weeks` so the page can say how thin it is.
    """
    return max(1, min(int(floor), weeks_ingested(data)))


#: Generational suffixes, which are not surnames.
#:
#: `engine.backtest._norm` strips exactly this set and has since it was
#: written. `_short_key` did not, and took the LAST name-part — so
#: "Chris Godwin Jr." keyed as ("c", "jr") and could never meet the
#: play-by-play feed's "C.Godwin". Every usage map is keyed by this
#: function: red-zone work, snap share, volume role, and the xFP share
#: the touchdown model now leans on. 32 of the 1,260 NFL players logged
#: in 2025 have one of these, and they are not marginal names — Brian
#: Thomas Jr., Chris Godwin Jr., Marvin Harrison Jr., Deebo Samuel Sr.,
#: Kenneth Walker III. All of them were invisible to every measurement
#: the model makes about usage.
NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


#: Players the two feeds call different things, because the player
#: changed the name he plays under. Rules cannot reach these, and every
#: one was found by `nflusage.join_audit` rather than by reading names:
#: each had 60-113 touches in a season with no measured usage at all.
#:
#: Keyed and valued as (first initial, surname), mapping the box score's
#: spelling onto the play-by-play's. Kept deliberately short — an alias
#: table is a place bad guesses hide, so nothing goes in without the
#: audit naming it first.
NAME_ALIASES = {
    ("b", "knight"): ("z", "knight"),      # Zonovan "Bam" Knight
    ("r", "chosen"): ("r", "anderson"),    # Robbie Anderson -> Robbie Chosen
    ("d", "harty"): ("d", "harris"),       # Deonte Harris -> Deonte Harty
}


def _fold(text: str) -> str:
    """Lowercase with accents removed.

    The two feeds do not agree on them: the weekly box score writes
    "Audric Estimé" and the play-by-play writes "A.Estime". One player a
    season, which is why it went unnoticed — and exactly the reason to
    fold rather than to keep finding them one at a time."""
    import unicodedata
    return "".join(ch for ch in unicodedata.normalize("NFD", str(text).lower())
                   if not unicodedata.combining(ch))


def _short_key(name: str, team: str) -> tuple:
    """Join key across name styles: pbp says "P.Mahomes", weekly stats say
    "Patrick Mahomes" — (first initial, last name, team) matches both.

    A trailing generational suffix is dropped, because it is not the
    surname and only one of the two feeds writes it."""
    parts = [p for p in _fold(name).replace(".", " ").split() if p]
    while len(parts) > 1 and parts[-1] in NAME_SUFFIXES:
        parts.pop()
    if not parts:
        return ("", "", team)
    key = (parts[0][0], parts[-1])
    return NAME_ALIASES.get(key, key) + (team,)


def _pbp_weekly(conn, season: int) -> dict:
    """{short_key: {week: {"xfp"|"rz_tgt"|"i5_car": value}}} from ingested
    play-by-play aggregates (empty dict when pbp was never ingested). Kept
    as `_weekly` is."""
    from . import logcache
    return logcache.memo(conn, "fantasy_pbp", "nfl", (season,), lambda: _read_pbp_weekly(conn, season), code=__file__)


def _read_pbp_weekly(conn, season: int) -> dict:
    """`_pbp_weekly`'s rows, read off the log."""
    out: dict = {}
    for r in conn.execute(
            "SELECT player, team, period, market, value FROM player_game_logs "
            "WHERE sport='nfl' AND season=? AND market IN "
            "('xfp','rz_tgt','i5_car')", (season,)):
        key = _short_key(r["player"], r["team"])
        out.setdefault(key, {}).setdefault(r["period"], {})[r["market"]] = \
            float(r["value"])
    return out


def jobs(data: dict) -> dict:
    """{(club, name): {"share", "missed"}} from `_weekly`'s rows: what each man had of his club's carries (a back) or
    targets over his last four games, and how many games the club has played since his last. The waiver lists ask it
    whether a man who is out left a real job, and lately (engine/waivers.JOB)."""
    from .waivers import _name, team_key
    played: dict = {}
    for team, wk in data["teams"]:
        played.setdefault(team, set()).add(str(wk))
    out: dict = {}
    for player, p in data["players"].items():
        key = "carries" if p["position"] == "RB" else "targets"
        weeks = sorted(p["weeks"])
        got = [_share(p["weeks"][wk].get(key, 0.0),
                      data["teams"].get(((p.get("clubs") or {}).get(wk) or p["team"], wk), {}).get(key, 0.0))
               for wk in weeks[-4:]]
        got = [g for g in got if g is not None]
        if got:
            out[(team_key(p["team"]), _name(player))] = {
                "share": round(sum(got) / len(got), 3),
                "missed": sum(1 for wk in played.get(p["team"], ()) if wk > str(weeks[-1]))}
    return out


def usage_board(conn, season: int, limit: int = BOARD_LIMIT) -> list[dict]:
    """Target/carry shares with the trend framing: last week vs 4-week
    average vs season, sorted so the biggest movers surface first."""
    data = _weekly(conn, season)
    pbp = _pbp_weekly(conn, season)
    floor = week_floor(data)
    club_last = club_last_week(data)
    out = []
    for player, p in data["players"].items():
        weeks = sorted(p["weeks"])
        if len(weeks) < floor:
            continue
        # ONLY MEN WHO PLAYED THEIR TEAM'S LATEST GAME (2026-12-15). "Last
        # week's share" was his own last game's, however long ago: the
        # fantasy audit found 17 of the 60 rows belonging to men whose team
        # had played Week 14 without them, Tyquan Thornton (last game Week
        # 4) among the risers and Terry McLaurin (Week 6) named heir to a
        # job twice. This board feeds the risers, the heirs, the streamers
        # and the waiver watch, so it is filtered here, once.
        if weeks[-1] < club_last.get(p["team"], ""):
            continue
        share_key = "carries" if p["position"] == "RB" else "targets"

        # EACH WEEK OVER THE CLUB HE PLAYED FOR THAT WEEK (2026-12-16). Every
        # week was divided by his current club's totals, so a traded man's
        # weeks for the club he left were over the wrong club's carries: the
        # 2026-12-16 review found Kendre Miller's 20 New Orleans carries in
        # Week 6 over Dallas's 15, a 133% week, and his 4-week share at 63.8%
        # against a true 47.5%.
        def wk_share(wk):
            mine = p["weeks"][wk].get(share_key, 0.0)
            club = (p.get("clubs") or {}).get(wk) or p["team"]
            team = data["teams"].get((club, wk), {}).get(share_key, 0.0)
            return _share(mine, team)

        shares = [s for s in (wk_share(w) for w in weeks) if s is not None]
        if not shares:
            continue
        last = wk_share(weeks[-1])
        prior4 = [s for s in (wk_share(w) for w in weeks[-5:-1]) if s is not None]
        l4 = sum(prior4) / len(prior4) if prior4 else None
        season_avg = sum(shares) / len(shares)
        delta = (last - l4) if (last is not None and l4 is not None) else 0.0
        fp = [p["weeks"][w].get("fp_ppr", 0.0) for w in weeks]
        # TD equity from play-by-play: inside-5 carries for RBs, red-zone
        # targets for pass-catchers, per game.
        pw = pbp.get(_short_key(player, p["team"]), {})
        rz_key = "i5_car" if share_key == "carries" else "rz_tgt"
        rz_vals = [m.get(rz_key, 0.0) for m in pw.values()]
        out.append({
            "player": player, "team": p["team"], "position": p["position"],
            "metric": "carry share" if share_key == "carries" else "target share",
            "season": round(season_avg, 3),
            "l4": round(l4, 3) if l4 is not None else None,
            "last": round(last, 3) if last is not None else None,
            "delta": round(delta, 3),
            "fp_pg": round(sum(fp) / len(fp), 1),
            "rz_pg": round(sum(rz_vals) / len(rz_vals), 1) if rz_vals else None,
            "rz_label": "i5 car/g" if rz_key == "i5_car" else "RZ tgt/g",
            "weeks": len(weeks),
            "last_week": _int_week(weeks[-1]),
        })
    # Real usage first, biggest movement on top of it.
    out.sort(key=lambda r: (-abs(r["delta"]), -r["season"]))
    return out[:limit]


#: Positions this fit cannot describe, and therefore does not.
#:
#: The regression is `fp ≈ a*targets + b*carries` with NO intercept, so it
#: can only price a position whose scoring IS targets and carries. A
#: quarterback's is passing, and passing is not a regressor here.
#:
#: BOTH CALLERS ALREADY SAY SO, in their own words. `buy_sell_board`:
#: "their scoring is passing-driven and both expectation models here only
#: see targets and carries." `fantasy_draft._players`: "Passing production
#: has no volume model here." Each skips quarterbacks before it looks a
#: rate up — so the QB coefficients were computed for nobody.
#:
#: They were still PUBLISHED. `fantasy_build` writes this dict straight
#: into fantasy.json, and on this box it said a QB target is worth 3.556
#: PPR points and a QB carry 2.943. Those are not small numbers and they
#: are not real ones: with passing out of the regressors and no intercept,
#: the coefficients absorb whatever happens to correlate with a
#: quarterback being on the field. No page read the field, so nothing
#: displayed them and nothing caught them; `engine/feedaudit.py` did, by
#: asking which published fields no page reads.
#:
#: Named rather than allow-listed on purpose. Every other position in the
#: weekly data scores on touches — fullbacks included — and kickers and
#: defenses never clear the targets-plus-carries floor the boards apply.
#: The rule is "a position whose scoring these two regressors cannot see",
#: and in NFL data that is the quarterback.
NO_VOLUME_FIT = ("QB",)


def league_rates(conn, season: int,
                 min_rows: int = 50) -> dict[str, tuple[float, float]]:
    """Per-position PPR value of one target and one carry, fit from our own
    season data (least squares on player-weeks). Self-derived — no magic
    constants to go stale.

    A position in `NO_VOLUME_FIT` is absent rather than approximate.
    """
    data = _weekly(conn, season)
    by_pos: dict[str, list[tuple[float, float, float]]] = {}
    for p in data["players"].values():
        if (p["position"] or "").upper() in NO_VOLUME_FIT:
            continue
        for _wk, m in p["weeks"].items():
            by_pos.setdefault(p["position"], []).append(
                (m.get("targets", 0.0), m.get("carries", 0.0),
                 m.get("fp_ppr", 0.0)))
    rates: dict[str, tuple[float, float]] = {}
    for pos, rows in by_pos.items():
        if len(rows) < min_rows:
            continue
        # Normal equations for fp ≈ a*targets + b*carries (no intercept).
        # Degenerate samples (a position with no carries, or no targets)
        # collapse to the single-regressor fit instead of vanishing.
        stt = sum(t * t for t, c, f in rows)
        scc = sum(c * c for t, c, f in rows)
        stc = sum(t * c for t, c, f in rows)
        stf = sum(t * f for t, c, f in rows)
        scf = sum(c * f for t, c, f in rows)
        if stt < 1e-9 and scc < 1e-9:
            continue
        if stt < 1e-9:
            a, b = 0.0, scf / scc
        elif scc < 1e-9:
            a, b = stf / stt, 0.0
        else:
            det = stt * scc - stc * stc
            if abs(det) < 1e-9:
                continue
            a = (stf * scc - scf * stc) / det
            b = (scf * stt - stf * stc) / det
        rates[pos] = (round(clamp(a, 0.0, 5.0), 3), round(clamp(b, 0.0, 3.0), 3))
    return rates


def buy_sell_board(conn, season: int, limit: int = 12,
                   min_fit_rows: int = 50) -> dict:
    """Rank the gap between volume-expected and actual points per game.

    Positive gap = producing above what the opportunity supports (sell-high
    / regression risk); negative = the usage says production is coming
    (buy-low). Gaps inside the sustainable band are excluded — good players
    legitimately beat volume by ~1.5 PPG, and calling that luck is wrong."""
    data = _weekly(conn, season)
    rates = league_rates(conn, season, min_rows=min_fit_rows)
    pbp = _pbp_weekly(conn, season)
    floor = week_floor(data)
    rows = []
    for player, p in data["players"].items():
        # No QBs on this board, on purpose: their scoring is passing-driven
        # and both expectation models here (xFP and the target/carry fit)
        # only see targets and carries. A mobile QB reads "actual 18,
        # volume says 5, SELL HIGH" — which is the model confessing it
        # can't price the position, not a trade signal.
        if (p["position"] or "").upper() == "QB":
            continue
        rate = rates.get(p["position"])
        weeks = sorted(p["weeks"])
        if not rate or len(weeks) < floor:
            continue
        n = len(weeks)
        tgt = sum(m.get("targets", 0.0) for m in p["weeks"].values()) / n
        car = sum(m.get("carries", 0.0) for m in p["weeks"].values()) / n
        if tgt + car < 5:                 # bench noise — not a decision anyone faces
            continue
        actual = sum(m.get("fp_ppr", 0.0) for m in p["weeks"].values()) / n
        # Real xFP when play-by-play was ingested: each opportunity valued
        # by WHERE it happened, not just that it happened. Falls back to
        # the flat volume fit otherwise.
        xfp_vals = [m["xfp"] for m in pbp.get(_short_key(player, p["team"]),
                                              {}).values() if "xfp" in m]
        if len(xfp_vals) >= floor:
            expected = sum(xfp_vals) / len(xfp_vals)
            basis = "xfp"
        else:
            expected = rate[0] * tgt + rate[1] * car
            basis = "volume"
        gap = actual - expected
        if abs(gap) <= SUSTAINABLE_PPG:
            continue
        rows.append({"player": player, "team": p["team"],
                     "position": p["position"],
                     "actual_ppg": round(actual, 1),
                     "expected_ppg": round(expected, 1),
                     "gap": round(gap, 1), "basis": basis,
                     "targets_pg": round(tgt, 1), "carries_pg": round(car, 1)})
    rows.sort(key=lambda r: r["gap"])
    return {"buy_low": rows[:limit],
            "sell_high": list(reversed(rows[-limit:])),
            "band": SUSTAINABLE_PPG}


def team_proe(conn) -> dict[str, float]:
    """Season-average pass rate over expectation per team, from the latest
    ingested play-by-play season. Intent, not circumstance — the stable
    half of predicting how a team will actually call the game."""
    row = conn.execute("SELECT MAX(season) FROM team_weeks "
                       "WHERE sport='nfl'").fetchone()
    if not row or row[0] is None:
        return {}
    sums: dict[str, list] = {}
    for r in conn.execute(
            "SELECT team, proe FROM team_weeks WHERE sport='nfl' AND season=? "
            "AND proe IS NOT NULL", (int(row[0]),)):
        s = sums.setdefault(r["team"], [0.0, 0])
        s[0] += float(r["proe"])
        s[1] += 1
    return {t: round(v / n, 4) for t, (v, n) in sums.items() if n >= 4}


def game_scripts(conn) -> list[dict]:
    """Implied team totals + archetype for every NFL game carrying a real
    spread and total, newest season/week first. Confidence scales with the
    spread — a 7+ favorite is a genuine script prediction, a 2-point spread
    is a coin flip and says so."""
    from .teamprofiles import season_profiles
    from .teamcontext import league_means
    out = []
    proe = team_proe(conn)
    profs = season_profiles(conn)
    # THE ZERO POINT, shipped with the numbers it makes readable.
    # `def_epa` is the EPA a defence ALLOWS — the same offensive value
    # bucketed under the defending team (engine/sources/nflpbp.py) — so
    # positive is a leaky defence, not a good one, and offence and defence
    # sit on one scale with one mean. Crossing them is therefore
    # (off - mean) + (opp_def - mean), and without the mean that sum is
    # not a number anybody can read. None when the season has no profiles
    # yet, and the page draws nothing rather than assuming 0.0.
    epa_mean = league_means(profs).get("off_epa")
    for g in conn.execute(
            "SELECT season, period, home, away, spread, total FROM games "
            "WHERE sport='nfl' AND total IS NOT NULL AND spread IS NOT NULL "
            "AND home_score IS NULL "
            "ORDER BY season DESC, period ASC LIMIT 32"):
        total, spread = float(g["total"]), float(g["spread"])
        from .gamescript import describe
        d = describe(spread, total, g["home"], g["away"])
        if d is None:
            continue
        home_imp, away_imp = d["home_implied"], d["away_implied"]
        conf, name, desc = d["confidence"], d["archetype"], d["read"]
        # EACH SIDELINE'S OWN READ, from `gamescript.for_team` rather than
        # a second copy of the same if-tree on the page. The card shows
        # the game's archetype; the detail under it has to say what that
        # archetype means for THIS club, and those two sentences drifting
        # apart is exactly the failure `engine/gamescript.py` was pulled
        # out to prevent (one game script, said one way, 2026-09-02).
        from .gamescript import for_team
        _h = for_team(spread, total, g["home"], g["away"], g["home"]) or {}
        _a = for_team(spread, total, g["home"], g["away"], g["away"]) or {}
        out.append({
            "season": g["season"], "week": g["period"],
            "home": g["home"], "away": g["away"],
            "total": total, "spread": spread,
            "home_implied": home_imp,
            "away_implied": away_imp,
            "home_proe": proe.get(g["home"]),
            "away_proe": proe.get(g["away"]),
            # Measured efficiency + pace from pbp (None until ingested).
            "home_epa": (profs.get(g["home"]) or {}).get("off_epa"),
            "away_epa": (profs.get(g["away"]) or {}).get("off_epa"),
            "home_def_epa": (profs.get(g["home"]) or {}).get("def_epa"),
            "away_def_epa": (profs.get(g["away"]) or {}).get("def_epa"),
            "home_pace": (profs.get(g["home"]) or {}).get("pace"),
            "away_pace": (profs.get(g["away"]) or {}).get("pace"),
            "favorite": g["home"] if spread < 0 else g["away"],
            "confidence": conf, "archetype": name, "read": desc,
            "home_role": _h.get("role"), "away_role": _a.get("role"),
            "home_lean": _h.get("lean"), "away_lean": _a.get("lean"),
            "epa_mean": round(epa_mean, 4) if epa_mean is not None else None,
        })
    return out


def upcoming_schedule(sched: list[dict], season: int) -> list[dict]:
    """Every unplayed game with its calendar date, for the day-by-day
    board. Pure over the schedule rows so tests can feed fixtures.

    August belongs to two seasons at once: the stats season is last
    year's while the schedule file already carries next year's slate —
    the same straddle _schedule() in ffprofile resolves, resolved the
    same way: the first season that still has unplayed games wins."""
    for cand in (season, season + 1):
        rows = [r for r in sched if r.get("season") == str(cand)
                and not (r.get("home_score") or "").strip()
                and (r.get("gameday") or "").strip()]
        if rows:
            return sorted(({"week": int(r.get("week") or 0),
                            "date": r.get("gameday", ""),
                            "time": r.get("gametime", ""),
                            "home": r.get("home_team", ""),
                            "away": r.get("away_team", "")}
                           for r in rows),
                          key=lambda g: (g["date"], g["time"]))
    return []
