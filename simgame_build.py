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


def spent(t_play: float, budget: float, played: int, now: float | None = None) -> bool:
    """Whether a pass may start no more games: never before it has played one, then once ``budget`` seconds have
    passed since its slate was read (``t_play``, time.monotonic's). A budget below zero starts none (a pass asked to
    play nothing, as the suite's out-of-time pass is; the launcher's is SIM_PASS_BUDGET_S)."""
    if budget < 0:
        return True
    return played > 0 and (time.monotonic() if now is None else now) - t_play > budget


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
    from engine import simgameboard as SB
    games = []
    for p in SB.kept_files(full_dir, league):
        doc = _load(p)
        if not isinstance(doc, dict) or not doc.get("home") or not doc.get("away"):
            continue
        games.append({k: doc.get(k) for k in ("away", "home", "date", "kickoff", "median", "points", "p_home_win",
                                              "p_home_cover", "p_over", "p_ot", "spread", "total", "trials",
                                              "built_at")}
                     | {"file": p.name, "parlays": len(doc.get("parlays") or [])}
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


def engine_version(league: str):
    """The VERSION of the engine a league's games are played by: a league's learned ranges are read only off the
    games its current engine played (engine/simfit.fit_league)."""
    if league == "nhl":
        from engine import simrink as M
    elif league in ("nba", "cbb", "wnba"):
        from engine import simcourt as M
    elif league == "mlb":
        from engine import simdiamond as M
    else:
        from engine import simgame as M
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
        doc = SR.record_doc(full_dir, league)
        if SF.family(league):
            fit = SF.fit_league(SR.rows(full_dir, league), league, engine_version(league))
            SF.save(league, fit)
            doc["learned"] = SF.public(fit)
            counts["learned"] = SF.note(fit)
        write(full_dir, SR.record_name(league), doc)
        counts["record"] = doc["summary"].get("games", 0)
        counts["score"] = SR.scores(doc["summary"])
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
    if league == "ufc":
        return fight_main(args, t0, full_dir, state)
    board = board_doc(ROOT / (args.board or BOARDS[league]))
    if not board:
        print(f"  Sim Game: no {name} board with games — nothing to play")
        note_pass(state, result="no board")
        return 0
    hockey = league == "nhl"
    hoops = league in ("nba", "cbb", "wnba")
    diamond = league == "mlb"
    if hockey:
        from engine import simrink as R, simrinkboard as RB
        games = RB.board_games(board)
    elif hoops:
        from engine import simcourt as C, simcourtboard as CB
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
                  learned=rec.get("learned"), score=rec.get("score"))
        return 0
    engine = R if hockey else C if hoops else Dm if diamond else S
    # WHAT THE RECORD TAUGHT THE SIMS (engine/simfit, 2026-12-02): each learned stat's stretch, from the league's last
    # record pass, only while the engine that played the graded games is the one playing these; a game is keyed on it
    from engine import simfit as SF
    learned_fit = SF.load(league)
    learned = SF.widths(learned_fit) if learned_fit.get("version") == engine.VERSION else {}
    trials = args.trials or engine.TRIALS
    injuries = _load(ROOT / "web" / "data" / "injuries.json") or {}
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
        elif hoops:
            # every player's rates, his zones and spots and when in a game his shots come (his share of the floor
            # through it), read once for the slate (player_game_logs; nba_shots, college's cbb_shots; the WNBA's logs
            # alone)
            rates = CB.player_rates(conn, teams, seasons, league=league)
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
    faces = SB.faces(board)
    if hockey:
        proj = RB.projections(board)
        xgf = RB.xg_fn(xg_model)

        def make_inputs(g):
            return RB.game_inputs(g, board, rates, proj, RB.out_players(g, injuries))

        def key_of(inputs):
            return RB.inputs_key(inputs, R.VERSION, trials)

        def run_one(g, inputs, tickets):
            return R.run(inputs, trials=trials, date=g["date"], props=RB.game_props(board, g), parlays=tickets,
                         xg_fn=xgf, fit=learned, legs=SB.game_legs(board, g, scorers=False))
    elif hoops:
        proj = CB.projections(board)

        def make_inputs(g):
            return CB.game_inputs(g, board, rates, proj, CB.out_players(g, injuries, league), league)

        def key_of(inputs):
            return CB.inputs_key(inputs, C.VERSION, trials)

        def run_one(g, inputs, tickets):
            return C.run(inputs, trials=trials, date=g["date"], props=CB.game_props(board, g), parlays=tickets,
                         fit=learned, legs=SB.game_legs(board, g, scorers=False))

        def short_sides(g):
            # the side (or sides) with fewer than eight players on file: the game cannot be played without them
            out_ = CB.out_players(g, injuries, league)
            return [c for c in (g["away"], g["home"])
                    if len(CB.team_inputs(c, g, rates, proj, out_, league)["players"]) < 8]
    elif diamond:
        def make_inputs(g):
            return DMB.game_inputs(g, data)

        def key_of(inputs):
            return DMB.inputs_key(inputs, Dm.VERSION, trials)

        def run_one(g, inputs, tickets):
            return Dm.run(inputs, trials=trials, date=g["date"], props=DMB.game_props(board, g), parlays=tickets,
                          fit=learned, legs=SB.game_legs(board, g, scorers=False))

        def short_sides(g):
            # the side (or sides) with no nine on file or no probable starter
            return DMB.short_sides(g, data)
    else:
        out = SB.out_players(injuries, league)
        proj, tds = SB.projections(board), SB.td_chances(board)

        def make_inputs(g):
            return SB.game_inputs(g, logs, proj, tds, out, board, routes, league)

        def key_of(inputs):
            return SB.inputs_key(inputs, S.VERSION, trials)

        def run_one(g, inputs, tickets):
            return S.run(inputs, trials=trials, date=g["date"], props=SB.game_props(board, g), parlays=tickets,
                         fit=learned, legs=SB.game_legs(board, g))
    kept = {p.name: p for p in SB.kept_files(full_dir, league)}
    # every game's inputs and key first: the pass's budget reads how many need playing (a missing or stale file)
    slate = []
    for g in games:
        fname = SB.file_name(g, league)
        inputs = make_inputs(g)
        if inputs is None:
            slate.append((g, fname, None, None, None, None))
            continue
        tickets = SB.game_parlays(board, g)
        # a game whose parlays have posted is played again once, to count them (simgameboard.game_parlays)
        key = key_of(inputs) + ("-" + SB.parlays_key(tickets) if tickets else "") + (
            "-fit:" + SF.key(learned) if learned else "") + LEGS_KEY
        have = _load(kept[fname]) if fname in kept else None
        slate.append((g, fname, inputs, tickets, key, have))
    to_play = sum(1 for g, _f, inputs, _t, key, have in slate if inputs is not None and g["state"] in ("pre", "")
                  and (not have or have.get("key") != key))
    each, first = LEAGUE_BUDGET.get(league, (BUDGET, FIRST_BUDGET))
    budget = args.budget if args.budget is not None else (first if to_play > len(games) / 2 else each)
    played, same, left, under_way, missing, counted, new, moved, nxt = [], 0, 0, 0, 0, 0, 0, 0, ""
    t_play = time.monotonic()
    read_s, game_s, skipped = t_play - t0, [], []
    for g, fname, inputs, tickets, key, have in slate:
        if inputs is None:
            missing += 1
            skipped.append({"file": fname, "away": g["away"], "home": g["home"], "date": g["date"],
                             "short": short_sides(g) if hoops or diamond else []})
            continue
        if g["state"] not in ("pre", "") and have:
            under_way += 1
            continue
        pregame = g["state"] in ("pre", "")
        if have and have.get("key") == key and not args.force:
            same += 1
            # a game played before the record was kept goes into it as it stands (the same inputs played it)
            rp = SR.path_for(full_dir, str(have.get("date") or ""), have.get("away"), have.get("home"), league,
                             SR.leg_of(have))
            if pregame and rp is not None and not rp.exists():
                SR.save_pregame(full_dir, have, inputs, league)
            continue
        if spent(t_play, budget, len(played)):
            left += 1
            # the soonest game left for later: the sim lane plays this league next when it is the day's soonest
            when = SB.start_utc(g)
            nxt = min(nxt, when) if nxt and when else (nxt or when)
            continue
        t1 = time.monotonic()
        new, moved = new + (not have), moved + bool(have)
        doc = run_one(g, inputs, tickets)
        # the builder's pairs with their legs spelled out, so the record can grade whether they rode together
        doc["pair_legs"] = S.pair_legs(doc.get("legs"), doc.get("pairs"))
        doc.update({"key": key, "date": g["date"], "kickoff": g["kickoff"],
                    "built_at": dt.datetime.now().isoformat(timespec="seconds"),
                    "faces": {str(i): faces[r[0]] for i, r in enumerate(doc["roster"]) if r[0] in faces}})
        if int(g.get("game_number") or 1) > 1:
            # a doubleheader's later game: its own file and its own grade (simgameboard.file_name, simrecord.leg_of)
            doc["game_number"] = int(g["game_number"])
        write(full_dir, fname, doc)
        if pregame:
            SR.save_pregame(full_dir, doc, inputs, league)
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
                got = SB.sits_inputs(g, scen, logs, proj, tds, out, board, routes)
                if got is None:
                    continue
                s_inputs, meta = got
                sname = SB.sits_file_name(g, meta["team"])
                skey = key_of(s_inputs) + ("-fit:" + SF.key(learned) if learned else "") + SITS_KEY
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
          f"{under_way} under way or over, {left} left for the next pass, {missing} without a profile, "
          f"{removed} old file(s) removed, {rec.get('graded', 0)} graded ({rec.get('record', 0)} in the record)"
          f"{sits_said} — {secs:.1f}s")
    note_pass(state, result="played", played=len(played), kept=same, under_way=under_way, left=left, missing=missing,
              removed=removed, seconds=round(secs, 1), files=len(SB.kept_files(full_dir, league)), parlays=counted,
              graded=rec.get("graded", 0), record=rec.get("record", 0), read_s=round(read_s, 1),
              game_s=round(sum(game_s) / len(game_s), 1) if game_s else None, next=nxt or None, new=new,
              moved=moved, cpu_s=round(time.process_time() - args.cpu0, 1), learned=rec.get("learned"),
              score=rec.get("score"),
              **({"sits": sits_played, "sits_left": sits_left, "sits_files": sum(map(len, sits_now.values()))}
                 if league == "nfl" else {}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
