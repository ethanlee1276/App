"""WHO PLAYS IN COLLEGE BASKETBALL, IN THE CONFERENCES' OWN WORDS (29 December 2026).

    python3 -m engine.cbbavail          # read now, print what each conference's report said, and check it

The college board's picks were made blind: ESPN's college injury list, the one source read, named nobody at all on
23 November and nobody on 29 December 2026. In 22,561 club games of three seasons a man who usually plays 15 or more
minutes was newly missing from 15% of them, and in the five big conferences the teammates who play 20 or more took 0.9
minutes more each when fewer than 22 minutes were gone, 1.5 at 22 to 30, and 2.3 over 30.

The conferences publish who is available for each conference game, the evening before and again on the day (the SEC, the
Big 12, the ACC, the Big East, the Atlantic 10, the Missouri Valley; the big five are 804 of our 826 settled college
picks). They use the vendor of football's reports, already read by engine/cfbavailread: the same public data call, the
same shape ({id: {ReportType, publishDate, postedTime, conferenceTimeZone, footer: {date, time}, games: [{teamName,
rows: [{name: "#10 A Name", status}]}]}}), so this module uses that reader's own parts and adds what differs:

  * THE VENDOR'S WORD FOR THE SPORT is read, never guessed: a conference's public page carries the report's address with
    its source, sport and conf in it (`embeds`), and the word found on one page serves every conference, whose codes
    are football's. `SPORT_ENV` names it by hand.
  * A FILING IS ABOUT ONE GAME: only one for tonight's date counts (`tonight`), and a school is joined by its whole
    name, never by part of one (Kansas State's report must not reach Kansas).
  * `overlay` lays the schools' words over ESPN's: a man listed out or doubtful is out, one questionable waits,
    one ESPN doubts and his school calls available or probable is cleared; a man ESPN calls out stays out.

OFF until the owner says so and one read has been checked (`python3 -m engine.cbbavail`): ``QB_CBB_AVAIL=look`` reads
and keeps the reports and changes nothing; ``on`` also gives them to the board and the Injuries page.
"""
from __future__ import annotations

import datetime as _dt
import html
import json
import os
import re
import time
from pathlib import Path
from urllib.parse import parse_qs

from . import cfbavailread as _R
from . import feedstate as _feedstate
from .sources import cfbavail as _CA

ENV = "QB_CBB_AVAIL"
SPORT_ENV = "QB_CBB_AVAIL_SPORT"
HOST = "app.hdintelligence.com"
#: The conferences' public pages, each to be asked for the report's address in it. Found by search, 29 December 2026. The
#: Big Ten's is this season's; the SEC's has no year in it; the ACC's and the Big 12's opened in August 2025 for every sport
#: and are still the ones their search results lead to; the Big East's, the Atlantic 10's and the Missouri Valley's are last
#: season's, and no newer one was found. A page that has moved is said so by `find`, and costs only its own conference: the
#: word for the sport found on any one page serves all. WHEN EACH POSTS, in its own words: the SEC by 8 p.m. Eastern the
#: evening before and again on the day; the ACC the night before and two hours before the tip; the Big 12 the night before
#: and 90 minutes before; the Big East three hours before; the Big Ten on the day. Conference games only.
PAGES = {
    "SEC": "https://www.secsports.com/mbbreports",
    "B10": "https://bigten.org/sports/2026/11/24/MBB_1124263447.aspx",
    "B12": "https://big12sports.com/sports/2025/8/21/availability-reporting.aspx",
    "ACC": "https://theacc.com/sports/2025/8/28/availability-reporting.aspx",
    "BigEast": "https://www.bigeast.com/sports/2025/11/26/2526_mbb_availability_reports.aspx",
    "A10": "https://atlantic10.com/sports/2025/12/3/availability-reporting-mbb-current",
    "MVC": "https://mvc-sports.com/sports/2025/12/27/MBB_1227251036.aspx",
}
#: The big four by football's codes (engine/cfbavailread.CONFS).
CONFS = _R.CONFS
LABELS = {"sec": "SEC", "acc": "ACC", "b12": "Big 12", "b10": "Big Ten", "a10": "Atlantic 10", "mvc": "Missouri Valley",
          "bigeast": "Big East", "be": "Big East"}
#: The clock: each report's own posting time and 85 and 40 minutes before each tip (`cfbavailread.due_times`), never
#: closer than GAP_S together (a read of a big conference is about 4 MB, its logos), and every NET_S whatever happens.
GAP_S, NET_S, IDLE_S, PAGE_S = 15 * 60, 4 * 3600, 300, 24 * 3600
#: A read that failed is asked again this soon, not at the next clock time: one hiccup an hour before the tips would
#: otherwise cost the night's last word. Conference pages that gave no address at all: an hour.
RETRY_S, PAGE_RETRY_S = 30 * 60, 3600
#: Conference games run from December to the middle of March.
MONTHS = (12, 1, 2, 3)
#: A filing that names no game day is tonight's only if filed this recently.
UNDATED_S = 30 * 3600
#: The engine's status -> the word ESPN's board uses, which the basketball build reads.
SAID = {"OUT": "Out", "DOUBTFUL": "Doubtful", "QUESTIONABLE": "Questionable", "GTD": "Day-To-Day"}
_LAST: dict = {}
_NEXT: dict = {}


def mode() -> str:
    """"off", "look" or "on"."""
    v = str(os.environ.get(ENV, "")).strip().lower()
    return "on" if v in ("on", "1", "true", "yes") else "look" if v == "look" else "off"


def path() -> Path:
    return Path(_feedstate.path("cbb_availability.json"))


def load(p=None) -> dict:
    return _CA.load(p or path())


# --- the read --------------------------------------------------------------------------------------------------------
def embeds(page: str) -> list[dict]:
    """The report addresses a conference's page holds: [{source, sport, conf}], the current report's before others'."""
    text = html.unescape(str(page or "")).replace("\\u0026", "&").replace("\\/", "/")
    out = []
    for q in re.findall(re.escape(HOST) + r"/?\?([^\"'<>\\\s]+)", text):
        p = {k: v[0].strip() for k, v in parse_qs(q).items()}
        if p.get("sport") and p.get("conf"):
            row = {"source": p.get("source") or p["conf"], "sport": p["sport"], "conf": p["conf"]}
            if row not in out:
                out.insert(0, row) if p.get("type") == "report" and not out else out.append(row)
    return out


def _basketball(word: str) -> bool:
    w = str(word or "").lower()
    return ("basketball" in w or "mbb" in w) and "women" not in w


def find(state: dict, now: float, get=_R._get) -> dict:
    """Each conference's own address, read off its page once a day into ``state["embeds"]``; what failed is written in
    ``state["pages"]``."""
    if now - float(state.get("pages_at") or 0) < PAGE_S:
        return state
    state["pages_at"] = now
    for conf, url in PAGES.items():
        status, _type, raw = get(url)
        got = [e for e in embeds(raw.decode("utf-8", "replace")) if _basketball(e["sport"])]
        if got:
            state.setdefault("embeds", {})[conf] = got[0]
        state.setdefault("pages", {})[conf] = "found" if got else f"no report address on the page ({status})"
    if not state.get("embeds"):
        state["pages_at"] = now - PAGE_S + PAGE_RETRY_S
    return state


def asks(state: dict) -> dict:
    """{conference: {source, sport, conf}} to ask for: the addresses found, and the big four by the same sport word."""
    out = dict(state.get("embeds") or {})
    word = str(os.environ.get(SPORT_ENV, "")).strip() or next((e["sport"] for e in out.values()), "")
    if word:
        for c in CONFS:
            out.setdefault(c, {"source": c, "sport": word, "conf": c})
    return out


def read_once(now=None, post=_R._post, get=_R._get, out=None) -> float:
    """Read each conference that is due into the kept file; the seconds until the next look."""
    now = time.time() if now is None else float(now)
    if _dt.datetime.fromtimestamp(now, _dt.timezone.utc).month not in MONTHS:
        return 6 * 3600.0
    p = Path(out or path())
    state = find(load(p), now, get)
    new = []
    for conf, ask in asks(state).items():
        last = _LAST.get(conf, 0.0)
        if now - last < GAP_S or (now - last < NET_S and not any(last < t <= now for t in _NEXT.get(conf, ()))):
            continue
        _LAST[conf] = now
        status, _type, raw = post(_R.BASE + _R.DATA["report"],
                                  {"sport": ask["sport"], "organization": ask["source"], "conference": ask["conf"]})
        got = []
        if status == "ok":
            try:
                doc = json.loads(raw.decode("utf-8", "replace"))
                got, _NEXT[conf] = _R.filings(doc, conf, now), _R.due_times(doc, now)
            except ValueError:
                status = "not JSON"
        if status != "ok":
            _NEXT[conf] = [t for t in _NEXT.get(conf, ()) if t > now] + [now + RETRY_S]
        new += got
        state.setdefault("read", {})[conf] = {"at": now, "status": status, "sport": ask["sport"], "schools": len(got),
                                              "men": sum(len(f["players"]) for f in got)}
    _R.write(_R.merge(state, new, now), now, p)
    return float(IDLE_S)


# --- tonight ---------------------------------------------------------------------------------------------------------
def _name(s) -> str:
    from .sources.cfbdata import name_key
    k = name_key(str(s or ""))
    return _CA.ALIASES.get(k, k)


def _schools(games) -> dict:
    """{a school's whole name, in each spelling the scoreboard has: its code} for tonight's games."""
    out: dict = {}
    for g in games or []:
        for side in ("home", "away"):
            code, info = g.get(side), g.get(f"{side}_info") or {}
            for v in (info.get("loc"), info.get("short"), info.get("name"), g.get(f"{side}_name")):
                if code and _name(v):
                    out.setdefault(_name(v), code)
    return out


def tonight(games, day: str, state: dict | None = None, now: float | None = None) -> dict:
    """{team code: its newest filing for a game on ``day``} among tonight's schools."""
    now = time.time() if now is None else float(now)
    names, best = _schools(games), {}
    for rep in (load() if state is None else state).get("reports") or []:
        code, at = names.get(_name(rep.get("school"))), _CA._ts(rep.get("filed_at"))
        game = str(rep.get("kickoff") or "")[:10]
        if not code or at is None or at > now + 600 or (game != day if game else now - at > UNDATED_S):
            continue
        if code not in best or at > best[code]["_at"]:
            best[code] = {**rep, "_at": at}
    return best


def overlay(injuries: dict, games, day: str, state=None, now=None) -> tuple[dict, dict]:
    """``nba_build.hoops_injuries``'s {normalised name: {player, status, injury}} with the schools' words for tonight
    over it, and what they did: {"schools", "listed", "out", "cleared"}."""
    from .sources.oddsapi import normalize_name
    out, note = dict(injuries or {}), {"schools": 0, "listed": 0, "out": 0, "cleared": 0}
    for code, rep in tonight(games, day, state, now).items():
        note["schools"] += 1
        label = LABELS.get(str(rep.get("conference") or "").lower(), str(rep.get("conference") or "").upper())
        for p in rep.get("players") or []:
            status, name = _CA.status_of(p.get("word")), _CA.player_name(p.get("player"))
            if status is None or not name:
                continue
            key, had = normalize_name(name), out.get(normalize_name(name))
            if had and _CA.status_of(had.get("status")) == "OUT":
                continue
            if status:
                out[key] = {"player": name, "status": SAID[status], "injury": "", "team": code,
                            "source": f"{label} availability report"}
                note["listed"] += 1
                note["out"] += status in ("OUT", "DOUBTFUL")
            elif had:
                out.pop(key)
                note["cleared"] += 1
    return out, note


def page_rows(rows: list, state=None, now=None) -> list:
    """The Injuries page's college basketball rows: ESPN's, and each man a school's newest report of the last two days
    lists as anything but available."""
    from .sources.oddsapi import normalize_name
    now, best = time.time() if now is None else float(now), {}
    for rep in (load() if state is None else state).get("reports") or []:
        at = _CA._ts(rep.get("filed_at"))
        if at is None or not now - 2 * 86400 < at < now + 600:
            continue
        k = _name(rep.get("school"))
        if k not in best or at > _CA._ts(best[k]["filed_at"]):
            best[k] = rep
    out, have = list(rows or []), {normalize_name(r.get("player") or "") for r in rows or []}
    for rep in best.values():
        for p in rep.get("players") or []:
            name = _CA.player_name(p.get("player"))
            if not _CA.status_of(p.get("word")) or not name or normalize_name(name) in have:
                continue
            row = _CA._school_row(rep.get("school"), name, p, rep, None)
            label = LABELS.get(row["source"], row["source"].upper())
            out.append({**row, "comment": f"{label} availability report"})
    return out


# --- the check -------------------------------------------------------------------------------------------------------
def check(conn, state: dict | None = None) -> dict:
    """The kept reports against the games: of the men a school's last word called out, how many have minutes that day
    (the reading would be wrong), and of those it called available, how many do."""
    from .sources.oddsapi import normalize_name
    last: dict = {}
    for rep in (load() if state is None else state).get("reports") or []:
        k = (_name(rep.get("school")), str(rep.get("kickoff") or "")[:10])
        if k[1] and (k not in last or str(rep["filed_at"]) > str(last[k]["filed_at"])):
            last[k] = rep
    out = {"filings": len(last), "out": 0, "out_played": 0, "available": 0, "available_played": 0}
    for (_school, day), rep in last.items():
        played = {normalize_name(r[0] or "") for r in conn.execute(
            "SELECT DISTINCT player FROM player_game_logs WHERE sport='cbb' AND period=? AND market='min' AND value>0",
            (day,))}
        if not played:
            continue
        for p in rep.get("players") or []:
            s = _CA.status_of(p.get("word"))
            if s in ("OUT", ""):
                w = "out" if s else "available"
                out[w] += 1
                out[w + "_played"] += normalize_name(_CA.player_name(p.get("player"))) in played
    return out


def main() -> int:
    read_once()
    state = load()
    for conf, why in (state.get("pages") or {}).items():
        print(f"  {conf}: {why}")
    for conf, r in (state.get("read") or {}).items():
        print(f"  {conf}: {r['status']}, {r['schools']} school report(s), {r['men']} men ({r['sport']})")
    from . import db
    print("  Checked against the games:", check(db.connect(), state))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
