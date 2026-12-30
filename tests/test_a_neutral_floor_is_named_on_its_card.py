"""A game on a neutral floor is named on its card (14 December 2026).

The owner's open iPhone Duo, the NBA Cup final on 11 December (Spurs v Celtics, Prime Video): the game's own page, off
ESPN's summary, stood it in Hinkle Fieldhouse, Indianapolis, and its card on the board beside it said "Boston". The
card wrote the home side's town under every game: the board's NBA rows carried no word of a neutral floor (college's
did, the NBA's did not), and the scoreboard's arena was not kept at all. These hold:

  * the scoreboard keeps where a game is played (engine/sources/espnhoops `venue`: the arena and its town);
  * a basketball board's game on a neutral floor carries `neutral` and that `venue` (nba_build);
  * its card names the floor and its town, or "Neutral site" when the feed did not say which; every other game still
    reads its home side's town (app.js cardVenueBits);
  * the game page's location, when the summary names no arena, reads the board's venue as words, never an object.

Run directly: `python3 tests/test_a_neutral_floor_is_named_on_its_card.py`
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
DETAIL = (ROOT / "web" / "js" / "detail.js").read_text(encoding="utf-8")
BUILD = (ROOT / "nba_build.py").read_text(encoding="utf-8")


def _event(neutral, venue):
    side = lambda ha, abbr, name: {"homeAway": ha, "score": "0",  # noqa: E731
                                   "team": {"abbreviation": abbr, "displayName": name, "id": abbr}}
    return {"id": "401", "date": "2026-12-12T01:00Z", "season": {"type": 2},
            "competitions": [{"neutralSite": neutral, "venue": venue,
                              "competitors": [side("home", "BOS", "Boston Celtics"), side("away", "SA", "San Antonio Spurs")],
                              "status": {"type": {"state": "pre", "completed": False}}}]}


def test_the_scoreboard_keeps_where_a_game_is_played():
    from engine.sources import espnhoops as H
    hinkle = {"fullName": "Hinkle Fieldhouse", "address": {"city": "Indianapolis", "state": "IN"}}
    rows = H.parse_scoreboard({"events": [_event(True, hinkle)]}, league="nba")
    assert rows and rows[0]["neutral"] is True, rows
    assert rows[0]["venue"] == {"name": "Hinkle Fieldhouse", "city": "Indianapolis", "state": "IN"}, rows[0]
    home = H.parse_scoreboard({"events": [_event(False, {"fullName": "TD Garden",
                                                          "address": {"city": "Boston"}})]}, league="nba")
    assert home[0]["neutral"] is False and home[0]["venue"] == {"name": "TD Garden", "city": "Boston"}, home[0]
    bare = H.parse_scoreboard({"events": [_event(False, None)]}, league="nba")
    assert bare[0]["venue"] == {}, bare[0]
    assert H._venue("TD Garden") == {} and H._venue({"name": "Arena"}) == {"name": "Arena"}
    # ...and the day's schedule, the rows the build reads, carries it on (its mapping names every field it keeps).
    real = H.load_day
    H.load_day = lambda date, ttl=None, league="wnba": rows  # noqa: E731
    try:
        day = H.parse_schedule_day({}, "2026-12-11", league="nba")
    finally:
        H.load_day = real
    assert day[0]["neutral"] is True and day[0]["venue"]["name"] == "Hinkle Fieldhouse", day[0]


def test_a_boards_game_on_a_neutral_floor_carries_it():
    i = BUILD.index('    out["games"] = [{"home": g["home"], "away": g["away"], "date": args.date,')
    row = BUILD[i:BUILD.index("for g in games]", i)]
    assert '**({"neutral": True} if g.get("neutral") else {}),' in row
    assert '**({"venue": dict(g["venue"])} if g.get("neutral") and g.get("venue") else {})' in row


def test_its_card_names_the_floor_and_every_other_card_its_home_town():
    node = shutil.which("node")
    i = APP.index("function cardVenueBits(")
    j = APP.index("function venueWords(")
    src = APP[i:APP.index("\n}\n", i) + 3] + APP[j:APP.index("\n}\n", j) + 3]
    assert "const venueBits = cardVenueBits(g, mlb, homeTeam).map(esc);" in APP
    if not node:
        return
    prog = src + """
      const boston = {loc: "Boston"};
      const out = {
        cup: cardVenueBits({neutral: true, venue: {name: "Hinkle Fieldhouse", city: "Indianapolis", state: "IN"}}, false, boston),
        unknown: cardVenueBits({neutral: true}, false, boston),
        home: cardVenueBits({neutral: false, venue: {name: "TD Garden", city: "Boston"}}, false, boston),
        park: cardVenueBits({park_name: "Fenway Park"}, true, boston),
        none: cardVenueBits({}, false, {}),
        bowl: cardVenueBits({neutral_site: true, venue: "SoFi Stadium"}, false, {loc: "Chicago"}),
        ownField: cardVenueBits({neutral_site: false, venue: "Soldier Field"}, false, {loc: "Chicago"}),
        words: [venueWords("TD Garden"), venueWords({name: "TD Garden", city: "Boston", state: "MA"}), venueWords(null)],
      };
      console.log(JSON.stringify(out));"""
    got = json.loads(subprocess.run([node, "-e", prog], capture_output=True, text=True, check=True).stdout)
    assert got["cup"] == ["Hinkle Fieldhouse · Indianapolis"], got
    assert got["unknown"] == ["Neutral site"], got
    assert got["home"] == ["Boston"], got
    assert got["park"] == ["Fenway Park", "Boston"], got
    assert got["none"] == [], got
    # 30 December 2026: the Super Bowl's card read "Chicago", its listed home side's town, on a wide screen.
    assert got["bowl"] == ["SoFi Stadium"] and got["ownField"] == ["Chicago"], got
    assert got["words"] == ["TD Garden", "TD Garden · Boston", ""], got


def test_the_game_pages_location_reads_the_venue_as_words():
    assert '(park.name || (typeof venueWords === "function" ? venueWords((g || {}).venue) : "") || "")' in DETAIL
    assert "(park.name || (g || {}).venue ||" not in DETAIL


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
