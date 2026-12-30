#!/usr/bin/env python3
"""Build a slate from real nflverse data and run the model over it.

    python3 nfl_build.py 2024 5              # season 2024, week 5
    python3 nfl_build.py 2024 5 --out web/data/recommendations.json
    python3 nfl_build.py 2024 5 --games-only # just show real games + weather

Schedules, weather, spreads and totals come live from nflverse. Per-player game
logs and defense profiles need weekly stats, which require GitHub release access
(or a local CSV at data/cache/player_stats_<season>.csv). See the README.
"""

from __future__ import annotations

import argparse
import json
import sys

from engine.sources.nflverse import build_games, build_slate, weather_from_row, load_schedules
from engine.sources.fetch import DataUnavailable
from engine.sources import oddsapi
from engine import bookvig
from engine.sources import injuries as injuries_feed
from engine.pipeline import run_slate
from engine.rules import RuleConfig


def show_games(season: int, week: int, scoreboard: bool = False) -> list:
    games = build_games(season, week)
    if not games:
        print(f"No games found for {season} week {week}.")
        return []
    # A KICKOFF THE SCHEDULE HAS WRONG (step ACF, 22 November 2026): with the live layer, ESPN's scoreboard's time
    # for a game the NFL moved (the Sunday's Steelers at Eagles, 4:25 PM on the schedule, kicked off at 1), before
    # anything is timed off it: the forecast's hour below, the inactives' window, the picks' post time.
    if scoreboard:
        try:
            from engine.sources.livescores import kickoffs_from_scoreboard
            for said in kickoffs_from_scoreboard(games):
                print(f"Kickoff by ESPN's scoreboard: {said}")
        except Exception as exc:                              # noqa: BLE001
            print(f"Kickoffs: the scoreboard not read — {type(exc).__name__}: {exc}")
    # THE FORECAST, BEFORE ANYTHING READS THE WEATHER. nflverse fills a
    # schedule row's temp and wind from the PLAYED game, so every outdoor
    # game on a forward board arrives blank and takes the engine's
    # mild-day prior — flagged as one since 2026-08-26, and pulled for
    # real here (engine/nflwx.py, the same Open-Meteo join college has
    # used since 2026-08-24). Every game this cannot answer keeps the
    # prior and keeps `measured=False`; nothing is invented, and the
    # whole pass costs the board nothing if the host is unreachable.
    try:
        from engine import nflwx
        n_wx = nflwx.attach(games)
        outdoor = sum(1 for g in games if not g.weather.dome)
        print(f"\nWeather: {n_wx} of {len(games)} game(s) stamped "
              f"({outdoor} outdoor)")
    except Exception as exc:                                  # noqa: BLE001
        print(f"\nWeather: skipped — {type(exc).__name__}: {exc}")
    print(f"\n{len(games)} games — {season} week {week}\n")
    for g in games:
        w = g.weather
        cond = ("dome" if w.dome else
                f"{w.temp_f:.0f}°F, wind {w.wind_mph:.0f}mph"
                if getattr(w, "measured", False) else "not pulled")
        fav = g.home if g.spread < 0 else g.away
        print(f"  {g.away:>3} @ {g.home:<3}  spread {g.spread:+.1f} (fav {fav})  "
              f"total {g.total:.1f}  · {cond}")
    return games


def price_games_only(games, season: int, week: int, config: RuleConfig,
                     cached_odds: bool = False) -> dict:
    """Price the GAME markets on a slate whose player layer does not exist yet.

    Ethan, 2026-08-19: "yes I want the 2nd -9th priced". The window he
    means is Sep 2 → ~Sep 9, between the day `_current_nfl_week()` first
    calls Week 1 current and the day nflverse publishes the season's first
    weekly player stats. The full build exits 2 in that window, so the
    fallback is the only thing writing the board — and it published a bare
    schedule.

    It does not have to. Only the PLAYER layer is missing. Totals, team
    totals and spreads price off team ratings against the schedule's own
    lines, and the ratings come from games already played and ingested
    (last season pooled in while this one is thin — see
    engine.teamrates.ratings_for_season). Moneylines are the one game
    market that needs a book price, so they appear only when a cached odds
    pull has one; without it the market is absent rather than guessed.

    Returns a report dict; the pricing lands on ``games`` in place.
    """
    # Two failure fields, not one. A ratings failure means nothing can be
    # priced; a cached-odds failure means only the moneyline is missing,
    # and the first version reported the second as the first — printing
    # "Game markets not priced" one line above "64 game bet(s)".
    rep = {"rated": 0, "seasons": [], "moneylines": 0, "bets": [],
           "error": None, "odds_error": None}
    try:
        from engine.db import connect
        from engine.teamrates import ratings_for_season, attach_ratings
        conn = connect()
        try:
            ratings, seasons_used = ratings_for_season(conn, "nfl", season)
        finally:
            conn.close()
        rep["rated"] = attach_ratings(games, ratings)
        rep["seasons"] = seasons_used
    except Exception as exc:                                   # noqa: BLE001
        rep["error"] = str(exc)
        return rep

    # Zero API spend: the LAST paid pull's prices, if one is on disk. This
    # is the only way a moneyline can be priced here, and it is also where
    # real spread/total prices come from instead of the -110 default.
    if cached_odds and rep["rated"]:
        try:
            from engine.data_loader import Slate
            shell = Slate(date=f"{season}-W{week:02d}", teams={},
                          games=games, props=[])
            res = oddsapi.apply_odds_to_slate(shell, only_active=False,
                                              cache_only=True)
            rep["moneylines"] = res.moneylines
        except Exception as exc:                               # noqa: BLE001
            rep["odds_error"] = str(exc)

    if rep["rated"]:
        from engine.pipeline import _game_bets
        rep["bets"] = _game_bets(games, config)
        # STAMP THE PROVENANCE ON THE ROW, not just on the page. Without a
        # cached pull these price at the standard −110 against the
        # schedule's own spread and total, and the ledger stores
        # r.get("book", "best") — so an unstamped row would enter the
        # record claiming a shopped book price it never had. CLV work can
        # exclude "schedule" rows; it cannot un-mix them later.
        #
        # It matters most in the case this path was NOT built for. Week 1
        # is safe by the calendar: nflverse publishes weekly stats only
        # after the games are played, so the full build never re-prices a
        # Week 1 slate before kickoff and there is no second row to
        # collide with. A TRANSIENT mid-season failure is different — the
        # fallback's row lands first, and INSERT OR IGNORE means the
        # later real-priced row is the one dropped. The stamp is what
        # makes that visible in the record rather than silent.
        if not rep["moneylines"]:
            for b in rep["bets"]:
                b.setdefault("book", "schedule")
    return rep

def _journal_game_bets(payload: dict) -> None:
    """Journal the fallback's recommended game bets, then settle and export.

    The same call the full build makes. `log_recommendations` walks
    `recommendations` (empty here — there are no props) and then
    `game_bets`, so one call covers it.

    Double-journalling was the objection to pricing here at all, and it is
    answered by the schema rather than by restraint: bets is UNIQUE on
    (sport, date, player, market, category) with INSERT OR IGNORE, and this
    payload's date is the same "<season>-W<week>" key build_slate() stamps.
    When the full build runs later in the week it re-offers these same
    rows and the database ignores them.
    """
    try:
        from engine import ledger
        from engine.db import connect as hist_connect
        payload = dict(payload, sport="nfl")
        lconn = ledger.connect()
        logged = ledger.log_recommendations(lconn, payload)
        settled = ledger.settle_and_export(lconn, hist_connect(), sport="nfl")
        if logged or settled:
            print(f"Journal: {logged} new game bet(s) logged, {settled} "
                  f"settled — see the Record tab.")
    except Exception as exc:                                   # noqa: BLE001
        print(f"⚠️  Bet journal skipped: {exc}")

#: PEAK MEMORY, PER STAGE, ON THE BOX THAT HAS TO RUN IT.
#:
#: Measured 2026-09-03 on the droplet with deploy/peakrss.py:
#:
#:     exit=0 elapsed=305s peak_rss_mb=1692
#:
#: On a machine with 1 GB. The build only finishes by swapping ~700 MB to
#: disk, which is why a cycle that used to take 270 seconds was still
#: running 32 minutes later, why the load average sat at 2.15 on one core,
#: why MLB was never reached, and — on 2026-09-02 — why the box OOMed into
#: a crash loop.
#:
#: `peakrss.py` gives ONE number for the whole run, which says a build is
#: too big and nothing about which part. `--memtrace` prints the high-water
#: mark after each stage, so the answer arrives as a paste instead of a
#: profiling session — the same thing `_STEP_S` already does for the
#: refresh loop's seconds. Off by default; it costs two file reads a stage
#: and nobody needs it on a healthy box.
_MEM: list = []
#: The clock beside it: (stage, seconds since the first mark). Kept apart
#: from `_MEM` so the memory report's three columns stay as they are.
_SECS: list = []


def _rss_mb() -> float:
    """This process's CURRENT resident size, in MB. 0.0 where unavailable."""
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    return int(line.split()[1]) / 1024.0
    except OSError:
        pass
    try:                       # macOS and anywhere without /proc
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return peak / (1024.0 * 1024.0) if sys.platform == "darwin" else peak / 1024.0
    except Exception:                                        # noqa: BLE001
        return 0.0


_PEAK = [0.0]


def _peak_mb() -> float:
    """The HIGH-WATER mark, which is what the OOM killer acts on. A stage
    that allocates a gigabyte and frees it reads as harmless in VmRSS and
    is exactly what kills a 1 GB box.

    THE MAXIMUM IS HELD HERE, not just read from the kernel. VmHWM is
    documented as a peak and is not reliably monotonic across reads inside
    a container — measured 2026-09-03 in this repo's own sandbox, 92,739 kB
    followed by 92,636 kB with nothing but a `del` in between. A hundred
    kilobytes is nothing; a peak that can fall is not a peak, and it is
    wrong in the dangerous direction for a number whose whole job is to
    say how close this build came to the ceiling.
    """
    now = 0.0
    try:
        with open("/proc/self/status", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmHWM:"):
                    now = int(line.split()[1]) / 1024.0
                    break
    except OSError:
        now = 0.0
    if not now:
        now = _rss_mb()
    _PEAK[0] = max(_PEAK[0], now)
    return _PEAK[0]


def _mem(stage: str, on: bool = True) -> None:
    """Record where memory stands after one stage. Never fatal."""
    # THE LIVE LINE, with or without --memtrace (engine/stageclock): the
    # loop kills a build at 600 seconds, before any report at the end can
    # print, so each stage says its seconds as it finishes.
    try:
        from engine import stageclock as _clock
        _clock.start() if stage == "start" else _clock.mark(stage)
    except Exception:                                        # noqa: BLE001
        pass
    if not on:
        return
    try:
        _MEM.append((stage, _rss_mb(), _peak_mb()))
    except Exception:                                        # noqa: BLE001
        pass
    try:
        import time as _time
        _SECS.append((stage, _time.monotonic()))
    except Exception:                                        # noqa: BLE001
        pass


# THE PARTS OF A STAGE (engine/stageclock.lap), for the stages whose one
# number could not say what inside them took the time: the prices (25 s at
# 09:33 on 8 November), the pipeline's stamps (12 s) and the tracker's
# hooks (15 s). Printed only in a build; never fatal.
def _now() -> float:
    import time as _time
    return _time.monotonic()


def _lap(stage: str, part: str, since: float) -> float:
    """Print ``part`` of ``stage``'s seconds since ``since``; returns now."""
    try:
        from engine import stageclock as _clock
        return _clock.lap(stage, part, since)
    except Exception:                                        # noqa: BLE001
        return _now()


def _mem_report() -> None:
    """What each stage cost, worst first, beside the running total."""
    if not _MEM:
        return
    print("\nMemory by stage (MB) — resident after, peak so far, what the "
          "stage LEFT resident, and what it PUSHED THE PEAK to")
    prev_rss = prev_peak = 0.0
    rows = []
    for stage, rss, peak in _MEM:
        rows.append((stage, rss, peak, rss - prev_rss, peak - prev_peak))
        prev_rss, prev_peak = rss, peak
    # RANKED BY THE PEAK IT PUSHED, NOT BY WHAT IT LEFT RESIDENT — and
    # the first version of this got that exactly backwards, on the very
    # metric its own docstring says is the wrong one.
    #
    # Its first real run, 2026-09-03:
    #
    #     build_slate      86     148      +60   <-- the biggest single jump
    #     odds             75    1324      -19
    #     pipeline         73    1602       -2
    #
    # It named build_slate, at 60 MB. `odds` had just allocated and freed
    # ELEVEN HUNDRED. Ranking on the resident delta rewards exactly the
    # stage that cleans up after itself and hides exactly the one that
    # spikes — which is the stage the OOM killer acts on, and the whole
    # reason the peak column exists.
    worst = max(rows, key=lambda r: r[4])
    for stage, rss, peak, delta, rise in rows:
        mark = "   <-- the biggest peak" if stage == worst[0] else ""
        print(f"  {stage:<28} {rss:8.0f} {peak:8.0f} {delta:+9.0f} "
              f"{rise:+9.0f}{mark}")
    print(f"\n  peak {rows[-1][2]:.0f} MB; the largest was {worst[0]}, "
          f"which pushed it up {worst[4]:.0f} MB")
    held = max(rows, key=lambda r: r[3])
    if held[0] != worst[0] and held[3] > 0:
        print(f"  ({held[0]} holds the most afterwards, +{held[3]:.0f} MB "
              f"resident — a smaller problem than a spike, but a lasting one)")
    _secs_report()


def _secs_report() -> None:
    """THE CLOCK, PER STAGE (2026-10-15). The loop gives a build 600
    seconds; on Ethan's BL paste the NFL build ran past them ten times in
    seven hours, and the memory table could not say where the time went.
    Seconds each stage took, the slowest marked."""
    if len(_SECS) < 2:
        return
    steps = [(stage, b - a) for (_s, a), (stage, b) in zip(_SECS, _SECS[1:])]
    slow = max(steps, key=lambda r: r[1])
    print("\nSeconds by stage")
    for stage, secs in steps:
        print(f"  {stage:<28} {secs:7.1f}s" + ("   <-- the slowest" if stage == slow[0] else ""))
    print(f"  total {_SECS[-1][1] - _SECS[0][1]:.0f}s; the loop allows 600")


def _with_board_cache(sport: str = "nfl") -> bool:
    """Is there a whole-slate lines payload on disk to read for free?

    The pacer decides whether to BUY one. This decides whether there is
    one to LOOK AT, which is a different question and costs nothing to
    answer — see the note at the call site.
    """
    try:
        from engine.sources.fetch import CACHE_DIR
        return any(CACHE_DIR.glob(f"odds_board_{sport}*.json"))
    except Exception:                                         # noqa: BLE001
        return False


def main() -> None:
    ap = argparse.ArgumentParser(description="Build an nflverse slate and run the model.")
    ap.add_argument("season", type=int)
    ap.add_argument("week", type=int)
    ap.add_argument("--games-only", action="store_true",
                    help="Only print real games + weather (no stats needed).")
    ap.add_argument("--injuries", action="store_true",
                    help="Attach real nflverse injury reports (holds + knock-on effects).")
    ap.add_argument("--live", action="store_true",
                    help="Overlay live scores/state from ESPN's scoreboard.")
    ap.add_argument("--depth", action="store_true",
                    help="Refine injury knock-on roles from nflverse depth charts.")
    ap.add_argument("--active-odds", action="store_true",
                    help="Only re-price live / soon-starting games (saves API quota).")
    ap.add_argument("--price-until", type=float, default=None, metavar="EPOCH",
                    help="A paid pull buys only the games starting before this "
                         "epoch (the end of tonight's slate) and reads the rest "
                         "from the cache — the launcher's tonight rule.")
    ap.add_argument("--odds", action="store_true",
                    help="Attach real sportsbook lines via The Odds API (needs ODDS_API_KEY).")
    ap.add_argument("--cached-odds", action="store_true",
                    help="Attach the LAST PAID pull's prices from cache — zero "
                         "API spend between budgeted pulls.")
    ap.add_argument("--memtrace", action="store_true",
                    help="print resident and peak memory after each stage. "
                         "The build peaks at 1,692 MB on a 1 GB droplet; "
                         "this says WHICH stage spends it.")
    ap.add_argument("--board-odds", action="store_true",
                    help="Refresh only the GAME markets (moneyline, spread, "
                         "total) for the whole slate in ONE request — three "
                         "credits, versus eight per game for the prop pull. "
                         "Layers over --cached-odds: props keep the last paid "
                         "prices, the game lines get current ones.")
    ap.add_argument("--books", default=None,
                    help="Comma-separated Odds API bookmaker keys (default: all supported).")
    ap.add_argument("--model", default=None,
                    help="Path to a trained model JSON (uses learned projections).")
    ap.add_argument("--min-confidence", type=float, default=6.0)
    ap.add_argument("--min-edge", type=float, default=0.02)
    ap.add_argument("--out", default=None, help="Write recommendations JSON here.")
    ap.add_argument("--carry", action="store_true",
                    help="top thin logs up from last season, so weeks 1-3 "
                         "have a board at all (see engine/carry.py)")
    args = ap.parse_args()
    _mem("start", args.memtrace)

    # THE PARTS OF THE FIRST STAGES (2026-11-09): build_slate 9 seconds,
    # injuries + resets 6 and the first touchdown board 8 at 10:12 on 9
    # November, none of them saying which read took the time.
    _st = _now()
    games = show_games(args.season, args.week, scoreboard=bool(args.live))
    _st = _lap("build_slate", "schedule", _st)
    if args.games_only and args.live:
        # The scoreboard overlay for THIS path too; the full build's runs
        # later, on the slate it builds for itself. `price_games_only`
        # goes through `_finish_bet`, whose "already started" rule reads
        # `g.live` first and the game's own clock second.
        import types as _types
        from engine.sources.livescores import attach_live
        attach_live(_types.SimpleNamespace(games=games))
    if args.games_only:
        # A SCHEDULE IS WORTH PUBLISHING, AND ITS GAME MARKETS ARE WORTH
        # PRICING.
        #
        # Found by the Phase 3 dress rehearsal, 2026-08-19: the full build
        # exits 2 when nflverse has no weekly player stats yet, which is
        # the normal state of the world until Week 1 has been PLAYED. The
        # launcher runs one build and keeps the old data when it fails, so
        # from Sep 2 (when _current_nfl_week() first calls Week 1 current)
        # until roughly Sep 9, every nightly NFL refresh would fail and
        # the board would carry nothing — through exactly the week the
        # season is arriving. The games and their lines are available that
        # whole time; only the PLAYER layer is missing.
        #
        # The first version of this fallback published the slate and
        # nothing else, on the reasoning that pricing here could
        # double-journal the same slate when the full build later
        # succeeded. That caution was worth raising and turned out to be
        # unnecessary: the ledger's bets table is UNIQUE on
        # (sport, date, player, market, category) and every insert is an
        # INSERT OR IGNORE, and the fallback's date is the same
        # "<season>-W<week>" key build_slate() stamps — so the second
        # write of a row is a no-op at the schema level, not a duplicate.
        #
        # Ethan, 2026-08-19, deciding it: "yes I want the 2nd -9th priced".
        # So the game markets price here, off team ratings against the
        # schedule's own lines. The player layer still does not, because
        # it does not exist yet, and the page says which is which.
        if args.out:
            import datetime as _dt
            from engine import gate
            from engine.pipeline import _game_to_dict
            config = RuleConfig(min_confidence=args.min_confidence,
                                min_edge=args.min_edge)
            rep = price_games_only(games, args.season, args.week, config,
                                   cached_odds=args.cached_odds)
            bets = rep["bets"]
            n_rec = sum(1 for b in bets if b.get("recommended"))
            if rep["error"]:
                print(f"\n⚠️  Game markets not priced — {rep['error']}")
            elif not rep["rated"]:
                print("\nGame markets not priced: no SCORED games for this "
                      "season or the one before it, so there are no team "
                      "ratings to price against.")
            else:
                span = "%d" % rep["seasons"][0] if len(rep["seasons"]) == 1 \
                    else "%d-%d" % (rep["seasons"][0], rep["seasons"][-1])
                print(f"\nGame markets: {len(bets)} priced off {rep['rated']} "
                      f"game(s) of ratings ({span}), {n_rec} recommended.")
                if rep["moneylines"]:
                    print(f"  Moneylines priced on {rep['moneylines']} game(s) "
                          f"from the last cached odds pull.")
                elif rep["odds_error"]:
                    print(f"  No moneylines — the cached odds pull is "
                          f"unreadable: {rep['odds_error']}")
                else:
                    print("  No moneylines — that market needs a book price "
                          "and no cached pull has one.")
            # THE CHART THE GAME BETS OPEN ONTO. Ethan, 2026-08-26:
            # "on nfl im not able to click on the game props and it show
            # me the bar graph and information and shit." He was reading
            # THIS payload — the fallback is what the site publishes
            # every day between the schedule appearing and Week 1 being
            # played — and it shipped without `team_recent`, so all
            # sixty-four game bets opened onto "No recent results for
            # this team yet". The full build has attached it since the
            # chart existed; the fallback was written as a stopgap and
            # never caught up. The data was already ingested and one
            # call away: the same call, with the same guard, so the two
            # paths cannot drift again.
            try:
                from engine.db import connect as _tl_connect
                from engine.teamlogs import recent_games as _recent_games
                _tlc = _tl_connect()
                _team_recent = _recent_games(
                    _tlc, "nfl",
                    {t for g in games for t in (g.home, g.away) if t},
                    before=f"{args.season}-W{args.week:02d}")
                _tlc.close()
            except Exception as exc:                          # noqa: BLE001
                print(f"  ⚠️  team logs skipped: {exc}")
                _team_recent = {}
            payload = {
                "date": f"{args.season}-W{args.week:02d}",
                "built_at": _dt.datetime.now().isoformat(timespec="seconds"),
                "generated_from": "schedule-only",
                "team_recent": _team_recent,
                "games": [_game_to_dict(g) for g in games],
                "recommendations": [], "long_shots": [],
                "longshot_watch": [],
                # SHAPES, NOT JUST EMPTINESS. These two are DICTS on every
                # other board — `market_scan` is {stale, arbs, middles, …}
                # and `parlays` is the screen's own report — and shipping
                # them as empty LISTS here was a lie about which. It cost a
                # real sentence on the live site: renderParlays guards on
                # `!z`, an empty list is truthy, and every reader of the
                # schedule-only NFL board was told "Screened undefined
                # candidate tickets built from undefined eligible legs on
                # tonight's board". `parlays` is dropped outright rather
                # than emptied, because the screen did not run — it needs
                # player props, which is the one layer this build does not
                # have — and the page has an honest empty state for that.
                "market_scan": {},
                "game_bets": bets,
                # Two notes, because two things can be true and the page
                # must not claim the wrong one. With ratings in hand the
                # game markets ARE priced and only the player layer is
                # missing; without them nothing is priced at all, and
                # saying otherwise on an empty board is exactly the kind
                # of small lie the render spec exists to stop.
                "note": (
                    "Game lines are priced — totals, team totals and "
                    "spreads, off team ratings. Player props are not: "
                    "nflverse publishes weekly player stats only after a "
                    "season's first games have been played, so no prop has "
                    "been built yet. They appear on their own once the "
                    "season starts."
                    if bets else
                    "Schedule, lines and weather only — nflverse has not "
                    "published weekly player stats for this season yet, and "
                    "there are no scored games to rate the teams from, so "
                    "nothing is priced. Props and picks appear once the "
                    "first games have been played."),
            }
            gate.publish(payload, args.out)
            print(f"\nWrote {args.out} — {len(games)} game(s), "
                  f"{len(bets)} game bet(s), no player props yet.")
            _journal_game_bets(payload)
        return

    carry_report: dict = {}
    # THE OFFENCE'S THROW DEPTH BY WEEK (engine/qbchange.team_depth, off the
    # units table): the QB-change card says where the ball goes under the
    # replacement against the usual starter. Empty before the columns fill.
    try:
        from engine import db as _tdb
        from engine.qbchange import team_depth as _team_depth
        carry_report["team_depth"] = _team_depth(_tdb.connect(), args.season)
    except Exception:                                         # noqa: BLE001
        carry_report["team_depth"] = {}
    _st = _lap("build_slate", "team depth", _st)
    _weekly_kept: dict = {}
    try:
        slate = build_slate(args.season, args.week, keep=_weekly_kept, carry=args.carry,
                            report=carry_report, qb_backups=True, games=games)
        _lap("build_slate", "slate", _st)
        _mem("build_slate", args.memtrace)
    except DataUnavailable as exc:
        print("\n⚠️  Full projections need weekly player stats.\n")
        print(exc)
        print("\nTip: run with --games-only to use just the live schedule/weather layer.")
        sys.exit(2)

    if carry_report.get("carried_n"):
        n = carry_report["carried_n"]
        moved = sum(1 for e in carry_report["carried"].values() if e.get("reset"))
        print(f"\nCarried {n} projection(s) from {args.season - 1} — the "
              f"current season has too few games yet.")
        if moved:
            print(f"  {moved} of them changed team or head coach in the "
                  f"offseason; flagged on the card, not discarded "
                  f"(see engine/carry.py for why).")
    if carry_report.get("thin"):
        thin = carry_report["thin"]
        print(f"Built {len(thin)} player(s) on one or two games and no carry (rookies, "
              f"last season lost to injury): "
              + ", ".join(sorted(thin)[:8]) + (" …" if len(thin) > 8 else ""))

    # THE BOARD MUST RECORD WHETHER §7 ACTUALLY RAN, not just whether it
    # was asked to. Found by the Phase 3 rehearsal, 2026-08-20: building
    # real Week 1 printed "⚠️  Injury feed unavailable — projecting
    # without it", priced all 16 games anyway, and left NOTHING in the
    # payload to say so. `odds_status` has recorded exactly this for the
    # price layer since the beginning; the injury layer had no equivalent,
    # so a prop on a player listed OUT was indistinguishable from a prop
    # on a healthy one.
    #
    # It is not hypothetical for Week 1. nflverse publishes
    # injuries_<season>.csv during the season, so before a season's first
    # games the file is a 404 — verified here, 2026-08-20: 2026 → HTTP
    # 404, 2025 → 6,068 rows including 197 for its own Week 1. The data
    # is not missing in principle, it simply is not published yet, and
    # exactly when it appears is nflverse's call and not ours. So the
    # board says which of the two states it is in rather than guessing.
    injury_status = {"asked": bool(args.injuries), "applied": False,
                     "total": 0, "holds": 0, "by_status": {},
                     "source": "nflverse", "error": None,
                     # THE LIVE BOARD (engine/sources/injuries.py header):
                     # ESPN's current designations, merged over the weekly
                     # report so a reserve move or a Saturday scratch
                     # reaches the model within one build. `live` is how
                     # many it carried, `live_added` how many the weekly
                     # report did not have, `live_error` why it was
                     # missing when it was.
                     "weekly": 0, "live": None, "live_added": 0,
                     "live_error": None}
    _it = _now()
    if args.injuries:
        live = None
        try:
            live = injuries_feed.load_live_injuries(slate)
        except Exception as exc:  # noqa: BLE001 — a keyless feed's blip costs a note, never the board
            injury_status["live_error"] = str(exc)
            print(f"\n⚠️  Live injury board unavailable — weekly report only.\n   {exc}")
        _it = _lap("injuries + resets", "live injury board", _it)
        # ACTIVE AFTER THE INACTIVES (step ACA): each club whose game-day list is on ESPN's board, read off the
        # board's own cache (the live read above fetched it).
        _inactives, _active = {}, {}
        if live is not None:
            try:
                from engine.sources.espninjuries import fetch_injuries as _fi, parse_injuries as _pi
                _board_rows = _pi(_fi("nfl"))
                _inactives = injuries_feed.inactives_posted(_board_rows, slate.games)
                _active = injuries_feed.active_filings(_board_rows, slate.games)
                _inactives_read = True
            except Exception as _iex:                         # noqa: BLE001
                print(f"  ⚠️ the inactives lists not read: {_iex}")
        try:
            ir = injuries_feed.attach_injuries_to_slate(slate, args.season, args.week,
                                                        live=live, inactives=_inactives, active=_active)
            if ir.cleared:
                print("  Active after the inactives: " + "; ".join(
                    f"{p} ({t}, was {str(w).lower()})" for t, p, w in ir.cleared))
            summary = ", ".join(f"{n}×{s}" for s, n in sorted(ir.by_status.items()))
            print(f"\nInjuries: {ir.total} designations this week ({summary}) — "
                  f"{ir.weekly} from the weekly report, "
                  f"{ir.live} on the live board, {ir.live_added} only there.")
            if ir.weekly_error:
                print(f"  Weekly report unavailable — live board only.\n   {ir.weekly_error}")
            if ir.holds:
                print(f"  Holding {len(ir.holds)} prop(s) on injured players: "
                      f"{', '.join(ir.holds)}")
            injury_status.update(applied=True, total=ir.total,
                                 holds=len(ir.holds), by_status=dict(ir.by_status),
                                 weekly=ir.weekly, live=ir.live,
                                 live_added=ir.live_added,
                                 source=("nflverse+espn" if live is not None else "nflverse"),
                                 error=ir.weekly_error)
        except DataUnavailable as exc:
            print(f"\n⚠️  Injury feed unavailable — projecting without it.\n   {exc}")
            injury_status["error"] = str(exc)
        _it = _lap("injuries + resets", "weekly report + holds", _it)

    # §5's reset rule: a traded player, a new head coach or a snap-share
    # promotion makes the older games evidence about a job that no longer
    # exists. Truncate to the post-reset sample before anything projects
    # off it — "three games in the real current role beat twelve games in
    # a role that no longer exists".
    reset_report = {}
    try:
        from engine import reset as _reset
        from engine.db import connect as _reset_connect
        _rc = _reset_connect()
        try:
            reset_report = _reset.apply_to_slate(
                slate, _rc, args.season, load_schedules())
        finally:
            _rc.close()
        n_reset, n_held = len(reset_report["reset"]), len(reset_report["held"])
        if n_reset or n_held:
            print(f"\nSample resets: {n_reset} player(s) re-projected from "
                  f"post-change games only, {n_held} flagged stale but too "
                  f"thin to reset.")
            for who, e in list(reset_report["reset"].items())[:6]:
                print(f"  · {who}: {e['detail']} — kept {e['kept']}, "
                      f"dropped {e['dropped']}")
    except Exception as exc:                       # noqa: BLE001
        print(f"\n⚠️  Reset rule skipped — projecting on full samples.\n   {exc}")
    _lap("injuries + resets", "sample resets", _it)
    _mem("injuries + resets", args.memtrace)
    qb_notes = None
    depth_qb1 = None
    scan_depth_rows = None       # the matchup scan's corners (engine/gamescan)
    if args.depth:
        try:
            from engine.sources.depthcharts import (load_depth_charts,
                                                    refine_injury_roles,
                                                    qb_dependency, qb1_map)
            # Its parts on the heartbeat (boards.nfl.parts): 5 seconds at
            # 09:02 on 9 November and 14 at 09:24, with the parse kept (DC1).
            _dt0 = _now()
            rows = load_depth_charts(args.season)
            _dt0 = _lap("depth charts", "load", _dt0)
            scan_depth_rows = rows
            all_inj = [i for g in slate.games for i in g.injuries]
            dres = refine_injury_roles(all_inj, rows, args.week)
            _dt0 = _lap("depth charts", "injury roles", _dt0)
            print(f"\nDepth charts: refined {dres.refined} role(s), "
                  f"demoted {dres.demoted} backup(s).")
            for d in dres.details[:8]:
                print(f"  · {d}")
            # The QB-dependency watch: a new QB1 or a dinged incumbent
            # stamps a warning on that team's pass-catcher props.
            qb_notes = qb_dependency(rows, args.week, all_inj)
            depth_qb1 = qb1_map(rows, args.week)
            _dt0 = _lap("depth charts", "qb watch", _dt0)
            # The team page's Depth Chart tab reads the published charts
            # off disk (server._team) — written here, where they are
            # already loaded, rather than refetched per page view.
            try:
                from engine.sources.depthcharts import write_team_charts
                write_team_charts(rows, args.week)
            except OSError as exc:
                print(f"  · depth charts for the team page not written: {exc}")
            _lap("depth charts", "team charts", _dt0)
            if qb_notes:
                print(f"\nQB watch: {len(qb_notes)} team(s) flagged.")
                for t, n in sorted(qb_notes.items()):
                    print(f"  · {t}: {n}")
        except DataUnavailable as exc:
            print(f"\n⚠️  Depth charts unavailable — keeping report-derived roles.\n   {exc}")

    _mem("depth charts", args.memtrace)
    # A STARTING QUARTERBACK OUT OR BENCHED (engine/qbchange). Always run:
    # with no change it still drops the backup quarterbacks the slate was
    # built with, so nobody's second-stringer is priced as a starter.
    qb_changes: dict = {}
    try:
        from engine import qbchange as _qbc
        # THE REPORTERS' STARTER (engine/newsqb), off the headlines the news
        # build already fetched: read behind the depth chart, ahead of
        # "second quarterback by volume".
        try:
            from engine import newsqb as _nq
            _news_qb = _nq.expected_starters(_nq.load_headlines(), carry_report.get("qb") or {})
        except Exception:                                     # noqa: BLE001
            _news_qb = {}
        qb_changes = _qbc.changes(carry_report.get("qb") or {},
                                  [i for g in slate.games for i in g.injuries], depth_qb1,
                                  news_qb=_news_qb)
        # THE NEW STARTER'S OWN LEAN between his targets (engine/qblean, step ABZ): it rides each change into
        # pricing (engine/qbchange.effect).
        try:
            from engine import qblean as _ql
            _ql_doc = _ql.load()
            _ql.attach(qb_changes, _ql_doc, _weekly_kept.get("stats") or [], args.week)
            for t, ch in sorted(qb_changes.items()):
                if ch.get("lean"):
                    print(f"  · {t}: {_ql.words(ch)}")
        except Exception as _qlx:                              # noqa: BLE001
            _ql_doc = {}
            print(f"  ⚠️ the new starters' leans not read: {_qlx}")
        _qb_applied = _qbc.apply_to_slate(slate, qb_changes)
        if qb_changes:
            print(f"\nQB changes: {len(qb_changes)} team(s) starting someone else.")
            for t, ch in sorted(qb_changes.items()):
                print(f"  · {t}: {_qbc.headline(ch)} ({ch['tier']})")
        # The card says it now; the old one-line watch stays for a
        # starter who is only questionable.
        if qb_notes:
            qb_notes = {t: n for t, n in qb_notes.items() if t not in qb_changes}
    except Exception as exc:                                  # noqa: BLE001
        print(f"\n⚠️  QB change check skipped: {exc}")
    # A STARTING LINE SHORT TWO OR MORE OF ITS FIVE (engine/olhealth, step AJC): every card of that game and its
    # report say so, with what the record says; the picks stop backing it only once QB_SHORT_LINE_HOLD is on.
    short_lines: dict = {}
    # …AND EACH BACK'S SNAP SHARE, MOVING (engine/roletrend, step AJD), off the same snap counts: the Most Likely
    # board holds a carries pick against a share that just jumped (handed to likelyboard.build below).
    snap_trends: dict = {}
    try:
        from engine import olhealth as _olh
        from engine import roletrend as _rtrend
        from engine.sources.nflverse import load_snap_counts as _lsc, reserve_index as _rsv
        try:
            _snaps = _lsc(args.season)
        except Exception:                                     # noqa: BLE001
            _snaps = []
        _five = _olh.starting_five(_snaps, before_week=args.week)
        try:
            snap_trends = _rtrend.moves(_snaps, before_week=args.week)
        except Exception as _rtx:                             # noqa: BLE001
            print(f"  ⚠️ the backs' snap moves not read: {_rtx}")
        del _snaps
        try:
            _reserve = _rsv(args.season)
        except Exception:                                     # noqa: BLE001
            _reserve = {}
        short_lines = _olh.stamp(slate.games, _five, _reserve)
        if short_lines:
            print(f"\nShort lines: {len(short_lines)} team(s) without two or more of their five starting linemen.")
            for t, names in sorted(short_lines.items()):
                print(f"  · {t}: {', '.join(names)}")
    except Exception as exc:                                  # noqa: BLE001
        print(f"\n⚠️  Short-line check skipped: {exc}")
    # A TEAMMATE AT HIS POSITION RULED OUT (engine/teammates): the measured
    # change reaches the projection, not only the card.
    try:
        from engine import teammates as _mates
        _mates_out = _mates.stamp(slate, carry_report.get("depth") or {},
                                  [i for g in slate.games for i in g.injuries],
                                  reset_players=list(((reset_report or {}).get("reset") or {}).keys()))
        if _mates_out:
            print(f"\nTeammates out: {sum(len(v) for v in _mates_out.values())} ruled out across "
                  f"{len(_mates_out)} team(s) — the players behind them are re-projected.")
    except Exception as exc:                                  # noqa: BLE001
        print(f"\n⚠️  Teammate check skipped: {exc}")
    # A STARTER'S FIRST GAME BACK FROM AN INJURY ABSENCE (engine/firstback, step AJK): each club's weeks and the
    # weekly report's listed weeks go on each game, which the projection and the touchdown model read.
    try:
        from engine import firstback as _fback
        from engine.sources.injuries import load_injuries as _load_reports
        try:
            _reports = _load_reports(args.season)
        except Exception:                                     # noqa: BLE001
            _reports = []
        _backs = _fback.stamp(slate, _reports, args.week)
        del _reports
        if _backs:
            print(f"\nFirst games back: {sum(len(v) for v in _backs.values())} player(s) back from missing two or "
                  f"more games hurt.")
            for t, names in sorted(_backs.items()):
                print(f"  · {t}: {', '.join(names)}")
    except Exception as exc:                                  # noqa: BLE001
        print(f"\n⚠️  First-game-back check skipped: {exc}")
    # The "odds" stage ran 148 s on cached odds (box run, 2026-10-17); these
    # marks say which of its parts spends it.
    _mem("qb change + teammates", args.memtrace)
    real_odds = False
    first_td_quotes: dict = {}
    odds_status = {"checked": bool(args.odds or args.cached_odds
                                   or args.board_odds), "matched": 0,
                   "events": 0, "moneylines": 0, "error": None,
                   "quota_remaining": None, "source": None}
    if args.odds or args.cached_odds:
        _lap_t = _now()
        try:
            books = args.books.split(",") if args.books else None
            res = oddsapi.apply_odds_to_slate(
                slate, books=books,
                only_active=args.active_odds and not args.cached_odds,
                cache_only=args.cached_odds and not args.odds,
                until=args.price_until)
            _lap_t = _lap("prices + quote journal + line ledger", "odds onto the slate", _lap_t)
            real_odds = res.matched > 0 or res.events_used > 0
            first_td_quotes = getattr(res, "first_td", None) or {}
            odds_status.update(matched=res.matched, events=res.events_used,
                               moneylines=res.moneylines,
                               # The same count off the event path, so a
                               # build that never took the board path is
                               # not silently uncounted (#207).
                               event_unattributed_ml=res.unattributed_ml,
                               event_unattributed_spread=res.unattributed_spread,
                               event_unattributed_total=res.unattributed_total,
                               quota_remaining=res.quota.remaining,
                               source="cache" if res.from_cache else "fresh",
                               event_stale_prices=res.stale_game_prices,
                               event_stale_age_s=round(res.stale_price_age_s or 0.0),
                               event_shown_stale_prices=res.shown_stale_game_prices,
                               event_shown_stale_age_s=round(
                                   res.shown_stale_price_age_s or 0.0),
                               event_stale_prop_events=res.stale_prop_events,
                               event_stale_prop_age_s=round(res.stale_prop_age_s or 0.0),
                               read_not_bought=res.read_not_bought)
            print(f"\nOdds API: matched {res.matched} props across {res.events_used} games "
                  f"(quota remaining {res.quota.remaining}).")
            if res.read_not_bought:
                print(f"  Tonight's games bought; {res.read_not_bought} later game(s) "
                      f"read from the cache (--price-until).")
            # WHAT EVERY BOOK CHARGED, off the same payload — free, and
            # the only thing that can tell a book key that does not
            # resolve on the live API from one that resolved and lost
            # the shop. See `engine/bookvig`; `book_margins.py` asks the
            # same question of the cache after the fact.
            _bv = bookvig.Census(res.book_vig)
            odds_status["book_margins"] = _bv.summary()
            print(bookvig.report(_bv, "nfl", wanted=oddsapi.DEFAULT_BOOKS))
            _lap_t = _lap("prices + quote journal + line ledger", "book margins", _lap_t)
            if res.scorers_matched:
                print(f"  Anytime-TD quotes attached to {res.scorers_matched} "
                      f"player(s) — the long-shot board prices these.")
                # Journal the WHOLE quoted board — every player, every
                # book, identities and prices only — so the one-sided
                # hold can be measured off settled quotes instead of
                # assumed at 6% forever (engine/holdwatch; Ethan circled
                # that caveat, 2026-08-26). Best-effort: a journal miss
                # must never cost the build.
                try:
                    from engine import db as _hdb, holdwatch
                    _nq = holdwatch.record_slate(
                        _hdb.connect(), slate, sport="nfl",
                        season=args.season, period=f"{int(args.week):03d}")
                    print(f"  Quote journal: {_nq} anytime-TD quotes recorded "
                          f"for the hold measurement.")
                except Exception as _exc:  # noqa: BLE001
                    print(f"  ⚠️  quote journal skipped: {_exc}")
            _lap_t = _lap("prices + quote journal + line ledger", "quote journal", _lap_t)
            if res.moneylines:
                print(f"  Moneylines attached to {res.moneylines} game(s).")
            if res.stale_prop_events:
                print(f"  ⚠️  {res.stale_prop_events} game(s) kept NO player "
                      f"prices: the cached event payload is "
                      f"{(res.stale_prop_age_s or 0) / 3600:.1f}h old, past the "
                      f"{oddsapi._max_prop_price_age() / 3600:.0f}h ceiling "
                      f"(oddsapi.MAX_PROP_PRICE_AGE). Those props are "
                      f"proxy-priced and cannot be picks. Buy a pull, or "
                      f"raise QB_MAX_PROP_PRICE_AGE.")
            if res.stale_game_prices:
                # LOUD, because this is the failure that reads as a quiet
                # slate. Ethan, 2026-09-08: "this could be our issue with
                # not showing picks and shit bc we are pulling the wrong
                # lines." A refused price shows as a missing market; a
                # silent one shows as a wrong bet.
                print(f"  ⚠️  {res.stale_game_prices} game(s) kept NO price: "
                      f"the cached event payload is "
                      f"{(res.stale_price_age_s or 0) / 3600:.1f}h old, past "
                      f"the {oddsapi._max_game_price_age() / 3600:.0f}h "
                      f"ceiling (oddsapi.MAX_GAME_PRICE_SHOW_AGE). Buy a "
                      f"fresh pull, or raise QB_MAX_GAME_PRICE_SHOW_AGE.")
            if res.shown_stale_game_prices:
                # SHOWN, NOT DROPPED, and said in its own sentence. These
                # are counted apart from the refusals above for one
                # reason: adding them together would print "kept NO
                # price" about a game whose price is on the board.
                print(f"  ℹ️  {res.shown_stale_game_prices} game(s) priced "
                      f"from a payload "
                      f"{(res.shown_stale_price_age_s or 0) / 3600:.1f}h old, "
                      f"past the {oddsapi._max_game_price_age() / 3600:.0f}h "
                      f"freshness bar (oddsapi.MAX_GAME_PRICE_AGE). Shown "
                      f"with their age on the card and never recommended.")
            if res.unmatched:
                print(f"  No line found for {len(res.unmatched)}: "
                      f"{', '.join(res.unmatched[:6])}{' …' if len(res.unmatched) > 6 else ''}")
            if res.wrong_game:
                # A man filed under a team the book is not pricing him
                # for: the roster feed and the stat rows disagree about
                # where he plays (nflverse.roster_teams). His price was
                # refused rather than attached to the wrong card.
                print(f"  Refused {res.wrong_game} price(s) from a game the "
                      f"player is not in — filed under an old team?")
            # Keep the spread and total we just paid for. Both were parsed,
            # attached and priced against, then dropped — which is why the
            # spread/total model has never had a stored close to be graded
            # on. Costs nothing; the numbers are already in memory.
            try:
                from engine import lineledger, db as _hdb
                _hc = _hdb.connect()
                print(lineledger.record_note(_hc, "nfl", slate.games))
                _hc.close()
            except Exception as _exc:                        # noqa: BLE001
                print(f"  ⚠️  NFL line ledger skipped: {_exc}")
            _lap_t = _lap("prices + quote journal + line ledger", "line ledger", _lap_t)
            # AND THE PROP PRICES FOR MEN ON AN INJURY REPORT. The same
            # argument one table over: they are already in memory, and
            # `engine.injurylag` measured on 2026-09-19 that 817 of 1,554
            # NFL filings name a player the books DO price while we hold
            # no number from the hours the news landed in.
            #
            # ITS OWN HANDLER, not the ledger's. Sharing one would print
            # "NFL line ledger skipped" for a prop-tape failure — a
            # sentence that sends the reader to the wrong file, which is
            # the same class of wrong-cause reporting this build has been
            # corrected for twice.
            try:
                from engine import proptape, db as _pdb
                _pc = _pdb.connect()
                print(proptape.record_note(_pc, "nfl", slate, also=proptape.posted("nfl")))
                _pc.close()
            except Exception as _exc:                        # noqa: BLE001
                print(f"  ⚠️  NFL prop tape skipped: {_exc}")
            _lap("prices + quote journal + line ledger", "prop tape", _lap_t)
        except oddsapi.OddsAPIError as exc:
            odds_status["error"] = str(exc)
            print(f"\n⚠️  Odds API unavailable — keeping proxy lines.\n   {exc}")
        _mem("prices + quote journal + line ledger", args.memtrace)

        if real_odds:
            from engine.linemoves import stream_today, analyze, summary_lines, todays_rows
            moves = analyze(todays_rows(stream_today()))
            if moves:
                print("\nLine movement (open → current):")
                for line in summary_lines(moves):
                    print(line)
        _mem("line movement (reads the line history)", args.memtrace)

    # THE CHEAP TIER, RUN AFTER the block above so it overwrites the cached
    # game prices with current ones. Three credits for the whole slate,
    # against eight PER GAME for the pull that carries props — so when the
    # pacer declines the expensive one, this is what stands between the
    # page and hour-old moneylines. Ethan, 2026-09-03: "Getting the wrong
    # numbers can fuck our picks bad."
    #
    # It touches the GAME markets only. Player props stay exactly as the
    # cached pull left them, which is why `lines_priced_at` below is a
    # SECOND stamp rather than an overwrite of the first: a board whose
    # spread is four minutes old and whose props are two hours old must
    # not report one number for both.
    # THE BUDGET GATES THE PULL, NOT THE READ.
    #
    # `--board-odds` means "you may SPEND three credits to refresh the
    # whole slate's game lines". It never meant "you may look at the
    # payload we already bought", and on 2026-09-09 those two were the
    # same sentence: the board carried 18-hour-old event prices while a
    # 12-minute-old whole-slate payload sat unread in the cache, because
    # the pacer had declined the spend on that cycle. Reading a file
    # costs nothing, so a cache-only pass runs either way, and
    # `apply_board_lines_to_slate` refuses to make any price older than
    # the one already on the game (see `older_than_attached`).
    #
    # Ethan, 2026-09-03, on prices an hour behind the page: "Getting the
    # wrong numbers can fuck our picks bad."
    if args.board_odds or _with_board_cache("nfl"):
        try:
            books = args.books.split(",") if args.books else None
            bres = oddsapi.apply_board_lines_to_slate(
                slate, books=books, cache_only=not args.board_odds)
            odds_status.update(
                board_from_cache=not args.board_odds,
                board_older_than_attached=bres.older_than_attached,
                board_reversed_events=bres.reversed_events,
                # HOW MANY GAME PRICES CARRY NO BOOK NAME, per market.
                # Counted only — see oddsapi.unattributed_ml for why the
                # edge board does not yet refuse them, and what number
                # would close that hold.
                board_unattributed_ml=bres.unattributed_ml,
                board_unattributed_spread=bres.unattributed_spread,
                board_unattributed_total=bres.unattributed_total,
                board_games=bres.games_priced,
                board_moneylines=bres.moneylines,
                board_totals=bres.totals,
                board_spreads=bres.spreads,
                board_stale_prices=bres.stale_game_prices,
                board_stale_age_s=round(bres.stale_price_age_s or 0.0),
                board_shown_stale_prices=bres.shown_stale_game_prices,
                board_shown_stale_age_s=round(
                    bres.shown_stale_price_age_s or 0.0))
            if bres.stale_game_prices:
                print(f"\n⚠️  {bres.stale_game_prices} game price(s) refused "
                      f"as stale — the cached pull is "
                      f"{(bres.stale_price_age_s or 0) / 3600:.1f}h old, past "
                      f"the {oddsapi._max_game_price_show_age() / 3600:.0f}h "
                      f"ceiling. No price beats a wrong price; raise "
                      f"QB_MAX_GAME_PRICE_SHOW_AGE to widen it.")
            if bres.shown_stale_game_prices:
                print(f"\nℹ️  {bres.shown_stale_game_prices} game price(s) "
                      f"past the "
                      f"{oddsapi._max_game_price_age() / 3600:.0f}h freshness "
                      f"bar and shown anyway, marked and unrecommended — the "
                      f"cached pull is "
                      f"{(bres.shown_stale_price_age_s or 0) / 3600:.1f}h old. "
                      f"An empty board is worse than a dated one.")
            if bres.quota.remaining is not None:
                odds_status["quota_remaining"] = bres.quota.remaining
            # THE BOARD PATH MEASURES MARGINS TOO, and it has to say so
            # for the same reason the event path does. Kept as its own
            # key rather than merged into `book_margins`: the two pulls
            # ask for different markets and can return different books,
            # and a merged figure would hide a book that answers one and
            # not the other.
            _bbv = bookvig.Census(bres.book_vig)
            odds_status["board_book_margins"] = _bbv.summary()
            print(bookvig.report(_bbv, "nfl board",
                                 wanted=oddsapi.DEFAULT_BOOKS))
            # SAY WHICH IT WAS. "from 1 request" on a pass that made no
            # request is a small lie of the exact kind this file keeps
            # having to unpick, and the difference matters: one costs
            # three credits and one costs nothing.
            _how = ("from the cached pull (no request)" if not args.board_odds
                    else f"from 1 request (quota remaining "
                         f"{bres.quota.remaining})")
            print(f"\nGame lines: refreshed {bres.games_priced} of "
                  f"{len(slate.games)} game(s) {_how} — "
                  f"{bres.moneylines} moneyline, {bres.spreads} spread, "
                  f"{bres.totals} total.")
            if bres.older_than_attached:
                print(f"  {bres.older_than_attached} game(s) left alone — "
                      f"the price already on them is younger than this "
                      f"payload, and a refresh that makes a number older "
                      f"is not a refresh.")
            if bres.reversed_events:
                print(f"  {bres.reversed_events} event(s) refused as the "
                      f"other meeting of the same two teams.")
            for d in bres.dropped_events[:4]:
                print(f"  ⚠️  {d.get('away', '')} @ {d.get('home', '')}: "
                      f"{d.get('reason', '')}")
            if bres.games_priced:
                real_odds = True
                import datetime as _bdt
                odds_status["lines_at"] = _bdt.datetime.now().isoformat(
                    timespec="seconds")
                # Same keep as the prop path: both sides were parsed and
                # attached, and dropping them is why the spread/total model
                # has never had a stored close to be graded on.
                try:
                    from engine import lineledger, db as _bdb
                    _bc = _bdb.connect()
                    print(lineledger.record_note(_bc, "nfl", slate.games))
                    _bc.close()
                except Exception as _exc:                    # noqa: BLE001
                    print(f"  ⚠️  NFL line ledger skipped: {_exc}")
        except oddsapi.OddsAPIError as exc:
            odds_status["board_error"] = str(exc)
            print(f"\n⚠️  Game-lines refresh unavailable — keeping the "
                  f"prices already attached.\n   {exc}")

    _mem("odds", args.memtrace)
    # THE PRICING STAGE'S OWN PREPARATION (2026-11-10): run_slate's parts
    # added up to 12.4 of the stage's 23 seconds at 02:12 on 10 November; the
    # rest was the work below, done before run_slate is called, unnamed.
    _rs_t = _now()
    if args.live:
        from engine.sources.livescores import attach_live
        n = attach_live(slate)
        live_now = sum(1 for g in slate.games if g.live and g.live.state == "live")
        print(f"\nLive scores: {n} game(s) matched, {live_now} in progress.")

    # Team ratings for the moneyline model, from ingested historical scores.
    try:
        from engine.db import connect
        from engine.teamrates import ratings_for_season, attach_ratings
        conn = connect()
        ratings, seasons_used = ratings_for_season(conn, "nfl", args.season)
        conn.close()
        nr = attach_ratings(slate.games, ratings)
        priceable = sum(1 for g in slate.games
                        if g.home_ml and g.away_ml and (g.home_rating or g.away_rating))
        if nr:
            span = ("%d" % seasons_used[0] if len(seasons_used) == 1
                    else "%d-%d" % (seasons_used[0], seasons_used[-1]))
            carried = " (last season pooled in — this one is too thin yet)" \
                if len(seasons_used) > 1 else ""
            # Report the WHOLE game board, not just the moneylines. The
            # first version printed "0 moneyline(s) priceable" and nothing
            # else, on a run that had in fact priced 64 game bets and
            # recommended 13 — because moneylines are the one game market
            # that needs a book price, while totals and spreads price off
            # team ratings against the schedule's own lines. A reader who
            # sees only the zero concludes the board is dead.
            print(f"\nTeam ratings: attached to {nr} game(s) from {span}"
                  f"{carried}.")
            if not priceable:
                print("  Moneylines need book prices and the schedule "
                      "carries none — pass --odds for those.")
            else:
                print(f"  {priceable} moneyline(s) priceable.")
            print("  Totals and spreads do NOT need odds; they price off "
                  "the ratings against the schedule's own lines.")
        else:
            print("\nTeam ratings: no SCORED games for this season or the one "
                  "before it. `python3 ingest.py nfl` fills them once games "
                  "have been played — before that there is nothing to fill.")
    except Exception as exc:
        print(f"\n⚠️  Team ratings unavailable — moneyline shows no edge.\n   {exc}")
    _rs_t = _lap("run_slate", "live scores + team ratings", _rs_t)

    model = None
    if args.model:
        from engine.ml.model import MultiplierModel
        model = MultiplierModel.load(args.model)
        print(f"\nUsing learned model: {args.model}")

    config = RuleConfig(min_confidence=args.min_confidence, min_edge=args.min_edge)
    # Measured roles from ingested logs: red-zone usage (the TD model's
    # best predictor, finally read instead of inferred) and snap shares.
    # Missing ingests leave the maps empty and the model exactly as before.
    nfl_usage = None
    try:
        from engine.db import connect as _usage_connect
        from engine.nflusage import build_usage_maps
        nfl_usage = build_usage_maps(_usage_connect())
    except Exception:
        nfl_usage = None
    _rs_t = _lap("run_slate", "usage maps", _rs_t)

    # WHO HAS PRODUCTION BUT NO MEASURED USAGE. The two feeds in
    # player_game_logs are joined by name, and when that join fails
    # nothing errors — the player simply carries no red-zone work, no
    # snap share and no xFP, and every model that asks about him answers
    # confidently from nothing. That was true for 32 players a season
    # until a touchdown card turned up missing its explanation.
    if nfl_usage:
        try:
            from engine.nflusage import join_audit
            unmatched = join_audit(_usage_connect())
            if unmatched:
                print(f"  ⚠️  {len(unmatched)} player(s) with real volume have "
                      f"no play-by-play match — they carry NO measured usage:")
                for name, team, touches in unmatched[:5]:
                    print(f"        {name} ({team}), {touches:.0f} touches")
                print("        add them to engine.fantasy.NAME_ALIASES, or "
                      "check the ingest")
        except Exception as exc:                              # noqa: BLE001
            # Bookkeeping must never be the thing that kills a build.
            print(f"  usage join audit skipped: {exc}")
    _rs_t = _lap("run_slate", "usage join audit", _rs_t)
    # THE USAGE RIPPLE ON THE CARD. Ethan, 2026-09-14: "RB2 Isiah Pacheco
    # is now out till October 11th so RB1 ... should be seeing a lot more
    # usage". For every prop whose same-position teammate is ruled out,
    # the card gets what the stats measured about him when that teammate
    # sat — over last season and this one — or says the sample is too
    # thin to say. Display only: nothing here moves a projection.
    ripples: dict = {}
    try:
        from engine import redistribute as _ripple
        from engine.sources.nflverse import load_weekly_stats as _weekly
        _inj = [i for g in slate.games for i in g.injuries]
        if _inj:
            # The two seasons the slate read (build_slate's ``keep``), not
            # a second parse of both files (4.1 seconds at 02:43 on 10
            # November); read here only when the slate kept none.
            if "stats" in _weekly_kept:
                _cur = _weekly_kept.get("stats") or []
                _prior = _weekly_kept.get("last_season") or []
            else:
                _cur, _prior = [], []
                for _season, _sink in ((args.season, "cur"), (args.season - 1, "prior")):
                    try:
                        rows_ = _weekly(_season)
                    except DataUnavailable:
                        rows_ = []
                    if _sink == "cur":
                        _cur = rows_
                    else:
                        _prior = rows_
            ripples = _ripple.ripples_for_props(slate.props, _inj, _cur, _prior,
                                                args.season, args.week)
            if ripples:
                measured = sum(1 for v in ripples.values() for n in v if n["measured"])
                print(f"\nUsage ripple: {len(ripples)} card(s) note a teammate "
                      f"ruled out ({measured} with a measured share).")
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  usage ripple skipped: {exc}")
    _rs_t = _lap("run_slate", "usage ripple", _rs_t)
    # THE MATCHUP SCAN'S USAGE, OFF THE SAME TWO SEASONS (2026-11-10). The
    # scan, run inside the pricing below (`_scan_first`), parsed both weekly
    # stat files a third time for its usage table: "snaps + weekly usage",
    # 2.3 seconds at 03:18 on 10 November. It is worked out here from the
    # slate's rows (engine/gamescan.nfl_usage) and handed to the scan; only
    # the small table is held, and the two seasons are let go, as the
    # ripple's own parse was let go before.
    _scan_usage = None
    if "stats" in _weekly_kept:
        try:
            from engine import gamescan as _gs_usage
            _scan_usage = _gs_usage.nfl_usage(args.season, args.week,
                                              stats=_weekly_kept.get("stats") or [],
                                              last_season=_weekly_kept.get("last_season"))
        except Exception:                                     # noqa: BLE001
            _scan_usage = None
    _weekly_kept.clear()
    _rs_t = _lap("run_slate", "matchup scan usage", _rs_t)
    # THE BOARD THIS BUILD REPLACES, for the Most Likely hold: a pick keeps
    # its number and its seat between refreshes (likely.HOLD_MARGIN).
    from engine.likely import previous_board as _likely_prev
    _likely_was = _likely_prev(args.out, slate.date) if args.out else None
    _rs_t = _lap("run_slate", "previous Most Likely board", _rs_t)

    # THE MATCHUP SCAN (Ethan, 2026-09-24: "ranking the defenses and
    # offenses and looking at where exactly in the defense and offense is
    # good and bad and what players could shine and what players could
    # hurt"). Units, corners, scheme, injuries and a read on every key
    # player, per game — run BEFORE the Most Likely board since
    # 2026-09-25, so a player it says could shine gets his over there
    # (Ethan: "how do we show dalton kincaid, garret willson, and Adonia
    # Mitchell all as breakout candidates but then don't have any most
    # likely bets for them?"). The read picks the side and keeps the seat;
    # it never moves a number (engine/likely.READ_SEATS).
    def _scan_first(partial):
        # WHAT WAS CARRIED FROM LAST SEASON, AND WHO CHANGED TEAMS, on the
        # rows BEFORE the Most Likely board reads them: engine/boldcheck
        # calls a number built on another team's role a data problem
        # (DJ Moore, off his Chicago seasons, 2026-09-27) and could not
        # see it when this ran only after the board.
        if carry_report.get("carried"):
            from engine import carry as _carry_early
            _carry_early.decorate(partial.get("recommendations") or [], carry_report)
        from engine import gamescan as _scan
        try:
            _ns = _scan.attach_nfl(partial, slate, args.season, args.week,
                                   depth_rows=scan_depth_rows, usage_now=_scan_usage)
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  matchup scan skipped: {_exc}")
            return {}
        leans = _scan.leans_from_reads(partial.get("scan_reads") or {})
        if _ns:
            print(f"  Matchup scan: {_ns} game(s), {len(leans)} lean(s) for Most Likely")
        return leans
    result = run_slate(slate, config, model=model, nfl_usage=nfl_usage,
                       team_notes=qb_notes, ripples=ripples,
                       likely_previous=_likely_was,
                       before_likely=_scan_first)
    _mem("run_slate", args.memtrace)
    # THE LAST WEEK (engine/lastgame): how likely each club already in is to rest its first men, and who plays instead,
    # for its report and the Fantasy page. No pick reads it.
    try:
        from engine import lastgame as _lg, restnews as _rn, stakes as _lgs
        from engine.db import connect as _lg_connect
        _lg_conn = _lg_connect()
        try:
            result["last_game"] = _lg.read(
                _lg_conn, result.get("playoff_picture") or {}, _lg.of_games(slate.games), _lgs.raced(args.season),
                scan_depth_rows, [i.player for g in slate.games for i in g.injuries
                                  if str(i.status or "").upper() in ("OUT", "DOUBTFUL", "IR")],
                _rn.headlines() if (result.get("playoff_picture") or {}).get("final_week") else (),
                [i.player for g in slate.games for i in g.injuries if i.status], board=args.week)
        finally:
            _lg_conn.close()
        for _c, _r in sorted(result["last_game"].items()):
            print(f"  Last game: {_c} rests its first men {_r['chance']:.0%}")
    except Exception as _exc:                                  # noqa: BLE001
        print(f"  ⚠️  the last week's rest not read: {_exc}")
    # WHOSE INACTIVES ARE IN (step ACB): an NFL game's picks and parlays post at 75 minutes only once both clubs'
    # lists are on ESPN's board (engine/gameparlays.post_due), and only when this build read the board at all.
    # THE SECOND LOOK (engine/nfl/secondlook, 29 December 2026; off until QB_NFL_LOOK): each man's numbers from the box
    # scores alone, for the reports' parlays to ask (engine/secondlooks). It moves no number and never costs a build.
    from engine.nfl import secondlook as _second
    if _second.on():
        from engine.db import connect as _look_connect
        _ruled_out = {_second._name(i.player) for g in slate.games for i in g.injuries
                      if str(i.status or "").strip().lower() in ("out", "doubtful", "ir")}
        result[_second.KEY] = _look = _second.build(
            _look_connect(), args.season, args.week, [{"home": g.home, "away": g.away} for g in slate.games],
            _ruled_out if injury_status.get("applied") else None)
        print(f"  Second look: {len(_look.get('men') or {})} men read from the box scores"
              + (f" (⚠️ {_look['error']})" if _look.get("error") else ""))
    if locals().get("_inactives_read"):
        from engine.gameparlays import INACTIVES_IN_KEY as _iik
        result[_iik] = sorted(locals().get("_inactives") or {})
        if result[_iik]:
            print(f"  Inactives in for: {', '.join(result[_iik])}")
    # IF THE STARTER PLAYS, AND IF HE SITS (engine/qbscenario, step ABS): each team whose starting quarterback is
    # questionable or a game-time decision, its props priced both ways by the board's own pricing, for its report.
    try:
        from engine import qbchange as _qbc, qbscenario as _qs, qblean as _qls
        from engine.pipeline import price_props as _price_props
        _qb_now, _news_now = carry_report.get("qb") or {}, locals().get("_news_qb") or {}
        _qls_doc = locals().get("_ql_doc") or {}
        result["qb_scenarios"] = _qs.build(
            slate, _qs.nfl_starters(_qb_now), [i for g in slate.games for i in g.injuries],
            # The backup's own lean between his targets rides the if-he-sits change too (engine/qblean, step ABZ).
            lambda inj: _qls.attach(_qbc.changes(_qb_now, inj, depth_qb1, news_qb=_news_now), _qls_doc,
                                    _weekly_kept.get("stats") or [], args.week),
            lambda sub: _price_props(sub, config, model=model, nfl_usage=nfl_usage, team_notes=qb_notes,
                                     sport="nfl", ripples=ripples), sport="nfl")
        _qs.attach_news(result["qb_scenarios"], "nfl")
        if result["qb_scenarios"]:
            print(f"  If-he-sits versions: " + "; ".join(f"{s['team']} {s['headline']}" for s in result["qb_scenarios"]))
    except Exception as _exc:                                  # noqa: BLE001
        print(f"  ⚠️ the starters' if-he-sits versions not built: {_exc}")
    # FIRST TOUCHDOWN IS THE NFL'S LONG SHOTS (engine/firsttd; Ethan,
    # 2026-10-31: "I only want our long shot picks to be stuff like ... first
    # touchdown score for NFL ... going after what the data and tools that we
    # have all put together says, not just off of book lines"). Every quoted
    # player's chance by our numbers beside his price, and the picks our
    # chance puts well above it. The anytime-touchdown menu still feeds Most
    # Likely's touchdown shelf; it is no longer the Long Shots board.
    _ftt = _now()
    try:
        from engine import firsttd as _ftd, stakes as _lgs_stakes
        _ft = _ftd.board(first_td_quotes, result.get("games") or [], sport="nfl",
                         date=result.get("date", ""), final=_lgs_stakes.of_board(result))
        result["first_td"] = _ft
        result["long_shots"] = _ft["picks"]
        _ftt = _lap("first touchdown board", "board", _ftt)
        print(_ftd.report(_ft))
        # THEIR FACES (engine/boardfaces): the first-scorer price list has no
        # photo, so every Long Shots card drew initials (Ethan, 2026-11-04).
        from engine import boardfaces as _bfaces
        print(f"  First-TD faces: {_bfaces.fill(result, 'nfl')} row(s) given a photo")
        _lap("first touchdown board", "report + faces", _ftt)
    except Exception as _fexc:                                # noqa: BLE001
        print(f"  ⚠️  first-touchdown board skipped: {_fexc}")
        result["long_shots"] = []
    _mem("first touchdown board", args.memtrace)
    # THE INVENTIONS (engine/ideas, Ethan 2026-10-16 "add everything now.
    # 1-13"), BEFORE THE MOST LIKELY BOARD since 2026-10-17: readings of this
    # slate written to a private file the pick and game pages ask for, and
    # held in memory so the readings whose held-out bar holds reach the
    # picks through engine/ideagate — the Most Likely chance and holds, and
    # here the Edge picks they hold or take the edge from. Ethan,
    # 2026-10-17: "make sure we are wrapping all the features into the most
    # likely bets and edge bets where it makes sense."
    from engine import ideas as _ideas
    _ideas.attach("nfl", slate.props, result.get("games"), result, out=args.out)
    _mem("ideas readings", args.memtrace)
    # THIS WEEK IN FANTASY POINTS (engine/fantasyweek). Ethan, 2026-10-22:
    # "with all this new data added for nfl with how we do the offense and
    # defense and game scripts and all the data from our game reports. We
    # need to make sure we are using that data correctly for fantasy." The
    # board's own projections (the matchup, the script, the weather, who is
    # out around him), every skill player's touchdown chance, the practice
    # reports and the scan's reads, added up in fantasy points and written
    # to their own paid file beside this board. The league desks, the
    # Fantasy page and Ask read it; it never costs the board.
    try:
        # ITS PARTS (2026-11-10): 9 seconds at 00:07 on 10 November, 16 at
        # 00:31, none of them named.
        _fw_t = _now()
        from engine import fantasyweek as _fw
        from engine.pipeline import td_chances as _td_chances
        # His season so far, for the parts the board has no line for him in
        # (a receiver's catches, a back's receiving): the desks' own means.
        _fw_means: dict = {}
        try:
            from engine.db import connect as _fw_connect
            from engine.fantasy_lineup import season_means as _fw_season_means
            _fw_conn = _fw_connect()
            try:
                # Last season for a man with no game yet this one (weeks 1-3),
                # kept until the logs change (2.5 of the stage's 4 seconds).
                _fw_means = _fw_season_means(_fw_conn, args.season)
            finally:
                _fw_conn.close()
        except Exception:                                     # noqa: BLE001
            _fw_means = {}
        _fw_t = _lap("fantasy week", "season means", _fw_t)
        # THE TEAM DEFENSES (engine/dstproj, 2026-10-27): every league
        # starts one, and the desks valued every one at zero.
        _fw_defs: list = []
        try:
            from engine import dstproj as _dst
            from engine.db import connect as _dst_connect
            _dst_conn = _dst_connect()
            try:
                _fw_defs = _dst.week_rows(result.get("games") or [],
                                          _dst.season_rates(_dst_conn, args.season, args.week))
            finally:
                _dst_conn.close()
        except Exception as _dexc:                         # noqa: BLE001
            print(f"  ⚠️  team defenses skipped: {_dexc}")
        _fw_t = _lap("fantasy week", "team defenses", _fw_t)
        _fw_tds = _td_chances(slate, nfl_usage)
        _fw_t = _lap("fantasy week", "touchdown chances", _fw_t)
        _fw_doc = _fw.from_board(result, _fw_tds,
                                 ideas=_ideas.LAST.get("nfl"), season=args.season,
                                 week=args.week, slate=slate, season_means=_fw_means,
                                 defenses=_fw_defs)
        # THE QUARTERBACK THE BOARD HAS NO LINE FOR (engine/fantasyqb, 30 December 2026): the board knows a club's two
        # busiest passers of the season, so a third man who starts now was not on the page. Fantasy only.
        try:
            from engine import fantasyqb as _fqb
            from engine.db import connect as _fqb_connect
            from engine.sources.nflverse import face_for as _fqb_face, headshot_map as _fqb_faces
            _fqb_conn, _fqb_map = _fqb_connect(), {}

            def _fqb_photo(name):
                if not _fqb_map:
                    _fqb_map.update(_fqb_faces(args.season) or {"": ""})
                return _fqb_face(_fqb_map, name)
            try:
                for _q in _fqb.add(_fw_doc, _fqb.order(scan_depth_rows, args.week), qb_changes,
                                   lambda n: _fqb.starts(_fqb_conn, args.season, n), _fqb_photo):
                    print(f"  Fantasy quarterback added: {_q['player']} ({_q['team']}), {_q['ppr']} points, "
                          f"{_q['play']:.0%} to play, from {_q['stand_in']} start(s)")
                for _t, _n in _fqb.kick(_fw_doc, _fqb.order(scan_depth_rows, args.week, _fqb.KICKS), _fqb_photo):
                    print(f"  Fantasy kicker: {_n} kicks for {_t} now")
            finally:
                _fqb_conn.close()
        except Exception as _fqexc:                        # noqa: BLE001
            print(f"  ⚠️  quarterbacks the board has no line for skipped: {_fqexc}")
        _fw_t = _lap("fantasy week", "the week's file", _fw_t)
        if args.out:
            _fw.publish(_fw_doc, args.out)
        print("  " + _fw.summary_line(_fw_doc))
        _fw_t = _lap("fantasy week", "publish", _fw_t)
        # WHAT THE PAGE TOLD PEOPLE, KEPT (engine/fantasyrecord, 2026-12-15).
        # The owner: "we want to make sure that's all been recorded and we've
        # been making the correct selections." The file above is written
        # over by every build, so nothing kept a week once it was played.
        # Each player's row in history.db's fantasy_calls is replaced until
        # his own kickoff and frozen from then on; the nightly chores grade
        # the kept rows on what was scored. Its own guard: a failure here
        # never costs the published week.
        if args.out:
            try:
                from engine import fantasyrecord as _fr
                from engine.db import connect as _fr_connect
                _fr_conn = _fr_connect()
                try:
                    print("  " + _fr.say(_fr.record(_fr_conn, _fw_doc)))
                finally:
                    _fr_conn.close()
            except Exception as _frexc:                       # noqa: BLE001
                print(f"  ⚠️  fantasy record skipped: {_frexc}")
        _lap("fantasy week", "record", _fw_t)
    except Exception as _fexc:                                # noqa: BLE001
        print(f"  ⚠️  fantasy week skipped: {_fexc}")
    _mem("fantasy week", args.memtrace)
    try:
        from engine import ideagate as _gate
        _refused = _gate.edge(result, "nfl")
        if _refused:
            print(f"  Proven readings refused {_refused} Edge pick(s)")
    except Exception as _gexc:                                # noqa: BLE001
        print(f"  ⚠️  idea gates on Edge skipped: {_gexc}")
    # ONE MOST LIKELY BOARD (engine/likelyboard): the Most Likely rows, the
    # matchup picks and the touchdown scenarios in one pool, each put
    # through four checks — our chance, the matchup, the market, our own
    # record — and tiered. Ethan, 2026-09-26: "combine the matchup picks
    # and most likely picks into one big, just most likely pick area".
    try:
        from engine import likelyboard as _lb, ledger as _lb_ledger
        from engine.likely import tightened as _lb_tight

        def _lb_tightened():
            return _lb_tight("nfl")
        try:
            _rec = _lb.record_table(_lb_ledger.connect(), "nfl")
        except Exception:                                    # noqa: BLE001
            _rec = {}
        from engine import likelyrules as _lrules
        _lrules.remember(result, "nfl", args.out, slate.date)
        result["likely_board"] = _lb.build(result, record=_rec, trends=snap_trends)
        if result["likely_board"].get("trend_held"):
            print(f"  Most Likely: {result['likely_board']['trend_held']} carries pick(s) held against a back's "
                  "snap share that just jumped (engine/roletrend).")
        _lb.harmonize(result)
        _t = result["likely_board"]["tiers"]
        print(f"  Most Likely board: {len(result['likely_board']['rows'])} pick(s) — "
              f"{_t.get('top', 0)} top, {_t.get('strong', 0)} strong, {_t.get('look', 0)} worth a look")
        # THE TIGHTENED NFL BOARD (likelyboard.tightened_reason, 2026-10-31),
        # said every build so a switched-off or idle rule is visible.
        _tight = [r for r in result["likely_board"].get("held") or [] if r.get("tight_hold")]
        _bar = sum(1 for r in _tight if "asks 60%" in str(r.get("held_note")))
        _te = sum(1 for r in _tight if "tight end's under" in str(r.get("held_note")))
        _ry = sum(1 for r in _tight if "receiving-yards under" in str(r.get("held_note")))
        print(f"  NFL tightening {'on' if _lb_tightened() else 'OFF'}: {_bar} held under the 60% bar, "
              f"{len(_tight) - _bar - _te - _ry} under(s) the scout cautions against, {_te} tight-end under(s), "
              f"{_ry} receiving-yards under(s), "
              f"{result['likely_board'].get('tightened_off_list', 0)} taken off the list")
        # THE PRICE ON THE BOARD (likelyboard.trust_price), said every build so
        # a rule that moves nothing can never pass for one that is working.
        _pt = result["likely_board"].get("price_trust") or {}
        if _pt.get("error"):
            print(f"  ⚠️  price trust skipped: {_pt['error']}")
        elif _pt:
            print(f"  Price trust {'on' if _pt.get('on') else 'OFF'}: {_pt.get('rows', 0)} pick(s) checked, "
                  f"{_pt.get('no_quotes', 0)} with no book quote, {_pt.get('thin', 0)} under 3 books at the line, "
                  f"{_pt.get('fielded', 0)} with a 3-book field, {_pt.get('above', 0)} above it, "
                  f"{_pt.get('moved', 0)} shown at the price ({_pt.get('posted', 0)} already posted)")
    except Exception as _exc:                                 # noqa: BLE001
        print(f"  ⚠️  one Most Likely board skipped: {_exc}")
    _mem("most likely board", args.memtrace)
    _lap_t = _now()
    # THE GAME PLAN (engine/gameplan): each game read in a bettor's order —
    # the line and the script, who is out, the matchup, the plays that
    # fit (volume first), the plays to avoid, what changes the read, and
    # where our raw number disagrees with the market. Ethan, 2026-09-27:
    # "focus on the way the ai thinks and finds its bets … the steps it
    # goes through". Built AFTER the board so a fit can say its tier.
    from engine import gameplan as _gplan
    print(f"  {_gplan.attach(result, 'nfl')}")
    try:
        from engine import likelyboard as _lbw
        _lbw.warn_avoids(result)
    except Exception as _wexc:                                # noqa: BLE001
        print(f"  ⚠️  plays-to-avoid warnings skipped: {_wexc}")
    try:
        from engine import lastgame as _lgw
        _n_rest = _lgw.warn_picks(result)
        if _n_rest:
            print(f"  Last week: {_n_rest} row(s) on a first man who may be rested say so")
    except Exception as _wexc:                                # noqa: BLE001
        print(f"  ⚠️  the last week's notes on picks skipped: {type(_wexc).__name__}: {_wexc}")
    _lap_t = _lap("pipeline", "game plan + avoid warnings", _lap_t)
    # HOW CURRENT THE WEEK TABLES ARE, on every build's log (engine/freshness):
    # a table behind the last week played is data the page would present
    # as this week's. Never fatal.
    # And ON THE BOARD, so the page can say it to the reader (app.js
    # dataBehindHTML) — Ethan, 2026-09-25: "if that shit's stale, then the
    # user should know that or we shouldn't show it."
    try:
        from engine import db as _fdb, freshness as _fresh
        _wk = _fresh.football_weeks(_fdb.connect(), "nfl")
        print("  " + _fresh.line(_wk))
        result["data_freshness"] = _wk
    except Exception as _fexc:                                # noqa: BLE001
        print(f"  ⚠️  freshness check skipped: {_fexc}")
    _lap_t = _lap("pipeline", "freshness", _lap_t)
    # Say on each card what the sample rule did — the reset that was
    # applied, or the stale sample that was too thin to reset.
    if reset_report:
        from engine import reset as _reset
        _reset.decorate(result["recommendations"], reset_report)
        result["sample_resets"] = {
            k: v for k, v in reset_report.items() if k != "index"}

    # …and say when the number came from last season at all. A carried
    # projection that reads like a played one is this feature's whole risk.
    if carry_report.get("carried") or carry_report.get("thin"):
        from engine import carry as _carry
        _carry.decorate(result["recommendations"], carry_report)
        result["thin"] = {p: {"games": e["games"], "prior_games": e["prior_games"],
                              "weight": round(e["weight"], 3), "position": e["position"]}
                          for p, e in (carry_report.get("thin") or {}).items()}
        result["carried"] = {
            p: {"season": e["season"], "games": e["games"],
                "weight": round(e["weight"], 3), "position": e["position"],
                "reset": list(e["reset"]) if e.get("reset") else None}
            for p, e in carry_report["carried"].items()}

    _lap_t = _lap("pipeline", "resets + carried", _lap_t)
    # The last ten results for every club on the card — what a GAME bet
    # charts, the way a player prop charts its game log. Same source we
    # grade our own game bets against.
    try:
        from engine.db import connect as _tl_connect
        from engine.teamlogs import recent_games
        _tlc = _tl_connect()
        result["team_recent"] = recent_games(
            _tlc, "nfl", {t for g in slate.games for t in (g.home, g.away) if t},
            before=result.get("date"))
        _tlc.close()
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  team logs skipped: {exc}")
    _lap_t = _lap("pipeline", "team logs", _lap_t)

    # §9/§10 — correlation flags and the bankroll caps, in the same place
    # and the same order baseball runs them: after ranking, before counts
    # and journaling, so a capped stake is what the page and the ledger
    # both see.
    #
    # THIS IS THE SPORT THE MODULE WAS WRITTEN FOR. engine/correlation.py
    # calls itself §9 of docs/NFL_MODEL.md and its flags are football
    # relationships — a quarterback's over and his receiver's over are one
    # passing game wearing two jerseys. Baseball was its only caller.
    # Football, which plays a whole week at once, never ran it: Ethan,
    # 2026-09-06, "we have like 106 open edge bets for NFL", each sized a
    # full unit, against a rule that says 5u per game and 15u per slate.
    # A hundred and six units is the bankroll, on one weekend.
    #
    # The cap scales uniformly rather than dropping the weakest, and that
    # choice is measured, not aesthetic: on 888 settled bets a ranked trim
    # kept the losers, and the grade it would have sorted on is inverted
    # (A+ −18.3% against A's −7.9%). See `correlation._uniform_factor`.
    try:
        from engine.correlation import flag_correlations, apply_exposure_caps
        result["correlations"] = flag_correlations(result["recommendations"])
        notes = apply_exposure_caps(result["recommendations"],
                                    result.get("game_bets") or [])
        if notes:
            result.setdefault("cap_notes", []).extend(notes)
            for _n in notes:
                print(f"  {_n}")
    except Exception as exc:                                  # noqa: BLE001
        print(f"  ⚠️  exposure caps skipped: {exc}")
    _lap_t = _lap("pipeline", "correlations + exposure caps", _lap_t)

    # §10 drawdown circuit-breaker: after a 10u peak-to-trough drawdown on
    # the settled journal, every stake is halved until the peak is recovered.
    # Applied before journaling so the ledger records what we'd actually bet.
    try:
        from engine import ledger as _ledger
        dd = _ledger.drawdown_factor(_ledger.connect(), sport="nfl")
        if dd < 1.0:
            # One rule for a scale-down, in one place: halve, and drop
            # anything that falls under the floor — the same thing
            # `correlation.apply_exposure_caps` does one step earlier.
            from engine.staking import apply_drawdown as _dd_apply
            _sc, _dr = _dd_apply(
                result["recommendations"] + result.get("game_bets", []), dd)
            result["staking_note"] = ("Drawdown rule active: stakes halved "
                                      "until the journal recovers its peak"
                                      + (f"; {_dr} bet(s) fell under the "
                                         f"minimum and came off the board"
                                         if _dr else ""))
            print("  ⚠️  Drawdown rule active — all stakes halved (10u+ off peak)")
    except Exception:
        pass
    _lap_t = _lap("pipeline", "drawdown", _lap_t)

    # Stamp each pick with how the market has moved relative to OUR side.
    # Movement is 15% of the quality grade: with-steam raises it, sharp
    # movement against can reject the pick (see engine/quality.py).
    if real_odds:
        try:
            from engine.linemoves import (stream_today, analyze, todays_rows,
                                          annotate_recommendations, attach_series)
            _today = todays_rows(stream_today())
            annotate_recommendations(result["recommendations"], analyze(_today))
            # Today's tape on every priced pick, for the prop page's own
            # line chart (Ethan, 2026-09-05). Same rows, read once.
            #
            # THE TOUCHDOWN BOARDS GET IT TOO. This read
            # `result["recommendations"]` alone, so the one section of
            # the prop page that comes from the tape rather than from
            # the row — "How the line moved today" — was blank on every
            # scorer, on both TD lists, for as long as they have had a
            # page to open. Ethan, 2026-09-10: "or ... how the line is
            # moving today." Same rows, same pass, no extra read;
            # `attach_series` skips anything whose side is not OVER or
            # UNDER, which is why the watchlist could not have been
            # served before it was stamped with one.
            _ns = attach_series(result["recommendations"]
                                + (result.get("long_shots") or [])
                                + (result.get("longshot_watch") or []),
                                _today)
            if _ns:
                print(f"  Line series: {_ns} pick(s) carry today's tape.")
        except Exception as exc:
            print(f"⚠️  Line-movement stamps skipped: {exc}")
    _lap_t = _lap("pipeline", "line movement stamps", _lap_t)

    # THE LINE, AS A PICTURE — see the same block in mlb_build.py.
    # lineledger.record has been writing a row per observed minute since it
    # shipped and nothing read it back. No API credit, no extra fetch.
    try:
        from engine import linetape, db as _tdb
        _tc = _tdb.connect()
        _n_tape = linetape.attach_tapes(
            _tc, result["recommendations"] + result.get("game_bets", []), "nfl")
        _tc.close()
        if _n_tape:
            print(f"Line tape: {_n_tape} pick(s) carry their own movement.")
    except Exception as exc:                                   # noqa: BLE001
        print(f"⚠️  Line tape skipped: {exc}")
    _lap_t = _lap("pipeline", "line tape", _lap_t)

    c = result["counts"]
    print(f"\nAnalyzed {c['props_analyzed']} props → {c['recommended']} recommended")
    # THE FUNNEL UNDER THE COUNT. engine/census exists for this and says
    # so in its own docstring — "NFL and CFB never emitted one, which is
    # why this module exists ... a quiet Sunday board would have said
    # 'nothing qualified' and offered nothing to check". The pipeline has
    # been publishing gate_census into recommendations.json all along;
    # nothing printed it, so the terminal showed 285 -> 0 and no reason.
    gc = result.get("gate_census") or {}
    if gc:
        print("  Gate census: "
              + " · ".join(f"{k.replace('_', ' ')} {v}" for k, v in gc.items()
                           if v and k != "calibration_markets"))
        if gc.get("calibration_markets"):
            print("  ⚠️  Markets closed by calibration (fit at search boundary): "
                  + ", ".join(gc["calibration_markets"])
                  + " — refits nightly; comes back when the fit lands inside "
                    "the range")
    if not real_odds:
        print("(lines are recent-form proxies — pass --odds for real book edges)\n")
    else:
        print("(edges priced against real sportsbook lines)\n")

    # The game board is a separate product from the props and was invisible
    # in this output: a run that priced 64 game bets and recommended 13
    # printed nothing about any of them, so it read as a dead board.
    gb = result.get("game_bets", [])
    if gb:
        from collections import Counter as _C
        mix = _C(b.get("bet_type") or b.get("market") for b in gb)
        rec = sum(1 for b in gb if b.get("recommended"))
        kinds = ", ".join(f"{n} {k}" for k, n in sorted(mix.items()))
        print(f"Game board: {len(gb)} bet(s) → {rec} recommended  ({kinds})")
        for b in sorted(gb, key=lambda x: (x.get("recommended", False),
                                           x.get("confidence", 0)),
                        reverse=True)[:8]:
            flag = "✅" if b.get("recommended") else "  "
            # A spread carries its pick in `team` and leaves `side` empty,
            # while a total does the reverse. Printing only `side` left
            # every spread reading as a market with no selection.
            what = " ".join(x for x in (b.get("team", ""),
                                        b.get("market", ""),
                                        b.get("side", "")) if x)
            print(f"  {flag} conf {b.get('confidence', 0):4.1f}  "
                  f"edge {b.get('edge', 0):+6.1%}  "
                  f"{what} {b.get('line', '')}")
        print()
    for r in result["recommendations"][:25]:
        flag = "✅" if r["recommended"] else "  "
        # A good grade with no tick is confusing unless we say what blocked it.
        held = ""
        if not r["recommended"] and r["grade"] != "Pass" and r.get("warnings"):
            held = f"   ← held: {r['warnings'][0].split('—')[0].strip()}"
        print(f"  {flag} {r['grade']:>11}  conf {r['confidence']:>4}  "
              f"edge {r['edge']:+.1%}  {r['headline']}{held}")

    _lap("pipeline", "the printout", _lap_t)
    _mem("pipeline", args.memtrace)
    if args.out:
        _lap_t = _now()
        import datetime as _dt
        from pathlib import Path
        result["generated_from"] = "live-odds" if real_odds else "live"
        odds_status["at"] = _dt.datetime.now().strftime("%H:%M")
        # `at` IS THE BUILD'S CLOCK, NOT THE PRICE'S, and beside a price
        # it reads like the price's. On a board that rebuilds every cycle
        # off a paid pull that does NOT — `--cached-odds` keeps the last
        # paid prices on purpose — those are hours apart, and only one of
        # them answers "is this line still live". MLB has stamped the
        # real one since the pacing telemetry went in and the page draws
        # it already (`oddsClockHTML`); NFL never did. Ethan, 2026-09-03:
        # "A lot of the money lines and shit are wrong."
        try:
            from engine import oddsbudget as _ob
            _st = _ob.load()
            odds_status["priced_at"] = (_st.sport_ts("nfl")
                                        or _st.last_refresh_ts or None)
            # TWO CLOCKS, BECAUSE THERE ARE TWO PULLS. The game-lines
            # refresh (--board-odds) buys h2h/spreads/totals for the whole
            # slate for three credits and touches no prop; the prop pull
            # buys eight credits PER GAME. On any cycle where the pacer
            # authorised only the cheap one, `priced_at` above is hours old
            # and the moneyline on the page is minutes old, and reporting
            # one number for both would be a freshness claim the board
            # cannot support — for the props if we took the newer stamp,
            # for the lines if we took the older. So the lines carry their
            # own, and the page can say which half is which.
            _lts = _st.sport_ts("nfl_lines")
            if _lts:
                odds_status["lines_priced_at"] = _lts
        except Exception:                                 # noqa: BLE001
            pass                   # never cost the board a freshness note
        result["odds_status"] = odds_status
        result["injury_status"] = injury_status
        # Every team starting someone other than its starter, for the page
        # and for Ask (engine/qbchange.card).
        result["qb_changes"] = [_qbc.card(ch) for _t, ch in sorted(qb_changes.items())] \
            if qb_changes else []
        # Every team short two or more of its five starting linemen (engine/olhealth), for the reports.
        result["short_lines"] = dict(short_lines)
        # The measured market haircut, on the BOARD and not only on the
        # cards it produced — see `engine.gamecal.board_notes`. The NFL
        # spread and moneyline are both measured at no edge, so this is
        # the same Sunday-morning case college football has: a priced
        # card with nothing on it, which must not read as a late feed.
        try:
            from engine.gamecal import board_notes
            result["line_calibration"] = board_notes("nfl")
        except Exception:                                    # noqa: BLE001
            result["line_calibration"] = {}
        result["built_at"] = _dt.datetime.now().isoformat(timespec="seconds")
        # NFL_MODEL §2.3: label the knowledge tier of every reason, so a
        # post-mortem can tell a stale feed from a bad inference. Reads
        # the finished strings and prices nothing.
        from engine.knowledge import stamp as _tier_stamp
        _tier_stamp(result)
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "odds clocks + calibration + tiers", _lap_t)
        # (The matchup scan runs inside `run_slate`, before the Most Likely
        # board — `_scan_first` above.)
        # The live win-probability track, same wiring mlb_build carries
        # (2026-08-18, Ethan: "we should be showing that for ALL live
        # games"). One credit a pull for the whole slate, paid only while
        # a game is actually live; attaching from the on-disk history is
        # free and runs every build.
        try:
            from engine import livelines as _ll
            _live_games = [g for g in result["games"]
                           if (g.get("live") or {}).get("state") == "live"]
            if _live_games and real_odds:
                _n, _note = _ll.pull_and_record("nfl", oddsapi.TEAM_ABBR)
                if _n:
                    print(f"  Live line: {_note}")
            _midnight = _dt.datetime.now().replace(
                hour=0, minute=0, second=0, microsecond=0).timestamp()
            _tracked = _ll.attach(result["games"], "nfl", since=_midnight)
            if _tracked:
                print(f"  Live line: charting {_tracked} game(s)")
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  live line tracking unavailable: {_exc}")
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "live lines", _lap_t)
        # The drive sim rides every priced game: one pass stamps the
        # page's diagnostics panel (g["sim"] — shares and shape, never a
        # pick) and journals the same claims pre-kickoff for the
        # Weeks 1-4 reconciliation. drivesim.ENABLED stays False and
        # nothing here prices.
        try:
            from engine import drivesim
            _sim_recs = drivesim.attach(result.get("games"), "nfl")
            drivesim.journal(_sim_recs)
            if _sim_recs:
                print(f"  Drive sim: {len(_sim_recs)} game(s) replayed — "
                      f"page panels stamped, journal appended.")
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  drive-sim journal skipped: {_exc}")
        # ONE SIMULATOR ON EVERY PAGE (engine/simgameboard.attach_report_sims, 7 December 2026): what the report and
        # the game page say of our simulation is the Sim Games' own (the play-by-play sims a member watches), never
        # the drive sim's above, which keeps its journal; a game the Sim Games have not played says nothing of one.
        try:
            from engine.simgameboard import attach_report_sims as _report_sims
            _sh, _sg = _report_sims(result.get("games"), "nfl")
            print(f"  Sim Games numbers: {_sh} game(s) quote the play-by-play sims"
                  + (f", {_sg} wait for their first" if _sg else ""))
        except Exception as _exc:                             # noqa: BLE001
            for _g in result.get("games") or []:
                if isinstance(_g, dict):
                    _g.pop("sim", None)
            print(f"  ⚠️  Sim Games numbers skipped, no simulation quoted: {_exc}")
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "drive sim", _lap_t)
        # Team shapes — the game page's two-team radar. Percentile ranks
        # over the last RANKABLE season's finals (in August that is last
        # season, and the panel's label says so). Never fatal: a fresh DB
        # ships no shapes and the page keeps its fallback table.
        try:
            from engine import db as _sdb
            from engine import teamshape as _ts
            _sconn = _sdb.connect()
            # args.SEASON, not the calendar year and not args.year —
            # which never existed. argparse defines `season`, so this line
            # raised AttributeError on every NFL build ever run, the broad
            # except below turned it into one warning line, and the radar
            # has therefore never appeared on the board. Found by the
            # Phase 3 rehearsal, 2026-08-20, building real Week 1.
            #
            # The board's own season is the right argument even though
            # today's calendar year would also work in August. A build of
            # `nfl_build.py 2024 5` must rank 2024/2023 shapes, not this
            # year's — the panel describes the teams on THIS board.
            # THIS SEASON AND LAST, BLENDED (Ethan, 2026-09-27: "this
            # chart should now be updated since it says 2025 and we use a
            # mix of 2025 and 2026") — at the matchup scan's own split,
            # new QBs and staff included, so the radar and the ranks agree.
            # latest_shaped_season stays the fallback: a DB with no finals
            # for this season or last ships nothing, as before.
            from engine.teamchange import nfl_changes as _tc
            _shapes = _ts.blended_shapes(_sconn, "nfl", args.season,
                                         _tc(args.season, before_week=args.week))
            if not _shapes:
                _season = _ts.latest_shaped_season(_sconn, "nfl", args.season)
                _shapes = _ts.team_shapes(_sconn, "nfl", _season) if _season else {}
            if _shapes:
                result["team_shapes"] = _shapes
                result["team_shapes_season"] = args.season
                print(f"  Team shapes: {len(_shapes)} team(s), "
                      f"{args.season} blended with {args.season - 1}.")
        except Exception as _exc:                             # noqa: BLE001
            print(f"  ⚠️  team shapes skipped: {_exc}")
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "team shapes", _lap_t)
        # THE OPEN-BET TRACKER. Every board but MLB's lacked one, so this
        # league's Live tab read "No open bets on today's card" whatever the
        # journal held — and the tab's two panels (edge bets, Most Likely bets)
        # were empty here by construction. Same assembly as mlb_build's block,
        # behind one call (engine/livepicks.attach_tracker); a failure lands in
        # the JSON as `live_picks_error`, where the page can see it.
        from engine.livepicks import attach_tracker as _attach_tracker
        _tn = _attach_tracker(result, "nfl")
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "open-bet tracker", _lap_t)
        # THE PICK OF THE DAY, over the likelihood board this build just
        # assembled (engine/potd). One hook, every sport, so the bar
        # cannot drift between leagues; a failure lands in the JSON.
        from engine import potd as _potd
        # THE EXCHANGE'S FAIR BEFORE THE SELECTOR READS THE ROW. Order is
        # load-bearing: `potd.attach` picks off these rows, so a board
        # priced after the pick was chosen would carry exchange numbers
        # and a pick made without them — which looks like nothing wrong.
        from engine import exchangefair as _xf
        print(_xf.attach_to_board(result, "nfl"))
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "exchange fair", _lap_t)
        # EVERY VENUE'S PRICE ON EVERY GAME, and the pregame record of them
        # that `engine/crowdfit` measures (engine/crowd). Never raises.
        from engine import crowd as _crowd
        print(_crowd.attach_to_board(result, "nfl"))
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "crowd", _lap_t)
        # THE OPENING LINES, kept and compared (engine/lineopen) — after the crowd
        # hook, whose money split the against-the-money note reads.
        from engine import lineopen as _lo
        print(_lo.attach_to_board(result, "nfl"))
        _lap_t = _lap("tracker + exchange fair + crowd + openers + splits", "openers", _lap_t)
        # THE PUBLIC BETTING PERCENTAGES (engine/splits): off until the
        # SharpAPI key is set; a paid key on the board, said in the report.
        from engine import splits as _splits
        print(_splits.attach_to_board(result, "nfl"))
        _lap("tracker + exchange fair + crowd + openers + splits", "splits", _lap_t)
        _mem("tracker + exchange fair + crowd + openers + splits", args.memtrace)
        # THE GAME REPORT (engine/gamereport; Ethan, 2026-10-19: "a full
        # layed out detailed explanation for every nfl game just like how
        # the report is. Obv keep out the prop picks"). Last of the game
        # hooks, because its market section reads the crowd, the opener and
        # the sim; the defence-vs-position ratings are the slate's own, the
        # ones every prop was priced against. ITS PARTS (2026-11-10): 14
        # seconds at 00:07 on 10 November, 23 at 00:31, none of them named.
        _lap_t = _now()
        from engine import gamereport as _greport
        # THE REFEREE BEFORE KICKOFF (engine/nflrefs): stamped on each game
        # once a source names him, for the report's "Before kickoff".
        from engine import nflrefs as _nflrefs
        print(f"  {_nflrefs.attach(result, args.season, args.week)}")
        _lap_t = _lap("referees + game reports + pick of the day", "referees", _lap_t)
        _allowed = {t: getattr(getattr(tm, "defense", None), "ratings", None) or {}
                    for t, tm in (getattr(slate, "teams", None) or {}).items()}
        print(f"  {_greport.attach(result, allowed=_allowed, season=args.season, out=args.out)}")
        _lap_t = _lap("referees + game reports + pick of the day", "game reports", _lap_t)
        _pn = _potd.attach(result, "nfl")
        if _pn:
            print(_pn)
        if _tn:
            print(f"Open-bet tracker: {_tn}")
        _lap("referees + game reports + pick of the day", "pick of the day", _lap_t)
        _mem("referees + game reports + pick of the day", args.memtrace)
        # THE WRITE STAGE'S PARTS (2026-11-09): 35 seconds at 00:51 on 9
        # November, 19 at 23:21 the night before.
        _lap_t = _now()
        from engine import gate
        from engine import ledger as _led
        # THE DAY'S CLAIM OUTRANKS TONIGHT'S BOARD. `potd.build` above
        # chose from the rows on the board just now; if this sport already
        # locked a Pick of the Day today, that one is the day's pick and
        # this puts it back. Read-only, never fatal, and a no-op until a
        # lock exists — see `ledger.relock_potd` and `potd.relock`.
        #
        # IT RUNS BEFORE PUBLISH BECAUSE THE FILE IS THE CARD. The journal
        # is opened further down, long after the board has been written,
        # so a swap made there would never reach the page — which is how
        # the MLB card spent 2026-09-15 showing a below-bar lean while the
        # record held a pick made that morning.
        result["pick_of_the_day"] = _led.relock_potd(
            result.get("pick_of_the_day") or {}, result.get("most_likely") or [])
        _lap_t = _lap("write the board", "relock pick of the day", _lap_t)
        gate.publish(result, args.out)
        _lap_t = _lap("write the board", "publish", _lap_t)
        print(f"\nWrote {args.out}")
        # The light copy the Home page draws first (engine/lightboard),
        # published the same way so the paywall strips the same keys.
        try:
            from engine import lightboard
            _, _lfull = gate.publish(lightboard.light(result, "nfl"), lightboard.light_path(args.out))
            print(lightboard.report(gate.board_source(args.out), _lfull))
        except Exception as _lexc:                            # noqa: BLE001
            print(f"⚠️  Light board skipped: {_lexc}")
        _lap("write the board", "light board", _lap_t)
        _mem("write the board", args.memtrace)
        # THE PLAYOFF RACE (engine/nflrace; Ethan, 2026-11-03: "do all of
        # them"), off the futures board's ratings and the season's schedule.
        # Its own file and its own failure line: a race that cannot be run
        # never costs the board.
        try:
            import datetime as _rdt
            from pathlib import Path as _RPath
            from engine import nflrace as _race
            print(f"  {_race.publish(_rdt.date.today(), out_path=str(_RPath(args.out).with_name('nfl_race.json')))}")
        except Exception as _rx:                              # noqa: BLE001
            print(f"  ⚠️  NFL playoff race skipped: {type(_rx).__name__}: {_rx}")
        _mem("playoff race", args.memtrace)

    # Learning engine: journal real-priced picks; settle any whose results
    # have been ingested since. Proxy lines are never journaled.
    if real_odds:
        try:
            from engine import ledger
            from engine.db import connect as hist_connect
            lconn = ledger.connect()
            logged = ledger.log_recommendations(lconn, result)
            # The TD long-shot board journals to its own bucket, same as
            # MLB's home runs: measured in public, never in the headline
            # record. `sport` is stamped explicitly — log_longshots
            # defaults to "mlb", and run_slate's payload carries no
            # sport key to correct it.
            ls_logged = ledger.log_longshots(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "long_shots": result.get("long_shots") or []})
            if ls_logged:
                print(f"Long shots: {ls_logged} first-touchdown pick(s) journaled.")
            # The props this board priced and did not post, on paper (ledger.log_prop_near_misses, step AJN).
            _nm_n = ledger.log_prop_near_misses(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "recommendations": result.get("recommendations") or []})
            if _nm_n:
                print(f"Looser-gates book: {_nm_n} near-miss prop(s) journaled on paper.")
            # THE LIKELIHOOD BOARD, to its own bucket. Ethan, 2026-08-30:
            # "which bets do we trust more as now its confusing. also
            # which ones are we recording?" The answer was that we
            # recorded the board built on the signal that measures as
            # noise and recorded nothing from the board built on the two
            # that measure well. Same shape as the long shots above —
            # flat stake, zero dollars, never the headline record — so
            # that in a few weeks the ledger rather than an AUC says
            # which board to trust.
            ml_logged = ledger.log_most_likely(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "most_likely": result.get("most_likely") or []})
            # AND THE PICK OF THE DAY, to its own book. Refuses a row the
            # selector flagged below its bar, refuses a second pick on a day
            # that already has one, and refuses a game under way — see
            # `ledger.log_pick_of_the_day`.
            potd_n = ledger.log_pick_of_the_day(
                lconn, result.get("pick_of_the_day") or {})
            if potd_n:
                print("Pick of the Day: recorded.")
            if ml_logged:
                print(f"Most likely: {ml_logged} row(s) journaled.")
            # THE TOUCHDOWN SCENARIOS, on paper under their own bucket, so
            # in a few weeks the record says how a matchup-built scorer
            # does (engine/tdscenarios; Ethan, 2026-09-26).
            sc_logged = ledger.log_most_likely(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "most_likely": result.get("td_scenarios") or []},
                category="td_scenario", grade_label="Scenario")
            if sc_logged:
                print(f"Touchdown scenarios: {sc_logged} row(s) journaled on paper.")
            # THE MATCHUP PICKS, touchdowns and yards-and-catches each in
            # their own paper bucket (engine/matchpicks; Ethan, 2026-09-26).
            from engine.matchpicks import journal_rows as _mp_rows
            for _kind, _cat, _label in (("td", "matchup_td", "Matchup"), ("prop", "matchup_prop", "Matchup")):
                _n = ledger.log_most_likely(
                    lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                            "most_likely": _mp_rows(result.get("matchup_picks"), _kind)},
                    depth=None, category=_cat, grade_label=_label)
                if _n:
                    print(f"Matchup picks ({_kind}): {_n} row(s) journaled on paper.")
            # THE BOLD ROWS (engine/boldcheck): far from the books, checked
            # and found real — shown on Most Likely, on paper here. The ones
            # the board held back on paper too (step AEE, `bold_rows`).
            from engine.likelyboard import bold_rows as _lb_bold_rows
            _n = ledger.log_most_likely(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "most_likely": _lb_bold_rows(result)},
                depth=None, category="bold", grade_label="Bold")
            if _n:
                print(f"Bolder than the books: {_n} row(s) journaled on paper.")
            # WHERE WE DISAGREE WITH THE MARKET (engine/gameplan): the rows
            # the credibility guard refused, on paper under `plan_gap` at
            # our RAW chance — so the record, not an argument, says whether
            # a big disagreement with the books ever pays (2026-09-27).
            from engine.gameplan import journal_rows as _gap_rows
            _n = ledger.log_most_likely(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "most_likely": _gap_rows(result.get("game_plans"))},
                depth=None, category="plan_gap", grade_label="Gap")
            if _n:
                print(f"Market gaps: {_n} row(s) journaled on paper.")
            # THE ONE BOARD, per tier, on paper (engine/likelyboard): the
            # tier a pick went up at is its grade, so the record can say
            # whether Top really hits more than Worth a look.
            from engine.likelyboard import journal_rows as _lb_rows, TIERS as _LB_TIERS
            for _tier, _label in _LB_TIERS:
                _n = ledger.log_most_likely(
                    lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                            "most_likely": _lb_rows(result.get("likely_board"), _tier)},
                    depth=None, category="board", grade_label=_label)
                if _n:
                    print(f"Most Likely board ({_label}): {_n} row(s) journaled on paper.")
            from engine.likelyboard import journal_held as _lb_held
            _n = _lb_held(lconn, result, "nfl", result.get("date", ""))
            if _n:
                print(f"Most Likely board (held back): {_n} row(s) journaled on paper.")
            # THE AUDIT'S SHADOW BOOK (engine/shadowbook): the gap log and the Likely Pick of the Day, in their own
            # file beside the journal, so nothing shown, staked or fitted reads them.
            from engine import shadowbook as _shadow
            _sh_said = _shadow.say(_shadow.journal(result, "nfl", result.get("date", "")))
            if _sh_said:
                print(_sh_said)
            # Yardage-market flags settle from the weekly stats that
            # maintenance ingests daily in season (Aug–Feb).
            #
            # `sport` STAMPED, like the two calls above it. This passed
            # the raw payload, which carries a date and no sport key, and
            # `log_stale_flags` defaulted to "mlb" — so every NFL flag was
            # journalled as a baseball bet and could never settle. 107 of
            # them were open on the droplet when it was found
            # (2026-09-10). The function now refuses a payload that does
            # not name its league rather than guessing one.
            st_logged = ledger.log_stale_flags(
                lconn, {"sport": "nfl", "date": result.get("date", ""), "games": result.get("games") or [],
                        "market_scan": result.get("market_scan") or {}})
            # The settle and the record's export get their own mark: they
            # read every odds snapshot the open bets ask about, and this is
            # the stage the 600-second limit was cutting (2026-10-15).
            _mem("journal", args.memtrace)
            settled = ledger.settle_and_export(lconn, hist_connect(), sport="nfl")
            if logged or st_logged or settled:
                print(f"Journal: {logged} new pick(s) + {st_logged} stale "
                      f"flag(s) logged, {settled} settled — see the Record "
                      f"tab or `python3 ledger.py report`")
        except Exception as exc:
            print(f"⚠️  Bet journal skipped: {exc}")

    # LAST, so the numbers cover the whole run including the write and the
    # journal — the stages that finished after `pipeline` and are just as
    # able to spend a hundred megabytes as the ones before it.
    _mem("write + journal", args.memtrace)
    if args.memtrace:
        _mem_report()


if __name__ == "__main__":
    try:
        main()
    finally:
        # The journals the inventions' readings left running (engine/ideas
        # BACKGROUND_JOURNALS) end with the build, and say their seconds.
        from engine import ideas as _ideas_end
        _ideas_end.finish_journals()
