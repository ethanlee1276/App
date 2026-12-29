"""The full fantasy profile (engine/ffprofile.py) — the dossier's data.

Ethan, 2026-08-18, with a competitor's player-page render: "Follow this
exact render." The render is a layout; this file defends the CLAIMS the
layout makes with our data:

  * A season rank is computed among same-position peers with a real
    sample, or not claimed at all.
  * The weekly series is nflverse's own fp_ppr — never a sum this module
    invented from parts.
  * Defense ranks come from the fantasy points our logs saw them ALLOW
    to the position — rank 1 allows the least, and a defense with two
    games is not ranked.
  * August belongs to two seasons: the stats season is the player's
    last, the schedule rolls forward to the first season with unplayed
    games, and the payload names both.

Everything runs on its own temp DB, per the statlogs convention.

Run directly: `python3 tests/test_ffprofile.py`
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from engine import db as _db
from engine import ffprofile


def _fixture():
    tmp = tempfile.mkdtemp()
    path = os.path.join(tmp, "hist.db")
    conn = _db.connect(path)
    rows = []
    # Five QBs, six weeks each: our man throws the most; QB Two the least.
    for qi in range(1, 6):
        name = "QB Hero" if qi == 1 else f"QB Peer {qi}"
        for wk in range(1, 7):
            # Rotate the schedule so each defense is met by different
            # QBs in different WEEKS — five same-week games collapse to
            # one (opponent, period) group, which is one game, not five.
            opp = f"D{((qi + wk) % 6) + 1}"
            base = [("pass_yds", 300 - qi * 20), ("fp_ppr", 25.0 - qi * 2),
                    ("pass_att", 33), ("carries", 4), ("snap_pct", 0.97)]
            for mk, v in base:
                rows.append(dict(sport="nfl", season=2025, period=f"{wk:03d}",
                                 game_id=f"G{qi}{wk}", player=name,
                                 team=f"T{qi}", opponent=opp,
                                 position="QB", home=1, market=mk,
                                 value=float(v)))
    # A defense with only TWO games against QBs must not be ranked.
    for wk in (1, 2):
        rows.append(dict(sport="nfl", season=2025, period=f"{wk:03d}",
                         game_id=f"THIN{wk}", player="QB Thin", team="T9",
                         opponent="DTHIN", position="QB", home=1,
                         market="fp_ppr", value=10.0))
    _db.upsert_player_logs(conn, rows)
    conn.execute("INSERT INTO player_assets (sport, player, headshot) "
                 "VALUES ('nfl', 'QB Hero', 'https://x.test/hero.png')")
    conn.execute("INSERT INTO games (sport, season, period, game_id, home, "
                 "away, home_score, away_score, spread, total) VALUES "
                 "('nfl', 2025, '001', 'X', 'T1', 'D1', 27, 20, 0, 44)")
    conn.commit()
    conn.close()
    return path


def test_the_profile_reads_identity_from_the_latest_log():
    p = ffprofile.profile("QB Hero", db_path=_fixture())
    assert p["team"] == "T1" and p["position"] == "QB"
    assert p["season"] == 2025 and p["games"] == 6
    # The stored face rides the payload; a player without one gets "",
    # never a missing key — the client feeds it straight to the avatar.
    assert p["headshot"] == "https://x.test/hero.png"
    assert ffprofile.profile("QB Peer 2", db_path=_fixture())["headshot"] == ""


def test_season_tiles_rank_among_position_peers():
    p = ffprofile.profile("QB Hero", db_path=_fixture())
    tiles = {t["market"]: t for t in p["season_stats"]}
    assert tiles["pass_yds"]["rank"] == 1 and tiles["pass_yds"]["of"] == 5
    assert tiles["fp_ppr"]["rank"] == 1
    assert tiles["pass_yds"]["total"] == 280.0 * 6
    assert tiles["pass_yds"]["per_game"] == 280.0


def test_the_weekly_series_is_fp_ppr_itself():
    p = ffprofile.profile("QB Hero", db_path=_fixture())
    assert [w["fp"] for w in p["weekly"]] == [23.0] * 6
    assert [w["week"] for w in p["weekly"]] == list(range(1, 7))


def test_the_gamelog_carries_the_games_own_final():
    p = ffprofile.profile("QB Hero", db_path=_fixture())
    rows = {r["week"]: r for r in p["gamelog"]["rows"]}
    assert rows[1]["result"] == "W 27-20"
    assert "result" not in rows[2], "an unscored week must not invent one"


def test_defense_ranks_need_a_real_sample():
    path = _fixture()
    conn = _db.connect(path)
    ranks, n = ffprofile._defense_ranks(conn, "QB", 2025)
    conn.close()
    assert "DTHIN" not in ranks, "two games is one Thursday, not a rank"
    # Every full-sample defense ranked; rank 1 allows the least.
    assert n == 6
    least = min(ranks.values(), key=lambda d: d["allowed_pg"])
    assert least["rank"] == 1


def test_utilization_speaks_per_game_and_snap_share():
    p = ffprofile.profile("QB Hero", db_path=_fixture())
    u = p["utilization"]
    assert u["snap_pct"] == 97
    assert ("Pass attempts / game", 33.0) in u["rows"]
    assert all(k != "Air yards / game" for k, _ in u["rows"]), \
        "receiving air yards on a passer is a broken stat wearing a zero"


def test_a_page_is_worked_out_once_and_a_made_up_name_is_never_kept():
    path, built = _fixture(), []
    was, keep_n = ffprofile._build, getattr(ffprofile, "KEEP_N", None)
    ffprofile._build = lambda conn, player, today: built.append(player) or was(conn, player, today)
    try:
        first = ffprofile.profile("QB Hero", path)
        assert first["player"] == "QB Hero" and ffprofile.profile("QB Hero", path) == first
        assert built == ["QB Hero"], built
        # Another man is his own page, and nobody we hold nothing for takes room.
        assert ffprofile.profile("QB Peer 2", path)["player"] == "QB Peer 2"
        assert ffprofile.profile("Nobody At All", path) == {}
        assert not [k for k in ffprofile._KEPT if k[1] == "Nobody At All"]
        # Past its time it is worked out again, and only the last few are held.
        key = (path, "QB Hero", None)
        ffprofile._KEPT[key] = (ffprofile._KEPT[key][0] - ffprofile.KEEP_S - 1, first)
        ffprofile.profile("QB Hero", path)
        assert built.count("QB Hero") == 2
        ffprofile.KEEP_N = 1
        ffprofile.profile("QB Peer 3", path)
        assert [k[1] for k in ffprofile._KEPT] == ["QB Peer 3"]
    finally:
        ffprofile._build, ffprofile.KEEP_N = was, keep_n


def test_no_db_degrades_to_empty():
    assert ffprofile.profile("Anyone", db_path="/no/such.db") == {}


def test_the_hero_and_projection_tile_carry_the_render_details():
    """Render 8/9 close pass: the hero's bio strip carries HT/WT/College
    when the roster knows them, and the projection tile carries the
    little trend line — his own last four PPR weeks, not a model."""
    app = open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "web", "js", "app.js"),
        encoding="utf-8").read()
    i = app.index("function ffProfileHTML(")
    body = app[i:app.index("\nfunction ", i + 10)]
    for hook in ('chip("HT", bio && bio.height)',
                 'chip("WT", bio && bio.weight)',
                 'chip("College", bio && bio.college)'):
        assert hook in body, f"hero bio strip lost {hook}"
    assert "ffp-proj-trend" in body
    assert "(p.weekly || []).slice(-4)" in body, \
        "the trend is his own last four weeks, never a modeled curve"
    css = open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "web", "css", "styles.css"),
        encoding="utf-8").read()
    assert ".ffp-proj-trend {" in css


def test_a_positions_ranks_are_counted_once_until_a_box_score_lands():
    """29 December 2026: each player's panel counted the whole position again, and read every season's schedule: 5.3 s
    for one player on the live site, 1.1 s when asked again at once."""
    import pathlib
    from engine.sources import fetch, nflverse
    path = _fixture()
    asked, reads = [], []
    was, was_load, was_dir = _db.connect, nflverse.load_schedules, fetch.CACHE_DIR
    fetch.CACHE_DIR = pathlib.Path(tempfile.mkdtemp())
    (fetch.CACHE_DIR / "games.csv").write_text("season")

    def connect(p):
        conn = was(p)
        conn.set_trace_callback(asked.append)
        return conn

    def games():
        reads.append(1)
        return [{"season": "2025", "week": "7", "home_team": "T1", "away_team": "D2", "home_score": ""},
                {"season": "2025", "week": "6", "home_team": "T1", "away_team": "D3", "home_score": "20"}]

    def page(player):
        # One player's whole page is kept ten minutes on its own (the test above): every opening here comes after that.
        ffprofile._KEPT.clear()
        return ffprofile.profile(player, db_path=path)

    _db.connect, nflverse.load_schedules = connect, games
    try:
        def whole():
            n = sum("HAVING" in q or "SUM(value) AS fp" in q for q in asked)
            asked.clear()
            return n
        first = page("QB Hero")
        n = whole()
        assert n > 2 and len(reads) == 1, (n, reads)
        other = page("QB Peer 5")
        assert whole() == 0, "the same position, counted again"
        assert page("QB Hero") == first and whole() == 0 and len(reads) == 1, reads
        assert first["season_stats"][0]["rank"] == 1 and other["season_stats"][0]["rank"] == 5
        # A box score lands: the last man now leads, and the page says so at its next opening.
        conn = was(path)
        _db.upsert_player_logs(conn, [dict(sport="nfl", season=2025, period="007", game_id="G57", player="QB Peer 5",
                                           team="T5", opponent="D1", position="QB", home=1, market="pass_yds",
                                           value=5000.0)])
        conn.commit()
        conn.close()
        assert page("QB Hero")["season_stats"][0]["rank"] == 2 and whole() == n
        # The schedule moves: read again.
        (fetch.CACHE_DIR / "games.csv").write_text("season,week")
        page("QB Hero")
        assert len(reads) == 2, reads
    finally:
        _db.connect, nflverse.load_schedules, fetch.CACHE_DIR = was, was_load, was_dir


def test_one_positions_ranks_are_never_another_positions():
    """The kept ranks are a position's: a receiver opened after a quarterback is ranked among receivers, and a defence by
    what it allowed to receivers."""
    path = _fixture()
    conn = _db.connect(path)
    rows = [dict(sport="nfl", season=2025, period=f"{wk:03d}", game_id=f"W{n}{wk}", player=f"WR {n}", team=f"T{n}",
                 opponent=f"D{wk}" if n < 6 else f"D{7 - wk}", position="WR", home=1, market=mk, value=float(v))
            for n in range(1, 8) for wk in range(1, 7) for mk, v in (("rec_yds", 90 - n), ("fp_ppr", wk), ("carries", 9 - n))]
    _db.upsert_player_logs(conn, rows)
    conn.commit()
    ffprofile._SHARED.clear()
    alone = ffprofile._shared(conn, "WR", 2025, [("carries", "Carries"), ("rec_yds", "Yards")])
    ffprofile._SHARED.clear()
    ffprofile.profile("QB Hero", db_path=path)
    after = ffprofile._shared(conn, "WR", 2025, [("carries", "Carries"), ("rec_yds", "Yards")])
    conn.close()
    assert after == alone and after[0]["rec_yds"][0] == "WR 1" and "QB Hero" not in after[0]["carries"], after


def test_the_server_serves_it_ungated():
    src = open(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "server.py"), encoding="utf-8").read()
    assert '"/api/players/fantasy"' in src
    i = src.index("def _players_fantasy(")
    body = src[i:src.index("\n    def ", i + 10)]
    assert "ffprofile" in body and "_entitled" not in body


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn(); print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
