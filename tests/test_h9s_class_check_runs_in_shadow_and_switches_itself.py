"""H9's class check runs in shadow beside the page's, and the page switches to it only when its test passes
(engine/gameparlays h9_loose and rank_checks; engine/parlayledger tier_h9; engine/ticketaudit switch, refresh,
adopted; engine/maintenance's learners).

The owner, 9 December 2026, of every decision that day: "I say yes to everything if you think everything improves
the site". H9 (docs/AUDIT_2026-12_PLAN.md): the Best Parlays page's Top tier over-claims, its two-leg tickets 50 of
131 (38%) against 48% said on the whole record, while Strong's hit 50% against 45%; its two-leg class check asks for
the likeliest legs (Safe or Balanced, every leg 60% or more). The registered alternative: a two-leg ticket's class
check asks what a three-leg one's does, only that it is not a long shot (Pop or better). What is held here:

  * a two-leg Pop that passes every other check is Strong on the page and Top by H9's check; a long shot is not
    Top either way; a Safe ticket is Top both ways; a three-leg ticket's checks do not change;
  * each ticket counted at its start is journaled both ways (``tier`` the page's, ``tier_h9`` H9's), the first
    reading standing;
  * the switch waits on H9; it passes only when H9 holds and the shadow's Top beats the page's Top with its interval
    reaching zero (CONTROL: H9 holding while the shadow's Top also over-claims fails, and so does H9 failing);
  * the verdict is kept and, once decided, never read again; on a pass the page's ranking and the journal's ``tier``
    read H9's check (CONTROL: waiting, the same ticket stays Strong).

Run directly: `python3 tests/test_h9s_class_check_runs_in_shadow_and_switches_itself.py`
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["QB_MODELS_DIR"] = tempfile.mkdtemp()

from engine import gameparlays as GP  # noqa: E402
from engine import parlayledger as PL  # noqa: E402
from engine import ticketaudit as TA  # noqa: E402


def _fresh():
    p = Path(os.environ["QB_MODELS_DIR"]) / TA.STORE
    if p.exists():
        p.unlink()


def _leg(player, p=0.62):
    return {"player": player, "team": "BOS", "market": "points", "side": "OVER", "line": 20.5, "odds": -150,
            "book": "FanDuel", "p": p}


def _t(*players, cls, joint, p=0.62):
    return {"legs": [_leg(x, p) for x in players], "joint": joint, "class": cls, "one_book": {"book": "FanDuel"},
            "playable": True, "take_dec": 2.6, "naive_dec": 2.5}


POP2 = _t("P1", "P2", cls="pop", joint=0.30, p=0.55)
SAFE2 = _t("S1", "S2", cls="safe", joint=0.44, p=0.66)
LONG2 = _t("L1", "L2", cls="long", joint=0.20, p=0.45)
POP3 = _t("T1", "T2", "T3", cls="pop", joint=0.27)


def _tier(t, kind, loose=False):
    return GP.rank_tier(GP.rank_checks(t, kind, "nba", loose))


def test_a_two_leg_pop_is_top_by_h9s_check_and_strong_by_the_pages():
    assert (_tier(POP2, "twos"), _tier(POP2, "twos", True)) == ("strong", "top")
    assert GP.rank_checks(POP2, "twos", "nba")["class2"] is False
    assert GP.rank_checks(POP2, "twos", "nba", True)["class"] is True and "class2" not in GP.rank_checks(POP2, "twos", "nba", True)
    assert (_tier(SAFE2, "twos"), _tier(SAFE2, "twos", True)) == ("top", "top")
    assert (_tier(LONG2, "twos"), _tier(LONG2, "twos", True)) == ("strong", "strong"), "a long shot is never Top"
    assert GP.rank_checks(POP3, "threes", "nba") == GP.rank_checks(POP3, "threes", "nba", True)
    assert GP.RANK_AGAINST["class"].startswith("a long shot"), "the page has the words for a loose class check"
    page = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    assert "class: \"a long shot by the classes (under 25% together)\"" in page


def _game(**lists):
    return {"away": "BOS", "home": "NYK", "game": "BOS@NYK", "date": "2026-12-10", **lists}


def test_each_ticket_is_journaled_both_ways_as_its_game_starts():
    _fresh()
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    PL.ensure_schema(c)
    assert {"tier", "tier_h9"} <= {r[1] for r in c.execute("PRAGMA table_info(parlays)")}
    PL.ensure_schema(c)                                     # a second pass adds nothing and raises nothing
    day = "2026-12-10"
    PL.log_game_parlays(c, {"games": [_game(twos=[POP2, SAFE2, LONG2], threes=[POP3])]}, "nba", day)
    PL.mark_started_games(c, {"games": [_game(twos=[POP2, SAFE2, LONG2], threes=[POP3], kept="7:30 PM ET")]},
                          "nba", day)
    got = {r["legs_key"].split("|")[0]: (r["tier"], r["tier_h9"])
           for r in c.execute("SELECT legs_key, tier, tier_h9 FROM parlays")}
    assert got == {"p1": ("strong", "top"), "s1": ("top", "top"), "l1": ("strong", "strong"),
                   "t1": ("top", "top")}, got
    # The first reading stands, both ways.
    PL.mark_started_games(c, {"games": [_game(twos=[dict(POP2, playable=False)], kept="x")]}, "nba", day)
    assert c.execute("SELECT tier, tier_h9 FROM parlays WHERE legs_key LIKE 'p1%'").fetchone()[:] == ("strong", "top")


def _rows(top_said=0.48, top_hits=45, pop_hits=150, others=100):
    """Forward rows: 150 Top tickets (the page's and the shadow's), 300 two-leg Pops (Strong on the page, Top in the
    shadow), and ``others`` Strong ones by both checks."""
    out = []

    def add(tier, h9, said, won):
        out.append({"date": "2026-12-12", "at_start": 1, "tier": tier, "tier_h9": h9, "modeled_joint": said,
                    "status": "won" if won else "lost", "pnl_units": 1.5 if won else -1.0, "quoted_dec": None,
                    "kind": "two", "sport": "nba"})
    for i in range(150):
        add("top", "top", top_said, i < top_hits)
    for i in range(300):
        add("strong", "top", 0.38, i < pop_hits)
    for i in range(others):
        add("strong", "strong", 0.45, i < others // 2)
    return out


def test_the_switch_waits_on_h9_then_passes_only_when_the_shadow_beats_the_page():
    short = [r for r in _rows() if r["tier"] != "top"] + _rows()[:20]
    assert TA.switch(short)[0] == "waiting" and "20 of 150" in TA.switch(short)[1]
    assert TA.h9(_rows())[0] == "holds"
    state, words = TA.switch(_rows())
    assert state == "pass", words
    assert "450 tickets" in words and "Pop or better from the next build" in words
    # CONTROL: H9 holds, but the Pops the shadow adds over-claim too, so its Top does no better.
    state, words = TA.switch(_rows(pop_hits=75))
    assert TA.h9(_rows(pop_hits=75))[0] == "holds" and state == "fail", words
    assert "keeps its class check" in words
    # CONTROL: the page's Top hits its claim, so H9 fails and nothing switches.
    assert TA.h9(_rows(top_hits=72))[0] == "fails" and TA.switch(_rows(top_hits=72))[0] == "fail"
    # History is never read.
    old = [dict(r, date="2026-12-01") for r in _rows()]
    assert TA.switch(old)[0] == "waiting"


def test_the_verdict_is_kept_and_a_pass_ranks_the_page_by_h9s_check():
    _fresh()
    c = sqlite3.connect(":memory:")
    PL.ensure_schema(c)
    v = TA.refresh(c, today="2026-12-10")
    assert v["state"] == "waiting" and "read_on" not in v and TA.load() == v and not TA.adopted()
    gp = {"sport": "nba", "games": [_game(twos=[POP2, SAFE2])]}
    assert [e["tier"] for e in GP.rank_parlays(gp, "nba")["twos"]] == ["top", "strong"], "CONTROL: the page's check"
    assert PL.kept_tiers(_game(twos=[POP2]), "nba") == {PL.legs_key(POP2["legs"]): "strong"}
    TA.save({"state": "pass", "words": "passes", "at": "2026-12-20", "read_on": "2026-12-20"})
    assert TA.adopted() and GP.h9_loose()
    assert TA.refresh(None)["read_on"] == "2026-12-20", "a decided verdict is never read again"
    ranked = GP.rank_parlays(gp, "nba")["twos"]
    assert [e["tier"] for e in ranked] == ["top", "top"] and ranked[0]["against"] == [], ranked
    assert PL.kept_tiers(_game(twos=[POP2]), "nba") == {PL.legs_key(POP2["legs"]): "top"}
    TA.save({"state": "fail", "words": "fails", "at": "2026-12-20", "read_on": "2026-12-20"})
    assert not TA.adopted() and TA.refresh(None)["state"] == "fail"
    _fresh()
    text = "\n".join(TA.report(c))
    assert "H9's class check (two-leg tickets by Pop or better, in shadow): waiting on H9" in text, text


def test_the_settle_pass_reads_the_switch_beside_h8s():
    src = (ROOT / "engine" / "maintenance.py").read_text(encoding="utf-8")
    assert 'verdicts["H9 class"] = {"state": ticketaudit.refresh(lconn).get("state")}' in src
    assert src.index('verdicts["H8 tiers"]') < src.index('verdicts["H9 class"]')
    gp = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    body = gp[gp.index("def rank_parlays("):gp.index("def attach_ranked(")]
    assert body.count("h9_loose()") == 1, "read once a build, not once a ticket"
    assert "rank_checks(t, kind, sp, loose)" in body


if __name__ == "__main__":
    fns = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
