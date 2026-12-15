/* THE CRYPTO PAGE (2026-12-15), loaded the first time it opens (app.js renderCrypto), as Rocket Radar is. A classic
   script like app.js: it shares the page's globals (escapeHtml, escapeAttr, icon, paidFetch, boardFetch, state …),
   and its `renderCrypto` replaces app.js's loader of the same name.

   The owner: "something kind of like how Coinbase looks, where you can go through and see the top coins at the
   market and look at cap space ... crypto news ... indicators and shit on the charts automatically there, so users
   can go look and have a general idea of where a coin might be heading and what direction".

   Three screens in one room: the market (the top 100 coins, sortable and searchable, with the whole market's
   totals and the Fear & Greed Index), one coin (its chart with the indicators drawn on it, its numbers, the
   direction read and its record, its headlines), and the news. The data is crypto_build.py's: web/data/crypto.json
   and web/data/crypto/<coin>.json.

   The indicator functions below (cxSma … cxAtr) are engine/cryptoread.py's, step for step, so the lines on the chart
   are the numbers the read was taken on; tests/test_the_crypto_page_reads_the_charts_honestly.py runs both on the
   same candles and holds them to nine significant figures.

   Names, symbols and headlines are other people's strings: everything from the feeds goes through escapeHtml, and a
   link is drawn only when it is https. */

/* ---------- the indicators (mirrors engine/cryptoread.py) ---------- */
function cxSma(xs, n) {
  const out = new Array(xs.length).fill(null);
  let total = 0;
  for (let i = 0; i < xs.length; i++) {
    total += xs[i];
    if (i >= n) total -= xs[i - n];
    if (i >= n - 1) out[i] = total / n;
  }
  return out;
}

function cxEma(xs, n, start = 0) {
  const out = new Array(xs.length).fill(null);
  if (xs.length - start < n) return out;
  const k = 2 / (n + 1);
  let seed = 0;
  for (let i = start; i < start + n; i++) seed += xs[i];
  let e = seed / n;
  out[start + n - 1] = e;
  for (let i = start + n; i < xs.length; i++) {
    e = (xs[i] - e) * k + e;
    out[i] = e;
  }
  return out;
}

function cxRsiOf(gain, loss) {
  if (loss === 0) return gain > 0 ? 100 : 50;
  return 100 - 100 / (1 + gain / loss);
}

function cxRsi(xs, n = 14) {
  const out = new Array(xs.length).fill(null);
  if (xs.length <= n) return out;
  let gain = 0, loss = 0;
  for (let i = 1; i <= n; i++) {
    const d = xs[i] - xs[i - 1];
    if (d > 0) gain += d; else loss -= d;
  }
  gain /= n;
  loss /= n;
  out[n] = cxRsiOf(gain, loss);
  for (let i = n + 1; i < xs.length; i++) {
    const d = xs[i] - xs[i - 1];
    gain = (gain * (n - 1) + (d > 0 ? d : 0)) / n;
    loss = (loss * (n - 1) + (d < 0 ? -d : 0)) / n;
    out[i] = cxRsiOf(gain, loss);
  }
  return out;
}

function cxMacd(xs, fast = 12, slow = 26, signal = 9) {
  const ef = cxEma(xs, fast), es = cxEma(xs, slow);
  const line = ef.map((a, i) => (a == null || es[i] == null ? null : a - es[i]));
  let first = line.findIndex((v) => v != null);
  if (first < 0) first = line.length;
  const sig = cxEma(line.map((v) => (v == null ? 0 : v)), signal, first);
  const hist = line.map((a, i) => (a == null || sig[i] == null ? null : a - sig[i]));
  return { line, signal: sig, hist };
}

function cxBollinger(xs, n = 20, k = 2) {
  const mid = cxSma(xs, n);
  const up = new Array(xs.length).fill(null), lo = new Array(xs.length).fill(null);
  for (let i = n - 1; i < xs.length; i++) {
    const m = mid[i];
    let v = 0;
    for (let j = i - n + 1; j <= i; j++) v += (xs[j] - m) * (xs[j] - m);
    const sd = Math.sqrt(v / n);
    up[i] = m + k * sd;
    lo[i] = m - k * sd;
  }
  return { mid, up, lo };
}

function cxAtr(highs, lows, closes, n = 14) {
  const out = new Array(closes.length).fill(null);
  if (closes.length <= n || highs.some((v) => v == null) || lows.some((v) => v == null)) return out;
  const trs = [null];
  for (let i = 1; i < closes.length; i++) {
    const h = highs[i], l = lows[i], pc = closes[i - 1];
    trs.push(Math.max(h - l, Math.abs(h - pc), Math.abs(l - pc)));
  }
  let a = 0;
  for (let i = 1; i <= n; i++) a += trs[i];
  a /= n;
  out[n] = a;
  for (let i = n + 1; i < closes.length; i++) {
    a = (a * (n - 1) + trs[i]) / n;
    out[i] = a;
  }
  return out;
}

/* ---------- formatting ---------- */
function cxEsc(s) { return escapeHtml(String(s == null ? "" : s)); }

/* A price the way an exchange writes it: cents above a dollar, four places under it, and a coin worth a millionth
   of a cent gets its zeros counted rather than a string of them. */
function cxUsd(v) {
  if (v == null || !isFinite(v)) return "—";
  const a = Math.abs(v);
  if (a >= 1) return (v < 0 ? "-$" : "$") + a.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  if (a >= 0.01) return "$" + v.toFixed(4);
  if (a === 0) return "$0.00";
  const zeros = Math.floor(-Math.log10(a));
  const digits = Math.round(a * Math.pow(10, zeros + 3));
  return zeros > 5 ? `$0.0<sub>${zeros}</sub>${String(digits).replace(/0+$/, "") || "0"}`
    : "$" + a.toFixed(zeros + 3).replace(/0+$/, "");
}

function cxBig(v, dollar = true) {
  if (v == null || !isFinite(v)) return "—";
  const a = Math.abs(v), p = dollar ? "$" : "";
  if (a >= 1e12) return `${p}${(v / 1e12).toFixed(2)}T`;
  if (a >= 1e9) return `${p}${(v / 1e9).toFixed(2)}B`;
  if (a >= 1e6) return `${p}${(v / 1e6).toFixed(2)}M`;
  if (a >= 1e3) return `${p}${(v / 1e3).toFixed(1)}K`;
  return `${p}${v.toFixed(dollar ? 2 : 0)}`;
}

/* A big number the way the exchange's list writes it: three figures and the unit — $378B, $15.1B, $828M. */
function cxShort(v) {
  if (v == null || !isFinite(v)) return "—";
  const a = Math.abs(v);
  const unit = a >= 1e12 ? [1e12, "T"] : a >= 1e9 ? [1e9, "B"] : a >= 1e6 ? [1e6, "M"] : a >= 1e3 ? [1e3, "K"] : [1, ""];
  const n = v / unit[0];
  const digits = Math.abs(n) >= 100 ? 0 : Math.abs(n) >= 10 ? 1 : 2;
  return `$${n.toFixed(digits)}${unit[1]}`;
}

function cxPct(v, digits = 2) {
  if (v == null || !isFinite(v)) return `<span class="cx-flat">—</span>`;
  const cls = v > 0 ? "cx-up" : v < 0 ? "cx-down" : "cx-flat";
  // The exchanges' own arrows (the owner's Coinbase screenshot, 15 December): a slant up, a slant down.
  const arrow = v > 0 ? "↗" : v < 0 ? "↘" : "";
  return `<span class="${cls}">${arrow ? `<i class="cx-arrow" aria-hidden="true">${arrow}</i>` : ""}${Math.abs(v).toFixed(digits)}%</span>`;
}

function cxAgo(epoch) {
  if (!epoch) return "";
  const s = Math.max(0, Date.now() / 1000 - epoch);
  if (s < 90) return "just now";
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  return `${Math.round(s / 86400)} d ago`;
}

function cxDay(epoch) {
  return new Date(epoch * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

function cxSafeLink(u) { return /^https:\/\/[^\s"'<>]+$/.test(String(u || "")) ? String(u) : ""; }

function cxIcon(c, size = 28) {
  const letter = cxEsc(String(c.sym || c.name || "?").slice(0, 1));
  const img = c.img && /^https:\/\/(coin-images|assets)\.coingecko\.com\//.test(c.img)
    ? `<img src="${escapeAttr(c.img)}" alt="" width="${size}" height="${size}" loading="lazy" decoding="async" referrerpolicy="no-referrer">` : "";
  return `<span class="cx-ico" style="--cx-ico:${size}px" aria-hidden="true"><span>${letter}</span>${img}</span>`;
}

/* The seven-day line beside each coin: drawn here, no library, green or red by where the week ended. */
function cxSpark(pts, w = 120, h = 36) {
  const ys = (pts || []).filter((v) => v != null && isFinite(v));
  if (ys.length < 2) return `<span class="cx-spark-none">—</span>`;
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const sx = (i) => (i / (ys.length - 1)) * (w - 2) + 1;
  const sy = (v) => (hi === lo ? h / 2 : h - 2 - ((v - lo) / (hi - lo)) * (h - 4));
  const d = ys.map((v, i) => `${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join(" ");
  const up = ys[ys.length - 1] >= ys[0];
  return `<svg class="cx-spark ${up ? "cx-spark-up" : "cx-spark-down"}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none"
    role="img" aria-label="price over the last seven days, ${up ? "up" : "down"}"><polyline points="${d}" fill="none"
    stroke-width="1.6" vector-effect="non-scaling-stroke"/></svg>`;
}

/* ---------- state ----------
   One object for the room, kept across visits in this tab:
     board  — the last crypto.json read (the members' copy when signed in: `reads` filled; the public copy otherwise);
     file   — each coin's chart file, kept ten minutes so flipping between ranges and indicators never refetches;
     tab    — which list the market shows (all, gainers, losers, trending, watchlist);
     sort   — the column the full list is ordered by, and which way;
     q      — the search box, so a refresh redraws the same rows;
     range  — the chart's span, 3M by default: long enough for the 50-day line to mean something, short enough
              that a day's candle is wider than a hair on a phone;
     ind    — which indicators are drawn: the averages, volume and RSI on, Bollinger and MACD a tap away;
     chart  — the live ECharts instance, disposed before the next one is drawn so a resize never moves a dead chart.
   The watchlist lives in this browser only (localStorage): it is a reader's convenience, not an account record. */
const CX_WATCH_KEY = "qb_crypto_watch";
const CX = {
  board: null, file: {}, tab: "all", sort: { key: "rank", dir: 1 }, q: "", range: "3M",
  ind: { ma: true, bb: false, vol: true, rsi: true, macd: false, calls: true }, chart: null, polled: 0,
};

function cxWatch() {
  try { return new Set(JSON.parse(localStorage.getItem(CX_WATCH_KEY) || "[]")); } catch (e) { return new Set(); }
}

function cxToggleWatch(id) {
  const w = cxWatch();
  if (w.has(id)) w.delete(id); else w.add(id);
  try { localStorage.setItem(CX_WATCH_KEY, JSON.stringify([...w].slice(0, 200))); } catch (e) {}
  return w.has(id);
}

/* ---------- the room ---------- */
async function renderCrypto() {
  const host = document.getElementById("crypto-body");
  if (!host) return;
  const got = await fetchJSON(() => paidFetch("crypto.json"), "crypto");
  const d = got.data;
  if (!d && got.failed) {
    setStandaloneSource("CoinGecko · Coinbase", "Crypto", false);
    host.innerHTML = cxNavHTML() + outageHTML("the crypto market board", "crypto");
    return;
  }
  if (!d || !(d.coins || []).length) {
    host.innerHTML = cxNavHTML() + `
      <div class="empty-slate"><div class="es-icon">${icon("signal", 30)}</div>
      <div class="es-title">No market data yet</div>
      <div class="es-sub">The site reads the top coins from CoinGecko every five minutes. If this stays empty,
      CoinGecko is turning the site away for now, and the page fills again when it answers.</div></div>`;
    return;
  }
  CX.board = d;
  setStandaloneSource(`Prices: ${d.list_source || "CoinGecko"} · candles: ${(d.attribution && d.attribution.candles || []).join(", ") || "—"}`,
                      `Crypto · ${cxAgo(d.updated)}`);
  const coin = state.cryptoCoin ? (d.coins || []).find((c) => c.id === state.cryptoCoin) : null;
  if (state.cryptoCoin && coin) {
    host.innerHTML = cxNavHTML("markets") + cxCoinHTML(d, coin);
    cxWireCoin(host, d, coin);
    cxLoadCoin(host, coin);
  } else if (state.cryptoTab === "news") {
    host.innerHTML = cxNavHTML("news") + cxNewsHTML(d.news || [], "The crypto press, newest first");
  } else {
    if (state.cryptoCoin && !coin) state.cryptoCoin = "";
    host.innerHTML = cxNavHTML("markets") + cxMarketHTML(d);
    cxWireMarket(host);
  }
  cxPoll();
}

function cxNavHTML(on = "markets") {
  const tab = (key, label, href) => `<a class="cx-tab${on === key ? " on" : ""}" href="${href}"
    ${on === key ? 'aria-current="page"' : ""}>${label}</a>`;
  return `<nav class="cx-tabs" aria-label="Crypto">
    ${tab("markets", "Markets", "#crypto")}${tab("news", "News", "#crypto/news")}
    <a class="cx-tab cx-tab-out" href="#memes">Rocket Radar <span aria-hidden="true">→</span></a></nav>`;
}

/* Every five minutes while the page is on screen: the list moves, a coin's page keeps its chart. The build itself
   runs every five minutes, so polling faster would only fetch the same file again. On a coin's page only the price
   line is touched — redrawing the chart under a reader who is reading it, or has zoomed into it, would throw away
   what they were looking at. A hidden tab polls nothing. */
function cxPoll() {
  if (CX.polled) return;
  CX.polled = setInterval(async () => {
    if (state.view !== "crypto" || document.hidden) return;
    if (state.cryptoCoin) {
      const got = await fetchJSON(() => paidFetch("crypto.json"), "crypto");
      if (!got.data) return;
      CX.board = got.data;
      const c = (got.data.coins || []).find((x) => x.id === state.cryptoCoin);
      const el = document.querySelector(".cx-coin-price");
      if (c && el) el.innerHTML = `${cxUsd(c.price)} ${cxPct(c.chg_24h)}`;
      return;
    }
    const y = window.scrollY, q = CX.q;
    await renderCrypto();
    CX.q = q;
    window.scrollTo(0, y);
  }, 300000);
}

/* ---------- the market ---------- */
function cxMarketHTML(d) {
  const g = d.global || {};
  const fng = (d.fng || []).slice(-1)[0];
  const stats = [
    ["Crypto market cap", `${cxBig(g.mcap)} ${cxPct(g.mcap_chg_24h)}`],
    ["24h volume", cxBig(g.vol)],
    ["Bitcoin dominance", g.btc_dom != null ? `${g.btc_dom.toFixed(1)}%` : "—"],
    ["Ethereum dominance", g.eth_dom != null ? `${g.eth_dom.toFixed(1)}%` : "—"],
  ];
  const tiles = stats.map(([k, v]) => `<div class="cx-stat"><span class="cx-stat-k">${k}</span>
    <span class="cx-stat-v">${v}</span></div>`).join("");
  const fngTile = fng ? `<div class="cx-stat cx-fng" title="Alternative.me’s Crypto Fear &amp; Greed Index: 0 is extreme fear, 100 extreme greed, from volatility, momentum, social posts and Bitcoin's dominance">
      <span class="cx-stat-k">Fear &amp; Greed</span>
      <span class="cx-stat-v">${cxGauge(fng.value)} <b>${fng.value}</b> <span class="cx-fng-l">${cxEsc(fng.label)}</span></span></div>` : "";
  const rec = cxRecordLine(d.read_record);
  return `
    <div class="cx-hero">
      <h2 class="cx-title">Crypto market</h2>
      <div class="cx-stats">${tiles}${fngTile}</div>
    </div>
    ${cxStripHTML("Today’s most traded", cxMostTraded(d))}
    ${cxStripHTML("Top movers", cxTopMovers(d))}
    <div class="cx-bar">
      <div class="cx-filters" role="tablist" aria-label="Which coins">
        ${[["all", "All coins"], ["heatmap", "Heatmap"], ["signals", "Signals"], ["gainers", "Top gainers"], ["losers", "Top losers"],
           ["trending", "Trending"], ["watch", "Watchlist"]]
          .map(([k, l]) => `<button type="button" class="cx-filter${CX.tab === k ? " on" : ""}" data-cx-tab="${k}" role="tab"
            aria-selected="${CX.tab === k}">${l}</button>`).join("")}
      </div>
      <label class="cx-search"${CX.tab === "heatmap" || CX.tab === "signals" ? " hidden" : ""}>${icon("search", 14)}<input type="search" placeholder="Search coins" aria-label="Search coins"
        value="${escapeAttr(CX.q)}" data-cx-q autocomplete="off" spellcheck="false"></label>
    </div>
    <div class="cx-table-wrap" data-cx-table>${cxListHTML(d)}</div>
    ${rec ? `<div class="cx-record-line">${rec}</div>` : ""}
    ${cxNewsHTML((d.news || []).slice(0, 8), "Latest headlines", true)}
    ${cxFootHTML(d)}`;
}

/* The rows a list shows. Gainers and losers are the top 25 either way over the day, real coins only: a dollar coin
   that slipped a tenth of a cent is not a loser, and a wrapped coin is its underlying coin twice. Trending is
   CoinGecko's own list of what is being searched for; a trending coin outside the top 100 is shown from what that
   list says about it and has no page of its own here (the build keeps chart files for the top 100 only). Search
   matches the name anywhere and the ticker from its start, so "eth" finds Ethereum and not every coin with "eth"
   in its ticker's middle. */
function cxRows(d) {
  let rows = (d.coins || []).slice();
  const q = CX.q.trim().toLowerCase();
  if (CX.tab === "gainers") rows = rows.filter((c) => c.kind === "coin" && c.chg_24h != null).sort((a, b) => b.chg_24h - a.chg_24h).slice(0, 25);
  else if (CX.tab === "losers") rows = rows.filter((c) => c.kind === "coin" && c.chg_24h != null).sort((a, b) => a.chg_24h - b.chg_24h).slice(0, 25);
  else if (CX.tab === "watch") { const w = cxWatch(); rows = rows.filter((c) => w.has(c.id)); }
  else if (CX.tab === "trending") {
    const by = new Map(rows.map((c) => [c.id, c]));
    rows = (d.trending || []).map((t) => by.get(t.id) || Object.assign({ kind: "coin", spark: [], trendingOnly: true }, t));
  }
  if (q) rows = rows.filter((c) => (c.name || "").toLowerCase().includes(q) || (c.sym || "").toLowerCase().startsWith(q));
  if (CX.tab === "all" || CX.tab === "watch") {
    const { key, dir } = CX.sort;
    rows.sort((a, b) => {
      const x = a[key], y = b[key];
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      return (typeof x === "string" ? x.localeCompare(y) : x - y) * dir;
    });
  }
  return rows;
}

function cxTableHTML(d) {
  const rows = cxRows(d);
  const w = cxWatch();
  if (!rows.length) {
    const why = CX.tab === "watch" ? "Star a coin to keep it here (on this device)." :
      CX.q ? `No coin in the top 100 matches “${cxEsc(CX.q)}”.` : "Nothing to show right now.";
    return `<div class="cx-empty">${why}</div>`;
  }
  const th = (key, label, cls = "") => {
    const on = CX.sort.key === key;
    const sortable = CX.tab === "all" || CX.tab === "watch";
    return `<th class="${cls}" scope="col"${on ? ` aria-sort="${CX.sort.dir > 0 ? "ascending" : "descending"}"` : ""}>${sortable
      ? `<button type="button" class="cx-sort${on ? " on" : ""}" data-cx-sort="${key}">${label}${on ? (CX.sort.dir > 0 ? " ↑" : " ↓") : ""}</button>` : label}</th>`;
  };
  const body = rows.map((c) => {
    const kind = c.kind === "stable" ? `<span class="cx-kind">Stablecoin</span>` : c.kind === "wrapped" ? `<span class="cx-kind">Wrapped</span>` : "";
    const href = c.trendingOnly ? "" : `#crypto/${encodeURIComponent(c.id)}`;
    const name = `${cxIcon(c)}<span class="cx-name"><b>${cxEsc(c.name)}</b><span class="cx-sym">${cxEsc(c.sym)}</span>${kind}</span>`;
    return `<tr class="cx-row${href ? "" : " cx-row-off"}"${href ? ` data-cx-go="${escapeAttr(c.id)}"` : ""}>
      <td class="cx-star-c"><button type="button" class="cx-star${w.has(c.id) ? " on" : ""}" data-cx-star="${escapeAttr(c.id)}"
        aria-pressed="${w.has(c.id)}" aria-label="${w.has(c.id) ? "Remove from" : "Add to"} watchlist: ${escapeAttr(c.name || "")}">★</button></td>
      <td class="cx-rank">${c.rank || ""}</td>
      <td class="cx-coin">${href ? `<a href="${href}" class="cx-coin-a">${name}</a>` : name}</td>
      <td class="cx-num cx-price">${cxUsd(c.price)}</td>
      <td class="cx-num cx-h1">${cxPct(c.chg_1h)}</td>
      <td class="cx-num cx-h24">${cxPct(c.chg_24h)}</td>
      <td class="cx-num cx-d7">${cxPct(c.chg_7d)}</td>
      <td class="cx-num cx-mcap">${cxBig(c.mcap)}</td>
      <td class="cx-num cx-vol">${cxBig(c.vol)}</td>
      <td class="cx-sparkc">${cxSpark(c.spark)}</td>
    </tr>`;
  }).join("");
  return `<table class="cx-table">
    <caption class="cx-sr">Top coins by market cap: price, change over an hour, a day and a week, market cap, a day’s volume</caption>
    <thead><tr><th class="cx-star-c" scope="col"><span class="cx-sr">Watchlist</span></th>${th("rank", "#", "cx-rank")}
      ${th("name", "Coin", "cx-coin")}${th("price", "Price", "cx-num cx-price")}${th("chg_1h", "1h", "cx-num cx-h1")}
      ${th("chg_24h", "24h", "cx-num cx-h24")}${th("chg_7d", "7d", "cx-num cx-d7")}${th("mcap", "Market cap", "cx-num cx-mcap")}
      ${th("vol", "Volume (24h)", "cx-num cx-vol")}<th class="cx-sparkc" scope="col">Last 7 days</th></tr></thead>
    <tbody>${body}</tbody></table>${cxPhoneListHTML(rows)}`;
}

/* THE STRIPS, the way the owner's screenshot of Coinbase's Crypto tab leads with them: a row of cards to swipe,
   each a coin's mark, its seven-day line, its name, its price and its day. "Today's most traded" is the day's
   volume; "Top movers" the biggest moves either way. Real coins only: a dollar coin is always among the most traded
   and never moves, and a wrapped coin is its underlying coin twice. */
function cxMostTraded(d) {
  return (d.coins || []).filter((c) => c.kind === "coin" && c.vol).sort((a, b) => b.vol - a.vol).slice(0, 10);
}

function cxTopMovers(d) {
  return (d.coins || []).filter((c) => c.kind === "coin" && c.chg_24h != null)
    .sort((a, b) => Math.abs(b.chg_24h) - Math.abs(a.chg_24h)).slice(0, 10);
}

function cxStripHTML(title, coins) {
  if (!coins.length) return "";
  return `<section class="cx-strip-sec" aria-label="${escapeAttr(title)}"><h3 class="cx-sec-title">${cxEsc(title)}</h3>
    <div class="cx-strip">${coins.map((c) => `<a class="cx-tcard" href="#crypto/${encodeURIComponent(c.id)}">
      ${cxIcon(c, 40)}${cxSpark(c.spark, 180, 46)}<span class="cx-tcard-n">${cxEsc(c.name)}</span>
      <span class="cx-tcard-p"><b>${cxUsd(c.price)}</b>${cxPct(c.chg_24h)}</span></a>`).join("")}</div></section>`;
}

/* A phone's list, the way Coinbase's reads: the coin's mark, its name with "market cap · volume" under it, and its
   price with its day on the right. The table's columns do not fit a phone; this is drawn beside the table and each
   screen shows one (crypto.css). The star lives on the coin's own page here. */
function cxPhoneListHTML(rows) {
  return `<ul class="cx-plist">${rows.map((c) => {
    const sub = [c.mcap ? `${cxShort(c.mcap)} mcap` : "", c.vol ? `${cxShort(c.vol)} vol` : ""].filter(Boolean).join(" · ");
    const name = `${cxIcon(c, 40)}<span class="cx-prow-l"><b>${cxEsc(c.name)}</b><span>${sub || cxEsc(c.sym)}</span></span>
      <span class="cx-prow-r"><b>${cxUsd(c.price)}</b>${cxPct(c.chg_24h)}</span>`;
    return `<li>${c.trendingOnly ? `<div class="cx-prow">${name}</div>`
      : `<a class="cx-prow" href="#crypto/${encodeURIComponent(c.id)}">${name}</a>`}</li>`;
  }).join("")}</ul>`;
}

/* What the list area shows for the chosen tab: the table, the heatmap's frame, or the members' signals. */
function cxListHTML(d) {
  if (CX.tab === "heatmap") {
    return `<div class="cx-heat" data-cx-heat role="img" aria-label="The top coins as tiles sized by market cap and coloured by the day's move"></div>
      <p class="cx-note cx-heat-note">Each tile is a coin, sized by its market cap (by its square root, so the smaller
      coins stay readable) and coloured by its move over 24 hours,
      green up and red down, deepest at 8% or more. Dollar coins and wrapped coins are left off: they would be the
      biggest tiles and never move. Tap a tile for the coin.</p>`;
  }
  if (CX.tab === "signals") return cxSignalsHTML(d);
  return cxTableHTML(d);
}

/* THE HEATMAP: the market at a glance, the way the exchanges' own heatmaps draw it — area for size, colour for the
   day. Drawn with the chart library when it loads, and as a plain grid of the same tiles when it does not. */
function cxHeatColor(v, up, down, flat) {
  const t = Math.max(-1, Math.min(1, (v || 0) / 8));
  const hex = (c) => { const m = /^#?([0-9a-f]{6})$/i.exec(String(c).trim()); return m ? parseInt(m[1], 16) : 0x777777; };
  const mix = (a, b, k) => {
    const A = hex(a), B = hex(b);
    const ch = (sh) => Math.round(((A >> sh) & 255) * (1 - k) + ((B >> sh) & 255) * k);
    return `rgb(${ch(16)},${ch(8)},${ch(0)})`;
  };
  return t >= 0 ? mix(flat, up, Math.sqrt(t)) : mix(flat, down, Math.sqrt(-t));
}

async function cxDrawHeatmap(el, d) {
  if (!el) return;
  const coins = (d.coins || []).filter((c) => c.kind === "coin" && c.mcap);
  const total = coins.reduce((a, c) => a + Math.sqrt(c.mcap), 0) || 1;
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const up = tok("--good", "#4ec577"), down = tok("--bad", "#fe7f7a"), flat = tok("--panel-3", "#2b2927");
  const ec = typeof loadECharts === "function" ? await loadECharts() : null;
  if (!ec || !el.isConnected) {
    el.innerHTML = `<div class="cx-heat-grid">${coins.slice(0, 60).map((c) => `<a href="#crypto/${encodeURIComponent(c.id)}"
      class="cx-heat-tile" style="background:${cxHeatColor(c.chg_24h, up, down, flat)}"><b>${cxEsc(c.sym)}</b>${cxPct(c.chg_24h, 1)}</a>`).join("")}</div>`;
    return;
  }
  if (CX.heat) { try { CX.heat.dispose(); } catch (e) {} }
  el.innerHTML = "";
  el.style.height = `${window.innerWidth < 640 ? 420 : 520}px`;
  CX.heat = ec.init(el, null, { renderer: "canvas" });
  if (!CX._resize) {
    CX._resize = true;
    window.addEventListener("resize", () => {
      for (const ch of [CX.chart, CX.heat]) { if (ch) { try { ch.resize(); } catch (e) {} } }
    });
  }
  CX.heat.setOption({
    animation: false,
    tooltip: { confine: true, backgroundColor: tok("--panel-2", "#22201d"), borderColor: tok("--border", "#252321"),
      textStyle: { color: tok("--text", "#e6dccb"), fontSize: 12 },
      formatter: (p) => { const c = p.data && p.data.coin; return c ? `<b>${escapeHtml(c.name)}</b> ${escapeHtml(c.sym)}<br>
        ${escapeHtml(cxBig(c.mcap))} market cap · ${c.chg_24h == null ? "—" : `${c.chg_24h > 0 ? "+" : ""}${c.chg_24h.toFixed(2)}%`} today` : ""; } },
    series: [{
      type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, width: "100%", height: "100%",
      top: 0, left: 0, right: 0, bottom: 0, squareRatio: 0.9,
      itemStyle: { borderColor: tok("--bg", "#0c0b0a"), borderWidth: 2, gapWidth: 2 },
      label: { show: true, color: "#fff", fontFamily: tok("--font-sans", "sans-serif"), fontWeight: 700, overflow: "truncate",
        formatter: (p) => { const c = p.data.coin; return `${c.sym}\n${c.chg_24h == null ? "" : `${c.chg_24h > 0 ? "+" : ""}${c.chg_24h.toFixed(1)}%`}`; } },
      upperLabel: { show: false },
      // Area by the square root of market cap: by cap itself Bitcoin takes over half the map and most of the top
      // hundred are slivers too thin to read. The order is the same either way; the note under the map says so.
      data: coins.map((c) => {
        const share = Math.sqrt(c.mcap) / total;
        return { name: c.sym, value: Math.sqrt(c.mcap), coin: c,
          label: { fontSize: Math.round(Math.max(10, Math.min(22, 9 + 60 * share))) },
          itemStyle: { color: cxHeatColor(c.chg_24h, up, down, flat) } };
      }),
    }],
  });
  CX.heat.on("click", (p) => { if (p.data && p.data.coin) location.hash = `#crypto/${encodeURIComponent(p.data.coin.id)}`; });
}

/* THE SIGNALS: the members' read, turned into a screener — the coins whose six signals all point one way, the fresh
   golden and death crosses, the coins that just crossed their 200-day average, and the stretched ones at either end
   of RSI. Every list is the same read the coin's own page gives, so a coin here says the same thing there. */
function cxSignalsHTML(d) {
  const reads = d.reads || {};
  const ids = Object.keys(reads);
  if (!ids.length) {
    if (d.locked && d.locked.reads) {
      return memberLockHTML("Signals", "A screener over our read on every coin: the strongest uptrends and downtrends, "
        + "fresh golden and death crosses, coins that just crossed their 200-day average, and the overbought and "
        + "oversold. Members only.");
    }
    return `<div class="cx-empty">No reads yet: they wait for two months of each coin's daily candles.</div>`;
  }
  const by = new Map((d.coins || []).map((c) => [c.id, c]));
  const pick = (test, order) => ids.map((id) => [by.get(id), reads[id]]).filter(([c, r]) => c && test(r, c))
    .sort(order).slice(0, 8);
  const byAgree = ([ca, a], [cb, b]) => (b.agree - a.agree) || ((cb.chg_30d || 0) - (ca.chg_30d || 0));
  const fresh = (k) => ([, a], [, b]) => (a[k] || 0) - (b[k] || 0);
  const groups = [
    ["Strongest uptrends", "five or six of the six signals point up", pick((r) => r.lean === "up" && r.strong, byAgree),
      (r) => `${r.agree} of ${r.of} up`],
    ["Strongest downtrends", "five or six of the six point down", pick((r) => r.lean === "down" && r.strong, byAgree),
      (r) => `${r.agree} of ${r.of} down`],
    ["Fresh golden crosses", "the 50-day average crossed above the 200-day in the last two weeks",
      pick((r) => r.golden === true && r.days_cross <= 14, fresh("days_cross")), (r) => cxCrossAgo(r.days_cross)],
    ["Fresh death crosses", "the 50-day crossed below the 200-day in the last two weeks",
      pick((r) => r.golden === false && r.days_cross <= 14, fresh("days_cross")), (r) => cxCrossAgo(r.days_cross)],
    ["Back above the 200-day", "the price crossed above its 200-day average this week",
      pick((r) => r.above_200 === true && r.days_200 <= 7, fresh("days_200")), (r) => cxCrossAgo(r.days_200)],
    ["Fell below the 200-day", "the price crossed below its 200-day average this week",
      pick((r) => r.above_200 === false && r.days_200 <= 7, fresh("days_200")), (r) => cxCrossAgo(r.days_200)],
    ["Oversold", "RSI at 30 or under: a fall stretched far, where bounces are common",
      pick((r) => r.rsi != null && r.rsi <= 30, ([, a], [, b]) => a.rsi - b.rsi), (r) => `RSI ${Math.round(r.rsi)}`],
    ["Overbought", "RSI at 70 or over: a rise stretched far, where pullbacks are common",
      pick((r) => r.rsi != null && r.rsi >= 70, ([, a], [, b]) => b.rsi - a.rsi), (r) => `RSI ${Math.round(r.rsi)}`],
  ];
  const card = ([title, sub, rows, tag]) => `<div class="card cx-sig">
    <h3 class="cx-h3">${title}</h3><p class="cx-note cx-sig-sub">${sub}</p>
    ${rows.length ? `<ul class="cx-sig-list">${rows.map(([c, r]) => `<li><a href="#crypto/${encodeURIComponent(c.id)}" class="cx-sig-a">
      ${cxIcon(c, 22)}<span class="cx-sig-n"><b>${cxEsc(c.name)}</b> <span class="cx-sym">${cxEsc(c.sym)}</span></span>
      <span class="cx-sig-t">${cxEsc(tag(r))}</span><span class="cx-num">${cxPct(c.chg_24h, 1)}</span></a></li>`).join("")}</ul>`
      : `<p class="cx-note">None today.</p>`}</div>`;
  return `<div class="cx-sigs">${groups.map(card).join("")}</div>
    <p class="cx-note cx-sig-foot">From the daily close: the read is taken once a day, after midnight UTC. A screener
    finds where to look, not what to do.</p>`;
}

function cxCrossAgo(days) {
  if (days == null) return "";
  return days <= 1 ? "today" : `${days - 1} day${days === 2 ? "" : "s"} ago`;
}

/* One listener on the table rather than one per row: the table is redrawn on every sort, filter and search, and a
   hundred rows of listeners rebuilt on every keystroke is exactly the jank this site's speed tests exist to catch.
   The star and the sort buttons are real buttons (keyboard and screen readers reach them); a row's coin name is a
   real link, so a long-press or a middle-click opens the coin in a new tab the way a reader expects. */
function cxWireMarket(host) {
  const table = host.querySelector("[data-cx-table]");
  const redraw = () => {
    if (!table) return;
    table.innerHTML = cxListHTML(CX.board);
    if (CX.tab === "heatmap") cxDrawHeatmap(table.querySelector("[data-cx-heat]"), CX.board);
  };
  if (CX.tab === "heatmap") cxDrawHeatmap(table && table.querySelector("[data-cx-heat]"), CX.board);
  host.querySelectorAll("[data-cx-tab]").forEach((b) => b.addEventListener("click", () => {
    CX.tab = b.dataset.cxTab;
    const search = host.querySelector(".cx-search");
    if (search) search.hidden = CX.tab === "heatmap" || CX.tab === "signals";
    host.querySelectorAll("[data-cx-tab]").forEach((x) => {
      x.classList.toggle("on", x === b);
      x.setAttribute("aria-selected", String(x === b));
    });
    redraw();
  }));
  const q = host.querySelector("[data-cx-q]");
  if (q) q.addEventListener("input", () => { CX.q = q.value.slice(0, 40); redraw(); });
  if (table) table.addEventListener("click", (ev) => {
    const star = ev.target.closest("[data-cx-star]");
    if (star) {
      ev.preventDefault();
      ev.stopPropagation();
      const on = cxToggleWatch(star.dataset.cxStar);
      star.classList.toggle("on", on);
      star.setAttribute("aria-pressed", String(on));
      if (CX.tab === "watch") redraw();
      return;
    }
    const sort = ev.target.closest("[data-cx-sort]");
    if (sort) {
      const key = sort.dataset.cxSort;
      CX.sort = { key, dir: CX.sort.key === key ? -CX.sort.dir : (key === "rank" || key === "name" ? 1 : -1) };
      redraw();
      return;
    }
    if (ev.target.closest("a")) return;            // the link does its own work
    if (CX.tab === "heatmap" || CX.tab === "signals") return;
    const row = ev.target.closest("[data-cx-go]");
    if (row) location.hash = `#crypto/${encodeURIComponent(row.dataset.cxGo)}`;
  });
}

/* ---------- one coin ---------- */
function cxCoinHTML(d, c) {
  const w = cxWatch();
  const stat = (k, v, tip) => `<div class="cx-kv"${tip ? ` title="${escapeAttr(tip)}"` : ""}><span>${k}</span><b>${v}</b></div>`;
  const supplyOf = (v) => (v == null ? "—" : `${cxBig(v, false)} ${cxEsc(c.sym)}`);
  const range24 = c.low_24h != null && c.high_24h != null && c.high_24h > c.low_24h
    ? `<div class="cx-range" aria-label="today’s range"><span>${cxUsd(c.low_24h)}</span><span class="cx-range-bar"><i style="left:${Math.max(0, Math.min(100, (c.price - c.low_24h) / (c.high_24h - c.low_24h) * 100)).toFixed(1)}%"></i></span><span>${cxUsd(c.high_24h)}</span></div>` : "";
  const news = (d.news || []).filter((h) => (h.coins || []).includes(c.id));
  return `
    <div class="cx-coin-head">
      <a class="cx-back" href="#crypto"><span aria-hidden="true">←</span> All coins</a>
      <div class="cx-coin-id">${cxIcon(c, 40)}<div><h2 class="cx-coin-name">${cxEsc(c.name)} <span class="cx-sym">${cxEsc(c.sym)}</span></h2>
        <span class="cx-rank-chip">#${c.rank || "—"}</span>${c.kind !== "coin" ? `<span class="cx-kind">${c.kind === "stable" ? "Stablecoin" : "Wrapped"}</span>` : ""}</div>
        <button type="button" class="cx-star cx-star-big${w.has(c.id) ? " on" : ""}" data-cx-star="${escapeAttr(c.id)}" aria-pressed="${w.has(c.id)}"
          aria-label="Watchlist">★</button></div>
      <div class="cx-coin-price">${cxUsd(c.price)} ${cxPct(c.chg_24h)}</div>
      <div class="cx-coin-moves">${[["1h", c.chg_1h], ["24h", c.chg_24h], ["7d", c.chg_7d], ["30d", c.chg_30d], ["1y", c.chg_1y]]
        .map(([k, v]) => `<span><em>${k}</em> ${cxPct(v, 1)}</span>`).join("")}</div>
    </div>
    <div class="card cx-chart-card">
      <div class="cx-chart-bar">
        <div class="cx-ranges" role="group" aria-label="Chart range">${["1D", "1W", "1M", "3M", "1Y", "ALL"]
          .map((r) => `<button type="button" class="cx-rng${CX.range === r ? " on" : ""}" data-cx-range="${r}" aria-pressed="${CX.range === r}">${r}</button>`).join("")}</div>
        <div class="cx-inds" role="group" aria-label="Indicators">${[["ma", "MA 20·50·200"], ["bb", "Bollinger"], ["vol", "Volume"], ["rsi", "RSI"], ["macd", "MACD"]]
          .concat(cxCalls(d, c) ? [["calls", "Read’s calls"]] : [])
          .map(([k, l]) => `<button type="button" class="cx-ind${CX.ind[k] ? " on" : ""}" data-cx-ind="${k}" aria-pressed="${!!CX.ind[k]}">${l}</button>`).join("")}</div>
      </div>
      <div class="cx-chart" data-cx-chart><div class="cx-chart-wait">Loading the chart…</div></div>
      <div class="cx-chart-note" data-cx-chart-note></div>
    </div>
    <div class="cx-coin-grid">
      <div class="cx-read-slot" data-cx-read>${cxReadHTML(d, c)}</div>
      <div class="card cx-stats-card">
        <h3 class="cx-h3">Market</h3>
        ${range24}
        ${stat("Market cap", cxBig(c.mcap))}
        ${stat("Fully diluted value", cxBig(c.fdv), "What the coin would be worth at today’s price if every coin it will ever have were already out")}
        ${stat("Volume (24h)", cxBig(c.vol))}
        ${stat("Volume ÷ market cap", c.vol && c.mcap ? `${(c.vol / c.mcap * 100).toFixed(1)}%` : "—", "How much of the coin changed hands in a day; a high share is a busy market")}
        ${stat("Circulating supply", supplyOf(c.circ))}
        ${stat("Total supply", supplyOf(c.total))}
        ${stat("Max supply", c.max ? supplyOf(c.max) : "No cap")}
        ${stat("All-time high", c.ath != null ? `${cxUsd(c.ath)} <small>${cxPct(c.ath_chg, 1)}${c.ath_at ? ` · ${cxDay(c.ath_at)}` : ""}</small>` : "—")}
        ${stat("All-time low", c.atl != null ? `${cxUsd(c.atl)} <small>${cxPct(c.atl_chg, 0)}${c.atl_at ? ` · ${cxDay(c.atl_at)}` : ""}</small>` : "—")}
      </div>
    </div>
    ${cxNewsHTML(news, `Headlines about ${c.name}`, false, `No headline in the crypto press names ${c.name} right now.`)}
    ${cxFootHTML(d)}`;
}

/* The read's past weekly calls on this coin, when the members' copy carries them: [day, lean, move %, right]. */
function cxCalls(d, c) {
  const r = ((d && d.reads) || {})[c.id];
  return r && r.history && (r.history.calls || []).length ? r.history : null;
}

/* The direction read: members'. Free readers get what it is and its record — never the read itself. */
function cxReadHTML(d, c) {
  if (c.kind === "stable") return `<div class="card cx-read cx-read-none"><h3 class="cx-h3">Direction read</h3>
    <p>${cxEsc(c.name)} is built to hold a dollar, so there is no direction to read. Its chart is how well it held.</p></div>`;
  if (c.kind === "wrapped") {
    const base = c.wraps && (d.coins || []).find((x) => x.sym === c.wraps && x.kind === "coin");
    return `<div class="card cx-read cx-read-none"><h3 class="cx-h3">Direction read</h3>
      <p>${cxEsc(c.name)} follows ${base ? `<a href="#crypto/${encodeURIComponent(base.id)}">${cxEsc(base.name)}</a>` : "the coin it wraps"}
      — its direction is that coin’s, and so is its read.</p></div>`;
  }
  const r = (d.reads || {})[c.id];
  const recLine = cxRecordLine(d.read_record);
  if (!r) {
    const held = d.locked && d.locked.reads;
    if (held) {
      return memberLockHTML("The direction read",
        "Six chart signals on every coin — trend, crosses, momentum, RSI, the month — how many agree and why, "
        + "the likely range for the week ahead and the levels the price last turned at. Members only.")
        + (recLine ? `<div class="cx-record-line">${recLine}</div>` : "");
    }
    return `<div class="card cx-read cx-read-none"><h3 class="cx-h3">Direction read</h3>
      <p>Not enough daily history yet to read ${cxEsc(c.name)}: the read waits for two months of candles.</p></div>`;
  }
  const tone = r.lean === "up" ? "up" : r.lean === "down" ? "down" : "mixed";
  const arrow = r.lean === "up" ? "▲" : r.lean === "down" ? "▼" : "◆";
  const reasons = (r.reasons || []).map((x) => `<li class="${x.up ? "cx-up" : "cx-down"}"><span aria-hidden="true">${x.up ? "▲" : "▼"}</span>
    <span>${cxEsc(x.text)}</span><span class="cx-sr">${x.up ? "(points up)" : "(points down)"}</span></li>`).join("");
  const lv = r.levels || {};
  const levels = [["30-day high", lv.high_30], ["30-day low", lv.low_30], ["90-day high", lv.high_90], ["90-day low", lv.low_90]]
    .filter(([, v]) => v != null).map(([k, v]) => `<div class="cx-kv"><span>${k}</span><b>${cxUsd(v)}</b></div>`).join("");
  return `<div class="card cx-read cx-read-${tone}">
    <h3 class="cx-h3">Direction read <span class="cx-asof">as of the ${cxDay(r.as_of)} close</span></h3>
    <div class="cx-read-head"><span class="cx-read-arrow" aria-hidden="true">${arrow}</span>
      <div><b class="cx-read-label">${cxEsc(r.label)}</b><span class="cx-read-sub">${r.agree} of ${r.of} signals point ${r.lean === "down" ? "down" : r.lean === "up" ? "up" : "each way"}</span></div></div>
    <ul class="cx-reasons">${reasons}</ul>
    ${r.caution ? `<p class="cx-caution">${icon("warn", 13)} ${cxEsc(r.caution)}</p>` : ""}
    ${r.band7 ? `<div class="cx-band"><span>A typical week from here</span><b>${cxUsd(r.band7[0])} – ${cxUsd(r.band7[1])}</b>
      <small>one standard deviation of the last 30 days’ moves, stretched over seven days — about two weeks in three land inside it</small></div>` : ""}
    ${levels ? `<div class="cx-levels">${levels}</div>` : ""}
    ${r.history && r.history.n ? `<p class="cx-coin-rec"><b>On ${cxEsc(c.name)}:</b> the price went the read’s way in
      ${r.history.right} of ${r.history.n} weekly calls (${(r.history.right / r.history.n * 100).toFixed(0)}%) — the last
      ${(r.history.calls || []).length} are marked on the chart, green where the week went its way.</p>` : ""}
    ${r.short_history ? `<p class="cx-note">Less than 200 days of candles: the 200-day signals are left out.</p>` : ""}
    ${recLine ? `<div class="cx-record-line">${recLine}</div>` : ""}
    <p class="cx-note">A summary of the chart, not advice: these signals describe where the price has been.</p>
  </div>`;
}

/* The read's own record, in one sentence, with what it is measured against. */
function cxRecordLine(rec) {
  if (!rec || !rec.calls) return "";
  // pct() is the shared one-decimal percent from app.js.
  const verdict = {
    beats_fixed_guess: "better than that guess, by more than the noise",
    within_noise: "inside the noise of that guess — treat it as a summary of the chart, not a forecast",
    trails_fixed_guess: "worse than that guess — treat it as a summary of the chart, not a forecast",
    too_few_weeks: "too few weeks yet to tell it from that guess",
  }[rec.verdict] || "";
  const band = rec.band_held != null ? ` The week-ahead range held the price ${pct(rec.band_held)} of the time (aim: about 68%).` : "";
  return `<b>The read’s record:</b> on ${rec.calls.toLocaleString("en-US")} weekly calls across ${rec.coins} coins
    and ${rec.weeks} weeks, the price went the read’s way over the next ${rec.horizon_days} days ${pct(rec.hit_rate)}
    of the time; always guessing “${cxEsc(rec.fixed_guess)}” was right ${pct(rec.fixed_rate)} — ${verdict}.${band}
    <span class="cx-note">Measured on today’s top coins, which flatters “up” calls; the guess it is compared with
    is flattered the same way.</span>`;
}

function cxWireCoin(host, d, c) {
  host.querySelectorAll("[data-cx-range]").forEach((b) => b.addEventListener("click", () => {
    CX.range = b.dataset.cxRange;
    host.querySelectorAll("[data-cx-range]").forEach((x) => {
      x.classList.toggle("on", x === b);
      x.setAttribute("aria-pressed", String(x === b));
    });
    cxDraw(host, c);
  }));
  host.querySelectorAll("[data-cx-ind]").forEach((b) => b.addEventListener("click", () => {
    const k = b.dataset.cxInd;
    CX.ind[k] = !CX.ind[k];
    b.classList.toggle("on", CX.ind[k]);
    b.setAttribute("aria-pressed", String(CX.ind[k]));
    cxDraw(host, c);
  }));
  const star = host.querySelector(".cx-coin-head [data-cx-star]");
  if (star) star.addEventListener("click", () => {
    const on = cxToggleWatch(c.id);
    star.classList.toggle("on", on);
    star.setAttribute("aria-pressed", String(on));
  });
}

/* A coin's chart file is fetched when its page opens and kept ten minutes: the build rewrites a coin's file at most
   about once an hour, so asking more often only costs the reader's data. A coin with no candles yet (the build
   fills a few coins a run, stalest first) says so instead of drawing an empty frame. */
async function cxLoadCoin(host, c) {
  if (!c.chart) {
    const box = host.querySelector("[data-cx-chart]");
    if (box) box.innerHTML = `<div class="cx-chart-wait">No daily candles for ${cxEsc(c.name)} yet: the site asks for a few coins’ candles each run, so this fills within the hour.</div>`;
    cxDraw(host, c);
    return;
  }
  if (!CX.file[c.id] || Date.now() - CX.file[c.id].at > 600000) {
    try {
      const res = await boardFetch(`data/crypto/${encodeURIComponent(c.id)}.json`, { cache: "no-cache" });
      if (res.ok) CX.file[c.id] = { at: Date.now(), doc: await res.json() };
    } catch (e) { /* the chart says so below */ }
  }
  if (state.cryptoCoin !== c.id) return;            // the reader moved on while it loaded
  cxDraw(host, c);
}

/* The series a range shows: daily candles for a month and up (indicators worked out over the whole history first,
   so a 200-day line starts where it should), the hourly seven-day line for a day or a week. */
function cxSeries(doc, c, range) {
  if (range === "1D" || range === "1W") {
    const pts = (doc && doc.spark7 && doc.spark7.length ? doc.spark7 : c.spark) || [];
    const end = (doc && doc.spark_end) || c.updated || Math.floor(Date.now() / 1000);
    const step = pts.length > 1 ? (7 * 86400) / (pts.length - 1) : 3600;
    let t = pts.map((_, i) => end - (pts.length - 1 - i) * step);
    let v = pts.slice();
    if (range === "1D") {
      const from = t.findIndex((x) => x >= end - 86400);
      t = t.slice(Math.max(0, from));
      v = v.slice(Math.max(0, from));
    }
    return { hourly: true, t, close: v };
  }
  const daily = (doc && doc.daily) || [];
  const t = daily.map((r) => r[0]), close = daily.map((r) => r[4]);
  const n = { "1M": 30, "3M": 90, "1Y": 365, ALL: daily.length }[range] || 90;
  return { hourly: false, daily, t, close, from: Math.max(0, daily.length - n), ohlc: !!(doc && doc.ohlc) };
}

async function cxDraw(host, c) {
  const box = host.querySelector("[data-cx-chart]");
  const note = host.querySelector("[data-cx-chart-note]");
  if (!box) return;
  const doc = CX.file[c.id] && CX.file[c.id].doc;
  const s = cxSeries(doc, c, CX.range);
  const hist = cxCalls(CX.board, c);
  s.calls = hist ? hist.calls : null;
  if ((s.close || []).length < 2) {
    if (s.hourly || !c.chart) {
      box.innerHTML = `<div class="cx-chart-wait">No price line for this range yet.</div>`;
      return;
    }
    box.innerHTML = `<div class="cx-chart-wait">The chart did not load — it is tried again when the page next opens.</div>`;
    return;
  }
  const src = doc && doc.source ? `Candles: ${cxEsc(doc.source)}${doc.ohlc ? "" : " daily closes (no open, high or low, so a line)"}` : "";
  if (note) note.innerHTML = s.hourly
    ? `Hourly prices over the last ${CX.range === "1D" ? "day" : "week"} (CoinGecko). The indicators read daily candles: pick 1M or longer to see them.`
    : `${src}. Indicators at their textbook settings: moving averages 20, 50 and 200 days, Bollinger 20 × 2, RSI 14, MACD 12/26/9.`;
  const ec = typeof loadECharts === "function" ? await loadECharts() : null;
  if (!ec) { box.innerHTML = cxSvgChart(s); return; }
  if (CX.chart) { try { CX.chart.dispose(); } catch (e) {} CX.chart = null; }
  box.innerHTML = "";
  const panes = 1 + (s.hourly ? 0 : (CX.ind.vol ? 1 : 0) + (CX.ind.rsi ? 1 : 0) + (CX.ind.macd ? 1 : 0));
  box.style.height = `${(window.innerWidth < 640 ? 260 : 340) + (panes - 1) * 92}px`;
  CX.chart = ec.init(box, null, { renderer: "canvas" });
  CX.chart.setOption(cxOption(ec, s), true);
  if (!CX._resize) {
    CX._resize = true;
    window.addEventListener("resize", () => {
      for (const ch of [CX.chart, CX.heat]) { if (ch) { try { ch.resize(); } catch (e) {} } }
    });
  }
}

/* The chart's option. The price pane is first and widest; volume, RSI and MACD each take a short pane under it, in
   that order, when they are switched on, and every pane shares one time axis (the tooltip and the crosshair move
   across all of them together, and a pinch or a wheel zooms them as one). Every indicator is worked out over the
   coin's WHOLE history and only then cut to the range on screen, so the 200-day line on a three-month chart is the
   real 200-day line and not an average of the ninety days that happen to be visible. Colours come from the site's
   own tokens, so the chart follows the light and dark themes like everything around it. */
function cxOption(ec, s) {
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const up = tok("--good", "#2ebd85"), down = tok("--bad", "#f6465d"), mute = tok("--text-mute", "#8a8375");
  const grid = tok("--border", "#252321"), text = tok("--text", "#e6dccb"), font = tok("--font-sans", "sans-serif");
  const label = (t) => new Date(t * 1000).toLocaleDateString("en-US", s.hourly
    ? { hour: "numeric", month: "short", day: "numeric" }
    : CX.range === "ALL" ? { month: "short", year: "numeric", timeZone: "UTC" } : { month: "short", day: "numeric", timeZone: "UTC" });
  const compact = (v) => (Math.abs(v) >= 1e9 ? `${(v / 1e9).toFixed(1)}B` : Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}M`
    : Math.abs(v) >= 1e3 ? `${(v / 1e3).toFixed(1)}K` : Math.abs(v) >= 1 ? String(Math.round(v * 100) / 100) : v.toPrecision(2));
  const base = { animation: false, textStyle: { fontFamily: font, color: mute },
    /* One tooltip for every pane: the day, then a line a series — the candle as open, high, low and close, a call
       as what the read said and how the week went. ECharts' own lists each pane apart under its own date. */
    tooltip: { trigger: "axis", confine: true, axisPointer: { type: "cross", link: [{ xAxisIndex: "all" }] },
      backgroundColor: tok("--panel-2", "#22201d"), borderColor: grid, textStyle: { color: text, fontSize: 12 },
      formatter: (params) => {
        const list = (Array.isArray(params) ? params : [params]).filter((p) => p && p.value != null);
        if (!list.length) return "";
        const num = (v) => (v == null || !isFinite(v) ? "—" : Math.abs(v) >= 1
          ? Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 }) : Number(v).toPrecision(4));
        const rows = list.map((p) => {
          const v = p.value;
          let shown;
          if (p.seriesType === "candlestick") {
            const [o, c2, l, h] = (Array.isArray(v) ? v : []).slice(-4);
            shown = `O ${num(o)} · H ${num(h)} · L ${num(l)} · C ${num(c2)}`;
          } else if (p.seriesType === "scatter") {
            shown = (p.data && p.data.cxTip) || "";
          } else {
            shown = num(Array.isArray(v) ? v[v.length - 1] : (v && typeof v === "object" ? v.value : v));
          }
          return `${p.marker}${escapeHtml(p.seriesName)} <b>${escapeHtml(shown)}</b>`;
        });
        return `<b>${escapeHtml(list[0].axisValueLabel || list[0].name || "")}</b><br>${rows.join("<br>")}`;
      } },
    axisPointer: { link: [{ xAxisIndex: "all" }] } };
  if (s.hourly) {
    const first = s.close[0], last = s.close[s.close.length - 1];
    const col = last >= first ? up : down;
    return Object.assign(base, {
      grid: [{ left: 8, right: 64, top: 14, bottom: 28 }],
      xAxis: [{ type: "category", data: s.t.map(label), boundaryGap: false, axisLine: { lineStyle: { color: grid } },
        axisLabel: { color: mute, hideOverlap: true }, axisTick: { show: false } }],
      yAxis: [{ scale: true, position: "right", splitLine: { lineStyle: { color: grid } }, axisLabel: { color: mute } }],
      series: [{ type: "line", name: "Price", data: s.close, showSymbol: false, lineStyle: { width: 2, color: col },
        areaStyle: { color: new ec.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: col + "55" }, { offset: 1, color: col + "00" }]) } }],
    });
  }
  const from = s.from, cl = s.close, t = s.t.slice(from).map(label);
  const sl = (arr) => arr.slice(from);
  const panes = ["price"].concat(CX.ind.vol ? ["vol"] : [], CX.ind.rsi ? ["rsi"] : [], CX.ind.macd ? ["macd"] : []);
  const extra = panes.length - 1;
  const priceH = extra ? 100 - 9 - extra * 18 - 6 : 84;
  const grids = [], xAxes = [], yAxes = [], series = [];
  let top = 4;
  panes.forEach((p, i) => {
    const h = p === "price" ? priceH : 14;
    grids.push({ left: 8, right: 64, top: `${top}%`, height: `${h}%` });
    top += h + 4;
    xAxes.push({ type: "category", data: t, gridIndex: i, boundaryGap: true, axisLine: { lineStyle: { color: grid } },
      axisTick: { show: false }, axisLabel: { show: i === panes.length - 1, color: mute, hideOverlap: true, showMinLabel: false } });
    yAxes.push({ scale: p !== "rsi", gridIndex: i, position: "right", splitNumber: p === "price" ? 5 : 2,
      min: p === "rsi" ? 0 : undefined, max: p === "rsi" ? 100 : undefined,
      splitLine: { lineStyle: { color: grid } },
      axisLabel: { color: mute, fontSize: 10, showMaxLabel: p === "price" || p === "rsi",
        formatter: p === "vol" || p === "macd" ? compact : undefined } });
  });
  const pi = 0;
  if (s.ohlc) {
    series.push({ type: "candlestick", name: "Price", xAxisIndex: pi, yAxisIndex: pi,
      data: sl(s.daily).map((r) => [r[1], r[4], r[3], r[2]]),
      itemStyle: { color: up, color0: down, borderColor: up, borderColor0: down } });
  } else {
    series.push({ type: "line", name: "Price", xAxisIndex: pi, yAxisIndex: pi, data: sl(cl), showSymbol: false,
      lineStyle: { width: 2, color: text } });
  }
  const line = (name, data, color, idx = pi, dashed = false) => series.push({ type: "line", name, data, xAxisIndex: idx,
    yAxisIndex: idx, showSymbol: false, connectNulls: false, lineStyle: { width: 1.3, color, type: dashed ? "dashed" : "solid" } });
  if (CX.ind.ma) {
    line("MA 20", sl(cxSma(cl, 20)), "#e0b14a");
    line("MA 50", sl(cxSma(cl, 50)), "#5aa9e6");
    line("MA 200", sl(cxSma(cl, 200)), "#c879e0");
  }
  if (CX.ind.bb) {
    const b = cxBollinger(cl);
    line("Bollinger upper", sl(b.up), mute, pi, true);
    line("Bollinger mid", sl(b.mid), mute, pi, true);
    line("Bollinger lower", sl(b.lo), mute, pi, true);
  }
  if (CX.ind.calls && s.calls) {
    const at = new Map(s.t.map((t, j) => [t, j]));
    const marks = [];
    for (const [t, lean, move, right] of s.calls) {
      const j = at.get(t);
      if (j == null || j < from) continue;
      marks.push({ value: [j - from, cl[j]], symbolRotate: lean === "up" ? 0 : 180,
        itemStyle: { color: right ? up : down, borderColor: tok("--bg", "#0c0b0a"), borderWidth: 1 },
        cxTip: `Read: ${lean} · the next week ${move > 0 ? "+" : ""}${move.toFixed(1)}% · ${right ? "went its way" : "went the other way"}` });
    }
    if (marks.length) series.push({ type: "scatter", name: "Read’s calls", xAxisIndex: pi, yAxisIndex: pi, data: marks,
      symbol: "triangle", symbolSize: 10, z: 5,
      tooltip: { trigger: "item", formatter: (pt) => (pt.data && pt.data.cxTip) || "" } });
  }
  panes.forEach((p, i) => {
    if (p === "vol") {
      series.push({ type: "bar", name: "Volume", xAxisIndex: i, yAxisIndex: i,
        data: sl(s.daily).map((r, j) => ({ value: r[5], itemStyle: { color: (r[1] != null ? r[4] >= r[1] : j === 0 || r[4] >= s.daily[from + j - 1][4]) ? up + "99" : down + "99" } })) });
    } else if (p === "rsi") {
      series.push({ type: "line", name: "RSI 14", xAxisIndex: i, yAxisIndex: i, data: sl(cxRsi(cl, 14)), showSymbol: false,
        lineStyle: { width: 1.3, color: "#e0b14a" },
        markLine: { silent: true, symbol: "none", label: { show: false }, lineStyle: { color: mute, type: "dashed" },
          data: [{ yAxis: 70 }, { yAxis: 30 }] } });
    } else if (p === "macd") {
      const m = cxMacd(cl);
      series.push({ type: "bar", name: "MACD histogram", xAxisIndex: i, yAxisIndex: i,
        data: sl(m.hist).map((v) => ({ value: v, itemStyle: { color: v != null && v >= 0 ? up + "aa" : down + "aa" } })) });
      line("MACD", sl(m.line), "#5aa9e6", i);
      line("Signal", sl(m.signal), "#e0b14a", i);
    }
  });
  return Object.assign(base, {
    grid: grids, xAxis: xAxes, yAxis: yAxes, series,
    dataZoom: [{ type: "inside", xAxisIndex: panes.map((_, i) => i), start: 0, end: 100, minValueSpan: 10 }],
  });
}

/* No chart library (a blocked script, an old phone): the closes as a plain line, so the page still says where the
   price went. */
function cxSvgChart(s) {
  const pts = (s.hourly ? s.close : s.close.slice(s.from)).filter((v) => v != null);
  if (pts.length < 2) return `<div class="cx-chart-wait">No price line for this range yet.</div>`;
  return `<div class="cx-svg-chart">${cxSpark(pts, 600, 220)}</div>`;
}

/* ---------- news ---------- */
function cxNewsHTML(list, title, compact = false, empty = "") {
  const rows = (list || []).map((h) => {
    const link = cxSafeLink(h.link);
    if (!link) return "";
    return `<li class="cx-news-i"><a href="${safeHref(link)}" target="_blank" rel="noopener noreferrer">${cxEsc(h.title)}</a>
      <span class="cx-news-m">${cxEsc(h.source)}${h.epoch ? ` · ${cxAgo(h.epoch)}` : ""}</span></li>`;
  }).join("");
  if (!rows) return empty ? `<div class="card cx-news"><h3 class="cx-h3">${cxEsc(title)}</h3><p class="cx-note">${cxEsc(empty)}</p></div>` : "";
  return `<div class="card cx-news${compact ? " cx-news-compact" : ""}"><h3 class="cx-h3">${cxEsc(title)}
    ${compact ? `<a class="cx-more" href="#crypto/news">All headlines <span aria-hidden="true">→</span></a>` : ""}</h3>
    <ul class="cx-news-list">${rows}</ul>
    <p class="cx-note">Headlines and links only, from the publishers’ own feeds — the reporting itself is at the source.</p></div>`;
}

function cxFootHTML(d) {
  const a = d.attribution || {};
  const cand = (a.candles || []).join(" and ");
  return `<p class="cx-foot">Market data <a href="https://www.coingecko.com" target="_blank" rel="noopener noreferrer">provided by CoinGecko</a>${a.market && a.market !== "CoinGecko" ? ` (this copy from ${cxEsc(a.market)})` : ""}${cand ? ` · daily candles from ${cxEsc(cand)}` : ""}${a.fng ? ` · Fear &amp; Greed Index from <a href="https://alternative.me/crypto/fear-and-greed-index/" target="_blank" rel="noopener noreferrer">Alternative.me</a>` : ""}.
    Prices refresh about every five minutes; updated ${cxAgo(d.updated)}. Nothing here is financial advice: every number describes the past.</p>`;
}

/* The Fear & Greed dial: a half circle, red at fear, green at greed. */
function cxGauge(v) {
  const a = Math.PI * (1 - Math.max(0, Math.min(100, v)) / 100);
  const x = 20 + 16 * Math.cos(a), y = 20 - 16 * Math.sin(a);
  return `<svg class="cx-gauge" viewBox="0 0 40 22" aria-hidden="true"><path d="M4 20 A16 16 0 0 1 36 20" fill="none"
    stroke="url(#cxg)" stroke-width="4" stroke-linecap="round"/><defs><linearGradient id="cxg"><stop offset="0" stop-color="var(--bad)"/>
    <stop offset=".5" stop-color="var(--warn)"/><stop offset="1" stop-color="var(--good)"/></linearGradient></defs>
    <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3" fill="var(--text)"/></svg>`;
}
