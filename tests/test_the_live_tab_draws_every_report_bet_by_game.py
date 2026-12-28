"""The Live tab draws every bet a game report posted, game by game, live (7 December 2026).

Ethan, on the Live tab during Texans at Steelers: "the game report bets are not showing that they are all live and
it's not showing them in parlay format either so fix that". The tab's report panel listed the picks the record
journals (two of that game's) as rows like any other book's; the reads the record passes by (the NFL's yardage
picks) were nowhere, and the game's tickets were in another section near the top of the tab. What these hold:

  * the live read (engine/reportlive) carries each followed game's report picks beside its tickets, every one of
    them, each read off the live files as a ticket's leg is: its number so far, what it still needs, its result,
    where the report posted it, its price, and "a read" on one the record passes by; a game with picks and no
    posted ticket is followed too, and a game not started is followed as "upcoming", its bets as posted (9 December
    2026, Ethan: "every single bet that we give out and pick and parlay that we give out on the site needs to be
    shown on the live page");
  * a game bet reads its own side of the score (a leg asked without its club was read as the road team's);
  * the page draws a followed game once, in the report panel: the live mark and the clock, the picks with how they
    stand, then the tickets leg by leg; the games still to come and the finished games each fold under one line;
    the journal's rows of a followed game are not drawn a second time;
  * the tab's panels in the owner's order (9 December 2026: "game report bets, same game parlay X bets, most likely
    bets, over under picks", the long shots "right before the edge bets", and "the edge bets should always be at the
    bottom"), the SGPX parlays in their own panel leg by leg as a report's are;
  * the place under the scoreboard keeps only the lock card for a reader without the membership.

    python3 tests/test_the_live_tab_draws_every_report_bet_by_game.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import reportlive as RL  # noqa: E402

LT = __import__("test_the_live_tab_says_whose_bets_these_are")    # the node harness (a sibling test file)
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
REPORT_JS = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")


def _fast(d, state="live", dal="scheduled"):
    """The live loop's files: Texans at Steelers in the second quarter (PIT up 3), Cowboys at Seahawks as asked."""
    base = Path(d)
    (base / "pbp").mkdir(parents=True, exist_ok=True)
    (base / "live_nfl.json").write_text(json.dumps({"games": [
        {"event_id": "401", "home": "PIT", "away": "HOU",
         "live": {"state": state, "home_score": 10, "away_score": 7, "period": 2, "clock": "5:41"}},
        {"event_id": "402", "home": "SEA", "away": "DAL",
         "live": {"state": dal, "home_score": 14 if dal != "scheduled" else 0,
                  "away_score": 3 if dal != "scheduled" else 0, "period": 3, "clock": "9:02"}}]}))
    (base / "pbp" / "nfl_401.json").write_text(json.dumps({"league": "nfl", "event_id": "401", "players": [
        {"player": "C.J. Stroud", "team": "HOU", "stats": {"pass_yds": 141, "pass_td": 1}},
        {"player": "Nico Collins", "team": "HOU", "stats": {"receptions": 2, "rec_yds": 38}},
        {"player": "Jaylen Warren", "team": "PIT", "stats": {"rush_yds": 44, "carries": 9, "rush_td": 1}},
        {"player": "George Pickens", "team": "PIT", "stats": {"receptions": 5, "rec_yds": 71}}]}))
    (base / "pbp" / "nfl_402.json").write_text(json.dumps({"league": "nfl", "event_id": "402", "players": [
        {"player": "CeeDee Lamb", "team": "DAL", "stats": {"receptions": 4, "rec_yds": 52}}]}))
    return base


def _bet(player, team, market, label, side, line, odds, sources, **more):
    return {"player": player, "team": team, "market": market, "market_label": label, "side": side, "line": line,
            "odds": odds, "book": "DraftKings", "model_prob": 0.66, "home": "PIT", "away": "HOU",
            "game": "HOU@PIT", "sources": sources, **more}


def _leg(who, team, market, label, side, line, **more):
    return {"player": who, "team": team, "market": market, "market_label": label, "side": side, "line": line,
            "odds": -150, "book": "DraftKings", "p": 0.66, **more}


def _ticket(*legs, joint=0.3):
    return {"legs": list(legs), "joint": joint, "independent": joint, "fair_words": "+233", "take_words": "+250"}


BOARD = {
    "report_bets": [
        _bet("C.J. Stroud", "HOU", "pass_yds", "Passing Yards", "OVER", 189.5, -221, ["card"],
             headshot="https://x/cj.png"),
        _bet("Nico Collins", "HOU", "receptions", "Receptions", "OVER", 3.5, -228, ["card", "read"]),
        # A read the record passes by (reportbets READ_ONLY: the NFL's yardage), followed all the same.
        _bet("George Pickens", "PIT", "rec_yds", "Receiving Yards", "OVER", 59.5, -115, ["read"], read_only=True),
        _bet("Jaylen Warren", "PIT", "rush_yds", "Rushing Yards", "UNDER", 52.5, -110, ["fade"], read_only=True),
        # Game bets: the board's own number on the club's side (engine/gamebets).
        {"market": "spread", "team": "PIT", "side": "", "line": -2.5, "odds": -110, "pick_label": "PIT -2.5",
         "kind": "game", "home": "PIT", "away": "HOU", "game": "HOU@PIT", "sources": ["card"]},
        {"market": "moneyline", "team": "HOU", "odds": 135, "pick_label": "HOU to win", "kind": "game",
         "home": "PIT", "away": "HOU", "game": "HOU@PIT", "sources": ["read"]},
        {"market": "total", "side": "Over", "line": 38.5, "odds": -105, "pick_label": "Over 38.5", "kind": "game",
         "home": "PIT", "away": "HOU", "game": "HOU@PIT", "sources": ["card"]},
        # Another game's: no ticket posted, its picks followed once it is on.
        dict(_bet("CeeDee Lamb", "DAL", "receptions", "Receptions", "OVER", 5.5, -140, ["card"]),
             home="SEA", away="DAL", game="DAL@SEA"),
    ],
    "game_parlays": {"games": [
        {"away": "HOU", "home": "PIT", "date": "2026-12-06",
         "twos": [_ticket(_leg("C.J. Stroud", "HOU", "pass_yds", "Passing Yards", "OVER", 189.5),
                          _leg("Nico Collins", "HOU", "receptions", "Receptions", "OVER", 3.5), joint=0.41)],
         "threes": [_ticket(_leg("George Pickens", "PIT", "receptions", "Receptions", "OVER", 4.5),
                            _leg("Nico Collins", "HOU", "receptions", "Receptions", "OVER", 3.5),
                            # A game leg: PIT's side of the score.
                            _leg("PIT -2.5", "PIT", "spread", "Spread", "", -2.5, _game_leg=True))],
         "scorers": [_ticket(_leg("Jaylen Warren", "PIT", "anytime_td", "Anytime TD", "YES", 0.5),
                             _leg("Nico Collins", "HOU", "anytime_td", "Anytime TD", "YES", 0.5), joint=0.18)]}]},
}


def _followed(state="live", dal="scheduled"):
    with tempfile.TemporaryDirectory() as d:
        return RL.league("nfl", BOARD, _fast(d, state, dal), time.time())


# --- the live read carries every pick beside the tickets -------------------------------------------------
def test_a_followed_game_carries_every_report_pick_each_read_live():
    games = _followed()
    assert [(g["away"], g["home"], g["state"]) for g in games] == [("HOU", "PIT", "live"), ("DAL", "SEA", "upcoming")], \
        "the game under way, then the one still to come with its bets as posted"
    assert [p["pick"] for p in games[1]["picks"]] == ["CeeDee Lamb over 5.5 receptions"]
    assert "current" not in games[1]["picks"][0] and "need" not in games[1]["picks"][0]
    g = games[0]
    assert (g["state"], g["clock"], g["away_score"], g["home_score"]) == ("live", "Q2 5:41", 7, 10)
    picks = {p["pick"]: p for p in g["picks"]}
    assert len(g["picks"]) == 7, "every pick the report posted, reads and game bets too"
    stroud = picks["C.J. Stroud over 189.5 passing yards"]
    assert stroud["current"] == 141.0 and stroud["need"] == "Needs 49 more" and "result" not in stroud
    assert stroud["source"] == "Our picks" and stroud["odds"] == -221 and stroud["headshot"] == "https://x/cj.png"
    collins = picks["Nico Collins over 3.5 receptions"]
    assert collins["source"] == "Our picks", "the first place the report shows it"
    assert collins["current"] == 2.0 and collins["need"] == "Needs 2 more"
    # The reads the record passes by: on the report, followed here, and said to be reads.
    pickens = picks["George Pickens over 59.5 receiving yards"]
    assert pickens["read_only"] is True and pickens["result"] == "won" and pickens["source"] == "Matchup read"
    warren = picks["Jaylen Warren under 52.5 rushing yards"]
    assert warren["read_only"] is True and warren["need"] == "Can give up 8 more" and warren["source"] == "Fade"
    # A game bet reads its own side of the score.
    spread = picks["PIT \u22122.5"]
    assert spread["game_bet"] is True and spread["player"] == "" and spread["need"] == "Up 3, covering by 0.5"
    ml = picks["HOU to win"]
    assert ml["need"] == "Down 3" and ml["odds"] == 135 and ml["source"] == "Matchup read"
    total = picks["Over 38.5"]
    assert total["current"] == 17.0 and total["need"] == "Needs 22 more"
    assert [p["pick"] for p in g["picks"]][:2] == ["C.J. Stroud over 189.5 passing yards",
                                                   "Nico Collins over 3.5 receptions"], "in the report's order"


def test_the_tickets_ride_beside_them_and_a_game_leg_reads_its_own_side():
    g = _followed()[0]
    assert [t["kind"] for t in g["tickets"]] == ["two", "three", "scorers"]
    two, three, pair = g["tickets"]
    assert (two["state"], two["won"], two["left"]) == ("alive", 0, 2)
    spread = three["legs"][2]
    assert spread["need"] == "Up 3, covering by 0.5", "PIT's side, not the road team's"
    assert three["legs"][0]["result"] == "won", "Pickens has five catches, over 4.5"
    assert pair["legs"][0]["result"] == "won" and pair["words"] == "One leg to go: Nico Collins"


def test_a_game_with_picks_and_no_ticket_is_followed_and_the_finals_settle():
    games = _followed(state="final", dal="live")
    assert [(g["away"], g["home"], g["state"]) for g in games] == [("DAL", "SEA", "live"), ("HOU", "PIT", "final")]
    dal = games[0]
    assert dal["tickets"] == [] and [p["pick"] for p in dal["picks"]] == ["CeeDee Lamb over 5.5 receptions"]
    assert dal["picks"][0]["need"] == "Needs 2 more"
    final = {p["pick"]: p for p in games[1]["picks"]}
    assert final["C.J. Stroud over 189.5 passing yards"]["result"] == "lost", "a final settles on the box as it stands"
    assert final["PIT \u22122.5"]["result"] == "won" and final["HOU to win"]["result"] == "lost"
    assert final["Over 38.5"]["result"] == "lost" and final["Jaylen Warren under 52.5 rushing yards"]["result"] == "won"
    assert all("need" not in p for p in final.values()), "nothing is still needed once the game is over"


def test_the_snapshot_and_the_lock_count_the_picks():
    with tempfile.TemporaryDirectory() as d:
        base, now = _fast(d, dal="live"), time.time()
        RL.forget()
        doc = RL.snapshot({"nfl": BOARD}, base, now)
        RL.forget()
    assert (doc["live"], doc["tickets"], doc["picks"]) == (2, 3, 8)
    assert RL.counts(doc) == {"locked": True, "at": int(now), "live": 2, "games": 2, "tickets": 3, "picks": 8}
    assert "Stroud" not in json.dumps(RL.counts(doc)), "counts only"
    # A board without the list, or with a broken one, is no error.
    with tempfile.TemporaryDirectory() as d:
        assert RL.league("nfl", {"report_bets": "x"}, _fast(d), time.time()) == []
        assert RL.league("nfl", {"report_bets": [{"player": "No Market"}]}, _fast(d), time.time()) == []


def test_ask_says_how_the_reports_picks_stand():
    from engine import askbot as AB
    keep = RL.live_state
    with tempfile.TemporaryDirectory() as d:
        base, now = _fast(d), time.time()
        RL.live_state = lambda leg, fast_dir=None, t=None: keep(leg, base, now)
        try:
            got = AB.report_parlays_live({"nfl": BOARD}, "nfl")
        finally:
            RL.live_state = keep
    picks = got[0]["picks"]
    assert picks[0] == {"pick": "C.J. Stroud over 189.5 passing yards", "where": "Our picks", "has": 141.0,
                        "need": "Needs 49 more"}
    assert {"pick": "George Pickens over 59.5 receiving yards", "where": "Matchup read", "has": 71.0,
            "result": "won", "a_read_not_a_bet": True} in picks


# --- the page draws a game once, every bet in it -------------------------------------------------------
def _node(js):
    node = shutil.which("node") or "/opt/node22/bin/node"
    # Through a file: the page's scripts together are longer than one command-line argument may be.
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        got = subprocess.run([node, f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    assert got.returncode == 0, got.stderr[-1500:]
    return got.stdout


STUBS = """
const window = {};
const escapeHtml = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => '&#' + c.charCodeAt(0) + ';');
const escapeAttr = escapeHtml; const slugify = (s) => s; const teamName = (t) => String(t || "");
const playerAvatar = (n, t, o) => `[face ${n}]`;
const betMark = (r) => `[mark ${r.market === "total" ? "league" : r.team}]`;
const american = (o) => (o > 0 ? `+${o}` : `−${Math.abs(o)}`);
"""


def _doc(state="live", dal="scheduled"):
    with tempfile.TemporaryDirectory() as d:
        RL.forget()
        doc = RL.snapshot({"nfl": BOARD}, _fast(d, state, dal), time.time())
        RL.forget()
    return doc


def _league(doc):
    call = f"\nprocess.stdout.write(window.QBReport.liveLeague({json.dumps(doc)}, 'nfl', {{}}));"
    out = _node(STUBS + REPORT_JS + call)
    return " ".join(out.split())


def test_a_game_is_one_card_its_picks_then_its_tickets():
    html = _league(_doc())
    assert html.startswith('<div class="grl grl-panel"><div class="card grl-game live">')
    assert ('<div class="grl-game-h"><b>HOU 7 – 10 PIT</b>'
            '<span class="grl-on"><span class="live-dot"></span>Live</span>'
            '<span class="grl-clock live">Q2 5:41</span><span class="grl-lg">NFL</span></div>') in html
    i, j = html.index("<b>Picks</b>"), html.index("<b>Parlays</b>")
    assert i < j, "the picks, then the tickets"
    assert ('<div class="grl-sub"><b>Picks</b><span class="mini">7</span>'
            '<span class="grl-sub-st">1 in · 6 to go</span>'
            '</div>') in html
    picks = html[i:j]
    # A pick: the face, the name, its words, where the report posted it and its price, and its number so far.
    assert ('<b>C.J. Stroud</b></span><span class="grl-pick">over 189.5 passing yards</span><span class="grl-tags">'
            '<span class="grl-tag">Our picks</span><span class="grl-tag odds">−221</span></span></div>') in picks
    assert 'Has <b data-tick="rl:nfl|HOU@PIT|p0" data-tick-v="141">141</b> of 189.5</span>' in picks
    assert '<span class="grl-need">Needs 49 more</span>' in picks
    # A read says so; a game bet wears its club's mark and its words.
    assert '<span class="grl-tag read" title="A read, not a bet' in picks and ">Read</span>" in picks
    assert '<span class="gr-parlay-face">[mark PIT]</span><b>PIT \u22122.5</b>' in picks, "the site's own minus"
    # A ticket's game leg wears its club's mark too.
    assert '<span class="gr-parlay-face">[mark PIT]</span><b>PIT -2.5</b></span></div>' in html[j:]
    assert '<span class="grl-need">Up 3, covering by 0.5</span>' in picks
    assert '<span class="gr-parlay-face">[mark league]</span><b>Over 38.5</b>' in picks
    tickets = html[j:]
    assert '<span class="grl-sub-st">3 alive</span>' in tickets
    assert tickets.count('<div class="grl-t s-') == 3
    for bad in ("undefined", "NaN", "[object", "null"):
        assert bad not in html, bad


def test_the_finished_games_fold_under_one_line():
    html = _league(_doc(state="final", dal="live"))
    assert html.index("<b>DAL 3 – 14 SEA</b>") < html.index('<details class="lv-done grl-done" data-lv="rl:nfl:done">')
    assert "1 finished game — waiting on the official result" in html, "folded while a game is still being played"
    done = _league(_doc(state="final"))
    # Closed with nothing being played too (22 December 2026; the owner: "not disappearing when the game is over").
    assert '<details class="lv-done grl-done" data-lv="rl:nfl:done">' in done
    # A leg a finished game has not decided is unsettled there, never "alive" or "to go".
    half = _doc(state="final")
    for g in half["leagues"][0]["games"]:
        for t in g["tickets"]:
            t.update(RL.standing([dict(l, result=None) for l in t["legs"]], True))
        g["picks"][0].pop("result", None)
    undecided = _league(half)
    assert "3 unsettled" in undecided and " alive" not in undecided and "1 unsettled" in undecided
    over = {"leagues": [{"league": "nfl", "games": [{"sgpx": True, "state": "final", "tickets": [
        {"title": "SGPX day parlay 1", "state": "won", "phase": "final", "words": "Won: both legs hit", "legs": []}]}]}]}
    sg = " ".join(json.loads(_node(STUBS + REPORT_JS + "\nprocess.stdout.write(JSON.stringify(window.QBReport.liveSgpx("
                                   f"{json.dumps(over)}, 'nfl', {{ show: 2 }}).html));")).split())
    assert '<details class="lv-done grl-done" data-lv="rl:nfl:sgpx:done"><summary>1 finished' in sg
    assert '<span class="grl-clock">Final</span>' in done and "grl-on" not in done
    assert _league({"locked": True, "tickets": 3, "picks": 8}) == "" and _league({}) == ""


def test_a_lost_parlay_goes_to_the_bottom_of_its_list():
    """28 December 2026; the owner, with a lost SGPX parlay over ones still going: "any parlays that have lost should
    always be pushed too the bottom of the list". Whatever its games are doing, and the others keep their order."""
    import re
    def tick(n, state, phase="live"):
        return {"title": f"T{n}", "kind": "twos", "state": state, "phase": phase, "words": "", "legs": []}
    ts = [tick(1, "lost"), tick(2, "alive", "upcoming"), tick(3, "alive"), tick(4, "lost"), tick(5, "won")]
    def seen(expr):
        return re.findall(r"T\d", _node(STUBS + REPORT_JS + f"\nprocess.stdout.write(String({expr}));"))
    sg = {"leagues": [{"league": "nfl", "games": [{"sgpx": True, "state": "live", "tickets": ts}]}]}
    assert seen(f"window.QBReport.liveSgpx({json.dumps(sg)}, 'nfl', {{ show: 2 }}).html") == ["T3", "T5", "T2", "T1", "T4"]
    over = {"leagues": [{"league": "nfl", "games": [{"sgpx": True, "state": "final", "tickets": [
        tick(1, "lost", "final"), tick(2, "won", "final")]}]}]}
    assert seen(f"window.QBReport.liveSgpx({json.dumps(over)}, 'nfl', {{ show: 2 }}).html") == ["T2", "T1"], "the finished"
    game = {"leagues": [{"league": "nfl", "games": [{"away": "HOU", "home": "PIT", "state": "live", "tickets": ts}]}]}
    want = ["T2", "T3", "T5", "T1", "T4"]
    assert seen(f"window.QBReport.liveLeague({json.dumps(game)}, 'nfl', {{ show: 2 }})") == want, "a report's own"
    assert seen(f"window.QBReport.liveGame({json.dumps(game)}, 'nfl', 'HOU', 'PIT')") == want, "a live game's page"


def test_on_the_live_tab_a_game_shows_its_first_picks_and_folds_the_rest():
    """Ethan, 7 December 2026: "make them all in a compact menu that shows one or 2 then u gotta click down too see
    the rest of them". With ``show`` (the Live tab's LIVE_SHOW) a game draws its first picks and folds the rest with
    its tickets; a fold the reader opened stays open (``open``), keyed by its game."""
    doc = _doc()
    def draw(opts):
        out = _node(STUBS + REPORT_JS + f"\nprocess.stdout.write(window.QBReport.liveLeague({json.dumps(doc)}, 'nfl', {opts}));")
        return " ".join(out.split())
    shut = draw("{ show: 2, open: () => false }")
    head, fold = shut.split('<details class="lv-more grl-more" data-lv="rl:nfl:HOU@PIT:more">')
    assert head.count('<li class="grl-leg') == 2 and "<b>C.J. Stroud</b>" in head and "<b>Parlays</b>" not in head
    assert fold.startswith("<summary>Show 5 more picks and the 3 parlays</summary>")
    assert fold.count('<div class="grl-t s-') == 3 and "<b>Parlays</b>" in fold
    opened = draw("{ show: 2, open: (k) => k === 'rl:nfl:HOU@PIT:more' }")
    assert '<details class="lv-more grl-more" data-lv="rl:nfl:HOU@PIT:more" open>' in opened
    # A game with tickets and no pick shows its first ticket and folds the rest.
    doc2 = json.loads(json.dumps(doc))
    for lg in doc2["leagues"]:
        for g in lg["games"]:
            g.pop("picks", None)
    only = " ".join(_node(STUBS + REPORT_JS + "\nprocess.stdout.write(window.QBReport.liveLeague("
                          f"{json.dumps(doc2)}, 'nfl', {{ show: 2 }}));").split())
    first, rest = only.split('data-lv="rl:nfl:HOU@PIT:more">')
    assert first.count('<div class="grl-t s-') == 1 and rest.startswith("<summary>Show 2 more parlays</summary>")


def _panel(doc, rows, sport="nfl", loaded=True, picks=(), props=()):
    """The Live tab's panels (app.js renderLivePicks) with the live read in hand."""
    data = {"live_picks": list(picks), "live_potd": [], "live_report": rows, "live_overunder": list(props),
            "open_elsewhere": 0, "long_shots": [], "games": []}
    # The page's own document first: the report script reads it as it loads.
    js = STUBS + """
    const _els = { "live-picks": { innerHTML: "" } };
    const document = { getElementById: (id) => _els[id] || null, querySelectorAll: () => [],
                       addEventListener: () => {} };
    """ + (REPORT_JS if loaded else "") + f"""
    const state = {{ sport: {json.dumps(sport)}, view: "live", data: {json.dumps(data)} }};
    const LEAGUE_LABEL = {{ nfl: "NFL", nba: "NBA" }};
    const lgCode = (s) => LEAGUE_LABEL[s] || String(s || "").toUpperCase();
    {LT._fn("emptySlate")}
    const icon = () => ""; const iconMark = () => "";
    const ridingAttrs = () => ""; const placedStamp = () => "";
    const pluralWord = (n, w) => (n === 1 ? w : w + "s");
    const plural = (n, w) => `${{n}} ${{n === 1 ? w : w + "s"}}`;
    const whenLabel = () => "today"; const buzzOnSettle = () => {{}};
    const liveTrackerRows = (r) => r; const spoiledG = () => false; let ticked = 0;
    const mountLiveTicks = () => {{ ticked += 1; }};
    const tonightSignals = () => ({{ props: [], sharpBets: [], modelBets: [] }});
    const isWalled = () => false; const memberLockHTML = () => "";
    const _rl = {{ doc: {json.dumps(doc)} }};
    {LT._fn("trackerBetText")}
    {LT._fn("isLikelyBook")}
    {LT._fn("renderLivePicks")}
    renderLivePicks();
    process.stdout.write(JSON.stringify({{ html: _els["live-picks"].innerHTML, ticked }}));
    """
    return json.loads(_node(js))


ROW = {"player": "C.J. Stroud", "market": "pass_yds", "market_label": "Passing Yards", "side": "OVER",
       "line": 189.5, "odds": -221, "stake_units": 0.1, "phase": "live", "status": "tracking", "current": 33,
       "category": "report", "source": "Our picks", "game": {"home": "PIT", "away": "HOU"}}
LATER = dict(ROW, player="CeeDee Lamb", market="receptions", market_label="Receptions", line=5.5, current=None,
             phase="upcoming", status="upcoming", game={"home": "SEA", "away": "DAL"})


def test_the_report_panel_draws_the_followed_game_once_and_keeps_the_games_to_come():
    got = _panel(_doc(), [ROW, LATER])
    html = " ".join(got["html"].split())
    tail = html[html.index("Game report bets"):]
    assert '<div class="grl grl-panel"><div class="card grl-game live">' in tail
    assert "C.J. Stroud OVER 189.5 Passing Yards" not in tail, "the journal's row of a followed game is not drawn again"
    assert tail.count("<b>C.J. Stroud</b>") == 2, "the game's own pick, and his leg of its two-leg ticket"
    # The game still to come is the read's too now: folded under one line, its pick as posted, no journal row twice.
    assert "CeeDee Lamb OVER 5.5 Receptions" not in tail and "<b>CeeDee Lamb</b>" in tail
    assert '<details class="lv-more grl-soon" data-lv="rl:nfl:soon"><summary>1 game still to come — their bets as posted' in tail
    assert "2 games followed (1 being played, 1 still to come; 8 picks, 3 parlays) on today’s card." in tail
    # A pick of a game that is over and off the panel is in the finished fold, not counted as one still to come.
    gone = dict(ROW, player="Josh Allen", phase="final", status="final_pending", game={"home": "BUF", "away": "CHI"})
    over = " ".join(_panel(_doc(), [ROW, LATER, gone])["html"].split())
    assert "other games still to come" not in over and "1 finished — waiting on" in over
    # Compact: the game's first two picks, the rest with its tickets a tap away.
    assert '<details class="lv-more grl-more" data-lv="rl:nfl:HOU@PIT:more"><summary>Show 5 more picks' in tail
    assert got["ticked"] == 1, "a followed game's numbers tick on each draw"
    # The section's mark is the live one while a followed game is played.
    head = html[:html.index("Game report bets") + 20]
    assert 'color:var(--bad)' in head[head.rindex('<div class="section-title">'):]


def test_every_bet_on_the_tab_in_the_owners_order_the_sgpx_parlays_leg_by_leg():
    """Ethan, 9 December 2026: "game report bets, same game parlay X bets, most likely bets, over under picks, edge
    bets", the long shots "at the bottom right before the edge bets", "the edge bets should always be at the bottom",
    and the SGPX parlays "shown in the parlay format, like how we have the game report bets"."""
    sgpx = {"slots": [{"key": "k", "label": "Sun 1:00 PM ET", "posted_at": "2026-12-06T16:30:00Z",
                       "games": ["HOU@PIT", "DAL@SEA"], "tds": [],
                       "props": [dict(_ticket(dict(_leg("C.J. Stroud", "HOU", "pass_yds", "Passing Yards", "OVER", 189.5),
                                                   sgpx_game="HOU@PIT"),
                                              dict(_leg("CeeDee Lamb", "DAL", "receptions", "Receptions", "OVER", 5.5),
                                                   sgpx_game="DAL@SEA"), joint=0.35),
                                      games=["HOU@PIT", "DAL@SEA"])]}]}
    with tempfile.TemporaryDirectory() as d:
        RL.forget()
        doc = RL.snapshot({"nfl": dict(BOARD, sgpx=sgpx)}, _fast(d), time.time())
        RL.forget()
    group = next(g for g in doc["leagues"][0]["games"] if g.get("sgpx"))
    assert group["state"] == "live" and group["tickets"][0]["phase"] == "live", "one game on, one to come"
    rows = [dict(ROW, category=c, player=f"P {c}", market="receptions", market_label="Receptions")
            for c in ("board", "longshot", "main")]
    got = _panel(doc, [ROW], picks=rows, props=[dict(ROW, category="overunder", player="P ou")])
    html = " ".join(got["html"].split())
    heads = ("Game report bets", "SGPX parlays", "Open Most Likely bets", "Over/Under picks", "Long shots",
             "Open edge bets")
    at = [html.index(f"</span> {h} ") for h in heads]
    assert at == sorted(at), "the owner's order, the edge bets last"
    sg = html[at[1]:at[2]]
    assert "SGPX parlay 1" in sg and "grl-game" not in html[at[0]:at[1]].split("SGPX parlay 1")[0][-1:]
    assert '<span class="gr-parlay-game">HOU at PIT</span>' in sg and '<span class="gr-parlay-game">DAL at SEA</span>' in sg
    assert 'Has <b data-tick="rl:nfl|sgpx0|0" data-tick-v="141">141</b> of 189.5' in sg, "each leg off its own game"
    assert "1 SGPX parlay on today’s card" in sg and "SGPX parlay 1" not in html[at[0]:at[1]], "its own panel only"
    assert "P longshot" in html[at[4]:at[5]] and "P longshot" not in html[at[5]:], "long shots apart from Edge"
    assert "P main" in html[at[5]:] and "P board" in html[at[2]:at[3]] and "P ou" in html[at[3]:at[4]]


def test_before_the_report_script_or_the_read_the_journals_rows_are_drawn_as_they_were():
    plain = " ".join(_panel(_doc(), [ROW, LATER], loaded=False)["html"].split())
    tail = plain[plain.index("Game report bets"):]
    assert "grl-game" not in tail and "C.J. Stroud OVER 189.5 Passing Yards" in tail and "33 so far" in tail
    assert "2 game report picks on today’s card" in tail
    nothing = " ".join(_panel(None, [ROW])["html"].split())
    assert "grl-game" not in nothing and "C.J. Stroud OVER 189.5 Passing Yards" in nothing
    # Another league's followed games are named under this one's.
    hoops = dict(ROW, player="Jalen Brunson", market="pts", market_label="Points", line=24.5,
                 game={"home": "TOR", "away": "NYK"})
    other = " ".join(_panel(_doc(), [hoops], sport="nba")["html"].split())
    assert "Followed on their own leagues’ Live tabs too: NFL (2 games)." in other, "one being played, one to come"
    assert "grl-game" not in other, "each league's games on its own tab"


def test_the_scoreboards_place_keeps_only_the_lock_and_a_new_read_redraws_the_panel():
    draw = APP[APP.index("function reportLiveDraw() {"):APP.index("function reportLiveSlot(")]
    assert "!doc || !(doc.tickets > 0 || doc.picks > 0) || !doc.locked ? \"\" : reportLiveLockHTML(doc)" in draw
    assert "if (mine !== _rl.panel) {" in draw and "renderLivePicks();" in draw
    assert "const RL_MS = 15000;" in APP, "asked every fifteen seconds while a followed game is played"
    assert "const LIVE_SHOW = 2;" in APP and "const _lvOpen = new Map();" in APP
    body = APP[APP.index("function renderLivePicks()"):APP.index("function renderTeamForm()")]
    assert 'host.addEventListener("toggle", (e) => {' in body and "lvOpen.set(k, !!e.target.open);" in body, \
        "a fold the reader opened stays open while the tab redraws"
    assert "const shown = active.slice(0, liveShow), rest = active.slice(liveShow);" in body
    assert "liveTickets, liveGame, liveLeague, livePanel, liveSgpx,\n    parlayBet };" in REPORT_JS
    css = (ROOT / "web" / "css" / "report.css").read_text(encoding="utf-8")
    for rule in (".grl-on {", ".grl-sub {", ".grl-tag.read {", ".grl-panel {"):
        assert rule in css, rule


if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        try:
            fn()
            print(f"  ok  {name}")
        except Exception as e:                                   # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {name}: {type(e).__name__}: {e}")
    if fails:
        sys.exit(1)
    print(f"\n{len(tests)} tests passed.")
