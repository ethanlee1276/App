"""A college table under one heading is a wall, and it said nothing.

Measured in Chromium at 390x844 on 2026-09-10, walking the site the way
Ethan asked ("look at every single page … think of just your average
user"): the CFB standings page is 14,735px — 17.5 phone screens — and
10,430px of that is ONE card holding 188 teams under a single "League"
heading. That is 71% of the page in one block, 12.4 phone screens.

It is one group because `cfb_conferences()` came back empty, and it came
back empty silently. The function's own docstring records it failing this
way once before — it read a filename no builder has ever written, and
`except: return {}` swallowed that for as long as it lasted. The filename
was fixed. The FIELD names never were: it wants `home_conference` or
`home_conf` on each game in `web/data/cfb.json`, and the board writes
neither (`away, date, home, kickoff, label, live, park_name, spread,
total, weather, weather_checked`). So it returns `{}` on every build, and
every team lands in the `rec.conference or "League"` bucket.

`_live_table`, forty lines below it in the same file, states the rule
this file now keeps: "Failure is a STRING, not a silence."

WHAT THIS PINS is the reporting, not the grouping. The grouping cannot be
fixed here: there is no conference source on this box to fix it against —
`cfb.json`'s `teams` map is empty, the games table has no conference
column, and the league's own feed is refused by this environment's
network policy. Naming the symptom in the build log is what stops it
hiding for a third stretch.

30 December 2026: AND NOW THE GROUPING. The race page's file holds every FBS
school's conference, off the season's own scoreboards, so the table is those
138 schools in their conferences (`standings.fbs_only`); the live page had 240
under one heading that day, 104 of them small schools with a game or two, and
Buffalo twice under two codes. The last two tests here.

Run directly: `python3 tests/test_standings_one_group.py`
"""

import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = io.open(os.path.join(ROOT, "standings_build.py"), encoding="utf-8").read()


def _nocomments(src):
    return re.sub(r"(?m)^\s*#.*$", "", src)


def test_a_one_group_college_table_is_reported():
    """The condition is the symptom a reader meets, not the input that
    caused it."""
    code = _nocomments(SRC)
    assert 'sport == "cfb" and len(b.get("groups") or []) < 2' in code, \
        "nothing notices that college standings came out as one group"


def test_it_warns_on_the_symptom_and_not_the_empty_map():
    """When the league's own feed answers, it carries each team's
    conference itself and the map is only an override — so an empty map
    is harmless there. Warning on the map would print on good builds,
    and a warning that cries wolf is one nobody reads."""
    code = _nocomments(SRC)
    assert 'if sport == "cfb" and not b.get("conf_map")' not in code, \
        "the warning fires on the input again, so a good build warns too"


def test_the_map_size_reaches_the_caller():
    """`conf_seen` is counted where the map is built and carried out on
    the payload, so the log can say how many teams it covered rather than
    only that something was wrong."""
    code = _nocomments(SRC)
    assert "conf_seen = len(confs or {})" in code
    assert 'table["conf_map"] = conf_seen' in code, \
        "the count is taken and then thrown away"


def test_the_message_names_where_to_look():
    """A warning that does not say which file and which field is a
    warning somebody has to re-derive. This one has been re-derived
    twice already."""
    i = SRC.index("college standings are ONE group")
    msg = SRC[i:i + 700]
    assert "cfb.json" in msg, "the message does not name the file it reads"
    assert "home_conference" in msg, "the message does not name the field"
    assert "conference map covered" in msg


def test_the_stamp_is_college_only():
    """Every other sport groups by division from the feed and has never
    had this problem; a `conf_map` on an NBA payload would be a field
    that means nothing."""
    code = _nocomments(SRC)
    i = code.index('table["conf_map"]')
    assert 'if sport == "cfb":' in code[max(0, i - 120):i], \
        "the conference stamp is written for every sport"


def _season():
    """120 FBS schools in ten conferences and two outside any, twelve finals each, with a visitor from below in week one
    for half of them; one school's games are filed under its two codes. ``(games, race file)``."""
    from engine import cfprace
    confs = {c: [f"{c[:2].upper()}{c[-1].upper()}{k}" for k in range(12)] for c in cfprace.P4 + cfprace.G6}
    confs["MAC"][3], confs["Mountain West"][5] = "BUF", "AF"
    everyone = [t for ts in confs.values() for t in ts] + ["ND", "CONN"]
    day = lambda w: f"2026-{9 + (w * 7) // 30:02d}-{1 + (w * 7) % 30:02d}"                             # noqa: E731
    games = []
    for w in range(11):                              # each week the list folded on itself, one place further round
        ring = everyone[:1] + everyone[1 + w:] + everyone[1:1 + w]
        for a, b in zip(ring[:61], reversed(ring[61:])):
            games.append((day(w + 1), a, b, 20 + w, 10))
    for i, t in enumerate(everyone):                 # a small school's one visit: some win it
        games.append((day(0), f"SM{i:03d}" if i else "MTST", t, 30 if i % 40 == 0 else 7, 21))
    race = {"season": 2026, "independents": ["ND", "CONN"], "standings": {
        c: [{"team": {"BUF": "BUFF", "AF": "AFA"}.get(t, t)} for t in ts] for c, ts in confs.items()}}
    return games, race


def _table(games, race, copies=()):
    import json
    import tempfile
    from pathlib import Path
    import standings_build as SB
    from engine import db
    from engine.sources import leaguestandings as LS
    conn = db.connect(":memory:")
    db.upsert_games(conn, [{"sport": "cfb", "season": 2026, "period": d, "date": d, "game_id": f"{d}:{a}@{h}",
                            "home": h, "away": a, "home_score": hs, "away_score": as_} for d, a, h, as_, hs in list(games) + list(copies)])
    out, SB.OUT_DIR = SB.OUT_DIR, Path(tempfile.mkdtemp())
    fetch, LS.fetch = LS.fetch, lambda sport, season: []
    try:
        if race:
            (SB.OUT_DIR / "cfp_race.json").write_text(json.dumps(race), encoding="utf-8")
        # Bowl week: the slate names three schools of the hundred and twenty-two.
        (SB.OUT_DIR / "cfb.json").write_text(json.dumps({"games": [
            {"home": "ACC1", "away": "ND", "home_conference": "ACC", "away_conference": "FBS Independents"},
            {"home": "ACC2", "away": "MTST", "home_conference": "ACC", "away_conference": "Big Sky"}]}), encoding="utf-8")
        confs = SB.cfb_conferences()
        return SB._played_table(conn, "cfb", 2026, "2026-12-30", "2026-08-20", confs)
    finally:
        SB.OUT_DIR, LS.fetch = out, fetch


def test_the_college_table_is_the_fbs_in_its_conferences():
    from engine import standings
    games, race = _season()
    table = _table(games, race)
    groups = {g["label"]: [t["team"] for t in g["teams"]] for g in table["groups"]}
    assert sorted(groups) == ["ACC", "American", "Big 12", "Big Ten", "Conference USA", "Independents", "MAC",
                              "Mountain West", "Pac-12", "SEC", "Sun Belt"], sorted(groups)
    assert sorted(groups["Independents"]) == ["CONN", "ND"] and all(len(ts) == 12 for c, ts in groups.items() if c != "Independents")
    rows = list(standings.team_rows(table))
    assert len(rows) == 122 and {t["games"] for t in rows} == {12}, {t["games"] for t in rows}
    assert all([t["rank"] for t in g["teams"]] == list(range(1, len(g["teams"]) + 1)) for g in table["groups"])
    # Nobody with one game is ranked among them.
    ur = standings.unit_rankings(table)
    assert len(ur["defense"]) == 122 and "MTST" not in {e["team"] for e in ur["defense"]}
    # A race file from before it named its independents: half a season is enough to know one.
    old = _table(games, {k: v for k, v in race.items() if k != "independents"})
    assert sorted(t["team"] for g in old["groups"] if g["label"] == "Independents" for t in g["teams"]) == ["CONN", "ND"]
    # No race file at all: the table as it came, under the heading the build log warns about.
    assert len(list(standings.team_rows(_table(games, None)))) == 244


def test_a_school_filed_under_two_codes_is_one_team():
    """Live: Buffalo 8-3 as BUF and 2-1 as BUFF, for a season of 9-4."""
    from engine import standings
    games, race = _season()
    mine = [g for g in games if "BUF" in g[1:3]]
    # Three of its games are on file under the other code only, two more under both (the copy a day later).
    split = [g if g not in mine[:3] else tuple("BUFF" if x == "BUF" else x for x in g) for g in games]
    later = lambda d: f"{d[:8]}{int(d[8:]) + 1:02d}"                                                   # noqa: E731
    copies = [(later(g[0]), *("BUFF" if x == "BUF" else x for x in g[1:3]), *g[3:]) for g in mine[5:7]]
    one = {t["team"]: t for t in standings.team_rows(_table(games, race))}
    two = {t["team"]: t for t in standings.team_rows(_table(split, race, copies))}
    assert set(one) == set(two) and "BUFF" not in two and two["AF"]["conference"] == "Mountain West"
    keep = ("record", "points_for", "points_against", "conference", "games")
    assert [two["BUF"][k] for k in keep] == [one["BUF"][k] for k in keep] and two["BUF"]["conference"] == "MAC", (two["BUF"], one["BUF"])
    # The race page's own tables carry the site's code, so its rows have a name and a logo.
    from engine.cfbteams import OTHER_CODES, site_code
    assert [site_code(c) for c in ("BUFF", "AFA", "ALB", "UGA")] == ["BUF", "AF", "UALB", "UGA"]
    assert not set(OTHER_CODES) & set(OTHER_CODES.values())


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except AssertionError as e:
                fails += 1
                print(f"FAIL {name}: {e}")
            except Exception as e:
                fails += 1
                print(f"ERROR {name}: {type(e).__name__}: {e}")
    print(f"\n{ran - fails} of {ran} tests passed.")
    sys.exit(1 if fails else 0)
