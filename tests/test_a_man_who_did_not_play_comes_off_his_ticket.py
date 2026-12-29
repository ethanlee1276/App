"""A finished game's absent man reads "did not play: leg removed", and his ticket stands on the rest (29 December 2026).

The Live tab said "not in the box score" of a man who sat out, and his ticket "Over: 2 of 3 legs in, waiting on the
official result" until 5 AM, with every leg that counts already in. A basketball, hockey or baseball box score lists
every man who played, so the page can say it at the final, as the record will grade it (engine/ledger's no-show sweep,
engine/parlayledger._grade_ticket). What these hold:

  * his leg is "void" and says he did not play; the ticket is won, lost or alive on the legs left, and void with fewer
    than two of them (engine/reportlive.standing);
  * only a box score that can say it does: written after the game ended, both sides in it, and nobody in it who might be
    him. Any other says what it said before;
  * football's box score lists only the men with a stat, so nothing is called: the leg says what it waits for;
  * a man is never read off the line of a team mate with his surname and first initial (Jalen and Jaylin Williams);
  * a saved slip is paid without the leg, on the page (js/slip.js) and on the box (engine/slipwatch) alike;
  * the page draws the leg, the ticket and both counts.

    python3 tests/test_a_man_who_did_not_play_comes_off_his_ticket.py
"""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import reportlive as RL                               # noqa: E402
from engine import slipgrade as SG                                # noqa: E402
from engine import sliplive as SL                                 # noqa: E402
from engine import slipwatch as SW                                # noqa: E402

SAT = "did not play: leg removed"
OLD = "not in the box score"


def _men(team, *named, n=5):
    """``n`` men of one side: the named ones first, each ``(name, stats)``."""
    rows = [{"player": who, "team": team, "stats": st} for who, st in named]
    few = {"pts": 2, "sog": 1, "rush_yds": 3, "hits": 1}
    return rows + [{"player": f"{team} Reserve{i}", "team": team, "stats": few} for i in range(len(rows), n)]


def _fast(sport="nba", away="NYK", home="TOR", state="final", box_state="final", players=(), games=None):
    base = Path(tempfile.mkdtemp())
    (base / "pbp").mkdir()
    row = {"home": home, "away": away, "live": {"state": state, "home_score": 101, "away_score": 99, "period": 4,
                                                "clock": "0:00"}}
    row["game_pk" if sport == "mlb" else "event_id"] = "77"
    (base / ("live_mlb.json" if sport == "mlb" else f"live_{sport}.json")).write_text(
        json.dumps({"games": games or [row]}))
    if players is None:
        return base                                               # no box score on file
    if sport == "nhl":
        (base / "live_nhl_box.json").write_text(json.dumps({"games": [
            {"home": home, "away": away, "nhl_id": 1, "state": box_state, "players": list(players)}]}))
    else:
        (base / "pbp" / f"{sport}_77.json").write_text(json.dumps(
            {"league": sport, "event_id": "77", "live": {"state": box_state}, "players": list(players)}))
    return base


KNICKS = _men("NYK", ("Jalen Brunson", {"pts": 26, "ast": 5}), ("Josh Hart", {"pts": 9, "reb": 11}))
RAPTORS = _men("TOR", ("Scottie Barnes", {"pts": 14, "reb": 12}))


def _leg(who, team, market, side, line, **more):
    return dict({"player": who, "team": team, "market": market, "market_label": market, "side": side, "line": line,
                 "odds": -120, "book": "DraftKings", "p": 0.6}, **more)


def _ticket(*legs):
    return {"legs": list(legs), "joint": 0.3, "independent": 0.3, "fair_words": "+223", "take_words": "+236"}


BRUNSON = _leg("Jalen Brunson", "NYK", "pts", "OVER", 24.5)
BARNES = _leg("Scottie Barnes", "TOR", "reb", "OVER", 10.5)
SHORT = _leg("Scottie Barnes", "TOR", "pts", "OVER", 20.5)
TOWNS = _leg("Karl-Anthony Towns", "NYK", "pts", "UNDER", 21.5)
BOARD = {"game_parlays": {"games": [{"away": "NYK", "home": "TOR", "date": "2026-12-28",
                                     "threes": [_ticket(BRUNSON, BARNES, TOWNS), _ticket(BRUNSON, SHORT, TOWNS)],
                                     "twos": [_ticket(BRUNSON, TOWNS), _ticket(SHORT, TOWNS)], "scorers": []}]},
         "report_bets": [dict(TOWNS, away="NYK", home="TOR", source="ours"),
                         dict(BRUNSON, away="NYK", home="TOR", source="ours")]}


def _asked(sport, who, team, market, line, fast, away, home, side="over", known=True):
    row = {"home": home, "away": away}
    if known:
        row["player"] = who
    return SL.live_state({"league": sport, "player": who, "team": team, "market": market, "side": side, "line": line,
                          "row": row}, fast, time.time())


def test_his_leg_comes_off_and_the_ticket_stands_on_the_rest():
    game = RL.league("nba", BOARD, _fast(players=KNICKS + RAPTORS), time.time())[0]
    pair, bad, won, lost = game["tickets"]                          # the page's order: two legs, then three
    towns = won["legs"][2]
    assert towns["result"] == "void" and towns["note"] == SAT and "current" not in towns and "need" not in towns
    assert (won["state"], won["won"], won["left"], won["of"]) == ("won", 2, 0, 3)
    assert won["words"] == "Won: 2 of 3 legs hit, the other did not play" and "over" not in won
    assert lost["state"] == "lost" and lost["words"] == "Lost: Scottie Barnes missed"
    # One leg left is no parlay: the record voids it whatever that leg did, and a book pays it as a single bet.
    for t in (pair, bad):
        assert t["state"] == "void"
        assert t["words"] == "Void: one leg left is no parlay, and a book settles it as a single bet"
    # A pick of the report on its own has no ticket to come off.
    pick = next(p for p in game["picks"] if p["player"] == "Karl-Anthony Towns")
    assert pick["result"] == "void" and pick["note"] == "did not play: the bet is void"


def test_the_words_for_every_way_a_ticket_can_stand():
    def words(*res, over=False):
        st = RL.standing([{"player": f"P{i}", "result": r} for i, r in enumerate(res)], over)
        return st["state"], st["words"]
    assert words("won", "void", None) == ("alive", "One leg to go: P2")
    assert words("won", "void", None, None) == ("alive", "Alive: 1 of 3 legs in")
    assert words("won", "void", None, None, over=True) == \
        ("alive", "Over: 1 of 3 legs in, waiting on the official result")
    assert words("won", "won", "void", "void") == ("won", "Won: 2 of 4 legs hit, the others did not play")
    assert words("won", "won", "push", "void") == ("won", "Won: 2 of 4 legs hit, the others pushed or did not play")
    assert words("void", "void") == ("void", "Void: nobody on it played")
    assert words("push", "void", "void") == ("void", "Void: no leg left")
    assert words("lost", "void")[0] == words("won", "push")[0] == words("void", None)[0] == "void"
    # As they were: no leg off, and every leg on its number.
    assert words("won", "push", "won") == ("won", "Won: 2 of 3 legs hit, the other pushed")
    assert words("push", "push") == ("push", "Every leg landed on its number: a push")


def test_a_box_score_that_cannot_say_it_says_what_it_said():
    who = ("nba", "Karl-Anthony Towns", "NYK", "pts", 21.5)
    whole = KNICKS + RAPTORS
    for why, fast in (("no box score on file", _fast(players=None)),
                      ("a copy from the last minutes", _fast(players=whole, box_state="live")),
                      ("one side still landing", _fast(players=KNICKS + RAPTORS[:4])),
                      ("one side only", _fast(players=_men("NYK", n=12)))):
        st = _asked(*who, fast, "NYK", "TOR")
        assert st["note"] == OLD and "result" not in st, (why, st)
    live = _asked(*who, _fast(players=whole, state="live", box_state="live"), "NYK", "TOR")
    assert live["note"] == "not in the box score yet" and "result" not in live, "a game being played: he may come on"
    # A slip's own words for a man we could not name: his line may be there under the spelling we have for him.
    st = _asked(*who, _fast(players=whole), "NYK", "TOR", known=False)
    assert st["note"] == OLD and "result" not in st
    # A doubleheader: he sat out the first game, and the bet may be on the second.
    row = {"home": "NYY", "away": "BOS", "live": {"state": "final", "home_score": 5, "away_score": 2}}
    box = _men("NYY", n=9) + _men("BOS", n=9)
    one = _fast("mlb", "BOS", "NYY", players=box, games=[dict(row, game_pk="77")])
    two = _fast("mlb", "BOS", "NYY", players=box, games=[dict(row, game_pk="77"),
                                                         dict(row, game_pk="78", live={"state": "scheduled"})])
    judge = ("mlb", "Aaron Judge", "NYY", "hits", 0.5)
    assert _asked(*judge, one, "BOS", "NYY")["result"] == "void"
    assert "result" not in _asked(*judge, two, "BOS", "NYY")


def test_football_waits_for_the_file_that_says_who_played():
    box = _men("DET", ("David Montgomery", {"rush_yds": 61}), n=12) + _men("GB", n=12)
    for sport, says in (("nfl", "no stat line: settles when the snap counts are in"),
                        ("cfb", "no stat line: settles when the official stats are in")):
        fast = _fast(sport, "DET", "GB", players=box)
        st = _asked(sport, "Jameson Williams", "DET", "rec_yds", 44.5, fast, "DET", "GB")
        assert st["note"] == says and "result" not in st, "he may have played and caught nothing"
        none = _fast(sport, "DET", "GB", players=None)
        assert _asked(sport, "Jahmyr Gibbs", "DET", "rush_yds", 60.5, none, "DET", "GB")["note"] == OLD
        legs = [_leg("David Montgomery", "DET", "rush_yds", "OVER", 49.5),
                _leg("Jameson Williams", "DET", "rec_yds", "OVER", 44.5)]
        board = {"game_parlays": {"games": [{"away": "DET", "home": "GB", "date": "2026-12-28", "threes": [],
                                             "scorers": [], "twos": [_ticket(*legs)]}]}}
        ticket = RL.league(sport, board, fast, time.time())[0]["tickets"][0]
        assert ticket["words"] == "Over: 1 of 2 legs in, waiting on the official result"


def test_a_team_mate_with_his_initial_and_surname_is_not_him():
    thunder = _men("OKC", ("Jaylin Williams", {"pts": 7, "reb": 6}), ("Chet Holmgren", {"pts": 20}))
    box = thunder + _men("DAL")
    ask = ("nba", "Jalen Williams", "OKC", "pts", 18.5)
    over = _asked(*ask, _fast(away="OKC", home="DAL", players=box), "OKC", "DAL")
    assert "current" not in over and over["result"] == "void", "he sat; Jaylin's seven points are not his"
    live = _asked(*ask, _fast(away="OKC", home="DAL", state="live", box_state="live", players=box), "OKC", "DAL")
    assert "current" not in live and live["note"] == "not in the box score yet"
    assert _asked("nba", "Jaylin Williams", "OKC", "pts", 6.5, _fast(away="OKC", home="DAL", players=box),
                  "OKC", "DAL")["current"] == 7
    # Football's box score spells some men another way than our numbers do, and a slip's own words may be a short name.
    backs = _men("PHI", ("Kenny Gainwell", {"rush_yds": 41}), n=9) + _men("DAL", n=9)
    assert _asked("nfl", "Kenneth Gainwell", "PHI", "rush_yds", 30.5, _fast("nfl", "PHI", "DAL", players=backs),
                  "PHI", "DAL")["current"] == 41
    duke = _men("DUKE", ("Michael Johnson", {"pts": 12})) + _men("UNC")
    assert _asked("cbb", "Mike Johnson", "DUKE", "pts", 10.5, _fast("cbb", "DUKE", "UNC", players=duke),
                  "DUKE", "UNC", known=False)["current"] == 12


def test_hockeys_box_score_says_who_was_scratched():
    box = _men("EDM", ("Connor McDavid", {"sog": 3.0}), n=19) + _men("VAN", ("Quinn Hughes", {"sog": 2.0}), n=19)
    def ask(who, team, players, state="final"):
        fast = _fast("nhl", "VAN", "EDM", box_state=state, players=players)
        return _asked("nhl", who, team, "sog", 1.5, fast, "VAN", "EDM")
    assert ask("Zach Hyman", "EDM", box)["result"] == "void" and ask("Connor McDavid", "EDM", box)["result"] == "won"
    assert "result" not in ask("Zach Hyman", "EDM", box, state="live"), "the league has not called it over"
    # The league's short names, for men the roster file does not name: two of them fit, or one that may be the other.
    two = box + [{"player": "E. Pettersson", "team": "VAN", "stats": {"sog": 1.0}} for _ in range(2)]
    for who, players in (("Elias Pettersson", two), ("Elias Pettersson (D)", two), ("Elias Pettersson (D)", two[:-1])):
        st = ask(who, "VAN", players)
        assert st["note"] == OLD and "result" not in st and "current" not in st, (who, st)
    assert ask("Elias Pettersson", "VAN", two[:-1])["current"] == 1, "one short name, and only one man it fits"


NBA_BOARD = {"nba": {"games": [{"home": "TOR", "away": "NYK", "date": "2026-12-28", "kickoff": "19:30"}],
                     "recommendations": [
                         {"player": who, "team": team, "opponent": opp, "market": "pts", "line": line, "side": side,
                          "odds": -110, "hit_prob": 0.55, "home": "TOR", "away": "NYK"}
                         for who, team, opp, line, side in (("Jalen Brunson", "NYK", "TOR", 24.5, "over"),
                                                            ("Karl-Anthony Towns", "NYK", "TOR", 21.5, "under"),
                                                            ("Scottie Barnes", "TOR", "NYK", 20.5, "over"))]}}


def _slip(*legs, odds=264):
    return {"legs": [{"sport": "nba", "player": who, "team": team, "game": "NYK @ TOR", "market": "pts", "side": side,
                      "line": line, "odds": o, "text": who} for who, team, side, line, o in legs],
            "total_odds": odds, "stake": 20}


WON = ("Jalen Brunson", "NYK", "over", 24.5, -110)
OUT = ("Karl-Anthony Towns", "NYK", "under", 21.5, -110)
MISSED = ("Scottie Barnes", "TOR", "over", 20.5, -110)


def test_a_slip_is_paid_without_the_leg_of_a_man_who_sat():
    live = SL.Live({"nba": {}}, fast_dir=_fast(players=KNICKS + RAPTORS))
    card = SG.grade(_slip(WON, OUT), NBA_BOARD, live=live, brief=True)
    assert {l["player"]: l["live"].get("result") for l in card["legs"]} == \
        {"Jalen Brunson": "won", "Karl-Anthony Towns": "void"}
    assert card["now"] == {"won": 1, "lost": 0, "push": 0, "live": 0, "void": 1, "status": "won", "left": 0, "start": 0,
                           "chance": 1.0}
    assert "Live: no leg left to decide: 1 won, 1 did not play." in SG.summary(card)
    # 3.64 without a -110 leg (1.909) is 1.907: -110, what the other leg pays alone.
    paid = lambda odds, c: [(SW.settled({"result": "pending", "odds": odds}, c) or {}).get(k)       # noqa: E731
                            for k in ("result", "paid_odds")]
    assert paid(264, card) == ["win", -110]
    lost = SG.grade(_slip(MISSED, OUT), NBA_BOARD, live=live, brief=True)
    assert paid(264, lost) == ["loss", None], "the leg left is the bet, and lost"
    alone = SG.grade(_slip(OUT, odds=-110), NBA_BOARD, live=live, brief=True)
    assert paid(-110, alone) == ["push", None], "the stake comes back"
    # One leg still to play: the hedge and the cash-out are worked on what the ticket pays without him.
    still = SL.Live({"nba": {}}, fast_dir=_fast(players=KNICKS + RAPTORS, games=[
        {"event_id": "77", "home": "TOR", "away": "NYK", "live": {"state": "final", "home_score": 9, "away_score": 8}},
        {"event_id": "78", "home": "LAL", "away": "BOS", "live": {"state": "scheduled"}}]))
    board = {"nba": dict(NBA_BOARD["nba"], recommendations=NBA_BOARD["nba"]["recommendations"] + [
        {"player": "Jayson Tatum", "team": "BOS", "opponent": "LAL", "market": "pts", "line": 26.5, "side": "over",
         "odds": -110, "hit_prob": 0.55, "home": "LAL", "away": "BOS"}])}
    slip = _slip(WON, OUT, odds=596)
    slip["legs"].append(dict(_slip(("Jayson Tatum", "BOS", "over", 26.5, -110))["legs"][0], game="BOS @ LAL"))
    card = SG.grade(slip, board, live=still, brief=True)
    assert card["now"]["left"] == 1 and card["now"]["void"] == 1
    without = SG.to_decimal(596) / SG.to_decimal(-110)
    assert abs(card["cashout"]["payout"] - without) < 1e-3, card["cashout"]
    assert "Jayson Tatum" in card["hedge"]["leg"] and abs(card["hedge"]["payout"] - without) < 1e-3, card["hedge"]


def _node(script):
    node = shutil.which("node") or "/opt/node22/bin/node"
    got = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=60)
    assert got.returncode == 0, got.stderr[-1500:]
    return got.stdout


def test_the_page_draws_the_leg_the_ticket_and_both_counts():
    RL.forget()
    doc = RL.snapshot({"nba": BOARD}, _fast(players=KNICKS + RAPTORS), time.time())
    RL.forget()
    html = " ".join(_node(
        "const vm = require('vm'); const fs = require('fs');"
        "const esc = (s) => String(s == null ? '' : s).replace(/[&<>\"']/g, (c) => '&#' + c.charCodeAt(0) + ';');"
        "const ctx = { window: {}, escapeHtml: esc, escapeAttr: esc, slugify: (s) => s, teamName: (t) => t,"
        " playerAvatar: (n) => `[${n}]` }; vm.createContext(ctx);"
        f"vm.runInContext(fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'report.js'))}, 'utf8'), ctx);"
        f"process.stdout.write(ctx.window.QBReport.liveTickets({json.dumps(doc)}, {{}}));").split())
    assert "Picks: 1 in · 1 didn’t play" in html and "Parlays: 1 won · 1 lost · 2 void</p>" in html, html[:600]
    for why in ("did not play: leg removed", "did not play: the bet is void"):
        assert f'<span class="grl-need quiet">{why}</span><span class="grl-chip void">Void</span>' in html, why
    assert '<i class="won"></i><i class="won"></i><i class="void push"></i>' in html, "a grey dot, as a push has"
    assert '<div class="grl-t s-void">' in html and "undefined" not in html


def test_the_saved_slips_card_says_it_in_plain_words():
    out = json.loads(_node(
        "const vm = require('vm'); const fs = require('fs'); const ctx = { window: {} }; vm.createContext(ctx);"
        f"const src = fs.readFileSync({json.dumps(str(ROOT / 'web' / 'js' / 'slip.js'))}, 'utf8');"
        "vm.runInContext(src.replace('entryOf, settleOne', 'entryOf, nowHTML, trackLegHTML, settleOne'), ctx);"
        "const S = ctx.window.QBSlip, now = (n) => S.nowHTML(n).replace(/<[^>]+>/g, '');"
        "const leg = { player: 'KAT', market: 'pts', side: 'under', line: 21.5, league: 'nba', live: { state: 'final',"
        " home: 'TOR', away: 'NYK', home_score: 101, away_score: 99, result: 'void',"
        " note: 'did not play: leg removed' } };"
        "process.stdout.write(JSON.stringify([now({ status: 'won', won: 2, push: 0 }),"
        " now({ status: 'won', won: 1, void: 1 }), now({ status: 'won', won: 0, void: 1 }),"
        " now({ status: 'open', won: 1, void: 1, live: 1, chance: 0.5 }),"
        " S.trackLegHTML(leg)]));"))
    assert out[0] == "Every leg has won." and out[1] == "Won: every leg left on the ticket."
    assert out[2] == "No leg left on the ticket: your stake comes back."
    assert out[3].startswith("Live · 1 won · 1 did not play · 1 in play")
    assert '<span class="pgr-res r-void">Did not play</span>' in out[4] and "did not play: leg removed" in out[4]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("PASS", fn.__name__)
    print(f"{len(fns)} tests passed.")
