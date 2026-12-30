"""The forecast test says which price it is held against, and counts the same bets on both sides (30 December 2026).

The Why us page said "Forecast test: beating the close" and the Record "Scored against the closing price". The test has
never read a closing price: it holds our chance against the price at the book we bet, its cut taken out, as it stood when
we bet (ledger.calibration: fair = hit_prob - edge). The page also called that one book's price "the books' fair prices",
0.2477 where the field's own is 0.2482. And beside the field's error over the picks that have a field price (2,058 on that
morning's record) stood ours over all of them (2,930), so the two could part by which picks were counted alone.

CONTROL: on the code before it every test fails; the first with the sign turned (ours read as the closer of the two)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_FEEDSTATE_DIR", tempfile.mkdtemp())
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import ledger as L                                  # noqa: E402

REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")


def _fn(src, name):
    at = src.index(f"function {name}(")
    return src[at:src.index("\n}\n", at) + 3]


def _node(js):
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-600:]
    return json.loads(out.stdout)


def _calibration():
    """Two picks with a field price, where the field was closer; two without one, where we were nearly right."""
    conn = L.connect(":memory:")
    for i, (p, edge, field, status) in enumerate(((0.70, 0.05, 0.55, "lost"), (0.70, 0.05, 0.60, "lost"),
                                                  (0.95, 0.05, None, "won"), (0.95, 0.05, None, "won"))):
        conn.execute("INSERT INTO bets (sport,date,player,market,side,line,odds,hit_prob,edge,fair_consensus,status,"
                     "stake_units,category) VALUES ('nba','2026-12-01',?,'pts','OVER',20.5,-110,?,?,?,?,1,'main')",
                     (f"P{i}", p, edge, field, status))
    conn.commit()
    return L.calibration(conn)


def test_ours_and_the_fields_are_counted_on_the_same_picks():
    cal = _calibration()
    assert cal["n"] == 4 and cal["n_consensus"] == 2
    assert cal["brier_consensus"] == round((0.55 ** 2 + 0.60 ** 2) / 2, 4)
    assert cal["brier_edge_consensus"] < 0, ("the field was closer on both of the picks it priced", cal)
    assert cal["brier_model_consensus"] == 0.49, cal
    assert cal["brier_edge_consensus"] == round((0.55 ** 2 + 0.60 ** 2) / 2 - 0.49, 4), cal


def test_the_record_prints_the_pair_it_compares():
    v = _fn(REC, "recordVerdictHTML")
    assert "ours = cal.brier_model_consensus ?? cal.brier_model" in v
    assert v.count("(forecast error ${ours} against ${cal.brier_consensus} over ${cal.n_consensus} picks") == 2, v[:400]


def test_the_records_scores_name_the_price_they_are_held_against():
    got = _node("const escapeHtml = String;\n" + _fn(REC, "scoreRule") + _fn(REC, "calScoreBlock")
                + "console.log(JSON.stringify(calScoreBlock({brier_model: .2472, brier_market: .2477, brier_edge: .0005,"
                  " logloss_model: .6875, logloss_market: .6885, logloss_edge: .001, ece: .024})));")
    if got is not None:
        said = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", got))
        assert "the price at the book we bet, its cut taken out, as it stood when we bet" in said, said
        assert "closing" not in said and "the close" not in said, said


def test_why_us_says_whose_price_and_never_the_close():
    at = APP.index("  const bt = !cal ? []")
    code = APP[at:APP.index("  const tile = (k, v, sub)", at)]
    tile = APP[APP.index('${tile("Forecast test"'):]
    tile = tile[2:tile.index("brierLine)}") + len("brierLine)")]
    cals = [{"brier_edge": 0.0005, "brier_model": 0.2472, "brier_market": 0.2477, "brier_edge_consensus": -0.001,
             "brier_model_consensus": 0.2492, "brier_consensus": 0.2482}, {"brier_edge": 0.0005, "brier_model": 0.2472,
             "brier_market": 0.2477}, None]
    got = _node(f"const say = (cal) => {{ const tile = (k, v, sub) => [k, v, sub];\n{code}\nreturn {tile}; }};\n"
                f"console.log(JSON.stringify({json.dumps(cals)}.map(say)));")
    if got is None:
        return
    field, book, none = got
    assert field[1] == "not yet" and "the books’ fair prices came closer to what happened than our chances" in field[2]
    assert "0.2492 against 0.2482" in field[2] and "Shown anyway" in field[2], field
    assert book[1] == "closer" and "than the price at the book we bet (forecast error 0.2472 against 0.2477" in book[2], book
    assert none[1:] == ["—", "accrues as picks settle"], none
    assert "the close" not in " ".join(field + book), got


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
