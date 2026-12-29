"""The Pick of the Day is drawn like every other pick (29 December 2026).

On the simplified page its card alone had no face, and the leagues were emojis where the rest of the site draws their marks.
On its own page our chance and the chance its price needs were a line of small print, where Most Likely (the board it comes
from) draws them as a ring with a mark. Same ring here, and it has to say the pick's own numbers.

    python3 tests/test_the_pick_of_the_day_is_drawn_like_every_other_pick.py
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
POTD = (WEB / "js" / "potd.js").read_text(encoding="utf-8")
SIMPLE = (WEB / "js" / "simple.js").read_text(encoding="utf-8")
APP = (WEB / "js" / "app.js").read_text(encoding="utf-8")


def _fn(src, name):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _node(js):
    node = shutil.which("node")
    if not node:
        return None
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def _ring(pick, card=None):
    return _node('const escapeAttr=(s)=>String(s), OB_TIER_WORD={};' + _fn(APP, "obShownProb") + _fn(APP, "obRingHTML")
                 + _fn(POTD, "pdRingHTML") + f"console.log(JSON.stringify(pdRingHTML({json.dumps(pick)}, {json.dumps(card or {})})));")


def test_the_ring_says_our_chance_and_the_mark_what_the_price_needs():
    for p, need in ((0.63, 0.66), (0.71, 0.5), (0.555, 0.6214)):
        html = _ring({"source": "likely", "model_prob": p, "price_implied": need, "tier": "strong"})
        if html is None:
            return
        full = 2 * 3.141592653589793 * 21
        drawn = float(re.search(r'stroke-dasharray="([\d.]+) ', html).group(1)) / full
        assert abs(drawn - p) < 0.002, (p, drawn)
        assert f"<b>{int(p * 100 + .5)}%</b>" in html
        turned = float(re.search(r"rotate\(([\d.]+) 24 24\)", html).group(1)) / 360
        assert abs(turned - need) < 0.001 and f"needs {round(need * 100)}%" in html, (need, turned)


def test_no_ring_for_a_number_that_is_not_ours():
    sharp = _ring({"model_prob": 0.6, "price_implied": 0.55, "evidence": "sharp"})
    if sharp is None:
        return
    assert sharp == "", "a pick chosen by the sharp book's fair does not wear our chance"
    assert _ring({"source": "likely", "model_prob": None, "price_implied": 0.55}) == ""
    bare = _ring({"model_prob": 0.6}, {"source": "likely"})
    assert "<b>60%</b>" in bare and "pd-need" not in bare, "no price, no mark"


def test_the_simple_card_has_its_face_whatever_the_bet():
    picks = [{"market": "receptions", "player": "A Man", "team": "NYG", "headshot": "h.png"}, {"market": "spread", "player": "NYG", "team": "NYG"},
             {"market": "moneyline", "team": "RICE"}, {"market": "total", "player": "NYG", "team": "NYG"}]
    got = _node("const sfFace=(n,t,s,h,z)=>`face ${n} ${t} ${h} ${z}`, teamMarkIn=(s,t,z)=>`mark ${s} ${t} ${z}`,"
                " teamMark=(t,z,m,s)=>`own ${t} ${z}`, leagueMark=(s,z)=>`league ${s} ${z}`;" + _fn(SIMPLE, "sfPotdFace")
                + f"console.log(JSON.stringify({json.dumps(picks)}.map((p) => sfPotdFace(p, 'nfl', {{RICE: {{}}}}))));")
    if got is None:
        return
    assert got == ["face A Man NYG h.png 56", "mark nfl NYG 56", "own RICE 56", "league nfl 56"], got
    assert "${sfPotdFace(pick, s, card.marks)}<span class=\"sf-pick-what\">" in SIMPLE


def test_the_simple_page_draws_the_leagues_own_marks():
    line = next(x for x in SIMPLE.splitlines() if x.startswith("const sfLogo ="))
    assert "leagueMark(s, n)" in line and "SPORT_META" not in line, line


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
