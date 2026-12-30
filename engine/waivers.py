"""The waiver-wire board — who just gained a role, and why.

The draft kit is a two-week product. This is the one a manager opens
fourteen times a season, and the question is always the same: *whose
job just changed?* Everything else about a waiver claim follows from
that.

WHAT THIS DELIBERATELY DOES NOT CLAIM. It does not say "free agent".
The site cannot see your league — there is no league sync — so any
claim about who is AVAILABLE would be a guess dressed as a fact, and
the one thing this project does not do is print numbers it cannot
stand behind. What it can say precisely is who just gained
opportunity, which is the half a waiver claim is actually buying; you
know better than we do which of them your league left on the wire.

TWO SIGNALS, BOTH MEASURED FROM OUR OWN DATA:

* **Vacancies.** A skill player is Out, Doubtful or on IR, so his
  team's touches at that position have to go somewhere. The
  beneficiaries are named, ranked by the share they ALREADY hold,
  because the back who was second in line is the one who inherits the
  job — not the name a headline picks.
* **Rising roles.** `fantasy.usage_board` already computes the number
  that matters: last week's target or carry share minus the prior four
  weeks' average. A jump there is a coordinator making a decision, and
  volume is far stickier week to week than the yards it produces.

A row earns its place by ONE of those, and carries the sentence that
put it there — never a score with no story behind it.

Standard library only; every input is already on the board.
"""

from __future__ import annotations

#: Statuses that vacate a role. QUESTIONABLE is deliberately absent: it
#: resolves to "played" often enough that treating it as a vacancy would
#: fill the board with jobs nobody actually lost.
VACATING = {"OUT", "DOUBTFUL", "IR", "INJURED RESERVE", "PUP",
            "SUSPENDED", "NFI"}

#: Only the positions a fantasy roster starts. A vacancy at guard moves
#: nothing anyone can claim.
SKILL = {"QB", "RB", "WR", "TE"}

#: How far last week's share must jump over the prior four-week average
#: before it is a role change rather than one loud game. Three points of
#: target share is roughly one extra look a game — small enough to catch
#: a change early, big enough that noise does not fill the board.
RISING_DELTA = 0.03

#: A rising row needs a real denominator behind it — or every week the
#: season has played, when that is fewer (see `week_floor`; the Monday
#: after Week 1 the whole room was empty for want of three weeks).
MIN_WEEKS = 3


def week_floor(usage: list) -> int:
    """MIN_WEEKS, or the most weeks any usage row carries if the season
    is younger than that; never below one."""
    have = max((int(u.get("weeks") or 0) for u in usage or []), default=0)
    return max(1, min(MIN_WEEKS, have))

#: How many rows each section carries. A waiver board longer than this
#: is a list to read rather than a shortlist to act on.
LIMIT = 8


def _norm_status(s: str) -> str:
    return str(s or "").strip().upper()


def _pos(inj: dict) -> str:
    """The position on an injury row. The site's own injury board writes it ``pos`` (sources/espninjuries) and these
    lists asked only for ``position``, so on the live site nobody ever matched: 29 December 2026, with 19 men Out and 72
    on injured reserve, the page said "Nobody at a skill position is ruled out right now." """
    return str((inj or {}).get("position") or (inj or {}).get("pos") or "").upper()


#: A JOB WORTH A CLAIM (30 December 2026; 2018-2025, every club-week a back, receiver or tight end missed): what the
#: man out had of his club's carries or targets over his last four games before the next man in line gains anything.
#: A back's lost job under 25% gave the next back nothing (-0.1 points a game, standard error 0.8, 138 weeks), 25-40%
#: gave him 2.5 (0.7) and 40% or more 4.9 (0.6, 221 weeks). A receiver's under 15% gave nothing; a tight end's 10-15%
#: gave 1.9 (0.5).
JOB = {"RB": 0.25, "WR": 0.15, "TE": 0.10}
#: The club's games already played without him: the gain is there for the first three weeks he misses (a back's: +19%
#: of the carries, +14%, +9%) and from the fourth it is in the next man's own numbers (-1%).
JOB_MISSED = 2
#: How many men a lost job names, and the least of the work one of them had last game: the leading man left takes
#: nearly all of it, and a man with none is not next in line.
JOB_HEIRS = 2
JOB_MIN = 0.05


def _behind(mates: list[dict]) -> list[dict]:
    """The men behind a lost job, the leading man always and the rest only with some of the work (`JOB_MIN`)."""
    line = sorted(mates, key=lambda m: -(_held(m) or 0))
    return line[:1] + [m for m in line[1:] if (_held(m) or 0) >= JOB_MIN]

#: The injury report's words, as a sentence says them.
OUT_SAID = {"OUT": "is out", "DOUBTFUL": "is doubtful", "IR": "is on injured reserve",
            "INJURED RESERVE": "is on injured reserve", "PUP": "is on the PUP list", "NFI": "is on the NFI list",
            "SUSPENDED": "is suspended"}


def _name(n) -> str:
    """One man under the injury feed's spelling and the game logs'."""
    from .backtest import _norm
    return _norm(str(n or ""))


def _listed(injuries: list[dict] | None) -> dict:
    """{(team, name): "Questionable"} for every man listed and not ruled out."""
    return {(team_key(i.get("team")), _name(i.get("player"))): "Questionable"
            for i in injuries or [] if _norm_status(i.get("status")) == "QUESTIONABLE"}


def _whole(share) -> str:
    """A share in whole percent, a half rounded up as the page's own number beside it is: "10% last game" stood next to
    "11%" for the same 0.105 (30 December 2026)."""
    return f"{int(100 * float(share or 0) + 0.5)}%"


def _work(pos: str) -> str:
    return "carries" if pos == "RB" else "targets"


def team_key(name: str) -> str:
    """One team spelling both sides can be compared on.

    The injury feed writes clubs out in full ("Kansas City Chiefs") and
    the usage rows carry abbreviations ("KC"), so the naive comparison
    matches nothing — which is not an empty board, it is a SILENT one,
    and a vacancy section that never fires looks exactly like a quiet
    week. Resolved through the same club map the odds layer already
    keeps, with the input passed through unchanged when it is already an
    abbreviation (or a club nobody has mapped).
    """
    raw = str(name or "").strip()
    if not raw:
        return ""
    try:
        from .sources.oddsapi import TEAM_ABBR
        if raw in TEAM_ABBR:
            return TEAM_ABBR[raw]
        upper = raw.upper()
        for full, abbr in TEAM_ABBR.items():
            if full.upper() == upper or abbr == upper:
                return abbr
    except Exception:                                        # noqa: BLE001
        pass
    return raw.upper()


def _held(m: dict):
    """The share of his position's work a man holds now: his last game's,
    or his season's where the board has no last game for him. One basis
    for the waivers room and the injuries page (2026-12-16)."""
    return m.get("last") if m.get("last") is not None else m.get("season")


def _ruled_out(injuries: list[dict] | None) -> set:
    """(team, player) of every man the injury report has ruled out."""
    return {(team_key(i.get("team")), _name(i.get("player")))
            for i in injuries or [] if _norm_status(i.get("status")) in VACATING}


def vacancies(injuries: list[dict], usage: list[dict],
              limit: int = LIMIT, held: dict | None = None) -> list[dict]:
    """``[{player, team, position, why, ...}]`` — who inherits a job.

    ``held``: {(team, name): {"share", "missed"}} from `fantasy.jobs`, what each man had of his club's work and how
    many of its games he has missed. With it only a real job, lately lost, is listed (`JOB`, `JOB_MISSED`): a third
    back on injured reserve since October left nobody anything.

    ``injuries`` is the injury board's own rows (team, player, position,
    status); ``usage`` is `fantasy.usage_board`. Teams are matched on
    the usage rows' abbreviation where the injury feed carries a full
    club name, so the join is done on whichever field both sides share.
    """
    out: list[dict] = []
    by_team: dict = {}
    for u in usage or []:
        key = (team_key(u.get("team")), str(u.get("position") or "").upper())
        by_team.setdefault(key, []).append(u)
    # AN HEIR WHO IS HIMSELF OUT INHERITS NOTHING (2026-12-15): the fantasy
    # audit found a WAS receiver with no game since Week 6 named heir twice.
    # The usage board now carries only men who played their team's latest
    # game; this drops the ones the injury report has ruled out since.
    out_now = _ruled_out(injuries)
    seen: dict = {}
    for inj in injuries or []:
        status = _norm_status(inj.get("status"))
        pos = _pos(inj)
        if status not in VACATING or pos not in SKILL:
            continue
        hurt = str(inj.get("player") or "")
        # Both sides resolved to the same spelling before comparing —
        # see team_key for why the naive match silently found nothing.
        mates = by_team.get((team_key(inj.get("team")), pos), [])
        his = None
        if held is not None:
            his = held.get((team_key(inj.get("team")), _name(hurt))) or {}
            if (his.get("share") or 0) < JOB.get(pos, 1) or (his.get("missed") or 0) > JOB_MISSED:
                continue
            mates = _behind([m for m in mates if _name(m.get("player")) != _name(hurt)
                             and (team_key(m.get("team")), _name(m.get("player"))) not in out_now])[:JOB_HEIRS]
        for m in mates:
            name = str(m.get("player") or "")
            if _name(name) == _name(hurt) or (team_key(m.get("team")), _name(name)) in out_now:
                continue
            # ONE ROW PER HEIR: a man next in line behind two hurt teammates
            # is one pickup, and the second name joins the first.
            if (team_key(m.get("team")), name) in seen:
                row = seen[(team_key(m.get("team")), name)]
                row.setdefault("hurt_also", []).append(hurt)
                names = [row["hurt"]] + row["hurt_also"]
                sure = row.get("status_out") != "DOUBTFUL" and status != "DOUBTFUL"
                row["why"] = (f"{', '.join(names[:-1])} and {names[-1]} are {'out' if sure else 'out or doubtful'}. "
                              f"This player had "
                              f"{_whole(row.get('share'))} of the {_work(pos)} last game")
                continue
            # HIS SHARE ON ONE BASIS (2026-12-15): the bar draws "before" as
            # share minus delta, and delta is his last game against his four
            # before it. With the SEASON share in `share` the two mixed, and
            # the bar showed a "before" no week ever had (0% for a back who
            # went from 8% to 63%). So `share` is his last game's, and
            # `share_season` keeps the season's.
            now = _held(m)
            row = {
                "player": m.get("player"), "team": m.get("team"),
                "position": pos, "kind": "vacancy",
                # Who vacated it, by name and status, so a page can group
                # the heirs under the man who went down (the injuries
                # page does, since 2026-09-05).
                "hurt": hurt, "hurt_status": status.title(),
                "share": now, "delta": m.get("delta") if m.get("last") is not None else 0.0,
                "share_season": m.get("season"), "last_week": m.get("last_week"),
                "fp_pg": m.get("fp_pg"), "headshot": m.get("headshot", ""),
                "why": (f"{hurt} {OUT_SAID.get(status, 'is out')}"
                        + (f" and had {_whole(his['share'])} of the {_work(pos)}" if his else "")
                        + f". This player had {_whole(now)} last game"
                        + ("" if his else f" of the {_work(pos)}")),
            }
            seen[(team_key(m.get("team")), name)] = row
            out.append(row)
    # The man already second in line inherits the job, so the share he
    # HOLDS ranks this list, not the size of the name that vacated it.
    out.sort(key=lambda r: -(r.get("share") or 0))
    return out[:limit]


def rising(usage: list[dict], limit: int = LIMIT,
           min_delta: float = RISING_DELTA, injuries: list[dict] | None = None) -> list[dict]:
    """The biggest role GAINS — a coordinator's decision, not a box score.

    Volume is stickier week to week than the yards it produces, which is
    why this reads share rather than fantasy points: a 30-point game on
    four touches says nothing about next week, and one extra series a
    game says quite a lot.
    """
    out = []
    floor = week_floor(usage)
    gone = _ruled_out(injuries)
    for u in usage or []:
        delta = u.get("delta")
        if delta is None or delta < min_delta or (team_key(u.get("team")), _name(u.get("player"))) in gone:
            continue
        if int(u.get("weeks") or 0) < floor:
            continue
        if str(u.get("position") or "").upper() not in SKILL:
            continue
        metric = u.get("metric") or "share"
        now, was = u.get("last") or 0, (u.get("last") or 0) - delta
        out.append({
            "player": u.get("player"), "team": u.get("team"),
            "position": str(u.get("position") or "").upper(),
            "kind": "rising", "share": u.get("last"), "delta": delta,
            "fp_pg": u.get("fp_pg"), "headshot": u.get("headshot", ""),
            # "carry share up +55%" read as half as much again; it was 24% to 79% (30 December 2026).
            "why": f"{_whole(now)} of the {'carries' if 'carr' in metric else 'targets' if 'target' in metric else 'work'} "
                   f"last game, up from {_whole(max(0.0, was))} over the four before",
        })
    out.sort(key=lambda r: -(r.get("delta") or 0))
    return out[:limit]


#: How many heirs a vacated job names. The third man in line is already
#: a footnote; a fourth is a roster.
HEIRS = 3


def next_up(injuries: list[dict], usage: list[dict],
            heirs: int = HEIRS, held: dict | None = None) -> list[dict]:
    """``[{hurt, team, position, status, heirs: [{player, share, headshot}]}]``
    — for EVERY skill player whose status vacates his job, who holds
    his work now.

    Ethan, 2026-09-05: "next man up on injurie page". `vacancies` above
    answers the waiver question — the best claims league-wide, capped —
    and cannot serve an injury list, which needs the heirs of one
    particular man, for every man on it. This is the same join turned
    the other way: one row per injured player, his heirs under him,
    ranked by the share each ALREADY holds, the injured man himself
    never among them. A man with nobody measured behind him is left
    out rather than shown with an empty list — the page has nothing to
    say about him and should not pretend otherwise. `team` is the
    injury feed's own spelling, so the injuries page can join on the
    row it is drawing without a second normalisation.
    """
    out: list[dict] = []
    by_team: dict = {}
    for u in usage or []:
        key = (team_key(u.get("team")), str(u.get("position") or "").upper())
        by_team.setdefault(key, []).append(u)
    seen = set()
    out_now = _ruled_out(injuries)
    for inj in injuries or []:
        status = _norm_status(inj.get("status"))
        pos = _pos(inj)
        if status not in VACATING or pos not in SKILL:
            continue
        hurt = str(inj.get("player") or "")
        team = str(inj.get("team") or "")
        if not hurt or (hurt, team) in seen:
            continue
        # A man with no job of his own has no next man up (`JOB`): under a third back out all year stood the star.
        if held is not None and ((held.get((team_key(team), _name(hurt))) or {}).get("share") or 0) < JOB.get(pos, 1):
            continue
        seen.add((hurt, team))
        # THE SAME HEIRS, IN THE SAME ORDER, AS THE WAIVERS ROOM (2026-12-16).
        # `vacancies` moved to each heir's last game's share and left out an
        # heir the report has ruled out himself (2026-12-15); this kept the
        # season's share and every heir, and the two pages named the next man
        # in opposite orders: under Ollie Gordon II, the injuries page read
        # "Jaylen Wright 16% · Kaytron Allen 14%" and the waivers room
        # Kaytron Allen at 50%, then Wright at 30%.
        mates = [m for m in by_team.get((team_key(team), pos), [])
                 if _name(m.get("player")) != _name(hurt)
                 and (team_key(m.get("team")), _name(m.get("player"))) not in out_now]
        mates = sorted(mates, key=lambda m: -(_held(m) or 0)) if held is None else _behind(mates)
        if not mates:
            continue
        out.append({
            "hurt": hurt, "team": team, "position": pos,
            "status": status.title(),
            "heirs": [{"player": m.get("player"),
                       "share": _held(m), "share_season": m.get("season"),
                       "headshot": m.get("headshot", "")}
                      for m in mates[:heirs]],
        })
    return out


def board(usage: list[dict], injuries: list[dict] | None = None,
          limit: int = LIMIT, everyone: list[dict] | None = None, held: dict | None = None) -> dict:
    """Both sections plus the sentence the page leads with.

    A player who appears in BOTH lists is left in both on purpose: "he
    is inheriting a job AND his share was already climbing" is two
    reasons to claim him, and collapsing them would hide the stronger
    one behind the earlier one.

    ``usage`` is the biggest movers (`fantasy.usage_board`); ``everyone`` the same board whole, so a lost job names the
    man behind whether or not his share has moved yet; ``held`` what each man had (`fantasy.jobs`).
    """
    whole = [u for u in (everyone or usage or []) if held is None or str(u.get("position") or "").upper() in JOB]
    vac = vacancies(injuries or [], whole, limit=limit, held=held)
    ris = rising(usage or [], limit=limit, injuries=injuries)
    maybe = _listed(injuries)
    for r in vac + ris:
        if (team_key(r.get("team")), _name(r.get("player"))) in maybe:
            r["status"] = "Questionable"
    return {
        "vacancies": vac,
        "rising": ris,
        # Every injured skill player and his heirs, for the injuries page.
        "next_up": next_up(injuries or [], whole, held=held),
        # The first list's own rule, for the page to say: a file built before it has none, and the page then claims none.
        "missed": JOB_MISSED,
        "note": ("Role changes, not availability — the site cannot see "
                 "your league, so it never guesses who is on your wire. "
                 "Both lists are measured from our own usage data: who "
                 "just lost a job, and whose share just jumped."),
    }


# --- the start/sit half ------------------------------------------------------
# "Who to add" and "who to start" are different questions. The first is
# about a role changing; this one is about the SPOT — the same player is
# a different play against a shootout than against a team that will run
# out the clock on him.
#
# WHAT THIS IS, precisely: opportunity times environment. A player's
# share of his team's work, multiplied by the points his offense is
# expected to score (the market's implied team total), nudged by how much
# that offense throws relative to the situation it is in. It is NOT a
# projection of fantasy points — there is no per-week points model here,
# and dressing this number up as one would be exactly the fake precision
# this project refuses. It answers "whose spot is best", which is the
# question a start/sit call actually turns on.
#
# QUARTERBACKS ARE ABSENT, on purpose. Every usage share here is targets
# or carries; a quarterback has neither, so his row would score ~0 and
# rank last. Streaming a QB is nearly pure team environment, which needs
# a depth chart to say WHO is starting — and guessing that is how a
# board recommends a backup. Named here rather than quietly missing.

#: Positions whose usage share is a real number.
STREAM_POSITIONS = ("RB", "WR", "TE")

#: How hard pass-rate-over-expectation tilts a play. PROE runs roughly
#: ±8 points across a season, so this turns that full span into about
#: ±12% on the score — enough to separate two similar spots, never
#: enough to outrank a genuine difference in role or environment.
PROE_TILT = 1.5

#: Below this the share is a bit part, and a bit part in a great spot is
#: still a bit part.
MIN_STREAM_SHARE = 0.08


def _next_scripts(scripts: list[dict]) -> dict:
    """``{team abbr: script}`` for each team's NEXT unplayed game.

    game_scripts already returns only unplayed games ordered by week, so
    the first row a team appears in is the one being started for.
    """
    out: dict = {}
    for g in scripts or []:
        for side, opp in (("home", "away"), ("away", "home")):
            team = team_key(g.get(side))
            if not team or team in out:
                continue
            out[team] = {
                "implied": g.get(f"{side}_implied"),
                "proe": g.get(f"{side}_proe"),
                "opponent": team_key(g.get(opp)),
                "week": g.get("week"), "archetype": g.get("archetype"),
            }
    return out


#: The men a league of twelve has on somebody's team, by season points a game: left off a list of men to pick up.
TAKEN = {"RB": 36, "WR": 48, "TE": 12}


def taken(usage: list[dict]) -> set:
    """(team, name) of the top scorers at each position, the men no league has free (`TAKEN`)."""
    out = set()
    for pos, n in TAKEN.items():
        rows = sorted((u for u in usage or [] if str(u.get("position") or "").upper() == pos),
                      key=lambda u: -(u.get("fp_pg") or 0))
        out |= {(team_key(u.get("team")), _name(u.get("player"))) for u in rows[:n]}
    return out


def streamers(usage: list[dict], scripts: list[dict],
              per_position: int = 5, injuries: list[dict] | None = None, skip: set | None = None) -> dict:
    """``{position: [rows]}`` — the best spots this week, by position.

    ``skip`` leaves out the men every league has (`taken`): on 29 December 2026 the waivers room's list of men to pick
    up opened with Jahmyr Gibbs, Christian McCaffrey and Jaxon Smith-Njigba. ``injuries`` drops a man ruled out and
    marks one who is questionable.

    Ranked on share x implied team total, tilted by pass-rate over
    expectation: a run-lean offense helps its back and costs its
    receivers, and the reverse. Every row shows the two numbers behind
    it so the ranking can be argued with.
    """
    env = _next_scripts(scripts)
    out: dict = {}
    floor = week_floor(usage)
    leave, maybe = _ruled_out(injuries) | (skip or set()), _listed(injuries)
    for u in usage or []:
        pos = str(u.get("position") or "").upper()
        if pos not in STREAM_POSITIONS or (team_key(u.get("team")), _name(u.get("player"))) in leave:
            continue
        share = u.get("last")
        if share is None:
            share = u.get("season")
        if share is None or share < MIN_STREAM_SHARE:
            continue
        if int(u.get("weeks") or 0) < floor:
            continue
        spot = env.get(team_key(u.get("team")))
        if not spot or spot.get("implied") is None:
            continue
        implied = float(spot["implied"])
        proe = spot.get("proe")
        # A PROE of ±0.05 is a rounding artefact, not a pass lean — it is
        # what the field holds before any play-by-play is ingested. Kept
        # out of both the arithmetic and the sentence, because "-0.0 pass
        # rate over expectation" on every row is noise wearing the shape
        # of a measurement.
        if proe is not None and abs(float(proe)) < 0.1:
            proe = None
        tilt = 1.0
        if proe is not None:
            # A back gains from a run-lean offense; a pass-catcher loses.
            lean = float(proe) / 100.0 * PROE_TILT
            tilt = (1.0 - lean) if pos == "RB" else (1.0 + lean)
        score = share * implied * tilt
        out.setdefault(pos, []).append({
            "player": u.get("player"), "team": u.get("team"),
            "position": pos, "opponent": spot.get("opponent"),
            "share": round(share, 3), "implied": round(implied, 1),
            "proe": proe, "score": round(score, 2),
            "fp_pg": u.get("fp_pg"), "headshot": u.get("headshot", ""),
            "why": f"{_whole(share)} of the {_work(pos)} last game, on a team expected to score {implied:.1f} points"
                   + ("" if proe is None else ", one that throws more than most" if proe > 0
                      else ", one that runs more than most"),
        })
        if (team_key(u.get("team")), _name(u.get("player"))) in maybe:
            out[pos][-1]["status"] = "Questionable"
    for pos in out:
        out[pos].sort(key=lambda r: -(r.get("score") or 0))
        out[pos] = out[pos][:per_position]
    return out
