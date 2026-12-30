#!/usr/bin/env python3
"""Live NFL, CFB, NBA and WNBA scores → web/data/live_{league}.json.

    python3 livescore_build.py
    python3 livescore_build.py --league cfb

THE GAP THIS CLOSES, named by `live_build.py`'s own docstring on the day
it shipped: "MLB, NFL, NBA, WNBA and CFB never got the same treatment."

That file exists because live MLB scores were read out of
`data/mlb_recommendations.json` — 8MB, 923 props, seven minutes thirty-nine
seconds to build — so a score that changes every pitch waited on the whole
model and the site showed games 8-15 minutes behind. Nothing was broken; it
was wired to the wrong file.

MLB got its own fast clock. The other four did not, and `app.js`'s
LIVE_FEEDS still points them at the model boards: NFL at
`data/recommendations.json`, CFB at `data/cfb.json`, NBA and WNBA at
theirs. Same bug, four leagues, still live. NFL is the worse of the two
footballs because it at least CALLS `livescores.attach_live` — inside
nfl_build, behind the whole board. College never called it at all, so its
live scores are whatever the last slate build happened to record.

WHAT THIS COSTS. One request per league per poll, cached 30 seconds by
`fetch_text`, and ZERO odds credits — ESPN's scoreboard is keyless. Four
requests where the alternative is four model builds.

WHAT THIS DELIBERATELY DOES NOT CARRY, copied from live_build.py because
the reasoning is the same: no props, no prices, no edges. Scores and game
state only. That keeps it cheap and keeps it out of the paywall's way — a
score is a public fact and `engine/gate.py` has no reason to redact one.
The odds grid and the live win-probability track still come from the model
board, where they belong and where their latency does not matter; the
front end MERGES the two rather than replacing one with the other.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import time as _time
from pathlib import Path

from engine.sources.fetch import DataUnavailable
from engine.sources import livescores as _livescores
from engine.sources.livescores import ESPN_SCOREBOARD, fetch_rows

#: The scoreboard's cache: the score, the clock, the down and distance.
#: SHORTER THAN ONE PASS OF THE LOOP, so every pass reads ESPN rather
#: than its own last copy. This was twenty, on the argument that shorter
#: buys nothing under a twelve-second loop — but twenty outlived a pass,
#: so the score and clock moved on every OTHER write, about every
#: thirty-three seconds, while the plays beside them moved every sixteen.
#: Ethan, 2026-10-25: "the play-by-play, the score, all of it is very
#: delayed." One keyless request per league per pass.
TTL = 4

#: How many game summaries one pass fetches AT ONCE. A pass read them one
#: after another, so on a Sunday at one o'clock — eight games under the
#: cap — the last game's plays waited on the seven before it, and the
#: whole pass (and so the next one) waited on all eight. Four at a time,
#: and processed four at a time, so no more than four summaries are ever
#: in memory together on this one-vCPU box (it was one before; the cap
#: that keeps the requests bounded is PLAYS_MAX_GAMES, unchanged).
SUMMARY_WORKERS = 4

#: Plays on a card: about one drive's worth.
PLAYS_PER_GAME = 6

#: HOCKEY'S CARD ROWS FROM THE LEAGUE'S OWN EVENTS (2026-11-24; Ethan: "We
#: want all the live pages to match each other"). The game page says each
#: hockey play from the NHL's own feed (js/rinkcast.js), who shot and who
#: saved it; ESPN's rows on the card name one player and a label. The rink
#: pass puts the newest few of those events on the card (`rink_plays`), and
#: the Live tab says them as the game page does. A whistle is the game
#: page's, as ESPN's stoppages are (espnplays.card_noise).
RINK_CARD_SKIP = frozenset({"stoppage"})


def card_rink(rink: dict) -> list[dict]:
    """The card's few rows from a rink block: its newest events, newest last."""
    ev = [e for e in (rink or {}).get("events") or []
          if isinstance(e, dict) and e.get("kind") and e.get("kind") not in RINK_CARD_SKIP]
    return ev[-PLAYS_PER_GAME:]


#: The game's recent BIG plays on its card too (espnplays.big_play): the
#: Live tab's play feed reads every game's (Real's main screen,
#: 2026-10-25), and six plays is a drive — a touchdown twenty minutes ago
#: has long left them. From the summary already in hand; no extra fetch.
BIG_PER_GAME = 8

#: The most football games one pass will fetch a summary for. A college
#: Saturday can have thirty in progress at once, a summary is a few
#: hundred kilobytes, and this box OOM-killed seven test children on
#: 2026-09-04 with nothing else unusual running. Eight summaries every
#: thirty seconds is affordable; thirty is not. Past the cap a game keeps
#: its score and loses only its plays, and the note SAYS SO — an empty
#: strip because the budget ran out and one because the game has not
#: kicked off are different facts. Scoreboard order, which is kickoff
#: order: the earliest games are the ones deepest into their drives.
PLAYS_MAX_GAMES = 8

OUT = Path("web/data")

#: Where one game's WHOLE play-by-play lives: `web/data/pbp/{league}_
#: {event}.json`, one file per live game, written on the same pass that
#: puts the last six plays on the card. Ethan, 2026-09-05: "You should be
#: able to click on each live game and see a deeper play by play." The
#: card's strip stays six plays because the fast file is polled every
#: twelve seconds by every open tab; a game's full list — 392 plays on a
#: finished WNBA game — is fetched only by a reader who opened that game.
#: Free files, like the scoreboards: scores and plays are public facts,
#: nothing priced (engine/gate.FREE_DIRS).
PBP_DIR = OUT / "pbp"

#: A deep file outlives its game by this much and is then pruned. Long
#: enough that a final can still be read the morning after; short enough
#: that a season of games does not accumulate under web/.
PBP_MAX_AGE_S = 36 * 3600


#: THE STAMP THE BROWSER DOES ARITHMETIC ON, in UTC and saying so.
#:
#: Ethan, 2026-09-06, screenshot of a live game: the park card read
#: "updated 240 min ago" while the rail beside it showed pitches from a
#: minute earlier and the topbar said "Updated 1m ago". The file was
#: fine. The label was lying.
#:
#: 240 minutes is not a coincidence — it is the America/New_York offset
#: in September, to the minute. These two lines wrote
#: `datetime.now().isoformat()`: LOCAL time on a box whose service runs
#: in Eastern, with nothing to say so. The page's `pbpAgo` appends "Z"
#: and reads it as UTC, so 18:42 Eastern was read as 18:42 UTC — four
#: hours in the past, on every live game, for as long as the card has
#: existed.
#:
#: It survived because almost every other reader SLICES this string to
#: show a clock time (`.slice(11, 16)`) rather than doing date maths on
#: it, and a sliced local stamp shows the right local time. Exactly one
#: reader subtracts it from `Date.now()`, and that is the one that broke.
#:
#: UTC with an explicit Z, so no reader has to guess. The clock-slicing
#: readers now show UTC rather than Eastern, which is why `pbpAgo` was
#: taught to handle both.
#:
#: PUBLIC AND SHARED, 2026-09-06, because the first version of this note
#: claimed this was "the only writer changed here" — and it was wrong.
#: `live_build.py` writes the deep play-by-play file the game centre
#: actually reads, with its own naive clock, so the page kept reporting
#: four hours after this was "fixed". One helper, imported, rather than
#: two builders each deciding what a timestamp is.
def utc_stamp() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _win_prob(league: str, st, home: str, away: str) -> dict | None:
    """The live win-probability block for one game, or None to show none.

    NO PREGAME LINE IS PASSED, deliberately. This builder polls every few
    seconds and holds no board; reaching for one here would put a
    paywalled file read on the fast clock for a number that matters most
    in the first quarter and barely at all after. The front end merges
    this row with the board card that already carries `game_spread`, and
    that is where the prior belongs — until then this is the score and
    the clock, which is what `basis` says it is.

    Returns None rather than a neutral 50% whenever the clock cannot be
    read: overtime, a pre-game card, a shape the feed did not give. An
    absent panel is honest; a confident coin flip on a game that has not
    kicked off is not.
    """
    from engine import livewp
    left = livewp.seconds_left(league, getattr(st, "period", None),
                               getattr(st, "clock", None))
    if left is None:
        return None
    try:
        margin = float(st.home_score) - float(st.away_score)
    except (TypeError, ValueError):
        return None
    try:
        return livewp.reading(league, home, away, margin, left)
    except Exception:                                      # noqa: BLE001
        # A sport with no measured margin SD refuses here — see
        # `gamebets._sd`. That is the right answer and it must not take
        # the scoreboard down with it: the page still wants the score.
        return None


def _row(r: dict, league: str = "") -> dict:
    """One game in the shape `app.js`'s fetchAllLive merge expects.

    `home` and `away` are the LEAGUE BOARD'S abbreviations, resolved by
    `livescores._side_key` — see its docstring for why that is the fussy
    part. The merge key is `away@home`, and a key that does not match
    does not error, it silently drops the card's lines and its chart.
    """
    st = r["live"]
    live = {
        "state": st.state,
        "home_score": st.home_score,
        "away_score": st.away_score,
        "period": st.period,
        "clock": st.clock,
        "detail": st.detail,
        "start_time": st.start_time,
    }
    # FOOTBALL ONLY, AND ONLY WHEN IT PARSED. `yard_line` and
    # `possession` are what the card art draws the ball with; basketball
    # payloads carry no situation block at all, and a football spot that
    # would not parse leaves them None. Writing the keys anyway would
    # hand the front end `null` to tell apart from "this sport has no
    # such thing", which are different facts.
    # ONLY WHEN THE CLOCK IS STOPPED FOR A REASON. Absent means play is
    # live; a key that was always there would make "" and "no delay" the
    # same fact the page has to tell apart.
    if getattr(st, "hold", ""):
        live["hold"] = st.hold
    if st.yard_line is not None:
        live["yard_line"] = st.yard_line
    if st.possession:
        live["possession"] = st.possession
    # Each side's timeouts left, football's, only when the feed gave both.
    if getattr(st, "timeouts", None):
        live["timeouts"] = dict(st.timeouts)
    # WIN PROBABILITY, and only when the clock could actually be read.
    # Written as a nested block rather than loose keys so a card can tell
    # "this game has no reading" from "this field happened to be zero" —
    # the same reason `yard_line` is absent rather than null above.
    if st.state == "live":
        _wp = _win_prob(str(league or "").lower(), st,
                        r.get("home") or "", r.get("away") or "")
        if _wp:
            live["win_prob"] = _wp
    out = {"event_id": r["event_id"], "home": r["home"], "away": r["away"],
           "home_name": r["home_name"], "away_name": r["away_name"],
           "live": live}
    # A school below Division I's own abbreviation, for the cards to name
    # it by in place of its "espn:<id>" key (livescores.parse, 2026-11-14).
    for k in ("home_abbr", "away_abbr"):
        if r.get(k):
            out[k] = r[k]
    # ESPN's own team ids, when the scoreboard gave them. A basketball
    # play names its team by id and nothing else, and these are how
    # `attach_plays` turns that id into the card's own `home`/`away` —
    # the verified route, since the summary's team dicts have not been
    # probed. Written only when present, for the reason `yard_line` is.
    if r.get("home_id"):
        out["home_id"] = r["home_id"]
    if r.get("away_id"):
        out["away_id"] = r["away_id"]
    # Where to watch it, when the scoreboard named a carrier (the Watch
    # button, Ethan 2026-10-07). Absent otherwise, for the same reason.
    if getattr(st, "tv", None) or getattr(st, "tv_local", None):
        out["tv"] = list(st.tv or [])
        out["tv_local"] = list(st.tv_local or [])
    return out


#: WHEN ESPN GOES QUIET (2026-12-03). On 2 December ESPN stopped answering the box at about 17:40Z and this builder
#: never knew: `fetch_text` handed back the last copy it kept, the copy parsed like an answer, and every file was
#: rewritten every few seconds with a fresh stamp around games frozen at that hour — the NBA's eleven read "7:00
#: PM EST" an hour after tip, hockey's three the same, college basketball's three "live" games stuck in the second
#: half since lunch (Ethan: "none of the nba games are showing they are live"). A scoreboard copy older than
#: ESPN_STALE_S after an ask is ESPN not answering; the file says so (`feed`, `note`), ESPN is then asked once every
#: ESPN_RETRY_S rather than every pass (the copy is read in between, and no game's plays are asked), and a league
#: with a second feed takes its scores, clocks and finals from it: hockey from the NHL's own score feed (the one the
#: box and rink passes already read), the NBA and the NFL from BALLDONTLIE (licensed, on its key, BALLDONTLIE_TTL
#: apart for the free plan's five asks a minute). College football, college basketball and the WNBA have none yet:
#: their files say ESPN has not answered since when, so the scores on them are from then.
ESPN_STALE_S = 180
ESPN_RETRY_S = 60
BALLDONTLIE_TTL = 30
#: An answer kept this long stands in when BALLDONTLIE refuses an ask (its plan's rate).
BALLDONTLIE_KEEP_S = 300
#: A game from the copy that started this long ago, and that no feed has live, is a day gone (ESPN quiet past one).
GONE_AFTER_H = 18
LEAGUE_WORDS = {"nfl": "NFL", "cfb": "college football", "nba": "NBA", "wnba": "WNBA", "nhl": "NHL",
                "cbb": "college basketball"}
SECOND_WORDS = {"nhl": "the NHL's own feed", "balldontlie": "BALLDONTLIE's feed"}


def _stamp_at(t: float) -> str:
    return _dt.datetime.fromtimestamp(t, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def espn_word(league: str, read: dict | None, was: dict, why: str, copy_only: bool) -> dict:
    """What this pass learned of ESPN's scoreboard: ``{"espn": "ok" | "quiet", "espn_asked_at", "espn_copy_s",
    "espn_answered_at", "espn_error"}``. ``read`` is `livescores.LAST_READ`'s word (None when the reader left none:
    no copy at all, or a stand-in); ``was`` the last file's `feed`; ``why`` the failure that left no rows. ``{}``
    when there is nothing to say (a stand-in reader that answered)."""
    t = _time.time()
    if read is None and not why:
        return {}
    asked = bool((read or {}).get("asked", not copy_only))
    age = (read or {}).get("age_s")
    failed = (read or {}).get("failed") or {}
    error = failed.get("error") or (why if read is None else "") or (was.get("espn_error") if copy_only else "")
    quiet = (age is not None and age > ESPN_STALE_S) or (read is None and bool(why))
    word = {"espn": "quiet" if quiet else "ok",
            "espn_asked_at": round(t if asked else float(was.get("espn_asked_at") or 0), 1)}
    if age is not None:
        word["espn_copy_s"] = int(age)
        word["espn_answered_at"] = _stamp_at(t - age)
    elif was.get("espn_answered_at"):
        word["espn_answered_at"] = was["espn_answered_at"]
    if quiet and error:
        word["espn_error"] = str(error)[:240]
    return word


def _et_clock(stamp: str) -> str:
    """"12:40 PM ET" for a UTC stamp, or "" when it will not read."""
    try:
        from zoneinfo import ZoneInfo
        t = _dt.datetime.strptime(str(stamp), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc)
        return t.astimezone(ZoneInfo("America/New_York")).strftime("%-I:%M %p ET")
    except Exception:                                        # noqa: BLE001
        return ""


def quiet_note(league: str, feed: dict, src: str) -> str:
    """The file's note while ESPN is quiet, in the reader's words (the Live tab shows it on an empty shelf)."""
    since = _et_clock(feed.get("espn_answered_at") or "")
    lg = LEAGUE_WORDS.get(league, league.upper())
    head = (f"ESPN's {lg} scoreboard has not answered since {since}" if since
            else f"ESPN's {lg} scoreboard is not answering")
    if src:
        return f"{head}; the scores and clocks come from {SECOND_WORDS.get(src, src)}, and the plays wait for ESPN."
    return f"{head}, so the scores here are from then."


def _int(v):
    try:
        return None if v is None or v == "" else int(round(float(v)))
    except (TypeError, ValueError):
        return None


#: Hockey's periods as ESPN writes them on a live card (the page turns P4 into OT and P5 into the shootout).
NHL_PERIOD = {"OT": "P4", "SO": "P5"}


def nhl_live(r: dict) -> dict | None:
    """The live block for one row of the NHL's score feed (`nhldata.parse_score_day`), or None before the start."""
    if r.get("live"):
        label, _, rest = str(r.get("clock") or "").partition(" ")
        rest = rest.strip()
        hold = "Intermission" if rest == "INT" else ""
        return {"state": "live", "home_score": _int(r.get("live_home_score")),
                "away_score": _int(r.get("live_away_score")), "period": NHL_PERIOD.get(label, label),
                "clock": "" if hold else rest, "hold": hold, "detail": ""}
    if r.get("final"):
        end = str(r.get("ended_in") or "")
        return {"state": "final", "home_score": _int(r.get("home_score")), "away_score": _int(r.get("away_score")),
                "period": "Final" + (f"/{end}" if end in ("OT", "SO") else ""), "clock": "", "hold": "",
                "detail": ""}
    return None


def nhl_second(league: str = "nhl", fetch_day=None, today: _dt.date | None = None) -> dict:
    """{(away, home): game} off the NHL's own score feed, today's and yesterday's on the Eastern clock."""
    if fetch_day is None:
        from engine.sources import nhldata
        from engine.sources.fetch import fetch_json

        def fetch_day(d):
            return fetch_json(f"{nhldata.API}/score/{d}", f"nhl_live_score_{d}.json", ttl=NHL_BOX_TTL)
    out = {}
    for key, r in _nhl_feed(fetch_day, today).items():
        out[key] = {"id": r.get("game_id"), "home": r.get("home"), "away": r.get("away"),
                    "home_name": r.get("home_name") or "", "away_name": r.get("away_name") or "",
                    "start": r.get("start") or "", "live": nhl_live(r)}
    return out


_BDL_CLOCK = re.compile(r"\d{1,2}:\d{2}(?:\.\d)?|\b\d{1,2}\.\d\b")
_BDL_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")


def bdl_live(g: dict) -> dict | None:
    """The live block for one of BALLDONTLIE's games (`balldontlie.normalize`), or None before the start."""
    state, p = g.get("state"), _int(g.get("period")) or 0
    if state == "live":
        status = str(g.get("status") or "").lower()
        hold = "Halftime" if "half" in status else ("End of period" if status.startswith("end") else "")
        tick = _BDL_CLOCK.findall(str(g.get("clock") or ""))
        return {"state": "live", "home_score": _int(g.get("home_score")), "away_score": _int(g.get("away_score")),
                "period": f"Q{p}" if p else "", "clock": "" if hold else (tick[-1] if tick else ""), "hold": hold,
                "detail": ""}
    if state == "final":
        return {"state": "final", "home_score": _int(g.get("home_score")), "away_score": _int(g.get("away_score")),
                "period": "Final" + ("/OT" if p > 4 else ""), "clock": "", "hold": "", "detail": ""}
    return None


def bdl_code(league: str, code) -> str:
    """BALLDONTLIE's club code as the board writes it (the NFL's WSH and LAR are the board's WAS and LA)."""
    c = str(code or "").strip().upper()
    if not c:
        return ""
    if league == "nfl":
        c = _livescores.ESPN_ABBR.get(c, c)
    from engine import divisions
    return divisions.canonical(league, c)


def bdl_second(league: str, ask=None, today: _dt.date | None = None, cache_dir: Path | None = None) -> dict:
    """{(away, home): game} off BALLDONTLIE for the NBA or the NFL, today's and yesterday's on the Eastern clock.
    ``{}`` without a key. One ask a BALLDONTLIE_TTL, kept on disk between passes (each pass is its own process);
    an ask it refuses (its plan's rate) leaves the last answer standing for BALLDONTLIE_KEEP_S."""
    from engine.sources import balldontlie as BDL
    from engine.sources.fetch import CACHE_DIR
    if league not in BDL.SPORTS:
        return {}
    if ask is None:
        if not BDL.enabled():
            return {}
        ask = BDL.games
    day = today or _et_today()
    path = Path(cache_dir or CACHE_DIR) / f"bdl_{league}_live.json"
    games, age = None, None
    try:
        age = _time.time() - path.stat().st_mtime
        if age < BALLDONTLIE_TTL:
            games = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    if games is None:
        try:
            games = ask(league, [(day - _dt.timedelta(days=1)).isoformat(), day.isoformat()])
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_name(path.name + ".tmp")
            tmp.write_text(json.dumps(games), encoding="utf-8")
            os.replace(tmp, path)
        except Exception:                                    # noqa: BLE001
            try:
                games = json.loads(path.read_text(encoding="utf-8")) if age is not None and age < BALLDONTLIE_KEEP_S \
                    else []
            except (OSError, ValueError):
                games = []
    out = {}
    for g in games or []:
        if not isinstance(g, dict):
            continue
        away, home = bdl_code(league, g.get("away")), bdl_code(league, g.get("home"))
        if not away or not home:
            continue
        status = str(g.get("status") or "")
        out[(away, home)] = {"id": g.get("id"), "home": home, "away": away,
                             "home_name": g.get("home_name") or "", "away_name": g.get("away_name") or "",
                             "start": status if _BDL_ISO.match(status) else "", "live": bdl_live(g)}
    return out


#: Each league's second feed, read only while ESPN is quiet: (reader, the source's name on the file).
SECOND_FEEDS = {"nhl": (nhl_second, "nhl"), "nba": (bdl_second, "balldontlie"), "nfl": (bdl_second, "balldontlie")}


def second_feed(league: str) -> tuple:
    """({(away, home): game}, source) from the league's second feed, or ({}, "") when it has none or it failed."""
    entry = SECOND_FEEDS.get(league)
    if not entry:
        return {}, ""
    reader, src = entry
    try:
        got = reader(league) or {}
    except Exception:                                        # noqa: BLE001
        got = {}
    return got, (src if got else "")


def _et_day(start: str) -> _dt.date | None:
    """The Eastern date of an ISO start, or None when it will not read."""
    try:
        from zoneinfo import ZoneInfo
        t = _dt.datetime.fromisoformat(str(start).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=_dt.timezone.utc)
        return t.astimezone(ZoneInfo("America/New_York")).date()
    except Exception:                                        # noqa: BLE001
        return None


def _started_h(start: str) -> float | None:
    try:
        t = _dt.datetime.fromisoformat(str(start).replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=_dt.timezone.utc)
        return (_dt.datetime.now(_dt.timezone.utc) - t).total_seconds() / 3600
    except (TypeError, ValueError):
        return None


def _lay(g: dict, lv: dict, league: str, src: str) -> None:
    """The second feed's state, score, period and clock onto one game's live block; the copy's football spot,
    timeouts and win chance go (they are as old as the copy), and a live game's chance is read again."""
    live = g["live"]
    for k in ("state", "home_score", "away_score", "period", "clock", "detail"):
        live[k] = lv.get(k, live.get(k))
    if lv.get("hold"):
        live["hold"] = lv["hold"]
    else:
        live.pop("hold", None)
    for k in ("yard_line", "possession", "timeouts", "win_prob"):
        live.pop(k, None)
    if live["state"] == "live":
        from types import SimpleNamespace
        wp = _win_prob(league, SimpleNamespace(period=live["period"], clock=live["clock"],
                                               home_score=live["home_score"], away_score=live["away_score"]),
                       g.get("home") or "", g.get("away") or "")
        if wp:
            live["win_prob"] = wp
    g["scores_from"] = src


def overlay_second(games: list, second: dict, league: str, src: str) -> int:
    """Lay the second feed onto the copy's games (matched on AWAY@HOME, the merge key), add today's games the
    copy never had (a new day while ESPN is quiet), and drop the copy's games from a day gone. Returns how many
    games the second feed spoke for."""
    today = _et_today()
    seen, n = set(), 0
    for g in games:
        key = (g.get("away"), g.get("home"))
        r = second.get(key)
        if r is None:
            continue
        seen.add(key)
        if r.get("live"):
            _lay(g, r["live"], league, src)
            n += 1
    for key, r in second.items():
        if key in seen:
            continue
        lv, start = r.get("live"), str(r.get("start") or "")
        if not (lv and lv.get("state") == "live") and _et_day(start) != today:
            continue
        g = {"event_id": f"{src}-{r.get('id')}", "home": r.get("home"), "away": r.get("away"),
             "home_name": r.get("home_name") or "", "away_name": r.get("away_name") or "",
             "live": {"state": "scheduled", "home_score": None, "away_score": None, "period": "", "clock": "",
                      "detail": "", "start_time": start}}
        if lv:
            _lay(g, lv, league, src)
        games.append(g)
        n += 1
    keep = []
    for g in games:
        h = _started_h(g["live"].get("start_time") or "")
        if g["live"].get("state") == "live" or h is None or h < GONE_AFTER_H:
            keep.append(g)
    games[:] = keep
    return n


def build(league: str, pbp_dir: Path | None = None,
          prev: dict | None = None) -> dict:
    """`{"games": [...], "generated_at": ...}` — or an honest empty board.

    A feed that cannot be reached returns NO GAMES rather than raising,
    exactly as `live_build.build` does. This runs every few seconds beside
    a live site; one unreachable poll must not take the page down, and an
    empty scoreboard is a true statement about what we know right now.

    THE NOTE IS NOT DECORATION. An empty list with no note and an empty
    list because ESPN refused the request look identical to every reader
    downstream, and this repo has been bitten by that shape enough times
    to spell it out — see engine/census.py and the college board that
    "showed nothing on opening Saturday and both logs lied about it".
    """
    now = utc_stamp()
    # ESPN QUIET: the last file said so, and it was asked under ESPN_RETRY_S ago — read the kept copy, ask nothing.
    was = ((prev or {}).get("feed") or {}) if isinstance(prev, dict) else {}
    copy_only = (was.get("espn") == "quiet"
                 and _time.time() - float(was.get("espn_asked_at") or 0) < ESPN_RETRY_S)
    _livescores.LAST_READ.pop(league, None)
    rows, why = None, ""
    try:
        rows = fetch_rows(league, ttl=TTL, copy_only=True) if copy_only else fetch_rows(league, ttl=TTL)
    except DataUnavailable as exc:
        why = f"{league.upper()} scoreboard unreachable — {exc}"
    except Exception as exc:                                 # noqa: BLE001
        why = (f"{league.upper()} scoreboard unreadable — "
               f"{type(exc).__name__}: {exc}")
    feed = espn_word(league, _livescores.LAST_READ.get(league), was, why, copy_only)
    quiet = feed.get("espn") == "quiet"
    second, src = second_feed(league) if quiet else ({}, "")
    if rows is None and not second:
        out = {"generated_at": now, "league": league, "games": [], "note": why}
        if quiet:
            out["feed"] = feed
        return out
    games = [_row(r, league) for r in rows or []]
    if second:
        feed["scores_from"] = src
        feed["second_games"] = overlay_second(games, second, league, src)
    games.sort(key=lambda g: (g["live"]["start_time"] or "", g["event_id"]))
    out = {"generated_at": now, "league": league, "games": games}
    if quiet:
        out["feed"] = feed
        out["note"] = quiet_note(league, feed, src)
    elif feed:
        out["feed"] = feed
    # A player's birthday on his game (engine/rosters.attach_birthdays,
    # Real's touch) — first, so the deep files written below carry it too.
    try:
        from engine.rosters import attach_birthdays
        attach_birthdays(games, league, Path(pbp_dir).parent if pbp_dir else OUT)
    except Exception:                                        # noqa: BLE001
        pass
    _carry_box(games, prev)
    # NO PLAYS ASKED OF A HOST THAT IS NOT ANSWERING: each live game's summary would fail as the scoreboard did (or
    # hand back its own old copy), on every pass. The page says the play feed could not be reached and keeps the
    # score; hockey's rink still comes from the league's own feed (nhl_rink_pass).
    if quiet:
        for g in games:
            g["plays_state"] = "unreachable" if g["live"]["state"] == "live" else "idle"
        out["plays_note"] = "ESPN not answering — no plays asked"
        return out
    out["plays_note"] = attach_plays(games, league, pbp_dir=pbp_dir,
                                     prev=prev)
    return out


def _round_robin(live: list[dict], league: str,
                 pbp_dir: Path | None) -> list[dict]:
    """Live games, LEAST RECENTLY SERVED FIRST.

    THE CAP WAS A RANKING, AND IT NEVER MOVED. `PLAYS_MAX_GAMES` was
    chosen against a measured constraint — a summary is a few hundred
    kilobytes and this box OOM-killed seven test children on 2026-09-04
    — so raising it is not the fix. The bug was that the same eight
    games won the cap on every pass: the order was the scoreboard's,
    which is kickoff order, and kickoff order does not change during a
    game. On a September Saturday the early window held the budget for
    three hours and every other college game had no plays on its card
    and NO DEEP FILE AT ALL, so opening it showed nothing. Ethan,
    2026-09-19: "none of the live play by play is working for CFB
    games."

    The deep file's own mtime is the cursor — a game that has never been
    served has no file and sorts first, and one served a moment ago
    sorts last. Nothing is stored between passes and nothing has to be:
    the answer is already on disk. Thirty live games against a cap of
    eight now means every game is refreshed about every four passes,
    which on the loop's fast clock is well under a minute, rather than
    twenty-two games never being fetched at all.

    Same ceiling, same requests per pass, all of the slate.
    """
    if pbp_dir is None:
        return list(live)

    def served_at(g: dict) -> float:
        try:
            return (Path(pbp_dir) /
                    f"{league}_{g['event_id']}.json").stat().st_mtime
        except OSError:
            return 0.0                 # never served: it goes first

    return sorted(live, key=served_at)


def _carry_forward(waiting: list[dict], league: str,
                   prev: dict | None) -> int:
    """Give a game past the cap the plays it had LAST pass. Returns how
    many were carried.

    Without this the round robin trades one failure for another: a card
    would show six plays on the pass it was fetched and an empty strip
    on the next three, so the strip would blink rather than lag. A play
    list a few passes old is the honest thing to show while the budget
    is elsewhere, and `plays_state` says which it is so the page can
    word it.

    ``prev`` is the fast file already on disk — ONE small read for the
    whole league, not one per game. Re-reading each deep file here would
    put the cost back exactly where the cap took it out.
    """
    if not waiting or not prev:
        return 0
    was = {str(g.get("event_id") or ""): g
           for g in (prev.get("games") or []) if isinstance(g, dict)}
    n = 0
    for g in waiting:
        old = was.get(str(g.get("event_id") or "")) or {}
        plays = old.get("plays")
        if not plays:
            continue
        g["plays"] = plays
        if old.get("big"):
            g["big"] = old["big"]
        if old.get("drive"):
            g["drive"] = old["drive"]
        if old.get("players"):
            g.setdefault("players", old["players"])
        g["plays_state"] = "carried"
        n += 1
    return n


def _summaries(league: str, games: list[dict]):
    """Each game's summary, IN ORDER, fetched SUMMARY_WORKERS at a time.

    Yields the payload, or the exception its fetch raised — the caller
    counts a failure against that game alone, exactly as it did when it
    called `fetch_summary` itself. A batch is fetched together and handed
    over before the next batch starts, so memory holds one batch.

    NO POOL IS OPEN WHILE IT WAITS (2026-11-04). It used to yield from
    inside one `with ThreadPoolExecutor` for the whole slate, and
    `attach_plays` takes exactly one summary per game, so it always left
    this generator paused inside that block. On a night one feed failed,
    the raised payload tied the caller's frame into a reference cycle,
    so the paused generator outlived the call and was closed later by the
    garbage collector — on whatever thread tripped it. When that was a
    new thread starting up (Python 3.9-3.12 run the collector there while
    holding `threading`'s shutdown lock), closing the pool joined its
    threads, and the join needed that same lock: the thread waited on
    itself and the caller waited on the thread, for good. GitHub's 3.12
    run and two 3.9 runs here hung on tests/test_football_plays.py for
    the runner's whole 15-minute limit; on the box the live-score pass
    would sit stuck until the launcher's 180-second limit killed it
    (`launch._run_build`), so a night with a dead feed could hold the
    live scores still for minutes at a time instead of twelve seconds.
    Each batch now gets its own pool, closed before anything is handed
    over, so a generator paused or dropped at any point holds no thread.
    """
    from concurrent.futures import ThreadPoolExecutor
    from engine.sources import espnplays

    def one(g):
        try:
            return espnplays.fetch_summary(league, g["event_id"])
        except Exception as exc:                             # noqa: BLE001
            return exc

    if len(games) <= 1:
        for g in games:
            yield one(g)
        return
    for i in range(0, len(games), SUMMARY_WORKERS):
        part = games[i:i + SUMMARY_WORKERS]
        with ThreadPoolExecutor(max_workers=len(part)) as pool:
            batch = list(pool.map(one, part))
        # The pool is shut and its threads joined HERE, before the first
        # yield: nothing below can leave one open.
        while batch:
            yield batch.pop(0)


def attach_plays(games: list[dict], league: str,
                 pbp_dir: Path | None = None,
                 prev: dict | None = None) -> str:
    """Put the last few plays — and, for football, the current drive —
    on every game IN PROGRESS. Returns a note for the log and the file.

    ONLY LIVE GAMES. Football reads the `drives` block the droplet probe
    saw on a live college game; basketball reads the `plays` list it saw
    on a finished WNBA game (`engine/sources/espnplays` carries both
    shapes and what each was seen on). A scheduled game has neither and
    a final is not what anybody is watching. A league in neither tuple
    is left alone and the note says so.

    THE SIDES OF A BASKETBALL PLAY COME FROM THE SCOREBOARD. A hoops
    play carries `team{id}` and nothing else; this game's `home_id` and
    `away_id` were read off the same scoreboard payload as its score, so
    the play's `team` is the card's own key by the same route rather
    than by a second reading of ESPN's abbreviations.

    A GAME THAT FAILS KEEPS ITS SCORE. Each summary is guarded on its own
    and the failures are counted rather than raised — one unreachable
    play feed must not cost the scoreboard the card, which is the more
    important product of this process.

    ``pbp_dir`` set: the same payload also becomes the game's deep file
    (`write_pbp`) — every play, football's grouped by drive — so the
    page a reader opens from the card costs no second fetch. A deep file
    that fails to write costs nothing but itself.
    """
    from engine.sources import espnplays
    if league in espnplays.FOOTBALL:
        noun = "drives"
    elif league in espnplays.HOOPS or league in espnplays.HOCKEY:
        noun = "plays"
    else:
        for g in games:
            g["plays_state"] = "no_source"
        return f"{league}: no play-by-play source yet"
    # WHY THIS LIST IS THE SIZE IT IS, ON EVERY GAME. Ethan's standing
    # complaint about the site is failures that read as ordinary empty
    # results, and the play rail was the cleanest example left: the page
    # drew "No plays yet." whether the game had not kicked off, the feed
    # was unreachable, or the game was past the fetch cap. Three
    # different situations, one sentence, and only one of them is the
    # reader's own patience.
    #
    # THE NOTE THIS FUNCTION RETURNS IS NOT THAT ANSWER. It is one line
    # for the whole board in operator language ("plays: 3 of 4 live
    # game(s), 1 feed(s) unreachable, 2 deep file(s)") — the right thing
    # for a build log and the wrong thing to put in front of somebody
    # deciding whether to bet a game. This is per GAME, and it is a state
    # rather than a sentence so the page owns the wording.
    for g in games:
        g["plays_state"] = "idle"
    live = [g for g in games if g["live"]["state"] == "live"]
    if not live:
        finals = rewrite_finals(league, games, pbp_dir)
        return (f"no games in progress — no {noun} fetched" +
                (f", {finals} ended game(s) written final" if finals else ""))
    live = _round_robin(live, league, pbp_dir)
    served, waiting = live[:PLAYS_MAX_GAMES], live[PLAYS_MAX_GAMES:]
    for g in waiting:
        g["plays_state"] = "capped"
    got = failed = deep = boxes = nofeed = 0
    fetched = _summaries(league, served)
    for g in served:
        try:
            payload = next(fetched)
            if isinstance(payload, Exception):
                raise payload
            sides = {str(g.get("home_id") or ""): g["home"],
                     str(g.get("away_id") or ""): g["away"]}
            sides.pop("", None)
            if noun == "drives":
                every = espnplays.football_plays(payload, league, 0, home=g["home"], away=g["away"])
                g["plays"] = every[-PLAYS_PER_GAME:]
                big = [r for r in every if espnplays.big_play(r)][-BIG_PER_GAME:]
                if big:
                    g["big"] = big
                drive = espnplays.current_drive(payload, league)
                if drive:
                    g["drive"] = drive
            elif not isinstance((payload or {}).get("plays"), list):
                # The summary came back without a play list: say so,
                # rather than "No plays yet." on a game in its second
                # period (hockey's first live games from this box).
                g["plays_state"] = "no_feed"
                nofeed += 1
                continue
            else:
                every = espnplays.hoops_plays(payload, league, 0, sides=sides)
                # The card's few plays are plays: no substitution or dead-ball rebound (espnplays.card_noise).
                g["plays"] = [r for r in every if not espnplays.card_noise(r)][-PLAYS_PER_GAME:]
                big = [r for r in every if espnplays.big_play(r)][-BIG_PER_GAME:]
                if big:
                    g["big"] = big
            g["plays_state"] = "ok"
            got += 1
        except Exception:                                    # noqa: BLE001
            g["plays_state"] = "unreachable"
            failed += 1                # the card keeps its score
            continue
        # THE BOX SCORE, ONTO THE CARD'S OWN ROW, from the payload already
        # in hand. Ethan, 2026-09-14, 11:01pm, every Broncos-Chiefs bet on
        # the Live tab reading "in play" and nothing else: "why are we not
        # ... tracking the live stats like how sports books do it". The
        # tracker's number came from `livepicks.espn_progress` at BOARD
        # build time — every forty-five minutes or so on the football
        # boards — and the page had nothing fresher to read. This file is
        # rewritten every pass while a game is on, and the summary
        # it already fetches for the plays carries the box; the parser the
        # deep file's Player stats room trusts (`pbp_players`) reads it
        # here, so the bet under a game card counts on the game card's
        # clock. A parser that cannot read this payload costs the row its
        # box and nothing else: the plays stay, and the page keeps the
        # build's number.
        try:
            g["players"] = pbp_players(league, payload, g)
            boxes += 1
        except Exception:                                    # noqa: BLE001
            pass
        if pbp_dir is not None:
            try:
                write_pbp(league, g, payload, pbp_dir, sides=sides)
                deep += 1
            except Exception:                                # noqa: BLE001
                pass                       # the card keeps its plays
    carried = _carry_forward(waiting, league, prev)
    skipped = max(0, len(live) - PLAYS_MAX_GAMES)
    note = f"{noun}: {got} of {len(live)} live game(s)"
    if failed:
        note += f", {failed} feed(s) unreachable"
    if nofeed:
        note += f", {nofeed} summary(ies) with no play list"
    if skipped:
        note += (f", {skipped} past the {PLAYS_MAX_GAMES}-game cap "
                 f"({carried} carried forward, "
                 f"{skipped - carried} scores only)")
    if pbp_dir is not None and got:
        note += f", {deep} deep file(s)"
    if boxes:
        note += f", {boxes} box score(s)"
    finals = rewrite_finals(league, games, pbp_dir)
    if finals:
        note += f", {finals} ended game(s) written final"
    return note


def pbp_players(league: str, payload: dict, g: dict) -> list[dict]:
    """``[{player, team, position, stats}]`` from the summary already in
    hand — the box score behind the play-by-play page's Player stats
    tab (Ethan, 2026-09-05: "the play by plays other rooms").

    THE SAME PARSERS THE TRACKER TRUSTS FOR ITS FINALS, and nothing
    parsed a second way: `nflpreseason.parse_boxscore` (labels, not
    positions) for the NFL, `cfbdata.parse_summary` for college,
    `espnhoops.parse_summary` for the hoops leagues. A football row is
    one market per line, so those are folded into one row per player.
    A parser that raises — a shape it does not recognise — costs the
    tab and nothing else: the caller leaves `players` out and the page
    says there is no box score on file.
    """
    if league == "nfl":
        from engine.sources.nflpreseason import parse_boxscore
        by: dict = {}
        for r in parse_boxscore(payload, {"home": g.get("home"), "away": g.get("away")}):
            key = (r.get("player"), r.get("team"))
            row = by.setdefault(key, {"player": r.get("player"), "team": r.get("team"),
                                      "position": "", "stats": {}})
            try:
                row["stats"][r["market"]] = float(r["value"])
            except (KeyError, TypeError, ValueError):
                continue
        return list(by.values())
    if league == "cfb":
        from engine.sources.cfbdata import parse_summary
    else:
        from engine.sources.espnhoops import parse_summary
    out = []
    for r in parse_summary(payload):
        stats = {}
        for k, v in (r.get("stats") or {}).items():
            try:
                stats[k] = float(v)
            except (TypeError, ValueError):
                continue
        row = {"player": r.get("player"), "team": r.get("team", ""),
               "position": r.get("position", ""), "stats": stats}
        # THE CLUB IN THE CARD'S OWN WORDS (2026-11-24). The box names a club
        # by ESPN's code: "NO" where the card and every page say NOP, and a
        # school the board has no code for by one ("MNFD") where the card
        # says espn:2365. By the side's ESPN id the row takes the card's
        # code where the card has one, and says which side it plays for
        # either way, so the player's mark on the game page and the Live tab's
        # sentences (js/hoopscast.js cardSay) read one club as one club.
        tid = str(r.get("team_id") or "")
        side = ("home" if tid and tid == str(g.get("home_id") or "")
                else "away" if tid and tid == str(g.get("away_id") or "") else "")
        if side:
            row["side"] = side
            code = str(g.get(side) or "")
            if code and not code.startswith("espn:"):
                row["team"] = code
        # HIS ESPN ID, for his face on the play cards and the feed (Ethan,
        # 2026-11-14, on college: "make sure we're pulling headshots"; the
        # feed drew initials for every league). Only when the box has one.
        if r.get("espn_id"):
            row["id"] = str(r["espn_id"])
        out.append(row)
    return out


def pbp_doc(league: str, g: dict, payload: dict,
            sides: dict | None = None) -> dict:
    """One game's whole play-by-play as the page reads it.

    The card's own header fields ride along — sides in the board's
    vocabulary, names, the live state — so the page needs no second
    lookup to say whose game it is. Football carries `drives`, each with
    its plays, and the same plays flattened as `plays`; basketball has
    no drive and carries `plays` alone. Newest LAST throughout, as a
    play-by-play reads; the page decides what to show first.
    """
    from engine.sources import espnplays
    doc = {
        "league": league,
        "event_id": str(g.get("event_id") or ""),
        "generated_at": utc_stamp(),
        "home": g.get("home"), "away": g.get("away"),
        "home_name": g.get("home_name", ""), "away_name": g.get("away_name", ""),
        "live": g.get("live") or {},
    }
    if g.get("tv") or g.get("tv_local"):
        doc["tv"], doc["tv_local"] = list(g.get("tv") or []), list(g.get("tv_local") or [])
    # A school below Division I's own abbreviation, which the page prints
    # in place of its "espn:<id>" key (livescores.parse, 2026-11-14).
    for k in ("home_abbr", "away_abbr"):
        if g.get(k):
            doc[k] = g[k]
    if g.get("birthdays"):
        doc["birthdays"] = list(g["birthdays"])
    if league in espnplays.FOOTBALL:
        drives = espnplays.football_drives(
            payload, league, home=doc["home"] or "", away=doc["away"] or "")
        doc["drives"] = drives
        doc["plays"] = [r for d in drives for r in d["plays"]]
    else:
        doc["plays"] = espnplays.hoops_plays(payload, league, 0, sides=sides)
        # Hockey's win chance after each play, ours, for the page's line through the game (engine/livewp
        # play_chances, step AAZ: ESPN gives none in hockey). Never stops the file.
        try:
            from engine import livewp
            livewp.play_chances(doc["plays"], league)
        except Exception:                                    # noqa: BLE001
            pass
    # The box score, for the Player stats tab. A parser that cannot read
    # this payload leaves the key out; the page says so. The card's row
    # already carries it when `attach_plays` parsed it a moment ago, and
    # one parse per pass is enough.
    try:
        doc["players"] = (g["players"] if isinstance(g.get("players"), list)
                          else pbp_players(league, payload, g))
    except Exception:                                        # noqa: BLE001
        pass
    # THE GAMECAST'S ROOMS (2026-10-09, Ethan's ESPN screenshots): the
    # whole box score, each side's game totals, the two records, and the
    # drive in progress — all off the summary in hand, each guarded on
    # its own so a shape this box has not seen costs that key alone.
    for key, read in (("box", lambda: espnplays.summary_box(payload, league)),
                      ("team_stats", lambda: espnplays.summary_team_stats(payload, league)),
                      ("records", lambda: espnplays.team_records(payload, league)),
                      ("injuries_live", lambda: espnplays.summary_injuries(payload, league))):
        try:
            got = read()
        except Exception:                                    # noqa: BLE001
            continue
        if got:
            doc[key] = got
    if league in espnplays.FOOTBALL:
        try:
            drive = espnplays.current_drive(payload, league)
        except Exception:                                    # noqa: BLE001
            drive = None
        if drive:
            doc["drive"] = drive
    # THE GAME'S HEADER (2026-10-15, Ethan's NBA render): the period-by-
    # period line and the building, where ESPN carries them — every sport
    # since 2026-11-01 (their Apple Sports screenshots of Vikings @ Lions put
    # the quarter line under the score and the building under Game
    # Information; the summary's header and game info have both for
    # football and hockey too, read by the same two parsers). The scorer's
    # table — timeouts, team fouls, the bonus, the ball — is basketball's
    # and, for each side's timeouts left, football's too (2026-11-16: the
    # summary's situation stands in when the scoreboard's has none).
    # Each guarded on its own, each absent rather than empty.
    header = [("linescores", lambda: espnplays.hoops_linescores(payload, league)),
              ("venue", lambda: espnplays.hoops_venue(payload))]
    if league in espnplays.HOOPS or league in espnplays.FOOTBALL:
        header.append(("situation", lambda: espnplays.hoops_situation(payload, league)))
    for key, read in header:
        try:
            got = read()
        except Exception:                                    # noqa: BLE001
            continue
        if got:
            doc[key] = got
    return doc


#: A GAME THAT HAS JUST ENDED IS WRITTEN ONCE MORE, AS FINAL (22 November 2026). The play files were written only
#: while a game was live, so the pass that first saw it final wrote nothing, and its file kept its last live copy
#: for good: the Knicks' 97-96 win over the Trail Blazers read LIVE, "End of 4th Quarter" and "updated 10 hr
#: ago" the next morning, and a college basketball game's the same, where hockey's, ended a pass later, read
#: Final. A final whose file still says live is fetched and written once more, a few a pass, after the live
#: games (`attach_plays`); a file's state is read off its head (the "live" block opens it).
FINAL_REWRITES_PER_PASS = 4
_LIVE_HEAD = re.compile(r'"live"\s*:\s*\{\s*"state"\s*:\s*"live"')


def left_live(games: list, league: str, pbp_dir, key: str = "event_id") -> list:
    """The finals among ``games`` whose play file still says the game is live (``key``: the row's id, baseball's
    ``game_pk``)."""
    if pbp_dir is None:
        return []
    out = []
    for g in games or []:
        if not isinstance(g, dict) or (g.get("live") or {}).get("state") != "final" or not g.get(key):
            continue
        try:
            with open(Path(pbp_dir) / f"{league}_{g[key]}.json", "rb") as fh:
                head = fh.read(2048).decode("utf-8", "replace")
        except OSError:
            continue
        if _LIVE_HEAD.search(head):
            out.append(g)
    return out


def _after_the_end(league: str, g: dict, payload: dict) -> bool:
    """Whether a finished game's summary was written after it ended (29 December 2026). A failed ask hands back the
    last copy on disk (fetch.STALE_SERVED), and a summary can lag its scoreboard (its own header still says "in").
    Filed as final, a copy from the third quarter was never read again: its page went without the end of the game, and
    a man who came on after it read "did not play", his leg taken off a saved slip (engine/sliplive._whole_box)."""
    from engine.sources import espnplays, fetch
    if fetch.STALE_SERVED.get(espnplays.summary_name(league, g["event_id"])):
        return False
    comp = ((payload.get("header") or {}).get("competitions") or [None])[0] or {}
    return ((comp.get("status") or {}).get("type") or {}).get("state") not in ("pre", "in")


#: THE FINAL BOX STAYS ON THE GAME'S OWN ROW THIS LONG (30 December 2026). The Live tab counts a pick from the lines on
#: its game's row, and a finished game's row had none: at the horn every player pick turned to "FINAL, awaiting the
#: overnight settle" beside the number its board was built with. The page calls each one won or lost from these lines.
#: The picks leave the tab when their board is next built after they are graded: a round of the boards took 13.6 to
#: 28.4 minutes on the evening of the 29th, and a grading pass under one. The page is left as it was after that.
FINAL_BOX_S = 45 * 60


def _final_box(g: dict, rows: list) -> None:
    """A finished game's final lines onto its row, once (``boxed_at``: when), without the men who never got on: a pick
    on one of them is called off, not lost."""
    if rows and not g.get("boxed_at"):
        g["players"] = [p for p in rows if (p.get("stats") or {}).get("min", (p.get("stats") or {}).get("toi")) != 0]
        g["boxed_at"] = round(_time.time())


def _carry_box(games: list[dict], prev: dict | None, now: float | None = None) -> None:
    """The final lines stay on from one pass to the next for FINAL_BOX_S; ``boxed_at`` stays all night, so they are
    never laid on a second time."""
    was = {str(g.get("event_id") or ""): g for g in ((prev or {}).get("games") or []) if isinstance(g, dict)}
    now = _time.time() if now is None else now
    for g in games or []:
        old = was.get(str(g.get("event_id") or "")) or {}
        if (g.get("live") or {}).get("state") == "final" and old.get("boxed_at"):
            g["boxed_at"] = old["boxed_at"]
            if old.get("players") and now - old["boxed_at"] < FINAL_BOX_S:
                g["players"] = old["players"]


def rewrite_finals(league: str, games: list, pbp_dir) -> int:
    """Write once more, as final, the play file of each game just ended whose file still says live (at most
    FINAL_REWRITES_PER_PASS a pass, after the live games). The game's card on the Live tab is left as the
    scoreboard drew it; its row takes the final lines for the picks on it (`_final_box`). A summary that fails or
    was written before the end (`_after_the_end`), or a hoops or hockey one with no play list, costs that game this
    pass and nothing else; the next pass tries it again."""
    from engine.sources import espnplays
    ended = left_live(games, league, pbp_dir)[:FINAL_REWRITES_PER_PASS]
    if not ended:
        return 0
    wrote = 0
    fetched = _summaries(league, ended)
    for g in ended:
        try:
            payload = next(fetched)
            if isinstance(payload, Exception) or not isinstance(payload, dict):
                continue
            if league not in espnplays.FOOTBALL and not isinstance(payload.get("plays"), list):
                continue
            if not _after_the_end(league, g, payload):
                continue
            sides = {str(g.get("home_id") or ""): g["home"], str(g.get("away_id") or ""): g["away"]}
            sides.pop("", None)
            write_pbp(league, g, payload, pbp_dir, sides=sides)
            wrote += 1
            _final_box(g, pbp_players(league, payload, g))
        except Exception:                                    # noqa: BLE001
            continue
    return wrote


def write_pbp(league: str, g: dict, payload: dict, pbp_dir: Path,
              sides: dict | None = None) -> Path:
    """Write the deep file atomically; returns its path."""
    pbp_dir = Path(pbp_dir)
    pbp_dir.mkdir(parents=True, exist_ok=True)
    out = pbp_dir / f"{league}_{g['event_id']}.json"
    doc = pbp_doc(league, g, payload, sides=sides)
    _injuries_since(doc, out)
    if league == "nhl":
        _keep_rink(doc, out)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, out)
    return out


#: THE RINK STAYS ON THE FILE (30 December 2026). ESPN's part of a hockey game's file was written without the league's
#: part, which came 1 to 6 seconds later (22 files read on the evening of the 29th): a page that asked in between lost
#: its rink for a moment. With eight other games being played it never came: Carolina's 7-4 win in Pittsburgh was filed
#: as final without it. The block is kept this long; a league feed silent for longer leaves the page on ESPN's plays.
RINK_KEEP_S = 5 * 60


def _keep_rink(doc: dict, path: Path) -> None:
    """The league's part of the file ``doc`` is about to replace, kept on it until the next one is read."""
    try:
        rink = json.loads(Path(path).read_text()).get("rink")
        read = _dt.datetime.strptime(rink["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_dt.timezone.utc).timestamp()
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return
    if _time.time() - read < RINK_KEEP_S:
        doc["rink"] = rink


def _injuries_since(doc: dict, path: Path) -> None:
    """Stamp each injury with when this box first saw it (``seen``), off the
    deep file it is about to replace. THE FIRST LOOK IS THE BASELINE: what
    the list held when we started watching this game gets no stamp, so a
    file first written in the third quarter cannot call the whole list new.
    Only a status that appears on a later pass — a man who went down, or
    one whose status changed — carries the time it appeared, which is what
    the page calls new."""
    rows = doc.get("injuries_live")
    if not rows:
        return
    try:
        prev = json.loads(Path(path).read_text())
        before = prev.get("injuries_live")
    except (OSError, ValueError, AttributeError):
        before = None
    if before is None:
        return                                   # the baseline: nothing stamped
    known = {(r.get("team"), r.get("player"), r.get("status")): r.get("seen", "")
             for r in before if isinstance(r, dict)}
    now = utc_stamp()
    for r in rows:
        k = (r.get("team"), r.get("player"), r.get("status"))
        r["seen"] = known[k] if k in known else now


def prune_pbp(pbp_dir: Path, max_age_s: int = PBP_MAX_AGE_S,
              now: float | None = None) -> int:
    """Remove deep files older than ``max_age_s``; returns how many.

    Runs on the fast clock, so it must be cheap — one directory scan,
    no parsing — and must never raise into the scoreboard write.
    """
    pbp_dir = Path(pbp_dir)
    if not pbp_dir.is_dir():
        return 0
    now = _time.time() if now is None else now
    gone = 0
    for path in pbp_dir.glob("*.json"):
        try:
            if now - path.stat().st_mtime > max_age_s:
                path.unlink()
                gone += 1
        except OSError:
            continue
    return gone


def _previous(out_dir: Path, league: str) -> dict | None:
    """Last pass's fast file, for the plays a capped game keeps.

    Unreadable or absent is None and costs only the carry-forward — the
    scoreboard this function serves is the more important product, and a
    first run has no previous pass by definition.
    """
    try:
        with open(Path(out_dir) / f"live_{league}.json",
                  encoding="utf-8") as fh:
            got = json.load(fh)
        return got if isinstance(got, dict) else None
    except Exception:                                        # noqa: BLE001
        return None


def _carry_rink(games: list[dict], prev: dict | None) -> None:
    """A hockey game in progress keeps the card rows the league's feed gave
    it last pass (`rink_plays`) and its players' lines (`players`) until this
    pass's rink and box passes give fresh ones, so a pass the feed does not
    answer never turns its card back to ESPN's labels for a moment, nor a
    pick's count back to "in play"."""
    was = {str(g.get("event_id") or ""): g for g in ((prev or {}).get("games") or []) if isinstance(g, dict)}
    for g in games or []:
        old = was.get(str(g.get("event_id") or "")) or {}
        for k in ("rink_plays", "players"):
            if (g.get("live") or {}).get("state") == "live" and old.get(k) and not g.get(k):
                g[k] = old[k]


def write(league: str, out_dir: Path = OUT) -> dict:
    pbp_dir = Path(out_dir) / "pbp"
    prev = _previous(out_dir, league)
    payload = build(league, pbp_dir=pbp_dir, prev=prev)
    if league == "nhl":
        _carry_rink(payload.get("games") or [], prev)
    try:
        prune_pbp(pbp_dir)
    except Exception:                                        # noqa: BLE001
        pass                          # the scoreboard write comes first
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"live_{league}.json"
    # Atomic replace — this runs on the launcher's fast clock while the
    # Live tab polls the same file; see memes_build for the lesson.
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=1))
    os.replace(tmp, out)
    if league == "nhl":
        # The skaters' lines for the parlay checker (nhl_box_pass). After
        # the scoreboard, and its own try: a box that will not load costs
        # the live props their numbers and nothing else.
        try:
            note = nhl_box_pass(payload.get("games") or [], Path(out_dir))
            if note:
                payload["box_note"] = note
        except Exception:                                    # noqa: BLE001
            pass
        # The league's own events onto each game's deep file, for the live
        # rink page (nhl_rink_pass). Its own try again: a play-by-play that
        # will not load leaves the page on ESPN's plays, as before.
        try:
            note = nhl_rink_pass(payload.get("games") or [], Path(out_dir))
            if note:
                payload["rink_note"] = note
        except Exception:                                    # noqa: BLE001
            pass
        # The card again, with the rows the rink pass just read (card_rink)
        # and the box pass's lines: the scoreboard went out first and stays
        # out if this write fails.
        if any(g.get("rink_plays") or g.get("players") for g in payload.get("games") or []):
            try:
                tmp.write_text(json.dumps(payload, indent=1))
                os.replace(tmp, out)
            except OSError:
                pass
    return payload


#: HOCKEY'S SKATER LINES, for the parlay checker's live props
#: (engine/sliplive). ESPN's hockey box score has never been verified from
#: this box (engine/sources/espnplays says so), so the lines come from the
#: league's own box score through the parser settlement already trusts,
#: `nhldata.parse_boxscore` — fetched under their OWN cache names, because
#: the settlement ingest reads `nhl_box_{id}` for a month and a mid-game
#: snapshot written under that name would be graded as the final.
NHL_BOX_FILE = "live_nhl_box.json"
#: A game in progress is re-read at most this often; a final, this often.
#: Fifteen (it was thirty, 2026-10-25): the skaters' lines a live prop
#: counts from, and the score feed that joins each game to the league's
#: id. Not every pass — the rink below is what is on the screen.
NHL_BOX_TTL = 15
NHL_FINAL_TTL = 600
#: The most games one pass reads a box for — a game just ended once, then
#: those in progress, the one read longest ago leading. A full hockey night is sixteen; they start over three
#: hours. A game past the cap keeps the lines of its last read (22 December
#: 2026): until then it had none, so on a night of more than eight games the
#: ninth on read "not in the box score" on the Live tab, every final among
#: them once eight others were being played.
NHL_BOX_MAX_GAMES = 8
#: What a hockey pick can be on (engine/nhl/model's SKATER_MARKETS and GOALIE_MARKETS), and so what the game's own row
#: in live_nhl.json carries of each man (30 December 2026). The Live tab counts a pick from the lines on its game's
#: row; hockey's had none, the lines being in NHL_BOX_FILE alone, and every hockey pick said "in play" from the first
#: faceoff to the last. The rest of a line stays in that file.
NHL_CARD_STATS = ("sog", "points", "goals", "assists", "blocks", "anytime_goal", "saves")


def _et_today() -> _dt.date:
    try:
        from zoneinfo import ZoneInfo
        return _dt.datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:                                        # noqa: BLE001
        return _dt.date.today()


def _nhl_names(path: Path | None = None) -> dict:
    """{player id: full name} off the nightly roster file (H5) — the box
    score names a skater "C. McDavid", the board "Connor McDavid"."""
    p = Path(path) if path else Path(__file__).resolve().parent / "data" / "nhl_rosters.json"
    try:
        doc = json.loads(p.read_text())
    except (OSError, ValueError):
        return {}
    from engine.nhlnames import own_name
    return {str(pl.get("pid")): own_name(pl.get("pid"), str(pl.get("name") or ""))
            for players in (doc.get("teams") or {}).values() for pl in players or []
            if isinstance(pl, dict) and pl.get("pid") and pl.get("name")}


def nhl_box_pass(games: list[dict], out_dir: Path, fetch_day=None,
                 fetch_box=None, names: dict | None = None,
                 today: _dt.date | None = None) -> str:
    """Write `live_nhl_box.json`: every hockey game on the scoreboard that
    is in progress or over, with each skater's and goalie's line. Returns
    a line for the log, or "" when no game is on.

    The scoreboard's pairs are already the league's own codes
    (`livescores._side_key`), which are the score feed's, so a game joins
    on AWAY@HOME. The score feed is read for today and yesterday on the
    Eastern clock — a late game runs past midnight."""
    on = [g for g in games or [] if (g.get("live") or {}).get("state") in ("live", "final")]
    if not on:
        return ""
    from engine.sources import nhldata
    from engine.sources.fetch import fetch_json
    if fetch_day is None:
        def fetch_day(d):
            return fetch_json(f"{nhldata.API}/score/{d}", f"nhl_live_score_{d}.json", ttl=NHL_BOX_TTL)
    if fetch_box is None:
        def fetch_box(gid, final=False, fresh=False):
            # ``fresh``: the league's answer now or none at all, never the last copy of a game being played.
            return fetch_json(f"{nhldata.API}/gamecenter/{gid}/boxscore",
                              f"nhl_live_box_{gid}.json", stale_ok=not fresh,
                              ttl=0 if fresh else NHL_FINAL_TTL if final else NHL_BOX_TTL)
    names = _nhl_names() if names is None else names
    day = today or _et_today()
    feed: dict = {}
    for d in (day, day - _dt.timedelta(days=1)):
        try:
            rows = nhldata.parse_score_day(fetch_day(d.isoformat()))
        except Exception:                                    # noqa: BLE001
            continue
        for r in rows:
            feed.setdefault((r.get("away"), r.get("home")), r)
    try:
        was = json.loads((Path(out_dir) / NHL_BOX_FILE).read_text(encoding="utf-8")).get("games") or []
    except (OSError, ValueError, AttributeError):
        was = []
    held = {str(x["nhl_id"]): x for x in was if isinstance(x, dict) and x.get("nhl_id")}

    def turn(g):
        # A game the league has just called final (its result is called off these lines), then the games being played
        # (and one the scoreboard ended before the league did, in its turn), then the finals already read as finals;
        # in each, the longest unread first.
        r = feed.get((g.get("away"), g.get("home"))) or {}
        h = held.get(str(r.get("game_id") or "")) or {}
        band = 2 if h.get("state") == "final" else 0 if r.get("final") else 1
        return band, h.get("read_at") or 0
    on.sort(key=turn)
    out_games, failed, missing, asked, kept = [], 0, 0, 0, 0
    for g in on:
        r = feed.get((g.get("away"), g.get("home")))
        if not r or not r.get("game_id"):
            missing += 1
            continue
        if asked >= NHL_BOX_MAX_GAMES:
            h = held.get(str(r["game_id"]))
            # Never a mid-game line under a final: no number is better than a leg called lost on one.
            if h and (h.get("ended") or (g.get("live") or {}).get("state") == "live"):
                out_games.append(h)
                kept += 1
            continue
        asked += 1
        final = bool(r.get("final"))
        ended = final or (g.get("live") or {}).get("state") == "final"
        try:
            # An ended game is asked fresh until it is read as a final: a mid-game copy kept under the final's ten
            # minutes, or handed back because the league did not answer, called a leg lost that had won.
            settled = final and (held.get(str(r["game_id"])) or {}).get("state") == "final"
            rows = nhldata.parse_boxscore(fetch_box(r["game_id"], final=settled, fresh=ended and not settled))
        except Exception:                                    # noqa: BLE001
            failed += 1
            h = held.get(str(r["game_id"])) or {}
            if h.get("ended"):
                out_games.append(h)                          # read once since it ended: those lines stand
            continue
        players = []
        for p in rows:
            keys = nhldata.GOALIE_MARKETS if p.get("goalie") else nhldata.SKATER_MARKETS
            players.append({"player": names.get(str(p.get("pid"))) or p.get("short") or "",
                            "team": p.get("team") or "", "position": p.get("position") or "",
                            "stats": {k: p[k] for k in keys if isinstance(p.get(k), (int, float))}})
        card = [dict(p, stats={k: v for k, v in p["stats"].items() if k in NHL_CARD_STATS}) for p in players
                if not ended or p["stats"].get("toi")]
        if (g.get("live") or {}).get("state") == "live":
            g["players"] = card
        elif final:
            _final_box(g, card)
        out_games.append({"away": g.get("away"), "home": g.get("home"), "nhl_id": r["game_id"],
                          "state": "final" if final else "live", "ended": ended, "read_at": _time.time(),
                          "players": players})
    doc = {"generated_at": utc_stamp(), "games": out_games}
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / NHL_BOX_FILE
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, out)
    note = f"nhl box: {len(out_games)} of {len(on)} game(s)"
    if kept:
        note += f", {kept} as last read"
    if failed:
        note += f", {failed} unreachable"
    if missing:
        note += f", {missing} not on the league's score feed"
    return note


#: THE LIVE RINK (2026-10-15, Ethan's NHL renders: "figure out what data we
#: can use for the live play by play screen for nhl like live posetions and
#: puck tracking"). The league's play-by-play places every event on the ice —
#: faceoffs, hits, takeaways, giveaways, shots, blocks, goals, penalties —
#: with who was in it and how many skaters each side had; ESPN's hockey
#: plays carry none of that. `engine/sources/nhlrink` turns it into the
#: deep file's `rink` block, with the league's box score (ice time) and our
#: expected goals on each attempt when the model is on the box. Fetched
#: under its own cache name, like the box: the shot ingest reads
#: `nhl_pbp_{id}` for a month, and a mid-game snapshot under that name
#: would be read as the final's.
#: Under one pass of the loop (2026-10-25; it was fifteen), like the
#: scoreboard's TTL: the rink draws these events, so they are re-read on
#: every pass while a game is on.
NHL_PBP_TTL = 4


def _nhl_feed(fetch_day, today: _dt.date | None = None) -> dict:
    """{(away, home): score-feed row} for today and yesterday on the
    Eastern clock — a late game runs past midnight."""
    from engine.sources import nhldata
    day = today or _et_today()
    feed: dict = {}
    for d in (day, day - _dt.timedelta(days=1)):
        try:
            rows = nhldata.parse_score_day(fetch_day(d.isoformat()))
        except Exception:                                    # noqa: BLE001
            continue
        for r in rows:
            feed.setdefault((r.get("away"), r.get("home")), r)
    return feed


_XG_CACHE: dict = {}


def _nhl_xg():
    """The expected-goals scorer for one shot row, or None when the model
    file is not on this box. Re-read when the nightly refit rewrites it."""
    from engine.nhl import xg
    path = xg._models_dir() / xg.MODEL_FILE
    try:
        stamp = path.stat().st_mtime
    except OSError:
        return None
    if _XG_CACHE.get("stamp") != stamp:
        model = xg.load(path)
        _XG_CACHE.clear()
        _XG_CACHE.update(stamp=stamp, model=model)
    model = _XG_CACHE.get("model")
    return (lambda shot: xg.xg(model, shot)) if model else None


def _merge_rink(g: dict, rink: dict, pbp_dir: Path) -> None:
    """Put the rink block on the game's deep file, atomically. A file ESPN
    already wrote keeps its modified time — that time is the round robin's
    cursor (`_round_robin`) and the league's events are not ESPN serving
    the game; a game ESPN has not served yet gets a file of its own."""
    pbp_dir = Path(pbp_dir)
    pbp_dir.mkdir(parents=True, exist_ok=True)
    out = pbp_dir / f"nhl_{g['event_id']}.json"
    stamp = None
    try:
        doc = json.loads(out.read_text())
        stamp = out.stat().st_mtime
    except (OSError, ValueError):
        doc = None
    if not isinstance(doc, dict):
        doc = {"league": "nhl", "event_id": str(g.get("event_id") or ""), "generated_at": utc_stamp(),
               "home": g.get("home"), "away": g.get("away"),
               "home_name": g.get("home_name", ""), "away_name": g.get("away_name", ""), "plays": []}
    live = g.get("live")
    # This pass's scoreboard, the freshest. But a final is not laid on a file whose ESPN part was last written while the
    # game was on: that part (the box score, the score by period) is written once more, after the end, and only for a
    # file that still says live (`left_live`). Two of the three finals read on 29 December 2026 never were.
    if live and not (doc.get("plays") and live.get("state") == "final" and (doc.get("live") or {}).get("state") == "live"):
        doc["live"] = live
    doc["rink"] = rink
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, out)
    if stamp is not None:
        os.utime(out, (stamp, stamp))


def _rink_held(g: dict, pbp_dir: Path) -> tuple:
    """The league's state and the moment of the last reading on this game's file, ("", "") when it has none."""
    try:
        rink = json.loads((Path(pbp_dir) / f"nhl_{g['event_id']}.json").read_text()).get("rink") or {}
        return str(rink.get("state") or ""), str(rink.get("at") or "")
    except (OSError, ValueError, AttributeError, KeyError):
        return "", ""


def nhl_rink_pass(games: list[dict], out_dir: Path, fetch_day=None, fetch_box=None,
                  fetch_pbp=None, xg_fn=..., today: _dt.date | None = None) -> str:
    """The `rink` block onto the deep file of every hockey game in progress
    or over (up to the box pass's cap, each in its turn). Returns a line
    for the log, or "" when no game is on."""
    on = [g for g in games or [] if (g.get("live") or {}).get("state") in ("live", "final")]
    if not on:
        return ""
    from engine.sources import nhldata, nhlrink
    from engine.sources.fetch import fetch_json
    if fetch_day is None:
        def fetch_day(d):
            return fetch_json(f"{nhldata.API}/score/{d}", f"nhl_live_score_{d}.json", ttl=NHL_BOX_TTL)
    if fetch_box is None:
        def fetch_box(gid, final=False):
            return fetch_json(f"{nhldata.API}/gamecenter/{gid}/boxscore", f"nhl_live_box_{gid}.json",
                              ttl=NHL_FINAL_TTL if final else NHL_BOX_TTL)
    if fetch_pbp is None:
        def fetch_pbp(gid, final=False):
            return fetch_json(f"{nhldata.API}/gamecenter/{gid}/play-by-play", f"nhl_live_pbp_{gid}.json",
                              ttl=NHL_FINAL_TTL if final else NHL_PBP_TTL)
    if xg_fn is ...:
        xg_fn = _nhl_xg()
    feed = _nhl_feed(fetch_day, today)
    held = {str(g.get("event_id") or ""): _rink_held(g, Path(out_dir) / "pbp") for g in on}

    def turn(g):
        # As the box pass has it: a game the league has just called final, whose page keeps this reading for good; then
        # the games being played; then the finals already read as finals. In each, the longest unread first: past the
        # cap it was the same eight every pass, and a game that ended while eight others were on was not read again.
        state, at = held[str(g.get("event_id") or "")]
        r = feed.get((g.get("away"), g.get("home"))) or {}
        return 2 if state in nhldata.FINAL_STATES else 0 if r.get("final") else 1, at
    on.sort(key=turn)
    done = failed = missing = 0
    for g in on[:NHL_BOX_MAX_GAMES]:
        r = feed.get((g.get("away"), g.get("home")))
        if not r or not r.get("game_id"):
            missing += 1
            continue
        # The final's ten minutes hold only once the file has the league's final: the copy of a game still being played,
        # read a moment before the end, was taken for it.
        final = bool(r.get("final")) and held[str(g.get("event_id") or "")][0] in nhldata.FINAL_STATES
        try:
            pbp = fetch_pbp(r["game_id"], final=final)
        except Exception:                                    # noqa: BLE001
            failed += 1
            continue
        try:
            box = fetch_box(r["game_id"], final=final)
        except Exception:                                    # noqa: BLE001
            box = None                 # the events stand without ice time
        try:
            rink = nhlrink.rink_doc(pbp, box, xg_fn)
            rink["at"] = utc_stamp()
            _merge_rink(g, rink, Path(out_dir) / "pbp")
            g["rink_plays"] = card_rink(rink)
            done += 1
        except Exception:                                    # noqa: BLE001
            failed += 1
    note = f"nhl rink: {done} of {len(on)} game(s)"
    if failed:
        note += f", {failed} unreachable"
    if missing:
        note += f", {missing} not on the league's score feed"
    return note


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--league", default="",
                    help="one of " + ", ".join(ESPN_SCOREBOARD))
    ap.add_argument("--out-dir", default=str(OUT))
    args = ap.parse_args()
    leagues = [args.league] if args.league else list(ESPN_SCOREBOARD)
    out_dir = Path(args.out_dir)
    total = live = 0
    for lg in leagues:
        # ONE LEAGUE'S FAILURE IS NOT FOUR. `build` already refuses to
        # raise on a bad feed; this catches the write itself, so a full
        # disk or a permission fault on one file still leaves the other
        # three boards refreshed.
        try:
            payload = write(lg, out_dir)
        except Exception as exc:                             # noqa: BLE001
            print(f"  ⚠️  {lg}: {type(exc).__name__}: {exc}")
            continue
        n = len(payload["games"])
        on = sum(1 for g in payload["games"]
                 if g["live"]["state"] == "live")
        total += n
        live += on
        note = payload.get("note")
        print(f"  {lg}: {n} game(s), {on} in progress"
              + (f" — {note}" if note else ""))
        if on and payload.get("plays_note"):
            print(f"      {payload['plays_note']}")
        # Hockey's two league passes say what they did (nhl_box_pass,
        # nhl_rink_pass): a game the league's feed did not answer for shows
        # here, not only as a page without its rink.
        for key in ("box_note", "rink_note"):
            if payload.get(key):
                print(f"      {payload[key]}")
    print(f"live scores: {total} game(s) across {len(leagues)} league(s), "
          f"{live} in progress → {out_dir}/live_*.json")


if __name__ == "__main__":
    main()
