"""The Sim Games record names the men the sims run off their own nights, and the live check says so (14 December 2026).

The owner: "there's been multiple Lions sim games where it's had Jared Goff at like 6 rush attempts with like 30 rushing
yards. But if you look at any of his games, he's not running like that ... figure out where any other issues like that
could be popping up for all sports". The record graded each man's range against his real line and rolled the lines up
by stat alone, so a passer's carries counted in with every back's. These hold (engine/simrecord):

  * `players_off` names a man whose simulated line ran off his real one in three graded games or more, by his stat's
    floor, a share of his line and twice its own spread; a man within it, or with two games, is not named;
  * `lean_by_role` reads each stat's lean by position, from twenty lines;
  * the summary carries both, and `off_counts` gives the heartbeat numbers only (no names);
  * the sim pass notes them (simgame_build `_off`, the record-only pass too) under STATE_KEYS' "off", and the live
    check warns on them (engine/livecheck._sims) and says nothing without them.

Run directly: `python3 tests/test_the_sim_record_names_who_the_sims_run_off.py`
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import livecheck as LC     # noqa: E402
from engine import simgameboard as SB  # noqa: E402
from engine import simrecord as SR     # noqa: E402


def _line(name, pos, stat, sim, real):
    return {"name": name, "side": 1, "pos": pos, "stat": stat, "p10": max(0.0, sim - 2), "p50": sim,
            "p90": sim + 2, "mean": sim, "actual": float(real)}


def _games(n=4, passer=(6.0, (2, 1, 3, 2)), back=(16.0, (15, 18, 14, 17))):
    out = []
    for i in range(n):
        out.append({"key": f"g{i}", "date": f"2026-12-{i + 1:02d}", "final": {"away": 20, "home": 24},
                    "winner": True, "brier": {"win": 0.2, "cover": None, "over": None},
                    "err": {"margin": 1.0, "total": -2.0, "typical_margin": None, "typical_total": None},
                    "pit": {"margin": None, "total": None}, "sim": {"median": {}},
                    "players": [_line("Pocket Passer", "QB", "rush_att", passer[0], passer[1][i % len(passer[1])]),
                                _line("Lead Back", "RB", "rush_att", back[0], back[1][i % len(back[1])])]})
    return out


def test_a_passer_the_sims_run_off_his_own_carries_is_named_and_a_back_within_his_is_not():
    off = SR.players_off(_games())
    assert [(x["name"], x["stat"]) for x in off] == [("Pocket Passer", "rush_att")], off
    row = off[0]
    assert row["games"] == 4 and row["sim"] == 6.0 and row["real"] == 2.0 and row["lean"] == -4.0, row
    assert row["z"] < -SR.OFF_Z and row["last"] == "2026-12-04"
    assert SR.players_off(_games(n=2)) == [], "two games are not enough to name a man"
    # inside his floor (1.5 carries) he is not named, however steady
    assert SR.players_off(_games(passer=(3.0, (2, 2, 2, 2)))) == []


def test_each_position_reads_its_own_lean_from_twenty_lines():
    games = _games(n=24)
    roles = SR.lean_by_role([p for r in games for p in r["players"]])
    qb, rb = roles["rush_att"]["QB"], roles["rush_att"]["RB"]
    assert qb["n"] == 24 and qb["sim"] == 6.0 and qb["real"] == 2.0 and qb["lean"] == -4.0, qb
    assert rb["n"] == 24 and abs(rb["lean"]) < 1.0, rb
    assert SR.lean_by_role([p for r in _games(n=10) for p in r["players"]]) == {}, "under twenty lines: nothing"


def test_the_summary_carries_both_and_the_heartbeat_gets_numbers_only():
    s = SR.summary(_games(n=24), "nfl")
    assert s["players_off"][0]["name"] == "Pocket Passer" and "rush_att" in s["lean_by_role"]
    counts = SR.off_counts(s)
    assert counts == {"players": 1, "roles": 1, "by_stat": {"rush_att": {"low": 0, "high": 1}},
                      "roles_by": {"rush_att": {"QB": [24, 6.0, 2.0]}}}, counts
    assert "Pocket" not in repr(counts)
    assert SR.off_counts(SR.summary(_games(n=24, passer=(2.0, (2, 2, 2, 2))), "nfl")) == {}


def test_the_pass_notes_them_and_the_live_check_says_so():
    assert "off" in SB.STATE_KEYS
    src = (ROOT / "simgame_build.py").read_text(encoding="utf-8")
    assert 'off = SR.off_counts(doc["summary"])' in src and 'counts["off"] = off' in src
    assert src.count("**_off(rec)") == 3, "every pass's note carries them"
    assert 'prev.pop("off", None)' in src, "the record-only pass drops counts the record no longer has"
    hb = {"simgame_nba": {"result": "played", "at": "2026-12-14T10:00:00", "off": {"players": 3, "roles": 1}}}
    ctx = {"season": {"nba"}, "slated": {"nba"}}
    got = [p for p in LC._sims(hb, None, ctx) if "run off" in p["what"]]
    assert len(got) == 1 and got[0]["level"] == LC.WARN, got
    assert "3 players' lines run off their own games" in got[0]["what"] and "1 position stat lean" in got[0]["what"]
    hb["simgame_nba"].pop("off")
    assert not [p for p in LC._sims(hb, None, ctx) if "run off" in p["what"]]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
