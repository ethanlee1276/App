"""The year, honestly (30 December 2026): one card on the Record page, from New Year's Eve to 10 January.

It stands behind a switch in web/js/record.js (YEAR_CARD), off until the owner has read it; these tests turn it on and off
themselves, so putting it on needs no change here. What they hold:

  * off, the page has none of it; on, it shows from 31 December to 10 January by the reader's own calendar, then folds;
  * January moves no number of it, and a last night still being graded is not told yet;
  * the worst night is told first, at the same size and in the same words as the best, on the card and in the picture;
  * no parlay count has units beside it, and the card says why;
  * the runs of nights, the leagues and the single picks are added up from the file's own days;
  * a reader's own bets are shown only to them: nothing without a settled one, and never in the picture;
  * a file from before this update, or with no calendar, says less and never something made up.

    python3 tests/test_the_year_is_told_with_its_losses.py            (QB_BROWSER_TESTS=1 for the page itself)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_JS = {k: (ROOT / "web" / "js" / f"{k}.js").read_text(encoding="utf-8") for k in ("app", "record")}
SWITCH = re.compile(r"^const YEAR_CARD = (?:true|false);$", re.M)
NOON = "2026-12-31T17:00:00Z"                      # New Year's Eve, noon in the East
#: What the page hands the card, in the page's own words: the two calendars are in the Record page's file alone.
HANDED = re.search(r"^  (const year = \{ d, .*\};)$", _JS["record"][_JS["record"].index("async function renderRecord("):], re.M).group(1)


def _js(src, *names):
    """The named functions and constants of a page file, as they are written there."""
    out = []
    for name in names:
        at = re.search(rf"^(?:async )?(?:function|const) {name}\b", _JS[src], re.M)
        assert at, f"{src}.js has no {name}"
        block = _JS[src][at.start():_JS[src].index("\n", at.start())].endswith("{")
        stop = "\n}\n" if block else ";\n"
        out.append(_JS[src][at.start():_JS[src].index(stop, at.start()) + len(stop)])
    return "".join(out)


def _switched(js, on=True):
    assert len(SWITCH.findall(js)) == 1, "the card's switch is one constant in record.js"
    return SWITCH.sub(f"const YEAR_CARD = {'true' if on else 'false'};", js)


def _page(expr, on=True, zone="America/New_York", chosen="", bets=(), **given):
    """``expr`` on the page's own functions in node, on a clock in ``zone`` (``chosen``: the Times setting), or None."""
    if not shutil.which("node"):
        print("      (skipped: node is not installed here)")
        return None
    year = "/* THE YEAR, HONESTLY" + _switched(_JS["record"], on).split("/* THE YEAR, HONESTLY", 1)[1]
    js = f"""const settings = () => ({{ tz: "{chosen}" }}), MINUS = "\u2212", MYBETS_KEY = "mine", tfToast = () => {{}};
      const localStorage = {{ getItem: () => JSON.stringify({json.dumps(list(bets))}) }};
      const pen = {{ font: "", fillStyle: "", textAlign: "left", words: [], boxes: [],
        fillText(t, x, y) {{ this.words.push({{ t, x, y, font: this.font, ink: this.fillStyle, align: this.textAlign }}); }},
        roundRect(...b) {{ this.boxes.push(b); }}, createRadialGradient: () => ({{ addColorStop() {{}} }}), createLinearGradient: () => ({{ addColorStop() {{}} }}) }};
      for (const k of ["beginPath", "moveTo", "lineTo", "arcTo", "closePath", "stroke", "fill", "fillRect", "strokeRect"]) pen[k] = () => {{}};
      const document = {{ createElement: () => ({{ getContext: () => pen }}) }};
      """ + _js("app", "escapeHtml", "pluralWord", "plural", "etToday", "tzOpts", "mbLoad", "mbDecimal", "mbProfit", "mbMoney", "CARD_W",
                "cardFont", "cardSerif", "CARD_INK", "CARD_GOOD", "_cardRR", "cardStage") \
        + _js("record", "recNightWaits", "REC_NIGHTS_SHOWN", "recLg") + year + f"const yearOf = (d) => {{ {HANDED} return year; }};" \
        + "".join(f"const {k} = {json.dumps(v)};\n" for k, v in given.items()) + f"console.log(JSON.stringify({expr}));"
    out = subprocess.run(["node", "-"], input=js, capture_output=True, text=True, timeout=60, env=dict(os.environ, TZ=zone))
    assert out.returncode == 0, out.stderr[-800:]
    return json.loads(out.stdout)


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).replace(" .", ".").strip()


def _night(date, n, w, said, long=0.2, open=0, picks=(10, 6, 4, -0.3)):
    p = {"date": date, "n": n + picks[0], "w": w + picks[1], "l": n - w + picks[2], "day_u": -9.9,
         "be_sum": 0.6582 * (picks[1] + picks[2]), "be_n": picks[1] + picks[2],
         "parts": {"picks": dict(zip("nwlu", picks)), "parlays": {"n": n - 5, "w": w, "l": n - w - 5, "u": 41.5}, "sgpx": {"n": 5, "w": 0, "l": 5, "u": -5}},
         "night": {"n": n, "w": w, "said": said, "long": long, "open": open}}
    if n >= 20:
        p["night"].update(lo=int(said * .7), hi=int(said * 1.4))
    return p


#: Nights of December and two of January, which would be the best night, the longest shot and the longest run if they counted.
NIGHTS = [_night("2026-12-01", 40, 10, 14.0), _night("2026-12-02", 40, 12, 14.0), _night("2026-12-03", 100, 50, 30.2),
          _night("2026-12-04", 40, 20, 14.0, long=0.034), _night("2026-12-05", 40, 15, 14.0), _night("2026-12-06", 180, 31, 56.95),
          _night("2026-12-07", 10, 0, 6.0), _night("2026-12-08", 50, 11, 17.0), _night("2026-12-09", 50, 12, 17.0),
          _night("2026-12-30", 60, 20, 18.0)]
JANUARY = [_night("2027-01-01", 100, 95, 20.0, long=0.004)] + [_night(f"2027-01-0{d}", 90, 60, 20.0) for d in range(2, 8)]


def _record(nights=NIGHTS, extra=()):
    # Hockey landed the most and is still the furthest under what we said; college basketball has too few to be either.
    lg = {"nba": [NIGHTS[2]], "nhl": [NIGHTS[5], _night("2026-12-08", 120, 40, 48.0)], "cbb": [_night("2026-12-02", 40, 1, 14.0)]}
    curve = [{"date": "2026-08-06", "n": 10, "w": 6, "l": 4, "day_u": 1.5, "be_sum": 5.5, "be_n": 10},
             {"date": "2026-W01", "n": 2, "w": 1, "l": 1, "day_u": -0.4, "be_sum": 1.1, "be_n": 2},
             {"date": "2027-01-02", "n": 50, "w": 0, "l": 50, "day_u": -50, "be_sum": 25, "be_n": 50}]
    return {"record_epoch": "2026-08-06", "all_time": {"hidden_settled": 241, "benched_settled": 69, "overall": {"net_units": 49.08}},
            "edge": {"overall": {"net_units": 75.75}}, "overall": {"settled": 62, "wins": 7, "losses": 55, "rule": "v4"},
            "report_calendar": {"all": {"days": list(nights) + list(extra)}, **{k: {"days": v + ([dict(extra[0])] if extra else [])} for k, v in lg.items()}},
            "curve": curve, "report": {"wins": 60, "losses": 40, "breakeven": 0.51},
            "likely_calendar": {"all": {"days": [{"date": "2026-09-01", "n": 100, "w": 62, "l": 38, "day_u": -2.14},
                                                 {"date": "2027-01-03", "n": 90, "w": 90, "l": 0, "day_u": 70}]}},
            "pooled": {"curve": [{"date": "2026-09-01", "be_sum": 68.7, "be_n": 110}, {"date": "2027-01-03", "be_sum": 9, "be_n": 90}],
                       "edge_curve": [{"date": "2026-09-01", "be_sum": 5.5, "be_n": 10}]},
            "potd": {"wins": 63, "losses": 57, "breakeven": 0.5752, "net_units": -9.64}}


def _card(now=NOON, **k):
    k.setdefault("d", _record())
    return _page(f'recYearHTML(yearOf(d), Date.parse("{now}"))', **k)


def test_it_shows_on_its_own_dates_by_the_readers_calendar_and_only_with_the_switch():
    if _card(on=False) is None:
        return
    both = "[recYearHTML(yearOf(d), Date.parse(at)), recYearHTML(yearOf(d), Date.parse(at), true)].map((h) => h.slice(0, 26))"
    at = lambda when, **k: _page(both, d=_record(), at=when, **k)                                     # noqa: E731
    for when in ("2026-12-30T17:00:00Z", NOON, "2027-01-05T17:00:00Z", "2027-03-01T17:00:00Z"):
        assert at(when, on=False) == ["", ""], f"switched off, nothing on {when}"
    card, fold, none = ["<section class=\"ry-card\" a", ""], ["", "<details class=\"ry-card\"><"], ["", ""]
    assert at("2026-12-31T04:59:00Z") == none and at("2026-12-31T05:00:00Z") == card, "from midnight where the reader is"
    assert at("2027-01-11T04:59:00Z") == card and at("2027-01-11T05:00:00Z") == fold, "10 January is its last day"
    assert at("2026-12-30T16:00:00Z", zone="Asia/Tokyo") == card, "it is New Year's Eve in Tokyo"
    assert at("2026-12-31T06:00:00Z", zone="America/Los_Angeles") == none, "and still the 30th in Los Angeles"
    assert at("2026-12-30T16:00:00Z", chosen="Asia/Tokyo") == card, "the zone chosen in Settings is the reader's"


def test_the_worst_night_comes_first_and_is_as_large_as_the_best():
    html = _card()
    if html is None:
        return
    tiles = re.findall(r'<button type="button" class="([^"]*)" data-rc-last="report" data-date="([^"]*)"><i>([^<]*)</i><b class="(\w+)">(.*?)</button>', html)
    assert [(day, name, tone) for _, day, name, tone, _ in tiles] == [("2026-12-06", "Worst night", "neg"), ("2026-12-03", "Best night", "pos")], tiles
    assert {cls for cls, *_ in tiles} == {"ry-night"}, "nothing sets one above the other"
    said = _text(html)
    assert "Worst night 31 of 180 parlays landed. We had said about 57. Sunday, December 6 See that day" in said, said
    assert "Best night 50 of 100 parlays landed. We had said about 30. Thursday, December 3 See that day" in said, said
    # A night of ten parlays has no normal range, so it is neither the worst night nor part of a run (see the counts below).
    assert not re.search(r"\b0 of 10\b", said) and said.startswith("2026, honestly August 6 to December 30. The bad nights are as large as the good ones."), said


def test_january_moves_nothing_and_a_night_still_being_graded_waits():
    if _card() is None:
        return
    then = "2027-01-09T17:00:00Z"
    was, now = _card(then), _card(then, d=_record(extra=JANUARY))
    assert was and was == now, "a day of January counted in the year"
    eve = lambda left: _record(NIGHTS + [_night("2026-12-31", 44, 2, 15.0, open=left)])               # noqa: E731
    at = "2027-01-01T14:00:00Z"
    waits, told = _text(_card(at, d=eve(9))), _text(_card(at, d=eve(0)))
    assert "August 6 to December 30." in waits and "193 of 654" not in waits, waits
    assert "August 6 to December 31." in told and "183 of 654 parlays landed, December 1 to 31." in told, told
    late = _text(_card("2027-01-04T14:00:00Z", d=eve(9)))
    assert "183 of 654 parlays landed, December 1 to 31." in late, "a game put off does not keep the last night out for good"
    # The 31st itself is never told while it is being played, whatever has been graded of it.
    assert "to December 30." in _text(_card("2026-12-31T23:00:00Z", d=eve(0)))
    bare = {"date": "2026-12-31", "n": 4, "w": 1, "l": 3, "day_u": -0.2}
    assert "to December 30." in _text(_card(at, d=_record(NIGHTS + [bare]))), "a night with none of its parlays graded yet"
    assert "to December 31." in _text(_card("2027-01-02T14:00:00Z", d=_record(NIGHTS + [bare]))), "a day later it had none"


def test_the_counts_are_the_files_own_days_added_up():
    said = _card()
    if said is None:
        return
    said = _text(said)
    for line in ("181 of 610 parlays landed, December 1 to 30. The chances we posted said about 201.",
                 "In a row: 3 nights under what we said, December 6 to 9, and 3 over it, December 3 to 5.",
                 "Best league for our parlays: NBA, 50 of 100 landed, we had said about 30. Worst: NHL, 71 of 300 landed, we had said about 105.",
                 "The longest shot that landed: 3 in 100 by our own chance, December 4. See that day",
                 "Game report picks 60.0% 65.8% \u22123.0", "Staked picks 58.3% 55.0% +1.1", "Most Likely 62.0% 63.2% \u22122.1",
                 "Pick of the Day, to date 52.5% 57.5% \u22129.6",
                 "This record starts on August 6. The 241 picks before that lost 26.7 units and are not counted here. "
                 "Neither are 69 from a league whose model is being rebuilt."):
        assert line in said, (line, said)
    # A file from before the days said what their prices needed (engine/ledger.report_calendar) has a dash there, never a guess.
    rec = _record([{k: v for k, v in p.items() if k not in ("be_sum", "be_n")} for p in NIGHTS])
    assert "Game report picks 60.0% \u2014 \u22123.0" in _text(_card(d=rec))
    rec = _record()
    rec["all_time"] = {"hidden_settled": 1}
    assert "The 1 pick before that is not counted here. What we had wrong" in _text(_card(d=rec)), "no units where the file has none"
    # Pick of the Day has no days in the file either, so it leaves when the card folds.
    fold = _text(_page('recYearHTML(yearOf(d), Date.parse("2027-02-01T17:00:00Z"), true)', d=_record()))
    assert "Most Likely 62.0%" in fold and "Pick of the Day" not in fold, fold


def test_no_parlay_count_has_units_beside_it_and_the_card_says_why():
    said = _card()
    if said is None:
        return
    said = _text(said)
    parlays, rest = said.split("Single picks", 1)
    assert "unit" not in parlays.lower() and not re.search(r"\d(?:\.\d+)?u\b|[+\u2212]\d", parlays), parlays
    assert "Why no units for parlays: what a parlay pays depends on your book, and most of ours pay less there than the price we say to take. " \
           "So this counts the ones that landed." in rest, rest
    assert "\u2014" not in said and "\u2013" not in said, "no long dashes in the words"
    for word in ("next year", "2027", "due", "guarantee", "bet more", "$"):
        assert word not in said.lower(), word


def test_what_we_had_wrong_is_three_dated_lines_with_the_numbers_of_the_day():
    lines = _page("REC_YEAR_WRONG")
    if lines is None:
        return
    assert len(lines) == 3 and all(re.search(r" Fixed December (28|29)\.$", x) and "\u2014" not in x for x in lines), lines
    assert "Seattle read 100% and should have read 94%" in lines[0]
    assert all(n in lines[1] for n in ("9,273", "749", "5,413", "3,817"))
    assert "because we mistook an easier number for a line that had moved our way" in lines[1], "\"took a number\" is a bet here"
    # The straight line against the measured power (engine/touchdowns, 29 December): 22.6 points an average team, power 1.34.
    assert f"about {round(100 * ((22.6 / 15) ** 0.34 - 1))}% too many from one expected to score 15 points" in lines[2]
    said = _text(_card())
    assert all(x in said for x in lines), "each word for word on the card"


MINE = [{"date": "2026-11-02", "result": "win", "stake": 20, "odds": 150}, {"date": "2026-12-01", "result": "loss", "stake": 77.13, "odds": -110},
        {"date": "2026-12-05", "result": "loss", "stake": 11, "odds": -110}, {"date": "2025-12-30", "result": "loss", "stake": 500, "odds": -110},
        {"date": "2027-01-01", "result": "win", "stake": 900, "odds": 100}, {"date": "2026-12-30", "result": "pending", "stake": 40, "odds": 100}]


def test_a_readers_own_year_is_theirs_alone():
    html = _card(bets=MINE)
    if html is None:
        return
    said = _text(html)
    assert "Your own 2026 From My Bets on this device: 1 won, 2 lost. Down $58.13. Only you see this. It is not in the picture." in said, said
    assert "Your own" not in _text(_card()) and "Your own" not in _text(_card(bets=MINE[3:])), "nothing without a settled bet of the year"
    level = [{"date": "2026-11-02", "result": "push", "stake": 20, "odds": 150}]
    assert "0 won, 0 lost, 1 pushed. Level." in _text(_card(bets=level))
    assert "1 won, 0 lost. Only you see this." in _text(_card(bets=[{"date": "2026-11-02", "result": "win"}])), "no money said of a bet with no stake"
    pen = _page("(recYearCanvas(recYearSums(yearOf(d), Date.parse(at))), pen)", d=_record(), at=NOON, bets=MINE)
    assert pen["words"] and not [w["t"] for w in pen["words"] if "$" in w["t"] or "58" in w["t"] or "won" in w["t"] or "My Bets" in w["t"]], pen["words"]


def test_the_pictures_two_halves_are_one_size_with_the_worst_on_the_left():
    pen = _page("(recYearCanvas(recYearSums(yearOf(d), Date.parse(at))), pen)", d=_record(), at=NOON)
    if pen is None:
        return
    left, right = pen["boxes"]
    assert left[1:4] == right[1:4] and left[0] < right[0] and left[0] + left[2] <= right[0] and right[0] + right[2] <= 1200, pen["boxes"]
    half = lambda b: [w for w in pen["words"] if b[0] <= w["x"] <= b[0] + b[2] and b[1] < w["y"] < b[1] + b[3]]    # noqa: E731
    a, z = half(left), half(right)
    assert [w["t"] for w in a] == ["Worst night", "Sunday, December 6", "31 of 180", "parlays landed", "We had said about 57."], a
    assert [w["t"] for w in z] == ["Best night", "Thursday, December 3", "50 of 100", "parlays landed", "We had said about 30."], z
    assert [(w["y"], w["font"], w["align"], w["x"] - left[0]) for w in a] == [(w["y"], w["font"], w["align"], w["x"] - right[0]) for w in z]
    rest = [w["t"] for w in pen["words"] if w not in a + z]
    assert rest == ["2026, honestly", "Our worst night, as large as our best.", "All of them: 181 of 610 landed. We had said about 201.",
                    "December 1 to 30 \u00b7 posted before the games, graded in public", "qellysbook.com"], rest


def test_an_older_file_says_less_and_makes_nothing_up():
    if _card() is None:
        return
    old = _record([{k: v for k, v in p.items() if k != "night"} for p in NIGHTS])
    for cal in old["report_calendar"].values():
        cal["days"] = [{k: v for k, v in p.items() if k != "night"} for p in cal["days"]]
    said = _text(_card("2027-01-02T17:00:00Z", d=old))
    assert "181 of 610 parlays landed, December 1 to 30." in said and "had said" not in said and "posted said" not in said, said
    assert not re.search(r"Worst|Best|In a row|longest shot|Share the picture|NaN|undefined|null", said), said
    rec = _record()
    for gone in ("report", "pooled", "likely_calendar", "potd", "all_time", "curve", "record_epoch", "overall"):
        rec.pop(gone)
        said = _text(_card(d=rec))
        assert "31 of 180" in said and not re.search(r"NaN|undefined|null|Invalid", said), (gone, said)
    for d in ({}, {"report_calendar": {}}, {"report_calendar": {"all": {"days": []}}}, _record(JANUARY)):
        assert _page('[recYearHTML(yearOf(d), Date.parse(at)), recYearHTML(yearOf(d), Date.parse(at), true)]', d=d, at="2027-01-09T17:00:00Z") == ["", ""], d
    few = _text(_card(d=_record(NIGHTS[:3] + NIGHTS[6:7])))
    assert "Worst night" not in few and "72 of 190 parlays landed" in few, "four nights have no best and worst to tell"


def test_in_a_browser_its_doors_open_and_the_picture_comes_out():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        print("      (skipped: set QB_BROWSER_TESTS=1)")
        return
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("      (skipped: no Playwright)")
        return
    import rendercheck
    rec = _record()
    rec["overall"].update(net_units=1.1, units_staked=30, roi=0.03, win_rate=0.58, breakeven=0.55, open=0, pushes=0)
    srv, port = rendercheck._serve()
    # One argument each: a handler that could take two is handed the request as its second.
    said = lambda body, kind="application/json": lambda r: r.fulfill(status=200, content_type=kind, body=body)       # noqa: E731
    see = "() => ({ cards: document.querySelectorAll('.ry-card').length, wide: document.documentElement.scrollWidth - innerWidth })"
    # each of the two nights: where its tile starts, how wide it is, and whether its number stays inside it
    two = ("() => [...document.querySelectorAll('.ry-night')].map((n) => { const r = n.getBoundingClientRect(), t = document.createRange();"
           " t.selectNodeContents(n.querySelector('b')); return [Math.round(r.y), Math.round(r.width), t.getBoundingClientRect().right <= r.right]; })")
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"])
            try:
                for w, on in ((320, True), (1280, True), (390, False)):
                    ctx = browser.new_context(viewport={"width": w, "height": 800}, is_mobile=w < 700, has_touch=w < 700, service_workers="block",
                                              timezone_id="America/New_York", accept_downloads=True)
                    page, wrong = ctx.new_page(), []
                    page.on("pageerror", lambda e: wrong.append(str(e)[:200]))
                    page.add_init_script("try { localStorage.setItem('qb-seen-intro', '1'); localStorage.setItem('qb_intro_v1', '1');"
                                         " localStorage.setItem('qb.tour', 'done'); } catch (e) {}")
                    page.route(lambda u: not u.startswith(f"http://127.0.0.1:{port}/"), lambda r: r.abort())
                    page.route("**/api/**", said("{}"))
                    page.route("**/api/billing/status*", said('{"paywall": false, "account_wall": false, "entitled": true}'))
                    page.route("**/data/record.json*", said(json.dumps(rec)))
                    page.route("**/js/record.js*", said(_switched(_JS["record"], on), "text/javascript; charset=utf-8"))
                    page.clock.set_fixed_time(NOON)
                    page.goto(f"http://127.0.0.1:{port}/index.html#record", wait_until="load")
                    page.wait_for_function("() => document.querySelector('#record-body .rec-stamp')", timeout=20000)
                    got = page.evaluate(see)
                    assert got == {"cards": 1 if on else 0, "wide": 0}, (w, on, got)
                    if on:
                        small = page.evaluate("() => [...document.querySelectorAll('.ry-card button')].map((b) => [b.className, Math.round(b.getBoundingClientRect().height)]).filter((x) => x[1] < 40)")
                        assert not small, (w, small)
                        with page.expect_download(timeout=20000) as took:
                            page.locator("[data-ry-share]").click()
                        png = Path(took.value.path()).read_bytes()
                        size = [int.from_bytes(png[i:i + 4], "big") for i in (16, 20)]
                        assert took.value.suggested_filename == "qellys-2026-honestly.png" and png[:4] == b"\x89PNG" and size == [1200, 630], size
                        page.wait_for_function("() => document.querySelector('[data-ry-share]').textContent === 'Share the picture'")
                    # The day opened from the card, or from last night's tile with the card off, has its date in sight under the page's
                    # two bars: on a browser that does not hold its place while the titles above fold away (an iPhone's), and on any.
                    day = "2026-12-06" if on else page.locator('.rec-lastday [data-rc-last="report"]').get_attribute("data-date")
                    page.add_style_tag(content="* { overflow-anchor: none !important; }")
                    page.locator(".ry-night" if on else '.rec-lastday [data-rc-last="report"]').first.click()
                    page.wait_for_function("(day) => _recCalDay === day && _recCalBook === 'report' && document.getElementById('rc-day').textContent.trim()",
                                           arg=day, timeout=20000)
                    page.wait_for_timeout(500)
                    date, bars = page.evaluate("() => [document.querySelector('#rc-day h3').getBoundingClientRect().top, "
                                               "document.querySelector('#view-record .subnav-wrap').getBoundingClientRect().bottom]")
                    assert date >= bars > 64, (w, "the opened day's date is under the bars", date, bars)
                    if on:
                        (y, wide, fits), other = page.evaluate(two)
                        assert fits and other == [y, wide, True], (w, "side by side at one size", y, wide, fits, other)
                        if w == 320:         # a phone whose owner reads at twice the size: one over the other, still at one size
                            page.evaluate(rendercheck.SWEEP_TEXT_ZOOM, 2)
                            (y, wide, fits), other = page.evaluate(two)
                            assert fits and other[0] > y and other[1:] == [wide, True], (y, wide, fits, other)
                    assert not wrong, (w, wrong)
                    ctx.close()
            finally:
                browser.close()
    finally:
        srv.shutdown()


if __name__ == "__main__":
    tests = [(k, v) for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for name, fn in tests:
        fn()
        print("  ok", name)
    print(f"{len(tests)} tests passed.")
    sys.exit(0)
