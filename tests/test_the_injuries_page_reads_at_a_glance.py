"""The injuries and news page reads at a glance (29 December 2026).

Seen on a 390 px phone with the league's own lists: a headline shared its row with its source and had about 105 px, six to
eight lines each, so 15 headlines were 1,683 px (1,104 now); and "By team" was 32 plain rows of figures. Each headline has
the row to itself now, and each club its mark and a bar of its men out (red) and questionable (amber), all on one scale.
On a desktop both lists run in two columns, where a name and its status stood 1,000 px apart.

    python3 tests/test_the_injuries_page_reads_at_a_glance.py
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")
CSS = (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")


def _fn(name):
    i = JS.index(f"function {name}(")
    return JS[i:JS.index("\n}\n", i) + 3]


def _node(call):
    node = shutil.which("node")
    if not node:
        return None
    js = ("const escapeHtml=(s)=>String(s), safeHref=(s)=>s, teamMarkIn=(s,t)=>`<img ${s} ${t}>`, injRow=()=>'', state={sport:'nfl'};"
          "const NEWS_MAX_AGE_S = 4 * 86400;" + _fn("injTeamBlock") + _fn("newsSectionHTML") + f"console.log({call});")
    out = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-800:]
    return out.stdout


def test_each_clubs_bar_is_its_own_count_on_one_scale():
    for out_n, maybe, most in ((11, 2, 13), (8, 0, 13), (0, 3, 13), (6, 1, 7)):
        sev = {"out": out_n, "maybe": maybe, "most": most, "abbr": "TEN"}
        html = _node(f"injTeamBlock('Tennessee Titans', [], {json.dumps(sev)})")
        if html is None:
            return
        got = {k: float(v) for k, v in re.findall(r'<i class="(bad|warn)" style="width:([\d.]+)%"', html)}
        want = {k: round(100 * n / most, 1) for k, n in (("bad", out_n), ("warn", maybe)) if n}
        assert got == want, (sev, got, want)
        assert "<img nfl TEN>" in html
    for cls in ("bad", "warn"):          # out is red and questionable amber, as the words beside them are
        assert re.search(r"\.it-bar > i\.%s \{ background: var\(--%s\)" % (cls, cls), CSS), cls
    quiet = _node("injTeamBlock('Somewhere State', [{}], {out: 0, maybe: 0, most: 13, abbr: ''})")
    assert "it-bar" not in quiet and "<img" not in quiet and "no designations" in quiet


def test_the_scale_is_the_club_with_the_most_men_down():
    body = JS[JS.index("async function renderInjuries("):JS.index("function injTeamBlock(")]
    assert "Object.values(severity).map((v) => v.out + v.maybe)" in body and "severity[t].most = most" in body


def test_a_headline_has_its_row_and_its_source_is_under_it():
    html = _node("newsSectionHTML('nfl', {sports: {nfl: [{title: 'A headline', link: 'https://x.test/a', source: 'A paper',"
                 " epoch: Date.now() / 1000 - 7200}]}})")
    if html is None:
        return
    assert "rb-row" not in html, "the record's four-column grid squeezed the headline"
    row = html[html.index('class="ijn-row"'):]
    assert row.index("A headline</a>") < row.index("A paper · 2h ago")
    rule = re.search(r"\n\.ijn-row \{([^}]*)\}", CSS).group(1)
    assert "display: grid" in rule and "columns" not in rule, "one column: the headline, then its source"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
