"""A hockey report calls a goalie confirmed only when his club has said so, and on the night after he started it names the
other one (engine/leaguereport._in_net, 29 December 2026).

Reading three of 28 December's reports as a stranger: "In net: Tristan Jarry for the Oilers (confirmed)", where the board
carried him as the scoreboard's probable; and on a second night in two days the report named the man who had started the
first, who takes 10% of those nights (1,110 of them, 2022-23 to 27 December 2026) where the other goalie takes 81%.

    python3 tests/test_a_hockey_goalie_is_confirmed_only_by_his_club.py
"""
from __future__ import annotations

import copy
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("QB_MODELS_DIR", tempfile.mkdtemp())

from engine import gamereport as GR, leaguereport as LR       # noqa: E402


def _c(**bos):
    E = __import__("test_every_league_gets_a_game_report")    # the shared hockey board (a sibling test file)
    b = copy.deepcopy(E._nhl_board())
    b["games"][0]["nhl_tape"]["sides"]["BOS"].update(bos)
    return LR.Ctx(b["games"][0], b, names=LR.team_names("nhl"), sport="nhl")


def _said(c):
    """The In net line and the short version's lines on the goalies, and what to check before puck drop."""
    net = [x for bl in LR.nhl_goalies(c)["blocks"] for x in bl.get("items") or [] if isinstance(x, str) and " for BOS" in x][0]
    short = [x for bl in LR.nhl_short(c, {})["blocks"] for x in bl.get("items") or [] if isinstance(x, str)]
    before = [x for bl in LR.nhl_before(c)["blocks"] for x in bl.get("items") or []]
    return net, " ".join(x for x in short if "In net" in x or "back-to-back" in x), " ".join(before)


def test_a_probable_and_our_own_guess_are_not_confirmed():
    for src, words in (("probable", "probable, not confirmed yet"), ("recent starts", "expected, not confirmed yet")):
        net, short, before = _said(_c(starter_sure=True, starter_source=src, b2b=False))
        assert "not confirmed yet" in net and f"Jeremy Swayman for the Bruins ({words})" in short, (net, short)
        assert "not yet for BOS" in before, before
        assert LR.nhl_more(_c(starter_sure=True, starter_source=src).g, {})["confirmed"]["BOS"] is False
    net, short, before = _said(_c(starter_sure=True, starter_source="confirmed", b2b=True))
    assert "— confirmed;" in net and "Swayman for the Bruins (confirmed)" in short and "back-to-back" not in short + before
    assert "not yet for" not in before, before


def test_the_night_after_he_started_the_other_goalie_is_named():
    c = _c(starter_sure=False, starter_source="recent starts", b2b=True, likely_backup="Joonas Korpisalo", likely_backup_rate=.78)
    net, short, before = _said(c)
    assert net.startswith("Joonas Korpisalo for BOS — likely") and "Jeremy Swayman started last night" in net, net
    assert "8 in 10" in net and ".904" not in net, "the other man's save rate is not his"
    assert "In net: Joonas Korpisalo for the Bruins (likely, not confirmed: Jeremy Swayman started last night)" in short, short
    assert "often" not in short, "said once"
    listed = _said(_c(starter_sure=False, starter_source="probable", b2b=True, likely_backup="Joonas Korpisalo",
                      likely_backup_rate=.78))[0]
    assert listed.startswith("Joonas Korpisalo for BOS") and "the scoreboard still lists Jeremy Swayman, who started last night" \
        in listed and "scoreboard" not in net, listed
    c.g["nhl_tape"]["sides"]["BOS"]["starter_gsax"] = 12.     # a gap wide enough to be a reason for the call
    assert not [x for v in GR.verdict_evidence(c).values() for x in v if "In net" in x], "he is not likely to play"
    c.g["nhl_tape"]["sides"]["BOS"].update(likely_backup=None)
    assert [x for v in GR.verdict_evidence(c).values() for x in v if "In net" in x]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
    print(f"{len(fns)} tests passed.")
