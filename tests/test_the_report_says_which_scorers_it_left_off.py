"""The likely scorers a football game's touchdown parlays leave off, each with the check that kept him off (29 December
2026; engine/leftoff.scorers).

The research the owner bet the Giants at Lions game with said it in a line: "Avoid Skattebo TDs, because Jameis Winston
takes the short goal-line carries." Our own touchdown parlays choose by the same kind of checks (gameparlays.research) and
the report never said who failed them. What these hold:

  * a scorer the books rate likelier than a man on the game's touchdown parlays is named with the first check he failed: our
    scan's own "avoid", too few chances in the red zone, too few points (with the one thing against him), a longer shot by
    our own number;
  * one that passes every check, or that we have no read on, is not: we would be making the reason up;
  * two at most, the books' likeliest first, a man once, and our chance stands beside what the price asks;
  * football alone, only where touchdown parlays have posted, and none of it is a pick;
  * the page marks him right or wrong after the game like the rest.

    python3 tests/test_the_report_says_which_scorers_it_left_off.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

os.environ["QB_PARLAY_POST_LATE"] = "off"
from engine import gameparlays as GP                                # noqa: E402
from engine import gamereport as GR                                 # noqa: E402
from engine import leftoff as F                                     # noqa: E402

REPORT = ROOT / "web" / "js" / "report.js"


def _night(odds=None, game=None, sport="nfl", more=()):
    """(board, game, entry): Commanders at Giants with seven priced scorers, its touchdown parlays built by the site's own
    builder: Skattebo, Likely and White ride them. ``odds`` changes a man's price, ``more`` adds (read, scorer) pairs."""
    T = __import__("test_touchdown_pairs_come_from_our_research")
    reads = [T.SKATTEBO, T.LIKELY, T.NABERS,
             T._read("Rachaad White", "WAS", "RB", "neutral", {"carry_share": .45}, .40, 1.2, implied=19.0),
             T._read("Terry McLaurin", "WAS", "WR", "avoid", {"tgt_share": .25}, .38, 1.6, implied=19.0),
             T._read("Wan'Dale Robinson", "NYG", "WR", "breakout", {"tgt_share": .26}, .31, .4)]
    price = dict({"Cam Skattebo": 110, "Isaiah Likely": 190, "Malik Nabers": 160, "Rachaad White": 140, "Terry McLaurin": 105,
                  "Wan'Dale Robinson": 130}, **(odds or {}))
    rows = [T._td(x["player"], x["team"], x["pos"], x["td"]["model_prob"], odds=price[x["player"]]) for x in reads]
    rows.append(T._td("Deebo Samuel", "WAS", "WR", .42, odds=-105))                                # (no read on him at all)
    for read, row in more:
        reads.append(read)
        rows.append(row)
    b = T._board(reads, rows, dict(T._game(), **(game or {})))
    # Another game that night, its likeliest scorer one our scan says to avoid.
    b["games"].append(dict(T._game(), home="DAL", away="PHI"))
    other = dict(T._read("Saquon Barkley", "PHI", "RB", "avoid", {"carry_share": .7}, .55, 3.5), opp="DAL")
    b["scan_reads"]["PHI@DAL"] = {"players": [other]}
    b["td_field"].append(dict(T._td("Saquon Barkley", "PHI", "RB", .55, odds=-150), opponent="DAL", home="DAL", away="PHI"))
    b["game_parlays"] = GP.build(b, sport)
    return b, b["games"][0], GP.for_game(b, "NYG", "WAS")


def _on(x):
    return {l["player"] for t in x["scorers"] for l in t["legs"]}


def test_the_likely_scorers_left_off_are_named_with_the_check_that_kept_them_off():
    b, g, x = _night()
    assert _on(x) == {"Cam Skattebo", "Isaiah Likely", "Rachaad White"}, _on(x)
    got = F.items(b, "nfl", g)
    assert [(v["label"], v["title"], v["price"], v["why"]) for v in got] == [
        ("Left off", "Terry McLaurin to score a touchdown", "FanDuel +105",
         "Our matchup scan says to avoid this one. We say 38 in 100, and the price needs 49."),
        ("Left off", "Wan'Dale Robinson to score a touchdown", "FanDuel +130",
         "About 0.4 chances in the red zone expected. Our touchdown parlays ask for 0.9. We say 31 in 100, and the price needs 43.")], got
    # Samuel is the books' likeliest of all and we have no read on him; Nabers passes every check and lost his place to
    # Likely (two catchers of one club share no pair). Neither has a reason we could give, so neither is named.
    assert not {"Deebo Samuel", "Malik Nabers"} & {v["player"] for v in got} and F.hint(got) == "2 left off"
    for v in got:
        assert GR.plain_all(v["why"]) == v["why"] and v["off"]["market"] == "anytime_td" and not {"bet", "pick"} & set(v), v


def test_only_one_the_books_rate_likelier_than_a_man_we_used():
    # The longest price on its parlays is Likely's +190: a longer one is no surprise, a shorter one is.
    assert [v["player"] for v in F.items(*_args(_night(odds={"Terry McLaurin": 200})))] == ["Wan'Dale Robinson"]
    assert [v["player"] for v in F.items(*_args(_night(odds={"Terry McLaurin": 190, "Wan'Dale Robinson": 220})))] == []


def _args(night):
    return night[0], "nfl", night[1]


def test_each_check_has_its_own_words():
    T = __import__("test_touchdown_pairs_come_from_our_research")
    leg = lambda x, p=.4: {"player": x["player"], "team": x["team"], "opponent": x["opp"], "p": p}                      # noqa: E731
    g = T._game()
    why = lambda x, p=.4, game=g, used=(): F.scorer_reason(leg(x, p), x, game, "nfl", list(used))                       # noqa: E731
    thin = T._read("A Back", "NYG", "RB", "neutral", {"carry_share": .2}, .4, 1.0, implied=17.0)
    # Too few points, with the one thing against him: a side that trails, a defence that is good at his position.
    dog = why(thin, game=T._game(spread=8.5))
    assert dog == ("2 of 13 points on our touchdown checks, and a parlay asks for 4. NYG underdogs by 8.5 \u2014 a trailing team "
                   "runs less."), dog
    tough = dict(T.SCAN, units={"WAS": {"def": {"passing": {"rank": 2}, "rushing": {"rank": 3}}}})
    assert why(thin, game=T._game(scan=tough)).endswith("a parlay asks for 4. WAS\u2019s run defense ranks 3rd of 32."), why(thin, game=T._game(scan=tough))
    # Tenth of 32 is a strong one; eleventh is not, and neither is a middling one (18th), which earns him no points either.
    at = lambda n: why(thin, game=T._game(scan=dict(T.SCAN, units={"WAS": {"def": {"passing": {"rank": 2}, "rushing": {"rank": n}}}})))   # noqa: E731
    assert at(10).endswith("WAS\u2019s run defense ranks 10th of 32.") and "ranks" not in at(11) + at(18), (at(10), at(11), at(18))
    # A soft defence (22nd) is no reason against him, and neither is one we have no rank for.
    assert why(thin) == "3 of 13 points on our touchdown checks, and a parlay asks for 4.", why(thin)
    assert why(thin, game=T._game(scan=dict(T.SCAN, units={}))).endswith("a parlay asks for 4.")
    # A longer shot by our own number; a stronger case on every man used; every check passed; no read at all.
    assert why(T.SKATTEBO, p=.22) == "A longer shot by our own number. Our touchdown parlays start at 25 in 100."
    assert why(T.SKATTEBO, used=[{"research": 9}, {"research": 10}]) == "8 of 13 points on our touchdown checks, and every scorer we used has more."
    assert why(T.SKATTEBO, used=[{"research": 8}, {"research": 10}]) == why(T.SKATTEBO) == "" == F.scorer_reason({}, None, g, "nfl", [])
    # The bars said are the ones that decide.
    from engine.matchpicks import RED_ZONE_CHANCES
    assert f"ask for {min(RED_ZONE_CHANCES):g}." in why(dict(thin, td={"rz_chances": .3, "implied_total": 17.0}))
    near, far = (why(dict(thin, td={"rz_chances": n, "implied_total": 17.0})) for n in (.87, .84))
    assert near.startswith("Just under 0.9 chances") and far.startswith("About 0.8 chances") and min(RED_ZONE_CHANCES) == .9, (near, far)
    assert GP.research(leg(thin), dict(thin, td={"rz_chances": min(RED_ZONE_CHANCES), "implied_total": 17.0}), g, "nfl")["red_zone"]


def test_where_a_stand_in_rides_he_is_measured_against_the_men_who_do_and_not_a_bar_we_did_not_hold():
    T = __import__("test_touchdown_pairs_come_from_our_research")
    leg = lambda x, p=.4: {"player": x["player"], "team": x["team"], "opponent": x["opp"], "p": p}                      # noqa: E731
    why = lambda x, p, used, game=None: F.scorer_reason(leg(x, p), x, game or T._game(), "nfl", used)                   # noqa: E731
    thin = T._read("A Back", "NYG", "RB", "neutral", {"carry_share": .2}, .4, 1.0, implied=17.0)                         # (3 points)
    own, weaker, longer = {"research": 8, "p": .44}, {"research": 3, "p": .40}, {"research": 7, "p": .21}
    # A stand-in with the same three points rides, so "a parlay asks for 4" is not what kept him off, and nothing we could say is.
    assert why(thin, .4, [own, own]).endswith("and a parlay asks for 4.") and why(thin, .4, [own, weaker]) == ""
    # Two points to the stand-in's three is a reason, with the one thing against him.
    assert why(thin, .4, [own, weaker], T._game(spread=8.5)) == ("2 of 13 points on our touchdown checks, and every scorer we used has more. "
                                                                 "NYG underdogs by 8.5 \u2014 a trailing team runs less.")
    # Our chance the same way: the floor where every man on the parlays is over it, the men themselves where one is not.
    assert why(T.SKATTEBO, .19, [own, {"research": 7, "p": .25}]).endswith("Our touchdown parlays start at 25 in 100.")
    assert why(T.SKATTEBO, .19, [own, longer]) == "A longer shot by our own number than every scorer we used."
    assert why(T.SKATTEBO, .21, [own, longer]) == why(T.SKATTEBO, .23, [own, longer]) == ""
    # "We say 25" beside "ours start at 25" would be no reason: the whole numbers a reader sees decide.
    assert why(T.SKATTEBO, .247, []) == "" and why(T.SKATTEBO, .244, []).endswith("start at 25 in 100.")
    assert why(T.SKATTEBO, .09, []).endswith("start at 25 in 100.") and why(T.SKATTEBO, .09, [own, longer]).endswith("than every scorer we used.")
    # On a whole night: White rides as a stand-in with three points, so a back with three gets no line and one with two does.
    back = lambda share: T._read("Jeremy McNichols", "WAS", "RB", "neutral", {"carry_share": share}, .33, 1.0, implied=17.0)   # noqa: E731
    seen = {}
    for share in (.2, .45):
        b, g, x = _night(more=[(back(share), T._td("Jeremy McNichols", "WAS", "RB", .33, odds=100))])
        rides = {l["player"]: l for t in x["scorers"] for l in t["legs"]}
        assert rides["Rachaad White"].get("filler") and rides["Rachaad White"]["research"] < GP.RESEARCH_MIN, rides["Rachaad White"]
        mine = GP.research(leg(back(share), .33), back(share), g, "nfl")["score"]
        line = next((v["why"] for v in F.items(b, "nfl", g) if v["player"] == "Jeremy McNichols"), "")
        seen[share] = (mine, rides["Rachaad White"]["research"], line)
        assert "a parlay asks for" not in line and bool(line) == (mine < rides["Rachaad White"]["research"] and "Jeremy McNichols" not in rides), seen


def test_two_at_most_a_man_once_and_never_one_who_has_a_line_already():
    T = __import__("test_touchdown_pairs_come_from_our_research")
    third = T._read("Luke McCaffrey", "WAS", "WR", "avoid", {"tgt_share": .2}, .36, 1.6, implied=19.0)
    more = [(third, T._td("Luke McCaffrey", "WAS", "WR", .36, odds=120))]
    b, g, x = _night(more=more)
    assert [v["player"] for v in F.items(b, "nfl", g)] == ["Terry McLaurin", "Luke McCaffrey"], "the books' likeliest two"
    told = {F.scorers(b, "nfl", g, x, {"terry mclaurin", "terrymclaurin"})[0]["player"]}
    assert told == {"Luke McCaffrey"}, "a man with a line of his own already is not given a second"
    # One the books like far better than we do is said too: he is under every floor of our own.
    long = T._read("Jeremy McNichols", "WAS", "RB", "good", {"carry_share": .5}, .18, 1.9, implied=24.5)
    got = F.items(*_args(_night(more=[(long, T._td("Jeremy McNichols", "WAS", "RB", .18, odds=100))])))[0]
    assert got["player"] == "Jeremy McNichols" and got["why"] == ("A longer shot by our own number. Our touchdown parlays start at 25 in "
                                                                  "100. We say 18 in 100, and the price needs 50."), got


def test_on_a_whole_report_they_come_last_and_no_man_is_named_twice():
    L = __import__("test_the_report_says_what_it_left_off_and_why")
    T = __import__("test_touchdown_pairs_come_from_our_research")
    # (his club, his place, our scan's read, our chance, his red-zone chances, his price)
    men = {"Jahmyr Gibbs": ("DET", "RB", "breakout", .60, 3.6, -170), "Josh Jacobs": ("GB", "RB", "good", .52, 3.0, -120),
           "Sam LaPorta": ("DET", "TE", "good", .38, 2.0, 150), "Tucker Kraft": ("GB", "TE", "breakout", .36, 1.9, 170),
           "Jared Goff": ("DET", "QB", "avoid", .30, 1.4, 120), "Kalif Raymond": ("DET", "WR", "avoid", .34, 1.4, 140)}

    def change(r):
        other = {"DET": "GB", "GB": "DET"}
        r["scan_reads"] = {"GB@DET": {"players": [dict(T._read(n, t, pos, read, {"carry_share": .6, "tgt_share": .2}, p, rz, implied=25.0), opp=other[t])
                                                  for n, (t, pos, read, p, rz, _) in men.items()]}}
        r["td_field"] = [dict(T._td(n, t, pos, p, odds=o), opponent=other[t], home="DET", away="GB", game_date="2099-10-25",
                              kickoff="2099-10-25T13:00:00-04:00") for n, (t, pos, _, p, _, o) in men.items()]
    rep, x, r, g = L._night(change)
    assert _on(x) == {"Jahmyr Gibbs", "Josh Jacobs", "Sam LaPorta", "Tucker Kraft"}, _on(x)
    got = next(s for s in rep["sections"] if s["key"] == "left")["blocks"][0]["items"]
    # Goff has his line for the completions we stopped betting, so he is not given a second for his touchdown.
    assert [(v["label"], v["player"]) for v in got][-2:] == [("Left off", "Jared Goff"), ("Left off", "Kalif Raymond")], [v["title"] for v in got]
    assert got[-2]["title"] == "Jared Goff over 19.5 completions" and got[-1]["title"] == "Kalif Raymond to score a touchdown", got[-2:]
    assert len({v["player"] for v in got}) == len(got) and "Kalif Raymond to score a touchdown (FanDuel +140) [Left off]" in GR.to_text(rep)
    # Not a pick: the bets the report posts and is graded on, and its parlays, are the same without the part.
    off, y, _, _ = L._night(change, QB_LEFT_OFF="off")
    assert rep["_bets"] == off["_bets"] and json.dumps(x, default=str) == json.dumps(y, default=str)


def test_football_alone_and_only_where_touchdown_parlays_stand():
    b, g, x = _night()
    assert F.scorers(b, "nfl", g, dict(x, scorers=[])) == []
    # Hockey's goal scorers go by their chance alone, so a scan that says to avoid one kept nobody off.
    ice = dict(b, td_field=[dict(r, market="anytime_goal") for r in b["td_field"]])
    assert GP.scorer_legs(ice, "nhl", None, floor=0.0) and F.scorers(ice, "nhl", g, x) == []
    x["post_at"] = "2099-11-13T00:00:00Z"
    assert F.items(b, "nfl", g) == [], "not a word before the parlays post"
    x.pop("post_at")
    x["kept"] = "2099-11-13T01:15:00Z"
    assert F.items(b, "nfl", g) == []
    x.pop("kept")
    # Off with the rest of the part, and the parlays the same either way.
    was = json.dumps(x, default=str)
    assert F.items(b, "nfl", g) and json.dumps(GP.for_game(b, "NYG", "WAS"), default=str) == was
    # A man who has been ruled out is not put forward as one we left off.
    for r in b["td_field"]:
        if r["player"] == "Terry McLaurin":
            r["injury_status"] = "OUT"
    assert [v["player"] for v in F.items(b, "nfl", g)] == ["Wan'Dale Robinson"]


def test_the_page_draws_him_and_marks_him_after_the_game():
    H = __import__("test_how_a_pick_holds_up_in_each_kind_of_game")
    b, g, _ = _night()
    rep = {"title": "T", "sport": "nfl", "sections": [{"key": "left", "title": "What we left off, and why", "blocks": F.blocks(F.items(b, "nfl", g))}]}
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    marks = app[app.index("function pickResult(bet, g, map) {"):app.index("//: The verdict in words:")]
    html, text = H._node(REPORT.read_text(encoding="utf-8") + """
        const resFinal = () => ({ home: 20, away: 13 }), RES_GAME_MARKETS = new Set(), state = { data: {} };
        const resNorm = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]/g, "");
        %s
        const map = { "terrymclaurin|anytime_td": { a: 1 }, "wandalerobinson|anytime_td": { a: 0 } };
        const R = { sport: "nfl", home: "NYG", away: "WAS", final: { home: 20, away: 13 }, ticket: () => null, words: (x) => x.status,
          grade: (x) => pickResult(x, {}, map) };
        process.stdout.write(JSON.stringify([window.QBReport.html(%s, { sport: "nfl", results: R }), window.QBReport.toText(%s, "")]));"""
                         % (marks, json.dumps(rep), json.dumps(rep)))
    assert "1 of these 2 landed." in html and html.count('class="gr-res won"') == 1 == html.count('class="gr-res lost"'), html
    assert "\u2022 Terry McLaurin to score a touchdown (FanDuel +105) [Left off]: Our matchup scan says to avoid this one." in text, text


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"{len(fns)} tests passed.")
