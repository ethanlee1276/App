"""The NBA's threes matchup reads the three-point tries a defence allows (step AJR, 30 November 2026).

A defence's threes allowed are its opponents' tries and the ones that happened to fall, and the falling is mostly the
shooters' luck, the reason a player's own threes are rebuilt from his attempts (engine/nba/shooting). On four NBA
seasons of box scores, each held out, a defence's tries allowed against the league's beat its makes allowed as the
threes factor in four seasons and tied the fifth. The card shows the tries the model reads and the threes that fell.

    python3 tests/test_a_defences_threes_are_read_from_the_tries.py
"""
import os
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import hoopsdvp as H                                  # noqa: E402

#: Per defence: the threes its opponents tried and made, a game. TRY lets teams shoot and they missed; LUCK let few
#: tries and they fell; the rest are the league.
SHAPE = {"TRY": (45.0, 13.0), "LUCK": (28.0, 15.0), "BOS": (36.0, 13.0), "NYK": (36.0, 13.0),
         "DEN": (36.0, 13.0), "MIA": (36.0, 13.0)}


def _rows(days=12, tries=True):
    teams = list(SHAPE)
    rows = []
    for d in range(days):
        day = f"2026-11-{d + 1:02d}"
        order = teams[d % 6:] + teams[:d % 6]
        for a, b in zip(order[::2], order[1::2]):
            for team, defence in ((a, b), (b, a)):
                att, made = SHAPE[defence]
                rows.append((day, team, defence, "fg3m", made))
                if tries:
                    rows.append((day, team, defence, "fg3a", att))
                rows.append((day, team, defence, "pts", 110.0))
    return rows


def test_the_tries_set_the_threes_factor_and_the_makes_stay_beside_them():
    made = H.ratings(_rows())
    tried = H.ratings(_rows(), threes_from_tries=True)
    assert made["LUCK"]["fg3m"]["factor"] > 1.0 > made["TRY"]["fg3m"]["factor"], "today's read: the makes"
    assert tried["TRY"]["fg3m"]["factor"] > 1.0 > tried["LUCK"]["fg3m"]["factor"], "the tries turn it round"
    t = tried["TRY"]["fg3m"]
    assert t["tries_pg"] == 45.0 and t["tries_rank"] == 1 and t["pg"] == 13.0
    assert tried["LUCK"]["fg3m"]["rank"] == 1, "the makes keep their own rank for the card's second line"
    assert tried["TRY"]["pts"] == made["TRY"]["pts"], "every other market reads as it did"
    assert "fg3a" not in tried["TRY"], "the tries are a column the threes read, not a market of their own"


def test_a_season_without_the_tries_reads_the_makes():
    assert H.ratings(_rows(tries=False), threes_from_tries=True) == H.ratings(_rows(tries=False))
    thin = [r for r in _rows() if not (r[3] == "fg3a" and r[0] >= "2026-11-04")]
    assert "tries_pg" not in H.ratings(thin, threes_from_tries=True)["TRY"]["fg3m"], \
        "under four games in five carrying the tries, the makes stand"


def test_the_projection_and_the_card_say_the_tries():
    tried = H.ratings(_rows(), threes_from_tries=True)
    mult, note = H.projection_mult("nba", tried, "TRY", "fg3m")
    assert mult > 1.0 and "let teams try 45.0 threes a game (1st-most of 6)" in note, note
    card = H.matchup_card("TRY", tried, "fg3m")
    assert card["stat"] == "three-point tries allowed" and card["per_game"] == 45.0 and card["rank"] == 1
    assert card["also"] == {"stat": "threes made allowed", "per_game": 13.0, "rank": tried["TRY"]["fg3m"]["rank"],
                            "of": 6}
    assert "Read into the projection from the tries" in card["note"]
    assert H.matchup_card("TRY", tried, "pts")["stat"] == "points allowed", "points read as before"


def _conn(rows, sport="nba", season=2026):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE player_game_logs (sport TEXT, season INTEGER, period TEXT, game_id TEXT, player TEXT, "
                 "team TEXT, opponent TEXT, position TEXT, home INTEGER, market TEXT, value REAL)")
    for i, (day, team, opp, m, v) in enumerate(rows):
        conn.execute("INSERT INTO player_game_logs VALUES (?, ?, ?, ?, ?, ?, ?, 'S', 1, ?, ?)",
                     (sport, season, day, f"g{i}", f"{team}-p", team, opp, m, v))
    return conn


def test_the_board_reads_the_tries_for_the_nba_alone_and_the_switch_turns_it_off():
    rating, last = H.board_ratings(_conn(_rows()), "nba", "2026-11-20")
    assert last is False and rating["TRY"]["fg3m"]["tries_pg"] == 45.0
    other, _ = H.board_ratings(_conn(_rows(), sport="wnba"), "wnba", "2026-11-20")
    assert "tries_pg" not in (other.get("TRY") or {}).get("fg3m", {}), "the WNBA reads the makes"
    college, _ = H.board_ratings(_conn(_rows(), sport="cbb"), "cbb", "2026-11-20")
    assert college["TRY"]["fg3m"]["tries_pg"] == 45.0, "college reads the tries (step AJT)"
    old = os.environ.get(H.TRIES_ENV)
    try:
        os.environ[H.TRIES_ENV] = "off"
        off, _ = H.board_ratings(_conn(_rows()), "nba", "2026-11-20")
        assert "tries_pg" not in off["TRY"]["fg3m"] and not H.tries_on("nba")
    finally:
        if old is None:
            os.environ.pop(H.TRIES_ENV, None)
        else:
            os.environ[H.TRIES_ENV] = old
    assert H.tries_on("nba") and H.tries_on("cbb") and not H.tries_on("wnba"), "college since step AJT"


def test_the_page_draws_the_second_line():
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    assert "${line(c, c.league)}${c.also ? line(c.also) : \"\"}" in app


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"{len(tests)} tests passed.")
