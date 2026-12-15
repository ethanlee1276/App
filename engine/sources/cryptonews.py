"""Crypto headlines for the crypto page — the same rules as the league news (engine/sources/news.py).

Headlines, the publisher's name and a link out, from the RSS feeds the publishers themselves offer, and nothing
else: no article text, no images. The feeds are the crypto trade press's own; each fails on its own, and a feed that
answers with nothing says so in the build's errors.

Crypto feeds carry their own kind of advertising — paid press releases, token presales, "sponsored" posts — which
are not news and are dropped (`is_crypto_news`). Each headline is then tagged with the coins it names
(`tag_coins`), so a coin's page can show the headlines about it.
"""

from __future__ import annotations

import re

from .fetch import USER_AGENT, fetch_text
from .news import is_news, parse_rss

FEEDS = [
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "https://cointelegraph.com/rss"),
    ("Decrypt", "https://decrypt.co/feed"),
    ("The Block", "https://www.theblock.co/rss.xml"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/"),
    ("CryptoSlate", "https://cryptoslate.com/feed/"),
]
TTL = 1800
#: Seconds a feed may take: a hung publisher must not cost the crypto build its run.
TIMEOUT = 15
KEEP = 60
PER_SOURCE = 25

_NOT_CRYPTO_NEWS = re.compile(
    r"\bpre-?sale\b|\bpress release\b|\bsponsored\b|\bpaid (?:post|content)\b|\b\d{2,5}x\b|"
    r"\b(?:best|top) (?:crypto|coins?|altcoins?) to buy\b|\bnext (?:big|100x) (?:crypto|coin)\b", re.I)


def is_crypto_news(title: str) -> bool:
    return is_news(title) and not _NOT_CRYPTO_NEWS.search(str(title or ""))


def fetch_all(errors: dict | None = None) -> list:
    """Every feed's headlines, advertising dropped, the same story from two publishers kept once, newest first."""
    rows: list = []
    for source, url in FEEDS:
        cache = "news_crypto_" + re.sub(r"[^a-z0-9]+", "_", source.lower()).strip("_")
        try:
            text = fetch_text(url, cache, ttl=TTL, user_agent=USER_AGENT, timeout=TIMEOUT)
        except Exception as exc:                                    # noqa: BLE001 — one feed never stops the rest
            if errors is not None:
                errors[source] = f"{type(exc).__name__}: {getattr(exc, 'status', None) or exc}"[:160]
            continue
        got = parse_rss(text, source) if text else []
        if not got and errors is not None:
            errors[source] = "the feed answered with no headlines"
        rows.extend([r for r in got if is_crypto_news(r["title"])][:PER_SOURCE])
    rows.sort(key=lambda r: -r["epoch"])
    seen, out = set(), []
    for r in rows:
        k = re.sub(r"[^a-z0-9]+", " ", r["title"].lower()).strip()
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    return out[:KEEP]


#: Symbols that are also everyday words (or too short to mean a coin on their own): matched by name only.
_WORD_SYMBOLS = frozenset({
    "ONE", "NEAR", "GAS", "SAND", "MANA", "FLOW", "RUNE", "ROSE", "CAKE", "MOVE", "JUP", "PEPE", "WIF", "SUN",
    "HOT", "ARB", "OP", "S", "IP", "AI", "TAO", "BEAM", "CORE", "GT", "HT", "OM", "PI", "XO", "MEW", "TRUMP", "W",
    "BOME", "ME", "ID", "API", "SAFE", "ZRO", "IO", "BLUR", "MAGIC", "ACE", "ATH", "KAS", "SEI", "SUI", "DOG",
    "LINK", "UNI", "DOT", "ICP", "ETC", "FET", "CRO", "ENS", "APE", "FTM", "HNT", "XDC", "BSV", "QNT", "LDO",
    "IMX", "INJ", "STX", "TIA", "VET", "XLM", "XMR", "XTZ", "EGLD", "ALGO", "ATOM", "AAVE", "FIL", "GRT", "HBAR",
})


def tag_coins(headlines: list, coins: list, top: int = 100) -> None:
    """Add `coins` (ids) to each headline that names one of the top coins: by its name, or by its ticker in capitals
    where the ticker is not also a word. Bitcoin's and Ether's other names count. In place."""
    pats = []
    for c in coins[:top]:
        names = {c.get("name") or ""}
        sym = str(c.get("sym") or "").upper()
        if c.get("id") == "bitcoin":
            names.add("BTC")
        if c.get("id") == "ethereum":
            names |= {"Ether", "ETH"}
        terms = [re.escape(n) for n in names if len(n) >= 3]
        if len(sym) >= 3 and sym not in _WORD_SYMBOLS:
            terms.append(re.escape(sym))
        if terms:
            pats.append((c["id"], re.compile(r"(?<![A-Za-z0-9$])\$?(?:" + "|".join(terms) + r")(?![A-Za-z0-9])")))
    for h in headlines:
        title = h.get("title") or ""
        h["coins"] = [cid for cid, pat in pats if pat.search(title)][:4]
