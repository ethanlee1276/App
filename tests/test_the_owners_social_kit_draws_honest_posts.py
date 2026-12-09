"""The owner's social kit: Instagram posts and reel covers in the cards' Night Form (docs/IDEAS.md idea 13).

9 December 2026, the audit's section 9: "POTD cards, win cards and weekly recaps rendered in Night Form for Instagram
(@Zenos_props, branded Qellys Book, signed as Zeno). Reel covers brand the series and never show the picks."
What is held here, drawn through a canvas that records every word it is given:
  * a post is 1080 x 1350 and a reel cover 1080 x 1920; every one is branded Qellys Book, signed Zeno, @Zenos_props,
    and says the site's claim and its address; every word sits inside the plate's frame;
  * the reel cover draws the series and the date and nothing of a pick, inside the middle square the grid shows;
  * the Pick of the Day post says who, the bet, the price at the book and the fairs; a team's bet is the team's;
  * a win is the record's latest night, the biggest first, its units at the price taken;
  * the week carries every book that settled a pick, the losing ones too, units first and in their colour, under the
    Record page's names, each on its own and never added up;
  * the kit sits on the owner's desk, leaves through the one export path, and never says "Ethan".

Run directly: `python3 tests/test_the_owners_social_kit_draws_honest_posts.py`
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
OWNER = (ROOT / "web" / "js" / "owner.js").read_text(encoding="utf-8")
KIT = OWNER[OWNER.index("/* THE SOCIAL KIT"):OWNER.index("function odKitHTML(")]


def _fn(name, src=APP):
    i = src.index(f"function {name}(")
    return src[i:src.index("\n}\n", i) + 3]


def _const(name, src=APP):
    i = src.index(f"const {name} ")
    return src[i:src.index(";\n", i) + 2]


STUBS = r"""
const escapeHtml = (s) => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
const teamNameIn = (sp, t) => ({ GB: "Packers", NYK: "Knicks", BOS: "Celtics" })[t] || t;
let _marketWords = {};
const OD_LEAGUES = { nfl: "NFL", cfb: "College", nba: "NBA", nhl: "NHL", mlb: "MLB", wnba: "WNBA", ufc: "UFC", cbb: "NCAAB" };
const _cardImage = async () => ({ fake: "logo" });
const drawn = [];
function fakeCanvas() {
  const words = [];
  const ctx = {
    font: "10px x", textAlign: "left", letterSpacing: "0px", fillStyle: "", strokeStyle: "", lineWidth: 1,
    measureText(s) {
      const px = Number((/(\d+)px/.exec(this.font) || [0, 10])[1]);
      return { width: String(s).length * (px * 0.56 + (parseFloat(this.letterSpacing) || 0)) };
    },
    fillText(s, x, y) {
      const w = this.measureText(s).width;
      const left = this.textAlign === "center" ? x - w / 2 : this.textAlign === "right" ? x - w : x;
      words.push({ s: String(s), left, right: left + w, y, px: Number((/(\d+)px/.exec(this.font) || [0, 0])[1]),
                   colour: String(this.fillStyle) });
    },
    fillRect() {}, strokeRect() {}, beginPath() {}, moveTo() {}, lineTo() {}, stroke() {}, fill() {}, closePath() {},
    arc() {}, arcTo() {}, roundRect() {}, drawImage() {}, save() {}, restore() {}, clip() {},
    createRadialGradient() { return { addColorStop() {} }; },
    createLinearGradient() { return { addColorStop() {} }; },
  };
  const c = { width: 0, height: 0, getContext: () => ctx, words };
  drawn.push(c);
  return c;
}
const document = { createElement: () => fakeCanvas(), fonts: { ready: Promise.resolve() } };
const out = (c) => ({ w: c.width, h: c.height, words: c.words });
"""


def _run(body):
    js = (STUBS + _fn("potdBetText") + _fn("marketWord") + _fn("cardFont") + _fn("cardSerif") + _fn("_cardRR")
          + _const("CARD_INK") + _const("CARD_GOOD") + KIT + body)
    got = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert got.returncode == 0, got.stderr
    return json.loads(got.stdout)


PROP = {"player": "Jalen Brunson", "team": "NYK", "opponent": "BOS", "market": "pts", "market_label": "Points",
        "side": "over", "line": 24.5, "odds": -110, "book": "FanDuel", "fair_prob": 0.57, "evidence": "sharp",
        "price_implied": 0.52}
TOP = {"leagues": {
    "nba": {"date": "2026-12-09", "pick": PROP, "verdict": {"call": "bet"}},
    "nfl": {"date": "2026-12-09", "pick": {"player": "GB", "team": "GB", "market": "moneyline", "odds": -250,
                                           "book": "DraftKings", "price_implied": 0.71, "evidence": "model",
                                           "fair_prob": 0.75}, "verdict": {"call": "bet"}},
    "nhl": {"date": "2026-12-09", "pick": dict(PROP, below_bar="under the bar"), "verdict": {"call": "bet"}},
    "cbb": {"date": "2026-12-09", "pick": PROP, "verdict": {"call": "no bet"}}}}


def _row(**kw):
    r = {"date": "2026-12-08", "sport": "nba", "player": "Ja Morant", "market": "ast", "side": "UNDER", "line": 6.5,
         "odds": -103, "grade": "A", "status": "won", "pnl_units": 0.91}
    r.update(kw)
    return r


REC = {
    "market_words": {"ast": "Assists", "pts": "Points", "moneyline": "Moneyline"},
    "recent": [_row(), _row(player="Old Win", date="2026-12-07", pnl_units=3.0), _row(player="A Loss", status="lost"),
               _row(player="Big Win", pnl_units=2.4, odds=140), _row(),
               _row(sport="nfl", date="2026-W13", player="Week Win", pnl_units=5.0)],
    "potd_recent": [_row(sport="nfl", date="2026-12-08", player="GB", market="moneyline", side="OVER", line=0.5,
                         odds=-250, grade="Pick of the Day", pnl_units=0.4)],
    "weekly_recap": {"from": "2026-12-02", "to": "2026-12-08", "books": [
        {"book": "Most Likely", "w": 180, "l": 109, "p": 0, "units": 0.85, "hit": 0.623, "claimed": 0.603},
        {"book": "The one board", "w": 840, "l": 482, "p": 0, "units": -2.08, "hit": 0.635, "claimed": 0.625},
        {"book": "Edge picks", "w": 86, "l": 71, "p": 0, "units": 13.35, "hit": 0.548, "claimed": 0.52},
        {"book": "UFC fight picks", "w": 0, "l": 2, "p": 0, "units": -0.5, "hit": 0.0, "claimed": 0.446},
        {"book": "Nothing settled", "w": 0, "l": 0, "p": 0, "units": 0.0}]},
}


def _draw_all():
    body = f"""
const top = {json.dumps(TOP)}, rec = {json.dumps(REC)};
_marketWords = rec.market_words;
(async () => {{
  const potd = Object.entries(top.leagues).map(([s, c]) => [s, skPotdData(c, s)]).filter(([, d]) => d);
  const wins = skWins(rec);
  const posts = [];
  for (const [, d] of potd) posts.push(out(await skPostCanvas(d)));
  const winPosts = [];
  for (const r of wins) winPosts.push(out(await skPostCanvas(skWinData(r))));
  const week = out(await skPostCanvas(skWeekData(rec)));
  const reels = [];
  for (const s of ["potd", "wins", "week"]) reels.push(out(await skReelCanvas(s, "Wednesday, December 9")));
  console.log(JSON.stringify({{ potd: potd.map(([s, d]) => [s, d]), wins, posts, winPosts, week, reels,
    none: [skWeekData({{}}), skWins({{}})] }}));
}})();
"""
    return _run(body)


GOT = _draw_all()
FRAME = 22.5


def _texts(card):
    return [w["s"] for w in card["words"]]


def _every_card():
    return GOT["posts"] + GOT["winPosts"] + [GOT["week"]] + GOT["reels"]


def test_the_sizes_and_the_brand_on_every_card():
    for card in GOT["posts"] + GOT["winPosts"] + [GOT["week"]]:
        assert (card["w"], card["h"]) == (1080, 1350), "a 4:5 post"
    for card in GOT["reels"]:
        assert (card["w"], card["h"]) == (1080, 1920), "a 9:16 reel cover"
    for card in _every_card():
        t = _texts(card)
        assert "QELLYS BOOK" in t and "@Zenos_props" in t and "qellysbook.com" in t, t
        assert "— Zeno" in t or "with Zeno" in t, t
        assert not any("Ethan" in s for s in t)


def test_every_word_sits_inside_the_frame():
    for card in _every_card():
        for w in card["words"]:
            assert FRAME + 20 <= w["left"] and w["right"] <= card["w"] - FRAME - 20, w
            assert FRAME + w["px"] <= w["y"] <= card["h"] - FRAME - 20, w


def test_a_reel_cover_never_shows_a_pick():
    picks = {"Jalen Brunson", "Packers", "Ja Morant", "Big Win", "−110", "−250", "Over", "Under", "Points", "Assists"}
    for card in GOT["reels"]:
        t = _texts(card)
        assert not any(p in s for s in t for p in picks), t
        assert "Wednesday, December 9" in t
        for w in card["words"]:
            if w["s"] != "qellysbook.com":
                assert 420 <= w["y"] - w["px"] and w["y"] <= 1500, ("inside the square the grid shows", w)
    assert [t for t in (_texts(c) for c in GOT["reels"])] and {"Pick of the Day", "Last night", "The week"} <= {
        s for c in GOT["reels"] for s in _texts(c)}
    src = KIT[KIT.index("async function skReelCanvas("):]
    src = src[:src.index("\n}\n")]
    for word in ("pick", "player", "odds", "d."):
        assert word not in src.replace("Pick of the Day", ""), word


def test_the_pick_of_the_day_says_who_the_bet_the_price_and_the_fairs():
    potd = dict(GOT["potd"])
    assert set(potd) == {"nba", "nfl"}, "a card under the bar, or not a bet, is no post"
    nba = potd["nba"]
    assert nba["title"] == "Jalen Brunson" and nba["pick"] == "OVER 24.5 Points", nba
    assert nba["price"] == "−110 · FanDuel" and nba["eyebrow"] == "NBA · Pick of the Day · Dec 9"
    assert nba["facts"] == [["Fair", "57%"], ["Implied", "52%"]]
    nfl = potd["nfl"]
    assert nfl["title"] == "Packers Moneyline" and nfl["pick"] == "", nfl
    assert nfl["facts"] == [["Implied", "71%"]], "our own number never leads a post"
    t = _texts(GOT["posts"][0])
    assert {"Jalen Brunson", "OVER 24.5 Points", "−110 · FanDuel", "57%", "52%"} <= set(t), t


def test_a_win_is_the_latest_night_biggest_first():
    wins = GOT["wins"]
    assert [w["player"] for w in wins] == ["Big Win", "Ja Morant", "GB"], wins
    first = _texts(GOT["winPosts"][0])
    assert "WON" in first and "+2.40u at the price taken" in first and "+140" in first, first
    assert "Under 6.5 Assists" in _texts(GOT["winPosts"][1])
    team = _texts(GOT["winPosts"][2])
    assert "Packers Moneyline" in team and "NFL · PICK OF THE DAY · DEC 8" in team, team
    weeks_only = _run(f"""console.log(JSON.stringify(skWins({{ recent: [{json.dumps(_row(sport="nfl", date="2026-W13",
        player="Week Win", pnl_units=5.0))}] }}).map((r) => r.player)));""")
    assert weeks_only == ["Week Win"], "an NFL week stands in only when no dated night is there"
    assert GOT["none"] == [None, []]


def test_the_week_carries_every_book_units_first_and_never_a_sum():
    t = _texts(GOT["week"])
    assert "THE WEEK · DEC 2 – DEC 8" in t, t
    for name, units in (("Most Likely list", "+0.85u"), ("Most Likely board", "−2.08u"), ("Edge picks", "+13.35u"),
                        ("UFC fight picks", "−0.50u")):
        assert name in t and units in t, (name, units, t)
    assert "Nothing settled" not in t
    words = GOT["week"]["words"]
    for name in ("Most Likely list", "Edge picks"):
        n = next(w for w in words if w["s"] == name)
        u = next(w for w in words if w["s"].endswith("u") and abs(w["y"] - n["y"] - 22) < 1)
        line = next(w for w in words if abs(w["y"] - n["y"] - 44) < 1)
        assert n["right"] < u["left"], "the book's name never runs into its units"
        assert u["px"] > line["px"], "units first: the biggest number on the row"
    colours = {w["s"]: w["colour"] for w in words}
    assert colours["−2.08u"] == "#FF766E" and colours["+13.35u"] == "#29C878"
    assert "+12.62u" not in t and "+11.62u" not in t, "the books overlap: never added up"


def test_it_sits_on_the_desk_and_leaves_through_the_one_export_path():
    html = OWNER[OWNER.index("function odHTML(d)"):]
    assert "${odKitHTML()}" in html[:html.index("\n}\n")]
    assert "exportCard(canvas, `${name}-qellysbook.png`" in OWNER
    assert "paidFetch(\"day_top_pick.json\")" in OWNER
    ask = OWNER[OWNER.index("async function skAsk("):OWNER.index("document.addEventListener(\"click\", async")]
    assert ask.index('if (kind === "reel")') < ask.index("await paidFetch") < ask.index("await skRecord()"), \
        "only a reel cover, which fetches nothing, is drawn on the first tap"
    assert ask.count("skExport(") == 1, "a post is drawn on a second, fresh tap: a phone's share sheet needs one"
    kit = OWNER[OWNER.index("function odKitHTML("):OWNER.index("function skRedraw(")]
    assert "Ethan" not in kit and "Ethan" not in KIT.replace("docs/IDEAS.md", "")


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    fails = 0
    for fn in fns:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc!r}")
    print(f"\n{len(fns) - fails} tests passed." if not fails else f"\n{fails} of {len(fns)} failed.")
    sys.exit(1 if fails else 0)
