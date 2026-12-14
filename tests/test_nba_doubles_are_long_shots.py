"""The NBA's double-doubles and triple-doubles are Long Shots (7 December 2026).

Ethan: "Also we can implement long shots for NBA by doing if we think anyone that game will get a triple double or
double double. Obv we won't use picks that's -400 or -100, but like +300 and up." Held here:

  * our chance (engine/nbadoubles) is tonight's projection drawn around the shape of his own games, read by their
    minutes and by their stat lines half and half (tools/nba_doubles_study.py: the reader the training seasons chose,
    honest on a season it never saw), and two (three) of the five at ten or more;
  * a pick is a price from +300 to +2500 our chance, pulled halfway to the market's, beats by 10% or more, within a
    tenth of the market's chance, one market a player, two a game; a heavy price is listed and never a pick;
  * a man ruled out is never read; a price from another game is not his; a posted under on a stat that would carry
    the double holds it off the picks, and a double-double pick shuts the under on the Over/Under page;
  * a game with no price lists its likeliest by our numbers with the price that would make each a pick;
  * the pull buys the two markets on a game's pulls in its last six hours (no league's plan moves); the build
    fills the board, journals the picks at 0.1u
    and the journal grades them off his box score by counting his stats at ten or more;
  * the board is a member's; the report says it; the Long Shots page and the Record page read it.

    python3 tests/test_nba_doubles_are_long_shots.py
"""
import datetime as dt
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, ledger                                       # noqa: E402
from engine import nbadoubles as D                                  # noqa: E402

GAMES = [{"home": "NYK", "away": "BOS", "date": "2099-12-07", "kickoff": "19:30"},
         {"home": "MIA", "away": "PHI", "date": "2099-12-07", "kickoff": "20:00"}]


def _hist(pts, reb, ast, mins=30.0, n=20, seed=1):
    rnd = random.Random(seed)
    out = {"minutes": [], "pts": [], "reb": [], "ast": [], "stl": [], "blk": [], "dates": []}
    for i in range(n):
        m = max(10.0, rnd.gauss(mins, 4))
        f = m / mins
        out["minutes"].append(round(m, 1))
        out["pts"].append(max(0, round(rnd.gauss(pts * f, 5))))
        out["reb"].append(max(0, round(rnd.gauss(reb * f, 2.5))))
        out["ast"].append(max(0, round(rnd.gauss(ast * f, 2))))
        out["stl"].append(max(0, round(rnd.gauss(1.0, 1))))
        out["blk"].append(max(0, round(rnd.gauss(0.5, 0.8))))
        out["dates"].append(f"2099-11-{(30 - i):02d}")
    return out


PLAYERS = {  # name: (team, opponent, pts, reb, ast)
    "Glass Center": ("NYK", "BOS", 16, 11, 2),
    "Board Forward": ("BOS", "NYK", 14, 8, 3),
    "Point Wizard": ("NYK", "BOS", 22, 7, 9),
    "Hurt Big": ("BOS", "NYK", 15, 10, 2),
    "Heat Big": ("MIA", "PHI", 15, 9, 2),
    "Heat Guard": ("MIA", "PHI", 20, 5, 7),
    "Sixers Bench": ("PHI", "MIA", 6, 2, 1),
}


def _recs():
    out = []
    for name, (team, opp, p, r, a) in PLAYERS.items():
        for mk, v in (("pts", p), ("reb", r), ("ast", a)):
            out.append({"player": name, "team": team, "opponent": opp, "market": mk, "projection": v,
                        "proj_minutes": 30.0, "headshot": f"https://x/{name[:4]}.png"})
    return out


def _hists():
    return {name: _hist(p, r, a, seed=i + 1) for i, (name, (_t, _o, p, r, a)) in enumerate(PLAYERS.items())}


def _q(name, market, yes, no=None, home="NYK", away="BOS", book="FanDuel"):
    return {f"{D._norm(name)}|{market}": {"player": name, "market": market, "home": home, "away": away,
                                           "quotes": [{"book": book, "yes_odds": yes, "no_odds": no,
                                                       "player": name}]}}


def _quotes():
    q = {}
    q.update(_q("Board Forward", "double_double", 450, -700))   # fair 17%, ours ~24%: a pick
    q.update(_q("Point Wizard", "triple_double", 1400))          # Yes only: ours ~9% against 6.7%
    q.update(_q("Point Wizard", "double_double", -110, -110))    # a heavy price: listed, never a pick
    q.update(_q("Glass Center", "double_double", -300, 240))     # the favourite: listed, never a pick
    q.update(_q("Hurt Big", "double_double", 500, -800))         # ruled out: never read
    q.update(_q("Heat Big", "double_double", 400, -600, home="NYK", away="BOS"))   # another game's price: not his
    return q


def _board(**kw):
    return D.board(_quotes(), GAMES, _recs(), _hists(), date="2099-12-07", out={"Hurt Big"}, **kw)


# --- our chance --------------------------------------------------------------------------------------------------
def test_the_count_curves_and_the_tally():
    assert abs(D.tail(8.0, None) - 0.2834) < 1e-3, "Poisson at 8: 10 or more 28.3% of the time"
    assert D.tail(8.0, 5.0) > D.tail(8.0, None), "a wider curve reaches ten more often from under it"
    assert D.tail(14.0, 5.0) < D.tail(14.0, None), "and less often from over it"
    assert abs(D.at_least([0.5, 0.5, 0.5], 2) - 0.5) < 1e-12
    assert abs(D.at_least([0.9, 0.2, 0.0, 0.0, 0.0], 2) - 0.18) < 1e-12
    assert D.tens_count({"pts": 12, "reb": 10, "ast": 9, "stl": 1, "blk": 0}) == 2
    assert D.recorded({"pts": 25, "reb": 9, "ast": 9}, "double_double") is False
    assert D.recorded({"pts": 25, "reb": 11, "ast": 10}, "triple_double") is True


def test_his_own_games_shape_the_chance_and_the_two_readings_are_blended():
    h = _hist(14, 8, 3)
    ch = D.chances({"pts": 14, "reb": 8, "ast": 3}, D.games_of(h))
    for mk in D.MARKETS:
        assert abs(ch[mk] - 0.5 * (ch["by_minutes"][mk] + ch["by_line"][mk])) < 1e-12
    assert 0.15 < ch["double_double"] < 0.35, ch
    assert ch["triple_double"] < 0.01
    assert D.carry(ch["tens"], "double_double") == ["pts", "reb"]
    center = D.chances({"pts": 16, "reb": 11, "ast": 2}, D.games_of(_hist(16, 11, 2)))
    assert center["double_double"] > ch["double_double"] > 0.0
    wizard = D.chances({"pts": 22, "reb": 7, "ast": 9}, D.games_of(_hist(22, 7, 9)))
    assert wizard["triple_double"] > 0.03 and D.carry(wizard["tens"], "double_double") == ["pts", "ast"]
    # the board's projection moves it: more rebounds tonight, a likelier double-double
    more = D.chances({"pts": 14, "reb": 10, "ast": 3}, D.games_of(h))
    assert more["double_double"] > ch["double_double"]
    # last season's games weigh half; a man with too few games this season is not read
    seasons = lambda d: int(str(d)[:4]) - (1 if str(d)[5:7] < "08" else 0)       # noqa: E731
    g = D.games_of(h, seasons, 2099)
    assert [round(w, 4) for w, _m, _x in g[:3]] == [1.0, 0.95, 0.9025]
    old = dict(h, dates=[f"2098-12-{(30 - i):02d}" for i in range(20)])
    assert D.games_of(old, seasons, 2099)[0][0] == D.LAST_W
    assert D.this_season_games(old, seasons, 2099) == 0


# --- the board ---------------------------------------------------------------------------------------------------
def test_the_board_prices_every_quoted_player_and_picks_only_long_prices():
    b = _board()
    got = {(r["player"], r["market"]) for r in b["rows"]}
    assert ("Board Forward", "double_double") in got and ("Point Wizard", "triple_double") in got
    assert ("Point Wizard", "double_double") in got and ("Glass Center", "double_double") in got
    assert not any(r["player"] == "Hurt Big" for r in b["rows"]), "a man ruled out is never read"
    assert not any(r["player"] == "Heat Big" for r in b["rows"]), "a price from another game is not his"
    picks = {(r["player"], r["market"]) for r in b["picks"]}
    assert picks == {("Board Forward", "double_double"), ("Point Wizard", "triple_double")}, b["picks"]
    for r in b["picks"]:
        assert r["odds"] >= 300 and r["ev"] >= D.MIN_EV and r["stake_units"] == D.STAKE and r["grade"] == D.GRADE
        assert r["side"] == "YES" and r["line"] == 0.5 and r["game"] == "BOS@NYK"
    bf = next(r for r in b["rows"] if r["player"] == "Board Forward")
    fair = (1 / 5.5) / (1 / 5.5 + 700 / 800)
    assert abs(bf["fair_prob"] - round(fair, 4)) < 1e-4, "the market's chance is the two-way price, hold out"
    assert abs(bf["prob"] - round(fair + 0.5 * (bf["raw_prob"] - fair), 4)) < 2e-4, "ours pulled halfway to it"
    pw = next(r for r in b["rows"] if (r["player"], r["market"]) == ("Point Wizard", "triple_double"))
    pulled = round(pw["implied"] + 0.5 * (pw["raw_prob"] - pw["implied"]), 4)
    assert pw["fair_prob"] is None and abs(pw["prob"] - pulled) < 2e-4
    assert bf["carry"] == ["pts", "reb"] and bf["expected_opportunities"] == "14.0 / 8.0 / 3.0"
    assert bf["primary_reason"].startswith(f"{bf['raw_prob']:.0%} to record a double-double by our numbers")
    assert b["games"] == 1 and b["quoted"] == len(b["rows"])


def test_a_gap_too_wide_to_believe_is_never_a_pick_and_one_market_a_player():
    q = _q("Glass Center", "double_double", 600, -1000)          # ours ~50% against a 14% market: our error
    b = D.board(q, GAMES, _recs(), _hists(), out=set())
    r = b["rows"][0]
    assert r["credible"] is False and not b["picks"], r
    # a triple-double and a double-double both worth it: one market a player, the better return
    both = {**_q("Point Wizard", "triple_double", 1400), **_q("Point Wizard", "double_double", 300)}
    b = D.board(both, GAMES, _recs(), _hists(), out=set())
    assert len([p for p in b["picks"] if p["player"] == "Point Wizard"]) <= 1
    rows = [{"player": f"P{i}", "team": "NYK", "game": "BOS@NYK", "odds": 500, "prob": 0.3, "raw_prob": 0.3,
             "credible": True} for i in range(4)]
    assert len(D.pick(rows)) == D.PER_GAME


def test_a_posted_under_on_a_stat_that_carries_it_holds_the_double():
    from engine import overunder as OU
    board = {"most_likely": [{"player": "Board Forward", "team": "BOS", "market": "reb", "side": "UNDER",
                              "line": 8.5, "hit_prob": 0.6, "model_prob": 0.6, "odds": -120}]}
    posts = OU.posts(board, "nba")
    b = _board(against=posts)
    bf = next(r for r in b["rows"] if r["player"] == "Board Forward")
    assert bf["held_by"] and "Board Forward" not in {r["player"] for r in b["picks"]}, bf
    # an under on his assists does not carry this double: it stands
    board["most_likely"][0]["market"] = "ast"
    b = _board(against=OU.posts(board, "nba"))
    assert "Board Forward" in {r["player"] for r in b["picks"]}
    # and the other way round: the double-double pick shuts the under on his points and rebounds on Over/Under
    said = OU.posts({"doubles": b}, "nba").get(OU._norm("Board Forward")) or []
    assert {(p["market"], p["side"], p["where"]) for p in said} == {("pts", "over", "longshot"),
                                                                     ("reb", "over", "longshot")}, said
    sides, fixed = OU.open_sides(said, "BOS", "reb")
    assert set(sides) == {"over"} and fixed, (sides, fixed)


def test_a_game_with_no_price_lists_its_likeliest_and_never_picks_them():
    b = _board()
    ours = [r for r in b["ours"] if r["game"] == "PHI@MIA"]
    assert ours and b["ours_games"] == 1 and all(not r["priced"] for r in ours)
    assert {r["player"] for r in ours} <= {"Heat Big", "Heat Guard"}, "the bench man is no long shot"
    for r in ours:
        assert D.MIN_PROB <= r["prob"] <= D.OURS_MAX
        if r["need_odds"]:
            assert D.ODDS[0] <= r["need_odds"] <= D.ODDS[1]
            # at that price, half our way to the price's own chance clears the bar
            p = r["prob"]
            imp = D.implied(r["need_odds"])
            assert D.expected_return(imp + D.SHRINK * (p - imp), r["need_odds"]) >= D.MIN_EV - 1e-9
    assert not any(r["player"] in {x["player"] for x in ours} for r in b["picks"])
    empty = D.board({}, GAMES, _recs(), _hists(), out=set())
    assert empty["why"] and not empty["rows"] and empty["ours_games"] == 2


def test_each_game_keeps_its_rows_for_its_report_and_the_report_says_them():
    from engine import leaguereport as LR
    b = _board()
    rows = b["by_game"]["BOS@NYK"]
    assert rows and len(rows) <= D.BY_GAME_ROWS and set(rows[0]) <= set(D.GAME_KEYS) | {"pick"}
    assert {r["player"] for r in rows if r["pick"]} == {"Board Forward", "Point Wizard"}

    class C:
        away, home = "BOS", "NYK"
        result = {"doubles": b}
    sec = LR.nba_doubles(C())
    assert sec and sec["title"] == "Double-double watch", sec
    text = str(sec)
    assert "Board Forward (BOS) to record a double-double: +450 at FanDuel" in text, text
    assert "points and rebounds" in text and "The double-double board" in text
    assert "Sims" not in str(sec["blocks"][1]["head"]), "no sims on file: no Sims column"
    # the game's own sims beside ours (simgameboard.double_shares off the kept file's players)
    from engine import simgameboard as SB
    kept = {"trials": 10000, "p_home_win": 0.55, "players": [
        {"name": "Board Forward", "dd": 0.27, "td": 0.01}, {"name": "Point Wizard", "dd": 0.41, "td": 0.09},
        {"name": "Odd Row", "dd": 0.1, "td": 0.2}, {"name": "No Count"}]}
    assert SB.double_shares(kept) == {"Point Wizard": {"double_double": 0.41, "triple_double": 0.09},
                                      "Board Forward": {"double_double": 0.27, "triple_double": 0.01}}
    assert SB.report_sim(kept, "nba")["doubles"]["Board Forward"]["double_double"] == 0.27
    assert "doubles" not in SB.report_sim(kept, "cbb")
    C.g = {"sim": SB.report_sim(kept, "nba")}
    sec = LR.nba_doubles(C())
    table = sec["blocks"][1]
    assert table["head"][:4] == ["Player", "Market", "Ours", "Sims"], table["head"]
    assert "he got there in 27% of our 10,000 simulated games" in str(sec["blocks"][0]), sec["blocks"][0]
    assert "10,000 games our basketball simulator played" in table["note"]
    C.away, C.home = "PHI", "MIA"
    sec = LR.nba_doubles(C())
    assert sec and LR.NBA_DOUBLE_WAIT in str(sec), sec
    assert LR.nba_doubles(type("X", (), {"away": "A", "home": "B", "result": {}})()) is None
    assert LR.nba_doubles in LR.NBA[0] and LR.NBA[0].index(LR.nba_doubles) == LR.NBA[0].index(LR.nba_first_basket) + 1


# --- the pull, the build, the journal ----------------------------------------------------------------------------
def test_the_pull_buys_the_two_markets_near_tip_only_and_keeps_them_apart():
    from engine.sources import oddsapi
    from engine import oddsbudget
    cfg = oddsapi.SPORT_CONFIG["nba"]
    assert cfg["late"] == {"player_double_double": "double_double", "player_triple_double": "triple_double"}
    assert cfg["scorers"] == {"player_first_basket": "first_basket"}, "the first basket rides every pull, as before"
    assert {"player_double_double", "player_triple_double"} <= oddsapi.UNPROVEN_MARKETS, "a refusal drops them"
    assert "late" not in oddsapi.SPORT_CONFIG["wnba"]
    # near tip only: the month's plan keeps the NBA at twenty a game and every league's funding where it was
    assert oddsbudget.EVENT_CREDITS["nba"] == 20 and oddsapi.LATE_HOURS == 6.0
    now = 1_900_000_000.0
    import datetime as _dt

    def ev(hours):
        t = _dt.datetime.fromtimestamp(now + hours * 3600, _dt.timezone.utc)
        return {"commence_time": t.isoformat().replace("+00:00", "Z")}
    assert oddsapi.starts_within(ev(5.5), oddsapi.LATE_HOURS, now) is True
    assert oddsapi.starts_within(ev(-0.5), oddsapi.LATE_HOURS, now) is True, "a started game is inside it"
    assert oddsapi.starts_within(ev(7), oddsapi.LATE_HOURS, now) is False, "the noon pull of a 7pm game does not buy"
    assert oddsapi.starts_within({"commence_time": ""}, 6, now) is False, "never for a game that cannot be dated"
    src = (ROOT / "engine" / "sources" / "oddsapi.py").read_text(encoding="utf-8")
    # 14 December 2026: the NBA's markets on trial ride the same near-tip pulls (`late_props`), so the late keys are
    # the doubles' and theirs (tests/test_the_nba_new_markets_stand_trial_before_they_reach_a_pick.py).
    assert "late_keys = list(late_map) + list(late_props)" in src
    assert "ev_markets = markets + (late_keys if late_keys and starts_within(ev, LATE_HOURS) else [])" in src
    assert "payload, quota = fetch_event_odds(ev[\"id\"], key, markets=ev_markets," in src
    assert "for k, quotes in parse_event_scorers(payload, read_map).items():" in src
    assert "elif k[1] in DOUBLES_MARKETS and quotes:" in src
    assert 'dd = result.doubles.setdefault(f"{k[0]}|{k[1]}", {' in src
    payload = {"bookmakers": [{"key": "fanduel", "markets": [{"key": "player_double_double", "outcomes": [
        {"name": "Yes", "description": "Board Forward", "price": 450},
        {"name": "No", "description": "Board Forward", "price": -700}]}]}]}
    got = oddsapi.parse_event_scorers(payload, {**cfg["scorers"], **cfg["late"]})
    (k, quotes), = got.items()
    assert k == (oddsapi.normalize_name("Board Forward"), "double_double")
    assert quotes[0]["yes_odds"] == 450 and quotes[0]["no_odds"] == -700


def test_the_build_fills_the_board_and_journals_its_picks():
    src = (ROOT / "nba_build.py").read_text(encoding="utf-8")
    assert 'doubles_quotes = getattr(res, "doubles", None) or {}' in src
    assert 'out["doubles"] = _db' in src
    assert 'out["long_shots"] = list(out.get("long_shots") or []) + list(_db["picks"])' in src
    assert 'against=_ovu.posts(out, args.league))' in src
    assert 'if out.get("first_basket") or out.get("doubles"):' in src
    assert {"double_double", "triple_double"} <= ledger.LONGSHOT_MARKETS
    assert {"double_double", "triple_double"} <= ledger.SETTLEABLE_LONGSHOTS


def _history(day, lines):
    t = Path(tempfile.mkdtemp())
    L = ledger.connect(t / "l.db")
    ledger.configure_bankroll(L, starting=1000, unit_pct=1)
    H = db.connect(t / "h.db")
    H.execute("INSERT INTO games (sport, season, period, game_id, date, home, away, home_score, away_score) "
              "VALUES ('nba', 2026, ?, '0022600400', ?, 'NYK', 'BOS', 110, 104)", (day, day))
    for player, (team, stats) in lines.items():
        db.upsert_player_logs(H, [{"sport": "nba", "season": 2026, "period": day, "game_id": "0022600400",
                                   "player": player, "team": team, "opponent": "NYK" if team == "BOS" else "BOS",
                                   "position": "S", "home": 1 if team == "NYK" else 0, "market": mk,
                                   "value": float(v)} for mk, v in stats.items()])
    H.commit()
    return L, H


def test_the_journal_grades_them_off_his_box_score():
    day = (dt.date.today() - dt.timedelta(days=3)).isoformat()
    L, H = _history(day, {"Board Forward": ("BOS", {"pts": 12, "reb": 10, "ast": 3, "stl": 1, "blk": 0}),
                          "Point Wizard": ("NYK", {"pts": 25, "reb": 9, "ast": 11, "stl": 2, "blk": 1}),
                          "No Assists": ("NYK", {"pts": 20, "reb": 12})})
    games = [dict(g, date=day) for g in GAMES]
    b = D.board(_quotes(), games, _recs(), _hists(), date=day, out={"Hurt Big"})
    assert {(r["player"], r["market"]) for r in b["picks"]} == {("Board Forward", "double_double"),
                                                                 ("Point Wizard", "triple_double")}
    n = ledger.log_longshots(L, {"sport": "nba", "date": day, "games": games, "long_shots": b["picks"]})
    assert n == 2
    L.execute("INSERT INTO bets (ts, sport, date, player, market, side, line, book, odds, hit_prob, grade, "
              "stake_units, stake_dollars, status, category, team) VALUES ('t','nba',?,'No Assists',"
              "'double_double','OVER',0.5,'DK',400,0.3,'Long Shot',0.1,0,'open','longshot','NYK')", (day,))
    L.commit()
    rows = L.execute("SELECT player, market, side, line, stake_units, category FROM bets "
                     "WHERE player != 'No Assists' ORDER BY player").fetchall()
    assert [tuple(r) for r in rows] == [("Board Forward", "double_double", "OVER", 0.5, 0.1, "longshot"),
                                       ("Point Wizard", "triple_double", "OVER", 0.5, 0.1, "longshot")], rows
    ledger.settle_from_history(L, H)
    got = {r["player"]: r["status"] for r in L.execute("SELECT player, status FROM bets")}
    assert got["Board Forward"] == "won", "12 points and 10 rebounds is a double-double"
    assert got["Point Wizard"] == "lost", "9 rebounds is one short of the triple"
    assert got["No Assists"] == "open", "no assists on file: not graded on a partial box"
    assert ledger.COUNTED_MARKETS == {("nba", "double_double"): 2, ("nba", "triple_double"): 3}


def test_the_live_tab_clears_a_double_the_moment_he_gets_there():
    from engine import livepicks as LP
    assert LP._doubles_so_far({"pts": 12, "reb": 9, "ast": 4}) == {"double_double": 0.0, "triple_double": 0.0}
    assert LP._doubles_so_far({"pts": 12, "reb": 10, "ast": 4}) == {"double_double": 1.0, "triple_double": 0.0}
    assert LP._doubles_so_far({"pts": 12, "reb": 10, "ast": 10}) == {"double_double": 1.0, "triple_double": 1.0}
    assert LP._doubles_so_far({"pts": 30}) == {}, "not on a box missing his rebounds and assists"
    assert LP.market_label("double_double", "nba") == "Double-Double"
    src = (ROOT / "engine" / "livepicks.py").read_text(encoding="utf-8")
    assert 'if league == "nba":\n            stats.update(_doubles_so_far(stats))' in src


# --- members, pages ----------------------------------------------------------------------------------------------
def test_the_whole_board_is_a_members():
    from engine import gate
    assert "doubles" in gate.PAID_KEYS and "doubles" in gate.paid_keys_for("nba.json")
    b = _board()
    out = gate.redact({"games": [{"away": "BOS", "home": "NYK"}], "doubles": b, "long_shots": b["picks"]}, "nba.json")
    assert out["doubles"] == {} and out["long_shots"] == [], out
    assert "Board Forward" not in str(out)


def test_the_long_shots_page_and_the_record_read_it():
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    stub = 'function renderDoubles(...a) { return roomCall(renderDoubles, "renderDoubles", "js/doubles.js", null, a); }'
    assert stub in app
    assert '(state.data.doubles ? `<div id="ls-doubles" style="grid-column:1/-1;min-width:0"></div>` : "")' in app
    assert "if (state.data.doubles) renderDoubles();" in app
    assert ': /_double$/.test(r.market) ? "Pts / Reb / Ast"' in app
    room = (ROOT / "web" / "js" / "doubles.js").read_text(encoding="utf-8")
    assert "window.renderDoubles = renderDoubles;" in room and 'document.getElementById("ls-doubles")' in room
    assert "under +300, never a pick" in room and "the price that makes it a pick" in room
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    assert rec.count('double_double: ["yes", "no"], triple_double: ["yes", "no"]') == 2
    assert 'const LS_MARKET_ORDER = ["double_double", "triple_double",' in rec
    sw = (ROOT / "web" / "sw.js").read_text(encoding="utf-8")
    assert '"/js/doubles.js"' in sw
    from engine import shrink
    assert "js/doubles.js" in shrink.FILES
    assert "/js/doubles.js" in (ROOT / "deploy" / "Caddyfile").read_text(encoding="utf-8")


def test_the_nba_sims_count_each_double_the_box_score_way():
    """The NBA sims count our double-double and triple-double picks on a game (simcourtboard.game_props, kind
    "longshot") the box score's way: ten or more in two (three) of points, rebounds, assists, steals and blocks
    (simcourt.COUNTED); the sim record grades them, and the sims' own double-double chances, off the real box."""
    from engine import simcourt as C, simcourtboard as CB, simrecord as SR

    class Match:
        codes = ["BOS", "NYK"]

    class Runs:
        lines = {(0, C.PTS): [12, 25, 9, 20], (0, C.REB): [10, 9, 9, 12], (0, C.AST): [3, 11, 10, 10],
                 (0, C.STL): [0, 1, 0, 2], (0, C.BLK): [0, 0, 1, 0]}

        def __len__(self):
            return 4
    keep = C._player
    C._player = lambda match, name, sides: 0
    try:
        leg = {"player": "Board Forward", "team": "BOS", "market": "double_double", "side": "OVER", "line": 0.5}
        assert list(C.leg_outcomes(Match(), Runs(), leg)) == [1, 1, 0, 1]
        assert list(C.leg_outcomes(Match(), Runs(), dict(leg, market="triple_double"))) == [0, 0, 0, 1]
        assert list(C.leg_outcomes(Match(), Runs(), dict(leg, side="NO"))) == [0, 0, 1, 0]
    finally:
        C._player = keep
    pick = {"player": "Board Forward", "team": "BOS", "market": "double_double", "prob": 0.21, "odds": 420}
    board = {"doubles": {"picks": [pick, dict(pick), dict(pick, player="Elsewhere", team="LAL"),
                                   dict(pick, market="first_basket")]}}
    props = CB.game_props(board, {"home": "NYK", "away": "BOS"})
    assert props == [{"player": "Board Forward", "team": "BOS", "market": "double_double", "side": "OVER",
                      "line": 0.5, "hit_prob": 0.21, "odds": 420, "kind": CB.DOUBLES_KIND}], props
    box = {SR.name_key("Board Forward"): {"pts": 12, "reb": 10, "ast": 3, "stl": 0, "blk": 0},
           SR.name_key("No Assists"): {"pts": 20, "reb": 12}}
    assert SR.grade_leg(dict(pick, side="OVER"), box) == 1.0
    assert SR.grade_leg(dict(pick, market="triple_double", side="OVER"), box) == 0.0
    assert SR.grade_leg(dict(pick, player="No Assists", side="OVER"), box) is None, "not on a partial box"
    _, chances = SR.grade_players({"league": "nba", "players": [{"name": "Board Forward", "side": 0, "dd": 0.31},
                                                                {"name": "No Assists", "side": 1, "dd": 0.4}]}, box)
    assert chances == [{"name": "Board Forward", "side": 0, "p": 0.31, "hit": 1.0}], chances
    court = (ROOT / "web" / "js" / "simcourt.js").read_text(encoding="utf-8")
    assert 'r.kind === "longshot" ? "Long shot"' in court and 'double_double: "Double-double"' in court
    game = (ROOT / "web" / "js" / "simgame.js").read_text(encoding="utf-8")
    assert 'kind === "longshot" ? "Long shot"' in game and 'double_double: "Double-double"' in game
    assert '`players with a double-double (the sims expected ${said})`' in game


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                import traceback
                traceback.print_exc(limit=6)
                print(f"  FAIL {name}: {exc!r}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
