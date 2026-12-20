"""A phone draws the current board, with stale work available on navigation."""
import json
from pathlib import Path
import shutil
import subprocess

APP = (Path(__file__).resolve().parents[1] / "web/js/app.js").read_text(encoding="utf-8")


def run_js(source):
    if not shutil.which("node"):
        print("SKIP node unavailable")
        return None
    return json.loads(subprocess.run(["node", "-"], input=source, text=True,
                                     capture_output=True, check=True, timeout=10).stdout)


def test_a_phone_keeps_only_the_latest_hidden_work():
    board = APP[APP.index("const OFFSCREEN_PAGES = ["):APP.index("function renderAll() {")]
    got = run_js(board + """
      const draws = [], pending = [], state = {view:"home"};
      const setTimeout = fn => pending.push(fn);
      const document = {getElementById(id) { return {closest() {
        return {id: 'view-' + id, classList: {contains: c => id === 'home' && c === 'active'}};
      }}; }};
      _singleScreen = true;
      BOARD_BLOCKS.length = 0;
      let version = 1;
      BOARD_BLOCKS.push(['home', () => draws.push('home' + version)],
                        ['live', () => draws.push('live' + version)]);
      for (const n of [1, 2]) {
        version = n;
        drawBoard();
        drawOrDefer('edge', () => draws.push('edge' + n));
        idleStale();
      }
      drawStale('live'); drawStale('live');
      drawStale('edge'); drawStale('edge');
      console.log(JSON.stringify([pending.length, draws]));
    """)
    if got is not None:
        assert got == [0, ["home1", "home2", "live2", "edge2"]], got


def test_no_geometry_reads_at_the_top():
    pin = APP[APP.index("function pinRows() {"):APP.index("function pinRowsSoon()")]
    got = run_js(pin + """
      let reads = 0, cleared = [];
      const _readerY = 0, PIN_ROWS = '.picks-switch, .subnav-wrap';
      const document = {
        body: {classList:{contains: () => false}},
        querySelector: () => ({getBoundingClientRect(){reads++;return {bottom:40}}}),
        documentElement: {get clientWidth(){reads++;return 390}},
        querySelectorAll: s => s.includes('.pinned') ? [{classList:{remove(...ks){cleared=ks}}}] : []
      };
      const window = {get scrollY(){reads++;return 0}};
      pinRows();
      console.log(JSON.stringify([reads,cleared]));
    """)
    if got is not None:
        assert got == [0, ["pinned", "pin-held", "pin-covered"]], got


if __name__ == "__main__":
    test_a_phone_keeps_only_the_latest_hidden_work()
    test_no_geometry_reads_at_the_top()
    print("2 tests passed.")
