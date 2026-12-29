"""A teammate out at his position: the model moves the number, measured.

Ethan, 2026-09-23: "make sure everything we pull, all the data we use is
actually being projected to the pick ... if we need to say it under the
card ... but we also need our model to adjust accordingly."

Since 2026-09-14 a card said "Pacheco out — Hunt absorbed +11% of the
carries" (engine/redistribute) and the projection did not move, because
engine/ripplefit asked the edge board's question — does it beat the
closing line — and the answer was no. The Most Likely board asks whether
it predicts what the player DOES, and nothing this model reads predicts
more: a back whose starter was just ruled out ran for 65% more than his
own form (engine/matefit.py, `python3 matefit.py`, 2022-2025, every
season).

HOW IT READS A GAME (nfl_build, after the injury report and the reset):
the depth order at each position is the per-game ranking the fitter
measured on — SNAP SHARE over every game he took a snap in when the build
has snap counts (EFFECT_SNAPS), targets over his box-score rows when it
does not (EFFECT); top three, ranked from week 2 on the games so far
(matefit.early_min_games; 2026-09-27, Sadiq behind Mason Taylor), a
teammate is out when the report or the live board rules him out, and the
case is whether he ranks ABOVE or BELOW the player and whether he played
last week ("new" — the player's recent games do not know yet) or was
already out ("cont" — they partly do; and not at all for a player the
reset rule already re-projected from his games since the change).

AND WHEN HE IS BACK (2026-10-12, Ethan's four reports on Bills @ Rams:
Adams had 26 and 32 yards with Nacua, 195 and 137 without him, and the
model projected 90.5 against a 64.5 line). With nobody at his position
out tonight, every game of his this season that a teammate ranked with
him did not play is divided by the lift engine/matefit measured for that
absence, the form is taken again, and the projection moves by the ratio
(`back`); the card says who is back and how many of his games came
without him. No new number: the multipliers are the ones above, and one
measured residual (BACK_RESIDUAL). Held out by season, see matefit.
"""
from __future__ import annotations

from .matefit import (BACK_MIN_GAMES, GROUPS, MIN_GAMES, TOP, absences, back_mates, case_for,
                      deflated, volume)

#: {(market, group, case): multiplier} — engine/matefit.shipped() on
#: 2022-2025, 2026-09-23. Per-season values in docs/NFL_MODEL.md.
#:
#: REFITTED 2026-12-09, both tables (`python3 matefit.py`, `--snaps`), on
#: the 2022-2025 box scores and snap counts as fetched 2026-12-08: a few
#: games joined the four seasons (cells' counts up 1 to 4), fourteen cells
#: moved and none by more than .008 (a back's rushing yards behind a
#: starter just ruled out ahead of him, ranked on snaps, 1.657 to 1.665),
#: each well inside its own standard error. The same cells ship.
EFFECT = {
    ("rush_yds", "RB", "above_new"): 1.645,      # ± .161  n 103
    ("rush_yds", "RB", "above_cont"): 1.336,     # ± .076  n 237
    ("rush_yds", "RB", "below_new"): 1.100,      # ± .039  n 376
    ("receptions", "RB", "above_new"): 1.634,    # ± .140  n 51
    ("receptions", "RB", "below_new"): 1.120,    # ± .047  n 273
    ("receptions", "TE", "above_new"): 1.452,    # ± .151  n 68
    ("receptions", "TE", "above_cont"): 1.201,   # ± .067  n 143
    ("receptions", "WR", "above_new"): 1.180,    # ± .063  n 196
    ("receptions", "WR", "above_cont"): 1.091,   # ± .034  n 428
    ("rec_yds", "WR", "above_cont"): 1.107,      # ± .045  n 432
    # CARRIES (step AHX, 26 November 2026; `python3 matefit.py`, 2022-2025): the market the step never asked of a
    # back, so his rushing yards rose x1.65 behind a starter just ruled out while his carries stayed at his form.
    ("rush_att", "RB", "above_new"): 1.740,      # ± .109  n 108
    ("rush_att", "RB", "above_cont"): 1.322,     # ± .059  n 250
    ("rush_att", "RB", "below_new"): 1.068,      # ± .027  n 378
}
#: THE SAME, WITH THE DEPTH ORDER RANKED ON SNAP SHARE — what the board
#: uses whenever the build has snap counts (engine/matefit.volume). Filled
#: from `python3 matefit.py --snaps`.
#:
#: REFITTED 2026-11-04, on 2022-2025, and the same on every Python 3.9 to
#: 3.13. The 09-27 fit could not be reproduced any more: the snap file's
#: "HB" became a back on 10-12 (Cincinnati's backs joined the depth order),
#: and on Python 3.12+ a form blend landing exactly on a market's floor fell
#: an ulp under it and its game was dropped (engine/statmath: math.fsum;
#: engine/matefit.below_floor). The same thirteen cells ship; none moved
#: more than .006 (rushing behind a back just ruled out ahead of him 1.662
#: to 1.657, the most). EFFECT above was already right on every Python and
#: is unchanged.
EFFECT_SNAPS = {
    ("rec_yds", "TE", "above_new"): 1.749,       # ± .248  n 37
    ("rec_yds", "WR", "above_cont"): 1.108,      # ± .048  n 353
    ("rec_yds", "WR", "above_new"): 1.221,       # ± .087  n 185
    ("receptions", "RB", "above_new"): 1.651,    # ± .163  n 44
    ("receptions", "RB", "below_new"): 1.158,    # ± .050  n 261
    ("receptions", "TE", "above_cont"): 1.232,   # ± .085  n 93
    ("receptions", "TE", "above_new"): 1.569,    # ± .205  n 41
    ("receptions", "WR", "above_cont"): 1.096,   # ± .036  n 343
    ("receptions", "WR", "above_new"): 1.192,    # ± .068  n 178
    ("rush_yds", "RB", "above_cont"): 1.374,     # ± .081  n 221
    ("rush_yds", "RB", "above_new"): 1.665,      # ± .160  n 96
    ("rush_yds", "RB", "below_cont"): 1.093,     # ± .033  n 601
    ("rush_yds", "RB", "below_new"): 1.144,      # ± .046  n 330
    # Carries (step AHX; `python3 matefit.py --snaps`, 2022-2025), every case the rule passes.
    ("rush_att", "RB", "above_new"): 1.724,      # ± .116  n 100
    ("rush_att", "RB", "above_cont"): 1.338,     # ± .062  n 228
    ("rush_att", "RB", "below_cont"): 1.065,     # ± .023  n 614
    ("rush_att", "RB", "below_new"): 1.065,      # ± .028  n 335
}
#: The words for each case, on the card.
CASE_WORDS = {"above_new": "just ruled out ahead of the player", "above_cont": "out ahead of the player",
              "below_new": "just ruled out behind the player", "below_cont": "out behind the player"}
#: A TEAMMATE BACK — engine/matefit.back_check on 2022-2025 snap counts
#: (`python3 matefit.py --back`). The markets and positions whose held-out
#: error the deflation cut (matefit.back_verdicts' bar); a tight end's
#: catches went the wrong way in two seasons and are left alone.
BACK_CELLS = frozenset({
    ("rec_yds", "RB"), ("rec_yds", "TE"), ("rec_yds", "WR"),
    ("receptions", "RB"), ("receptions", "WR"), ("rush_yds", "RB"),
    # A back's carries with the back ahead of him returned (step AHX: `python3 matefit.py --back`, passes).
    ("rush_att", "RB"),
})
#: What is left after the deflation, by matefit's shipping rule on every
#: season: a back's catches with the back behind him returned. Snap-ranked
#: NFL lineups only; college is not measured.
BACK_RESIDUAL = {
    ("receptions", "RB", "below_back"): 0.903,
}


def _norm(name: str) -> str:
    """normalize_name, with a run of initials closed up: the snap file
    writes "D.J. Moore" and "D.K. Metcalf" (normalize_name: "d j moore"),
    the box scores, the injury report and the books "DJ Moore" ("dj
    moore"). Until 2026-10-12 the two never met here, so Moore ruled out
    would have lifted nobody behind him, and his own props never found
    themselves in the order."""
    from .sources.oddsapi import normalize_name
    out: list = []
    run = False                    # the last token is a run of initials
    for tok in normalize_name(str(name or "")).split():
        if len(tok) == 1 and run:
            out[-1] += tok
        else:
            out.append(tok)
            run = len(tok) == 1
    return " ".join(out)


def depth_table(stats: list[dict], teams, upto_week: int, snaps: list[dict] | None = None) -> dict:
    """{"order": {"TEAM|POS": [[name, per-game volume, games, last week]]},
    "last": {team: the team's last week before this one}, "basis": "snaps" |
    "targets"} — matefit.ranked over this season's games, the order the
    multipliers were measured on.

    ``snaps`` (the season's snap-count rows) ranks on snap share and counts
    every game a player took a snap in; without it, on targets over the
    box-score rows, as first measured."""
    from .sources.nflverse import _f, _s, _regular_season
    from .matefit import ranked, early_min_games, games_from_snaps
    games: dict = {}
    last: dict = {}
    basis = "targets"
    if snaps:
        got, tw = games_from_snaps([r for r in (stats or []) if 0 < int(_f(r, "week", default=0)) < upto_week],
                                   [r for r in snaps if 0 < int(_f(r, "week", default=0)) < upto_week])
        for (team, pos, name), g in got.items():
            if not teams or team in teams:
                games[(team, pos, name)] = g
        for team, weeks in tw.items():
            if weeks and (not teams or team in teams):
                last[team] = max(weeks)
        basis = "snaps" if games else "targets"
    if not games:
        for r in _regular_season(stats or []):
            wk = int(_f(r, "week", default=0))
            if wk <= 0 or wk >= upto_week:
                continue
            team = _s(r, "recent_team", "team")
            if teams and team not in teams:
                continue
            last[team] = max(last.get(team, 0), wk)
            pos = _s(r, "position", "position_group").upper()
            if pos in GROUPS:
                games.setdefault((team, pos, _s(r, "player_display_name", "player_name", "full_name")), {})[wk] = r
    order = {}
    seen = {}
    for team in {t for t, _p, _n in games}:
        for pos in GROUPS:
            # From week 2, on the games played so far (early_min_games):
            # until 2026-09-27 the order needed three games, so the step
            # never ran in weeks 1-3 (Sadiq, Mason Taylor out, week 3).
            got = ranked(games, team, pos, upto_week, early_min_games(upto_week))
            if got:
                order[f"{team}|{pos}"] = [[n, round(v, 2), g, lw] for n, v, g, lw in got]
            # Everyone with a game, and which weeks he played — what `back`
            # reads (a starter two games into a return is not in `order`).
            got = ranked(games, team, pos, upto_week, BACK_MIN_GAMES)
            if got:
                seen[f"{team}|{pos}"] = [[n, round(v, 2), g, lw,
                                          sorted(w for w in games[(team, pos, n)] if w < upto_week)]
                                         for n, v, g, lw in got]
    weeks = _team_weeks(stats, snaps, teams, upto_week)
    # THE ROOM (engine/room, step AHW): every receiver's, tight end's and back's share of the targets this season,
    # what the room's lift reads once the injuries are in.
    try:
        from .room import table as _room_table
        room = _room_table(stats, teams, upto_week)
    except Exception:                                        # noqa: BLE001
        room = {}
    return {"order": order, "last": last, "basis": basis, "seen": seen, "weeks": weeks, "room": room}


def _team_weeks(stats, snaps, teams, upto_week: int) -> dict:
    """{team: every week before ``upto_week`` the team played}, off the
    snap counts when there are any, the box scores when not."""
    from .sources.nflverse import _f, _s
    out: dict = {}
    for r in (snaps or []) or (stats or []):
        if str(r.get("game_type") or r.get("season_type") or "REG") not in ("REG", ""):
            continue
        wk = int(_f(r, "week", default=0))
        team = _s(r, "team", "recent_team")
        if 0 < wk < upto_week and team and (not teams or team in teams):
            out.setdefault(team, set()).add(wk)
    return {t: sorted(w) for t, w in out.items()}


def stamp(slate, depth: dict, injuries, reset_players=()) -> dict:
    """Put each game's depth orders and ruled-out names on it, and mark the
    props the reset rule re-projected. Returns {team: [names out]}.

    ``reset_players`` are the reset report's own keys: one of two men with
    one name is filed under his club too (engine/carry.his_key), so his
    prop is asked for both ways. Asked by the bare name alone he was not
    marked, and the rise of a man out was put on a sample that begins at
    his new club and carries it already (29 December 2026)."""
    from .carry import his_key
    from .injuries import RULED_OUT
    out: dict = {}
    maybe: dict = {}
    for i in injuries or []:
        if getattr(i, "status", "") in RULED_OUT:
            out.setdefault(i.team, set()).add(_norm(i.player))
        elif getattr(i, "status", "") in MAYBE:
            maybe.setdefault(i.team, set()).add(_norm(i.player))
    reset = {_norm(p) for p in reset_players or ()}
    for p in slate.props:
        if _norm(p.player) in reset or _norm(his_key(p.player, p.team)) in reset:
            p.reset_applied = True
    order = (depth or {}).get("order") or {}
    last = (depth or {}).get("last") or {}
    basis = (depth or {}).get("basis") or "targets"
    seen = (depth or {}).get("seen") or {}
    weeks = (depth or {}).get("weeks") or {}
    room = (depth or {}).get("room") or {}
    for g in slate.games:
        g.lineup = {t: {"order": {pos: order.get(f"{t}|{pos}") or [] for pos in GROUPS},
                        "out": sorted(out.get(t, ())), "maybe": sorted(maybe.get(t, ())),
                        "last": last.get(t, 0), "basis": basis,
                        "seen": {pos: seen.get(f"{t}|{pos}") or [] for pos in GROUPS},
                        "weeks": weeks.get(t) or [], "room": room.get(t) or {}}
                    for t in (g.home, g.away)}
    return {t: sorted(v) for t, v in out.items()}


#: A teammate who may not play: the multiplier is NOT applied (he may well
#: play), but the card says what it would be if he sits — and the moment
#: the report rules him out, `stamp` moves him to `out` and it applies.
MAYBE = {"QUESTIONABLE", "GTD"}


def table_for(lu: dict) -> dict:
    """The multipliers this lineup's depth order was measured with: college's
    own (engine/cfb/lineup, a catch-ranked order on college games) for a
    college game, snap-ranked or target-ranked for the NFL's."""
    basis = (lu or {}).get("basis")
    if basis == "cfb":
        from .cfb.lineup import mate_table
        return mate_table()
    return EFFECT_SNAPS if basis == "snaps" else EFFECT


def _measured_on(lu: dict) -> str:
    return "on college games" if (lu or {}).get("basis") == "cfb" else "over four seasons"


def if_sits(prop, lu: dict, order: list, me: str, playing: set, mult: float):
    """{"who", "mult", "case"} — what the measured effect would be if every
    questionable teammate at his position sat — or None when none of them
    would change it. Ethan, 2026-09-25: "if a WR2 or WR1 or sum is out, then
    other players will see higher usage"; a game-day question is usually a
    questionable one, and until today nothing was said until he was out.
    ``mult`` is the multiplier applied now; the one returned replaces it."""
    maybe = {n for n in playing if n != me and _norm(n) in set(lu.get("maybe") or [])}
    if not maybe:
        return None
    case = case_for([tuple(o) for o in order], me, playing - maybe, int(lu.get("last") or 0))
    pos = str(getattr(prop, "position", "") or "").upper()
    m = table_for(lu).get((prop.market, pos, case), 1.0) if case else 1.0
    if abs(m - mult) < 1e-9:
        return None
    return {"who": sorted(maybe), "mult": round(m, 3), "case": case}


def effect(prop, game, form_mean=None) -> tuple:
    """(multiplier, reason, card) for one prop from its game's lineup: the teammate step (`_effect`) times the
    room's (engine/room, step AHW), when 20%+ of his team's targets sit tonight and he ranks fourth or lower among
    the receivers left. The room's lift rides the same card (``card["room"]``), so every page that says a teammate
    step says this one, and the journal keeps it (`stepup.mate_mult`)."""
    mult, reason, card = _effect(prop, game, form_mean)
    try:
        from . import room as _room
        lu = ((getattr(game, "lineup", None) or {}).get(getattr(prop, "team", "")) or {})
        rmult, info = _room.lift(lu.get("room"), lu.get("out") or [], getattr(prop, "player", ""),
                                 str(getattr(prop, "market", "") or ""))
    except Exception:                                        # noqa: BLE001
        rmult, info = 1.0, None
    if not info or rmult == 1.0:
        return mult, reason, card
    note = _room.words(info, getattr(prop, "team", ""), str(getattr(prop, "market", "") or ""))
    who = [n for n, _s in info.get("sat") or []]
    if card is None:
        card = {"team": prop.team, "out": who, "case": "room",
                "headline": f"{' and '.join(who)} out: {info['vacated']:.0%} of the targets sit",
                "applied": round(rmult, 3), "note": note}
    else:
        card = dict(card)
        card["out"] = list(dict.fromkeys(list(card.get("out") or []) + who))
        card["applied"] = round(float(card.get("applied") or 1.0) * rmult, 3)
        card["note"] = f"{card.get('note') or ''}. {note}".lstrip(". ")
        card["case"] = card.get("case") or "room"
    card["room"] = info
    why = f"Room: {' and '.join(who)} out, {info['vacated']:.0%} of the targets — measured (×{rmult:.2f})"
    return mult * rmult, f"{reason}; {why}" if reason else why, card


def _effect(prop, game, form_mean=None) -> tuple:
    """(multiplier, reason, card) for one prop from its game's lineup.

    ``form_mean(logs, career_avg)`` is the projection's own form (its
    curve and prior); with it, a teammate BACK tonight is read too
    (`back`). Without it — the touchdown rows — only absences are."""
    pos = str(getattr(prop, "position", "") or "").upper()
    lu = ((getattr(game, "lineup", None) or {}).get(getattr(prop, "team", "")) or {})
    order = (lu.get("order") or {}).get(pos) or []
    if pos not in GROUPS or not order:
        return 1.0, "", None
    out = set(lu.get("out") or [])
    names = [o[0] for o in order]
    if _norm(prop.player) not in {_norm(n) for n in names}:
        return 1.0, "", None
    me = next(n for n in names if _norm(n) == _norm(prop.player))
    playing = {n for n in names if _norm(n) not in out}
    case = case_for([tuple(o) for o in order], me, playing, int(lu.get("last") or 0))
    if not case:
        bmult, bwhy, bcard = back(prop, lu, form_mean) if form_mean else (1.0, "", None)
        maybe = if_sits(prop, lu, order, me, playing, bmult)
        if bcard:
            if maybe:
                bcard["if_sits"] = maybe
                bcard["note"] = f"{bcard['note']}. {_if_sits_note(maybe, bmult, prop.market, lu)}"
            return bmult, bwhy, bcard
        if not maybe:
            return 1.0, "", None
        return 1.0, "", {"team": prop.team, "out": [], "case": None, "applied": 1.0,
                         "headline": f"{' and '.join(maybe['who'])} questionable at {pos}",
                         "note": _if_sits_note(maybe, 1.0, prop.market, lu), "if_sits": maybe}
    who = [n for n in names if n not in playing and n != me]
    mult = table_for(lu).get((prop.market, pos, case), 1.0)
    held = mult != 1.0 and case.endswith("_cont") and getattr(prop, "reset_applied", False)
    if held:
        mult = 1.0
    words = CASE_WORDS[case]
    head = f"{' and '.join(who)} {words} at {pos}"
    if mult != 1.0:
        note = (f"Measured {_measured_on(lu)}: a {pos} in this spot produced "
                f"{abs(_pct(mult))}% {'more' if mult > 1 else 'less'} than the player's own form — applied (×{mult:.2f})")
        reason = f"Teammate out: {head} — measured (×{mult:.2f})"
    elif held:
        note = "The player's games since the change already carry it (the sample was reset to them), so nothing is added"
        reason = ""
    else:
        note = (f"Shown for you. {_measured_on(lu).capitalize()} this did not move this bet enough to price it"
                if lu.get("basis") != "cfb" or _college_measured() else
                "Shown for you. College has not been measured for this yet, so nothing is applied")
        reason = ""
    card = {"team": prop.team, "out": who, "case": case, "headline": head,
            "applied": round(mult, 3), "note": note}
    maybe = if_sits(prop, lu, order, me, playing, mult)
    if maybe:
        card["if_sits"] = maybe
        card["note"] = f"{note}. {_if_sits_note(maybe, mult, prop.market, lu)}"
    return mult, reason, card


def back(prop, lu: dict, form_mean) -> tuple:
    """(multiplier, reason, card) for a teammate BACK tonight: each of his
    games this season that a teammate ranked with him at his position did
    not play is divided by the measured lift of that absence (matefit
    .absences / .deflated, the table his lineup was measured with), the
    form is taken again, and the projection moves by the ratio — times
    BACK_RESIDUAL where it applies. (1.0, "", None) when nobody at his
    position missed one of his games, when somebody there is out tonight
    (the absence step's question, not this one), or on a college lineup
    (not measured)."""
    pos = str(getattr(prop, "position", "") or "").upper()
    if (lu or {}).get("basis") == "cfb" or pos not in GROUPS:
        return 1.0, "", None
    seen = ((lu or {}).get("seen") or {}).get(pos) or []
    out = set(lu.get("out") or [])
    if len(seen) < 2 or any(_norm(s[0]) in out for s in seen):
        return 1.0, "", None
    keys = [_norm(s[0]) for s in seen]
    if _norm(prop.player) not in keys:
        return 1.0, "", None
    i = keys.index(_norm(prop.player))
    logs = list(getattr(prop, "logs", None) or [])
    now = [g for g in logs if not getattr(g, "prior", False)]
    if not now:
        return 1.0, "", None
    mates = back_mates([("above" if j < i else "below", set(s[4] if len(s) > 4 else ()), s[0])
                        for j, s in enumerate(seen) if j != i], lu.get("weeks") or [])
    cases = absences([g.week for g in now], mates, lu.get("weeks") or [])
    if not cases:
        return 1.0, "", None
    market = prop.market
    if (market, pos) not in BACK_CELLS:
        return 1.0, "", None
    table = table_for(lu)
    adj_now = deflated([float(g.value) for g in now], [g.week for g in now], cases, table, market, pos)
    from dataclasses import replace as _replace
    it = iter(adj_now)
    adj_logs = [(_replace(g, value=next(it)) if not getattr(g, "prior", False) else g) for g in logs]
    raw = [float(g.value) for g in logs]
    adj = [float(g.value) for g in adj_logs]
    career = float(getattr(prop, "career_avg", 0.0) or 0.0)
    if sum(raw) > 0:
        career *= sum(adj) / sum(raw)
    base = form_mean(logs, getattr(prop, "career_avg", 0.0))
    if not base or base <= 0:
        return 1.0, "", None
    mult = form_mean(adj_logs, career) / base
    weeks_now = [g.week for g in now]
    above = [n for side, w, n in mates if side == "above" and any(x not in w for x in weeks_now)]
    if lu.get("basis") == "snaps":
        mult *= BACK_RESIDUAL.get((market, pos, "above_back" if above else "below_back"), 1.0)
    if abs(mult - 1.0) < 0.005:
        return 1.0, "", None
    who = [n for side, w, n in mates if any(x not in w for x in weeks_now)]
    missed = sorted({w for w in cases})
    head = (f"{' and '.join(who)} back at {pos} — {len(missed)} of the player's {len(now)} game"
            f"{'' if len(now) == 1 else 's'} this season came without "
            f"{'them' if len(who) > 1 else 'that teammate'}")
    lifts = sorted({table.get((market, pos, c), 1.0) for cs in cases.values() for c in cs} - {1.0})
    how = (" and ".join(f"×{x:.2f}" for x in lifts) if lifts else "")
    note = (f"Measured over four seasons: a {pos}'s games without "
            f"{'a teammate ahead' if above else 'a teammate behind'} run high"
            + (f" ({how})" if how else "")
            + f", so those games are counted at that much less — applied (×{mult:.2f})")
    reason = f"Teammate back: {head} — measured (×{mult:.2f})"
    card = {"team": prop.team, "out": [], "back": who, "case": "back", "headline": head,
            "missed": missed, "applied": round(mult, 3), "note": note}
    return mult, reason, card


#: The measured markets, in words.
_WORDS = {"receptions": "catches", "rec_yds": "receiving yards", "rush_yds": "rushing yards",
          "rush_att": "carries", "anytime_td": "touchdowns"}


def _pct(x: float) -> int:
    """The percent a multiplier moves a number by, read off the ×x.xx printed beside it, so the card's two
    numbers never disagree: ×1.645 prints ×1.65 and is 65%, where its float alone rounds to 64 (9 December 2026,
    when the refit put a cell on that boundary)."""
    return int(round(float(f"{x:.2f}") * 100)) - 100


def _if_sits_note(maybe: dict, mult: float, market: str, lu: dict | None = None) -> str:
    """The card's sentence for a questionable teammate."""
    who, many = " and ".join(maybe["who"]), len(maybe["who"]) > 1
    return (f"{who} {'are' if many else 'is'} questionable. If {'they sit' if many else 'that player sits'}, "
            f"our projection moves {_pct(maybe['mult'] / mult):+d}% on {_WORDS.get(market, market)} (measured "
            f"{_measured_on(lu)}) — not in the number yet; it goes in on its own the moment "
            f"{'they are' if many else 'that player is'} ruled out")


def _college_measured() -> bool:
    from .cfb.lineup import measured
    return measured()
