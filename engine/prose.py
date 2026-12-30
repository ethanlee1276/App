"""The prose lanes: the LLM narrates, the arithmetic decides.

Third sanctioned use of a language model, after proposing (the hypothesis
lab) and nothing else. The recorded WON'T stands untouched — no model
output here is ever a probability, a stake, or a gate. These lanes write
PROSE about numbers the arithmetic already produced:

  * **The nightly postmortem** — one call after the settle pass reads the
    night's graded picks across every sport and writes the bettor's-diary
    column templates can't: what happened, in plain English.
  * **The weekly brief** — one call a week digests what the learning
    ladder actually did (dials moved, markets self-closed, patterns found,
    each sport's week) into an analyst's note.
  * **The triage bench** (CLI only) — reads the hypothesis lab's watchlist
    and drafts an implementable spec for the next miner dimension.

Every sport is covered STRUCTURALLY, not hopefully: the packs list the
sports with activity, and validation back-fills a deterministic line from
the pack's own numbers for any sport the model skipped — so MLB, NBA,
WNBA, NFL, CFB and UFC each always have their paragraph, model mood
notwithstanding.

The cap: the automatic lanes check the spend ledger first and stand down
for the rest of the month once it passes QELLYS_LLM_CAP_USD (default
$5.00). The worst case is bounded by arithmetic, not discipline. Manual
CLI runs are a human decision and only warn.

Same plumbing as the lab: raw HTTP against /v1/messages (stdlib-only
doctrine), structured outputs so the reply always parses, every call on
the spend ledger from the moment the API responds.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from . import modelstate as _modelstate, wholefile

from . import hypotheses as hyp

POSTMORTEM_PATH = Path(_modelstate.path("postmortems.json"))
BRIEF_PATH = Path(_modelstate.path("briefs.json"))
KEEP_POSTMORTEMS = 30
KEEP_BRIEFS = 12
BRIEF_EVERY_DAYS = 7
DEFAULT_CAP_USD = 5.00
# A ceiling, not a spend: billing is on tokens actually produced. 2048 was
# a real-world truncation — the model THINKS before it writes, thinking
# counts against max_tokens, and the triage bench's three specs came back
# as JSON cut off mid-string. Headroom costs nothing; truncation costs a
# billed call that returns garbage.
MAX_TOKENS = 8192
MAX_PACK_CHARS = 12000
#: The diary narrates OUR bets. The measurement buckets (stale-line
#: sampler, form sampler) are experiments, not picks, and narrating them
#: as wagers would misstate what the operation actually risked.
DIARY_CATEGORIES = ("main", "longshot", "parlay")


class ProseUnavailable(RuntimeError):
    """The lane can't run — no key, no data, or the API said no."""


# --- the cap -----------------------------------------------------------------
def cap_usd() -> float:
    try:
        return float(os.environ.get("QELLYS_LLM_CAP_USD") or DEFAULT_CAP_USD)
    except (TypeError, ValueError):
        return DEFAULT_CAP_USD


def month_spent() -> float:
    return float(hyp.llm_spend_report()["month_usd"])


def under_cap() -> bool:
    return month_spent() < cap_usd()


def _model() -> str:
    from . import secrets
    secrets.load_local_secrets()
    return hyp._models.resolve(os.environ.get("QELLYS_PROSE_MODEL")
                               or os.environ.get("QELLYS_LLM_MODEL") or hyp.DEFAULT_MODEL)


# --- the call ----------------------------------------------------------------
def _call(system: str, prompt: str, schema: dict, kind: str,
          timeout: float = 180.0) -> dict:
    """One structured-output request, on the spend ledger before parsing."""
    key = hyp._api_key()
    if not key:
        raise ProseUnavailable(
            "no ANTHROPIC_API_KEY — add it to secrets.local")
    body = {
        "model": _model(),
        "max_tokens": MAX_TOKENS,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
        "output_config": {"format": {"type": "json_schema",
                                     "schema": schema}},
    }
    req = urllib.request.Request(
        hyp.API_URL, data=json.dumps(body).encode(),
        headers={"x-api-key": key,
                 "anthropic-version": hyp.API_VERSION,
                 "content-type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        try:
            msg = json.loads(e.read().decode())["error"]["message"]
        except Exception:                          # noqa: BLE001
            msg = str(e)
        raise ProseUnavailable(f"API error {e.code}: {msg}") from e
    except Exception as e:                         # noqa: BLE001
        raise ProseUnavailable(f"network: {e}") from e
    # Billed whether or not the reply parses — meter first.
    try:
        hyp.log_llm_spend(payload.get("usage") or {}, payload.get("model") or body["model"],
                          kind=kind)
    except Exception:                              # noqa: BLE001
        pass
    stop = payload.get("stop_reason")
    if stop == "refusal":
        raise ProseUnavailable("the model declined the request")
    # Truncation BEFORE parsing: a reply cut off at the ceiling is broken
    # JSON, and reporting it as "unparseable" sends the reader debugging
    # the schema when the fix is the ceiling. (Learned from a real run.)
    if stop == "max_tokens":
        raise ProseUnavailable(
            "reply truncated at max_tokens — the ceiling is too low for "
            "this prompt")
    text = next((b.get("text") for b in payload.get("content") or []
                 if b.get("type") == "text"), None)
    if not text:
        raise ProseUnavailable(f"no text in response (stop={stop})")
    try:
        return json.loads(text)
    except ValueError as e:
        raise ProseUnavailable(f"unparseable reply: {e}") from e


# --- shared shape: headline / overall / one note per sport -------------------
SCHEMA_PROSE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["headline", "overall", "by_sport"],
    "properties": {
        "headline": {"type": "string"},
        "overall": {"type": "string"},
        "by_sport": {
            "type": "array",
            "items": {"type": "object", "additionalProperties": False,
                      "required": ["sport", "note"],
                      "properties": {"sport": {"type": "string"},
                                     "note": {"type": "string"}}}},
    },
}

SYSTEM_NIGHT = """You write the nightly postmortem column for a sports \
betting analytics site's public track-record page. You are handed the \
night's graded picks as JSON — results the site's own arithmetic already \
produced. Your job is narrative, nothing else.

Rules, all hard:
- Use ONLY numbers present in the JSON. Never invent a stat, a score, a \
price, or a reason the data does not carry.
- Honest diary voice: losses are losses. No hype, no hedging, no advice, \
no predictions, no "lock" talk.
- Lost picks carry a measured "cause" (variance | blowout | short run) \
and, where the closing line was captured, a "process" verdict ("good" = \
our number beat the close, "bad" = the market faded us). Open the \
overall with the verdict those tags support: process losses are the \
model's to own; variance losses that beat the close are the game's tax, \
not an error. Use the tags exactly as given — never re-diagnose a \
tagged loss into a different story.
- Write one short note per sport that appears in the pack (its key in \
by_sport), plus a 2-4 sentence overall paragraph and a headline under \
80 characters.
- Plain English a casual reader follows; a sharp reader should find \
nothing to object to."""

SYSTEM_WEEK = """You write the weekly model brief for a sports betting \
analytics site — the analyst's note explaining what the site's \
self-learning system actually did this week. You are handed JSON \
containing each sport's week and season record and the learning ladder's \
current state (calibration temperatures, recency dials, player-memory \
adoptions, loss patterns, hypothesis verdicts) — all computed by the \
site's own arithmetic.

Rules, all hard:
- Use ONLY facts in the JSON. Never invent a number or a cause.
- The JSON's "scope" block says what each count is. Quote a sport's \
record_page figures as its record — that is the number the site's Record \
page shows and the reader will compare against. Any other count \
(diary_all_time, this_week, a category) must be named for what it is.
- The learning is per sport; write one short note per sport listed in \
the pack, plus a 3-5 sentence overall paragraph and a headline under 80 \
characters. A sport where nothing changed gets one honest sentence.
- Explain plainly what a change MEANS for the board (a self-closed \
market hard-passes; an adopted dial reweights recent form) without \
promising results. No advice, no predictions."""


NOTE_CAP = 900


def _trim(text, cap: int = NOTE_CAP) -> str:
    """Cap a note at a SENTENCE boundary. A hard slice shipped a real NFL
    paragraph ending "every corrected Brier came ou" — a cut that reads as
    a bug is worse than a shorter note."""
    t = str(text or "")
    if len(t) <= cap:
        return t
    cut = t[:cap]
    best = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "),
               cut.rfind(".\n"))
    if best > cap // 2:
        return cut[:best + 1].rstrip()
    return cut.rsplit(" ", 1)[0].rstrip() + " …"


def _ensure_coverage(out: dict, pack_sports: list[str],
                     fallback) -> dict[str, str]:
    """Every sport in the pack gets a note — the model's mood is not
    allowed to decide coverage. Off-pack sports the model added are
    dropped; missing ones are back-filled from the pack's own numbers."""
    got = {}
    for row in (out.get("by_sport") or []):
        if isinstance(row, dict) and row.get("sport") in pack_sports:
            got[row["sport"]] = _trim(row.get("note"))
    return {sp: (got.get(sp) or _trim(fallback(sp)))
            for sp in pack_sports}


def _checked(out: dict, pack: dict, kind: str, key: str,
             headline_fallback: str) -> dict:
    """The model's reply with every sentence whose numbers the pack cannot
    account for taken out (`engine.numcheck`, audit P0-3).

    The prompt's "use ONLY numbers present in the JSON" was the only guard
    between a model's invention and the public Record page. A headline
    that fails is replaced by one built from the pack; an empty sport note
    is back-filled by `_ensure_coverage` from the pack's own numbers, as a
    missing one always was. Every drop is logged to `data/llm_drops.jsonl`.
    """
    from . import numcheck
    ok = numcheck.allowed(pack)
    dropped: list = []

    def _one(text):
        kept, d = numcheck.scrub(str(text or ""), pack, ok=ok)
        dropped.extend(d)
        return kept

    head = _one(out.get("headline"))
    rows = []
    for row in (out.get("by_sport") or []):
        if isinstance(row, dict):
            rows.append({**row, "note": _one(row.get("note"))})
    checked = {"headline": head.strip() or headline_fallback,
               "overall": _one(out.get("overall")),
               "by_sport": rows}
    numcheck.log_drops(kind, key, dropped)
    return checked


def _night_headline(pack: dict) -> str:
    """A headline from the pack alone, for when the model's fails the check."""
    by = pack.get("by_sport") or {}
    w = sum(int(v.get("won") or 0) for v in by.values())
    lo = sum(int(v.get("lost") or 0) for v in by.values())
    net = sum(float(v.get("net_units") or 0) for v in by.values())
    return f"{pack.get('date')}: {w}-{lo}, {net:+.2f}u"


def _load_list(path: Path) -> list:
    try:
        rows = json.loads(path.read_text()) if path.is_file() else []
        return rows if isinstance(rows, list) else []
    except (ValueError, OSError):
        return []


def _save_list(rows: list, path: Path, keep: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wholefile.put(path, json.dumps(rows[-keep:], indent=1))


# --- lane one: the nightly postmortem ----------------------------------------
def _day() -> str:
    """The day a bet belongs to — `ledger.day_expr`, the one expression
    every reader of the journal's calendar shares."""
    from .ledger import day_expr
    return day_expr()


def diary_date(lconn) -> str | None:
    """The most recent ISO date with graded diary picks.

    `MAX(date)` alone would be a trap: NFL journals under week labels
    ("2026-W1"), and "W" string-sorts above every digit — the postmortem
    would chase a label that is not a night. Since 2026-09-11 football
    rows carry the calendar in `game_day` (`ledger.day_expr` reads it
    first), so a Sunday's football IS a night here now; a row with only
    its week label still is not, and the GLOB keeps it out.
    """
    r = lconn.execute(
        f"SELECT MAX({_day()}) FROM bets WHERE status IN "
        "('won','lost','push','void') AND category IN (?,?,?) "
        f"AND {_day()} GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'",
        DIARY_CATEGORIES).fetchone()
    return r[0] if r and r[0] else None


def _round(v, places: int):
    """``v`` to ``places``, or ``v`` itself when it is not a number (None stays None)."""
    try:
        return round(float(v), places)
    except (TypeError, ValueError):
        return v


def postmortem_pack(lconn, date: str) -> dict:
    from .ledger import _bet_clv, process_grade
    rows = [dict(r) for r in lconn.execute(
        "SELECT sport, player, market, side, line, odds, status, "
        "stake_units, pnl_units, hit_prob, category, closing_line, "
        "closing_odds, closing_fair, fair_consensus, loss_cause FROM bets "
        f"WHERE {_day()}=? AND status IN ('won','lost','push','void') "
        "AND category IN (?,?,?)", (date, *DIARY_CATEGORIES))]
    for r in rows:
        # The evidence layer, computed before the writer ever sees the
        # night: the settle pass's measured cause on each loss, and the
        # closing line's verdict on the decision itself.
        clv = _bet_clv(r)
        r["clv"] = round(clv, 3) if clv is not None else None
        r["process"] = process_grade(r)
        r["cause"] = r.get("loss_cause") if r["status"] == "lost" else None
    by: dict[str, list] = {}
    for r in rows:
        by.setdefault(r["sport"], []).append(r)
    summary = {}
    for sp, v in sorted(by.items()):
        picks = sorted(v, key=lambda b: -abs(b.get("pnl_units") or 0))[:12]
        summary[sp] = {
            "graded": len(v),
            "won": sum(1 for b in v if b["status"] == "won"),
            "lost": sum(1 for b in v if b["status"] == "lost"),
            "pushed": sum(1 for b in v if b["status"] == "push"),
            "voided": sum(1 for b in v if b["status"] == "void"),
            "net_units": round(sum(b.get("pnl_units") or 0 for b in v), 2),
            # Units to two places and the chance to three, as the page says them: the writer quotes the
            # numbers it is handed, and an unrounded "+0.4435" reached the Record page (27 November 2026).
            "picks": [{k: (_round(b.get(k), 3 if k == "hit_prob" else 2)
                           if k in ("stake_units", "pnl_units", "hit_prob") else b.get(k))
                       for k in ("player", "market", "side", "line", "odds", "status",
                                 "stake_units", "pnl_units", "hit_prob", "category",
                                 "clv", "process", "cause")}
                      for b in picks],
        }
        lost = [b for b in v if b["status"] == "lost"]
        if lost:
            causes: dict[str, int] = {}
            for b in lost:
                key = (b.get("cause") or "untagged").split(" (")[0]
                causes[key] = causes.get(key, 0) + 1
            summary[sp]["loss_causes"] = causes
        proc = {
            "lost_beat_close": sum(1 for b in lost
                                   if b.get("process") == "good"),
            "lost_market_faded": sum(1 for b in lost
                                     if b.get("process") == "bad"),
            "won_market_faded": sum(1 for b in v if b["status"] == "won"
                                    and b.get("process") == "bad"),
        }
        if any(proc.values()):
            summary[sp]["process"] = proc
    pack = {"date": date, "sports": sorted(by), "by_sport": summary}
    # Trim the biggest sport's pick lists until the pack fits the cap.
    while len(json.dumps(pack)) > MAX_PACK_CHARS:
        big = max(summary, key=lambda s: len(summary[s]["picks"]))
        if not summary[big]["picks"]:
            break
        summary[big]["picks"].pop()
    return pack


def _night_fallback(pack: dict):
    def fb(sport: str) -> str:
        s = pack["by_sport"].get(sport) or {}
        return (f"{s.get('won', 0)}-{s.get('lost', 0)} on the night, "
                f"{s.get('net_units', 0):+.2f}u across {s.get('graded', 0)} "
                f"graded pick{'' if s.get('graded', 0) == 1 else 's'}.")
    return fb


def write_postmortem(lconn, date: str | None = None,
                     path: Path | str | None = None) -> dict:
    """The paid step: one call, one dated diary entry. Idempotence and the
    cap live in nightly(); this writes when asked."""
    p = Path(path if path is not None else POSTMORTEM_PATH)
    date = date or diary_date(lconn)
    if not date:
        raise ProseUnavailable("no graded picks on any night yet")
    pack = postmortem_pack(lconn, date)
    if not pack["sports"]:
        raise ProseUnavailable(f"nothing graded on {date}")
    out = _checked(_call(SYSTEM_NIGHT, json.dumps(pack), SCHEMA_PROSE, "postmortem"),
                   pack, "postmortem", date, _night_headline(pack))
    entry = {
        "date": date,
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "model": _model(),
        "headline": str(out.get("headline") or "")[:120],
        "overall": str(out.get("overall") or "")[:1500],
        "by_sport": _ensure_coverage(out, pack["sports"],
                                     _night_fallback(pack)),
    }
    rows = [r for r in _load_list(p) if r.get("date") != date]
    rows.append(entry)
    rows.sort(key=lambda r: r.get("date") or "")
    _save_list(rows, p, KEEP_POSTMORTEMS)
    return entry


def nightly(lconn, log=print, path: Path | str | None = None) -> str:
    """The automatic lane: guarded, idempotent, capped. Returns a status
    word rather than raising — the settle pass must never fail on prose."""
    p = Path(path if path is not None else POSTMORTEM_PATH)
    if not hyp._api_key():
        return "no-key"
    date = diary_date(lconn)
    if not date:
        return "nothing-graded"
    if any(r.get("date") == date for r in _load_list(p)):
        return "already"
    if not under_cap():
        log(f"  prose: paused — ${month_spent():.2f} of the "
            f"${cap_usd():.2f} monthly LLM cap is spent")
        return "capped"
    try:
        e = write_postmortem(lconn, date, p)
        log(f"  prose: nightly postmortem written for {e['date']} "
            f"({', '.join(sorted(e['by_sport']))})")
        return f"done:{e['date']}"
    except ProseUnavailable as exc:
        log(f"  ⚠️  postmortem skipped: {exc}")
        return "failed"


# --- lane two: the weekly model brief ----------------------------------------
#: A sport whose Record-page count was zero at the last brief and is at
#: least this now has OPENED; the brief is re-written rather than left
#: saying "nothing graded this season" for the rest of the week.
REBRIEF_MIN = 10


def _is_day(v) -> bool:
    """`YYYY-MM-DD` and nothing else — the diary's own GLOB, in Python."""
    t = str(v or "")
    return (len(t) == 10 and t[4] == "-" and t[7] == "-"
            and t[:4].isdigit() and t[5:7].isdigit() and t[8:].isdigit())


def _tally(rows: list) -> dict:
    return {"graded": len(rows),
            "won": sum(1 for r in rows if r["status"] == "won"),
            "lost": sum(1 for r in rows if r["status"] == "lost"),
            "net_units": round(sum(r.get("pnl_units") or 0 for r in rows), 2)}


def brief_pack(lconn) -> dict:
    """What the weekly brief is handed.

    Ethan, 2026-09-14, reading the brief beside the Record page: "it only
    shows 182 mlb bets graded but we have like 511 bets on the record
    pages." Both were true and neither said what it counted. The brief
    tallied main + long shots + parlays, all time, staked or not; the
    Record page counts the main book, staked, since `RECORD_EPOCH`. So
    the pack now carries the RECORD PAGE'S OWN FIGURE per sport, in the
    Record page's own definition (`ledger.performance`, same categories,
    same epoch), named as such, and the diary breakdown beside it named
    for what it is — and the system prompt tells the writer which one is
    "the record". The reader can now hold the two pages side by side.

    "This week" is windowed on the GAME DAY (`ledger.day_expr`), not on
    `date`: football's `date` is a week label, and "2026-W01" >= any ISO
    day is true for every football row ever journaled.
    """
    from . import ledger
    from . import losspatterns as lp
    week_ago = (_dt.date.today() - _dt.timedelta(days=7)).isoformat()
    # EVERY BOOK THE RECORD PAGE GRADES, per league: its chips' own count (`ledger.journaled_counts`, the
    # page's window). The diary below counts three books, and a league with none in them (hockey, college
    # basketball, the WNBA, UFC) was briefed "Nothing journaled yet" beside a Record page grading its Most
    # Likely picks, in a brief whose own overview said a WNBA market had closed itself (27 November 2026).
    posted = ledger.journaled_counts(lconn, since=ledger.RECORD_EPOCH).get("by_sport") or {}
    per = {}
    for sp in ledger.TRACKED_SPORTS:
        rows = [dict(r) for r in lconn.execute(
            f"SELECT {_day()} AS day, status, pnl_units, category FROM bets "
            "WHERE sport=? AND status IN ('won','lost','push') "
            "AND category IN (?,?,?)", (sp, *DIARY_CATEGORIES))]
        # AN ISO DAY, or not this week. A football row that still has no
        # game_day falls back to its week label, and "2026-W01" is above
        # every ISO date in a string compare — it would be "this week"
        # forever. It stays on the record and out of the window.
        wk = [r for r in rows
              if _is_day(r.get("day")) and str(r["day"]) >= week_ago]
        rec = ledger.performance(lconn, sp, since=ledger.RECORD_EPOCH)
        per[sp] = {
            "record_page": {"graded": int(rec.get("settled") or 0),
                            "won": int(rec.get("wins") or 0),
                            "lost": int(rec.get("losses") or 0),
                            "net_units": round(float(rec.get("net_units") or 0), 2)},
            "posted_graded": int((posted.get(sp) or {}).get("settled") or 0),
            "diary_all_time": _tally(rows),
            "diary_by_category": {c: _tally([r for r in rows if r["category"] == c])
                                  for c in DIARY_CATEGORIES},
            "this_week": _tally(wk),
        }
    scope = {
        "record_page": ("the number the site's Record page shows: the main "
                        f"book only, staked picks, since {ledger.RECORD_EPOCH} "
                        "— quote THIS as the record"),
        "diary_all_time": ("main + long shots + parlays, all time, staked or "
                           "not — a wider count; name it if you use it"),
        "this_week": "the last seven days by game day, diary categories",
        "posted_graded": ("every graded pick the Record page shows for the league, in all its books (Most "
                          "Likely and the board as well as the three above). A league with none in "
                          "record_page or diary_all_time can still have these: say how many, never that "
                          "nothing is journaled"),
    }
    from .ledger import _self_tuning_block
    st = _self_tuning_block()
    hl_store = hyp.load()
    ladder = {
        "calibration": (st.get("markets") or [])[:20],
        "self_closed": st.get("closed") or [],
        "recency_dials": (st.get("weights") or [])[:20],
        "player_memory": (st.get("players") or [])[:20],
        "loss_patterns": [
            {k: f.get(k) for k in ("sport", "market", "dim", "value",
                                   "status", "reading")}
            for f in (lp.load().get("findings") or [])[:12]],
        "hypotheses": [
            {k: h.get(k) for k in ("sport", "market", "claim", "status",
                                   "action", "reading")}
            for h in (hl_store.get("hypotheses") or [])[:12]],
    }
    pack = {"week_of": _dt.date.today().isoformat(),
            "sports": list(ledger.TRACKED_SPORTS),
            "scope": scope,
            "by_sport": per, "ladder": ladder}
    for key in ("player_memory", "recency_dials", "calibration",
                "loss_patterns", "hypotheses"):
        while len(json.dumps(pack)) > MAX_PACK_CHARS and ladder[key]:
            ladder[key].pop()
    return pack


def _week_fallback(pack: dict):
    def fb(sport: str) -> str:
        s = (pack["by_sport"].get(sport) or {})
        wk = s.get("this_week") or {}
        rec = s.get("record_page") or s.get("season") or {}
        if not (rec.get("graded") or 0) and not (
                (s.get("diary_all_time") or {}).get("graded") or 0):
            n = int(s.get("posted_graded") or 0)
            if n:
                return (f"No Edge, Long Shots or parlay picks graded yet; the Record page grades "
                        f"{n:,} of its other picks.")
            return "Nothing journaled yet — its learning switches on with " \
                   "its first graded picks."
        return (f"{wk.get('won', 0)}-{wk.get('lost', 0)} this week "
                f"({wk.get('net_units', 0):+.2f}u); "
                f"{rec.get('won', 0)}-{rec.get('lost', 0)} on the record "
                f"({rec.get('graded', 0)} graded, the Record page's count).")
    return fb


def _graded_by_sport(pack: dict) -> dict:
    return {sp: int(((v.get("record_page") or {}).get("graded")) or 0)
            for sp, v in (pack.get("by_sport") or {}).items()}


def _season_opened(prev: dict, now: dict) -> list:
    """Sports that were under REBRIEF_MIN graded picks at the last brief
    and are at or over it now — a week-old "nothing graded this season"
    is wrong for the rest of the week otherwise. Crossing the floor
    happens once a season, so this is one extra call a season per sport."""
    return [sp for sp, n in now.items()
            if n >= REBRIEF_MIN > int((prev or {}).get(sp) or 0)]


def write_brief(lconn, path: Path | str | None = None) -> dict:
    p = Path(path if path is not None else BRIEF_PATH)
    pack = brief_pack(lconn)
    out = _checked(_call(SYSTEM_WEEK, json.dumps(pack), SCHEMA_PROSE, "brief"),
                   pack, "brief", pack["week_of"],
                   f"The week of {pack['week_of']}: what the model did")
    entry = {
        "week_of": pack["week_of"],
        "generated_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "model": _model(),
        "headline": str(out.get("headline") or "")[:120],
        "overall": str(out.get("overall") or "")[:1800],
        "by_sport": _ensure_coverage(out, pack["sports"],
                                     _week_fallback(pack)),
        # The Record page's count per sport at the time of writing, so
        # the next pass can tell a season has opened since.
        "graded_by_sport": _graded_by_sport(pack),
        "scope": pack.get("scope") or {},
    }
    rows = _load_list(p)
    rows.append(entry)
    _save_list(rows, p, KEEP_BRIEFS)
    return entry


def weekly(lconn, log=print, path: Path | str | None = None) -> str:
    """Automatic cadence: one brief per BRIEF_EVERY_DAYS. Same guard order
    as nightly() — and the same promise to never raise into the settle."""
    p = Path(path if path is not None else BRIEF_PATH)
    if not hyp._api_key():
        return "no-key"
    graded = lconn.execute(
        "SELECT COUNT(*) FROM bets WHERE status IN ('won','lost','push')"
    ).fetchone()[0]
    if not graded:
        return "nothing-graded"
    rows = _load_list(p)
    opened: list = []
    if rows:
        try:
            last = _dt.date.fromisoformat(rows[-1].get("week_of") or "")
            if (_dt.date.today() - last).days < BRIEF_EVERY_DAYS:
                # A SEASON OPENING BREAKS THE CADENCE. Ethan, 2026-09-14:
                # the brief on the Results page read "NFL — nothing
                # graded this week or this season" the day after the
                # first Sunday's bets settled, and would have for the
                # rest of the week. One extra call when a sport's record
                # goes from nothing to something; the cap still stands.
                opened = _season_opened(rows[-1].get("graded_by_sport"),
                                        _graded_by_sport(brief_pack(lconn)))
                if not opened:
                    return "already"
        except ValueError:
            pass
    if not under_cap():
        log(f"  prose: paused — ${month_spent():.2f} of the "
            f"${cap_usd():.2f} monthly LLM cap is spent")
        return "capped"
    try:
        e = write_brief(lconn, p)
        log(f"  prose: weekly model brief written ({e['week_of']})"
            + (f" — early, {', '.join(opened)} opened" if opened else ""))
        return f"done:{e['week_of']}"
    except ProseUnavailable as exc:
        log(f"  ⚠️  weekly brief skipped: {exc}")
        return "failed"


# --- the lab's weekly propose, automated under the same guards ---------------
LAB_EVERY_DAYS = 7


def weekly_lab(lconn, log=print) -> str:
    """One paid propose per week, self-run: without it the lab only
    re-tests old hypotheses and never gets new ones — a recurring manual
    chore, which is exactly the thing this operation does not keep. Same
    guard order and the same promise as the other automatic lanes: key,
    fresh-enough store, cap, and never a raise into the settle pass."""
    if not hyp._api_key():
        return "no-key"
    graded = lconn.execute(
        "SELECT COUNT(*) FROM bets WHERE status IN ('won','lost','push')"
    ).fetchone()[0]
    if not graded:
        return "nothing-graded"
    store = hyp.load()
    try:
        last = _dt.date.fromisoformat(store.get("last_proposed") or "")
        if (_dt.date.today() - last).days < LAB_EVERY_DAYS:
            return "already"
    except ValueError:
        pass
    if not under_cap():
        log(f"  prose: lab propose paused — ${month_spent():.2f} of the "
            f"${cap_usd():.2f} monthly LLM cap is spent")
        return "capped"
    try:
        out = hyp.propose(lconn)
        n = len(out.get("hypotheses") or [])
        log(f"  hypothesis lab: weekly propose ran — {n} hypothesis(es) "
            f"in the store, tribunal applied")
        return "done"
    except hyp.HypothesisUnavailable as exc:
        log(f"  ⚠️  weekly propose skipped: {exc}")
        return "failed"


# --- lane three: the triage bench (CLI only, never automatic) ----------------
SCHEMA_TRIAGE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["proposals"],
    "properties": {"proposals": {
        "type": "array",
        "items": {"type": "object", "additionalProperties": False,
                  "required": ["dimension", "bands", "data_needed",
                               "source", "rationale"],
                  "properties": {"dimension": {"type": "string"},
                                 "bands": {"type": "string"},
                                 "data_needed": {"type": "string"},
                                 "source": {"type": "string"},
                                 "rationale": {"type": "string"}}}}},
}

SYSTEM_TRIAGE = """You are drafting engineering specs for a sports betting \
analytics engine's blind-spot miner. The miner slices a graded-bet journal \
by fixed dimensions (currently: side, odds band, stated-probability band, \
horizon, book) under false-discovery control. The hypothesis lab's \
watchlist (in the JSON) names ideas that CANNOT be tested yet because no \
journaled dimension carries them.

Draft at most 3 concrete specs, each turning one watchlist idea into a \
new miner dimension: a short dimension name, the discrete bands it would \
take, exactly what must be recorded on each bet at pick time, where that \
data would come from given the site's existing feeds (listed in the \
JSON), and why the slice could plausibly separate wins from losses. \
Favor data the site already touches. You are proposing measurements, \
never probabilities."""


def triage_pack(lconn) -> dict:
    from . import ledger
    from . import losspatterns as lp
    watch = hyp.load().get("watchlist") or []
    markets = [dict(r) for r in lconn.execute(
        "SELECT sport, market, COUNT(*) n FROM bets WHERE status IN "
        "('won','lost') GROUP BY sport, market ORDER BY n DESC")][:20]
    return {
        "watchlist": watch,
        "current_dimensions": list(lp.DIMS) if hasattr(lp, "DIMS")
        else ["side", "odds", "prob", "horizon", "book"],
        "journaled_markets": markets,
        "sports": list(ledger.TRACKED_SPORTS),
        "existing_feeds": [
            "The Odds API (prices, books, line history)",
            "MLB Stats API (boxscores, lineups, parks, weather via "
            "Open-Meteo)", "nflverse (NFL players, depth charts)",
            "ESPN scoreboards (NBA/WNBA/CFB)", "own ingested game logs "
            "and odds snapshots"],
    }


def triage(lconn) -> dict:
    pack = triage_pack(lconn)
    if not pack["watchlist"]:
        raise ProseUnavailable(
            "the hypothesis lab has no watchlist yet — run "
            "`python3 hypotheses.py` first")
    return _call(SYSTEM_TRIAGE, json.dumps(pack), SCHEMA_TRIAGE, "triage")


# --- what the website reads (store-only, never a call) -----------------------
def site_block() -> dict:
    """The record.json block. Reads stores and the spend ledger; the export
    path must never be able to spend a token."""
    pms = _load_list(POSTMORTEM_PATH)
    briefs = _load_list(BRIEF_PATH)
    return {
        "postmortem": pms[-1] if pms else None,
        "brief": briefs[-1] if briefs else None,
        "cap_usd": cap_usd(),
        "month_usd": round(month_spent(), 2),
        "capped": not under_cap(),
    }
