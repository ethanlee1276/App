"""A calibration run that is cut off keeps the markets it fitted (calibrate.py, engine/calibrate, 29 December 2026).

The weekly refit stops a fitter at 45 minutes. calibrate.py saved a sport's markets once, after the last, so a league
that takes longer than that on the box kept nothing: the NBA's refit of 24 December and college basketball's of the
25th ended with no calibration written, and college rebounds stood at the fit of 29 November. What these hold:

  * each market is saved the moment it is fitted, with the temperature of its alternate rungs, so a run stopped in its
    fourth market has kept three, and only what is saved is said;
  * the market whose fit is oldest goes first, one never fitted before them all, and one the books' own lines have the
    last word on goes last: this fit is never written over that one;
  * the numbers are the ones the run saved at the end gave, market by market;
  * the store is written whole or not at all: a stop in the middle of a write leaves the last one standing;
  * while a switch the refit decides is still to be thrown, the board prices on the old curve, so those markets are
    still saved together at the end.

    python3 tests/test_a_calibration_cut_off_keeps_what_it_fitted.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()
for _k in ("QB_NBA_COUNT_SPREAD", "QB_CBB_COUNT_SPREAD", "QB_NBA_SPREAD"):
    os.environ.pop(_k, None)

import calibrate as CLI                                            # noqa: E402
from engine import calibrate as cal, deepfit as D                  # noqa: E402
from engine.nba import switches as W                               # noqa: E402

TODAY = CLI._dt.date.today().isoformat()
OLD = {"pts": "2026-12-15", "reb": "2026-11-29", "ast": "2026-12-15", "fg3m": "2026-12-15", "pra": "2026-12-18"}


class _Stopped(BaseException):
    """The run's time is up (the refit kills the child)."""


def _store(days, basis=cal.BASIS_HISTORY, sport="cbb"):
    path = Path(tempfile.mkdtemp()) / "calibration.json"
    path.write_text(json.dumps({f"{sport}:{m}": {"temperature": 1.0, "intercept": 0.0, "samples": 900, "market": m,
                                                 "sport": sport, "fitted_at": d, "basis": basis}
                                for m, d in days.items()}))
    return path


def _run(store, argv=(), sport="cbb", stop_in=None):
    """calibrate.py's main over a stubbed walk: (the markets walked, what it printed). ``stop_in``: the n-th market's
    walk is where the run's time ends."""
    walked = []

    def fit_market(conn, market, min_history, min_samples, sport="mlb"):
        walked.append(market)
        if stop_in and len(walked) == stop_in:
            raise _Stopped()
        k = sum(map(ord, market)) % 7
        said = [0.30 + 0.05 * ((i + k) % 9) for i in range(400)]
        real = [0.44 + 0.02 * k + 0.6 * (p - 0.5) for p in said]
        pairs = [(p, int((i * 37 + 11 * k) % 100 < 100 * q)) for i, (p, q) in enumerate(zip(said, real))]
        c = cal.fit(pairs, sport=sport, market=market, min_samples=min_samples)
        return (c, type("R", (), {"pairs": pairs, "ladder_pairs": pairs[:300] if market == "reb" else []})()), None
    keep = (cal.DEFAULT_PATH, cal.save.__defaults__, CLI.fit_market, CLI._db.connect, sys.argv)
    cal.DEFAULT_PATH, cal.save.__defaults__ = store, (store,)
    CLI.fit_market, CLI._db.connect = fit_market, lambda path: object()
    sys.argv = ["calibrate.py", "--from-db", "unused.db", "--sport", sport, *argv]
    out = io.StringIO()
    try:
        with redirect_stdout(out):
            try:
                CLI.main()
            except _Stopped:
                pass
    finally:
        cal.DEFAULT_PATH, cal.save.__defaults__, CLI.fit_market, CLI._db.connect, sys.argv = keep
        cal.reset_cache()
    return walked, out.getvalue()


def _days(store, sport="cbb"):
    return {k.split(":", 1)[1]: v["fitted_at"] for k, v in json.loads(store.read_text()).items()
            if k.startswith(sport + ":")}


def test_a_run_stopped_in_its_fourth_market_has_kept_three_and_the_stalest_is_one_of_them():
    store = _store(OLD)
    walked, text = _run(store, stop_in=4)
    got = _days(store)
    assert [m for m in OLD if got[m] == TODAY] == ["pts", "reb", "ast"], got
    assert walked == ["reb", "pts", "ast", "fg3m"], ("the oldest first, then the table's order", walked)
    assert got["fg3m"] == OLD["fg3m"] and got["pra"] == OLD["pra"], "the ones it did not reach keep theirs"
    assert got["reb" + cal.LADDER] == TODAY, "and its alternate rungs' own, saved with it"
    said = [ln.split()[0] for ln in text.splitlines() if " settled " in ln]
    assert said == ["reb", "pts", "ast"], ("what is saved is said, and nothing else", text)


def test_the_order_puts_a_market_never_fitted_first_and_the_books_own_last():
    stored = json.loads(_store({"pass_yds": "2026-12-27", "receptions": "2026-12-20"}, sport="nfl").read_text())
    stored.update(json.loads(_store({"rush_yds": "2026-11-01"}, basis=cal.BASIS_BOOK, sport="nfl").read_text()))
    stored["nfl:rec_yds"] = "not an entry"
    got = CLI._oldest_first("nfl", ["pass_yds", "rush_yds", "rec_yds", "receptions"], stored)
    assert got == ["rec_yds", "receptions", "pass_yds", "rush_yds"], got
    assert CLI._oldest_first("cbb", ["pts", "reb"], {}) == ["pts", "reb"], "nothing stored: the table's order"
    asked, _ = _run(_store(OLD), ["--market", "pra"])
    assert asked == ["pra"], "one market asked for is one market"


def test_the_numbers_are_the_ones_saved_together_gave():
    early, late = _store(OLD), _store(OLD)
    _run(early)
    _run(late, ["--save-at-end"])
    assert json.loads(early.read_text()) == json.loads(late.read_text())
    assert set(_days(early).values()) == {TODAY}, _days(early)
    fits = {(e["temperature"], e["intercept"]) for e in json.loads(early.read_text()).values()}
    assert len(fits) >= 4, ("each market's own numbers", fits)


def test_a_stop_in_the_middle_of_a_write_leaves_the_last_store_standing():
    store = _store(OLD)
    before = store.read_text()
    real = Path.write_text

    def half(self, text, *a, **k):
        real(self, text[:len(text) // 2], *a, **k)
        raise _Stopped()
    for act in (lambda: cal.save({"nba:pts": cal.Calibration(sport="nba", market="pts")}, store),
                lambda: cal.drop(["cbb:reb"], store)):
        Path.write_text = half
        try:
            act()
        except _Stopped:
            pass
        finally:
            Path.write_text = real
        assert store.read_text() == before, "the store is the last one whole, never half of the new"
    cal.save({"nba:pts": cal.Calibration(sport="nba", market="pts")}, store)
    assert cal.drop(["cbb:reb", "cbb:none"], store) == ["cbb:reb"]
    assert set(json.loads(store.read_text())) == ({f"cbb:{m}" for m in OLD} | {"nba:pts"}) - {"cbb:reb"}
    store.write_text(before[:40])
    assert cal.read_store(store) == {} and cal.drop(["cbb:reb"], store) == []


def test_a_refit_on_a_curve_the_board_is_not_on_saves_together_at_the_end():
    def asked(sport):
        cmds, keep = [], subprocess.run
        subprocess.run = lambda cmd, **kw: cmds.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")
        try:
            D._refit_sport(sport, db="unused")
        finally:
            subprocess.run = keep
        by = {Path(c[1]).name: c for c in cmds}
        assert "--save-at-end" not in by["formfit.py"] and "--save-at-end" not in by["playerfit.py"]
        return "--save-at-end" in by["calibrate.py"]
    Path(W._path()).unlink(missing_ok=True)
    W._cache.update(key=None, data={})
    assert not asked("nfl"), "no switch: each market as it is fitted"
    assert asked("nba") and asked("cbb"), "the count curve is asked for and not thrown yet"
    for name in ("count", "count_cbb"):
        W.apply_target(name)
    assert not asked("nba") and not asked("cbb"), "the board is on it: each market as it is fitted"
    W.record_check("spread", True, "the box's own check")
    assert asked("nba"), "the spread is ready and waits for this refit"
    assert not asked("cbb"), "and that wait is the NBA's"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
