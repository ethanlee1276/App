"""The Simplified view leads with the SGPX tickets (8 December 2026).

Ethan: "for the simplified view, we should also be showing the same game parlay X's as well. Those should all be shown
in the simple view because those are clearly the ones that do the best with our record, is those and the other
parlays. So we want to prioritize those for the users."

What is held here (engine/simplefeed.sgpx, web/js/simple.js sfOrder / sfSgpxHTML):
  * each league's posted SGPX tickets still to play ride the feed's paid `parlays`, typed "sgpx", ranked as the Best
    Parlays page ranks them: a ticket FanDuel or DraftKings has whole first, then our chance; one ticket once however
    many slots carry it; a ticket whose first game has started, or whose leg is on no book now, leaves; each leg says
    its game; the league counts them;
  * every parlay card carries FanDuel's and DraftKings' word (gameparlays.main_books);
  * the page leads each league with its best SGPX ticket, then its best report parlay, then its best pick; the Parlays
    chip holds the SGPX tickets, and an SGPX chip holds them alone; an SGPX card names its games and its marks.

Run directly: `python3 tests/test_the_simple_view_leads_with_sgpx.py`
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import simplefeed as SF  # noqa: E402

NOW = dt.datetime(2099, 12, 8, 22, 0, tzinfo=dt.timezone.utc)
DAY = "2099-12-08"
MAINS = {"fanduel": {"ok": True, "why": "FanDuel lists every leg at its number"},
         "draftkings": {"ok": False, "refused": True, "why": "DraftKings won't take ..."}}


def _leg(player, game, market="pts", side="OVER", line=20.5, p=0.7):
    return {"player": player, "team": game.split("@")[1], "market": market, "market_label": market.upper(),
            "side": side, "line": line, "odds": -130, "book": "FanDuel", "p": p, "why": [f"because {player}"],
            "sgpx_game": game}


def _ticket(legs, joint, book="FanDuel", **k):
    return {"legs": legs, "joint": joint, "take_words": "+250", "fair_words": "+210",
            "one_book": {"book": book, "words": f"One book has every leg now: {book}"} if book else {},
            "mains": MAINS, **k}


def _board():
    games = [{"away": "BOS", "home": "SAS", "date": DAY, "kickoff": "2099-12-09T01:00:00Z"},
             {"away": "OKC", "home": "MIN", "date": DAY, "kickoff": "2099-12-09T01:30:00Z"},
             {"away": "NOP", "home": "GSW", "date": DAY, "kickoff": "2099-12-08T21:00:00Z", "live": {"state": "live"}}]
    a, b, c = _leg("Derrick White", "BOS@SAS"), _leg("Anthony Edwards", "OKC@MIN"), _leg("Zion Williamson", "NOP@GSW")
    d = _leg("Stephon Castle", "BOS@SAS", market="stl", side="UNDER", line=1.5, p=0.8)
    slots = [
        {"key": "2099-12-09T01:00Z", "posted_at": "2099-12-08T20:00:00Z",
         "props2": [_ticket([a, b], 0.42), _ticket([d, b], 0.55, book="BetMGM"), _ticket([a, c], 0.6)],
         "props": [_ticket([a, b, d], 0.30)]},
        # the day's slot carries the same two-leg ticket again: shown once
        {"key": "day:2099-12-08", "day": True, "posted_at": "2099-12-08T20:00:00Z",
         "props2": [_ticket([b, a], 0.42)]},
        # not posted yet: nothing of it
        {"key": "2099-12-09T03:00Z", "post_note": "these post later"},
        # a leg whose number is on no book now
        {"key": "2099-12-09T01:30Z", "posted_at": "2099-12-08T20:30:00Z",
         "props2": [dict(_ticket([d, b], 0.7), one_book={"gone": True, "words": "Can't be placed"})]}]
    return {"sport": "nba", "games": games, "sgpx": {"sport": "nba", "slots": slots},
            "game_parlays": {"games": [], "ranked": {"twos": [], "threes": [], "scorers": [], "left_off": {}}}}


def test_each_leagues_sgpx_tickets_ride_the_feed_best_first():
    feed = SF.build({"nba": _board()}, NOW)
    got = [c for c in feed["parlays"] if c["type"] == "sgpx"]
    # FanDuel has the 42% ticket whole: ahead of the 55% one only BetMGM has; the 60% one's NOP@GSW is under way;
    # the day slot's copy of the 42% ticket is not shown twice; the gone one leaves
    assert [c["joint"] for c in got] == [0.42, 0.3, 0.55], [(c["joint"], c["id"]) for c in got]
    top = got[0]
    assert top["title"] == "SGPX two-leg parlay" and top["tier_label"] == "SGPX" and top["kind"] == "parlay"
    assert top["games"] == ["BOS@SAS", "OKC@MIN"] and top["starts_at"] == "2099-12-09T01:00:00Z"
    assert [l["game"] for l in top["legs"]] == ["BOS@SAS", "OKC@MIN"] and top["legs"][0]["why"] == ["because Derrick White"]
    assert top["book"] == "FanDuel" and top["take_words"] == "+250" and top["mains"] == MAINS
    assert got[1]["title"] == "SGPX parlay"
    nba = next(x for x in feed["leagues"] if x["sport"] == "nba")
    assert nba["n_sgpx"] == 3 and nba["n_parlays"] == 3
    assert len({c["id"] for c in feed["parlays"]}) == len(feed["parlays"])
    # the paid key holds them: a reader without a plan sees the counts only
    from engine import gate
    assert "parlays" in gate.PAID_KEYS or "parlays" in str(getattr(gate, "PAID_KEYS_BY_FILE", {}).get("simple_feed.json"))


def test_the_page_leads_with_them():
    js = (ROOT / "web" / "js" / "simple.js").read_text(encoding="utf-8")
    o = js[js.index("function sfOrder("):js.index("\nfunction ", js.index("function sfOrder(") + 10)]
    assert o.index("by[s].sgpx[0]") < o.index("by[s].parlays[0]") < o.index("by[s].picks[0]")
    assert 'const take = (k) => kind === "all" || kind === k || (kind === "parlays" && k === "sgpx");' in o
    assert '["sgpx", "SGPX"]' in js and "R.parlayBet(b.legs, b.what, b.mains)" in js
    node = shutil.which("node") or "/opt/node22/bin/node"
    if not Path(node).exists():
        print("      (skipped: no node)")
        return
    feed = SF.build({"nba": _board()}, NOW)
    feed["picks"] = [{"sport": "nba", "kind": "pick", "player": "P", "tier": "top", "id": "p1"}]
    feed["parlays"].append({"sport": "nba", "kind": "parlay", "type": "twos", "tier": "top", "id": "r1", "legs": []})
    code = ("const SF_LEAGUES = ['nba']; const sfStarted = () => false, sfOuts = () => [];\n" + o
            + f"\nconst feed = {json.dumps(feed)};"
            "\nconsole.log(JSON.stringify([sfOrder(feed, 'all', 'all').map((x) => x.c.id),"
            " sfOrder(feed, 'all', 'parlays').map((x) => x.c.id), sfOrder(feed, 'all', 'sgpx').map((x) => x.c.id)]));")
    out = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    every, parl, only = json.loads(out.stdout)
    sg = [c["id"] for c in feed["parlays"] if c.get("type") == "sgpx"]
    assert every[:3] == [sg[0], "r1", "p1"] and every[3:] == sg[1:], every
    assert parl == [sg[0], "r1"] + sg[1:] and only == sg, (parl, only)


def test_in_a_browser_an_sgpx_card_draws():
    import os
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    sys.path.insert(0, str(ROOT / "tests"))
    import importlib
    T = importlib.import_module("test_the_simplified_view_feed")
    feed = SF.build({"nba": _board()}, dt.datetime.now(dt.timezone.utc).replace(year=2099, month=12, day=8, hour=22))

    def checks(page):
        page.wait_for_selector(".sf-sgpx", timeout=8000)
        first = page.eval_on_selector(".sf-card", "(e) => e.className")
        assert "sf-sgpx" in first, first
        got = page.eval_on_selector(".sf-sgpx", "(e) => [e.querySelector('.sf-best') && e.querySelector('.sf-best').textContent,"
                                                 " e.querySelectorAll('.sf-leg-game').length, e.querySelectorAll('.bp-mb').length,"
                                                 " e.querySelector('.sf-game b').textContent]")
        assert "Best NBA SGPX" in (got[0] or "") and got[1] == 2 and got[2] == 2 and got[3] == "Across 2 games", got
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    T._browse(feed, checks)


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed.")
    sys.exit(1 if fails else 0)
