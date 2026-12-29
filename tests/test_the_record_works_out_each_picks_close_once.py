"""Every table of the record works out what the close said of a pick once, and reads only the columns it uses
(engine/ledger.performance).

`performance` is the arithmetic under the Record's headline, each league, each book and each report, and one export
runs it about ninety times. For every settled pick it worked out the closing-line value seven times over (the average,
the process record, and the splits by grade, market, side, book and market-with-side) and asked the database for all 59
columns of a pick to use 18. On the box, in the two health files of 28 December, the reports that run it took 103 and 86
seconds of an export. These hold:

  * one call works out each settled pick's closing-line value once, whatever the split;
  * the answer is the old function's, figure for figure, on random journals: every league, book, window and subset,
    picks with no close, no price, no grade, a push, a zero stake;
  * no column the arithmetic uses is missing from what is asked, and a journal from before a column reads as it did;
  * the whole record file is the same with the old function put back.
"""

import contextlib
import io
import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine import ledger as L                               # noqa: E402

SPORTS = ("nba", "nfl", "nhl", "mlb", "cbb", "wnba")
BOOKS = ("main", "paper", "likely_live", "likely", "board", "report", "bench", "stale", "longshot")


def _old(conn, sport=None, category=L.BOOK, since=None, exclude_sports=None, only_ids=None):
    """`performance` as it stood on 28 December 2026, its comments left out. How one pick is graded against its close is
    asked of the ledger: that rule changed the next day (test_an_easier_line_did_not_beat_the_close.py)."""
    cats = (category,) if isinstance(category, str) else tuple(category)
    books, bargs = L.books_sql(cats)
    q = (f"SELECT * FROM bets WHERE status IN ('won','lost','push') "
         f"AND {books} AND stake_units > 0")
    args = list(bargs)
    if sport:
        q += " AND sport=?"; args.append(sport)
    ex = () if sport else tuple(str(x).lower() for x in (L.BENCHED_SPORTS if exclude_sports is None else exclude_sports))
    exq = (f" AND LOWER(sport) NOT IN ({','.join('?' * len(ex))})" if ex else "")
    q += exq; args += list(ex)
    if since:
        q += " AND date >= ?"; args.append(since)
    q += L._only_ids_sql(only_ids)
    bets = conn.execute(q, args).fetchall()
    uq = (f"SELECT COUNT(*) FROM bets WHERE status IN ('won','lost','push') AND {books} "
          f"AND (stake_units IS NULL OR stake_units <= 0)")
    uargs = list(bargs)
    if sport:
        uq += " AND sport=?"; uargs.append(sport)
    uq += exq; uargs += list(ex)
    if since:
        uq += " AND date >= ?"; uargs.append(since)
    unstaked = conn.execute(uq, uargs).fetchone()[0]
    wins = sum(1 for b in bets if b["status"] == "won")
    losses = sum(1 for b in bets if b["status"] == "lost")
    pushes = sum(1 for b in bets if b["status"] == "push")
    graded = wins + losses
    staked_u = sum(b["stake_units"] for b in bets if b["status"] != "push")
    net_u = sum(b["pnl_units"] or 0 for b in bets)
    net_d = sum(b["pnl_dollars"] or 0 for b in bets)
    clvs = [c for c in (L._bet_clv(b) for b in bets) if c is not None]
    pclvs = [c for c in (L._bet_price_clv(b) for b in bets) if c is not None]
    mclvs = [c for c in (L._bet_clv_matched(b) for b in bets) if c is not None]
    process = {"good": 0, "flat": 0, "bad": 0, "lucky_wins": 0, "unlucky_losses": 0}
    for b in bets:
        g = L.process_grade(b)
        if g is None:
            continue
        process[g] += 1
        if b["status"] == "won" and g == "bad":
            process["lucky_wins"] += 1
        elif b["status"] == "lost" and g == "good":
            process["unlucky_losses"] += 1
    probs = [p for p in (L.implied_breakeven(b["odds"]) for b in bets if b["odds"] is not None) if p]
    avg_price = None
    if probs:
        p = sum(probs) / len(probs)
        avg_price = int(round(-100 * p / (1 - p))) if p >= 0.5 else int(round(100 * (1 - p) / p))
    returned_u = sum((b["stake_units"] or 0) + (b["pnl_units"] or 0) for b in bets if b["status"] == "won")
    best_streak = run = 0
    for b in sorted(bets, key=lambda b: (b["date"] or "", b["id"])):
        if b["status"] == "won":
            run += 1
            best_streak = max(best_streak, run)
        elif b["status"] == "lost":
            run = 0

    def bucket(field):
        out, clv_lists = {}, {}
        for b in bets:
            k = (field(b) if callable(field) else b[field]) or "?"
            d = out.setdefault(k, {"w": 0, "l": 0, "net_u": 0.0})
            if b["status"] == "won": d["w"] += 1
            elif b["status"] == "lost": d["l"] += 1
            d["net_u"] += b["pnl_units"] or 0
            c = L._bet_clv(b)
            if c is not None:
                clv_lists.setdefault(k, []).append(c)
        for k, moves in clv_lists.items():
            out[k]["avg_clv"] = round(sum(moves) / len(moves), 3)
        return out

    return {
        "settled": len(bets), "wins": wins, "losses": losses, "pushes": pushes,
        "win_rate": (wins / graded) if graded else 0.0,
        "breakeven": L._book_breakeven(bets), "said": L._said(bets),
        "units_staked": round(staked_u, 2), "net_units": round(net_u, 2),
        "roi": (net_u / staked_u) if staked_u else 0.0, "net_dollars": round(net_d, 2),
        "money_bets": sum(1 for b in bets if b["status"] != "push" and (b["pnl_dollars"] or 0)),
        "paper_bets": sum(1 for b in bets if b["category"] in L.PAPER_BOOKS),
        "avg_price": avg_price, "returned_units": round(returned_u, 2), "best_streak": best_streak,
        "starting_bankroll": float(L.get_cfg(conn, "starting_bankroll")), "bankroll": L.bankroll(conn),
        "open": conn.execute(
            f"SELECT COUNT(*) FROM bets WHERE status='open' AND {books}" + (" AND sport=?" if sport else "") + exq
            + " AND stake_units > 0",
            ((tuple(bargs) + (sport,)) if sport else tuple(bargs)) + tuple(ex)).fetchone()[0],
        "unstaked": unstaked, "avg_clv": (sum(clvs) / len(clvs)) if clvs else None, "clv_n": len(clvs),
        "avg_price_clv": (sum(pclvs) / len(pclvs)) if pclvs else None, "price_clv_n": len(pclvs),
        "avg_matched_clv": (sum(mclvs) / len(mclvs)) if mclvs else None, "matched_clv_n": len(mclvs),
        "process": process, "by_grade": bucket("grade"), "by_market": bucket("market"),
        "by_side": bucket("side"), "by_book": bucket("book"),
        "by_market_side": bucket(lambda b: (b["market"] or "?") if b["market"] in ("moneyline", "spread")
                                 else f"{b['market'] or '?'}|{str(b['side'] or '?').upper()}"),
    }


def _journal(seed, n=400):
    rng, conn = random.Random(seed), L.connect(":memory:")
    for i in range(n):
        status = rng.choice(("won", "won", "lost", "lost", "push", "open", "void"))
        market = rng.choice(("pts", "reb", "shots", "moneyline", "spread", "total"))
        side = "HOME" if market in ("moneyline", "spread") else rng.choice(("OVER", "UNDER", "over", None))
        line = rng.choice((0.5, 1.5, 20.5, -3.5))
        odds = rng.choice((-200, -110, 100, 120, 145, None if status == "void" else -115))
        stake = rng.choice((0.1, 0.25, 0.5, 1.0, 1.0, 0.0))
        pnl = {"won": round(stake * rng.uniform(0.4, 1.6), 3), "lost": -stake, "push": 0.0}.get(status)
        money = rng.random() < 0.4
        conn.execute(
            "INSERT INTO bets (ts, sport, date, game_day, player, market, side, line, book, odds, hit_prob, grade, "
            "stake_units, stake_dollars, pnl_units, pnl_dollars, status, category, closing_line, closing_odds, "
            "closing_fair, fair_consensus) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            ("2026-12-01T12:00:00", rng.choice(SPORTS), day := f"2026-{rng.randint(7, 12):02d}-{rng.randint(1, 28):02d}",
             day, f"Player {i % 60}", market, side, line, rng.choice(("FanDuel", "DraftKings", None)), odds or -110,
             rng.choice((None, round(rng.uniform(0.4, 0.8), 3))), rng.choice(("A", "B", None, "")), stake,
             10.0 * stake * money, pnl, pnl and round(10.0 * pnl * money, 2), status, rng.choice(BOOKS),
             rng.choice((None, line, line + 1, line - 0.5)), rng.choice((None, -130, 105, 0)),
             rng.choice((None, 0.5, 0.56)), rng.choice((None, 0.48, 0.55))))
    conn.commit()
    return conn


ASKS = [((), {}), ((), {"since": L.RECORD_EPOCH}), ((), {"exclude_sports": ()}), (("nba",), {}),
        (("wnba",), {"since": L.RECORD_EPOCH}), (("nobody",), {})] + \
    [((), {"category": c, "since": s}) for s in (None, L.RECORD_EPOCH)
     for c in (L.POOLED_BOOKS, L.EDGE_BOOKS, L.LIKELY_HALF, "board", "report", (L.REPORT_OWN,), "stale", ())] + \
    [((sp,), {"category": c, "since": L.RECORD_EPOCH}) for sp in ("nfl", "mlb") for c in (L.POOLED_BOOKS, "report")]


def test_each_settled_picks_close_is_worked_out_once():
    conn, real = _journal(1), L._bet_clv
    asked = []
    L._bet_clv = lambda b: asked.append(b["id"]) or real(b)
    try:
        for args, kw in ASKS:
            asked.clear()
            settled = L.performance(conn, *args, **kw)["settled"]
            assert len(asked) == settled and len(set(asked)) == settled, \
                f"{len(asked)} closing values worked out for {settled} settled picks {args, kw}"
        asked.clear()
        assert _old(conn, category=L.POOLED_BOOKS)["settled"] * 7 == len(asked) > 700, "the old function's seven"
    finally:
        L._bet_clv = real


def test_every_figure_is_the_old_functions():
    for seed in range(12):
        conn = _journal(seed)
        conn.execute("CREATE TEMP TABLE some_ids AS SELECT id FROM bets WHERE id % 3 = 0")
        for args, kw in ASKS + [((), {"category": L.POOLED_BOOKS, "only_ids": "temp.some_ids"})]:
            new, old = L.performance(conn, *args, **kw), _old(conn, *args, **kw)
            assert json.dumps(new) == json.dumps(old), (seed, args, kw, [k for k in old if old[k] != new.get(k)])
    assert old["by_market_side"] and old["process"]["lucky_wins"] and old["matched_clv_n"] and old["paper_bets"]


def test_only_the_columns_it_uses_are_asked_for():
    conn, asked = _journal(3), []
    want = [L.performance(conn, *a, **k) for a, k in ASKS]
    conn.set_trace_callback(asked.append)
    try:
        for a, k in ASKS:
            L.performance(conn, *a, **k)
    finally:
        conn.set_trace_callback(None)
    wide = [q for q in asked if "SELECT *" in q.upper()]
    assert not wide, wide[0][:120]
    # And none it uses is left out: with every other column of the journal emptied the answer is the same.
    keep = set(L.PERFORMANCE_COLUMNS) | {"id", "sport", "date", "player", "market", "side", "leg", "category"}
    spare = [r[1] for r in conn.execute("PRAGMA table_info(bets)") if r[1] not in keep and not r[3]]
    assert len(spare) > 20
    conn.execute("UPDATE bets SET " + ", ".join(f"{c}=NULL" for c in spare))
    assert [L.performance(conn, *a, **k) for a, k in ASKS] == want


def test_a_journal_from_before_a_column_reads_as_it_did():
    for gone in (("closing_fair",), ("fair_consensus", "closing_fair", "closing_odds", "hit_prob")):
        conn = _journal(5)
        cols = [r[1] for r in conn.execute("PRAGMA table_info(bets)") if r[1] not in gone]
        conn.execute(f"CREATE TABLE early AS SELECT {', '.join(cols)} FROM bets")
        conn.execute("DROP TABLE bets")
        conn.execute("ALTER TABLE early RENAME TO bets")
        for args, kw in ASKS:
            assert L.performance(conn, *args, **kw) == _old(conn, *args, **kw), (gone, args, kw)


def test_the_record_file_is_the_same_with_the_old_function_put_back():
    conn, new = _journal(7, n=900), L.performance
    was = os.environ.get("QB_FEEDSTATE_DIR")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["QB_FEEDSTATE_DIR"] = os.path.join(tmp, "fs")

        def export():
            with contextlib.redirect_stdout(io.StringIO()):
                L.export_json(conn, os.path.join(tmp, "record.json"))
            rec = json.loads(Path(tmp, "record.json").read_text(encoding="utf-8"))
            for k in ("generated_at", "forecast_heads", "witness"):
                rec.pop(k, None)
            (rec.get("edge_now") or {}).pop("ts", None)
            (rec.get("loss_patterns") or {}).pop("generated", None)     # its own clock, to the second
            return rec
        try:
            export()                                         # the first one seals the journal's chain
            got = export()
            L.performance = _old
            want = export()
        finally:
            L.performance = new
            os.environ.pop("QB_FEEDSTATE_DIR", None)
            if was is not None:
                os.environ["QB_FEEDSTATE_DIR"] = was
    assert got["overall"]["settled"] > 100 and got["by_sport"]["nba"]["pooled"]["likely"]["settled"] > 10
    assert got == want, [k for k in want if got.get(k) != want[k]]


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
