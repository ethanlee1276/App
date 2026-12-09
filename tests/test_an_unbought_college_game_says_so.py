"""A college game whose player props the pull does not buy says so (9 December 2026).

The owner: college basketball is "not getting any most likely picks or game report picks or parlays". The board
had them (12 Most Likely picks, 12 game parlays and 4 SGPX at 1:25 PM ET), on the night's 8 biggest games, the ones
the pull prices players for (nba_build.college_board_games, named in the board's `board_games`). Every other game's
page, 46 of the night's 54, said "No prop prices for this game yet" and "Books usually post them on game day": a
promise that never came true for it, since the pull never asks for its props. Now a college game still to tip and
not bought says it has no prop picks tonight and why, with the count bought; a bought game, a game under way or
over (a bought game leaves the list once it tips), and every other league keep the words they had.

    python3 tests/test_an_unbought_college_game_says_so.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")


def _fn(name: str) -> str:
    i = DETAIL.index(f"function {name}(")
    return DETAIL[i:DETAIL.index("\n}\n", i) + 2]


def test_the_page_asks_only_where_no_prop_is_there():
    assert "const unbought = props.length ? 0 : unboughtCollege(g);" in DETAIL
    i = DETAIL.index('<div id="gp-sec-props">')
    block = DETAIL[i:DETAIL.index("</div>`}</div>", i)]
    assert ': unbought ? "No player props for this game tonight" : "No prop prices for this game yet"' in block
    assert "We price player props for the night’s ${unbought} biggest college games" in block
    assert "so it has\n               its lines and its report but no prop picks." in block
    # The old promise stays for a game whose prices may still come.
    assert "Books usually post them on game day; the ones that clear the edge bar land here." in block


def test_which_games_are_unbought():
    node = shutil.which("node")
    if not node:
        print("  (node not installed: the function's run is skipped; its words are checked above)")
        return
    prog = """
      const src = require('fs').readFileSync(process.argv[1], 'utf8');
      globalThis.state = {};
      eval('globalThis.unboughtCollege = ' + src);
      const run = (sport, data, g) => { state.sport = sport; state.data = data; return unboughtCollege(g); };
      const board = { board_games: ['MSU@MD', 'USU@BYU', 'WVU@PITT'] };
      console.log(JSON.stringify([
        run('cbb', board, { away: 'MSU', home: 'MD' }),                          // bought
        run('cbb', board, { away: 'NE', home: 'BC' }),                           // not bought: the count
        run('cbb', board, { away: 'NE', home: 'BC', live: { state: 'live' } }),  // under way
        run('cbb', board, { away: 'NE', home: 'BC', live: { state: 'final' } }), // over
        run('cbb', board, { away: 'NE', home: 'BC', live: { state: 'pre' } }),   // still to tip
        run('nba', board, { away: 'NE', home: 'BC' }),                           // another league
        run('cbb', {}, { away: 'NE', home: 'BC' }),                              // a board that names none
        run('cbb', { board_games: [] }, { away: 'NE', home: 'BC' }),             // every game under way
        run('cbb', board, null),
        run('cbb', null, { away: 'NE', home: 'BC' }),
      ]));
    """
    fn = ROOT / "tests" / "_unbought_fn.js"
    fn.write_text(_fn("unboughtCollege"), encoding="utf-8")
    try:
        out = subprocess.run([node, "-e", prog, str(fn)], capture_output=True, text=True, timeout=60)
    finally:
        fn.unlink()
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [0, 3, 0, 0, 3, 0, 0, 0, 0, 0], out.stdout


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
