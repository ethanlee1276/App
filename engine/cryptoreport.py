"""Each coin's daily report — the crypto page's game report: one page a day per coin saying where it stands and where
the numbers say it is likelier to go, today, this week, this month and this year.

The owner, 15 December 2026: "we can do a quote-unquote game report or report for each coin that can refresh every
single day with a new report ... a daily outlook where we think a coin's going, using all the metrics together".

Template-written, like the sports reports (the site's language model only ever narrates; it never makes a number):
every sentence is built from a number the engine measured —

  * the outlook (engine/cryptooutlook): the chance of a higher price after 1, 7, 30 and 365 days, and the 50% and
    90% ranges, with the plain base rate beside each chance;
  * the read (engine/cryptoread): the six chart signals and which way they lean;
  * the indicator board (engine/cryptotech): moving averages and oscillators, TradingView's way;
  * the long view (engine/cryptocycle): the 200-week average, the Mayer multiple, Bitcoin's power law and halving
    clock;
  * the market around it: Fear & Greed, Bitcoin's trend, the altcoin season index.

HOW SURE IT SOUNDS IS MEASURED, NOT CHOSEN. Each horizon's words come from the outlook's own walk-forward record at
that horizon: where the outlook has not beaten the plain base rate on years it never saw, the report says the chance
is "about the usual" and leans on the chart instead; it says "likelier" only past a margin the record has earned.
Nothing here says buy or sell.
"""

from __future__ import annotations

import datetime as _dt

from .cryptoread import _money

#: The horizons the report speaks to, in its order, with the words for each.
HORIZONS = (("1", "Today", "by this time tomorrow"), ("7", "This week", "a week from now"),
            ("30", "This month", "a month from now"), ("365", "This year", "a year from now"))
#: How far a chance must sit from the base rate before the report calls it a lean — and only at a horizon whose
#: walk-forward skill is above zero.
LEAN_MARGIN = 0.03


def _pct(p) -> str:
    return f"{round(p * 100)}%"


def _date(t) -> str:
    return _dt.datetime.fromtimestamp(int(t), _dt.timezone.utc).strftime("%-d %b %Y")


def _earned(record: dict | None, h: str) -> bool:
    """True when the outlook's walk-forward record at this horizon beat the plain base rate. Never for the year: a
    decade of history is about ten independent years, too few to earn a lean however the score comes out."""
    if h == "365":
        return False
    row = ((record or {}).get("by_h") or {}).get(h) or {}
    return (row.get("skill") or 0) > 0 and not row.get("thin")


def horizon_view(h: str, row: dict, record: dict | None) -> dict:
    """One horizon's tile: the chance, its words, the ranges, and whether the record lets it lean."""
    p, base = row["p"], row["base"]
    earned = _earned(record, h)
    diff = p - base
    if abs(diff) < LEAN_MARGIN:
        lean, words = "even", f"About the usual: {_pct(p)} higher"
    elif earned:
        lean = "up" if diff > 0 else "down"
        words = f"Likelier higher: {_pct(p)}" if diff > 0 else f"Likelier lower: {_pct(1 - p)}"
    else:
        # Off the usual, but at a horizon the record has not earned: the number, and why it is not a lean.
        lean = "even"
        words = f"{_pct(p)} higher (usual {_pct(base)}), " + ("thin history" if h == "365" else "not yet proven")
    out = {"h": h, "p": p, "base": base, "n": row.get("n"), "lean": lean, "words": words, "earned": earned}
    for k in ("lo50", "hi50", "lo90", "hi90", "mid", "years"):
        if row.get(k) is not None:
            out[k] = row[k]
    return out


def _trend_line(read: dict | None) -> str | None:
    if not read:
        return None
    ups = sum(1 for r in read.get("reasons") or [] if r.get("up"))
    n = len(read.get("reasons") or [])
    if not n:
        return None
    lean = read.get("lean")
    side = ("up" if lean == "up" else "down" if lean == "down" else None)
    agree = ups if side == "up" else n - ups if side == "down" else None
    head = (f"{read.get('label', 'Mixed')}: {agree} of {n} chart signals point {side}" if side else
            f"Mixed: the chart signals split {ups} up, {n - ups} down")
    first = [r["text"] for r in (read.get("reasons") or [])[:2]]
    return f"{head}. " + ". ".join(first) + "." if first else head + "."


def _tech_line(tech: dict | None) -> str | None:
    if not tech or not tech.get("label"):
        return None
    ma, osc = tech.get("ma") or {}, tech.get("osc") or {}
    parts = []
    if ma.get("label"):
        n = ma.get("bull", 0) + ma.get("bear", 0) + ma.get("neutral", 0)
        parts.append(f"moving averages {ma['label'].lower()} (the price above {ma.get('bull', 0)} of {n})")
    if osc.get("label"):
        n = osc.get("bull", 0) + osc.get("bear", 0) + osc.get("neutral", 0)
        parts.append(f"oscillators {osc['label'].lower()} ({osc.get('bull', 0)} bullish, {osc.get('bear', 0)} "
                     f"bearish, {osc.get('neutral', 0)} of {n} neutral)")
    return f"The indicator board reads {tech['label']}: " + "; ".join(parts) + "."


def _cycle_lines(coin_id: str, cyc: dict | None) -> list:
    """The long view in sentences. The thresholds that charting sites quote (Mayer 2.4 and 0.8, the 200-week line
    under cycle lows) are Bitcoin's history, so they are said of Bitcoin only."""
    if not cyc:
        return []
    btc = coin_id == "bitcoin"
    out = []
    if cyc.get("wma200_x") is not None:
        x = cyc["wma200_x"]
        note = ""
        if btc:
            note = (" — near the line its cycle lows have sat on" if x < 1.15 else
                    " — far above it, where its cycle tops have come" if x > 3 else "")
        out.append(f"{x:.2f}× its 200-week average ({_money(cyc['wma200'])}){note}.")
    if cyc.get("mayer") is not None:
        m = cyc["mayer"]
        pct = cyc.get("mayer_pct")
        line = f"Mayer multiple {m:.2f} (the price over its 200-day average)"
        if pct is not None:
            line += f", higher than on {round(pct * 100)}% of the days held"
        line += "."
        if btc and m > 2.4:
            line += " Over 2.4 has marked Bitcoin’s overheated tops."
        elif btc and m < 0.8:
            line += " Under 0.8 has marked Bitcoin’s deep discounts."
        out.append(line)
    band = cyc.get("bull_band")
    if band:
        where = {"above": "Above", "below": "Below"}.get(band["where"], "Inside")
        out.append(f"{where} the bull-market support band (20-week {_money(band['sma20w'])}, 21-week "
                   f"{_money(band['ema21w'])}).")
    pl = cyc.get("power_law")
    if pl:
        out.append(f"{pl['x']:.2f}× the power-law fair value ({_money(pl['fair'])}; the usual band "
                   f"{_money(pl['low'])}–{_money(pl['high'])}).")
    hv = cyc.get("halving")
    if hv:
        done = [c for c in hv.get("cycles") or [] if c.get("done")]
        now = next((c for c in hv.get("cycles") or [] if not c.get("done")), None)
        past = " and ".join(f"{c['days']}" for c in done)
        tail = f"; in the cycles held, the high came {past} days after the halving" if done else ""
        if now:
            tail += f"; this cycle’s highest close so far came on day {now['days']}"
        out.append(f"Day {hv['since_days']} since the {_date(hv['last'])} halving{tail}.")
    pc = cyc.get("pi_cycle")
    if btc and pc and pc.get("crossed"):
        out.append("The Pi cycle lines have crossed — the sign that marked Bitcoin’s past cycle tops within days.")
    return out


def _levels_line(read: dict | None, price) -> str | None:
    lv = (read or {}).get("levels") or {}
    if not lv or price is None:
        return None
    below = sorted({v for k, v in lv.items() if k.startswith("low") and v is not None and v < price}, reverse=True)
    above = sorted({v for k, v in lv.items() if k.startswith("high") and v is not None and v > price})
    parts = []
    if below:
        parts.append("support near " + " and ".join(_money(v) for v in below[:2]))
    if above:
        parts.append("resistance near " + " and ".join(_money(v) for v in above[:2]))
    return ("Levels to watch: " + "; ".join(parts) + " (the last 30 and 90 days’ turns).") if parts else None


def _market_line(market: dict | None) -> str | None:
    if not market:
        return None
    parts = []
    fng = market.get("fng")
    if fng and fng.get("value") is not None:
        parts.append(f"Fear & Greed {fng['value']} ({fng.get('label', '')})".replace(" ()", ""))
    if market.get("btc_up") is not None:
        parts.append(f"Bitcoin {'above' if market['btc_up'] else 'below'} its 200-day average")
    alt = market.get("altseason")
    if alt:
        parts.append(f"altcoin season index {alt['index']} ({alt['label']})")
    return ("The market: " + "; ".join(parts) + ".") if parts else None


def _changed(today: dict, yesterday: dict | None) -> str | None:
    if not yesterday:
        return None
    bits = []
    if yesterday.get("tech") and today.get("tech") and yesterday["tech"] != today["tech"]:
        bits.append(f"the indicator board moved from {yesterday['tech']} to {today['tech']}")
    py, pt = (yesterday.get("p") or {}).get("7"), (today.get("p") or {}).get("7")
    if py is not None and pt is not None and abs(pt - py) >= 0.01:
        bits.append(f"the week’s chance of a higher price went from {_pct(py)} to {_pct(pt)}")
    if yesterday.get("lean") and today.get("lean") and yesterday["lean"] != today["lean"]:
        bits.append(f"the chart signals turned from {yesterday['lean']} to {today['lean']}")
    return ("Since yesterday: " + "; ".join(bits) + ".") if bits else "Since yesterday: nothing material changed."


def report(coin: dict, read: dict | None, tech: dict | None, cyc: dict | None, outlook: dict | None,
           record: dict | None, market: dict | None = None, yesterday: dict | None = None) -> dict | None:
    """One coin's report for the day after its last complete candle, or None with no outlook and no read."""
    if not outlook and not read:
        return None
    name = coin.get("name") or coin.get("sym") or coin.get("id")
    as_of = (outlook or {}).get("as_of") or (read or {}).get("as_of")
    tiles = [dict(horizon_view(h, (outlook or {}).get("h", {})[h], record), label=label, when=when)
             for h, label, when in HORIZONS if h in ((outlook or {}).get("h") or {})]
    week = next((t for t in tiles if t["h"] == "7"), None)
    trend = (read or {}).get("label") or "Mixed"
    head = f"{name}: {trend.lower()}"
    if week:
        head += "; the week ahead " + (
            f"likelier {'higher' if week['lean'] == 'up' else 'lower'}" if week["lean"] != "even" else
            f"about the usual ({_pct(week['p'])} higher)" if abs(week["p"] - week["base"]) < LEAN_MARGIN else
            f"{_pct(week['p'])} higher against a usual {_pct(week['base'])}, not yet proven")
    lines = [x for x in (_trend_line(read), _tech_line(tech)) if x]
    if week:
        lines.append(f"Days set up like today were followed by a higher price a week later {_pct(week['p'])} of the "
                     f"time, on {week['n']:,} such days across the coins held (any week: {_pct(week['base'])}).")
    lines += _cycle_lines(coin.get("id") or "", cyc)
    for x in (_levels_line(read, (outlook or {}).get("price")), (read or {}).get("caution"), _market_line(market)):
        if x:
            lines.append(x if x.endswith(".") else x + ".")
    snap = {"tech": (tech or {}).get("label"), "lean": (read or {}).get("lean"),
            "p": {t["h"]: t["p"] for t in tiles}}
    day = _dt.datetime.fromtimestamp(int(as_of) + 86400, _dt.timezone.utc).strftime("%Y-%m-%d") if as_of else None
    return {"date": day, "as_of": as_of, "headline": head, "horizons": tiles, "lines": lines,
            "changed": _changed(snap, yesterday), "snap": snap}
