"""Each of MLB's rules is behind its own switch, and the read says which earn their place (the December audit's MLB fix
#6; the owner's yes, 9 December 2026: "MLB's rules behind a switch each", the off-season job).

docs/MODEL_AUDIT_MLB.md 4.3 could not run the brief's ablation: `engine/mlb/rules.apply_mlb_rules` applied every rule in
one pass. Now each rule has a name (rules.RULE_KEYS) and a switch (QB_MLB_RULES_OFF, every rule on unless named), a rule
switched off still records its check, passed and marked, and blocks nothing; the walk keeps each prop's checks and its
game's day, so `homecheck.py mlbrules` (engine/mlb/ablate) scores every rule switched off from one walk a market, on
props priced at a real book line from the second half of 2026, one unit a pick. Nothing switches itself.

    python3 tests/test_each_mlb_rule_is_switched_and_ablated.py
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.pop("QB_MLB_RULES_OFF", None)

from engine.mlb import ablate as AB, rules as R               # noqa: E402
from engine.mlb.models import MLBGame                          # noqa: E402
from engine.backtest import SettledProp                        # noqa: E402


def _rec(**kw):
    base = dict(grade="A", stake_units=0.5, odds=-115, confidence=8.0, edge=0.05, has_market=True, book="FanDuel")
    base.update(kw)
    return SimpleNamespace(**base)


def _decide(rec, off=None, market="strikeouts"):
    prop = SimpleNamespace(market=market, lineup_spot=3, player="A Pitcher")
    game = MLBGame(home="HOM", away="AWY", park="generic")
    proj = SimpleNamespace(warnings=[])
    return R.apply_mlb_rules(rec, prop, game, proj, off=off)


def test_every_rule_on_by_default_and_a_pick_passes_every_check():
    d = _decide(_rec())
    assert d.recommend is True and [c["key"] for c in d.checks] == [
        "grade", "kelly", "pregame", "confidence", "edge", "juice", "book"], d.checks
    assert d.recommend == all(c["passed"] for c in d.checks)
    assert R.rules_off() == frozenset()


def test_a_rule_switched_off_passes_says_so_and_blocks_nothing():
    thin = _rec(edge=0.001)
    d = _decide(thin)
    assert d.recommend is False and any("Edge too small" in w for w in d.warnings)
    d2 = _decide(thin, off=("edge",))
    assert d2.recommend is True and not any("Edge too small" in w for w in d2.warnings)
    edge = next(c for c in d2.checks if c["key"] == "edge")
    assert edge["passed"] is True and edge["value"].endswith("(switched off)"), edge
    # The control: switching another rule off does not admit it.
    assert _decide(thin, off=("juice",)).recommend is False


def test_the_box_switch_reads_names_and_ignores_typos():
    os.environ["QB_MLB_RULES_OFF"] = "edge, Juice ,edgee,,"
    try:
        assert R.rules_off() == frozenset({"edge", "juice"})
        assert _decide(_rec(edge=0.001, odds=-400)).recommend is True, "both named rules are off on this box"
        assert _decide(_rec(edge=0.001, confidence=2.0)).recommend is False, "an unnamed rule still holds"
    finally:
        os.environ.pop("QB_MLB_RULES_OFF", None)
    assert _decide(_rec(edge=0.001)).recommend is False


def test_a_replay_is_the_rules_as_written_whatever_the_box_says():
    src = (ROOT / "engine" / "mlb" / "backtest.py").read_text(encoding="utf-8")
    assert "apply_mlb_rules(rec, prop, g, proj, config, off=off if off is not None else ())" in src
    assert 'key=f"{date}|{e[\'name\']}"' in src and "checks.append(decision.checks)" in src
    pipe = (ROOT / "engine" / "mlb" / "pipeline.py").read_text(encoding="utf-8")
    assert "decision = apply_mlb_rules(rec, prop, game, proj, config)" in pipe, "the board reads the box's switch"


def _s(day, odds, won, basis="book"):
    line = 1.5
    return SettledProp(player="P", market="strikeouts", line=line, odds=odds, hit_prob=0.6, projection=2.0,
                       actual=2.0 if won else 1.0, side="OVER", basis=basis, key=f"{day}|P")


def _c(**passed):
    keys = ("grade", "kelly", "pregame", "confidence", "edge", "juice", "book")
    return [{"key": k, "passed": passed.get(k, True)} for k in keys]


def test_the_ablation_scores_each_rule_off_on_the_held_out_book_priced_half():
    rows = [
        (_s("2026-07-02", -110, True), _c()),                   # a pick, won
        (_s("2026-07-03", -110, False), _c()),                  # a pick, lost
        (_s("2026-07-04", 150, True), _c(edge=False)),          # refused for its edge, would have won +1.5
        (_s("2026-07-05", -120, False), _c(edge=False)),        # refused for its edge, would have lost
        (_s("2026-07-06", -300, True), _c(juice=False)),        # refused for its juice, would have won +0.33
        (_s("2026-06-20", -110, True), _c()),                   # first half: out of the read
        (_s("2026-07-07", -110, True, basis="naive"), _c()),    # no real price: out of the read
    ]
    held = AB.held(rows)
    assert len(held) == 5
    v = AB.variants(held)
    base = v["rules as written"]
    assert (base["n"], base["wins"], base["units"]) == (2, 1, round(100 / 110 - 1, 2)), base
    e = v["edge off"]
    assert (e["n"], e["added"]["n"], e["dropped"]) == (4, 2, 0), e
    assert e["added"]["units"] == 0.5, "the edge bar refused +1.5 and -1: it cost half a unit here"
    j = v["juice off"]
    assert j["added"]["n"] == 1 and j["added"]["units"] == 0.33
    assert v["grade off"]["added"]["n"] == 0 and v["grade off"]["dropped"] == 0
    lines = AB._line("edge off", e)
    assert "adds 2 (+0.50u" in lines and "drops 0" in lines, lines
    assert AB.payout(150) == 1.5 and abs(AB.payout(-110) - 100 / 110) < 1e-12


def test_the_box_can_ask():
    hc = (ROOT / "homecheck.py").read_text(encoding="utf-8")
    assert '"mlbrules": (mlbrules, ' in hc
    assert "homecheck.py mlbrules" in (ROOT / "docs" / "RUN_NEXT.md").read_text(encoding="utf-8")
    assert "homecheck.py mlbrules" in (ROOT / "docs" / "WHEN_YOU_ARE_HOME.md").read_text(encoding="utf-8")
    assert set(AB.ABLATE) <= set(R.RULE_KEYS) and AB.HELD_FROM == "2026-07-01"


if __name__ == "__main__":
    import inspect
    fns = [fn for name, fn in list(globals().items()) if name.startswith("test_") and inspect.isfunction(fn)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
