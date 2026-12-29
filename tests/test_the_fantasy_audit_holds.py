"""The fantasy audit of 2026-12-15, held: what the desks and the free panels may no longer say.

The owner, 2026-12-15: "make sure the fantasy page is up to date. It's getting all the correct data on time
... give users kind of like insider info of who they should be using that week in their league and the
players that they have available, who's the best selection to use."

The audit read the page six ways and had a second reader try to refute every finding. What survived and
is fixed here:

* A MAN WHO HAS STOPPED PLAYING WAS WORTH HIS FULL AVERAGE. Off the week's board, the desks valued a
  player at his season average however many of his team's games he had missed (Puka Nacua at 24.8 a game
  with no game since Week 9). He now counts at the share such players scored the next week, measured on
  2023-2025 and held out on 2026 (engine/fantasyweek.ABSENT_SHARE).
* ESPN AND YAHOO NEVER PASSED A STATUS, and their spellings ("INJURY_RESERVE", "O", "IR-R") would not have
  matched one. Every platform's status now rules a man out.
* WITH NO WEEK FILE, the Sleeper desk dropped Sleeper's own IR and Out too. The league and the logs now
  stand with or without a week.
* TRADES ran past every league's deadline and were built on a rival's injured-reserve back at his season
  average. Sleeper's deadline closes them, and a man out for weeks is worth nothing to a trade.
* THE BID shrank into the playoffs, where leftover budget buys nothing.
* THE FREE PANELS listed men whose "last week" was months ago and named one heir twice, with a share bar
  drawn on two bases. They now carry only men who played their team's latest game, say which week, and
  draw the bar on one basis.
* THE PAGE unlinked a Sleeper league on any error, and never said how old the week's numbers were.

Offline; in-memory SQLite. Run directly: `python3 tests/test_the_fantasy_audit_holds.py`
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from engine import db
from engine import fantasy as F
from engine import fantasy_lineup as FL
from engine import fantasy_trade as FT
from engine import fantasy_waivers as FWV
from engine import fantasyweek as FW
from engine import waivers as WV
from engine.sources import espnfantasy as ef
from engine.sources import yahoofantasy as yf


def _src(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def _log(player, team, pos, wk, market, value, season=2026):
    return {"sport": "nfl", "season": season, "period": f"{wk:03d}",
            "game_id": f"{team}-{wk:03d}", "player": player, "team": team,
            "opponent": "OPP", "position": pos, "home": 1, "market": market, "value": value}


def _seed(conn, weeks, season=2026):
    """KC plays every week in ``weeks``; BUF has a bye in week 5."""
    rows = []
    for wk in weeks:
        rows += [_log("Every Week", "KC", "WR", wk, "fp_ppr", 12.0, season),
                 _log("Every Week", "KC", "WR", wk, "targets", 8, season)]
        if wk <= 3:
            rows += [_log("Gone Three", "KC", "WR", wk, "fp_ppr", 20.0, season),
                     _log("Gone Three", "KC", "WR", wk, "targets", 10, season),
                     _log("Traded Back", "NYJ", "RB", wk, "fp_ppr", 9.0, season),
                     _log("Traded Back", "NYJ", "RB", wk, "carries", 12, season)]
        else:
            rows += [_log("Traded Back", "KC", "RB", wk, "fp_ppr", 11.0, season),
                     _log("Traded Back", "KC", "RB", wk, "carries", 14, season)]
        if wk != 5:
            rows += [_log("Bye Week", "BUF", "WR", wk, "fp_ppr", 10.0, season),
                     _log("Bye Week", "BUF", "WR", wk, "targets", 7, season)]
            if wk < max(weeks):
                rows += [_log("Gone One", "BUF", "TE", wk, "fp_ppr", 9.0, season),
                         _log("Gone One", "BUF", "TE", wk, "targets", 5, season)]
    db.upsert_player_logs(conn, rows)


# --- missed games -------------------------------------------------------------------------
def test_missed_games_are_counted_against_his_own_team_s_games():
    conn = db.connect(":memory:")
    _seed(conn, range(1, 7))
    m = FL.per_game(conn, 2026)
    assert m["Every Week"]["_missed"] == 0
    assert m["Gone Three"]["_missed"] == 3, "KC played weeks 4, 5 and 6 without him"
    assert m["Gone One"]["_missed"] == 1
    assert m["Bye Week"]["_missed"] == 0, "a bye is not a missed game"
    assert m["Traded Back"]["team"] == "KC" and m["Traded Back"]["_missed"] == 0, \
        "a traded man is counted against his new team"


def test_nobody_is_absent_once_the_season_is_over():
    conn = db.connect(":memory:")
    _seed(conn, range(1, 19))
    m = FL.per_game(conn, 2026)
    assert all("_missed" not in row for row in m.values()), \
        "a man rested in Week 18 must not read as absent all offseason"


def _doc():
    return {"week": 15, "season": 2026, "byes": [], "listed": {}, "teams": {},
            "players": [{"player": "On The Board", "team": "NYJ", "position": "WR",
                         "ppr": 11.0, "expected": 11.0, "play": 1.0, "proj": {"receptions": 5.0}}]}


def _means():
    return {
        "Gone One": {"position": "RB", "fp_ppr": 20.0, "receptions": 3.0, "_sd": 6.0, "_missed": 1,
                     "team": "DAL", "_games": 9},
        "Gone Long": {"position": "WR", "fp_ppr": 20.0, "receptions": 6.0, "_sd": 6.0, "_missed": 4,
                      "team": "DAL", "_games": 5},
        "Playing": {"position": "WR", "fp_ppr": 14.0, "receptions": 5.0, "_sd": 5.0, "_missed": 0,
                    "team": "DAL", "_games": 13},
        "Kicker": {"position": "K", "fp_ppr": 8.0, "_missed": 2, "team": "DAL", "_games": 10},
        "On The Board": {"position": "WR", "fp_ppr": 9.0, "receptions": 4.0, "_missed": 2,
                         "team": "NYJ", "_games": 10},
    }


def test_a_man_who_has_missed_games_counts_at_the_measured_share():
    got = FW.with_week(_means(), _doc(), list(_means()))
    play1, share1 = FW.ABSENT_SHARE[("", 1)]
    play2, share2 = FW.ABSENT_SHARE[("", 2)]
    one = got["Gone One"]
    assert one["fp_ppr"] == round(20.0 * share1, 3) and one["receptions"] == round(3.0 * share1, 3)
    assert one["_week"] == {"absent": True, "missed": 1, "play": play1,
                            "expected": round(20.0 * share1, 2)}
    when = 20.0 * share1 / play1
    assert abs(one["_sd"] - math.sqrt(play1 * 36.0 + play1 * (1 - play1) * when * when)) < 1e-3
    assert got["Gone Long"]["fp_ppr"] == round(20.0 * share2, 3), "two or more missed"
    assert got["Playing"]["_week"] == {"season_average": True} and got["Playing"]["fp_ppr"] == 14.0
    assert got["Kicker"]["fp_ppr"] == 8.0, "the share was measured on QB, RB, WR and TE only"
    assert got["On The Board"]["_from_week"] and got["On The Board"]["fp_ppr"] == 11.0, \
        "the week's board knows better than the logs"


def test_the_measured_share_beats_the_average_it_replaces():
    """The numbers in ABSENT_SHARE's comment, in the order that makes them a fix: each share well under
    one, a questionable man's above an unlisted one's, and missing more meaning less."""
    for (lst, missed), (play, share) in FW.ABSENT_SHARE.items():
        assert 0 < share < play < 1, (lst, missed)
    assert FW.ABSENT_SHARE[("", 1)][1] > FW.ABSENT_SHARE[("", 2)][1]
    assert FW.ABSENT_SHARE[("Questionable", 1)][1] > FW.ABSENT_SHARE[("", 1)][1]


def test_a_listed_man_off_the_board_counts_at_his_chance_to_play():
    means = _means()
    got = FW.with_week(means, _doc(), ["Gone One", "Playing"],
                       statuses={"Gone One": "Questionable", "Playing": "Doubtful"})
    assert got["Gone One"]["fp_ppr"] == round(20.0 * FW.ABSENT_SHARE[("Questionable", 1)][1], 3)
    assert got["Gone One"]["_week"]["status"] == "Questionable"
    doubtful = FW.play_chance("Doubtful")[0]
    assert abs(got["Playing"]["fp_ppr"] - 14.0 * doubtful) < 0.01 and doubtful < 0.05
    # The week's own injury report wins over a platform's spelling.
    doc = {**_doc(), "listed": {"Playing": {"team": "DAL", "status": "Questionable"}}}
    got = FW.with_week(means, doc, ["Playing"], statuses={"Playing": "Doubtful"})
    assert abs(got["Playing"]["fp_ppr"] - 14.0 * FW.play_chance("Questionable")[0]) < 0.01


def test_with_no_week_the_league_and_the_logs_still_stand():
    means = _means()
    got = FW.with_week(means, {}, list(means), statuses={"Playing": "IR"})
    assert got["Playing"]["fp_ppr"] == 0.0 and got["Playing"]["_week"]["source"] == "league"
    assert got["Gone Long"]["fp_ppr"] == round(20.0 * FW.ABSENT_SHARE[("", 2)][1], 3)
    assert got["Kicker"] == means["Kicker"], "no week, no status, nothing measured: untouched"


def test_every_platform_s_spelling_of_out_rules_him_out():
    for status in ("IR", "Out", "OUT", "O", "INJURY_RESERVE", "SUSPENSION", "Sus", "SUSP", "PUP-R",
                   "PUP-P", "IR-R", "NFI-A", "Injured Reserve"):
        assert FW.is_out(status), status
    for status in ("Questionable", "Q", "D", "Doubtful", "ACTIVE", "NORMAL", "DAY_TO_DAY", "", None):
        assert not FW.is_out(status), status
    assert FW.listing("Q") == "Questionable" and FW.listing("DOUBTFUL") == "Doubtful"
    assert FW.listing("Out") == "" and FW.listing(None) == ""
    got = FW.with_week(_means(), _doc(), ["Playing"], statuses={"Playing": "INJURY_RESERVE"})
    assert got["Playing"]["fp_ppr"] == 0.0, "ESPN's spelling"


# --- the platforms ------------------------------------------------------------------------
def test_espn_rosters_carry_his_status_and_every_flex_seat():
    payload = {"teams": [{"id": 1, "name": "Mine", "roster": {"entries": [
        {"lineupSlotId": 2, "playerPoolEntry": {"player": {
            "fullName": "Hurt Back", "defaultPositionId": 2, "injuryStatus": "INJURY_RESERVE"}}},
        {"lineupSlotId": 4, "playerPoolEntry": {"player": {
            "fullName": "Fine Receiver", "defaultPositionId": 3, "injuryStatus": "ACTIVE"}}},
        {"lineupSlotId": 20, "playerPoolEntry": {"player": {
            "fullName": "Maybe Tight End", "defaultPositionId": 4, "injuryStatus": "QUESTIONABLE"}}},
    ]}}]}
    rows = {r["player"]: r for r in ef.parse_rosters(payload)["Mine"]}
    assert rows["Hurt Back"]["status"] == "INJURY_RESERVE"
    assert "status" not in rows["Fine Receiver"]
    assert rows["Maybe Tight End"]["status"] == "QUESTIONABLE"
    slots = ef.parse_slots({"settings": {"rosterSettings": {"lineupSlotCounts": {
        "0": 1, "3": 1, "5": 1, "7": 1, "20": 5}}}})
    assert slots[:4] == ["QB", "WRRB_FLEX", "REC_FLEX", "SUPER_FLEX"]
    assert FL.starting_slots(slots) == ["QB", "WRRB_FLEX", "REC_FLEX", "SUPER_FLEX"]
    assert all(s in FL.SLOT_ELIGIBILITY for s in FL.starting_slots(slots))
    lineup = FL.lineup([{"player": "QB1", "position": "QB"}, {"player": "QB2", "position": "QB"}],
                       ["QB", "SUPER_FLEX"], {},
                       {"QB1": {"position": "QB", "fp_ppr": 20.0}, "QB2": {"position": "QB", "fp_ppr": 18.0}})
    assert {s["player"] for s in lineup["starters"]} == {"QB1", "QB2"}, "ESPN's OP seat starts a second QB"


def test_yahoo_rosters_carry_his_status():
    got = yf.parse_rosters({"team": [
        [{"name": "T"}], {"roster": {"0": {"players": {
            "0": {"player": [[{"name": {"full": "Hurt Back"}}, {"display_position": "RB"},
                              {"status": "IR-R"}]]},
            "1": {"player": [[{"name": {"full": "Fine Receiver"}}, {"display_position": "WR"}]]},
        }}}}]})
    rows = {r["player"]: r for r in got["T"]}
    assert rows["Hurt Back"]["status"] == "IR-R" and FW.is_out(rows["Hurt Back"]["status"])
    assert "status" not in rows["Fine Receiver"]


def test_every_desk_hands_its_platform_s_statuses_to_the_week_and_the_trades():
    server = _src("server.py")
    for name, nxt in (("_league_desk_espn", "\n    # --- accounts"), ("_league_desk_yahoo", "\n    # --- Yahoo's connection")):
        start = server.index(f"    def {name}(")
        body = server[start:server.index(nxt, start)]
        assert "statuses[r[\"player\"]]" in body or 'r["status"] for r in mine if r.get("status")' in body, name
        assert "fantasyweek.with_week(season_means, week_doc, league_names, statuses=statuses)" in body, name
        assert "fantasy_trade.generate(mine, rosters, slots, scoring, season_means,\n" in body, name
        assert "statuses=statuses)\n                  if mine and rosters else [])" in body, name
        assert "statuses=statuses, trades=trades)" in body, name
    for name in ("_league_desk", "_league_desk_espn", "_league_desk_yahoo"):
        start = server.index(f"    def {name}(")
        body = server[start:server.index("\n    def ", start + 10)]
        assert "if week_doc else season_means)" not in body, \
            f"{name}: with no week file the league's statuses and the logs still stand"
    sleeper = server[server.index("    def _league_desk("):server.index("    def _league_desk_espn(")]
    assert "fantasy_trade.deadline_passed(lset.get(\"leg\"), lset.get(\"trade_deadline\"))" in sleeper
    assert 'out["trade_summary"]["closed_after_week"] = closed' in sleeper


# --- trades and the bid -------------------------------------------------------------------
def test_trades_close_at_the_league_s_deadline():
    assert FT.deadline_passed(15, 11) == 11
    assert FT.deadline_passed(11, 11) is None, "the deadline week itself is still open"
    assert FT.deadline_passed(15, 99) is None and FT.deadline_passed(15, 0) is None
    assert FT.deadline_passed(None, 11) is None and FT.deadline_passed("x", 11) is None


def test_a_man_out_for_weeks_is_worth_nothing_to_a_trade():
    for status in ("IR", "INJURY_RESERVE", "IR-R", "PUP-P", "SUSP", "Sus", "SUSPENSION", "NFI-R"):
        assert FT.long_out(status), status
    for status in ("Out", "O", "Questionable", "", None):
        assert not FT.long_out(status), status
    means = {"Their RB IR": {"position": "RB", "fp_ppr": 22.0, "receptions": 3.0},
             "Their WR": {"position": "WR", "fp_ppr": 12.0, "receptions": 6.0},
             "My WR1": {"position": "WR", "fp_ppr": 15.0, "receptions": 7.0},
             "My WR2": {"position": "WR", "fp_ppr": 11.0, "receptions": 5.0},
             "My WR3": {"position": "WR", "fp_ppr": 10.0, "receptions": 5.0},
             "My RB": {"position": "RB", "fp_ppr": 8.0, "receptions": 2.0},
             "Their RB2": {"position": "RB", "fp_ppr": 7.0, "receptions": 2.0}}
    statuses = {"Their RB IR": "IR", "Their WR": "Out", "My WR3": "IR-R"}
    mine = [{"player": n, "position": means[n]["position"]} for n in ("My WR1", "My WR2", "My WR3", "My RB")]
    theirs = [{"player": n, "position": means[n]["position"]} for n in ("Their RB IR", "Their WR", "Their RB2")]
    assert [r["player"] for r in FT.tradeable(theirs, statuses)] == ["Their WR", "Their RB2"], \
        "out one week is not out for the season"
    before = FT.generate(mine, {"Rival": theirs}, ["RB", "WR", "WR"], {}, means)
    assert any("Their RB IR" in t["get"] for t in before), "the fixture must tempt the old desk"
    after = FT.generate(mine, {"Rival": theirs}, ["RB", "WR", "WR"], {}, means, statuses=statuses)
    named = [p for t in after for p in t["get"] + t["give"]]
    assert "Their RB IR" not in named and "My WR3" not in named, after
    assert theirs[0]["player"] == "Their RB IR", "the rosters were changed in place"


def test_the_bid_is_full_in_the_playoffs():
    assert FWV._weeks_left(15, 15) is None and FWV._weeks_left(17, 15) is None
    assert FWV._weeks_left(14, 15) == 1 and FWV._weeks_left(6, 15) == 9
    playoff = FWV.bid(7.0, "RB", 40, FWV._weeks_left(15, 15))
    assert playoff == FWV.bid(7.0, "RB", 40, None) and playoff["high"] >= 10, playoff


def test_the_drop_never_names_a_man_on_ir_in_any_spelling():
    mine = [{"player": "Starter", "position": "WR"}, {"player": "Bench IR", "position": "WR"},
            {"player": "Bench Fine", "position": "WR"}]
    means = {"Starter": {"fp_ppr": 15.0}, "Bench IR": {"fp_ppr": 1.0}, "Bench Fine": {"fp_ppr": 5.0}}
    best = {"starters": [{"player": "Starter"}]}
    for status in ("IR", "INJURY_RESERVE", "IR-R", "PUP-P"):
        got = FWV.drop_candidate(mine, best, means, ["WR"], {"Bench IR": status})
        assert got["player"] == "Bench Fine", status


# --- the free panels ----------------------------------------------------------------------
def test_the_usage_board_carries_only_men_who_played_their_team_s_latest_game():
    conn = db.connect(":memory:")
    _seed(conn, range(1, 7))
    board = {r["player"]: r for r in F.usage_board(conn, 2026)}
    assert "Gone Three" not in board and "Gone One" not in board
    assert board["Every Week"]["last_week"] == 6
    assert board["Bye Week"]["last_week"] == 6
    assert board["Traded Back"]["team"] == "KC", "his team is his latest game's"


def test_an_heir_is_named_once_and_never_while_out_himself():
    usage = [{"player": "Heir", "team": "WAS", "position": "WR", "season": 0.18, "l4": 0.15,
              "last": 0.25, "delta": 0.10, "last_week": 14},
             {"player": "Out Heir", "team": "WAS", "position": "WR", "season": 0.22, "l4": 0.2,
              "last": 0.2, "delta": 0.0, "last_week": 14}]
    injuries = [{"team": "WAS", "player": "Hurt One", "position": "WR", "status": "Out"},
                {"team": "WAS", "player": "Hurt Two", "position": "WR", "status": "IR"},
                {"team": "WAS", "player": "Out Heir", "position": "WR", "status": "Out"}]
    got = WV.vacancies(injuries, usage)
    assert [r["player"] for r in got] == ["Heir"], got
    row = got[0]
    assert row["hurt"] == "Hurt One" and row["hurt_also"] == ["Hurt Two", "Out Heir"]
    assert "Hurt One, Hurt Two and Out Heir are out" in row["why"]
    assert row["share"] == 0.25 and abs((row["share"] - row["delta"]) - 0.15) < 1e-9, \
        "the bar's before (share - delta) is his four games before, on the same basis"
    assert row["share_season"] == 0.18


def test_the_panels_say_which_week_they_are_about():
    build = _src("fantasy_build.py")
    assert '"usage_through_week": through["week"],' in build and "fantasy.games_through(weekly)" in build
    page = _src("web", "js", "fantasy.js")
    assert "function ffThroughHTML(d)" in page
    assert "ffThroughHTML(d) + waiverBoardHTML(d.waivers)" in page
    assert page.count("${ffThroughHTML(d)}") == 1, "the usage room says it too"


# --- the page -----------------------------------------------------------------------------
def test_a_failing_sleeper_keeps_the_link():
    page = _src("web", "js", "fantasy.js")
    start = page.index("async function renderSleeperZone(")
    body = page[start:page.index("\nfunction renderSleeperPanel(", start)]
    catch = body[body.index("  } catch (e) {"):]
    assert catch.index("if (e && e.noSuchUser)") < catch.index('localStorage.removeItem("ff_user")'), \
        "only a username Sleeper says does not exist unlinks"
    assert "gone.noSuchUser = true;" in body
    assert "Your league is still linked." in catch


def test_the_lineup_says_a_man_has_missed_games_and_the_room_says_its_age():
    week = _src("web", "js", "fantasyweek.js")
    seat = week[week.index("  function seat(wk, points) {"):]
    seat = seat[:seat.index("\n  }\n")]
    assert "if (wk.absent) {" in seat and "missed last game" in seat
    assert "function builtLine(w)" in week and "${builtLine(w)}" in week
    assert ".astimezone().isoformat(" in _src("engine", "fantasyweek.py"), \
        "the stamp carries its offset, so the page can say how old it is"


def test_a_closed_deadline_says_so_on_the_page():
    app = _src("web", "js", "fantasy.js")
    fn = app[app.index("function ffTradesHTML(d) {"):]
    fn = fn[:fn.index("\n}\n")]
    assert "sum.closed_after_week" in fn


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                ran += 1
                print(f"  ok  {name}")
            except AssertionError as exc:
                fails += 1
                print(f"  FAIL {name}: {exc}")
            except Exception as exc:                          # noqa: BLE001
                fails += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"\n{ran} tests passed." if not fails else f"\n{fails} failed")
    sys.exit(1 if fails else 0)
