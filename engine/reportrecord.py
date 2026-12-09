"""How our game reports have done: every finished game's fact check, in one list (2026-11-16).

Ethan, 2026-11-16: "think about what users would want to see after the game's
over ... they'd probably want to see if the data we were giving them were
correct or not, and the read we had was correct or not ... So we need to fact
check ourselves after the game's over and see if we were correct or not";
and before it, "people should be able to go back and still look at this data
and see if we were right or not."

Every finished game's report is graded on its box score and kept for good
(engine/reportgrade, engine/reportfacts, engine/reportarchive). This module
reads that archive back as the reports' own record: one row a game, newest
first, and the totals over them, by league (the Report Picks page's "How our
reports did"; not My Bets' report card, engine/reportcard, which is yours):

  * the call on who wins, right or wrong; our team ratings' own pick and the
    simulation's, each right or wrong;
  * the reads, right of graded, in all and by kind (matchups, breakout
    candidates, fades, starters, angles, offense against defense, how the game
    would go);
  * the lines against the final (who covered, which side of the total);
  * the injury report, right and wrong, and the regulars it missed;
  * the touchdown chances: how many scored, against how many our chances said.

Counts and names only — never a read's words, a pick or a price, which stay
in the archived report a member opens (/api/report_archive). So the record is
free (/api/report_record): our record on our own reports, for anyone to check.

The rows are kept in an index beside the archive (`report_archive/<league>/
index.json`), rebuilt for a file only when the file changed; the build writes
it after each archive save, the server only reads it. Standard library only;
nothing here raises past `refresh`, which a build calls.
"""
from __future__ import annotations

import datetime as _dt
import gzip
import json
import os
from pathlib import Path

INDEX = "index.json"
#: Bumped when a row's shape changes, so every row is read again once. 2: the
#: call's chance and our ratings' own, for how sure we were (`calibration`).
ROW_VERSION = 2
#: How sure we were, in tenths: a pick at 0.64 sits in the 60s.
BANDS = (50, 60, 70, 80, 90)
#: The rows the record sends: the newest this many.
CARD_ROWS = 400
#: The recent window the record totals beside the whole archive.
RECENT_DAYS = 30


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v else None


def _pair(right, n) -> list:
    return [int(right or 0), int(n or 0)]


def row_of(doc: dict) -> dict | None:
    """One archived game as a row: counts and names, nothing paid."""
    if not isinstance(doc, dict) or not isinstance(doc.get("report"), dict):
        return None
    rep = doc["report"]
    gr = rep.get("graded") or {}
    if gr.get("status") != "graded":
        return None
    away, home = doc.get("away") or rep.get("away"), doc.get("home") or rep.get("home")
    if not away or not home:
        return None
    names = {away: away, home: home}
    win: dict = {}
    for s in rep.get("sections") or []:
        for b in s.get("blocks") or [] if s.get("key") == "verdict" else []:
            if isinstance(b, dict) and b.get("type") == "winner":
                win = b
                if b.get("team") and b.get("name"):
                    names[b["team"]] = b["name"]
                if b.get("other") and b.get("other_name"):
                    names[b["other"]] = b["other_name"]
    fin = doc.get("final") or {}
    row: dict = {"v": ROW_VERSION, "date": str(doc.get("date") or rep.get("date") or "")[:10],
                 "game": f"{away}@{home}", "away": away, "home": home, "names": names,
                 "final": {"away": _f(fin.get("away")), "home": _f(fin.get("home"))},
                 "reads": _pair(gr.get("right"), gr.get("graded")),
                 "groups": {g["key"]: _pair(g.get("right"), g.get("graded")) for g in gr.get("groups") or []
                            if isinstance(g, dict) and g.get("key") and g.get("graded")}}
    call = gr.get("call")
    if isinstance(call, dict) and call.get("team"):
        row["call"] = {"team": call["team"], "right": bool(call.get("right"))}
        p = _f(win.get("chance")) if win.get("team") == call["team"] else None
        if p is not None:
            row["call"]["chance"] = round(p, 3)
    for k in ("ratings", "sim"):
        x = gr.get(k)
        if isinstance(x, dict) and x.get("status") in ("right", "wrong"):
            row[k] = x["status"]
    r = win.get("ratings") if isinstance(win.get("ratings"), dict) else {}
    if row.get("ratings") and _f(r.get("chance")) is not None:
        row["ratings_chance"] = round(_f(r["chance"]), 3)
    if isinstance(gr.get("sim"), dict) and gr["sim"].get("script"):
        row["script"] = gr["sim"]["script"]
    sc = gr.get("score")
    if isinstance(sc, dict):
        row["lines"] = {k: sc[k] for k in ("cover", "side") if k in sc}
    inj = gr.get("injuries")
    if isinstance(inj, dict):
        row["injuries"] = _pair(inj.get("right"), int(inj.get("right") or 0) + int(inj.get("wrong") or 0))
        row["missed"] = len(inj.get("missed_names") or [])
    td = gr.get("tds")
    if isinstance(td, dict) and td.get("n"):
        row["tds"] = [int(td.get("scored") or 0), int(td["n"]), round(_f(td.get("expected")) or 0.0, 2)]
    return row


def totals(rows: list) -> dict:
    """The totals over ``rows``."""
    out = {"games": 0, "call": [0, 0], "reads": [0, 0], "groups": {}, "ratings": [0, 0], "sim": [0, 0],
           "injuries": [0, 0], "missed": 0, "tds": [0, 0, 0.0], "since": "", "through": "",
           "calibration": {"call": {}, "ratings": {}}}
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        out["games"] += 1
        d = str(r.get("date") or "")
        if d:
            out["since"] = min(out["since"] or d, d)
            out["through"] = max(out["through"], d)
        if r.get("call"):
            out["call"][0] += bool(r["call"].get("right"))
            out["call"][1] += 1
            _band(out["calibration"]["call"], r["call"].get("chance"), bool(r["call"].get("right")))
        if r.get("ratings") in ("right", "wrong"):
            _band(out["calibration"]["ratings"], r.get("ratings_chance"), r["ratings"] == "right")
        for k in ("ratings", "sim"):
            if r.get(k) in ("right", "wrong"):
                out[k][0] += r[k] == "right"
                out[k][1] += 1
        for k, (a, n) in (("reads", r.get("reads") or (0, 0)), ("injuries", r.get("injuries") or (0, 0))):
            out[k][0] += int(a)
            out[k][1] += int(n)
        for k, (a, n) in (r.get("groups") or {}).items():
            g = out["groups"].setdefault(k, [0, 0])
            g[0] += int(a)
            g[1] += int(n)
        out["missed"] += int(r.get("missed") or 0)
        if r.get("tds"):
            out["tds"][0] += int(r["tds"][0])
            out["tds"][1] += int(r["tds"][1])
            out["tds"][2] = round(out["tds"][2] + float(r["tds"][2]), 2)
    return out


def band_of(chance) -> int | None:
    """The tenth a pick's chance sits in (BANDS): 0.64 is 60, 0.5 is 50, 1.0 is 90."""
    p = _f(chance)
    if p is None or p < 0.5 or p > 1.0:
        return None
    return min(90, int(p * 100) // 10 * 10)


def _band(table: dict, chance, right: bool) -> None:
    """HOW SURE WE WERE, AND HOW OFTEN IT HELD: a pick counted in its band,
    {band: [won, picks]}."""
    b = band_of(chance)
    if b is None:
        return
    cell = table.setdefault(str(b), [0, 0])
    cell[0] += int(right)
    cell[1] += 1


# --- the index beside the archive ------------------------------------------------------------
def _dir(where, sport: str) -> Path:
    from .reportarchive import DIR
    return Path(where) / DIR / str(sport)


def _read_index(path: Path) -> dict:
    try:
        x = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return x.get("files") or {} if isinstance(x, dict) and x.get("v") == ROW_VERSION else {}


def rows(where, sport: str, write: bool = True) -> list:
    """Every archived game of the league as a row, newest first. A file's
    row is read again only when the file changed; ``write`` keeps the index
    (a build), else it is only read (the server)."""
    base = _dir(where, sport)
    if not base.is_dir():
        return []
    path = base / INDEX
    old = _read_index(path)
    new: dict = {}
    changed = False
    for f in sorted(base.glob("*/*.json.gz")):
        rel = f"{f.parent.name}/{f.name}"
        try:
            st = f.stat()
        except OSError:
            continue
        stamp = [st.st_size, st.st_mtime_ns]
        hit = old.get(rel)
        if isinstance(hit, dict) and hit.get("stamp") == stamp:
            new[rel] = hit
            continue
        try:
            doc = json.loads(gzip.decompress(f.read_bytes()))
        except (OSError, ValueError, EOFError, gzip.BadGzipFile):
            continue
        new[rel] = {"stamp": stamp, "row": row_of(doc)}
        changed = True
    if set(new) != set(old):
        changed = True
    if write and changed:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps({"v": ROW_VERSION, "files": new}, separators=(",", ":")), encoding="utf-8")
        tmp.replace(path)
    out = [x["row"] for x in new.values() if isinstance(x, dict) and isinstance(x.get("row"), dict)]
    out.sort(key=lambda r: (r.get("date") or "", r.get("game") or ""), reverse=True)
    return out


def refresh(where, sport: str) -> int:
    """The league's index brought up to date (a build, after its archive
    save). Returns the games on the record; never raises."""
    try:
        return len(rows(where, sport, write=True))
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the reports' record not refreshed ({type(exc).__name__}: {exc})")
        return 0


def league_names(sport: str) -> dict:
    """{code: name} the league's pages print, for a row whose report named no side: college basketball's kept
    school cards (cbbteams, the school's short name as its reports say it: "Denver"), the pro leagues' nicknames
    off the odds feed (leaguereport.team_names). {} where none is kept; never raises."""
    try:
        if sport == "cbb":
            from . import cbbteams
            return {k: (c.get("short") or c.get("loc") or c.get("name")) for k, c in cbbteams.cards().items()
                    if c.get("short") or c.get("loc") or c.get("name")}
        from .leaguereport import team_names
        return team_names(sport)
    except Exception:                                        # noqa: BLE001 — a code is still a name to print
        return {}


def named(sport: str, rows_: list) -> list:
    """The rows with a side's code in place of its name filled where the league keeps one. A report that called
    no winner (a college game nothing was priced on) leaves its codes as its names: live on 17 Nov How our reports
    did read "espn:2145 63 at DEN 101" for Colorado-Colorado Springs at Denver."""
    table = None
    for r in rows_:
        names = r.get("names") if isinstance(r.get("names"), dict) else {}
        for code in (r.get("away"), r.get("home")):
            if code and names.get(code) in (None, "", code):
                table = league_names(sport) if table is None else table
                if table.get(code):
                    names[code] = table[code]
        r["names"] = names
    return rows_


_SLATE_MEMO: dict = {}


def last_slate(where, sport: str, path=None) -> dict:
    """THE LAST SLATE'S REPORTS AT A GLANCE (LASTNIGHT1, 2026-11-19). Ethan asks
    most days whether the reports' picks hit and their parlays did not, and the
    answer was two tabs and a scroll away, a game at a time. The newest day
    with a finished game on the league's record, summed: {"date", "games",
    "picks": [won, lost, pushed], "units" (one unit a pick at the price
    posted), "open", "tickets": {kind: [won, lost, units]} (the set each report
    carried at the start, as the Record counts them), "tickets_open", "call":
    [right, of]}. {} with no finished game. What has settled is free, as every
    settled row is. Read again only when the archive's index or the journal
    moved (featured._fingerprint); never raises."""
    try:
        from . import featured, reportarchive
        sport = str(sport or "").lower()
        key = (str(where), sport, str(path or ""))
        fp = featured._fingerprint(where, sport, path)
        hit = _SLATE_MEMO.get(key)
        if hit and hit[0] == fp:
            return hit[1]
        every = rows(where, sport, write=False)
        day = max((str(r.get("date") or "")[:10] for r in every), default="")
        out: dict = {}
        if day:
            found = [(r, reportarchive.load(sport, day, r.get("away"), r.get("home"), where) or {})
                     for r in every if str(r.get("date") or "")[:10] == day]
            out = {"date": day, **featured.block_of(featured.tally(sport, found, path))}
        _SLATE_MEMO[key] = (fp, out)
        return out
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the reports' last slate not read ({type(exc).__name__}: {exc})")
        return {}


#: A LEAGUE'S RECORD, KEPT UNTIL ITS ARCHIVE MOVES (step AGH, 25 November 2026). The sign-up screen's first look
#: read every league's (engine/firstlook.reports) on each rebuild, and "How our reports did" on every ask: each a
#: walk over every archived report's file. A report is saved by renaming it into its day's folder
#: (engine/reportarchive), which moves that folder's time, so the folders' times and the index's say when the
#: answer changed. Kept answers are read-only: every reader of them builds its own.
_KEPT: dict = {}


def _archive_stamp(base: Path):
    """The archive's day folders and the index, each with when it last changed; None for no archive."""
    try:
        with os.scandir(base) as it:
            seen = [(e.name, e.stat(follow_symlinks=False).st_mtime_ns) for e in it]
    except OSError:
        return None
    return tuple(sorted(seen))


def record(where, sport: str, today: str | None = None) -> dict:
    """The league's record on its reports: totals over every graded game and
    over the last RECENT_DAYS, and the newest CARD_ROWS games."""
    try:
        day = _dt.date.fromisoformat(str(today or "")[:10])
    except ValueError:
        day = _dt.date.today()
    base = _dir(where, sport)
    stamp = _archive_stamp(base)
    key = (str(base), sport, day.isoformat())
    hit = _KEPT.get(key)
    if stamp is not None and hit and hit[0] == stamp:
        return hit[1]
    out = _record(where, sport, day)
    if stamp is not None:
        _KEPT[key] = (stamp, out)
    return out


def _record(where, sport: str, day: _dt.date) -> dict:
    every = rows(where, sport, write=False)
    since = (day - _dt.timedelta(days=RECENT_DAYS)).isoformat()
    recent = [r for r in every if str(r.get("date") or "") >= since]
    out = {"sport": sport, "totals": totals(every), "recent": totals(recent), "recent_days": RECENT_DAYS,
           "games": named(sport, every[:CARD_ROWS]), "more": max(0, len(every) - CARD_ROWS)}
    # ETHAN'S FEATURED GAMES, APART (engine/featured; FEATURED1): the Lions'
    # games, Thursday nights and Monday nights, with their picks and parlays.
    from . import featured
    if sport in featured.SPORTS:
        fx = featured.record(where, sport)
        if fx:
            out["featured"] = fx
    # The newest day's reports, summed (`last_slate`): what the picks and the parlays did, at a glance.
    slate = last_slate(where, sport)
    if slate.get("games"):
        out["last_slate"] = slate
    # The ordinary game beside the reads' record (BASE_RATES, step AIB), where it is measured.
    if base_words(sport):
        out["base"] = {"words": base_words(sport), **base_rates(sport)}
    return out


# --- how each kind of read has done, said on the next report -------------------------------------
#: The sections whose reads are graded, and the kinds of read each makes
#: (engine/reportgrade.GROUPS).
SECTION_KINDS = {"matchups": ("matchups",), "watch": ("candidates", "spots", "fades"), "angles": ("angles",),
                 "trenches": ("units",), "defense": ("units",), "tape": ("units",),
                 "scripts": ("script",), "script": ("script",), "pitching": ("starters",), "goalies": ("starters",),
                 "passrun": ("passrun",)}
#: How a kind of read is said in a sentence.
KIND_WORDS = {"matchups": "matchup reads", "angles": "angles", "units": "offense-against-defense reads",
              "stepup": "step-up reads",
              "script": "reads on how the game would go", "starters": "starter reads",
              "passrun": "pass-or-run reads"}
#: A kind's record is said once this many of its reads are graded; the call's
#: and the injury report's once this many games and listings are.
TRACK_MIN, TRACK_MIN_GAMES = 10, 5
LEAGUE_WORDS = {"nfl": "NFL", "cfb": "college football", "nba": "NBA", "wnba": "WNBA", "cbb": "college basketball",
                "nhl": "NHL", "mlb": "MLB"}
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def _day(d: str) -> str:
    try:
        x = _dt.date.fromisoformat(str(d)[:10])
    except ValueError:
        return ""
    return f"{_MONTHS[x.month - 1]} {x.day}"


def _pct(a: int, n: int) -> str:
    return f"{round(100 * a / n)}%"


#: AN ORDINARY GAME, FOR COMPARISON (step AIB, measured 26 November 2026). Our record read "breakout candidates beat
#: their average 56 of 108 times (52%)", which a member reads as a coin flip. It is not one: the stats a read is graded
#: on (catches, rushing yards, passing yards) are skewed, so a player's average sits above most of the player's games.
#: Measured as reportgrade grades a read (the read's first stat against the player's previous games, at most 10, at
#: least 2), on nflverse weekly stats for every key player (receivers at 12% of the targets or more, backs at 25% of
#: the carries, quarterbacks at 20 passes a game) in the 2017-2025 regular seasons, 25,403 games: the player beat that
#: average in 42.2% of them and fell short in 56.6% (even 1.2%), and every season sat between 40% and 44%.
#: Leagues not measured say nothing.
BASE_RATES = {"nfl": {"over": 0.422, "under": 0.566, "seasons": "2017–2025"}}


#: Every other league's ordinary game, measured weekly on the history database (engine/basefit, step AIL), read
#: once a day: {"day": ..., "rates": {league: {...}}}.
_MEASURED: dict = {}


def base_rates(sport: str) -> dict | None:
    """The ordinary game for ``sport``: the NFL's measurement (BASE_RATES), else the weekly one engine/basefit writes,
    or None where neither has the league."""
    sport = str(sport or "").lower()
    if sport in BASE_RATES:
        return BASE_RATES[sport]
    today = _dt.date.today().isoformat()
    if _MEASURED.get("day") != today:
        rates = {}
        try:
            from .basefit import BASE_PATH
            raw = json.loads(Path(BASE_PATH).read_text(encoding="utf-8")) if Path(BASE_PATH).exists() else {}
            for lg, m in (raw.get("leagues") or {}).items():
                if isinstance(m, dict) and _f(m.get("over")) is not None and _f(m.get("under")) is not None \
                        and m.get("seasons"):
                    rates[str(lg)] = {"over": float(m["over"]), "under": float(m["under"]),
                                      "seasons": str(m["seasons"]), "n": int(m.get("n") or 0)}
        except Exception:                                    # noqa: BLE001
            rates = {}
        _MEASURED.update(day=today, rates=rates)
    return (_MEASURED.get("rates") or {}).get(sport)


def base_words(sport: str) -> str:
    """The ordinary game beside the record (base_rates), or ''."""
    b = base_rates(sport)
    if not b:
        return ""
    return (f"For comparison, a key player in an ordinary game beats that average {b['over']:.0%} of the time and "
            f"falls short of it {b['under']:.0%} (measured over the {b['seasons']} seasons)")


def track_lines(t: dict, sport: str) -> dict:
    """{section key: one sentence on how its kind of read has done so far},
    for every kind with enough graded (TRACK_MIN) — the next report says, beside
    each read, how often reads like it have been right."""
    games = int((t or {}).get("games") or 0)
    if not games:
        return {}
    since = _day(t.get("since") or "")
    tail = (f", on {games} finished {LEAGUE_WORDS.get(sport, sport.upper())} game{'s' if games != 1 else ''}"
            + (f" since {since}" if since else ""))
    groups = t.get("groups") or {}

    def got(k):
        a, n = (groups.get(k) or (0, 0))[:2]
        return (int(a), int(n)) if int(n) >= TRACK_MIN else None
    out: dict = {}
    for key, kinds in SECTION_KINDS.items():
        if kinds == ("candidates", "spots", "fades"):
            c, sp, f = got("candidates"), got("spots"), got("fades")
            parts = ([f"breakout candidates beat their average {c[0]} of {c[1]} times ({_pct(*c)})"] if c else []) \
                + ([f"players in a good spot {sp[0]} of {sp[1]} ({_pct(*sp)})"] if sp else []) \
                + ([f"fades fell short of it {f[0]} of {f[1]} times ({_pct(*f)})"] if f else [])
            if parts:
                said = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
                base = base_words(sport)
                out[key] = f"Our record so far: {said}{tail}." + (f" {base}." if base else "")
            continue
        x = got(kinds[0])
        if x:
            out[key] = f"Our {KIND_WORDS[kinds[0]]} so far: {x[0]} of {x[1]} right ({_pct(*x)}){tail}."
            # The angles are graded the same way as the breakout candidates (a player's stat against the player's
            # own average), so they say the same ordinary game beside them (step AIC): 43% beside 42%.
            if kinds[0] == "angles" and base_words(sport):
                out[key] += f" {base_words(sport)}."
    call, rat = t.get("call") or (0, 0), t.get("ratings") or (0, 0)
    if int(call[1]) >= TRACK_MIN_GAMES:
        out["verdict"] = (f"Who we think wins has been right in {call[0]} of {call[1]} ({_pct(*call)})"
                          + (f", our ratings alone in {rat[0]} of {rat[1]} ({_pct(*rat)})"
                             if int(rat[1]) >= TRACK_MIN_GAMES else "") + f"{tail}.")
    # THE PLAYERS IT LISTED, APART FROM THE REGULARS IT MISSED (2026-11-18). A regular who sat off the report is
    # a wrong in the record's pair (engine/reportgrade._injury_summary), so college basketball, whose feed lists
    # almost no one (schools have no reporting duty), read "0 of 5 right" for five misses and nobody listed. The
    # share is of the players it listed; a miss is said as one.
    inj = t.get("injuries") or (0, 0)
    missed = int(t.get("missed") or 0)
    listed = (int(inj[0]), max(0, int(inj[1]) - missed))
    regulars = f"{missed} regular{'s' if missed != 1 else ''}"
    if listed[1] >= TRACK_MIN:
        out["injuries"] = (f"Our injury report so far: {listed[0]} of {listed[1]} right ({_pct(*listed)})"
                           + (f", with {regulars} who sat and were not on it" if missed else "") + f"{tail}.")
    elif missed >= TRACK_MIN:
        out["injuries"] = f"Our injury report so far: {regulars} sat who were not on it{tail}."
    td = t.get("tds") or (0, 0, 0.0)
    if int(td[1]) >= TRACK_MIN:
        out["redzone"] = (f"Our touchdown chances so far: {td[0]} of the {td[1]} players we gave one scored, "
                          f"where our chances added up to {float(td[2]):.1f}{tail}.")
    return out


#: The report's opening line's kinds, in the order they read, each with how a right one is said against its baseline.
TOP_KINDS = (("candidates", "breakout candidates beat their average"), ("fades", "fades fell short of it"),
             ("matchups", "matchup reads"), ("script", "reads on how the game would go"),
             ("units", "offense-against-defense reads"), ("starters", "starter reads"), ("angles", "angles"),
             ("passrun", "pass-or-run reads"))


def top_line(t: dict, sport: str) -> str:
    """THE REPORT'S OWN OPENING LINE (the audit's section 7, 9 December 2026: "Each report says at the top how its
    kinds of read have done this season"): every kind with enough graded, how often it has been right, beside the
    ordinary game where the kind has one (base_words); "" before any kind has enough."""
    games = int((t or {}).get("games") or 0)
    if not games:
        return ""
    groups = t.get("groups") or {}
    parts = []
    call = t.get("call") or (0, 0)
    if int(call[1]) >= TRACK_MIN_GAMES:
        parts.append(f"who wins right {_pct(*call[:2])} of {int(call[1])}")
    for key, words in TOP_KINDS:
        a, n = (groups.get(key) or (0, 0))[:2]
        if int(n) >= TRACK_MIN:
            parts.append(f"{words} {_pct(int(a), int(n))} of {int(n)}"
                         + ("" if key in ("candidates", "fades") else " right"))
    if not parts:
        return ""
    base = base_words(sport) if any(k in groups and int((groups[k] or (0, 0))[1]) >= TRACK_MIN
                                    for k in ("candidates", "fades")) else ""
    return (f"Our reads this season, on {games} finished {LEAGUE_WORDS.get(sport, sport.upper())} "
            f"game{'s' if games != 1 else ''}: {'; '.join(parts)}." + (f" {base}." if base else ""))


def stamp_track(reports: list, where, sport: str) -> int:
    """HOW THESE READS HAVE DONE (2026-11-16): each graded section of each
    report opens with its kind of read's record so far (`track_lines`), a
    `track` block, replaced, never doubled. Returns sections stamped; never
    raises."""
    try:
        tot = totals(rows(where, sport, write=False)) if where else {}
        lines = track_lines(tot, sport) if where else {}
        top = top_line(tot, sport) if where else ""
        n = 0
        for r in reports or []:
            # the report's own opening line: how its kinds of read have done this season (top_line)
            if isinstance(r, dict):
                if top:
                    r["track_top"] = top
                else:
                    r.pop("track_top", None)
            for s in (r or {}).get("sections") or []:
                blocks = [b for b in s.get("blocks") or [] if not (isinstance(b, dict) and b.get("type") == "track")]
                text = lines.get(s.get("key"))
                s["blocks"] = ([{"type": "track", "text": text}] if text else []) + blocks
                n += bool(text)
        return n
    except Exception as exc:                                 # noqa: BLE001
        print(f"  ⚠️ the reads' record not said on the reports ({type(exc).__name__}: {exc})")
        return 0

