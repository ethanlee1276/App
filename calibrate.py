#!/usr/bin/env python3
"""Fit the model's probability calibration from real settled outcomes.

    python3 calibrate.py --from-db data/history.db                 # all markets
    python3 calibrate.py --from-db data/history.db --market hits   # just one
    python3 calibrate.py --show                                    # what's fitted now

Calibration is the part of "does this model have an edge" that can be checked
with **outcomes alone** — it needs no historical sportsbook prices. It asks: when
the model says 60%, does it actually hit 60%? If not, every edge it reports is
wrong by that gap and the stakes are wrong with it.

This walks the history DB forward (projecting each game only from earlier
games), compares predictions to what really happened, fits a temperature
correction per market, and saves it to data/models/calibration.json. The betting
engine picks it up automatically on the next run.

EACH MARKET IS SAVED THE MOMENT IT IS FITTED, THE OLDEST FIRST (29 December
2026). A sport's markets were one save at the end, and the weekly refit stops a
fitter at 45 minutes (engine/deepfit.TIMEOUT_S). The NBA's eleven markets and
college basketball's five take longer than that on the box: their refits of 24
and 25 December ended with no calibration written, and college rebounds stood at
29 November. Each market is its own walk of the model's raw chances, so saving
one early changes no number another one fits. With the oldest first, a run that
is cut off has refreshed the markets that needed it most.

Ingest real history first, e.g.:
    python3 ingest.py mlb --from 2026-04-01 --to 2026-07-01
"""

from __future__ import annotations

import argparse
import datetime as _dt

from engine import calibrate as cal
from engine import db as _db
from engine.logwalk import HOOPS, walk
from engine.mlb.models import MARKET_LABELS as _MLB_LABELS
from engine.models import MARKET_LABELS as _GEN_LABELS

MARKET_LABELS = {**_GEN_LABELS, **_MLB_LABELS}
SPORT_MARKETS = {
    "mlb": ["total_bases", "hits", "home_runs", "strikeouts"],
    "nfl": ["pass_yds", "rush_yds", "rec_yds", "receptions"],
    # College, added 2026-09-04 — 237,242 ingested player-log rows and a
    # board that prices these four through the shared engine. See
    # formfit.SPORT_MARKETS for the premise this corrects and what it
    # cost. UFC stays out: no game logs to walk.
    "cfb": ["pass_yds", "rush_yds", "rec_yds", "receptions",
            "pass_att", "pass_cmp", "rush_att", "pass_int"],      # the volume markets, 2026-10-05
    # Hoops props go through their own pricing machinery but land in the
    # SAME history table, keyed (sport, market) — so the deep fit works
    # here the moment game logs are ingested. It was never wired up, which
    # is why `--learning` showed zeros for both: `--sport` validates
    # against this dict, so nba was not even a legal value to type.
    #
    # ON THE BOARD'S OWN MODEL since 2026-10-14 (Ethan: "Ya do the self
    # tuneung"). The walk used to price basketball through the football
    # chain, so the correction stored here was measured on a model no
    # basketball board runs; `logwalk.walk` hands it to the board's
    # minutes × rate projection now (engine/hoopsreplay.walk), and PRA,
    # the two-stat combos and steals, blocks and turnovers are walked from
    # the parts and rows the ingest stores (`db.hoops_entries`). The WNBA
    # board prices the first five only.
    "nba": ["pts", "reb", "ast", "fg3m", "pra",
            "pts_reb", "pts_ast", "reb_ast", "stl", "blk", "tov"],
    "wnba": ["pts", "reb", "ast", "fg3m", "pra"],
    # Men's college basketball (2026-11-13): the five markets its board
    # prices, walked on its own model (`hoops.CBB`, engine/hoopsreplay).
    "cbb": ["pts", "reb", "ast", "fg3m", "pra"],
    # COLLEGE JOINED 2026-09-04, and the line it replaces was true when
    # it was written: college was priced at game level only, with no
    # player props for a fitter to walk. It has both now —
    # `engine/cfb/props.py` builds the props and the ingest holds 62,752
    # receiving-yard and 47,926 rushing-yard player-games — so the fit
    # this table was refusing to offer is one that runs.
    #
    # IT WAS NOT A HARMLESS OMISSION. `--sport` validates against this
    # dict, so cfb was not a legal value to type and no fitter could
    # reach it; `calibrate.correction_for("cfb", "rush_yds")` therefore
    # returned the neutral (1.0, 0.0) on every college prop the board
    # priced. The first live college board showed what that costs: the
    # model claimed 63% on an under where 4,852 comparable settled spots
    # went 80%, and the edges that produced (0.10-0.17) sailed past
    # MAX_CREDIBLE_EDGE, so every one of the 22 priced props was refused
    # as not credible. An uncalibrated market does not merely price
    # badly — it prices itself off the board.
    #
    # The same shape of gap `engine.rankfit.MARKETS` had, found the same
    # way, and closed the same way: measured on college's own logs.
    # (The entry itself is the "cfb" line above; a second copy of the key
    # here silently overrode it — found by the site audit, 2026-09-24.)
    # UFC stays absent: it has no game logs at all, so it learns from the
    # journal only and listing it would offer a fit that can never run.
}
MLB_MARKETS = SPORT_MARKETS["mlb"]        # kept for older callers


def _count_share(sport: str, market: str) -> float:
    """The share of the fitted spread this sport's walk priced ``market``'s count curve at, or 0.0 (step AKN)."""
    if sport not in HOOPS:
        return 0.0
    try:
        from engine.hoops import for_league
        from engine.nba.prob import count_share
        return float(count_share(market, for_league(sport)) or 0.0)
    except Exception:                                    # noqa: BLE001 — a stamp never stops a fit
        return 0.0


def _oldest_first(sport: str, markets: list, stored: dict) -> list:
    """``markets``, the one whose stored calibration is oldest first (one never fitted before them all; the table's
    order between equals). A market the books' own lines have the last word on (`cal.BASIS_BOOK`, engine/propcal)
    comes after the rest: `cal.save` never writes this fit over that one."""
    def key(m):
        e = stored.get(f"{sport}:{m}")
        e = e if isinstance(e, dict) else {}
        return e.get("basis") == cal.BASIS_BOOK, str(e.get("fitted_at") or "")[:10]
    return sorted(markets, key=key)


def fit_market(conn, market: str, min_history, min_samples: int,
               sport: str = "mlb"):
    from engine.logwalk import load_entries
    entries = load_entries(conn, sport, market,
                           min_games=(min_history or (8 if sport == "mlb" else 4)) + 2)
    if not entries:
        return None, "no player history in the DB for this market"
    # Fit on the model's RAW probabilities. With the existing calibration still
    # applied, each run would learn a correction for already-corrected input and
    # then apply it to raw input, compounding every time it's re-run.
    # The basketball walk prices the alternate rungs too, for their own key
    # (`calibrate.LADDER`); only this fit asks for them.
    rungs = {"ladder": True} if sport in HOOPS else {}
    with cal.disabled():
        report = walk(sport, entries, market, min_history=min_history, **rungs)
    if not report.pairs:
        return None, "no settled predictions (need more games per player)"
    c = cal.fit(report.pairs, sport=sport, market=market, min_samples=min_samples)
    return (c, report), None


def main() -> None:
    ap = argparse.ArgumentParser(description="Fit probability calibration from real outcomes.")
    ap.add_argument("--from-db", dest="db", default=str(_db.DEFAULT_DB),
                    help="history DB to learn from (default: data/history.db)")
    ap.add_argument("--sport", default="mlb", choices=sorted(SPORT_MARKETS),
                    help="which sport to fit (default: mlb)")
    ap.add_argument("--market", default=None, help="fit a single market only")
    ap.add_argument("--min-history", type=int, default=None,
                    help="games of history before a player is projected "
                         "(default: the sport's own floor)")
    ap.add_argument("--min-samples", type=int, default=200,
                    help="settled props required before a correction is trusted")
    ap.add_argument("--save-at-end", action="store_true",
                    help="save every market together once the last is fitted, not each as it is (the weekly refit asks "
                         "for it while it fits on a curve the board is not on yet)")
    ap.add_argument("--show", action="store_true", help="print the current calibration and exit")
    args = ap.parse_args()

    if args.show:
        current = cal.load()
        if not current:
            print("No calibration fitted yet — the model runs uncorrected.")
        else:
            print("Fitted calibration:")
            for key, t in sorted(current.items()):
                print(f"  {key:28} T = {t}")
        return

    conn = _db.connect(args.db)
    sport = args.sport
    markets = [args.market] if args.market else _oldest_first(sport, SPORT_MARKETS[sport],
                                                              cal.read_store(cal.DEFAULT_PATH))

    fitted: dict[str, cal.Calibration] = {}
    path = cal.DEFAULT_PATH
    print(f"Fitting {sport} calibration from {args.db}\n")
    for market in markets:
        label = MARKET_LABELS.get(market, market)
        got, err = fit_market(conn, market, args.min_history,
                              args.min_samples, sport=sport)
        if err:
            print(f"  {label:16} skipped — {err}")
            continue
        c, _report = got
        # Stamp who fitted this and when. The journal fitter reads the basis
        # to decide what it may refit, and an unstamped entry is treated as
        # this fitter's — correct for the ones already on disk, but only a
        # stamp makes it true rather than assumed.
        c.basis = cal.BASIS_HISTORY
        c.fitted_at = _dt.date.today().isoformat()
        # Which count curve the walk priced (step AKN): the board's count switch follows only a store that says so.
        c.count_share = _count_share(sport, market)
        mine = {f"{sport}:{market}": c}
        # Said once it is saved: a run that is stopped leaves this output behind, and the weekly refit reads it.
        said = [f"  {label:16} {c.samples:>5} settled   "
                f"Brier {c.brier_before:.4f} → {c.brier_after:.4f}   "
                f"T = {c.temperature}  bias = {c.intercept:+.2f}"]
        if c.samples < args.min_samples:
            said.append(f"  {'':16} (under {args.min_samples} samples — left uncorrected)")
        else:
            said.append(f"  {'':16} {c.verdict}")
            if c.bias_note:
                said.append(f"  {'':16} {c.bias_note}")
            if c.at_boundary:
                said.append(f"  {'':16} ⚠️  fit hit the edge of the search range — treat "
                            f"this market's model as unreliable, not merely miscalibrated")
        # THE LADDER'S OWN KEY (2026-11-04, basketball): the walk priced
        # each game at rungs a curve-width and a half either side as well
        # (`hoopsreplay.walk`'s ladder_pairs), and those fit the
        # temperature the board's alternate rungs use — see
        # `calibrate.LADDER`. Stored only past the same sample floor: a
        # rung with no ladder key takes its market's own correction, and
        # an under-sampled fit would otherwise replace that with nothing.
        # A fit that finds no correction worth making IS stored: it says
        # the rungs price best raw, which is not what the near-line
        # temperature would do to them.
        ladder = getattr(_report, "ladder_pairs", None) or []
        if len(ladder) >= args.min_samples:
            lc = cal.fit(ladder, sport=sport, market=market + cal.LADDER,
                         min_samples=args.min_samples)
            lc.basis = cal.BASIS_HISTORY
            lc.fitted_at = c.fitted_at
            lc.count_share = c.count_share
            said.append(f"  {'':16} alternate rungs: {lc.samples:>6} priced   "
                        f"Brier {lc.brier_before:.4f} → {lc.brier_after:.4f}   "
                        f"T = {lc.temperature}  bias = {lc.intercept:+.2f}")
            mine[f"{sport}:{market}{cal.LADDER}"] = lc
        fitted.update(mine)
        if not args.save_at_end:
            path = cal.save(mine, cal.DEFAULT_PATH)
            cal.reset_cache()
        print("\n".join(said), flush=True)

    if not fitted:
        print("\nNothing fitted. Ingest history first, e.g.:\n"
              "  python3 ingest.py mlb --from 2026-04-01 --to 2026-07-01")
        return

    if args.save_at_end:
        path = cal.save(fitted, cal.DEFAULT_PATH)
        cal.reset_cache()
    print(f"\nWrote {path}")
    print("The betting engine will apply this on the next build.")


if __name__ == "__main__":
    main()
