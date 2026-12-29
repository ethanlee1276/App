"""A man ruled out after his parlay posted is said on the parlay, and it offers no bet (web/js/report.js `legNews`,
`outWords`, `newsWatch`, web/js/bestparlays.js `bpNews`, web/js/simple.js `sfNews`, web/js/reportpicks.js `rpSgpxOut`,
engine/simplefeed.py; 29 December 2026).

A posted ticket never changes, so once a man on it was ruled out every page went on saying Bet it: 108 of the 6,693
tickets graded since 16 November had a leg that never counted, 38 of the 150 three-leg football touchdown SGPX among
them. Boards are built 20 to 40 minutes apart; the injury watch (engine/reportwatch) writes its free file every five.
So the page reads that file, and under the leg it says what was seen since the ticket went up, and when. Held here:

  * a man ruled out after it posted is out; one ruled out in the quarter of an hour before was missed by the build that
    posted him, and is out too; earlier than that, on another club, or cleared again since, he is not;
  * a ticket with a man out has no Bet it and is under the others of its list, and it does not leave;
  * every other ticket keeps its Bet it, and a doubtful or questionable man is said and nothing more;
  * the page left open says it at the watch's next read, and nothing moves under a reader who has scrolled;
  * the card over a posted report no longer says to wait for an update that cannot come.

    python3 tests/test_a_ruled_out_leg_is_said_on_its_parlay.py      (QB_BROWSER_TESTS=1 for the pages)
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import simplefeed as SF                                   # noqa: E402

UTC = dt.timezone.utc
POSTED = dt.datetime(2030, 12, 17, 23, 0, tzinfo=UTC)


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _at(minutes):
    return _iso(POSTED + dt.timedelta(minutes=minutes))


def _up(player, team, to, minutes, **kw):
    return dict({"player": player, "team": team, "pos": "WR", "from": "Questionable", "to": to, "injury": "Ankle",
                 "at": _at(minutes)}, **kw)


def _doc(updates, game="WAS@NYG", sport="nfl", at=1):
    return {"generated_at": _at(at), "every_s": 300, "leagues": {sport: {"checked_at": _at(at), "notes": [], "games": {
        game: {"home": game.split("@")[1], "away": game.split("@")[0], "updates": updates, "news": []}}}}}


def _node(doc, body):
    """``body`` run with js/report.js loaded and the watch's file read: what it returns."""
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        return None
    js = f"""
      const vm = require('vm'), fs = require('fs');
      const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => '&#' + c.charCodeAt(0) + ';');
      const ctx = {{ window: {{}}, escapeHtml: esc, escapeAttr: esc, icon: () => '', playerAvatar: () => '', console,
        slugify: (s) => String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-'), teamName: (t) => t, plural: (n, w) => n + ' ' + w,
        tzTime: (d) => d.toISOString().slice(11, 16), state: {{ sport: 'nfl', data: {{}} }},
        bookTileHTML: () => '', bookHomeTilesHTML: () => '',
        fetch: () => Promise.resolve({{ ok: true, json: () => Promise.resolve({json.dumps(doc)}) }}) }};
      vm.createContext(ctx);
      vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'report.js'))}, 'utf8'), ctx);
      const R = ctx.window.QBReport;
      (async () => {{ await R.newsRead(); process.stdout.write(JSON.stringify((() => {{ {body} }})())); }})();"""
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _leg(updates, player="Malik Nabers", team="NYG", since=_at(0), game="WAS@NYG"):
    return _node(_doc(updates), f"return R.legNews('nfl', {json.dumps(game)}, {json.dumps({'player': player, 'team': team})}, "
                                f"{json.dumps(since)});")


def test_a_man_ruled_out_since_the_ticket_posted_is_out():
    if _node(_doc([]), "return 1;") is None:
        return
    got = _leg([_up("Malik Nabers", "NYG", "Out", 41)])
    assert got == {"out": True, "tone": "down", "player": "Malik Nabers", "words": "Ruled out (ankle) · seen 23:41"}, got
    assert _leg([_up("Malik Nabers", "NYG", "Injured Reserve", 5)])["words"].startswith("On injured reserve (ankle)")
    assert _leg([_up("Malik Nabers", "NYG", "Injured Reserve", 5)])["out"]
    # A reporter's word, before the club's own.
    got = _leg([_up("Malik Nabers", "NYG", "Day-To-Day", 9, word="out")])
    assert got["out"] and got["words"] == "Expected to miss the game (ankle) · seen 23:09", got
    # The build that posted him had not seen it: a quarter of an hour, no more.
    assert _leg([_up("Malik Nabers", "NYG", "Out", -14)])["out"]
    assert _leg([_up("Malik Nabers", "NYG", "Out", -16)]) is None


def test_and_nobody_else_is():
    if _node(_doc([]), "return 1;") is None:
        return
    out = _up("Malik Nabers", "NYG", "Out", 20)
    assert _leg([out], player="Cam Skattebo") is None
    assert _leg([out], team="WAS") is None, "a man of that name on the other club"
    assert _leg([out], game="DAL@PHI") is None, "another game"
    assert _leg([out], since="") is None, "not posted: nothing is said"
    # Cleared again since: his last word is the one that counts, whatever order the file has them in.
    for ups in ([_up("Malik Nabers", "NYG", "Active", 50), out], [out, _up("Malik Nabers", "NYG", "Active", 50)]):
        got = _leg(ups)
        assert got == {"out": False, "tone": "up", "player": "Malik Nabers", "words": "Cleared to play · seen 23:50"}, got
    # In doubt: said, and the ticket is still a bet.
    got = _leg([_up("Malik Nabers", "NYG", "Questionable", 12)])
    assert got == {"out": False, "tone": "warn", "player": "Malik Nabers",
                   "words": "Now questionable (ankle) · seen 23:12"}, got
    got = _leg([_up("Malik Nabers", "NYG", "Doubtful", 12)])
    assert (got["out"], got["tone"]) == (False, "down"), got
    assert _leg([_up("Malik Nabers", "NYG", "Questionable", -10)]) is None, "known when it posted"


def _report(posted=True):
    legs = [{"pick": "Malik Nabers over 4.5 receptions", "player": "Malik Nabers", "team": "NYG"},
            {"pick": "Jayden Daniels over 24.5 rushing yards", "player": "Jayden Daniels", "team": "WAS"}]
    bets = [{"player": x["player"], "market": "rec", "side": "Over", "line": 4.5, "odds": -120} for x in legs]
    other = [dict(legs[1]), {"pick": "Cam Skattebo over 11.5 rushes", "player": "Cam Skattebo", "team": "NYG"}]
    at = {"posted_at": _at(0)} if posted else {}
    return {"game": "WAS@NYG", "watch_at": _at(-60), "minutes": 4, "sections": [
        dict({"key": "parlays", "title": "Parlays", "blocks": [{"type": "parlays", "items": [
            {"title": "Two-leg parlay 1", "price_line": "x", "legs": legs, "bet_legs": bets},
            {"title": "Two-leg parlay 2", "price_line": "x", "legs": other, "bet_legs": bets}]}]}, **at),
        dict({"key": "card", "title": "Our picks", "blocks": [{"type": "picks", "items": [
            {"rank": 1, "player": "Malik Nabers", "team": "NYG", "pick": "Malik Nabers over 4.5 receptions",
             "price": "DraftKings -115", "chance": 0.68}]}]}, **at)]}


def _html(posted=True, updates=()):
    doc = _doc(list(updates))
    return _node(doc, f"""const html = R.html({json.dumps(_report(posted))}, {{ watch: R.gameNews('nfl', 'WAS@NYG'), sport: 'nfl' }});
      return {{ cards: html.split('<div class="gr-parlay">').slice(1).map((c) => c.split('</section>')[0]), all: html.replace(/\\s+/g, ' ') }};""")


def test_the_reports_own_parlay_says_so_and_offers_no_bet():
    got = _html(updates=[_up("Malik Nabers", "NYG", "Out", 41)])
    if got is None:
        return
    his, other = got["cards"]
    bet = 'class="betit"'
    assert "Don’t bet this one as written: Malik Nabers is out, so that leg won’t count." in his and bet not in his, his
    assert re.search(r'gr-leg-news down">Ruled out \(ankle\) · seen 23:41<', his), his
    assert bet in other and "gr-leg-news" not in other and "gr-parlay-out" not in other, other
    assert re.search(r'gr-pick-head.*?gr-leg-news down">Ruled out', got["all"]), "his own pick says it as well"
    # Nothing seen, or only in doubt: both are still bets.
    assert all(bet in c for c in _html(updates=[])["cards"])
    his, other = _html(updates=[_up("Malik Nabers", "NYG", "Questionable", 41)])["cards"]
    assert bet in his and bet in other and 'gr-leg-news warn">Now questionable' in his


def test_the_card_over_a_posted_report_does_not_say_to_wait():
    got = _html(updates=[_up("Malik Nabers", "NYG", "Out", 41)])
    if got is None:
        return
    card = got["all"][:got["all"].index("gr-card")] if "gr-card" in got["all"] else got["all"]
    assert "What we posted never changes, so don’t bet these as written." in card and "Wait for the next" not in card, card
    # A report whose picks are still to post is written again: that one is worth the wait.
    early = _html(posted=False, updates=[_up("Malik Nabers", "NYG", "Out", 41)])
    assert "Wait for the next update before betting these." in early["all"] and "so don’t bet" not in early["all"]
    assert all('class="betit"' in c for c in early["cards"]), "not posted: the build takes him off itself"


def test_the_simple_feed_says_when_each_parlay_posted():
    B = __import__("test_a_parlay_page_left_open_takes_started_ones_off")
    board = B._football()
    now = dt.datetime(2099, 11, 12, 23, 30, tzinfo=UTC)
    for x in board["game_parlays"]["games"]:
        x["posted_at"] = "2099-11-12T23:00:00Z"
    got = SF.parlays(board, "nfl", now)
    assert got and {c.get("posted_at") for c in got} == {"2099-11-12T23:00:00Z"}, got[:1]
    # …an SGPX ticket when it went up, which can be after the day's first ones.
    S = __import__("test_sgpx_leaves_the_parlay_pages_at_its_first_start")
    day = dt.datetime(2030, 12, 17, 23, 0, tzinfo=UTC)
    sg = S._board(day, day + dt.timedelta(hours=2))
    e = sg["sgpx"]["slots"][0]
    e["props2"][1]["posted_at"] = "2030-12-17T22:59:00Z"
    cards = SF.sgpx(sg, "nfl", day)
    assert cards and {c["posted_at"] for c in cards} == {e["posted_at"], "2030-12-17T22:59:00Z"}, cards[:1]


def _board_and_watch():
    """Two games' parlays an hour and four before they start, posted twenty minutes ago; the watch as ``said`` has it."""
    B = __import__("test_a_parlay_page_left_open_takes_started_ones_off")
    board = B._football()
    now = dt.datetime(2099, 11, 13, 0, 15, tzinfo=UTC)                # 7:15 PM Eastern, the first at 8:15
    for x in board["game_parlays"]["games"]:
        x["posted_at"] = _iso(now - dt.timedelta(minutes=20))
    said = {"ups": [], "n": 0}

    def watch():
        said["n"] += 1
        return {"generated_at": f"2099-11-13T00:{said['n']:02d}:00Z", "leagues": {"nfl": {"checked_at": _iso(now), "games": {
            "WAS@NYG": {"home": "NYG", "away": "WAS", "updates": copy.deepcopy(said["ups"]), "news": []}}}}}
    out = {"player": "Malik Nabers", "team": "NYG", "from": "Questionable", "to": "Out", "injury": "Ankle",
           "at": _iso(now + dt.timedelta(seconds=30))}
    return B, board, now, said, watch, out


#: ``his`` = he is one of its legs; ``sub`` = its words name him as the man to put in.
CARDS = """(sel) => [...document.querySelectorAll(sel)].map((c) => ({ his: [...c.querySelectorAll('.bp-legs .bp-leg-what')]
    .some((x) => / Nabers/.test(x.textContent) && !/Late /.test(x.textContent)),
  sub: /put in Malik Nabers/.test(c.textContent) && !/Late /.test(c.textContent),
  bet: !!c.querySelector('.betit'), out: !!c.querySelector('.bp-out'),
  news: [...c.querySelectorAll('.bp-leg-news')].map((x) => x.textContent) }))"""


def test_the_parlays_page_left_open_says_it_and_puts_them_last():
    B, board, now, said, watch, out = _board_and_watch()
    lists = {"all": "[data-subgroup=\"all\"] .bp-card", "games": "[data-subgroup=\"games\"] .bp-game-sec:first-of-type .bp-card"}

    def checks(page):
        B._until(page, "document.querySelectorAll('#bestparlays-body .betit').length > 6 && !!window.QBReport")
        page.evaluate("document.querySelectorAll('#bestparlays-body .bp-more').forEach((b) => b.click())")
        before = {k: page.evaluate(f"({CARDS})({json.dumps('#bestparlays-body ' + s)})") for k, s in lists.items()}
        for k, cards in before.items():
            assert sum(c["his"] for c in cards) >= 2 and all(c["bet"] and not c["out"] and not c["news"] for c in cards), (k, cards)
        assert not all(c["his"] for c in before["all"][-2:]), "the order says nothing yet"
        assert any(c["sub"] for c in before["games"]), "somebody's parlay has him as the man to put in"
        said["ups"] = [out]
        B._run(page, 130)                                             # the watch is read again two minutes on…
        # …and drawn when it lands: the page's clock runs 60 times as fast as the box, so on a busy one that is minutes on.
        B._until(page, "!!document.querySelector('#bestparlays-body .bp-out')", 300, 1000)
        for k, s in lists.items():
            cards = page.evaluate(f"({CARDS})({json.dumps('#bestparlays-body ' + s)})")
            his = [c for c in cards if c["his"]]
            assert len(cards) == len(before[k]) and len(his) == sum(c["his"] for c in before[k]), (k, "one left", cards)
            assert all(c["out"] and not c["bet"] and c["news"] == ["Ruled out (ankle) · seen 12:15 AM"] for c in his), (k, his)
            assert all(c["bet"] and not c["out"] and not c["news"] for c in cards if not c["his"]), (k, cards)
            assert cards[-len(his):] == his, (k, "under the others", [c["his"] for c in cards])
            assert not any(c["sub"] for c in cards), (k, "a man who is out is nobody's stand-in", cards)
        # Cleared again: it is a bet once more.
        said["ups"] = [dict(out, to="Active", at=_iso(now + dt.timedelta(seconds=140))), out]
        B._run(page, 130)
        B._until(page, "/Cleared to play/.test(document.getElementById('bestparlays-body').textContent)", 300, 1000)
        cards = page.evaluate(f"({CARDS})({json.dumps('#bestparlays-body ' + lists['all'])})")
        assert all(c["bet"] and not c["out"] for c in cards), cards
        assert any(c["news"] == ["Cleared to play · seen 12:17 AM"] for c in cards), cards
    B._play(checks, now=now, url="index.html?sport=nfl#bestparlays",
            routes={"recommendations": lambda: board, "report_watch.json": watch})


def test_report_picks_and_the_games_own_page_say_it_too():
    B, board, now, said, watch, out = _board_and_watch()
    at = board["game_parlays"]["games"][0]["posted_at"]
    for x in board["game_parlays"]["games"]:                          # at a price worth taking: the day's likeliest are listed
        for t in x["twos"] + x["threes"]:
            t["playable"] = True
    bet = [{"player": "Malik Nabers", "market": "receptions", "side": "Over", "line": 4.5, "odds": -120, "team": "NYG"},
           {"player": "Jayden Daniels", "market": "rush_yds", "side": "Over", "line": 24.5, "odds": -120, "team": "WAS"}]
    legs = [{"pick": "Malik Nabers over 4.5 receptions", "player": "Malik Nabers", "team": "NYG"},
            {"pick": "Jayden Daniels over 24.5 rushing yards", "player": "Jayden Daniels", "team": "WAS"}]
    board["game_reports"] = [{
        "title": "Washington at New York", "home": "NYG", "away": "WAS", "game": "WAS@NYG", "date": board["games"][0]["date"],
        "kickoff": "20:15", "sections": [{"key": "parlays", "title": "Parlays", "posted_at": at, "blocks": [
            {"type": "parlays", "kind": "two", "items": [{"title": "Two-leg parlay 1", "price_line": "x", "legs": legs,
                                                         "bet_legs": bet}]}]}]}]
    # His own leg, not his name in another ticket's reasons; and the lines that offer him as somebody's backup.
    rides = "const rides = (c) => [...c.querySelectorAll('.gr-parlay-who b')].some((b) => /Malik Nabers/.test(b.textContent));"
    seen = {"reportpicks": """() => ({ mine: [...document.querySelectorAll('[data-rpk-tix="WAS@NYG"] .gr-parlay')]
                .map((c) => [rides(c), !!c.querySelector('.betit'), !!c.querySelector('.gr-parlay-out')]),
              spare: [...document.querySelectorAll('[data-rpk-tix="WAS@NYG"] .gr-parlay .gr-list li')].map((x) => x.textContent)
                .filter((x) => /moves: Malik Nabers/.test(x)).length,
              top: [...document.querySelectorAll('.rpk-top-row')].map((x) => x.textContent) })""",
            "game/was-nyg-1112": """() => ({ mine: [...document.querySelectorAll('#gp-sec-report .gr-parlay')]
                .map((c) => [rides(c), !!c.querySelector('.betit'), !!c.querySelector('.gr-parlay-out')]),
              top: [] })"""}
    for hash_, js in seen.items():
        js = js.replace("() => (", f"() => {{ {rides} return (", 1) + "; }"
        said.update(ups=[], n=0)

        def checks(page):
            B._until(page, f"({js})().mine.some(([his, bet]) => his && bet)")
            before = page.evaluate(js)
            assert all(b and not o for _his, b, o in before["mine"]), before
            said["ups"] = [out]
            B._run(page, 190)
            B._until(page, f"({js})().mine.some(([his, , o]) => his && o)", 300, 1000)
            after = page.evaluate(js)
            assert len(after["mine"]) == len(before["mine"]), (hash_, before, after)
            assert all(b is (not his) and o is his for his, b, o in after["mine"]), (hash_, after)
            if "spare" in before:
                assert before["spare"] and not after["spare"], ("a man who is out is nobody's backup", before, after)
            named = lambda d: [x for x in d["top"] if "Malik Nabers" in x and "Late" not in x]
            assert bool(named(before)) is (hash_ == "reportpicks") and not named(after), (hash_, before["top"], after["top"])
            assert len(after["top"]) == len(before["top"]), (hash_, "that game's next ticket takes the place", after["top"])
        B._play(checks, now=now, url=f"index.html?sport=nfl#{hash_}",
                routes={"recommendations": lambda: board, "report_watch.json": watch})


def test_the_simple_view_takes_the_button_off_where_the_reader_is():
    B = __import__("test_a_parlay_page_left_open_takes_started_ones_off")
    now = POSTED + dt.timedelta(minutes=30)

    def card(i, sgpx):
        legs = [{"player": f"Man {i} {j}", "team": "BOS", "market": "reb", "market_label": "Rebounds", "side": "OVER",
                 "line": 5.5, "odds": -150, "book": "FanDuel", "p": .7, "why": [], "game": "BOS@NYK"} for j in (0, 1)]
        return dict({"id": f"c{i}", "kind": "parlay", "type": "sgpx" if sgpx else "two", "sport": "nba", "tier": "top",
                     "tier_label": "Top", "title": f"Ticket {i}", "legs": legs, "joint": .6 - i / 100, "take_words": "+150",
                     "book": "FanDuel", "book_words": "FanDuel has every leg", "posted_at": _iso(POSTED),
                     "starts_at": _iso(now + dt.timedelta(hours=3))},
                    **({"games": ["BOS@NYK"]} if sgpx else {"game": "BOS@NYK", "matchup": "BOS @ NYK"}))
    feed = {"generated_at": _iso(now), "picks": [], "leagues": [{"sport": "nba", "short": "NBA"}],
            "parlays": [card(i, i % 2) for i in range(16)]}
    said = {"ups": [], "n": 0}

    def watch():
        said["n"] += 1
        return dict(_doc(said["ups"], "BOS@NYK", "nba"), generated_at=_iso(now + dt.timedelta(seconds=said["n"])))
    seen = """() => ({ y: Math.round(scrollY), ids: [...document.querySelectorAll('#view-simple .sf-card:not(.sf-top)')].map((c) => c.dataset.sfId),
      bets: [...document.querySelectorAll('#view-simple .sf-card:not(.sf-top)')].filter((c) => c.querySelector('.betit')).map((c) => c.dataset.sfId),
      said: [...document.querySelectorAll('#view-simple .sf-out')].map((x) => x.closest('.sf-card').dataset.sfId),
      lines: [...document.querySelectorAll('#view-simple .sf-acts .sf-line')].map((x) => x.textContent) })"""

    def checks(page):
        B._until(page, "document.querySelectorAll('#view-simple .betit').length >= 8")
        page.evaluate("_sf.io && _sf.io.disconnect(); scrollTo({ top: 1400, behavior: 'instant' })")
        B._run(page, 4)
        before = page.evaluate(seen)
        assert before["y"] > 1000 and set(before["bets"]) == set(before["ids"]) and {"c2", "c3"} <= set(before["ids"]), before
        said["ups"] = [_up("Man 2 1", "BOS", "Out", 31), _up("Man 3 0", "BOS", "Out", 31), _up("Man 4 0", "NYK", "Out", 31)]
        B._run(page, 130)
        B._until(page, "/Man 2 1 is out/.test(document.getElementById('view-simple').textContent)", 300, 1000)
        after = page.evaluate(seen)
        assert after["ids"] == before["ids"] and after["y"] == before["y"], ("nothing moves under the reader", before, after)
        assert set(after["bets"]) == set(before["ids"]) - {"c2", "c3"}, after
        assert any("Man 2 1 is out: don’t bet this one as written" in x for x in after["lines"]), after["lines"]
        # Back at the top the feed is drawn with them last and saying why.
        page.evaluate("document.querySelector('.sf-new').click()")
        B._run(page, 3)
        page.evaluate("for (let i = 0; i < 6; i++) sfMore(document.getElementById('view-simple'))")
        B._until(page, "document.querySelectorAll('#view-simple .sf-card:not(.sf-top)').length === 16")
        last = page.evaluate(seen)
        assert set(last["said"]) == {"c2", "c3"} and set(last["ids"][-2:]) == {"c2", "c3"}, last
    B._play(checks, now=now, url="index.html?mode=simple", routes={"simple_feed.json": lambda: feed, "report_watch.json": watch})


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"PASS  {name}")
    print(f"\n{len(tests)} tests passed.")
