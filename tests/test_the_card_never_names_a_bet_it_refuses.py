"""A Pick of the Day card that says NO BET does not then name a bet.

Ethan, 2026-09-16, reading the MLB card in a screenshot: "I see that
we're showing a pick, but then we're also saying don't bet the pick. So
if we shouldn't be betting a pick, why are we displaying one? ... if
that's a good pick, then we need to say to bet it, not to not bet it."

THE FIRST ANSWER WAS TO LOWER THE BAR SO A PICK EXISTED, and it was
wrong — measurably. `potd_backtest --sweep-ev` over the stored MLB
closes is flat from a 0% EV floor through 2.0%, and the bar binding on
the days that produced nothing is the same at every setting: the gap is
too big to trust. Moving the floor buys no picks. That part has held
across every run.

THE SECOND ARGUMENT DID NOT SURVIVE, and this file deliberately does not
rest on it. An earlier draft said the leans that ceiling excludes had
settled −23.1% over 12 bets, so showing them was the expensive choice.
Ethan re-ran the same replay later the same day, with more days settled,
and that band read +20.5% over 11 bets — every lean band positive. Two
readings of one replay, opposite in sign, on about a dozen bets: that is
noise wearing a number, not a finding, and none of the assertions below
depend on which way it lands.

The card changed anyway, because the reason is not an ROI claim: a page
that names a bet, its price and its book under a banner reading NO BET
is arguing with itself whatever that bet goes on to do. This file is the thing that keeps it
changed, and it RUNS THE RENDERER rather than reading its source — a
grep for "A lean, not the Pick of the Day" is satisfied by a card that
prints the team, the price and the book directly above that sentence,
which is exactly the card Ethan was complaining about.

Run directly: `python3 tests/test_the_card_never_names_a_bet_it_refuses.py`
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "web" / "js" / "app.js").read_text()


def _fn(name):
    """One top-level function, `async` prefix included."""
    i = APP.index(f"function {name}(")
    if APP[max(0, i - 6):i] == "async ":
        i -= 6
    j = APP.index("\n}\n", i)
    return APP[i:j + 3]


def render(payload, sport="mlb", top=None):
    """`renderPickOfTheDay` in node against the real source.

    THE PIECES UNDER TEST ARE THE REAL ONES — the card, the call strip,
    the live strip and the cross-league line all come out of app.js.
    Only the page furniture around them is stubbed, because a stub of
    the thing being tested tests the stub.

    Returns ``(card html, top-pick html)``.
    """
    js = f"""
    const MINUS = "\\u2212";
    const SPORT_META = {{ mlb: {{ name: "MLB" }}, nfl: {{ name: "NFL" }} }};
    const state = {{ sport: {json.dumps(sport)}, view: "recommended",
                    data: {json.dumps(payload)} }};
    {_fn("escapeHtml")}
    const escapeAttr = escapeHtml;
    const icon = () => "";
    const iconMark = () => "";
    const american = (o) => (o > 0 ? `+${{o}}` : `\\u2212${{Math.abs(o)}}`);
    const teamName = (t) => String(t || "");
    const betMark = () => "";
    const betItHTML = () => "";   // the Bet it sheet is tests/test_bet_it.py's; this harness tests the words
    const ridingAttrs = () => "";
    const liveTrackerRows = (r) => r;
    // v3 (2026-09-22): the card is drawn on its venue render; the art
    // helpers are the page's, stubbed here — this harness tests the
    // words, not the picture.
    const VENUE_FAMILY = {{ mlb: "baseball", nfl: "football" }};
    const activeTeams = () => ({{}});
    const venueSrc = (s) => s;
    const venueVariant = () => "steel";
    {_fn("absoluteSrc")}
    {_fn("potdLiveRow")}
    {_fn("potdLiveStrip")}
    // whether the pick's game has started (7 December 2026: no Bet it once it has): the real ones, read off the
    // scoreboard and the pick's own kickoff; these cards' picks carry neither, so none has started
    const _liveAll = {{ all: [] }};
    {_fn("zonedInstant")}
    {_fn("gameStartMs")}
    {_fn("fastReads")}
    {_fn("spoiledG")}
    {_fn("potdPhase")}
    {_fn("potdDoneStrip")}
    {_fn("potdCallStrip")}
    {APP[APP.index("const POTD_BALL = "):APP.index(chr(10), APP.index("const POTD_BALL = "))]}
    {_fn("potdBallArt")}
    {_fn("potdVenueArt")}
    const _top = {json.dumps(top)};
    async function loadTopPickOnce() {{ return _top || {{}}; }}
    async function loadRecordOnce() {{ return {{}}; }}
    const _els = {{}};
    const document = {{ getElementById: (id) => _els[id] || null }};
    for (const id of ["potd-zone", "potd-top-pick", "potd-record"]) {{
      _els[id] = {{ innerHTML: "", textContent: "", querySelector: () => null }};
    }}
    // The card's two word helpers (the top pick's line, a carried pick's note in the reader's clock).
    const tzTime = (t) => new Date(t).toISOString().slice(11, 16);
    {_fn("topPickWords")}
    {_fn("potdCarriedWords")}
    {_fn("renderDayTopPick")}
    const teamNameIn = (sp, t) => teamName(t);
    {_fn("potdBetText")}
    {APP[APP.index("const POTD_ALL = "):APP.index(chr(10), APP.index("const POTD_ALL = "))]}
    {_fn("renderPickOfTheDay")}
    renderPickOfTheDay().then(() => console.log(JSON.stringify(
      [_els["potd-zone"].innerHTML, _els["potd-top-pick"].innerHTML])));
    """
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


# The bet a refused card used to advertise. Everything about it is
# distinctive enough to find in the HTML: the team, the price, the book.
LEAN_ROW = {"below_bar": "the gap is too big to trust",
            "market": "moneyline", "player": "LAD", "team": "LAD",
            "opponent": "SDP", "odds": -130, "book": "DraftKings",
            "fair_prob": 0.59, "price_implied": 0.565, "ev_units": 0.05,
            "payout_units": 0.77, "evidence": "sharp"}


def _payload(row, call):
    return {"pick_of_the_day": {
        "band": [-250, 190], "pick": row,
        "verdict": ({"call": "no bet", "stake": 0.0,
                     "why": row.get("below_bar") or "no pick today"}
                    if call == "no bet"
                    else {"call": "bet", "stake": 1.0, "why": "",
                          "book": row.get("book"), "odds": row.get("odds")})}}


def test_a_refused_day_names_no_team_no_price_and_no_book():
    """The whole complaint, as one assertion per thing he could act on."""
    card, _ = render(_payload(LEAN_ROW, "no bet"))
    assert "NO BET" in card, card
    for thing in ("LAD", "DraftKings", "130", "0.77"):
        assert thing not in card, (
            f"a NO BET card is still advertising {thing!r} — this is the "
            f"card Ethan read as the page arguing with itself:\n{card}")


def test_a_refused_day_still_says_why_and_what_to_do_with_the_day():
    card, _ = render(_payload(LEAN_ROW, "no bet"))
    assert "the gap is too big to trust" in card, \
        "the reader is told there is no bet and not told why"
    assert "board below" in card, \
        "nothing points the reader at the thing that IS on the page"


def test_the_reason_is_given_once_not_twice():
    """The strip carries it. A sentence repeating it word for word reads
    as two separate findings that happen to match."""
    card, _ = render(_payload(LEAN_ROW, "no bet"))
    assert card.count("the gap is too big to trust") == 1, card


def test_a_day_that_cleared_still_draws_the_whole_bet():
    """The other half, and the one a careless fix breaks: if the guard
    is wrong in the other direction the product disappears."""
    row = dict(LEAN_ROW, below_bar="")
    card, _ = render(_payload(row, "bet"))
    assert "BET 1 unit" in card
    for thing in ("LAD Moneyline", "DraftKings", "−130",
                  "pays 0.77u", "59%", "priced between"):
        assert thing in card, f"a qualifying pick lost {thing!r}:\n{card}"


def test_a_board_with_no_card_at_all_still_writes_nothing():
    """The fold cost this zone was granted (tests/test_board_order.py)."""
    card, _ = render({})
    assert card == "", card


def test_a_refused_league_hands_the_day_to_a_league_that_cleared():
    """WHAT FILLS THE HOLE. A blank card is honest and useless; the
    cross-league file already holds a bet a reader can actually place."""
    _, top = render(_payload(LEAN_ROW, "no bet"),
                    top={"sport": "nfl", "runners_up": [],
                         "pick": {"market": "moneyline", "player": "KC",
                                  "team": "KC", "odds": -120}})
    assert "NFL" in top and "KC Moneyline" in top, top
    assert "open it" in top, "the reader cannot get to it"


def test_the_cross_league_line_obeys_the_same_rule():
    """`potd.day_top_pick` hands back the strongest LEAN when no league
    cleared, so this line used to read "Today's strongest lean, across
    every league is in the NFL: KC Moneyline -120 - a lean, not a pick".
    That is the same bet-under-a-refusal, in smaller type."""
    _, top = render(_payload(LEAN_ROW, "no bet"),
                    top={"sport": "nfl", "census": {"the gap is too big to trust": 4},
                         "pick": {"below_bar": "the gap is too big to trust",
                                  "market": "moneyline", "player": "KC",
                                  "team": "KC", "odds": -120}})
    assert "Nothing cleared the bar in any league today" in top, top
    for thing in ("KC", "120", "open it"):
        assert thing not in top, f"the lean is still named: {thing!r}\n{top}"


def test_the_cross_league_line_never_contradicts_a_bet_on_the_card():
    """Ethan, 2026-09-16, screenshot: the NFL card read "BET 1 unit ·
    Bills OVER 4.5 spread" and the line under it read "Nothing cleared
    the bar in any league today". Both were rendered by this file, six
    inches apart, in the same pass."""
    row = dict(LEAN_ROW, below_bar="")
    _, top = render(_payload(row, "bet"),
                    top={"sport": "nfl", "pick": None,
                         "leagues_seen": 3, "leagues_expected": 5,
                         "census": {"cfb: no pick on the board": 1,
                                    "nba: no pick on the board": 1,
                                    "wnba: no pick on the board": 1}})
    assert "Nothing cleared" not in top, top
    assert top.strip() == "", top


def test_a_partial_census_does_not_speak_for_every_league():
    """`leagues_seen` under `leagues_expected` means a league was
    dropped before the census saw it. The sentence has to shrink to what
    was actually read — even on a day this league has no pick either."""
    _, top = render(_payload(LEAN_ROW, "no bet"),
                    top={"sport": "nfl", "pick": None,
                         "leagues_seen": 3, "leagues_expected": 5,
                         "census": {"cfb: no pick on the board": 1}})
    assert "in any league" not in top, top
    assert "3 leagues we could read" in top, top


def test_a_complete_census_still_says_any_league():
    """The ordinary case has to keep its plain sentence, or the guard
    has made every day read like a malfunction."""
    _, top = render(_payload(LEAN_ROW, "no bet"),
                    top={"sport": "nfl", "pick": None,
                         "leagues_seen": 5, "leagues_expected": 5,
                         "census": {"cfb: no pick on the board": 1}})
    assert "Nothing cleared the bar in any league today" in top, top


def test_an_old_file_without_the_counts_is_not_called_partial():
    """A `day_top_pick.json` written before `leagues_expected` shipped
    carries neither number. Reading a missing field as "partial" would
    reword the line on every box until the next full cycle."""
    _, top = render(_payload(LEAN_ROW, "no bet"),
                    top={"sport": "nfl", "pick": None,
                         "census": {"cfb: no pick on the board": 1}})
    assert "Nothing cleared the bar in any league today" in top, top


def test_no_card_state_promises_a_certainty():
    """The banned list, asked of the RENDERED output rather than the
    source, because that is where a promise would reach a reader."""
    banned = ("guarantee", "lock of the day", "sure thing", "risk-free",
              "can't lose", "cannot lose")
    states = [_payload(LEAN_ROW, "no bet"),
              _payload(dict(LEAN_ROW, below_bar=""), "bet"), {}]
    for payload in states:
        for html in render(payload):
            low = html.lower()
            for word in banned:
                assert word not in low, f"{word!r} reached the page: {html}"


def test_one_other_league_is_not_one_other_league_pick():
    """Found by reading the output of the test above it: the possessive
    was built by appending an apostrophe to a word that only sometimes
    took an s, so a single runner-up read "it beat 1 other league' pick"."""
    _, top = render(_payload(dict(LEAN_ROW, below_bar=""), "bet"),
                    top={"sport": "mlb", "runners_up": [1],
                         "pick": dict(LEAN_ROW, below_bar="")})
    assert "one other league’s pick" in top, top
    _, many = render(_payload(dict(LEAN_ROW, below_bar=""), "bet"),
                     top={"sport": "mlb", "runners_up": [1, 2],
                          "pick": dict(LEAN_ROW, below_bar="")})
    assert "2 other leagues’ picks" in many, many


if __name__ == "__main__":
    fails = ran = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn(); ran += 1; print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1; print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1; print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
