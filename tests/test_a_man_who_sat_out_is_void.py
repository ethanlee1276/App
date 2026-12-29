"""A man who did not play is void, never graded on the night before (28 December 2026).

An NBA or NHL team plays two nights running, a man sits out the second, and his bet found no stat row on its own
date. The settler's day-before look (built for box scores filed a day early) then graded it on last night's
number: 291 settled rows since 29 September, 15 of them game report picks and 38 of them legs on 36 parlays. So:

  * the look back is refused when his team has a final on the bet's own date; the no-show sweep voids him;
  * a team that was idle that day still has its early-filed box found (the look back's own job);
  * the audit pass voids the ones already graded that way, with its reason written, and their parlays follow;
  * only with proof: his number of the night before, his team's final, its box score in, and him nowhere in it;
  * so is a bet graded on another man of his name, on a night he sat out (Vancouver's two Elias Petterssons).

    python3 tests/test_a_man_who_sat_out_is_void.py
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import db as H, ledger as L, parlayledger as P  # noqa: E402

DAY = (dt.date.today() - dt.timedelta(days=3)).isoformat()
EVE = (dt.date.today() - dt.timedelta(days=4)).isoformat()


def _game(sport, day, home, away, hs=100, as_=90):
    return {"sport": sport, "season": 2026, "period": day, "game_id": f"{away}@{home}-{day}", "home": home,
            "away": away, "home_score": hs, "away_score": as_, "spread": 0.0, "total": None, "roof": "",
            "surface": "", "temp": None, "wind": None, "extra": None}


def _line(sport, day, player, team, opp, market, value):
    return {"sport": sport, "season": 2026, "period": day, "game_id": f"g-{team}-{day}", "player": player,
            "team": team, "opponent": opp, "position": "F", "home": 1, "market": market, "value": value}


def _hist(sport="nba", market="reb", team="POR", tonight=True, mates=6, extra=()):
    """Last night's game with the man in it, tonight's with his team mates only."""
    h = H.connect(":memory:")
    H.upsert_games(h, [_game(sport, EVE, team, "LAC")] + ([_game(sport, DAY, team, "UTA")] if tonight else
                                                         [_game(sport, DAY, "BOS", "NYK")]))
    rows = [_line(sport, EVE, "Sat Out", team, "LAC", market, 3.0)]
    rows += [_line(sport, EVE, f"Mate {i}", team, "LAC", market, float(i)) for i in range(1, 7)]
    if tonight:
        rows += [_line(sport, DAY, f"Mate {i}", team, "UTA", market, float(i + 3)) for i in range(1, mates + 1)]
        rows += [_line(sport, DAY, f"Guest {i}", "UTA", team, market, float(i)) for i in range(1, 7)]
    H.upsert_player_logs(h, rows + list(extra))
    return h


def _bet(c, player, line=2.5, sport="nba", market="reb", status="open", actual=None, pnl=None, cat="report",
         side="OVER", team="POR"):
    return c.execute(
        "INSERT INTO bets (game_day, ts, sport, date, player, market, side, line, book, odds, hit_prob, grade, "
        "stake_units, stake_dollars, status, actual, pnl_units, pnl_dollars, category, team) "
        "VALUES (?,?,?,?,?,?,?,?,'FanDuel',-150,.6,'x',.1,1.0,?,?,?,?,?,?)",
        (DAY, DAY + "T18:00:00", sport, DAY, player, market, side, line, status, actual, pnl, pnl, cat, team)).lastrowid


def _row(c, player):
    return c.execute("SELECT * FROM bets WHERE player=? ORDER BY id", (player,)).fetchone()


def test_a_man_who_sat_out_tonight_is_void_and_his_team_mate_is_graded():
    for sport, market in (("nba", "reb"), ("nhl", "sog")):
        c, h = L.connect(":memory:"), _hist(sport, market)
        _bet(c, "Sat Out", sport=sport, market=market)
        _bet(c, "Mate 4", line=6.5, sport=sport, market=market)
        c.commit()
        L.settle_from_history(c, h, sport=sport)
        his, mate = _row(c, "Sat Out"), _row(c, "Mate 4")
        assert his["status"] == "void" and his["actual"] is None, (sport, dict(his))
        assert mate["status"] == "won" and mate["actual"] == 7.0, (sport, dict(mate))


def test_a_box_score_filed_a_day_early_is_still_found_when_his_team_was_idle():
    c, h = L.connect(":memory:"), _hist(tonight=False)
    _bet(c, "Sat Out")
    c.commit()
    L.settle_from_history(c, h, sport="nba")
    assert _row(c, "Sat Out")["status"] == "won" and _row(c, "Sat Out")["actual"] == 3.0


def test_the_audit_voids_the_ones_already_graded_that_way_and_says_why():
    c, h = L.connect(":memory:"), _hist()
    _bet(c, "Sat Out", status="won", actual=3.0, pnl=0.0667)
    _bet(c, "Mate 4", line=6.5, status="won", actual=7.0, pnl=0.0667)
    c.commit()
    fixed = L.resettle_mismatches(c, h)
    assert [(f["player"], f["was"], f["now"]) for f in fixed] == [("Sat Out", "won", "void")], fixed
    his = _row(c, "Sat Out")
    assert (his["status"], his["actual"], his["pnl_units"], his["pnl_dollars"]) == ("void", None, 0, 0)
    assert his["why_note"] == L.SAT_OUT_NOTE and "book voids a scratch" in his["why_note"]
    assert _row(c, "Mate 4")["status"] == "won"
    assert L.resettle_mismatches(c, h) == [], "a second pass has nothing to do"
    assert L.reopen_boxless_voids(c, h) == 0 and _row(c, "Sat Out")["status"] == "void", "and nothing reopens it"


def test_only_with_every_part_of_the_proof_on_file():
    def left(**kw):
        hist = kw.pop("hist", None)
        c = L.connect(":memory:")
        h = hist if hist is not None else _hist(**{k: kw.pop(k) for k in ("tonight", "mates", "extra") if k in kw})
        bet = dict(status="won", actual=3.0, pnl=0.0667)
        bet.update(kw)
        _bet(c, "Sat Out", **bet)
        c.commit()
        return L.resettle_mismatches(c, h) == [] and _row(c, "Sat Out")["status"] == "won"
    assert left(actual=4.0), "a number that is not last night's was graded on something else"
    assert left(tonight=False), "his team did not play: nothing says he sat out"
    assert left(mates=4), "four names are not a box score to call a man absent from"
    assert left(extra=[_line("nba", DAY, "Sat Out", "POR", "UTA", "min", 12.0)]), "he is in tonight's box: he played"
    assert left(cat="predmarket"), "an exchange ticket is graded elsewhere"
    assert left(hist=_hist("mlb", "hits"), sport="mlb", market="hits"), "baseball's past is left as it was graded"


def test_a_bet_graded_on_the_other_man_of_his_name_is_void_too():
    # The center sat out on 21 November and 19 December, and four of his bets "won" on the defenseman's line.
    plain, own = "Elias Pettersson", "Elias Pettersson (D)"

    def audit(his=None, actual=1.0, mates=6, sport="nhl"):
        men = [_line(sport, DAY, own, "VAN", "UTA", "sog", 1.0)]
        men += [_line(sport, DAY, plain, "VAN", "UTA", "sog", his)] if his is not None else []
        c, h = L.connect(":memory:"), _hist(sport, "sog", team="VAN", mates=mates, extra=men)
        _bet(c, plain, line=1.5, sport=sport, market="sog", side="UNDER", team="VAN", status="won", actual=actual,
             pnl=0.0952)
        c.commit()
        L.resettle_mismatches(c, h)
        return _row(c, plain)
    row = audit()
    assert (row["status"], row["actual"], row["pnl_units"], row["why_note"]) == ("void", None, 0, L.SAT_OUT_NOTE)
    assert audit(his=3.0)["status"] == "lost", "he played: his own line grades it"
    assert audit(actual=0.0)["status"] == "won", "neither man's number: it was graded on something else"
    assert audit(mates=3)["status"] == "won", "four names are not a box score to call a man absent from"
    assert audit(sport="nba")["status"] == "won", "hockey's pair only"


def _ticket(c, legs, source):
    k = c.execute(
        "INSERT INTO parlays (ts, sport, date, legs_key, parlay_type, n_legs, grade, qualified, was_play, "
        "naive_product_dec, assumed_dec, modeled_joint, implied_joint, independent_joint, stake_units, "
        "notional_units, source, status, pnl_units) VALUES (?,'nba',?,?,'x',?,'g',1,0,2.8,2.9,.36,.36,.36,0,1,"
        "?,'lost',-1.0)", (DAY + "T10:00:00", DAY, source, len(legs), source)).lastrowid
    for i, (p, ln, st, act) in enumerate(legs, 1):
        c.execute("INSERT INTO parlay_legs (parlay_id, leg_no, player, team, market, side, line, odds, book, "
                  "p_final, status, actual) VALUES (?,?,?,'POR','reb','OVER',?,-150,'FanDuel',.6,?,?)",
                  (k, i, p, ln, st, act))
    return k


def test_a_parlay_whose_leg_sat_out_is_graded_on_the_legs_that_played():
    c, h = L.connect(":memory:"), _hist()
    P.ensure_schema(c)
    legs = (("Sat Out", 3.5, "lost", 3.0), ("Mate 4", 6.5, "won", 7.0), ("Mate 5", 7.5, "won", 8.0))
    for p, ln, st, act in legs:
        _bet(c, p, status=st, actual=act, pnl=0.0667 if st == "won" else -0.1, line=ln, cat=P.PARLAY_LEG_CATEGORY)
    three, two = _ticket(c, legs, "game_three"), _ticket(c, legs[:2], "game_two")
    c.commit()
    L.resettle_mismatches(c, h)
    got = P.resettle(c)
    assert [f["was"] for f in got["fixed"]] == ["lost", "lost"], got
    t = c.execute("SELECT status, pnl_units, legs_won, legs_lost, legs_void FROM parlays WHERE id=?",
                  (three,)).fetchone()
    assert (t["status"], t["legs_won"], t["legs_lost"], t["legs_void"]) == ("won", 2, 0, 1), dict(t)
    assert t["pnl_units"] > 0, dict(t)
    t = c.execute("SELECT status, pnl_units FROM parlays WHERE id=?", (two,)).fetchone()
    assert (t["status"], t["pnl_units"]) == ("void", 0), "one leg left is no parlay: the stake comes back"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
