"""My Bets and the phone's line say which leg lost a parlay (29 December 2026).

65.8% of our own lost parlays from 16 November to 27 December missed by one leg. A saved slip the box score settled went
into My Bets as "Lost" and its legs' names, and the phone said "Graded off the box score": the member had to look the
game up to find the one that missed. The settling now keeps how each leg stood, on the page (web/js/slip.js settleOne)
and on the box (engine/slipwatch.settled) alike; My Bets draws it and the phone's line names the leg.

    python3 tests/test_my_bets_says_which_leg_lost_it.py
    QB_BROWSER_TESTS=1 python3 tests/test_my_bets_says_which_leg_lost_it.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ["QB_ACCOUNTS_DB"] = os.path.join(tempfile.mkdtemp(), "accounts.db")

from engine import pushmine as PM                                 # noqa: E402
from engine import slipwatch as SW                                # noqa: E402

SKATT = {"player": "Cam Skattebo", "market": "rush_att", "side": "over", "line": 11.5, "odds": -115, "sport": "nfl"}
NABERS = {"player": "Malik Nabers", "market": "receptions", "side": "over", "line": 4.5, "odds": -130, "sport": "nfl"}
LIONS = {"team": "DET", "market": "moneyline", "side": "", "line": None, "odds": -150, "sport": "nfl"}


def _on(leg, result, at=None):
    return dict(leg, live={"result": result, **({} if at is None else {"current": at})})


CARDS = [
    ("one missed", {"now": {"status": "lost", "won": 2, "push": 0},
                    "legs": [_on(SKATT, "lost", 9), _on(NABERS, "won", 6), _on(LIONS, "won")]}),
    ("one missed with a game still on", {"now": {"status": "lost", "won": 0, "push": 0},
                                         "legs": [_on(SKATT, "lost", 0), _on(NABERS, None, 2), dict(LIONS)]}),
    ("won", {"now": {"status": "won", "won": 2, "push": 0}, "legs": [_on(SKATT, "won", 14), _on(NABERS, "won", 5)]}),
    ("won, a leg pushed", {"now": {"status": "won", "won": 1, "push": 1}, "legs": [_on(SKATT, "push", 11.5), _on(NABERS, "won", 5)]}),
    ("no legs on the card", {"now": {"status": "lost", "won": 0, "push": 0}, "legs": []}),
    ("lost, and a man sat out", {"now": {"status": "lost", "won": 0, "void": 1}, "legs": [_on(SKATT, "void"), _on(NABERS, "lost", 2)]}),
]


def _node(script):
    node = shutil.which("node")
    if not node:
        print("      (skipped: no Node)")
        return None
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-1200:]
    return json.loads(out.stdout)


def _bet(card, **kw):
    return dict({"id": "1", "result": "pending", "src": "slip", "odds": 260, "stake": 10,
                 "legs": [{k: v for k, v in l.items() if k != "live"} for l in card["legs"]]}, **kw)


def test_the_box_and_the_page_keep_the_same_ends():
    ours = [SW.settled(_bet(c), c) for _n, c in CARDS]
    assert ours[0]["legs_end"] == [["lost", 9], ["won", 6], ["won", None]], ours[0]
    assert ours[1]["legs_end"] == [["lost", 0], ["", 2], ["", None]], ("nothing yet is a number too", ours[1])
    assert "legs_end" not in ours[4], ours[4]
    assert ours[5]["legs_end"] == [["void", None], ["lost", 2]], ours[5]
    page = _node("const vm = require('vm'), fs = require('fs'); const ctx = { window: {} }; vm.createContext(ctx);"
                 f"vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / 'web/js/slip.js'))}, 'utf8'), ctx);"
                 f"const bets = {json.dumps([_bet(c) for _n, c in CARDS])}, cards = {json.dumps([c for _n, c in CARDS])};"
                 "bets.forEach((b, i) => { ctx.window.QBSlip.settleOne(b, cards[i]); b.said = ctx.window.QBSlip.missedWords(b); });"
                 "process.stdout.write(JSON.stringify(bets));")
    if page is None:
        return
    for (name, _c), a, b in zip(CARDS, ours, page):
        assert b.get("legs_end") == a.get("legs_end") and b["result"] == a["result"], (name, a, b)
    assert page[0]["said"] == "The leg that missed: Cam Skattebo Over 11.5 Carries, at 9.", page[0]["said"]
    assert not page[2]["said"] and not page[4]["said"]


def test_every_way_a_leg_can_end_has_its_word_on_my_bets():
    """A leg whose man did not play came in on the same day as this list and read "Still to play then" on a settled
    ticket: every result the page's cards know (slip.js RESULT) has its own word here."""
    slip, extras = ((ROOT / "web" / "js" / f"{n}.js").read_text(encoding="utf-8") for n in ("slip", "extras"))
    words = [dict(re.findall(r'(\w+): "([^"]*)"', re.search(pattern, src).group(1))) for pattern, src in (
        (r"const RESULT = \{([^}]*)\};", slip), (r'word = \{([^}]*)\}\[r\] \|\| "Still to play then"', extras))]
    assert set(words[0]) == set(words[1]) == {"won", "lost", "push", "void"}, words
    assert words[1]["void"] == words[0]["void"] == "Did not play", words


def _said(bet, done):
    got = {}
    was, PM.tell = PM.tell, lambda conn, uid, mid, topic, title, body, url, **kw: got.update(title=title, body=body) or True
    try:
        assert PM.bet_settled(None, 7, bet, done)
    finally:
        PM.tell = was
    return got["title"], got["body"]


def test_the_phones_line_names_the_leg():
    def body(card, **kw):
        bet = _bet(card, **kw)
        return _said(bet, SW.settled(bet, card))[1]
    assert body(CARDS[0][1]) == "The leg that missed: Cam Skattebo over 11.5 carries, at 9. My Bets has every leg."
    # An over whose man never got one, with the other games still to come.
    assert body(CARDS[1][1]) == "The leg that missed: Cam Skattebo over 11.5 carries, at 0. My Bets has every leg."
    two = {"now": {"status": "lost"}, "legs": [_on(SKATT, "lost", 9), _on(NABERS, "lost", 3.0), _on(LIONS, "won")]}
    assert body(two) == ("2 of 3 legs missed: Cam Skattebo over 11.5 carries, at 9; Malik Nabers over 4.5 receptions, "
                         "at 3. My Bets has every leg.")
    # Too long for a phone's line: counted, and never cut in the middle of a name.
    six = {"now": {"status": "lost"}, "legs": [_on(dict(SKATT, player=f"A Man With A Long Name {i}"), "lost", 1) for i in range(6)]}
    assert body(six) == "6 of 6 legs missed. My Bets has every leg." and len(body(six)) < 240
    # A moneyline has no number; a leg we could not read is named as the slip wrote it.
    ml = {"now": {"status": "lost"}, "legs": [_on(LIONS, "lost"), _on(NABERS, "won", 5)]}
    assert body(ml) == "The leg that missed: DET moneyline. My Bets has every leg."
    odd = {"now": {"status": "lost"}, "legs": [_on({"text": "Bears to win by 7+", "market": "other"}, "lost"), _on(NABERS, "won", 5)]}
    assert body(odd) == "The leg that missed: Bears to win by 7+. My Bets has every leg."


def test_a_straight_bet_and_an_older_one_read_as_before():
    old = "Graded off the box score. My Bets has it."
    one = {"now": {"status": "lost"}, "legs": [_on(SKATT, "lost", 9)]}
    assert _said(_bet(one), SW.settled(_bet(one), one))[1] == old, "its one leg is the bet"
    assert _said(_bet(CARDS[0][1]), {"result": "loss"})[1] == old, "settled before the ends were kept"
    title, body = _said(_bet(CARDS[2][1]), SW.settled(_bet(CARDS[2][1]), CARDS[2][1]))
    assert title == "Your parlay won" and "missed" not in body, (title, body)
    assert "so close" not in (ROOT / "engine" / "pushmine.py").read_text(encoding="utf-8").lower()


def test_my_bets_draws_how_each_leg_ended():
    """In a browser: the card marks each leg, the table names the one that missed, a bet settled by hand is as it was."""
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    import datetime as dt
    B = __import__("test_a_parlay_page_left_open_takes_started_ones_off")
    lost = dict(_bet(CARDS[1][1], id="101", desc="3-leg parlay: Cam Skattebo Over 11.5 rush attempts + Malik Nabers Over 4.5 "
                     "receptions + DET moneyline", book="FanDuel", sport="NFL", date="2026-12-28"), **SW.settled(_bet(CARDS[1][1]), CARDS[1][1]))
    # A long one still open: its one-line name was cut at 160 characters.
    long = dict(_bet({"legs": [_on(dict(SKATT, player=f"A Man With A Long Name {i}"), None) for i in range(6)]}, id="103",
                     book="FanDuel", sport="NFL", date="2026-12-29"),
                desc=("6-leg parlay: " + " + ".join(f"A Man With A Long Name {i} Over 11.5 Carries" for i in range(6)))[:159] + "…")
    sat = dict(_bet(CARDS[5][1], id="104", desc="2-leg parlay: Cam Skattebo Over 11.5 rush attempts + Malik Nabers Over 4.5 "
                    "receptions", book="FanDuel", sport="NFL", date="2026-12-28"), **SW.settled(_bet(CARDS[5][1]), CARDS[5][1]))
    hand = {"id": "102", "desc": "2-leg parlay: Rams -3 + Over 44.5", "book": "Caesars", "sport": "NFL", "date": "2026-12-27",
            "stake": 10, "odds": 260, "result": "loss"}
    seen = """() => [...document.querySelectorAll('#mybets-body [data-mbid]')].map((c) => ({ id: c.dataset.mbid,
      title: (c.querySelector('.mbc-title') || {}).textContent,
      legs: [...c.querySelectorAll('.mbc-legs li')].map((l) => [l.className, l.textContent.replace(/\\s+/g, ' ').trim()]),
      pick: ((c.querySelector('.mbt-pick') || {}).textContent || '').replace(/\\s+/g, ' ').trim() }))"""

    def checks(page):
        page.evaluate("(b) => { localStorage.setItem('qb_mybets_v1', JSON.stringify(b)); renderMyBets(); }", [lost, hand, long, sat])
        B._until(page, "!!document.querySelector('.xt-leg')")
        by = {c["id"]: c for c in page.evaluate(seen)}
        assert by["101"]["legs"] == [["xt-leg lost", "Cam Skattebo Over 11.5 Carries 0 Missed"],
                                     ["xt-leg even", "Malik Nabers Over 4.5 Receptions Still to play then"],
                                     ["xt-leg even", "DET moneyline Still to play then"]], by["101"]
        assert by["104"]["legs"] == [["xt-leg even", "Cam Skattebo Over 11.5 Carries Did not play"],
                                     ["xt-leg lost", "Malik Nabers Over 4.5 Receptions 2 Missed"]], by["104"]
        assert page.evaluate("""() => { const b = document.querySelector('[data-mbid="104"] .xt-leg.even b');
          return !b.querySelector('.xt-sr') && b.getBoundingClientRect().width > 60; }"""), "said where everyone can see it"
        assert by["102"]["legs"] == [["", "2-leg parlay: Rams -3"], ["", "Over 44.5"]], ("typed in by hand", by["102"])
        assert by["103"]["title"] == "6-leg parlay" and by["103"]["legs"] == [
            ["", f"A Man With A Long Name {i} Over 11.5 Carries"] for i in range(6)], by["103"]
        page.evaluate("window._mbView = 'table'; renderMyBets()")
        B._until(page, "/leg that missed/.test(document.querySelector('#mybets-body').textContent)")
        by = {c["id"]: c["pick"] for c in page.evaluate(seen)}
        assert "The leg that missed: Cam Skattebo Over 11.5 Carries, at 0." in by["101"], by
        assert "missed" not in by["102"] + by["103"], by
    B._play(checks, now=dt.datetime(2026, 12, 29, 12, tzinfo=dt.timezone.utc), url="index.html#mybets", routes={})


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); n += 1
    print(f"{n} tests passed.")
