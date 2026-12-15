"""The Record names every market it tunes, and every market a long shot or the desk settles (15 December 2026).

Found looking for raw keys after the owner's Live tab screenshot ("Alex Sarr OVER 0.5 fg3m", fixed in d9ccaaff):
the Record's self-tuning rows ("The model tunes itself") printed the journal's own key, so a row read "pts", "fg3m"
or "kalshi_ml", and a ladder's "ast · alternate lines". And four markets the record carries had no word in
engine/markets, so the page title-cased them: the NBA's double-double long shots ("Double Double") and the
prediction desk's two books ("Kalshi Ml", "Kalshi Wx"). These hold:

  * engine/markets names all four, as the doubles panel and the sim pages spell the long shots;
  * a self-tuning row says its market in the engine's words (`recTunedMarket` over `marketWord`), and a ladder's
    key keeps "alternate lines".

Run directly: `python3 tests/test_the_record_names_every_tuned_market.py`
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import markets                       # noqa: E402

import _app                                       # noqa: E402

REC = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")


def test_the_four_unnamed_markets_have_words():
    for key, word in (("double_double", "Double-double"), ("triple_double", "Triple-double"),
                      ("kalshi_ml", "Kalshi Game Winner"), ("kalshi_wx", "Kalshi Weather")):
        assert markets.WORDS.get(key) == word, (key, markets.WORDS.get(key))
        assert markets.label(key) != markets.prettify(key), key


def test_a_tuned_row_says_its_market_in_words():
    i = REC.index("function recSelfTuningSection(")
    fn = REC[i:REC.index("\n}\n", i)]
    assert "${escapeHtml(recTunedMarket(m.market))}" in fn, "the row names its market through the engine's words"
    assert "String(m.market" not in fn, "no row prints the journal's key"
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    code = ("let _marketWords = " + json.dumps(markets.WORDS) + ";\n" + _app.decl("marketWord") + "\n"
            + _app.decl("recTunedMarket") + "\n"
            + "console.log(JSON.stringify(['pts', 'fg3m', 'ast@ladder', 'pts@ladder', 'kalshi_ml', 'double_double',"
              " 'sog', 'a_new_market', ''].map(recTunedMarket)));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got == ["Points", "3-Pointers Made", "Assists · alternate lines", "Points · alternate lines",
                   "Kalshi Game Winner", "Double-double", markets.WORDS["sog"], "A New Market", "—"], got


if __name__ == "__main__":
    fns = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
