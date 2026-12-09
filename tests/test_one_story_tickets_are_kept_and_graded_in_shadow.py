"""One-story tickets: legs that all win in the sim's likeliest game script, kept and graded in shadow (the audit's 5.7).

9 December 2026: "Build tickets whose legs all win in the sim's most likely game script ('Lions lead early, Gibbs
closes it out'). Grade them against tickets built the current way." (docs/AUDIT_2026-12_PLAN.md H21.) What is held:
  * the builder joins the legs that come in most often in the likeliest script, one a player, each leg's own chance
    between STORY_FLOOR and STORY_CEIL, no "under" on a yes-or-no market;
  * every football, basketball and hockey sim builds them; the build keeps them with the pre-game sim and never in
    the page's file; the graded sims grade them as a book settles a parlay;
  * `homecheck.py stories` reads them against the posted tickets of their length: not proven yet, holds and no.

Run directly: `python3 tests/test_one_story_tickets_are_kept_and_graded_in_shadow.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import homecheck  # noqa: E402
from engine import losepaths as LP  # noqa: E402
from engine import simrecord as SR  # noqa: E402
from engine import storyread as ST  # noqa: E402


def _scripts(n=100):
    # games 0-59 the likeliest script, 60-99 another
    return {"of": bytearray([0] * 60 + [1] * 40), "words": ["home ahead", "away ahead"], "count": [60, 40]}


def _over(won_in_top, won_else):
    """An over that comes in on the first `won_in_top` of the 60 script games and `won_else` of the other 40."""
    return bytearray([1] * won_in_top + [0] * (60 - won_in_top) + [1] * won_else + [0] * (40 - won_else))


def test_the_ticket_joins_the_legs_that_win_together_in_the_likeliest_script():
    table = {("A", "rec_yds"): _over(50, 10),       # 60% overall, 83% in the script
             ("B", "rush_yds"): _over(45, 15),      # 60%, 75%
             ("C", "pass_yds"): _over(30, 35),      # 65%, 50%: a good leg, the wrong script
             ("A", "receptions"): _over(55, 10),    # A's second leg: one a player
             ("D", "anytime_td"): _over(10, 10),    # 20% yes, 80% no: no under on a yes-or-no market
             ("E", "pts"): _over(60, 39)}           # 99%: a sure thing, left out

    def outcomes(leg):
        return table.get((leg["player"], leg["market"]))

    legs = [{"player": p, "team": "T", "market": m, "line": 1.5} for p, m in table]
    got = LP.story(outcomes, _scripts(), legs)
    assert got["how"] == "home ahead" and got["share"] == 0.6
    two = next(t for t in got["tickets"] if t["n"] == 2)
    assert [(l["player"], l["market"], l["side"]) for l in two["legs"]] == [("A", "receptions", "over"),
                                                                              ("B", "rush_yds", "over")], two
    assert all(l["player"] != "E" for t in got["tickets"] for l in t["legs"]), "no sure thing"
    assert not any(l["market"] == "anytime_td" and l["side"] == "under" for t in got["tickets"] for l in t["legs"])
    assert 0 < two["joint"] < 1 and 0 < two["in_script"] <= 1
    under = [c for c in got["tickets"] for l in c["legs"] if l["side"] == "under"]
    assert all(l["market"] != "anytime_td" for t in under for l in t["legs"])
    assert LP.story(outcomes, None, legs) == {} and LP.story(outcomes, _scripts(), []) == {}


def test_every_sim_builds_them_and_the_page_never_carries_them():
    import test_sim_game as T
    from engine import simgame as S
    legs = [{"player": "HOM Receiver 1", "team": "HOM", "market": "rec_yds", "line": 60.5},
            {"player": "HOM Back", "team": "HOM", "market": "rush_yds", "line": 55.5},
            {"player": "AWY Receiver 1", "team": "AWY", "market": "rec_yds", "line": 55.5},
            {"player": "AWY Back", "team": "AWY", "market": "rush_yds", "line": 50.5}]
    out = S.run(T._inputs(), trials=600, date="2026-12-07", cal_rounds=2, cal_trials=300, legs=legs)
    story = out["story"]
    assert story and story["tickets"], story
    for t in story["tickets"]:
        assert len({l["player"] for l in t["legs"]}) == t["n"], "one leg a player"
    for name in ("simgame", "simcourt", "simrink"):
        src = (ROOT / "engine" / f"{name}.py").read_text(encoding="utf-8")
        assert 'out["story"] = LP.story(lambda leg: leg_outcomes(match, runs, leg), runs.scripts, legs)' in src, name
    build = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    i = build.index('story = doc.pop("story", None)')
    assert i < build.index("write(full_dir, fname, doc)", i), "dropped before the page's file is written"
    assert "SR.save_pregame(full_dir, dict(doc, story=story) if story else doc, inputs, league)" in build
    assert "story" in SR.KEEP_KEYS


def test_the_graded_sims_grade_them_as_a_book_settles_a_parlay():
    sim = {"away": "AWY", "home": "HOM", "spread": -3.0, "total": 44.5, "props": [], "parlays": [],
           "story": {"tickets": [
               {"n": 2, "joint": 0.4, "in_script": 0.5, "apart": 0.36,
                "legs": [{"player": "A Back", "market": "rush_yds", "side": "over", "line": 50.5},
                         {"player": "B End", "market": "receptions", "side": "under", "line": 4.5}]},
               {"n": 2, "joint": 0.4, "in_script": 0.5, "apart": 0.36,
                "legs": [{"player": "A Back", "market": "rush_yds", "side": "over", "line": 70.5},
                         {"player": "B End", "market": "receptions", "side": "under", "line": 4.5}]},
               {"n": 2, "joint": 0.4, "in_script": 0.5, "apart": 0.36,
                "legs": [{"player": "Nobody", "market": "rush_yds", "side": "over", "line": 50.5},
                         {"player": "B End", "market": "receptions", "side": "under", "line": 4.5}]}]}}
    lines = {SR.name_key("A Back"): {"rush_yds": 61.0}, SR.name_key("B End"): {"receptions": 3.0}}
    row = SR.grade_game(sim, {"away": 17, "home": 24}, lines)
    assert [t["result"] for t in row["story"]] == [1.0, 0.0], row.get("story")
    assert row["story"][0] == {"n": 2, "joint": 0.4, "in_script": 0.5, "apart": 0.36, "result": 1.0}


def test_the_read_says_not_proven_holds_and_no():
    def rows(story_won, posted_won, n_story, n_posted):
        out = []
        for i in range(n_story):
            out.append({"story": [{"n": 2, "joint": 0.42, "result": 1.0 if i < story_won else 0.0}],
                        "parlays": [{"n": 2, "hit": 0.44, "result": 1.0 if i * n_posted // n_story < posted_won else 0.0}
                                    for _ in range(max(1, n_posted // n_story))]})
        return out

    few = ST.judge(ST.tickets(rows(40, 40, 100, 300))[2])
    assert ST.verdict(few).startswith("not proven yet: 100 story"), ST.verdict(few)
    better = ST.judge(ST.tickets(rows(140, 120, 240, 480))[2])
    assert better["story_hit"] > better["posted_hit"] and ST.verdict(better).startswith("holds"), better
    same = ST.judge(ST.tickets(rows(100, 200, 240, 480))[2])
    assert ST.verdict(same).startswith("no"), same
    assert ST.tickets([{"parlays": [{"n": 2, "result": 1.0}]}]) == {}, "a game with no story ticket is not compared"
    assert "stories" in homecheck.CHECKS and homecheck.CHECKS["stories"][2] is False
    src = (ROOT / "engine" / "storyread.py").read_text(encoding="utf-8")
    for word in ("INSERT", "UPDATE ", "DELETE", "write_text", ".commit(", "_write("):
        assert word not in src, word


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
