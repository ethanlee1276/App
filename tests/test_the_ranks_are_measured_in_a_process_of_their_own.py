"""How well each market sorts its players is measured in a process of its own (30 December 2026).

The Most Likely shelves open and shut on engine/rankfit's store. Its weekly run was a step of the daily upkeep, inside the
web server and beside the deep refit whose fits it should be measuring, and its attempt was marked before the work: an app
restarted in the middle of it measured nothing more that week. On 30 December the refit had begun at 1:11 AM Eastern, the
walks were going at 1:15 and the morning's update restarted the app at 1:50. It is the last of the weekly measurements that
take turns behind the refit now (engine/maintenance.SCOUTS), and the updater waits for it as it does for them.

The command the hockey check prints ("python3 -m engine.rankfit measure nhl") did nothing at all until that day: the module
had no way to be run.

CONTROL (30 December, each broken by hand and run): the old step left in the chores; the leagues always in one order; the
whole store written back as it was read; a league that fails ending the run; no way to run the module. Each fails here.
"""
import contextlib
import io
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import gamerank as G  # noqa: E402
from engine import maintenance as M  # noqa: E402
from engine import rankfit as R  # noqa: E402


@contextlib.contextmanager
def _swap(obj, **over):
    kept = {k: getattr(obj, k) for k in over}
    try:
        for k, v in over.items():
            setattr(obj, k, v)
        yield
    finally:
        for k, v in kept.items():
            setattr(obj, k, v)


def _store(d=None):
    p = Path(tempfile.mkdtemp(prefix="qb-ranks-")) / "rank_auc.json"
    p.write_text(json.dumps(d or {}), encoding="utf-8")
    return p


def _pairs():
    """Enough settled games to be stored, sorted well enough to pass the bar."""
    return [(.8, True), (.7, True), (.3, False), (.2, False)] * (R.MIN_PAIRS // 4 + 1)


def test_wednesdays_chores_no_longer_walk_the_logs_inside_the_web_server():
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    chores = src[src.index("def _run_chores("):]
    day = chores[chores.index('if today.weekday() == 2 and state.get("deep_attempted")'):
                 chores.index("# AND THE ROUND CONTINUES ON THE OTHER DAYS")]
    assert "rankfit import" not in day and "gamerank import" not in day, "the walks belong to the weekly job"
    asked = []
    with _swap(M, _spawn_module=lambda module, log, args=(): asked.append(module) or []):
        M._run_deep_refit(lambda _s: None)
    assert asked[0] == "engine.deepfit" and asked[-1] == "engine.rankfit", asked
    assert M.SCOUTS[-1] == "engine.rankfit", "it takes its turn, so it is measured on what the refit wrote"


def test_the_league_measured_longest_ago_goes_first():
    store = {"mlb:hits": {"auc": .6, "fitted_at": "2026-12-23"}, "nba:pts": {"auc": .6, "fitted_at": "2026-12-23"},
             "nba:ast": {"auc": .6, "fitted_at": "2026-12-16"}, "wnba:pts": {"auc": .6, "fitted_at": "2026-12-23"},
             "cfb:rec_yds": {"auc": .6, "fitted_at": "2026-12-09"}, "nhl:sog": {"auc": .6, "fitted_at": "2026-12-23"},
             # A game line's day is not the league's own.
             "mlb:moneyline": {"auc": .6, "fitted_at": "2026-11-01", "kind": "game"}}
    assert R.turns(store) == ["cbb", "cfb", "nba", "mlb", "wnba", "nhl"], R.turns(store)
    assert R.turns({}) == list(R.LEAGUES)


def test_every_league_is_measured_once_and_one_that_fails_is_one_league():
    seen = []

    def one(conn, sport, log=None, path=None):
        seen.append(sport)
        if sport in ("nba", "mlb lines"):
            raise RuntimeError("no such column")

    with _swap(R, measure=one, context_report=lambda conn, sport, log=None: seen.append(f"{sport} parks")), \
            _swap(G, measure_and_store=lambda conn, sport, log=None, path=None: one(conn, f"{sport} lines")):
        said = []
        lost = R.weekly(None, log=said.append, path=_store())
    assert seen == ["mlb", "wnba", "nba", "cfb", "nhl", "cbb", "mlb lines", "nfl lines", "cfb lines", "mlb parks"], seen
    assert lost == ["nba", "mlb game lines"] and sum("skipped" in s for s in said) == 2, (lost, said)


def test_what_somebody_else_measured_meanwhile_survives_the_write():
    from engine import logwalk
    path = _store({"cbb:pts": {"auc": .5, "n": 9000, "fitted_at": "2026-12-23"}, "cbb:ast": {"auc": .7, "n": 5000},
                   "nhl:sog": {"auc": .66, "n": 80000}})

    def walk(sport, entries, market):
        R.put({"mlb:moneyline": {"auc": .61, "n": 900, "kind": "game"}}, path=path)      # the daily upkeep, meanwhile
        return type("Rep", (), {"pairs": _pairs() if market == "pts" else _pairs()[:40]})()

    with _swap(logwalk, walk=walk, load_entries=lambda conn, sport, market: [1]):
        R.measure(None, "cbb", markets=("pts", "ast"), log=lambda _s: None, path=path)
    now = R.load(path)
    assert now["mlb:moneyline"]["auc"] == .61, "written while the walk ran, and kept"
    assert now["cbb:pts"]["auc"] > .9 and now["nhl:sog"]["auc"] == .66
    assert "cbb:ast" not in now, "a market with too few games left is still taken off"

    def lines(conn, sport):
        R.put({"nba:reb": {"auc": .64, "n": 70000}}, path=path)
        return [G.GameRank("mlb", "moneyline", games_seen=900, pairs=[], note="100 quoted games, needs 400"),
                G.GameRank("mlb", "total", games_seen=900, pairs=[(.6, True)] * 500, auc=.58)]

    with _swap(G, measure=lines):
        G.measure_and_store(None, "mlb", log=lambda _s: None, path=path)
    now = R.load(path)
    assert now["nba:reb"]["auc"] == .64 and now["mlb:total"]["auc"] == .58 and "mlb:moneyline" not in now


def test_the_command_the_hockey_check_prints_measures_hockey():
    from engine import db
    cmd = re.search(r"python3 -m engine\.rankfit ([a-z ]+)", (ROOT / "engine" / "nhlcheck.py").read_text(encoding="utf-8"))
    ran = []

    class Conn:
        def close(self):
            ran.append("closed")

    out = io.StringIO()
    with _swap(db, connect=lambda *a, **k: Conn()), _swap(R, measure=lambda conn, sport: ran.append(sport),
                                                         weekly=lambda conn: ran.append("weekly") or ["nba"],
                                                         load=lambda *a: {}), contextlib.redirect_stdout(out):
        assert R.main(cmd.group(1).split()) == 0 and ran == ["nhl", "closed"], ran
        ran.clear()
        assert R.main([]) == 1 and ran == ["weekly", "closed"], "with nothing asked it is the weekly run"
        ran.clear()
        assert R.main(["measure", "cricket"]) == 2 and R.main(["measure"]) == 2 and ran == [], "and says so when asked for no league"
    assert "measure LEAGUE" in out.getvalue()
    src = (ROOT / "engine" / "rankfit.py").read_text(encoding="utf-8")
    assert src.rstrip().endswith('if __name__ == "__main__":\n    raise SystemExit(main())')


def test_its_last_line_says_what_was_measured_and_what_is_under_the_bar():
    store = {"nba:pts": {"auc": .66, "fitted_at": "2026-12-30"}, "cbb:pts": {"auc": .58, "fitted_at": "2026-12-30"},
             "nhl:goals": {"auc": .55, "fitted_at": "2026-12-23"}}
    assert R.last_word(store, day="2026-12-30") == "ranks: 2 markets measured; under 0.6: cbb pts"
    assert R.last_word({}, ["nba"], day="2026-12-30") == "ranks: 0 markets measured; not measured: nba; under 0.6: none"
    assert not re.search(r"Error|Exception|Traceback", R.last_word({}, ["nba"], day="2026-12-30"))


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
