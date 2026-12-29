"""100% AND 0% ON A PLAYOFF PAGE ARE FACTS, in every league and not only the NFL.

The owner, 28 December 2026: "We're showing teams have a 100% clinch chance when they actually don't, and they're
still waiting on other games or it's not confirmed yet." The NFL page was put right first (engine/clinch). The other
four races printed the same thing the same way: the share of simulated seasons, so a club every run saw make it read
"100%" and one no run saw make it read "0%", with games still to play.

  * the NBA and the NHL (engine/seasonrace): in, out, a division won or gone, from the records alone, over every way
    the games left can go and with every tie read against the club;
  * the NBA Cup, college football and March Madness: a group or a title game decided, a round reached or lost;
  * a chance that is not settled stops just short, whatever the runs say, and the page prints ">99%" or "<1%";
  * the share a price is set beside (the college futures page) is still the run's own.

CONTROL (28 December 2026): run on the engines as they were, eight of these nine fail: "100%" and "0%" for clubs with
the games still to play. The ninth reads the college futures page, which the change must leave alone.

Run directly: `python3 tests/test_a_race_says_certain_only_when_it_is_settled.py`
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import cfprace, clinch, gate, nbacup                  # noqa: E402
from engine import ncaarace as NR, seasonrace as SR               # noqa: E402
from engine.divisions import MAPS                                 # noqa: E402


#: The games in a season (engine/seasonrace.SEASON_GAMES), written out so the control runs on the engine as it was.
GAMES = {"nba": 82, "nhl": 84}


def _table(sport, left, seed, spread=9.0):
    """A league with ``left`` games to play a club, its records spread about .500."""
    rng = random.Random(seed)
    full = GAMES[sport]
    rows = []
    for t in MAPS[sport]:
        n = full - rng.randint(max(0, left - 1), left + 1)
        w = max(0, min(n, int(round(n / 2 + rng.gauss(0, spread)))))
        otl = rng.randint(0, min(12, n - w)) if sport == "nhl" else 0
        rows.append({"team": t, "wins": w, "losses": n - w - otl, "games": n, "points": 2 * w + otl,
                     "record": f"{w}-{n - w}", "pct": w / n})
    return rows


def _field(sport, final, team, ahead):
    """Who gets in off a final table, ``team`` put in front of every club level with it (``ahead``) or behind them:
    the league's own rule, written out here a second time."""
    tie = -1 if ahead else 1
    order = sorted((t for t in final if MAPS[sport][t][0] == MAPS[sport][team][0]),
                   key=lambda t: (-final[t], tie if t == team else 0, t))
    if sport == "nba":
        return order[:6], order[:10]              # straight in; still alive in the play-in
    top = []
    for d in {MAPS[sport][t][1] for t in order}:
        top += [t for t in order if MAPS[sport][t][1] == d][:3]
    inside = top + [t for t in order if t not in top][:2]
    return inside, inside


def test_in_and_out_hold_over_every_way_the_games_left_can_go():
    """Late tables in both leagues, each finished 150 ways: what was called settled never came undone, with the ties
    going against the claim every time. The finishes give each club its own results, so they hold more than the games
    left really can."""
    assert SR.SEASON_GAMES == GAMES
    found = {"in": 0, "out": 0, "division": 0, "top": 0, "no_division": 0}
    for sport in SR.SPORTS:
        for seed in range(12):
            left = (1, 3, 6, 10)[seed % 4]
            rows = _table(sport, left, seed)
            facts, rng = SR.proved(sport, rows, {}), random.Random(seed)
            per, full = (1 if sport == "nba" else 2), GAMES[sport]
            have = {r["team"]: r["wins" if sport == "nba" else "points"] for r in rows}
            more = {r["team"]: per * (full - r["games"]) for r in rows}
            for key in found:
                found[key] += sum(1 for f in facts.values() if f[key])
            for k in range(150):
                # Every third finish is an extreme one: each club wins out or loses out.
                final = {t: have[t] + (rng.choice((0, more[t])) if k % 3 == 0 else rng.randint(0, more[t])) for t in have}
                for t, f in facts.items():
                    if f["in"]:
                        assert t in _field(sport, final, t, False)[0], (sport, seed, t, "called in, and missed")
                    if f["out"]:
                        assert t not in _field(sport, final, t, True)[1], (sport, seed, t, "called out, and made it")
                    mine = [x for x in have if x != t and MAPS[sport][x] == MAPS[sport][t]]
                    if f["division"]:
                        assert all(final[x] < final[t] for x in mine), (sport, seed, t, "a division won, and lost")
                    if f["no_division"]:
                        assert any(final[x] > final[t] for x in mine), (sport, seed, t)
    assert found["in"] > 60 and found["out"] > 40 and found["division"] > 10 and found["top"] > 3, found


def test_nothing_is_settled_early_or_off_a_table_that_is_not_whole():
    for sport in SR.SPORTS:
        # The real tables of 28 December: half a season left, and nobody in or out.
        rows = _table(sport, GAMES[sport] // 2, 3, spread=5.0)
        assert not any(f["in"] or f["out"] or f["top"] for f in SR.proved(sport, rows, {}).values()), sport
        # Opening night: four clubs in the table, the rest yet to play.
        four = [dict(r, wins=1 - i % 2, losses=i % 2, games=1, points=2 - 2 * (i % 2)) for i, r in enumerate(rows[:4])]
        assert not any(v for f in SR.proved(sport, four, {}).values() for v in f.values()), sport
        # The fixture list failed to load: the season is still as long as it is.
        late = _table(sport, 30, 4, spread=4.0)
        assert not any(f["in"] for f in SR.proved(sport, late, {}).values()), sport


def test_a_chance_every_run_saw_stops_short_of_certain_in_the_nba_and_the_nhl():
    for sport in SR.SPORTS:
        rows = _table(sport, 3, 1)
        facts = SR.proved(sport, rows, {}) if hasattr(SR, "proved") else {}
        sim = {"teams": [{"team": r["team"], "conference": MAPS[sport][r["team"]][0], "division": MAPS[sport][r["team"]][1],
                          "p_playoffs": float(i % 2), "p_playin": 0.0, "p_division": float(i % 2), "p_conference": 0.0,
                          "p_title": 0.0} for i, r in enumerate(rows)], "trials": 20000, "games_left": {}}
        table = {"season": 2026, "groups": [{"label": " ".join(k), "conference": k[0], "division": k[1],
                                             "teams": [r for r in rows if MAPS[sport][r["team"]] == k]}
                                            for k in sorted(set(MAPS[sport].values()))]}
        out = SR.build(sport, table, [], sim, "2027-04-08")
        for i, r in enumerate(rows):
            c, f = out["chances"][r["team"]], facts.get(r["team"], {})
            want = 1.0 if f.get("in") else 0.0 if f.get("out") else (clinch.NEAR if i % 2 else clinch.FAINT)
            assert c["playoffs"] == want, (sport, r["team"], c, f)
            assert c["title"] == (0.0 if f.get("out") else clinch.FAINT), (sport, c, f)
            won = 1.0 if f.get("division") else 0.0 if f.get("no_division") else (clinch.NEAR if i % 2 else clinch.FAINT)
            assert c["division"] == won, (sport, r["team"], c, f)
        # What is settled is a fact and free; the chances are not.
        assert out["settled"] and gate.redact(out, SR.FILES[sport])["settled"] == out["settled"]
        for t, v in out["settled"].items():
            assert v and all(facts[t][k] for k in v), (t, v)


def test_the_cup_s_group_is_won_when_nobody_can_draw_level():
    import test_the_nba_cup as C
    out = nbacup.build(C._schedule(played_through="2026-11-15"), C._ratings(), "2026-11-16", 2.4, 8.5, sims=400, seed=7)
    left = {t["team"]: t["left"] for g in out["groups"].values() for t in g}
    wins = {t["team"]: t["w"] for g in out["groups"].values() for t in g}
    assert not out["bracket"]["set"] and any(left.values())
    said = 0
    for g, rows in out["groups"].items():
        names = [r["team"] for r in rows]
        for t in names:
            c = out["chances"][t]
            safe = all(wins[x] + left[x] < wins[t] for x in names if x != t)
            gone = any(wins[x] > wins[t] + left[t] for x in names if x != t)
            assert (c["group"] == 1.0) == safe and (c["group"] == 0.0) == gone, (g, t, c)
            assert 0 < c["semis"] < 1 and 0 < c["cup"] < 1, (t, c, "no knockout game is played")
            said += safe or gone
    assert said, "the fixture has a group settled"


def test_a_cup_round_is_certain_only_once_it_is_won():
    import test_the_nba_cup as C
    # One club far above the league: every run sees it win the Cup, and it has not played a knockout game.
    ratings = dict(C._ratings())
    first = nbacup.build(C._schedule(played_through="2026-11-27"), ratings, "2026-11-28", 2.4, 8.5, sims=50, seed=7)
    east = [s["team"] for s in first["bracket"]["conferences"]["East"]["seeds"]]
    ratings[east[0]] = 90.0
    games = C._schedule(played_through="2026-11-27")
    out = nbacup.build(games, ratings, "2026-11-28", 2.4, 8.5, sims=400, seed=7)
    c = out["chances"][east[0]]
    assert c["advance"] == 1.0 and c["semis"] == c["cup"] == clinch.NEAR, c
    assert out["chances"][east[3]]["semis"] == clinch.FAINT, "its opponent is not out yet"
    assert out["bracket_lines"]["East-qf1"]["p_home"] == clinch.NEAR, "nor is a game won before it is played"
    eight = {t for x in ("winners", "wildcards") for t in out["today"][x].values()}
    assert all(v == 0.0 for t, x in out["chances"].items() if t not in eight for v in x.values()), "the rest are out"
    games.append(C._game(east[0], east[3], "2026-12-04", 120, 90))
    out = nbacup.build(games, ratings, "2026-12-05", 2.4, 8.5, sims=400, seed=7)
    assert out["chances"][east[0]]["semis"] == 1.0 and out["chances"][east[0]]["final"] == clinch.NEAR
    assert out["chances"][east[3]]["semis"] == out["chances"][east[3]]["cup"] == 0.0


def test_a_football_playoff_round_is_certain_only_once_it_is_reached():
    import test_the_cfp_bracket as F
    games, ratings, ranks = F._season()
    twelve = cfprace.select_field(games, ranks, 2026)
    s = {x["seed"]: x["team"] for x in twelve}
    ratings = {t: (400.0 if t == s[1] else r) for t, r in ratings.items()}
    old, cfprace.win_prob = cfprace.win_prob, lambda a, b, *_a, **_k: 1.0 if a > b else 0.0      # the better side always wins
    try:
        out = cfprace.build(games, ratings, F.HFA, F.SD, "2026-12-07", ranks=ranks, sims=50, seed=3, selection=twelve)
        after = cfprace.build(games + [F._post(s[8], s[9], "2026-12-18", 10, 31)], ratings, F.HFA, F.SD, "2026-12-19",
                              ranks=ranks, sims=50, seed=3, selection=twelve)
    finally:
        cfprace.win_prob = old
    c = out["chances"][s[1]]
    assert c["quarterfinals"] == 1.0, "a bye is a quarterfinal"
    assert c["semifinals"] == c["final"] == c["title"] == clinch.NEAR, c
    assert all(0 < x["title"] < 1 for x in out["chances"].values()), "twelve still in it, and none of them out"
    assert all(0 < g["p_home"] < 1 for g in out["bracket_lines"].values()), "nor is a game won before it is played"
    assert after["chances"][s[9]]["quarterfinals"] == 1.0 and after["chances"][s[9]]["semifinals"] == clinch.FAINT
    assert set(after["chances"][s[8]].values()) == {0.0}, "beaten, and out of every round"


def test_a_conference_is_won_when_its_title_game_is_and_the_runs_keep_it():
    """On the night of the title games the ones already played were drawn again: a champion read 60%."""
    import test_the_cfp_bracket as F
    games, ratings, ranks = F._season()
    # The weaker side has won the SEC; the other titles are still to be played.
    games = [dict(g, home_score=20, away_score=27) if g["date"] == "2026-12-05" and g["home"] == "SE0"
             else dict(g, completed=False, state="scheduled", home_score=None, away_score=None)
             if g["date"] == "2026-12-05" else g for g in games]
    ch = cfprace.build(games, ratings, F.HFA, F.SD, "2026-12-05", ranks=ranks, sims=300, seed=5)["chances"]
    assert ch["SE1"]["conf"] == 1.0 and ch["SE1"]["playoff"] == 1.0, "a Power Four champion is in"
    assert ch["SE0"]["conf"] == 0.0 and 0 < ch["SE0"]["playoff"] < 1, "the committee has not met"
    assert 0 < ch["BT0"]["conf"] < 1 and 0 < ch["BT1"]["conf"] < 1
    assert all(0 < c["title"] < 1 and 0 < c["bye"] < 1 for c in ch.values())


def test_a_march_round_is_certain_only_once_it_is_reached():
    import test_the_ncaa_tournament_race as M
    games = M._tournament(done_through="r64")
    day = NR.nights(M.SEASON)["r32"][0]
    out = NR.build(games, M.ratings(games, day), day, sims=60, seed=1)
    b, ch = out["bracket"], out["chances"]
    won = {x["w"] for reg in b["regions"] for x in reg["rounds"][0]}
    lost = {t for reg in b["regions"] for x in reg["rounds"][0] for t in (x["a"], x["b"])} - won
    seen = 0
    for t, c in ch.items():
        if t in won:
            assert c["r64"] == c["r32"] == 1.0 and all(0 < c[r] < 1 for r in ("s16", "e8", "f4", "final", "title")), (t, c)
            seen += 1
        elif t in lost:
            assert c["r64"] == 1.0 and c["r32"] == c["title"] == 0.0, (t, c)
        else:
            assert c["r64"] == 0.0, (t, c, "beaten in the First Four")
    assert seen == 32, "the round of 32"
    # Before the draw: a conference champion is in and holds its place, the rest of its conference cannot take it,
    # and no other school is certain of anything, however often the runs saw it.
    sim = {"teams": ["A", "B", "C"], "sims": 100, "took": {0}, "gone": {1}, "auto": [100, 0, 100], "top4": [100, 0, 0],
           "seed_sum": [100, 1100, 400], "tally": {r: [100, 100, 100] for r in NR.ROUNDS}}
    c = NR.chances(sim)
    assert c["A"]["field"] == 1.0 and c["A"]["auto"] == 1.0 and c["B"]["auto"] == 0.0
    assert c["B"]["field"] == c["C"]["field"] == c["C"]["auto"] == clinch.NEAR and c["A"]["top4"] == clinch.NEAR
    assert c["C"]["top4"] == clinch.FAINT and c["A"]["title"] == clinch.NEAR


def test_a_price_is_still_set_beside_the_run_s_own_share():
    """The college futures page takes our title chance less the book's. A long shot held at one in a thousand on the
    race page is not an edge over a book at one in two thousand."""
    import test_the_ncaa_tournament_race as M
    games = M._tournament(done_through="r64")
    day = NR.nights(M.SEASON)["r32"][0]
    out = NR.build(games, M.ratings(games, day), day, sims=60, seed=1)
    rows = NR.futures_payload(out)["teams"]
    assert abs(sum(r["p_title"] for r in rows) - 1.0) < 0.002, "the shares of one run"
    assert any(r["p_title"] == 0.0 for r in rows), "and a school no run saw win it is at nought"
    json.dumps(rows)


def _late(sport):
    """A race with a week or so to play, clubs already out in both conferences: (payload, the page's function)."""
    if sport == "nfl":
        import test_the_nfl_playoff_race as N
        from engine import nflrace
        rows = []
        for r in N._season():
            if r["week"] == "7":
                strong = N.TEAMS.index(r["home_team"]) > N.TEAMS.index(r["away_team"])
                r = dict(r, home_score="24" if strong else "10", away_score="10" if strong else "24")
            rows.append(r)
        return nflrace.build(rows, {t: 0.0 for t in N.TEAMS}, "2026-10-22", season=2026, sims=200, seed_=2)
    rows = _table(sport, 3, 1)
    sim = {"teams": [{"team": r["team"], "conference": MAPS[sport][r["team"]][0], "division": MAPS[sport][r["team"]][1],
                      "p_playoffs": 0.5, "p_playin": 0.0, "p_division": 0.1, "p_conference": 0.1, "p_title": 0.05}
                     for r in rows], "trials": 2000, "games_left": {}}
    table = {"season": 2026, "groups": [{"label": " ".join(k), "conference": k[0], "division": k[1],
                                         "teams": [r for r in rows if MAPS[sport][r["team"]] == k]}
                                        for k in sorted(set(MAPS[sport].values()))]}
    return SR.build(sport, table, [], sim, "2027-04-08")


def test_a_club_out_for_certain_is_never_named_just_outside():
    """Under the NFL's bracket: "Just outside in the AFC: Browns 8-7, level with the 7 seed; Jets 6-9 ...; Raiders 6-9
    ...; Texans 6-9 ...", the last three already under Out in the box above it. The engines leave such a club off and
    the next one still alive takes its line; the page leaves it off a file built before they did."""
    import re
    import test_the_nba_and_nhl_playoff_races as S
    import test_the_race_pages as T
    for sport, shown in (("nfl", 4), ("nba", SR.HUNT_SHOWN), ("nhl", SR.HUNT_SHOWN)):
        d = _late(sport)
        gone = {t for t, v in d["settled"].items() if v.get("out")}
        assert gone, sport
        for conf, e in d["today"].items():
            inside = {x["team"] for x in (e.get("seeds") or []) + (e.get("wild_cards") or [])
                      + [x for v in (e.get("divisions") or {}).values() for x in v]}
            alive = {r["team"] for r in d["teams"] if r["conference"] == conf} - inside - gone
            named = [x["team"] for x in e["hunt"]]
            assert set(named) <= alive and len(named) == min(shown, len(alive)), (sport, conf, named, sorted(alive))
        # A file from before the change, its lists as they were: one club still alive behind one that is out in the
        # first conference, nobody but clubs that are out in the second.
        first, second = list(d["today"])[:2]
        side = {c: sorted(t for t in gone if any(r["team"] == t and r["conference"] == c for r in d["teams"]))
                for c in (first, second)}
        still = d["today"][first]["hunt"][:1] or d["today"][second]["hunt"][:1]
        line = {"record": "6-9", "back": 2, "points": 60, "in_hand": 0}
        assert side[first] and side[second] and still, (sport, side, still)
        old = dict(d, today=dict(d["today"], **{
            first: dict(d["today"][first], hunt=[dict(line, team=side[first][0])] + still),
            second: dict(d["today"][second], hunt=[dict(line, team=t) for t in side[second][:3]])}))
        for payload in (old, gate.redact(old, f"{sport}_race.json")):
            html = T._render("nflHTML", payload) if sport == "nfl" else S._render("seasonRaceHTML", sport, payload)
            said = re.findall(r"<b>Just outside in the [^<]*</b>[^<]*", html)
            assert len(said) == 1, (sport, said)
            assert first in said[0] and still[0]["team"] in said[0] and side[first][0] not in said[0], (sport, said)
            # The first club named says what it is behind, in full, though the file had another ahead of it.
            if (still[0].get("back") or 0) > 0:
                assert " back of the " in said[0], (sport, said)


def test_the_page_never_rounds_a_chance_up_to_certain():
    """0.995 exactly (1,990 runs of 2,000) rounds to 100, so a club short of certain read "100%", and a seed cell
    at 0.997 read "100". The page's own arithmetic, every tenth of a point from nought to one."""
    import re
    import subprocess
    race = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")
    js = f"""
    const state = {{ sport: "nfl", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s);
    {race}
    const out = [];
    for (let i = 0; i <= 1000; i += 1) out.push([i, rcPct(i / 1000), rcSeedsHTML([i / 1000, 0, 0, 0, 0, 0, 0])]);
    console.log(JSON.stringify(out));
    """
    done = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-2000:]
    for i, said, cells in json.loads(done.stdout):
        assert (said == "100%") == (i == 1000) and (said == "0%") == (i == 0), (i, said)
        cell = re.search(r"<b>(\d+)</b>", cells)
        assert (cell is not None and cell.group(1) == "100") == (i == 1000), (i, cell and cell.group(0))


if __name__ == "__main__":
    fns = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    for name, fn in fns:
        fn()
        print(f"  ok  {name}")
    print(f"\n{len(fns)} tests passed.")
