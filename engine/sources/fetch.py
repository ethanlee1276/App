"""Cached HTTP fetching for CSV data sources.

Downloads are cached under ``data/cache/`` so repeated engine runs don't re-hit
the network. Uses only the standard library (``urllib``), which honours the
environment's ``HTTPS_PROXY`` and system CA bundle automatically. Transparently
decompresses ``.gz`` payloads.
"""

from __future__ import annotations

import csv
import functools
import gzip
import io
import os
import threading
import time
import urllib.request
from pathlib import Path

CACHE_DIR = Path(__file__).resolve().parents[2] / "data" / "cache"
USER_AGENT = "qellys-book/0.1 (+nflverse loader)"

#: Some hosts reject an unfamiliar User-Agent outright. Passing this as
#: ``user_agent`` sends NO header, so urllib supplies its own default —
#: which is what every ESPN endpoint here accepts.
#:
#: Measured 2026-08-08 from Ethan's machine, same URL, same second:
#:     User-Agent: qellys-book/0.1   ->  HTTP 403 Forbidden
#:     urllib's default              ->  200, 1 game
#:
#: This is not a disguise. It identifies the client honestly as a Python
#: script; the custom string was simply unfamiliar enough to trip a rule.
DEFAULT_AGENT = object()
DEFAULT_TTL = 12 * 3600  # re-download at most twice a day


class DataUnavailable(RuntimeError):
    """Raised when a required feed cannot be fetched and has no local cache.

    Carries ``status`` — the HTTP status when the failure was an HTTP error,
    and None when it was a timeout, a DNS failure, a refused CONNECT or
    anything else that never got a response.

    WHY A CALLER NEEDS THIS. "The server said no such file" and "I could not
    reach the server" need opposite responses, and a message that guesses
    between them sends the reader the wrong way. `load_weekly_stats` told
    Ethan that GitHub release access was "blocked by this environment's
    egress policy" and to export the file locally — on a machine with a
    working connection, whose own last-error line in the same message read
    `HTTP Error 404: Not Found`. The file was not blocked, it does not exist:
    nflverse publishes a season's player stats once games have been played,
    and the 2026 season had not started. The suggested export reads the same
    release and would have failed identically.
    """

    def __init__(self, *args, status: int | None = None):
        super().__init__(*args)
        self.status = status


class NotTheFeed(DataUnavailable):
    """The address answered, with something that is not its page (no JSON, an error's body, names nobody can read)."""


def _status_of(exc: BaseException) -> int | None:
    """The HTTP status behind a fetch failure, if there was a response."""
    code = getattr(exc, "code", None)
    return code if isinstance(code, int) else None


def release_unavailable(what: str, season: int, local: Path | str,
                        exporter: str, urls, last_err) -> DataUnavailable:
    """The right error for a missing nflverse release, chosen by what the
    server actually said.

    Three loaders — weekly stats, depth charts, injuries — each carried the
    same hardcoded sentence: "unavailable here (GitHub release access is
    blocked by this environment's egress policy), export it with
    nfl_data_py". That is one of the two possible causes stated as though it
    were known, and when it is the wrong one the advice is worse than
    nothing: the export reads the very same release, so it fails the same
    way. It reached Ethan's Mac, on a working connection, directly above its
    own `HTTP Error 404: Not Found`.

    404 means the file is not there. For a season whose games have not been
    played that is the expected answer and nothing to act on. Anything else
    — a refused CONNECT, a timeout, a 403 from a proxy — means we never got
    an answer, and exporting elsewhere is exactly the right move.
    """
    status = getattr(last_err, "status", None)
    tried = ", ".join(urls)
    if status == 404:
        return DataUnavailable(
            f"nflverse has not published {what} for {season} (HTTP 404). "
            f"These appear once games have been played, so before a season's "
            f"Week 1 this is the expected answer rather than something to "
            f"fix. If {season} is already under way, check whether nflverse "
            f"renamed the release.\n(tried: {tried})",
            status=404)
    return DataUnavailable(
        f"{what.capitalize()} for {season} could not be fetched — the request "
        f"never got an answer, so this is a reachability problem and not a "
        f"missing file. If that is this container's egress policy, export "
        f"them once where GitHub is reachable and save to {local}:\n"
        f"    import nfl_data_py as nfl\n"
        f"    {exporter}\n"
        f"(last error: {last_err})",
        status=status)


def _cache_path(name: str) -> Path:
    return CACHE_DIR / name


#: How long after the start of a game's day its league may still move a rebound, an assist or a shot in the box
#: score: to the end of the day after.
CORRECTED_H = 48


def copy_is_early(names, day: str, now: float | None = None, hours: float = CORRECTED_H) -> bool:
    """Was the newest stored copy of a game's box score (any of the cache files ``names``) taken before the league
    had finished correcting the ``day`` (ISO), now that it has?

    A FINISHED GAME'S BOX SCORE IS NOT FINAL THE NIGHT IT IS PLAYED (28 December 2026). Its copy is taken minutes
    after the last whistle and kept a month, so the corrections of the next day never reached the record: 31
    parlay legs and 12 game report picks since 14 November stand on a number the public box score no longer
    shows. A reader that opens the day again asks for such a copy once more, and never after that. False with no
    copy on file (the reader asks anyway) and while the day can still be corrected."""
    import datetime as _d
    try:
        due = _d.datetime.fromisoformat(str(day)[:10]).timestamp() + hours * 3600
    except ValueError:
        return False
    taken = 0.0
    for name in ([names] if isinstance(names, str) else names):
        try:
            taken = max(taken, _cache_path(name).stat().st_mtime)
        except OSError:
            continue
    return bool(taken) and taken < due <= (time.time() if now is None else now)


#: Cache files that are lookups, not data: a meme coin's pair snapshot or
#: its RugCheck report, read for a few seconds or minutes and never again.
#: Prefix → seconds a file is kept. Everything else in data/cache (season
#: CSVs, play-by-play, line_history.jsonl) is data the models train on and
#: is never touched here. 18 GB of these two prefixes filled the droplet's
#: disk on 2026-10-01 and stopped every board. A member's look-up of any coin
#: (engine/cryptolookup) writes one a coin and one a search, eight a minute at
#: most: two days of those is all the last-copy answer needs.
EPHEMERAL_CACHE = {"dex_pairs_": 3600, "rug_": 86400, "cg_search_": 2 * 86400, "cg_coin_": 2 * 86400}
#: What a write cut off by a restart leaves beside the file it was for (`keep_copy`): cleared after a day.
TMP_KEPT_S = 86400
#: How often the cycle's prune may walk the directory.
PRUNE_EVERY_S = 600
_PRUNED_AT = [0.0]


def prune_ephemeral(cache_dir: Path | None = None, force: bool = False,
                    now: float | None = None) -> dict:
    """Delete EPHEMERAL_CACHE files past their age. Never raises.

    Throttled to once per PRUNE_EVERY_S, because the refresh cycle calls
    it every time. Returns {"ran", "removed", "freed"}."""
    import os
    now = time.time() if now is None else now
    if not force and now - _PRUNED_AT[0] < PRUNE_EVERY_S:
        return {"ran": False, "removed": 0, "freed": 0}
    _PRUNED_AT[0] = now
    removed = freed = 0
    try:
        with os.scandir(cache_dir or CACHE_DIR) as it:
            for e in it:
                keep = next((age for pre, age in EPHEMERAL_CACHE.items()
                             if e.name.startswith(pre)), TMP_KEPT_S if e.name.endswith(".tmp") else None)
                if keep is None or not e.is_file(follow_symlinks=False):
                    continue
                try:
                    st = e.stat(follow_symlinks=False)
                    if now - st.st_mtime > keep:
                        os.unlink(e.path)
                        removed += 1
                        freed += st.st_size
                except OSError:
                    continue
    except OSError:
        pass
    return {"ran": True, "removed": removed, "freed": freed}


def keep_copy(path: Path, text: str) -> bool:
    """Write ``text`` beside ``path``, then swap it in; False when it could not be written.

    The copy on the disk is what every reader falls back on, so it is replaced whole or not at all. A plain write over
    it on a full disk (1 October 2026) left nflverse's games.csv cut short, and every reader trusted the stub for its
    whole TTL: the NFL board skipped its build for ten hours on a game day. The JSON readers still wrote that way until
    30 December: a full disk, or a restart in the middle of a write, cost them the last good copy, and the disk's error
    was raised at a caller who had asked for a page the feed had just answered. The name beside carries the writer
    (process and thread), since two builds and the server fetch the same files at once."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident():x}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def not_the_file(text: str, cache_name: str, path: Path | None = None) -> str:
    """Why an answer is not the file that was asked for, in words, or "" when it may be.

    AN EMPTY PAGE IS NOT AN EMPTY TABLE (30 December 2026, made to happen with a stand-in feed). A host that is having
    a bad minute answers 200 with nothing, with its own web page, or with half of the file, and that was kept over the
    last good copy for the copy's whole time, twelve hours for nflverse's tables: an NFL injury report with nobody on
    it holds nobody, and an empty roster has no club for anyone. Only what can't be right is turned away: nothing at
    all; a web page where JSON or a table was asked for; JSON that never closes; a table with its header alone where
    the copy has rows (a season's file gains rows, it never loses them all)."""
    head = text[:400].lstrip("\ufeff \t\r\n").lower()
    if not head:
        return "an empty page"
    if not cache_name.endswith((".json", ".csv")):
        return ""
    if head.startswith(("<!doctype html", "<html")):
        return "a web page"
    if cache_name.endswith(".json"):
        return "half a page" if head[0] in "{[" and text.rstrip()[-1:] not in ("}", "]") else ""
    if path is None or not path.exists():
        return ""
    if "\n" not in text.strip():
        with open(path, encoding="utf-8", errors="replace") as fh:
            if fh.readline().strip() and fh.readline().strip():
                return "a table without a single row"
    # ITS LAST LINE HAS NO END AND TOO FEW COLUMNS: the table was cut on its way. The whole one we have stays; `fetch_csv`
    # downloads again when there was none.
    if text[-1:] not in "\r\n" and _columns(text[text.rfind("\n") + 1:]) < _columns(text[:text.find("\n")]):
        return "a table cut short"
    return ""


def _columns(line: str) -> int:
    return len(next(csv.reader([line]), []))


def has_columns(*needs):
    """``fetch_text``'s ``good`` for a table: what it lacks, in words, or "". One of ``needs`` may be a tuple: any will do.

    A TABLE THAT LOST A COLUMN IS READ AS NOUGHTS (30 December 2026: the NFL's real build, one column of nflverse's
    tables under another name at a time). Without "receiving_yards" every receiver had caught for 0 yards, without
    "player_display_name" the season's games belonged to nobody and the board stood on last season's, and a schedule
    without "away_team" published two games against no one: nothing stopped and nothing said so. nflverse has renamed
    columns before ("recent_team", "interceptions")."""
    def good(text: str) -> str:
        have = set(next(csv.reader([text.lstrip("\ufeff").split("\n", 1)[0].strip()]), []))
        gone = [n if isinstance(n, str) else n[0] for n in needs if not have & ({n} if isinstance(n, str) else set(n))]
        return "a table without its " + ", ".join(gone) if gone else ""
    return good


def fetch_text(url: str, cache_name: str, ttl: int = DEFAULT_TTL,
               timeout: int = 45, user_agent=USER_AGENT,
               headers: dict | None = None, good=None) -> str:
    """Return the text body of ``url``, caching it under ``cache_name``.

    If a fresh cache exists it is used. On a network failure a stale cache is
    used if present; otherwise :class:`DataUnavailable` is raised.

    ``headers`` are sent beside the User-Agent: a venue that serves a big
    page compressed only (Polymarket, 2026-11-14: "send the header
    Accept-Encoding: gzip") is asked for it, and a gzip body is unpacked
    below whoever asked.

    ``good(text)``: what is wrong with the page in words, or "" (`has_columns`); a wrong one is not kept.
    """
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(cache_name)

    # 0 <= : a copy dated in the future was written while the box's clock ran ahead, and nothing was asked for again
    # until that hour came (30 December 2026).
    if path.exists() and 0 <= time.time() - path.stat().st_mtime < ttl:
        return path.read_text(encoding="utf-8", errors="replace")

    try:
        sent = ({} if user_agent is DEFAULT_AGENT
                else {"User-Agent": user_agent})
        sent.update(headers or {})
        req = urllib.request.Request(url, headers=sent)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        if url.endswith(".gz") or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        text = raw.decode("utf-8", errors="replace")
        odd = not_the_file(text, cache_name, path) or (good(text) if good else "")
        if odd:
            raise ValueError(f"answered with {odd}, {len(raw)} byte(s)")      # the last copy, as for no answer
        STALE_SERVED.pop(cache_name, None)
        keep_copy(path, text)        # the fresh download is this caller's even when the disk would not take it
        return text
    except Exception as exc:  # network blocked / offline
        if path.exists():
            STALE_SERVED[cache_name] = {"at": time.time(), "status": _status_of(exc),
                                        "error": f"{type(exc).__name__}: {exc}"[:240]}
            return path.read_text(encoding="utf-8", errors="replace")
        raise DataUnavailable(f"Could not fetch {url}: {exc}",
                              status=_status_of(exc)) from exc


#: ESPN'S TWO DOORS TO ONE FEED (2026-12-04). site.api.espn.com has refused the box since 17:40Z on 2 December while
#: site.web.api.espn.com answers the same paths (engine/sources/espnhoops has read basketball through it since 3
#: December). Football's scoreboard and summaries still asked only the refused door, so Thursday's KC at LA never got
#: its final and its sim was never graded.
ESPN_API_HOST = "https://site.api.espn.com/"
ESPN_WEB_HOST = "https://site.web.api.espn.com/"
#: How long a refusal from the site API sends fetch_json's ESPN readers to the web door first (this process's own).
API_REST_S = 1800
_API_RESTING_UNTIL = [0.0]


def fetch_espn_text(url: str, cache_name: str, ttl: int = DEFAULT_TTL, user_agent=DEFAULT_AGENT, fetch=None) -> str:
    """`fetch_text` for an ESPN site.api address that, when the ask fails, asks the same path on ESPN's web host
    under the same cache name before settling for the old copy. Any other address reads exactly as `fetch_text`.
    ``fetch`` is the caller's own `fetch_text` (looked up where it is called, so a stand-in there is used)."""
    fetch = fetch or fetch_text
    before = STALE_SERVED.get(cache_name)
    try:
        text = fetch(url, cache_name, ttl=ttl, user_agent=user_agent)
    except DataUnavailable:
        if not url.startswith(ESPN_API_HOST):
            raise
        text = None
    else:
        failed = STALE_SERVED.get(cache_name)
        if not url.startswith(ESPN_API_HOST) or failed is None or failed is before:
            return text
    web = ESPN_WEB_HOST + url[len(ESPN_API_HOST):]
    try:
        return fetch(web, cache_name, ttl=0, user_agent=user_agent)
    except DataUnavailable:
        if text is None:
            raise
        return text


#: WHY A COPY WAS HANDED BACK OLD (2026-12-03). `fetch_text` answers a failed ask with the last copy it kept, and
#: says nothing: on 2 December ESPN stopped answering the box at about 17:40Z and every live scoreboard kept serving
#: that copy, rewritten every few seconds with a fresh stamp, so the NBA's games read "7:00 PM" an hour after tip
#: (Ethan: "none of the nba games are showing they are live"). Each failed ask that fell back to a copy is noted
#: here under its cache name, with what went wrong, until an ask under that name next succeeds; `copy_age` says how
#: old the copy is. A reader on a live clock checks both (livescore_build.build).
STALE_SERVED: dict = {}


def copy_age(cache_name: str, now: float | None = None) -> float | None:
    """Seconds since the copy kept under ``cache_name`` was written, or None when there is none."""
    try:
        return max(0.0, (time.time() if now is None else now) - _cache_path(cache_name).stat().st_mtime)
    except OSError:
        return None


def fetch_json(url: str, cache_name: str, ttl: int = DEFAULT_TTL,
               timeout: int = 45, user_agent=USER_AGENT, headers: dict | None = None, stale_ok: bool = True,
               good=None):
    """Fetch JSON, and refuse to cache anything that isn't.

    ``fetch_text`` writes whatever the server returned straight to disk. If
    a host answers a wrong path with an HTML error page or an empty body —
    which is what a guessed CDN path does — that garbage becomes the cached
    answer for the whole TTL, and every caller after it fails with a
    JSONDecodeError pointing at column 1 rather than at the real problem.

    So: parse first, cache second, and delete a cache entry that no longer
    parses. A poisoned cache should cost one request to recover from, not
    six hours.

    ``good(page)``: a test only the page's own reader can make (`reads`); a page that fails it is not kept either.
    """
    import json as _json
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(cache_name)

    if path.exists() and 0 <= time.time() - path.stat().st_mtime < ttl:         # 0 <= : see fetch_text
        try:
            return _json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            path.unlink(missing_ok=True)          # poisoned — go to the wire

    sent = ({} if user_agent is DEFAULT_AGENT
            else {"User-Agent": user_agent})
    # ``headers`` beside it, as fetch_text takes them: ESPN's injury board is 8.8 MB a read unpacked, and asked
    # for gzip (step ACT) it comes packed; a gzip body is unpacked just below whoever asked.
    sent.update(headers or {})

    def read(where: str) -> str:
        req = urllib.request.Request(where, headers=sent)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", errors="replace")

    # ESPN'S OTHER DOOR, FOR EVERY JSON READER (8 December 2026). site.api.espn.com has refused the box since 2
    # December and site.web.api.espn.com answers the same paths; fetch_espn_text gave the text readers the second
    # door, but every JSON reader (the injury boards, the NFL's news, the rosters, the standings, the NHL's starting
    # goalies, college's data) still asked only the refused one and answered with its last copy, so on 8 December
    # the Injuries & News page read "These designations are 6 days old". A reader that takes a last copy (stale_ok)
    # now asks the same path at the web door, under the same name, before it settles for the copy; while the site
    # API has refused (401, 403, 429) within API_REST_S it goes to the web door first. A reader that keeps its own
    # doors (stale_ok=False: espnhoops) is left to them.
    doors = [url]
    if stale_ok and url.startswith(ESPN_API_HOST):
        web = ESPN_WEB_HOST + url[len(ESPN_API_HOST):]
        doors = [web, url] if _API_RESTING_UNTIL[0] > time.time() else [url, web]

    def copy():
        """The last copy, or None: there is none, or it does not parse (then it goes, and the next read asks)."""
        try:
            return _json.loads(path.read_text(encoding="utf-8"))
        except OSError:
            return None
        except ValueError:
            path.unlink(missing_ok=True)
            return None

    # AN ANSWER THAT IS NOT THE PAGE IS A DOOR THAT DID NOT ANSWER (30 December 2026, made to happen with a stand-in
    # web). A 503 was answered with the last copy; a 200 that held a web page, nothing at all or half a page was raised
    # past it, and `{}`, null or an error in JSON was kept OVER it. Only the web door's answers were looked at. With
    # ESPN's first door open, one such answer from the injury board cost the NBA's board its list of who is out, and a
    # man ruled out was picked again. Every door is now held to the same: the next door, then the last copy.
    first_exc, old = None, copy()
    for where in doors:
        try:
            text = read(where)
        except Exception as exc:                                      # noqa: BLE001
            first_exc = first_exc or exc
            if where.startswith(ESPN_API_HOST) and _status_of(exc) in (401, 403, 429):
                _API_RESTING_UNTIL[0] = time.time() + API_REST_S
            continue
        try:
            data = _json.loads(text)
        except ValueError:
            head = text.strip()[:70].replace("\n", " ")
            first_exc = first_exc or NotTheFeed(
                f"{where} did not return JSON — got {len(text)} byte(s) starting "
                f"{head!r}. Nothing was cached.")
            continue
        if not_the_feed(data, old, where != url or url.startswith(ESPN_API_HOST)) or (good and not good(data)):
            first_exc = first_exc or NotTheFeed(
                f"{where} answered with something other than {url}'s feed. Nothing was cached.")
            continue
        keep_copy(path, text)
        return data
    # ``stale_ok=False``: a refused read says so instead of answering with the last copy (espnhoops tries ESPN's
    # other doors first, 3 December 2026).
    if stale_ok and old is not None:
        return old
    exc = first_exc
    if isinstance(exc, DataUnavailable):
        raise exc
    raise DataUnavailable(f"Could not fetch {url}: {exc}",
                          status=_status_of(exc)) from exc


#: The keys of the error ESPN answers with in place of a page ({"code": 404, "message": ...}).
_ERROR_KEYS = frozenset({"code", "message", "detail", "details", "error", "errors", "status", "statusCode",
                         "description", "type", "timestamp", "path", "debug", "trace", "messageNumber", "traceId"})


def not_the_feed(data, old, espn: bool = True) -> bool:
    """True when an answer must not replace the last copy kept under the same name.

    Any address, where there is a copy: null, a number or a word, nothing (``{}``), an error's own body, or a list
    where the copy is a dictionary (or the other way about). ESPN's (``espn``): any of the first with or without a
    copy, a page sharing no top-level key with the copy, or one that empties every list the copy had filled. The last
    is the one that matters: an injury board of nobody hurt would clear every Out on the site, where the old copy only
    keeps them (and says how old it is)."""
    if not isinstance(data, (dict, list)) or (isinstance(data, dict) and (not data or set(data) <= _ERROR_KEYS)):
        return espn or bool(old)
    if old and isinstance(old, (dict, list)) and type(data) is not type(old):
        return True
    if not espn:
        return False
    if not isinstance(old, dict) or not isinstance(data, dict) or not old:
        return False
    if not set(old) & set(data):
        return True
    filled = [k for k, v in old.items() if isinstance(v, list) and v]
    return bool(filled) and all(not data.get(k) for k in filled)


#: What a row its parser was not written for raises. Never DataUnavailable: that is a read that failed already.
ODD_ROW = (AttributeError, IndexError, KeyError, TypeError, ValueError)
_ODD_SAID: set[str] = set()


def _each_row(parse, page, keys: tuple) -> tuple:
    """``(what the rows give together, rows read, rows left out)``, one row of ``page[keys[0]]`` at a time."""
    rows = page.get(keys[0]) if keys and isinstance(page, dict) else None
    if not isinstance(rows, list):
        return None, 0, 1
    out, read, lost = None, 0, 0
    for row in rows:
        def one(r):
            return parse({**page, keys[0]: [r]})
        try:
            got, n, bad = one(row), 1, 0
        except ODD_ROW:
            got, n, bad = _each_row(one, row, keys[1:])      # its own rows, where it has some
        read, lost = read + n, lost + bad
        if got:
            out = got if out is None else ({**out, **got} if isinstance(got, dict) else out + got)
    return out, read, lost


def row_by_row(*keys: str):
    """A parser of a page of rows: ONE ROW IT CANNOT READ COSTS THAT ROW, NEVER THE PAGE (30 December 2026).

    One game listed as null, or with a side that has no club yet, stopped a whole league's build, and the live scores of
    every game with it: of 7,651 changes made to one row at a time over fourteen parsers, 421 ended that way.
    ``keys`` name the page's list of rows, then the list inside a row where one man should not cost his club
    ("injuries", "injuries"). The page is read whole first; only a page that will not be is read row by row, and what
    was left out is printed (once a process for the same words). With no ``keys``, or when no row can be read, the page
    is a failed read (:class:`DataUnavailable`), which every caller answers already: it keeps what it has, and says so.
    A page that changed its shape must never pass for a day without a game."""
    def wrap(parse):
        @functools.wraps(parse)
        def read(page, *args, **kwargs):
            try:
                return parse(page, *args, **kwargs)
            except ODD_ROW as exc:
                got, n, lost = _each_row(lambda p: parse(p, *args, **kwargs), page, keys)
                why = f"{type(exc).__name__}: {str(exc)[:80]}"
                if not got:
                    raise DataUnavailable(f"{parse.__module__}.{parse.__name__} could not read the page "
                                          f"({why})") from exc
                said = f"  {parse.__module__}.{parse.__name__}: {lost} of {n + lost} row(s) could not be read and " \
                       f"were left out ({why})"
                if said not in _ODD_SAID:
                    _ODD_SAID.add(said)
                    print(said)
                return got
        return read
    return wrap


def _listed(page, keys: tuple) -> int:
    rows = page.get(keys[0]) if isinstance(page, dict) else None
    if not isinstance(rows, list):
        return 0
    return len(rows) if len(keys) == 1 else sum(_listed(row, keys[1:]) for row in rows)


def reads(parse, *keys: str):
    """``fetch_json``'s ``good`` for a page of rows (``keys`` as `row_by_row`'s): the page has its list, and where rows
    are listed ``parse`` makes something of at least one.

    A PAGE WHOSE FIELDS CHANGED THEIR NAMES IS STILL A PAGE (30 December 2026). One name at a time was changed in each
    source of the NBA's and the NHL's builds: an injury board without its "status" left nobody out, so a man ruled out
    was picked, and a schedule without its "competitors" read "offseason" over a full board. Nothing was said."""
    def good(page) -> bool:
        if not isinstance(page, dict) or not isinstance(page.get(keys[0]), list):
            return False
        try:
            return bool(parse(page)) or not _listed(page, keys)
        except DataUnavailable:
            return False
    return good


def fetch_csv(url: str, cache_name: str, **kw) -> list[dict]:
    """Fetch a CSV and return it as a list of row dicts.

    BOM-stripped, same as `load_local_csv` and for the same reason: a
    hand-exported file lands on this cache path and is served by the
    stale-fallback, and a leading BOM before a quoted first header cell
    breaks the quoting and shifts every column by one.
    """
    text = fetch_text(url, cache_name, **kw)
    rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
    # A LAST ROW MISSING COLUMNS IS A FILE CUT MID-LINE (2026-10-01: a full
    # disk truncated cached nflverse files). Download it again, at most
    # hourly per file, and keep the fresh copy only if it reads whole.
    if (rows and kw.get("ttl") != 0 and _cut_mid_line(rows)
            and time.time() - _CSV_REFETCHED.get(cache_name, 0.0) > CSV_REFETCH_EVERY_S):
        _CSV_REFETCHED[cache_name] = time.time()
        try:
            again = fetch_csv(url, cache_name, **{**kw, "ttl": 0})
            if again and not _cut_mid_line(again):
                return again
        except Exception:                                     # noqa: BLE001
            pass
    return rows


#: When each cut-short CSV was last downloaded again.
_CSV_REFETCHED: dict = {}
CSV_REFETCH_EVERY_S = 3600


def _cut_mid_line(rows: list[dict]) -> bool:
    last = rows[-1]
    return None in last or any(v is None for v in last.values())


def load_local_csv(path: str | Path) -> list[dict]:
    """Read a CSV the user has supplied locally (e.g. a stats export)."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    # utf-8-sig semantics: a leading BOM before a quoted first header cell
    # otherwise breaks the quoting and shifts every column by one.
    return list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
