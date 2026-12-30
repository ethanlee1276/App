"""One college game filed under two codes for one side counts once (18 November 2026).

Western Michigan's page said 9-3 and listed its 3 October game at Buffalo
twice: the games table held it as "WMU@BUF" and as "WMU@BUFF", the same
20-17. The two writers spell some schools differently (Air Force "AF" and
"AFA", Albany "ALB" and "UALB"), so the copies never shared a pair and
`standings.once` kept both. And the college standings page counted our own
games all season because ESPN's bare table answered with no teams. What
these hold:

  * two finals with the same team on the same side, a day or less apart
    and the same score, are one game (a football team plays once in two
    days); a different score, a week apart, or the other side is not;
  * the team page's schedule and record count the game once;
  * college football's standings ask for Division I-FBS (group 80) when the
    bare table answers with no teams; every other league asks once.

    python3 tests/test_one_game_under_two_codes_counts_once.py
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import db, standings, teamdex                      # noqa: E402
from engine.sources import leaguestandings                     # noqa: E402


def _row(day, away, home, a, h, gid=None):
    return {"sport": "cfb", "season": 2026, "period": day, "game_id": gid or f"{away}@{home}", "date": None,
            "home": home, "away": away, "home_score": h, "away_score": a}


def test_the_same_side_and_score_on_one_day_is_one_game():
    rows = [_row("2026-10-03", "WMU", "BUF", 20, 17), _row("2026-10-03", "WMU", "BUFF", 20, 17),
            _row("2026-10-10", "KENT", "WMU", 7, 38)]
    kept = standings.once("cfb", rows)
    assert len(kept) == 2 and {r["game_id"] for r in kept} & {"WMU@BUF", "WMU@BUFF"}, kept
    # A day apart (an Eastern and a UTC day) is the same game too.
    assert len(standings.once("cfb", [_row("2026-10-03", "WMU", "BUF", 20, 17),
                                      _row("2026-10-04", "WMU", "BUFF", 20, 17)])) == 1


def test_a_different_score_a_week_apart_or_the_other_side_is_not():
    week = [_row("2026-10-03", "WMU", "BUF", 20, 17), _row("2026-10-10", "WMU", "TOL", 20, 17)]
    assert len(standings.once("cfb", week)) == 2, "a week apart: two games"
    score = [_row("2026-10-03", "WMU", "ODU", 20, 17), _row("2026-10-03", "WMU", "OLDD", 21, 17)]
    assert len(standings.once("cfb", score)) == 2, "the copies disagree: neither is dropped on a guess"
    sides = [_row("2026-10-03", "WMU", "ODU", 20, 17), _row("2026-10-03", "OLDD", "WMU", 17, 20)]
    assert len(standings.once("cfb", sides)) == 2, "the other side is another reading, not this rule's"
    # Two codes known to be one school (cfbteams.OTHER_CODES, 30 December 2026) are no guess: the pair played once.
    known = [dict(r, home=r["home"].replace("ODU", "BUF").replace("OLDD", "BUFF"),
                  away=r["away"].replace("OLDD", "BUFF")) for r in score[:1] + score[1:] + sides[1:]]
    assert len(standings.once("cfb", known)) == 1, known
    nfl = [dict(r, sport="nfl") for r in week[:1] * 2]
    assert len(standings.once("nfl", nfl)) == 2, "only the leagues that file copies"
    unscored = [{"period": "2026-10-03", "home": "ODU", "away": "WMU"}, {"period": "2026-10-03", "home": "OLDD", "away": "WMU"}]
    assert len(standings.once("cfb", unscored)) == 2, "a row with no score is left as it is"


def test_the_team_page_counts_the_game_once():
    conn = db.connect(":memory:")
    db.upsert_games(conn, [_row("2026-10-03", "WMU", "BUF", 20, 17), _row("2026-10-03", "WMU", "BUFF", 20, 17),
                           _row("2026-10-10", "KENT", "WMU", 7, 38), _row("2026-10-24", "WMU", "TOL", 38, 45)])
    conn.commit()
    sched = teamdex.season_schedule(conn, "cfb", "WMU")
    assert len(sched["games"]) == 3, [g["game_id"] for g in sched["games"]]
    season = teamdex.profile(conn, "cfb", "WMU")["seasons"][0]
    assert (season["wins"], season["losses"]) == (2, 1), season


def test_a_school_with_two_codes_has_one_page():
    """30 December 2026, live: Buffalo's page said 3-1 with 23.5 points a game, a second page, BUFF, 7-4, for one season."""
    conn = db.connect(":memory:")
    db.upsert_games(conn, [_row("2026-10-03", "WMU", "BUF", 20, 17), _row("2026-10-03", "WMU", "BUFF", 20, 17),
                           _row("2026-10-10", "BUFF", "TOL", 31, 14), _row("2026-10-17", "MASS", "BUF", 7, 38),
                           _row("2026-10-24", "BGSU", "BUFF", 10, 13), _row("2025-10-24", "TOL", "BUFF", 10, 13) | {"season": 2025}])
    conn.commit()
    for asked in ("BUF", "BUFF"):
        page = teamdex.profile(conn, "cfb", asked)
        now, last = page["seasons"]
        assert (page["team"], now["record"], now["points_for"], last["record"]) == ("BUF", "3-1", 99.0, "1-0"), page
        assert [g["opponent"] for g in teamdex.season_schedule(conn, "cfb", asked)["games"]] == ["WMU", "TOL", "MASS", "BGSU"]
        assert [g["result"] for g in teamdex.results(conn, "cfb", asked, 4)] == ["W", "W", "W", "L"]
        assert teamdex.head_to_head(conn, "cfb", "TOL", asked)["summary"]["record"] == "0-2"
        assert {o["team"]: o["games"] for o in teamdex.opponents(conn, "cfb", asked)} == {"TOL": 2, "WMU": 1, "MASS": 1, "BGSU": 1}
        assert teamdex.resolve(asked, "cfb", teamdex.teams(conn, "cfb")) == ["BUF"]
    assert "BUFF" not in teamdex.teams(conn, "cfb") and teamdex.profile(conn, "cfb", "WMU")["seasons"][0]["record"] == "1-0"
    # Another league's own spellings are not touched: the WNBA's stored codes stay the ones it is read by.
    assert teamdex._codes("nfl", "BUF") == ("BUF",) and teamdex._own("nfl", "BUFF") == "BUFF"


def test_a_college_teams_rank_is_among_teams_that_play_the_season():
    """Live: Buffalo's defense "29th of 242", and Montana St, 21-7 winners of the one game on file, first of them all."""
    conn = db.connect(":memory:")
    four = ("UGA", "TEX", "OSU", "PSU")
    games = [_row(f"2026-10-{3 + 7 * w:02d}", four[(w + 1) % 4], four[w % 4], 20 + w, 30) for w in range(4)]
    games += [_row(f"2026-11-{3 + 7 * w:02d}", four[w % 4], four[(w + 2) % 4], 24, 17 + w) for w in range(4)]
    conn_rows = games + [_row("2026-09-05", "MTST", "PSU", 21, 7)]
    db.upsert_games(conn, conn_rows)
    conn.commit()
    now = {t: teamdex.profile(conn, "cfb", t)["seasons"][0] for t in four + ("MTST",)}
    assert {now[t]["teams_ranked"] for t in now} == {4} and sorted(now[t]["defense_rank"] for t in four) == [1, 2, 3, 4], now
    assert now["MTST"]["defense_rank"] is None and now["MTST"]["record"] == "1-0", "it keeps its own numbers, unranked"


def test_college_football_asks_for_fbs_when_the_bare_table_is_empty():
    asked = []

    def fake(url, name, **kw):
        asked.append((url, name))
        if "group=80" not in url:
            return {"children": []}
        return {"children": [{"abbreviation": "MAC", "standings": {"entries": [
            {"team": {"abbreviation": "WMU"}, "stats": [{"name": "wins", "value": 8}, {"name": "losses", "value": 3}]}]}}]}

    real = leaguestandings.fetch_json
    leaguestandings.fetch_json = fake
    try:
        rows = leaguestandings.fetch("cfb", 2026)
        assert [r["team"] for r in rows] == ["WMU"] and rows[0]["wins"] == 8, rows
        assert asked[0][0].endswith("seasontype=2") and "group=80" in asked[1][0], asked
        assert asked[0][1] != asked[1][1], "each try is cached under its own name"
        asked.clear()
        leaguestandings.fetch("nfl", 2026)
        assert len(asked) == 1 and "group" not in asked[0][0], asked
    finally:
        leaguestandings.fetch_json = real


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
