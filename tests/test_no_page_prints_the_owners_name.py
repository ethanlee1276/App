"""No page prints the owner's first name (30 December 2026; CLAUDE.md: "Code and docs say \"the owner\"").

The Record's Most Likely section said its rows were staked "at [first name]'s call", and three engine notes that reach a
card or a parlay's refusal carried the name with a date. Four scripts also held comments written as HTML inside a page's
template: those are not comments to the browser's download. They were sent to every visitor and drawn into the page, 41 of
them, two with the name. Written as ${/* ... */""} they are dropped before the file is sent (engine/shrink.py), which took
1.8 KB off the first visit.

The name may stand where the law wants the operator's (Terms, Privacy) and on the Discord page, whose lines are about the
owner's own picks in the owner's own words. It is read from the Terms here, so this file does not hold it either.

CONTROL: the files before fail all three; so do the name put back in any one sentence and one HTML comment put back."""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import shrink                                                                   # noqa: E402

TERMS = (ROOT / "web" / "terms.html").read_text(encoding="utf-8")
NAME = re.search(r"between you and <b>(\w+) \w+</b>, an individual doing business as", TERMS).group(1)
DISCORD = "js/account.js"
#: Printed on the server's own screen, or read by a test: no page draws them.
NOT_A_PAGE = {"engine/datause.py", "engine/db.py", "engine/juicereel.py", "engine/mlb/xstatsfit.py", "engine/todo.py",
              "engine/wiremap.py"}


def _served(path):
    rel = path.relative_to(ROOT / "web").as_posix()
    text = path.read_text(encoding="utf-8")
    return rel, (shrink.trimmed(rel, text) if rel in shrink.FILES else
                 shrink.strip_js(text) if rel.endswith(".js") else re.sub(r"<!--.*?-->", "", text, flags=re.S))


def test_no_served_script_or_page_carries_it():
    seen = {}
    for path in sorted((ROOT / "web" / "js").glob("*.js")) + sorted((ROOT / "web").glob("*.html")):
        rel, text = _served(path)
        if NAME in text:
            seen[rel] = text.count(NAME)
    legal = {k for k in seen if k.startswith(("terms", "privacy"))}
    assert {"terms.html", "privacy.html"} <= legal, "the operator is named where the law wants it"
    assert set(seen) - legal == {DISCORD}, f"say \"the owner\": {sorted(set(seen) - legal - {DISCORD})}"
    account = _served(ROOT / "web" / "js" / "account.js")[1]
    i, j = account.index("const DISCORD_PERKS = ["), account.index('<ul class="d', account.index("dc-body"))
    assert account.count(NAME) - account[i:j].count(NAME) <= 1, "the Discord page's lines only (and one old comment)"


def test_no_served_script_carries_an_html_comment():
    left = {}
    for path in sorted((ROOT / "web" / "js").glob("*.js")):
        rel, text = _served(path)
        if "<!--" in text:
            left[rel] = text.count("<!--")
    assert not {k: n for k, n in left.items() if (k, n) != (DISCORD, 1)}, (
        f"every visitor downloads these and the page draws them: write ${{/* … */\"\"}} instead: {left}")


def test_no_engine_sentence_carries_it():
    bad = []
    for path in sorted(ROOT.glob("*_build.py")) + sorted((ROOT / "engine").rglob("*.py")):
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8")
        if rel in NOT_A_PAGE or NAME not in text:
            continue
        tree = ast.parse(text)
        loose = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}           # docstrings
        bad += [f"{rel}:{n.lineno}" for n in ast.walk(tree) if isinstance(n, ast.Constant)
                and isinstance(n.value, str) and NAME in n.value and id(n) not in loose]
    assert not bad, f"a note a page can print says \"the owner\": {bad}"
    from engine.cfb.model import NOT_A_POWER_GAME
    from engine.parlays import SAME_LINEUP_HR_REASON
    assert "the owner’s call" in NOT_A_POWER_GAME and "the owner’s rule" in SAME_LINEUP_HR_REASON, "still attributed"


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
