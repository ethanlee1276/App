"""College player props — a slate of yardage props off the ingested logs.

Ethan, twice on 2026-09-02: "make sure everything I'm telling you to do
for NFL is also being implemented for college football because I'm still
not seeing any props for college football."

WHAT WAS MISSING WAS NOT A MODEL. `engine.pipeline.price_props` prices a
football prop from a player's own game log; `projection.build_projection`
takes ``sport`` only to key its self-tuning stores; `betting.evaluate_prop`
already reads "cfb" as football for weather and fatigue. What college
never had was a SLATE — an object with `games` and `props` on it — because
its board was built from game rows and a touchdown quote, and nothing ever
turned four seasons of ingested player production into props.

This is that turn, and it is deliberately thin: it reads the logs, places
each player on a side, hangs a proxy line a touch under his recent form
the way `engine.sources.nflverse` does, and hands the slate on. Every
judgement about whether the resulting number is worth betting is made
downstream, by the same code that judges the NFL's.

HOW WELL THESE PROJECTIONS RANK, measured 2026-09-04, the first time it
could be asked. `engine.formcheck` had `sport='nfl'` hardcoded in its
SQL and keyed the week with `int(period)`, which discards a date — so
college could not be scored here at all until that was fixed. Walked
forward over 2023-25, mean within-week Spearman for the shipped blend:

    market          nfl      cfb
    rush_yds      0.6512   0.4714
    rec_yds       0.5483   0.4555
    receptions    0.5613   0.4491
    pass_yds      0.3040   0.3959

College ranks its own skill markets materially worse than the NFL ranks
its own — eighteen points of correlation on rushing — and BETTER on
passing yards, which is the market the NFL is weakest at. Both halves
are plausible for the same reason: college has enormous spread in
quarterback quality, which makes passers easy to order, and a quarter of
its skill players change schools over the summer, which makes usage hard
to carry.

THREE CAVEATS, AND THEY MATTER MORE THAN THE TABLE.

Each sport is scored on ITS OWN comparable rows — `compared_on` was
8,503 of 9,424 for college rushing against 4,418 of 13,565 for the NFL,
because the candidates that need opportunity data cover the two feeds
differently. So this is each sport's rankability on the rows it can be
asked about, not a controlled head-to-head.

RANKING IS NOT BEATING A LINE, and this codebase already has the
counter-example. `nfl:rush_yds` ranks 0.65 here and still measured AUC
0.47 against a real book, saturated its isotonic curve, and is SHUT
(engine/calibrate.one_sided, engine/yardagefit). A good ordering with no
ability to price the over is exactly the state that module documents. So
a weaker college ranking is a warning about the projection, not a
verdict on the bet.

AND NOTHING SHUTS THESE MARKETS TODAY. There is no fitted calibration
for cfb rush_yds, rec_yds, receptions or pass_yds, so `is_reliable`
answers True by default and the edge board prices all four — while the
NFL's two worst are refused wholesale. That asymmetry is not a decision
anyone made; it is the absence of a measurement.

WHAT WOULD SETTLE IT is the same thing that settled the NFL's: college
closing lines against the model, the walk that #68 and #72 ran. Until
then this is a lead, and it is written here rather than acted on.

THE COLLEGE-SHAPED PART IS WHO IS ON WHICH TEAM. A quarter of the players
a book quotes in college football changed schools over the summer
(`engine.cfb.tds.teams_by_name` measured 19.9% and 25.2% across the last
two transfer cycles), so "look him up under one of tonight's two teams"
drops a quarter of the board. The SIDE he plays for and the TEAM his
production is filed under are two different things, and `tds.resolve_side`
already knows the difference — this reuses it rather than growing a second
answer that can disagree with the touchdown board's.
"""

from __future__ import annotations

import time

from ..data_loader import Slate
from ..models import (
    DefenseProfile, Game, GameLog, LiveStatus, Prop, SportsbookLine, Team,
    Weather, PASS_YDS, RUSH_YDS, REC_YDS, RECEPTIONS, PASS_ATT, PASS_CMP, RUSH_ATT, PASS_INT,
)

#: The markets a book hangs on a college skill player, and the ones
#: `engine.rankfit.MARKETS["cfb"]` measures. Kept in one order so a board
#: and its measurement can be read side by side. The four yardage and
#: catch markets since 2026-09-04; THE VOLUME MARKETS since 2026-10-05
#: (Ethan: "QB Pass Attempts, QB Completions" for college too) — a
#: quarterback's attempts and completions and a back's carries, the
#: three the NFL board added on 2026-09-27. Same rule as then: a market
#: here is built and priced, and it reaches Most Likely only once this
#: box's own walk (`engine.rankfit`) has measured it above the floor.
#: AND INTERCEPTIONS THROWN, the same day (engine/passint): a passer's
#: rate per attempt × the attempts this slate projects × the defence's
#: takeaway rate at the strength measured on college's own play files
#: (defensevs.TRANSFER_CFB). Priced Poisson at the book's half-number.
MARKETS = (PASS_YDS, RUSH_YDS, REC_YDS, RECEPTIONS, PASS_ATT, PASS_CMP, RUSH_ATT, PASS_INT)

#: The market's own column in ``player_game_logs``. Identical strings
#: today — `engine.sources.cfbstats` writes the engine's own market names
#: — and written down anyway, because the day they diverge the failure is
#: a silently empty board.
_COLUMN = {PASS_YDS: "pass_yds", RUSH_YDS: "rush_yds",
           REC_YDS: "rec_yds", RECEPTIONS: "receptions",
           PASS_ATT: "pass_att", PASS_CMP: "pass_cmp", RUSH_ATT: "rush_att",
           PASS_INT: "pass_int"}

#: Position by market, matching `engine.sources.nflverse.build_slate`. A
#: roster position beats this wherever the mirror's roster file supplied
#: one (`tds.role_of`); this is the fallback that keeps the projection's
#: role logic sensible for a player with no label.
_POSITION = {PASS_YDS: "QB", RUSH_YDS: "RB", REC_YDS: "WR", RECEPTIONS: "TE",
             PASS_ATT: "QB", PASS_CMP: "QB", RUSH_ATT: "RB", PASS_INT: "QB"}

#: Games of his own before a player can be projected. The same floor the
#: walk-forward measurement uses (`engine.logwalk.settled_props_from_logs`
#: min_history), so a player the board prices is a player the AUC covered.
MIN_LOGS = 4

#: How many past games ride on a prop. `compute_form` reads last1/3/5/10
#: and the season mean, so beyond twenty the tail only slows the payload.
LOG_LIMIT = 20

#: A market a player barely touches is not a market. Below this per-game
#: mean the proxy line lands at the 0.5 floor for everyone and the board
#: fills with third-string receivers at "over 0.5 yards".
_MIN_MEAN = {PASS_YDS: 40.0, RUSH_YDS: 12.0, REC_YDS: 12.0, RECEPTIONS: 1.5,
             # The NFL harness's role floors (marketfit.ROLE_FLOOR): a
             # book hangs attempts on a starter, carries on a back who
             # gets them.
             PASS_ATT: 15.0, PASS_CMP: 8.0, RUSH_ATT: 8.0,
             # A count: a clean passer's mean is 0 and he is still the
             # market. The floor he must clear is the ATTEMPTS one, on
             # the paired attempts log (see build_props).
             PASS_INT: 0.0}


def _round_half(x: float) -> float:
    return round(x * 2) / 2.0


def pair_by_period(rows: list, att_rows: list) -> tuple[list, list]:
    """His interception rows beside his attempts rows for the SAME games
    (matched on the game's date), both newest first — ``(kept, attempts)``.
    A game with one and not the other is dropped from both, so the rate
    engine/passint builds is picks over the throws they came from."""
    att = {p: r for r in att_rows for p in (r[0],)}
    kept, paired = [], []
    for r in rows:
        a = att.get(r[0])
        if a is None:
            continue
        kept.append(r)
        paired.append(a)
    return kept, paired


def league_int_rate(filed: dict) -> float | None:
    """The league's picks per attempt over every quarterback game in the
    filed logs (engine/passint.league_rate: games of 15+ attempts)."""
    from ..passint import league_rate
    att, picked = [], []
    for team_slots in (filed or {}).values():
        for slot in team_slots.values():
            ints, atts = pair_by_period(slot.get(_COLUMN[PASS_INT]) or [],
                                        slot.get(_COLUMN[PASS_ATT]) or [])
            att.extend(a[3] for a in atts)
            picked.extend(i[3] for i in ints)
    return league_rate(att, picked)


def _proxy_line(values: list[float]) -> float:
    """A touch under recent form, the way a book hangs one.

    The same rule `nflverse.build_slate` uses, and it exists to be
    REPLACED: `oddsapi` overwrites it with a real number wherever a book
    has one, and `betting.evaluate_prop` refuses to call a proxy-priced
    row a market at all (`has_market`). A prop that never gets a real
    line is analysed and shown, never staked and never journaled.
    """
    base = sum(values) / len(values)
    return max(0.5, _round_half(base) - 0.5)


def weather_of_dict(w: dict, checked: bool) -> Weather:
    """A stamped forecast dict as the engine's Weather, or an honest blank.

    The chance of rain comes through since 2026-09-23 (engine/weather.py
    applies rain at the forecast's own chance); it was dropped here, so a
    college prop never saw it.
    """
    w = w or {}
    if w.get("dome"):
        return Weather(dome=True, measured=True)
    if not checked:
        return Weather()
    temp = float(w.get("temp_f", 65.0))
    precip = float(w.get("precip_chance") or 0.0)
    likely = precip >= 0.6
    return Weather(
        dome=False,
        temp_f=temp,
        wind_mph=float(w.get("wind_mph", 5.0)),
        wind_dir=str(w.get("wind_dir") or ""),
        precip_chance=precip,
        rain=likely and temp > 32.0,
        snow=likely and temp <= 32.0,
        measured=True,
        forecast=True,
    )


def _weather_of(game: dict) -> Weather:
    """The kickoff forecast `engine.cfb.wx` stamped, or an honest blank.

    ``measured`` is the field that stops a default posing as a fact — the
    same contract the NFL side carries. A game whose venue never resolved
    keeps ``weather_checked`` False and arrives here as an unmeasured
    mild day, which every consumer checks before showing or journaling.
    """
    return weather_of_dict(game.get("weather") or {}, bool(game.get("weather_checked")))


def _game_objects(games: list[dict], ratings: dict | None = None) -> tuple[dict, list]:
    """``({abbr: Team}, [Game])`` for tonight's college slate.

    Defence WAS league average on purpose: `DefenseProfile`'s vs_* fields
    are nflverse-shaped and nothing measured stood behind a college one.
    Since 2026-09-23 it carries ``ratings`` — what each defence gives up
    per game to each position, from our own college logs
    (engine/cfb/defense.py) — at the strengths measured for college
    (defensevs.TRANSFER_CFB, `python3 cfbdefensefit.py`). A school with no
    rating (week one, an FCS opponent) keeps the neutral profile.
    """
    teams: dict[str, Team] = {}
    out: list[Game] = []
    for g in games or []:
        home, away = str(g.get("home") or ""), str(g.get("away") or "")
        if not home or not away:
            continue
        for abbr, name in ((home, g.get("home_name") or home),
                           (away, g.get("away_name") or away)):
            teams.setdefault(abbr, Team(abbr=abbr, name=str(name),
                                        defense=DefenseProfile(team=abbr, label=str(name),
                                                               ratings=(ratings or {}).get(abbr) or {})))
        live = g.get("live") or {}
        game = Game(
            home=home, away=away, weather=_weather_of(g),
            date=str(g.get("date") or "")[:10],
            kickoff=str(g.get("kickoff") or ""),
            spread=float(g.get("spread") or 0.0),
            total=float(g.get("total") or 44.0),
            roof="dome" if (g.get("weather") or {}).get("dome") else "outdoors",
            live=(LiveStatus(state=str(live.get("state") or "scheduled"),
                             home_score=live.get("home_score"),
                             away_score=live.get("away_score"),
                             period=str(live.get("period") or ""),
                             clock=str(live.get("clock") or ""))
                  if live else None),
            neutral_site=bool(g.get("neutral_site")),
        )
        # The book's own spelling, so `oddsapi.apply_odds_to_slate` can
        # join an event to this game without a 134-school table — the
        # rescue it grew for the WNBA and the reason SPORT_CONFIG["cfb"]
        # keeps an empty `teams` map on purpose.
        game.home_name = str(g.get("home_name") or "")
        game.away_name = str(g.get("away_name") or "")
        game.props_age_s = g.get("props_age_s")              # `oddsapi.player_price_stamp`
        out.append(game)
    return teams, out


def stored_headshots(conn) -> dict:
    """``{normalised name: url}`` from `player_assets`, for college.

    Ingest writes a row per player it sees in a box score, carrying the
    ESPN athlete id and a portrait built from it — 5,766 of them in this
    checkout, every one with a face. Nothing on the prop path had ever
    read them.

    Keyed on the NORMALISED name because that is what every join in this
    module uses; the table stores the raw one. An empty or missing table
    is an empty map, never an error — the card falls back to the drawn
    helmet, which is what it did before any of this.
    """
    from ..sources.oddsapi import normalize_name
    out: dict = {}
    try:
        rows = conn.execute(
            "SELECT player, headshot FROM player_assets "
            "WHERE sport='cfb' AND COALESCE(headshot,'') != ''")
    except Exception:                                         # noqa: BLE001
        return out
    for r in rows:
        name, url = r[0], r[1]
        if name and url:
            out.setdefault(normalize_name(str(name)), str(url))
    return out


def _log_rows(conn, seasons: list[int]) -> dict:
    """``{team: {norm: {"player", "position", market: [rows newest first]}}}``.

    ONE QUERY FOR THE WHOLE BOARD, and it reads every school rather than
    tonight's two dozen — because a transfer's production is filed under
    the school he left, which is not on tonight's slate by definition.
    That is the same full-season scan `tds.usage_table` already does, for
    the same reason.

    Ordered season-then-date DESCENDING because `compute_form` reads the
    list POSITIONALLY: a carried game from last November is OLDER than
    this September's opener, the trap `engine.carry` documents on the NFL
    side. `prior` is set from the season so nothing downstream has to
    infer it — `engine.reset.apply_to_slate` excludes carried games from
    a post-reset window and needs the flag to be true.

    NOT `tds.usage_table`, which is where the first cut of this read its
    candidates from and why every pure pocket passer was missing: that
    table selects carries/receptions/rushing/receiving and the red-zone
    columns, and NOT `pass_yds`. A quarterback who never ran the ball was
    in no team's usage map and could therefore never be placed on a side,
    so the one market with a single obvious player per team was the one
    market with no players at all.
    """
    if not seasons:
        return {}
    # KEPT UNTIL ITS ROWS CHANGE (engine/logcache, 2026-11-09): 6.4 seconds of
    # the college build's slate at 08:35 on 9 November, every build, from two
    # seasons of logs that change when a night's box scores land.
    from .. import gamelog, logcache
    from ..sources import oddsapi
    return logcache.memo(conn, "cfb_log_rows", "cfb", seasons,
                         lambda: _read_log_rows(conn, seasons),
                         code=(__file__, oddsapi.__file__, gamelog.__file__))


def _read_log_rows(conn, seasons: list[int]) -> dict:
    """`_log_rows`, read from the table.

    EACH GAME ONCE (2026-11-25). A college game can be stored more than once
    (the play file's rows, ESPN's box score's, a copy a day off, a copy under
    another code for the opponent: "BUF" and "BUFF"), and every copy rode
    here as a game: on the live board 112 of 186 college market logs held a
    game twice, so a player's last five could be four games with one of them
    counted twice. A player's rows at one school are merged as the player
    page's game log merges them (engine/gamelog.games_once), and the form,
    the mean and the proxy line read each game once."""
    from ..gamelog import once
    from ..sources.oddsapi import normalize_name
    q = ("SELECT season, period, game_id, player, team, opponent, position, home, "
         "market, value FROM player_game_logs WHERE sport='cfb' "
         "AND market IN (%s) AND season IN (%s) "
         "ORDER BY season DESC, period DESC"
         % (",".join("?" * len(_COLUMN)), ",".join("?" * len(seasons))))
    args = [*(_COLUMN[m] for m in MARKETS), *(int(s) for s in seasons)]
    out: dict = {}
    raw: dict = {}
    newest = max(int(s) for s in seasons)
    names: dict = {}
    for season, period, gid, player, team, opp, position, home, market, value in conn.execute(q, args):
        norm = names.get(player)
        if norm is None:
            norm = names[player] = normalize_name(player)
        slot = out.setdefault(team, {}).get(norm)
        if slot is None:
            slot = out[team][norm] = {"player": player, "position": ""}
        if not slot["position"] and position:
            slot["position"] = position.strip().upper()
        games = raw.get((team, norm))
        if games is None:
            games = raw[(team, norm)] = {}
        key = (str(period), str(gid))
        g = games.get(key)
        if g is None:
            g = games[key] = {"season": season, "period": key[0], "game_id": key[1], "team": team,
                              "opponent": opp, "home": home, "stats": {}}
        if value is not None:
            g["stats"][market] = float(value)
    for (team, norm), games in raw.items():
        slot = out[team][norm]
        for g in once("cfb", games.values()):
            prior = int(g["season"]) != newest
            for market, value in g["stats"].items():
                slot.setdefault(market, []).append(
                    (str(g["period"] or ""), str(g["opponent"] or ""),
                     bool(g["home"]), float(value), prior))
    return out


def _this_season(slot: dict) -> bool:
    """Has this player a game of the season being played in his filed rows?
    (`_read_log_rows` marks every older season's row ``prior``.)"""
    return any(not row[4] for key, rows in (slot or {}).items()
               if key not in ("player", "position") for row in rows or ())


def _candidates(games: list[dict], filed: dict, current: dict,
                census: dict | None = None) -> list[tuple]:
    """``[(side, opponent, filed_team, norm)]`` — who is playable tonight.

    Enumerated from the LOGS rather than from a quote list, which is the
    difference between this and the touchdown board: there is no menu of
    priced players to walk, so the candidates are everyone with college
    production who can be placed on one of tonight's sides.

    THE SIDE AND THE FILING TEAM ARE TWO DIFFERENT ANSWERS and conflating
    them is the transfer bug `tds.resolve_side` exists to fix — the side
    decides who he plays against tonight, the filing team decides where
    his production is stored. Reused rather than re-derived so the two
    college boards can never disagree about which school a player is at.

    LAST SEASON'S MEN WHO ARE GONE ARE NOT CANDIDATES (2026-11-14). The
    logs are two seasons, so every school's graduates and transfers-out
    were placed on its side all season long, priced off last year's games
    on a proxy line, and read in its game report. Once a side has played
    this season, a man filed there with no game this season, in no
    school's logs this season (`current`) and on no published roster, is
    not placed; ``census["gone"]`` counts them. Before a side's first game
    every man filed there is still a candidate, as before: last season is
    all it has. (A transfer-out is `resolve_side`'s: placed at his new
    school, never at the old one.)
    """
    from .tds import resolve_side

    seen: set = set()
    out: list[tuple] = []
    played: dict = {}
    for g in games or []:
        home, away = str(g.get("home") or ""), str(g.get("away") or "")
        if not home or not away:
            continue
        pool = set(filed.get(home) or {}) | set(filed.get(away) or {})
        # …plus the transfers: filed elsewhere, playing here.
        pool |= {n for n, teams in (current or {}).items()
                 if teams & {home, away}}
        for norm in sorted(pool):
            side, filed_team = resolve_side(norm, home, away, filed, current)
            if not side or not filed_team:
                continue
            if (side, norm) in seen:
                continue                     # a name cannot play twice
            if side == filed_team and norm not in (current or {}):
                if side not in played:
                    played[side] = any(_this_season(sl) for sl in (filed.get(side) or {}).values())
                if played[side] and not _this_season((filed.get(side) or {}).get(norm)):
                    if census is not None:
                        census["gone"] = census.get("gone", 0) + 1
                    continue
            seen.add((side, norm))
            out.append((side, away if side == home else home,
                        filed_team, norm))
    return out


def build_props(conn, games: list[dict], season: int,
                census: dict | None = None,
                current: dict | None = None,
                ratings: dict | None = None) -> list[Prop]:
    """Every college prop tonight's logs can support.

    ``census`` is filled in place with why players were dropped — the
    same discipline `tds.build_cfb_td_longshots` follows, and for the
    same reason: an empty college board has several possible causes and
    a count that only ever reached stdout is a count nobody has on the
    morning it matters.

    ``current`` overrides the transfer bridge (``{norm: {teams}}``). The
    default builds it from this season's logs plus the published
    rosters, which is a network read — injected here so the suite can
    exercise the join offline.

    ``ratings`` is tonight's defence table (engine/cfb/defense.ratings):
    a prop carries the defences his games this season faced, read on
    it, for the matchup to divide out (step ALD).
    """
    from .tds import merged_usage, role_of, rosters_for, teams_by_name

    census = census if census is not None else {}
    census.setdefault("candidates", 0)
    census.setdefault("transfers", 0)
    census.setdefault("no_logs", 0)
    census.setdefault("thin_history", 0)
    census.setdefault("below_volume", 0)
    census.setdefault("gone", 0)
    census.setdefault("props", 0)

    # ITS PARTS ON THE STAGE CLOCK (engine/stageclock.lap), silent outside a
    # build: the college build's pricing stage ran 40 seconds at 07:51 on 9
    # November, and this slate is the first of its steps.
    from .. import stageclock as _clock
    _t = time.monotonic()
    usage_season, usage, _why = merged_usage(conn, int(season))
    _t = _clock.lap("college slate", "usage", _t)
    census["usage_season"] = usage_season
    # Two seasons: the one being played, and the one behind it for the
    # carry. Any further back is a different roster and a different
    # coordinator. `usage_season` rides along because in August the
    # current season has no logs at all and the usage table has already
    # fallen back — the logs must fall back with it or a September board
    # prices nobody.
    seasons = sorted({usage_season, usage_season - 1, int(season),
                      int(season) - 1} - {0, -1})
    filed = _log_rows(conn, seasons)
    _t = _clock.lap("college slate", "log rows", _t)
    if not filed:
        return []
    # THE SLATE'S TEAMS, in the identifiers `fetch_team_roster` already
    # takes. Built once and used twice: for the transfer lookup below and
    # for the faces. Reconstructing this list anywhere else would be a
    # second opinion about which teams are playing.
    slate = [t for g in (games or [])
             for t in (g.get("home"), g.get("away")) if t]
    if current is None:
        current = teams_by_name(conn, int(season))
        for norm, team in rosters_for(slate, int(season)).items():
            current.setdefault(norm, set()).add(team)
    _t = _clock.lap("college slate", "rosters", _t)
    # THE FACES, from the two sources college actually has, in the order
    # that reaches the most players for the least work.
    #
    # Ethan, 2026-09-04: "can we make sure we get the head shots for
    # college football for the players."
    #
    # `player_assets` FIRST, and it is the one I missed. Ingest has been
    # writing college faces there from every box score it stores
    # (sources/cfbdata, `arows`) — 5,766 players in this checkout, all of
    # them carrying a portrait — while the first cut of this read the
    # ESPN roster instead. That gave college two independent sources for
    # one fact, which is the exact "two readers of one feed" this module
    # warns about a few lines up. It is a local SELECT: no network, no
    # cache, and it covers every player ever ingested rather than only
    # the twenty-odd teams on tonight's card.
    #
    # THE ROSTER SECOND, because it is not redundant. `player_assets` can
    # only know a player who has appeared in a stored box score, so a
    # true freshman in week one is in it nowhere — which is the same gap
    # `rosters_for` exists to fill, one field over. The roster fills only
    # what the table did not already answer.
    #
    # Neither is a superset and the order is not arbitrary: the stored
    # URL is built from a stable ESPN athlete id, so it does not go stale
    # the way a cached document would, and preferring it means a normal
    # build asks the network for nothing at all.
    headshots: dict = {}
    try:
        headshots = stored_headshots(conn)
    except Exception:                                         # noqa: BLE001
        headshots = {}
    try:
        from ..sources.cfbdata import fetch_headshots
        for norm, url in fetch_headshots(slate).items():
            headshots.setdefault(norm, url)
    except Exception:                                         # noqa: BLE001
        pass
    _t = _clock.lap("college slate", "faces", _t)

    cands = _candidates(games, filed, current, census)
    census["candidates"] = len(cands)
    league_int = league_int_rate(filed)
    census["transfers"] = sum(1 for side, _o, ft, _n in cands if ft != side)
    if not cands:
        return []

    props: list[Prop] = []
    for side, opponent, filed_team, norm in cands:
        slot = (filed.get(filed_team) or {}).get(norm)
        if not slot:
            census["no_logs"] += 1
            continue
        # The ROLE comes from the touchdown board's usage table, which
        # carries the roster label and the carries/catches mix — one
        # answer about what a player is, shared by both college boards.
        u = (usage.get(filed_team) or {}).get(norm) or {}
        role = role_of({"carries": u.get("carries", 0.0),
                        "receptions": u.get("receptions", 0.0),
                        "position": slot.get("position") or u.get("position", "")})
        for market in MARKETS:
            rows = (slot.get(_COLUMN[market]) or [])[:LOG_LIMIT]
            aux: dict = {}
            if market == PASS_INT:
                # The pick count rides on the attempts it came from: the
                # same games, paired by date, and the ATTEMPTS floor is
                # the one a passer must clear (a count's own mean is 0
                # for the cleanest arm on the slate).
                rows, att_rows = pair_by_period(rows, (slot.get(_COLUMN[PASS_ATT]) or [])[:LOG_LIMIT * 2])
                if len(rows) < MIN_LOGS:
                    if rows:
                        census["thin_history"] += 1
                    continue
                att_vals = [v for _p, _o, _h, v, _pr in att_rows]
                if sum(att_vals) / len(att_vals) < _MIN_MEAN[PASS_ATT]:
                    census["below_volume"] += 1
                    continue
                aux = {"pass_att": [GameLog(week=len(att_rows) - i, opponent=o, value=v, home=h, prior=pr)
                                    for i, (_p, o, h, v, pr) in enumerate(att_rows)],
                       "league_int_rate": league_int}
            if len(rows) < MIN_LOGS:
                if rows:
                    census["thin_history"] += 1
                continue
            values = [v for _p, _o, _h, v, _pr in rows]
            if sum(values) / len(values) < _MIN_MEAN[market]:
                census["below_volume"] += 1
                continue
            # A passing prop is a quarterback's whatever the usage mix
            # says — `role_of` never guesses QB, deliberately, so the
            # market itself is the better evidence here.
            position = "QB" if market in (PASS_YDS, PASS_ATT, PASS_CMP, PASS_INT) else (role or _POSITION[market])
            # THE DEFENCES BEHIND HIS NUMBERS (engine/defensevs.schedule, step ALD): his games this season in the
            # window, rated on tonight's table, for the matchup to divide out. Last season's games read none.
            if ratings:
                from .. import defensevs as _DV
                _sched = _DV.schedule(position, market, [o for _p, o, _h, _v, pr in rows if not pr], ratings,
                                      sport="cfb")
                if _sched:
                    aux = {**aux, "schedule": _sched}
            props.append(Prop(
                player=slot["player"], team=side, opponent=opponent,
                position=position,
                market=market,
                logs=[GameLog(week=len(rows) - i, opponent=o, value=v,
                              home=h, prior=pr)
                      for i, (_p, o, h, v, pr) in enumerate(rows)],
                career_avg=sum(values) / len(values),
                vs_opponent_avg=None,
                # A pick thrown is hung at 0.5 by every book; the proxy says so.
                lines=[SportsbookLine(book="proxy",
                                      line=0.5 if market == PASS_INT else _proxy_line(values),
                                      over_odds=-110, under_odds=-110)],
                usage_role="starter",
                aux=aux,
                # THE FACE, where ESPN publishes one. Keyed on the same
                # normalised name the usage and roster lookups already
                # join on, so a player found by one is found by all
                # three. An empty string is the dataclass default and
                # `visuals.playerAvatar` draws the team helmet for it —
                # so a missing portrait is the finished design, not a
                # gap to fill with a placeholder image.
                headshot=(headshots or {}).get(norm, ""),
            ))
    census["props"] = len(props)
    # WHAT THE JOIN FOUND, not just that it ran. A feed that stopped
    # publishing portraits and a join that stopped matching names look
    # identical on the page — every card wearing its helmet — and want
    # opposite fixes. Two numbers separate them: how many faces the
    # rosters carried, and how many landed on a prop.
    census["headshots"] = sum(1 for p in props if p.headshot)
    census["headshot_pool"] = len(headshots)
    _clock.lap("college slate", "props", _t)
    return props


def build_slate(conn, games: list[dict], date: str, season: int,
                census: dict | None = None,
                current: dict | None = None) -> Slate:
    """Tonight's college slate, ready for `pipeline.price_props`."""
    from .. import stageclock as _clock
    _t = time.monotonic()
    ratings: dict = {}
    try:
        from .defense import ratings as _defense_ratings
        ratings = _defense_ratings(conn, int(season), before=str(date)[:10])
    except Exception as exc:                                  # noqa: BLE001
        # A matchup is a refinement; a board without one is still a board.
        if census is not None:
            census["defense_ratings_error"] = f"{type(exc).__name__}: {exc}"
    if census is not None:
        census["defenses_rated"] = len(ratings)
    _clock.lap("college slate", "defense ratings", _t)
    teams, game_objs = _game_objects(games, ratings)
    props = build_props(conn, games, season, census=census, current=current, ratings=ratings)
    # A prop whose game is not on the slate would raise out of
    # `Slate.game_for` mid-loop and take the whole board with it.
    pairs = {frozenset((g.home, g.away)) for g in game_objs}
    props = [p for p in props if frozenset((p.team, p.opponent)) in pairs]
    return Slate(date=str(date), teams=teams, games=game_objs, props=props)


def attach_lines(slate, lines: dict, sharp: dict | None = None,
                 alt: dict | None = None,
                 alt_sharp: dict | None = None,
                 record: bool = False) -> tuple[int, int]:
    """Replace each prop's proxy line with the book's. ``(matched, total)``.

    ``sharp`` is the sharp book's own pairs in the same shape, from the
    same pull (`cfb_build.attach_player_quotes`' out-parameter); a
    matched prop gets its pair on `Prop.sharp_lines`, and the shared
    evaluator prices the soft quote against it at the same line. Only
    beside a real line — a prop that kept its proxy has nothing to
    price against the pair.

    ``lines`` is `oddsapi.parse_event_lines`' own shape — keyed
    ``(normalised player, market)`` — so the join is the same one
    `apply_odds_to_slate` performs for every other league. It is done
    here rather than there because the college pull is CAPPED: the
    orchestrator prices every event it can match, which on a sixty-game
    Saturday is a bill the pacer would refuse, so `cfb_build` picks the
    games and this attaches what came back.

    A prop with no book line KEEPS ITS PROXY and is reported, never
    dropped — `evaluate_prop` reads the proxy book name and refuses to
    call the row a market, so the board can show the projection while
    staking nothing on it.
    """
    from ..sources.oddsapi import normalize_name
    matched = 0
    for prop in getattr(slate, "props", []):
        key = (normalize_name(prop.player), prop.market)
        got = lines.get(key)
        if got:
            prop.lines = list(got)
            matched += 1
            prop.sharp_lines = list((sharp or {}).get(key) or [])
        # The ladder rides whether or not a main line matched — see
        # `oddsapi.apply_odds_to_slate`, the NFL's copy of this join.
        prop.alt_lines = list((alt or {}).get(key) or [])
        prop.alt_sharp_lines = list((alt_sharp or {}).get(key) or [])
    # THE LINE SNAPSHOT every other league writes (audit 2026-09-30, P0-2):
    # college never recorded one, so a college bet's only close was the
    # paid harvest's — or none. ``record`` is the build saying this was a
    # PAID pull; a cached re-read is an old snapshot under a new time.
    # Each row carries its game's start, so an in-play re-price is never
    # read as the close.
    if record and matched:
        try:
            from ..linemoves import record_snapshots
            record_snapshots([p for p in getattr(slate, "props", [])
                              if getattr(p, "lines", None)], slate=slate)
        except Exception as exc:                          # noqa: BLE001
            print(f"  ⚠️  college line snapshot not written: {exc}")
    return matched, len(getattr(slate, "props", []))


__all__ = ["MARKETS", "MIN_LOGS", "LOG_LIMIT", "attach_lines",
           "build_props", "build_slate"]
