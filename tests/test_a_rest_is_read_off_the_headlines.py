"""What an NFL club has said about resting its starters, read off the headlines the site already fetches
(engine/restnews, 29 December 2026). The headlines are written as past seasons' were.

What these hold: a rest and a denial are told apart, and "could", questions and the word's other uses ("the rest of the
season", "sit atop") say nothing; the news goes to the club it is about, never its opponent; a hurt man who will not
play is not a rest; the newest wins and an old one counts for nothing; the report says who said it; and no pick moves
until the owner's switch is on.

    python3 tests/test_a_rest_is_read_off_the_headlines.py
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import lastgame as LG                                 # noqa: E402
from engine import restnews as RN                                 # noqa: E402

REST = ("Passer One to sit in Week 18 as Chiefs rest starters", "Eagles resting starters against Giants",
        "With Chiefs locked into seed, Passer One will sit in Week 18", "Packers will rest starters Sunday",
        "Chiefs to rest Passer One, End Two vs. Chargers", "Passer One to rest Sunday",
        "Broncos resting several starters in Week 18", "Coach: Texans to rest their starters")
PLAYS = ("Coach: Lions won't rest starters Week 18", "Rams' starters to play regardless of seeding, coach says",
         "Bills will play starters against Jets", "Lions have no plans to rest starters")
NOTHING = ("Chiefs make decision on resting players for Week 18 showdown vs. Broncos", "Will Bills rest starters?",
           "Bills could rest Passer One in Week 18", "Which teams will rest starters in Week 18?",
           "Colts QB out for the rest of the season", "Bills sit atop AFC East", "49ers to sit in first place with win",
           "Passer One returns to practice after rest day", "Jets CB suspended for rest of the season",
           "Jaguars expected to sit out free agency", "Broncos starters played well Sunday",
           "NFL playoff picture: Bears clinch, rest of NFC North in doubt",
           "Coach mum on whether Texans will rest starters")
NOW = 1_800_000_000.0


def _h(title, hours=5, **kw):
    return {"title": title, "epoch": NOW - hours * 3600, "source": "ESPN", **kw}


def test_a_rest_a_denial_and_every_other_use_of_the_word():
    for want, titles in (("rest", REST), ("plays", PLAYS), ("", NOTHING)):
        for t in titles:
            assert RN.word(t) == want, (t, RN.word(t), want)


def test_the_news_goes_to_the_club_it_is_about():
    clubs = {"KC": ["Passer One"], "BUF": ["Passer Two"]}
    said = RN.said([_h("Eagles to rest starters vs. Bills"), _h("Chiefs to rest starters against Chargers")], clubs, NOW)
    assert set(said) == {"KC"} and said["KC"]["word"] == "rest" and said["KC"]["source"] == "ESPN", said
    assert set(RN.said([_h("Passer Two to rest in the finale")], clubs, NOW)) == {"BUF"}
    assert set(RN.said([_h("Coach will rest starters", teams=["Buffalo Bills"])], clubs, NOW)) == {"BUF"}
    assert RN.said([_h("Coach will rest starters", teams=["Buffalo Bills", "New York Jets"])], clubs, NOW) == {}


def test_a_hurt_man_who_will_not_play_is_no_rest():
    title = "Chiefs' Passer One won't play in Week 18"
    assert RN.said([_h(title)], {"KC": ["Passer One"]}, NOW)["KC"]["word"] == "rest"
    assert RN.said([_h(title)], {"KC": []}, NOW) == {}, "he is on the injury report"
    assert RN.said([_h("Chiefs' Third Corner won't play Sunday")], {"KC": ["Passer One"]}, NOW) == {}


def test_the_newest_word_stands_and_an_old_one_is_gone():
    rows = [_h("Chiefs to rest starters", 30), _h("Coach: Chiefs won't rest starters", 3)]
    assert RN.said(rows, {"KC": []}, NOW)["KC"]["word"] == "plays"
    assert RN.said([_h("Chiefs to rest starters", 24 * 7)], {"KC": []}, NOW) == {}


def test_the_report_says_who_said_it():
    row = {"chance": 0.95, "announced": True, "said": _h("Chiefs to rest starters"), "why": "division", "men": [],
           "next": []}
    assert "They have said they will rest" in LG.say(row, "The Chiefs")[0]
    assert "ESPN" in LG.say(row, "The Chiefs")[0] and "Chiefs to rest starters" in LG.say(row, "The Chiefs")[0]
    row.update(chance=0.15, announced=False, said=dict(_h("Coach: Chiefs won't rest starters"), word="plays"))
    assert "their first-choice players will play" in LG.say(row, "The Chiefs")[0]


def test_no_pick_moves_until_the_switch_is_on():
    from engine import pipeline as P, restwatch as RW
    final = {"KC": {"why": "division", "men": {"passer one": "QB"}, "names": ["Passer One"], "settled": False}}
    asked = []

    def picture(conn, out_men=(), told=(), **kw):
        asked.append(list(told))
        return {"final_week": final, "week": 18, "teams": {}, "announced": [e["team"] for e in told]}
    was = RW.picture, RN.headlines, RN.time.time, os.environ.pop(RN.ENV, None)
    slate = type("S", (), {"games": []})()
    try:
        RW.picture, RN.headlines, RN.time.time = picture, lambda *a: [_h("Chiefs to rest starters")], lambda: NOW
        assert P._playoff_picture(slate)["announced"] == [] and asked == [[]], asked
        os.environ[RN.ENV] = "on"
        assert P._playoff_picture(slate)["announced"] == ["KC"], asked
    finally:
        RW.picture, RN.headlines, RN.time.time = was[:3]
        os.environ.pop(RN.ENV, None)
        if was[3] is not None:
            os.environ[RN.ENV] = was[3]


if __name__ == "__main__":
    fns = [f for n, f in sorted(globals().items()) if n.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
