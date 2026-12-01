"""The Sim Game's inputs, read off the NFL board, the game logs and the injury report.

engine/simgame plays a game from two teams' profiles, the line, and the board's own projections; this
module gathers them for every priced game on the board (simgame_build.py runs it):

  * the line: each game's spread and total (the home line, as the board stores it);
  * each team's profile: engine/playsim's, its last LOOKBACK games of logs, with each player's
    position from the logs, the kicker who has kicked for it lately and his rate;
  * WHO IS NOT PLAYING: a player the injury report lists out, doubtful, on injured reserve or
    suspended is taken off, and so is anyone who has not played in his team's last ABSENT_GAMES games
    unless the board prices him (gone, hurt and unlisted, or cut); the quarterback is the one the board
    prices passing for, else the depth chart's replacement (`qb_changes`), else the profile's;
  * the board's projections for the markets the game plays, and its touchdown chances (`td_field`);
  * each named player's headshot, where the board carries one.

A game's file name and its inputs' key are here too: a game is played again only when its key moves.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

#: The markets the game reads a projection from.
PROJ_MARKETS = ("pass_att", "pass_cmp", "pass_yds", "pass_int", "receptions", "rec_yds", "rush_att", "rush_yds")
#: An injury report status that means he does not play.
OUT_STATUSES = ("out", "doubtful", "injured reserve", "ir", "suspended", "pup", "physically unable to perform",
                "non-football injury", "nfi", "reserve")
#: A profile player missing from this many of his team's newest games is not in the game, unless the
#: board prices him.
ABSENT_GAMES = 3
#: The file a game is kept in, under data/built (members only, served at /api/board/<name>).
PREFIX = "nfl_sim_"


def file_name(game: dict) -> str:
    """``nfl_sim_<date>_<away>_<home>.json``; only letters, digits and dashes, so the name can never
    be anything but a file in the members' folder."""
    date = re.sub(r"[^0-9-]", "", str(game.get("date") or ""))[:10]
    away = re.sub(r"[^A-Za-z0-9]", "", str(game.get("away") or ""))[:6].upper()
    home = re.sub(r"[^A-Za-z0-9]", "", str(game.get("home") or ""))[:6].upper()
    return f"{PREFIX}{date}_{away}_{home}.json"


def inputs_key(inputs: dict, version: int, trials: int) -> str:
    """Everything a game is played from, to the precision that changes what is shown: the line to the
    half point, the profiles and projections to two places."""
    def rnd(x):
        if isinstance(x, float):
            return round(x, 2)
        if isinstance(x, dict):
            return {str(k): rnd(v) for k, v in sorted(x.items(), key=lambda kv: str(kv[0]))}
        if isinstance(x, (list, tuple)):
            return [rnd(v) for v in x]
        return x
    core = dict(inputs)
    core["spread"] = round(float(inputs.get("spread") or 0) * 2) / 2
    core["total"] = round(float(inputs.get("total") or 0) * 2) / 2
    core.pop("faces", None)
    blob = json.dumps([version, trials, rnd(core)], sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()


_SUFFIX = {"jr", "sr", "ii", "iii", "iv", "v"}


def _norm(name) -> str:
    """A name to match on: lower case, letters and digits, a trailing Jr./III dropped (the injury report
    and the logs disagree on those)."""
    words = re.sub(r"[^a-z0-9 ]", "", str(name or "").lower().replace(".", " ")).split()
    while len(words) > 1 and words[-1] in _SUFFIX:
        words.pop()
    return "".join(words)


def out_players(injuries: dict | None) -> set:
    """The NFL players the injury report says will not play, by normalised name."""
    rows = ((injuries or {}).get("sports") or {}).get("nfl") or []
    out = set()
    for r in rows:
        status = str((r or {}).get("status") or "").strip().lower()
        if any(status == s or status.startswith(s + " ") for s in OUT_STATUSES):
            out.add(_norm(r.get("player")))
    return out


def board_games(board: dict) -> list:
    """The priced games: ``[{home, away, spread, total, date, kickoff, state}]``, soonest first."""
    out = []
    for g in (board or {}).get("games") or []:
        if not isinstance(g, dict) or not g.get("home") or not g.get("away"):
            continue
        if g.get("spread") is None or g.get("total") is None:
            continue
        try:
            spread, total = float(g["spread"]), float(g["total"])
        except (TypeError, ValueError):
            continue
        if total <= 0:
            continue
        state = str(((g.get("live") or {}).get("state")) or "pre")
        item = {"home": g["home"], "away": g["away"], "spread": spread, "total": total,
                "date": str(g.get("date") or ""), "kickoff": str(g.get("kickoff") or ""), "state": state}
        rooms = coverage_rooms(g)
        if rooms:
            item["coverage"] = rooms
        out.append(item)
    # the slate's corners together: what a corner allows when he has allowed little yet
    seen, base = set(), [0.0, 0.0, 0.0]
    for g in out:
        for team, cs in (g.get("coverage") or {}).items():
            for c in cs:
                if (team, c[0]) not in seen:
                    seen.add((team, c[0]))
                    base = [base[0] + c[2], base[1] + c[3], base[2] + c[4]]
    for g in out:
        if g.get("coverage"):
            g["cb_base"] = base
    out.sort(key=lambda g: (g["date"], g["kickoff"]))
    return out


#: The corners the game report's "Who's guarding who" lines up (engine/gamescan.coverage_room).
CORNER_SPOTS = ("LCB", "RCB", "NB")


def coverage_rooms(game: dict) -> dict:
    """``{defense: [[name, spot, targets, completions, yards]]}``: each side's corners as the game's scan lines them
    up off the published depth chart, the left and right corners and the nickel, each with what he has allowed this
    season (engine/gamescan.coverage_room). {} for a game the board has not scanned."""
    rooms = ((game.get("scan") or {}).get("coverage") or {}) if isinstance(game, dict) else {}
    out = {}
    for team, room in rooms.items() if isinstance(rooms, dict) else ():
        cs = []
        for c in (room or {}).get("corners") or [] if isinstance(room, dict) else []:
            if not isinstance(c, dict) or not c.get("name") or c.get("spot") not in CORNER_SPOTS:
                continue
            try:
                cs.append([str(c["name"]), c["spot"], int(c.get("targets") or 0), int(c.get("cmp") or 0),
                           int(c.get("yds") or 0)])
            except (TypeError, ValueError):
                continue
        if cs:
            out[team] = cs
    return out


def projections(board: dict) -> dict:
    """``{team: {player: {market: projection}}}`` from the board's prop rows (one number a player and
    market: the rows of one prop at different lines share it)."""
    out: dict = {}
    for r in (board or {}).get("recommendations") or []:
        if not isinstance(r, dict) or r.get("market") not in PROJ_MARKETS:
            continue
        try:
            v = float(r.get("projection"))
        except (TypeError, ValueError):
            continue
        if v <= 0 and r.get("market") != "pass_int":
            continue
        if str(r.get("injury_status") or "").strip().lower() in ("out", "doubtful"):
            continue
        out.setdefault(r.get("team"), {}).setdefault(r.get("player"), {}).setdefault(r["market"], v)
    return out


def td_chances(board: dict) -> dict:
    """``{team: {player: chance}}``: the touchdown model's anytime chance for each quoted scorer."""
    out: dict = {}
    for r in (board or {}).get("td_field") or []:
        if not isinstance(r, dict):
            continue
        try:
            p = float(r.get("model_prob"))
        except (TypeError, ValueError):
            continue
        if 0 < p < 1 and str(r.get("injury_status") or "").strip().lower() not in ("out", "doubtful"):
            out.setdefault(r.get("team"), {}).setdefault(r.get("player"), p)
    return out


def faces(board: dict) -> dict:
    """``{player: headshot url}`` from every row that carries one."""
    out = {}
    for key in ("recommendations", "td_field", "most_likely"):
        for r in (board or {}).get(key) or []:
            if isinstance(r, dict) and r.get("player") and r.get("headshot"):
                out.setdefault(r["player"], r["headshot"])
    return out


#: A defender's lines, as the box stores them (engine/ingest NFL_DEFENSE_MARKETS, and tackles with assists, the
#: market the board prices), and the short name each is read under.
DEF_MARKETS = {"tackles_ast": "tk", "tackles_solo": "solo", "def_sacks": "sk", "def_int": "int", "def_pd": "pd",
               "def_tfl": "tfl", "def_qb_hits": "qbh", "def_ff": "ff"}
#: A defender's rates read over his team's newest games (a game he missed counts as a game with nothing).
DEF_GAMES = 8
#: A receiver's catch rate and yards a catch by position, his own shrunk toward them (the 2025-26 charted
#: targets: wide receivers 0.619 and 12.8, tight ends 0.714 and 10.2, backs 0.779 and 7.4).
POS_RATES = {"WR": (0.619, 12.8), "TE": (0.714, 10.2), "RB": (0.779, 7.4), "FB": (0.779, 7.4)}
#: The most defenders a team takes the field with in the Sim Game's box score.
DEF_MAX = 24


def defenders(conn, teams, seasons) -> dict:
    """``{team: {player: {"tk", "solo", "sk", "int", "pd", "tfl", "qbh", "ff": a game's, "recent": bool}}}``.

    Each team's defenders as its newest DEF_GAMES games had them: the Sim Game credits its tackles, sacks,
    interceptions and passes defended to them in these proportions (engine/simgame.credit_defense).
    ``recent``: he played in one of the team's newest ABSENT_GAMES."""
    teams = sorted(set(teams))
    if not teams:
        return {}
    q = ("SELECT team, player, market, value, season, period FROM player_game_logs WHERE sport='nfl'"
         " AND market IN (%s) AND season IN (%s) AND team IN (%s)" % (
             ",".join("?" * len(DEF_MARKETS)), ",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    rows: dict = {}
    for team, player, market, value, season, period in conn.execute(q, [*DEF_MARKETS, *seasons, *teams]):
        try:
            k = (int(season), int(period))
        except (TypeError, ValueError):
            continue
        rows.setdefault(team, []).append((k, player, DEF_MARKETS[market], float(value or 0.0)))
    out = {}
    for t, rs in rows.items():
        keys = sorted({k for k, *_ in rs})
        window, newest = set(keys[-DEF_GAMES:]), set(keys[-ABSENT_GAMES:])
        n = max(1, len(window))
        per: dict = {}
        for k, player, short, v in rs:
            if k not in window:
                continue
            d = per.setdefault(player, {m: 0.0 for m in DEF_MARKETS.values()} | {"recent": False})
            d[short] += v
            if k in newest:
                d["recent"] = True
        out[t] = {p: {m: (round(v / n, 4) if m != "recent" else v) for m, v in d.items()} for p, d in per.items()}
    return out


def team_logs(conn, teams, seasons) -> dict:
    """``{team: {"games": playsim team games, "positions": {player: pos}, "kicker": name, "kick_rate": p,
    "defenders": defenders()}}``."""
    from . import playsim
    teams = sorted(set(teams))
    rows = playsim.load_rows(conn, "nfl", seasons, teams)
    tg = playsim.team_games(rows)
    q = ("SELECT team, player, position, season, period FROM player_game_logs WHERE sport='nfl' AND season IN (%s)"
         " AND team IN (%s)" % (",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    pos: dict = {}
    for team, player, position, season, period in conn.execute(q, [*seasons, *teams]):
        if position:
            try:
                k = (int(season), int(period))
            except (TypeError, ValueError):
                continue
            cur = pos.setdefault(team, {}).get(player)
            if cur is None or k >= cur[0]:
                pos[team][player] = (k, position)
    q = ("SELECT team, player, market, SUM(value), MAX(season * 100 + CAST(period AS INTEGER)) FROM player_game_logs"
         " WHERE sport='nfl' AND market IN ('fg_att', 'fg_made') AND season IN (%s) AND team IN (%s)"
         " GROUP BY team, player, market" % (",".join("?" * len(seasons)), ",".join("?" * len(teams))))
    kick: dict = {}
    for team, player, market, total, last in conn.execute(q, [*seasons, *teams]):
        k = kick.setdefault(team, {}).setdefault(player, {"fg_att": 0.0, "fg_made": 0.0, "last": 0})
        k[market] = float(total or 0)
        k["last"] = max(k["last"], int(last or 0))
    defs = defenders(conn, teams, seasons)
    out = {}
    for t in teams:
        kk = kick.get(t) or {}
        kicker = max(kk, key=lambda p: (kk[p]["last"], kk[p]["fg_att"])) if kk else None
        rate = None
        if kicker and kk[kicker]["fg_att"]:
            # his rate, shrunk to the league's over twenty kicks
            rate = (kk[kicker]["fg_made"] + 0.845 * 20) / (kk[kicker]["fg_att"] + 20)
        out[t] = {"games": tg.get(t) or [], "positions": {p: v[1] for p, v in (pos.get(t) or {}).items()},
                  "kicker": kicker, "kick_rate": rate, "defenders": defs.get(t) or {}}
    return out


def _recent_players(games: list, n: int) -> set:
    seen = set()
    for _s, _w, g in games[-n:]:
        seen |= set(g)
    return seen


def team_inputs(code: str, logs: dict, proj: dict, out: set, qb_changes: list | None = None) -> dict | None:
    """One team's profile for the game, with the players who are not in it taken off."""
    from . import playsim
    games = logs.get("games") or []
    prof = playsim.profile(games)
    if not prof:
        return None
    priced = set(proj or {})
    recent = _recent_players(games, ABSENT_GAMES)

    def playing(name: str) -> bool:
        if _norm(name) in out:
            return False
        return name in priced or name in recent

    # the quarterback: the one the board prices passing for, else the depth chart's replacement
    qb = prof["qb"]
    passers = sorted(((v.get("pass_att") or v.get("pass_yds") or 0.0, p) for p, v in (proj or {}).items()
                      if v.get("pass_att") or v.get("pass_yds")), reverse=True)
    if passers and _norm(passers[0][1]) not in out:
        qb = passers[0][1]
    else:
        for c in qb_changes or []:
            if isinstance(c, dict) and c.get("team") == code and c.get("replacement") and c.get("starter") == qb:
                qb = c["replacement"]
                break
        if _norm(qb) in out:
            others = [p for p, st in (games[-1][2] if games else {}).items() if st.get("pass_att") and p != qb]
            if others:
                qb = others[0]
    # A RECEIVER'S RATES AGAINST HIS OWN POSITION'S. The profile shrinks every man's catch rate and yards a catch
    # toward one league-wide prior (0.64, 11.0), which lifted a back's (the league's backs: 0.78 and 7.4 a catch)
    # by near two yards a catch: the record's backtest had backs 5.8 receiving yards a game over. Each is shrunk
    # toward his own position's instead (the 2025-26 charted targets), with the profile's weights.
    pos_of = logs.get("positions") or {}
    raw: dict = {}
    for _s, _w, g in games[-playsim.LOOKBACK:]:
        for p, st in g.items():
            if st.get("targets"):
                r = raw.setdefault(p, [0.0, 0.0, 0.0])
                r[0] += st["targets"]
                r[1] += st.get("receptions", 0.0)
                r[2] += st.get("rec_yds", 0.0)
    receivers = {}
    for p, v in prof["receivers"].items():
        if not playing(p):
            continue
        v = dict(v)
        if p in raw:
            t, c, y = raw[p]
            cp, yp = POS_RATES.get(pos_of.get(p) or "WR", POS_RATES["WR"])
            v["catch"] = (c + cp * playsim.CATCH_PRIOR[1]) / (t + playsim.CATCH_PRIOR[1])
            v["ypc"] = (y + yp * playsim.YPC_PRIOR[1]) / (c + playsim.YPC_PRIOR[1])
        receivers[p] = v
    rushers = {p: dict(v) for p, v in prof["rushers"].items() if playing(p) or p == qb}
    if qb not in rushers and qb in prof["rushers"]:
        rushers[qb] = dict(prof["rushers"][qb])
    # THE PASSER'S OWN CARRIES A GAME. The profile's shares are each man's in the games he played, scaled down
    # together when they sum past one (a backfield that changed hands), which took the passer's down with his
    # backs': Mahomes read 1.5 carries a game where he had 2.8, Allen 5.4 where he had 7.3. His share is his
    # carries over his team's in the games he threw in, and the others share what is left.
    mine = [(sum(st.get("rush_att", 0.0) for st in g.values()), g[qb].get("rush_att", 0.0))
            for _s, _w, g in games[-playsim.LOOKBACK:] if g.get(qb, {}).get("pass_att")]
    team_c = sum(t for t, _m in mine)
    if team_c and qb in rushers:
        share = min(0.6, sum(m for _t, m in mine) / team_c)
        rest = sum(v["share"] for p, v in rushers.items() if p != qb)
        if rest > 1.0 - share:
            for p, v in rushers.items():
                if p != qb:
                    v["share"] *= (1.0 - share) / rest
        rushers[qb]["share"] = share
    # the defence: who played lately and is not out, its busiest tacklers first
    dfs = sorted(((p, v) for p, v in (logs.get("defenders") or {}).items() if v.get("recent") and _norm(p) not in out),
                 key=lambda pv: -pv[1].get("tk", 0.0))[:DEF_MAX]
    return {"qb": qb, "pass_att": prof["pass_att"], "rush_att": prof["rush_att"],
            "receivers": receivers, "rushers": rushers, "positions": logs.get("positions") or {},
            "kicker": logs.get("kicker"), "kick_rate": logs.get("kick_rate"),
            "defenders": {p: {m: v[m] for m in DEF_MARKETS.values()} for p, v in dfs}}


def game_inputs(game: dict, logs: dict, proj: dict, tds: dict, out: set, board: dict | None = None,
                routes: dict | None = None) -> dict | None:
    """The inputs engine/simgame.run plays one game from, or None when a team has no profile. ``routes``: the
    slate's route chart data (engine/simroutes.read), the game's part of it kept beside the teams."""
    teams = {}
    for code in (game["home"], game["away"]):
        t = team_inputs(code, logs.get(code) or {}, proj.get(code) or {}, out, (board or {}).get("qb_changes"))
        if t is None:
            return None
        teams[code] = t
    keep_proj = {c: {p: v for p, v in (proj.get(c) or {}).items() if _norm(p) not in out} for c in teams}
    keep_td = {c: {p: v for p, v in (tds.get(c) or {}).items() if _norm(p) not in out} for c in teams}
    doc = {"home": game["home"], "away": game["away"], "spread": game["spread"], "total": game["total"],
           "teams": teams, "proj": keep_proj, "td": keep_td}
    if routes:
        from . import simroutes
        names = {c: set(teams[c].get("receivers") or {}) | set(keep_proj.get(c) or {}) | {teams[c].get("qb")}
                 for c in teams}
        part = simroutes.for_game(routes, game["home"], game["away"], names)
        if part:
            doc["routes"] = part
    # who's guarding who: each defense's corners (the game report's), the slate's corners beside them
    cov = {t: v for t, v in (game.get("coverage") or {}).items() if t in teams and v}
    if cov:
        doc["coverage"] = cov
        doc["cb_base"] = game.get("cb_base")
    return doc


#: The most picks a game's file counts.
MAX_PROPS = 30


def game_props(board: dict, game: dict) -> list:
    """The board's picks on one game, for the simulation to count: every Most Likely row and every
    staked Edge pick whose team plays in it, once each (player, market, side, line)."""
    teams = {game.get("home"), game.get("away")}
    out, seen = [], set()
    for key, kind in (("most_likely", "likely"), ("recommendations", "edge")):
        for r in (board or {}).get(key) or []:
            if not isinstance(r, dict) or r.get("team") not in teams:
                continue
            if kind == "edge" and not r.get("recommended"):
                continue
            k = (r.get("player"), r.get("market"), str(r.get("side") or "").lower(), r.get("line"))
            if k in seen:
                continue
            seen.add(k)
            out.append({"player": r.get("player"), "team": r.get("team"), "market": r.get("market"),
                        "side": r.get("side"), "line": r.get("line"), "hit_prob": r.get("hit_prob"),
                        "odds": r.get("odds"), "kind": kind})
            if len(out) >= MAX_PROPS:
                return out
    return out


#: The build's last pass, counted (no picks, no names): the heartbeat publishes it as "simgame"
#: (launch._simgame_public), so whether the box is playing the week's games reads off the public beat.
STATE = Path(__file__).resolve().parent.parent / "data" / "cache" / "simgame.json"
STATE_KEYS = ("at", "result", "played", "kept", "under_way", "left", "missing", "removed", "seconds", "files",
              "parlays", "graded", "record")


#: A game's posted tickets as the board keeps them (engine/gameparlays LOCK_KINDS): its three-leg and
#: two-leg parlays and its touchdown pairs.
PARLAY_KINDS = ("threes", "twos", "scorers")


def game_parlays(board: dict, game: dict) -> list:
    """The game's posted parlays, for the simulation to count: each ticket the board posts on it
    (engine/gameparlays), its legs as posted and the board's own chance for it. Nothing before they
    post: a game's lists are held off the board until its POST_LEAD (gameparlays.hold_until_post) and
    never change after (the lock, step ABB), so a game is played again once, when they post."""
    gp = (board or {}).get("game_parlays")
    games = gp.get("games") if isinstance(gp, dict) else None
    out = []
    for x in games or []:
        if not isinstance(x, dict) or x.get("home") != game.get("home") or x.get("away") != game.get("away"):
            continue
        if x.get("date") and game.get("date") and str(x["date"])[:10] != str(game["date"])[:10]:
            continue
        for kind in PARLAY_KINDS:
            for i, t in enumerate(x.get(kind) or []):
                legs = [l for l in (t.get("legs") or []) if isinstance(l, dict)] if isinstance(t, dict) else []
                if len(legs) < 2:
                    continue
                out.append({"kind": kind, "n": i + 1, "joint": t.get("joint"),
                            "legs": [{k: l.get(k) for k in ("player", "team", "market", "side", "line", "p")
                                      if l.get(k) is not None} for l in legs]})
        break
    return out


def parlays_key(tickets) -> str:
    """The posted tickets' mark on a game's key: "" with none, so a game whose parlays have not posted
    keeps the key it had."""
    if not tickets:
        return ""
    blob = json.dumps([[t.get("kind"), t.get("n"), [[l.get("player"), l.get("market"), str(l.get("side") or "").lower(),
                                                     l.get("line")] for l in t.get("legs") or []]] for t in tickets],
                      sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:12]


def kept_files(full_dir) -> list:
    return sorted(Path(full_dir).glob(PREFIX + "*.json")) if Path(full_dir).is_dir() else []
