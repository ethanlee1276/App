"""Fantasy's Rankings list men who play, and say what the order is for.

30 December 2026, the live page in the week of most leagues' finals: Todd Gurley stood 37th, Tom Brady 98th, Drew Brees
101st, with Antonio Brown, Julian Edelman, Ezekiel Elliott and Rob Gronkowski under them. Sleeper keeps a retired
player's rank and often leaves him "active"; he is on no club, which the draft board asked and the Rankings did not. And
the order is a draft's, for a whole season: nothing said so, and twelve of its first 150 were out or on injured reserve
with no word beside their names.

Run directly: `python3 tests/test_the_rankings_list_nobody_who_has_stopped_playing.py`
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import fantasy_ranks as FR                         # noqa: E402

PAGE = open(os.path.join(ROOT, "web", "js", "fantasy.js"), encoding="utf-8").read()


def _man(first, last, rank, team, pos="RB", **more):
    return {"first_name": first, "last_name": last, "position": pos, "search_rank": rank, "team": team, "active": True, **more}


BLOB = {"1": _man("Jahmyr", "Gibbs", 1, "DET"), "2": _man("Todd", "Gurley", 2, None),
        "3": _man("Tom", "Brady", 3, "", pos="QB"), "4": _man("Puka", "Nacua", 4, "LAR", pos="WR"),
        "5": {k: v for k, v in _man("Drew", "Brees", 5, None, pos="QB").items() if k != "team"}}


def _fn(name):
    i = PAGE.index(f"function {name}(")
    return PAGE[i:PAGE.index("\n}\n", i) + 3]


def _node(js):
    got = subprocess.run(["node", "-e", "const escapeHtml = (s) => String(s);\n" + js], capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-800:]
    return json.loads(got.stdout)


def test_a_man_on_no_club_is_not_ranked():
    assert FR.from_sleeper(BLOB) == {"jahmyr gibbs": 1, "puka nacua": 2}
    rows = FR.build({"board": [{"player": "Jahmyr Gibbs"}]}, BLOB)["rows"]
    assert [r["player"] for r in rows] == ["Jahmyr Gibbs", "Puka Nacua"], rows


def test_our_own_board_still_ranks_whom_it_ranks_and_a_list_with_no_clubs_keeps_everybody():
    rows = FR.build({"board": [{"player": "Todd Gurley"}]}, BLOB)["rows"]
    assert "Todd Gurley" in [r["player"] for r in rows], "the board answers for its own rows"
    bare = {k: {a: b for a, b in v.items() if a != "team"} for k, v in BLOB.items()}
    assert len(FR.from_sleeper(bare)) == 5


def test_the_page_says_the_order_is_for_a_draft_and_marks_who_is_out():
    got = _node("const _ffWeek = { listed: { 'Lamar Jackson': { status: 'Ir' }, 'Drake Maye': { status: 'Out' }, 'A B': { status: 'Questionable' } } };"
                + _fn("ffPhase") + _fn("ffRanksForHTML") + _fn("ffOutChip")
                + "console.log(JSON.stringify([ffRanksForHTML({usage_through_week: 16}), ffRanksForHTML({usage_through_week: 18}),"
                + " ffOutChip('Lamar Jackson'), ffOutChip('Drake Maye'), ffOutChip('A B'), ffOutChip('C D')]));")
    now, after, ir, out, q, none = got
    assert "draft order" in now and "open <b>This week</b>" in now
    assert "The fantasy season is over" in after and "This week" not in after
    # It added "next season's comes in August": nothing in the build turns the order over on a date, so none is promised.
    assert "from how it went" in after and "August" not in after and "next season" not in after, after
    assert ">IR<" in ir and ">Out<" in out and q == "" and none == ""
    room = _fn("rankBoardHTML")
    assert room.index("ffRanksForHTML(_ffData)") < room.index("rank-card"), "said before the table"
    assert "ffOutChip(r.player)" in _fn("renderRankBoard")


def test_the_words_under_the_table_are_true():
    text = _fn("renderRankBoard")
    assert "Every rookie is absent" not in text, "in season a rookie is on our board by what he has done"
    assert "not that it ranked them" in text


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name); n += 1
    print(f"{n} tests passed.")
