"""Trivia in the stoppages: a running quiz about the two teams in the game, at every timeout, break between periods
or between innings, answered on the game page.

From the ideas list (docs/IDEAS.md, the live game list's eleventh): "At a timeout or between innings, one question off
the season logs ('Who leads CIN in receiving yards?'), answered in the chat." A break in a game is the part nobody
watches; this gives it something to do.

A QUIZ, NOT ONE QUESTION (8 December 2026). Ethan, the card at halftime of a Seahawks game with its one question
answered: "for this trivia we can't just ask one question, we gotta keep asking questions since it's supposed too be
a pass time. Make sure it's specific too the teams in that game". So a break is a quiz: answer one and the next is
asked at once, for as long as the break lasts, each reader at their own pace through the game's questions, all in the
same order and none asked twice in a game; how many a reader has right this game is kept beside it. Every question is
about the two teams playing:
  * THIS GAME SO FAR, off the game's own box (the deep file's ``players``; hockey's off the loop's own box file,
    `with_box`): who leads the game in a stat, asked first at every break, with the break in its key, as the game's
    own numbers move between breaks;
  * THEIR SEASONS, off the season logs the boards read (player_game_logs, the history database), a team's rows under
    every spelling the feeds use for it: who leads either team in a stat; who has the most of it of four across both;
    how many the second man in a stat has; who had the most in one game; who leads either team over its last five
    games; and which side does more a game;
  * THEIR LAST MEETING (the logs' latest game with each side the other's opponent, within MEET_SEASONS seasons): who
    had the most in a stat that day, and who won it (the games table);
  * THEIR RECORDS (the games table): each side's won-lost, and how much it scores a game.
A side with fewer than MIN_TEAM_GAMES games logged this season is asked about last season, and the question says so;
a question whose top two are tied is not asked, nor a count too small to ask about (HOWMANY_MIN).

WHEN A QUESTION IS ASKED. Read off the game's own deep file (web/data/pbp/{league}_{id}.json), the one Call it reads
(`stoppage`):
  * baseball — between half-innings (the scoreboard's "Middle 5th", "End 5th");
  * the rest — a timeout or the two-minute warning as the last play, the clock run out at the end of a period, or the
    scoreboard holding ("Halftime", "End of 3rd", a delay).
A question is kept the first time any reader is asked it (``trivia_asked``, keyed by what it asks: ``qid``), so every
reader in the game is asked the same question with the same answer, and is answered against that.

ANSWERED ONCE. A free account answers each question once, while a break lasts; the right answer and how the room
answered show at once, as counts, with the next question. Kept: each answer with its account (``trivia_answers``),
named in the Privacy Policy, deleted with the account, and pruned with the question after KEEP_S. A right answer pays
karma inside its daily ceiling (engine/karma "trivia"), however many are asked. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path

LEAGUES = ("nfl", "cfb", "nba", "wnba", "nhl", "mlb", "cbb")
#: The stats asked about, per kind of game: (market in the logs and the box, words).
STATS = {
    "football": (("rec_yds", "receiving yards"), ("rush_yds", "rushing yards"), ("receptions", "catches"),
                 ("rec_td", "receiving touchdowns"), ("rush_td", "rushing touchdowns")),
    "hoops": (("pts", "points"), ("reb", "rebounds"), ("ast", "assists"), ("fg3m", "threes"),
              ("stl", "steals"), ("blk", "blocks")),
    "hockey": (("goals", "goals"), ("assists", "assists"), ("points", "points"), ("sog", "shots on goal"),
               ("hits", "hits")),
    "mlb": (("hits", "hits"), ("home_runs", "home runs"), ("total_bases", "total bases"),
            ("strikeouts", "strikeouts pitched")),
}
#: What a side scores, in each kind's word, for "how much does it score a game".
SCORES = {"football": "points", "hoops": "points", "hockey": "goals", "mlb": "runs"}
#: Answers to choose from, at most (a "which side" or "who won" question has two).
OPTIONS = 4
#: Games a team needs logged this season before this season is asked about.
MIN_TEAM_GAMES = 4
#: "Over its last five games".
RECENT = 5
#: A "how many" is asked only of a count this big or more: under it the four choices crowd zero.
HOWMANY_MIN = 4
#: This game's own questions asked first at a break, at most.
IN_GAME_MAX = 2
#: Seasons looked back through for the sides' last meeting.
MEET_SEASONS = 3
#: A game's questions are built once an hour at most (the logs move nightly).
BANK_TTL_S = 3600
#: Questions and answers are kept this long.
KEEP_S = 3 * 86400
#: Old questions and answers are swept at most this often.
PRUNE_EVERY_S = 600
#: Hockey's skater lines are in the live loop's own box file (livescore_build.nhl_box_pass), not the deep file; one
#: written longer ago than this is no box at all (the loop has stopped writing it; engine/sliplive reads it the same).
NHL_BOX_FILE = "live_nhl_box.json"
BOX_FRESH_S = 15 * 60

_HOLD = re.compile(r"halftime|end of|delay|suspend", re.I)
_TIMEOUT = re.compile(r"timeout|two[- ]minute", re.I)
_INNING_BREAK = re.compile(r"^(middle|mid|end)\b", re.I)
_RUN_OUT = {"0:00", "0.0", "0:00.0", "00:00"}
_DAY = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_bank: dict = {}
_swept = [0.0]


def ensure_tables(conn) -> None:
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS trivia_asked (
        room TEXT NOT NULL, qkey TEXT NOT NULL, q TEXT NOT NULL, at REAL NOT NULL,
        PRIMARY KEY (room, qkey));
      CREATE TABLE IF NOT EXISTS trivia_answers (
        user_id INTEGER NOT NULL, room TEXT NOT NULL, qkey TEXT NOT NULL,
        pick INTEGER NOT NULL, at REAL NOT NULL,
        PRIMARY KEY (user_id, room, qkey));
      CREATE INDEX IF NOT EXISTS trivia_answers_q ON trivia_answers (room, qkey);
    """)
    conn.commit()


def _kind(league: str) -> str:
    return {"nfl": "football", "cfb": "football", "nba": "hoops", "wnba": "hoops", "cbb": "hoops",
            "nhl": "hockey", "mlb": "mlb"}.get(league, "")


def room_of(doc: dict) -> str:
    return f"{(doc or {}).get('league') or ''}_{(doc or {}).get('event_id') or ''}"


def stoppage(doc: dict) -> str | None:
    """The key of the break the game is in now, or None while play is on.
    js/detail.js trStop reads the same file the same way, so the page asks
    only when there is something to ask."""
    live = (doc or {}).get("live") or {}
    if str(live.get("state") or "") != "live":
        return None
    period = str(live.get("period") or "").strip()
    if (doc or {}).get("league") == "mlb":
        return f"inn:{period}" if _INNING_BREAK.match(period) else None
    hold = str(live.get("hold") or "").strip()
    if hold and _HOLD.search(hold):
        return f"hold:{period}:{hold.lower()[:24]}"
    plays = [p for p in (doc or {}).get("plays") or [] if isinstance(p, dict)]
    last = plays[-1] if plays else {}
    if _TIMEOUT.search(str(last.get("event") or "")):
        return f"to:{last.get('id') or len(plays)}"
    if str(live.get("clock") or "").strip() in _RUN_OUT:
        return f"brk:{period}"
    return None


def _seed(*parts) -> int:
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:12], 16)


def _shuffled(items: list, seed: int) -> list:
    out = list(items)
    for i in range(len(out) - 1, 0, -1):
        seed = (seed * 6364136223846793005 + 1442695040888963407) % (1 << 64)
        j = seed % (i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def _num(v: float) -> str:
    return f"{v:,.0f}" if abs(v - round(v)) < 1e-9 else f"{v:,.1f}"


# ─── the questions ───────────────────────────────────────────────────────────
def _ask(qid: str, tag: str, text: str, options: list, answer: int, why: str, kind: str = "names") -> dict:
    """One question as it is kept: what it asks (``qid``, the same every time it is built for the game), a few words
    on where it comes from (``tag``), the choices, the right one's place, and the line said once it is answered.
    ``kind`` says what the choices are: names, numbers or sides."""
    return {"qid": qid, "tag": tag, "text": text, "options": [str(o) for o in options], "answer": int(answer),
            "why": why, "kind": kind}


def _names(qid: str, tag: str, text: str, rows: list, words: str, seed: int, why: str | None = None) -> dict:
    """Four names off rows best first ``[(value, name, ...)]``, the best among them in a shuffled place."""
    rows = list(rows[:OPTIONS])
    best = rows[0]
    order = _shuffled(rows, seed)
    return _ask(qid, tag, text, [r[1] for r in order], order.index(best), why or f"{best[1]}: {_num(best[0])} {words}")


def _near(v: float, seed: int, frac: float = 0.125, places: int = 0) -> tuple:
    """(four numbers in words, rising, and where the true one is): the true one and three wrong ones a step apart (an
    eighth of it, at least the smallest step shown), the true one first to fourth by the seed, none at or below zero."""
    unit = 10 ** -places
    step = max(unit, round(abs(v) * frac, places))
    k = seed % OPTIONS
    while k and v - k * step <= 0:
        k -= 1
    vals = [round(v + (i - k) * step, places) for i in range(OPTIONS)]
    return [f"{x:,.{places}f}" for x in vals], k


def _records(w: int, lost: int, tied: int, seed: int):
    """(four won-lost records with as many games, most wins first, and where the true one is), or None under four
    choices: the true one in a place set by the seed where the season allows it."""
    lo, hi = -w, lost                       # wins can move from -w (none) to +lost (all)
    if hi - lo + 1 < OPTIONS:
        return None
    k = seed % OPTIONS                      # the true one's place, most wins first
    start = max(lo, min(k - (OPTIONS - 1), hi - (OPTIONS - 1)))
    start = min(max(start, lo), hi - (OPTIONS - 1))
    ds = list(range(start + OPTIONS - 1, start - 1, -1))   # most wins first
    tail = f"–{tied}" if tied else ""
    return [f"{w + d}–{lost - d}{tail}" for d in ds], ds.index(0)


def _club(hist, league: str, team: str, markets) -> dict | None:
    """One side's season off the logs: {team, names, season, when, games, totals, best, recent} where totals and
    recent (its last RECENT games, this season only) are {market: [(total, player)]} and best {market: [(value,
    player, opponent)]} each player's biggest game, all best first; None where the logs hold no season."""
    from .divisions import spellings
    names = spellings(league, team) or [team]
    marks = ",".join("?" * len(names))
    row = hist.execute("SELECT MAX(season) FROM player_game_logs WHERE sport=?", (league,)).fetchone()
    season = row[0] if row else None
    if season is None:
        return None

    def played(s):
        return hist.execute(f"SELECT COUNT(DISTINCT game_id) FROM player_game_logs WHERE sport=? AND season=? "
                            f"AND team IN ({marks})", (league, s, *names)).fetchone()[0]
    when, games = "this season", played(season)
    if games < MIN_TEAM_GAMES:
        season, when = season - 1, "last season"
        games = played(season)
    mk = ",".join("?" * len(markets))
    # One read of the side's rows in the stats asked, summed here: a GROUP BY or an ORDER BY in it would draw the
    # planner off the team's index (engine/db TEAM_INDEX) onto one that spans every season of the league, and the
    # market's "+" keeps it off the market's.
    rows = hist.execute(f"SELECT player, market, value, opponent, game_id, period FROM player_game_logs WHERE sport=? "
                        f"AND season=? AND team IN ({marks}) AND +market IN ({mk})",
                        (league, season, *names, *markets)).fetchall()
    tot: dict = {}
    top: dict = {}
    last: dict = {}
    for player, market, value, opp, gid, period in rows:
        if not player or value is None:
            continue
        key, v = (str(player), market), float(value)
        tot[key] = tot.get(key, 0.0) + v
        if v > top.get(key, (0.0, ""))[0]:
            top[key] = (v, str(opp or ""))
        last[str(gid)] = max(last.get(str(gid), ""), str(period or ""))
    totals: dict = {}
    best: dict = {}
    for (player, market), v in tot.items():
        if v > 0:
            totals.setdefault(market, []).append((v, player))
    for (player, market), (v, opp) in top.items():
        best.setdefault(market, []).append((v, player, opp))
    recent: dict = {}
    if when == "this season" and games >= RECENT:
        ids = set(sorted(last, key=lambda g: (last[g], g), reverse=True)[:RECENT])
        got: dict = {}
        for player, market, value, _opp, gid, _period in rows:
            if player and value is not None and str(gid) in ids:
                got[(str(player), market)] = got.get((str(player), market), 0.0) + float(value)
        for (player, market), v in got.items():
            if v > 0:
                recent.setdefault(market, []).append((v, player))
    for d in (totals, best, recent):
        for rows in d.values():
            rows.sort(key=lambda r: (-r[0], r[1]))
    return {"team": team, "names": names, "season": season, "when": when, "games": games,
            "totals": totals, "best": best, "recent": recent}


def _top(rows: list) -> bool:
    """Four or more to choose from, and no tie at the top."""
    return len(rows) >= OPTIONS and rows[0][0] != rows[1][0]


def _club_questions(league: str, home: str, away: str, c: dict, market: str, words: str) -> list:
    team, when = c["team"], c["when"]
    now_ = when == "this season"
    tag = "This season" if now_ else "Last season"

    def s(*p):
        return _seed(league, home, away, market, team, *p)
    out = []
    rows = c["totals"].get(market) or []
    if _top(rows):
        out.append(_names(f"lead:{market}:{team}", tag, f"Who {'leads' if now_ else 'led'} {team} in {words} {when}?",
                          rows, words, s()))
    if len(rows) >= 2 and rows[1][0] >= HOWMANY_MIN:
        v, player = rows[1]
        opts, k = _near(v, s("howmany"))
        out.append(_ask(f"howmany:{market}:{team}", tag,
                        f"How many {words} {'does' if now_ else 'did'} {team}’s {player} have {when}?", opts, k,
                        f"{player}: {_num(v)} {words} {when}", kind="numbers"))
    best = c["best"].get(market) or []
    if _top(best):
        v, player, opp = best[0]
        out.append(_names(f"best:{market}:{team}", tag, f"Who had the most {words} in one game for {team} {when}?",
                          best, words, s("best"), why=f"{player}: {_num(v)} {words}{f' against {opp}' if opp else ''}"))
    recent = c["recent"].get(market) or []
    if _top(recent):
        v, player = recent[0]
        out.append(_names(f"last5:{market}:{team}", "Last five games",
                          f"Who leads {team} in {words} over its last five games?", recent, words, s("last5"),
                          why=f"{player}: {_num(v)} {words} in {team}’s last five"))
    return out


def _both_questions(league: str, home: str, away: str, clubs: list, market: str, words: str) -> list:
    if len(clubs) != 2 or clubs[0]["when"] != clubs[1]["when"]:
        return []
    when = clubs[0]["when"]
    now_ = when == "this season"
    tag = "This season" if now_ else "Last season"
    out = []
    both = sorted((r for c in clubs for r in (c["totals"].get(market) or [])[:2]), key=lambda r: (-r[0], r[1]))
    if len(both) == OPTIONS and both[0][0] != both[1][0]:
        out.append(_names(f"most4:{market}", tag, f"Who {'has' if now_ else 'had'} the most {words} {when} of these "
                          f"four?", both, words, _seed(league, home, away, market, "both")))
    per = [sum(v for v, _p in c["totals"].get(market) or []) / c["games"] if c["games"] else 0.0 for c in clubs]
    if min(per) > 0 and round(per[0], 1) != round(per[1], 1):
        sides = [c["team"] for c in clubs]
        out.append(_ask(f"side:{market}", tag, f"Which side {'has' if now_ else 'had'} more {words} a game {when}, "
                        f"{sides[0]} or {sides[1]}?", sides, 0 if per[0] > per[1] else 1,
                        f"{sides[0]} {per[0]:,.1f} a game, {sides[1]} {per[1]:,.1f}", kind="sides"))
    return out


def _met_words(season, period) -> str:
    """When the last meeting was, in words: ", Nov 3, 2025" off a date, ", week 12 of 2025" off a week."""
    p = str(period or "")
    m = _DAY.match(p)
    if m:
        return f", {_MONTHS[int(m.group(2)) - 1]} {int(m.group(3))}, {m.group(1)}"
    if p.isdigit():
        return f", week {int(p)} of {season}"
    return f", {season}" if season else ""


def _meeting_questions(hist, league: str, home: str, away: str, stats) -> list:
    """Who had the most in each stat the last time these two played, and who won it."""
    from .divisions import spellings
    an, hn = spellings(league, away) or [away], spellings(league, home) or [home]
    am, hm = ",".join("?" * len(an)), ",".join("?" * len(hn))
    top = hist.execute("SELECT MAX(season) FROM player_game_logs WHERE sport=?", (league,)).fetchone()
    if not top or top[0] is None:
        return []
    # Each side's own rows against the other, the latest taken here: on the team's index (an ORDER BY ... LIMIT 1
    # draws the planner onto the league's seasons, millions of rows).
    found = set()
    for mine, theirs in ((an, hn), (hn, an)):
        found.update((int(se), str(pe)) for se, pe in hist.execute(
            f"SELECT season, period FROM player_game_logs WHERE sport=? AND team IN ({','.join('?' * len(mine))}) "
            f"AND season>=? AND +opponent IN ({','.join('?' * len(theirs))})",
            (league, *mine, top[0] - MEET_SEASONS + 1, *theirs)))
    if not found:
        return []
    season, period = max(found)
    said = _met_words(season, period)
    markets = [m for m, _w in stats]
    mk = ",".join("?" * len(markets))
    by: dict = {}
    for player, team, market, value in hist.execute(
            f"SELECT player, team, market, value FROM player_game_logs WHERE sport=? AND season=? AND period=? "
            f"AND ((team IN ({am}) AND opponent IN ({hm})) OR (team IN ({hm}) AND opponent IN ({am}))) "
            f"AND market IN ({mk})", (league, season, period, *an, *hn, *hn, *an, *markets)):
        if player and value and value > 0:
            by.setdefault(market, []).append((float(value), str(player), away if team in an else home))
    out = []
    tag = "Last time they met"
    for market, words in stats:
        rows = sorted(by.get(market) or [], key=lambda r: (-r[0], r[1]))
        if _top(rows):
            v, player, side = rows[0]
            out.append(_names(f"met:{market}", tag, f"Who had the most {words} the last time {away} and {home} met?",
                              rows, words, _seed(league, home, away, market, "met"),
                              why=f"{player} ({side}): {_num(v)} {words}{said}"))
    try:
        g = hist.execute(f"SELECT home, away, home_score, away_score FROM games WHERE sport=? AND season=? "
                         f"AND period=? AND ((home IN ({am}) AND away IN ({hm})) "
                         f"OR (home IN ({hm}) AND away IN ({am}))) "
                         f"AND home_score IS NOT NULL AND away_score IS NOT NULL LIMIT 1",
                         (league, season, period, *an, *hn, *hn, *an)).fetchone()
    except sqlite3.Error:
        g = None
    if g:
        h_, _a, hs, as_ = g
        ours = {(home if h_ in hn else away): float(hs), (away if h_ in hn else home): float(as_)}
        if ours[away] != ours[home]:
            won = away if ours[away] > ours[home] else home
            lost = home if won == away else away
            out.append(_ask("met:won", tag, f"Who won the last time {away} and {home} met?", [away, home],
                            0 if won == away else 1,
                            f"{won} won {_num(ours[won])}–{_num(ours[lost])}{said}", kind="sides"))
    return out


def _results(hist, league: str, season, names: list) -> list:
    """[(scored, allowed)] for one side's finished games in a season off the games table; [] where it has none."""
    marks = ",".join("?" * len(names))
    try:
        rows = hist.execute(f"SELECT home, home_score, away_score FROM games WHERE sport=? AND season=? "
                            f"AND (home IN ({marks}) OR away IN ({marks})) AND home_score IS NOT NULL "
                            f"AND away_score IS NOT NULL", (league, season, *names, *names)).fetchall()
    except sqlite3.Error:
        return []
    return [(float(hs), float(as_)) if h in names else (float(as_), float(hs)) for h, hs, as_ in rows]


def _record_questions(hist, league: str, home: str, away: str, clubs: list, kind: str) -> list:
    out = []
    word = SCORES.get(kind, "points")
    for c in clubs:
        games = _results(hist, league, c["season"], c["names"])
        if len(games) < MIN_TEAM_GAMES:
            continue
        team, when = c["team"], c["when"]
        now_ = when == "this season"
        tag = "This season" if now_ else "Last season"
        w = sum(1 for us, them in games if us > them)
        lost = sum(1 for us, them in games if us < them)
        rec = _records(w, lost, len(games) - w - lost, _seed(league, home, away, team, "record"))
        if rec:
            opts, k = rec
            out.append(_ask(f"record:{team}", tag, f"{'What’s' if now_ else 'What was'} {team}’s record {when}?",
                            opts, k, f"{team}: {opts[k]} {when}", kind="numbers"))
        avg = sum(us for us, _t in games) / len(games)
        opts, k = _near(avg, _seed(league, home, away, team, "scores"), frac=0.1, places=1)
        out.append(_ask(f"scores:{team}", tag, f"How many {word} a game {'does' if now_ else 'did'} {team} score "
                        f"{when}?", opts, k, f"{team}: {avg:,.1f} {word} a game {when}", kind="numbers"))
    return out


def bank(hist, league: str, home: str, away: str, now: float | None = None) -> list:
    """Every season question this game can ask, about its two teams, in a fixed order for the game: [{qid, tag, text,
    options, answer, why, kind}]. Built once an hour at most."""
    t = time.time() if now is None else now
    key = (league, home, away)
    hit = _bank.get(key)
    if hit and t - hit[0] < BANK_TTL_S:
        return hit[1]
    kind = _kind(league)
    stats = STATS.get(kind, ())
    markets = [m for m, _w in stats]
    clubs = [c for c in (_club(hist, league, tm, markets) for tm in (away, home) if tm) if c] if markets else []
    out = []
    for market, words in stats:
        for c in clubs:
            out.extend(_club_questions(league, home, away, c, market, words))
        out.extend(_both_questions(league, home, away, clubs, market, words))
    if len(clubs) == 2:
        out.extend(_meeting_questions(hist, league, home, away, stats))
    out.extend(_record_questions(hist, league, home, away, clubs, kind))
    out = _shuffled(out, _seed(league, home, away))
    for k in [k for k, (at, _qs) in _bank.items() if t - at >= BANK_TTL_S]:
        del _bank[k]                        # yesterday's games: the cache keeps only the hour's
    _bank[key] = (t, out)
    return out


def with_box(doc: dict, data_dir, now: float | None = None) -> dict:
    """The game's file with its box rows, for this game's own questions: hockey's off the loop's box file (the deep
    file carries none of its skaters' lines), matched by the two teams as engine/yourplayers matches them; any other
    file as it is."""
    if not isinstance(doc, dict) or doc.get("players") or doc.get("league") != "nhl":
        return doc
    path = Path(data_dir) / NHL_BOX_FILE
    try:
        if (time.time() if now is None else now) - path.stat().st_mtime > BOX_FRESH_S:
            return doc
        box = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return doc
    for g in (box.get("games") or []) if isinstance(box, dict) else []:
        if isinstance(g, dict) and (g.get("away"), g.get("home")) == (doc.get("away"), doc.get("home")):
            return dict(doc, players=[r for r in g.get("players") or [] if isinstance(r, dict)])
    return doc


def game_questions(doc: dict, stop: str) -> list:
    """This game's own questions at a break, off its box (the deep file's ``players``): who leads the game in a stat
    so far, for each stat with four men on the board and no tie at the top, at most IN_GAME_MAX; the break is in the
    key, as the numbers move between breaks."""
    stats = STATS.get(_kind(str((doc or {}).get("league") or "")), ())
    rows = [r for r in (doc or {}).get("players") or [] if isinstance(r, dict) and r.get("player")]
    out = []
    for market, words in stats:
        vals = []
        for r in rows:
            try:
                v = float((r.get("stats") or {}).get(market) or 0)
            except (TypeError, ValueError):
                continue
            if v > 0:
                vals.append((v, str(r["player"]), str(r.get("team") or "")))
        vals.sort(key=lambda x: (-x[0], x[1]))
        if _top(vals):
            v, player, team = vals[0]
            out.append(_names(f"now:{stop}:{market}", "This game so far", f"Who leads this game in {words} so far?",
                              vals, words, _seed(room_of(doc), stop, market),
                              why=f"{player}{f' ({team})' if team else ''}: {_num(v)} {words} so far"))
        if len(out) >= IN_GAME_MAX:
            break
    return out


def stream(hist, doc: dict, stop: str, now: float | None = None) -> list:
    """A break's questions in the order they are asked: this game's own first, then the two teams' seasons."""
    return game_questions(doc, stop) + bank(hist, str(doc.get("league") or ""), str(doc.get("home") or ""),
                                            str(doc.get("away") or ""), now)


# ─── asking and answering ────────────────────────────────────────────────────
def _asked(conn, room: str, qkey: str):
    row = conn.execute("SELECT q, at FROM trivia_asked WHERE room=? AND qkey=?", (room, qkey)).fetchone()
    return (json.loads(row[0]), row[1]) if row else (None, None)


def _serve(conn, room: str, q: dict, t: float) -> dict:
    """The question as the room keeps it: kept as it is the first time any reader is asked it."""
    kept, _at = _asked(conn, room, q["qid"])
    if kept is not None:
        return kept
    conn.execute("INSERT OR IGNORE INTO trivia_asked (room, qkey, q, at) VALUES (?, ?, ?, ?)",
                 (room, q["qid"], json.dumps(q), t))
    conn.commit()
    if t - _swept[0] > PRUNE_EVERY_S:
        _swept[0] = t
        prune(conn, t)
    return _asked(conn, room, q["qid"])[0]


def _done(conn, user_id, room: str) -> set:
    if not user_id:
        return set()
    return {r[0] for r in conn.execute("SELECT qkey FROM trivia_answers WHERE user_id=? AND room=?",
                                       (int(user_id), room))}


def _next(conn, hist, user_id, doc: dict, stop: str, t: float):
    """This reader's next question in this break: the first of the break's questions they have not answered, kept as
    the room keeps it; None once they have answered every one. A reader without an account is shown the first."""
    room = room_of(doc)
    done = _done(conn, user_id, room)
    for q in stream(hist, doc, stop, t):
        if q["qid"] not in done:
            return _serve(conn, room, q, t)
    return None


def ask(conn, hist, doc: dict, now: float | None = None, user_id=None) -> tuple:
    """(qkey, question) a reader is asked now, or (None, None) while play is on or once they have answered every
    question the game has."""
    t = time.time() if now is None else now
    stop = stoppage(doc)
    if not stop:
        return None, None
    q = _next(conn, hist, user_id, doc, stop, t)
    return (q["qid"], q) if q else (None, None)


def _split(conn, room: str, qkey: str, n: int = OPTIONS) -> list:
    """How the room answered: a count for each of the question's ``n`` choices."""
    counts = [0] * n
    for pick, k in conn.execute("SELECT pick, COUNT(*) FROM trivia_answers WHERE room=? AND qkey=? GROUP BY pick",
                                (room, qkey)):
        if 0 <= int(pick) < n:
            counts[int(pick)] = int(k)
    return counts


def _mine(conn, user_id, room: str, qkey: str):
    if not user_id:
        return None
    row = conn.execute("SELECT pick FROM trivia_answers WHERE user_id=? AND room=? AND qkey=?",
                       (int(user_id), room, qkey)).fetchone()
    return int(row[0]) if row else None


def _score(conn, user_id, room: str) -> dict:
    """How many of this game's questions this reader has answered, and how many right."""
    right = n = 0
    for pick, q in conn.execute("SELECT a.pick, q.q FROM trivia_answers a JOIN trivia_asked q ON q.room=a.room "
                                "AND q.qkey=a.qkey WHERE a.user_id=? AND a.room=?", (int(user_id), room)):
        n += 1
        try:
            right += int(json.loads(q).get("answer")) == int(pick)
        except (TypeError, ValueError, AttributeError):
            continue
    return {"right": right, "answered": n}


def _view(conn, user_id, room: str, qkey: str, q: dict, open_: bool, at=None) -> dict:
    """A question as the page draws it: the answer and the room's split only once this reader has answered, or once
    its break is over."""
    mine = _mine(conn, user_id, room, qkey)
    out = {"qkey": qkey, "text": q["text"], "options": q["options"], "mine": mine, "open": open_,
           "tag": q.get("tag") or ""}
    if mine is not None or not open_:
        out.update(answer=q["answer"], why=q["why"], split=_split(conn, room, qkey, len(q["options"])))
    if at is not None:
        out["at"] = at
    return out


def state(conn, hist, user_id, doc: dict, now: float | None = None) -> dict:
    """The page's card: in a break, this reader's next question (``done`` once they have answered every one the game
    has); out of one, the last break's question about this game so far, with its answer (only those: they are never
    asked again, where a season question shown answered may yet be asked of a reader); and their score this game."""
    t = time.time() if now is None else now
    room = room_of(doc)
    stop = stoppage(doc)
    out = {"signed_in": bool(user_id), "open": None, "last": None}
    if user_id:
        out["score"] = _score(conn, user_id, room)
    if stop:
        q = _next(conn, hist, user_id, doc, stop, t)
        if q is not None:
            out["open"] = _view(conn, user_id, room, q["qid"], q, True)
        elif user_id and out["score"]["answered"]:
            out["done"] = True
        return out
    row = conn.execute("SELECT qkey, q, at FROM trivia_asked WHERE room=? AND qkey LIKE 'now:%' ORDER BY at DESC "
                       "LIMIT 1", (room,)).fetchone()
    if row:
        out["last"] = _view(conn, user_id, room, row[0], json.loads(row[1]), False, at=row[2])
    return out


def answer(conn, hist, user_id, doc: dict, qkey: str, pick, now: float | None = None) -> tuple:
    """(code, body): one answer per account per question, while a break lasts. The body is the answered question
    with its answer and the room's split, the reader's ``next`` question (None once there is none) and ``score``."""
    t = time.time() if now is None else now
    stop = stoppage(doc)
    if not stop:
        return 409, {"error": "Play’s back on — more questions at the next break."}
    room = room_of(doc)
    q, _at = _asked(conn, room, qkey)
    if q is None or q.get("qid") != qkey or (qkey.startswith("now:") and not qkey.startswith(f"now:{stop}:")):
        return 409, {"error": "That question is over."}
    try:
        pick = int(pick)
    except (TypeError, ValueError):
        return 400, {"error": "Pick one of the answers."}
    if not 0 <= pick < len(q["options"]):
        return 400, {"error": "Pick one of the answers."}
    if _mine(conn, user_id, room, qkey) is not None:
        return 409, {"error": "You already answered this one."}
    conn.execute("INSERT OR IGNORE INTO trivia_answers (user_id, room, qkey, pick, at) VALUES (?, ?, ?, ?, ?)",
                 (int(user_id), room, qkey, pick, t))
    conn.commit()
    out = _view(conn, user_id, room, qkey, q, True)
    nxt = _next(conn, hist, user_id, doc, stop, t)
    out["next"] = _view(conn, user_id, room, nxt["qid"], nxt, True) if nxt else None
    out["score"] = _score(conn, user_id, room)
    return 200, out


# ─── today's question ────────────────────────────────────────────────────────
#: TODAY'S QUESTION (2026-10-28; Wordle's one a day): one question for
#: everybody each day, Eastern, off one of the day's games on the
#: scoreboards, asked the first time anyone reads it and kept for the day.
#: One answer an account; the right name and how everybody answered after.
DAILY_ROOM = "daily"
#: The day's games tried for a question before the day goes without one.
DAILY_TRIES = 12


def _slate(data_dir) -> list:
    """The games on the scoreboards (web/data/live_{league}.json): (league,
    home, away), every league, in a fixed order."""
    out = set()
    for lg in LEAGUES:
        try:
            blob = json.loads((Path(data_dir) / f"live_{lg}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for g in (blob.get("games") or []) if isinstance(blob, dict) else []:
            if isinstance(g, dict) and g.get("home") and g.get("away"):
                out.add((lg, str(g["home"]), str(g["away"])))
    return sorted(out)


def daily(conn, hist, day: str, data_dir, now: float | None = None):
    """Today's question, the same for everybody, or None on a day with no
    game to ask about."""
    q, _at = _asked(conn, DAILY_ROOM, day)
    if q is not None:
        return q
    t = time.time() if now is None else now
    for lg, home, away in _shuffled(_slate(data_dir), _seed("daily", day))[:DAILY_TRIES]:
        # four names to choose from, as the card under it says: not a count, a record or one side of two
        pool = [q for q in bank(hist, lg, home, away, t) if q.get("kind") == "names" and len(q["options"]) == OPTIONS]
        if pool:
            pick = dict(pool[_seed("daily", day, lg, home) % len(pool)], league=lg, game=f"{away} @ {home}")
            conn.execute("INSERT OR IGNORE INTO trivia_asked (room, qkey, q, at) VALUES (?, ?, ?, ?)",
                         (DAILY_ROOM, day, json.dumps(pick), t))
            conn.commit()
            return _asked(conn, DAILY_ROOM, day)[0]
    return None


def _daily_view(conn, user_id, day: str, q: dict) -> dict:
    out = _view(conn, user_id, DAILY_ROOM, day, q, True)
    out.update(day=day, league=q.get("league", ""), game=q.get("game", ""))
    if "split" in out:
        out["n"] = sum(out["split"])
    return out


def daily_state(conn, hist, user_id, day: str, data_dir, now: float | None = None) -> dict:
    """The card: today's question, and once this reader has answered, the
    right name and the split."""
    q = daily(conn, hist, day, data_dir, now)
    return {"signed_in": bool(user_id), "day": day, "q": _daily_view(conn, user_id, day, q) if q else None}


def daily_answer(conn, hist, user_id, day: str, pick, data_dir, now: float | None = None) -> tuple:
    """(code, body): one answer per account per day."""
    t = time.time() if now is None else now
    q = daily(conn, hist, day, data_dir, t)
    if q is None:
        return 404, {"error": "No question today: there is no game on to ask about."}
    try:
        pick = int(pick)
    except (TypeError, ValueError):
        return 400, {"error": "Pick one of the four names."}
    if not 0 <= pick < len(q["options"]):
        return 400, {"error": "Pick one of the four names."}
    if _mine(conn, user_id, DAILY_ROOM, day) is not None:
        return 409, {"error": "You answered today's already. A new one comes at midnight Eastern."}
    conn.execute("INSERT OR IGNORE INTO trivia_answers (user_id, room, qkey, pick, at) VALUES (?, ?, ?, ?, ?)",
                 (int(user_id), DAILY_ROOM, day, pick, t))
    conn.commit()
    return 200, _daily_view(conn, user_id, day, q)


def prune(conn, now: float | None = None) -> None:
    old = (time.time() if now is None else now) - KEEP_S
    conn.execute("DELETE FROM trivia_answers WHERE at<?", (old,))
    conn.execute("DELETE FROM trivia_asked WHERE at<?", (old,))
    conn.commit()
