"""The NBA Cup's knockout bracket: the eight seeded, every round, our line,
the results as they land and the champion (engine/nbacup.bracket).

Ethan, 2026-11-03, on the 30 October audit's list — "NBA Cup knockout
bracket: the eight, quarterfinals at the higher seed, semifinals and the
final, our line on each game, results as they land, the champion" — "do all
of them". What these hold:

  * each conference's three group winners are seeded 1-3 and its wild card
    4th; the quarterfinals are 1 v 4 and 2 v 3 at the higher seed; while a
    group game is left it is the bracket "if group play ended today";
  * a knockout result is read off the knockout nights only, so a winner
    and its own group's wild card meeting again in a quarterfinal is never
    answered by their group game;
  * the semifinal is the quarterfinal winners at the better seed's arena,
    the final East v West in Indianapolis, and its winner the champion; the
    simulation keeps every result in (a team knocked out has no chance
    left, the champion every chance);
  * our line is on each game still to play, at home court but for the
    final, in a paid key; the public copy keeps the bracket whole;
  * a game's night is the scoreboard's once it lists the game — the NBA
    sets which game is on which night — and until then a two-night round
    names neither (the final its one); a game listed but not played is
    never a result;
  * the build reads every knockout night, the ones to come on the short
    cache, and keeps building two days past the final.

Run directly: `python3 tests/test_the_nba_cup_bracket.py`
"""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from engine import gate, nbacup                                  # noqa: E402


class _Cup:
    """The Cup tests' own schedule and ratings (tests/test_the_nba_cup.py),
    imported when first used."""
    def __getattr__(self, name):
        import test_the_nba_cup as C
        return getattr(C, name)


C = _Cup()

HOME, SCALE = 2.4, 8.5


def _built(extra=(), through="2026-11-27", today="2026-11-28", sims=400):
    return nbacup.build(C._schedule(played_through=through) + list(extra), C._ratings(), today, HOME, SCALE,
                        sims=sims, seed=7)


def _ko(home, away, day, hs, as_):
    return C._game(home, away, day, hs, as_)


def test_the_eight_are_seeded_and_the_quarterfinals_are_at_the_higher_seed():
    out = _built()
    br = out["bracket"]
    assert br["set"], "every group game is in"
    for conf in ("East", "West"):
        c = br["conferences"][conf]
        winners = [t for g, t in out["today"]["winners"].items() if nbacup.conference(g) == conf]
        seeds = [s["team"] for s in c["seeds"]]
        assert sorted(seeds[:3]) == sorted(winners) and seeds[3] == out["today"]["wildcards"][conf]
        assert [s["why"] for s in c["seeds"]][3] == "Wild card" and all(s["why"].endswith("winner") for s in c["seeds"][:3])
        q1, q2 = c["quarterfinals"]
        assert (q1["home"], q1["away"], q1["home_seed"], q1["away_seed"]) == (seeds[0], seeds[3], 1, 4)
        assert (q2["home"], q2["away"], q2["home_seed"], q2["away_seed"]) == (seeds[1], seeds[2], 2, 3)
        assert q1["date"] == "" and q1["site"] == "home" and not q1["done"], "no night claimed before the NBA sets it"
        assert c["semifinal"]["home"] is None and c["semifinal"]["from"] == [q1["id"], q2["id"]]
    assert br["final"]["site"] == "Indianapolis" and br["final"]["date"] == "2026-12-11" and br["champion"] is None
    early = _built(through="2026-11-07", today="2026-11-08")
    assert not early["bracket"]["set"], "with group games left it is the bracket if it ended today"


def test_results_land_round_by_round_and_the_champion_is_crowned():
    first = _built()["bracket"]["conferences"]
    games = []
    # Quarterfinals: the 4 seed upsets the 1 in the East; the favourites hold elsewhere.
    e, w = first["East"], first["West"]
    es, ws = [s["team"] for s in e["seeds"]], [s["team"] for s in w["seeds"]]
    games += [_ko(es[0], es[3], "2026-12-04", 101, 109), _ko(es[1], es[2], "2026-12-05", 115, 100),
              _ko(ws[0], ws[3], "2026-12-04", 120, 99), _ko(ws[1], ws[2], "2026-12-05", 104, 110)]
    out = _built(games)
    e = out["bracket"]["conferences"]["East"]
    q1, q2 = e["quarterfinals"]
    assert q1["done"] and q1["winner"] == es[3] and (q1["home_score"], q1["away_score"]) == (101, 109)
    sf = e["semifinal"]
    # The 2 seed is the better seed left: the semifinal is at its arena.
    assert (sf["home"], sf["away"], sf["home_seed"], sf["away_seed"]) == (es[1], es[3], 2, 4)
    ch = out["chances"]
    assert ch[es[0]]["cup"] == 0 and ch[es[0]]["semis"] == 0, "knocked out in every simulation"
    assert ch[es[3]]["semis"] == 1.0
    # Semifinals, then the final.
    wsf = out["bracket"]["conferences"]["West"]["semifinal"]
    games += [_ko(sf["home"], sf["away"], "2026-12-08", 98, 102), _ko(wsf["home"], wsf["away"], "2026-12-09", 111, 100)]
    out = _built(games)
    fin = out["bracket"]["final"]
    assert (fin["home"], fin["away"]) == (es[3], wsf["home"]), "East v West"
    games += [_ko(wsf["home"], es[3], "2026-12-11", 99, 104)]      # the scoreboard's own home side
    out = _built(games, today="2026-12-12")
    fin = out["bracket"]["final"]
    assert fin["done"] and fin["winner"] == es[3] and out["bracket"]["champion"] == es[3]
    assert (fin["home"], fin["home_score"], fin["away_score"]) == (es[3], 104, 99), "scores follow the bracket's sides"
    assert out["chances"][es[3]]["cup"] == 1.0 and out["bracket_lines"] == {}


def test_a_group_rematch_is_not_answered_by_the_group_game():
    out = _built()
    c = out["bracket"]["conferences"]["East"]
    q1 = c["quarterfinals"][0]
    # The group game between the same two clubs, already played, is no quarterfinal.
    assert not q1["done"] and q1["winner"] is None
    ko = nbacup.knockout_games([_ko(q1["home"], q1["away"], "2026-11-14", 100, 90)])
    assert ko == {}, "only the knockout nights are read"


def test_a_listed_game_carries_its_night_and_is_no_result():
    out = _built()
    e = out["bracket"]["conferences"]["East"]
    q1, q2 = e["quarterfinals"]
    # The NBA puts the 2 v 3 game on the first night and the 1 v 4 on the second.
    listed = [_ko(q2["home"], q2["away"], "2026-12-04", None, None), _ko(q1["home"], q1["away"], "2026-12-05", None, None)]
    got = _built(listed)
    g1, g2 = got["bracket"]["conferences"]["East"]["quarterfinals"]
    assert (g1["date"], g2["date"]) == ("2026-12-05", "2026-12-04"), "the scoreboard's night, not the round's first"
    assert not g1["done"] and g1["winner"] is None and got["chances"] == out["chances"], "a listed game is no result"
    assert sorted(got["bracket_lines"]) == sorted(out["bracket_lines"]), "our line stays on a game still to play"


def test_our_line_is_on_each_game_still_to_play_and_paid():
    out = _built()
    lines = out["bracket_lines"]
    assert sorted(lines) == ["East-qf1", "East-qf2", "West-qf1", "West-qf2"], lines
    q1 = out["bracket"]["conferences"]["East"]["quarterfinals"][0]
    r = C._ratings()
    mu = r[q1["home"]] - r[q1["away"]] + HOME
    want = nbacup._phi(mu / (nbacup.LOGISTIC_TO_NORMAL * SCALE))
    assert abs(lines["East-qf1"]["p_home"] - round(want, 3)) < 1e-9 and lines["East-qf1"]["margin"] == round(mu, 1)
    assert gate.PAID_KEYS_BY_FILE["nba_cup.json"] == ("chances", "remaining", "swing", "bracket_lines")
    pub = gate.redact(out, "nba_cup.json")
    assert not pub["bracket_lines"] and pub["bracket"] == out["bracket"]
    assert '"p_home"' not in json.dumps(pub)


def test_the_build_reads_every_knockout_night_and_runs_past_the_final():
    from engine.sources import espnhoops
    asked = []
    real = espnhoops.load_day
    espnhoops.load_day = lambda date, ttl=None, league="wnba": asked.append((date, ttl, league)) or []
    try:
        nbacup.load_knockouts(dt.date(2026, 12, 8))
    finally:
        espnhoops.load_day = real
    soon = nbacup.FUTURE_TTL
    assert asked == [("2026-12-04", None, "nba"), ("2026-12-05", None, "nba"), ("2026-12-08", None, "nba"),
                     ("2026-12-09", soon, "nba"), ("2026-12-11", soon, "nba")], asked
    src = (ROOT / "engine" / "nbacup.py").read_text(encoding="utf-8")
    assert "games = load_window(day) + load_knockouts(day)" in src
    assert nbacup.AFTER_FINAL_DAYS == 2 and "hi = _dt.date.fromisoformat(KNOCKOUTS[\"final\"]) + _dt.timedelta(days=AFTER_FINAL_DAYS)" in src


# --- on the page ---------------------------------------------------------------------
def _render(payload, nick="t"):
    """The Cup page's own HTML; `nick`: how the site names a club, as an expression of its code `t`."""
    import subprocess
    race = (ROOT / "web" / "js" / "race.js").read_text(encoding="utf-8")
    js = f"""
    const state = {{ sport: "nba", view: "race" }};
    const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
    const teamMarkIn = (sp, t) => `<i data-mark="${{t}}"></i>`;
    const teamNameIn = (sp, t) => {nick};
    const plural = (n, w) => `${{n}} ${{w}}${{n === 1 ? "" : "s"}}`;
    const formatGameDate = (s) => s;
    const memberLockHTML = (t, b) => `<div class="card member-lock"><b>${{t}}</b><p>${{b}}</p></div>`;
    {race}
    console.log(JSON.stringify(cupHTML({json.dumps(payload)})));
    """
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_page_draws_the_bracket_with_our_line_for_a_member_only():
    during = _built(through="2026-11-07", today="2026-11-08")
    html = _render(during)
    assert "If group play ended today" in html and html.index("The wild card race") < html.index("If group play ended today")
    assert 'class="rc-bk-odds"' in html and "our chance that it wins that game" in html
    assert "Winner of 1\u00a0v\u00a04" in html and "East champion" in html and "in Indianapolis" in html
    free = _render(gate.redact(during, "nba_cup.json"))
    assert "If group play ended today" in free and "rc-bk-odds" not in free and "member-lock" in free
    assert "our line on every knockout game" in free
    assert '<span class="rc-host"> · ' not in html and '<span class="rc-host">· ' not in html, "no empty night"
    assert "quarterfinals 2026-12-04 – 2026-12-05" in html and "semifinals 2026-12-08 – 2026-12-09" in html, \
        "both nights of a two-night round"
    after = _built()
    html = _render(after)
    assert html.index("The knockout rounds") < html.index("The groups"), "once group play is over the bracket leads"


def test_a_crowned_champion_tops_the_bracket():
    first = _built()["bracket"]["conferences"]
    es = [s["team"] for s in first["East"]["seeds"]]
    ws = [s["team"] for s in first["West"]["seeds"]]
    games = [_ko(es[0], es[3], "2026-12-04", 110, 100), _ko(es[1], es[2], "2026-12-05", 110, 100),
             _ko(ws[0], ws[3], "2026-12-04", 110, 100), _ko(ws[1], ws[2], "2026-12-05", 110, 100),
             _ko(es[0], es[1], "2026-12-08", 110, 100), _ko(ws[0], ws[1], "2026-12-09", 110, 100),
             _ko(es[0], ws[0], "2026-12-11", 120, 118)]
    out = _built(games, today="2026-12-12")
    names = out["names"]
    html = _render(gate.redact(out, "nba_cup.json"))
    assert f"{names.get(es[0], es[0])} win the NBA Cup" in html and "rc-bk-won" in html and ">Final</b>" in html


def test_the_bracket_names_a_club_as_the_page_does_and_keeps_its_seed_to_the_final():
    """The Cup's bracket alone wrote a club's name in full, "Detroit Pistons" under tables that say "Pistons", so on a
    phone every other club in it was three letters; and a club through to the semifinal or the final had no seed beside
    it, the engine giving a semifinal's only once both its clubs are known and the final's never (29 December 2026)."""
    import re
    first = _built()["bracket"]["conferences"]
    es, ws = ([s["team"] for s in first[c]["seeds"]] for c in ("East", "West"))
    games = [_ko(es[0], es[3], "2026-12-04", 101, 109), _ko(ws[0], ws[3], "2026-12-04", 110, 100),
             _ko(ws[1], ws[2], "2026-12-05", 100, 110)]
    half = _built(games, today="2026-12-05")
    assert half["bracket"]["conferences"]["East"]["semifinal"]["home_seed"] is None, "one club known: the engine names no seed"
    games += [_ko(es[1], es[2], "2026-12-05", 115, 100), _ko(es[1], es[3], "2026-12-08", 98, 102), _ko(ws[0], ws[2], "2026-12-09", 111, 100)]
    last = _built(games, today="2026-12-10")
    for out, seen in ((half, 8 + 1 + 2), (last, 8 + 4 + 2)):
        out["names"] = {t: f"The City of {t}" for t in out["names"]}
        html = _render(out, nick="`${t}s`")
        tiles = re.findall(r'data-rc-go="([A-Z]+)">.*?rc-bk-seed">(\d*)</span><span class="rc-bk-nm">([^<]+)<', html, re.S)
        assert len(tiles) == seen, (len(tiles), tiles)
        right = {t: str(i + 1) for side in (es, ws) for i, t in enumerate(side)}
        wrong = [tile for tile in tiles if tile[1:] != (right[tile[0]], f"{tile[0]}s")]
        assert not wrong, ("(club, its seed, its name)", wrong)
        assert f"at the {es[0]}s" in html and "City of" not in html
    last["bracket"]["champion"] = es[3]
    assert f"The City of {es[3]} win the NBA Cup" in _render(last, nick="`${t}s`"), "the champion's name in full, once, on top"


def test_once_group_play_is_over_the_page_says_who_won_and_lists_only_the_clubs_still_in_it():
    """The Cup page kept saying "leads the group" with every group decided, printed a column of noughts for the games
    left, and gave a club knocked out four chances of 0%."""
    during = _built(through="2026-11-07", today="2026-11-08")
    html = _render(during)
    assert "leads the group" in html and "won the group" not in html and "<span>Adv</span>" in html and "<span>Left</span>" in html
    first = _built()["bracket"]["conferences"]
    es = [x["team"] for x in first["East"]["seeds"]]
    ws = [x["team"] for x in first["West"]["seeds"]]
    out = _built([_ko(es[0], es[3], "2026-12-04", 110, 100), _ko(ws[1], ws[2], "2026-12-05", 101, 110)], today="2026-12-06")
    for payload in (out, gate.redact(out, "nba_cup.json")):
        html = _render(payload)
        assert html.count("won the group") == 6 and html.count("took the wild card") == 2 and html.count("took it") == 2
        assert "leads the group" not in html and "holds" not in html
        assert "<span>Adv</span>" not in html and "<span>Left</span>" not in html
    html = _render(out)
    odds = html[html.index("To win the Cup"):]
    assert "rc-sn3" not in odds and "Semi&shy;finals" in odds
    assert "rc-sn3" in _render(during), "three rounds still open: the narrower columns"
    still = [es[0], es[1], es[2], ws[0], ws[2], ws[3]]
    for t in still:
        assert f'data-mark="{t}"' in odds, f"{t} is still in it"
    for t in (es[3], ws[1]):
        assert f'data-mark="{t}"' not in odds, f"{t} is out"
    assert ">0%<" not in odds and "Quarter&shy;finals" not in odds, "no line of noughts, no column all eight have reached"
    # A winner: the race is over, so there is no chance left to print and none to sell.
    done = _built([_ko(es[0], es[3], "2026-12-04", 110, 100), _ko(es[1], es[2], "2026-12-05", 110, 100),
                   _ko(ws[0], ws[3], "2026-12-04", 110, 100), _ko(ws[1], ws[2], "2026-12-05", 110, 100),
                   _ko(es[0], es[1], "2026-12-08", 110, 100), _ko(ws[0], ws[1], "2026-12-09", 110, 100),
                   _ko(es[0], ws[0], "2026-12-11", 120, 118)], today="2026-12-12")
    for payload in (done, gate.redact(done, "nba_cup.json")):
        html = _render(payload)
        assert "win the NBA Cup" in html and "To win the Cup" not in html and "member-lock" not in html


#: What the page measures: a club's name on two lines, a name that runs into the number beside it, where the bracket's
#: three parts sit, how many groups stand side by side, and whether the page scrolls sideways.
LAYOUT = r"""async (d) => {
  const h = document.querySelector('#race-body'); h.innerHTML = cupHTML(d);
  h.getBoundingClientRect(); await document.fonts.ready;     // the site's own letters, not the ones shown while they load
  const lines = (n) => { const r = document.createRange(); r.selectNodeContents(n); return [...r.getClientRects()]; };
  const broken = [...h.querySelectorAll('.rc-cup:not(.rc-head) .rc-who > span:last-child')]
    .filter((s) => lines(s.firstChild).length > 1).map((s) => s.firstChild.textContent.trim());
  const over = [...h.querySelectorAll('.rc-sn:not(.rc-head)')].filter((r) => Math.max(...lines(r.querySelector('.rc-who b')).map((x) => x.right))
    > r.querySelector('.rc-sv').getBoundingClientRect().left).map((r) => r.querySelector('.rc-who b').textContent);
  const parts = ['.rc-bk-l', '.rc-bk-c', '.rc-bk-r'].map((q) => { const r = h.querySelector(q).getBoundingClientRect(); return [r.top, r.bottom, r.left, r.right]; });
  const across = new Set([...h.querySelector('.rc-grid').children].map((g) => Math.round(g.getBoundingClientRect().left))).size;
  return {broken, over, parts, across, wide: document.documentElement.scrollWidth > innerWidth + 1};
}"""

#: A small phone, a phone, an iPad upright, a laptop: how many groups side by side.
ACROSS = {360: 1, 390: 1, 820: 2, 1366: 3}


def test_in_a_browser_no_clubs_name_breaks_and_the_final_is_between_its_two_sides():
    import os
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("skip: set QB_BROWSER_TESTS=1")
        return
    from playwright.sync_api import sync_playwright
    import rendercheck
    payloads = {"groups": _built(through="2026-11-07", today="2026-11-08"), "knockouts": _built()}
    srv, port = rendercheck._serve()
    got, errs = {}, []
    try:
        with sync_playwright() as pw:
            kw = {"args": ["--no-sandbox", "--disable-dev-shm-usage"]}
            if os.path.exists("/opt/pw-browsers/chromium"):
                kw["executable_path"] = "/opt/pw-browsers/chromium"
            browser = pw.chromium.launch(**kw)
            try:
                page = browser.new_context(service_workers="block", reduced_motion="reduce").new_page()
                page.on("pageerror", lambda e: errs.append(str(e)))
                page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                page.route("**/api/**", lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                page.add_init_script("try{localStorage.setItem('qb_intro_v1','1');localStorage.setItem('qb.tour','done');}catch(e){}")
                page.goto(f"http://127.0.0.1:{port}/index.html?sport=nba#race", wait_until="load")
                page.wait_for_function("typeof cupHTML === 'function' && document.querySelector('#race-body')", timeout=15000)
                page.wait_for_timeout(700)               # the page's own first draw, then ours
                for width in ACROSS:
                    page.set_viewport_size({"width": width, "height": 900})
                    page.wait_for_timeout(120)
                    for what, payload in payloads.items():
                        got[(what, width)] = page.evaluate(LAYOUT, payload)
            finally:
                browser.close()
    finally:
        srv.shutdown()
    assert not errs, errs
    for (what, width), g in got.items():
        assert not g["wide"], (what, width, "the page scrolls sideways")
        assert not g["broken"] and not g["over"], (what, width, g["broken"], g["over"])
        assert g["across"] == ACROSS[width], (what, width, g["across"])
        east, final, west = g["parts"]
        if width < 1000:
            assert east[1] <= final[0] + 1 and final[1] <= west[0] + 1, (what, width, "East, the final, West, top to bottom", g["parts"])
        else:
            assert east[3] <= final[2] + 1 and final[3] <= west[2] + 1, (what, width, "East, the final, West, left to right", g["parts"])


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print(f"  ok  {name}")
    print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
