"""A phone draws the current board, with stale work available on navigation."""
import json
from pathlib import Path
import shutil
import subprocess

APP = (Path(__file__).resolve().parents[1] / "web/js/app.js").read_text(encoding="utf-8")


PRODLINE = (Path(__file__).resolve().parents[1] / "web/js/prodline.js").read_text(encoding="utf-8")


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


def test_the_record_keeps_its_place_when_the_league_changes():
    got = run_js("""
      const window = {}, state = {view: "likely", sport: "nba"};
      const el = {innerHTML: "Explanation", dataset: {}, remove(){this.removed=true}};
      const document = {getElementById: () => ({querySelector: () => el, lastElementChild: el})};
      const loadRecordOnce = async () => ({product_lines:{likely:{nba:{settled:125,win_rate:.6}}}});
    """ + PRODLINE + """
      (async () => {
        await window.prodLineFill("likely");
        const filled = el.innerHTML.includes("60.0%");
        state.sport = "mlb";
        await window.prodLineFill("likely");
        console.log(JSON.stringify([filled, !!el.removed, el.innerHTML]));
      })();
    """)
    if got is not None:
        assert got == [True, False, "Explanation"], got


def test_the_phone_does_not_measure_hidden_strip_buttons():
    arrows = APP[APP.index("function syncStripArrowsNow()"):].split("\n}", 1)[0] + "\n}"
    got = run_js(arrows + """
      let reads = 0, _singleScreen = true;
      const games = {children: [1], classList: {contains: () => false},
        get scrollWidth() {reads++; return 600}, clientWidth: 400, scrollLeft: 0};
      const prev = {style: {}}, next = {style: {}};
      const document = {getElementById: id => id === "games" ? games : id === "games-prev" ? prev : next};
      syncStripArrowsNow();
      const phoneReads = reads;
      _singleScreen = false;
      syncStripArrowsNow();
      console.log(JSON.stringify([phoneReads, prev.style.visibility, next.style.visibility]));
    """)
    if got is not None:
        assert got == [0, "hidden", "visible"], got


def test_the_record_waits_for_the_sidebar():
    boot = APP[APP.index("// §9: the standing record"):APP.index("\ninitMasthead();")]
    got = run_js("""
      let draws = 0, target, callback, closed = false;
      function renderStandingRecord(){draws++}
      const document = {getElementById: id => id};
      class IntersectionObserver {
        constructor(fn){callback = fn}
        observe(el){target = el}
        disconnect(){closed = true}
      }
    """ + boot + """
      if (callback) callback([{isIntersecting: false}]);
      const before = draws;
      if (callback) callback([{isIntersecting: true}]);
      console.log(JSON.stringify([before, draws, target, closed]));
    """)
    if got is not None:
        assert got == [0, 1, "sidebar", True], got


if __name__ == "__main__":
    test_a_phone_keeps_only_the_latest_hidden_work()
    test_no_geometry_reads_at_the_top()
    test_the_record_keeps_its_place_when_the_league_changes()
    test_the_phone_does_not_measure_hidden_strip_buttons()
    test_the_record_waits_for_the_sidebar()
    print("5 tests passed.")
