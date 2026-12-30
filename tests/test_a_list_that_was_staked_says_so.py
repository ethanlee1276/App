"""The Record's Most Likely section says a list was staked once, when it was (web/js/record.js; 30 December 2026).

With no league's list staked today, the section fell back on the words of a book that never was: "journaled nightly at
no risk", "written down every night at a nominal stake with ZERO dollars behind it", "Paper ROI". Of the 18,266 settled
picks under it, 6,905 had carried 0.25u between 19 September and 14 December. The owner on this page, 2 October: "we
are not telling the truth".

engine/ledger.likely_report gives the last day money was on it (`money_to`) and the graded picks a list needs before it
is staked again (`stake_bar`, engine/stakeplan LIKELY_GO); the page has a third wording for it.
CONTROL: the page and the engine before fail; so do a page that never uses the third wording, one that uses it for a
list that never carried a stake, one without the last day, one with the bar typed, and a last day read from picks that
have not finished."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
from engine import ledger, stakeplan  # noqa: E402

PAPER_WORDS = ("ZERO dollars", "at no risk", "no money staked", "Paper ROI", "the paper record", "nothing here is a position",
               "real money stays off", "headline record")


def _page(**kw):
    T = __import__("test_the_likelihood_board_plays_for_money")
    lk = {"sport": "", "staked": False, "staked_sports": [], "paper_settled": 11361, "money_settled": 6905,
          "money_from": "2026-09-19", "money_to": "2026-12-14", "stake_bar": 200}
    got = T._render_likely(T._payload(**dict(lk, **kw)))
    return None if got is None else re.sub(r"\s+", " ", got)


def test_the_journal_says_from_when_and_until_when():
    E = __import__("test_every_pick_counts_once")
    conn = ledger.connect(":memory:")
    E._bet(conn, "likely", "Before", "won", day="2026-09-14", date="2026-W02")
    for name, day, status in (("First", "2026-09-20", "won"), ("Middle", "2026-10-25", "lost"), ("Last", "2026-10-29", "won"),
                              ("Not settled", "2026-11-02", "open")):
        E._bet(conn, "likely_live", name, status, stake=0.25, day=day)
    E._bet(conn, "likely", "After", "lost", day="2026-11-08", date="2026-W10")
    conn.commit()
    lk = ledger.likely_report(conn, sport="nfl")
    assert (lk["paper_settled"], lk["money_settled"]) == (2, 3), lk
    assert (lk["money_from"], lk["money_to"]) == ("2026-09-20", "2026-10-29"), "a pick still open has not carried it to a result"
    assert lk["stake_bar"] == stakeplan.LIKELY_GO["n"]
    none = ledger.likely_report(ledger.connect(":memory:"), sport="nhl")
    assert none["money_from"] == none["money_to"] == "" and none["money_settled"] == 0


def test_a_list_staked_once_is_not_called_paper():
    got = _page()
    if got is None:
        return                                                          # no node on this machine
    for lie in PAPER_WORDS:
        assert lie not in got, f"{lie!r} over 6,905 picks that had money on them"
    assert "No money is on it now; of the 18,266 settled, 11,361 were on paper and 6,905 had real money on them " \
           "(from Sep 19 to Dec 14)" in got, got[:900]
    assert "Some leagues’ lists carried 0.25u a pick of real money from Sep 19 to Dec 14, on 6,905 of them; none does today." in got
    assert "clearly beaten the price over 200 graded picks or more" in got
    assert "<tile>ROI|" in got and "at the price shown · no money on it now" in got
    assert "Most Likely — the record" in got and "carries 0.25u of REAL money" not in got


def test_one_leagues_page_speaks_of_its_own_list():
    got = _page(sport="nba", paper_settled=1582, money_settled=4639, money_from="2026-10-20", stake_bar=350)
    if got is None:
        return
    assert "NBA’s list carried 0.25u a pick of real money from Oct 20 to Dec 14, on 4,639 of them; it carries none today." in got, got[:900]
    assert "over 350 graded picks" in got, "the bar is the engine's"
    assert "(from Oct 20 to Dec 14). NBA rows only" in got, got[:700]
    only = _page(sport="nba", paper_settled=0, money_settled=40, money_from="2026-10-20", money_to="2026-10-20")
    assert "all 40 settled had real money on them (from Oct 20)" in only, only[:700]
    old = _page(money_to=None, stake_bar=None)                          # the file from before this went out
    assert "(from Sep 19)" in old and "over 200 graded picks" in old and "undefined" not in old and "Invalid" not in old, old[:900]


def test_the_other_two_wordings_stand():
    never = _page(sport="nhl", paper_settled=5133, money_settled=0, money_from="", money_to="")
    if never is None:
        return
    assert "ZERO dollars" in never and "at no risk" in never and "Paper ROI" in never and "the paper record" in never
    assert "carried" not in never and "No money is on it now" not in never
    now = _page(sport="nba", staked=True, staked_sports=["nba"])
    assert "staked picks" in now and "REAL money" in now and "No money is on it now" not in now and "it carries none" not in now
    assert "Of the 18,266 settled, 11,361 were on paper and 6,905 had real money on them (from Sep 19)." in now, now[:700]


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_") and callable(f):
            f()
            n += 1
            print("ok  ", k)
    print(f"{n} tests passed.")
