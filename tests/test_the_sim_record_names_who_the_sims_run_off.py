"""The Sim Games record names the men the sims run off their own nights, and the live check says so (14 December 2026).

The owner: "there's been multiple Lions sim games where it's had Jared Goff at like 6 rush attempts with like 30 rushing
yards. But if you look at any of his games, he's not running like that ... figure out where any other issues like that
could be popping up for all sports". The record graded each man's range against his real line and rolled the lines up
by stat alone, so a passer's carries counted in with every back's. These hold (engine/simrecord):

  * `players_off` names a man whose simulated line ran off his real one in three graded games or more, by his stat's
    floor, a share of his line and further than luck takes a right sim; a man within it, or with two games, is not;
  * `lean_by_role` reads each stat's lean by position, from twenty lines;
  * the summary carries both, and `off_counts` gives the heartbeat numbers only (no names);
  * the sim pass notes them (simgame_build `_off`, the record-only pass too) under STATE_KEYS' "off", and the live
    check warns on them (engine/livecheck._sims) and says nothing without them.

A RIGHT SIM IS NOT NAMED (29 December 2026). The first rule set a man's real nights, the ones he played, beside his
average over every simulated game, and asked for twice the spread of as few as three nights. Graded against nights
drawn from the very same sims it still named one man and stat in ten, so the health page read luck as the sims' misses.
These hold too:

  * a small league graded against its own nights has nobody named or nearly (the old rule: about one in ten), and one
    whose men really do 1.6 times what the sims say, or 0.6, still has a good share of them named;
  * the engine keeps, for a man who sits some of the sims out, his line over the ones he gets on in, read before the
    learned stretch; the grade carries it and the two readings go by it (`as_played`);
  * a night graded before that is left out where the sims sat him, and so is a passer's the sims did not start;
  * only the games today's engine played are read; the bar rises with how many men and stats are;
  * the ranges the record shows and the sims learn from do not move for any of it;
  * the minutes the sims gave men who then sat are said beside the minutes a right sim gives such men;
  * the health page speaks of players from three of them, since luck alone names about one.

Run directly: `python3 tests/test_the_sim_record_names_who_the_sims_run_off.py`
"""
from __future__ import annotations

import copy
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as LC     # noqa: E402
from engine import simcourt as C       # noqa: E402
from engine import simfit as SF        # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as SR     # noqa: E402


def _line(name, pos, stat, sim, real):
    return {"name": name, "side": 1, "pos": pos, "stat": stat, "p10": max(0.0, sim - 2), "p50": sim,
            "p90": sim + 2, "mean": sim, "actual": float(real)}


def _games(n=4, passer=(6.0, (2, 1, 3, 2)), back=(16.0, (15, 18, 14, 17))):
    out = []
    for i in range(n):
        out.append({"key": f"g{i}", "date": f"2026-12-{i + 1:02d}", "final": {"away": 20, "home": 24},
                    "winner": True, "brier": {"win": 0.2, "cover": None, "over": None},
                    "err": {"margin": 1.0, "total": -2.0, "typical_margin": None, "typical_total": None},
                    "pit": {"margin": None, "total": None}, "sim": {"median": {}},
                    "players": [_line("Pocket Passer", "QB", "rush_att", passer[0], passer[1][i % len(passer[1])]),
                                _line("Lead Back", "RB", "rush_att", back[0], back[1][i % len(back[1])])]})
    return out


def test_a_passer_the_sims_run_off_his_own_carries_is_named_and_a_back_within_his_is_not():
    off = SR.players_off(_games())
    assert [(x["name"], x["stat"]) for x in off] == [("Pocket Passer", "rush_att")], off
    row = off[0]
    assert row["games"] == 4 and row["sim"] == 6.0 and row["real"] == 2.0 and row["lean"] == -4.0, row
    assert row["z"] < -SR.OFF_Z and row["last"] == "2026-12-04"
    assert SR.players_off(_games(n=2)) == [], "two games are not enough to name a man"
    # inside his floor (1.5 carries) he is not named, however steady
    assert SR.players_off(_games(passer=(3.0, (2, 2, 2, 2)))) == []


def test_each_position_reads_its_own_lean_from_twenty_lines():
    games = _games(n=24)
    roles = SR.lean_by_role([p for r in games for p in r["players"]])
    qb, rb = roles["rush_att"]["QB"], roles["rush_att"]["RB"]
    assert qb["n"] == 24 and qb["sim"] == 6.0 and qb["real"] == 2.0 and qb["lean"] == -4.0, qb
    assert rb["n"] == 24 and abs(rb["lean"]) < 1.0, rb
    assert SR.lean_by_role([p for r in _games(n=10) for p in r["players"]]) == {}, "under twenty lines: nothing"


def test_the_summary_carries_both_and_the_heartbeat_gets_numbers_only():
    s = SR.summary(_games(n=24), "nfl")
    assert s["players_off"][0]["name"] == "Pocket Passer" and "rush_att" in s["lean_by_role"]
    counts = SR.off_counts(s)
    assert counts == {"players": 1, "roles": 1, "by_stat": {"rush_att": {"low": 0, "high": 1}},
                      "roles_by": {"rush_att": {"QB": [24, 6.0, 2.0]}}}, counts
    assert "Pocket" not in repr(counts)
    assert SR.off_counts(SR.summary(_games(n=24, passer=(2.0, (2, 2, 2, 2))), "nfl")) == {}


def test_the_pass_notes_them_and_the_live_check_says_so():
    assert "off" in SB.STATE_KEYS
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'off = SR.off_counts(doc["summary"])' in src and 'counts["off"] = off' in src
    assert src.count("**_off(rec)") == 3, "every pass's note carries them"
    assert 'prev.pop("off", None)' in src, "the record-only pass drops counts the record no longer has"
    hb = {"simgame_nba": {"result": "played", "at": "2026-12-14T10:00:00", "off": {"players": 3, "roles": 1}}}
    ctx = {"season": {"nba"}, "slated": {"nba"}}
    got = [p for p in LC._sims(hb, None, ctx) if "run off" in p["what"]]
    assert len(got) == 1 and got[0]["level"] == LC.WARN, got
    assert "3 players' lines run off their own games" in got[0]["what"] and "1 position stat lean" in got[0]["what"]
    hb["simgame_nba"].pop("off")
    assert not [p for p in LC._sims(hb, None, ctx) if "run off" in p["what"]]


# ---- a right sim is not named (29 December 2026) --------------------------------------------------------------------

#: a club's thirteen by role: (slot, position, starter, minutes tonight, usage scale); the last four get on in some of
#: the games only
ROSTER = (("PG", "G", True, 34.0, 1.25), ("SG", "G", True, 33.0, 1.05), ("SF", "F", True, 32.0, 0.95),
          ("PF", "F", True, 30.0, 0.9), ("C", "C", True, 29.0, 0.9), ("G6", "G", False, 23.0, 1.0),
          ("F7", "F", False, 19.0, 0.9), ("C8", "C", False, 16.0, 0.85), ("G9", "G", False, 12.0, 0.85),
          ("F10", "F", False, 8.0, 0.8), ("G11", "G", False, 4.0, 0.8), ("F12", "F", False, 0.0, 0.8),
          ("C13", "C", False, 0.0, 0.8))
TRIALS = 500
_PLAYED: dict = {}


def _club(code):
    players = {}
    for k, (slot, pos, starter, mins, use) in enumerate(ROSTER):
        lg = C.POS_RATE[pos]
        zt = [round(300 * use * m) for m in C.POS_ZONE[pos]]
        players[f"{code} {slot}"] = {
            "pos": pos, "num": k, "min": mins, "starter": starter, "minutes": 600.0, "fga": lg["fga"] * use,
            "fta": lg["fta"] * use, "tov": lg["tov"] * use, "ast": lg["ast"], "oreb": lg["oreb"], "dreb": lg["dreb"],
            "stl": lg["stl"], "blk": lg["blk"], "ftm": 47.0, "ftas": 60.0, "zones": zt,
            "zmade": [round(t * C.LEAGUE_ZFG[z] * C.POS_ZFG[pos][z]) for z, t in enumerate(zt)]}
    return {"players": players, "pace": 99.5, "proj": {}}


def _played():
    """One NBA game as the engine plays it (its payload), and as many games again, from other seeds, as the nights that
    really happened: each man who got on, with his line."""
    if not _PLAYED:
        m = C.Match({"league": "nba", "home": "HOM", "away": "AWY", "date": "2026-12-06", "spread": -4.5,
                     "total": 228.5, "market": {"p_home": 0.64, "p_over": 0.5, "p_cover": None},
                     "teams": {"HOM": _club("HOM"), "AWY": _club("AWY")}})
        base = C.base_seed("HOM", "AWY", "2026-12-06")
        C.calibrate(m, base, rounds=2, trials=150)
        runs = C.simulate(m, TRIALS, base)
        real = C.simulate(m, TRIALS, base, start=5_000_000)
        lines = {k: list(v) for k, v in runs.lines.items()}            # as played, before any stretch
        doc = C.payload(m, runs, base)
        nights = []
        for g in range(TRIALS):
            night = {}
            for p, man in enumerate(m.players):
                if real.lines[(p, C.MIN)][g] > 0:
                    night[SR.name_key(man[0])] = {
                        C.STAT_NAMES[s]: real.lines[(p, s)][g] / (60.0 if s == C.MIN else 1.0) for s in C.TRACK}
            nights.append(night)
        _PLAYED.update(match=m, base=base, lines=lines, doc=doc, nights=nights)
    return _PLAYED


def _league(times=1.0, nights=6, clubs=12, floor=True):
    """Graded games of a made-up league: ``clubs`` copies of that game (the men's names apart), each graded on
    ``nights`` of its own nights with every line ``times`` as large."""
    got = _played()
    sim = dict(got["doc"], league="nba")
    if not floor:
        sim.pop("on_floor", None)
    rnd, games = random.Random(29), []
    for c in range(clubs):
        for g in range(nights):
            night = rnd.choice(got["nights"])
            rows, _ = SR.grade_players(sim, {k: {s: v * times for s, v in ln.items()} for k, ln in night.items()})
            games.append({"date": f"2026-12-{g + 1:02d}", "version": sim["version"], "fit": {},
                          "final": {"away": 1, "home": 2}, "winner": None, "brier": {}, "err": {}, "pit": {}, "sim": {},
                          "players": [dict(r, name=f"{r['name']} {c}") for r in rows]})
    return games


def _named(games):
    """(the men and stats the record names, the men and stats with three graded nights or more)."""
    seen: dict = {}
    for p in (p for r in games for p in r["players"] if p["stat"] in SR.OFF_FLOOR):
        seen[(p["name"], p["stat"])] = seen.get((p["name"], p["stat"]), 0) + 1
    return (SR.summary(games, "nba").get("players_off_n", 0),
            sum(1 for n in seen.values() if n >= SR.OFF_MIN_GAMES))


def test_a_right_sim_names_nearly_nobody_and_a_real_miss_is_still_named():
    for floor in (True, False):          # with his line over the games he gets on in, and graded before that was kept
        named, read = _named(_league(1.0, floor=floor))
        assert read > 600 and named <= 2, f"{named} of {read} named, and the nights are the sims' own"
        for times in (1.6, 0.6):
            named, read = _named(_league(times, floor=floor))
            assert named > 0.1 * read, f"{named} of {read} named, and they really do {times} of what the sims say"


def test_the_engine_keeps_a_man_s_line_over_the_games_he_gets_on_in():
    got = _played()
    m, lines, floor = got["match"], got["lines"], got["doc"]["on_floor"]
    some = 0
    for p, man in enumerate(m.players):
        on = [g for g in range(TRIALS) if lines[(p, C.MIN)][g] > 0]
        kept = floor.get(str(p))
        if not on or len(on) >= C.ON_FLOOR_UNDER * TRIALS:
            assert kept is None, f"{man[0]} gets on in {len(on)} of {TRIALS}"
            continue
        some += 1
        assert abs(kept[0] - len(on) / TRIALS) < 0.001, (man[0], kept[0], len(on))
        assert set(kept[1]) == {"min", "pts", "reb", "ast"}, kept
        for s, name, unit in ((C.MIN, "min", 60.0), (C.PTS, "pts", 1.0), (C.REB, "reb", 1.0), (C.AST, "ast", 1.0)):
            xs = [lines[(p, s)][g] / unit for g in on]
            mean = sum(xs) / len(xs)
            sd = (sum((x - mean) ** 2 for x in xs) / len(xs)) ** 0.5
            assert abs(kept[1][name][0] - mean) < 0.006 and abs(kept[1][name][1] - sd) < 0.006, (man[0], name, kept)
        # over every game his average is lower: the gap the record read as the sims' miss
        every = next(q for q in got["doc"]["players"] if q["i"] == p)["lines"]["min"]["mean"]
        assert every < kept[1]["min"][0] - 0.05, (man[0], every, kept)
    assert some >= 4, "the end of both benches"
    # the learned stretch gives a man who sat a few minutes, so it is read before it
    runs = C.simulate(m, TRIALS, got["base"])
    assert C.payload(m, runs, got["base"], {"min": 0.85, "pts": 1.1})["on_floor"] == floor


def test_the_grade_sets_a_night_he_played_beside_the_games_he_gets_on_in():
    sim = {"league": "nba", "version": 7, "players": [
        {"i": 4, "name": "Deep Bench", "side": 1, "pos": "G", "lines": {
            "min": {"p10": 0.0, "p50": 0.0, "p90": 9.0, "mean": 3.0},
            "pts": {"p10": 0, "p50": 0, "p90": 4, "mean": 1.2}, "stl": {"p10": 0, "p50": 0, "p90": 1, "mean": 0.1}}},
        {"i": 5, "name": "Every Night", "side": 1, "pos": "G", "lines": {
            "min": {"p10": 28.0, "p50": 33.0, "p90": 38.0, "mean": 33.0}}}],
        "on_floor": {"4": [0.4, {"min": [7.5, 3.0], "pts": [3.0, 2.5]}]}}
    lines = {SR.name_key("Deep Bench"): {"min": 8.0, "pts": 4.0, "stl": 0.0},
             SR.name_key("Every Night"): {"min": 34.0}}
    rows, _ = SR.grade_players(sim, lines)
    by = {(r["name"], r["stat"]): r for r in rows}
    assert by[("Deep Bench", "min")]["on"] == [0.4, 7.5, 3.0] and by[("Deep Bench", "pts")]["on"] == [0.4, 3.0, 2.5]
    assert by[("Deep Bench", "min")]["mean"] == 3.0, "the range as it was shown stays as it was"
    assert "on" not in by[("Deep Bench", "stl")] and "on" not in by[("Every Night", "min")]
    before = copy.deepcopy(rows)
    read = {(p["name"], p["stat"]): p for p in SR.as_played([{"version": 7, "players": rows}])[0]["players"]}
    assert rows == before, "the graded rows are not changed"
    assert (read[("Deep Bench", "min")]["mean"], read[("Deep Bench", "min")]["sd"]) == (7.5, 3.0)
    assert (read[("Deep Bench", "pts")]["mean"], read[("Deep Bench", "pts")]["sd"]) == (3.0, 2.5)
    assert read[("Every Night", "min")] == by[("Every Night", "min")]


def test_the_minutes_given_to_men_who_sat_are_said_beside_a_right_sim_s():
    got = _played()
    sim = dict(got["doc"], league="nba")
    seen = [v for night in got["nights"] for v in SR.unplayed_minutes(sim, night).values()]
    gave, right = (sum(v[k] for v in seen) / len(seen) for k in (1, 2))
    assert right > 3.0 and abs(gave - right) < 0.5, f"{gave:.2f} minutes a side to men who sat, {right:.2f} by the sims"
    # sims that spread half as many again over the same bench: what runs over the right sim's is theirs
    leak = copy.deepcopy(sim)
    for p in leak["players"]:
        if str(p["i"]) in leak["on_floor"]:
            leak["on_floor"][str(p["i"])][0] = min(1.0, 1.5 * leak["on_floor"][str(p["i"])][0])
            p["lines"]["min"]["mean"] *= 1.5
    seen = [v for night in got["nights"] for v in SR.unplayed_minutes(leak, night).values()]
    gave, right = (sum(v[k] for v in seen) / len(seen) for k in (1, 2))
    assert gave > right + 1.0, f"{gave:.2f} against {right:.2f}"


def _row(name, stat, p10, p50, p90, actual, pos="G", side=1, **more):
    return dict({"name": name, "side": side, "pos": pos, "stat": stat, "p10": p10, "p50": p50, "p90": p90,
                 "mean": p50, "actual": actual}, **more)


def test_a_night_the_sims_sat_him_is_left_out_and_a_rotation_man_s_is_kept():
    def left(rows, fit=None):
        read = SR.as_played([{"version": 7, "fit": fit or {}, "players": rows}])
        return sorted({p["name"] for p in read[0]["players"]})
    rows = [_row("Sat Some", "min", 0.0, 9.0, 16.0, 14.0), _row("Sat Some", "pts", 0.0, 3.0, 8.0, 7.0),
            _row("Rotation", "min", 14.0, 19.0, 24.0, 20.0), _row("Rotation", "pts", 2.0, 8.0, 15.0, 9.0)]
    assert left(rows) == ["Rotation"]
    # with a learned stretch of 0.85 a man who sat a tenth of the sims reads 1.35 minutes at his 10th, not 0
    narrow = [dict(rows[0], p10=9.0 - 0.85 * 9.0), rows[1], dict(rows[2], p10=19.0 - 0.85 * 5.0), rows[3]]
    assert left(narrow, {"min": 0.85}) == ["Rotation"]
    # graded with his line over the games he gets on in, he is read
    assert left([dict(rows[0], on=[0.8, 11.0, 3.0]), rows[1], *rows[2:]]) == ["Rotation", "Sat Some"]
    # his namesake on the other side keeps his own night
    both = rows + [_row("Sat Some", "min", 20.0, 26.0, 31.0, 25.0, side=0)]
    assert [(p["name"], p["side"]) for p in SR.as_played([{"players": both}])[0]["players"] if p["stat"] == "min"] \
        == [("Rotation", 1), ("Sat Some", 0)]


def test_a_passer_the_sims_did_not_start_is_left_out_for_that_night():
    second = [_row("Second String", "pass_att", 0.0, 0.0, 8.0, 34.0, pos="QB"),
              _row("Second String", "rush_att", 0.0, 0.0, 2.0, 5.0, pos="QB")]
    first = [_row("First String", "pass_att", 24.0, 32.0, 41.0, 30.0, pos="QB")]
    end = [_row("Wide Man", "pass_att", 0.0, 0.0, 0.0, 1.0, pos="WR"),
           _row("Wide Man", "rec_yds", 20.0, 55.0, 99.0, 61.0, pos="WR")]
    got = SR.as_played([{"players": second + first + end}])[0]["players"]
    assert [p["name"] for p in got] == ["First String", "Wide Man", "Wide Man"], got
    # so a season of backups pressed into starts is not the starters' lean
    season = [{"date": f"2026-11-{k + 1:02d}", "players": second + [dict(first[0], actual=31.0 + k % 3)]}
              for k in range(24)]
    role = SR.lean_by_role([p for r in SR.as_played(season) for p in r["players"]])["pass_att"]["QB"]
    assert role["n"] == 24 and role["sim"] == 32.0 and abs(role["lean"]) < 1.0, role


def test_only_the_games_today_s_engine_played_are_read():
    fixed = [dict(r, version=23) for r in _games(n=24, passer=(2.0, (2, 1, 3, 2)))]
    old = [dict(r, version=22) for r in _games(n=24)]
    assert SR.off_counts(SR.summary(old + fixed, "cfb", 22))["players"] == 1
    assert SR.off_counts(SR.summary(old + fixed, "cfb", 23)) == {}, "a fault fixed a version ago is not read for weeks"
    assert SR.summary(old + fixed, "cfb", 23)["games"] == 48, "the rest of the record still counts every game"
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert "SR.record_doc(full_dir, league, version=engine_version(league))" in src


def test_the_bar_rises_with_how_many_men_and_stats_are_read():
    # four nights at 3.2 times his spread off: named alone, and one of the few such in a league of 1,300 that luck gives
    def night(name, off, k):
        return _row(name, "pts", 10.0 - 1.2816 * 4.0, 10.0, 10.0 + 1.2816 * 4.0, 10.0 + off + (1, -1, 1, -1)[k])
    alone = [{"date": f"2026-12-0{k + 1}", "players": [night("Off By Some", 6.4, k)]} for k in range(4)]
    got = SR.players_off(alone)
    assert [x["name"] for x in got] == ["Off By Some"] and 3.15 < got[0]["z"] < 3.25, got
    many = [dict(r, players=r["players"] + [night(f"Right {i}", 0.0, k) for i in range(1299)])
            for k, r in enumerate(alone)]
    assert SR.players_off(many) == [], "among 1,300 a man that far off is what luck gives"
    assert SR.off_bar(1) == SR.off_bar(300) == SR.OFF_Z == 3.0
    assert 3.3 < SR.off_bar(1300) < 3.4 < SR.off_bar(2300) < 3.6 < SR.off_bar(10000) < 4.0


def test_a_steady_run_of_nights_is_judged_by_the_sims_range_too():
    # three nights within a point of one another, ten over his line; the sims' range says his nights run nine apart
    wide = [{"date": f"2026-12-0{k + 1}", "players": [_row("Three Nights", "pts", 9.0, 20.0, 32.0, v)]}
            for k, v in enumerate((30.0, 30.5, 29.5))]
    assert SR.players_off(wide) == [], "three nights close together are not a spread"
    sure = [{"date": f"2026-12-0{k + 1}", "players": [_row("Three Nights", "pts", 17.0, 20.0, 23.0, v)]}
            for k, v in enumerate((30.0, 30.5, 29.5))]
    assert [x["name"] for x in SR.players_off(sure)] == ["Three Nights"], "a range that narrow makes it a miss"
    # a stat that runs further over its middle than under it: the side his real nights fell on is the one read
    skew = [{"date": f"2026-12-0{k + 1}", "players": [_row("Deep Man", "rec_yds", 10.0, 20.0, 90.0, v)]}
            for k, v in enumerate((85.0, 90.0, 80.0))]
    assert SR.players_off(skew) == [], "65 over his middle, where one night in ten runs 70 over it"


def test_the_ranges_shown_and_learned_do_not_move_for_it():
    games = _league(1.0, nights=4, clubs=3)
    bare = [dict(r, players=[{k: v for k, v in p.items() if k != "on"} for p in r["players"]]) for r in games]
    assert any(p.get("on") for r in games for p in r["players"])
    assert SF.fit_league(games, "nba", games[0]["version"]) == SF.fit_league(bare, "nba", games[0]["version"])
    apart = ("lean_by_role", "players_off", "players_off_n", "players_off_by_stat")
    a, b = SR.summary(games, "nba"), SR.summary(bare, "nba")
    assert {k: v for k, v in a.items() if k not in apart} == {k: v for k, v in b.items() if k not in apart}


def test_the_health_page_speaks_of_players_from_three_of_them():
    def said(off):
        hb = {"simgame_nba": {"result": "played", "at": "2026-12-14T10:00:00", "off": off}}
        return [p["what"] for p in LC._sims(hb, None, {"season": {"nba"}, "slated": {"nba"}})
                if " run off " in p["what"] or " lean" in p["what"]]
    assert said({"players": 2, "by_stat": {"pts": {"low": 2, "high": 0}}}) == [], "luck alone gives about one"
    got = said({"players": 3, "by_stat": {"pts": {"low": 3, "high": 0}}})
    assert len(got) == 1 and "3 players' lines run off their own games" in got[0] and "luck gives about one" in got[0]
    assert "(pts: 3 under, 0 over)" in got[0], got
    lean = said({"players": 1, "roles": 2, "by_stat": {"pts": {"low": 1, "high": 0}}})
    assert len(lean) == 1 and "2 position stats lean" in lean[0] and "player" not in lean[0], lean


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
