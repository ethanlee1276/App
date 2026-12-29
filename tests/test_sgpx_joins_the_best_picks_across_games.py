"""SGPX: our best picks from different games in one ticket (step ACI, 22 November 2026).

Ethan: "we take the top touchdown score for one game and the top touchdown score for the other game, or like the
best picks we have ... Like we could have done Derrick Henry and Jahmyr Gibbs and St. Brown combined for a
parlay today ... We need to do those for player props and for touchdown props." What these hold:

  * the board's games fall into kickoff slots (a Sunday's 1 PM games, its 4:05 and 4:25 ones); a slot of one game
    has no SGPX;
  * a slot's tickets come from the legs its games posted: the player props of their three-leg and two-leg
    parlays, the scorers of their touchdown pairs, each once;
  * a ticket spans two games or more, two legs a game at most; legs from different games multiply, two from one
    game count as that game's own parlays count them, and a pair that conflicts there makes no ticket; the price
    to take it at is the fair price and 5%;
  * the likeliest three of each kind, each leg on two at most, no two sharing more than one leg;
  * a slot posts once every game in it has posted and before the first starts, is kept as posted and never
    changes; a report of a game in it gets an "SGPX parlays" section after its own parlays; Report Picks has the
    tab; the Record journals and counts the tickets.

    python3 tests/test_sgpx_joins_the_best_picks_across_games.py
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

# THREE OF EACH, AS THIS FILE'S RULES WERE WRITTEN: since the owner's yes of 28 December 2026 engine/parlayplan says how
# many a game posts and which stay off (tests/test_fewer_parlays_where_the_record_says_so.py holds that).
import os as _plan_os                                                                       # noqa: E402
for _rule in ("QB_ONE_PAIR", "QB_FEWER_PARLAYS", "QB_NO_DAY_TD", "QB_NO_BOWL_TD", "QB_NO_ARGUED_LEGS",
              "QB_LIKELIEST_LEGS"):
    _plan_os.environ[_rule] = "off"
from engine import gameparlays as GP, sgpx as S                   # noqa: E402

UTC = dt.timezone.utc
#: A Sunday still to come, so no game of it is under way when the paper journal reads its legs.
DAY = "2030-11-24"


def _leg(player, team, home, away, market, p, odds=-150, line=0.5, side="Over", pos="WR"):
    return {"player": player, "team": team, "home": home, "away": away, "market": market, "side": side,
            "line": line, "odds": odds, "book": "DraftKings", "p": p, "position": pos, "game_date": DAY,
            "why": [f"{player}'s case"]}


def _game(away, home, kickoff, props, tds, **kw):
    """A game's posted entry, as engine/gameparlays leaves it: its tickets' legs are what SGPX reads."""
    return dict({"away": away, "home": home, "kickoff": kickoff, "date": DAY,
                 "threes": [{"legs": props[:3]}], "twos": [{"legs": props[3:5]}] if len(props) > 3 else [],
                 "scorers": [{"legs": tds}]}, **kw)


def _slate():
    det = _game("TB", "DET", "13:00",
                [_leg("Amon-Ra St. Brown", "DET", "DET", "TB", "receptions", 0.78),
                 _leg("Jahmyr Gibbs", "DET", "DET", "TB", "rush_yds", 0.72, line=59.5, pos="RB"),
                 _leg("Mike Evans", "TB", "DET", "TB", "rec_yds", 0.61, line=49.5),
                 _leg("Baker Mayfield", "TB", "DET", "TB", "moneyline", 0.66),             # a game line: not a prop
                 _leg("Jahmyr Gibbs", "DET", "DET", "TB", "rush_yds", 0.72, line=59.5, pos="RB")],
                [_leg("Jahmyr Gibbs", "DET", "DET", "TB", "anytime_td", 0.55, 120, side="Yes", pos="RB"),
                 _leg("Amon-Ra St. Brown", "DET", "DET", "TB", "anytime_td", 0.48, 140, side="Yes")])
    det["twos"][0]["legs"][0]["_game_leg"] = True
    bal = _game("CLE", "BAL", "13:00",
                [_leg("Derrick Henry", "BAL", "BAL", "CLE", "rush_yds", 0.74, line=79.5, pos="RB"),
                 _leg("Zay Flowers", "BAL", "BAL", "CLE", "receptions", 0.70)],
                [_leg("Derrick Henry", "BAL", "BAL", "CLE", "anytime_td", 0.60, -110, side="Yes", pos="RB")])
    kc = _game("LV", "KC", "13:00",
               [_leg("Travis Kelce", "KC", "KC", "LV", "receptions", 0.69, pos="TE")],
               [_leg("Isiah Pacheco", "KC", "KC", "LV", "anytime_td", 0.46, 130, side="Yes", pos="RB")])
    late = [_game("NYJ", "LAC", "16:05", [_leg("Ladd McConkey", "LAC", "LAC", "NYJ", "receptions", 0.7)],
                  [_leg("Omarion Hampton", "LAC", "LAC", "NYJ", "anytime_td", 0.5, 110, side="Yes", pos="RB")]),
            _game("PIT", "PHI", "16:25", [_leg("A.J. Brown", "PHI", "PHI", "PIT", "receptions", 0.66)],
                  [_leg("Saquon Barkley", "PHI", "PHI", "PIT", "anytime_td", 0.58, -105, side="Yes", pos="RB")],
                  post_at="2030-11-24T20:10:00Z")]
    snf = _game("MIN", "SF", "20:20", [_leg("Justin Jefferson", "MIN", "SF", "MIN", "receptions", 0.75)],
                [_leg("Christian McCaffrey", "SF", "SF", "MIN", "anytime_td", 0.62, -140, side="Yes", pos="RB")],
                post_at="2030-11-25T00:05:00Z")
    return [det, bal, kc, *late, snf]


def _result(games=None):
    games = _slate() if games is None else games
    return {"date": DAY, "games": [{"away": g["away"], "home": g["home"], "kickoff": g["kickoff"],
                                             "date": g["date"]} for g in games],
            "game_parlays": {"sport": "nfl", "games": games}}


def _stub_pairs():
    """Two legs of one game counted as 0.9 of their product (a link), or a conflict for two DET pass catchers'
    touchdowns, so the arithmetic is the test's own."""
    was = GP.ticket

    def pair(sport, legs, game, memo=None):
        if {l["player"] for l in legs} == {"Amon-Ra St. Brown", "Mike Evans"}:
            return None
        j = 0.9
        for l in legs:
            j *= float(l["p"])
        return {"joint": round(j, 4), "links": [f"{legs[0]['player']} and {legs[1]['player']}: one game"]}
    GP.ticket = pair
    return was


def test_the_games_fall_into_kickoff_slots():
    ss = S.slots(_slate())
    assert [[f"{x['away']}@{x['home']}" for x in s["games"]] for s in ss] == [
        ["TB@DET", "CLE@BAL", "LV@KC"], ["NYJ@LAC", "PIT@PHI"], ["MIN@SF"]]
    assert [s["key"] for s in ss] == ["2030-11-24T18:00Z", "2030-11-24T21:05Z", "2030-11-25T01:20Z"]
    assert ss[0]["label"] == "Sun 1:00 PM ET" and ss[1]["label"] == "Sun 4:05 PM ET"


def test_a_slot_reads_the_legs_its_games_posted():
    det = _slate()[0]
    props = S.legs_of(det, "props")
    assert [(l["player"], l["market"]) for l in props] == [
        ("Amon-Ra St. Brown", "receptions"), ("Jahmyr Gibbs", "rush_yds"), ("Mike Evans", "rec_yds")], \
        "each once; a game line and a touchdown are no player-prop leg"
    assert {l["sgpx_game"] for l in props} == {"TB@DET"}
    assert [l["player"] for l in S.legs_of(det, "tds")] == ["Jahmyr Gibbs", "Amon-Ra St. Brown"]


def test_a_ticket_multiplies_across_games_and_links_within_one():
    was = _stub_pairs()
    try:
        slate = _slate()
        by = {f"{g['away']}@{g['home']}": g for g in slate}
        sb, gibbs = S.legs_of(slate[0], "props")[:2]
        henry = S.legs_of(slate[1], "props")[0]
        kelce = S.legs_of(slate[2], "props")[0]
        t = S.ticket("nfl", [sb, henry, kelce], by)
        assert t["joint"] == round(0.78 * 0.74 * 0.69, 4) == t["independent"], "three games: the product"
        assert t["games"] == ["CLE@BAL", "LV@KC", "TB@DET"]
        assert t["take_dec"] == round(1 / (0.78 * 0.74 * 0.69) * 1.05, 4), "our fair price and 5%"
        dec = 1 + 100 / 150
        assert t["naive_dec"] == round(dec ** 3, 4)
        t2 = S.ticket("nfl", [sb, gibbs, henry], by)
        assert t2["joint"] == round(round(0.9 * 0.78 * 0.72, 4) * 0.74, 4) and t2["links"], "one game's pair, linked"
        assert S.ticket("nfl", [sb, gibbs, S.legs_of(slate[0], "props")[2]], by) is None, "one game only"
        evans = S.legs_of(slate[0], "props")[2]
        assert S.ticket("nfl", [sb, evans, henry], by) is None, "a pair that conflicts in its game"
    finally:
        GP.ticket = was


def test_the_likeliest_three_each_leg_on_two_at_most():
    def t(*ids, p=0.5):
        return {"joint": p, "legs": [{"player": i, "market": "m", "side": "OVER", "line": 1} for i in ids]}
    made = [t("a", "b", "c", p=0.40), t("a", "b", "d", p=0.39), t("a", "c", "d", p=0.38), t("a", "e", "f", p=0.37),
            t("b", "e", "f", p=0.36), t("c", "e", "g", p=0.35)]
    got = [[l["player"] for l in x["legs"]] for x in S.choose(made)]
    # abd and acd share two legs with abc; aef rides "a" a second time; bef shares e and f with aef.
    assert got == [["a", "b", "c"], ["a", "e", "f"], ["c", "e", "g"]], got


def _public(root):
    out = Path(root) / "web" / "data" / "recommendations.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    return out


def test_a_slot_posts_once_all_its_games_have_and_never_changes():
    was = _stub_pairs()
    try:
        root = tempfile.mkdtemp()
        out = _public(root)
        noon = dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC)            # 11:50 AM ET: the 1 PM games posted
        r = _result()
        line = S.attach(r, "nfl", out, now=noon)
        sg = r["sgpx"]
        early = next(e for e in sg["slots"] if e["key"] == "2030-11-24T18:00Z")
        assert early["posted"] and early["posted_at"] == "2030-11-24T16:50:00Z" and len(early["props"]) == 3
        assert all(len(set(x["games"])) >= 2 for k in S.KINDS for x in early[k])
        tds = [[l["player"] for l in x["legs"]] for x in early["tds"]]
        # Henry, Gibbs and Pacheco (60% x 55% x 46%) ahead of Henry and the Lions' pair (60% x 90% of 55% x 48%).
        assert tds[0] == ["Derrick Henry", "Jahmyr Gibbs", "Isiah Pacheco"], tds
        assert "posted now" in line and "SGPX parlays" in line
        late = next(e for e in sg["slots"] if e["key"] == "2030-11-24T21:05Z")
        assert "post_note" in late and "props" not in late, "a game in it still to post"
        assert all(e["key"] != "2030-11-25T01:20Z" for e in sg["slots"]), "one game: no SGPX"
        kept = json.loads((Path(root) / "data" / "built" / "sgpx_nfl.json").read_text(encoding="utf-8"))
        assert sorted(kept["slots"]) == ["2030-11-24T18:00Z", "day:2030-11-24"], "the window's and the day's"
        # The next build: the legs' chances moved, and the posted tickets stand as posted.
        r2 = _result()
        for g in r2["game_parlays"]["games"]:
            for k in ("threes", "twos", "scorers"):
                for x in g.get(k) or []:
                    for l in x["legs"]:
                        l["p"] = 0.5
        S.attach(r2, "nfl", out, now=noon + dt.timedelta(minutes=10))
        again = next(e for e in r2["sgpx"]["slots"] if e["key"] == "2030-11-24T18:00Z")
        assert [x["joint"] for x in again["tds"]] == [x["joint"] for x in early["tds"]], "never changes"
        # A slot that started before it could post never posts.
        r3 = _result()
        S.attach(r3, "nfl", None, now=dt.datetime(2030, 11, 24, 21, 10, tzinfo=UTC))
        assert all(e["key"] != "2030-11-24T18:00Z" for e in r3["sgpx"]["slots"])
        os.environ[S.ENV] = "off"
        try:
            r4 = _result()
            assert S.attach(r4, "nfl", out, now=noon) == "" and "sgpx" not in r4
        finally:
            os.environ.pop(S.ENV, None)
        assert S.attach(_result(), "ufc", out, now=noon) == "", "a league with no game parlays makes none"
    finally:
        GP.ticket = was


def test_a_report_and_report_picks_show_them():
    was = _stub_pairs()
    try:
        from engine import gamereport as R
        r = _result()
        reports = [{"away": "TB", "home": "DET", "date": DAY,
                    "sections": [{"key": "card", "blocks": []}, {"key": "parlays", "blocks": []},
                                 {"key": "news", "blocks": []}]},
                   {"away": "MIN", "home": "SF", "date": DAY, "sections": [{"key": "parlays", "blocks": []}]}]
        R._sgpx(r, reports, "nfl", None, now=dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC))
        keys = [s["key"] for s in reports[0]["sections"]]
        assert keys == ["card", "parlays", "sgpx", "news"], keys
        assert [s["key"] for s in reports[1]["sections"]] == ["parlays", "sgpx"], \
            "a night game alone in its window has the day's tickets"
        sec = reports[0]["sections"][2]
        assert sec["title"] == "SGPX parlays"
        cards = [b for b in sec["blocks"] if b.get("type") == "parlays"]
        assert [b["kind"] for b in cards] == ["sgpx"] * 8, "the day's four kinds, then the window's"
        titles = [b["items"][0]["title"] for b in cards]
        assert titles == ["SGPX day parlay 1", "SGPX day two-leg parlay 1", "SGPX day touchdown parlay 1",
                          "SGPX day two-leg touchdown parlay 1", "SGPX parlay 1", "SGPX two-leg parlay 1",
                          "SGPX touchdown parlay 1", "SGPX two-leg touchdown parlay 1"], titles
        first = cards[4]["items"][0]
        assert all(l["game"] for l in first["legs"])
        assert first["price_line"].startswith(f"{first['joint']:.0%} by our numbers · fair ")
        early = next(e for e in r["sgpx"]["slots"] if e.get("posted") and not e.get("day"))
        assert all(b in sec["blocks"] for b in early["blocks"]), "the Report Picks tab draws what the report draws"
    finally:
        GP.ticket = was
    js = (ROOT / "web" / "js" / "reportpicks.js").read_text(encoding="utf-8")
    assert '["sgpx", "SGPX parlays", "Our strongest picks from different games, combined",' in js
    # …and on Today's picks, beside the game report picks, each row opening the tab (Ethan: "on the same page").
    assert "${rpTopHTML(rpTopTickets(d, byGame, keys))}${rpSgpxTodayHTML(d)}${jump}${groups}" in js
    assert 'class="rpk-top-row" data-rpk-tab="sgpx"' in js
    # the likeliest of each kind a window that can still be bet (24 December 2026: a ticket leaves at its first start)
    assert "const open = (e[k] || []).map((t, i) => ({ e, k, t, n: i + 1 })).filter((r) => rpSgpxOpen(r.t));" in js
    # …the first of them with nobody ruled out since it went up (29 December 2026).
    assert "const best = open.find((r) => !rpSgpxOut(e, r.t));" in js and "if (best) rows.push(best);" in js
    assert 'data-rpk-tab="sgpx">All ${all} SGPX tickets ›</button>' in js
    # …and on Best Parlays, the same switch's ranked page, its own tab (one book whole first, then our chance).
    bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
    assert '["sgpx", "SGPX parlays", "Our strongest picks from different games, combined", sgpx, "SGPX"]]);' in bp
    # (a ticket with a man ruled out goes under those still whole, 29 December 2026)
    assert "return rows.sort((a, b) => a.lost - b.lost || a.going - b.going || a.out - b.out || whole(a) - whole(b)\n" \
           "    || Number(b.t.joint) - Number(a.t.joint));" in bp
    rjs = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
    assert 'const cross = b.kind === "sgpx";' in rjs and "const done = !cross && settled(t);" in rjs, \
        "an SGPX card is never graded by one game's result"
    from engine import gate
    assert "sgpx" in gate.PAID_KEYS


def test_the_heartbeat_counts_them():
    was = _stub_pairs()
    try:
        import json as _json
        import launch as LA
        r = _result()
        S.attach(r, "nfl", None, now=dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC))
        path = Path(tempfile.mkdtemp()) / "recommendations.json"
        path.write_text(_json.dumps(r), encoding="utf-8")
        got = LA._board_counts(str(path)).get("sgpx")
        early = next(e for e in r["sgpx"]["slots"] if e["key"] == "2030-11-24T18:00Z")
        day = next(e for e in r["sgpx"]["slots"] if e.get("day"))
        assert got == {"posted": 1, "waiting": 1, "props": 3, "tds": len(early["tds"]),
                       "props2": len(early["props2"]), "tds2": len(early["tds2"]),
                       "day": {"posted": 1, "waiting": 0, "props": len(day["props"]), "tds": len(day["tds"]),
                               "props2": len(day["props2"]), "tds2": len(day["tds2"])}}, got
    finally:
        GP.ticket = was


def test_the_record_journals_and_counts_them():
    was = _stub_pairs()
    try:
        from engine import ledger, parlayledger as PL
        conn = ledger.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
        ledger.configure_bankroll(conn, starting=1000, unit_pct=1.0)
        r = _result()
        S.attach(r, "nfl", None, now=dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC))
        made = {(k, bool(e.get("day"))): len(e.get(k) or []) for e in r["sgpx"]["slots"] if e.get("posted_at")
                for k in S.KINDS}
        n = PL.log_sgpx(conn, r["sgpx"], "nfl", r["date"], r["games"])
        assert n == sum(made.values()) and made[("props", False)] == 3 and made[("tds", False)] >= 1, (n, made)
        assert PL.log_sgpx(conn, r["sgpx"], "nfl", r["date"], r["games"]) == 0, "journaled once"
        rows = conn.execute("SELECT source, parlay_type, at_start, n_legs, grade FROM parlays").fetchall()
        assert sorted({x[0] for x in rows}) == ["sgpx2_props", "sgpx2_td", "sgpx_day2_props", "sgpx_day2_td",
                                                "sgpx_day_props", "sgpx_day_td", "sgpx_props", "sgpx_td"]
        assert {x[1] for x in rows} == {"sgpx"}
        assert {x[2] for x in rows} == {1} and {x[3] for x in rows} == {2, 3}
        assert {x[3] for x in rows if "2_" in x[0]} == {2}, "the two-leg kinds journal two legs, under their own sources"
        assert all(x[4].startswith("SGPX ") for x in rows)
        rec = PL.game_parlay_record(conn, sources=PL.SGPX_SOURCES)
        assert rec["nfl"]["sgpx_props"]["open"] == 3 and rec["nfl"]["sgpx_td"]["open"] == made[("tds", False)]
        assert rec["nfl"]["sgpx_day_props"]["open"] == made[("props", True)]
        assert {x[4].split(" ")[1] for x in rows if x[0].startswith("sgpx_day")} == {"day"}
        assert "sgpx_props" in PL.NO_ROW_VOID_SOURCES
        src = (ROOT / "engine" / "parlayledger.py").read_text(encoding="utf-8")
        assert "wrote += log_sgpx(conn, sg, sport, board.get(\"date\") or \"\", board.get(\"games\"))" in src
    finally:
        GP.ticket = was


def _with_held(r):
    """The two held games' tickets as each would post them now (gameparlays.HELD_KEY), set aside the way
    hold_until_post sets them."""
    g = {f"{x['away']}@{x['home']}": x for x in _slate()}
    r[GP.HELD_KEY] = {k: {"threes": g[k]["threes"], "scorers": g[k]["scorers"]} for k in ("PIT@PHI", "MIN@SF")}
    return r


def test_the_day_posts_with_its_first_window_across_the_later_ones():
    was = _stub_pairs()
    try:
        noon = dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC)
        out = _public(tempfile.mkdtemp())
        r = _with_held(_result())
        S.attach(r, "nfl", out, now=noon)
        assert GP.HELD_KEY not in r, "the held legs are working state, never the board's"
        day = next(e for e in r["sgpx"]["slots"] if e.get("day"))
        assert day["key"] == "day:2030-11-24" and day["label"] == "Sunday" and day["posted"]
        assert r["sgpx"]["slots"][0] is day or r["sgpx"]["slots"][0]["key"] == day["key"], "the day's first"
        windows = {g: i for i, gs in enumerate([["TB@DET", "CLE@BAL", "LV@KC"], ["NYJ@LAC", "PIT@PHI"], ["MIN@SF"]])
                   for g in gs}
        for k in S.KINDS:
            assert day[k], k
            for t in day[k]:
                assert len({windows[l["sgpx_game"]] for l in t["legs"]}) >= 2, "two windows or more"
        early = [l for k in S.KINDS for t in day[k] for l in t["legs"] if l.get("sgpx_early")]
        assert early and {l["sgpx_game"] for l in early} <= {"PIT@PHI", "MIN@SF"}, "a held game's legs, marked"
        late = [t for k in S.KINDS for t in day[k] if any(l.get("sgpx_early") for l in t["legs"])]
        assert all(t["caveats"][0].startswith("Picked before the inactives of ") for t in late)
        assert all("@" not in t["caveats"][0] for t in late), "the games named as each leg names its game"
        assert not any(l.get("sgpx_early") for k in S.KINDS for t in day[k] for l in t["legs"]
                       if l["sgpx_game"] == "NYJ@LAC"), "a later game that posted is no early leg"
        # Kept as posted: the next build reads the same day, whatever the legs do.
        r2 = _with_held(_result())
        S.attach(r2, "nfl", out, now=noon + dt.timedelta(minutes=30))
        day2 = next(e for e in r2["sgpx"]["slots"] if e.get("day"))
        assert [t["joint"] for t in day2["props"]] == [t["joint"] for t in day["props"]]
        # Before the first window posted: when it posts. After the first kickoff, unposted: nothing of its games; the
        # day's tickets are the later games' to make now (24 December 2026, sgpx.later_tickets).
        r3 = _result()
        r3["game_parlays"]["games"][0]["post_at"] = "2030-11-24T16:45:00Z"
        S.attach(r3, "nfl", None, now=noon)
        wait = next(e for e in r3["sgpx"]["slots"] if e.get("day"))
        assert "post_note" in wait and "props" not in wait and "Sunday's SGPX day parlays post once" in wait["post_note"]
        r4 = _result()
        S.attach(r4, "nfl", None, now=dt.datetime(2030, 11, 24, 18, 5, tzinfo=UTC))
        first = {"TB@DET", "CLE@BAL", "LV@KC"}
        assert not any(l["sgpx_game"] in first for e in r4["sgpx"]["slots"] if e.get("day")
                       for k in S.KINDS for t in e.get(k) or [] for l in t["legs"])
        os.environ["QB_SGPX_LATER"] = "off"
        try:
            r5 = _result()
            S.attach(r5, "nfl", None, now=dt.datetime(2030, 11, 24, 18, 5, tzinfo=UTC))
            assert not any(e.get("day") for e in r5["sgpx"]["slots"])
        finally:
            os.environ.pop("QB_SGPX_LATER", None)
    finally:
        GP.ticket = was


def test_a_held_game_sets_its_tickets_aside_and_the_snf_report_shows_the_day():
    x = {"away": "MIN", "home": "SF", "kickoff": "20:20", "date": DAY, "threes": [{"legs": [1]}], "scorers": [{"legs": [2]}]}
    stash = {}
    at = GP.hold_until_post(x, "nfl", dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC), stash=stash)
    assert at and x["threes"] == [] and stash == {"MIN@SF": {"threes": [{"legs": [1]}], "scorers": [{"legs": [2]}]}}
    GP.hold_until_post(x, "nfl", dt.datetime(2030, 11, 24, 16, 55, tzinfo=UTC), stash=stash)
    assert stash["MIN@SF"]["threes"] == [{"legs": [1]}], "set aside once, never with the emptied lists"
    src = (ROOT / "engine" / "gameparlays.py").read_text(encoding="utf-8")
    assert src.count("stash=board.setdefault(HELD_KEY, {})") == 2, "both callers set them aside"
    was = _stub_pairs()
    try:
        from engine import gamereport as R
        r = _with_held(_result())
        reports = [{"away": "MIN", "home": "SF", "date": DAY, "sections": [{"key": "parlays", "blocks": []}]},
                   {"away": "TB", "home": "DET", "date": DAY, "sections": [{"key": "parlays", "blocks": []}]}]
        R._sgpx(r, reports, "nfl", None, now=dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC))
        snf = reports[0]["sections"][1]
        assert snf["key"] == "sgpx", "a night game alone in its window still has the day's"
        heads = [b["text"] for b in snf["blocks"] if b.get("type") == "h"]
        assert heads[0].startswith("Sunday's games: "), heads
        titles = [i["title"] for b in snf["blocks"] if b.get("type") == "parlays" for i in b["items"]]
        assert titles[0] == "SGPX day parlay 1" and "SGPX day touchdown parlay 1" in titles
        det = [b["text"] for b in reports[1]["sections"][1]["blocks"] if b.get("type") == "h"]
        assert det[0].startswith("Sunday's games: ") and "Player props from different games" in det, \
            "the day's first, then the window's"
    finally:
        GP.ticket = was


def test_one_book_first_and_its_price_on_the_card():
    def t(ids, p, book):
        return {"joint": p, "legs": [{"player": i, "market": "m", "side": "OVER", "line": 1} for i in ids],
                "one_book": {"words": f"One book has every leg: {book}"} if book else None}
    made = [t("abc", 0.40, None), t("def", 0.30, "DraftKings"), t("ghi", 0.35, None)]
    rank = lambda x: 0 if x.get("one_book") else 2                                  # noqa: E731
    got = [x["legs"][0]["player"] for x in S.choose(made, rank=rank)]
    assert got == ["d", "a", "g"], "one book's whole ticket first, then by our chance"
    c = S.card(dict(made[1], fair_words="+200", take_words="+215", games=["A@B", "C@D"]), 1, "props")
    assert c["one_book"] == "One book has every leg: DraftKings"
    rj = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    assert 'sgpx_day_props: "SGPX day parlays", sgpx_day_td: "SGPX day touchdown parlays",' in rj
    assert 'sgpx_day2_props: "SGPX day two-leg parlays", sgpx_day2_td: "SGPX day two-leg touchdown parlays" };' in rj
    from engine import parlayledger as PL
    for src in PL.SGPX_SOURCES:
        assert f"{src}: " in rj and f'"{src}"' in rj[rj.index("const GP_KINDS = ["):], f"the Record names and orders {src}"


#: A college Saturday still to come (step ACO).
SAT = "2030-11-23"


def _cfb_leg(player, team, home, away, market, p, odds=-150, line=0.5, side="Over", pos="WR"):
    return dict(_leg(player, team, home, away, market, p, odds, line, side, pos), game_date=SAT)


def _cfb_game(away, home, kickoff, props, tds, **kw):
    return dict(_game(away, home, kickoff, props, tds, **kw), date=SAT)


def _cfb_slate():
    """A noon window that has posted (OSU and UGA), a 3:30 one and a night one still to post."""
    osu = _cfb_game("MICH", "OSU", "12:00",
                    [_cfb_leg("Jeremiah Smith", "OSU", "OSU", "MICH", "receptions", 0.77),
                     _cfb_leg("Carnell Tate", "OSU", "OSU", "MICH", "rec_yds", 0.64, line=49.5)],
                    [_cfb_leg("Jeremiah Smith", "OSU", "OSU", "MICH", "anytime_td", 0.52, 110, side="Yes")])
    uga = _cfb_game("GT", "UGA", "12:00",
                    [_cfb_leg("Gunner Stockton", "UGA", "UGA", "GT", "pass_yds", 0.71, line=219.5, pos="QB")],
                    [_cfb_leg("Nate Frazier", "UGA", "UGA", "GT", "anytime_td", 0.57, -105, side="Yes", pos="RB")])
    bama = _cfb_game("AUB", "ALA", "15:30",
                     [_cfb_leg("Ryan Williams", "ALA", "ALA", "AUB", "receptions", 0.74)],
                     [_cfb_leg("Ryan Williams", "ALA", "ALA", "AUB", "anytime_td", 0.5, 120, side="Yes")],
                     post_at="2030-11-23T19:00:00Z")
    lsu = _cfb_game("OKLA", "LSU", "19:30",
                    [_cfb_leg("Aaron Anderson", "LSU", "LSU", "OKLA", "receptions", 0.72)],
                    [_cfb_leg("Caden Durham", "LSU", "LSU", "OKLA", "anytime_td", 0.55, -110, side="Yes", pos="RB")],
                    post_at="2030-11-24T23:00:00Z")
    return [osu, uga, bama, lsu]


def test_a_college_saturday_gets_them_too():
    assert S.SPORTS[:2] == ("nfl", "cfb"), "football's two first (every league's since 8 December 2026)"
    was = _stub_pairs()
    try:
        games = _cfb_slate()
        r = {"date": SAT, "games": [{"away": g["away"], "home": g["home"], "kickoff": g["kickoff"], "date": SAT}
                                    for g in games],
             "game_parlays": {"sport": "cfb", "games": games}}
        held = {f"{x['away']}@{x['home']}": x for x in _cfb_slate()}
        r[GP.HELD_KEY] = {k: {"threes": held[k]["threes"], "scorers": held[k]["scorers"]}
                          for k in ("AUB@ALA", "OKLA@LSU")}
        out = _public(tempfile.mkdtemp())
        noon = dt.datetime(2030, 11, 23, 16, 40, tzinfo=UTC)
        S.attach(r, "cfb", out, now=noon)
        sg = r["sgpx"]
        assert sg["sport"] == "cfb" and sg["early_words"] == "picked before its game posted"
        root = Path(out).parents[2]
        kept = json.loads((root / "data" / "built" / "sgpx_cfb.json").read_text(encoding="utf-8"))
        assert kept and not (root / "data" / "built" / "sgpx_nfl.json").exists(), \
            "college keeps its posted tickets in its own file"
        day = next(e for e in sg["slots"] if e.get("day"))
        assert day["label"] == "Saturday" and day["posted"] and day.get("inactives") is False
        noon_slot = next(e for e in sg["slots"] if not e.get("day") and "MICH@OSU" in e["games"])
        assert noon_slot["posted"] and noon_slot["props"], "the noon window posts across its two games"
        early = [t for k in S.KINDS for t in day[k] if any(l.get("sgpx_early") for l in t["legs"])]
        assert early, "a later game's legs ride the day's tickets"
        for t in early:
            assert t["caveats"][0].startswith("Picked before ") and "inactives" not in t["caveats"][0], t["caveats"]
            assert " posted its own picks: " in t["caveats"][0] or " posted their own picks: " in t["caveats"][0]
            assert all(l["sgpx_early_words"] == "picked before its game posted" for l in t["legs"] if l.get("sgpx_early"))
        sec = S.section([day])
        lead = sec["blocks"][0]["text"]
        assert lead.endswith("so a later game's legs were picked before that game posted its own."), lead
        legs = [l for b in sec["blocks"] if b.get("type") == "parlays" for i in b["items"] for l in i["legs"]]
        assert {l["early"] for l in legs if l.get("early")} == {"picked before its game posted"}
        # A college window still to post says so with no word of inactives.
        r2 = {"date": SAT, "games": r["games"], "game_parlays": {"sport": "cfb", "games": _cfb_slate()}}
        r2["game_parlays"]["games"][0]["post_at"] = "2030-11-23T16:30:00Z"
        S.attach(r2, "cfb", None, now=dt.datetime(2030, 11, 23, 16, 0, tzinfo=UTC))
        wait = next(e for e in r2["sgpx"]["slots"] if not e.get("day") and "MICH@OSU" in e["games"])
        assert "post_note" in wait and "inactives" not in wait["post_note"], wait
        # The NFL's words are the NFL's still.
        assert S.early_words("nfl") == "picked before its inactives"
        js = (ROOT / "web" / "js" / "report.js").read_text(encoding="utf-8")
        assert 'typeof l.early === "string" ? l.early : "picked before its inactives"' in js
        bp = (ROOT / "web" / "js" / "bestparlays.js").read_text(encoding="utf-8")
        assert 'l.sgpx_early_words || "picked before its inactives"' in bp
        # Report Picks offers a signed-out visitor the locked SGPX tab only where SGPX is made.
        rp = (ROOT / "web" / "js" / "reportpicks.js").read_text(encoding="utf-8")
        assert f"const RP_SGPX_SPORTS = {json.dumps(list(S.SPORTS)).replace(', ', ', ')};" in rp
        assert "sgpxLocked || (!locked && sgpxSlots.length) ? sgpx" in rp
    finally:
        GP.ticket = was


def test_a_long_window_counts_its_games():
    e = {"key": "2030-11-23T17:00Z", "label": "Sat 12:00 PM ET", "games": [f"A{i}@B{i}" for i in range(9)],
         "props": [{"joint": 0.3, "legs": [], "games": []}]}
    lead = S.section([e])["blocks"][0]["text"]
    assert "(9 games)" in lead and "A0@B0" not in lead, lead
    e["games"] = e["games"][:3]
    assert "(A0 at B0, A1 at B1, A2 at B2)" in S.section([e])["blocks"][0]["text"], "as each leg names its game"


def test_two_leg_tickets_too():
    """Step AIP (27 November 2026; Ethan: "sgx parlays should also have 2 leg versions as well"): each window and day
    posts two-leg tickets of each kind beside its three-leg ones, two legs from two games, chosen the same way, each
    under its own name and journal source."""
    was = _stub_pairs()
    try:
        r = _result()
        S.attach(r, "nfl", None, now=dt.datetime(2030, 11, 24, 16, 50, tzinfo=UTC))
        early = next(e for e in r["sgpx"]["slots"] if e["key"] == "2030-11-24T18:00Z")
        day = next(e for e in r["sgpx"]["slots"] if e.get("day"))
        for e in (early, day):
            for kind in ("props2", "tds2"):
                tickets = e[kind]
                assert 1 <= len(tickets) <= S.PER_KIND, (kind, len(tickets))
                for t in tickets:
                    assert len(t["legs"]) == 2 and len(set(t["games"])) == 2, "two legs, two games"
                    assert t["joint"] > 0 and t["take_words"], t
        assert all(len(t["legs"]) == 3 for k in ("props", "tds") for t in early[k]), "the three-leg ones as they were"
        # Two-leg day tickets span two kickoff windows, as the three-leg ones do.
        window = {g: i for i, s in enumerate(S.days(S.slots(r["game_parlays"]["games"]))[0]["slots"]) for g in
                  [S._label(x) for x in s["games"]]}
        assert all(len({window[g] for g in t["games"]}) == 2 for t in day["props2"])
        assert [x for x in S.KINDS] == ["props", "props2", "tds", "tds2"]
        assert S.SOURCES["props2"] == "sgpx2_props" and S.DAY_SOURCES["tds2"] == "sgpx_day2_td"
        c = S.card(early["props2"][0], 1, "props2")
        assert c["title"] == "SGPX two-leg parlay 1" and len(c["legs"]) == 2
        assert S.card(day["tds2"][0], 2, "tds2", day=True)["title"] == "SGPX day two-leg touchdown parlay 2"
        heads = [b["text"] for b in S.section([early])["blocks"] if b.get("type") == "h"]
        assert heads == ["Player props from different games", "Two-leg player props from different games",
                         "Touchdown scorers from different games", "Two touchdown scorers from different games"], heads
    finally:
        GP.ticket = was

def _night(sport, legs_by_game, scorer=None):
    """A night of a league's games at 7:00 PM and 7:30 PM ET (one window) and 10:00 PM ET (another), each posted."""
    games = []
    for (away, home, kickoff), legs in legs_by_game.items():
        tds = [dict(l, market=scorer, side="Yes", odds=150) for l in legs[:1]] if scorer else []
        games.append(_game(away, home, kickoff, legs, tds))
    r = _result(games)
    r["game_parlays"]["sport"] = sport
    return r


def test_every_league_with_game_parlays_makes_them_in_its_own_words():
    """Ethan, 8 December: "Also add sgpx parlays too all other sports". Every league whose games post parlays
    (gameparlays.SPORTS) makes them; its scorer tickets are its scorer pairs' (hockey's goal scorers), and a league
    with none (basketball's books post no scorer) makes player-prop tickets only."""
    assert S.SPORTS == GP.SPORTS, "every league that posts game parlays"
    assert S.scorer_word("nhl") == "goal scorer" and S.scorer_word("nfl") == "touchdown"
    assert S.title_of("tds2", sport="nhl") == "SGPX two-leg goal scorer parlay"
    assert S.title_of("tds", True, "nhl") == "SGPX day goal scorer parlay" and S.title_of("props", sport="nba") == \
        "SGPX parlay"
    assert S.head_of("tds", "nhl") == "Goal scorers from different games"
    assert S.head_of("tds2", "nhl") == "Two goal scorers from different games"
    root = tempfile.mkdtemp()
    out = _public(root)
    six = dt.datetime(2030, 11, 24, 23, 0, tzinfo=UTC)               # 6:00 PM ET: the 7 PM games posted
    nba = {("BOS", "NYK", "19:00"): [_leg("Jalen Brunson", "NYK", "NYK", "BOS", "pts", 0.71, line=26.5, pos="G"),
                                     _leg("Jayson Tatum", "BOS", "NYK", "BOS", "reb", 0.66, line=7.5, pos="F")],
           ("MIA", "ORL", "19:30"): [_leg("Paolo Banchero", "ORL", "ORL", "MIA", "pts", 0.69, line=24.5, pos="F"),
                                     _leg("Bam Adebayo", "MIA", "ORL", "MIA", "reb", 0.64, line=9.5, pos="C")],
           ("DEN", "LAL", "22:00"): [_leg("Nikola Jokic", "DEN", "LAL", "DEN", "ast", 0.72, line=9.5, pos="C")]}
    was = _stub_pairs()
    try:
        r = _night("nba", nba)
        line = S.attach(r, "nba", out, now=six)
        win = next(e for e in r["sgpx"]["slots"] if e.get("posted") and not e.get("day"))
        assert win["props"] and win["props2"] and not win.get("tds") and not win.get("tds2"), win
        assert win["sport"] == "nba" and "SGPX parlays" in line
        h = _night("nhl", {("BOS", "NYR", "19:00"): [_leg("Artemi Panarin", "NYR", "NYR", "BOS", "sog", 0.7,
                                                          line=2.5, pos="F")],
                           ("TOR", "MTL", "19:30"): [_leg("Auston Matthews", "TOR", "MTL", "TOR", "sog", 0.72,
                                                          line=3.5, pos="F")],
                           ("EDM", "VAN", "22:00"): [_leg("Connor McDavid", "EDM", "VAN", "EDM", "points", 0.68,
                                                          pos="F")]}, scorer="anytime_goal")
        S.attach(h, "nhl", out, now=six)
        hw = next(e for e in h["sgpx"]["slots"] if e.get("posted") and not e.get("day"))
        assert hw["tds2"] and hw["scorer"] == "goal scorer", hw
        sec = S.section([hw])
        titles = [c["title"] for b in sec["blocks"] if b.get("type") == "parlays" for c in b["items"]]
        heads = [b["text"] for b in sec["blocks"] if b.get("type") == "h"]
        assert "SGPX two-leg goal scorer parlay 1" in titles and "Two goal scorers from different games" in heads, \
            (titles, heads)
        assert not any("touchdown" in t for t in titles + heads), "a hockey card never says touchdown"
    finally:
        GP.ticket = was


def test_a_steals_under_and_a_blocks_under_never_share_one_across_games():
    """The books will not take an under on steals and an under on blocks on one ticket (parlays.books_refuse), from
    one game or two: an SGPX ticket's legs from different games were asked nothing."""
    a = dict(_leg("Jalen Brunson", "NYK", "NYK", "BOS", "stl", 0.7, line=1.5, side="Under", pos="G"),
             sgpx_game="BOS@NYK")
    b = dict(_leg("Bam Adebayo", "MIA", "ORL", "MIA", "blk", 0.7, line=1.5, side="Under", pos="C"),
             sgpx_game="MIA@ORL")
    assert S.ticket("nba", [a, b], {}) is None
    over = dict(b, side="Over")
    assert S.ticket("nba", [a, over], {}) is not None, "an over beside it is a bet the books take"


def test_every_leagues_report_step_attaches_them():
    """Basketball's, hockey's and baseball's reports are built by engine/leaguereport, not engine/gamereport, and
    only the football step attached the SGPX parlays: on 8 December, after SGPX opened to every league, the rebuilt
    NBA and NHL boards carried no "sgpx" at all. Each league's report step attaches them now, once its games' own
    parlays have settled and before the started games' reports are kept, as football's does; and the Live tab names
    a hockey ticket in hockey's words."""
    for rel in ("engine/leaguereport.py", "engine/gamereport.py"):
        src = (ROOT / rel).read_text(encoding="utf-8")
        i = src.index("\ndef attach(")
        end = src.find("\ndef ", i + 10)                    # the league report's attach is its file's last
        body = src[i:end if end != -1 else len(src)]
        call = "_sgpx(result, reports, sport, out)"
        assert call in body, rel
        after = body.index("stamp_track(reports, sport, out)")
        assert body.index("_report_only(result)") < body.index(call) < after, rel
    live = (ROOT / "engine" / "reportlive.py").read_text(encoding="utf-8")
    assert 'SG.card(t, n, kind, bool(e.get("day")), sport=sport)' in live


if __name__ == "__main__":
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:                              # noqa: BLE001
            fails += 1
            import traceback
            traceback.print_exc()
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)

