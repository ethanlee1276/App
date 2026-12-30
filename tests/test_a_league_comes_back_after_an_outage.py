"""A league whose board did not load comes back as soon as the site answers (web/js/app.js _loadNow; 29 December 2026).

The page keeps the tag of each league's last board and sends it with the next ask, so an unchanged board is not sent twice
(304, "you have it"). It keeps the boards of only three leagues. Open the NFL, look at three other leagues, lose the
connection and tap the NFL again: "Couldn't load". Then the site was back, and every ask still carried the first board's
tag: "you have it", said of a board the tab had let go. The card stayed through every Retry until the NFL's next build.
A member handed the public copy in the same way kept the locked page. The tag goes with the board now.

A server that answers with an error has not said "there is no such file": only a 404 is "not built yet". And the home page
sent back for a missing file, with a 200, has said it (the live site does that until its new Caddy settings are in).

CONTROL: on the code before, the first two fail (the 304 kept the empty board, and the locked one) and so do the other
three: 500, 403, 429 and 522 each read "not built", a 500 left the standings page calling itself quiet, and the home page
sent for a missing file was an outage.
"""
import json
import shutil
import subprocess

FULL = {"date": "2026-12-29", "live_picks": [{"player": "A"}], "recommendations": [{"pick": "x"}], "games": [{"id": "g"}]}
LOCKED = {"date": "2026-12-29", "live_picks": [], "recommendations": [], "games": [{"id": "g"}],
          "locked": {"live_picks": 1}, "locked_reason": "subscription"}


def _loads(steps):
    """`_loadNow` once per step from a league whose board was let go but whose tag was not: what each leaves on the page."""
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    import test_open_bets_vanish as V          # the same stand-ins for the loader's surroundings
    js = (V._STUBS + "const BOARD_RETRY_CODES = new Set([502, 503, 504]);\n" + V._fn("normalizeSlate") + "\n" + V._fn("refreshLikelyPrices") + "\n" + V._fn("locksAwayWhatWeHold") + "\n"
          + V._fn("lightNameFor") + "\n" + V._board_mem() + "\n" + V._fn("_loadNow", kind="async function") + """
const load = _loadNow, asked = [], net = fetch;
fetch = async (u, o) => { const tag = ((o || {}).headers || {})["If-None-Match"] || ""; asked.push(tag); const r = await net(u, o);
  return tag && r.ok && r.headers.get("ETag") === tag ? { ok: false, status: 304, headers: r.headers } : r; };      // as the server does
_boardTags["/api/recommendations"] = '"first"'; _boardFor = "/api/mlb/recommendations"; state.data = { games: [] };
(async () => { const out = [];
  for (const plan of """ + json.dumps(steps) + """) { PLAN = plan; asked.length = 0; await _loadNow(true);
    const d = state.data || {}; out.push([d.unread === undefined ? null : d.unread, !!d.locked_reason, (d.recommendations || []).length, asked[0]]); }
  console.log(JSON.stringify(out)); })().catch((e) => { console.error(e); process.exit(3); });
""")
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout.strip().splitlines()[-1])


GONE = [{"throw": True}, {"throw": True}]
BACK = [{"body": FULL, "headers": {"ETag": '"first"'}}]


def test_the_card_goes_with_the_first_answer():
    got = _loads([GONE, BACK])
    if got is not None:
        assert got[0][:3] == [True, False, 0], got
        assert got[1] == [None, False, 1, ""], (got[1], "asked without the tag of a board this tab does not hold")


def test_a_member_handed_the_public_copy_gets_the_board_at_the_next_ask():
    got = _loads([[{"ok": False, "status": 502}, {"body": LOCKED}], BACK])
    if got is not None:
        assert got[0][:3] == [None, True, 0], got
        assert got[1] == [None, False, 1, ""], got[1]


def test_only_no_such_file_is_not_built_yet():
    for code, unread in ((404, False), (500, True), (403, True), (429, True), (502, True), (522, True)):
        got = _loads([[{"ok": False, "status": code}, {"ok": False, "status": code}]])
        if got is None:
            return
        assert got[0][0] is unread, (code, got)


def _boards(answers):
    """What `boardFetch` hands back for each answer and whether the page counts the file as out of reach."""
    if not shutil.which("node"):
        print("      (skipped: node not installed)")
        return None
    import test_open_bets_vanish as V
    js = ("const _wire = new Map(), BOARD_RETRY_MS = 1, BOARD_RETRY_CODES = new Set([502, 503, 504]); let say; const refreshStaleBar = () => {};\n"
          "const fetch = async () => new Response(say[1], { status: say[0], headers: { 'Content-Type': say[2] } });\n"
          + V._fn("boardFetch", kind="async function") + "\n(async () => { const out = []; for (say of " + json.dumps(answers)
          + ") { let r = null; try { r = await boardFetch('data/a.json?x'); } catch (e) {} out.push([r && r.status, _wire.get('data/a.json')]); }"
          " console.log(JSON.stringify(out)); })();")
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_a_servers_error_is_counted_as_out_of_reach():
    got = _boards([[200, "{}", "application/json"], [500, "{}", "application/json"], [522, "x", "text/html"], [404, "", "text/plain"],
                   [401, "{}", "application/json"], [402, "{}", "application/json"], [502, "", "text/html"]])
    if got is not None:
        assert got == [[200, True], [500, False], [522, False], [404, True], [401, True], [402, True], [None, False]], got


def test_the_home_page_sent_for_a_missing_file_is_no_such_file():
    got = _boards([[200, "<!doctype html>", "text/html; charset=utf-8"]])
    if got is not None:
        assert got == [[404, True]], got


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
