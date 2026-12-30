"""Ranking AUC per (sport, market) — measured where the logs are, then adopted.

Ethan, 2026-08-31: "We should have a most likely page for every sport…
We should dive deeper into getting the most likely page for MLB set up."

THE RULE THE NFL BOARD WAS BUILT UNDER APPLIES: a market appears on the
likelihood board only after it has been SHOWN to rank (`likely.RANK_AUC`
— "a market with no measurement does not appear"). The NFL's numbers
were measured by hand on 2026-08-30 and shipped as constants. That does
not scale to a second sport, and it cannot run on the dev box at all:
the MLB logs live only on the droplet, so a hand-measured constant would
be a number typed from memory about a database the typist cannot see.

So the measurement is a fitter like the calibrations are: walk the
sport's own ingested logs forward, score each market's probabilities as
a RANKING (AUC — the probability a cleared-line row was ranked above an
uncleared one), and persist to the models dir. `likely.rank_auc` reads
this store first, so a market turns its shelf on BY ITSELF on the box
that measured it — and turns it off again if a refit lands under the
bar. Nothing is ever claimed that this box has not measured.

AUC AND NOT BRIER, deliberately: the likelihood board sorts, and sorting
survives any monotone miscalibration. rush_yds ranks at 0.76 while being
unbettable — the two abilities are separate and this measures only the
one the board uses.

Weekly in a process of its own (`weekly`; engine/maintenance.SCOUTS starts
it once Wednesday's deep refit has ended), plus a bootstrap on a box whose
store is empty — the same "fit it now, not on Wednesday" precedent the CFB
touchdown backfill set. Standard library only.

    python3 -m engine.rankfit                # the weekly run
    python3 -m engine.rankfit measure nhl    # one league, now
"""

from __future__ import annotations

import datetime as _dt
import json
import os
from pathlib import Path

from . import modelstate as _modelstate

STORE = Path(_modelstate.path("rank_auc.json"))

#: Settled walk-forward pairs before a market's AUC is worth storing.
#: An AUC on a few hundred pairs swings whole points between refits, and
#: a shelf that flickers on and off teaches readers to ignore it.
MIN_PAIRS = 2_000

#: The markets each sport's likelihood board would rank, if measurement
#: allows. Matching `calibrate.SPORT_MARKETS` where both exist.
#:
#: COLLEGE FOOTBALL JOINED 2026-09-03, and it is the reason this table is
#: worth reading twice. Ethan, twice on 2026-09-02: "make sure everything
#: I'm telling you to do for NFL is also being implemented for college
#: football because I'm still not seeing any props for college football."
#: College had no yardage market at all — not a broken one, an absent one.
#:
#: The question that had to be answered before adding a line here was
#: whether college needs its OWN projection or can walk the shared one.
#: It can walk the shared one, and the reason is structural rather than
#: hopeful: `logwalk.walk` hands every non-MLB sport to the same generic
#: chain, `projection.build_projection` takes `sport` only to KEY its
#: self-tuning stores (formfit/playerfit), and `betting.evaluate_prop`
#: already reads "cfb" as football for weather and fatigue. Nothing in
#: that path is nflverse-shaped. So college gets the NFL's MODEL and its
#: own MEASUREMENT — which is the entire point, and the opposite of what
#: happened to the touchdown board, where `likely.CFB_TD_AUC` had to be
#: un-borrowed from the NFL's 0.721 after the college board wore a number
#: measured on somebody else's football.
#:
#: NFL is deliberately NOT here: its five markets are hand-measured
#: constants in `likely.RANK_AUC`, and a store entry would silently
#: override them. That is a separate decision from this one.
#: OUTS RECORDED joined 2026-09-15. It has been bought, projected, priced
#: and ingested since the pitcher stack shipped (tests/test_outs_market),
#: and it was in every table but this one — so nothing ever measured it
#: and the Most Likely board could never carry it. Ethan, the same day:
#: "There is no money lines or pitchers props or game totals ... we need
#: to scan ALL props available." Measured like the rest; the shelf opens
#: only if the walk clears the floor on 2,000 pairs.
#: BASKETBALL'S SUMS AND COUNTS joined 2026-10-14. PRA was on this table
#: from the start and the walk never once measured it: no ingest stores a
#: sum, so `load_entries` found no rows and the shelf could never open —
#: nor for the NBA's two-stat combos bought on 10-13. The walk adds the
#: parts up now (`db.hoops_entries`). Steals, blocks and turnovers are
#: stored rows and walk as they are. Each opens only above the floor on
#: 2,000 pairs, as every market before them.
#:
#: AND BASKETBALL WALKS ITS OWN MODEL, the same day — the reason hockey
#: does (below): `logwalk.walk` used to hand the NBA and the WNBA to the
#: football chain, so every basketball AUC in this store measured a model
#: no basketball board runs. It walks the board's minutes × rate
#: projection now (`hoopsreplay.walk`), against the same floor.
MARKETS = {
    "mlb": ("hits", "total_bases", "home_runs", "strikeouts", "outs"),
    "nba": ("pts", "reb", "ast", "fg3m", "pra", "pts_reb", "pts_ast", "reb_ast", "stl", "blk", "tov"),
    "wnba": ("pts", "reb", "ast", "fg3m", "pra"),
    "cbb": ("pts", "reb", "ast", "fg3m", "pra"),
    # THE VOLUME MARKETS joined 2026-10-05 (engine/cfb/props.MARKETS says
    # why); the walk measures them on this box's logs and the shelf opens
    # only above the floor, as for the four before them.
    "cfb": ("pass_yds", "rush_yds", "rec_yds", "receptions", "pass_att", "pass_cmp", "rush_att",
            # Interceptions (2026-10-05): the walk carries the attempts and
            # the opponent (logwalk.load_entries), so this is the board's
            # own number being measured, not a form blend's.
            "pass_int"),
    # HOCKEY (2026-10-03) walks its OWN model (engine/nhl/backtest) — a
    # per-60 rate times ice time is not the football chain logwalk hands
    # every other sport, so the branch in `measure` sends it there.
    "nhl": ("sog", "points", "assists", "goals", "blocks", "anytime_goal", "saves"),
}


def auc(pairs) -> float | None:
    """Mann-Whitney AUC of ``[(prob, outcome)]`` — ties share credit."""
    pos = sorted(float(p) for p, o in pairs if o)
    neg = sorted(float(p) for p, o in pairs if not o)
    if not pos or not neg:
        return None
    # Rank-sum over the merged list, O(n log n) — 100k pairs is fine.
    import bisect
    wins = 0.0
    for p in pos:
        lo = bisect.bisect_left(neg, p)
        hi = bisect.bisect_right(neg, p)
        wins += lo + 0.5 * (hi - lo)
    return wins / (len(pos) * len(neg))


def load(path: Path | str = STORE) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(store: dict, path: Path | str = STORE) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(store, indent=1))
    os.replace(tmp, path)


def put(measured: dict, retired=(), path: Path | str = STORE) -> None:
    """Write these markets into the store as it stands NOW, and take ``retired`` out of it. A league's walk takes
    minutes and the weekly run is its own process, so what somebody else measured meanwhile must survive the write."""
    store = load(path)
    store.update(measured)
    for key in retired:
        store.pop(key, None)
    _save(store, path)


def rank_auc(sport: str, market: str, store: dict | None = None):
    """The measured AUC for this market on THIS box, or None."""
    got = (store if store is not None else load()).get(f"{sport}:{market}")
    return got.get("auc") if got else None


def _park_context():
    """``game_for_index`` for the MLB walk: each historical game in the
    ballpark it was actually played in, named by the log's own
    team/opponent/home columns — static factors, so nothing the walk
    sees postdates the game it is predicting."""
    from .mlb.models import MLBGame
    from .mlb.parks import park_of_game

    def game_for_index(e, i):
        def at(key):
            lst = e.get(key) or []
            return lst[i] if i < len(lst) else ""
        team, opp = at("teams"), at("opps")
        home = bool(at("homes"))
        park = park_of_game(team, opp, home)
        return MLBGame(home=(team if home else opp),
                       away=(opp if home else team),
                       park=park.key if park else "generic")
    return game_for_index


def context_report(conn, sport: str = "mlb", markets=None,
                   log=print) -> list[str]:
    """Baseline vs park-context ranking AUC, per market — the A/B.

    The standing finding this answers: the walk replays history in a
    NEUTRAL stadium, so the venue layer the handicapping script wired
    into the live model is invisible to the rank store's numbers. This
    runs each market twice — neutral, then with every game in its real
    ballpark — and prints both AUCs side by side. It writes NOTHING:
    adoption (making the context walk the store's standard) is a
    decision for whoever reads the deltas, not a side effect of
    measuring them. MLB only — it is the sport whose logs carry venue
    context and whose engine prices it.
    """
    if sport != "mlb":
        return [f"context report: no venue-aware walk for {sport}"]
    from . import calibrate as _cal
    from . import db as _db
    from .logwalk import walk

    lines: list[str] = []
    gfi = _park_context()
    for market in markets or MARKETS.get(sport, ()):
        key = f"{sport}:{market}"
        try:
            entries = _db.entries_for_market(conn, sport, market)
            if not entries:
                lines.append(f"context {key}: no ingested logs")
                continue
            with _cal.disabled():
                base = walk(sport, entries, market)
                ctx = walk(sport, entries, market, game_for_index=gfi)
            a, b = auc(base.pairs), auc(ctx.pairs)
        except Exception as exc:                          # noqa: BLE001
            lines.append(f"context {key}: walk failed — {exc}")
            continue
        if a is None or b is None or len(base.pairs) < MIN_PAIRS:
            lines.append(f"context {key}: too thin to compare "
                         f"({len(base.pairs):,} pairs)")
            continue
        word = ("park context RANKS BETTER" if b > a + 0.002
                else "park context ranks worse" if b < a - 0.002
                else "no measurable difference")
        lines.append(f"context {key}: neutral {a:.4f} → in-park {b:.4f} "
                     f"({(b - a) * 100:+.2f} pts on {len(ctx.pairs):,} "
                     f"pairs) — {word}")
    for ln in lines:
        log(f"  {ln}")
    return lines


def measure(conn, sport: str, markets=None, log=print,
            path: Path | str = STORE) -> list[str]:
    """Walk each market forward, store what the sample supports.

    A market under MIN_PAIRS is REMOVED from the store rather than left
    at its old value: a number measured on data this box no longer holds
    is a number nobody can re-derive, and the shelf it kept open would
    outlive its evidence.
    """
    from . import calibrate as _cal
    from .logwalk import walk, load_entries

    lines: list[str] = []
    store = load(path)
    measured: dict = {}
    retired: list = []
    _nhl_players = None          # every NHL game, read once for all markets
    for market in markets or MARKETS.get(sport, ()):
        key = f"{sport}:{market}"
        try:
            if sport == "nhl":
                from .nhl import backtest as _nhl_bt
                if _nhl_players is None:
                    # This season and last: two seasons is ~100,000 pairs a
                    # market, far past MIN_PAIRS, and holding every stored
                    # season in memory at once is not a cost a one-core
                    # droplet should pay for no gain in the measurement.
                    from .seasons import recent_seasons
                    _nhl_players = _nhl_bt._all_games(
                        conn, seasons=recent_seasons("nhl", _dt.date.today().isoformat()))
                if not _nhl_players:
                    lines.append(f"rank fit {key}: no ingested logs")
                    continue
                with _cal.disabled():
                    pairs = _nhl_bt.walk(conn, market, players=_nhl_players).pairs
            else:
                entries = load_entries(conn, sport, market)
                if not entries:
                    lines.append(f"rank fit {key}: no ingested logs")
                    continue
                # Raw probabilities: a monotone calibration cannot change an
                # AUC, and fitting on corrected output would re-measure the
                # store's own influence — same reason calibrate.fit_market
                # walks with the correction off.
                with _cal.disabled():
                    report = walk(sport, entries, market)
                pairs = report.pairs
        except Exception as exc:                          # noqa: BLE001
            lines.append(f"rank fit {key}: walk failed — {exc}")
            continue
        if len(pairs) < MIN_PAIRS:
            if key in store:
                retired.append(key)
                lines.append(f"rank fit {key}: only {len(pairs):,} pairs — "
                             f"measurement RETIRED (needs {MIN_PAIRS:,})")
            else:
                lines.append(f"rank fit {key}: {len(pairs):,} pairs — needs "
                             f"{MIN_PAIRS:,} before it can claim to rank")
            continue
        got = auc(pairs)
        if got is None:
            lines.append(f"rank fit {key}: one-sided outcomes — no AUC")
            continue
        measured[key] = {"auc": round(got, 4), "n": len(pairs),
                         "fitted_at": _dt.date.today().isoformat()}
        from .likely import MIN_RANK_AUC
        word = ("on the board" if got >= MIN_RANK_AUC
                else f"UNDER the {MIN_RANK_AUC} floor — stays off the board")
        lines.append(f"rank fit {key}: AUC {got:.4f} on {len(pairs):,} "
                     f"pairs — {word}")
    if measured or retired:
        put(measured, retired, path)
    for ln in lines:
        log(f"  {ln}")
    return lines


#: WEDNESDAY'S RUN HAS A PROCESS OF ITS OWN (30 December 2026). It was a step of the daily upkeep, inside the web
#: server and beside the deep refit whose fits it should be measuring. The attempt is marked before the work, so an app
#: restarted in the middle of it measured nothing more that week: on 30 December the refit had begun at 1:11 AM, the
#: walks were going at 1:15 and the morning's update restarted the app at 1:50. Now the updater waits for it, as it does
#: for the other weekly jobs.
LEAGUES = ("mlb", "wnba", "nba", "cfb", "nhl", "cbb")
#: The leagues whose game lines are ranked too (engine/gamerank).
GAME_LEAGUES = ("mlb", "nfl", "cfb")


def turns(store: dict) -> list[str]:
    """LEAGUES, the one whose measurement is oldest first. A weekly job is cut off after an hour
    (maintenance.WEEKLY_JOB_TIMEOUT_S) and each league is saved as it is measured, so whatever one Wednesday did not
    reach stands first on the next."""
    def oldest(sport):
        days = [str(e.get("fitted_at") or "") for k, e in store.items()
                if k.startswith(f"{sport}:") and isinstance(e, dict) and e.get("kind") != "game"]
        return min(days) if days else ""
    return sorted(LEAGUES, key=oldest)


def weekly(conn, log=print, path: Path | str = STORE) -> list[str]:
    """Every league's markets, then the game lines, then the ballpark comparison, which writes nothing and so goes
    last. One league's failure is one league's: until 2026-09-15 a walk that raised skipped every league after it and
    the game lines, and the MLB moneyline's shelf hangs on those."""
    lost: list[str] = []
    for sport in turns(load(path)):
        try:
            measure(conn, sport, log=log, path=path)
        except Exception as exc:                          # noqa: BLE001
            lost.append(sport)
            log(f"  ⚠️  rank fit {sport} skipped: {exc}")
    from .gamerank import measure_and_store
    for sport in GAME_LEAGUES:
        try:
            measure_and_store(conn, sport, log=log, path=path)
        except Exception as exc:                          # noqa: BLE001
            lost.append(f"{sport} game lines")
            log(f"  ⚠️  game rank {sport} skipped: {exc}")
    # THE PARK A/B, ANSWERED WHERE THE LOGS ARE. The standing finding (2026-08-31): the walk replays history in a
    # neutral stadium, so the venue layer the MLB handicapping script wired in is invisible to the store's AUCs.
    # Adopting it is a decision for whoever reads the two numbers.
    try:
        context_report(conn, "mlb", log=log)
    except Exception as exc:                              # noqa: BLE001
        log(f"  ⚠️  park A/B report skipped: {exc}")
    return lost


def last_word(store: dict, lost=(), day: str | None = None) -> str:
    """The run's last line, which the heartbeat and the owner's desk show: what was measured, and what is under the bar."""
    from .likely import MIN_RANK_AUC
    day = day or _dt.date.today().isoformat()
    today = {k: e for k, e in store.items() if isinstance(e, dict) and e.get("fitted_at") == day}
    under = sorted(k.replace(":", " ") for k, e in today.items() if float(e.get("auc") or 0) < MIN_RANK_AUC)
    said = f"ranks: {len(today)} markets measured"
    if lost:
        said += f"; not measured: {', '.join(lost)}"
    return said + f"; under {MIN_RANK_AUC:g}: " + (", ".join(under) or "none")


def main(argv=None) -> int:
    import sys
    asked = list(sys.argv[1:] if argv is None else argv)
    if asked[:1] == ["measure"]:
        asked = asked[1:] or ["?"]
    if any(a not in MARKETS for a in asked):
        print(f"python3 -m engine.rankfit [measure LEAGUE …], the leagues: {', '.join(sorted(MARKETS))}")
        return 2
    from . import db
    conn = db.connect()
    lost: list[str] = []
    try:
        if asked:
            for sport in asked:
                measure(conn, sport)
        else:
            lost = weekly(conn)
    finally:
        conn.close()
    print(last_word(load(), lost))
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
