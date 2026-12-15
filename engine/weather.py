"""Weather engine.

Turns a game's weather into per-market multipliers plus a set of human-readable
reasons.

MEASURED SINCE 2026-09-23 (engine/wxfit.py, `python3 wxfit.py`, ten
seasons 2016-2025 of player-games against the projection's own form base,
each condition measured where the others are absent). Before that these
were hand-set from the spec — ×0.95 passing at 12 mph, ×0.90 at 18, ×0.82
at 25, a rushing LIFT in wind, a rain and a ≤20°F haircut — and the NFL
forecast never reached them (nflverse.build_slate's ``games``). What the
games say, and what changed:

  * wind cuts passing more than the spec had it at 12-18 mph (yards
    ×0.93, receivers ×0.92, passing touchdowns ×0.84) and the receiver cut
    starts at 8 mph; backs are untouched — the rushing lift measured
    nothing (×1.00 at 12-18, 1.05 ± .06 at 18+);
  * rain is the biggest weather effect there is — receivers ×0.87 yards
    and ×0.90 catches, quarterbacks ×0.89 yards and ×0.84 touchdowns,
    backs' catches ×0.84; and since 2026-11-06 backs' CARRIES ×1.069 (teams
    run more in rain; measured on the team, engine/wxfit.TEAM_MARKETS),
    rushing yards still untouched — and it is applied at the FORECAST'S OWN CHANCE:
    a 70% chance of rain is 70% of the measured effect, the expected
    value over the two outcomes, never the full cut on a forecast;
  * cold on its own measured nothing clear once wind, rain and snow were
    separated (receivers ×0.95 ± .04, and the seasons split) — the ≤20°F
    haircut is gone;
  * snow cuts receivers hard (×0.83 yards, ×0.81 catches); a
    quarterback's 22 snow starts are too few to say.

Receivers and tight ends are one group; a back's receiving is his own. The
wind multipliers were measured on the reported wind at kickoff, and the
board reads Open-Meteo's forecast for the kickoff hour (engine/nflwx.py),
and a forecast takes the measured cut of its own range (WIND_FORECAST).
College reads the same table: its games are too few to measure alone.

TWO MARKETS THE BOARD PRICED AND THE WEATHER NEVER TOUCHED (2026-11-12).
Ethan: "I feel like we are not putting weather as a factor for the picks."
For passing and receiving yards, touchdowns, catches and a back's carries
it was — but a quarterback's COMPLETIONS and a kicker's POINTS have been
bought and priced since October (engine/sources/oddsapi VOLUME_ODDS_KEYS,
NEW_PROP_ODDS_KEYS) and were never measured, so rain and wind left them
alone. Measured the same way, ten seasons, the same rule:

  * completions ×0.917 in rain (123 starts, all ten seasons under), ×0.949
    at 12-18 mph and ×0.935 at 18+ (391 and 90 starts) — the throws still
    go up (attempts measured nothing: ×0.98 ± .01 at 12-18), fewer land;
  * a kicker's points ×0.930 at 12-18 mph (432 games), carried up to 18+
    (×0.931 ± .054 on 93 games, too few alone) — fewer extra points and
    no more field goals to make up for them. Rain measured nothing clear
    on them (×0.942 ± .048: more field-goal tries, fewer extra points),
    cold just short of the bar (×0.900 ± .051), field goals made alone
    nothing (×0.959 ± .043 at 12-18). Those stay untouched.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import (Weather, PASS_YDS, PASS_TD, PASS_CMP, RUSH_YDS, RUSH_ATT, REC_YDS,
                     RECEPTIONS, KICK_PTS)
from .wxfit import band as wind_band, forecast_range, FREEZE_F


@dataclass
class WeatherEffect:
    multipliers: dict[str, float]
    reasons: list[str] = field(default_factory=list)
    # §7: at 25+ mph the spec says avoid deep-passing markets ENTIRELY —
    # rules.py turns this into a hard block, not just a haircut.
    avoid_deep: bool = False
    #: Each condition's own factor per market — {"wind": {...}, "precip":
    #: {...}, "cold": {...}} — so a pick's weather sentence is said to be
    #: with or against ITS side by what that condition did to ITS market
    #: (engine/betting), not by a minus sign somewhere in the sentence. A
    #: reason is written per position, and the rain sentence under a back's
    #: carries OVER names his catches −16% and his carries +7%.
    by_kind: dict = field(default_factory=dict)


def sign_for(eff: "WeatherEffect | None", market: str, reason: str) -> int | None:
    """+1 when the condition a weather ``reason`` names ("Wind …", "Rain …",
    "Snow …") raised ``market``, −1 when it cut it, 0 when it left it alone;
    None for an effect built without the split (the caller keeps its own
    rule)."""
    kinds = getattr(eff, "by_kind", None)
    if not kinds:
        return None
    kind = "wind" if str(reason).startswith("Wind ") else "precip" \
        if str(reason).startswith(("Rain ", "Snow ")) else "cold"
    f = float((kinds.get(kind) or {}).get(market, 1.0))
    return 1 if f > 1.0 else -1 if f < 1.0 else 0


def label(market: str) -> str:
    """The words a weather sentence uses for ``market`` (the board's own
    label, lower-cased, for a market the weather tables do not name)."""
    if market in _LABEL:
        return _LABEL[market]
    from .models import MARKET_LABELS
    return MARKET_LABELS.get(market, str(market).replace("_", " ")).lower()


#: python3 wxfit.py, 2016-2025 — what engine/wxfit's rule applies.
#: tests/test_weather_reaches_the_number.py pins these to the fit's shape.
WIND = {
    ("pass_td", "QB"): {"12-18": 0.841, "18+": 0.841},
    ("pass_yds", "QB"): {"12-18": 0.926, "18+": 0.92},
    ("rec_yds", "WRTE"): {"8-12": 0.955, "12-18": 0.92, "18+": 0.904},
    ("receptions", "WRTE"): {"12-18": 0.953, "18+": 0.953},
    # 2026-11-12, measured as above (see the module's last paragraph).
    ("pass_cmp", "QB"): {"12-18": 0.949, "18+": 0.935},
    ("kick_pts", "K"): {"12-18": 0.93, "18+": 0.93},
}
FREEZE: dict = {}
RAIN = {
    ("pass_cmp", "QB"): 0.917,
    ("pass_td", "QB"): 0.836,
    ("pass_yds", "QB"): 0.887,
    ("rec_yds", "RB"): 0.791,
    ("rec_yds", "WRTE"): 0.869,
    ("receptions", "RB"): 0.841,
    ("receptions", "WRTE"): 0.897,
    # A BACK'S CARRIES, 2026-11-06 (engine/wxfit.TEAM_MARKETS): teams run
    # more in rain — their backs' carries ×1.069 ± .030, 140 team-games,
    # nine of ten seasons up — and a back keeps his share of them. His
    # rushing YARDS are left alone: per carry they fell in rain in most
    # seasons, so the extra carries do not reliably add yards.
    ("rush_att", "RB"): 1.069,
}
SNOW = {
    ("rec_yds", "WRTE"): 0.834,
    ("receptions", "WRTE"): 0.805,
}
#: A PASSER'S SNOW IS HIS RECEIVERS' (15 December 2026). A quarterback's 22 snow starts are too few to measure alone,
#: so the fit left his yards and completions untouched in snow while his pass catchers' measured x0.834 and x0.805 —
#: the same throws, cut on one side of the ball only. His yards are their yards: wide receivers and tight ends catch
#: 85.9% of a team's receiving yards and 79.0% of its catches (nflverse player stats, 2023-2024 regular seasons) and
#: the backs' receiving in snow was never measured, so his cut is theirs at their share and none on the backs' (0.859
#: x 0.834 + 0.141 = x0.857; 0.790 x 0.805 + 0.210 = x0.845). Milder than what whole teams did: in the 42 snow
#: team-games of 2016-2026 (nflverse play-by-play) passing yards came in at x0.795 and completions at x0.792 of each
#: team's roofed and calm dry games. Derived, not fitted: engine/wxfit never produces it, so `shipped` leaves it out.
SNOW_PASSER = {
    ("pass_yds", "QB"): 0.857,
    ("pass_cmp", "QB"): 0.845,
}
#: Touchdowns PER IMPLIED POINT — on top of the book's total, which
#: already carries part of the weather (touchdowns.py starts from it).
#: "pass" is a receiver's or tight end's score, "rush" a back's or a
#: quarterback's own.
TD_WIND = {"pass": {"12-18": 0.865, "18+": 0.865}}
TD_FREEZE: dict = {}
TD_RAIN = {"pass": 0.811}
TD_SNOW: dict = {}

#: A FORECAST IS NOT A READING, and its cut is the average of what the
#: games it turned into did. The tables above were measured on the wind the
#: game book reports at kickoff; the board reads Open-Meteo's forecast for
#: the kickoff hour, and the two differ game to game (the same band 57% of
#: the time). Measured on Ethan's droplet, 2026-09-23 (`python3 wxfit.py
#: --scale`, 492 outdoor games 2023-2025, each game's archived forecast
#: beside its reported wind): for every forecast range, the mean of the
#: measured multiplier over the reported winds those forecasts became.
#: That is the cut a forecast is worth — a calm forecast still meant a
#: breezy game book one time in five, and a 13+ forecast meant 18+ less
#: often than the band table assumes. (The same night's first try divided
#: every forecast by the median wind ratio, ×0.714, a calm-day artifact
#: that cut a 10 mph forecast as a 14 mph wind; a single scale was the
#: wrong shape of answer.) The touchdown row is read off the same games:
#: the share of each range at 12+ mph (the catches and passing-TD rows,
#: flat above 12, both give it) times the measured −13.5%.
#:
#: RE-MEASURED 2026-09-25 AT THE RIGHT HOUR. The 09-23 table paired each
#: game with the forecast four hours BEFORE kickoff (engine/cfb/wx.
#: nearest_hour: the NFL's Eastern kickoff was read as UTC). Re-run on the
#: droplet with the hour fixed, 483 games: a calm or light forecast is
#: worth less of a cut than the early-afternoon reading said (0-4 mph:
#: nothing at all), and a 13+ forecast more (passing touchdowns ×0.870
#: against ×0.900) — the kickoff hour is windier than the morning when it
#: is windy at all. The touchdown row is now read off the games directly.
WIND_FORECAST = {
    ("pass_td", "QB"): {"0-4": 1.000, "4-7": 0.989, "7-10": 0.979, "10-13": 0.932, "13+": 0.870},
    ("pass_yds", "QB"): {"0-4": 1.000, "4-7": 0.995, "7-10": 0.990, "10-13": 0.968, "13+": 0.938},
    ("rec_yds", "WRTE"): {"0-4": 0.997, "4-7": 0.984, "7-10": 0.967, "10-13": 0.945, "13+": 0.926},
    ("receptions", "WRTE"): {"0-4": 1.000, "4-7": 0.997, "7-10": 0.994, "10-13": 0.980, "13+": 0.962},
    # 2026-11-12: read off the same 483 games, not fetched again — what
    # each forecast range turned into (engine/wxfit.FORECAST_SHARES, which
    # give every row above back to within 0.001) over these markets'
    # measured bands: engine/wxfit.forecast_row(WIND[key]). The droplet's
    # next `python3 wxfit.py --scale` checks them against the games.
    ("pass_cmp", "QB"): {"0-4": 1.000, "4-7": 0.997, "7-10": 0.993, "10-13": 0.977, "13+": 0.954},
    ("kick_pts", "K"): {"0-4": 1.000, "4-7": 0.995, "7-10": 0.991, "10-13": 0.970, "13+": 0.943},
}
TD_WIND_FORECAST = {"pass": {"0-4": 1.000, "4-7": 0.991, "7-10": 0.982, "10-13": 0.942, "13+": 0.890}}

#: Below this forecast chance it is a dry day — the measured base, dry
#: at kickoff, holds the games that were given a small chance and stayed dry.
PRECIP_FLOOR = 0.3

#: What a retractable roof the schedule has not called says (engine/nflwx
#: .retractable_unset): read as closed, and why.
RETRACTABLE_REASON = ("Retractable roof — read as closed: these roofs were shut for 9 home games "
                      "in 10 from 2016 to 2025 and open only on fair days, never in rain, so the "
                      "weather is left out")

MARKETS = (PASS_YDS, PASS_TD, PASS_CMP, RUSH_YDS, RUSH_ATT, REC_YDS, RECEPTIONS, KICK_PTS)
_LABEL = {PASS_YDS: "passing yards", PASS_TD: "passing TDs", PASS_CMP: "completions",
          RUSH_YDS: "rushing yards", RUSH_ATT: "carries", REC_YDS: "receiving yards",
          RECEPTIONS: "catches", KICK_PTS: "kicking points"}
#: The markets a position's props are priced in, and the group measured for it.
_POSITION_MARKETS = {"QB": (PASS_YDS, PASS_TD, PASS_CMP, RUSH_YDS), "WR": (REC_YDS, RECEPTIONS),
                     "TE": (REC_YDS, RECEPTIONS), "RB": (RUSH_YDS, RUSH_ATT, REC_YDS, RECEPTIONS),
                     "K": (KICK_PTS,)}
_GROUP = {"QB": "QB", "WR": "WRTE", "TE": "WRTE", "RB": "RB", "FB": "RB", "K": "K"}
_DEFAULT_GROUP = {PASS_YDS: "QB", PASS_TD: "QB", PASS_CMP: "QB", RUSH_YDS: "RB", RUSH_ATT: "RB",
                  REC_YDS: "WRTE", RECEPTIONS: "WRTE", KICK_PTS: "K"}
_WHO = {"QB": "a quarterback's", "WRTE": "a receiver's", "RB": "a back's", "K": "a kicker's"}


def shipped() -> dict:
    """Everything applied, in engine/wxfit.shipped's shape (wxfit.py compares)."""
    return {"wind": WIND, "freeze": FREEZE, "rain": RAIN, "snow": SNOW,
            "td_wind": TD_WIND, "td_freeze": TD_FREEZE, "td_rain": TD_RAIN, "td_snow": TD_SNOW}


def _group(market: str, position: str | None) -> str | None:
    if position:
        return _GROUP.get(str(position).upper())
    return _DEFAULT_GROUP.get(market)


def _band_txt(b: str) -> str:
    return b.replace("-", "–")


def _pct(m: float) -> str:
    return f"{(m - 1.0) * 100:+.0f}%".replace("-", "−")


def forecast_cut(key: tuple, mph: float) -> float:
    """A forecast's measured cut for ``key`` — a (market, group) of
    WIND_FORECAST, or ("anytime_td", "pass") — at ``mph``."""
    r = forecast_range(mph)
    if key == ("anytime_td", "pass"):
        return TD_WIND_FORECAST["pass"].get(r, 1.0)
    return WIND_FORECAST.get(key, {}).get(r, 1.0)


def _pct1(m: float) -> str:
    return f"{(m - 1.0) * 100:+.1f}%".replace("-", "−")


def _moves(cuts, digits: int = 0, ran: bool = True) -> str:
    """IN WORDS (2026-11-15, "make the game report less confusing"): each
    market's measured move, "passing yards ran 11% lower, passing TDs 16%
    lower and carries 9% higher", where the page said "passing yards −11%,
    passing TDs −16%"."""
    out = [f"{w}{' ran' if ran and i == 0 else ''} {abs(f - 1.0) * 100:.{digits}f}% "
           f"{'higher' if f > 1.0 else 'lower'}" for i, (w, f) in enumerate(cuts)]
    return out[0] if len(out) == 1 else ", ".join(out[:-1]) + " and " + out[-1]


def _sizes(cuts) -> str:
    """The same moves at a chance, short where they all go one way: "8%, 12%
    and 6% lower"."""
    ups = {f > 1.0 for _w, f in cuts}
    if len(ups) > 1:
        return _moves(cuts, ran=False)
    nums = [f"{abs(f - 1.0) * 100:.0f}%" for _w, f in cuts]
    said = nums[0] if len(nums) == 1 else ", ".join(nums[:-1]) + " and " + nums[-1]
    return f"{said} {'higher' if ups == {True} else 'lower'}"


def precip(w: Weather) -> tuple[str | None, float]:
    """(kind, chance): "rain" or "snow" and the forecast's chance of it at
    kickoff, or (None, 0.0) for a dry day. A flag without a chance (a
    source that only says "rain") is taken as certain."""
    p = float(getattr(w, "precip_chance", 0.0) or 0.0)
    if p <= 0.0 and (w.rain or w.snow):
        p = 1.0
    if p < PRECIP_FLOOR:
        return None, 0.0
    kind = "snow" if (w.snow or (w.temp_f is not None and w.temp_f <= FREEZE_F)) else "rain"
    return kind, min(1.0, p)


def at_chance(m: float, p: float) -> float:
    """The expected multiplier at a forecast chance ``p`` of the condition."""
    return 1.0 - p * (1.0 - m)


def _markets_for(position: str | None) -> tuple:
    return _POSITION_MARKETS.get(str(position or "").upper(), MARKETS) if position else MARKETS


def evaluate_weather(w: Weather, position: str | None = None) -> WeatherEffect:
    """Per-market multipliers for a player at ``position`` (every market,
    each at its usual position's measurement, when None — the game-level
    read engine/pipeline._conditions makes)."""
    mult = {m: 1.0 for m in MARKETS}
    reasons: list[str] = []

    if w.dome:
        reasons.append(RETRACTABLE_REASON if getattr(w, "retractable", False)
                       else "Dome game — no weather impact on the passing game")
        return WeatherEffect(mult, reasons)
    if not getattr(w, "measured", False):
        # The 60°F / 6 mph prior is a number to do arithmetic on, not a
        # reading: it moves nothing and the card says so.
        reasons.append("Outdoors, no forecast pulled for this game — weather is left "
                       "out of the number")
        return WeatherEffect(mult, reasons)

    markets = _markets_for(position)
    by_kind: dict = {"wind": {}, "precip": {}, "cold": {}}
    wind = float(w.wind_mph or 0.0)
    if getattr(w, "forecast", False):
        r = forecast_range(wind)
        cuts = []
        for m in markets:
            f = WIND_FORECAST.get((m, _group(m, position)), {}).get(r)
            if f and f < 1.0:
                mult[m] *= f
                by_kind["wind"][m] = f
                cuts.append((_LABEL[m], f))
        if cuts:
            # IN A SENTENCE (2026-11-15): "games forecast at 0–4 mph averaged
            # receiving yards −0.3%" read as a code. The cut is against a
            # calm game.
            reasons.append(f"Wind {wind:.0f} mph forecast — in games forecast at {_band_txt(r)} mph, "
                           f"{_moves(cuts, 1)} than in calm games (measured: the 2016-2025 effects "
                           f"over the winds those forecasts turned into)")
    else:
        b = wind_band(wind)
        if b != "calm":
            cuts = []
            for m in markets:
                f = WIND.get((m, _group(m, position)), {}).get(b)
                if f:
                    mult[m] *= f
                    by_kind["wind"][m] = f
                    cuts.append((_LABEL[m], f))
            who = _WHO.get(_GROUP.get(str(position or "").upper(), ""), "")
            if cuts:
                reasons.append(f"Wind {wind:.0f} mph — in {_band_txt(b)} mph games (2016-2025), "
                               f"{_moves(cuts)} than in calm games")
            else:
                reasons.append(f"Wind {wind:.0f} mph — no clear effect measured on "
                               f"{who or 'these'} markets at {_band_txt(b)} mph; left alone")
    avoid_deep = wind >= 25
    if avoid_deep:
        reasons.append(f"Wind {wind:.0f} mph — deep-passing markets are "
                       f"avoided entirely at 25+ (hard rule, not a haircut)")

    kind, p = precip(w)
    if kind:
        table = RAIN if kind == "rain" else {**SNOW, **SNOW_PASSER}
        cuts, now = [], []
        for m in markets:
            f = table.get((m, _group(m, position)))
            if f:
                mult[m] *= at_chance(f, p)
                by_kind["precip"][m] = at_chance(f, p)
                cuts.append((_LABEL[m], f))
                now.append((_LABEL[m], at_chance(f, p)))
        if cuts:
            art = "an" if f"{p:.0%}".startswith(("8", "11%", "18%")) else "a"
            reasons.append(f"{kind.capitalize()} {p:.0%} likely at kickoff — in {kind}y games "
                           f"(2016-2025), {_moves(cuts)} than in dry ones; at {art} {p:.0%} chance, "
                           f"that's {_sizes(now)}")
            if kind == "rain" and RUSH_ATT in markets and RUSH_YDS in markets \
                    and (RUSH_ATT, _group(RUSH_ATT, position)) in table \
                    and (RUSH_YDS, _group(RUSH_YDS, position)) not in table:
                reasons.append("Teams run more in rain and a back keeps the same share, so the back's carries "
                               "go up; the rushing yards are left alone — per carry they fell in "
                               "rain in most seasons, so the extra carries do not reliably add yards")
        else:
            reasons.append(f"{kind.capitalize()} {p:.0%} likely at kickoff — no clear "
                           f"effect measured on these markets in {kind}; left alone")
    elif w.temp_f is not None and w.temp_f <= FREEZE_F:
        cuts = []
        for m in markets:
            f = FREEZE.get((m, _group(m, position)))
            if f:
                mult[m] *= f
                by_kind["cold"][m] = f
                cuts.append((_LABEL[m], f))
        reasons.append(f"{w.temp_f:.0f}°F — " + (
            f"in games below freezing, {_moves(cuts)} than in milder ones" if cuts else
            "cold on its own measured no clear effect once wind, rain and snow "
            "are separated; left alone"))

    return WeatherEffect(mult, reasons, avoid_deep=avoid_deep, by_kind=by_kind)


#: HARSH WEATHER: WHERE THE AVERAGE CUT IS RIGHT AND THE BAD GAMES ARE NOT (15 December 2026; the owner: "we
#: recommend passing yards or something when it's a super rainy game ... seeing how hard it's actually raining or
#: wind"). Measured on the 2016-2026 regular seasons (nflverse play-by-play, 5,692 team-games; each team's passing
#: yards against its own roofed and calm dry games that season, the kickoff sky from the game book): the cuts above
#: land on average — rain games came in at x1.003 of what this module expects (284 team-games), windy dry ones at
#: x1.013 (796) — but the bad games are not where a dry day's are. A team's passing finished under 70% of what this
#: module expected in 14.7% of roofed and calm dry games (4,554), 15.9% of mild rain (214), 24.3% of rain at 15 mph
#: or more or at 40°F or colder (70; under 60%: 14.3% against 7.2%) and 31.0% of snow (42; this module leaves a
#: passer's yards alone in snow, its receivers measured x0.834). A passing or receiving over at -200 and worse, what
#: the report cards and the game parlays carry, lives in that tail, so in such a game it rides no parlay and gives a
#: player's report-card seat to his other pick (engine/gameparlays.weather_leg, the card's doubted picks); its single
#: keeps its number and its weather sentence. A heavy rate (HEAVY_RAIN_IN, the National Weather Service's heavy rain)
#: is harsh on its own: the game books name too few downpours to measure one (4 team-games said "steady rain").
HARSH_LIKELY = 0.6
HARSH_WIND_MPH = 15.0
HARSH_TEMP_F = 40.0
HEAVY_RAIN_IN = 0.30
#: The markets the weather's bad tail lands on: a passer's and a pass catcher's.
HARSH_MARKETS = (PASS_YDS, PASS_CMP, PASS_TD, REC_YDS, RECEPTIONS)


def harsh(w) -> str | None:
    """The harsh condition a game's weather is in, in words ("snow likely", "rain likely with wind 17 mph and
    38°F"), or None: indoors, no reading, or a dry or mild day. ``w`` is a Weather or a board's game weather dict
    (the NFL's carries ``measured``, ``rain`` and ``snow``; college's is the forecast hour alone). Never raises."""
    try:
        if w is None:
            return None
        if isinstance(w, dict):
            def get(k):
                return w.get(k)
            measured = w.get("measured") if "measured" in w else (
                w.get("temp_f") is not None or w.get("wind_mph") is not None)
        else:
            def get(k):
                return getattr(w, k, None)
            measured = getattr(w, "measured", False)
        if get("dome") or not measured:
            return None
        p = float(get("precip_chance") or 0.0)
        temp, wind, amt = get("temp_f"), get("wind_mph"), get("precip_in")
        temp = None if temp is None else float(temp)
        likely = p >= HARSH_LIKELY or bool(get("rain")) or bool(get("snow"))
        if not likely:
            return None
        if get("snow") or (temp is not None and temp <= FREEZE_F):
            return "snow likely"
        bits = []
        if wind is not None and float(wind) >= HARSH_WIND_MPH:
            bits.append(f"wind {float(wind):.0f} mph")
        if temp is not None and temp <= HARSH_TEMP_F:
            bits.append(f"{temp:.0f}°F")
        if amt is not None and float(amt) >= HEAVY_RAIN_IN:
            bits.append(f"about {float(amt):.2f} in. an hour")
        return "rain likely with " + " and ".join(bits) if bits else None
    except (TypeError, ValueError, AttributeError):
        return None


def td_multiplier(w: Weather | None, position: str) -> tuple[float, list[str]]:
    """The weather's multiplier on an anytime-touchdown RATE that starts from
    the book's implied team total (touchdowns.py, engine/cfb/tds.py)."""
    if w is None or w.dome:
        return 1.0, ["Retractable roof, read as closed — weather is not a factor"
                     if getattr(w, "retractable", False) else "Indoors — weather is not a factor"]
    if not getattr(w, "measured", False):
        return 1.0, ["Outdoors, no forecast pulled — weather left out"]
    kind = "pass" if str(position or "").upper() in ("WR", "TE") else "rush"
    what = "receiving touchdowns" if kind == "pass" else "rushing touchdowns"
    mult, reasons = 1.0, []
    wind = float(w.wind_mph or 0.0)
    if getattr(w, "forecast", False):
        r = forecast_range(wind)
        f = TD_WIND_FORECAST.get(kind, {}).get(r)
        if f and f < 1.0:
            mult *= f
            reasons.append(f"Wind {wind:.0f} mph forecast — {what} {_pct1(f)} beyond what the "
                           f"total already prices (measured, games forecast at {_band_txt(r)} mph)")
    else:
        b = wind_band(wind)
        if b != "calm":
            f = TD_WIND.get(kind, {}).get(b)
            if f:
                mult *= f
                reasons.append(f"Wind {wind:.0f} mph — {what} {_pct(f)} beyond what the "
                               f"total already prices (measured, {_band_txt(b)} mph)")
    p_kind, p = precip(w)
    if p_kind:
        f = (TD_RAIN if p_kind == "rain" else TD_SNOW).get(kind)
        if f:
            mult *= at_chance(f, p)
            reasons.append(f"{p_kind.capitalize()} {p:.0%} likely — {what} {_pct(f)} in "
                           f"{p_kind} beyond the total (measured), at the forecast's chance")
    elif w.temp_f is not None and w.temp_f <= FREEZE_F:
        f = TD_FREEZE.get(kind)
        if f:
            mult *= f
            reasons.append(f"{w.temp_f:.0f}°F — {what} {_pct(f)} below freezing (measured)")
    return mult, reasons
