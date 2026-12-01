"""Defense versus position: what each defense gives up, per game, to each position.

Ethan, 2026-09-23: "I was looking up top offenses and top defenses and
worst offenses and worst defenses and looking up what the exact player
matchups would be … where a really good offense and tight end might be
playing a really bad corner … the Lions corners were giving up a lot of
yards to Chris Olave during the Saints game. So then I went and took a
bunch of Bills wide receivers for touchdowns and that was all winning."

What the model had before this: one yards-allowed number per position,
averaged over every player who appeared (a defence that faced five
receivers looked stingier than one that faced three), WR1, WR2 and slot
all the same number, NOTHING for touchdowns allowed (the anytime-TD model
borrowed the yards number, at full strength), and no allowance for how
few games a September rating rests on.

What this is: for every defence, per GAME, the totals it conceded to each
position group — receiving yards, catches and touchdowns to wide
receivers, tight ends and backs, rushing yards and touchdowns to backs,
passing yards and touchdowns to quarterbacks — against the league's
average, walk-forward (only games before the week being priced), and
shrunk toward average by how many games it rests on:

    factor = 1 + (raw - 1) * games / (games + SHRINK_GAMES)

Two weeks of a secondary being torched is a signal and also mostly noise;
the shrink is how much of each. How much of a defence's factor actually
reaches ONE player is a separate, measured number per market and
position — TRANSFER below, from `python3 defensefit.py`
(engine/defensefit.py) — and which rating the model reads for it is
MODEL_STAT, also measured: for receivers that is the defence's overall
pass defence, and for touchdowns to receivers nothing, because nothing
predicted them.

What box scores cannot say: which corner covered which receiver. nflverse
has no coverage assignments; those come from paid charting (PFF, FTN's
full product). So "a bad corner" is measured here as what the defence
gives up to the position — which is what Olave's day against Detroit
shows up as.

A DEFENCE MISSING ITS STARTERS, measured 2026-10-12 and NOT applied
(`python3 defoutfit.py`; Ethan's Bills @ Rams reports leaned on Ed Oliver,
Dee Alford and Quentin Lake being out). Starters are defenders at 60%+ of
the snaps over three or more earlier games (nflverse snap counts); out is
Out or Doubtful on that week's injury report, which is what the board can
know before kickoff. On the board's base (form, last season from week 4,
this step): pass-catchers' catches and yards and the quarterback's yards ×
(1 + a × defensive backs out), rushing yards × (1 + b × front seven out),
a and b fitted on three seasons and scored on the fourth. Every market
got worse in at least one held-out season (catches 2024 −0.75%, receiving
yards 2024 −0.48%, passing yards 2024 −1.82%, rushing 2023 and 2024), so
the rating stands as it is and the injury board shows who is out.
Catches did drift up with each defensive back out (actual against base
0.968, 0.981, 0.995, 1.007 for none to three), yards did not; injury
data starts in 2022, so a re-cut of that idea has no unseen season to be
scored on until 2026 is complete — re-run then.
"""
from __future__ import annotations

#: Position groups, from nflverse's `position` column.
GROUP_OF = {"QB": "QB", "WR": "WR", "TE": "TE", "RB": "RB", "FB": "RB", "HB": "RB"}

#: stat -> (group, the columns summed, words). A column written "a|b"
#: is read from the first spelling the row carries (nflverse renamed
#: `interceptions` to `passing_interceptions`; the box's cache has either).
STATS = {
    "qb_pass_yds": ("QB", ("passing_yards",), "passing yards"),
    "qb_pass_td": ("QB", ("passing_tds",), "passing TDs"),
    # THE VOLUME MARKETS AND INTERCEPTIONS (2026-10-05, Ethan: "make sure
    # it's using all the … data and stats we added before like defense").
    # Rated and SHOWN for every one; in the number only where measured
    # (TRANSFER / TRANSFER_CFB) — see the notes on those tables.
    "qb_pass_att": ("QB", ("attempts|passing_attempts",), "pass attempts"),
    "qb_pass_cmp": ("QB", ("completions|passing_completions",), "completions"),
    "qb_pass_int": ("QB", ("passing_interceptions|interceptions",), "interceptions thrown"),
    "rb_rush_att": ("RB", ("carries|rushing_attempts",), "carries by RBs"),
    "wr_rec_yds": ("WR", ("receiving_yards",), "receiving yards to WRs"),
    "wr_rec": ("WR", ("receptions",), "catches by WRs"),
    "wr_td": ("WR", ("receiving_tds", "rushing_tds"), "TDs to WRs"),
    "te_rec_yds": ("TE", ("receiving_yards",), "receiving yards to TEs"),
    "te_rec": ("TE", ("receptions",), "catches by TEs"),
    "te_td": ("TE", ("receiving_tds", "rushing_tds"), "TDs to TEs"),
    "rb_rush_yds": ("RB", ("rushing_yards",), "rushing yards to RBs"),
    # A QUARTERBACK'S LEGS (2026-10-08). Four Bucs-Cowboys write-ups led
    # with "Dallas has allowed a league-high 188 rushing yards to
    # quarterbacks — Dart 54, Jayden Daniels 69, Lamar 50", and the site had
    # no such number: a QB rushing prop read NO defence at all (stat_for
    # returned None). Rated and shown here; in the number only once
    # `python3 defensefit.py` on the box measures it (MODEL_STAT below).
    "qb_rush_yds": ("QB", ("rushing_yards",), "rushing yards to QBs"),
    "rb_rec_yds": ("RB", ("receiving_yards",), "receiving yards to RBs"),
    "rb_rec": ("RB", ("receptions",), "catches by RBs"),
    "rb_td": ("RB", ("rushing_tds", "receiving_tds"), "TDs to RBs"),
}

#: Games of evidence that count as much as the league average does. Fitted
#: by engine/defensefit.py (the value that best predicts the next game).
SHRINK_GAMES = 12.0


def _f(row: dict, key: str) -> float:
    """One column, or the first present of several written "a|b"."""
    for k in (key.split("|") if "|" in key else (key,)):
        if k in row:
            try:
                v = row.get(k)
                return float(v) if v not in (None, "") else 0.0
            except (TypeError, ValueError):
                return 0.0
    return 0.0


def _week(row: dict) -> int:
    try:
        return int(float(row.get("week") or 0))
    except (TypeError, ValueError):
        return 0


def _regular(row: dict) -> bool:
    return str(row.get("season_type") or row.get("game_type") or "REG") in ("REG", "")


def allowed_by_game(rows: list[dict], upto_week: int) -> dict:
    """{defence: {week: {stat: total conceded}}} for regular-season weeks before ``upto_week``."""
    out: dict = {}
    for r in rows:
        wk = _week(r)
        if not (0 < wk < upto_week) or not _regular(r):
            continue
        team = str(r.get("opponent_team") or r.get("opponent") or "").strip()
        group = GROUP_OF.get(str(r.get("position") or r.get("position_group") or "").upper())
        if not team or not group:
            continue
        game = out.setdefault(team, {}).setdefault(wk, {s: 0.0 for s in STATS})
        for stat, (g, cols, _w) in STATS.items():
            if g == group:
                game[stat] += sum(_f(r, c) for c in cols)
    return out


def ratings(rows: list[dict], upto_week: int, shrink: float = SHRINK_GAMES,
            prior: dict | None = None, week_one_prior: bool = False) -> dict:
    """{defence: {stat: {"pg", "league", "raw", "factor", "rank", "of", "games"}}}.

    ``rank`` is 1 for the defence that gives up the MOST of that stat per
    game (the softest), so "ranked 1st" always reads as the best matchup.
    ``prior`` (last season's ratings) is where a defence starts from
    instead of the league average, when it is given.

    ``week_one_prior``: with no game played yet, the rating IS the prior
    (the shrink below at n = 0), marked ``games`` 0 and ``last_season``.
    This returned {} — no matchup at all in week 1 — while weeks 2 and 3
    ran about 90% on the same prior. Found on Ethan's Saints @ Lions,
    2026 week 1 (2026-09-24): Detroit had given up the 8th-most receiving
    yards to receivers and the model applied nothing. MEASURED before it
    was turned on: last season's rating alone, on weeks 1-3 of 2022-2025,
    held out a season at a time — QB passing yards b 0.89 ± 0.33, WR
    yards 1.05 ± 0.35, WR catches 1.06 ± 0.30, RB catches 0.60 ± 0.28,
    each positive in three of four held-out seasons (TE and RB rushing
    were flat, and keep the transfer the full season measured). NFL
    only: college's week one, after a portal winter, is unmeasured."""
    games = allowed_by_game(rows, upto_week)
    per_game = {t: {s: sum(g[s] for g in wk.values()) / len(wk) for s in STATS}
                for t, wk in games.items() if wk}
    if not per_game:
        if week_one_prior and prior:
            return {t: {s: dict(v, games=0, last_season=True) for s, v in r.items()}
                    for t, r in prior.items()}
        return {}
    league = {s: sum(p[s] for p in per_game.values()) / len(per_game) for s in STATS}
    out: dict = {}
    for team, p in per_game.items():
        n = len(games[team])
        row = {}
        for s in STATS:
            raw = p[s] / league[s] if league[s] > 0 else 1.0
            centre = 1.0
            if prior and team in prior and s in prior[team]:
                centre = float(prior[team][s].get("factor", 1.0))
            w = n / (n + shrink) if (n + shrink) > 0 else 1.0
            row[s] = {"pg": round(p[s], 2), "league": round(league[s], 2), "raw": round(raw, 4),
                      "factor": round(centre + (raw - centre) * w, 4), "games": n}
        out[team] = row
    teams = sorted(out)
    for s in STATS:
        order = sorted(teams, key=lambda t: (-out[t][s]["pg"], t))
        for i, t in enumerate(order):
            out[t][s]["rank"] = i + 1
            out[t][s]["of"] = len(order)
    return out


def stat_for(position: str, market: str) -> str | None:
    """Which defensive stat a prop on this position and market reads."""
    g = GROUP_OF.get(str(position or "").upper())
    if not g:
        return None
    if market in ("anytime_td", "td", "tds"):
        return {"QB": None, "WR": "wr_td", "TE": "te_td", "RB": "rb_td"}[g]
    if market == "pass_yds":
        return "qb_pass_yds" if g == "QB" else None
    if market == "pass_td":
        return "qb_pass_td" if g == "QB" else None
    if market == "pass_att":
        return "qb_pass_att" if g == "QB" else None
    if market == "pass_cmp":
        return "qb_pass_cmp" if g == "QB" else None
    if market == "pass_int":
        return "qb_pass_int" if g == "QB" else None
    if market == "rush_att":
        return "rb_rush_att" if g == "RB" else None
    if market == "rush_yds":
        return {"RB": "rb_rush_yds", "QB": "qb_rush_yds"}.get(g)
    if market == "rec_yds":
        return {"WR": "wr_rec_yds", "TE": "te_rec_yds", "RB": "rb_rec_yds"}.get(g)
    if market == "receptions":
        return {"WR": "wr_rec", "TE": "te_rec", "RB": "rb_rec"}.get(g)
    return None


#: WHICH RATING THE MODEL USES, per (market, position), where it differs
#: from the one shown. Measured four ways over 2022-2025 with each season
#: held out in turn (`python3 defensefit.py`):
#:
#:   * receivers and tight ends: what a defence gives up to THEIR position
#:     did not predict their next game beyond their own form (held-out
#:     gain −0.06% WR yards, −0.12% TE yards). The defence's overall pass
#:     defence did (+0.14%, +0.15%; catches +0.14%, +0.40%), so that is
#:     what prices them;
#:   * touchdowns to receivers and tight ends: nothing tried predicted them
#:     (−0.39% and −0.12% by position, −0.42% and −0.11% by pass defence),
#:     so the model leaves them alone. The matchup is still SHOWN;
#:   * passing touchdowns (measured 2026-09-23, when the scan found the
#:     market had no matchup at all): neither the defence's passing
#:     touchdowns allowed (b 0.16 ± 0.16; held out +0.17%, +0.16%, −2.10%,
#:     −0.02% for 2022-2025) nor its passing yards allowed (b 0.23 ± 0.33;
#:     +0.07%, +0.04%, −1.33%, −0.19%) predicted a quarterback's
#:     touchdowns beyond the board's own projection (engine/passtd). No
#:     TRANSFER, so the model leaves it alone; the card still shows it;
#:   * everything else uses its own position's rating.
MODEL_STAT = {
    ("rec_yds", "WR"): "qb_pass_yds", ("receptions", "WR"): "qb_pass_yds",
    ("rec_yds", "TE"): "qb_pass_yds", ("receptions", "TE"): "qb_pass_yds",
    ("anytime_td", "WR"): None, ("anytime_td", "TE"): None, ("anytime_td", "QB"): None,
    # A quarterback's rushing: SHOWN against what the defence gives up to
    # quarterbacks (qb_rush_yds, 2026-10-08). MEASURED 2026-10-09 on the
    # box (`python3 defensefit.py`, the candidates section, 2021-2025
    # each held out, shrink 12 games): b = +0.30 ± 0.12 (n 955), held
    # out 2021 −0.10%  2022 +1.26%  2023 +0.12%  2024 +0.09%  2025 −1.92%,
    # mean −0.11%. The rule (positive on average and in all but one
    # season) is not met — two seasons negative, the mean negative — so
    # the card shows it and the number leaves it out. Re-measure after
    # a season of the running quarterbacks the research named.
    ("rush_yds", "QB"): None,
}


#: COLLEGE, measured 2026-09-23 (`python3 cfbdefensefit.py`,
#: engine/cfb/defensefit.py): 2022-2025 FBS-against-FBS games from our own
#: logs, each season held out in turn, the same fit as the NFL's. THE RULE
#: that chose each entry: a rating is used where its held-out gain is
#: positive on average AND in at least three of the four seasons, and
#: where two ratings qualify, the larger average wins. College differs
#: from the NFL in the way that matters most: what a defence gives up to
#: the receiver's OWN position predicts him in college (WR catches positive
#: in all four seasons), where in the NFL only overall pass defence did.
#: A college quarterback's rushing reads the run defence.
MODEL_STAT_CFB = {
    ("rush_yds", "QB"): "rb_rush_yds",
}

#: INTERCEPTIONS THROWN, measured 2026-10-05 (`python3 cfbmarketfit.py
#: --opp`, the cached 2022-2025 play files, held out 2023, 2024 and 2025
#: in turn — the AUC of the Poisson arm's P(1+) at each strength, rated
#: exactly as `ratings` rates a defence: this season's games before the
#: date, shrunk n/(n+12) toward last season's factor):
#:
#:     no opponent      0.529   (0.556 / 0.538 / 0.493)
#:     ×0.5             0.590
#:     ×0.75            0.608
#:     ×1.0             0.622
#:     ×1.25            0.631
#:     ×1.5             0.638   (0.659 / 0.645 / 0.611)   ← adopted
#:
#: The rule, written before the run (cfbmarketfit.ADOPT_MIN): adopt the
#: best strength only where it beats no-opponent by 0.01 and in every
#: season; it beat it by 0.109. The curve is still rising at the top of
#: the grid, and the first harness's unshrunk cross-season rate scored
#: 0.642: the twelve-game shrink is heavy for a stat this rare. That is
#: a re-measure with a lighter shrink, written down here rather than
#: tuned after the fact.
#:
#: THE SAME RUN LEFT THE VOLUME MARKETS OUT OF THE NUMBER. What a
#: defence allows in attempts, completions and carries is shown on the
#: card and moves nothing: +0.005, +0.002 and +0.008 at best, none in
#: every season. A back's rushing yards read +0.020 at ×1.0 against the
#: squared-error fit's 0.87 below; the fitted number stays, the
#: harness's reading is noted.
#:
#: THE NFL IS NOT HERE. The same arms run on the box's nflverse cache
#: (`python3 marketfit.py --opp`); an NFL strength is written from that
#: paste, never borrowed from college.


def model_stat(position: str, market: str, sport: str = "nfl") -> str | None:
    """The rating the projection multiplies by for this position and market, or None."""
    g = GROUP_OF.get(str(position or "").upper())
    table = MODEL_STAT_CFB if sport == "cfb" else MODEL_STAT
    if (market, g) in table:
        return table[(market, g)]
    return stat_for(position, market)


#: How much of a defence's factor reaches one player: ``1 + TRANSFER·(factor − 1)``.
#: Fitted on 2022-2025 with the ratings above (shrunk 12 games toward last
#: season's). Re-measure with `python3 defensefit.py`.
#: ±SE from the fit; the held-out gains are in the MODEL_STAT note above.
TRANSFER = {
    ("pass_yds", "QB"): 0.73,       # ±0.15   n 1,523   held-out +1.52%, every season positive
    ("rush_yds", "RB"): 0.72,       # ±0.11   n 3,027   held-out +1.46%, every season positive
    ("rec_yds", "RB"): 0.39,        # ±0.15   n 1,489   held-out +0.36%
    ("receptions", "RB"): 0.47,     # ±0.12   n 2,161   held-out +0.23%
    ("anytime_td", "RB"): 0.45,     # ±0.12   n 3,887   held-out +0.32%
    ("rec_yds", "WR"): 0.57,        # ±0.15   n 5,214   (pass defence) held-out +0.14%
    ("receptions", "WR"): 0.45,     # ±0.13   n 4,908   (pass defence) held-out +0.14%
    ("rec_yds", "TE"): 0.79,        # ±0.26   n 2,107   (pass defence) held-out +0.15%
    ("receptions", "TE"): 0.86,     # ±0.22   n 2,167   (pass defence) held-out +0.40%
    # THE BOX'S OWN RUN, 2026-10-06 (`marketfit.py --opp`, runbook step 7),
    # adopted by Ethan the same night ("yes 1"): the rating exactly as
    # production applies it, held out 2023 / 2024 / 2025 in turn, ranking
    # AUC per season. The rule, written before the run (marketfit.ADOPT_MIN):
    # the best strength, only where it beats no opponent by 0.01 on average
    # AND in every season. These three passed; receiving yards, catches,
    # carries and QB rushing did not and stay out.
    ("pass_att", "QB"): 0.75,       # 0.616 0.642 0.707 -> 0.623 0.655 0.724   mean +0.012
    ("pass_cmp", "QB"): 0.5,        # 0.621 0.632 0.696 -> 0.629 0.643 0.708   mean +0.010
    ("pass_int", "QB"): 1.5,        # 0.510 0.496 0.544 -> 0.525 0.525 0.587   mean +0.029
}


#: College transfers (see MODEL_STAT_CFB). Held-out gain = share of squared
#: error removed against the player's own form, per held-out season
#: 2022 / 2023 / 2024 / 2025. The touchdown rows are what the rating adds
#: ON TOP of the book's implied team total, because the college touchdown
#: board is built from that total (engine/cfb/tds) — and the defence's
#: overall scoring record measured nothing beyond it (tds.defense_multiplier);
#: what a defence gives up to one POSITION does.
TRANSFER_CFB = {
    ("pass_yds", "QB"): 0.82,     # n 2,974   +1.87 +1.37 +5.02 +7.28   mean +3.89%
    ("rush_yds", "RB"): 0.87,     # n 8,084   +2.51 +3.37 +2.27 +0.11   mean +2.07%
    ("rush_yds", "QB"): 0.16,     # n 2,864   +0.15 −0.08 +0.03 +0.17   mean +0.07%  (run defence)
    ("rec_yds", "WR"): 0.35,      # n 11,790  −0.11 +0.35 +0.36 +0.27   mean +0.22%  (pass defence +0.21%)
    ("rec_yds", "TE"): 0.29,      # n 2,967   −0.15 +0.69 +0.39 +0.42   mean +0.34%
    ("rec_yds", "RB"): 0.35,      # n 1,950   +0.01 −0.68 +0.50 +1.85   mean +0.42%
    ("receptions", "WR"): 0.28,   # n 11,557  +0.15 +0.33 +0.08 +0.12   mean +0.17%
    ("receptions", "TE"): 0.18,   # n 3,057   −0.09 +0.39 +0.07 +0.19   mean +0.14%
    ("receptions", "RB"): 0.22,   # n 2,717   +0.19 −0.35 +0.20 +0.42   mean +0.12%
    ("anytime_td", "RB"): 0.44,   # n 9,233   beyond the total +0.37 +0.25 +0.18 +0.81
    ("anytime_td", "WR"): 0.48,   # n 10,782  beyond the total +0.08 +0.24 +0.36 +0.28
    ("anytime_td", "TE"): 0.21,   # n 2,475   beyond the total −0.08 +0.16 +0.09 +0.30
    ("pass_int", "QB"): 1.5,      # ranking AUC 0.529 → 0.638 held out 2023-25 (the note above)
}


def transfer(position: str, market: str, sport: str = "nfl") -> float:
    table = TRANSFER_CFB if sport == "cfb" else TRANSFER
    return table.get((market, GROUP_OF.get(str(position or "").upper())), 0.0)


def _ord(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def num(x) -> str:
    """155.53 → "155.5", 1.0 → "1": a per-game figure as a person reads it."""
    return f"{float(x):.1f}".rstrip("0").rstrip(".")


def rank_words(rank: int, of: int) -> str:
    """Where a defence ranks, said from its own end of the table: "3rd-most"
    in the top half, "3rd-fewest" in the bottom (rank 1 gives up the most).

    Ethan's free fantasy page, 12 November 2026, the Giants before the
    Commanders: "NYG allow 189.2 passing yards a game, the 30th-most" —
    true, and backwards to read. Third-fewest is what it means, and the
    tough-matchup line under a prop already said it that way."""
    rank, of = int(rank), int(of or 0)
    if of and rank > (of + 1) // 2:
        return f"{_ord(of - rank + 1)}-fewest"
    return f"{_ord(rank)}-most"


def matchup_card(team: str, rating: dict, stat: str, also: str | None = None) -> dict | None:
    """What goes under a pick: the defence, what it gives up to this position, where that ranks."""
    r = (rating or {}).get(stat)
    if not r:
        return None
    _g, _c, words = STATS[stat]
    games = r["games"]
    card = {"opponent": team, "stat": words, "per_game": round(float(r["pg"]), 1),
            "league": round(float(r["league"]), 1), "rank": r["rank"], "of": r["of"], "games": games,
            "text": (f"{team} allowed {num(r['pg'])} {words} a game last season, the "
                     f"{rank_words(r['rank'], r['of'])} (league {num(r['league'])}); no game yet this season"
                     if r.get("last_season") else
                     f"{team} allow {num(r['pg'])} {words} a game, the {rank_words(r['rank'], r['of'])} "
                     f"(league {num(r['league'])}), over {games} game{'s' if games != 1 else ''}")}
    if r.get("last_season"):
        card["last_season"] = True
    t = (rating or {}).get(also) if also and also != stat else None
    if t:
        card["also"] = {"stat": STATS[also][2], "per_game": round(float(t["pg"]), 2), "rank": t["rank"],
                        "of": t["of"]}
        per = f"{float(t['pg']):.1f}" if also.endswith("_td") else num(t["pg"])
        card["text"] += f"; {per} {STATS[also][2]} a game ({rank_words(t['rank'], t['of'])})"
    return card


#: THE DEFENCES BEHIND HIS NUMBERS (step ALC, 1 December 2026). The matchup reads tonight's defence against the
#: league's average, but a passer's form is his own games this season, and they faced their own defences: one who met
#: three stingy pass defences reads low against an average one. College basketball's matchup divides that out (step
#: AKF). On the NFL board's own walk (2022-2026, each season held out, the live matchup and home step on both sides),
#: dividing a quarterback's passing-yards matchup by 1 + w x b x (the mean rating, on tonight's table, of the pass
#: defences his games this season faced - 1) read closer in every season at the practice line and a book-like line,
#: priced and regular passers, and in the squared error, at every w from 0.125 to 0.375 (0.5 and the whole step each
#: lost a season). Counting only the games he quarterbacked (15+ throws, as the slate's logs do) held in every cell
#: too, and 0.25 ships on it: Brier 0.05% to 0.49% closer, squared error 0.06% to 0.50%. Receivers' catches lost
#: 2024's practice line at every size (by under 0.01%), and their yards and backs' rushing lost seasons, so they read
#: tonight's defence alone. Only where tonight's defence is rated; a passer with fewer than three rated games this
#: season, or carried from last season, reads none. Off without a deploy:
#: ``sudo ./deploy/setenv.sh NFL_MATCHUP_SCHEDULE off``.
SCHEDULE_W = {("QB", "pass_yds"): 0.25}
SCHEDULE_ENV = "NFL_MATCHUP_SCHEDULE"
SCHEDULE_MIN_GAMES = 3

#: COLLEGE FOOTBALL TOO (step ALD, 1 December 2026), where schedules run far more lopsided than the NFL's. On the
#: college board's own walk (2023-2025, each season held out; regular season and bowls; the live matchup, from FBS
#: games before the night, and AKU's home step on both sides; games against an unrated FCS side left out), dividing
#: the matchup by the same 1 + w x b x (the mean rating of the rated defences his games this season faced - 1) read
#: closer in every season at the practice line and a book-like line, priced and regular players, and in the squared
#: error: rushing yards and receiving yards at every w from 0.125 to the whole step, catches from 0.125 to 0.75 (the
#: whole step lost a season's squared error on regulars). Each ships at the middle of its range: yards at 0.5
#: (rushing Brier 0.07% to 0.23% closer, squared error 0.23% to 0.54%; receiving 0.01% to 0.08% and 0.08% to
#: 0.12%), catches at 0.375 (0.003% to 0.05% and 0.01% to 0.08%). Passing yards lost 2023's regular passers at every
#: size (by 0.01% to 0.4%) and read tonight's defence alone. The weights are by market, every position in it. Off
#: without a deploy: ``sudo ./deploy/setenv.sh CFB_MATCHUP_SCHEDULE off``.
SCHEDULE_W_CFB = {"rush_yds": 0.5, "rec_yds": 0.5, "receptions": 0.375}
SCHEDULE_ENV_CFB = "CFB_MATCHUP_SCHEDULE"
_SCHEDULE_ENVS = {"nfl": SCHEDULE_ENV, "cfb": SCHEDULE_ENV_CFB}


#: COLLEGE RUSHING DEFENCES READ AGAINST THE OFFENSES THEY FACED (step ALE, 1 December 2026). A college defence's
#: rushing yards allowed carry its schedule: one that met three weak running games reads stingier than it is. Each
#: game's rushing yards allowed to backs are read over that offense's own level a game before the date (shrunk toward
#: the league's by 8 games); the defence's faced read is their mean over the league's, shrunk by n/(n + 12) toward 1
#: (engine/cfb/defense.faced_from_rows; college basketball's points do the same, step AKY). Tonight's rating is
#: raw^(1 - w) x faced^w, in the matchup and in the schedule behind his numbers (ALD) alike; the card's per-game
#: numbers and ranks stay raw. On the college board's walk (2023-2025, each season held out, ALD's matchup and the
#: home step on both sides), rushing yards read closer in every season at the practice line and a book-like line,
#: priced and regular backs, and in the squared error, at w 0.0625, 0.1 and 0.125 (0.1875 lost 2023's priced squared
#: error by 0.001%, a quarter by 0.011%); 0.1 ships: Brier 0.009% to 0.055% closer, squared error 0.004% to 0.062%.
#: Passing yards, receiving yards and catches lost seasons at every weight and read the raw rating. Off without a
#: deploy: ``sudo ./deploy/setenv.sh CFB_DEFENSE_FACED off``.
FACED_W_CFB = {"rb_rush_yds": 0.1}
FACED_ENV_CFB = "CFB_DEFENSE_FACED"


def faced_on_cfb() -> bool:
    """College's rushing ratings read the offenses faced (step ALE) unless the switch says off."""
    import os
    return os.environ.get(FACED_ENV_CFB, "on").strip().lower() not in ("off", "0", "no", "false")


def rating_factor(r: dict, stat: str, sport: str = "nfl") -> float:
    """The factor a matchup reads off one rating: its ``factor``, or for college's FACED_W_CFB stats, where the
    rating carries a ``faced`` read, ``factor^(1 - w) x faced^w`` (step ALE)."""
    f = float(r["factor"])
    w = FACED_W_CFB.get(stat) if str(sport or "").lower() == "cfb" else None
    faced = r.get("faced")
    if w and faced is not None and f > 0 and float(faced) > 0 and faced_on_cfb():
        f = f ** (1.0 - w) * float(faced) ** w
    return f


def schedule_on(sport: str = "nfl") -> bool:
    """The matchup reads the defences behind his numbers (steps ALC, ALD) unless the league's switch says off."""
    import os
    env = _SCHEDULE_ENVS.get(str(sport or "").lower())
    if not env:
        return False
    return os.environ.get(env, "on").strip().lower() not in ("off", "0", "no", "false")


def schedule_weight(position: str, market: str, sport: str = "nfl") -> float:
    """How much of his schedule the matchup reads back out (SCHEDULE_W, SCHEDULE_W_CFB); 0 where it reads none."""
    sport = str(sport or "").lower()
    if sport == "cfb":
        return float(SCHEDULE_W_CFB.get(market) or 0.0)
    if sport == "nfl":
        return float(SCHEDULE_W.get((GROUP_OF.get(str(position or "").upper()), market)) or 0.0)
    return 0.0


def schedule(position: str, market: str, opponents, profiles: dict, sport: str = "nfl") -> dict | None:
    """``{"mult", "games", "rating"}``: 1 + w x b x (the mean rating of ``opponents``, the defences his games this
    season faced, on tonight's table - 1); None where nothing applies (another league, position or market, the switch
    off, fewer than SCHEDULE_MIN_GAMES rated games). ``profiles`` is tonight's table, ``{team: DefenseProfile}`` (the
    NFL's slate) or ``{team: {stat: rating}}`` (engine/cfb/defense.ratings)."""
    if not schedule_on(sport):
        return None
    g = GROUP_OF.get(str(position or "").upper())
    w = schedule_weight(position, market, sport)
    if not w or not g:
        return None
    stat, b = model_stat(g, market, sport), transfer(g, market, sport)
    if not stat or not b:
        return None
    vals = []
    for o in opponents or []:
        prof = (profiles or {}).get(o)
        table = prof if isinstance(prof, dict) else getattr(prof, "ratings", None)
        r = (table or {}).get(stat)
        if r and r.get("factor") is not None:
            vals.append(rating_factor(r, stat, sport))
    if len(vals) < SCHEDULE_MIN_GAMES:
        return None
    mean = sum(vals) / len(vals)
    return {"mult": round(1.0 + w * b * (mean - 1.0), 4), "games": len(vals), "rating": round(mean, 4),
            "stat": stat}


#: Bounds on one defence's factor. College's is the projection's college cap
#: (engine/projection.CAP_BOUNDS), for the reason written there.
FACTOR_BOUNDS = {"nfl": (0.80, 1.25), "cfb": (0.70, 1.40)}


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def effect(team: str, rating: dict, position: str, market: str, sport: str = "nfl",
           label: str = "") -> tuple[float, str, dict | None]:
    """(multiplier, reason, card) for one prop against this defence.

    The card shows what the defence gives up to the player's OWN position in
    this market, with a second line beside it (touchdowns under a yards
    prop, yards under a touchdown prop). The multiplier reads what was
    MEASURED to predict it (MODEL_STAT) at the measured strength (TRANSFER);
    where nothing predicted, it is 1.0 and the card says so.

    ``sport`` picks the measured tables (college has its own, MODEL_STAT_CFB
    and TRANSFER_CFB); ``label`` is the defence as a reader names it, for a
    league whose codes are not names (college's "espn:333")."""
    name = label or team
    show = stat_for(position, market) or model_stat(position, market, sport)
    g = GROUP_OF.get(str(position or "").upper())
    if g == "QB":
        # A quarterback's markets sit under each other: yards beside his
        # touchdowns, and passing yards beside every other passing stat.
        also = {"pass_yds": "qb_pass_td", "pass_td": "qb_pass_yds",
                "rush_yds": "rb_rush_yds"}.get(market, "qb_pass_yds")
    else:
        also = (stat_for(position, "anytime_td") if market != "anytime_td"
                else {"WR": "wr_rec_yds", "TE": "te_rec_yds", "RB": "rb_rush_yds"}.get(g))
    card = matchup_card(name, rating, show, also) if show else None
    stat = model_stat(position, market, sport)
    b = transfer(position, market, sport)
    r = (rating or {}).get(stat) if stat else None
    if not r or not b:
        if card:
            card["model"] = {"reads": None, "applied": 1.0,
                             "note": "shown for you; it has not predicted this bet, so the model leaves it out"}
        return 1.0, "", card
    lo, hi = FACTOR_BOUNDS.get(sport, FACTOR_BOUNDS["nfl"])
    factor = _clamp(1.0 + b * (rating_factor(r, stat, sport) - 1.0), lo, hi)
    words = STATS[stat][2]
    if card:
        # …and how much of that is THIS season: n/(n+SHRINK_GAMES) of the
        # rating is these games, the rest last season's — so a card
        # reading "1st-most over 2 games" beside "+5%" explains itself
        # (Ethan, 2026-09-23: "the lions rank 31 out of 32 … why an under").
        n = int(r.get("games") or 0)
        card["model"] = {"reads": words, "applied": round(factor, 3), "games": n,
                         "season_weight": round(n / (n + SHRINK_GAMES), 2) if n else 0.0,
                         "strength": b}
    reason = ""
    # THE SENTENCE AGREES WITH ITSELF (2026-09-23). The rank is THIS
    # season's games and the factor is mostly LAST season's early on, so
    # a September board printed "Tough matchup — MIN allow the 29th-fewest
    # passing yards (289.5 a game) (×0.96)" — 74 of 357 matchup lines on
    # the week-3 build. Where this season points the other way, the line
    # says what the number stands on.
    soft = factor >= 1.03
    if soft or factor <= 0.97:
        n = int(r.get("games") or 0)
        now_soft = float(r.get("raw") or 1.0) >= 1.0
        if r.get("last_season"):
            reason = (f"{'Soft' if soft else 'Tough'} matchup — last season {name} allowed the "
                      + (f"{_ord(r['rank'])}-most" if soft else f"{_ord(r['of'] - r['rank'] + 1)}-fewest")
                      + f" {words} ({num(r['pg'])} a game) (×{factor:.2f}); no game yet this season")
        elif now_soft == soft:
            # "DET allows", one club (Ethan's screenshot read "DET allow the
            # most passing yards", 2026-11-15).
            reason = (f"Soft matchup — {name} allows the {_ord(r['rank'])}-most {words} "
                      f"({num(r['pg'])} a game) (×{factor:.2f})" if soft else
                      f"Tough matchup — {name} allows the {_ord(r['of'] - r['rank'] + 1)}-fewest "
                      f"{words} ({num(r['pg'])} a game) (×{factor:.2f})")
        else:
            last = round(100 * (1 - n / (n + SHRINK_GAMES))) if n else 100
            reason = (f"{'Soft' if soft else 'Tough'} matchup (×{factor:.2f}) — {last}% of "
                      f"{name}'s rating is last season, when they were "
                      f"{'generous' if soft else 'stingy'} with {words}; {n} game"
                      f"{'' if n == 1 else 's'} into this one they allow {num(r['pg'])} a game, "
                      f"the {rank_words(r['rank'], r['of'])}")
    return factor, reason, card
