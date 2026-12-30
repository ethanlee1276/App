"""Daily self-maintenance — the learning loop feeds itself.

The journal/backtest data pipeline needs three chores done every day:

  1. ingest yesterday's completed games (scores + player logs + starters —
     free, from MLB's own API);
  2. settle any open journal picks against those results;
  3. harvest yesterday's closing odds (metered — only when the credit budget
     comfortably allows).

Doing them by hand every day is exactly the kind of manual dependency a
learning engine shouldn't have, so ``launch.py`` calls :func:`run_if_due` in
its background cycle: the first cycle of each calendar day runs the chores
(catching up from each sport's own last stored final — however long the
machine was closed — capped at ``MAX_CATCH_UP_DAYS``), every other cycle
is a no-op. Ingestion is idempotent, so overlap with manual runs is
harmless.

Those chores reach *yesterday*, which is right for ingest and closing odds
but wrong for the journal: it meant tonight's picks stayed "open" until
the next morning even though the games had ended hours earlier, and the
only fix was running ``--settle`` by hand. :func:`settle_open` closes that
gap. It runs on the ordinary refresh cycle, throttled, and grades games as
they finish — so the Record page keeps up with the night on its own.
"""

from __future__ import annotations

import contextlib
import datetime as _dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "data" / "cache" / "maintenance.json"

# How far back a catch-up reaches when the DATABASE cannot say where it
# left off (fresh install, no finals stored). When it can, the window is
# derived, not fixed — see _catch_up_start.
CATCH_UP_DAYS = 7
# The derived window's ceiling. Ethan's laptop was closed for eight days in
# August 2026 and the fixed one-week window silently dropped the first of
# them — the exact failure a "catch-up" exists to prevent. Deriving the
# start from the DB heals any gap; the cap keeps a machine that was off for
# a whole off-season from grinding through months of slates on first boot.
MAX_CATCH_UP_DAYS = 45
#: How long one night's NHL results catch-up may run before it stops and
#: leaves the rest to the next run (see run_if_due).
NHL_CATCHUP_BUDGET_S = 20 * 60
# Never auto-harvest below this measured remaining quota — live odds for
# today's picks always come first. Was 3000; Ethan, 2026-09-07, setting the
# credit budget the data plan asked them for: "set the harvest floor to 1000
# and day budget 400". A thinner floor buys more weeks of prop closes on a
# lean month; the day cap below is what keeps one night from spending it.
HARVEST_MIN_REMAINING = 1000
# Hard per-day cap on what an auto-harvest may spend — ACROSS every day it
# reaches back to, not per harvest run (see _maybe_harvest).
HARVEST_DAY_BUDGET = 400
# How far back the nightly walks for days that bet and never got a close.
# Thirty days covers a month of outages, declined harvests and thin-quota
# nights; a bet older than that has long since settled on a schedule close.
HARVEST_BACKFILL_DAYS = 30


class _State(dict):
    """The chores' state as one process loaded it, with what it loaded
    (``_base``), so a save writes only what this process changed
    (`_save_state`)."""


def _read_state(path: Path) -> dict:
    # Coerce: a caller passing a plain string used to fall into the bare
    # `except` below (str has no .read_text), get {} back, and so lose the
    # throttle SILENTLY — settle_open would run its full pass on every
    # cycle instead of every fifteen minutes. A path is a path.
    try:
        got = json.loads(Path(path).read_text())
    except Exception:
        return {}
    return got if isinstance(got, dict) else {}


def _load_state(path: Path) -> dict:
    import copy
    got = _read_state(path)
    st = _State(got)
    st._base = copy.deepcopy(got)
    return st


@contextlib.contextmanager
def _state_lock(path: Path):
    """A short exclusive lock around one read-merge-write of the state file
    (never the chores lock, which a daily pass holds for its whole run).
    Where there is no fcntl, unlocked, as before."""
    fh = None
    try:
        import fcntl
        fh = open(str(path) + ".wlock", "a+")
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
    except Exception:                                         # noqa: BLE001
        if fh is not None:
            fh.close()
        fh = None
    try:
        yield
    finally:
        if fh is not None:
            try:
                import fcntl
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except Exception:                                 # noqa: BLE001
                pass
            fh.close()


def _save_state(path: Path, state: dict) -> None:
    """Written beside, then swapped in. A plain write_text on a full disk
    truncated this file to nothing on 2026-10-01, and with it the record
    that the backup and the paid harvest had already run today.

    ONLY WHAT THIS PROCESS CHANGED (2026-11-07). Two chores lanes keep this
    file, the daily pass and the settle pass, each holding the copy it
    loaded for minutes, and each wrote its whole copy back: the settle pass
    put back the daily pass's marks as they were before it began (the deep
    refit started, the day's chores done), and the daily pass the settle
    pass's (the Lab started, the board learning's clock). On 7 November the
    refit began four runs in one day. A copy from `_load_state` now writes
    the keys it changed or removed into the file as it is now, under a
    short lock, and takes back what the other lane wrote meanwhile. A plain
    dict still replaces the file."""
    import copy
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    base = getattr(state, "_base", None)
    with _state_lock(path):
        if base is None:
            out, changed = dict(state), set(state)
        else:
            out = _read_state(path)
            changed = {k for k, v in state.items() if k not in base or base[k] != v}
            for k in changed:
                out[k] = state[k]
            for k in base:
                if k not in state:
                    out.pop(k, None)
        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            tmp.write_text(json.dumps(out))
            os.replace(tmp, path)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise
    if base is not None:
        for k in [k for k in state if k not in out]:
            state.pop(k)                    # the other lane removed it
        for k, v in out.items():
            if k not in changed:
                state[k] = v                # the other lane wrote it
        state._base = copy.deepcopy(out)


#: Below this many graded college player-games, the CFB touchdown board
#: has nobody to price and the backfill runs. One FBS season is ~16,000
#: player-games; anything under a few thousand is an empty table or a
#: half-finished pull, not a season.
CFB_MIN_PLAYER_ROWS = 5_000

#: Below this many college games carrying a closing spread, the market
#: haircut cannot be measured and the backfill runs. Four ingested
#: seasons are 3,132; `engine.gamecal.MIN_N` needs 400 graded
#: observations before it will adopt anything at all.
CFB_MIN_CLOSES = 1_000

#: How stale a cached copy of the season being PLAYED may be before the
#: nightly re-reads it. The mirror publishes a finished week within a day
#: or so; the default seven-day TTL is for seasons that are over.
CFB_RESULTS_TTL = 6 * 3600

BACKUP_DIR = ROOT / "data" / "backups"
BACKUP_EVERY_DAYS = 7
BACKUP_KEEP = 6
# What a backup protects: the databases (history + ledger — months of
# ingested truth and the bet journal) and the append-only files that can
# NEVER be rebuilt if lost (the line-move snapshots; the UFC dossiers you
# typed by hand). Secrets are deliberately excluded.
#
# accounts.db was added 2026-08-15 and is the most irreplaceable of the
# lot, because it is the only one that holds data belonging to somebody
# other than us: every account, every user's synced bet log and fantasy
# leagues, and (since billing) the customer_id that ties a paying person
# to their subscription. Losing history.db costs a re-ingest; losing this
# costs other people their records and leaves us charging cards we can no
# longer match to accounts. It was omitted at first only because the file
# did not exist when this list was written.
#
# history.db LEFT THIS LIST 2026-11-03. It is 6.5 GB, and copying and
# deflating it outgrew the chores' one-hour ceiling for weekly jobs: on
# 15 October the zip was cut off mid-write (reap_children's killpg skips
# every `finally`), and its half-written archive and its raw scratch copy
# of history.db stayed in data/backups. The next two runs measured the
# disk with those leftovers on it and refused, so no weekly zip was made
# after 8 October. The nightly deploy/backup.sh already copies history.db
# (three kept, gzipped, and synced offsite, which this zip never was), so
# the weekly zip keeps the small irreplaceable files, two of which the
# nightly does not have (the UFC dossiers and the device profiles), and
# finishes in a minute.
BACKUP_FILES = ("data/ledger.db", "data/accounts.db",
                "data/cache/line_history.jsonl", "data/ufc_dossiers.json")
#: Directories backed up whole, newest-state, non-recursively. The
#: pre-account profiles are one JSON file per device name, so there is no
#: fixed filename to list.
BACKUP_GLOBS = ("data/profiles/*.json",)


def cfb_player_seasons(today, have: int) -> list[int]:
    """Which college seasons the nightly should ingest player logs for.

    ``have`` is the all-time count of college anytime_td rows, which is
    what gates the one-time historical backfill.

    TWO RULES, AND THE SECOND ONE WAS MISSING FOR A SEASON.

    The historical backfill runs once per box, on the four seasons before
    this one. Note what has never been in that list: the season being
    PLAYED. `(4, 3, 2, 1)` is 2022-2025 in 2026, so a box that ran it
    came away with four years of history and nothing from the year its
    board is pricing.

    The second rule is the current season, and it now runs EVERY NIGHT
    the season is on. It used to be `elif today.weekday() == 0` — Mondays
    only, and unreachable on any day until `have` fell under the floor,
    which it never does again after the first backfill.

    Ethan, 2026-09-18: "CFB still hasn't graded any edge bets or most
    likely bets ... it's been like that since week zero." Every college
    player-market bet settles against these rows. The results half of
    this nightly already refreshes the current season in season, which is
    why `games` was current to the day while the player half was a month
    behind. Same rule on both halves now.
    """
    season = today.year if today.month >= 8 else today.year - 1
    in_season = today.month >= 8 or today.month <= 1
    seasons: list[int] = []
    if have < CFB_MIN_PLAYER_ROWS:
        seasons = [today.year - n for n in (4, 3, 2, 1)]
    if in_season and season not in seasons:
        seasons.append(season)
    return seasons


#: THE PAST SEASONS READ AGAIN WITH THE SIDE WITH THE BALL (step AHV, 26 November 2026). The play file files
#: some plays under the defending school, and until `cfbstats.play_side` the parser read them as the defence's:
#: run on the mirror's own files, the table kept 6,090 of 2025's 6,370 college touchdowns and 8,651 of 2023's
#: 8,876. The season being played is read every night and is rewritten by the next one; the four before it are
#: read again here, one a night and the newest first, each once (`cfb_reread_season`), so the box never has to
#: run the backfill by hand. Against the games rows already stored, so each changed row is rewritten in place.
CFB_REREAD_STATE = ROOT / "data" / "cache" / "cfb_play_side.json"
#: The parser change the re-read is for; a new one would read every season again.
CFB_REREAD_FOR = "play_side"


def cfb_reread_season(today: _dt.date, have: int, state_path=None) -> int | None:
    """The newest of the four college seasons before this one not yet read again with `CFB_REREAD_FOR`, or None
    (all done, or a box still waiting for its first backfill, which reads them all anyway)."""
    if have < CFB_MIN_PLAYER_ROWS:
        return None
    season = today.year if today.month >= 8 else today.year - 1
    try:
        doc = json.loads(Path(state_path or CFB_REREAD_STATE).read_text())
    except (OSError, ValueError):
        doc = {}
    done = set(doc.get("read") or []) if doc.get("for") == CFB_REREAD_FOR else set()
    for past in range(season - 1, season - 5, -1):
        if past not in done:
            return past
    return None


def cfb_reread_done(season: int, rows: int, state_path=None) -> dict:
    """Mark one past season read again (`cfb_reread_season`); returns the state as kept."""
    path = Path(state_path or CFB_REREAD_STATE)
    try:
        doc = json.loads(path.read_text())
    except (OSError, ValueError):
        doc = {}
    if doc.get("for") != CFB_REREAD_FOR:
        doc = {"for": CFB_REREAD_FOR, "read": [], "rows": {}}
    if int(season) not in doc["read"]:
        doc["read"].append(int(season))
    import time as _t
    doc.setdefault("rows", {})[str(int(season))] = int(rows)
    doc["at"] = round(_t.time())
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc))
    os.replace(tmp, path)
    return doc


def _backup_due(state: dict, today: _dt.date) -> bool:
    last = state.get("last_backup")
    if last:
        try:
            return (today - _dt.date.fromisoformat(last)).days >= BACKUP_EVERY_DAYS
        except ValueError:
            pass
    return True


#: Room the backup needs beyond its own estimate. A disk this close to full
#: is one board build away from the outage of 2026-10-01.
BACKUP_MARGIN_BYTES = 1024 ** 3

#: PRE-REPAIR COPIES (launch._backup_before_repair). Every --apply that
#: rewrites the journal first copies ledger.db AND history.db, uncompressed,
#: into data/backups/pre-<what>-<stamp>/, and nothing ever deleted one: at
#: 6.5 GB a history copy, they were the bulk of the 16 GB data/backups held
#: when the disk filled on 2026-11-01. The newest REPAIR_COPIES_KEEP stay
#: whole whatever their age. Beyond them, the history copy goes after
#: REPAIR_HISTORY_DAYS (history.db is in the nightly backup, offsite; it
#: left the weekly zip on 2026-11-03, see BACKUP_FILES) and the rest after
#: REPAIR_COPY_DAYS (the nightly ledger backups cover two weeks, offsite).
REPAIR_COPIES_KEEP = 2
REPAIR_HISTORY_DAYS = 7
REPAIR_COPY_DAYS = 60


def _repair_copy_epoch(p: Path) -> float:
    """When a pre-repair copy was taken: the stamp in its name
    (pre-<what>-YYYYmmdd-HHMMSS), else the folder's own time. The name,
    because pruning the history copy out of a folder moves its mtime."""
    import re
    import time
    m = re.search(r"(\d{8}-\d{6})$", p.name)
    if m:
        try:
            return time.mktime(time.strptime(m.group(1), "%Y%m%d-%H%M%S"))
        except (ValueError, OverflowError):
            pass
    return p.stat().st_mtime


def _tree_bytes(p: Path) -> int:
    total = 0
    for f in p.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


def prune_repair_copies(backup_dir: Path | None = None, now: float | None = None,
                        keep: int = REPAIR_COPIES_KEEP) -> dict:
    """Old pre-repair copies out of data/backups (see REPAIR_COPIES_KEEP).
    {"removed": n, "freed": bytes}; never raises."""
    import shutil
    import time
    bdir = Path(backup_dir) if backup_dir else BACKUP_DIR
    now = time.time() if now is None else now
    out = {"removed": 0, "freed": 0}
    try:
        copies = sorted((p for p in bdir.glob("pre-*") if p.is_dir()), key=_repair_copy_epoch)
    except OSError:
        return out
    for p in (copies[:-keep] if keep > 0 else copies):
        try:
            age_days = (now - _repair_copy_epoch(p)) / 86400
            if age_days >= REPAIR_COPY_DAYS:
                size = _tree_bytes(p)
                shutil.rmtree(p, ignore_errors=True)
                if not p.exists():
                    out["removed"] += 1
                    out["freed"] += size
            elif age_days >= REPAIR_HISTORY_DAYS:
                for h in sorted(p.glob("history.db*")):
                    size = h.stat().st_size
                    h.unlink(missing_ok=True)
                    out["removed"] += 1
                    out["freed"] += size
        except OSError:
            continue
    return out


def zipfile_testzip(zf):
    """The archive's read-back; a seam so a test can fail it."""
    return zf.testzip()


def _backup_sources(root: Path) -> list:
    out = [root / rel for rel in BACKUP_FILES if (root / rel).exists()]
    for pattern in BACKUP_GLOBS:
        head, _, tail = pattern.rpartition("/")
        out += sorted((root / head).glob(tail))
    return out


def _free_bytes(path: Path) -> int:
    import shutil
    p = Path(path)
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free


def _maybe_backup(state: dict, today: _dt.date, log,
                  root: Path | None = None,
                  backup_dir: Path | None = None,
                  free_bytes=None) -> None:
    """Weekly zip of everything irreplaceable. Live SQLite files are copied
    through the sqlite backup API so a mid-write snapshot can't corrupt.

    WRITTEN BESIDE, CHECKED, THEN RENAMED (audit 2026-09-30, F-5 / F-8).
    Built as `.zip.tmp`, read back with `testzip()`, and only then renamed
    into place; a bad archive is deleted and raises.

    AND NEVER THE THING THAT FILLS THE DISK (2026-10-01). It needs room for
    one database copy and the archive, so it measures first and refuses,
    loudly, without that much free plus a margin. The database copy sits
    beside the backups, not in /tmp, and is deleted in a `finally` along
    with any unrenamed archive; leftovers from a killed run are cleared
    before it starts."""
    if not _backup_due(state, today):
        return
    import sqlite3
    import zipfile
    root = root or ROOT
    backup_dir = backup_dir or BACKUP_DIR
    # ITS OWN LEFTOVERS GO FIRST, THEN THE DISK IS MEASURED (2026-11-03).
    # The sweep used to come after the measurement, so a killed run's
    # archive and scratch copy counted against the room it measured: on
    # 22 and 29 October the 15th's leftovers made the check refuse, and
    # the refusal kept them there for the next week's check to refuse on.
    if backup_dir.is_dir():
        for stale in list(backup_dir.glob("*.zip.tmp")) + list(backup_dir.glob(".scratch-*")):
            stale.unlink(missing_ok=True)
    sources = _backup_sources(root)
    total = sum(src.stat().st_size for src in sources)
    biggest = max((src.stat().st_size for src in sources if src.suffix == ".db"), default=0)
    need = total + biggest + BACKUP_MARGIN_BYTES
    free = (free_bytes or _free_bytes)(backup_dir)
    if free < need:
        raise RuntimeError(
            f"backup skipped: {free / 1e9:.1f} GB free, it needs about "
            f"{need / 1e9:.1f} GB — free some space (data/backups keeps "
            f"{BACKUP_KEEP} archives)")
    backup_dir.mkdir(parents=True, exist_ok=True)
    out = backup_dir / f"backup_{today.isoformat()}.zip"
    part = out.with_suffix(".zip.tmp")
    scratch = backup_dir / f".scratch-{today.isoformat()}.db"
    wrote = 0
    try:
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED) as zf:
            for src in sources:
                arc = src.relative_to(root).as_posix()
                if src.suffix == ".db":
                    s = sqlite3.connect(str(src))
                    d = sqlite3.connect(str(scratch))
                    try:
                        s.backup(d)
                    finally:
                        d.close(); s.close()
                    zf.write(scratch, arcname=arc)
                    scratch.unlink(missing_ok=True)
                else:
                    zf.write(src, arcname=arc)
                wrote += 1
        with zipfile.ZipFile(part) as zf:
            bad = zipfile_testzip(zf)
        if bad is not None:
            raise RuntimeError(f"backup archive failed its read-back at {bad}")
        os.replace(part, out)
    finally:
        scratch.unlink(missing_ok=True)
        part.unlink(missing_ok=True)
    # Prune: keep the newest BACKUP_KEEP.
    zips = sorted(backup_dir.glob("backup_*.zip"))
    for old in zips[:-BACKUP_KEEP]:
        old.unlink(missing_ok=True)
    state["last_backup"] = today.isoformat()
    log(f"  backup: {wrote} file(s) → {out.name} "
        f"({len(list(backup_dir.glob('backup_*.zip')))} kept)")


#: The journal's game-bet vocabulary → the Odds API's own keys, from the
#: module that owns the translation. It used to be a private copy here,
#: and the copy was the bug: `resolve_market_keys` did NOT translate
#: game markets, so the nightly (which pre-translated with this map)
#: asked for "spreads" while `harvest_odds.py --markets spread` asked
#: for "spread", which the API has never had. One map now, and this name
#: is kept as an alias so the nightly's own call site still reads the way
#: it always did.
from .sources.oddshistory import GAME_MARKET_KEYS as _HARVEST_GAME_MARKETS

#: Sports the auto-harvest may spend on. CFB joined 2026-08-26, once the
#: blocker was removed rather than worked around: its team map is built
#: at run time from the ESPN feed inside cfb_build, so a harvest used to
#: store school names no settle pass could join to a bet. cfb_build now
#: writes every name it resolves to data/feedstate/cfb_teams.json
#: (engine/cfbteams) and the history parsers read it per call, so the
#: names join. `_harvest_targets` still refuses CFB while that map is
#: empty — spending credits to store unjoinable rows is the failure this
#: gate exists to prevent, and an empty map is exactly that state.
_HARVEST_SPORTS = ("mlb", "nfl", "cfb")

#: The Yes-only markets whose hold is measured rather than assumed
#: (engine/holdwatch). Each fits its OWN number: a touchdown book and a
#: home-run book do not price the same juice, and the pricing path asks
#: per (sport, market) already.
HOLD_MARKETS = (("nfl", "anytime_td"), ("mlb", "home_runs"),
                ("cfb", "anytime_td"))


def _cfb_map_ready() -> bool:
    """Has any cfb_build written school names down yet?

    The harvest is credit-spending, and a harvest keyed through an empty
    map stores rows no settle pass can join — the exact waste the old
    "CFB is deliberately absent" rule prevented. One priced board fills
    the map for the schools it saw, so this is normally true from the
    first Saturday of the season onward.
    """
    try:
        from .cfbteams import load as _load_cfb
        return bool(_load_cfb())
    except Exception:                                        # noqa: BLE001
        return False


def _harvest_targets(day: _dt.date) -> list[tuple[str, str]]:
    """(sport, markets-csv) for each sport that JOURNALED bets on ``day``.

    Driven by the journal rather than a hardcoded sport, because the
    hardcode was the bug: "mlb, total_bases,h2h" meant every NFL bet of
    the season would have settled with no closing line — no CLV, no
    process grade, none of the learning the whole ladder feeds on.
    Harvesting exactly the markets bet keeps the credit spend at the
    floor the CLI's own help text argues for.
    """
    from . import ledger as _led
    out = []
    try:
        conn = _led.connect()
    except Exception:
        return out
    try:
        for sport in _HARVEST_SPORTS:
            rows = [r[0] for r in conn.execute(
                "SELECT DISTINCT market FROM bets WHERE sport=? AND date=?",
                (sport, day.isoformat()))]
            if not rows:
                continue
            if sport == "cfb" and not _cfb_map_ready():
                continue        # no map yet — the rows would not join
            markets = sorted({_HARVEST_GAME_MARKETS.get(m, m) for m in rows})
            out.append((sport, ",".join(markets)))
    except Exception:
        return out
    finally:
        conn.close()
    return out


def _day_has_closes(hconn, sport: str, day: _dt.date) -> bool:
    """Did a harvest ever land on this sport and calendar day?

    The harvest stamps its snapshot on the day it was asked for (23:00
    UTC by default), so the calendar prefix is the join. One row is
    enough: the CLI dedupes per event and per market on its own, so the
    question here is only "has this day been visited", never "is it
    complete" — a day the harvest reached and ran out of budget on is
    revisited by the CLI's own skip logic, not by this test.
    """
    try:
        return hconn.execute(
            "SELECT 1 FROM odds_history WHERE sport=? AND taken_at LIKE ? LIMIT 1",
            (sport, f"{day.isoformat()}%")).fetchone() is not None
    except Exception:                                        # noqa: BLE001
        return True                     # unreadable: spend nothing on it


def _backfill_days(yesterday: _dt.date, hconn,
                   days: int = HARVEST_BACKFILL_DAYS) -> list:
    """``[(day, sport, markets)]`` for every earlier day that bet and
    holds no close, newest first — the order a grader wants them in."""
    out = []
    for back in range(1, days + 1):
        d = yesterday - _dt.timedelta(days=back)
        for sport, markets in _harvest_targets(d):
            if not _day_has_closes(hconn, sport, d):
                out.append((d, sport, markets))
    return out


def _run_harvest(sport: str, day: _dt.date, markets: str, budget: int, log) -> None:
    cmd = [sys.executable, "harvest_odds.py", sport,
           "--from", day.isoformat(), "--to", day.isoformat(),
           "--markets", markets, "--budget", str(int(budget)), "--yes"]
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True,
                              text=True, timeout=600)
        lines = (proc.stdout + proc.stderr).strip().splitlines()
        harvested = next(
            (l.strip() for l in lines if l.strip().startswith("Harvested")),
            lines[-1].strip() if lines else "")
        log(f"  closes ({sport} {day}): {harvested}")
    except Exception as exc:  # noqa: BLE001 — must never crash the site
        log(f"  ⚠️  closes ({sport} {day}): auto-harvest failed ({exc})")


def _maybe_harvest(day: _dt.date, log, budget_path=None, hconn=None) -> None:
    """Harvest yesterday's closing odds, then walk back through earlier
    days that bet and never got one — all of it inside one day's budget.

    THE BUDGET IS THE DAY'S, NOT THE RUN'S. The old loop handed every
    harvest run its own HARVEST_DAY_BUDGET, which was fine while there
    was one run a night and would be N × 400 the moment there were N.
    Spend is now metered from the API's own remaining count, read from
    the budget state the CLI updates on every response: each run is told
    only what is left of the day, and the walk stops when the day is
    spent or the balance reaches the floor.

    WHY WALK BACK AT ALL. A night the harvest was declined — quota under
    the floor, the API down, the box off — left that day's bets settling
    with no close, for good: nothing ever came back for them, and a bet
    with no close cannot be graded on closing-line value. Ethan,
    2026-09-07: "build the price history ... grade every card on closing
    line value first". Newest first, because the most recent ungraded
    week is the one the scoreboard is missing.
    """
    if not os.environ.get("ODDS_API_KEY"):
        return
    try:
        from .oddsbudget import load, is_measured
        kw = {"path": budget_path} if budget_path else {}
        st = load(**kw)
        if not is_measured(st) or st.remaining < HARVEST_MIN_REMAINING:
            have = st.remaining if is_measured(st) else "unknown"
            log(f"  closes: auto-harvest skipped (quota {have}, reserve "
                f"{HARVEST_MIN_REMAINING}) — picks still journal, but prop CLV "
                f"for {day} won't fill in")
            return
    except Exception:
        return
    start = st.remaining

    def left() -> int:
        """Credits still spendable today, and never past the floor."""
        try:
            cur = load(**kw).remaining
        except Exception:                                    # noqa: BLE001
            return 0
        return max(0, min(HARVEST_DAY_BUDGET - (start - cur),
                          cur - HARVEST_MIN_REMAINING))

    if hconn is None:
        try:
            from . import db as _hdb
            hconn = _hdb.connect()
        except Exception:                                    # noqa: BLE001
            hconn = None
    # A DAY ALREADY HARVESTED IS NOT BOUGHT TWICE (audit F-8): the chores
    # re-ran every cycle after a failed ingest, and each run re-asked for
    # yesterday on a fresh day budget.
    queue = [(day, s, m) for s, m in _harvest_targets(day)
             if hconn is None or not _day_has_closes(hconn, s, day)]
    if hconn is not None:
        queue += _backfill_days(day, hconn)
    for d, sport, markets in queue:
        budget = left()
        if budget <= 0:
            log(f"  closes: day budget spent ({HARVEST_DAY_BUDGET}) or at the "
                f"floor — {sport} {d} waits for tomorrow's walk")
            break
        _run_harvest(sport, d, markets, budget, log)


# --- Intraday settle --------------------------------------------------------
# The daily chores above only reach *yesterday*, and only fire on the first
# cycle of a new calendar day. That left every night's picks sitting open
# until the following morning: games end at 11pm, the journal still says
# "open", and the Record page is a day behind until someone runs --settle
# by hand. This pass closes that gap — it runs on the ordinary refresh
# cycle and grades games as they finish.
#
# MLB's results API is free and keyless, so the only cost is politeness;
# the throttle exists for that reason, not for a budget.
# Ethan, 2026-08-18: "it should be automatic like every 5 mins scan if
# props have been won or lost". Five minutes it is — the pass is a no-op
# query when nothing recent is open, and the results it pulls are the free
# league feeds, so the shorter clock costs nothing.
SETTLE_EVERY_S = 300             # 5 minutes between intraday passes
# The exchange is asked about open tickets every quarter hour — one batched
# request a pass. It was hourly, and only about events from before today,
# so a ticket on tonight's game waited for tomorrow (2026-10-13, Ethan: "It
# should not take a day for all bets to settle").
DESK_EVERY_S = 900
# How far back an intraday pass will reach for still-open picks. The daily
# chores handle anything older (and reach CATCH_UP_DAYS), so this only has
# to cover "tonight, and last night if the launcher was closed".
SETTLE_LOOKBACK_DAYS = 3
#: NOTHING NEW, NOTHING TO GRADE (9 December 2026; docs/SPEED_2026-12.md, "Build and settle wall time"). Of 220
#: passes the public heartbeat kept from 21 November to 9 December, 203 graded nothing, and spent a median 26 s
#: grading all the same (42 to 75 s a pass on 8 December, with 655 to 1,365 picks open) on the box's one CPU, five
#: minutes apart. A grade reads the open bets and the history (ledger.grade_inputs), so a pass whose history and date
#: match the last full grade's, with no journal row moved by its own prep, grades nothing the last one did not.
#: A pick journaled since is for a game still to come, or waits at most GRADE_FULL_EVERY_S, the longest any pass
#: goes without a full grade; a hand-run --settle always grades.
GRADE_FULL_EVERY_S = 1800


def grade_due(state: dict, inputs, now: float, force: bool = False, moved: int = 0) -> str | None:
    """Why this pass grades the journal, or None when it need not: ``"forced"`` (by hand), ``"inputs unread"`` (the
    history could not be read: grade, never guess), ``"first"`` (no full grade on record), ``"journal moved"`` (the
    pass's own prep placed or re-filed a row), ``"new date"``, ``"new results"`` (a stat row, a box value or a final
    since the last full grade), ``"half hour"`` (the last full grade is GRADE_FULL_EVERY_S old)."""
    if force:
        return "forced"
    if not inputs:
        return "inputs unread"
    last, at = state.get("grade_inputs"), state.get("grade_full_ts")
    if not isinstance(last, list) or not isinstance(at, (int, float)):
        return "first"
    if moved:
        return "journal moved"
    if last[:1] != list(inputs[:1]):
        return "new date"
    if list(last) != list(inputs):
        return "new results"
    if now - at >= GRADE_FULL_EVERY_S:
        return "half hour"
    return None


#: THE LEARNING STEPS, AT MOST HOURLY (2026-11-07). On every pass that graded
#: anything, the settle pass refitted its learners in line: the loss
#: patterns, the journal fitters, the selection haircut and its bands, the
#: correlation priors, the game-line calibration and the hypotheses. On a
#: game day that is nearly every pass, every SETTLE_EVERY_S, and the
#: heartbeat that Saturday afternoon had one pass at 571 seconds (97 in
#: September), so the settle child ran back to back beside the board builds
#: and the weekly refit on the box's one CPU. Grades still land, and the
#: record still exports, on the pass that makes them; the learners run at
#: most this often, and never miss a grade: a pass that grades leaves
#: ``learn_owed`` in the state, and the first pass past the hour learns from
#: it, even one with nothing left open (`settle_open`).
LEARN_EVERY_S = 3600
#: How far back the settle pass's regrade looks (days, by `ledger.day_expr`).
#: The daily chores audit the whole journal (`_run_chores`); the five-minute
#: pass audited it too, every bet ever graded, 240 seconds a pass on the box
#: (7 November), to catch a stat line corrected after the grade, which lands
#: within a day or two of the game.
RESETTLE_RECENT_DAYS = 7
#: The record export (web/data/record.json), at most this often from the
#: settle pass. It builds some thirty blocks over the whole journal, 152
#: seconds on the box on 7 November, and on a game day nearly every pass
#: graded something and wrote it again. A pass that grades leaves it owed
#: (``record_owed``); the first pass past this writes it. The daily chores
#: write it every night regardless.
EXPORT_EVERY_S = 600


def _export_due(state, now: float) -> bool:
    """The record is owed and EXPORT_EVERY_S has passed since the last
    write. The caller writes it, then marks it written (`_exported`)."""
    last = state.get("last_export_ts")
    return bool(state.get("record_owed")) and not (
        isinstance(last, (int, float)) and now - last < EXPORT_EVERY_S)


def _exported(state, now: float) -> None:
    state["record_owed"] = False
    state["last_export_ts"] = now
#: What the last settle pass spent, by phase (seconds), with what it graded
#: and whether it learned. The chores child publishes it beside its own
#: timing (launch._lane_steps_run), so the heartbeat says WHERE a long pass
#: went: ``chores.settle.phases``.
LAST_SETTLE_PHASES: dict = {}


def _learn_due(state, now: float) -> bool:
    """A grade is waiting to be learned from and the last learning was at
    least LEARN_EVERY_S ago."""
    last = state.get("last_learn_ts")
    return bool(state.get("learn_owed")) and not (
        isinstance(last, (int, float)) and now - last < LEARN_EVERY_S)


def _open_bet_days(lconn, today: _dt.date, lookback: int) -> list[str]:
    """Distinct CALENDAR days that still have open picks, oldest first.
    Anything older than the lookback is the daily job's problem.

    THE COLUMN IS NOT THE CALENDAR, AND FOR FOOTBALL IT NEVER WAS.
    ``bets.date`` is the SLATE LABEL — an ISO day for the daily sports, and
    for the NFL a WEEK, "2026-W01". Windowing on it compares that label
    against "2026-09-08" as text, and 'W' sorts after every digit, so no
    week label is ever inside any window this function can build. Every NFL
    pick was invisible here.

    That cost far more than one skipped ingest. `settle_open` returns
    EARLY when this list comes back empty, so on a night whose only open
    picks were football, the intraday settle did not run at all — no
    ingest, no grade, no parlay pass. And `_has_open(lconn, "nfl", days)`
    can never be true against a list this cannot contain, which is why no
    football results pull could be wired to that gate.

    `ledger.day_expr` is the one expression for "the day this bet belongs
    to", and its own docstring says why there must only be one: several
    readers window the journal and they have to agree. It reads
    ``game_day`` — the real kickoff date, taken from nflverse's
    ``gameday`` when the pick was journalled — and falls back to ``date``
    for the daily sports, where the label already IS the day.

    Rows journalled BEFORE ``game_day`` existed carry no kickoff date, so
    they still fall back to a week label and still sit outside the window.
    That is not made wrong by this change and inventing a day for them
    would be worse; ``--backfill-days`` is what moves them.
    """
    from . import ledger
    day = ledger.day_expr()
    floor = (today - _dt.timedelta(days=lookback - 1)).isoformat()
    rows = lconn.execute(
        f"SELECT DISTINCT {day} AS d FROM bets WHERE status='open' "
        f"AND {day} >= ? AND {day} <= ? ORDER BY d",
        (floor, today.isoformat())).fetchall()
    return [r[0] for r in rows if r[0]]


# --- cache hygiene ----------------------------------------------------------
# Per-game / per-date fetch caches. Each is a cheap re-fetch keyed to one
# game, player or day, and once that day is weeks past nothing ever reads it
# again — but the files accumulate forever (a full season of boxscores,
# linescores and game logs runs to thousands).
#
# This is an ALLOWLIST on purpose. The same directory holds state that is
# NOT refetchable — line_history.jsonl (the line-movement record behind
# CLV), depth_snapshots.json (the camp watch's daily depth charts),
# odds_budget.json (credit accounting) — plus expensive downloads
# (pbp_*.csv is ~100MB). A denylist would quietly destroy the next such
# file someone adds; an allowlist can only ever delete what it names.
#: PER-KEY CACHES — one file per game, per date, per market, per mint.
#: These are the ones that grow without a ceiling, and every one of them
#: is free to fetch again.
#:
#: THE LIST WENT STALE, WHICH IS WHY tests/test_cacheclass.py EXISTS.
#: `mlb_pbp_` was missed when it shipped: play-by-play payloads are about
#: 640 KB and a night's starters are ~150 of them, so the cache grew
#: roughly 96 MB a night and `prune_cache` never touched a byte of it.
#: Every other MLB prefix was here; that one was typed nowhere. So were
#: `wnba_box_` (while `nba_box_` was present), every Polymarket prefix,
#: and Rocket Radar's per-mint holder files. A list somebody has to
#: remember to extend is the same failure as a cache version somebody has
#: to remember to bump — so the test now requires every cache filename in
#: the source to appear in THIS tuple or in KEEP_CACHE_PREFIXES, with a
#: reason. Adding a new fetch and no classification fails the suite.
PRUNABLE_CACHE_PREFIXES = (
    "mlb_box_", "mlb_line_", "mlb_live_", "mlb_schedule_", "mlb_teamsched_",
    "mlb_results_", "mlb_tx_", "mlb_log_", "mlb_person_", "mlb_splits_",
    "mlb_season_",
    "mlb_pbp_", "mlb_roster_", "mlb_pensched_", "mlb_watchsched_",
    "standings_mlb_", "standings_nhl_",
    "nba_box_", "wnba_box_", "wnba_schedule_",
    # A game's play-by-play for the shot chart (engine/nba/shots), read and
    # let go; this catches one a failed read left behind.
    "nba_pbp_",
    # Hockey (2026-10-03): a final's box score is stored in history the day
    # it lands; a player's name and photo land in player_assets. All three
    # re-fetch on a miss.
    "nhl_box_", "nhl_player_", "nhl_score_", "nhl_roster_", "nhl_pbp_", "nhl_toi_", "espn_nhl_starters_", "nhl_club_", "nhl_shifts_",
    # The live loop's hockey box (livescore_build.nhl_box_pass, 2026-10-13):
    # mid-game snapshots on a thirty-second clock, under their own names so
    # settlement's `nhl_box_` never reads one. Worthless once the game ends.
    # The live rink's play-by-play (nhl_rink_pass, 2026-10-15) is the same
    # kind, under its own name so the shot ingest's `nhl_pbp_` never does.
    "nhl_live_score_", "nhl_live_box_", "nhl_live_pbp_",
    # BALLDONTLIE's day of games for the live scoreboards while ESPN is quiet
    # (livescore_build.bdl_second, 2026-12-03): one file a league, rewritten
    # every thirty seconds, asked again on a miss.
    "bdl_",
    "espn_mma_", "espn_nfl_", "espn_injuries_", "espn_cfb_", "meteo_",
    # Each league's newsroom for the game reports' watch (engine/sources/
    # espnnews, 2026-11-17): one file a league, overwritten every five
    # minutes, keyless refetch. The same class as espn_injuries_.
    "espn_news_",
    # THE TWO BASKETBALL SCOREBOARDS livescore_build ADDED. One file per
    # league, overwritten every poll, so these do not grow in COUNT the
    # way `mlb_pbp_{pk}` does — but `test_cacheclass._classified` passed
    # them on a prefix match against `espn_nfl_` while `prune_cache`
    # matches whole prefixes and would never have touched them. A rule
    # that says a file is classified and a pruner that skips it is the
    # gap the classification test exists to close.
    "espn_nba_", "espn_wnba_",
    # Men's college basketball (2026-11-13): the same two kinds, under its
    # own league name (`espnhoops`, `livescores`).
    "espn_cbb_",
    "mma_scoreboard_", "mma_live_", "mma_ev_", "mma_comp_", "mma_cptr_",
    "pm_evt_", "pm_mkt_", "pm_wtrades_", "pm_pnl_", "pm_leaderboard_",
    "nws_pt_", "nws_fc_", "sol_holders_", "sleeper_trend_",
    # A synced ESPN fantasy league (engine/sources/espnfantasy): one file a
    # league anybody named, minutes old when read, keyless refetch.
    "espn_ffl_",
    # The boards' National Weather Service forecast (engine/sources/nws,
    # 2026-11-06): a stadium's grid (a week) and its hourly forecast
    # (hours), keyless refetch; and wxsource.py's side-by-side Open-Meteo
    # read, an hour. The same class as meteo_ and the desk's nws_*.
    "nws_grid_", "nws_hourly_", "wxcompare_om_",
    # MET Norway's forecast for a venue abroad (engine/sources/metno,
    # 2026-11-14): hours, keyless refetch, the same class.
    "metno_",
    # College kickoff forecasts (engine/cfb/wx.py): hours-long TTL,
    # keyless refetch, tiny — the same class as meteo_ and nws_*.
    "cfb_wx_",
    # Bet-slip links (engine/betlinks): banked on each odds pull, read
    # back for three days, and re-banked by the next pull. betlinks
    # prunes its own after three days; this is the backstop.
    # Since 14 December 2026 they live in their own folder,
    # data/cache/betlinks/, which this top-level prune does not walk
    # (betlinks.prune lists that folder after every pull); the prefix
    # stays for any left at the top level.
    "betlinks_",
    # The public betting splits (engine/splits): ten minutes old at most
    # when read, refetched by the next build; the history is kept below.
    "sharpsplits_",
    # Football Zebras' weekly assignments post (engine/nflrefs): six hours,
    # one small file a week.
    "fz_assignments_",
    # The crypto page's feeds (engine/sources/coins, cryptonews; 2026-12-15): CoinGecko's market list, totals,
    # trending list and daily closes, CoinPaprika's list, Coinbase's products and daily and hourly candles, the Fear &
    # Greed Index, the crypto press's headlines. Minutes to hours old when read, keyless refetch, and crypto_build
    # keeps its own store of every candle it has read (data/crypto/daily, and data/crypto/hourly from 2026-12-16), so
    # nothing here is the only copy of anything.
    "cg_markets_", "cg_global", "cg_trending", "cg_daily_", "cp_tickers", "cb_products", "cb_daily_", "cb_hourly_",
    "fng", "news_crypto_",
    # …and its networks and sectors (CoinGecko's categories, a day old at most) and the search index's pages.
    "cg_categories", "cg_cat_", "cg_index_",
    # …and members' lookups of any coin (engine/cryptolookup): a search kept an hour, a coin half an hour.
    "cg_search_", "cg_coin_",
    # …and the on-chain page's feeds (engine/sources/onchain): DefiLlama's and mempool.space's answers, an hour old.
    "llama_", "mempool_", "hl_",
)

#: DELIBERATELY KEPT, each for a reason that costs something to ignore.
#: The value is why, and the test prints it when a classification is
#: missing — so the next person deciding is deciding, not guessing.
KEEP_CACHE_PREFIXES = {
    "odds_": "paid API credits — refetching spends real quota",
    "savant_": "per pitcher-season, bounded by roster size, and slow to rebuild",
    "pbp_": "nflverse per-SEASON bulk (~100 MB each); bounded, not per-game",
    "pbp_participation_": "nflverse per-season bulk, same",
    "player_stats_": "nflverse per-season bulk, same",
    "stats_team_week_": "nflverse per-season team totals (volumecheck.py), small and bounded",
    "snap_counts_": "nflverse per-season bulk, same",
    "depth_charts_": ("nflverse per-season bulk, same — and beside it the build's slimmed "
                      "copy of it (.slim21.json, a tenth of its size), one a season "
                      "(engine/sources/depthcharts._slim_kept)"),
    "roster_": "nflverse per-season bulk, same",
    "cfb_rosters_": ("cfbfastR per-season roster, one file a season; the settler "
                     "reads it OFFLINE for a first-appearance player's school "
                     "(engine/cfbroster) — pruning it would blind that read"),
    "cfb_player_stats_": ("cfbfastR per-season play file (~200k rows), one a season, "
                          "bounded; the college measurement reads the cached seasons "
                          "offline (cfbmarketfit.py)"),
    "cfb_schedules_": ("cfbfastR per-season schedule, one small file a season, bounded; "
                       "read offline beside the play file (cfbmarketfit.py)"),
    "injuries_": "nflverse per-season bulk, same",
    "ngs_": ("nflverse Next Gen Stats, ALL seasons in one file per kind — three "
             "files, bounded, six-hour TTL (engine/sources/ngs)"),
    "ftn_charting_": "nflverse per-season FTN charting bulk, one file a season (engine/sources/ftn)",
    "line_": "line_history.jsonl is accumulated history, not a fetch cache",
    "splits_history": ("every public-betting reading (engine/splits), accumulated so fading "
                       "the public can be measured on our own record; not a fetch cache"),
    "maintenance": "this module's own state",
}
CACHE_KEEP_DAYS = 30


#: Boards whose surface has been retired: nothing builds them any more,
#: and a stale copy sitting on the public path is a page the site still
#: serves while no code refreshes it — frozen scores wearing a live
#: site's masthead. The daily chores delete these from web/data and
#: data/built wherever they linger (the dev tree, the droplet after a
#: deploy). Named files only, same posture as every other allowlist here.
#:
#:   nfl_preseason.json — the preseason section, retired 2026-08-25
#:   (Ethan: "get rid of the pre season section for nfl"). The engine
#:   stays dormant for a future August; the FILE must not.
RETIRED_BOARDS = ("nfl_preseason.json",)


def remove_retired_boards(log=None, root: Path | None = None) -> int:
    """Delete retired boards from the public path and the private copy.

    Returns how many files went. Safe to run any time, safe twice —
    everything it may touch is named in RETIRED_BOARDS and nothing
    rebuilds those, so a second pass finds nothing.
    """
    base = root or (Path(__file__).resolve().parents[1])
    n = 0
    for rel in ("web/data", "data/built"):
        for name in RETIRED_BOARDS:
            p = base / rel / name
            try:
                if p.is_file():
                    p.unlink()
                    n += 1
                    if log:
                        log(f"  retired board removed: {rel}/{name}")
            except OSError:
                continue
    return n


def prune_cache(max_age_days: int = CACHE_KEEP_DAYS, log=None,
                cache_dir: Path | None = None) -> tuple[int, int]:
    """Delete stale per-game/per-date fetch caches. Returns (files, bytes).

    Only files whose names start with a PRUNABLE_CACHE_PREFIXES entry are
    ever touched, and only when older than ``max_age_days``. Everything
    else in the cache — accumulated history, budget state, big downloads —
    is left alone by construction.
    """
    import time as _time
    from .sources.fetch import CACHE_DIR
    root = Path(cache_dir) if cache_dir else CACHE_DIR
    if not root.is_dir():
        return 0, 0
    cutoff = _time.time() - max_age_days * 86400
    n = freed = 0
    for f in root.iterdir():
        if not f.is_file() or not f.name.startswith(PRUNABLE_CACHE_PREFIXES):
            continue
        try:
            st = f.stat()
            if st.st_mtime >= cutoff:
                continue
            f.unlink()
        except OSError:
            continue
        n += 1
        freed += st.st_size
    if n and log:
        log(f"  cache: pruned {n:,} stale fetch file(s), freed "
            f"{freed / 1e6:.1f} MB (kept everything newer than "
            f"{max_age_days} days, and all history/budget state)")
    return n, freed


def ingest_for_open_bets(lconn, hconn, days: list[str], log=print) -> dict:
    """Pull results for every SPORT that has an open pick on these days.

    Both settle paths used to ingest baseball and nothing else, so a WNBA or
    UFC pick could never grade from them: `settle_from_history` compares a
    bet to a stored stat line, and nobody had stored one. The date then kept
    its open pick forever, which is why `--settle all` began at the same
    old date every night, reported zero settled, and did it again tomorrow.

    Each league is pulled only on dates that actually have an open pick in
    it, and each pull is isolated — one league's feed hiccup must not skip
    the next league's ingest, nor the settle that runs after all of them.
    """
    from . import ingest
    import time as _t

    # WHERE THE INGEST'S TIME GOES (2026-11-07). The settle pass's phases put
    # it at 45.6 seconds of a game-day pass once grading was fixed, and the
    # phase is every league's pull at once. `parts` keeps each pull's seconds
    # (only the ones that ran); the settle pass puts them on its phases as
    # ``ingest_parts``.
    parts: dict = {}
    box_parts: dict = {}

    def _part(name: str, t0: float) -> None:
        parts[name] = parts.get(name, 0.0) + (_t.monotonic() - t0)

    res = {"games": 0}
    if _has_open(lconn, "mlb", days):
        t0 = _t.monotonic()
        try:
            res = ingest.ingest_mlb_results(hconn, days[0], days[-1],
                                            with_logs=True)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  MLB results ingest skipped ({exc}) — settling on "
                "what's already ingested")
        _part("mlb", t0)
    for league, ingest_day in (("nba", _nba_day), ("wnba", _wnba_day), ("nhl", _nhl_day),
                               ("cbb", _cbb_day)):
        if ingest_day is None:
            continue
        for d in days:
            if not _has_open(lconn, league, [d]):
                continue
            t0 = _t.monotonic()
            try:
                ingest_day(hconn, d)
            except Exception:  # noqa: BLE001
                log(f"  ⚠️  {league.upper()} results for {d} unavailable — "
                    f"those picks stay open")
            # NEVER HOLD THE LOCK (2026-12-04): a source that wrote and did not commit kept the
            # history database's write lock on this long-lived connection, and every board build
            # failed "database is locked". Whatever a day's read left open is committed here.
            try:
                if getattr(hconn, "in_transaction", False):
                    hconn.commit()
            except Exception:  # noqa: BLE001
                try:
                    hconn.rollback()
                except Exception:  # noqa: BLE001
                    pass
            _part(league, t0)
    # FOOTBALL, WHICH HAD NO INTRADAY RESULTS PULL AT ALL. Both leagues
    # grade a game bet off `games.home_score`, and until now the only
    # writer of one was the once-a-day nflverse schedule refresh — so an
    # NFL final at 11pm could not settle a thing until the next morning's
    # chores, which `docs/DROPLET_CHECKS.md` recorded as intended
    # ("Wednesday's final settles on Thursday's pass"). Ethan, 2026-09-10,
    # half an hour after the Week 1 opener: "also none of the nfl bets
    # settled from tonight yet."
    #
    # `livescores.ingest_finals` fills the blank score on a fixture the
    # schedule already wrote, from the same keyless scoreboard the live
    # board polls every twelve seconds. Not the day loop above: one
    # scoreboard call covers the whole slate, so it is asked once per
    # league rather than once per open day.
    #
    # PLAYER PROPS ARE NOT SETTLED BY THIS. Their actuals live in
    # `player_game_logs`, which for the NFL comes from the nflverse weekly
    # file and still lands within a day. Game bets — moneyline, spread,
    # total, team total — are what this closes, and they are the ones
    # whose answer was on the screen already.
    # THE NFL'S STAT LINES, DURING THE DAY AND NOT ONLY AT NIGHT. Finals
    # below settle the game bets, but a prop grades from nflverse's weekly
    # stat file, and that file was pulled ONCE, in the nightly chores. On
    # a Sunday slate nflverse publishes the box scores overnight — after
    # our pull has already run — so every Sunday prop sat open until
    # Tuesday. Ethan, Monday 2026-09-14: "none of the nfl bets from Sunday
    # settled." The pull is cheap to repeat (the CSV is cached 12h, the
    # upsert is idempotent) and is throttled here on its own ingest_log
    # row so a five-minute settle loop asks nflverse at most every few
    # hours, and only while an NFL pick is open.
    # ONLY WHILE THE FILE IS STILL OWED. A game day whose every finished
    # game is already in the official file has nothing left to pull for;
    # a day whose games have not finished cannot be in it yet. The pull
    # is for the hours in between — Sunday night to Monday morning —
    # and runs hourly there (2026-09-15; it was every four hours on any
    # game day, landed or not, which is both slower than the file and
    # four 15 MB downloads a day for nothing).
    t_owed = _t.monotonic()
    owed = [d for d in days
            if _has_open(lconn, "nfl", [d]) and _nfl_day_wanted(hconn, d)]
    if owed:
        try:
            if _nfl_stats_due(hconn):
                season = _nfl_season_of(owed[-1])
                res_nfl = ingest.ingest_nfl_results(hconn, season)
                db_log = getattr(ingest, "db", None)
                if db_log is not None:
                    db_log.log_ingest(hconn, "nfl", NFL_STATS_KIND, str(season),
                                      int(res_nfl.get("player_logs") or 0))
                if res_nfl.get("player_logs"):
                    log(f"  NFL weekly stats: {res_nfl['player_logs']:,} row(s) "
                        f"pulled for the open props")
                for sk in res_nfl.get("skipped", []):
                    log(f"  ⚠️  {sk}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  NFL weekly stats unavailable ({exc}) — props stay "
                f"open until the next pull")
    _part("nfl_stats", t_owed)
    for league in ("nfl", "cfb"):
        if not _has_open(lconn, league, days):
            continue
        t0 = _t.monotonic()
        try:
            from .sources import livescores
            fin = livescores.ingest_finals(hconn, league)
            if fin["games"]:
                log(f"  {league.upper()} finals: {fin['games']} game(s) "
                    f"scored from the live scoreboard")
            for s in fin["skipped"]:
                log(f"  ⚠️  {s}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  {league.upper()} finals unavailable ({exc}) — those "
                f"picks stay open until the daily pass")
        _part(f"finals_{league}", t0)
    # THE BOX SCORE, the night the game ends (engine/boxsettle). After
    # the finals, because it only reads a game with a stored final, and
    # before the settle, because that is what it exists to feed. Ethan,
    # 2026-09-15: "I still see some edge bets not graded from last
    # nights nfl games" — Monday's props waited for a file that
    # publishes the next morning.
    for league in ("nfl", "cfb"):
        if not _has_open(lconn, league, days):
            continue
        t0 = _t.monotonic()
        try:
            from . import boxsettle
            # WHERE A BOX-SCORE PULL'S TIME GOES (2026-11-08): college's took
            # 66 of a pass's 71 ingest seconds on 7 November. Sampled two calls
            # deep (engine/stacksample), on the phases as ``box_parts``.
            try:
                from .stacksample import Sampler
                _bs = Sampler(boxsettle.ingest_for_open.__code__, depth=2)
            except Exception:                            # noqa: BLE001
                _bs = None
            if _bs is None:
                bx = boxsettle.ingest_for_open(lconn, hconn, league, log=log)
            else:
                with _bs:
                    bx = boxsettle.ingest_for_open(lconn, hconn, league, log=log)
                box_parts[league] = _bs.seconds(top=8)
            if bx.get("unchanged"):
                log(f"  {league.upper()} box scores: {bx['unchanged']} finished game(s) "
                    f"already on file as they stand, not written again")
            if bx["games"]:
                log(f"  {league.upper()} box scores: {bx['rows']} stat line(s) "
                    f"from {bx['games']} finished game(s), provisional until "
                    f"the official file lands")
            if bx["purged"]:
                log(f"  {league.upper()} box scores: {bx['purged']} provisional "
                    f"row(s) replaced by the official file")
            for s in bx["skipped"]:
                log(f"  ⚠️  {s}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  {league.upper()} box scores unavailable ({exc}) — "
                f"those props wait for the official file")
        _part(f"box_{league}", t0)
    res = dict(res) if isinstance(res, dict) else {"games": 0}
    res["parts"] = {k: round(v, 1) for k, v in parts.items() if v >= 0.05}
    if box_parts:
        res["box_parts"] = box_parts
    return res


#: How the intraday NFL stats pull records itself, and how often it may run.
NFL_STATS_KIND = "weekly_stats_intraday"
#: Hourly, and only while a finished game with an open pick is missing
#: from the file — see `_nfl_day_wanted`. nflverse publishes Sunday's
#: stats in the small hours of Monday; an hour is the most a graded
#: Sunday now waits on us rather than on them.
NFL_STATS_EVERY_S = 3600


def _nfl_day_wanted(hconn, day: str) -> bool:
    """Is the weekly file still owed for this game day?

    True when the schedule has no row for the day (unknown is not
    covered — ask the file), or when a finished game on it has a team
    with no official row yet. False when nothing on the day has finished
    (the file cannot carry it) or every finished game's teams are filed
    (nothing left to fetch; a player still absent then is the absent-
    player rule's question, not the ingest's).
    """
    games = hconn.execute(
        "SELECT season, period, home, away, home_score, away_score FROM games "
        "WHERE sport='nfl' AND date=?", (str(day)[:10],)).fetchall()
    if not games:
        return True
    finals = [g for g in games
              if g["home_score"] is not None and g["away_score"] is not None]
    if not finals:
        return False
    played = {t for g in finals for t in (g["home"], g["away"])}
    # +team: off the club index, which walks every NFL row (ledger._nfl_week_files).
    filed = {r[0] for r in hconn.execute(
        "SELECT DISTINCT +team FROM player_game_logs WHERE sport='nfl' "
        "AND season=? AND period=? AND game_id NOT LIKE '%-box'",
        (int(finals[0]["season"]), str(finals[0]["period"])))}
    return not played <= filed


def _nfl_season_of(day: str) -> int:
    """The NFL season a calendar day belongs to: August onward is that
    year's season; January and February are the previous year's."""
    d = _dt.date.fromisoformat(str(day)[:10])
    return d.year if d.month >= 8 else d.year - 1


def _nfl_stats_due(hconn, now: float | None = None) -> bool:
    """Has it been NFL_STATS_EVERY_S since the last intraday stats pull?

    Read off ingest_log rather than a state file, so the throttle lives
    beside the thing it throttles and a hand-run ingest counts too.
    """
    import time as _time
    row = hconn.execute(
        "SELECT ts FROM ingest_log WHERE sport='nfl' AND kind=? "
        "ORDER BY id DESC LIMIT 1", (NFL_STATS_KIND,)).fetchone()
    if not row or not row[0]:
        return True
    try:
        last = _dt.datetime.fromisoformat(str(row[0])).replace(
            tzinfo=_dt.timezone.utc).timestamp()
    except ValueError:
        return True
    return ((now if now is not None else _time.time()) - last) >= NFL_STATS_EVERY_S


def _has_open(lconn, sport: str, days: list[str]) -> bool:
    """Does this league have an open pick on any of these CALENDAR days?

    Matched on `ledger.day_expr` for the same reason `_open_bet_days`
    selects it: the days handed in are calendar days, and an NFL bet's
    ``date`` column is a week label that can never equal one. Matching on
    the raw column meant a football league could not answer yes here even
    when the caller had just been told the day was open.
    """
    if not days:
        return False
    from . import ledger
    marks = ",".join("?" * len(days))
    return bool(lconn.execute(
        f"SELECT 1 FROM bets WHERE status='open' AND sport=? "
        f"AND {ledger.day_expr()} IN ({marks}) LIMIT 1",
        (sport, *days)).fetchone())


def _hoops_ingesters():
    """(nba, wnba) day-ingest callables, or None where unavailable.

    Imported through a function so a broken or missing source module
    degrades to "that league does not grade intraday" rather than taking
    the whole settle pass down with it.
    """
    nba = wnba = None
    # ESPN for the NBA too since 2026-10-14: the league's CDN answers the
    # box 403 Forbidden (`sources/nbaespn`).
    try:
        from .sources.nbaespn import ingest_day as nba
    except Exception:  # noqa: BLE001
        nba = None
    try:
        from .sources import espnhoops as _h

        def wnba(conn, date):
            return _h.ingest_day(conn, date, league="wnba")
    except Exception:  # noqa: BLE001
        wnba = None
    return nba, wnba


_nba_day, _wnba_day = _hoops_ingesters()


def _cbb_ingester():
    """Men's college basketball's day-ingest callable, or None — the same
    degrade-don't-crash rule as `_hoops_ingesters` (2026-11-13)."""
    try:
        from .sources import cbbespn as _c
        return _c.ingest_day
    except Exception:  # noqa: BLE001
        return None


_cbb_day = _cbb_ingester()


def _nhl_ingester():
    """The NHL day-ingest callable, or None — same degrade-don't-crash
    rule as `_hoops_ingesters`."""
    try:
        from .sources.nhldata import ingest_day
        return ingest_day
    except Exception:  # noqa: BLE001
        return None


_nhl_day = _nhl_ingester()


def _export_record(lconn, phases: dict) -> None:
    """Write the record (ledger.export_json), and put where its time went on
    the phases as ``export_parts``: its sections' seconds, sampled
    (engine/stacksample). The export ran 148.6 seconds on the box on
    7 November with nothing to say which of its seventy sections; a sampler
    that fails costs only the parts, never the record."""
    from . import ledger
    try:
        from .stacksample import Sampler
        sampler = Sampler(ledger.export_json.__code__)
    except Exception:                                        # noqa: BLE001
        sampler = None
    if sampler is None:
        ledger.export_json(lconn, ROOT / "web" / "data" / "record.json")
        return
    ledger.TWO_LEG_LAST.clear()
    with sampler:
        ledger.export_json(lconn, ROOT / "web" / "data" / "record.json")
    phases["export_parts"] = sampler.seconds()
    if sampler.error:
        phases["export_parts_error"] = sampler.error
    if ledger.TWO_LEG_LAST:
        phases["export_two_leg"] = dict(ledger.TWO_LEG_LAST)


def _learn_verdicts_note() -> str:
    """What `learn_verdicts` is, for the reader of the heartbeat."""
    return ("what each learner concluded on this pass, per league: counts and "
            "keys only, never a fitted number")


def verdict_losspatterns(lp: dict) -> dict:
    """The loss miner's pass: rows read, slices tested, slices closed by league."""
    from collections import Counter
    closed = Counter(str((f or {}).get("sport") or "all") for f in (lp or {}).get("closed") or [])
    return {"records": (lp or {}).get("n_records"), "tested": (lp or {}).get("tested"),
            "closed": dict(sorted(closed.items()))}


def verdict_journal(jf: dict) -> dict:
    """The journal fits by league: temperatures fitted or refitted this pass,
    keys another fitter owns, keys still under the floor, players' memory
    adopted."""
    out: dict = {}
    temps = (jf or {}).get("temperatures") or {}
    for kind, name in (("fitted", "fitted"), ("refitted", "fitted"),
                       ("owned", "owned"), ("collecting", "collecting")):
        for r in temps.get(kind) or []:
            sport = str((r or {}).get("key") or "").split(":", 1)[0] or "?"
            d = out.setdefault(sport, {})
            d[name] = d.get(name, 0) + 1
    for r in ((jf or {}).get("memory") or {}).get("fitted") or []:
        if (r or {}).get("adopted"):
            sport = str(r.get("key") or "").split(":", 1)[0] or "?"
            d = out.setdefault(sport, {})
            d["memory"] = d.get("memory", 0) + 1
    return dict(sorted(out.items()))


def verdict_selection(sf: dict) -> dict:
    """The selection haircut by league: settled picks read, and whether the
    league's own fit is applied. The shift itself stays off the page."""
    entries = [("pooled", (sf or {}).get("pooled") or {})] + sorted(((sf or {}).get("sports") or {}).items())
    return {name: {"n": int((e or {}).get("n") or 0), "applied": bool((e or {}).get("applied"))}
            for name, e in entries}


def verdict_hypotheses(hs: dict) -> dict:
    """The hypothesis lab's retest: each stored claim's standing, by league."""
    out: dict = {}
    for h in (hs or {}).get("hypotheses") or []:
        sport = str((h or {}).get("sport") or "all")
        act = str((h or {}).get("action") or "none")
        d = out.setdefault(sport, {})
        d[act] = d.get(act, 0) + 1
    return dict(sorted(out.items()))


#: Why the game-line calibration held a fit, in the reader's words, by the
#: start of the reason it gave (`gamecal.refresh`'s "held"). Keys only.
_GAMECAL_HELD = (("no ", "no game-line model of its own here"),
                 ("the model never disagreed", "never disagreed with the close"),
                 ("slope ", "too loose to act on"))


def verdict_gamecal_measured(gc: dict) -> dict:
    """``{"measured": {key: [games, slope, its error] + [the model's side's
    hit rate, a points market's]}}`` for every fit with numbers, adopted or
    held, or ``{}`` (step AEU: basketball's first measurement against its
    closes was held as "too few graded games" and showed no number)."""
    out: dict = {}
    for m in (gc or {}).get("measured") or []:
        try:
            row = [int(m["n"]), float(m["slope"]), float(m["se"])]
            if m.get("hit_rate") is not None:
                row.append(float(m["hit_rate"]))
        except (KeyError, TypeError, ValueError):
            continue
        out[str(m.get("key"))] = row
    return {"measured": out} if out else {}


def verdict_gamecal_held(gc: dict) -> dict:
    """``{"held": {reason: [keys]}}`` for the game-line fits that did not
    adopt, or ``{}``. The heartbeat named the adopted ones only, so the
    leagues the calibration has no model for (basketball's and hockey's
    game lines, whose own boards price them: 0.0 seconds a fit) read as a
    learner that had quietly stopped. A thin league says "too few graded
    games"; nothing fitted is shown."""
    out: dict = {}
    for h in (gc or {}).get("held") or []:
        why = str((h or {}).get("why") or "")
        reason = next((said for start, said in _GAMECAL_HELD if why.startswith(start)), None)
        if reason is None:
            reason = ("too few graded games" if ("graded games" in why or "games, needs" in why)
                      else "unusable fit")
        out.setdefault(reason, []).append(str((h or {}).get("key")))
    return {"held": {k: sorted(v) for k, v in sorted(out.items())}} if out else {}


def _learn_sampled(learn, phases: dict) -> None:
    """``learn()``, the settle pass's hourly learners, with where its time
    went on the phases as ``learn_parts``: each learner's seconds, sampled
    (engine/stacksample) and named with its module, since most of them are
    a ``refresh``. The first pass after the 04:35 restart on 10 November
    learned for 528.6 seconds, a pass in the hour on a one-CPU box beside
    the board builds, with nothing to say which learner; a sampler that
    fails costs only the parts, never the learning.

    The biggest learner says where its own time went too: the game-line
    calibration (128.8 of the 249.1 seconds at 04:03 on 12 November) puts
    each league's fit and each read on ``learn_gamecal`` (`engine.gamecal
    .LAST`), cleared before each pass so it is this pass's or none."""
    try:
        from . import gamecal
        gamecal.LAST.clear()
    except Exception:                                        # noqa: BLE001
        gamecal = None
    try:
        from .stacksample import Sampler
        sampler = Sampler(learn.__code__, qualify=True)
    except Exception:                                        # noqa: BLE001
        sampler = None
    if sampler is None:
        learn()
    else:
        with sampler:
            learn()
        phases["learn_parts"] = sampler.seconds()
        if sampler.error:
            phases["learn_parts_error"] = sampler.error
    if gamecal is not None and gamecal.LAST:
        phases["learn_gamecal"] = dict(gamecal.LAST)


def settle_open(log=print, state_path: Path | None = None,
                today: _dt.date | None = None, now: float | None = None,
                force: bool = False) -> int:
    """Grade any open pick whose game has finished. Returns picks settled.

    Safe to call on every refresh cycle: it throttles itself, does nothing
    when the journal has no recent open picks, and never raises — a
    maintenance chore must not be able to take the site down.
    """
    import time as _time
    state_path = state_path or STATE_PATH
    today = today or _dt.date.today()
    now = now if now is not None else _time.time()
    state = _load_state(state_path)
    last = state.get("last_settle_ts")
    if not force and isinstance(last, (int, float)) and now - last < SETTLE_EVERY_S:
        return 0

    settled = 0
    # WHERE THE PASS WENT, by phase (LAST_SETTLE_PHASES).
    phases: dict = {"graded": 0, "learned": False}
    clock = [_time.monotonic()]

    def lap(name: str) -> None:
        t = _time.monotonic()
        phases[name] = round(phases.get(name, 0.0) + t - clock[0], 1)
        clock[0] = t
    # WHERE PREP WENT (step AHH, 25 November 2026): 576.6 s of an 812.8 s pass on the live box, with nothing to say
    # which of its steps took them. Each step's seconds ride the heartbeat beside the phases.
    prep_parts = phases.setdefault("prep_parts", {})

    def part(name: str, t0: float) -> None:
        prep_parts[name] = round(prep_parts.get(name, 0.0) + _time.monotonic() - t0, 1)
    try:
        from . import db, ingest, ledger
        t0 = _time.monotonic()
        lconn = ledger.connect()
        part("ledger_connect", t0)
        t0 = _time.monotonic()
        hconn = db.connect()
        part("history_connect", t0)
        # The learning step: every fresh grade re-mines the journal for
        # loss patterns, so a slice that just crossed the evidence bar
        # starts vetoing picks on a build soon after — no human runs it.
        # At most every LEARN_EVERY_S, and never a grade missed (see there).
        def learn():
            state["learn_owed"] = False
            state["last_learn_ts"] = now
            # WHAT EACH LEARNER CONCLUDED, by league (2026-11-14; Ethan: "make
            # sure ... everything is learning and getting better"): counts and
            # keys, kept with the pass on the public heartbeat beside its
            # seconds, so a learner that stops learning for a league shows.
            verdicts = phases.setdefault("learn_verdicts", {"note": _learn_verdicts_note()})
            try:
                from . import losspatterns
                lp = losspatterns.refresh(lconn)
                verdicts["loss patterns"] = verdict_losspatterns(lp)
                if lp["closed"]:
                    log(f"  loss patterns: {len(lp['closed'])} slice(s) "
                        "self-closed — see the Record page")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  loss-pattern mining skipped: {exc}")
            # H8, ADOPTED WHEN ITS TEST PASSES (engine/withinfirst, 9 December 2026; the owner's yes): the forward
            # test read on fresh grades and kept, once decided never read again; the builds read the kept verdict.
            try:
                from . import withinfirst
                verdicts["H8 tiers"] = {"state": withinfirst.refresh(lconn).get("state")}
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  H8 tier test skipped: {exc}")
            # H9'S CLASS CHECK, SWITCHED WHEN ITS TEST PASSES (engine/ticketaudit, 9 December 2026; the owner's yes):
            # the same way, on the parlay journal's forward tickets; the page's ranking reads the kept verdict.
            try:
                from . import ticketaudit
                verdicts["H9 class"] = {"state": ticketaudit.refresh(lconn).get("state")}
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  H9 class test skipped: {exc}")
            # ON PAPER, NOT POSTED (engine/paperhold; Ethan, 2026-11-15: "that
            # should be automated and not asking me"): the Most Likely kinds
            # the board's own record says we oversell come off the board,
            # recorded and graded, and come back once their paper picks run
            # honest. Measured here, on fresh grades; the builds read it.
            try:
                from . import paperhold
                ph = paperhold.refresh(lconn)
                verdicts["paper holds"] = paperhold.verdict(ph)
                if ph["holds"]:
                    log(f"  paper holds: {len(ph['holds'])} kind(s) on paper, "
                        f"{len(ph['released'])} back")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  paper holds skipped: {exc}")
            # ONE SET A GAME ON THE PARLAY RECORD (2026-11-19; Ethan, asked
            # whether the record should count only the parlays posted at the
            # start: "Yes"). The journal marks a game's starting set as the
            # game starts (parlayledger.mark_started_games); a game that
            # started before that, or between two builds that both missed it,
            # is marked here from its archived starting set.
            try:
                from . import parlayledger as _pl
                _marked = _pl.mark_from_archive(lconn)
                if _marked:
                    log(f"  parlay record: {_marked} journaled ticket(s) marked by their game's starting set")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  parlay starting sets not marked: {exc}")
            # The journal fitters: temperature + player memory for every
            # sport with no deep-history harness (hoops, college, UFC).
            # A sport crosses its 200-bet floor the night it happens.
            try:
                from . import journalfit
                jf = journalfit.refresh(lconn)
                verdicts["journal fits"] = verdict_journal(jf)
                for f in jf["temperatures"]["fitted"]:
                    log(f"  journal fit: {f['key']} temperature "
                        f"T={f['temperature']} on {f['n']} settled bets")
                for f in jf["memory"]["fitted"]:
                    if f["adopted"]:
                        log(f"  journal fit: {f['key']} player memory on "
                            f"({f['players']} corrected)")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  journal fit skipped: {exc}")
            # The selection haircut: one pooled number per sport, measuring
            # what OUR PICKS are worth rather than what the surface is.
            # Refits every settle pass; un-shifts its own prior work first.
            try:
                from . import selectionfit
                sf = selectionfit.refresh(lconn)
                verdicts["selection haircut"] = verdict_selection(sf)
                # AND WHETHER ONE NUMBER IS THE RIGHT SHAPE. The pooled
                # haircut assumes the over-claim is the same size at
                # every price; the droplet's book says it grows with the
                # price. Reported weekly, applied never — a band earns a
                # correction by clearing the floor on its own.
                try:
                    for _bl in selectionfit.band_lines(
                            selectionfit.bands(lconn)):
                        log("  " + _bl)
                except Exception as _bexc:  # noqa: BLE001
                    log(f"  ⚠️  haircut band check skipped: {_bexc}")
                for name, e in [("pooled", sf["pooled"])] + sorted(
                        sf["sports"].items()):
                    if e.get("applied"):
                        log(f"  selection haircut ({name}): claimed "
                            f"{e['claimed'] * 100:.1f}%, landed "
                            f"{e['landed'] * 100:.1f}% over {e['n']} bets — "
                            f"shift {e['shift']:+.3f} log-odds")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  selection haircut skipped: {exc}")
            # THE MOST LIKELY BOARD'S OWN CORRECTIONS, every league. Ethan,
            # 2026-10-03: "we shouldn't have to constantly run tests for
            # every sport like this ... the site should automatically be
            # able to do this by itself." likelycal (by maker and side) and
            # likelyctx (the NFL scout's flags) were commands typed on the
            # box; they refit here now, on raw claims, saved only when they
            # pass on games they never saw, removed when they stop passing.
            # A league whose graded picks did not change is not refitted.
            #
            # OUT OF THE SERVER'S PROCESS, AND NOT EVERY PASS (2026-10-04).
            # Ethan, the same evening: "the site is so laggy and slow and
            # basically unusable". The web server and this settle loop are
            # threads of ONE Python process on a one-CPU box, and these fits
            # (two held-out bootstraps per league, the NFL's whole history
            # index) held the interpreter for seconds on every pass that
            # graded something — every few minutes on a game day. Now a
            # niced, detached child, at most every BOARDLEARN_EVERY_S, like
            # the weekly fitters (`_spawn_module`).
            last_bl = state.get("last_boardlearn_ts")
            if not (isinstance(last_bl, (int, float)) and now - last_bl < BOARDLEARN_EVERY_S):
                if updater_waiting():
                    # Not into a restart (HOLDABLE): put off, its clock not
                    # reset, so the next pass that learns runs it.
                    log("  board learning: put off — the box's updater restarts into new code first")
                else:
                    try:
                        for line in _run_board_learning(lconn, hconn, log):
                            log(f"  {line}")
                    except Exception as exc:  # noqa: BLE001
                        log(f"  ⚠️  board learning skipped: {exc}")
                    state["last_boardlearn_ts"] = now
                    _save_state(state_path, state)
            # The correlation priors, refit against our own history. The
            # last fitter on this site that a human had to remember to
            # run: you typed the command, read a table and hand-copied
            # five numbers into engine/parlays.MEASURED. It costs about
            # a second — eleven pairings over the logs table — and it
            # only displaces a standing number when it is measured on at
            # least as many games, so a thin database cannot make the
            # parlay pricer worse.
            try:
                from . import corrfit
                cf = corrfit.refresh(hconn)
                verdicts["correlations"] = {"adopted": len(cf.get("adopted") or [])}
                for a in cf["adopted"]:
                    sup = a.get("superseded")
                    log(f"  correlation refit: {a['key']} rho={a['r']:+.3f} "
                        f"on {a['n']:,} games"
                        + (f" — SUPERSEDES {sup['was']:+.3f}, which this "
                           f"code cannot reproduce ({sup['sigma']} sigma out)"
                           if sup else ""))
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  correlation refit skipped: {exc}")
            # The game-line model, graded against the closing numbers.
            # This is the fitter that had nothing to fit until this week:
            # spreads and totals were priced, argued about and never
            # measured, because no closing number was stored anywhere. The
            # schedule feed was carrying them the whole time. What it
            # measures is the fraction of a disagreement with the close
            # that has actually held up, and that fraction replaces the
            # flat "shrink halfway to the market" guess on the pricing
            # path. It can only make the board quieter (gamecal
            # .MAX_ADOPTED), so a thin or unlucky database cannot talk
            # this model into betting more.
            try:
                from . import gamecal
                gc = gamecal.refresh(hconn)
                verdicts["game lines"] = {"adopted": sorted(str(a.get("key")) for a in gc.get("adopted") or [])}
                verdicts["game lines"].update(verdict_gamecal_held(gc))
                verdicts["game lines"].update(verdict_gamecal_measured(gc))
                for a in gc["adopted"]:
                    log(f"  game-line calibration: {a['key']} keeps "
                        f"{a['shrink']:.0%} of a disagreement with the close "
                        f"(slope {a['slope']:+.3f} ± {a['se']:.3f} on "
                        f"{a['n']:,} games)")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  game-line calibration skipped: {exc}")
            # The hypothesis lab's free step: every stored hypothesis
            # re-earns its status against the grown journal. Arithmetic
            # only — the paid propose step is CLI-invoked, never here.
            try:
                from . import hypotheses
                hs = hypotheses.retest(lconn)
                verdicts["hypotheses"] = verdict_hypotheses(hs)
                closed_h = [h for h in hs.get("hypotheses") or []
                            if h.get("action") == "close"]
                if closed_h:
                    log(f"  hypotheses: {len(closed_h)} confirmed "
                        "closure(s) enforcing — see the Record page")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  hypothesis retest skipped: {exc}")
            # The prose lanes: nightly postmortem + weekly brief. These
            # DO spend (pennies), so they carry their own guards — no
            # key = silent skip, one entry per night/week, and they
            # stand down for the month once the LLM cap is spent. They
            # run before the export so the page ships tonight's column.
            try:
                from . import prose
                prose.nightly(lconn, log)
                prose.weekly(lconn, log)
                # And the lab's paid propose, weekly under the same cap —
                # the one recurring manual step, retired.
                prose.weekly_lab(lconn, log)
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  prose lanes skipped: {exc}")
            # The Lab: replay every walk-forward harness this machine's
            # data supports and publish the result. Weekly on its own
            # clock, CPU only — no API, no spend. It answers the one
            # question the forward record cannot yet, on a thin sample:
            # does the model forecast better than guessing?
            try:
                from . import lab
                # Same discipline as the deep refit: the lab replays
                # whole seasons in memory and its own "done" stamp is
                # written only when it finishes, so a killed run would
                # be due again on the next cycle. Attempted once a day,
                # and out of process.
                if lab._due(Path(lab.LAB_PATH), today) \
                        and state.get("lab_attempted") != today.isoformat():
                    if updater_waiting():
                        _hold(state, state_path, "lab", today, log)
                    elif heavy_running("lab"):
                        _hold(state, state_path, "lab", today, log, behind=heavy_running("lab"))
                    else:
                        state["lab_attempted"] = today.isoformat()
                        _save_state(state_path, state)
                        for line in _run_lab(log):
                            log(f"  {line}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  backtest lab skipped: {exc}")
        # PLACE THE STRANDED ROWS FIRST, on every pass, before the window is
        # built from them. `_open_bet_days` reads `game_day`, and a row
        # without one sits under its week label outside every window — it
        # is not merely ungraded, it stops this function from running the
        # results ingest at all (see `_open_bet_days`). The stamping at the
        # journal door was fixed on 2026-09-11, but 134 rows were already
        # stranded on the droplet and the repair was a command a person
        # had to run by hand: `--backfill-days --apply`. Ethan, 2026-09-14,
        # from work: "None of the nfl edge or most likely bets settled" —
        # he could not run it, and a repair that waits for a keyboard is
        # not a repair. `backfill_game_days` only ever fills a NULL and
        # never touches `date`, the settle key, so running it every cycle
        # cannot unsettle anything; it scans `game_day IS NULL` and is
        # cheap when there is nothing to do.
        t0 = _time.monotonic()
        moved_rows = 0              # journal rows this pass's prep placed or re-filed (grade_due: they grade at once)
        try:
            # A week that would not place a row is asked again twelve hours on, five rows a pass (steps AHL, AHN: this
            # was 573 s of every pass's prep on the box). Its counts ride the heartbeat with the prep's parts.
            bf = ledger.backfill_game_days(lconn, hconn, retry_after=ledger.GAME_DAY_RETRY_S)
            moved_rows += int(bf.get("filled") or 0)
            phases["game_days"] = {k: bf.get(k, 0) for k in ("filled", "unresolved", "retried", "waiting")}
            if bf.get("filled"):
                log(f"  placed {bf['filled']} journal row(s) on their game "
                    f"day ({bf.get('unresolved', 0)} still on a week label)")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  game-day backfill skipped: {exc}")
        part("game_days", t0)
        t0 = _time.monotonic()
        days = _open_bet_days(lconn, today, SETTLE_LOOKBACK_DAYS)
        part("open_days", t0)
        lap("prep")
        if not days:
            # Nothing to do — still stamp the clock so we don't re-check
            # the journal every single cycle. A build that journaled since
            # the last pass left the record to this lane (ledger.
            # settle_and_export), so it is exported here even so. A grade
            # an earlier pass made and has not yet learned from is learned
            # from here, or it would wait for the next open pick.
            if _learn_due(state, now):
                _learn_sampled(learn, phases)
                phases["learned"] = True
                lap("learn")
            if ledger.record_dirty():
                state["record_owed"] = True
            if _export_due(state, now):
                ledger.clear_record_dirty()
                _export_record(lconn, phases)
                _exported(state, now)
                lap("export")
            _keep_last_parts(state, phases, now)
            state["last_settle_ts"] = now
            _save_state(state_path, state)
            _publish_phases(phases, now)
            return 0
        # One ingest spanning the open days; it is idempotent, and games
        # still in progress simply aren't returned as finished yet.
        #
        # Its OWN try: a fetch hiccup (blocked host, rate limit, a corrupt
        # cache file) must not skip the settle below. Everything already in
        # the history DB can still grade tonight's bets — letting one bad
        # response strand the whole journal is how bets sat open for days.
        # Re-file hoops bets journaled under the other league FIRST — a
        # WNBA pick stored as 'nba' can never meet its results, and the
        # ingest below decides which sports to fetch from the bets' own
        # labels, so relabeling after it wastes a pass.
        t0 = _time.monotonic()
        try:
            moved = ledger.relabel_cross_league(lconn, hconn)
            moved_rows += int(moved or 0)
            if moved:
                log(f"  re-filed {moved} hoops bet(s) under the league "
                    f"that actually played them")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  league relabel skipped: {exc}")
        part("relabel_hoops", t0)
        # And the football half of the same problem: NFL stale-line flags
        # journalled as baseball by a defaulted sport. Same placement and
        # the same reason as the relabel above — a bet under the wrong
        # league can never meet its results, and the ingest below picks
        # which sports to fetch from the bets' own labels.
        t0 = _time.monotonic()
        try:
            refiled = ledger.repair_football_filed_as_baseball(lconn)
            moved_rows += int(refiled or 0)
            if refiled:
                log(f"  re-filed {refiled} football bet(s) out of the "
                    f"baseball book")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  football re-file skipped: {exc}")
        part("refile_football", t0)
        # Long-shot markets (home runs, anytime TDs) may NEVER sit in the
        # headline record — the journal gate refuses them at the door, and
        # this sweep re-files any stray that got in some other way, so the
        # main record can only ever describe picks the model stands behind.
        t0 = _time.monotonic()
        try:
            strays = ledger.move_longshots_out_of_main(lconn)
            moved_rows += int(strays or 0)
            if strays:
                log(f"  re-filed {strays} long-shot bet(s) out of the "
                    f"headline record into their own bucket")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  long-shot re-file skipped: {exc}")
        part("longshots", t0)
        lap("prep")
        res = ingest_for_open_bets(lconn, hconn, days, log)
        lap("ingest")
        # And which league's pull took it (ingest_for_open_bets' parts).
        phases["ingest_parts"] = (res.get("parts") if isinstance(res, dict) else None) or {}
        if isinstance(res, dict) and res.get("box_parts"):
            phases["box_parts"] = res["box_parts"]
        # Each day's stat file read once for the pass's name lookups
        # (ledger.name_index), not once per open prop. Only when something it
        # reads has moved since the last full grade (grade_due), or half an
        # hour on: the heartbeat says which (`grade_why`), or that it waited.
        inputs = ledger.grade_inputs(hconn, today)
        why = grade_due(state, inputs, now, force=force, moved=moved_rows)
        if why:
            with ledger.name_index():
                settled = ledger.settle_from_history(lconn, hconn)
            state["grade_inputs"], state["grade_full_ts"] = inputs, now
        else:
            settled = 0
        phases["grade_why"] = why or "nothing new"
        lap("grade")
        # And where inside the grade (ledger.take_grade_parts): the closes,
        # the snapshot file's streams, the no-show sweep, the rest.
        phases["grade_parts"] = ledger.take_grade_parts() if why else {}
        # FIRST TOUCHDOWN (2026-10-31): no stat row says who scored first, so
        # these grade off the play-by-play's first scorer (engine/firsttd).
        # ESPN's scoring plays first, the night of the game (2026-11-01: a
        # Sunday hit sat open into Tuesday on the overnight file alone); the
        # file for whatever ESPN cannot say.
        try:
            from . import firsttd as _ftd
            n_ftd = 0
            try:
                n_ftd += _ftd.settle_espn(lconn)
            except Exception as exc:                         # noqa: BLE001
                log(f"  ⚠️  first-touchdown ESPN grade skipped: {exc}")
            n_ftd += _ftd.settle(lconn, kept=state.setdefault("first_td_file", {}))
            if n_ftd:
                log(f"  First-touchdown bets graded: {n_ftd}")
                settled += n_ftd
        except Exception as exc:                             # noqa: BLE001
            log(f"  ⚠️  first-touchdown settle skipped: {exc}")
        lap("first_td")
        # FIRST BASKET (2026-10-31), the NBA's: the game's first made shot or
        # free throw in the box's shots (engine/firstbasket).
        try:
            from . import firstbasket as _fb
            n_fb = _fb.settle(lconn, hconn)
            if n_fb:
                log(f"  First-basket bets graded: {n_fb}")
                settled += n_fb
        except Exception as exc:                             # noqa: BLE001
            log(f"  ⚠️  first-basket settle skipped: {exc}")
        lap("first_basket")
        # Postponed MLB games void themselves (audit O4, roadmap #44). After
        # the grading pass, so a final that landed late grades first; the
        # guards (baseball only, three days old) live with the function.
        try:
            voided = ledger.auto_void_unplayed(lconn, hconn, today.isoformat())
            if voided:
                log(f"  voided {len(voided)} pick(s) on unplayed MLB game(s): "
                    + ", ".join(sorted({f"{r['team']} {r['date']}" for r in voided})))
                settled += len(voided)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  unplayed-game void skipped: {exc}")
        # THE FIGHTS, on the same clock (2026-10-13). `settle_ufc` ran only
        # inside the UFC board's build, and only on a build with an odds
        # key — a card's picks graded whenever that board next rebuilt, not
        # when the bout ended. Its lookups are cached; asking every pass
        # while a pick is open costs disk reads, not requests.
        try:
            # Only once a card's day has come (ledger.settle_ufc: a card still ahead can neither grade nor void).
            if lconn.execute("SELECT 1 FROM bets WHERE status='open' "
                             "AND sport='ufc' AND date <= ? LIMIT 1", (str(today),)).fetchone():
                n_ufc = ledger.settle_ufc(lconn)
                if n_ufc:
                    log(f"  UFC: {n_ufc} fight pick(s) graded")
                settled += n_ufc
            n_again = ledger.retire_repeated_fights(lconn)       # nothing until the owner says yes (its own switch)
            if n_again:
                log(f"  UFC: {n_again} pick(s) of a fight already counted retired, each kept as a void")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  UFC settle skipped: {exc}")
        lap("voids_ufc")
        # THE DESK, every quarter hour (DESK_EVERY_S). Its tickets grade
        # against the exchange, not the history database, and until
        # 2026-09-15 nothing on any clock asked the exchange (see
        # `ledger.settle_predmarket`).
        last_desk = state.get("last_desk_ts")
        if not (isinstance(last_desk, (int, float)) and now - last_desk < DESK_EVERY_S):
            try:
                dk = ledger.settle_predmarket(lconn)
                if dk.get("error"):
                    log(f"  ⚠️  desk settle skipped: {dk['error']}")
                elif dk["settled"] or dk["voided"]:
                    log(f"  desk: {dk['settled']} ticket(s) graded, "
                        f"{dk['voided']} voided, of {dk['checked']} asked")
                settled += dk["settled"] + dk["voided"]
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  desk settle failed: {exc}")
            state["last_desk_ts"] = now
            _save_state(state_path, state)
        lap("desk")
        # Self-healing: any bet ever graded off a partial stat line gets
        # re-graded once the real final number is in. The last week here
        # (RESETTLE_RECENT_DAYS); the daily chores audit the whole journal.
        # Only when the grade ran (9 December 2026: 11.1 s a pass on the box with nothing new). With nothing the grade
        # reads moved since the last full grade, which re-read these too, no stat line can disagree with a bet now that
        # did not then: a changed row goes in under a new highest rowid (db.upsert_player_logs), which grade_due reads.
        fixed = []
        if why:
            with ledger.name_index():
                fixed = ledger.resettle_mismatches(
                    lconn, hconn,
                    since=(today - _dt.timedelta(days=RESETTLE_RECENT_DAYS - 1)).isoformat())
        lap("resettle")
        if fixed:
            log(f"  ⚠️  corrected {len(fixed)} bet(s) graded off partial "
                "stats: " + "; ".join(
                    f"{f['player']} {f['market']} {f['was']}→{f['now']}"
                    for f in fixed[:5]))
        # Parlay tickets grade off their legs' verdicts in the singles
        # journal — AFTER the settle above, or every ticket finds its legs
        # still open. This used to live only in the manual --settle handler,
        # so tickets journaled nightly and then sat "waiting" until someone
        # happened to run that command by hand. The auto-settle is the thing
        # that actually keeps the journal current; the tickets belong to it.
        parlays_moved = 0
        try:
            from . import parlayledger
            # The tickets of the days whose bets moved since the last pass, and every ticket on the first pass of a day
            # (29 December 2026: 31.7 seconds of a pass went on every ticket ever graded, with nothing changed).
            with parlayledger.only_what_moved(lconn):
                pr = parlayledger.settle(lconn)
                rp = parlayledger.resettle(lconn)
            parlays_moved = pr["settled"] + len(rp["fixed"]) + rp["reopened"]
            if pr["settled"]:
                log(f"  parlays: graded {pr['settled']} ticket(s)")
            if rp["fixed"] or rp["reopened"]:
                log(f"  ⚠️  parlays re-audited: {len(rp['fixed'])} re-graded,"
                    f" {rp['reopened']} reopened with their legs")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  parlay settle skipped: {exc}")
        # THE ONE-CLUB BAR, SET BY THE RECORD (engine/gameparlays.fit_side_bar;
        # Ethan, 2026-11-16: "idk whatever is best"): refitted whenever a
        # ticket settled, or when no fit is on file yet; said when it moves.
        try:
            import os as _os
            from . import gameparlays, modelstate
            if parlays_moved or not _os.path.exists(modelstate.path(gameparlays.SIDE_BAR_FILE)):
                was = gameparlays.side_bar()
                sb = gameparlays.fit_side_bar(lconn)
                now_bar = gameparlays.side_bar()
                if now_bar[:2] != was[:2]:
                    log(f"  parlays: the one-club bar is now {now_bar[0] * 100:.0f} points and {now_bar[1]} "
                        f"research points ({(sb.get('three') or {}).get('why', '')})")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  parlay one-club bar not fitted: {exc}")
        # THE LINK BETWEEN A TICKET'S LEGS, SET BY THE RECORD (engine/gameparlays.
        # fit_link_weight, PARLAYWIN1): refitted the same way; said when it moves.
        try:
            import os as _os
            from . import gameparlays, modelstate
            if parlays_moved or not _os.path.exists(modelstate.path(gameparlays.LINK_FILE)):
                was_w = gameparlays.link_weights()
                lw = gameparlays.fit_link_weight(lconn)
                for sport, w in gameparlays.link_weights().items():
                    if w != was_w.get(sport):
                        log(f"  parlays: {sport} legs that move together now read {w:.0%} of the link we say "
                            f"({lw['leagues'][sport].get('why', '')})")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  parlay link weight not fitted: {exc}")
        # THE LEGS' LEARNED CORRECTION (engine/legfit; Ethan, 2026-11-16:
        # "yes"): each league's share toward the books' chances, refitted the
        # same way; said when a league's share moves.
        try:
            import os as _os
            from . import legfit, modelstate
            if parlays_moved or not _os.path.exists(modelstate.path(legfit.FILE)):
                was = {k: (v.get("w"), v.get("fitted"), v.get("shift")) for k, v in legfit.fits().items()}
                lf = legfit.fit(lconn)
                for k, v in sorted((lf.get("fits") or {}).items()):
                    if was.get(k, (None, None, None))[:2] != (v.get("w"), v.get("fitted")) and v.get("fitted"):
                        log(f"  parlays: {k} legs now pulled {v['w']:.0%} toward the books' chances ({v['why']})")
                    # FOOTCAL2: and the shift legs built the current way have earned, said when it moves.
                    if (was.get(k) or (None, None, None))[2] != v.get("shift") and v.get("shift"):
                        log(f"  parlays: {k} legs now shifted {v['shift']:+.2f} in log-odds ({v['shift_why']})")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  parlay legs' correction not fitted: {exc}")
        lap("parlays")
        phases["graded"] = settled
        if settled or fixed:
            state["learn_owed"] = True
        if _learn_due(state, now):
            _learn_sampled(learn, phases)
            phases["learned"] = True
        lap("learn")
        # `record_dirty`: a build journaled and left the export to this lane.
        # At most every EXPORT_EVERY_S, never a grade left out (see there).
        if settled or fixed or parlays_moved or ledger.record_dirty():
            state["record_owed"] = True
        if _export_due(state, now):
            ledger.clear_record_dirty()
            _export_record(lconn, phases)
            _exported(state, now)
            phases["exported"] = True
        lap("export")
        if settled:
            log(f"  settled {settled} pick(s) from {res['games']} finished "
                f"game(s) ({days[0]}"
                + (f" → {days[-1]}" if days[-1] != days[0] else "") + ")")
    except Exception as exc:  # noqa: BLE001 — never take the site down
        log(f"  ⚠️  auto-settle failed: {exc}")
    _keep_last_parts(state, phases, now)
    state["last_settle_ts"] = now
    _save_state(state_path, state)
    _publish_phases(phases, now)
    return settled


def _keep_last_parts(state: dict, phases: dict, now: float) -> None:
    """The last pass that learned and the last that exported, on every
    pass's phases: ``last_learned`` (when, the learning's seconds, each
    learner's, the game-line calibration's own parts) and ``last_exported`` (when, the export's seconds, its
    sections, the two-leg section's halves).

    The heartbeat shows only the latest pass. At 07:41 on Wednesday 11
    November that was a pass that did neither, and every pass that learned
    or exported overnight had been replaced by the quiet ones after it, so
    the learners' breakdown (`_learn_sampled`) had never been read. Each
    pass runs in its own process, so they are kept in the settle state,
    which a restart keeps too."""
    at = _dt.datetime.fromtimestamp(now).isoformat(timespec="seconds")
    if phases.get("learn_parts"):
        kept = {"at": at, "learn": phases.get("learn"), "parts": dict(phases["learn_parts"])}
        if phases.get("learn_gamecal"):
            kept["gamecal"] = dict(phases["learn_gamecal"])
        if phases.get("learn_verdicts"):
            kept["verdicts"] = dict(phases["learn_verdicts"])
        state["last_learned"] = kept
    if phases.get("export_parts"):
        kept = {"at": at, "export": phases.get("export"), "parts": dict(phases["export_parts"])}
        if phases.get("export_two_leg"):
            kept["two_leg"] = dict(phases["export_two_leg"])
        state["last_exported"] = kept
    for key in ("last_learned", "last_exported"):
        if isinstance(state.get(key), dict):
            phases[key] = dict(state[key])


def _publish_phases(phases: dict, now: float) -> None:
    """LAST_SETTLE_PHASES, replaced whole: what this pass spent where."""
    LAST_SETTLE_PHASES.clear()
    LAST_SETTLE_PHASES.update(phases)
    LAST_SETTLE_PHASES["at"] = _dt.datetime.fromtimestamp(now).isoformat(timespec="seconds")


def _last_result_day(hconn, sport: str) -> _dt.date | None:
    """The newest day this sport has a stored FINAL for, or None.

    The database is the only honest witness to what has been ingested —
    the state file's `last_done` says the chores RAN, not that they
    covered every day, and trusting it is how an eight-day lid-closed
    stretch ended in a hand-typed `--from/--to` backfill."""
    try:
        r = hconn.execute(
            "SELECT MAX(period) FROM games WHERE sport=? "
            "AND home_score IS NOT NULL", (sport,)).fetchone()
        return _dt.date.fromisoformat(str(r[0])) if r and r[0] else None
    except Exception:                                         # noqa: BLE001
        return None


#: A FINISHED DAY'S BOX SCORES ARE READ ONCE MORE (28 December 2026). The leagues move a rebound, an assist or a shot
#: on the day after a game, and a day was read by the settle pass and the night after it and never again, so 31
#: parlay legs and 12 game report picks since 14 November were graded on a number the public box score no longer
#: shows (`ledger.resettle_mismatches` can only right a grade once the row on file moves). Each night now opens the
#: day before its first one again too, when its box scores have settled (sources/fetch.copy_is_early asks for the
#: copy once more), so a game costs one more request. Not college basketball: up to 150 box scores a night for three
#: such legs in seven weeks. Football's weekly file is read whole every night as it is.
CORRECTION_DAYS = {"nba": 1, "wnba": 1, "nhl": 1}
#: And this season's days from before that, newest first, this many a night until the season is through.
CORRECTION_BACK_DAYS = 5


def corrected_boxes(state: dict, hconn, sport: str, before: _dt.date, ingest, log=print,
                    per_night: int = CORRECTION_BACK_DAYS) -> int:
    """Read again, with the league's own ``ingest(iso_day)``, this season's days with a final from before
    ``before``, newest first and ``per_night`` at a time, each once: their box scores were read on their own night
    and not since (`CORRECTION_DAYS` covers the days from now on). ``state`` keeps the oldest day done
    ("box_corrections"). Returns the days read. Never raises."""
    if hconn is None or per_night <= 0:
        return 0
    done = state.setdefault("box_corrections", {})
    try:
        first = _season_start(sport, before).isoformat()
        edge = min(str(done.get(sport) or "9999"), before.isoformat())
        if edge < first:                                      # last season's mark
            edge = before.isoformat()
        days = [str(r[0]) for r in hconn.execute(
            "SELECT DISTINCT period FROM games WHERE sport=? AND home_score IS NOT NULL AND period>=? AND period<? "
            "ORDER BY period DESC LIMIT ?", (sport, first, edge, per_night)).fetchall()]
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  {sport} results: the season's older box scores could not be listed: {exc}")
        return 0
    read = 0
    for d in days:
        try:
            res = ingest(d) or {}
        except Exception as exc:                              # noqa: BLE001
            log(f"  ⚠️  {sport} results: {d}'s box scores read again and failed: {exc}")
            res = {}                                          # passed over, never asked for ever
        if any("scoreboard" in str(x) or "scores" in str(x) for x in res.get("skipped") or []):
            break                                             # the source is refusing: the day waits for tomorrow
        done[sport] = d
        read += 1
    if read:
        log(f"  {sport} results: {read} older day(s) read again for corrections, back to {done[sport]}")
    return read


def _catch_up_start(hconn, sport: str, yesterday: _dt.date) -> _dt.date:
    """Where this sport's results ingest resumes: GAP-AWARE, not fixed.

    From the sport's own last stored final (that day is re-read — its late
    games may have finished after the run that stored the early ones), so
    any stretch of downtime heals itself on the next pass, however long it
    was. The old one-week window remains only as the fallback when the DB
    cannot answer, and MAX_CATCH_UP_DAYS caps the reach either way."""
    floor = yesterday - _dt.timedelta(days=CATCH_UP_DAYS - 1)
    cap = yesterday - _dt.timedelta(days=MAX_CATCH_UP_DAYS - 1)
    last = _last_result_day(hconn, sport) if hconn is not None else None
    # …and a day further back where the league corrects its box scores (CORRECTION_DAYS).
    return max(min(last or floor, yesterday - _dt.timedelta(days=CORRECTION_DAYS.get(sport, 0))), cap)


def _season_start(sport: str, day: _dt.date) -> _dt.date:
    """The first day of the season window ``day`` falls in (engine/seasons):
    a night before it has nothing of this season to read. Hockey's night
    opens in September for a season that opens then (FINALS2), and without
    this floor each September night would walk the six weeks back to the
    last final in June, preseason day by preseason day."""
    from .seasons import season_of, window
    return _dt.date.fromisoformat(window(sport, season_of(sport, day.isoformat()))[0])


#: A PAST GAME WITH NO FINAL IS READ AGAIN (FINALS1, 2026-11-18). The Nuggets'
#: team page said 7-5 from the standings and 6-5 from the finals on file: their
#: game at Phoenix on 30 October, a late West Coast tip, had a row and no score,
#: and so did the Lakers at the Warriors that night and the Bruins at Anaheim on
#: 16 October. A league's night resumes from its newest day with a final
#: (`_catch_up_start`), and the settle pass files finals during the day for the
#: games bets ride on, so by the next night a later day already had finals and
#: the day with the late game was never read again. Now each night also reads
#: again, oldest first, the days of the last REREAD_WINDOW_DAYS before its own
#: start on which a stored game has no final: at most REREAD_DAYS_PER_NIGHT
#: days a league, and a day REREAD_TRIES times at most (a postponed game keeps
#: its row and never gets a score; it is not read for ever).
REREAD_WINDOW_DAYS = 60
REREAD_DAYS_PER_NIGHT = 4
REREAD_TRIES = 3


#: THE WNBA'S OLDER BOX SCORES, READ AGAIN WITH EVERY COLUMN (22 November 2026). The box-score reader kept
#: minutes, points, rebounds, assists and threes until it learned steals, blocks and turnovers (13 October) and
#: field goals, free throws and offensive rebounds (20 October), after the WNBA's season had ended, so every WNBA
#: player page showed four columns (MIN, PTS, REB, AST) where the NBA's show fifteen. RUN_NEXT 00i (step VH) read
#: 2026 again by hand; the night now reads each stored WNBA day with no field goals on file again (no steals, until
#: step AGA), newest first (the
#: season a reader opens first: oldest first, 2026 waited behind two older seasons, ten nights at forty a night),
#: WNBA_REFILL_DAYS_PER_NIGHT a night and each WNBA_REFILL_TRIES times at most, until none is left.
WNBA_REFILL_SEASONS = (2024, 2025, 2026)
WNBA_REFILL_DAYS_PER_NIGHT = 40
WNBA_REFILL_TRIES = 2


def wnba_days_short(hconn, seasons=WNBA_REFILL_SEASONS) -> list:
    """The stored WNBA days, newest first, whose player lines carry no field-goal tries (filed before the box kept
    them). FIELD GOALS, NOT STEALS (step AGA, 25 November 2026): the reader learned steals on 13 October and field
    goals on 20 October, and a day read again between the two kept its steals and never its shooting: A'ja Wilson's
    last game of the season (9 October) showed MIN, PTS, REB, AST, STL, BLK and TO and no FG, 3PT or FT. Field goals
    were the last columns learned, so a day without them is short of every later one."""
    if hconn is None or not seasons:
        return []
    marks = ",".join("?" * len(seasons))
    try:
        rows = hconn.execute(
            f"SELECT DISTINCT period FROM player_game_logs WHERE sport='wnba' AND season IN ({marks}) "
            f"AND period NOT IN (SELECT DISTINCT period FROM player_game_logs WHERE sport='wnba' AND market='fga') "
            f"ORDER BY period DESC", tuple(seasons)).fetchall()
    except Exception:                                         # noqa: BLE001
        return []
    return [str(r[0]) for r in rows if r and r[0]]


def wnba_box_refill(state: dict, hconn, ingest, log=print, per_night: int = WNBA_REFILL_DAYS_PER_NIGHT) -> int:
    """Read again, with ``ingest(iso_day)`` (espnhoops.ingest_day for the WNBA), the WNBA days whose lines lack the
    box score's later columns (wnba_days_short), at most ``per_night`` and each WNBA_REFILL_TRIES times; count each
    read in ``state`` ("wnba_box_refill"). Returns the days read."""
    tries = state.setdefault("wnba_box_refill", {})
    short = wnba_days_short(hconn)
    days = [d for d in short if int(tries.get(d, 0) or 0) < WNBA_REFILL_TRIES][:per_night]
    read = 0
    for d in days:
        tries[d] = int(tries.get(d, 0) or 0) + 1
        try:
            res = ingest(d) or {}
        except Exception as exc:                              # noqa: BLE001
            log(f"  ⚠️  wnba box scores: {d} read again and failed: {exc}")
            continue
        if any("scoreboard" in str(x) for x in res.get("skipped") or []):
            log(f"  ⚠️  wnba box scores: {res['skipped'][0]} (the rest wait for tomorrow night)")
            break
        read += 1
    if read:
        left = len([d for d in wnba_days_short(hconn) if int(tries.get(d, 0) or 0) < WNBA_REFILL_TRIES])
        log(f"  wnba box scores: {read} day(s) read again with every column"
            + (f", {left} left" if left else ", none left"))
    return read


# --- THE BASKETBALL HISTORY, ITS LEAGUES' OWN GAMES ONLY (step ABV, 22 November 2026) --------------------------------
#: Checking the live player pages on the Sunday: Caitlin Clark's 2026 season still counted the All-Star Game
#: ("IND/SPO") and exhibitions against "COOP" and Nigeria's national team; A'ja Wilson's every season since 2021 an
#: All-Star side (USA, WIL, CLA, SPO); Jalen Brunson's 2024-25 and 2023-24 the NBA's (STRIPES, KEN). The writer has
#: stored a pro league's game only when both sides are its clubs since 17 November (sources/espnhoops.ingest_day),
#: and the two commands that take out what it stored before (engine/hoopsexhibitions, engine/hoopspreseason; RUN_NEXT
#: 00j) waited to be typed on the box. The night runs them now.
HOOPS_CLEAN_LEAGUES = ("nba", "wnba")
#: A side that is no club of its league is an All-Star or exhibition side only while it has at most this many stored
#: games in all (an All-Star weekend's tournament plays three, a national team's tour one or two). One with more is a
#: club the division tables do not list yet (engine/divisions): it is said in the log and never removed.
EXHIBITION_MAX_GAMES = 6
#: How often the history is looked over again for such games: the writer refuses them, so after the first night
#: there should be none.
HOOPS_CLEAN_EVERY_DAYS = 7
#: The scoreboard days asked a night for stored preseason games (free ESPN requests), oldest season first; a season
#: whose every day answered is done and never asked again.
PRESEASON_DAYS_A_NIGHT = 40


def hoops_exhibitions_out(hconn, log=print, leagues=HOOPS_CLEAN_LEAGUES) -> int:
    """Take the stored All-Star and exhibition games out of the NBA's and the WNBA's history (engine/hoopsexhibitions),
    every game whose sides that are no club each have at most EXHIBITION_MAX_GAMES stored games. Returns the rows
    removed."""
    from . import hoopsexhibitions as _x
    removed = 0
    for league in leagues:
        rep = _x.found(hconn, league)
        if not rep["games"]:
            continue
        seen: dict = {}
        for g in rep["games"]:
            for side in g["sides"]:
                if not _x.is_club(league, side):
                    seen.setdefault(side, set()).add(g["game_id"])
        big = sorted(side for side, ids in seen.items() if len(ids) > EXHIBITION_MAX_GAMES)
        gone = [g for g in rep["games"] if not any(side in big for side in g["sides"])]
        if big:
            log(f"  ⚠️  {league} history: {', '.join(big)} is no {league.upper()} club in engine/divisions and has "
                f"more than {EXHIBITION_MAX_GAMES} stored games; left alone (a club to add there?)")
        if gone:
            n = _x.apply(hconn, league, {"games": gone})
            removed += n
            sides = sorted({side for g in gone for side in g["sides"] if not _x.is_club(league, side)})
            log(f"  {league} history: {len(gone)} All-Star or exhibition game(s) taken out, {n:,} row(s) "
                f"({', '.join(sides)[:160]})")
    return removed


def hoops_preseason_out(state: dict, hconn, log=print, load_for=None, per_night: int = PRESEASON_DAYS_A_NIGHT,
                        leagues=HOOPS_CLEAN_LEAGUES) -> int:
    """Move each stored season's preseason games to the preseason tables (engine/hoopspreseason), asking ESPN's
    scoreboard about at most ``per_night`` days a night, oldest season first; a season whose every day answered is
    kept in ``state`` ("hoops_preseason_done") and never asked again. Returns the games moved."""
    from . import hoopspreseason as _pre
    done = state.setdefault("hoops_preseason_done", {})
    asked = moved = 0
    for league in leagues:
        mine = done.setdefault(league, [])
        load = (load_for or _pre._scoreboard)(league)
        for season in _pre.stored_seasons(hconn, league):
            if season in mine:
                continue
            days = _pre.season_days(hconn, league, season)
            if asked and asked + len(days) > per_night:
                return moved                       # the rest wait for tomorrow night
            one = _pre.found_season(hconn, league, season, load)
            asked += one["asked"]
            if one["games"]:
                res = _pre.apply(hconn, league, one)
                moved += res["games"]
                log(f"  {league} history: {res['games']} preseason game(s) of {season} moved out of the season "
                    f"({res['lines']:,} stat line(s))")
            if one["unread"]:
                log(f"  ⚠️  {league} history: {len(one['unread'])} day(s) of {season} unread ({one['unread'][0]}); "
                    "asked again tomorrow night")
            else:
                mine.append(season)
    return moved


def days_without_final(hconn, sport: str, before: _dt.date, today: _dt.date, tries: dict) -> list:
    """The days, oldest first, before ``before`` and inside REREAD_WINDOW_DAYS
    of ``today``, on which a stored game of ``sport`` has no final; a day read
    REREAD_TRIES times already is left out, and REREAD_DAYS_PER_NIGHT at most.
    A league whose games are filed by week (the NFL's) has none."""
    if hconn is None:
        return []
    lo = (today - _dt.timedelta(days=REREAD_WINDOW_DAYS)).isoformat()
    try:
        rows = hconn.execute(
            "SELECT DISTINCT period FROM games WHERE sport=? AND home_score IS NULL "
            "AND period >= ? AND period < ? ORDER BY period", (sport, lo, before.isoformat())).fetchall()
    except Exception:                                         # noqa: BLE001
        return []
    out = []
    for (period,) in rows:
        try:
            d = _dt.date.fromisoformat(str(period)[:10])
        except ValueError:
            continue
        if int(tries.get(f"{sport}:{d.isoformat()}", 0) or 0) >= REREAD_TRIES:
            continue
        out.append(d)
        if len(out) >= REREAD_DAYS_PER_NIGHT:
            break
    return out


def reread_days_without_final(state: dict, hconn, sport: str, before: _dt.date, today: _dt.date,
                              ingest, log=print, owed=()) -> int:
    """Read again each day `days_without_final` names, with the league's own
    ``ingest(iso_day)``, and each day in ``owed`` (the league's own schedule
    says a game there finished and none is on file: nhldata.days_owed), on
    the same terms: inside the window, before the night's start, a few a
    night, each a few times at most; count each read in ``state``
    ("final_rereads", days out of the window forgotten). Returns the games the
    reads stored."""
    tries = state.setdefault("final_rereads", {})
    lo = (today - _dt.timedelta(days=REREAD_WINDOW_DAYS)).isoformat()
    for k in [k for k in tries if k.split(":", 1)[-1] < lo]:
        tries.pop(k, None)
    days = days_without_final(hconn, sport, before, today, tries)
    for raw in owed or ():
        try:
            d = _dt.date.fromisoformat(str(raw)[:10])
        except ValueError:
            continue
        if (lo <= d.isoformat() < before.isoformat() and d not in days
                and int(tries.get(f"{sport}:{d.isoformat()}", 0) or 0) < REREAD_TRIES):
            days.append(d)
    days = sorted(days)[:REREAD_DAYS_PER_NIGHT]
    got = 0
    for d in days:
        key = f"{sport}:{d.isoformat()}"
        tries[key] = int(tries.get(key, 0) or 0) + 1
        try:
            res = ingest(d.isoformat()) or {}
        except Exception as exc:                              # noqa: BLE001
            log(f"  ⚠️  {sport} results: {d} read again (a game there had no final) and failed: {exc}")
            continue
        got += int(res.get("games") or 0)
    if days:
        log(f"  {sport} results: read again {', '.join(d.isoformat() for d in days)} (a game there had no "
            f"final): {got} game(s)")
    return got


#: How long a weekly fitter may run before it is cut off. The deep refit
#: was measured in minutes per season on the droplet; an hour is room,
#: not a target, and a job that needs more than that is a job to split.
WEEKLY_JOB_TIMEOUT_S = 3600

#: THE UPDATER WAITS FOR A WEEKLY JOB (deploy/autoupdate.py RESTART_PENDING,
#: 2026-11-04). A restart kills every weekly child in the unit, so the box's
#: updater now holds a restart while one runs and leaves this note; while it
#: is fresh no new long weekly job (HOLDABLE) starts here (`_hold`), so the
#: wait ends when the running job does, and `launch_held` starts what was
#: held the moment the restart lands. Past the TTL the note is an updater
#: that died, and jobs start as before.
RESTART_PENDING_NAME = "restart_pending.json"
RESTART_PENDING_TTL_S = 80 * 60

#: AND WHILE IT WAITS FOR THE SWEEP (2026-11-10). The updater leaves a second
#: note while the board sweep in progress finishes (deploy/autoupdate.py
#: RESTART_WANT, which launch.py `_restart_wanted` reads to start no new
#: sweep), and only the first note was read here. At 00:20:49 on 10 November
#: the day's chores started the deep refit, the bug scan and the referees'
#: fit inside a wait for the sweep; when the sweep ended the updater found
#: the refit running and waited for it instead, up to WEEKLY_WAIT_MAX_S, an
#: hour for code that was due within minutes. Either note holds the long
#: jobs now (HOLDABLE). Past launch.py's RESTART_WANT_TTL_S the sweep's note
#: is an updater that died, as the sweeps themselves read it.
RESTART_WANT_NAME = "restart_wanted.json"
RESTART_WANT_TTL_S = 50 * 60


def updater_waiting(now: float | None = None) -> str:
    """The commit the box's updater holds a restart for, while a weekly job
    finishes (RESTART_PENDING_NAME) or the board sweep in progress does
    (RESTART_WANT_NAME), or "": no note, an unreadable one, or one past its
    TTL. Never raises."""
    import time as _time
    now = _time.time() if now is None else now
    for name, ttl in ((RESTART_PENDING_NAME, RESTART_PENDING_TTL_S),
                      (RESTART_WANT_NAME, RESTART_WANT_TTL_S)):
        try:
            d = json.loads((_child_dir() / name).read_text(encoding="utf-8"))
            commit = str(d.get("commit") or "").strip()
            since = float(d.get("since") or 0)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
        if commit and now - since <= ttl:
            return commit
    return ""


#: ONE OF THE TWO AT A TIME (2026-11-06). The Lab and the deep refit each
#: want the box's one CPU for most of an hour, and each stops itself on its
#: own clock (50 minutes). On 6 November the Lab started at 00:20, the refit
#: at 00:42, board learning at 00:58 and the bug scan at 01:31: niced jobs
#: and the boards on one vCPU, each with a fraction of the machine, and the
#: refit spent its 45 minutes inside the NFL's recency dial without a market
#: kept, where on a machine to itself the dial takes about five (77 seconds
#: a market, timed on a copy of the NFL's 2022-26 logs). Now whichever of the
#: two would start second is held (`_hold`) and started by `launch_held` the
#: cycle after the other ends, the same day.
HEAVY_WEEKLY = {"deep": "engine.deepfit", "lab": "engine.lab"}


def heavy_running(but: str = "") -> str:
    """The module of the heavy weekly job (HEAVY_WEEKLY) running now, other
    than ``but``'s, or "": a child this process started and has not reaped,
    or one an earlier process left a live pid file for. Never raises."""
    for job, module in HEAVY_WEEKLY.items():
        if job == but:
            continue
        try:
            c = _CHILDREN.get(module)
            if c is not None and c["proc"].poll() is None:
                return module
            kept = _read_pid_file(module)
            if kept and _pid_runs(kept["pid"], module):
                return module
        except Exception:  # noqa: BLE001
            continue
    return ""


#: THE JOBS HELD WHILE THE UPDATER WAITS (`_hold`, `launch_held`): each with
#: the mark its day's attempt is recorded under and its name in the log. They
#: are the weekly children that can run for many minutes, each of which
#: would hold the restart for as long as it ran: the deep refit and the Lab
#: (each up to its fifty minutes; the refit's Wednesday scouts start with
#: it), the inventions' re-measure (76 minutes on 5 November), the backup
#: (25 that day); and the referees' fit, 56 seconds on 10 November but three
#: seasons of play-by-play to fetch again once its copies are a day old.
#: Board learning, on the settle pass's own three-hour clock, is put off
#: instead to the next pass that learns, its clock not reset (92 minutes in
#: when a restart killed it on 4 November). The bug scan, 1 to 3 seconds on
#: 9 and 10 November, starts as before.
HOLDABLE = {"deep": ("deep_attempted", "deep refit"),
            "lab": ("lab_attempted", "the Lab"),
            "inventions": ("inventions_attempted", "the inventions' re-measure"),
            "backup": ("last_backup", "the backup"),
            "refs": ("nflrefs_attempted", "the referees' fit")}


def _hold(state: dict, state_path, job: str, today: _dt.date, log, behind: str = "") -> None:
    """Hold ``job`` (a HOLDABLE key) for `launch_held`: its day's attempt is
    not spent, so it starts once the restart lands, or once the other heavy
    job (``behind``) ends, rather than on its next day."""
    held = dict(state.get("held") or {})
    held[job] = today.isoformat()
    state["held"] = held
    _save_state(state_path, state)
    name = HOLDABLE.get(job, (None, job))[1]
    if behind:
        other = "the Lab" if behind == HEAVY_WEEKLY["lab"] else "the deep refit"
        log(f"  {name}: held — {other} is running, and the two never share the box's one CPU; "
            f"it starts the cycle after {other} ends")
        return
    log(f"  {name}: held — the box's updater restarts into new code once the sweep or "
        f"weekly job in progress ends; it starts right after")


def launch_held(state_path=None, today: _dt.date | None = None, log=print,
                deep=None, deep_next=None, lab_run=None,
                inventions_run=None, backup_run=None, refs_run=None) -> list[str]:
    """Start the weekly jobs `_hold` kept back, once the updater has stopped
    waiting: the same day's only (a later day's own schedule takes it), each
    once, its attempt marked first as the chores mark it. Every cycle, from
    `run_if_due`. The runners are injectable for tests; a job held without
    one stays held in a sandbox, and the backup is only ever the real state
    file's, as in the chores. Never raises."""
    out: list[str] = []
    from . import modelstate
    sandbox = bool(os.environ.get(modelstate.ENV_VAR))
    if sandbox and not (deep or deep_next or lab_run or inventions_run or backup_run or refs_run):
        return out                     # a sandbox never starts a real fitter
    try:
        if updater_waiting():
            return out
        state_path = state_path or STATE_PATH
        today = today or _dt.date.today()
        state = _load_state(state_path)
        held = dict(state.get("held") or {})
        if not held:
            return out
        day = today.isoformat()
        wednesday = today.weekday() == 2
        given = {"deep": deep if wednesday else deep_next, "lab": lab_run,
                 "inventions": inventions_run, "backup": backup_run, "refs": refs_run}
        real = {"deep": _run_deep_refit if wednesday else _continue_deep_refit, "lab": _run_lab,
                "inventions": _run_inventions, "refs": _run_nflrefs,
                "backup": ((lambda lg: _spawn_module("engine.backupzip", lg, (day,)))
                           if Path(state_path) == Path(STATE_PATH) else None)}
        start = []
        still = {}
        # One heavy job at a time (HEAVY_WEEKLY): none starts while the
        # other runs, and of two held at once only the first starts now.
        # The others never waited for the heavy ones, and do not now.
        busy = heavy_running()
        for job, when in held.items():
            key = HOLDABLE.get(job, (None,))[0]
            if key is None or when != day or state.get(key) == day:
                continue
            runner = given[job] or (None if sandbox else real[job])
            if runner is None or (job in HEAVY_WEEKLY and (busy or any(j in HEAVY_WEEKLY for j, _ in start))):
                still[job] = when
                continue
            state[key] = day
            start.append((job, runner))
        state["held"] = still
        _save_state(state_path, state)
        for job, runner in start:
            for line in runner(log):
                out.append(line)
                log(f"  {line}")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  held weekly jobs not started: {exc}")
    return out

#: The weekly children this process has started and not yet reaped:
#: ``{module: {"proc", "started", "log"}}``. Module-level on purpose —
#: the refresh loop calls `run_if_due` every cycle, and the reaping has
#: to see the children an earlier cycle spawned.
_CHILDREN: dict = {}


def _child_log_path(module: str) -> Path:
    return ROOT / "data" / "cache" / f"weekly_{module.rsplit('.', 1)[-1]}.log"


# THE CHILDREN ON DISK TOO (2026-10-04). The chores now run in a short-lived
# child of the server (launch.py's lanes), so the process that spawns a
# fitter has usually exited by the next cycle, and `_CHILDREN` with it. A
# pid file per job carries "still running — not started again" and the
# one-hour ceiling across processes.
def _child_dir() -> Path:
    return ROOT / "data" / "cache"


def _child_pid_path(module: str) -> Path:
    return _child_dir() / f"weekly_{module.rsplit('.', 1)[-1]}.pid"


# THE OUTCOMES WHERE THEY CAN BE READ (2026-11-03). The Lab's page sat five
# weeks old because its run was cut off or killed every night, and the only
# record of that was a line in the journal and a log under data/cache —
# both on the box, both needing someone at a keyboard. Each weekly job's
# latest outcome is kept here and published in heartbeat.json
# (launch._write_heartbeat): when it started, when it ended, how long, its
# exit, whether it was cut off, and its last line, scrubbed.
def _jobs_path() -> Path:
    return _child_dir() / "weekly_jobs.json"


#: Secrets as they appear in a log line: a query string (the odds key
#: travels in its URLs), a bearer header, an address.
_SECRET_RE = re.compile(r"(?i)\b(api[_-]?key|apikey|access[_-]?token|token|secret|password|passwd|key)=([^&\s'\"]+)")
_BEARER_RE = re.compile(r"(?i)\bbearer\s+[\w.~+/-]+=*")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def scrub_public(text, limit: int = 200) -> str:
    """A line fit for a PUBLIC file: no query-string secrets, no bearer
    tokens, no email addresses (bugscan mails), and no longer than
    ``limit``."""
    s = str(text or "")
    s = _SECRET_RE.sub(lambda m: f"{m.group(1)}=…", s)
    s = _BEARER_RE.sub("Bearer …", s)
    s = _EMAIL_RE.sub("…@…", s)
    return s[:limit]


def _iso(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts).isoformat(timespec="seconds")


def _record_job(module: str, **fields) -> None:
    """Merge ``fields`` into the job's entry in weekly_jobs.json. A status
    file, so a lost race between two writers costs one update, never the
    file; never raises."""
    try:
        p = _jobs_path()
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            d = {}
        entry = dict(d.get(module) or {})
        entry.update({k: (scrub_public(v) if isinstance(v, str) else v) for k, v in fields.items()})
        d[module] = entry
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d, sort_keys=True), encoding="utf-8")
        os.replace(tmp, p)
    except Exception:  # noqa: BLE001
        pass


def weekly_jobs_status() -> dict:
    """Every weekly job's latest outcome, as `_record_job` kept it."""
    try:
        d = json.loads(_jobs_path().read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _last_line(lines) -> str:
    return scrub_public(lines[-1].strip()) if lines else ""


def _log_tail(module: str, n: int = 12) -> list[str]:
    """The last ``n`` non-blank lines of a weekly job's log."""
    try:
        return [ln for ln in (_child_dir() / f"weekly_{module.rsplit('.', 1)[-1]}.log")
                .read_text(encoding="utf-8").splitlines() if ln.strip()][-n:]
    except OSError:
        return []


def _pid_runs(pid: int, module: str) -> bool:
    """Is ``pid`` alive and still this module (not a reused pid)?"""
    try:
        cmd = Path(f"/proc/{int(pid)}/cmdline").read_bytes().replace(b"\0", b" ").decode("utf-8", "replace")
        return module in cmd
    except OSError:
        if not Path("/proc").is_dir():
            try:
                os.kill(int(pid), 0)
                return True
            except OSError:
                return False
        return False


def _read_pid_file(module: str) -> dict | None:
    try:
        d = json.loads(_child_pid_path(module).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and d.get("pid") else None
    except (OSError, ValueError):
        return None


#: THE SMALL WEEKLY MEASUREMENTS TAKE TURNS, BEHIND THE REFIT (30 December 2026). They start with the deep refit on
#: Wednesday, and all nine started within six seconds on the box's one CPU: on 23 December the eight ran 1 to 29 minutes
#: beside it, inside the fifty it stops itself after, and on the 29th that round still owed college football, the NBA and
#: the NFL's props; on the 30th the load read 12. Now one that would start beside the refit, the Lab or another of the
#: eight waits in WAITING_NAME, and `launch_waiting` starts the first in line, each cycle, once none of those runs.
SCOUTS = ("engine.scouthist", "engine.posspread", "engine.cfb.lineup", "engine.basefit", "engine.qblean",
          "engine.chemfit", "engine.nhlattempts", "engine.nhlmatchups")
WAITING_NAME = "weekly_waiting.json"


def _waiting() -> list[str]:
    """The measurements in line, first first. An unreadable file is an empty line."""
    try:
        d = json.loads((_child_dir() / WAITING_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [m for m in d if m in SCOUTS] if isinstance(d, list) else []


def _keep_waiting(line: list[str]) -> None:
    p = _child_dir() / WAITING_NAME
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(line), encoding="utf-8")
    os.replace(tmp, p)


def _runs(module: str) -> bool:
    c = _CHILDREN.get(module)
    if c is not None and c["proc"].poll() is None:
        return True
    kept = _read_pid_file(module)
    return bool(kept and _pid_runs(kept["pid"], module))


def _ahead_of(module: str) -> str:
    """What one of SCOUTS waits for now: a heavy job (HEAVY_WEEKLY) or another of the eight, or ""."""
    return heavy_running() or next((m for m in SCOUTS if m != module and _runs(m)), "")


def launch_waiting(log=print) -> list[str]:
    """Start the first measurement in line (SCOUTS) once nothing it waits for runs; none into a restart
    (`updater_waiting`), which would kill it. Every cycle, from `run_if_due`. Never raises."""
    out: list[str] = []
    try:
        line = _waiting()
        if not line or updater_waiting() or _ahead_of(line[0]):
            return out
        out = _spawn_module(line[0], log)
        if not any(x.startswith("⚠️") for x in out):      # could not start: it keeps its place
            _keep_waiting(line[1:])
        for x in out:
            log(f"  {x}")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  the weekly measurements in line not looked at: {exc}")
    return out


def _spawn_module(module: str, log, args: tuple = ()) -> list[str]:
    """Start ``python3 -m module`` as a niced, DETACHED child.

    Detached, and that word is the fix. The first version of this ran the
    child with `subprocess.run` and waited — and the refresh loop calls
    the daily chores BEFORE it rebuilds a single board, so on the
    fitters' day every board on the site stood still until the refit
    and then the lab had finished, up to an hour each. A weekly job that
    freezes the day's boards is the outage in a different coat. Now the
    child is started and left; its output goes to a log file under
    data/cache; and `reap_children` — called every cycle — logs its exit
    when it lands, and cuts it off past WEEKLY_JOB_TIMEOUT_S.

    Everything the child loads is freed when it exits, and if the box
    cannot afford the job it is the child the OOM killer takes; the
    unit's OOMPolicy=continue is what lets the server survive that.
    Never raises: a fitter that cannot start is a logged line.
    """
    import subprocess
    import sys
    import time as _time
    if module in _CHILDREN:
        return [f"{module}: still running from an earlier cycle — not started again"]
    kept = _read_pid_file(module)
    if kept and _pid_runs(kept["pid"], module):
        return [f"{module}: still running from an earlier cycle (pid {kept['pid']}) — not started again"]
    ahead = _ahead_of(module) if module in SCOUTS else ""
    if ahead:
        try:
            line = _waiting()
            if module not in line:
                _keep_waiting(line + [module])
            return [f"{module}: waits its turn behind {ahead}"]
        except OSError as exc:                                 # no line to stand in: it starts now, as it did
            log(f"  ⚠️  {module}: no place in line ({exc})")
    # -u: a child the kernel kills keeps its last lines in its log (a
    # buffered one left weekly_lab.log empty on the box, 2026-10-07).
    cmd = [sys.executable, "-u", "-m", module, *args]
    # Niced, and first in line for the OOM killer (engine/childproc).
    from .childproc import below_server
    nicer = below_server()
    path = _child_log_path(module)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fh = open(path, "w", encoding="utf-8")
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT,
                                preexec_fn=nicer, start_new_session=True)
    except Exception as exc:  # noqa: BLE001
        return [f"⚠️  {module}: could not start — {exc}"]
    _CHILDREN[module] = {"proc": proc, "started": _time.time(), "log": path, "fh": fh}
    try:
        _child_pid_path(module).write_text(json.dumps({"pid": proc.pid, "module": module,
                                                       "started": _time.time()}), encoding="utf-8")
    except OSError:
        pass
    _record_job(module, started=_iso(_time.time()), running=True, ended=None, minutes=None,
                exit=None, cut_off=False, last="")
    return [f"{module}: started in the background (pid {proc.pid}), "
            f"output in {path.relative_to(ROOT)}"]


def _last_word(path, started: float, now: float) -> float:
    """When a finished weekly job ended: its log's last write, or ``now``
    when that cannot be read or falls outside the run.

    ITS LAST WORD, NOT OUR NOTICE (2026-11-07). The heartbeat said the
    refit of 7 November ran 107 minutes on a 50-minute budget, and the bug
    scan, which reads a few logs, 38: an end was the moment a chores cycle
    noticed the job gone, a cycle later, or after the restart the updater
    makes once a weekly job ends, the next process's first look. The log
    is written as the job speaks (python -u) and by nothing after it."""
    try:
        said = Path(path).stat().st_mtime
        if started <= said <= now:
            return said
    except OSError:
        pass
    return now


def reap_children(log=print, now: float | None = None) -> list[str]:
    """Log every weekly child that has finished since the last cycle, and
    cut off any that has run past its ceiling. Called every cycle."""
    import time as _time
    now = _time.time() if now is None else now
    out = []
    for module, c in list(_CHILDREN.items()):
        proc = c["proc"]
        code = proc.poll()
        cut = False
        if code is None and now - c["started"] > WEEKLY_JOB_TIMEOUT_S:
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
            code = proc.wait() if hasattr(proc, "wait") else -9
            cut = True
            out.append(f"⚠️  {module}: cut off after {WEEKLY_JOB_TIMEOUT_S}s")
        if code is None:
            continue
        try:
            c["fh"].close()
        except Exception:  # noqa: BLE001
            pass
        try:
            tail = [ln for ln in c["log"].read_text(encoding="utf-8").splitlines()
                    if ln.strip()][-12:]
        except Exception:  # noqa: BLE001
            tail = []
        end = now if cut else _last_word(c["log"], c["started"], now)
        mins = (end - c["started"]) / 60.0
        out.append(f"{module}: finished in {mins:.0f} min with exit {code}"
                   + ("" if code == 0 else " ⚠️"))
        out.extend(f"  {ln}" for ln in tail)
        _record_job(module, running=False, ended=_iso(end), minutes=round(mins),
                    exit=code, cut_off=cut, last=_last_line(tail))
        del _CHILDREN[module]
        try:
            _child_pid_path(module).unlink()
        except OSError:
            pass
    out.extend(_reap_pid_files(now))
    for line in out:
        log(f"  {line}")
    return out


def reap_weekly(log=print, now: float | None = None) -> list[str]:
    """THE WEEKLY FITTERS' HOUR, KEPT WHILE THE CHORES REST (2026-12-20).
    ``reap_children`` is called from ``run_if_due`` — inside the daily
    lane — so the ceiling above was only enforced while that lane ran. On
    20 December the lane was killed at its own time limit and rested
    (launch.CHORE_REST_S), and the deep refit it had started at 04:09 was
    still going at 06:20: 131 minutes on a fifty-minute budget under an
    hour's ceiling, on a one-processor box, with load 4.9 and the site
    answering a 404 in fourteen seconds. The lane's killpg takes its own
    process group and leaves the fitters "to their own ceiling", and the
    in-memory ``_CHILDREN`` goes with the killed lane process, so the pid
    files on disk are all that is left to read. The board loop calls this
    every cycle (launch.py, beside `_kick_chores`), whatever the lane is
    doing. Logs what it reaped; never raises."""
    import time as _time
    out = _reap_pid_files(_time.time() if now is None else now)
    for line in out:
        log(f"  {line}")
    return out


def _reap_pid_files(now: float) -> list[str]:
    """The jobs an earlier, since-exited process started: log the ones that
    finished, cut off the ones past WEEKLY_JOB_TIMEOUT_S."""
    import signal
    out = []
    for pf in sorted(_child_dir().glob("weekly_*.pid")):
        try:
            d = json.loads(pf.read_text(encoding="utf-8"))
            module, pid, started = d["module"], int(d["pid"]), float(d["started"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if module in _CHILDREN:
            continue
        if _pid_runs(pid, module):
            if now - started <= WEEKLY_JOB_TIMEOUT_S:
                continue
            try:
                os.killpg(pid, signal.SIGKILL)        # its own session: pgid == pid
            except OSError:
                pass
            out.append(f"⚠️  {module}: cut off after {WEEKLY_JOB_TIMEOUT_S}s")
            # The last line is where the hour ran out (the Lab names the
            # sport it was replaying; python -u keeps it on disk).
            _record_job(module, running=False, ended=_iso(now), minutes=round((now - started) / 60.0),
                        exit=None, cut_off=True, last=_last_line(_log_tail(module)))
        else:
            tail = _log_tail(module)
            end = _last_word(_child_dir() / f"weekly_{module.rsplit('.', 1)[-1]}.log", started, now)
            out.append(f"{module}: finished in about {(end - started) / 60.0:.0f} min")
            out.extend(f"  {ln}" for ln in tail)
            # No exit code: an earlier process was its parent. The last
            # line says how it ended — the job's own summary, or the step
            # it was on when the kernel stopped it.
            _record_job(module, running=False, ended=_iso(end), minutes=round((end - started) / 60.0),
                        exit=None, cut_off=False, last=_last_line(tail))
        try:
            pf.unlink()
        except OSError:
            pass
    return out


# THE CHARTS DO NOT WAIT FOR TOMORROW (Ethan, 2026-10-13: "Also the
# charts aren't working for any players"). The carry and route charts'
# tables are filled by reads inside the daily chores, which run once a
# calendar day; the box had already run that day's when the charts'
# code landed, so every player's chart was empty until the next day's.
# Every cycle after the day's chores now asks engine/chartfill whether a
# chart table is EMPTY for a season the box has played — a few indexed
# lookups — and when one is, starts the fill as a detached child. Empty,
# not behind: a table a game behind is the nightly's, which reads the
# play-by-play while a finished game has no chart.
#: How long after starting a fill it may start another while a table is
#: still empty: a failed read (GitHub down, a file not yet published) is
#: tried again, but not every cycle.
CHART_FILL_EVERY_S = 2 * 3600
#: When the last fill started, and what it was for.
CHART_FILL_STATE = ROOT / "data" / "cache" / "chartfill.json"


def fill_charts_if_owed(log=print, today: _dt.date | None = None, now: float | None = None,
                        conn=None, state_path: Path | None = None, spawn=None) -> list[str]:
    """Start `engine.chartfill` when a chart table is empty for a season
    this box has played (`chartfill.owed`), at most once every
    CHART_FILL_EVERY_S. Returns the lines it logged; never raises.

    ``spawn`` is injectable for tests. Without it, inside a sandbox (the
    suite sets engine.modelstate's directory, which production never
    does) nothing is asked and nothing starts — the `_run_board_learning`
    rule: no test ever starts a real child."""
    import time as _time
    from . import modelstate
    if spawn is None:
        if os.environ.get(modelstate.ENV_VAR):
            return []
        spawn = _spawn_module
    now = _time.time() if now is None else now
    state_path = Path(state_path or CHART_FILL_STATE)
    mine = conn is None
    try:
        from . import chartfill
        if mine:
            from . import db
            conn = db.connect()
        want = chartfill.owed(conn, today or _dt.date.today())
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  chart check skipped: {exc}")
        return []
    finally:
        if mine and conn is not None:
            try:
                conn.close()
            except Exception:                                 # noqa: BLE001
                pass
    if not want:
        return []
    try:
        last = float(json.loads(state_path.read_text(encoding="utf-8")).get("started"))
    except (OSError, ValueError, TypeError, AttributeError):
        last = None                                           # never started here
    if last is not None and now - last < CHART_FILL_EVERY_S:
        return []
    out = [f"charts: {chartfill.named(want)} empty — filling now, not with tomorrow's chores"]
    out += spawn("engine.chartfill", log)
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"started": now, "owed": [list(w) for w in want]}),
                              encoding="utf-8")
    except OSError:
        pass
    for line in out:
        log(f"  {line}")
    return out


#: How often the Most Likely board's own corrections may refit (engine/boardlearn).
BOARDLEARN_EVERY_S = 3 * 3600


def _run_board_learning(lconn, hconn, log) -> list[str]:
    """engine/boardlearn, as a niced detached child on the box. Inside a
    sandbox (the suite sets engine.modelstate's directory, which production
    never does) it runs inline, so a test sees its result and no test ever
    starts a real child."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        from . import boardlearn
        boardlearn.refresh(lconn, hconn, log=log)
        return []
    return _spawn_module("engine.boardlearn", log, args=("--auto",))


def _run_deep_refit(log) -> list[str]:
    """The Wednesday deep fitters, out of process and detached.
    Injectable for tests, which must never spawn the real fitters.
    The refit starts now; the eight beside it take turns behind it (SCOUTS).

    engine.qblean rides along too (step ABZ, 2026-11-22): each quarterback's career split between wide
    receivers, tight ends and backs, which a quarterback change on the next NFL build reads.

    engine.scouthist rides along (2026-10-04): it replays the scout's
    football flags over every stored season and saves the ones proven in
    both halves, which the Most Likely board reads on its next build — so
    the history behind a "first game back" correction re-measures itself
    as seasons are added, with nobody pasting it."""
    return (_spawn_module("engine.deepfit", log) + _spawn_module("engine.scouthist", log)
            + _spawn_module("engine.posspread", log) + _spawn_module("engine.cfb.lineup", log)
            # Each league's ordinary game for the Record (engine/basefit, step AIL): how often a key player beats
            # the average of the player's previous games, which every league's reads are graded against.
            + _spawn_module("engine.basefit", log)
            # A new starter's own lean between his targets (engine/qblean, step ABZ): each quarterback's career
            # split, off the play-by-play, kept for the NFL build's quarterback changes.
            + _spawn_module("engine.qblean", log)
            # …and the chemistry measurement itself (engine/chemfit, step ACL): its last line, every test's verdict,
            # is the job's last word on the heartbeat. Nothing it says changes a number by itself.
            + _spawn_module("engine.chemfit", log)
            # Hockey's shots on goal off every attempt (engine/nhlattempts): the week's verdict, which the NHL board
            # reads only once it says adopted.
            + _spawn_module("engine.nhlattempts", log)
            # Hockey's line matchups off the kept shift charts (engine/nhlmatchups): measured, nothing changed by it.
            + _spawn_module("engine.nhlmatchups", log))


def _continue_deep_refit(log) -> list[str]:
    """The round's next run on a day that is not Wednesday: the deep
    fitters alone, out of process. The scouts beside them on Wednesday are
    weekly and stay there. Injectable for tests, like _run_deep_refit."""
    return _spawn_module("engine.deepfit", log)


def _deep_due(state_path, today) -> bool:
    """Does this week's deep round still owe a run (engine/deepfit.due)?
    Its state sits beside the chores' own, so a test's state path never
    reads the box's round. Never raises: a question about a weekly job must
    not cost the chores."""
    try:
        from . import deepfit
        return deepfit.due(Path(state_path or STATE_PATH).parent / "deepfit_state.json", today)
    except Exception as exc:  # noqa: BLE001
        print(f"  ⚠️  deep refit round unreadable ({type(exc).__name__}: {exc}) — waiting for Wednesday")
        return False


def _run_lab(log) -> list[str]:
    """The weekly backtest lab, out of process and detached. Never in the
    suite's sandbox (it sets engine.modelstate's directory, which
    production never does), like the inventions and the bug scan: a real
    Lab run started by a test replayed every sport in the checkout and
    wrote its sealed page there, and while it ran, the chores held the deep
    refit behind it (HEAVY_WEEKLY) in whichever test came next."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return ["engine.lab: not started in the sandbox"]
    return _spawn_module("engine.lab", log, args=("--auto",))


def _run_inventions(log) -> list[str]:
    """The inventions' weekly re-measure (engine/inventionfit), out of
    process and detached. Never inside the suite's sandbox (it sets
    engine.modelstate's directory, which production never does): the
    measurements read the real stores, and today's date in a test is
    whatever day the suite happens to run on."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return ["engine.inventionfit: not started in the sandbox"]
    return _spawn_module("engine.inventionfit", log)


#: The inventions jobs (engine/inventionfit) that measure the Sim Games' maps.
SIM_MAP_JOBS = ("zones", "rinkmap")


def _sim_maps_unmeasured() -> bool:
    """Whether a Sim Games map has never been measured: basketball's defence by zone in either league or hockey's
    defence map (their gate words read "unmeasured"). Never raises: a misread starts nothing."""
    try:
        from . import courtfit as CF, rinkfit as RF
        return any(CF.gate_word(lg) == "unmeasured" for lg in ("nba", "cbb")) or RF.gate_word() == "unmeasured"
    except Exception:  # noqa: BLE001
        return False


def _run_sim_maps(log) -> list[str]:
    """The Sim Games' maps measured alone (engine/inventionfit --only), out of process and detached; never inside
    the suite's sandbox."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return ["engine.inventionfit (the Sim Games maps): not started in the sandbox"]
    return _spawn_module("engine.inventionfit", log, args=("--only", ",".join(SIM_MAP_JOBS)))


def maybe_sim_maps(state: dict, state_path: Path, today: _dt.date, log) -> bool:
    """THE SIM GAMES' MAPS, MEASURED FIRST ANY DAY (2026-12-07). Basketball's defence by zone (engine/courtfit) and
    hockey's defence map (engine/rinkfit) are measured by the Thursday job, last in its list, and on 3 December its
    hour ran out before them: four days later every sim still read "unmeasured". While a map has never been measured
    it is measured alone on any other day, once a day, never beside a heavy weekly job (HEAVY_WEEKLY) and never into
    a restart; Thursdays the weekly job takes it first (engine/inventionfit: EACH ONE IN ITS TURN).

    ANY CYCLE OF THE DAY (8 December 2026). It was asked only inside the day's chores, so a morning whose chores met
    the updater waiting on a restart (a day of pushes) or a heavy job running let the day go by, and on the 8th the
    maps still read "unmeasured" with the job never started. It is asked again every cycle once the chores are done,
    and starts the first time nothing stands in its way. True when it started the job."""
    if (today.weekday() == 3 or state.get("simmaps_attempted") == today.isoformat()
            or updater_waiting() or heavy_running() or not _sim_maps_unmeasured()):
        return False
    state["simmaps_attempted"] = today.isoformat()
    _save_state(state_path, state)
    try:
        for line in _run_sim_maps(log):
            log(f"  {line}")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  Sim Games maps measure skipped: {exc}")
    return True


#: The box's local hours (Eastern) a behind round's second run may start in: after the morning's sim lane, before the
#: evening's games, when the boards rebuild off the afternoon's odds and the niced refit takes what they leave.
DEEP_CATCHUP_HOURS = (10, 16)


def _deep_behind(state_path, today) -> bool:
    """Is this week's deep round far enough behind for a second run today (engine/deepfit.behind)? Never raises."""
    try:
        from . import deepfit
        return deepfit.behind(Path(state_path or STATE_PATH).parent / "deepfit_state.json", today)
    except Exception:  # noqa: BLE001
        return False


def maybe_deep_catchup(state: dict, state_path: Path, today: _dt.date, log, hour: int | None = None) -> bool:
    """A SECOND RUN FOR A ROUND BEHIND (8 December 2026; Ethan: the scheduled jobs "say some shit didn't run ... but it
    didn't fix it"). The deep refit's round gets one fifty-minute run a night, and the round of 2 December still owed
    five sports six days on (engine/deepfit.CATCHUP_AFTER_DAYS). Once the night's own run has been started, a round
    that far behind is given one more run that day, in DEEP_CATCHUP_HOURS, niced like the first; never into a
    restart and never beside a heavy weekly job (the night's own run still going is one). Asked every cycle once the
    chores are done, like the Sim Games' maps. True when it started the run."""
    hour = _dt.datetime.now().hour if hour is None else hour
    lo, hi = DEEP_CATCHUP_HOURS
    if (not lo <= hour < hi or state.get("deep_attempted") != today.isoformat()
            or state.get("deep_catchup") == today.isoformat() or updater_waiting() or heavy_running()
            or not _deep_behind(state_path, today)):
        return False
    state["deep_catchup"] = today.isoformat()
    _save_state(state_path, state)
    try:
        for ln in _continue_deep_refit(log):
            log(f"  {ln}")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  deep refit (a behind round's second run) skipped: {exc}")
    return True


def _run_bugscan(log) -> list[str]:
    """The day's bug scan (engine/bugscan --mail), out of process: the owner
    gets a mail only when something is broken. Never in the suite's sandbox."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return ["engine.bugscan: not started in the sandbox"]
    return _spawn_module("engine.bugscan", log, args=("--mail",))


def _run_push(log) -> None:
    """Push alerts owed now (engine/pushalerts), in this cycle: a few
    signed requests, only when a board or a night is new and someone has
    subscribed. Never in the suite's sandbox, never fatal to the cycle."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return
    try:
        from . import pushalerts
        pushalerts.scan_and_send(log)
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  push alerts skipped: {exc}")


def _run_nflrefs(log) -> list[str]:
    """The NFL referees' tendencies (engine/nflrefs --fit), out of process
    and detached; never inside the suite's sandbox, as the inventions'."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return ["engine.nflrefs: not started in the sandbox"]
    return _spawn_module("engine.nflrefs", log, args=("--fit",))


def game_rank_boot_due(store: dict, state: dict, today: _dt.date,
                       sport: str = "mlb") -> bool:
    """Should this pass measure ``sport``'s GAME markets now, not Wednesday?

    Yes when the rank store holds no game-market entry for the sport
    (``kind == "game"`` — a prop entry does not count, the prop
    bootstrap has its own test) and this box has not already tried
    today. Once a day, not once a pass: `gamerank.measure` walks every
    scored game the box holds, and a box whose closes cannot yet clear
    `gamerank.MIN_GAMES` would otherwise walk them every forty-five
    minutes for nothing. Pure, so it can be tested without a database.
    """
    for k, v in (store or {}).items():
        if k.startswith(f"{sport}:") and isinstance(v, dict) and v.get("kind") == "game":
            return False
    tried = (state or {}).get("game_rank_boot") or {}
    return tried.get(sport) != today.isoformat()


#: THE GAME LOGS' INDEX ON THE TEAM, BUILT ONCE (step AES, 25 November 2026; engine/db.TEAM_INDEX). In these hours,
#: Eastern, when nothing is played, with this much disk free; a try that did not build waits TEAM_INDEX_RETRY_S
#: before the next. Its outcome is kept in TEAM_INDEX_STATE, which the heartbeat shows (launch._team_index_public).
TEAM_INDEX_HOURS = (4, 5)
TEAM_INDEX_FREE_GB = 3.0
TEAM_INDEX_RETRY_S = 20 * 3600
TEAM_INDEX_STATE = ROOT / "data" / "cache" / "team_index.json"


def _eastern_hour(now: float) -> int:
    try:
        from zoneinfo import ZoneInfo
        return _dt.datetime.fromtimestamp(now, ZoneInfo("America/New_York")).hour
    except Exception:                                         # noqa: BLE001
        return _dt.datetime.fromtimestamp(now, _dt.timezone(_dt.timedelta(hours=-5))).hour


def _keep_index_state(path: Path, doc: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(doc))
        os.replace(tmp, path)
    except OSError:
        pass


def build_team_index(log=print, now: float | None = None, path=None, state_path=None,
                     hours=TEAM_INDEX_HOURS, free_gb: float | None = None) -> str:
    """Build engine/db.TEAM_INDEX once, in the quiet hours. "there" when it exists; "not now" outside the hours or
    inside a retry's wait; "no room" short of disk; "built", its seconds logged and kept; "failed", the error logged
    and kept; "no history" without the file. Never raises. Asked every cycle: before the hours it is one look at the
    file's schema."""
    import sqlite3
    import time as _t
    from . import db
    now = _t.time() if now is None else float(now)
    state_path = Path(state_path or TEAM_INDEX_STATE)
    db_path = Path(path or db.DEFAULT_DB)
    if not db_path.exists():
        return "no history"
    try:
        # A plain connection: never the schema's, which a first connect runs.
        conn = sqlite3.connect(str(db_path), timeout=60)
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  the game logs' index on the team not looked at ({type(exc).__name__}: {exc})")
        return "failed"
    try:
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (db.TEAM_INDEX,)).fetchone():
            return "there"
        if _eastern_hour(now) not in hours:
            return "not now"
        if now - float(_read_state(state_path).get("tried") or 0) < TEAM_INDEX_RETRY_S:
            return "not now"
        free = (_free_bytes(db_path.parent) / 1e9) if free_gb is None else float(free_gb)
        if free < TEAM_INDEX_FREE_GB:
            _keep_index_state(state_path, {"tried": now, "result": "no room", "free_gb": round(free, 1)})
            log(f"  history: the game logs' index on the team waits for disk ({free:.1f} GB free, "
                f"{TEAM_INDEX_FREE_GB:.0f} GB wanted)")
            return "no room"
        _keep_index_state(state_path, {"tried": now, "result": "building"})
        t0 = _t.monotonic()
        conn.execute(db.TEAM_INDEX_SQL)
        conn.commit()
        secs = round(_t.monotonic() - t0, 1)
        _keep_index_state(state_path, {"tried": now, "result": "built", "seconds": secs, "free_gb": round(free, 1)})
        log(f"  history: the game logs' index on the team built in {secs:.0f}s (step AES)")
        return "built"
    except Exception as exc:                                  # noqa: BLE001
        _keep_index_state(state_path, {"tried": now, "result": "failed",
                                       "error": f"{type(exc).__name__}: {exc}"[:200]})
        log(f"  ⚠️  the game logs' index on the team not built ({type(exc).__name__}: {exc})")
        return "failed"
    finally:
        conn.close()


#: THE COLLEGE COPIES, COUNTED (step AFG, 2026-11-25; engine/cfbdedupe.census): this season's, once a day by the
#: chores after the night's college rows land, kept here and shown on the heartbeat (launch._cfb_copies_public).
CFB_COPIES_STATE = ROOT / "data" / "cache" / "cfb_copies.json"


def run_cfb_census(log=print, today: _dt.date | None = None, path=None, state_path=None) -> dict:
    """Count this college season's stored copies of one game (engine/cfbdedupe.census) and keep the count. Writes
    nothing to the history file; never raises. {} without the file or when the count failed."""
    import time as _t
    from . import cfbdedupe, db
    today = today or _dt.date.today()
    season = today.year if today.month >= 8 else today.year - 1
    db_path = Path(path or db.DEFAULT_DB)
    if not db_path.exists():
        return {}
    t0 = _t.monotonic()
    try:
        conn = db.connect(str(db_path))
        try:
            got = cfbdedupe.census(conn, season, today=today)
        finally:
            conn.close()
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  the college copies not counted ({type(exc).__name__}: {exc})")
        return {}
    doc = {"at": round(_t.time()), "season": season, "seconds": round(_t.monotonic() - t0, 1), **got}
    _keep_index_state(Path(state_path or CFB_COPIES_STATE), doc)
    log(f"  cfb copies: {got['games']:,} player-game(s) of {season} filed more than once, "
        f"{got['copies']:,} extra row(s), {got['since']['copies']:,} of them in games since "
        f"{got['since']['day']} (steps AFG, AHV)")
    return doc


def run_cfb_box_copies(log=print, today: _dt.date | None = None, path=None) -> dict:
    """The recent college games whose play-file rows are on file lose their same-night box copies, the box
    score's numbers placed on the play file's rows first (engine/boxsettle.settle_box_copies, step AJP). Fetches
    nothing; never raises. {} without the file, in the suite's sandbox, or when it failed."""
    from . import boxsettle, db, modelstate
    if path is None and os.environ.get(modelstate.ENV_VAR):
        return {}
    db_path = Path(path or db.DEFAULT_DB)
    if not db_path.exists():
        return {}
    try:
        conn = db.connect(str(db_path))
        try:
            got = boxsettle.settle_box_copies(conn, "cfb", today=today)
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  the college box copies not settled ({type(exc).__name__}: {exc})")
        return {}
    if got["purged"] or got["applied"]:
        from . import logcache
        logcache.forget("cfb")
        log(f"  cfb box copies: {got['purged']:,} provisional row(s) gone, {got['applied']:,} play-file row(s) took "
            f"the box score's number (step AJP)")
    return got


def _run_cfb_census(log, today) -> None:
    """`run_cfb_census` in the chores, never in the suite's sandbox (`_run_push`'s rule)."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return
    run_cfb_census(log, today=today)


def _run_team_index(log) -> None:
    """`build_team_index` in this cycle, never in the suite's sandbox (`_run_push`'s rule), never fatal."""
    from . import modelstate
    if os.environ.get(modelstate.ENV_VAR):
        return
    try:
        build_team_index(log)
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  the game logs' index on the team skipped: {exc}")


def run_if_due(force: bool = False, harvest: bool = True, log=print,
               state_path: Path | None = None, today: _dt.date | None = None) -> bool:
    """Run the daily chores if they haven't run yet today.

    Returns True when the chores ran (successfully or not), False when they
    were already done today. A failed results ingest leaves the day unmarked
    so the next cycle retries; everything else is best-effort.
    """
    state_path = state_path or STATE_PATH
    today = today or _dt.date.today()
    # Every cycle, before the once-a-day gate: the weekly children an
    # earlier cycle started are logged when they finish, or cut off.
    reap_children(log)
    # And the next of the small weekly measurements in line (SCOUTS).
    launch_waiting(log)
    # And the throwaway lookups, every cycle (throttled inside): the meme
    # loop writes them every fifteen seconds, and once a day let 18 GB pile
    # up before anything looked (2026-10-01).
    try:
        from .sources.fetch import prune_ephemeral
        pr = prune_ephemeral()
        if pr["removed"]:
            log(f"  cache: {pr['removed']:,} expired lookup(s) removed, "
                f"{pr['freed'] / 1e6:,.0f} MB freed")
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  cache prune skipped: {exc}")
    # And the old pre-repair copies, every cycle (a folder listing): six
    # GB each, and kept forever until the disk filled (2026-11-01).
    try:
        rc = prune_repair_copies()
        if rc["removed"]:
            log(f"  backups: {rc['removed']} old pre-repair copy file(s) removed, "
                f"{rc['freed'] / 1e9:,.1f} GB freed")
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  repair-copy prune skipped: {exc}")
    # And the phones' alerts, every cycle (throttled inside to one look in
    # five minutes): a board's picks going up, last night graded.
    _run_push(log)
    # And the game logs' index on the team, once, in the hours nothing is
    # played (step AES): before then, one look at the file's schema.
    _run_team_index(log)
    state = _load_state(state_path)
    if not force and state.get("last_done") == today.isoformat():
        # The day's chores are done, and they read the charts' plays; a
        # chart table still empty now (a deploy after them, a read that
        # failed) starts its fill this cycle, not with tomorrow's. Asked
        # only here, so it never reads a season beside the chores' read.
        fill_charts_if_owed(log, today=today)
        # A deep refit or Lab run held back while the updater waited
        # (`_hold`) starts once the restart has landed, not tomorrow.
        launch_held(state_path, today, log)
        # And a Sim Games map the chores could not start (`maybe_sim_maps`).
        try:
            maybe_sim_maps(state, state_path, today, log)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  Sim Games maps look skipped: {exc}")
        # And a deep round behind its week gets its second run of the day (`maybe_deep_catchup`).
        try:
            maybe_deep_catchup(state, state_path, today, log)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  deep refit catch-up look skipped: {exc}")
        return False
    # ONE RUNNER AT A TIME (audit 2026-09-30, F-8). The startup thread and
    # the refresher both call this at boot — every autoupdate restart — and
    # nothing stopped them running the whole chore list side by side. A
    # non-blocking lock: the second caller returns at once and the next
    # cycle looks again.
    lock = _chore_lock(state_path)
    if lock is None:
        log("Daily maintenance: already running in another thread — skipped")
        return False
    try:
        return _run_chores(state, state_path, today, harvest, log)
    finally:
        _release(lock)


def _chore_lock(state_path: Path):
    """An exclusive, non-blocking lock beside the state file, or None when
    another runner holds it. On a platform without fcntl the lock is a
    no-op object — the race it closes is a Linux-box one."""
    try:
        import fcntl
    except ImportError:                                       # pragma: no cover
        return object()
    try:
        Path(state_path).parent.mkdir(parents=True, exist_ok=True)
        fh = open(str(state_path) + ".lock", "a+")
    except OSError:
        return object()
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return None
    return fh


def _release(lock) -> None:
    try:
        import fcntl
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
        lock.close()
    except Exception:                                         # noqa: BLE001
        pass


def nhl_catch_up(ingest, start: _dt.date, end: _dt.date, log=print,
                 budget_s: float = None, clock=None) -> tuple[int, int, str | None]:
    """Ingest NHL results day by day from ``start`` to ``end`` with
    ``ingest(iso_day) -> {"games", "player_logs", "skipped"}``. Returns
    (games, log rows, the day it stopped early at, or None).

    A WALL-CLOCK BUDGET (2026-10-04). The first night after the NHL feed
    landed walked up to 45 days of preseason, each game a box score,
    play-by-play, shift chart and power-play pull, and the night the boards
    stopped the chores were somewhere in this stretch. The start is
    gap-aware (`_catch_up_start`), so whatever one run leaves, the next run
    picks up from the last stored final."""
    import time as _time
    budget_s = NHL_CATCHUP_BUDGET_S if budget_s is None else budget_s
    clock = clock or _time.time
    budget_end = clock() + budget_s
    tot_g = tot_l = 0
    d = start
    while d <= end:
        if clock() > budget_end:
            log(f"  nhl results: stopped at {d} after {int(budget_s // 60)} min — the rest resumes "
                f"on the next run")
            return tot_g, tot_l, d.isoformat()
        res = ingest(d.isoformat())
        tot_g += res["games"]
        tot_l += res["player_logs"]
        if any("scores" in str(x) for x in res.get("skipped", [])):
            log(f"  ⚠️  {res['skipped'][0]}")
            break
        d += _dt.timedelta(days=1)
    return tot_g, tot_l, None


def _run_chores(state: dict, state_path: Path, today: _dt.date, harvest: bool, log) -> bool:
    yesterday = today - _dt.timedelta(days=1)
    try:
        from . import db as _cdb
        _hconn = _cdb.connect()
    except Exception:                                         # noqa: BLE001
        _hconn = None
    start = _catch_up_start(_hconn, "mlb", yesterday)
    log(f"Daily maintenance: results {start} → {yesterday}, journal settle"
        + (", closing odds" if harvest else "") + "…")

    ingest_ok = True
    if today.month >= 3:
        try:
            from . import db as _rdb_mlb, ingest as _ing_mlb
            _mconn = _rdb_mlb.connect()
            reread_days_without_final(state, _hconn, "mlb", min(start, today), today,
                                      lambda day: _ing_mlb.ingest_mlb_results(_mconn, day, day, with_logs=True), log)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  mlb results: reading again the days with no final failed: {exc}")
    if start <= yesterday:
        try:
            from . import db, ingest
            conn = db.connect()
            res = ingest.ingest_mlb_results(conn, start.isoformat(),
                                            yesterday.isoformat(), with_logs=True)
            log(f"  results: {res['games']} games, "
                f"{res['player_logs']:,} log rows processed")
            for s in res.get("skipped", []):
                log(f"  ⚠️  {s}")
            ingest_ok = res["games"] > 0 or not res.get("skipped")
        except Exception as exc:  # noqa: BLE001
            ingest_ok = False
            log(f"  ⚠️  results ingest failed: {exc}")

    # THE LOSS AUTOPSY (engine/autopsy), rebuilt once a day here and no
    # longer inside a board build: it reads every graded pick and four
    # seasons of usage, and the NFL build already runs within seconds of its
    # 600-second limit on this box (2026-10-17: it timed out every cycle).
    try:
        from . import autopsy as _ap
        if _ap.refresh():
            log("  loss autopsy: rebuilt from the graded picks")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  loss autopsy skipped: {exc}")

    # THE HIT TRACKER AND THE PITCH CHART (engine/mlb/charts, 2026-10-13,
    # Ethan: "Can we do a hit tracker for mlb?"): every final in the same
    # range, each read once, and this season's finals not yet read, a
    # night's budget at a time (charts.BACKFILL_PER_NIGHT) until none are
    # left. A failed read is a line, never the end of the chores.
    if today.month >= 3:
        try:
            from . import db as _mdb
            from .mlb import charts as _mlbc
            _mc = _mdb.connect()
            if start <= yesterday:
                got = _mlbc.ingest_range(_mc, start.isoformat(), yesterday.isoformat())
                if got["games"] or got["failed"]:
                    log(f"  mlb charts: {got['games']} game(s), {got['pas']:,} plate appearances, "
                        f"{got['pitches']:,} pitches" + (f", {got['failed']} unread" if got["failed"] else ""))
            back = _mlbc.backfill(_mc, today.year, yesterday.isoformat())
            if back["games"] or back["failed"]:
                log(f"  mlb charts {today.year}: {back['games']} more game(s) read, {back['left']} left")
            # THE EXPECTED STATS TABLE (engine/mlb/xstats), refitted on every
            # stored ball in play when new ones came in, or when there is no
            # table yet. Drawn on the hit tracker as context; whether it sees
            # a hitter's next game is engine/mlb/xstatsfit's question.
            from .mlb import xstats as _xs
            if back["games"] or (start <= yesterday and got["games"]) or _xs.load() is None:
                _xm = _xs.fit_from_db(_mc)
                if _xm["n"] >= _xs.MIN_BALLS:
                    _xs.save(_xm)
                    log(f"  mlb expected stats: refitted on {_xm['n']:,} balls in play")
            # THE HIT PAGE'S OTHER NUMBERS (2026-10-14, Ethan: "do the first
            # 7 page items"): every hitter's runs and stolen bases off the hitter's
            # own game log, the parks and records of a season read before they
            # were kept, the newest at-bats' video ids and MLB's own expected
            # stats and barrel rates (Baseball Savant). The parks and records
            # of this season came with the backfill's schedule above.
            for _line in _mlbc.page_lines(_mlbc.fill_page(_mc, today=today)):
                log(_line)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  mlb charts failed: {exc}")

    # EVERY MLB PLAYER'S WHOLE LINE (engine/mlb/fulllines, 2026-11-17; Ethan:
    # "yes build it all"): this season's finals whose box scores are not in the
    # history yet, about FILL_PER_NIGHT a night, newest first, until none are
    # left, so a season played before the full lines were kept fills by itself
    # (RUN_NEXT 00l reads it at once). The schedule is the one the hit tracker
    # just read; each box score is read once and not kept.
    if today.month >= 3:
        try:
            from . import db as _fdb
            from .mlb import fulllines as _fl
            _fc = _fdb.connect()
            try:
                got = _fl.nightly(_fc, today.year, yesterday.isoformat(), log=log)
            finally:
                _fc.close()
            if got["games"] or got["failed"]:
                log(f"  mlb full lines {today.year}: {got['games']} game(s) read, {got['added']:,} numbers added, "
                    f"{got['left']} left" + (f", {got['failed']} for the next night" if got["failed"] else ""))
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  mlb full lines failed: {exc}")

    # EVERY FIGHTER'S PAGE (engine/ufc/history, 2026-11-17; Ethan: "yes full
    # fighter page"): the fights, the face and the facts of every fighter with
    # a dossier, not only the coming card's (the UFC tick reads those every
    # few days), the deepest records first, a night's budget at a time
    # (history.NIGHTLY fighters or NIGHT_S seconds), each again after a month.
    # RUN_NEXT 00m reads them all at once.
    try:
        from . import db as _udb
        from .ufc import history as _uh
        _names = _uh.dossier_names(ROOT / "data" / "ufc_dossiers.json")
        if _names:
            _uc = _udb.connect()
            try:
                got = _uh.nightly(_uc, _names, today=today)
            finally:
                _uc.close()
            if got["read"]:
                log(f"  ufc fighter pages: {got['read']} fighter(s) read, {got['fights']:,} fights kept"
                    + (f", {got['missing']} not found on ESPN" if got["missing"] else "")
                    + f", {got['left']} left")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  ufc fighter pages failed: {exc}")

    try:
        from . import db, ledger
        lconn = ledger.connect()
        hconn = db.connect()
        n = ledger.settle_from_history(lconn, hconn)
        fixed = ledger.resettle_mismatches(lconn, hconn)
        if fixed:
            log(f"  ⚠️  corrected {len(fixed)} bet(s) graded off partial stats: "
                + "; ".join(f"{f['player']} {f['market']} {f['was']}→{f['now']}"
                            for f in fixed[:5]))
        ledger.export_json(lconn, ROOT / "web" / "data" / "record.json")
        log(f"  journal: settled {n} pick(s)" if n else "  journal: nothing to settle")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  journal settle failed: {exc}")

    # NFL schedule refresh: one cached CSV, once a day. Books post next
    # season's lines all summer and nflverse updates the coach stamps as
    # staffs change — this is what keeps the game scripts and the
    # offseason panel current without anyone re-running ingest by hand.
    try:
        from . import db as _db
        from .ingest import nfl_game_rows
        from .sources.nflverse import load_schedules
        yr = today.year if today.month >= 3 else today.year - 1
        rows = nfl_game_rows(load_schedules(), {yr, yr + 1})
        if rows:
            n = _db.upsert_games(_db.connect(), rows)
            log(f"  nfl schedule: {n} row(s) refreshed (seasons {yr}-{yr + 1})")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  nfl schedule refresh failed: {exc}")

    # NBA results — final box scores from ESPN (the league's own CDN answers
    # the box 403 since 2026-10-14, `sources/nbaespn`), one date at a time
    # over its OWN derived window (an NBA gap and an MLB gap are different
    # sizes). This is what settles NBA picks and the NBA stale-line flags.
    # Skipped July–September: no games exist.
    nstart = _catch_up_start(_hconn, "nba", yesterday)
    if (today.month >= 10 or today.month <= 6) and nstart <= yesterday:
        try:
            from . import db as _ndb
            from .sources.nbaespn import ingest_day as ingest_nba_date
            nconn = _ndb.connect()
            reread_days_without_final(state, _hconn, "nba", nstart, today,
                                      lambda day: ingest_nba_date(nconn, day), log)
            corrected_boxes(state, _hconn, "nba", nstart, lambda day: ingest_nba_date(nconn, day), log)
            tot_g = tot_l = 0
            d = nstart
            while d <= yesterday:
                res = ingest_nba_date(nconn, d.isoformat())
                tot_g += res["games"]
                tot_l += res["player_logs"]
                if any("schedule" in s or "scoreboard" in s for s in res.get("skipped", [])):
                    # The schedule host is down — every later date would
                    # fail identically, so say it once and stop.
                    log(f"  ⚠️  {res['skipped'][0]}")
                    break
                d += _dt.timedelta(days=1)
            if tot_g or tot_l:
                log(f"  nba results: {tot_g} game(s), {tot_l:,} log rows")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  nba results ingest failed: {exc}")

    # NBA SHOT CHART (2026-10-13): every shot of the last few days' finals
    # off the league's play-by-play, then older finals a budget a night —
    # this season's first, then last season's (engine/nba/shots).
    if today.month >= 10 or today.month <= 6:
        try:
            from . import db as _sdb
            from .nba import shots as _nshots
            _sc = _sdb.connect()
            got = _nshots.ingest_recent(_sc, today)
            back = _nshots.backfill(_sc, today)
            if got["games"] or back["games"] or back["failed"] or back.get("last_season"):
                log(f"  nba shots: {got['games'] + back['games']} game(s), "
                    f"{got['shots'] + back['shots']:,} shots"
                    + (f", {back['left']:,} older left" if back.get("left") else "")
                    + (f" (last season's files are {back['last_season']})" if back.get("last_season") else ""))
            # THE OPENING TIP (first basket's team half, engine/firstbasket):
            # each final's jump ball, kept with its shots from 2026-11-05 and
            # read back for the finals stored before then, a budget a night.
            tipped = _nshots.backfill_tips(_sc, today)
            if tipped["games"] or tipped["failed"]:
                log(f"  nba opening tips: {tipped['tips']} of {tipped['games']} final(s) read"
                    + (f", {tipped['failed']} unread" if tipped["failed"] else "")
                    + (f", {tipped['left']:,} older left" if tipped["left"] else ""))
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  nba shots failed: {exc}")

    # WNBA results — the block that never existed. Until 2026-08-18 a WNBA
    # day was ingested only when an open bet pointed at it (settle_open's
    # ingest_for_open_bets), so quiet stretches left holes in the history
    # that later surfaced as missing faces and thin projections. Same
    # shape as the NBA block, in the WNBA's own season window (May–Oct).
    if 5 <= today.month <= 10 and _wnba_day is not None:
        wstart = _catch_up_start(_hconn, "wnba", yesterday)
        if wstart <= yesterday:
            try:
                from . import db as _wdb
                wconn = _wdb.connect()
                reread_days_without_final(state, _hconn, "wnba", wstart, today,
                                          lambda day: _wnba_day(wconn, day), log)
                tot_g = tot_l = 0
                d = wstart
                while d <= yesterday:
                    res = _wnba_day(wconn, d.isoformat())
                    tot_g += res["games"]
                    tot_l += res["player_logs"]
                    if any("scoreboard" in s for s in res.get("skipped", [])):
                        log(f"  ⚠️  {res['skipped'][0]}")
                        break
                    d += _dt.timedelta(days=1)
                if tot_g or tot_l:
                    log(f"  wnba results: {tot_g} game(s), {tot_l:,} log rows")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  wnba results ingest failed: {exc}")

    # The WNBA's older box scores, read again with every column (wnba_box_refill), any month: nothing to do once
    # every stored day has its steals.
    if _wnba_day is not None and _hconn is not None:
        try:
            from . import db as _wrdb
            _wrconn = _wrdb.connect()
            wnba_box_refill(state, _hconn, lambda day: _wnba_day(_wrconn, day), log)
            _wrconn.commit()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  wnba box scores: reading again the days filed before every column failed: {exc}")

    # The basketball history, its leagues' own games only (step ABV): the All-Star and exhibition games stored before
    # the writer refused them, once a week, and each stored season's preseason, a few seasons a night until done.
    if _hconn is not None:
        import time as _ctime
        _cnow, last_clean = _ctime.time(), state.get("hoops_clean_ts")
        if not (isinstance(last_clean, (int, float)) and _cnow - last_clean < HOOPS_CLEAN_EVERY_DAYS * 86400):
            try:
                hoops_exhibitions_out(_hconn, log)
                state["hoops_clean_ts"] = _cnow
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  basketball history: taking out the All-Star and exhibition games failed: {exc}")
        try:
            hoops_preseason_out(state, _hconn, log)
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  basketball history: moving the preseason games out failed: {exc}")

    # BASEBALL'S TEAM PAGES, READY (step ACD): every club's season read once and kept (engine/teamdex.warm), so
    # a reader's first team page is served from the copy; read again only when a baseball row changed since.
    if _hconn is not None:
        try:
            from . import teamdex as _tdx
            _kept = _tdx.warm(_hconn, "mlb")
            if _kept:
                log(f"  team pages: baseball's season kept for {_kept} clubs")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  team pages: keeping baseball's season failed: {exc}")

    # THE QUARTERBACKS' GAMES CLUB BY CLUB (engine/qblean.DOC_VERSION, step ACJ): a doc of the old shape is read
    # again tonight, out of process, not on Wednesday's refit, so the next NFL build can say a starter back with
    # a club he played for (qblean.reunion) without waiting the week.
    try:
        from . import qblean as _ql
        if _ql.on() and int((_ql.load() or {}).get("v") or 1) < _ql.DOC_VERSION:
            log("  quarterbacks: their games club by club, read again tonight"
                + "".join(f" ({x})" for x in _spawn_module("engine.qblean", log)))
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  quarterbacks: their games club by club not read again: {exc}")

    # MEN'S COLLEGE BASKETBALL RESULTS (2026-11-13) — ESPN's Division I
    # scoreboard and each final's box score, one date at a time from the
    # league's last stored final, in its season window (November to the
    # first week of April). What settles college picks, fills the minutes
    # and rates the board reads, and stores the faces its cards wear. A
    # Saturday is a hundred-odd box scores, so the first night after a gap
    # is the slow one; every night after reads one day.
    if (today.month >= 11 or today.month <= 4) and _cbb_day is not None:
        cstart = _catch_up_start(_hconn, "cbb", yesterday)
        if cstart <= yesterday:
            try:
                from . import db as _cdb
                cconn = _cdb.connect()
                reread_days_without_final(state, _hconn, "cbb", cstart, today,
                                          lambda day: _cbb_day(cconn, day), log)
                tot_g = tot_l = 0
                d = cstart
                while d <= yesterday:
                    res = _cbb_day(cconn, d.isoformat())
                    tot_g += res["games"]
                    tot_l += res["player_logs"]
                    if any("scoreboard" in s for s in res.get("skipped", [])):
                        log(f"  ⚠️  {res['skipped'][0]}")
                        break
                    d += _dt.timedelta(days=1)
                if tot_g or tot_l:
                    log(f"  ncaab results: {tot_g} game(s), {tot_l:,} log rows")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  ncaab results ingest failed: {exc}")

    # COLLEGE'S SHOT CHART (2026-11-13): the results ingest above folds each
    # final's shots off the summary it reads; this fills the finals stored
    # before it did, or whose read failed then, a budget a night, newest
    # first (engine/nba/shots, league "cbb").
    if (today.month >= 11 or today.month <= 4) and _cbb_day is not None:
        try:
            from . import db as _csdb
            from .nba import shots as _cshots
            _cs = _csdb.connect()
            back = _cshots.backfill(_cs, today, league="cbb")
            if back["games"] or back["failed"] or back.get("empty"):
                log(f"  ncaab shots: {back['games']} game(s), {back['shots']:,} shots"
                    + (f", {back['empty']} with none" if back.get("empty") else "")
                    + (f", {back['failed']} unread" if back["failed"] else "")
                    + (f", {back['left']:,} older left" if back.get("left") else ""))
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  ncaab shots failed: {exc}")

    # NHL results (2026-10-03) — the NHL's own keyless feed, one date at a
    # time from the league's last stored final, in its season window
    # (September–June: the 2026-27 season opened on 29 September, FINALS2;
    # never before the window's first day). This is what settles NHL picks
    # and grows the history the rank fit measures.
    if today.month >= 9 or today.month <= 6:
        hstart = max(_catch_up_start(_hconn, "nhl", yesterday), _season_start("nhl", yesterday))
        if hstart <= yesterday:
            try:
                from . import db as _hdb
                from .sources import nhldata as _nhl
                hconn2 = _hdb.connect()
                # Every game under the season its own id names, its players'
                # lines and shots with it (nhldata.reseason): the opening
                # week of 2026-27 was filed under 2025 by its September date.
                _moved = _nhl.reseason(hconn2)
                if any(_moved.values()):
                    log(f"  nhl results: {_moved['games']} game(s), {_moved['lines']:,} player line(s) and "
                        f"{_moved['shots']:,} shot(s) moved to the season their games belong to")
                from . import nhlstarts as _starts
                from .seasons import season_of as _nhl_season
                # Each game side's starting goalie where its box score named
                # none, by time in net (engine/nhlstarts: step YE's repair,
                # run by hand as RUN_NEXT 00p until it ran here each night).
                _unnamed = _starts.found(hconn2, _nhl_season("nhl", today.isoformat()))
                if _unnamed["sides"]:
                    log(f"  nhl results: {_starts.apply(hconn2, _unnamed):,} starting goalie(s) the box score "
                        f"left unnamed, marked by time in net")
                # And the games stored while two men had one name: each man's
                # own lines, read again once (engine/nhlnames).
                try:
                    from . import nhlnames as _names
                    _two = _names.split(hconn2)
                    if _two["games"] or _two["skipped"]:
                        log(f"  nhl results: {_two['games']} game(s) read again so two men with one name each have "
                            f"their own lines ({_two['left']} left)")
                except Exception as exc:  # noqa: BLE001
                    log(f"  ⚠️  nhl results: the games of two men with one name were not read again: {exc}")
                # And the days the league's own club pages say a game finished
                # that has no row at all (nhldata.days_owed).
                try:
                    _owed = _nhl.days_owed(hconn2, _nhl_season("nhl", today.isoformat()), today.isoformat())
                except Exception as exc:  # noqa: BLE001
                    _owed = []
                    log(f"  ⚠️  nhl results: the club pages could not say which days owe a final: {exc}")
                reread_days_without_final(state, _hconn, "nhl", hstart, today,
                                          lambda day: _nhl.ingest_day(hconn2, day), log, owed=_owed)
                tot_g, tot_l, _stopped = nhl_catch_up(
                    lambda day: _nhl.ingest_day(hconn2, day), hstart, yesterday, log)
                if tot_g or tot_l:
                    log(f"  nhl results: {tot_g} game(s), {tot_l:,} log rows")
                if not _stopped:
                    corrected_boxes(state, _hconn, "nhl", hstart, lambda day: _nhl.ingest_day(hconn2, day), log)
                # THE xG MODEL, refitted on every stored shot (engine/nhl/xg)
                # — a few seconds, and last night's shots are in it.
                from .nhl import xg as _xg
                _m = _xg.fit_from_db(hconn2)
                if _m["n"]:
                    _xg.save(_m)
                    log(f"  nhl xG: refitted on {_m['n']:,} attempts")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  nhl results ingest failed: {exc}")
    # THE FACES AND THE ROSTERS, once a day from September (camp rosters)
    # through June — see nhldata.refresh_rosters.
    if today.month >= 9 or today.month <= 6:
        try:
            from . import db as _rdb2
            from .sources import nhldata as _nhl2
            rr = _nhl2.refresh_rosters(_rdb2.connect(), today.isoformat())
            log(f"  nhl rosters: {rr['teams']} team(s), {rr['players']} player(s), "
                f"{rr['faces_changed']} new photo(s)"
                + (f" — {len(rr['failed'])} team(s) unreachable" if rr["failed"] else "")
                + (f" — two men share {', '.join(rr['shared'])}: name one apart in engine/nhlnames"
                   if rr.get("shared") else ""))
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  nhl roster refresh failed: {exc}")

    # NFL weekly results — the layer that settles NFL props and TDs. The
    # nflverse weekly-stats file updates within a day of games, so a daily
    # pull keeps the journal graded all season. Skipped March–July: no new
    # stats exist and the download is pure waste.
    if today.month >= 8 or today.month <= 2:
        try:
            from . import db as _rdb
            from .ingest import ingest_nfl_results
            season = today.year if today.month >= 8 else today.year - 1
            res = ingest_nfl_results(_rdb.connect(), season)
            if res["player_logs"]:
                log(f"  nfl results: {res['player_logs']:,} weekly stat rows "
                    f"(season {season})")
            for s in res.get("skipped", []):
                log(f"  ⚠️  {s}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  nfl results ingest failed: {exc}")
        # THE FANTASY PAGE'S KEPT CALLS, GRADED (engine/fantasyrecord,
        # 2026-12-15): each kept week against the box scores the ingest
        # above just stored, once every team's are in. The grade is saved
        # for the page's "graded live" line; it moves no number the page
        # projects.
        try:
            from . import db as _fdb
            from . import fantasyrecord as _frec
            season = today.year if today.month >= 8 else today.year - 1
            _fconn = _fdb.connect()
            try:
                log("  " + _frec.summary(_frec.run(_fconn, season)))
            finally:
                _fconn.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  fantasy record grade failed: {exc}")
        # WHERE EACH STORED GAME WAS PLAYED (engine/ingest.nfl_set_home): the
        # seasons written before the rows took their side from the schedule
        # all say home. One season a night, newest first, until none is left.
        try:
            from . import db as _hdb
            from .ingest import correct_nfl_home
            fixed = correct_nfl_home(_hdb.connect())
            if fixed["seasons"]:
                log(f"  nfl home and away: season {fixed['seasons'][0]}, {fixed['rows']:,} visiting rows corrected"
                    + (f"; {fixed['left']} season(s) still to do" if fixed["left"] else ""))
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  nfl home and away correction failed: {exc}")

        # The season-boundary backfill (Ethan circled the card's own
        # confession, 2026-08-26: "Red-zone usage inferred … play-by-play
        # not ingested"). In August and September the CURRENT season has
        # no stats to pull, and if LAST season was never ingested on this
        # box, the TD model's measured red-zone roles, snap shares and
        # carried touchdown histories all read an empty table — every
        # card wears the inferred-usage caveat through exactly the weeks
        # the season arrives. One guarded pull of the prior season fills
        # all of it (weekly stats + usage + TD rows + snaps + pbp); the
        # guard row makes it run once per box, not once per night.
        if today.month in (8, 9):
            try:
                from . import db as _bdb
                from .ingest import ingest_nfl
                _bconn = _bdb.connect()
                prior = today.year - 1
                have_rz = _bconn.execute(
                    "SELECT 1 FROM player_game_logs WHERE sport='nfl' "
                    "AND season=? AND market='rz_tgt' LIMIT 1",
                    (prior,)).fetchone()
                if not have_rz:
                    res = ingest_nfl(_bconn, [prior])
                    log(f"  nfl backfill: season {prior} ingested — "
                        f"{res.get('player_logs', 0):,} log rows, "
                        f"{res.get('pbp_rows', 0):,} pbp rows (measured "
                        f"red-zone roles now available)")
                    for s in res.get("skipped", []):
                        log(f"  ⚠️  {s}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  nfl prior-season backfill failed: {exc}")

        # The same idea for college football, and a bigger hole. The CFB
        # model fits its own scoring baseline, home-field edge and
        # margin/total spread from finished games — and this database
        # held ONE, so every college board was priced from a prior and
        # sat on probation: journaled and graded, never staked. ESPN's
        # scoreboard cannot fix that (it answers one day at a time, and
        # a standard egress policy refuses it); whole finished seasons
        # come down the same raw.githubusercontent.com path the NFL
        # schedules use. Guarded on the game count, so it runs on a box
        # that needs it and skips silently on one that does not.
        try:
            from . import db as _cdb
            from .ingest import ingest_cfb_history
            from .cfb.ratings import MIN_GAMES as _CFB_MIN
            _cconn = _cdb.connect()
            have = _cconn.execute(
                "SELECT COUNT(*) FROM games WHERE sport='cfb' "
                "AND home_score IS NOT NULL").fetchone()[0]
            # AND THE SEASON BEING PLAYED, EVERY NIGHT. The guard above
            # was the whole condition until 2026-09-06: once the backfill
            # had landed its four seasons, `have` sat far above the bar
            # and this block never ran again — so no 2026 college result
            # ever reached the games table. Nothing else writes one.
            #
            # What that cost, exactly (measured in tests/test_cfb_settles.py):
            # `settle_from_history` grades a game bet — moneyline, spread,
            # total, team total — only from a `games` row on the bet's own
            # date. With none, every college game bet stayed OPEN for ever,
            # while the props settled on the Monday player-log refresh. So
            # the record page showed a college book that had recommended
            # dozens of bets and settled a handful. Ethan, 2026-09-06:
            # "CFB doesn't seem to have settled its bets."
            #
            # Its two siblings below — the closes and the player logs —
            # already had an in-season refresh; the results, which are what
            # actually settle money, were the one that did not. Daily
            # rather than their Monday, because a Saturday bet should
            # settle on Sunday, and cheap: one cached CSV off the same
            # mirror. `parse_schedule` writes only games with a final
            # score and `upsert_games` merges with COALESCE, so a refresh
            # can neither invent a scoreless row nor erase the closing
            # lines the lines pass attached.
            season = today.year if today.month >= 8 else today.year - 1
            in_season = today.month >= 8 or today.month <= 1
            backfill = have < _CFB_MIN
            seasons = ([today.year - n for n in (4, 3, 2, 1)] if backfill
                       else ([season] if in_season else []))
            # The stored rows first, or the refresh writes correct keys
            # beside three thousand unjoinable ones. Idempotent and cheap
            # once done: the scan finds nothing on the next night.
            from .ingest import remap_cfb_game_ids
            _fix = remap_cfb_game_ids(_cconn)
            if _fix["renamed"] or _fix["merged"]:
                log(f"  cfb keys: {_fix['renamed']:,} game(s) rekeyed to "
                    f"away@home, {_fix['merged']:,} duplicate(s) merged — "
                    f"college totals can be graded now")
            if seasons:
                res = ingest_cfb_history(
                    _cconn, seasons, quiet=True,
                    ttl=None if backfill else CFB_RESULTS_TTL)
                log(f"  cfb backfill: {res['games']:,} FBS games ingested "
                    f"across {len(res['seasons'])} season(s) — the model's "
                    f"variance is now measured, not assumed" if backfill else
                    f"  cfb results: {res['games']:,} finished {season} game(s) "
                    f"on file — college game bets settle from these")
                for s_ in res["skipped"]:
                    log(f"  ⚠️  {s_}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  cfb history backfill failed: {exc}")

        # THE CLOSING NUMBERS, which the results backfill deliberately
        # left NULL. Without them `engine.gamecal` cannot measure college
        # football's market haircut and the board prices spreads and
        # totals against a flat guess — the standing item on this site's
        # own doctor. Guarded on the count, then refreshed weekly in
        # season so the current year's closes keep arriving.
        try:
            from . import db as _ldb
            from .ingest import ingest_cfb_lines
            _lconn = _ldb.connect()
            have = _lconn.execute(
                "SELECT COUNT(*) FROM games WHERE sport='cfb' "
                "AND spread IS NOT NULL").fetchone()[0]
            season = today.year if today.month >= 8 else today.year - 1
            seasons = None
            if have < CFB_MIN_CLOSES:
                seasons = [today.year - n for n in (4, 3, 2, 1)]
            elif today.weekday() == 0:
                seasons = [season]
            if seasons is not None:
                res = ingest_cfb_lines(_lconn, seasons, quiet=True)
                log(f"  cfb closes: {res['spread']:,} spread(s) and "
                    f"{res['total']:,} total(s) attached — the college "
                    f"board can be graded against the market now")
                for s_ in res["skipped"]:
                    log(f"  ⚠️  {s_}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  cfb closing lines failed: {exc}")

        # THE PLAYER HALF, AND THE ONE THE BOARD ACTUALLY SHOWS. Results
        # let the CFB model measure its own variance; player rows are
        # what engine/cfb/tds.py needs to name a scorer at all — its
        # first rule is that a quoted player with no ingested usage gets
        # no pick. This database held TEN CFB player rows, so the college
        # touchdown board could price nobody. Guarded on the count and
        # refreshed weekly in season: the mirror publishes finished
        # weeks, so Monday (after the weekend, and after any Sunday
        # correction) is when a new week is there to read.
        try:
            from . import db as _pcdb
            from .ingest import ingest_cfb_player_history
            _pconn = _pcdb.connect()
            have = _pconn.execute(
                "SELECT COUNT(*) FROM player_game_logs WHERE sport='cfb' "
                "AND market='anytime_td'").fetchone()[0]
            season = today.year if today.month >= 8 else today.year - 1
            seasons = cfb_player_seasons(today, have)
            from . import modelstate as _ms
            # Never in the suite's sandbox (`_run_push`'s rule): the state file is the box's.
            reread = None if os.environ.get(_ms.ENV_VAR) else cfb_reread_season(today, have)
            if reread is not None and reread not in seasons:
                seasons = sorted(seasons + [reread])
            if seasons:
                res = ingest_cfb_player_history(_pconn, seasons, quiet=True,
                                                fresh=season)
                log(f"  cfb players: {res['rows']:,} log rows across "
                    f"{len(res['seasons'])} season(s), "
                    f"{res['assets']:,} identities — the touchdown board "
                    f"now has usage to price")
                for s_ in res["skipped"]:
                    log(f"  ⚠️  {s_}")
                got = next((x for x in res["seasons"] if x["season"] == reread), None)
                if got is not None:
                    cfb_reread_done(reread, got["rows"])
                    log(f"  cfb {reread} read again with the side with the ball: {got['rows']:,} rows "
                        f"(step AHV)")
                # AND FIT IT NOW, NOT ON WEDNESDAY. The deep refit that
                # owns `cfb:anytime_td` runs weekly; college football
                # plays on Saturday. On a box that has just ingested its
                # first four seasons, waiting for the next deep-refit day
                # means the first weekend of the season is priced on the
                # neutral correction the board has carried since it
                # shipped — while the measurement says the model is
                # conservative by five points in the longshot band. The
                # guard above only lets the backfill run once, so this
                # runs once with it.
                if have < CFB_MIN_PLAYER_ROWS and res["rows"]:
                    from .deepfit import refit_cfb_touchdowns
                    for line in refit_cfb_touchdowns():
                        log(f"  {line}")
                # AND RANK THE YARDAGE MARKETS ON THE SAME LOGS, for the
                # same reason and on the same schedule. College's four
                # yardage/reception markets have a model (the shared
                # football chain) and, until this box walks them, no
                # measurement — so `likely.rank_auc("cfb", "rush_yds")`
                # is None and the shelf stays shut. That is correct and
                # it is also not a state to leave a season sitting in:
                # the logs that answer the question have just landed on
                # this disk. `rankfit.measure` is idempotent and writes
                # only what MIN_PAIRS supports, so running it beside the
                # backfill costs one walk and can only ever turn a shelf
                # on with evidence behind it.
                if res["rows"]:
                    try:
                        from .rankfit import measure as _cfb_rank
                        for line in _cfb_rank(_pconn, "cfb", log=lambda _s: None):
                            log(f"  {line}")
                    except Exception as _rexc:  # noqa: BLE001
                        log(f"  ⚠️  cfb rank fit skipped: {_rexc}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  cfb player backfill failed: {exc}")
        # THE BOX COPIES OF THE GAMES IT HAS FILED GO NOW, open props or not (step AJP).
        run_cfb_box_copies(log, today)
        # THE COLLEGE COPIES, COUNTED, once the night's rows are in (step AFG).
        _run_cfb_census(log, today)

        # Play-by-play refresh — the measured red-zone roles. The file is
        # ~100MB, so once a week (Tuesdays, after Monday night) is the
        # right cadence, not daily…
        #
        # …UNLESS THE UNIT RATINGS ARE BEHIND THE LAST WEEK PLAYED, and
        # then every night until they are not (engine/freshness). One
        # failed Tuesday used to leave the matchup tape a week behind with
        # nothing to retry it — found 2026-09-25, when the tape was read
        # as stale ("we are pulling ... 2025 information").
        _units_behind = False
        try:
            from . import db as _fdb, freshness as _fresh
            _units_behind = "unit ratings" in _fresh.football_weeks(_fdb.connect(), "nfl", today)["behind"]
        except Exception:                                       # noqa: BLE001
            _units_behind = False
        # …AND WHILE A FINISHED GAME HAS NO CARRY CHART OR ROUTE CHART
        # (Ethan, 2026-10-13: "a Carry chart for past games", then "route
        # charts for wr"). A Thursday or Monday game's charts should not
        # wait for Tuesday; the fetch layer caches the file for a day, so
        # this is one download a night at most, and it stops the night
        # nflverse has the game (engine/carries.nfl_behind, on each table).
        _carries_behind = False
        try:
            from . import carries as _cr, db as _cdb, kicks as _kk, passes as _ps, targets as _tg
            _cconn = _cdb.connect()
            _cseason = today.year if today.month >= 8 else today.year - 1
            _carries_behind = (_cr.nfl_behind(_cconn, _cseason, today)
                               or _tg.nfl_behind(_cconn, _cseason, today)
                               or _ps.nfl_behind(_cconn, _cseason, today)
                               or _kk.nfl_behind(_cconn, _cseason, today))
        except Exception:                                       # noqa: BLE001
            _carries_behind = False
        # …AND WHILE THE TEAM WEEKS TRAIL THE UNIT RATINGS, or a week of
        # them predates the turnover and tendency columns (2026-10-20):
        # the first night after this ships fills the season in.
        _weeks_behind = False
        try:
            from . import db as _wdb
            _wconn = _wdb.connect()
            _wseason = today.year if today.month >= 8 else today.year - 1
            _wu = _wconn.execute("SELECT MAX(CAST(period AS INTEGER)) FROM team_units "
                                 "WHERE sport='nfl' AND season=?", (_wseason,)).fetchone()[0]
            _ww = _wconn.execute("SELECT MAX(CAST(period AS INTEGER)) FROM team_weeks "
                                 "WHERE sport='nfl' AND season=?", (_wseason,)).fetchone()[0]
            _wnull = _wconn.execute("SELECT 1 FROM team_weeks WHERE sport='nfl' AND season=? "
                                    "AND giveaways IS NULL LIMIT 1", (_wseason,)).fetchone()
            _weeks_behind = bool(_wu) and (_ww is None or _ww < _wu or _wnull is not None)
        except Exception:                                       # noqa: BLE001
            _weeks_behind = False
        if today.weekday() == 1 or _units_behind or _carries_behind or _weeks_behind:
            try:
                from . import db as _pdb
                from . import carries as _carries, kicks as _kicks, passes as _passes, targets as _targets
                from .sources.nflpbp import (load_pbp_rows, aggregate_pbp,
                                             xfp_player_rows, team_week_rows)
                from .sources.nflunits import Units, UNIT_COLS
                season = today.year if today.month >= 8 else today.year - 1
                # The unit ratings the matchup scan ranks (engine/gamescan),
                # every run for the carry chart and every target for the
                # route chart ride the same read of the file.
                units = Units()
                runs = _carries.NflCarries(season)
                catches = _targets.NflTargets(season)
                # …and every throw for the passing chart (2026-10-13), and
                # every kick for the kicker chart (2026-10-14).
                throws = _passes.NflPasses(season)
                kicked = _kicks.NflKicks(season)

                def _each(r):
                    units.add(r)
                    runs.add(r)
                    catches.add(r)
                    throws.add(r)
                    kicked.add(r)
                agg = aggregate_pbp(load_pbp_rows(season, columns=tuple(UNIT_COLS) + _carries.PBP_COLS + _passes.PBP_COLS
                                                  + _kicks.PBP_COLS + _targets.PBP_COLS), also=_each)
                _pc = _pdb.connect()
                n = _pdb.upsert_player_logs(_pc, xfp_player_rows(agg, season))
                n_u = _pdb.upsert_team_units(_pc, units.rows(season))
                # THE TEAM WEEKS TOO (2026-10-20). Only `ingest.py nfl`
                # wrote them, and nothing on the box runs that in season, so
                # pass rate over expected, EPA and pace stopped at whatever
                # week it was last run by hand. The same read carries them,
                # and the turnovers and coaching tendencies the game report
                # writes out.
                n_w = _pdb.upsert_team_weeks(_pc, team_week_rows(agg, season))
                names = _carries.nfl_names(season)
                n_c = _pdb.upsert_carries(_pc, runs.rows(names))
                # The league's charted routes where nflverse has the
                # season's participation file (none for a season still
                # being played, so far), and FTN's charting, which it has.
                n_t = _pdb.upsert_targets(_pc, catches.rows(names, _targets.routes_for(season),
                                                            _targets.charting_for(season)))
                n_p = _pdb.upsert_passes(_pc, throws.rows(names, _passes.charting_for(season)))
                n_k = _pdb.upsert_kicks(_pc, kicked.rows(names))
                if n or n_u or n_w or n_c or n_t or n_p or n_k:
                    log(f"  nfl pbp: {n:,} xFP/red-zone rows, {n_u:,} unit rows, {n_w:,} team weeks, "
                        f"{n_c:,} carries, {n_t:,} targets, {n_p:,} throws, {n_k:,} kicks refreshed")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  nfl pbp refresh failed: {exc}")

        # THE CARRY CHART'S OTHER HALVES: the league's rushing tracking
        # file (rushing yards over expected), every night with the fetch
        # layer's six-hour cache, and LAST SEASON's carries once — the
        # nightly above reads the season being played, and a chart for
        # "past games" starts with last year's.
        try:
            from . import carries as _cr2, db as _cdb2
            _cc = _cdb2.connect()
            n_ngs = _cdb2.upsert_ngs_rushing(_cc, _cr2.ngs_rows(_cr2.fetch_ngs_rushing()))
            if n_ngs:
                log(f"  nfl rushing tracking: {n_ngs:,} NGS rows")
            season = today.year if today.month >= 8 else today.year - 1
            for past in _cr2.missing_seasons(_cc, "nfl", (season - 1,)):
                log(f"  nfl carries {past}: {_cr2.backfill_nfl(_cc, past):,} rows (once)")
            for past in _cr2.missing_seasons(_cc, "cfb", (season - 1,)):
                log(f"  cfb carries {past}: {_cr2.backfill_cfb(_cc, past):,} rows (once)")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  carry chart refresh failed: {exc}")
        # …AND THE ROUTE CHART'S: the league's receiving tracking file
        # (separation, cushion, yards after the catch over expected), and
        # LAST SEASON's targets once, with the routes the league charted.
        try:
            from . import db as _rdb, targets as _tg2
            _rc = _rdb.connect()
            n_ngr = _rdb.upsert_ngs_receiving(_rc, _tg2.ngs_rows(_tg2.fetch_ngs_receiving()))
            if n_ngr:
                log(f"  nfl receiving tracking: {n_ngr:,} NGS rows")
            season = today.year if today.month >= 8 else today.year - 1
            for past in _tg2.missing_seasons(_rc, (season - 1,)):
                log(f"  nfl targets {past}: {_tg2.backfill_nfl(_rc, past):,} rows with the "
                    f"league's routes (once)")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  route chart refresh failed: {exc}")
        # …AND THE PASSING CHART'S: the league's passing tracking file
        # (time to throw, completion % above expectation), and LAST
        # SEASON's throws once.
        try:
            from . import db as _qdb, passes as _ps2
            _qc = _qdb.connect()
            n_ngp = _qdb.upsert_ngs_passing(_qc, _ps2.ngs_rows(_ps2.fetch_ngs_passing()))
            if n_ngp:
                log(f"  nfl passing tracking: {n_ngp:,} NGS rows")
            season = today.year if today.month >= 8 else today.year - 1
            for past in _ps2.missing_seasons(_qc, (season - 1,)):
                log(f"  nfl throws {past}: {_ps2.backfill_nfl(_qc, past):,} rows (once)")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  passing chart refresh failed: {exc}")
        # …AND THE KICKER CHART'S: LAST SEASON's kicks once (2026-10-14).
        try:
            from . import db as _kdb, kicks as _kk2
            _kc = _kdb.connect()
            season = today.year if today.month >= 8 else today.year - 1
            for past in _kk2.missing_seasons(_kc, (season - 1,)):
                log(f"  nfl kicks {past}: {_kk2.backfill_nfl(_kc, past):,} rows (once)")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  kicker chart refresh failed: {exc}")

    # The DEEP fitters, weekly. `engine.journalfit` already refits every
    # sport off the journal on every settle pass — that is the universal
    # rung and it is not what this is. These three walk the HISTORY DB
    # through the sport's own engine, which is the stronger fit and the
    # slow one (one walk-forward per grid point, 21 per market), and
    # they were CLI-only: `--sport` defaults to mlb, so unless somebody
    # typed the flag only baseball had ever been deep-fitted. launch.py
    # flagged that on 2026-08-16 and it stayed true.
    #
    # It is worth automating because it is not a formality. Run against
    # the NFL's 329,434 ingested log rows for the first time on
    # 2026-08-27, the recency dial moved three of four markets on 20,000+
    # settled predictions each. Every fitter here has its own adoption
    # gate (MIN_SAMPLES, a Brier margin, a plateau check), so a sport
    # without the sample simply declines — the schedule can be generous
    # because the fitters are not.
    #
    # Wednesdays, and ORDER MATTERS: dial, then memory, then temperature
    # last, because the first two move the model the third is calibrating.
    # `refit_order` is the same sequence launch.py's command runs.
    # `today`, not the wall clock: every other weekday gate in this
    # function reads the parameter, and this one alone read the real
    # date — so on a Wednesday the test suite's fake July Saturdays
    # launched the REAL fitters against the box's history.db and hung
    # for 15 minutes (found 2026-09-02, a Wednesday).
    if today.weekday() == 2 and state.get("deep_attempted") != today.isoformat():
        # THE MARKER IS WRITTEN BEFORE THE WORK, and that is the whole
        # fix. On Wednesday 2026-09-02 the deep refit ran here, IN THE
        # SERVER PROCESS, for the first time in production. It loads
        # every ingested season and replays every prop week by week; the
        # process passed the unit's 1600 MB cap and the OOM killer took
        # it — the server, port and all. `last_done` is written at the
        # END of this function, so the day was never marked, systemd
        # restarted the unit three seconds later, the first cycle ran
        # the chores again, and the site cycled up-for-two-minutes,
        # dead-for-three from 01:24 to the afternoon: 223 kills, and the
        # StartLimit guard never fired because it counts restarts per
        # minute and this loop was slower than that.
        #
        # Two things follow. The attempt is recorded before it starts,
        # so a job that dies takes one day off rather than every cycle
        # of it. And the fitters run in a CHILD process (below), so if
        # the box cannot afford them the child is what the kernel
        # takes, and the site keeps serving.
        if updater_waiting():
            # Not into a restart (deploy/autoupdate.py waits for the weekly
            # job in progress): held, and started the moment it lands
            # (`launch_held`), the same day, its attempt not spent.
            _hold(state, state_path, "deep", today, log)
        elif heavy_running("deep"):
            # Nor beside the Lab (HEAVY_WEEKLY): held until it ends.
            _hold(state, state_path, "deep", today, log, behind=heavy_running("deep"))
        else:
            state["deep_attempted"] = today.isoformat()
            _save_state(state_path, state)
            try:
                for line in _run_deep_refit(log):
                    log(f"  {line}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  deep refit skipped: {exc}")
        # #77, answered on the box that can: does the market shrink help
        # or hurt the top of the likelihood board? The replay says the
        # top still underclaims after the fitted temperature (top-1 60.0%
        # claimed, 67.4% landed) while the page prints a number shrunk
        # halfway to the book — and only a join to HARVESTED CLOSES can
        # say whether that shrink is closing the gap or dragging good
        # numbers toward a lazy consensus. The dev box has no
        # odds_history, so the report refuses there and answers here,
        # weekly, in this log — where the question was going to be asked
        # anyway the next time the board had a big Sunday.
        try:
            from . import db as _sdb
            from .tdbook import board_priced, shrink_report
            _sc = _sdb.connect()
            try:
                for line in shrink_report(board_priced(_sc)):
                    log(f"  {line}")
            finally:
                _sc.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  shrink check skipped: {exc}")
        # #65's tracker, on the same weekly clock. devigfit measures how
        # the touchdown market's vig is SHARED OUT across prices — its
        # band table is where "the +455 to +800 band charges double" was
        # found — and it was CLI-only, so the finding could never
        # re-measure as closes accrued. It needs odds_history, refuses
        # thin splits itself, and answers on the box that harvests.
        try:
            from . import db as _vdb
            from .devigfit import collected, report_lines
            _vc = _vdb.connect()
            try:
                for _sp in ("nfl", "cfb"):
                    rows = collected(_vc, sport=_sp)
                    if not rows:
                        log(f"  devig bands ({_sp}): no joined closes on "
                            f"this box — the question stays open")
                        continue
                    log(f"  devig bands ({_sp}): {len(rows):,} player-weeks "
                        f"with a real close")
                    for line in report_lines(rows):
                        log(f"  {line}")
            finally:
                _vc.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  devig band check skipped: {exc}")
        # The ranking fitter behind every likelihood board that is not
        # running on a hand-measured constant: measures each market's
        # walk-forward AUC on this box's own logs and stores what the
        # sample supports. likely.rank_auc reads the store, so an MLB
        # shelf turns on HERE, where the logs are — the dev box has no
        # MLB logs at all and can never claim one.
        #
        # CFB joined the list on 2026-09-03. Its four yardage markets
        # walk the SHARED football chain and are measured on COLLEGE
        # logs, which is the whole discipline: the touchdown board once
        # wore the NFL's 0.721 because nobody had measured college, and
        # a yardage board shipped on the NFL's 0.761 would be the same
        # mistake with a different number.
        try:
            from . import db as _rkdb
            from .rankfit import context_report as _rank_ctx
            from .rankfit import measure as _rank_measure
            _rkc = _rkdb.connect()
            try:
                # ONE SPORT'S FAILURE IS ONE SPORT'S. Until 2026-09-15
                # the four measurements, the park report and the game
                # markets below shared one try: a walk that raised for
                # any sport skipped every sport after it AND the game
                # markets, and the log said "rank fit skipped" once. The
                # MLB moneyline shelf depends on the last thing in this
                # block running, so it has to run whatever came before.
                for _sp in ("mlb", "wnba", "nba", "cfb", "nhl", "cbb"):
                    try:
                        _rank_measure(_rkc, _sp, log=log)
                    except Exception as _rexc:  # noqa: BLE001
                        log(f"  ⚠️  rank fit {_sp} skipped: {_rexc}")
                # THE PARK A/B, ANSWERED WHERE THE LOGS ARE. The standing
                # finding (2026-08-31): the walk replays history in a
                # NEUTRAL stadium, so the venue layer the MLB handicapping
                # script wired in is invisible to the store's AUCs. The
                # one-liner that measures it was never pasted on the
                # droplet, so the question sat unanswered — now the weekly
                # log answers it by itself. It still WRITES NOTHING:
                # adoption is a decision for whoever reads the deltas.
                try:
                    _rank_ctx(_rkc, "mlb", log=log)
                except Exception as _cexc:  # noqa: BLE001
                    log(f"  ⚠️  park A/B report skipped: {_cexc}")
                # GAME MARKETS, the same discipline. engine.gamerank
                # replays each league's stored closes and writes the
                # moneyline / spread / total ranking into the same
                # store, so an MLB moneyline can earn its shelf on the
                # one box that holds the MLB games (Ethan, 2026-09-02:
                # "we have no money lines or spreads or totals").
                from .gamerank import measure_and_store as _game_rank
                for _sp in ("mlb", "nfl", "cfb"):
                    try:
                        _game_rank(_rkc, _sp, log=log)
                    except Exception as _gexc:  # noqa: BLE001
                        log(f"  ⚠️  game rank {_sp} skipped: {_gexc}")
            finally:
                _rkc.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  rank fit skipped: {exc}")
        # WHEN we bet, graded against the close — the cut that turns
        # "bet early" from folklore into this book's own instruction.
        try:
            from . import ledger as _clvled
            from .clvboard import leadtime_lines
            _cc = _clvled.connect()
            try:
                for line in leadtime_lines(_cc):
                    log(line)
            finally:
                _cc.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  lead-time CLV skipped: {exc}")

        # The per-sport Most Likely scoreboard — the standing order
        # ("don't stop testing each sport until the most likely for
        # each sport is making money") run as an instrument. One line
        # per sport, every week: calibration gap, ROI, and either a
        # verdict-eligible sample or the honest distance to one.
        try:
            from . import ledger as _lkled
            _lc = _lkled.connect()
            try:
                _rep = _lkled.likely_report(_lc)
                for _sp, _e in sorted((_rep.get("by_sport") or {}).items()):
                    line = (f"  likely book {_sp}: {_e['n']} settled, "
                            f"claimed {(_e['claimed'] or 0) * 100:.0f}% → "
                            f"landed {(_e['actual'] or 0) * 100:.0f}%, "
                            f"ROI {_e['roi'] * 100:+.1f}%")
                    log(line + ("" if _e.get("enough")
                                else f" ({_e.get('note', '')})"))
                    # The game rows, per market, under their sport —
                    # so a lean shelf that drags the book is named
                    # rather than averaged away.
                    for _mk, _g in sorted(
                            ((_rep.get("by_sport_market") or {})
                             .get(_sp) or {}).items()):
                        log(f"    {_mk}: {_g['n']} settled, claimed "
                            f"{(_g['claimed'] or 0) * 100:.0f}% → landed "
                            f"{(_g['actual'] or 0) * 100:.0f}%, ROI "
                            f"{_g['roi'] * 100:+.1f}%")
            finally:
                _lc.close()
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  likely scoreboard skipped: {exc}")
    # AND THE ROUND CONTINUES ON THE OTHER DAYS (2026-11-03). The weekly
    # job is a round of pieces now (engine/deepfit, "THE WEEKLY JOB FINISHES
    # IN PIECES"): Wednesday begins it, and a run stops itself inside the
    # chores' hour. Until this, whatever did not fit in Wednesday's hour
    # never ran at all, and the NFL, fourth in line, had not been
    # deep-fitted since late August. On any other day the job is started
    # again only while the round has pieces left, or when this week's never
    # began; marked before it starts, like Wednesday's, and never the
    # Wednesday-only scouts.
    elif state.get("deep_attempted") != today.isoformat() and _deep_due(state_path, today):
        if updater_waiting():
            _hold(state, state_path, "deep", today, log)
        elif heavy_running("deep"):
            _hold(state, state_path, "deep", today, log, behind=heavy_running("deep"))
        else:
            state["deep_attempted"] = today.isoformat()
            _save_state(state_path, state)
            try:
                for line in _continue_deep_refit(log):
                    log(f"  {line}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  deep refit (the round's next run) skipped: {exc}")

    # THE INVENTIONS, RE-MEASURED (engine/inventionfit). Ethan, 2026-10-22:
    # "Are all of our new data and changes being pushed to the most likely
    # bets too ... And the edge bets." Each invention moves Most Likely and
    # Edge once its saved verdict holds (engine/ideagate), and the verdicts
    # were saved by hand once, a third of a season in. Thursdays: Monday's
    # results are in, and Wednesday is the deep refit's. The attempt is
    # marked before the work, as the deep refit's is.
    if today.weekday() == 3 and state.get("inventions_attempted") != today.isoformat():
        if updater_waiting():
            # Not into a restart (HOLDABLE): an hour and more of it would
            # hold the new code that long. Started once it lands.
            _hold(state, state_path, "inventions", today, log)
        else:
            state["inventions_attempted"] = today.isoformat()
            _save_state(state_path, state)
            try:
                for line in _run_inventions(log):
                    log(f"  {line}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  inventions re-measure skipped: {exc}")

    # THE SIM GAMES' MAPS, MEASURED FIRST ANY DAY (2026-12-07): `maybe_sim_maps`.
    maybe_sim_maps(state, state_path, today, log)

    # THE BUG SCAN, once a day (engine/bugscan; Ethan, 2026-10-24: "we need a
    # debugging thing to scan for bugs"): crashes on people's screens, build
    # warnings and tracebacks, stale boards, the self-update and the site's
    # errors, mailed to the owner only when something needs a person.
    if state.get("bugscan_attempted") != today.isoformat():
        state["bugscan_attempted"] = today.isoformat()
        _save_state(state_path, state)
        try:
            for line in _run_bugscan(log):
                log(f"  {line}")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  bug scan skipped: {exc}")

    # THE REFEREES' TENDENCIES (engine/nflrefs; Ethan's D, 2026-10-24),
    # Tuesdays: Monday night's game is in the play-by-play by then, and the
    # week's assignments are named after it. Marked before the work.
    if today.weekday() == 1 and state.get("nflrefs_attempted") != today.isoformat():
        if updater_waiting():
            _hold(state, state_path, "refs", today, log)      # not into a restart (HOLDABLE)
        else:
            state["nflrefs_attempted"] = today.isoformat()
            _save_state(state_path, state)
            try:
                for line in _run_nflrefs(log):
                    log(f"  {line}")
            except Exception as exc:  # noqa: BLE001
                log(f"  ⚠️  referee tendencies skipped: {exc}")

    # BOOTSTRAP: a box holding a sport's logs with an EMPTY rank store
    # measures now rather than waiting for Wednesday — the same "fit it
    # now, not on Wednesday" precedent the CFB touchdown backfill set.
    # Without this, "most likely for MLB" ships and then sits dark for
    # up to a week on the one box that could light it.
    try:
        from . import db as _rbdb
        from .rankfit import load as _rank_load, measure as _rank_boot
        _rbs = _rank_load()
        _rbc = _rbdb.connect()
        try:
            for _sp in ("mlb", "wnba", "nba", "nhl", "cbb"):
                if any(k.startswith(f"{_sp}:") for k in _rbs):
                    continue
                have = _rbc.execute(
                    "SELECT COUNT(*) FROM player_game_logs WHERE sport=?",
                    (_sp,)).fetchone()[0]
                if have:
                    log(f"  rank store has no {_sp} entry and {have:,} "
                        f"log rows exist — measuring now, not Wednesday")
                    _rank_boot(_rbc, _sp, log=log)
        finally:
            _rbc.close()
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  rank bootstrap skipped: {exc}")

    # THE GAME MARKETS BOOTSTRAP, same precedent. Ethan, 2026-09-15: "MLB
    # most likely bets are only showing hits and total bases. There is
    # no money lines ... or game totals or anything like that." An MLB
    # moneyline reaches the board only once `gamerank` has written a
    # figure into the rank store, and the only thing that wrote one was
    # the Wednesday block above — so a box that missed a Wednesday, or
    # whose Wednesday block raised before it got there, showed no game
    # line for a week at a time. The prop shelves have bootstrapped since
    # 2026-08-31; the game shelf did not, and this is it catching up.
    # The marker is written BEFORE the work (the deep-refit rule) and
    # once a day (`game_rank_boot_due`), so a box whose closes cannot yet
    # clear the sample floor tries tomorrow rather than every pass.
    try:
        from . import db as _gbdb
        from .gamerank import measure_and_store as _game_boot
        from .rankfit import load as _grank_load
        if game_rank_boot_due(_grank_load(), state, today):
            _gbc = _gbdb.connect()
            try:
                have = _gbc.execute(
                    "SELECT COUNT(*) FROM games WHERE sport='mlb' "
                    "AND home_score IS NOT NULL").fetchone()[0]
                if have:
                    state.setdefault("game_rank_boot", {})["mlb"] = today.isoformat()
                    _save_state(state_path, state)
                    log(f"  rank store has no mlb game market and {have:,} "
                        f"scored games exist — measuring now, not Wednesday")
                    _game_boot(_gbc, "mlb", log=log)
            finally:
                _gbc.close()
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  game rank bootstrap skipped: {exc}")

    # Settle the one-sided quote journals against whatever stat rows the
    # ingests above just wrote, and refit each market's measured hold
    # once its sample clears the gate (engine/holdwatch — the number
    # that retires "vig assumed at 6%").
    #
    # OUTSIDE the NFL-season guard on purpose: it lived inside it at
    # first, which was fine while touchdowns were the only market and
    # became wrong the moment MLB home runs joined — baseball settles
    # from April, and a journal that only settles Aug-Feb would have
    # thrown a summer of quotes away. The pass is a handful of indexed
    # queries and a no-op when nothing is waiting, so running it daily
    # costs nothing.
    for _hsport, _hmarket in HOLD_MARKETS:
        try:
            from . import db as _qdb
            from . import holdwatch as _hw
            _qconn = _qdb.connect()
            _ns = _hw.settle(_qconn, sport=_hsport, market=_hmarket)
            if _ns:
                log(f"  hold journal ({_hsport} {_hmarket}): {_ns} quote(s) settled")
            _fit = _hw.fit(_qconn, sport=_hsport, market=_hmarket)
            if _fit:
                log(f"  hold measured ({_hsport} {_hmarket}): "
                    f"{_fit['hold'] - 1:.1%} off {_fit['n']:,} settled quotes")
        except Exception as exc:  # noqa: BLE001
            log(f"  ⚠️  hold journal ({_hsport} {_hmarket}) skipped: {exc}")

    # Keep the fetch cache from growing without bound (a season of
    # per-game files runs to thousands). Never blocks the chores.
    try:
        prune_cache(log=log)
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  cache prune skipped: {exc}")

    # Boards whose surface is retired leave the public path too — a file
    # nothing rebuilds is a page frozen at its last build, still served.
    try:
        remove_retired_boards(log=log)
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  retired-board sweep skipped: {exc}")

    # The book report card (roadmap #7) — which book prices sharpest,
    # measured off our own snapshots. Daily because the chores are; the
    # numbers move on a weekly rhythm and the page says when they were
    # cut. Facts about BOOKS only, which is why the gate publishes it
    # free (see FREE_FILES).
    try:
        from . import booksharp, gate
        doc = booksharp.payload()
        if doc.get("books"):
            gate.publish(doc, Path("web/data/bookreport.json"),
                         "bookreport.json")
            log(f"  book report: {sum(1 for b in doc['books'] if b['ranked'])}"
                f" book(s) ranked")
    except Exception as exc:  # noqa: BLE001
        log(f"  ⚠️  book report skipped: {exc}")

    # PLAYER FACES, EVERY SPORT. Ethan, 2026-09-04: "I see some players
    # on nfl don't have any."
    #
    # `facesfill` has existed since 2026-08-18 and had NEVER RUN ON A
    # SCHEDULE — no caller in launch.py, no line in any deploy script,
    # only a human typing it. Its own docstring explains why nothing else
    # can do this job: the photo URL is captured DURING ingest, and
    # ingest skips days it has already stored, so a player whose days
    # were all stored before faces existed can never pick one up. That is
    # a one-way ratchet, and the only thing that releases it is this,
    # running.
    #
    # Measured in this checkout: `player_assets` held 5,766 college rows
    # and NOT ONE for nfl, mlb, nba or wnba — which is exactly what the
    # facesfill header predicts ("NOTHING has ever written NFL rows to
    # that table"). The fantasy player profile reads that table for its
    # face, so those cards drew initials while the identifiers to build a
    # URL sat in the same database.
    #
    # HERE RATHER THAN IN THE NIGHTLY, because this function is the
    # once-a-day hook BOTH paths call — `nightly_run`'s first step and
    # the server's own `_startup_chores`/`_background_refresher`. Wiring
    # it to the nightly alone would leave it unrun on any box where the
    # nightly is the thing that broke, which is the failure mode this
    # module's docstring is about.
    #
    # Never fatal and safe to repeat: `upsert_player_assets` keys on
    # (sport, player) and an empty value never clobbers a stored one, so
    # the worst case of a bad day is the faces it already had.
    try:
        import facesfill
        from . import db as _fdb
        _fconn = _fdb.connect()
        _filled = []
        # College for the carry chart's players (facesfill.chart_rows);
        # the NFL pass fills the route and carry charts' as well.
        for _sport in ("nfl", "mlb", "nba", "wnba", "cfb", "cbb"):
            try:
                _n, _before, _after = facesfill.fill(_fconn, _sport)
            except Exception as exc:                          # noqa: BLE001
                log(f"  ⚠️  faces ({_sport}) skipped: {exc}")
                continue
            if _after > _before:
                _filled.append(f"{_sport} {_before}->{_after}")
        log("  faces: " + (", ".join(_filled) if _filled
                           else "nothing new to fill"))
    except Exception as exc:                                  # noqa: BLE001
        log(f"  ⚠️  faces backfill skipped: {exc}")

    # ONCE A DAY, WHATEVER HAPPENS AFTER (audit F-8). The day is marked done
    # only on a good ingest, so a failed MLB ingest re-ran this whole list
    # every cycle — and with it the PAID harvest, each run on a fresh day
    # budget. The stamp is written BEFORE the call and saved at once, so a
    # crash inside the harvest does not buy it again either.
    if harvest:
        if state.get("harvest_attempted") != today.isoformat():
            state["harvest_attempted"] = today.isoformat()
            _save_state(state_path, state)
            _maybe_harvest(yesterday, log)

    if state_path == STATE_PATH and _backup_due(state, today):
        # Real runs only — an injected state path means a test harness, and
        # tests must never write archives into the working tree.
        # DETACHED (audit F-5): the sqlite backup API copied a ~3.5 GB
        # history.db and deflated it on the refresher thread while every
        # board waited. It is a weekly child like the fitters now, logged
        # by reap_children when it lands; marked as attempted when started.
        # Not into a restart (HOLDABLE): held, and started once it lands.
        if updater_waiting():
            _hold(state, state_path, "backup", today, log)
        else:
            state["last_backup"] = today.isoformat()
            for line in _spawn_module("engine.backupzip", log, (today.isoformat(),)):
                log(f"  {line}")

    if ingest_ok:
        state["last_done"] = today.isoformat()
    # On ingest failure the day stays unmarked (so the next cycle retries)
    # but the rest of the state — e.g. the backup timestamp — persists.
    _save_state(state_path, state)
    return True
