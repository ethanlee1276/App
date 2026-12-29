#!/usr/bin/env python3
"""Build the Prediction Market Intelligence page's data.

    python3 pm_build.py --out web/data/predmarkets.json

Pulls Polymarket's top markets (Gamma API) and the public trade tape
(Data API) — both free, keyless — records everything into the history DB
(the tape cannot be backfilled, so recording runs before any analysis),
then scores the large flow and writes the page's JSON.
"""

from __future__ import annotations

import argparse
import datetime
import json
import time
from pathlib import Path

from engine import predmarket as pm
from engine.db import connect
from engine.sources.fetch import DataUnavailable
from engine import gate
from engine import stageclock

#: Where each sport's built slate lives — the games and moneyline
#: probabilities the Kalshi board compares against. Read from disk rather
#: than recomputed: pm builds AFTER the sport refreshes in launch.py's
#: cycle, so these are minutes old at worst, and rebuilding engines here
#: would double every build for a comparison column.
#: Hockey joined on 2026-11-19 (walk 16, step YG): Kalshi lists NHL games
#: (engine/sources/kalshi, KXNHLGAME) and they reached the desk with no
#: model number beside them, since this table never named the NHL's slate.
SLATE_FILES = {"nfl": "recommendations.json",
               "mlb": "mlb_recommendations.json",
               "nba": "nba.json", "wnba": "wnba.json", "cfb": "cfb.json", "cbb": "cbb.json",
               "nhl": "nhl.json"}


def _names_by_abbr(sport: str) -> dict:
    try:
        from engine.sources.oddsapi import SPORT_CONFIG
        teams = (SPORT_CONFIG.get(sport) or {}).get("teams") or {}
        return {ab: nm for nm, ab in teams.items()}
    except Exception:                              # noqa: BLE001
        return {}


def _tonights_games_and_probs(data_dir: Path):
    """(games_by_sport, model_probs) from the already-built slates.

    model_probs is {(sport, "AWY@HOM"): P(home wins)} — converted from each
    moneyline's pick-relative win_prob, because the Kalshi matcher needs one
    fixed convention and "probability of the pick" flips team every game.
    """
    games_by_sport, model_probs = {}, {}
    for sport, fname in SLATE_FILES.items():
        # THE MEMBERS' COPY, NOT THE PUBLIC ONE (audit, 2026-09-26).
        # `game_bets` is a paid key, so web/data holds the board with it
        # taken out — and this read that copy, so from the day the paywall
        # went on the desk had no model number for any game and could
        # recommend nothing. `gate.board_source` is the helper written for
        # exactly this mistake (tests/test_tools_read_the_full_board.py).
        try:
            d = json.loads(gate.board_source(data_dir / fname).read_text())
        except Exception:                          # noqa: BLE001
            continue
        names = _names_by_abbr(sport)
        rows = []
        for g in d.get("games", []) or []:
            # THE BOOKS' MONEYLINES RIDE ALONG. `kalshi.board` compares the
            # exchange with the books' de-vigged price when a game carries
            # `home_ml`/`away_ml`, and these rows never copied them — so
            # the venue-against-venue read had never once fired.
            rows.append({"home": g.get("home", ""), "away": g.get("away", ""),
                         "home_name": names.get(g.get("home", ""), ""),
                         "away_name": names.get(g.get("away", ""), ""),
                         "home_ml": g.get("home_ml"), "away_ml": g.get("away_ml"),
                         "date": g.get("date", "")})
        if rows:
            games_by_sport[sport] = rows
        for b in d.get("game_bets", []) or []:
            if b.get("bet_type") != "moneyline" or b.get("win_prob") is None:
                continue
            key = f"{b.get('away', '')}@{b.get('home', '')}"
            p = float(b["win_prob"])
            model_probs[(sport, key)] = p if b.get("pick_is_home") else 1 - p
    return games_by_sport, model_probs


#: How much of our own tape a board row carries. A day is what the
#: renders show and roughly what a reader can read; every point is a
#: 10-minute bucket, so this is at most ~144 numbers per row.
TAPE_HOURS = 24


def _attach_tape(conn, rows, series_fn, key: str,
                 now: float | None = None, many=None) -> int:
    """Hang OUR recorded price history on each board row.

    Ethan, 2026-08-19, with a Polymarket screenshot: clicking a market
    should show the odds moving, the way both venues do it. Both venues'
    snapshots have been written on every refresh since their adapters
    shipped — this is the first thing that reads them back.

    Embedded in the payload rather than served from an endpoint, because
    the whole site is "the build writes JSON, the page reads it" and a
    chart that needs a live API is a chart that is blank whenever the API
    is not there.

    A row with fewer than two observed buckets gets NO series at all. One
    point is not a line, and a chart drawn through a single dot invites
    exactly the reading — "it has been flat" — that the data cannot
    support.
    """
    # ONE WALK OF THE WINDOW FOR EVERY ROW (``many``, 2026-11-09): each
    # venue's snapshots are keyed bucket first, so one row's read walked
    # every market's last day; ``series_fn`` per row stays the fallback.
    got = None
    if many is not None:
        try:
            got = many(conn, [r.get(key) for r in rows if r.get(key)],
                       hours=TAPE_HOURS, now=now)
        except Exception:                                      # noqa: BLE001
            got = None
    n = 0
    for r in rows:
        ident = r.get(key)
        if not ident:
            continue
        if got is not None:
            pts = got.get(ident) or []
        else:
            try:
                pts = series_fn(conn, ident, hours=TAPE_HOURS, now=now)
            except Exception:                                  # noqa: BLE001
                continue
        if len(pts) < 2:
            continue
        r["tape"] = [[p["ts"], round(p["prob"], 4)] for p in pts]
        n += 1
    return n

def build_kalshi(out_path: Path, data_dir: Path) -> None:
    """The second venue, in its own failure domain.

    Kalshi being down must not cost the Polymarket build and vice versa —
    they are different hosts with different outages. When the feed is
    unreachable and a previous board exists, the previous board stands
    (same "keep last data" contract as the Polymarket path); with no
    previous board the page gets an honest note instead of silence.
    """
    from engine import kalshiweather as kw
    from engine import ledger
    from engine.sources import kalshi as kx
    # Its parts on the heartbeat (boards.predmarkets.parts, "kalshi board"):
    # the step ran 36 of the build's 122 seconds at 09:16 on 9 November.
    _kt = time.monotonic()
    try:
        # The sports SERIES first — Ethan's first live --desk run showed
        # the general page is politics/econ wall-to-wall (an arbitrary
        # slice of thousands of listings), so game markets have to be
        # asked for by name. The page still runs after it, deduped, as
        # the catch-all for anything the series map doesn't know.
        series_markets, series_report = kx.fetch_sports_markets(kx.parse_markets)
        page_markets = kx.parse_markets(kx.fetch_markets(limit=1000))
        seen = {m["ticker"] for m in series_markets}
        markets = series_markets + [m for m in page_markets
                                    if m["ticker"] not in seen]
    except DataUnavailable as exc:
        if out_path.exists():
            print(f"⚠️  Kalshi unreachable — keeping last board.\n   {exc}")
            return
        # Atomic like every polled write; `import os` is local because
        # this is the module's only direct file write — everything else
        # goes through gate.publish.
        import os as _os
        _tmp = out_path.with_suffix(".json.tmp")
        _tmp.write_text(json.dumps({
            "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
            "venue": "kalshi", "rows": [], "n_markets": 0, "n_matched": 0,
            "n_modeled": 0, "n_rec": 0, "sports_seen": [], "weather": [],
            # The exception's own words, so "unreachable" stops being a
            # diagnosis-free shrug — Ethan has only ever seen this note,
            # never a recommendation, and the WHY is the fixable part.
            "note": f"Kalshi feed unreachable from this machine — {exc}"},
            indent=2))
        _os.replace(_tmp, out_path)
        return
    _kt = stageclock.lap("kalshi board", "markets pull", _kt)
    conn = connect()
    kx.store_snapshot(conn, markets)
    _kt = stageclock.lap("kalshi board", "snapshot", _kt)
    games_by_sport, model_probs = _tonights_games_and_probs(data_dir)
    out = kx.board(markets, games_by_sport, model_probs)
    out["sources"] = {"page": len(page_markets), "series": series_report}
    _kt = stageclock.lap("kalshi board", "board", _kt)
    _attach_tape(conn, out.get("rows") or [], kx.price_series, "ticker",
                 many=kx.price_series_many)
    _kt = stageclock.lap("kalshi board", "price tape", _kt)

    # THE WEATHER DESK — NWS forecast priced against the daily-high
    # brackets. Its own failure domain: a dead forecast API costs the
    # weather rows, never the sports board.
    weather_rows = []
    try:
        by_series = kw.fetch_weather_markets(kx.parse_markets)
        today = datetime.date.today().isoformat()
        highs = {}
        for series, meta in kw.CITIES.items():
            if series not in by_series:
                continue
            for lead in range(kw.MAX_LEAD_DAYS + 1):
                d = (datetime.date.today()
                     + datetime.timedelta(days=lead)).isoformat()
                mu = kw.nws_high(meta["lat"], meta["lon"], d)
                if mu is not None:
                    highs[(series, d)] = mu
        # The spread fitted from the desk's own record, refitted once a
        # day; None (the priors) until a fit beats them held out.
        fit = None
        try:
            from engine import kalshiwxfit
            fit = kalshiwxfit.refit_if_due(conn, today=today)
        except Exception as exc:                   # noqa: BLE001
            print(f"⚠️  weather spread fit skipped: {exc}")
        weather_rows = kw.weather_board(by_series, highs, today=today, fit=fit)
        kw.log_forecasts(conn, weather_rows)
        if kw.PAUSED:
            # What it would have recommended, graded in the history db
            # and never journaled: the un-pause's own measure.
            kw.log_shadow(conn, weather_rows, made=today)
    except Exception as exc:                       # noqa: BLE001
        print(f"⚠️  weather desk skipped: {exc}")
    # PAUSED (engine/kalshiweather.PAUSED, 2026-11-03): every bracket is
    # still priced and logged above, for the audit, but none is published
    # or journaled (no row is a recommendation while paused); the page
    # reads the reason instead of the rows.
    out["weather"] = [] if kw.PAUSED else weather_rows[:20]
    if kw.PAUSED:
        out["weather_paused"] = kw.PAUSED
    _kt = stageclock.lap("kalshi board", "weather desk", _kt)

    # Journal what cleared the gates (flat paper stakes), then grade
    # whatever the exchange has since settled. On the LEDGER's own
    # database — `conn` here is the history db (tape, snapshots), which
    # has no bets table, and handing it to the ledger functions crashed
    # the first live build on Ethan's machine before the board could
    # even be written. And the whole block is one failure domain: the
    # paper summary is garnish on the board, never the reason a healthy
    # board fails to ship.
    recs = ([dict(r, desk="kalshi_ml") for r in out["rows"] if r.get("rec")]
            + [dict(r, sport="weather", desk="kalshi_wx")
               for r in weather_rows if r.get("rec")])
    logged = settled = 0
    try:
        lconn = ledger.connect()
        try:
            logged = ledger.log_predmarket(lconn, recs)
            open_tk = ledger.open_predmarket_tickers(lconn)
            # The paused weather desk's shadow picks ride the same pull
            # (fetch_markets_by_tickers caches by batch number, so a
            # second pull in one build would read this one's answer back).
            have = set(open_tk)
            shadow_tk = [t for t in kw.shadow_open(conn) if t not in have]
            results = {}
            for m in kx.fetch_markets_by_tickers(open_tk + shadow_tk):
                res = (m.get("result") or "").lower()
                if res in ("yes", "no"):
                    results[m.get("ticker", "")] = res
            settled = ledger.resolve_predmarket(lconn, results)
            kw.settle_shadow(conn, results)
            rep = ledger.predmarket_report(lconn)
        finally:
            lconn.close()
        out["desk"] = {"logged_today": logged, "settled_now": settled,
                       "paper": {k: rep.get(k)
                                 for k in ("settled", "wins", "losses",
                                           "net_units", "roi")}}
    except Exception as exc:                       # noqa: BLE001
        print(f"⚠️  desk journal skipped: {exc}")
        out["desk"] = {"error": str(exc)}

    _kt = stageclock.lap("kalshi board", "desk journal", _kt)
    # Kept running between builds, not counted (engine/tapecount): this
    # walked every snapshot ever stored at the end of every Kalshi board.
    from engine import tapecount
    stored = tapecount.kept(conn, "kalshi_snapshots")["rows"]
    out["tape"] = {"stored_total": stored}
    stageclock.lap("kalshi board", "tape count", _kt)
    gate.publish(out, out_path)
    print(f"Kalshi: {out['n_markets']} sports market(s), "
          f"{out['n_matched']} matched to tonight, "
          f"{out['n_modeled']} with a model number, "
          f"{out.get('n_rec', 0)} recommended · weather rows "
          f"{len(weather_rows)} · desk +{logged} logged, {settled} settled "
          f"· tape {stored:,}")


#: This build's own ceiling, under the launcher's 180-second kill
#: (launch._run_build). Ethan's droplet, 2026-09-23: killed at 180 s every
#: cycle for six hours, so the page kept a morning board and the tape kept
#: nothing. Past this the optional network steps — settling old flags,
#: the leaderboard's wallets — are skipped and the last published copy of
#: them stands, so the core (markets, the tape, the flow feed) always
#: ships. Every step prints its clock, so `python3 pm_build.py --out
#: /tmp/pm.json` by hand says where the time goes.
BUDGET_S = 140
_T0 = [time.monotonic()]


def _lap(step: str) -> None:
    print(f"  pm {step:<16} {time.monotonic() - _T0[0]:6.1f}s", flush=True)
    # …AND AS A STAGE (engine/stageclock), which the loop reads back onto the
    # heartbeat (launch._stages_of → boards.predmarkets.stages): the build
    # ran 117.5 seconds of the sweep at 08:19 on 9 November, every ten
    # minutes, and its step clocks reached only a log nobody reads.
    stageclock.mark(step)


def _over() -> bool:
    return time.monotonic() - _T0[0] > BUDGET_S


class _OverBudget(Exception):
    """Raised to skip a step the time budget has no room for."""


def _last_published(path: Path) -> dict:
    """The previous build's page, for the parts this one skipped."""
    for p in (gate._full_dir_for(path) / path.name, path):
        try:
            if p is not None and Path(p).is_file():
                return json.loads(Path(p).read_text())
        except Exception:                          # noqa: BLE001
            continue
    return {}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="web/data/predmarkets.json")
    args = ap.parse_args()

    _T0[0] = time.monotonic()
    stageclock.start()
    out_dir = Path(args.out).parent
    build_kalshi(out_dir / "kalshi.json", out_dir)
    _lap("kalshi board")

    try:
        markets = pm.parse_markets(pm.fetch_markets())
        trades = pm.parse_trades(pm.fetch_trades())
    except DataUnavailable as exc:
        print(f"⚠️  Polymarket unreachable — keeping last data.\n   {exc}")
        raise SystemExit(2) from None
    # Dedicated big-trade pull: the general feed is nearly all retail-sized
    # fills, so without this a 500-row slice can contain zero whales.
    try:
        trades += pm.parse_trades(pm.fetch_big_trades())
    except DataUnavailable:
        pass
    _lap("polymarket pull")

    conn = connect()
    new_trades = pm.store_trades(conn, trades)
    pm.store_snapshot(conn, markets)
    _lap("store")
    # Score the last 24h of RECORDED tape, not just this pull's thin slice —
    # big trades are a few per hour, and the tape accumulates them.
    tape = pm.recent_tape(conn)
    _lap("recent tape")
    history = pm.wallet_history(conn, wallets=pm.feed_wallets(tape))
    _lap("wallet history")
    # The names looked up as the page asks for them, and the tape's two
    # totals kept running between builds (engine/predmarket.WalletNames,
    # tape_counts): this step read every trade ever recorded, twice, and
    # every name ever harvested — 76 of the build's 122 seconds at 09:16 on
    # 9 November, every ten minutes.
    names = pm.WalletNames(conn)
    counts = pm.tape_counts(conn)
    total_trades, seen = counts["trades"], counts["wallets"]
    how = ("counted in full" if counts["how"] == "counted"
           else "kept, +%s since the last build" % format(counts["added"], ","))
    print(f"  pm tape: {total_trades:,} trades from {seen:,} wallets ({how})", flush=True)
    _lap("tape counts")
    feed = pm.build_flow_feed(tape, markets, history)
    for f in feed:
        f["name"] = names.get(f["wallet"], "")

    # Validation loop: persist every flag, settle the ones whose markets
    # resolved, and publish the report card. An ungraded flag is decoration.
    new_flags = pm.store_flags(conn, feed)
    _lap("tape + flow")
    settled = 0
    if not _over():
        try:
            settled = pm.resolve_flags(conn)
        except Exception:
            settled = 0
        _lap("settle flags")
    validation = pm.flag_report(conn)
    # THE WEIGHTS, REFIT AGAINST THE FLAGS THAT RESOLVED. Every number in
    # `score_trade` was a professional estimate and could never be
    # checked, because the only thing a flag recorded was its total. The
    # breakdown is stored now; this fits it, holds until the record is
    # thick enough, and can only rescale onto the same 0-100 the card
    # already speaks. Runs right after the settle, so a signal crosses
    # its floor the night it happens with no one watching.
    try:
        from engine import pmfit
        fit = pmfit.refresh(conn)
        validation["weights"] = {"points": fit["adopted"],
                                 "n": fit["n"],
                                 "held": fit["held"],
                                 "note": pmfit.note()}
    except Exception as exc:                              # noqa: BLE001
        validation["weights"] = {"points": {}, "n": 0,
                                 "held": [{"key": "*", "why": str(exc)}]}
    for w in validation.get("wallets", []):
        w["name"] = names.get(w["wallet"], "")
    for r in validation.get("recent", []):
        r["name"] = names.get(r["wallet"], "")
    _lap("validation")

    # Top traders by realized P&L (Polymarket's own leaderboard), each with
    # their latest trades. Falls back to our tape's most-active wallets if
    # the leaderboard endpoint is unreachable.
    top_traders, traders_note = [], ""
    last = _last_published(Path(args.out)) if _over() else {}
    try:
        if last.get("top_traders"):
            raise _OverBudget
        leaders, window_label = [], ""
        for window, label in pm.LEADERBOARD_WINDOWS:
            try:
                leaders = pm.parse_leaderboard(pm.fetch_leaderboard(window))[:10]
            except (DataUnavailable, ValueError):
                continue
            if leaders:
                window_label = label
                break
        if not leaders:
            raise DataUnavailable("no leaderboard window answered")
        by_wallet, pnl_by_wallet = {}, {}
        for ld in leaders:
            if _over():
                break           # the wallets fetched so far; the rest wait a cycle
            try:
                by_wallet[ld["wallet"]] = pm.parse_trades(
                    pm.fetch_wallet_trades(ld["wallet"]))
            except DataUnavailable:
                by_wallet[ld["wallet"]] = []
            try:
                # One-month cumulative P&L curve, straight from the same
                # endpoint Polymarket's own profile chart uses.
                pnl_by_wallet[ld["wallet"]] = pm.parse_pnl_series(
                    pm.fetch_pnl_series(ld["wallet"]))
            except (DataUnavailable, ValueError):
                pnl_by_wallet[ld["wallet"]] = []
        top_traders = pm.build_top_traders(leaders, by_wallet, pnl_by_wallet)
        traders_note = (f"ranked by realized profit over {window_label} "
                        f"(Polymarket leaderboard)")
    except _OverBudget:
        top_traders, traders_note = last["top_traders"], last.get("traders_note", "")
    except (DataUnavailable, ValueError) as exc:
        # Every wallet of the day is ranked here, so here every wallet's history is read (`history` holds the few the
        # feed scores).
        everyone = pm.wallet_history(conn, wallets=[t["wallet"] for t in tape])
        ranked = sorted(everyone.items(), key=lambda kv: -kv[1]["usd"])[:10]
        top_traders = pm.build_top_traders(
            [{"wallet": w, "name": names.get(w, ""), "pnl": 0.0}
             for w, _ in ranked], {})
        traders_note = (f"leaderboard unreachable ({exc}) — showing our "
                        f"tape's most-active wallets of the last day instead")

    # Display board: live prices only — a settled market pinned at 0/100¢
    # (finished esports series etc.) is clutter, not information.
    _lap("top traders")
    display_markets = [m for m in markets if 0.02 <= m["yes"] <= 0.98]
    # Same tape the Kalshi board carries, off pm_snaps rather than
    # kalshi_snapshots. Only the rows that ship get one — attaching a day
    # of history to markets the board drops is work nobody reads.
    #
    # BEFORE the connection closes. It used to run after `conn.close()`,
    # every per-row read raised "Cannot operate on a closed database",
    # `_attach_tape` swallows a row's failure by design — and no
    # Polymarket market ever shipped its chart.
    _attach_tape(conn, display_markets[:50], pm.price_series, "slug",
                 many=pm.price_series_many)
    conn.close()
    _lap("price tape")

    out = {
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "venue": "polymarket",
        "markets": display_markets[:50],
        "flow": feed,
        "validation": validation,
        "top_traders": top_traders,
        "traders_note": traders_note,
        "tape": {"stored_total": total_trades, "new_this_pull": new_trades,
                 "wallets_seen": seen},
    }
    gate.publish(out, Path(args.out))
    print(f"Polymarket: {len(markets)} markets, {new_trades} new trade(s) "
          f"recorded ({total_trades:,} on tape, {seen:,} wallets), "
          f"{len(feed)} flow flag(s) ≥ ${pm.FEED_FLOOR_USD:,}; "
          f"{new_flags} flag(s) stored, {settled} settled, "
          f"{validation.get('graded', 0)} graded all-time. Wrote {args.out}")


if __name__ == "__main__":
    main()
