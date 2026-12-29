"""A game report opens on the score we expect and each club's chance (29 December 2026).

The report's answer, who wins and by what score, was the small print of a folded section, under a screen of words. Its
first thing is a scoreboard now (js/report.js forecastHTML): the visitors on the left, the home side on the right, the
points the spread and the total put each at, and one bar shared by their chances. Every number has to be the one the
report's own words say (engine/gamereport.sec_verdict), so the drawing is checked against those words here.

    python3 tests/test_a_report_opens_on_the_game_at_a_glance.py
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import gamereport as R  # noqa: E402

JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "report.css").read_text(encoding="utf-8")
NAMES = {"JAX": "Jaguars", "DAL": "Cowboys"}


def _fn(name):
    i = JS.index(f"  function {name}(")
    return JS[i:JS.index("\n  }\n", i) + 5]


def _draw(reports, closed=False):
    node = shutil.which("node")
    if not node:
        return None
    js = ("const escapeHtml=(s)=>String(s), escapeAttr=escapeHtml, teamName=(t)=>t, teamMarkIn=(s,t)=>`<img ${s} ${t}>`;"
          f"const CLOSED={json.dumps(closed)};" + _fn("sidePoints") + _fn("forecastHTML")
          + f"console.log(JSON.stringify({json.dumps(reports)}.map(([r,s,f]) => forecastHTML(r,s,f))));")
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def _report(sport="nfl", **g):
    base = {"home": "DAL", "away": "JAX", "date": "2099-12-27", "home_ml": 140, "away_ml": -160, "spread": 3.0, "total": 57.5}
    sec = R.sec_verdict(R.Ctx(dict(base, **g), {}, sport=sport, names=NAMES, meta={}, conn=None))
    return {"home": "DAL", "away": "JAX", "sections": [sec]}, sec


def _said(sec):
    return " ".join(x for b in sec["blocks"] if b["type"] == "list" for x in b["items"])


def test_the_points_drawn_are_the_points_the_words_say():
    for spread, total in ((3.0, 57.5), (-4.5, 223.5), (-3.0, 44.0), (0.5, 41.0), (-7.0, 38.5), (-13.5, 61.0)):
        rep, sec = _report(spread=spread, total=total)
        said = re.search(r"The lines expect about (.+?)\.(?:\s|$)", _said(sec)).group(1)
        want = {n: next(v for k, v in re.findall(r"(Jaguars|Cowboys) ([\d.]+\d|\d+)", said) if k == n) for n in ("Jaguars", "Cowboys")}
        out = _draw([[rep, "nfl", False]])
        if out is None:
            return
        got = re.findall(r'gr-glance-n(?: fav)?">([^<]+)<', out[0])
        assert got == [want["Jaguars"], want["Cowboys"]], (spread, total, got, want)


def test_each_side_of_the_bar_is_that_clubs_chance_and_they_make_100():
    for ml in ((140, -160), (-250, 205), (-110, -110), (-155, 135), (-300, 245)):
        rep, sec = _report(home_ml=ml[0], away_ml=ml[1])
        b = sec["blocks"][0]
        out = _draw([[rep, "nfl", False]])
        if out is None:
            return
        bars = re.findall(r'<i class="(fav)?" style="width:(\d+)%">', out[0])
        assert len(bars) == 2 and sum(int(w) for _, w in bars) == 100, bars
        mine = bars[0 if b["team"] == "JAX" else 1]
        said = re.search(r"to win, an? (\d+)% chance", _said(sec)).group(1)
        assert mine == ("fav", said), (b["team"], b["chance"], bars)
        assert out[0].index("JAX") < out[0].index("DAL"), "the visitors stand on the left"
        bright = [bool(f) for f in re.findall(r'gr-glance-n( fav)?">', out[0])]
        assert bright == [b["team"] == "JAX", b["team"] == "DAL"], ("the bright number is the club we call", b["team"], bright)


def test_a_chance_on_the_half_is_the_one_the_sentence_says():
    """The block keeps three places: .685 can be 68.49 or 68.51, and the sentence beside it was rounded before that."""
    for said in (68, 69):
        sec = {"key": "verdict", "blocks": [{"type": "winner", "team": "DAL", "name": "Cowboys", "chance": 0.685},
                                            {"type": "list", "items": [f"The Cowboys are favored: to win, a {said}% chance."]}]}
        out = _draw([[{"home": "DAL", "away": "JAX", "sections": [sec]}, "nfl", False]])
        if out is None:
            return
        assert re.findall(r"width:(\d+)%", out[0]) == [str(100 - said), str(said)], out[0]


def test_a_league_with_a_fixed_spread_shows_chances_and_its_total_not_points():
    rep, _ = _report(sport="nhl", spread=-1.5, total=6.5)
    out = _draw([[rep, "nhl", False]])
    if out is None:
        return
    big = re.findall(r'gr-glance-n(?: fav)?">([^<]+)<', out[0])
    assert all(x.endswith("%") for x in big) and sum(int(x[:-1]) for x in big) == 100, big
    assert "6.5 goals in all" in out[0] and "point spread" not in out[0], out[0]


def test_a_started_game_says_expected_and_a_report_with_no_call_draws_nothing():
    rep, sec = _report()
    was = _draw([[rep, "nfl", False]], closed=True)
    if was is None:
        return
    assert "What we expected" in was[0]
    other = {"home": "DAL", "away": "JAX", "sections": [{"key": "short", "blocks": [{"type": "list", "items": ["x"]}]}]}
    lost = {"home": "BUF", "away": "MIA", "sections": [sec]}          # a call on neither club
    assert _draw([[other, "nfl", False], [lost, "nfl", False], [rep, "ufc", True]]) == ["", "", ""]


def test_it_is_the_first_thing_in_the_reports_card():
    assert '<div class="card gr-card">${forecastHTML(r, sport, fight)}' in JS
    for cls in set(re.findall(r"gr-glance[a-z-]*", _fn("forecastHTML"))):
        assert f".{cls}" in CSS, cls


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
