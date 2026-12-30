"""A number a language model writes onto the site must be in its data.

Audit 2026-09-30, P0-3: the nightly postmortem and weekly brief reach the
public Record page, the explainer reaches every pick page, and Ask answers
"what's your record" — all guarded only by a prompt line. `engine.numcheck`
is the check; these tests hold it, and each lane that calls it, to the
rules the audit named.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import numcheck                                           # noqa: E402

PACK = {"date": "2026-09-29", "sports": ["mlb", "nfl"],
        "by_sport": {"mlb": {"graded": 17, "won": 13, "lost": 4, "pushed": 0,
                             "net_units": 2.13,
                             "picks": [{"player": "Aaron Judge", "line": 1.5,
                                        "odds": -110, "hit_prob": 0.524}]},
                     "nfl": {"graded": 5, "won": 2, "lost": 3, "pushed": 0,
                             "net_units": -1.4, "picks": []}}}


def _scrub(text):
    return numcheck.scrub(text, PACK)


def test_a_record_the_pack_does_not_hold_loses_its_sentence():
    kept, dropped = _scrub("MLB went 14-3 on the night. The overs carried it.")
    assert kept == "The overs carried it."
    assert dropped and dropped[0]["numbers"] == ["14-3"]


def test_the_packs_own_record_stands():
    kept, dropped = _scrub("MLB went 13-4 on the night.")
    assert kept == "MLB went 13-4 on the night." and not dropped


def test_the_nights_total_across_sports_stands():
    """13-4 and 2-3 beside each other are a 15-7 night; a column that says
    so is adding the pack, not inventing."""
    kept, dropped = _scrub("A 15-7 night overall.")
    assert not dropped


def test_a_percent_matches_the_fraction_it_came_from():
    kept, dropped = _scrub("Judge was a 52.4% shot.")
    assert not dropped
    kept, dropped = _scrub("Judge was a 57.4% shot.")
    assert dropped


def test_units_match_at_the_precision_shown():
    assert not _scrub("MLB finished +2.1u.")[1]
    assert not _scrub("MLB finished +2.13u.")[1]
    assert _scrub("MLB finished +2.4u.")[1]


def test_prices_and_lines_match():
    assert not _scrub("Judge over 1.5 at -110 was the call.")[1]
    assert _scrub("Judge over 2.5 at -135 was the call.")[1]


def test_a_sentence_with_no_numbers_is_untouched():
    text = "Losses are losses. The market faded us early and was right."
    assert _scrub(text) == (text, [])


def test_counting_words_years_and_days_are_not_claims():
    assert not _scrub("Two of the 3 losses came on Sept. 29, 2026.")[1]
    assert not _scrub("On 2026-09-29 the board ran.")[1]


def test_a_team_name_with_digits_is_not_a_number():
    assert not _scrub("The 49ers covered.")[1]


def test_a_game_score_the_pack_never_carried_is_dropped():
    """The postmortem pack holds no scores. A score in the column came from
    nowhere the site can stand behind."""
    assert _scrub("The Bills won 27-24.")[1]


def test_dropped_sentences_are_logged_with_the_pack_key():
    p = Path(tempfile.mkdtemp()) / "drops.jsonl"
    _, dropped = _scrub("MLB went 14-3.")
    numcheck.log_drops("postmortem", "2026-09-29", dropped, path=p)
    row = json.loads(p.read_text().splitlines()[0])
    assert row["kind"] == "postmortem" and row["key"] == "2026-09-29"
    assert row["numbers"] == ["14-3"] and "14-3" in row["sentence"]


def test_ask_checks_only_what_it_says_about_our_record():
    ok = numcheck.allowed({"our_record": {"won": 40, "lost": 30, "roi": 0.051}})
    text = ("At -110 you need to win 52.4% to break even. "
            "Our record is 41-30 with a 5.1% ROI.")
    kept, dropped = numcheck.scrub(text, None, ok=ok,
                                   only=numcheck.about_our_record)
    assert kept == "At -110 you need to win 52.4% to break even."
    assert dropped and "41-30" in dropped[0]["numbers"]


# --- how a number is written (30 December 2026) --------------------------------
#: A season's record the way Ask is handed it: a dict for the headline, a line for what it is made of.
BIG = {"all_bets": {"wins": 7332, "losses": 8636, "net_units": 889.95, "roi": 0.0865,
                    "made_of": {"the picks we stake": "4298-3014 (58.8%), +86.82u", "game parlays": "1780 of 5745 landed (31.0%), +559.63u"}},
       "last_night": {"picks": {"wins": 114, "losses": 65, "pushes": 2}, "sgpx": {"landed": 539, "of": 1731}, "since": "2026-08-06"}}


def _kept(text):
    return numcheck.scrub(text, BIG)[0] == text


def test_a_thousand_with_its_comma_and_a_record_with_a_dash_are_the_same_numbers():
    """"Our record is 7,332-8,636" was read as 332-8 and 636, struck out, and Ask said it could not state the figure."""
    for text in ("Our record is 7,332-8,636.", "Our record is 7,332\u20138,636, up 889.95 units.", "Our record is 7332-8636.",
                 "Of 15,968 bets we've won 7,332-8,636."):
        assert _kept(text), text
    for text in ("Our record is 7,331-8,636.", "Our record is 7,332\u20138,635.", "Our record is 332-8.", "Our record is 636\u2013332."):
        assert not _kept(text), text


def test_a_record_a_line_of_the_data_states_is_a_record():
    assert _kept("The picks we stake are 4,298-3,014.") and _kept("The picks we stake are 4298-3014 for +86.8 units.")
    for dash in "-\u2013":
        assert not _kept(f"The picks we stake are 3,014{dash}4,298."), "won and lost the other way round"
    assert not _kept("We went 8-6 that week."), "2026-08-06 is a day, not a record"


def test_a_sentence_may_work_out_a_rate_or_a_total_from_the_counts_it_states():
    for text in ("The report picks went 114-65 (63.7%).", "The report picks went 114-65, or 64%, on 179 bets.",
                 "We landed 539 of 1,731 SGPX, 31.1%.", "We landed 539 out of 1,731, a 31.1% rate.",
                 "The board has 7,332 wins and 8,636 losses, 45.9%."):
        assert _kept(text), text
    for text in ("The report picks hit 63.7%.", "The report picks went 114-65 (66.7%).", "We landed 540 of 1,731, 31.2%.",
                 "The report picks went 115-65 (63.9%).", "We landed 3 of 4 parlays, 75%.",
                 "The board has 8,636 wins and 7,332 losses."):
        assert not _kept(text), text


def test_a_value_ending_in_a_five_may_be_rounded_either_way():
    assert _kept("The ROI is 8.6%.") and _kept("The ROI is 8.7%.") and _kept("The ROI is 9%.")
    assert not _kept("The ROI is 8.8%.") and not _kept("The ROI is 8.5%.")


# --- the lanes ---------------------------------------------------------------
class _Canned:
    """Stands in for `prose._call`: no paid request in a test."""

    def __init__(self, out):
        self.out = out

    def __call__(self, system, prompt, schema, kind, timeout=180.0):
        return self.out


def _ledger_with_a_night():
    from engine import ledger
    conn = ledger.connect(":memory:")
    for i, (sport, status) in enumerate([("mlb", "won")] * 3 + [("mlb", "lost")]):
        conn.execute(
            "INSERT INTO bets (sport,date,game_day,player,market,side,line,odds,"
            "status,stake_units,pnl_units,category) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (sport, "2026-09-29", "2026-09-29", f"P{i}", "hits", "OVER", 0.5,
             -110, status, 1.0, 0.91 if status == "won" else -1.0, "main"))
    conn.commit()
    return conn


def test_the_postmortem_drops_an_invented_record_before_it_is_stored():
    from engine import prose
    conn = _ledger_with_a_night()
    saved, saved_drops = prose._call, numcheck.DROPS_PATH
    tmp = Path(tempfile.mkdtemp())
    numcheck.DROPS_PATH = tmp / "drops.jsonl"
    prose._call = _Canned({
        "headline": "MLB goes 4-0",
        "overall": "MLB went 3-1 on the night. It was a good night.",
        "by_sport": [{"sport": "mlb", "note": "MLB went 9-1. Variance."}]})
    try:
        e = prose.write_postmortem(conn, "2026-09-29", tmp / "pm.json")
    finally:
        prose._call, numcheck.DROPS_PATH = saved, saved_drops
    assert "4-0" not in e["headline"] and e["headline"], \
        "a headline that fails the check is replaced, never published"
    assert e["overall"] == "MLB went 3-1 on the night. It was a good night."
    assert e["by_sport"]["mlb"] == "Variance."
    assert (tmp / "drops.jsonl").exists()


def test_the_brief_is_checked_the_same_way():
    import inspect
    from engine import prose
    src = inspect.getsource(prose.write_brief)
    assert "_checked(" in src


def test_the_explainer_is_checked_against_the_picks_own_facts():
    from engine import explainer as ex
    import inspect
    assert "numcheck" in inspect.getsource(ex.explain)


def test_ask_checks_its_record_claims_against_the_turns_facts():
    import inspect
    from engine import askbot
    src = inspect.getsource(askbot.ask)
    assert "numcheck.scrub(" in src and "about_our_record" in src
    assert "tool_outputs" in inspect.getsource(askbot.converse)


if __name__ == "__main__":
    import inspect
    fns = [f for n, f in sorted(globals().items())
           if n.startswith("test_") and inspect.isfunction(f)]
    for f in fns:
        f()
        print(f"  ok  {f.__name__}")
    print(f"\n{len(fns)} tests passed.")
