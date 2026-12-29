"""The NFL playoffs on the race page: the bracket with its results in it (engine/nflrace `playoffs`, web/js/race.js
nflPlayoffHTML).

The owner, 28 December 2026: "Make the playoff charts look better. We can use better graphics on that page". Until 29
December the race stopped with the last regular game, so from the Wild Card weekend to the Super Bowl the page would have
stood at "if the season ended today". Held here on the last playoffs there were, and on January 2022's, a game at a time:

  * every game on the page is one that was played, with its score, at its own ground, and no game is missing once its two
    clubs are certain;
  * the divisional round is reseeded by the league's rule, and a side nobody can be sure of yet says who it can still be;
  * a club's chances keep every result: nothing is left to a club that is out, a round reached is certain, and nothing
    else is;
  * the file takes over from the race when the last regular game is final, is built again when a result comes in, and
    stands once there is a champion;
  * the futures run writes it too, as no NFL board is built while no game is on the schedule, and its page counts the
    playoff games left;
  * the bracket is every reader's; our line on each game and the chances are members'.

Run directly: `python3 tests/test_the_nfl_playoff_bracket.py`
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import dstproj, gate                                  # noqa: E402
from engine import futures as FU                                  # noqa: E402
from engine import nflrace as R                                   # noqa: E402

#: The playoffs as they were played, in order: round, day, home, away, home score, away score, overtime (nflverse).
POST = {
    2021: [("WC", "2022-01-15", "CIN", "LV", 26, 19, 0), ("WC", "2022-01-15", "BUF", "NE", 47, 17, 0),
           ("WC", "2022-01-16", "TB", "PHI", 31, 15, 0), ("WC", "2022-01-16", "DAL", "SF", 17, 23, 0),
           ("WC", "2022-01-16", "KC", "PIT", 42, 21, 0), ("WC", "2022-01-17", "LA", "ARI", 34, 11, 0),
           ("DIV", "2022-01-22", "TEN", "CIN", 16, 19, 0), ("DIV", "2022-01-22", "GB", "SF", 10, 13, 0),
           ("DIV", "2022-01-23", "TB", "LA", 27, 30, 0), ("DIV", "2022-01-23", "KC", "BUF", 42, 36, 1),
           ("CON", "2022-01-30", "KC", "CIN", 24, 27, 1), ("CON", "2022-01-30", "LA", "SF", 20, 17, 0),
           ("SB", "2022-02-13", "CIN", "LA", 20, 23, 0)],
    2025: [("WC", "2026-01-10", "CAR", "LA", 31, 34, 0), ("WC", "2026-01-10", "CHI", "GB", 31, 27, 0),
           ("WC", "2026-01-11", "JAX", "BUF", 24, 27, 0), ("WC", "2026-01-11", "PHI", "SF", 19, 23, 0),
           ("WC", "2026-01-11", "NE", "LAC", 16, 3, 0), ("WC", "2026-01-12", "PIT", "HOU", 6, 30, 0),
           ("DIV", "2026-01-17", "DEN", "BUF", 33, 30, 1), ("DIV", "2026-01-17", "SEA", "SF", 41, 6, 0),
           ("DIV", "2026-01-18", "NE", "HOU", 28, 16, 0), ("DIV", "2026-01-18", "CHI", "LA", 17, 20, 1),
           ("CON", "2026-01-25", "DEN", "NE", 7, 10, 0), ("CON", "2026-01-25", "SEA", "LA", 31, 27, 0),
           ("SB", "2026-02-08", "NE", "SEA", 13, 29, 0)],
}
WEEK = {"WC": 19, "DIV": 20, "CON": 21, "SB": 22}
ORDER = ["WC", "DIV", "CON", "SB"]
NAMES = {"wild_card": "WC", "divisional": "DIV", "championship": "CON", "super_bowl": "SB"}
#: Two ratings a league apart, so a chance is a chance and not a coin's.
NET = {t: (len(R.league()) / 2 - i) * 0.4 for i, (t, _c, _d) in enumerate(R.league())}


def _row(season, kind, week, day, home, away, hs, as_, overtime=0):
    return {"season": str(season), "game_type": kind, "week": str(week), "gameday": day, "home_team": home, "away_team": away,
            "location": "Neutral" if kind == "SB" else "Home", "stadium": "The Dome" if kind == "SB" else "",
            "home_score": "" if hs is None else str(hs), "away_score": "" if as_ is None else str(as_), "overtime": str(overtime)}


def _rows(season, k=0, listed=True):
    """The schedule file when ``k`` playoff games are over: a round is on it once the round before is done, as the
    league announces them (``listed`` False: not even the first yet)."""
    rows = []
    for line in (ROOT / "tests" / "fixtures" / "nfl_results.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith(str(season)):
            _s, week, away, home, a, h = line.split()
            last = {2021: "2022-01-09", 2025: "2026-01-04"}[season]
            rows.append(_row(season, "REG", week, last if week == "18" else f"{season}-12-01", home, away, h, a))
    post, done = POST[season], POST[season][:k]
    over = [r for r in ORDER if all(g in done for g in post if g[0] == r)]
    for g in post:
        if listed and (g[0] == "WC" or ORDER[ORDER.index(g[0]) - 1] in over):
            rows.append(_row(season, g[0], WEEK[g[0]], *g[1:4], *((g[4], g[5], g[6]) if g in done else (None, None))))
    return rows


def _at(season, k=0, listed=True, sims=400):
    return R.playoffs(_rows(season, k, listed), NET, "2026-01-12", season, sims=sims, seed_=3)


def test_two_real_playoffs_a_game_at_a_time():
    early = {2021: 0, 2025: 0}
    for season, post in POST.items():
        real = {(g[0], g[2], g[3]): g for g in post}
        for k in range(len(post) + 1):
            br = _at(season, k, sims=1)["bracket"]
            games = R.bracket_games(br)
            assert len(games) == 13 and [NAMES[g["round"]] for g in games] == ["WC"] * 6 + ["DIV"] * 4 + ["CON"] * 2 + ["SB"]
            assert sum(g["done"] for g in games) == k, (season, k)
            for g in games:
                kind = NAMES[g["round"]]
                if not (g["home"] and g["away"]):
                    assert not g["done"] and g["home_score"] is None and g["winner"] is None
                    assert all(not g[s] or any(x[0] == kind and g[s] in x[2:4] for x in post) for s in ("home", "away")), (season, k, g)
                    continue
                was = real.get((kind, g["home"], g["away"])) or (kind == "SB" and real.get((kind, g["away"], g["home"])))
                assert was, (season, k, "a game that was never played", g)
                assert kind == "SB" or g["hosts"], (season, k, "the better seed is at home", g)
                assert g["done"] == (was in post[:k]), (season, k, g)
                if g["done"]:
                    score = {was[2]: was[4], was[3]: was[5]}
                    assert (g["home_score"], g["away_score"]) == (score[g["home"]], score[g["away"]]), (season, k, g)
                    assert g["winner"] == max(score, key=score.get) and g["overtime"] == bool(was[6]) and g["date"] == was[1]
                early[season] += kind == "DIV" and any(x not in post[:k] for x in post if x[0] == "WC")
            # No game is missing: both sides are named as soon as the league itself has the game on its schedule.
            assert sum(bool(g["home"] and g["away"]) for g in games) >= sum(r["game_type"] != "REG" for r in _rows(season, k)), (season, k)
        assert br["champion"] == {2021: "LA", 2025: "SEA"}[season]
        assert [g["id"] for g in games][-1] == "super-bowl" and games[-1]["site"] == "The Dome"
    # The 1 seed's opponent is known before the Wild Card weekend is over when it can be nobody else.
    assert early == {2021: 4, 2025: 5}, early


def test_a_side_nobody_can_be_sure_of_says_who_it_can_be():
    nfc = _at(2025, 0)["bracket"]["NFC"]
    first, other = nfc["divisional"]
    assert (first["home"], first["hosts"], first["away"], first["away_may"]) == ("SEA", True, None, [4, 5, 6, 7])
    assert other["home"] is None and other["home_may"] == [2, 3, 4, 5] and other["away_may"] == [3, 4, 5, 6], "a 5 seed can be at home to a 6"
    assert nfc["championship"]["home_may"] == [1, 2, 3, 4, 5, 6] and nfc["championship"]["date"] == ""
    # Los Angeles (5) and Chicago (2) are through; Philadelphia (3) or San Francisco (6) is to come. The 6 goes to
    # Seattle and leaves the 5 to Chicago; the 3 goes to Chicago and leaves Seattle the 5.
    first, other = _at(2025, 2)["bracket"]["NFC"]["divisional"]
    assert (first["home"], first["away"], first["away_may"]) == ("SEA", None, [5, 6]), first
    assert (other["home"], other["away"], other["away_may"]) == ("CHI", None, [3, 5]), other
    # The lowest seed of all is the 1 seed's whatever the other games bring.
    rows = _rows(2025)
    for r in rows:
        if r["game_type"] == "WC" and r["home_team"] == "NE":
            r.update(home_score="3", away_score="16")
    afc = R.playoffs(rows, NET, "2026-01-12", 2025, sims=1)["bracket"]["AFC"]
    assert (afc["divisional"][0]["home"], afc["divisional"][0]["away"]) == ("DEN", "LAC")
    assert [g["home_seed"] for g in afc["wild_card"]][0] == 2, "the game that sends it there is drawn beside the 1 seed"
    # Certain to be in a game and not where: nobody is said to be at home. (Denver beat Buffalo; a title game against
    # the winner of New England and Houston is at Denver, the 1 seed's.)
    title = _at(2025, 7)["bracket"]["AFC"]["championship"]
    assert (title["home"], title["hosts"], title["away"], title["away_may"]) == ("DEN", True, None, [2, 5])
    assert R._sides([(2, 5), (5, 6)]) == {"home": 5, "away": None, "hosts": False, "home_may": [], "away_may": [2, 6]}


def test_the_days_a_round_is_played_until_a_game_has_its_own():
    for season, post in POST.items():
        nights = _at(season, 0, listed=False, sims=1)["bracket"]["nights"]
        for name, kind in NAMES.items():
            assert set(g[1] for g in post if g[0] == kind) <= set(nights[name]), (season, name, nights[name])


def test_the_chances_keep_every_result():
    reach = ("divisional", "championship", "conference", "title")
    nxt = {"WC": "divisional", "DIV": "championship", "CON": "conference", "SB": "title"}
    for k in (0, 3, 6, 8, 12, 13):
        d = _at(2025, k, sims=4000)
        field = {x["team"]: x["seed"] for c in R.CONFERENCES for x in d["today"][c]["seeds"]}
        got = {t: {key for key in reach if (key == "divisional" and field[t] == 1)} for t in field}
        beaten = set()
        for kind, _day, h, a, hs, as_, _ot in POST[2025][:k]:
            won, lost = (h, a) if hs > as_ else (a, h)
            got[won].add(nxt[kind])
            beaten.add(lost)
        for t, ch in d["chances"].items():
            assert ch["playoffs"] == float(t in field) and ch["seed"] == field.get(t)
            assert ch["division"] == float(field.get(t, 9) <= 4) and ch["bye"] == float(field.get(t) == 1)
            for key in reach:
                if t not in field or (t in beaten and key not in got[t]):
                    assert ch[key] == 0.0, (k, t, key, ch)
                elif key in got[t]:
                    assert ch[key] == 1.0, (k, t, key, ch)
                else:
                    assert 0 < ch[key] < 1, (k, t, key, "a chance, and neither certain nor gone", ch)
        for key, places in (("divisional", 8), ("championship", 4), ("conference", 2), ("title", 1)):
            assert abs(sum(ch[key] for ch in d["chances"].values()) - places) < 0.01, (k, key)
        assert set(d["bracket_lines"]) == {g["id"] for g in R.bracket_games(d["bracket"]) if g["home"] and g["away"] and not g["done"]}
        assert all(0 < x["p_home"] < 1 for x in d["bracket_lines"].values())
    # With the two title games to play the title is a sum by hand.
    p = lambda h, a, n=False: FU.win_prob("nfl", NET[h], NET[a], neutral=n)      # noqa: E731
    den, sea = p("DEN", "NE"), p("SEA", "LA")
    want = sea * (den * (1 - p("DEN", "SEA", True)) + (1 - den) * (1 - p("NE", "SEA", True)))
    said = _at(2025, 10, sims=20000)["chances"]["SEA"]
    assert abs(said["title"] - want) < 0.012 and abs(said["conference"] - sea) < 0.012, (said, want, sea)


def test_what_the_other_pages_read_keeps_its_meaning():
    d = _at(2025, 4)
    assert d["season"] == 2025 and d["games_left"] == 0 and d["week"] is None and d["swing"] == [] and d["clinch"]["rows"] == []
    assert d["settled"]["SEA"] == {"in": True, "division": True, "top": True, "seed": 1}
    assert d["settled"]["LA"] == {"in": True, "no_division": True, "no_top": True, "seed": 5}
    assert d["settled"]["DET"] == {"out": True, "no_division": True, "no_top": True}
    assert sum(1 for f in d["settled"].values() if f.get("in")) == 14
    assert [x["why"] for x in d["today"]["AFC"]["seeds"]] == ["AFC West winner", "AFC East winner", "AFC South winner", "AFC North winner"] \
        + ["Wild card"] * 3, "a division is won now, not led"
    assert not d["today"]["AFC"]["hunt"]


class _Conn:
    def execute(self, *_a):
        return []

    def close(self):
        pass


def _published(calls):
    """What publish leaves on the page's path after each (day, playoff games over; None: the last regular game is not
    final), with the number of times the playoffs were played out."""
    from engine import db, futuresdata
    from engine.sources import nflverse
    keep = nflverse.load_schedules, futuresdata.blended_ratings, db.connect, R.playoffs
    wall = os.environ.get("QB_PAYWALL")
    os.environ["QB_PAYWALL"] = "1"
    built, out = [], Path(tempfile.mkdtemp()) / "web" / "data" / "nfl_race.json"
    got = []
    try:
        futuresdata.blended_ratings = lambda conn, sport, season: (dict(NET), 0.1, 0)
        db.connect = lambda *a, **k: _Conn()
        R.playoffs = lambda *a, **k: built.append(1) or keep[3](*a, **dict(k, sims=300))
        for day, k in calls:
            rows = _rows(2025, k or 0)
            if k is None:
                rows = [r for r in rows if r["game_type"] == "REG"]
                rows[-1].update(home_score="", away_score="")
            nflverse.load_schedules = lambda rows=rows: rows
            line = R.publish(dt.date.fromisoformat(day), out_path=str(out))
            got.append((line, len(built), json.loads(Path(gate.board_source(out)).read_text(encoding="utf-8")), json.loads(out.read_text(encoding="utf-8"))))
    finally:
        nflverse.load_schedules, futuresdata.blended_ratings, db.connect, R.playoffs = keep
        os.environ.pop("QB_PAYWALL", None)
        if wall is not None:
            os.environ["QB_PAYWALL"] = wall
    return got


def test_the_file_is_the_race_to_the_last_game_and_the_bracket_from_there():
    race, first, again, result, champion, later = _published(
        [("2026-01-04", None), ("2026-01-05", 0), ("2026-01-05", 0), ("2026-01-10", 1), ("2026-02-09", 13), ("2026-04-01", 13)])
    assert race[1] == 0 and "bracket" not in race[2] and race[2]["games_left"] == 1, race[0]
    assert first[1] == 1 and first[2]["bracket"]["set"] and first[2]["bracket"]["champion"] is None, first[0]
    assert again[1] == 1 and "kept" in again[0], "nothing has moved"
    assert result[1] == 2 and "1 of 13 games played" in result[0]
    assert champion[1] == 3 and champion[2]["bracket"]["champion"] == "SEA" and "SEA won the Super Bowl" in champion[0]
    assert later[1] == 3 and later[2] == champion[2], "over: it stands, with the day it was built, and is not built again every day"
    # The bracket is every reader's; our line on each game and every chance are not.
    for _line, _n, full, public in (first, result):
        assert all(public[k] == full[k] for k in ("bracket", "today", "standings", "settled")), "the facts"
        assert full["bracket_lines"] and full["chances"] and not public.get("bracket_lines") and not public.get("chances"), sorted(public)


def test_the_futures_run_writes_it_too_and_first():
    """Its own board is built only while a game is coming: between two rounds, and after the Super Bowl, nothing else would."""
    import futures_build
    said, wrote = [], []
    keep = R.publish, gate.publish, futures_build.as_the_race_says
    try:
        gate.publish = lambda data, path, name=None: wrote.append(Path(path).name)
        futures_build.as_the_race_says = lambda sport, data: data
        R.publish = lambda day, out_path: said.append((day, Path(out_path).name, len(wrote))) or "NFL playoffs: 3 of 13 games played"
        assert futures_build.publish("nfl", {"teams": []}, None) == "NFL playoffs: 3 of 13 games played"
        assert said == [(dt.date.today(), "nfl_race.json", 0)] and wrote == ["futures_nfl.json"], "the race first, the board off it"

        def broken(*_a, **_k):
            raise OSError("no schedule")
        R.publish = broken
        line = futures_build.publish("nfl", {"teams": []}, None)
        assert "NFL playoff race: not built (OSError: no schedule)" == line and wrote == ["futures_nfl.json"] * 2, "said, and the board still lands"
    finally:
        R.publish, gate.publish, futures_build.as_the_race_says = keep


def test_the_futures_page_reads_the_playoffs_off_the_race():
    """Its own schedule is the regular season's: in the playoffs it said "0 games left to play"."""
    import futures_build
    keep = gate.full_board
    try:
        for k, left in ((0, 13), (8, 5), (13, 0)):
            race = _at(2025, k)
            gate.full_board = lambda name, race=race: race if name == "nfl_race.json" else None
            board = {"season": 2025, "fixtures_remaining": 0, "trials": 20000, "teams": [
                {"team": t, "p_division": 0.5, "p_playoffs": 0.5, "p_conference": 0.5, "p_title": 0.5} for t in ("SEA", "BUF", "DET", "NE")]}
            got = futures_build.as_the_race_says("nfl", board)
            assert got["fixtures_remaining"] == left, (k, got["fixtures_remaining"])
            said = {t["team"]: t for t in got["teams"]}
            assert (said["DET"]["p_playoffs"], said["DET"]["p_title"], said["BUF"]["p_playoffs"]) == (0.0, 0.0, 1.0)
            assert (said["BUF"]["p_title"] == 0) == (k == 8 or k == 13), "Buffalo went out in the seventh game"
            assert (said["SEA"]["p_title"] == 1) == (k == 13)
        board = {"season": 2026, "fixtures_remaining": 272, "teams": []}
        assert futures_build.as_the_race_says("nfl", board)["fixtures_remaining"] == 272, "next season's board is its own"
    finally:
        gate.full_board = keep


# --- the page ---------------------------------------------------------------------------
RACE = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")


def _page(d, mine=()):
    nick = {t: name.split()[-1] for t, name in dstproj.NAMES.items()}
    js = f"""
    const state = {{ sport: "nfl", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const NICK = {json.dumps(nick)};
    const teamMarkIn = (sp, t) => `<i data-mark="${{t}}"></i>`, teamNameIn = (sp, t) => NICK[t] || t;
    const plural = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`, formatGameDate = (s) => s;
    const settings = () => ({{ teams: {json.dumps(["nfl:" + t for t in mine])} }}), isFavTeam = (t) => settings().teams.includes("nfl:" + t);
    const memberLockHTML = (t, b) => `<div class="card member-lock"><b>${{t}}</b><p>${{b}}</p></div>`;
    {RACE}
    console.log(JSON.stringify(nflHTML({json.dumps(d)})));
    """
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr[-2000:]
    return json.loads(got.stdout)


def _words(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).replace("\u00a0", " ").replace("&shy;", "").split())


def _drawn(html):
    """The bracket as it is drawn: every game's two sides as (seed, letters, score or chance, won or lost)."""
    out = []
    part = html[html.index('class="rc-bk '):html.index("The divisional round is reseeded")]
    for g in re.sub(r'<div class="rc-bk-game(?: rc-bk-done)?">', "@", part).split("@")[1:]:
        sides = []
        for x in re.findall(r'<(?:button|div)[^>]*class="(rc-bk-side[^"]*)"(.*?)(?=<(?:button|div)[^>]*class="rc-bk-side|<div class="rc-bk-note|</div>\s*</div>|$)', g, re.S):
            code = re.search(r'data-mark="(\w+)"', x[1])
            seed = re.search(r'rc-bk-seed">(\w*)<', x[1])
            num = re.search(r'rc-bk-(?:score|odds)">([^<]+)<', x[1])
            sides.append((int(seed.group(1)), code.group(1), num and num.group(1), "won" if "rc-bk-won" in x[0] else "lost" if "rc-bk-lost" in x[0] else "")
                         if code else _words("<i" + x[1]))
        note = re.search(r'<div class="rc-bk-note">(.*?)</div>', g, re.S)
        out.append((*sides, _words(note.group(1)) if note else ""))
    return out


def test_the_bracket_is_drawn_with_its_results():
    html = _page(_at(2025, 8, sims=2000))
    games = _drawn(html)
    assert len(games) == 15, "a conference's seven cells, the 1 seed's rest among them, and the Super Bowl"
    afc, nfc, final = games[:7], games[7:14], games[14]
    assert afc[:4] == [((1, "DEN", None, ""), "Bye rests this round", ""),
                       ((3, "JAX", "24", "lost"), (6, "BUF", "27", "won"), "Final 2026-01-11"),
                       ((2, "NE", "16", "won"), (7, "LAC", "3", "lost"), "Final 2026-01-11"),
                       ((4, "PIT", "6", "lost"), (5, "HOU", "30", "won"), "Final 2026-01-12")], afc[:4]
    assert afc[4] == ((1, "DEN", "33", "won"), (6, "BUF", "30", "lost"), "Final, OT 2026-01-17"), afc[4]
    home, away, note = afc[5]
    assert home[:2] == (2, "NE") and away[:2] == (5, "HOU") and note == "2026-01-18", afc[5]
    assert int(home[2][:-1]) + int(away[2][:-1]) == 100, "our chance of each side, where its score will go"
    assert afc[6][0][:2] == (1, "DEN") and afc[6][1] == "Winner of 2 v 5", afc[6]
    assert [g[0][1] for g in nfc[:6]] == ["SEA", "PHI", "CHI", "CAR", "SEA", "CHI"], nfc
    assert final == ("AFC champion", "NFC champion", "Feb 8"), final
    words = _words(html)
    assert "8 of 13 playoff games played · next, the divisional round." in words
    assert "Out in the Wild Card round" in words and "Out in the divisional round" in words and "Won the AFC West" in words
    assert "if the season ended today" not in words.lower() and "just outside" not in words.lower()
    # Its own order is the order it is played in: the Super Bowl last.
    assert html.index('aria-label="The AFC’s playoffs"') < html.index('aria-label="The NFC’s playoffs"') < html.index('aria-label="The Super Bowl"')
    css = (ROOT / "web" / "css" / "race.css").read_text(encoding="utf-8")
    assert '.rc-bk-ko.rc-bk-last { grid-template-areas: "l" "r" "c";' in css, "and on a phone, under both conferences"


def test_a_free_reader_gets_the_bracket_and_the_lock():
    full = _at(2025, 8, sims=2000)
    html = _page(dict(gate.redact(full, "nfl_race.json"), locked=True))
    assert "Our chances are for members" in html and "The % beside a team" not in html and "rc-bk-odds" not in html
    assert not re.search(r"\d%", _words(html)), "no chance of ours reaches a free page"
    mine, his = _drawn(_page(full)), _drawn(html)
    strip = lambda games: [tuple(x[:2] + ((x[2] if x[3] else None),) + x[3:] if isinstance(x, tuple) else x for x in g) for g in games]      # noqa: E731
    assert strip(mine) == strip(his), "and every result is there"
    assert 'data-rc-row="SEA"' in html, "a press on a club still has a row to go to"


def test_the_champion_and_your_teams():
    at = lambda k, mine: _words(_page(_at(2025, k, sims=2000), mine))      # noqa: E731
    over = at(13, ("SEA", "NE", "DET"))
    assert "The Seahawks win the Super Bowl" in over and "Our chances" not in over and "playoff games played" not in over
    assert "Seahawks : won the Super Bowl" in over and "Patriots : out in the Super Bowl, 29–13 to the Seahawks" in over
    assert "Lions : missed the playoffs at 9-8" in over
    assert "how each got in, and how far it went." in over and "still playing" not in over, "nobody is still playing"
    now = at(4, ("SEA", "PHI", "NE"))
    assert "how each got in, and who is still playing." in now
    assert re.search(r"Seahawks : home to the 49ers in the divisional round \(Jan 17 or Jan 18\), \d+% to win the Super Bowl", now), now[:900]
    assert "Eagles : out in the Wild Card round, 23–19 to the 49ers" in now
    assert re.search(r"Patriots : home to the Chargers in the Wild Card round \(2026-01-11\), \d+% to win the Super Bowl", now), now[:900]
    first = at(0, ("DEN",))
    assert "The bracket is set · next, the Wild Card round." in first
    assert re.search(r"Broncos : through to the divisional round \(Jan 17 or Jan 18\), \d+% to win", first), first[:900]


if __name__ == "__main__":
    import inspect
    fails = ran = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1
                print(f"FAIL  {name}: {exc}")
    print(f"\n{fails} failed." if fails else f"\n{ran} tests passed.")
    sys.exit(1 if fails else 0)
