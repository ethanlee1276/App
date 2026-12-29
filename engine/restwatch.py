"""NFL rest watch — who is safe, who is dead, and who might sit starters.

The December trap the incentive tracker does not cover: a team that has
already clinched rests starters in its LAST game — so a prop priced off a
player's season-long usage is a bet on a rotation that no longer exists.
"Recommend props accordingly" means three different strengths of claim,
and this module is careful to keep them apart:

* **Certain, computed** — from our own ingested finals, using only
  dominance arguments that hold REGARDLESS of the league's tiebreakers:

    - *division clinched*: every division rival's best possible finish is
      strictly worse than this team's worst possible finish. A division
      title is a berth, so the berth is certain.
    - *eliminated*: at least seven conference teams are guaranteed to
      finish strictly ahead. At most four of them can be division
      winners, so at least three occupy wildcard seats — all seven seeds
      are gone.
    - *a playoff place* (28 December 2026): too few clubs can still reach
      its points for all the wild cards to go to others (engine/stakes.
      certain).

  These tests miss clinches that arrive via tiebreakers (they fire a
  week later than the league's official X's) but they NEVER claim a
  status falsely — a board should be late before it is wrong. Where the
  playoff page has been built this season, its own proofs, the ties
  included, are read with them (engine/stakes.raced).

* **Risk, computed** — a club already in gets a REST RISK flag in its
  last game of the regular season, and only there. It decorates matching
  prop cards as a warning and never gates, because coaches differ.
  Until 29 December 2026 it was meant to run from Week 15, and an
  eliminated club got a SHUTDOWN RISK flag; eleven seasons (2015 to 2025,
  engine/stakes) say neither is so: two games from the end a club already
  in plays its men as ever (overs +1.7 points, standard error 3.0), and a
  club already out does to the last (+1.2, 2.1).

* **Announced, curated** — "coach says starters sit Sunday" is beat-writer
  reporting with no feed, so it lives in data/nfl_rest_watch.json exactly
  like the incentive table. An announced rest is the one thing strong
  enough to GATE: the prop flips to Pass, because a bet on a player whose
  own coach benched him is not a model edge, it is a stale price.
"""

from __future__ import annotations

import datetime as _dt
import json
from pathlib import Path

from .divisions import NFL as NFL_DIVISIONS

REST_PATH = Path("data/nfl_rest_watch.json")
REGULAR_SEASON_GAMES = 17
#: The week the page starts listing who is in and who is out (engine/spots.LATE_FROM_WEEK is the same week).
RISK_FROM_WEEK = 15
#: The regular season's last week. The games table holds the playoffs too (weeks 19 to 22), and a playoff game is no
#: part of a record, of the games left, or of who has clinched.
LAST_WEEK = 18


def load_rest_watch(path: Path | str | None = None) -> dict:
    p = Path(path if path is not None else REST_PATH)
    try:
        raw = json.loads(p.read_text()) if p.is_file() else {}
        if not isinstance(raw, dict):
            raw = {}
    except (ValueError, OSError):
        raw = {}
    entries = [e for e in (raw.get("entries") or []) if isinstance(e, dict)
               and e.get("team")]
    return {"season": raw.get("season"), "entries": entries}


def _week_no(period: str) -> int | None:
    """"014" (how the games table keeps an NFL week, engine/ingest.nfl_game_rows) and "2026-W14" (how a bet is dated)
    → 14; anything else → None. Only the second was read until 29 December 2026, so on the site itself the week was
    always 0: no flag was ever raised and a rest announced for a week never counted."""
    s = str(period or "").split("-W")[-1].strip()
    return int(s) if s.isdigit() and len(s) <= 3 else None


def standings(hconn, season: int) -> dict:
    """{team: wins/losses/ties/played/remaining/pts/max_pts} from our own
    finals. Points = 2W + T, so ties never force a float comparison into
    the certainty math.

    ``week`` IS THE WEEK BEING PLAYED: the newest week with a final while
    any of its games is still to come, the one after it once they are all
    in (28 December 2026). It moved on with the week's first final, so
    from Friday morning the board spoke of next week, and a rest announced
    for week 18 stopped counting once Saturday's games were in, a day
    before the starters it was about were due to sit."""
    rows = hconn.execute(
        "SELECT home, away, home_score, away_score, period FROM games "
        "WHERE sport='nfl' AND season=? AND home_score IS NOT NULL",
        (season,)).fetchall()
    out = {t: {"wins": 0, "losses": 0, "ties": 0, "played": 0}
           for t in NFL_DIVISIONS}
    last_week, beaten = 0, set()
    for r in rows:
        h, a = r["home"], r["away"]
        wk = _week_no(r["period"]) or 0
        if h not in out or a not in out:
            continue
        last_week = max(last_week, wk)
        if wk > LAST_WEEK:
            if r["home_score"] != r["away_score"]:
                beaten.add(a if float(r["home_score"]) > float(r["away_score"]) else h)
            continue
        hs, as_ = float(r["home_score"]), float(r["away_score"])
        for t in (h, a):
            out[t]["played"] += 1
        if hs == as_:
            out[h]["ties"] += 1
            out[a]["ties"] += 1
        else:
            w, l = (h, a) if hs > as_ else (a, h)
            out[w]["wins"] += 1
            out[l]["losses"] += 1
    for t, s in out.items():
        s["pts"] = 2 * s["wins"] + s["ties"]
        s["remaining"] = max(0, REGULAR_SEASON_GAMES - s["played"])
        s["max_pts"] = s["pts"] + 2 * s["remaining"]
    waiting = [(_week_no(r[0]), r[1], r[2]) for r in hconn.execute(
        "SELECT period, home, away FROM games WHERE sport='nfl' AND season=? AND home_score IS NULL", (season,))]
    to_come = {w for w, _h, _a in waiting}
    #: Every club with a playoff game on the schedule, played or not.
    bracket = {t for w, h, a in waiting if (w or 0) > LAST_WEEK for t in (h, a)} | {
        t for r in rows if (_week_no(r["period"]) or 0) > LAST_WEEK for t in (r["home"], r["away"])}
    return {"teams": out, "week": last_week + (last_week not in to_come) if last_week else 0,
            "beaten": beaten, "bracket": bracket}


def picture(hconn, season: int | None = None,
            rest_path: Path | str | None = None, out_men=(), race_path: Path | str | None = None,
            told=()) -> dict:
    """Every team's status, under the certainty rules stated above, and in
    ``final_week`` the first men no over is taken on (engine/stakes):
    ``out_men`` are the players already ruled out, ``told`` rests read off the
    news, in the hand-kept file's form (engine/restnews, behind its switch)."""
    from . import stakes
    from .seasons import season_of
    season = int(season or season_of("nfl", _dt.date.today().isoformat()))
    st = standings(hconn, season)
    teams, week = st["teams"], st["week"]
    conf_of = {t: cd[0] for t, cd in NFL_DIVISIONS.items()}
    sure = stakes.certain(teams, NFL_DIVISIONS)
    race = stakes.raced(season, race_path)
    for t in teams:
        proved = race.get(t) or {}
        if proved.get("division") or (proved.get("in") and t not in sure):
            sure[t] = "division" if proved.get("division") else "berth"
    out = {}
    for t, s in teams.items():
        ahead_for_sure = sum(
            1 for r in teams
            if r != t and conf_of[r] == conf_of[t]
            and teams[r]["pts"] > s["max_pts"])
        eliminated = (s["played"] > 0 and ahead_for_sure >= 7) or bool((race.get(t) or {}).get("out"))
        status = ("clinched the division" if sure.get(t) == "division"
                  else "clinched a playoff place" if t in sure
                  else "eliminated" if eliminated else "in the hunt")
        if week > LAST_WEEK:              # the playoffs: who won its division in December is no news about this game
            # (proved, or said nothing: until the bracket is on the schedule a club that got in on a tie is in neither)
            status = ("eliminated" if t in st["beaten"] or (eliminated and t not in st["bracket"])
                      else "in the playoffs" if t in sure or t in st["bracket"] else "in the hunt")
        risk = ""
        if t in sure and s["remaining"] == 1 and week <= LAST_WEEK:
            risk = "rest risk"
        out[t] = {**{k: s[k] for k in ("wins", "losses", "ties",
                                       "remaining")},
                  "status": status, "risk": risk, "note": ""}
    announced = []
    for e in [*load_rest_watch(rest_path)["entries"], *told]:
        team = str(e.get("team") or "").upper()
        wk = e.get("week")
        if team in out and (wk is None or int(wk) == week):
            out[team]["risk"] = "announced rest"
            out[team]["note"] = str(e.get("note") or "")
            announced.append(team)
    return {"season": season, "week": week, "teams": out,
            "announced": sorted(set(announced)),
            "final_week": stakes.final_week(hconn, season, teams, sure, race, announced, out_men),
            "active": week >= RISK_FROM_WEEK or bool(announced),
            "note": "" if week >= RISK_FROM_WEEK else (
                f"Who is in and who is out is listed from week {RISK_FROM_WEEK}. A team already in the playoffs rests "
                f"its first-choice players, if at all, in week {LAST_WEEK}.")}


def decorate(recommendations: list[dict], pic: dict) -> dict:
    """Apply the three strengths of claim to matching prop cards.

    Announced rest GATES: recommended flips off, the grade says Pass, and
    the reason names the coach's decision — the journal gate then skips
    it like any other non-recommendation. Computed risks WARN: a reason
    the human weighs, with the probability untouched.
    """
    teams = pic.get("teams") or {}
    gated = warned = 0
    for r in recommendations:
        t = str(r.get("team") or "").upper()
        s = teams.get(t)
        if not s or not s.get("risk"):
            continue
        if s["risk"] == "announced rest":
            r["recommended"] = False
            r["grade"] = "Pass"
            r.setdefault("reasons", []).insert(0,
                f"Announced rest: {t} is sitting starters this week"
                + (f" — {s['note']}" if s.get("note") else "")
                + ". A season-usage prop on a benched rotation is a stale "
                  "price, not an edge")
            gated += 1
        else:
            r.setdefault("reasons", []).append(
                f"Playoff picture: {t} is already in the playoffs and this is its last game of the regular season. "
                f"Its first-choice players may sit or leave early")
            warned += 1
    return {"gated": gated, "warned": warned}
