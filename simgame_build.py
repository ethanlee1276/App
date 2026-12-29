#!/usr/bin/env python3
"""The Sim Game's build: every priced NFL game on the board played 10,000 times, snap by snap (and, with
``--league cfb``, every priced college football game, by college's rules: engine/simgame.rules; with ``--league
nhl``, every priced NHL game, shift by shift and shot by shot: engine/simrink, its inputs engine/simrinkboard; with
``--league nba``, every priced NBA game, possession by possession: engine/simcourt, its inputs engine/simcourtboard;
with ``--league cbb``, every priced college basketball game the same way, by college's rules: two halves, a 30-second
clock, five fouls out, the one-and-one; with ``--league ufc``, every bout on the UFC card, fought in five-second steps:
engine/simfight, its inputs engine/simfightboard, its record engine/simfightrecord; with ``--league mlb``, every priced
MLB game, plate appearance by plate appearance: engine/simdiamond, its inputs engine/simdiamondboard; with ``--league
wnba``, every priced WNBA game possession by possession, by the WNBA's rules: four ten-minute quarters).

Ethan, 2026-12-01: "...users can visually see a fully simulated game like this video. We will take
the median of the 10000 games we simulate and display it visually..." engine/simgame plays the games
and picks the median one; engine/simgameboard reads each game's inputs off the board. This writes one
file a game into the members' folder (data/built, served at /api/board/<name> to a member only —
the same door the game report's board comes through), which the game page draws near its top.

    python3 simgame_build.py                     # within the default time budget
    python3 simgame_build.py --budget 300        # a longer pass (the first fill of a week)
    python3 simgame_build.py --game GB@DET --force
    python3 simgame_build.py --league cfb        # college football's board (2026-12-02), by college's rules
    python3 simgame_build.py --league nhl        # the NHL's board (2026-12-02): engine/simrink
    python3 simgame_build.py --league nba        # the NBA's board (2026-12-02): engine/simcourt
    python3 simgame_build.py --league cbb        # college basketball's board (2026-12-02), by college's rules
    python3 simgame_build.py --league ufc        # the UFC card (2026-12-02): engine/simfight
    python3 simgame_build.py --league mlb        # the MLB's board (2026-12-02): engine/simdiamond
    python3 simgame_build.py --league wnba       # the WNBA's board (2026-12-02), by the WNBA's rules

A GAME IS PLAYED AGAIN ONLY WHEN WHAT IT IS PLAYED FROM CHANGES (the line to the half point, a
profile, a projection, who is out: simgameboard.inputs_key). The rest are kept, so a sweep that
changes nothing costs the reads and no games. A game under way or over keeps the simulation it had
before kickoff: the pregame game is the one worth comparing to what happened. Files for games more
than KEEP_DAYS gone are removed.

THE RECORD (engine/simrecord; Ethan, 2026-12-01: "we need to add in a record for the simulated games ... too see what
we get right and wrong and make sure our sims are learning"). Each time a game is played before its kickoff, its
numbers and the inputs it was played from are kept for good (`sim_record/`); once its final is in, the record grades
it (the winner, the margin and total against the sim's spread of them, every player's line against his simulated
range, each touchdown chance, each pick and parlay the file counted) and the page's roll-up is written
(`nfl_simrecord.json`).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

#: Seconds a pass may spend playing games; a pass with most of the slate to play gets FIRST_BUDGET. A game to play is
#: one with no file yet or one whose file was played from other inputs (a moved line, a new engine VERSION): on the
#: box a game takes about forty seconds, so a pass that counted only the missing files played one game a sweep after
#: an engine change (2026-12-01: one of 14 in the half hour after VERSION 3).
BUDGET = 45.0
FIRST_BUDGET = 150.0
#: College basketball's slate runs to a hundred games and more a night (every priced game on the board, soonest first):
#: its passes get longer budgets, (each pass's, a first pass's), so a weeknight's slate is played through the day.
LEAGUE_BUDGET = {"cbb": (120.0, 200.0),
                 # a card is a dozen bouts or so, each its own calibration and 10,000 fights: a card's first fill
                 # spreads over a few passes, each pass after plays what moved
                 "ufc": (90.0, 200.0)}
#: A PASS ON THE SIM LANE NEVER OUTRANKS A BOARD (2026-12-02). The launcher's sim lane (launch.refresh_simgame) runs
#: each pass with --lane, and the pass drops itself to SIM_NICE on the CPU and to the front of the kernel's OOM queue:
#: on the box's one core a board build at engine.childproc's CHILD_NICE (10) outweighs it 110 to 23 (the kernel's
#: scheduler weights), so a build in progress keeps about five-sixths of the CPU while the sims take the rest and
#: every idle moment; short of memory, a sim pass is what the kernel stops first.
SIM_NICE = 17
SIM_OOM_ADJ = 1000
#: A kept file stays this many days past its game.
KEEP_DAYS = 3
#: THE PARLAY BUILDER'S PROPS (2026-12-02): every file is keyed on it, so a game played before its file carried every
#: priced prop as the games played it ("legs", simgame.leg_bits) is played once more (from the same seeds: the same
#: games, now with the props counted) as the passes' budgets allow.
LEGS_KEY = "-legs1"
#: THE GAMES SHOWN ARE ONES A BOOK LISTS (2026-12-02, engine/simgame.tail_cut): every file is keyed on it too, so a
#: game whose shootout, low-scoring game and blowout were the middle of their tails (a one-in-twenty score past the
#: alternate lines books list) is played once more from the same seeds: the same 10,000 games, so the learned ranges
#: and the record stand, its tail kinds' games chosen again. "-shown3" (7 December): once more, so every file carries
#: the sims' own odds on each score it shows (simgame.score_odds) and a football game's typical game ends on one of
#: the finals the sims often end on (simgame.TYPICAL_COMMON). "-shown4" (the same evening): once more, so every file
#: carries what the tracker's other tiles should come to (simgame.score_expect: one of the scores shown hit or close,
#: the typical game's miss on a side's score).
SHOWN_KEY = "-shown4"
#: EVERY KIND'S GAME ENDS ON A COMMON FINAL (7 December 2026, engine/simgame.KIND_COMMON): football's kept files and
#: their if-he-sits versions are played once more from the same seeds, so the upset, the shootout, the low-scoring
#: game, the blowout and the thriller shown each end on a final the sims often end on. Football's alone: the other
#: engines pick their games as before, so their files are not played again.
KINDS_KEY = {"nfl": "-kinds1", "cfb": "-kinds1"}
#: A PASS'S BUDGET STARTS WHEN ITS SLATE IS READ (2026-12-02), and its first game is played whatever the clock says
#: (`spent`): on the sim lane the read is niced below every board build too, and college basketball's (fifty-odd games'
#: inputs) took 311 s on the box against the lane's 300 s budget, so its passes ended with every game left for later
#: and none ever played. A pass is now its read, its budget and the last game it started (launch.SIM_PASS_TIMEOUT_S).
#: The if-he-sits versions' own key suffix (simgameboard.sits_inputs): moved to play every one again.
SITS_KEY = "-sits1"
#: The Sim Games page's list (members'): one line a kept game (index_doc). Not under the games' own prefix, so it is
#: never taken for a game's file. One a league (index_name): the NFL's this.
INDEX_NAME = "nfl_simindex.json"
#: Each league's board (its public file; the private copy beside it is read first, board_doc).
BOARDS = {"nfl": "web/data/recommendations.json", "cfb": "web/data/cfb.json", "nhl": "web/data/nhl.json",
          "nba": "web/data/nba.json", "cbb": "web/data/cbb.json", "ufc": "web/data/ufc.json",
          "mlb": "web/data/mlb_recommendations.json", "wnba": "web/data/wnba.json"}
#: The leagues the Sim Game plays, and what each is called on the build's line.
LEAGUES = ("nfl", "cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba")
NAMES = {"nfl": "NFL", "cfb": "college football", "nhl": "NHL", "nba": "NBA", "cbb": "college basketball",
         "ufc": "UFC", "mlb": "MLB", "wnba": "WNBA"}


def index_name(league: str = "nfl") -> str:
    return f"{league if league in LEAGUES else 'nfl'}_simindex.json"


#: A SLATE'S RATES KEPT BETWEEN PASSES (2026-12-02; the heartbeat's read_parts on a 60-game Wednesday: college
#: basketball's history read was 200 s of a 207 s read, every pass, while no box score had landed). Each team's players'
#: rates (engine/simcourtboard.player_rates, which reads a team's rates off that team's own rows alone) are kept beside
#: the pass's counts with what they were read from: the league, the seasons, the newest row in the game logs and in the
#: league's shot table, and the day. A pass whose teams are all kept reads none again; one with new teams reads only
#: those; a newer row in either table, a new day or RATES_KEEP_S on the clock reads them all.
RATES_KEEP_S = 6 * 3600


def rates_stamp(conn, league: str, seasons) -> list:
    """What a kept slate's rates were read from (`kept_rates`): the league, the seasons, the newest game-log row, the
    newest row in the league's shot table (None without one) and the day."""
    from engine import simcourtboard as CB
    logs = conn.execute("SELECT MAX(rowid) FROM player_game_logs").fetchone()[0]
    shots, table = None, CB.SHOT_TABLE.get(str(league))
    if table:
        try:
            shots = conn.execute(f"SELECT MAX(rowid) FROM {table}").fetchone()[0]
        except Exception:                                   # noqa: BLE001 — no shot table: the logs alone
            shots = None
    return [str(league), [int(x) for x in seasons], logs, shots, dt.date.today().isoformat(), CB.RATES_VERSION]


def kept_rates(conn, league: str, teams, seasons, path, now: float | None = None) -> tuple[dict, int]:
    """``({team: {name: rates}}`` for ``teams``, how many teams were read now)``: the kept rates where they were read
    from what the tables hold now (`rates_stamp`) inside RATES_KEEP_S, the rest read (engine/simcourtboard
    .player_rates) and kept at ``path`` (None: none kept, every team read). Never raises for its file."""
    from engine import simcourtboard as CB
    now = time.time() if now is None else float(now)
    stamp = rates_stamp(conn, league, seasons) if path else None
    kept, at = {}, now
    if path:
        try:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
            if doc.get("stamp") == stamp and 0 <= now - float(doc.get("at") or 0.0) < RATES_KEEP_S:
                kept, at = dict(doc.get("rates") or {}), float(doc["at"])
        except (OSError, ValueError, TypeError, KeyError):
            kept, at = {}, now
    missing = [t for t in teams if t not in kept]
    if missing:
        kept.update(CB.player_rates(conn, missing, seasons, league=league))
        if path:
            try:
                tmp = Path(path).with_name(Path(path).name + ".tmp")
                tmp.write_text(json.dumps({"stamp": stamp, "at": at, "rates": kept}), encoding="utf-8")
                os.replace(tmp, path)
            except OSError:
                pass
    return {t: kept.get(t, {}) for t in teams}, len(missing)


def spent(t_play: float, budget: float, played: int, now: float | None = None) -> bool:
    """Whether a pass may start no more games: never before it has played one, then once ``budget`` seconds have
    passed since its slate was read (``t_play``, time.monotonic's). A budget below zero starts none (a pass asked to
    play nothing, as the suite's out-of-time pass is; the launcher's is SIM_PASS_BUDGET_S)."""
    if budget < 0:
        return True
    return played > 0 and (time.monotonic() if now is None else now) - t_play > budget


#: A GAME IS PLAYED AGAIN FOR A CHANGE ITS PAGE WOULD SHOW (2026-12-02). A game's key reads its inputs to two places,
#: and the board moves them on every rebuild (each player's projections follow the prices; basketball's league pace
#: is the slate's), so nearly every key changed from one pass to the next: at 12:20Z every NBA game's had, and a
#: college basketball pass played two games again while 52 had never been played. A pass now plays, in this order
#: (`order`):
#:   0. soonest first: a game with no file, a game whose parlays just posted, and a game that changed (below) once
#:      its start is LAST_CALL_S away (`tier_of`);
#:   1. soonest first: any other game that changed: its learned ranges, legs or engine; its inputs against the ones
#:      its file was played from (simrecord's pregame copy, `changed`): the spread or total by half a point, the
#:      market's chance by MARKET_MOVE, a player in or out, a starter, a line or a flag, any number by more than
#:      CHANGE_REL of itself (and CHANGE_ABS); or one of our picks the file does not count (`need`);
#:   2. oldest file first: a game whose inputs have only drifted, once its file is DRIFT_S old (DRIFT_FAR_S while
#:      its start is more than DAY_S away: the NFL's week, whose numbers move slowly) or its start is LAST_CALL_S
#:      away (the last sim before the start is the one graded);
#:   3. a game under way with no file (it is shown, never graded);
#: and holds the rest (the heartbeat's "held"), until a change or the clock says otherwise.
#: UNPLAYED BEFORE CHANGED (2026-12-02): the first college basketball pass in that order played two games again for
#: their markets moving while 53 games had no file at all; a game with no sim shows nothing, one played on a market a
#: few points off still shows its game, and its last call plays it again before it starts.
CHANGE_REL = 0.10
CHANGE_ABS = 0.05
MARKET_MOVE = 0.025
DRIFT_S = 90 * 60
DRIFT_FAR_S = 6 * 3600
DAY_S = 24 * 3600
LAST_CALL_S = 2 * 3600
#: The inputs no page reads: the moneylines (the market's chances stand for them), the pictures, a hitter's spray
#: (drawn for the page only; simdiamondboard.inputs_key leaves it out too).
UNREAD = frozenset({"home_ml", "away_ml", "faces", "spray"})
#: The keys read as a line (half a point moves it) and as the market's chances (MARKET_MOVE does).
LINE_KEYS = frozenset({"spread", "total", "run_line"})
MARKET_KEY = "market"
#: THE WEATHER'S OWN STEPS (2026-12-02): a forecast moves by the hour, so the game is played again when its wind moves
#: 5 mph, its temperature 10°F or its chance of rain a quarter, or rain or snow comes or goes (a flag: any change).
WEATHER_KEY = "weather"
WEATHER_MOVE = {"wind_mph": 5.0, "temp_f": 10.0, "precip_chance": 0.25}


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def changed(old, new, path: str = "", tol: str = "") -> str:
    """Where ``new`` differs from ``old`` (the inputs a file was played from) in a way its page would show at once:
    the path to the first such place ("teams/BOS/players/Jaylen Brown"), or "" when they have only drifted. A record
    in or out of a dict (a player, a club) counts, a number's key (a market priced since) does not; a string or a flag
    counts; a number counts past CHANGE_REL of itself and CHANGE_ABS, a line (LINE_KEYS) at half a point, the market's
    chance (MARKET_KEY) at MARKET_MOVE. ``tol``: the rule a parent set ("line", "market")."""
    if isinstance(old, dict) and isinstance(new, dict):
        for k in sorted(set(old) | set(new), key=str):
            if k in UNREAD:
                continue
            here = f"{path}/{k}" if path else str(k)
            if k not in old or k not in new:
                v = new[k] if k in new else old[k]
                if v is not None and not _num(v):
                    return here
                continue
            sub = ("line" if not path and k in LINE_KEYS else "market" if not path and k == MARKET_KEY
                   else "weather" if not path and k == WEATHER_KEY else tol)
            why = changed(old[k], new[k], here, sub)
            if why:
                return why
        return ""
    if isinstance(old, list) and isinstance(new, list):
        if len(old) != len(new):
            return path or "list"
        for i, (a, b) in enumerate(zip(old, new)):
            why = changed(a, b, f"{path}/{i}", tol)
            if why:
                return why
        return ""
    if _num(old) and _num(new):
        a, b = float(old), float(new)
        if a != a or b != b:                                   # NaN: the same only beside another
            return "" if a != a and b != b else path
        if tol == "line":
            return path if abs(a - b) >= 0.5 else ""
        if tol == "market":
            return path if abs(a - b) >= MARKET_MOVE else ""
        if tol == "weather":
            step = WEATHER_MOVE.get(path.rsplit("/", 1)[-1], 0.0)
            return path if a != b and abs(a - b) >= step else ""
        return path if abs(a - b) > max(CHANGE_ABS, CHANGE_REL * max(abs(a), abs(b))) else ""
    return "" if old == new else (path or "value")


def pick_id(p: dict) -> tuple:
    """One of our picks as a file counts it: (player, market, side); its line moving is drift."""
    return (str(p.get("player") or ""), str(p.get("market") or ""), str(p.get("side") or "").lower())


def need(have, key: str, base: str, inputs, picks, version, trials, played_from) -> str:
    """Why a game must be played before the slate's drift is (`order` tier 0), or "": "new" (no file), "posted" (its
    parlays posted, or the learned ranges or the legs' form changed: the key past the inputs' ``base``), "engine",
    "unread" (no copy of the inputs its file was played from), the first segment of `changed`'s path ("spread",
    "teams", "proj", ...), or "picks" (one of our picks, ``picks``, the file does not count)."""
    if not have:
        return "new"
    old_key = str(have.get("key") or "")
    if old_key != key:
        if old_key[len(base):] != key[len(base):]:
            return "posted"
        if have.get("version") != version or have.get("trials") != trials:
            return "engine"
        if not isinstance(played_from, dict):
            return "unread"
        why = changed(played_from, json.loads(json.dumps(inputs, default=str)))
        if why:
            return why.split("/")[0]
    # our picks are no part of the key: a pick posted since plays the game again whatever its inputs did
    seen = ({tuple(x) for x in have.get("picks_seen") or []} if "picks_seen" in have
            else {pick_id(p) for p in have.get("props") or []})
    return "picks" if any(pick_id(p) not in seen for p in picks or []) else ""


def _age_s(built_at, now: dt.datetime | None = None) -> float:
    """Seconds since a file was played (its ``built_at``, the box's clock); a file with none reads as old."""
    try:
        return ((now or dt.datetime.now()) - dt.datetime.fromisoformat(str(built_at))).total_seconds()
    except (TypeError, ValueError):
        return float("inf")


def _to_start_s(when: str, now: dt.datetime | None = None) -> float | None:
    """Seconds to a start written as simgameboard.start_utc writes it; None when there is none."""
    try:
        t = dt.datetime.strptime(when, "%Y-%m-%dT%H:%MZ").replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None
    return (t - (now or dt.datetime.now(dt.timezone.utc))).total_seconds()


def tier_of(why: str, to_start) -> int:
    """A game `need` says to play, its tier (`order`): 0 for a game with no file, its parlays just posted, a forced
    pass, or any change once its start is LAST_CALL_S away (``to_start``, seconds; None: no start read); 1 for any
    other change."""
    if why in ("new", "posted", "forced", "out"):
        return 0
    return 0 if to_start is not None and to_start <= LAST_CALL_S else 1


def order(rows) -> list:
    """The pass's games to play, in the order it plays them: ``rows`` are (tier, start, built_at, i, why), tiers 0
    and 1 soonest first, tier 2 oldest file first, tier 3 soonest first, each in the board's order on a tie.

    A GAME PLAYED AGAIN FOR A MAN RULED OUT SINCE ITS FILE (why "out") GOES FIRST OF ALL (15 December 2026). The
    heartbeat's live check read "The nba sims still play a man ruled out (outs 2, left 2, kept 0)" on the 14 December
    evening slate: on the one-processor box a pass plays about one game in its budget, and the two replays waited
    behind games starting sooner. A game with no file shows no sim; a game whose file plays a man who will not play
    shows a wrong one, which the owner has asked never to see ("I see Puka Nacua in the rams vs chiefs sim but he's
    out for mcl surgery")."""
    def sort_key(r):
        tier, start, built, i, why = r
        return (tier, 0 if why == "out" else 1, (built or "") if tier == 2 else (start or "~"), i)
    return sorted(rows, key=sort_key)


def raw_game(board: dict | None, g: dict) -> dict:
    """The board's own row for a game the slate reads (its scan's or tape's injury rows ride on it), else ``g``."""
    for x in (board or {}).get("games") or []:
        if isinstance(x, dict) and x.get("home") == g.get("home") and x.get("away") == g.get("away") \
                and (not g.get("date") or str(x.get("date") or "")[:10] in ("", str(g.get("date"))[:10])):
            return x
    return g


def _load(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def board_doc(public: Path, need: str = "games"):
    """The league's board: the private copy when there is one (the projections ride in its paid rows; the UFC card's
    picks and priced markets in its). ``need``: the key a board must carry to be played from (the UFC card's bouts,
    `sim_bouts`, where the other leagues have `games`)."""
    from engine import gate
    full = gate.full_board_file(public.name)
    for p in ((full,) if full else ()) + (public,):
        doc = _load(Path(p)) if p else None
        if isinstance(doc, dict) and doc.get(need):
            return doc
    return None


def write(full_dir: Path, name: str, doc: dict) -> Path:
    """Atomically, with the served sidecar beside it (the bytes /api/board hands out)."""
    from engine import gate
    full_dir.mkdir(parents=True, exist_ok=True)
    path = full_dir / name
    text = gate._compact(doc)
    for p in (path, gate.served_sidecar(path)):
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(text)
        os.replace(tmp, p)
    return path


def sweep(full_dir: Path, today: dt.date, league: str = "nfl") -> int:
    """Files whose game is more than KEEP_DAYS gone."""
    from engine import gate, simgameboard as SB
    n = 0
    files = [(p, SB.prefix(league)) for p in SB.kept_files(full_dir, league)]
    if SB.league_of(league) == "nfl":
        files += [(p, SB.SITS_PREFIX) for p in SB.sits_kept(full_dir)]
    for p, pre in files:
        try:
            day = dt.date.fromisoformat(p.name[len(pre):len(pre) + 10])
        except ValueError:
            continue
        if (today - day).days > KEEP_DAYS:
            for q in (p, gate.served_sidecar(p)):
                try:
                    q.unlink()
                except OSError:
                    pass
            n += 1
    return n


def index_doc(full_dir: Path, league: str = "nfl", skipped: list | None = None, sits: dict | None = None) -> dict:
    """One line a kept game for the Sim Games page's list: who, when, and what the 10,000 games said; and each
    game on the board that cannot be played (``skipped``: too few of a side's games on file, such as a college game
    against a school whose box scores we do not hold), so its page says why instead of promising it soon. ``sits``:
    {game file: [its if-he-sits versions on file, each starter still unsure]}, said on the game's line."""
    from engine import simgame as S_, simgameboard as SB
    games = []
    for p in SB.kept_files(full_dir, league):
        doc = _load(p)
        if not isinstance(doc, dict) or not doc.get("home") or not doc.get("away"):
            continue
        # the one typical score (7 December): the final of the typical game the page plays, never each side's median
        shown = S_.shown_scores(doc.get("replays"))
        typical = shown.get("typical")
        # and every other sim game's score the page shows (8 December), so the Final scores list checks a game just
        # ended against all of them before the record grades it (the likeliest finals are not counted, 9 December:
        # engine/simrecord.game_scores)
        others = {k: v for k, v in shown.items() if k != "typical"}
        games.append({k: doc.get(k) for k in ("away", "home", "date", "kickoff", "median", "points", "p_home_win",
                                              "p_home_cover", "p_over", "p_ot", "spread", "total", "trials",
                                              "built_at")}
                     | {"file": p.name, "parlays": len(doc.get("parlays") or [])}
                     | ({"typical": typical} if typical else {})
                     | ({"shown": others} if others else {})
                     | ({"sits": (sits or {})[p.name]} if (sits or {}).get(p.name) else {}))
    return {"league": SB.league_of(league), "built_at": dt.datetime.now().isoformat(timespec="seconds"), "games": games,
            "skipped": list(skipped or [])}


def fight_index_doc(full_dir: Path, skipped: list | None = None) -> dict:
    """The UFC list's lines: one a kept bout (who, when, and what the 10,000 fights said: each man's chance, how it
    ends, the typical fight's ending), and each bout on the card that cannot be fought (``skipped``: a man with no
    dossier), so its card says why."""
    from engine import simgameboard as SB
    fights = []
    for p in SB.kept_files(full_dir, "ufc"):
        doc = _load(p)
        if not isinstance(doc, dict) or not doc.get("a") or not doc.get("b"):
            continue
        t = (doc.get("replays") or {}).get("typical") or {}
        fights.append({k: doc.get(k) for k in ("a", "b", "date", "kickoff", "division", "rounds", "title", "p_a_win",
                                               "p_b_win", "p_draw", "p_distance", "method", "median_end", "market",
                                               "trials", "built_at")}
                      | {"file": p.name, "props": len(doc.get("props") or []),
                         "typical": {k: t.get(k) for k in ("winner", "method", "round", "secs")} if t else None})
    return {"league": "ufc", "built_at": dt.datetime.now().isoformat(timespec="seconds"), "fights": fights,
            "skipped": list(skipped or [])}


def fight_record_pass(full_dir: Path) -> dict:
    """Grade every kept pregame fight whose result is in, and write the page's record. Never raises."""
    from engine import db as _db, simfightrecord as FR
    try:
        conn = _db.connect()
        try:
            counts = FR.grade_pass(conn, full_dir)
        finally:
            conn.close()
        doc = FR.record_doc(full_dir)
        write(full_dir, FR.RECORD_NAME, doc)
        counts["record"] = doc["summary"].get("fights", 0)
        return counts
    except Exception as exc:                                  # noqa: BLE001
        print(f"  Sim Game (UFC): the record pass failed ({type(exc).__name__}: {exc})")
        return {}


def fight_main(args, t0: float, full_dir: Path, state) -> int:
    """THE UFC SIM GAME's pass (engine/simfight): every bout on the card with both men's dossiers fought 10,000
    times in five-second steps, its typical fight and its kin kept for the page; the card's markets counted across
    the fights; each bout's last fight before the bell kept for the record (engine/simfightrecord). A bout is fought
    again only when what it is fought from moves (simfightboard.inputs_key: the market's chance to two points, the
    method model, a dossier, the board's markets on it)."""
    from engine import simfight as F, simfightboard as FB, simfightrecord as FR, simgameboard as SB
    board = board_doc(ROOT / (args.board or BOARDS["ufc"]), need="sim_bouts")
    removed = sweep(full_dir, dt.date.today(), "ufc")
    bouts = FB.board_fights(board) if board else []
    if args.game:
        a, _, b = args.game.partition("@")
        bouts = [f for f in bouts if FB.slug(f["a"]) == FB.slug(a) and FB.slug(f["b"]) == FB.slug(b)]
    if not bouts:
        write(full_dir, index_name("ufc"), fight_index_doc(full_dir))
        rec = fight_record_pass(full_dir)
        print(f"  Sim Game (UFC): no bouts on the card (removed {removed} old file(s))")
        note_pass(state, result="no card" if not board else "no games", removed=removed,
                  graded=rec.get("graded", 0), record=rec.get("record", 0))
        return 0
    trials = args.trials or F.TRIALS
    store = FB.dossiers(args.dossiers)
    kept = {p.name: p for p in SB.kept_files(full_dir, "ufc")}
    slate = []
    for f in bouts:
        fname = FB.file_name(f)
        inputs = FB.fight_inputs(f, store)
        if inputs is None:
            slate.append((f, fname, None, None, None, None))
            continue
        props = FB.fight_props(board, f)
        key = FB.inputs_key(inputs, F.VERSION, trials) + ("-" + FB.props_key(props) if props else "")
        have = _load(kept[fname]) if fname in kept else None
        slate.append((f, fname, inputs, props, key, have))
    to_play = sum(1 for f, _n, inputs, _p, key, have in slate if inputs is not None and f["state"] == "pre"
                  and (not have or have.get("key") != key))
    each, first = LEAGUE_BUDGET["ufc"]
    budget = args.budget if args.budget is not None else (first if to_play > len(bouts) / 2 else each)
    played, same, left, under_way, missing, new, moved, nxt = [], 0, 0, 0, 0, 0, 0, ""
    t_play = time.monotonic()
    read_s, fight_s, skipped = t_play - t0, [], []
    for f, fname, inputs, props, key, have in slate:
        if inputs is None:
            missing += 1
            skipped.append({"file": fname, "a": f["a"], "b": f["b"], "date": f["date"],
                            "missing": FB.missing(f, store)})
            continue
        if f["state"] != "pre" and have:
            under_way += 1
            continue
        pregame = f["state"] == "pre"
        if have and have.get("key") == key and not args.force:
            same += 1
            rp = FR.path_for(full_dir, str(have.get("date") or ""), have.get("a"), have.get("b"))
            if pregame and rp is not None and not rp.exists():
                FR.save_pregame(full_dir, have, inputs)
            continue
        if spent(t_play, budget, len(played)):
            left += 1
            when = SB.start_utc(f)
            nxt = min(nxt, when) if nxt and when else (nxt or when)
            continue
        t1 = time.monotonic()
        new, moved = new + (not have), moved + bool(have)
        doc = F.run(inputs, trials=trials, date=f["date"], props=props)
        face = FB.faces(store, f)
        doc.update({"key": key, "date": f["date"], "kickoff": f["kickoff"], "venue": f.get("venue", ""),
                    "city": f.get("city", ""), "cage_ft": inputs.get("cage_ft"),
                    "built_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "faces": {str(i): face[n] for i, n in enumerate((f["a"], f["b"])) if n in face}})
        # the moneyline it was anchored to, or our model's chance where the card had no price (the page says which)
        doc["market"] = dict(doc.get("market") or {}, priced=bool((inputs.get("market") or {}).get("priced")))
        write(full_dir, fname, doc)
        if pregame:
            FR.save_pregame(full_dir, doc, inputs)
        fight_s.append(time.monotonic() - t1)
        played.append(f"{f['a']} vs {f['b']} {fight_s[-1]:.1f}s")
    write(full_dir, index_name("ufc"), fight_index_doc(full_dir, skipped))
    rec = fight_record_pass(full_dir)
    secs = time.monotonic() - t0
    print(f"  Sim Game (UFC): {len(played)} bout(s) fought ({', '.join(played) or 'none'}), {same} kept, "
          f"{under_way} under way or over, {left} left for the next pass, {missing} without a dossier, "
          f"{removed} old file(s) removed, {rec.get('graded', 0)} graded ({rec.get('record', 0)} in the record)"
          f" — {secs:.1f}s")
    note_pass(state, result="played", played=len(played), kept=same, under_way=under_way, left=left, missing=missing,
              removed=removed, seconds=round(secs, 1), files=len(SB.kept_files(full_dir, "ufc")), parlays=0,
              graded=rec.get("graded", 0), record=rec.get("record", 0), read_s=round(read_s, 1),
              game_s=round(sum(fight_s) / len(fight_s), 1) if fight_s else None, next=nxt or None, new=new,
              moved=moved, cpu_s=round(time.process_time() - args.cpu0, 1))
    return 0


def note_players(path, rosters: dict) -> None:
    """``{file: [player, ...]}``, each file's players as simgameboard.players_in names them (simgameboard.players_path),
    atomically. Never raises."""
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"at": dt.datetime.now().isoformat(timespec="seconds"),
                                   "files": {f: sorted(set(names)) for f, names in rosters.items()}}))
        os.replace(tmp, path)
    except OSError:
        pass


def _off(rec: dict) -> dict:
    """The record pass's `off` counts (engine/simrecord.off_counts) for a pass's note, {} when it has none."""
    return {"off": rec["off"]} if (rec or {}).get("off") else {}


def note_pass(path, **counts) -> None:
    """The pass's counts for the heartbeat (simgameboard.STATE), atomically. Never raises."""
    if not path:
        return
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(dict(counts, at=dt.datetime.now().isoformat(timespec="seconds"))))
        os.replace(tmp, path)
    except OSError:
        pass


def record_only(full_dir: Path, league: str, state) -> int:
    """GRADED WHILE IT WAITS (2026-12-04). A league whose next games are days off sits the lane's rounds out while
    another's start tonight (launch._sim_can_wait), and its finished games were graded only inside a full pass: KC at
    LA ended on Thursday night and the NFL's Sim Games record still read nothing on Friday afternoon. This grades the
    kept games and writes the record without playing anything, and notes the counts beside the last pass's own
    (its ``at``, ``next`` and ``left`` are kept: the lane's turns read them) with ``graded_at``."""
    graded = record_pass(full_dir, league)
    if state:
        try:
            prev = json.loads(Path(state).read_text())
        except (OSError, ValueError):
            prev = {}
        prev = prev if isinstance(prev, dict) else {}
        prev.update(graded=graded.get("graded", 0), record=graded.get("record", prev.get("record", 0)),
                    graded_at=dt.datetime.now().isoformat(timespec="seconds"))
        for key in ("learned", "score"):
            if graded.get(key) is not None:
                prev[key] = graded[key]
        if graded:
            prev.pop("off", None)
            if graded.get("off"):
                prev["off"] = graded["off"]
        try:
            tmp = Path(state).with_name(Path(state).name + ".tmp")
            tmp.write_text(json.dumps(prev))
            os.replace(tmp, state)
        except OSError:
            pass
    print(f"  Sim Game: record only — {graded.get('graded', 0)} graded, {graded.get('record', 0)} in the record")
    return 0


def closes_now(league: str):
    """How far the league's finals land from their closes (engine/simclose, measured at most once a day), the
    heartbeat's copy; None when nothing was measured. Never raises."""
    try:
        from engine import db as _db, simclose as SC
        conn = _db.connect()
        try:
            return SC.public(SC.current(conn, league))
        finally:
            conn.close()
    except Exception:                                         # noqa: BLE001
        return None


def engine_version(league: str):
    """The VERSION of the engine a league's games are played by: a league's learned ranges are read only off the
    games its current engine played (engine/simfit.fit_league)."""
    if league == "nhl":
        from engine import simrink as M
    elif league in ("nba", "cbb", "wnba"):
        from engine import simcourt as M
        return M.league_version(league)
    elif league == "mlb":
        from engine import simdiamond as M
    else:
        from engine import simgame as M
        return M.league_version(league)
    return M.VERSION


def record_pass(full_dir: Path, league: str = "nfl") -> dict:
    """Grade every kept pregame simulation whose final is in, write the page's record, and learn from it: the
    league's ranges fitted to where the real lines fell (engine/simfit), saved for the next pass's games and said on
    the record. Never raises."""
    from engine import db as _db, simfit as SF, simrecord as SR
    try:
        conn = _db.connect()
        try:
            counts = SR.grade_pass(conn, full_dir, league=league)
        finally:
            conn.close()
        doc = SR.record_doc(full_dir, league, version=engine_version(league))
        if SF.family(league):
            fit = SF.fit_league(SR.rows(full_dir, league), league, engine_version(league))
            SF.save(league, fit)
            doc["learned"] = SF.public(fit)
            counts["learned"] = SF.note(fit)
        write(full_dir, SR.record_name(league), doc)
        counts["record"] = doc["summary"].get("games", 0)
        counts["score"] = SR.scores(doc["summary"])
        # who the sims run off his own nights, and which positions' stats lean (engine/simrecord.off_counts, 14
        # December 2026): numbers only, the names stay on the members' record
        off = SR.off_counts(doc["summary"])
        if off:
            counts["off"] = off
        return counts
    except Exception as exc:                                  # noqa: BLE001
        print(f"  Sim Game: the record pass failed ({type(exc).__name__}: {exc})")
        return {}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--league", default="nfl", choices=LEAGUES)
    ap.add_argument("--board", default=None, help="the board file (default: the league's, BOARDS)")
    ap.add_argument("--budget", type=float, default=None)
    ap.add_argument("--trials", type=int, default=None)
    ap.add_argument("--game", default="", help="AWAY@HOME: play this game only")
    ap.add_argument("--force", action="store_true", help="play again even when kept")
    ap.add_argument("--out", default=None, help="the folder to write to (default: the members' folder)")
    ap.add_argument("--state", default=None, help="where the pass is noted (default: the heartbeat's, with no --out)")
    ap.add_argument("--dossiers", default=None, help="the UFC dossiers (default: the card's own, data/)")
    ap.add_argument("--lane", action="store_true", help="the launcher's sim lane: below every board build (SIM_NICE)")
    ap.add_argument("--record-only", action="store_true",
                    help="grade the kept games and write the record, playing nothing (a league waiting its turn)")
    args = ap.parse_args(argv)
    args.cpu0 = time.process_time()
    if args.lane:
        from engine.childproc import lower_self
        lower_self(nice=SIM_NICE, oom_adj=SIM_OOM_ADJ)

    from engine import db as _db, gate, simgame as S, simgameboard as SB, simrecord as SR
    t0 = time.monotonic()
    league = args.league
    name = NAMES[league]
    full_dir = Path(args.out) if args.out else gate.FULL_DIR
    state = args.state or (None if args.out else SB.state_path(league))
    if args.record_only:
        return record_only(full_dir, league, state)
    if league == "ufc":
        return fight_main(args, t0, full_dir, state)
    board = board_doc(ROOT / (args.board or BOARDS[league]))
    t_board = time.monotonic()
    if not board:
        # A NIGHT OFF STILL GRADES LAST NIGHT (9 December 2026). The NBA's board turned to a date with no games while
        # 8 December's finals were in, and its passes noted "no board" and stopped there: last night's kept games
        # waited a game day for their grading, the record page with them, and the heartbeat's line lost the record's
        # counts (the 14:20Z check found `score` on every league with games but the NBA's). Graded here as the
        # "no games" pass below grades, and noted the same way.
        rec = record_pass(full_dir, league)
        print(f"  Sim Game: no {name} board with games — nothing to play")
        note_pass(state, result="no board", graded=rec.get("graded", 0), record=rec.get("record", 0),
                  learned=rec.get("learned"), score=rec.get("score"), **_off(rec))
        return 0
    hockey = league == "nhl"
    hoops = league in ("nba", "cbb", "wnba")
    diamond = league == "mlb"
    if hockey:
        from engine import rinkfit as RF, simrink as R, simrinkboard as RB
        games = RB.board_games(board)
    elif hoops:
        from engine import courtfit as CF, simcourt as C, simcourtboard as CB
        games = CB.board_games(board)
    elif diamond:
        from engine import simdiamond as Dm, simdiamondboard as DMB
        games = DMB.board_games(board)
    else:
        games = SB.board_games(board)
    if args.game:
        away, _, home = args.game.upper().partition("@")
        games = [g for g in games if g["away"] == away and g["home"] == home]
    removed = sweep(full_dir, dt.date.today(), league)
    if not games:
        write(full_dir, index_name(league), index_doc(full_dir, league))
        rec = record_pass(full_dir, league)
        print(f"  Sim Game: no priced games on the board (removed {removed} old file(s))")
        note_pass(state, result="no games", removed=removed, graded=rec.get("graded", 0), record=rec.get("record", 0),
                  learned=rec.get("learned"), score=rec.get("score"), **_off(rec))
        return 0
    engine = R if hockey else C if hoops else Dm if diamond else S
    # WHAT THE RECORD TAUGHT THE SIMS (engine/simfit, 2026-12-02): each learned stat's stretch, from the league's last
    # record pass, only while the engine that played the graded games is the one playing these; a game is keyed on it
    from engine import simfit as SF
    learned_fit = SF.load(league)
    ver = engine_version(league)              # the league's own (basketball's NBA plays its own)
    learned = SF.widths(learned_fit) if learned_fit.get("version") == ver else {}
    trials = args.trials or engine.TRIALS
    injuries = _load(ROOT / "web" / "data" / "injuries.json") or {}
    # the names men of two clubs carry, off the league's rosters: each is out at his own club only (simgameboard
    # .two_clubs; a league the report lists nobody for needs none)
    two = (SB.two_clubs(_load(ROOT / "web" / "data" / f"rosters_{league}.json"))
           if (injuries.get("sports") or {}).get(league) else {})
    conn = _db.connect()
    try:
        # baseball's games are played off its play-by-play (mlb_pa), the other leagues' off their game logs
        latest = conn.execute("SELECT MAX(season) FROM mlb_pa" if diamond else
                              "SELECT MAX(season) FROM player_game_logs WHERE sport=?",
                              () if diamond else (league,)).fetchone()[0]
        if latest is None:
            print(f"  Sim Game: no {name} logs — nothing to play")
            note_pass(state, result="no logs")
            return 0
        seasons = (int(latest) - 1, int(latest))
        teams = sorted({g["home"] for g in games} | {g["away"] for g in games})
        routes = None
        if hockey:
            # every skater's rates, his own shots and each club's power-play units, read once for the slate (the
            # fitted expected-goals model prices each shot: engine/nhl/xg)
            from engine.nhl import xg as X
            xg_model = X.load()
            rates = RB.player_rates(conn, teams, seasons, xg_model)
            # THE DEFENCE MAP (engine/rinkfit, 2026-12-02): where each club lets its opponents shoot from, read only
            # once the box's held-out measurement holds; else {} and nothing moves
            rmap = RF.sim_defence(conn)
        elif hoops:
            # every player's rates, his zones and spots and when in a game his shots come (his share of the floor
            # through it), read once for the slate (player_game_logs; nba_shots, college's cbb_shots; the WNBA's logs
            # alone)
            rates, rates_read = kept_rates(conn, league, teams, seasons,
                                           Path(state).with_name(f"simrates_{league}.json") if state else None)
            # THE DEFENCE BY ZONE (engine/courtfit, 2026-12-02): each club's makes and tries allowed by zone, read
            # only for a reading the box's held-out measurement holds for in this league; else {} and nothing moves
            dzone = CF.sim_defence(conn, league)
        elif diamond:
            # each hitter's and pitcher's plate appearances by hand and where his balls in play go, each pitcher's
            # mix, the steals and each club's bullpen, read once for the slate (mlb_pa, mlb_pitches, mlb_bat_games)
            data = DMB.read(conn, games, board, injuries)
        else:
            logs = SB.team_logs(conn, teams, seasons, league)
            # each throw's route: the route chart's targets (engine/simroutes), read once for the slate (the
            # NFL's: the college chart names no route, side or depth)
            if league == "nfl":
                from engine import simroutes
                routes = simroutes.read(conn, teams, int(latest))
    finally:
        conn.close()
    t_data = time.monotonic()
    faces = SB.faces(board)
    reserve: dict = {}                         # the NFL's reserve lists, read in its branch below
    if hockey:
        proj = RB.projections(board)
        xgf = RB.xg_fn(xg_model)

        def make_inputs(g):
            return RB.game_inputs(g, board, rates, proj, outs_of(g), rmap=rmap)

        def outs_of(g):
            return RB.out_players(g, injuries, two)

        def key_of(inputs):
            return RB.inputs_key(inputs, R.VERSION, trials)

        def run_one(g, inputs, tickets):
            return R.run(inputs, trials=trials, date=g["date"], props=RB.game_props(board, g), parlays=tickets,
                         xg_fn=xgf, fit=learned, legs=SB.game_legs(board, g, scorers=False))
    elif hoops:
        proj = CB.projections(board)

        def make_inputs(g):
            return CB.game_inputs(g, board, rates, proj, outs_of(g), league, dzone=dzone)

        def outs_of(g):
            return CB.out_players(g, injuries, league, two)

        def key_of(inputs):
            return CB.inputs_key(inputs, C.league_version(league), trials)

        def run_one(g, inputs, tickets):
            return C.run(inputs, trials=trials, date=g["date"], props=CB.game_props(board, g), parlays=tickets,
                         fit=learned, legs=SB.game_legs(board, g, scorers=False))

        def short_sides(g):
            # the side (or sides) with fewer than eight players on file: the game cannot be played without them
            return [c for c in (g["away"], g["home"])
                    if len(CB.team_inputs(c, g, rates, proj, outs_of(g), league)["players"]) < 8]
    elif diamond:
        def make_inputs(g):
            return DMB.game_inputs(g, data)

        def outs_of(g):
            return SB.out_players(injuries, league, two)

        def key_of(inputs):
            return DMB.inputs_key(inputs, Dm.VERSION, trials)

        def run_one(g, inputs, tickets):
            return Dm.run(inputs, trials=trials, date=g["date"], props=DMB.game_props(board, g), parlays=tickets,
                          fit=learned, legs=SB.game_legs(board, g, scorers=False))

        def short_sides(g):
            # the side (or sides) with no nine on file or no probable starter
            return DMB.short_sides(g, data)
    else:
        out = SB.out_players(injuries, league, two)
        proj, tds = SB.projections(board), SB.td_chances(board)
        # the NFL's reserve lists (the weekly injury report never carries them): each club's men on one are out
        reserve = SB.reserve_list(league, latest)

        def outs_of(g):
            return out | {SB.at_club(r["player"], r["team"])
                          for r in SB.reserve_rows(reserve, logs, (g["away"], g["home"]))}

        def make_inputs(g):
            return SB.game_inputs(g, logs, proj, tds, outs_of(g), board, routes, league)

        def key_of(inputs):
            return SB.inputs_key(inputs, S.league_version(league), trials)

        def run_one(g, inputs, tickets):
            return S.run(inputs, trials=trials, date=g["date"], props=SB.game_props(board, g), parlays=tickets,
                         fit=learned, legs=SB.game_legs(board, g))
    kept = {p.name: p for p in SB.kept_files(full_dir, league)}
    # every game's inputs and key first: the pass's budget reads how many need playing, and `order` in what order
    slate, bases, picks_of, rosters = [], {}, {}, {}
    for g in games:
        fname = SB.file_name(g, league)
        inputs = make_inputs(g)
        if inputs is None:
            slate.append((g, fname, None, None, None, None))
            continue
        tickets = SB.game_parlays(board, g)
        # a game whose parlays have posted is played again once, to count them (simgameboard.game_parlays)
        bases[fname] = key_of(inputs)
        key = bases[fname] + ("-" + SB.parlays_key(tickets) if tickets else "") + (
            "-fit:" + SF.key(learned) if learned else "") + LEGS_KEY + SHOWN_KEY + KINDS_KEY.get(league, "")
        have = _load(kept[fname]) if fname in kept else None
        if have:
            rosters[fname] = SB.players_in(have, two)
        # our picks on it (every engine counts simgameboard.game_props'): one the file does not count plays it again
        picks_of[fname] = SB.game_props(board, g)
        slate.append((g, fname, inputs, tickets, key, have))
    played, same, left, under_way, missing, counted, new, moved, nxt = [], 0, 0, 0, 0, 0, 0, 0, ""
    held, why_n, rows = 0, {}, []
    out_games, out_kept, out_left = [], [], 0
    now_utc, now_box = dt.datetime.now(dt.timezone.utc), dt.datetime.now()
    for i, (g, fname, inputs, tickets, key, have) in enumerate(slate):
        if inputs is None:
            missing += 1
            continue
        pregame = g["state"] in ("pre", "")
        if not pregame and have:
            under_way += 1
            continue
        when = SB.start_utc(g)
        if not pregame:
            rows.append((3, when, "", i, "under way"))
            continue
        if args.force:
            rows.append((0, when, "", i, "forced"))
            continue
        rp = played_from = None
        if have:
            rp = SR.path_for(full_dir, str(have.get("date") or ""), have.get("away"), have.get("home"), league,
                             SR.leg_of(have))
            if have.get("key") != key:
                rec_doc = SR._read(rp) if rp is not None and rp.exists() else None
                played_from = rec_doc.get("inputs") if isinstance(rec_doc, dict) else None
        why = need(have, key, bases[fname], inputs, picks_of[fname], ver, trials, played_from)
        to_start = _to_start_s(when, now_utc)
        # A MAN RULED OUT SINCE THE FILE WAS PLAYED (2026-12-02; Ethan: "I see Puka Nacua in the rams vs chiefs sim but
        # he's out for mcl surgery"): the file plays him, so the game is played again before any other change; the
        # inputs read now leave him out, so `need` has found the change. A file the inputs still play him in (a
        # reader's miss) is never replayed for it: the build's log names him, the heartbeat counts him (out_kept_n)
        gone = SB.ruled_out(have, outs_of(g)) if have else []
        if gone and why:
            why = "out"
            out_games.append(f"{g['away']}@{g['home']}: {', '.join(gone)}")
        elif gone:
            out_kept.extend(gone)
        if why:
            rows.append((tier_of(why, to_start), when, "", i, why))
            continue
        if have.get("key") == key:
            same += 1
            # a game played before the record was kept goes into it as it stands (the same inputs played it)
            if rp is not None and not rp.exists():
                SR.save_pregame(full_dir, have, inputs, league)
            continue
        # its inputs have only drifted: played again once its file has stood DRIFT_S (DRIFT_FAR_S a day or more out),
        # or in the last call
        wait = DRIFT_FAR_S if to_start is not None and to_start > DAY_S else DRIFT_S
        if _age_s(have.get("built_at"), now_box) >= wait or (to_start is not None and to_start <= LAST_CALL_S):
            rows.append((2, when, str(have.get("built_at") or ""), i, "drift"))
        else:
            held += 1
    rows = order(rows)
    each, first = LEAGUE_BUDGET.get(league, (BUDGET, FIRST_BUDGET))
    budget = args.budget if args.budget is not None else (first if len(rows) > len(games) / 2 else each)
    t_play = time.monotonic()
    read_s, game_s = t_play - t0, []
    # where the read went: the board's file, the history, every game's inputs and key (the heartbeat's read_parts)
    read_parts = {"board": round(t_board - t0, 1), "data": round(t_data - t_board, 1),
                  "slate": round(t_play - t_data, 1)}
    if hoops:
        # how many of the slate's teams were read this pass, the rest kept from an earlier one (kept_rates)
        read_parts["teams_read"] = rates_read
    skipped = [{"file": fname, "away": g["away"], "home": g["home"], "date": g["date"],
                "short": short_sides(g) if hoops or diamond else []}
               for g, fname, inputs, _t, _k, _h in slate if inputs is None]
    for tier, when, _built, i, why in rows:
        g, fname, inputs, tickets, key, have = slate[i]
        if spent(t_play, budget, len(played)):
            left += 1
            out_left += why == "out"
            # the soonest game left for later: the sim lane plays this league next when it is the day's soonest (a
            # game under way is no reason to: its start has passed, and launch._sim_order would put the league first)
            if tier != 3:
                nxt = min(nxt, when) if nxt and when else (nxt or when)
            continue
        pregame = g["state"] in ("pre", "")
        t1 = time.monotonic()
        new, moved = new + (not have), moved + bool(have)
        why_n[why] = why_n.get(why, 0) + 1
        doc = run_one(g, inputs, tickets)
        # the builder's pairs with their legs spelled out, so the record can grade whether they rode together
        doc["pair_legs"] = S.pair_legs(doc.get("legs"), doc.get("pairs"))
        # who the game's sims play without and who they play through a tag (the page says so, beside its warning)
        doc["injuries"] = SB.injury_note(raw_game(board, g), doc.get("roster"), (g["away"], g["home"]),
                                         SB.reserve_rows(reserve, logs, (g["away"], g["home"])) if reserve else None,
                                         two)
        # a name another club's man carries too, with that club: the page never reads his injury as this man's
        others = SB.others_of(doc, two, league)
        if others:
            doc["others"] = others
        doc.update({"key": key, "date": g["date"], "kickoff": g["kickoff"],
                    "built_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "picks_seen": sorted(set(map(pick_id, picks_of[fname]))),
                    "faces": {str(j): faces[r[0]] for j, r in enumerate(doc["roster"]) if r[0] in faces}})
        if int(g.get("game_number") or 1) > 1:
            # a doubleheader's later game: its own file and its own grade (simgameboard.file_name, simrecord.leg_of)
            doc["game_number"] = int(g["game_number"])
        # the one-story tickets are a shadow test (the audit's 5.7, H21), and basketball's men who sit some of the sims
        # out have their lines over the ones they get on in (simcourt.on_floor): both kept with the pre-game sim and
        # graded there, never in the page's file
        story = doc.pop("story", None)
        floor = doc.pop("on_floor", None)
        write(full_dir, fname, doc)
        rosters[fname] = SB.players_in(doc, two)
        if floor:
            doc["on_floor"] = floor
        if pregame:
            SR.save_pregame(full_dir, dict(doc, story=story) if story else doc, inputs, league)
        game_s.append(time.monotonic() - t1)
        played.append(f"{g['away']}@{g['home']} {game_s[-1]:.1f}s")
        counted += 1 if doc.get("parlays") else 0
    # IF HE SITS (2026-12-02): a game whose starting quarterback is listed questionable is played a second time as
    # the board's if-he-sits version has it (simgameboard.sits_inputs: the backup starts, the line moves by what the
    # market measured), after every game is played and in what is left of the pass's budget
    sits_now, sits_played, sits_left, sits_names = {}, 0, 0, []
    if league == "nfl":
        from engine import qbscenario as QS
        for g, fname, inputs, _t, _key, _have in slate:
            if inputs is None or g["state"] not in ("pre", ""):
                continue
            for scen in QS.for_game(board, (g["home"], g["away"])):
                got = SB.sits_inputs(g, scen, logs, proj, tds, outs_of(g), board, routes)
                if got is None:
                    continue
                s_inputs, meta = got
                sname = SB.sits_file_name(g, meta["team"])
                skey = (key_of(s_inputs) + ("-fit:" + SF.key(learned) if learned else "") + SITS_KEY
                        + KINDS_KEY.get(league, ""))
                old = _load(full_dir / sname)
                if old and old.get("key") == skey and not args.force:
                    if old.get("sits") != meta:
                        # the same game, its starter's newest word said (nothing played again)
                        write(full_dir, sname, dict(old, sits=meta))
                    sits_now.setdefault(fname, []).append(dict(meta, file=sname))
                    continue
                if spent(t_play, budget, len(played) + sits_played):
                    sits_left += 1
                    continue
                t1 = time.monotonic()
                doc = S.run(s_inputs, trials=trials, date=g["date"], props=SB.game_props(board, g), fit=learned)
                doc.update({"key": skey, "date": g["date"], "kickoff": g["kickoff"], "sits": meta,
                            "built_at": dt.datetime.now().isoformat(timespec="seconds"),
                            "faces": {str(i): faces[r[0]] for i, r in enumerate(doc["roster"]) if r[0] in faces}})
                write(full_dir, sname, doc)
                sits_now.setdefault(fname, []).append(dict(meta, file=sname))
                sits_played += 1
                sits_names.append(f"{g['away']}@{g['home']} if {meta['starter']} sits {time.monotonic() - t1:.1f}s")
    write(full_dir, index_name(league), index_doc(full_dir, league, skipped, sits_now))
    rec = record_pass(full_dir, league)
    secs = time.monotonic() - t0
    sits_said = (f"; if he sits: {len(sits_names)} played ({', '.join(sits_names)}), {sits_left} left"
                 if sits_names or sits_left else "")
    print(f"  Sim Game ({name}): {len(played)} game(s) played ({', '.join(played) or 'none'}), {same} kept, "
          f"{held} held (inputs only drifted), {under_way} under way or over, {left} left for the next pass, "
          f"{missing} without a profile, "
          f"{removed} old file(s) removed, {rec.get('graded', 0)} graded ({rec.get('record', 0)} in the record)"
          f"{sits_said} — {secs:.1f}s")
    if out_games or out_kept:
        # the names in the build's own log; the heartbeat (STATE_KEYS) carries the counts only
        kept_said = f"; still in the inputs: {', '.join(sorted(set(out_kept)))}" if out_kept else ""
        print(f"  Sim Game ({name}): queued again for a man ruled out: {'; '.join(out_games) or 'none'}{kept_said}")
    if state:
        # every player each current file plays, for the lane's check against the injury report between passes
        note_players(Path(state).with_name(SB.players_path(league).name), rosters)
    note_pass(state, result="played", played=len(played), kept=same, under_way=under_way, left=left, missing=missing,
              removed=removed, seconds=round(secs, 1), files=len(SB.kept_files(full_dir, league)), parlays=counted,
              graded=rec.get("graded", 0), record=rec.get("record", 0), read_s=round(read_s, 1),
              game_s=round(sum(game_s) / len(game_s), 1) if game_s else None, next=nxt or None, new=new,
              moved=moved, cpu_s=round(time.process_time() - args.cpu0, 1), learned=rec.get("learned"),
              score=rec.get("score"), **_off(rec), held=held, why=why_n, read_parts=read_parts, budget=budget,
              outs=len(out_games), out_left=out_left, out_kept_n=len(set(out_kept)),
              **({"sits": sits_played, "sits_left": sits_left, "sits_files": sum(map(len, sits_now.values()))}
                 if league == "nfl" else {}),
              **({"zones": CF.gate_word(league)} if league in ("nba", "cbb") else {}),
              **({"zones": RF.gate_word()} if league == "nhl" else {}),
              **({"closes": closes_now(league)} if hoops else {}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
