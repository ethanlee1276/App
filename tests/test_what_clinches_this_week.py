"""The NFL race page says which of this week's results settle a place (engine/clinch `Race.week`, engine/nflrace
`clinching`, web/js/race.js rcNflClinchHTML), and says nothing it has not proved.

The owner, 28 December 2026: "Make the playoff charts look better. We can use better graphics on that page"; "We're
showing teams have a 100% clinch chance when they actually don't". A reader in the last weeks wants one thing the page
did not have: what has to happen on Sunday. "The Broncos take the AFC West with a Chiefs loss" is a promise about every
way the rest of the season can go, so it is worked out by the same proof that says "clinched". What these hold:

  * the results named do settle it, and none that would is missing: every way seven games of the last weekend of 2021 and
    of 2025 can go, ties included, against the search's answer for every club and every place;
  * the league's own list comes out of it: Pittsburgh on 9 January 2022 needed a win, a Colts loss, and a last game that
    did not end level;
  * a club the search could not settle in its allowance is not on the page at all;
  * at most three results to a way and three ways to a club, the shortest first;
  * it is worked out again only when a result comes in, not when a rating or the date moves;
  * every reader sees it, in plain sentences, and it is gone when there is nothing to say;
  * a club's own row says the day its place can be settled ("Can clinch Sunday"), and never what the week cannot do.

Run directly: `python3 tests/test_what_clinches_this_week.py`
"""
import datetime as dt
import itertools
import json
import random
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import clinch as C                                    # noqa: E402
from engine import dstproj, gate                                  # noqa: E402
from engine import nflrace as R                                   # noqa: E402

CLUBS = R.league()
TEAMS = [t for t, _c, _d in CLUBS]
IX = {t: i for i, t in enumerate(TEAMS)}
CONF = [c for _t, c, _d in CLUBS]
DIV = [f"{c} {d}" for _t, c, d in CLUBS]
MEMBERS = defaultdict(list)
for _i, (_t, _c, _d) in enumerate(CLUBS):
    MEMBERS[(_c, _d)].append(_i)

RACE = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")
#: What each place is, of the finishes a club can still have.
HOLDS = {"top": lambda s: s == {1}, "division": lambda s: max(s) <= C.CHAMPS, "in": lambda s: C.OUT not in s,
         "out": lambda s: s == {C.OUT}}


def _games(season, **scores):
    """The season's games off the stored results; ``scores`` fills one in by its home club (DET=(30, 20))."""
    out = []
    for line in (ROOT / "tests" / "fixtures" / "nfl_results.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith(str(season)):
            _s, week, away, home, a, h = line.split()
            if h == "-" and home in scores and week == "16":
                h, a = scores[home]
            out.append((int(week), home, away, None if h == "-" else int(h), None if a == "-" else int(a)))
    return out


def _race(season, left, only=None, **scores):
    """(the race with the season's last ``left`` games to play, or those of them ``only`` numbers with the rest as they
    went, those games as `nflrace.clinching` reads them)."""
    games = _games(season, **scores)
    tb, rem = R._Table(len(TEAMS), CONF, DIV, [0.0] * len(TEAMS)), []
    for k, (w, h, a, hs, as_) in enumerate(games, left - len(games)):
        if k >= 0 and (only is None or k in only):
            rem.append((IX[h], IX[a], 0.5, {"week": w, "home": h, "away": a, "date": f"week {w}"}))
        else:
            tb.add(IX[h], IX[a], hs, as_)
    return C.Race(tb, [(h, a) for h, a, _p, _g in rem], MEMBERS, R.seed), rem


def _rows(race, rem):
    now = R.seed(race.base, MEMBERS)
    order = [i for c in R.CONFERENCES for i in now[c][0] + now[c][2]]
    rows = R.clinching(race, [race.settled(i) for i in range(len(TEAMS))], rem, CLUBS, order)
    return {(r["team"], r["prize"]): r for r in rows}


def _short(ways):
    """The ways as short words: "BUF+" a win, "BUF-" a loss, "/" between results any one of which will do."""
    word = lambda r: f"{r['team']}@{r['opp']} no tie" if r.get("tie") is False else r["team"] + ("+" if r["win"] else "-")
    return ["  ".join([word(r) for r in w["all"]] + (["/".join(word(r) for r in w["any"])] if w["any"] else [])) for w in ways]


def _every_way(race, rem):
    n, rng = len(rem), random.Random(5)
    ways = list(itertools.product("hat", repeat=n))
    fails = defaultdict(int)                                  # the ways, as bits, that leave the place open
    for m, way in enumerate(ways):
        tb = race.base.copy()
        for (h, a, _p, _g), r in zip(rem, way):
            tb.draw(h, a) if r == "t" else tb.win(h, a) if r == "h" else tb.win(a, h)
        ends = defaultdict(set)
        for _again in range(2):                               # a tie no step settles goes either way
            tb.net = [rng.random() for _ in TEAMS]
            for conf, (seeds, _divs, _out) in R.seed(tb, MEMBERS).items():
                for i in range(len(TEAMS)):
                    if CONF[i] == conf:
                        ends[i].add(seeds.index(i) + 1 if i in seeds else C.OUT)
        for i, s in ends.items():
            for prize, holds in HOLDS.items():
                if not holds(s):
                    fails[i, prize] |= 1 << m
    pin = {}
    for k in range(n):
        for r in "ha":
            pin[k, r] = sum(1 << m for m, way in enumerate(ways) if way[k] == r)
        pin[k, "x"] = pin[k, "h"] | pin[k, "a"]
    every = (1 << len(ways)) - 1

    def settles(what, key):
        both = every
        for x in what:
            both &= pin[x]
        return not (both & fails[key])
    facts = [race.settled(i) for i in range(len(TEAMS))]
    got = race.week(facts, range(n))
    open_ = {(i, p) for i, f in enumerate(facts) for p, shut in (("top", "no_top"), ("division", "no_division"), ("in", "out"),
                                                                  ("out", "in")) if not f[p] and not f[shut]}
    assert set(got) == open_ and len(open_) > 15, (len(got), len(open_))
    said = 0
    for key, found in got.items():
        found = [frozenset(w.items()) for w in found]
        said += len(found)
        for w in found:
            assert settles(w, key), (TEAMS[key[0]], key[1], "does not settle it", sorted(w))
            assert not any(settles(w - {x}, key) for x in w), (TEAMS[key[0]], key[1], "asks for more than it takes", sorted(w))
        for size in range(1, C.WAY + 1):
            for ks in itertools.combinations(range(n), size):
                for rs in itertools.product("ha", repeat=size):
                    base = frozenset(zip(ks, rs))
                    for more in [frozenset()] + [frozenset({(k, "x")}) for k in range(n) if k not in ks]:
                        what = base | more
                        if settles(what, key):
                            assert any(all(x in what or (x[1] == "x" and any(x[0] == k for k, _r in what)) for x in w)
                                       for w in found), (TEAMS[key[0]], key[1], "not said", sorted(what))
    assert said > 15, said


def test_the_results_named_settle_it_and_none_that_would_is_missing():
    """Seven of the last weekend's games to play, the ones that leave the most open, and 2,187 ways they can go: each set of
    up to three results, alone and with one more game that may not end level, tried against all of them for every club and
    place."""
    for season, games in ((2021, (0, 2, 6, 8, 9, 10, 15)), (2025, (0, 2, 5, 6, 10, 12, 15))):
        _every_way(*_race(season, 16, only=games))


def test_pittsburgh_needed_a_win_a_colts_loss_and_no_tie_in_the_last_game():
    """The league's list for week 18 of 2021: Pittsburgh in with a win, a loss by Indianapolis, and Chargers at Raiders not
    ending level."""
    rows = _rows(*_race(2021, 16))
    assert _short(rows["PIT", "in"]["ways"]) == ["PIT+  IND-  LAC@LV no tie"], rows["PIT", "in"]
    assert rows["PIT", "in"]["ways"][0]["all"][1] == {"team": "IND", "win": False, "opp": "JAX", "date": "week 18"}
    assert _short(rows["IND", "in"]["ways"])[0] == "IND+", rows["IND", "in"]


def test_week_17_of_2026_is_said_as_it_is():
    """The coming week, the Lions having beaten the Giants or lost to them. A place a club has already does not come up."""
    want = {("BUF", "top"): ["BUF+", "JAX-"], ("DEN", "division"): ["KC-"], ("CIN", "division"): ["CIN+", "PIT-  CLE-"],
            ("KC", "in"): ["KC+", "PIT-/NE-/CLE-"], ("PIT", "in"): ["PIT+  NE-/CLE-"], ("NE", "in"): ["NE+  CLE-"],
            ("CLE", "out"): ["CLE-  PIT+  NE+"], ("SEA", "in"): ["SEA+", "GB-"], ("GB", "out"): ["GB-", "SEA+"]}
    lions = {("NYG", "division"): ["NYG+  WAS-"], ("WAS", "out"): ["WAS-  NYG+"], ("DET", "division"): ["DET+"]}
    giants = {("NYG", "division"): ["NYG+", "WAS-"], ("WAS", "out"): ["WAS-", "NYG+"]}
    for score, more in (((30, 20), lions), ((20, 30), giants)):
        rows = _rows(*_race(2026, 32, DET=score))
        for key, ways in {**want, **more}.items():
            assert _short(rows[key]["ways"]) == ways, (key, _short(rows[key]["ways"]), ways)
        assert not {("BUF", "in"), ("JAX", "division"), ("SF", "in"), ("NYG", "out")} & set(rows), sorted(rows)
        assert all(r["date"] == "week 17" for row in rows.values() for w in row["ways"] for r in w["all"] + w["any"])
    chi = rows["CHI", "division"]["ways"][0]["all"][0]
    assert chi == {"team": "CHI", "win": True, "opp": "DET", "date": "week 17", "vs": True}, "both are in that race"


def test_what_is_said_is_so_when_the_week_is_played():
    """Each way of week 17 put in as results, the other games of the week left open: the place reads as settled."""
    race, rem = _race(2026, 32, DET=(30, 20))
    said = 0
    for row in _rows(race, rem).values():
        i = IX[row["team"]]
        for w in row["ways"]:
            for one in [[x] for x in w["any"]] or [[]]:
                fixed = {}
                for r in w["all"] + one:
                    k = next(k for k, (h, a, _p, g) in enumerate(rem) if g["week"] == 17 and {TEAMS[h], TEAMS[a]} == {r["team"], r["opp"]})
                    fixed[k] = "x" if r.get("tie") is False else "h" if (TEAMS[rem[k][0]] == r["team"]) == r["win"] else "a"
                assert race.settled(i, fixed=fixed)[row["prize"]], (row["team"], row["prize"], w, one)
                assert not race.settled(i)[row["prize"]], (row["team"], row["prize"], "was settled before the week")
                said += 1
    assert said >= 20, said


def test_a_club_the_search_could_not_settle_is_not_named():
    race, rem = _race(2026, 32, DET=(30, 20))
    facts = [race.settled(i) for i in range(len(TEAMS))]
    week = [k for k, x in enumerate(rem) if x[3]["week"] == 17]
    whole = race.week(facts, week)
    kept = C.WEEK_NODES, C.ASK_NODES
    try:
        C.WEEK_NODES = 0
        assert race.week(facts, week) == {} and _rows(race, rem) == {}, "no allowance, nothing said"
        C.WEEK_NODES, C.ASK_NODES = 4000, (200, 400)
        some = race.week(facts, week)
        assert 0 < len(some) < len(whole), (len(some), len(whole), "a small allowance settles some of them")
        assert all(some[k] == whole[k] for k in some), "and what it says is the whole of it"
    finally:
        C.WEEK_NODES, C.ASK_NODES = kept
    early, rem = _race(2025, 80)
    assert early.week([early.settled(i) for i in range(len(TEAMS))], range(16)) == {}, "with five weeks left it is not asked"


def test_three_results_to_a_way_and_three_ways_to_a_club_the_shortest_first():
    more = 0
    for season, left, scores in ((2021, 16, {}), (2024, 16, {}), (2025, 16, {}), (2026, 32, {"DET": (20, 30)})):
        shown = defaultdict(int)
        rows = _rows(*_race(season, left, **scores))
        for (team, prize), row in rows.items():
            sizes = [sum(1 for r in w["all"] if r.get("tie") is not False) + bool(w["any"]) for w in row["ways"]]
            assert sizes == sorted(sizes) and 0 < min(sizes) and max(sizes) <= C.WAY, (season, team, prize, sizes)
            assert all(sum(1 for r in w["all"] if r.get("tie") is False) <= 1 for w in row["ways"]), (season, team, prize)
            shown[team] += len(sizes)
            more += row.get("more", 0)
        assert max(shown.values()) == R.WAYS_SHOWN == 3, (season, dict(shown))
    assert more, "a club with more ways than are shown says so"


def test_it_is_worked_out_again_only_when_a_result_comes_in():
    from engine import db, futuresdata
    from engine.sources import nflverse

    class Conn:
        def execute(self, *_a):
            return []

        def close(self):
            pass

    def rows(**scores):
        return [{"season": "2026", "game_type": "REG", "week": str(w), "gameday": f"2026-12-{w:02d}", "home_team": h,
                 "away_team": a, "location": "Home", "home_score": "" if hs is None else str(hs),
                 "away_score": "" if as_ is None else str(as_)} for w, h, a, hs, as_ in _games(2026, **scores)]
    out = Path(tempfile.mkdtemp()) / "web" / "data" / "nfl_race.json"
    keep = nflverse.load_schedules, futuresdata.blended_ratings, db.connect, R.build, R.clinching
    ratings, sched, asked = {t: (i % 7) - 3.0 for i, t in enumerate(TEAMS)}, [rows(DET=(30, 20))], []
    nflverse.load_schedules = lambda *a, **k: sched[0]
    futuresdata.blended_ratings = lambda conn, sport, season: (dict(ratings), 0.1, 16)
    db.connect = lambda *a, **k: Conn()
    R.build = lambda *a, **k: keep[3](*a, **{**k, "sims": 200, "seed_": 7})
    R.clinching = lambda *a: asked.append(1) or keep[4](*a)
    try:
        R.publish(dt.date(2026, 12, 29), out_path=str(out))
        saved = lambda: json.loads(Path(gate.board_source(out)).read_text(encoding="utf-8"))            # noqa: E731
        first = saved()["clinch"]
        assert len(asked) == 1 and first["week"] == 17 and first["rows"] and len(first["key"]) == 40, first.get("week")
        ratings["BUF"] += 1.0
        R.publish(dt.date(2026, 12, 30), out_path=str(out))
        assert len(asked) == 1 and saved()["clinch"] == first and saved()["date"] == "2026-12-30", "a new day, the same results"
        sched[0] = rows(DET=(20, 30))
        R.publish(dt.date(2026, 12, 30), out_path=str(out))
        assert len(asked) == 2 and saved()["clinch"]["key"] != first["key"] and saved()["clinch"]["rows"] != first["rows"]
    finally:
        nflverse.load_schedules, futuresdata.blended_ratings, db.connect, R.build, R.clinching = keep


def _page(d):
    """The page as a reader has it, in words, and as it is written."""
    nick = {t: name.split()[-1] for t, name in dstproj.NAMES.items()}
    js = f"""
    const state = {{ sport: "nfl", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const NICK = {json.dumps(nick)};
    const teamMarkIn = (sp, t) => `<i data-mark="${{t}}"></i>`, teamNameIn = (sp, t) => NICK[t] || t;
    const plural = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`, formatGameDate = (s) => s;
    const memberLockHTML = (t, b) => `<div class="card member-lock"><b>${{t}}</b><p>${{b}}</p></div>`;
    {RACE}
    console.log(JSON.stringify(nflHTML({json.dumps(d)})));
    """
    got = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=120)
    assert got.returncode == 0, got.stderr[-2000:]
    return json.loads(got.stdout)


def _said(html):
    """The new section's sentences, tags off."""
    if "What clinches this week" not in html:
        return []
    part = html[html.index("What clinches this week"):]
    part = part[:part.index('<p class="rc-note">')]
    return [" ".join(re.sub(r"<[^>]+>", "", p).split()) for p in re.findall(r"<p>(.*?)</p>", part, re.S)]


def test_every_reader_sees_it_in_plain_sentences():
    rows = [{"season": "2026", "game_type": "REG", "week": str(w), "gameday": "2027-01-03", "home_team": h, "away_team": a,
             "location": "Home", "home_score": "" if hs is None else str(hs), "away_score": "" if as_ is None else str(as_)}
            for w, h, a, hs, as_ in _games(2026, DET=(30, 20))]
    d = R.build(rows, {}, "2026-12-29", season=2026, sims=200, seed_=1)
    free = gate.redact(d, "nfl_race.json")
    assert free["clinch"] == d["clinch"] and not free.get("chances"), "facts, so free; our chances are not"
    html, seen = _page(d), _page(free)
    said = _said(html)
    assert said == _said(seen) and "member-lock" in seen, "a reader without a plan reads the same"
    for line in ("The Bills take the AFC’s top seed with a win, or a Jaguars loss.",
                 "The Broncos take the AFC West with a Chiefs loss.",
                 "The Bengals take the AFC North with a win, or losses by the Steelers and the Browns.",
                 "They are in with a loss by the Steelers, the Patriots or the Browns.",
                 "The Steelers are in with a win and a loss by the Patriots or the Browns.",
                 "The Browns are out with a loss and wins by the Steelers and the Patriots.",
                 "The Bears take the NFC North with a win over the Lions.",
                 "The Rams are out with a loss, a Vikings win, or a Seahawks loss."):
        assert line in said, (line, said)
    part = html[html.index("What clinches this week"):html.index("Ties are not counted")]
    assert "week 17’s results" in part and "%" not in part and part.index(">AFC<") < part.index(">NFC<")
    assert len(re.findall(r'data-rc-go="', part)) == len({r["team"] for r in d["clinch"]["rows"]}), "a club's mark opens it"
    assert html.index("rc-bk-c") < html.index("What clinches this week") < html.index("The divisions"), "under the bracket"
    # Nothing to say, and a file from before it was built: no heading over an empty box.
    for clinch in ({"week": 17, "rows": []}, None):
        assert "What clinches this week" not in _page({**d, "clinch": clinch})


def _soon(html):
    """{club: the small line on its row of the divisions}, {club: the same on its row of the chances}."""
    top, low = html[:html.index("The divisions")], html[html.index("The divisions"):]
    row = lambda part, end: {t: re.sub(r"<[^>]+>", "", x.group(0)) for t, body in re.findall(                      # noqa: E731
        r'data-rc-row="(\w+)"(.*?)' + end, part, re.S) for x in [re.search(r'<small class="rc-soon">.*?</small>', body)] if x}
    return row(low, r'<span class="rc-p">'), row(top, "</summary>")


def test_a_clubs_row_says_the_day_its_place_can_be_settled():
    """The rest of the week is as the schedule has it: Baltimore at Cincinnati on Thursday, Kansas City and Washington on
    Saturday, Green Bay on Monday, the others on Sunday."""
    day = {"CIN": "2026-12-31", "KC": "2027-01-02", "LAC": "2027-01-02", "WAS": "2027-01-02", "JAX": "2027-01-02", "GB": "2027-01-04", "HOU": "2027-01-04"}
    rows = [{"season": "2026", "game_type": "REG", "week": str(w), "gameday": day.get(h, day.get(a, "2027-01-03")) if w == 17 else "2027-01-10",
             "home_team": h, "away_team": a, "location": "Home", "home_score": "" if hs is None else str(hs), "away_score": "" if as_ is None else str(as_)}
            for w, h, a, hs, as_ in _games(2026, DET=(30, 20))]
    d = R.build(rows, {}, "2026-12-29", season=2026, sims=200, seed_=1)
    want = {"BUF": "Can take the 1 seed Sunday",            # its own win on Sunday, before a Jaguars loss on Saturday
            "DEN": "Can win the West Saturday",             # in already, and only a Chiefs loss does it
            "CIN": "Can clinch Thursday", "KC": "Can clinch Saturday", "PIT": "Can clinch Sunday", "NE": "Can clinch Sunday",
            "CLE": "Could be out Sunday",                   # a loss alone does not do it
            "CHI": "Can win the North Sunday", "DET": "Can win the North Sunday",
            "NYG": "Can clinch Sunday",                     # a win on Sunday and a Commanders loss on Saturday
            "MIN": "Can clinch Sunday", "SEA": "Can clinch Sunday",
            "LA": "Out with a loss Sunday", "GB": "Out with a loss Monday", "WAS": "Could be out Sunday"}
    low, top = _soon(_page(d))
    assert low == want, {t: (low.get(t), want.get(t)) for t in set(low) | set(want) if low.get(t) != want.get(t)}
    assert top == want, "and beside its chances"
    seen, locked = _soon(_page(gate.redact(d, "nfl_race.json")))
    assert seen == want and not locked, "a fact, so every reader's"
    # Never on a club the week cannot settle, and never off a file from before it was worked out.
    assert set(low) == {r["team"] for r in d["clinch"]["rows"]}
    for clinch in ({"week": 17, "rows": []}, None):
        assert "rc-soon" not in _page({**d, "clinch": clinch})
    # Its own game comes first, even where somebody else's alone would do it two days sooner, and what it can win comes
    # before what it can lose, though a loss alone would put it out.
    lost = lambda team, opp, date: {"team": team, "win": False, "opp": opp, "date": date}                              # noqa: E731
    help_or_win = [{"all": [lost("JAX", "WAS", "2027-01-02")], "any": []},
                   {"all": [{"team": "HOU", "win": True, "opp": "GB", "date": "2027-01-04"}, lost("IND", "CLE", "2027-01-03")], "any": []}]
    for ways, said in ((help_or_win, "Can clinch Monday"), (help_or_win[:1], "Can clinch Saturday")):
        made = {"week": 17, "rows": [{"team": "HOU", "prize": "division", "ways": ways},
                                     {"team": "HOU", "prize": "out", "ways": [{"all": [lost("HOU", "GB", "2027-01-04")], "any": []}]}]}
        assert _soon(_page({**d, "clinch": made}))[0] == {"HOU": said}, said
    css = (ROOT / "web" / "css" / "race.css").read_text(encoding="utf-8")
    rule = css[css.index(".rc-soon {"):css.index("}", css.index(".rc-soon {"))]
    assert "--good" not in rule, "never the green of a place that is won"


def test_the_harder_sentences_read_as_english():
    r = lambda team, win, opp="NYJ", **k: {"team": team, "win": win, "opp": opp, "date": "2027-01-10", **k}   # noqa: E731
    lv = {"team": "LAC", "opp": "LV", "tie": False, "date": "2027-01-10"}
    teams = [{"team": t, "conference": c, "division": f"{c} {d}", "record": "9-7"} for t, c, d in CLUBS]
    row = lambda team, prize, *ways, **k: {"team": team, "prize": prize, "ways": [{"all": a, "any": o} for a, o in ways], **k}  # noqa: E731
    d = {"teams": teams, "clinch": {"week": 18, "rows": [
        row("PIT", "in", ([r("PIT", True, "BAL"), r("IND", False), lv], [])),
        row("DAL", "division", ([r("DAL", True)], []), ([r("PHI", False)], [])),
        row("MIN", "out", ([r("MIN", False)], []), ([], [r("GB", True), r("SEA", True)]),
            ([r("TB", True), r("NO", True, "ATL", vs=True)], []), more=2),
        row("IND", "out", ([r("IND", False, "HOU", vs=True)], [])),
        row("KC", "in", ([lv], []))]}}
    js_only = {**d, "today": {}, "standings": {}, "settled": {}, "chances": {}, "remaining": {}, "swing": []}
    html = _page(js_only)
    said = _said(html)
    assert "The Steelers are in with a win and a Colts loss (if Chargers at Raiders is not a tie)." in said, said
    assert "The Cowboys take the NFC East with a win, or an Eagles loss." in said, said
    assert ("The Vikings are out with a loss, or a win by the Packers or the Seahawks, or a Buccaneers win and a Saints win "
            "over the Falcons.") in said, said
    assert "The Colts are out with a loss to the Texans." in said, said
    # January 2022, one game left and Pittsburgh in whoever wins it: the page read "are in with  (if … is not a tie)."
    assert "The Chiefs are in unless the Chargers and the Raiders tie." in said, said
    assert not [x for x in said if re.search(r"with\s*(\(|\.|$)", x)], said
    assert "a club with more ways than fit is shown its shortest" in html


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print("  ok ", fn.__name__)
    print(f"\n{len(fns)} tests passed.")
