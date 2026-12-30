/* THE CRYPTO PAGE (2026-12-15), loaded the first time it opens (app.js renderCrypto), as Rocket Radar is. A classic
   script like app.js: it shares the page's globals (escapeHtml, escapeAttr, icon, paidFetch, boardFetch, state …),
   and its `renderCrypto` replaces app.js's loader of the same name.

   The owner: "something kind of like how Coinbase looks, where you can go through and see the top coins at the
   market and look at cap space ... crypto news ... indicators and shit on the charts automatically there, so users
   can go look and have a general idea of where a coin might be heading and what direction".

   Three screens in one room: the market (the top 250 coins as a screener — column sets, networks, sectors, size and
   the indicator board's verdict — with the whole market's totals, Fear & Greed and the altcoin season index, and a
   search that reaches the top 2,500), one coin (its daily report, its chart in day or week candles with the
   indicators drawn on it, the indicator board, the long view, its numbers, the read and its record, its headlines),
   and the news. The data is crypto_build.py's: web/data/crypto.json (the list), web/data/crypto/<coin>.json (each
   coin's candles, indicator board and long view), web/data/cryptoreads.json (the members' reads, outlooks and daily
   reports, paid whole) and web/data/crypto_index.json (the search index).

   The owner, 15 December 2026: "look at TradingView ... how those lists work ... a report for each coin that can
   refresh every single day ... that day, that week, that month, that year".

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

/* The weighted and Hull averages (mirrors engine/cryptotech.py wma and hma): the newest day weighs n, the oldest 1;
   Hull is WMA(2·WMA(n/2) − WMA(n), √n) — quick to turn, slow to wobble. */
function cxWma(xs, n) {
  const out = new Array(xs.length).fill(null);
  if (n <= 0) return out;
  const den = n * (n + 1) / 2;
  for (let i = n - 1; i < xs.length; i++) {
    let sum = 0, ok = true;
    for (let k = 0; k < n; k++) {
      const v = xs[i - n + 1 + k];
      if (v == null) { ok = false; break; }
      sum += v * (k + 1);
    }
    if (ok) out[i] = sum / den;
  }
  return out;
}

function cxHma(xs, n = 9) {
  const half = Math.max(1, Math.floor(n / 2)), root = Math.max(1, Math.round(Math.sqrt(n)));
  const a = cxWma(xs, half), b = cxWma(xs, n);
  const diff = a.map((x, i) => (x == null || b[i] == null ? null : 2 * x - b[i]));
  let first = diff.findIndex((v) => v != null);
  if (first < 0) first = diff.length;
  return new Array(first).fill(null).concat(cxWma(diff.slice(first), root));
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

/* A range's ends: whole dollars from $1,000 up (a range's cents are noise), the exchange's own way under that. */
function cxUsdR(v) {
  if (v == null || !isFinite(v)) return "—";
  return Math.abs(v) >= 1000 ? "$" + Math.round(v).toLocaleString("en-US") : cxUsd(v);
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

/* The seven-day line beside each coin: drawn here, no library, green or red by where the week ended. The cards at
   the top add a soft fill under the line (`area`) and draw it in once when the page first opens (`draw`); a list of a
   hundred rows redrawn on every keystroke does neither. Each fill has its own gradient id. */
let cxSparkN = 0;
function cxSpark(pts, w = 120, h = 36, opt = {}) {
  const ys = (pts || []).filter((v) => v != null && isFinite(v));
  if (ys.length < 2) return `<span class="cx-spark-none">—</span>`;
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const sx = (i) => (i / (ys.length - 1)) * (w - 2) + 1;
  const sy = (v) => (hi === lo ? h / 2 : h - 2 - ((v - lo) / (hi - lo)) * (h - 4));
  const xy = ys.map((v, i) => `${sx(i).toFixed(1)},${sy(v).toFixed(1)}`);
  // A card prints the week's move beside its line: the line takes that move's colour (`up`), so the two never
  // disagree where the sampled line's ends and the exchange's own seven-day figure differ by a hair.
  const up = typeof opt.up === "boolean" ? opt.up : ys[ys.length - 1] >= ys[0];
  let fill = "";
  if (opt.area) {
    cxSparkN += 1;
    const id = `cx-sg-${cxSparkN}`;
    fill = `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="currentColor"
      stop-opacity=".3"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs>
      <path class="cx-spark-fill" d="M${xy.join(" L")} L${sx(ys.length - 1).toFixed(1)},${h} L${sx(0).toFixed(1)},${h} Z" fill="url(#${id})"/>`;
  }
  return `<svg class="cx-spark ${up ? "cx-spark-up" : "cx-spark-down"}${opt.draw ? " cx-spark-draw" : ""}" viewBox="0 0 ${w} ${h}"
    preserveAspectRatio="none" role="img" aria-label="price over the last seven days, ${up ? "up" : "down"}">${fill}<polyline
    points="${xy.join(" ")}" fill="none" stroke-width="1.6" vector-effect="non-scaling-stroke"${opt.draw ? ' pathLength="1"' : ""}/></svg>`;
}

/* Which prices moved between two copies of the list (pure): each coin's id with "up" or "down". The exchanges flash a
   price as it ticks; the list does the same for a moment after it refreshes. */
function cxMoves(before, coins) {
  const out = {};
  for (const c of coins || []) {
    const a = before && before.get(c.id), b = c.price;
    if (a > 0 && b > 0 && a !== b) out[c.id] = b > a ? "up" : "down";
  }
  return out;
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
  ind: { ma: true, bb: false, vol: true, rsi: true, macd: false, calls: true, hma: false, w200: true, band: false, ahead: true },
  chart: null, polled: 0,
  // The screener (the owner: "look at TradingView ... how those lists work"): which columns, and the filters.
  view: "overview", net: "", sector: "", cap: "", techf: "", sig: "", moodf: "",
  // Compare: up to four coins (filled with the four largest on first use) and the span.
  cmp: null, cmpRange: "1Y", cmpChart: null,
  // The chart's candles (D daily, W weekly) and scale; the members' reads and reports; the search index.
  interval: "D", log: false, deep: null, deepFailed: 0, index: null,
  // The chart's quote: dollars, or Bitcoin (the pair the charting sites call ETH/BTC).
  quote: "USD",
  // Days picked by the reader at ALL: kept as they are, where ALL otherwise opens the weekly history (cxFitAll).
  daysAtAll: false,
  allWeeks: false,
  // The sectors table under the heatmap: the column it is sorted by (largest first).
  secSort: "chg_24h",
  // The buy-over-time calculator: dollars a buy, days between buys, days back to start.
  dca: { amt: 100, every: 7, span: 365 },
  // Wallets: each address's answer (in memory only), the form's draft and its last sentence.
  wal: {}, walDraft: "", walSay: "",
  // The watchlist and the holdings as last saved, when the browser refused to keep them (storage off, or full): held
  // for the visit here, where they used to vanish at the next redraw.
  mem: { watch: null, hold: null },
  // The top of the Markets tab, the reader's own coins (cxHomeHTML): the span picked under its chart, the window the
  // reader dragged the chart to (kept through the page's five-minute redraw), the add-a-coin form's draft, which of
  // its rows are open, and the chart itself with the number of the drawing in hand.
  homeRange: "24H", homeWin: null, homeForm: { open: false, coin: "", amt: null, cost: null }, homeOpen: {},
  homeChart: null, homeDraw: 0, homeSoon: 0,
};

/* The members' half (cryptoreads.json, paid whole): every coin's read, the outlook and the day's report. Fetched when
   a coin's page first opens and kept ten minutes — the reports change once a day, the reads once a day too. A free
   reader gets the sealed copy (`locked.whole_board`) and the page shows the lock instead.
   A SEALED COPY IS KEPT HALF A MINUTE, NOT TEN (16 December 2026): paidFetch answers a member with the same sealed
   public copy when the server errs, and kept ten minutes it showed a paying member locks for ten minutes. And a read
   that never came says so (CX.deepFailed), where the report used to say "Loading…" for as long as the page was open. */
async function cxLoadDeep() {
  if (CX.deep && Date.now() - CX.deep.at < (CX.deep.keep || 600000)) return CX.deep.doc;
  const got = await fetchJSON(() => paidFetch("cryptoreads.json"), "cryptoreads");
  if (got.data) {
    const sealed = !got.data.reads && !!got.data.locked;
    CX.deep = { at: Date.now(), keep: sealed ? 30000 : 600000, doc: got.data };
    CX.deepFailed = 0;
  } else if (!CX.deep) {
    CX.deepFailed = Date.now();
  }
  return CX.deep ? CX.deep.doc : null;
}

/* The search index (crypto_index.json, free): the top ~2,500 coins' names, logos, ranks, prices and moves, fetched the
   first time a search is typed and kept for the visit. Rows are arrays in the order of its `fields`. */
async function cxLoadIndex() {
  if (CX.index) return CX.index;
  try {
    const res = await boardFetch("data/crypto_index.json", { cache: "no-cache" });
    if (res.ok) {
      const doc = await res.json();
      const f = doc.fields || [];
      CX.index = { base: doc.img_base || "", rows: (doc.coins || []).map((r) => Object.fromEntries(f.map((k, i) => [k, r[i]]))) };
    }
  } catch (e) { /* the list's own search still works */ }
  return CX.index;
}

function cxWatch() {
  if (CX.mem.watch) return new Set(CX.mem.watch);
  try { return new Set(JSON.parse(localStorage.getItem(CX_WATCH_KEY) || "[]")); } catch (e) { return new Set(); }
}

/* HOLDINGS (this browser only): how much of a coin the reader holds and what they paid on average, kept in this
   device's storage and nowhere else — never sent to the site. The Watchlist adds them up at today's prices. */
const CX_HOLD_KEY = "qb_cx_holdings";

function cxHoldings() {
  if (CX.mem.hold) return Object.assign({}, CX.mem.hold);
  try {
    const h = JSON.parse(localStorage.getItem(CX_HOLD_KEY) || "{}");
    return h && typeof h === "object" && !Array.isArray(h) ? h : {};
  } catch (e) { return {}; }
}

/* Save a holding. `dca` is the plan to keep ({usd, every, start}), null for none, or left out to keep the one saved.
   The amount typed is what the reader holds now: buys are added only after the day it was saved (`since`). Saved again
   with the amount unchanged (a plan edited, say), the buys added so far are folded into it first, so a new plan never
   reprices the old buys; an amount changed is the reader's own new count, buys included. */
function cxSetHolding(id, amt, cost, dca) {
  const h = cxHoldings(), old = h[id];
  if (amt > 0 && Number.isFinite(amt)) {
    let a = amt, k = cost > 0 && Number.isFinite(cost) ? cost : null;
    if (old && old.dca && Number(old.amt) === a && (k == null ? !(Number(old.cost) > 0) : Number(old.cost) === k)) {
      const eff = cxHeldNow({ [id]: old })[id];
      if (eff) { a = eff.amt; k = eff.cost; }
    }
    const next = { amt: a, cost: k };
    const plan = dca === undefined ? old && old.dca : dca;
    const p = cxDcaPlan(plan);
    if (p) next.dca = Object.assign(p, { since: cxUtcDay(Date.now() / 1000) });
    h[id] = next;
  } else Reflect.deleteProperty(h, id);
  try { localStorage.setItem(CX_HOLD_KEY, JSON.stringify(h)); CX.mem.hold = null; } catch (e) { CX.mem.hold = h; }
  return h;
}

/* DCA ON A HOLDING (the owner, 17 December 2026: "if I'm DCAing, obviously I'm adding more every day ... it'll add to
   their value every day on their account, so they can track that as well instead of having to update their own
   balance every single day"). A plan is a dollar amount, how often (a day, a week, a month) and the day it started.
   Each buy is worked out, never guessed: its dollars over that day's close from the coin's own daily candles (the day
   still running: the list's price now; a day with no candle: the next day's close). Fees are not known here, so the
   coins are before fees, and the page says so. Kept with the holding, in this browser only. */
const CX_DCA_STEP = { day: "a day", week: "a week", month: "a month" };
const CX_DCA_MAX = 4000;                 // buys worked out at most: a daily plan of eleven years

function cxUtcDay(t) { return Math.floor(Number(t) / 86400) * 86400; }

/* A plan as saved, or null: a positive amount, a known step, a start day (UTC midnight). */
function cxDcaPlan(p) {
  const usd = Number(p && p.usd), start = Number(p && p.start);
  if (!(usd > 0 && Number.isFinite(usd)) || !CX_DCA_STEP[p.every] || !(start > 0)) return null;
  const out = { usd, every: p.every, start: cxUtcDay(start) };
  if (Number(p.since) > 0) out.since = cxUtcDay(p.since);
  return out;
}

/* The plan's buy days from its start up to `now`'s day (pure): every day, every seventh day, or the start's day of the
   month (the month's last day where it is shorter: a plan started on the 31st buys on 28 or 29 February). */
function cxDcaDays(plan, now) {
  const p = cxDcaPlan(plan), out = [];
  if (!p) return out;
  const today = cxUtcDay(now);
  if (p.every === "month") {
    const s = new Date(p.start * 1000), dom = s.getUTCDate();
    for (let k = 0; out.length < CX_DCA_MAX; k += 1) {
      const y = s.getUTCFullYear(), m = s.getUTCMonth() + k;
      const last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
      const t = Date.UTC(y, m, Math.min(dom, last)) / 1000;
      if (t > today) break;
      out.push(t);
    }
    return out;
  }
  const step = p.every === "week" ? 7 * 86400 : 86400;
  for (let t = p.start; t <= today && out.length < CX_DCA_MAX; t += step) out.push(t);
  return out;
}

/* Each buy of the plan up to `now` (pure): [day, coins, dollars, priced] — `priced` is "close" (that day's close),
   "next" (no candle that day: the next one's), or "now" (today, or no candle since: the list's price). `daily` is
   the coin file's daily rows ([t, o, h, l, c, v], t a UTC midnight). */
function cxDcaBuys(plan, daily, priceNow, now) {
  const p = cxDcaPlan(plan);
  if (!p) return [];
  const rows = (Array.isArray(daily) ? daily : []).filter((r) => r && Number(r[4]) > 0).map((r) => [cxUtcDay(r[0]), Number(r[4])])
    .sort((a, b) => a[0] - b[0]);
  const today = cxUtcDay(now), out = [];
  let i = 0;
  for (const d of cxDcaDays(p, now)) {
    while (i < rows.length && rows[i][0] < d) i += 1;
    let price = null, how = "now";
    if (d < today && i < rows.length && rows[i][0] < today) { price = rows[i][1]; how = rows[i][0] === d ? "close" : "next"; }
    if (price == null) price = Number(priceNow) > 0 ? Number(priceNow) : null;
    if (price == null) continue;                                       // nothing to price it with: not counted
    out.push([d, p.usd / price, p.usd, how]);
  }
  return out;
}

/* The holdings as they stand now (pure): each one with a plan gets its buys since it was saved added to the amount
   typed, and the average paid moves with them where one was given. `buys` keeps every buy since the plan's start —
   the ones before `since` are in the amount typed already — for the chart, which takes each back off before its day.
   `files` is the coin files by id (their daily closes); a coin whose file has not come prices its buys at the list's
   price for now (`est`), until it does. */
function cxHeld(holdings, coins, files, now) {
  const by = new Map((coins || []).map((c) => [c.id, c]));
  const out = {};
  for (const [id, h] of Object.entries(holdings || {})) {
    const amt = Number(h && h.amt);
    if (!(amt > 0)) continue;
    const plan = cxDcaPlan(h.dca);
    if (!plan) { out[id] = Object.assign({}, h); continue; }
    const doc = files && files[id], daily = doc && doc.daily;
    const c = by.get(id);
    const buys = cxDcaBuys(plan, daily, c && c.price, now);
    const since = Number(plan.since) || 0;
    const added = buys.filter((b) => b[0] > since);
    const coinsAdded = added.reduce((s2, b) => s2 + b[1], 0), usdAdded = added.reduce((s2, b) => s2 + b[2], 0);
    const total = amt + coinsAdded;
    const cost = Number(h.cost) > 0 ? (amt * Number(h.cost) + usdAdded) / total : null;
    out[id] = Object.assign({}, h, { amt: total, typed: amt, cost, buys: buys.map((b) => [b[0], b[1]]),
      dcaAdded: { n: added.length, coins: coinsAdded, usd: usdAdded, est: !(Array.isArray(daily) && daily.length) && added.length > 0 } });
  }
  return out;
}

/* cxHeld on this page's list and the coin files it has. */
function cxHeldNow(holdings) {
  const files = {};
  for (const [id, f] of Object.entries(CX.file || {})) files[id] = f && f.doc;
  return cxHeld(holdings || cxHoldings(), (CX.board || {}).coins, files, Date.now() / 1000);
}

/* The amount a line held at moment `t` (pure): what it holds now, less each buy made after `t`. */
function cxAmtAt(l, t) {
  let a = l.amt;
  for (const b of l.buys || []) if (b[0] > t) a -= b[1];
  return a > 0 ? a : 0;
}

/* The plan's fields, for both holding forms: blank dollars is no plan. `v` is what to fill in. */
function cxDcaFieldsHTML(v, sym) {
  const every = CX_DCA_STEP[v.every] ? v.every : "day";
  return `<fieldset class="cx-dca-plan"><legend>Buying regularly (DCA)? Optional</legend>
    <label><span>Dollars each buy</span><input type="number" inputmode="decimal" step="any" min="0" name="dca_usd" value="${escapeAttr(String(v.usd || ""))}" placeholder="0"></label>
    <label><span>How often</span><select name="dca_every">${Object.entries(CX_DCA_STEP).map(([k, t]) => `<option value="${k}"${k === every ? " selected" : ""}>${t}</option>`).join("")}</select></label>
    <label><span>Started on</span><input type="date" name="dca_start" value="${escapeAttr(v.start || "")}"></label>
    <p class="cx-note">Each buy is added to your ${cxEsc(sym || "")} at that day’s closing price, before fees, from the day after you save. Leave the dollars empty for none.</p>
  </fieldset>`;
}

/* A date box's value (YYYY-MM-DD) as a UTC midnight, or null; and back. */
function cxDayOf(s) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
  if (!m) return null;
  const t = Date.UTC(+m[1], +m[2] - 1, +m[3]) / 1000;
  return Number.isFinite(t) ? t : null;
}
function cxDayStr(t) { return Number(t) > 0 ? new Date(cxUtcDay(t) * 1000).toISOString().slice(0, 10) : ""; }

/* The plan a form says: its dollars, step and start (today where no start is given), or null. */
function cxDcaFromForm(f) {
  const usd = parseFloat(f.dca_usd && f.dca_usd.value);
  if (!(usd > 0 && Number.isFinite(usd))) return null;
  return cxDcaPlan({ usd, every: f.dca_every && f.dca_every.value, start: cxDayOf(f.dca_start && f.dca_start.value) || cxUtcDay(Date.now() / 1000) });
}

/* What the plan has added, in a sentence, or "". */
function cxDcaSaidHTML(e, sym) {
  const p = e && cxDcaPlan(e.dca);
  if (!p) return "";
  const a = e.dcaAdded || { n: 0, coins: 0, usd: 0 };
  const plan = `${cxMoney(p.usd)} ${CX_DCA_STEP[p.every]} since ${cxEsc(new Date(p.start * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }))}`;
  if (!a.n) return `DCA: ${plan}. No buy added yet: the first comes the day after you saved.`;
  return `DCA: ${plan}. ${a.n} buy${a.n === 1 ? "" : "s"} added since you saved: +${a.coins.toLocaleString("en-US", { maximumFractionDigits: 8 })} ${cxEsc(sym || "")} for ${cxMoney(a.usd)}${a.est ? " (priced at today’s price until the coin’s daily closes load)" : ""}, before fees.`;
}

/* The holdings added up at today's prices (pure): each line's value and share, the day's move in dollars, and what
   it gained or lost against the price paid where one was given. A coin off the list has no price here: left out. */
function cxPortfolio(holdings, coins) {
  const by = new Map((coins || []).map((c) => [c.id, c]));
  const lines = [];
  for (const [id, h] of Object.entries(holdings || {})) {
    const c = by.get(id), amt = Number(h && h.amt);
    if (!c || !(amt > 0) || !(c.price > 0)) continue;
    const value = amt * c.price;
    // Yesterday's worth is today's over (1 + the day's change); a change of −100% or worse has no yesterday to read.
    const day = c.chg_24h != null && c.chg_24h > -100 ? value - value / (1 + c.chg_24h / 100) : null;
    const cost = Number(h.cost) > 0 ? amt * Number(h.cost) : null;
    lines.push({ id, name: c.name, sym: c.sym, amt, value, day, cost, pl: cost != null ? value - cost : null });
  }
  lines.sort((a, b) => b.value - a.value);
  const total = lines.reduce((s2, l) => s2 + l.value, 0);
  const day = lines.reduce((s2, l) => s2 + (l.day || 0), 0);
  const paid = lines.filter((l) => l.cost != null);
  const cost = paid.reduce((s2, l) => s2 + l.cost, 0);
  const pl = paid.reduce((s2, l) => s2 + l.pl, 0);
  return { lines: lines.map((l) => Object.assign(l, { share: total ? l.value / total : 0 })), total, day,
    dayPct: total - day > 0 ? (day / (total - day)) * 100 : null,
    cost: paid.length ? cost : null, pl: paid.length ? pl : null, plPct: paid.length && cost > 0 ? (pl / cost) * 100 : null };
}

/* A sum of money, signed with a true minus: whole dollars from $1,000 up, the exchange's own way under that. */
function cxMoney(v) {
  if (v == null || !Number.isFinite(v)) return "—";
  return (v < 0 ? "−" : "") + cxUsdR(Math.abs(v));
}

function cxPortfolioHTML(d) {
  const p = cxPortfolio(cxHeldNow(), d.coins);
  if (!p.lines.length) return "";
  // A gain or loss is only claimed on what was paid: say so when some coins were saved without a price.
  const unpaid = p.cost != null && p.lines.some((l) => l.cost == null);
  const signed = (v) => (v == null ? "—" : `<span class="${v > 0 ? "cx-up" : v < 0 ? "cx-down" : ""}">${v > 0 ? "+" : ""}${cxMoney(v)}</span>`);
  const rows = p.lines.map((l) => `<tr><td><a href="#crypto/${encodeURIComponent(l.id)}">${cxEsc(l.name)}</a> <span class="cx-sym">${cxEsc(l.sym)}</span></td>
    <td class="cx-num">${l.amt.toLocaleString("en-US", { maximumFractionDigits: 8 })}</td><td class="cx-num">${cxMoney(l.value)}</td>
    <td class="cx-num"><span class="cx-hold-bar" style="--w:${(l.share * 100).toFixed(1)}%"></span>${Math.round(l.share * 100)}%</td>
    <td class="cx-num">${signed(l.day)}</td><td class="cx-num">${signed(l.pl)}</td></tr>`).join("");
  return `<div class="card cx-hold"><h3 class="cx-h3">Your holdings <span class="cx-asof">kept on this device only</span></h3>
    <div class="cx-hold-top"><div><span class="cx-hold-k">Worth now</span><b>${cxMoney(p.total)}</b></div>
      <div><span class="cx-hold-k">Today</span><b>${signed(p.day)}</b>${p.dayPct != null ? ` <small>${cxPct(p.dayPct, 2)}</small>` : ""}</div>
      <div><span class="cx-hold-k">Against what you paid</span><b>${signed(p.pl)}</b>${p.plPct != null ? ` <small>${cxPct(p.plPct, 1)}</small>` : ""}</div></div>
    <div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Coin</th><th scope="col">Amount</th><th scope="col">Worth</th>
      <th scope="col">Share</th><th scope="col">Today</th><th scope="col">Gain or loss</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="cx-note">${unpaid ? "The gain or loss counts only the coins given a price paid. " : ""}Add or change a holding on the
      coin’s own page. Prices are the list’s, every few minutes; nothing here leaves this browser.</p></div>`;
}

/* A coin page's holding form: the amount held and the average price paid, saved in this browser. */
function cxHoldingHTML(c) {
  if (!(c.price > 0)) return "";
  const h = cxHoldings()[c.id];
  const e = h ? cxHeldNow({ [c.id]: h })[c.id] : null;          // with the plan's buys added
  const worth = e ? e.amt * c.price : null;
  const plan = h && cxDcaPlan(h.dca);
  const said = cxDcaSaidHTML(e, c.sym);
  return `<form class="cx-hold-form" data-cx-hold-form novalidate>
    <h3 class="cx-h3">Your holding <span class="cx-asof">this device only</span></h3>
    <label><span>Amount of ${cxEsc(c.sym)}</span><input type="number" inputmode="decimal" step="any" min="0" name="amt" value="${h ? h.amt : ""}"></label>
    <label><span>Average price paid ($)</span><input type="number" inputmode="decimal" step="any" min="0" name="cost" value="${h && h.cost ? h.cost : ""}"></label>
    ${cxDcaFieldsHTML(plan ? { usd: plan.usd, every: plan.every, start: cxDayStr(plan.start) } : {}, c.sym)}
    <div class="cx-hold-act"><button type="submit" class="cx-rng on">Save</button>${h ? `<button type="button" class="cx-rng" data-cx-hold-clear>Remove</button>` : ""}</div>
    ${worth != null ? `<p class="cx-note">${e.dcaAdded ? `${e.amt.toLocaleString("en-US", { maximumFractionDigits: 8 })} ${cxEsc(c.sym)} with your DCA buys, worth` : "Worth"} ${cxMoney(worth)} now${e.cost ? `; ${worth - e.amt * e.cost >= 0 ? "up" : "down"} ${cxMoney(Math.abs(worth - e.amt * e.cost))} on what you paid` : ""}.</p>` : ""}
    ${said ? `<p class="cx-note" data-cx-dca-said>${said}</p>` : ""}
  </form>`;
}

/* WALLETS (members'; engine/cryptowallet behind POST /api/crypto/wallet). The owner, 15 December 2026: "add a feature
   where users can connect there crypto wallets so they can see there holdings". READ-ONLY BY CONSTRUCTION: a wallet's
   address is public, and it is all this ever asks for — pasted, or shared by the reader's own browser wallet (which
   hands over the address and nothing else). Nothing here can sign or send, and nothing asks for a key or a recovery
   phrase. The address goes to this site's server in a POST body (a URL is written to access logs), and the server
   reads the public explorers; the list of addresses is kept in this browser only. */
const CX_WALLET_KEY = "qb_cx_wallets";
const CX_WALLET_MAX = 8;
// The server keeps each answer two minutes: a read sooner than that would only get the same answer back.
const CX_WALLET_FRESH_MS = 120000;
/* How old a wallet's answer may grow before the top of the Markets tab asks again: a quarter of an hour. The page polls
   every five minutes, and at the server's two minutes every poll re-read every wallet (the review of 16 December: the
   site's wallet limit is a dozen a minute an address, so two open pages with eight wallets each were turned away). The
   balance prices a wallet's listed coins at the list's prices on every poll anyway; only the amounts wait. The
   Watchlist's wallets card still asks at the server's two minutes. */
const CX_WALLET_HOME_MS = 15 * 60 * 1000;
/* The list's coin that prices each chain's own coin, so a wallet's ETH is worth what the list says ETH is worth;
   Solana's wrapped SOL (known by its mint, never by its symbol) is the same coin. */
const CX_WALLET_NATIVE = { BTC: "bitcoin", ETH: "ethereum", SOL: "solana", POL: "polygon-ecosystem-token" };
const CX_WSOL_MINT = "So11111111111111111111111111111111111111112";
/* The list's dollar coins as each chain names them: by network and contract (or mint), never by a symbol, which any
   token can borrow. Only addresses checked against a second source (Uniswap Labs' default token list, 30 November
   2026, for the EVM networks; the server's own SOL_MINTS for Solana): a wrong one would count one token as another.
   Arbitrum's Tether is USDT0 there, a coin of its own, so it is left to the explorer's price. A token named here is
   priced and counted as the list's coin (the cash, for these); any other is priced by the explorer, as before. */
const CX_WALLET_TOKENS = {
  "ethereum:0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": "usd-coin",
  "ethereum:0xdac17f958d2ee523a2206206994597c13d831ec7": "tether",
  "ethereum:0x6b175474e89094c44da98b954eedeac495271d0f": "dai",
  "base:0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": "usd-coin",
  "arbitrum:0xaf88d065e77c8cc2239327c5edb3a432268e5831": "usd-coin",
  "arbitrum:0xda10009cbd5d07dd0cecc66161fc93d7c9000da1": "dai",
  "optimism:0x0b2c639c533813f4aa9d7837caf62653d097ff85": "usd-coin",
  "optimism:0x94b008aa00579c1307b0ef2c499ad98a8ce58e58": "tether",
  "optimism:0xda10009cbd5d07dd0cecc66161fc93d7c9000da1": "dai",
  "polygon:0x3c499c542cef5e3811e1192ce70d8cc03d5c3359": "usd-coin",
  "polygon:0xc2132d05d31c914a87c6611c10748aeb04b58e8f": "tether",
  "polygon:0x8f3cf7ad23cd3cadbd9735aff958023239c6a063": "dai",
  "solana:EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "usd-coin",
  "solana:Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB": "tether",
};
const CX_CHAIN_NAME = { btc: "Bitcoin", evm: "Ethereum-style", sol: "Solana" };
const CX_NET_NAME = { bitcoin: "Bitcoin", ethereum: "Ethereum", base: "Base", arbitrum: "Arbitrum",
  optimism: "Optimism", polygon: "Polygon", solana: "Solana", "solana tokens": "Solana’s tokens",
  "solana tokens-2022": "Solana’s newer tokens", "ethereum coin": "Ethereum’s own coin", "base coin": "Base’s own coin",
  "arbitrum coin": "Arbitrum’s own coin", "optimism coin": "Optimism’s own coin", "polygon coin": "Polygon’s own coin",
  "ethereum tokens": "Ethereum’s other tokens", "base tokens": "Base’s other tokens",
  "arbitrum tokens": "Arbitrum’s other tokens", "optimism tokens": "Optimism’s other tokens",
  "polygon tokens": "Polygon’s other tokens" };

/* The address alone, out of what a copy brings with it (the server's own rule, engine/cryptowallet.bare): characters
   nobody can see go, and the link a wallet's Share button or QR code makes (bitcoin:bc1…?amount=1, ethereum:0x…@1)
   gives up its address. A link naming a token transfer is left whole, and so refused: its address is the token's. */
function cxWalletBare(address) {
  const a = String(address || "").replace(/[\s\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, "");
  const link = a.match(/^(?:bitcoin:|solana:|ethereum:(?:pay-)?|eip155:\d+:)([0-9A-Za-z]+)(?:@\d+)?(?:\?.*)?$/i);
  return (link ? link[1] : a).replace(/^0X/, "0x");
}

/* How many bytes a base58 string stands for: Solana's address is exactly 32. By its length alone a Tron, Litecoin,
   Dogecoin or XRP address passed for one, and read as an empty wallet. */
function cxB58Len(a) {
  const abc = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz", out = [];
  for (const ch of a) {
    let carry = abc.indexOf(ch);
    for (let i = 0; i < out.length; i++) { carry += out[i] * 58; out[i] = carry & 255; carry >>= 8; }
    while (carry) { out.push(carry & 255); carry >>= 8; }
  }
  return out.length + a.length - a.replace(/^1+/, "").length;
}

/* An address's chain by its shape alone — the server's own rule (engine/cryptowallet.detect) — so a typo is caught
   here before anything is asked: "evm", "btc", "sol", or "" for anything else. */
function cxWalletShape(address) {
  const a = cxWalletBare(address), low = a.toLowerCase();
  if (/^0x[0-9a-fA-F]{40}$/.test(a)) return "evm";
  if (low.startsWith("bc1") && /^bc1[02-9ac-hj-np-z]{11,71}$/.test(low)) return "btc";
  if (/^[13]/.test(a) && a.length <= 34 && /^[13][1-9A-HJ-NP-Za-km-z]{25,34}$/.test(a)) return "btc";
  if (/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(a) && cxB58Len(a) === 32) return "sol";
  return "";
}

/* What was pasted when it is not an address this reads, said by name, so the reader knows what to do about it.
   `secret`: a recovery phrase or a private key. It never leaves this browser (nothing but an address is ever sent),
   and the form drops it. */
function cxWalletWhy(address) {
  const raw = String(address || "").trim(), a = cxWalletBare(raw);
  const instead = "Type the amount in under Your crypto on the Markets tab instead.";
  // A dozen words or more, whatever stands between them (numbers, commas, bullets), cut short or in any language: no
  // address reads like that. A key is looked for among the words too ("Private key: 0x…").
  const parts = raw.split(/[^\p{L}\p{M}\d]+/u).concat([a]);
  if (parts.filter((x) => /^[\p{L}\p{M}]+$/u.test(x)).length >= 12) {
    return { secret: true, say: "That looks like a recovery phrase. It was not sent or kept. Never paste it into any site: whoever has it can take the coins." };
  }
  const key = (re) => parts.some((x) => re.test(x));
  if (key(/^[a-z]prv[1-9A-HJ-NP-Za-km-z]{20}/i) || /\[?\d{1,3}(,\d{1,3}){15}/.test(a) || key(/^[1-9A-HJ-NP-Za-km-z]{86,88}$/)
    || key(/^[5KL][1-9A-HJ-NP-Za-km-z]{50,51}$/)) {
    return { secret: true, say: "That looks like a private key. It was not sent or kept. Never paste it into any site: paste the wallet’s address." };
  }
  if (key(/^(0x)?[0-9a-fA-F]{64}$/i)) {
    return { secret: true, say: `That is a private key, a transaction’s number, or an address on a chain this does not read (Sui, Aptos). It was not sent or kept: never paste a private key into any site. This reads Bitcoin, Ethereum-style and Solana addresses. ${instead}` };
  }
  if (!a) return { say: "Paste a wallet’s address first." };
  if (/^[xyz]pub/.test(a)) return { say: "That is a whole wallet’s public key. Paste one of its addresses, which start bc1, 1 or 3." };
  if (/^[^\s/:]+\.(eth|sol|crypto|x|wallet|xyz|id)$/i.test(raw)) return { say: "That is a name, not an address. Copy the address itself from your wallet (0x… or Solana’s)." };
  if (/^0x.{40}$/.test(a)) return { say: "One character in that is not part of an address: after 0x come only 0 to 9 and a to f (a letter O is not a zero). Copy it whole from your wallet." };
  if (/^0x/i.test(a)) return { say: `An Ethereum-style address is 0x and 40 characters; that has ${a.length - 2}. Copy it whole from your wallet.` };
  if (/^(addr1|ltc1|r[1-9A-HJ-NP-Za-km-z]{24,34}$|[TLMD][1-9A-HJ-NP-Za-km-z]{33}$)/.test(a)) {
    return { say: `That address is on a chain this does not read: Bitcoin, Ethereum-style and Solana only. ${instead}` };
  }
  return { say: "That is not a Bitcoin, Ethereum-style or Solana address." };
}

/* The same wallet however it was typed: Ethereum-style and bc1 addresses are blind to case (the server folds them the
   same way); the older Bitcoin and Solana forms are not, and are kept as given. */
function cxWalletKey(address) {
  const a = cxWalletBare(address);
  return cxWalletShape(a) === "evm" || a.toLowerCase().startsWith("bc1") ? a.toLowerCase() : a;
}

/* The saved addresses. A bad copy (an old shape, a hand edit, another tab's) cannot break the page: only well-formed
   addresses pass. Where this browser keeps nothing (private mode), the list lasts the visit. */
function cxWalletsKept() {
  let w = null;
  try { w = JSON.parse(localStorage.getItem(CX_WALLET_KEY) || "null"); } catch (e) { w = null; }
  if (!Array.isArray(w)) w = CX.walList || [];
  return w.filter((a) => typeof a === "string");
}

function cxWallets() {
  return cxWalletsKept().filter((a) => cxWalletShape(a)).slice(0, CX_WALLET_MAX);
}

/* Addresses saved while Solana was told by its length alone (before 22 December 2026): a Tron, Litecoin, Dogecoin or
   XRP one was taken and shown as an empty wallet. They keep a card that says why, until the reader removes them. */
function cxWalletsOff() {
  return cxWalletsKept().filter((a) => !cxWalletShape(a) && /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(a)).slice(0, CX_WALLET_MAX);
}

function cxSaveWallets(list) {
  CX.walList = list;
  try { localStorage.setItem(CX_WALLET_KEY, JSON.stringify(list)); } catch (e) { /* private mode: this visit only */ }
}

/* Add an address: "" when it was added, else the sentence that says why not. */
function cxAddWallet(address) {
  const key = cxWalletKey(address);
  if (!cxWalletShape(key)) return cxWalletWhy(address).say;
  const list = cxWallets();
  if (list.includes(key)) return "That wallet is already on your list.";
  if (list.length >= CX_WALLET_MAX) return `Up to ${CX_WALLET_MAX} wallets; remove one to add another.`;
  cxSaveWallets(list.concat([key], cxWalletsOff()));
  return "";
}

function cxRemoveWallet(address) {
  cxSaveWallets(cxWallets().concat(cxWalletsOff()).filter((a) => a !== address));
  Reflect.deleteProperty(CX.wal, address);
}

/* A wallet's answer valued (pure). A chain's own coin takes the list's price (the price the page shows everywhere),
   else the explorer's; a token takes the explorer's price or none. A token is NEVER priced by its symbol: spam
   tokens borrow real symbols ("USDC") to look like money, so one the explorer cannot price is kept apart, unvalued. */
function cxWalletValue(read, coins) {
  const by = new Map((coins || []).map((c) => [c.id, c]));
  const priced = [], unpriced = [];
  for (const a of (read && read.assets) || []) {
    const amount = Number(a && a.amount);
    if (!(amount > 0)) continue;
    const own = a.native === true || (a.net === "solana" && a.contract === CX_WSOL_MINT);
    const ca = a.net === "solana" ? String(a.contract || "") : String(a.contract || "").toLowerCase();
    const id = own ? CX_WALLET_NATIVE[a.sym] : a.contract ? CX_WALLET_TOKENS[`${a.net}:${ca}`] : null;
    const listed = typeof id === "string" ? by.get(id) : null;
    const price = listed && listed.price > 0 ? listed.price : Number(a.usd) > 0 ? Number(a.usd) : null;
    const row = Object.assign({}, a, { amount, price, worth: price != null ? amount * price : null, coin: listed ? listed.id : "" });
    (price != null ? priced : unpriced).push(row);
  }
  priced.sort((x, y) => y.worth - x.worth);
  const total = priced.reduce((s2, r) => s2 + r.worth, 0);
  return { priced: priced.map((r) => Object.assign(r, { share: total ? r.worth / total : 0 })), unpriced, total,
    missing: ((read && read.missing) || []).filter((m) => typeof m === "string") };
}

/* An amount the way a wallet shows one: up to eight places under one coin, four over it, and the absurd amounts that
   spam tokens carry (a trillion of something) in short form so they cannot stretch the page. */
function cxWalletAmt(x) {
  if (!(x > 0)) return "0";
  if (x >= 1e9) return x.toLocaleString("en-US", { notation: "compact", maximumFractionDigits: 2 });
  return x.toLocaleString("en-US", { maximumFractionDigits: x >= 1 ? 4 : 8 });
}

/* One wallet: its chain, a short address (the whole one on hover), its worth and a Remove, over its coins. Before its
   answer arrives, or when none came, a sentence in place of the coins. */
function cxWalletHTML(addr, st, coins) {
  const chain = cxWalletShape(addr);
  const short = addr.length > 14 ? `${addr.slice(0, 6)}…${addr.slice(-4)}` : addr;
  const v = st && st.data ? cxWalletValue(st.data, coins) : null;
  const head = `<div class="cx-wal-head"><span class="cx-wal-chain">${CX_CHAIN_NAME[chain] || ""}</span>
    <code class="cx-wal-addr" title="${escapeAttr(addr)}">${cxEsc(short)}</code>
    <span class="cx-wal-end"><b class="cx-wal-worth">${v ? cxMoney(v.total) : ""}</b>
    <button type="button" class="cx-rng" data-cx-wal-rm="${escapeAttr(addr)}" aria-label="Remove wallet ${escapeAttr(short)}">Remove</button></span></div>`;
  if (!v) {
    const state = (st && st.state) || "reading";
    const say = {
      reading: "Reading the chain…",
      busy: "The explorers are at this minute’s limit for the site; try again shortly.",
      failed: "The explorer did not answer just now; try again shortly.",
      bad: "No wallet has this address: check it against your wallet, letter by letter.",
      locked: "Reading a wallet is for members; sign in again if you are one.",
    }[state] || "Reading the chain…";
    const again = state === "busy" || state === "failed"
      ? ` <button type="button" class="cx-rng" data-cx-wal-again="${escapeAttr(addr)}">Try again</button>` : "";
    return `<div class="cx-wal">${head}<p class="cx-note">${say}${again}</p></div>`;
  }
  const net = (n) => CX_NET_NAME[n] || cxEsc(n);
  const rows = v.priced.map((r) => {
    const name = `<b>${cxEsc(r.name)}</b> <span class="cx-sym">${cxEsc(r.sym)}</span>`;
    const pending = r.pending > 0 ? ` <small class="cx-wal-pend">incl. ${cxWalletAmt(r.pending)} pending</small>` : "";
    return `<tr><td>${r.coin ? `<a href="#crypto/${encodeURIComponent(r.coin)}">${name}</a>` : name}<small class="cx-wal-net">${net(r.net)}</small></td>
      <td>${net(r.net)}</td><td class="cx-num">${cxWalletAmt(r.amount)}${pending}</td>
      <td class="cx-num">${cxUsd(r.price)}</td><td class="cx-num">${cxMoney(r.worth)}</td>
      <td class="cx-num"><span class="cx-hold-bar" style="--w:${(r.share * 100).toFixed(1)}%"></span>${Math.round(r.share * 100)}%</td></tr>`;
  }).join("");
  const table = rows ? `<div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Coin</th>
      <th scope="col">Network</th><th scope="col">Amount</th><th scope="col">Price</th><th scope="col">Worth</th>
      <th scope="col">Share</th></tr></thead><tbody>${rows}</tbody></table></div>`
    : `<p class="cx-note">${v.unpriced.length ? "Nothing on this wallet has a price." : v.missing.length ? "Nothing found on what could be read." : `This
      wallet holds nothing the chain shows. A deposit address from an exchange (Coinbase, Kraken, Binance) is emptied into
      the exchange’s own wallets, so it reads as zero: type those coins in under Your crypto on the Markets tab instead.`}</p>`;
  // The tokens nobody prices, folded: most are unsolicited airdrops, named to lure the reader to a site.
  const fold = v.unpriced.length ? `<details class="cx-wal-more"><summary>${v.unpriced.length} token${v.unpriced.length === 1 ? "" : "s"}
      without a price</summary><ul>${v.unpriced.map((r) => `<li>${cxEsc(r.name)} <span class="cx-sym">${cxEsc(r.sym)}</span>
      · ${cxWalletAmt(r.amount)} · ${net(r.net)}</li>`).join("")}</ul>
      <p class="cx-note">Tokens no explorer prices are often unsolicited airdrops, named to look like money or to send
      you to a site: never open a link a token’s name gives, and never sign anything it asks.</p></details>` : "";
  // What was not read this time: as last read where an earlier answer had it (cxWalletCarry), else not counted.
  const kept = new Set((st.data.kept || []).filter((m) => v.missing.includes(m)));
  const gone = v.missing.filter((m) => !kept.has(m));
  const missing = (gone.length ? `<p class="cx-note">${gone.map(net).join(", ")} did not answer just now;
      ${gone.length === 1 && / coin$/.test(gone[0]) ? "it is" : gone.length === 1 && !/ /.test(gone[0]) ? "its coins are" : "they are"} not counted.</p>` : "")
    + (kept.size ? `<p class="cx-note">${[...kept].map(net).join(", ")} did not answer just now; what is counted there is
      from the last answer.</p>` : "");
  const stale = st.state === "failed" || st.state === "busy" ? `<p class="cx-note">Not read again just now: this is its
      last answer. <button type="button" class="cx-rng" data-cx-wal-again="${escapeAttr(addr)}">Try again</button></p>` : "";
  return `<div class="cx-wal">${head}${table}${fold}${missing}${stale}</div>`;
}

/* Every saved wallet, with their sum over them once more than one has been read. */
function cxWalletListHTML(d) {
  const list = cxWallets(), coins = (d && d.coins) || [];
  const off = cxWalletsOff().map((a) => `<div class="cx-wal"><div class="cx-wal-head">
    <code class="cx-wal-addr" title="${escapeAttr(a)}">${cxEsc(`${a.slice(0, 6)}…${a.slice(-4)}`)}</code>
    <span class="cx-wal-end"><button type="button" class="cx-rng" data-cx-wal-rm="${escapeAttr(a)}"
      aria-label="Remove wallet ${escapeAttr(`${a.slice(0, 6)}…${a.slice(-4)}`)}">Remove</button></span></div>
    <p class="cx-note">${cxEsc(cxWalletWhy(a).say)}</p></div>`).join("");
  if (!list.length) {
    return off + `<p class="cx-note">Add a Bitcoin, Ethereum-style or Solana address to see what it holds at today’s prices —
      an Ethereum-style address is read on Ethereum, Base, Arbitrum, Optimism and Polygon at once.</p>`;
  }
  const read = list.map((a) => CX.wal[a]).filter((st) => st && st.data);
  const sum = read.reduce((s2, st) => s2 + cxWalletValue(st.data, coins).total, 0);
  const all = read.length > 1 ? `<div class="cx-hold-top"><div><span class="cx-hold-k">All ${read.length} wallets</span>
    <b>${cxMoney(sum)}</b></div></div>` : "";
  return all + list.map((a) => cxWalletHTML(a, CX.wal[a], coins)).join("") + off;
}

/* The Watchlist's wallets card: the form (an address, or the reader's own browser wallet where one is installed), the
   wallets, and what is and is not shared. A free reader sees what members get instead. */
function cxWalletsHTML(d) {
  if (d && d.locked && d.locked.reads) {
    return `<div class="cx-wals">${memberLockHTML("Your wallets, read from the chain", "Members can add a Bitcoin, "
      + "Ethereum-style or Solana wallet by its public address and see what it holds at today’s prices, an "
      + "Ethereum-style address across Ethereum, Base, Arbitrum, Optimism and Polygon at once. Read-only: an address "
      + "is all it takes.")}</div>`;
  }
  const w = typeof window !== "undefined" && window ? window : {};
  return `<div class="card cx-wals" data-cx-wals>
    <h3 class="cx-h3">Your wallets <span class="cx-asof">read-only, by public address</span></h3>
    <form class="cx-wal-form" data-cx-wal-form novalidate>
      <label><span>A Bitcoin, Ethereum-style or Solana address</span><input name="address" type="text" maxlength="1000"
        autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Paste an address" value="${escapeAttr(CX.walDraft || "")}"></label>
      <div class="cx-hold-act"><button type="submit" class="cx-rng on">Add wallet</button>
        ${w.ethereum ? `<button type="button" class="cx-rng" data-cx-wal-from="eth">Use my browser wallet</button>` : ""}
        ${w.solana ? `<button type="button" class="cx-rng" data-cx-wal-from="sol">Use my Solana wallet</button>` : ""}</div>
      <p class="cx-wal-say" data-cx-wal-say role="status" aria-live="polite">${cxEsc(CX.walSay || "")}</p>
    </form>
    <div data-cx-wal-list>${cxWalletListHTML(d)}</div>
    <p class="cx-note">Read-only. A wallet’s address is public: it shows what the wallet holds and nothing else. The
      browser-wallet button asks your wallet for its address only — never a signature, a transaction or your recovery
      phrase, and nobody from this site will ever ask for those. The address goes to this site’s server, which reads
      the public explorers (mempool.space, Blockscout and Solana’s public RPC; Blockstream and PublicNode when one of
      those does not answer or has nothing for the address) and writes nothing down; your list of
      wallets stays in this browser.</p></div>`;
}

/* A wallet is read when it has no answer yet, or its answer is older than `fresh` (the Watchlist: what the server would
   keep; the top of the Markets tab: CX_WALLET_HOME_MS). One that failed or was turned away is asked again once the
   server's two minutes have passed: not on every key a search typed on the Watchlist redraws it with, and not never,
   which left a wallet out of the balance until the reader found Try again. */
function cxWalletDue(st, fresh = CX_WALLET_FRESH_MS) {
  if (!st) return true;
  const age = Date.now() - (st.at || 0);
  if (st.state === "ok") return age >= fresh;
  return (st.state === "failed" || st.state === "busy") && age >= CX_WALLET_FRESH_MS;
}

/* An answer with a part missing (pure): what an earlier answer had of that part is carried over, so a balance does not
   drop because one explorer was busy. A network named whole brings all its coins; "<network> coin" its own coin alone, and "<network> tokens" (a second explorer
   answered, which sees the network's coin and its dollar coins only, CX_WALLET_TOKENS) brings its other tokens. */
function cxWalletCarry(now, prev) {
  const missing = (now && now.missing) || [];
  if (!missing.length || !prev || !Array.isArray(prev.assets)) return now;
  const have = new Set((now.assets || []).map((a) => `${a.net}:${a.contract || ""}`));
  const kept = new Set(), back = [];
  for (const a of prev.assets) {
    const key = `${a.net}:${a.contract || ""}`;
    const own = a.native ? `${a.net} coin` : a.newer ? `${a.net} tokens-2022` : `${a.net} tokens`;
    const part = missing.includes(a.net) ? a.net
      : missing.includes(own) && (a.net === "solana" || !CX_WALLET_TOKENS[key]) ? own : "";
    if (part && !have.has(key)) { back.push(a); kept.add(part); }
  }
  return back.length ? Object.assign({}, now, { assets: (now.assets || []).concat(back), kept: [...kept] }) : now;
}

/* One read: the address in a POST body, the answer or what went wrong. A wallet removed while it was being read is
   not put back. */
async function cxReadWallet(addr) {
  let st;
  try {
    const res = await fetch("/api/crypto/wallet", { method: "POST", credentials: "same-origin", cache: "no-store",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ address: addr }) });
    st = res.ok ? { state: "ok", data: await res.json() }
      : { state: res.status === 401 || res.status === 402 ? "locked" : res.status === 503 || res.status === 429 ? "busy"
        : res.status === 400 ? "bad" : "failed" };
  } catch (e) { st = { state: "failed" }; }
  // Not read again (the explorer slow, the site's limit, the network): its last answer stands, so the balance does not
  // drop for a busy minute. A member's lapsed sign-in takes it away.
  const prev = CX.wal[addr];
  if ((st.state === "failed" || st.state === "busy") && prev && prev.data) st.data = prev.data;
  if (st.state === "ok" && prev && prev.data) st.data = cxWalletCarry(st.data, prev.data);
  if (cxWallets().includes(addr)) CX.wal[addr] = Object.assign(st, { at: Date.now() });
}

/* Read the wallets that are due, one at a time (the site's limit is a dozen a minute), redrawing the list in place
   after each so the form keeps the reader's typing and focus. One reader loop at a time. A wallet being read again
   keeps its last answer meanwhile, so the balance at the top of the Markets tab never dips while it is read. The top
   is drawn again as a wallet's first answer comes in, and once at the end of a round whose answers changed: not once a
   wallet, which rebuilt its chart eight times a poll for eight wallets. */
async function cxWalletsLoad(host, fresh = CX_WALLET_FRESH_MS) {
  CX.walHost = host;
  if (CX.walBusy) return;
  CX.walBusy = true;
  let changed = false;
  try {
    for (;;) {
      const next = cxWallets().find((a) => cxWalletDue(CX.wal[a], fresh));
      if (!next) break;
      const prev = CX.wal[next];
      CX.wal[next] = Object.assign({}, prev, { state: "reading" });
      cxWalletsPaint(CX.walHost);
      await cxReadWallet(next);
      cxWalletsPaint(CX.walHost);
      const got = CX.wal[next];
      if (!(prev && prev.data)) { if (got && got.data) cxHomeSoon(); }
      else if (!got || JSON.stringify(got.data) !== JSON.stringify(prev.data)) changed = true;
    }
  } finally {
    CX.walBusy = false;
    if (changed) cxHomeSoon();
  }
}

function cxWalletsPaint(host) {
  const box = host && host.querySelector("[data-cx-wal-list]");
  if (box) box.innerHTML = cxWalletListHTML(CX.board);
}

function cxWalletSay(host, words) {
  CX.walSay = words;
  const say = host && host.querySelector("[data-cx-wal-say]");
  if (say) say.textContent = words;
}

/* The reader's own browser wallet shares its address: eth_requestAccounts for an Ethereum-style wallet (MetaMask,
   Coinbase Wallet, Rabby and the rest), connect() for a Solana one. Either hands over addresses only — no signature
   is asked for, and nothing could be signed from here. */
async function cxWalletFromBrowser(host, kind) {
  let got = [];
  try {
    if (kind === "eth" && window.ethereum) got = await window.ethereum.request({ method: "eth_requestAccounts" });
    else if (kind === "sol" && window.solana) {
      const r = await window.solana.connect();
      const pk = (r && r.publicKey) || window.solana.publicKey;
      got = pk ? [pk.toString()] : [];
    }
  } catch (e) { got = []; }
  const why = (Array.isArray(got) ? got : []).slice(0, CX_WALLET_MAX).map((a) => cxAddWallet(String(a)));
  cxWalletSay(host, why.includes("") ? "" : why[0] || "Your wallet did not share an address.");
  cxWalletsPaint(host);
  cxWalletsLoad(host);
}

function cxToggleWatch(id) {
  const w = cxWatch();
  if (w.has(id)) w.delete(id); else w.add(id);
  const list = [...w].slice(0, 200);
  try { localStorage.setItem(CX_WATCH_KEY, JSON.stringify(list)); CX.mem.watch = null; } catch (e) { CX.mem.watch = list; }
  return w.has(id);
}

/* ---------- your crypto: the top of the Markets tab ---------- */
/* THE OWNER, 16 December 2026, with a picture of Coinbase's home screen beside one of this page: the Crypto page should
   open the way that app does — what the reader holds, what it is worth, how it moved, and a chart of it — and its charts
   should be TradingView's, the kind that drag back through the coin's history with the dates along the bottom, "not
   just one static view". The Markets tab now opens on the reader's own coins: the holdings typed into this browser and,
   for members, the wallets read from the chain. Nothing new leaves the browser.
   THE CHART IS TODAY'S COINS AT PAST PRICES, and says so under it: no exchange's history is read, so a coin bought
   last week is drawn as if it had been held all along. An exchange's app draws the balance it kept; this page has none
   to draw. Drawn with TradingView's Lightweight Charts (web/vendor, loaded on first use by visuals.js), credited in
   the chart's corner and in the page's foot, as its licence asks. */
const CX_HOME_RANGES = ["24H", "1W", "1M", "1Y", "ALL"];

/* A balance the way an exchange's app writes it: always to the cent, a true minus. */
function cxCents(v) {
  if (v == null || !Number.isFinite(v)) return "—";
  return (v < 0 ? "−" : "") + "$" + Math.abs(v).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

/* A colour token at a strength, for the chart's fill (the chart library takes colours, not the page's variables). */
function cxAlpha(color, a) {
  const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(color || "").trim());
  if (!m) return `rgba(245, 185, 59, ${a})`;
  const h = m[1].length === 3 ? m[1].split("").map((x) => x + x).join("") : m[1];
  return `rgba(${parseInt(h.slice(0, 2), 16)}, ${parseInt(h.slice(2, 4), 16)}, ${parseInt(h.slice(4, 6), 16)}, ${a})`;
}

/* The saved wallets' answers in hand (this visit's reads). */
function cxHomeReads() {
  return cxWallets().map((a) => CX.wal[a]).filter((st) => st && st.data).map((st) => st.data);
}

/* What the reader holds, at the list's prices (pure): the holdings typed into this browser and the wallets' answers, one
   line a coin of the list (a wallet's Bitcoin and a typed-in Bitcoin are one line, their amounts added; a wallet's USDC
   is the list's USDC when its contract says so, CX_WALLET_TOKENS), and apart from them the wallets' other tokens —
   priced by the explorer (cxWalletValue: never by a symbol), counted in the total, with no price history here. A coin
   off the list, or priced at nothing, is left out, as the Watchlist leaves it out. Dollar coins (and the list's other stablecoins) are the cash, the way the exchange's app splits its
   home screen into crypto and cash. The day's move is the list's 24-hour change on each line. */
function cxHomeCoins(holdings, reads, coins) {
  const by = new Map((coins || []).map((c) => [c.id, c]));
  const amt = new Map(), inWal = new Map(), buys = new Map();
  const add = (id, a, wal) => {
    if (!(by.has(id) && a > 0 && Number.isFinite(a))) return;
    amt.set(id, (amt.get(id) || 0) + a);
    if (wal) inWal.set(id, (inWal.get(id) || 0) + a);
  };
  for (const [id, h] of Object.entries(holdings || {})) {
    add(id, Number(h && h.amt), false);
    if (h && Array.isArray(h.buys) && h.buys.length) buys.set(id, h.buys);
  }
  let other = 0, otherN = 0;
  for (const read of reads || []) {
    for (const r of cxWalletValue(read, coins).priced) {
      if (r.coin) add(r.coin, r.amount, true);
      else if (r.worth > 0) { other += r.worth; otherN += 1; }
    }
  }
  const lines = [];
  for (const [id, a] of amt) {
    const c = by.get(id);
    if (!(c.price > 0)) continue;
    const value = a * c.price;
    const chg = c.chg_24h != null && c.chg_24h > -100 ? c.chg_24h : null;
    lines.push({ id, name: c.name, sym: c.sym, img: c.img, amt: a, price: c.price, value, chg,
      day: chg != null ? value - value / (1 + chg / 100) : null, cash: c.kind === "stable", chart: c.chart !== false,
      wal: inWal.get(id) || 0, buys: buys.get(id) || null });
  }
  lines.sort((x, y) => y.value - x.value);
  const sum = (f) => lines.reduce((s2, l) => s2 + f(l), 0);
  const listed = sum((l) => l.value), cash = sum((l) => (l.cash ? l.value : 0)), day = sum((l) => l.day || 0);
  const total = listed + other;
  return { lines, other, otherN, listed, cash, crypto: total - cash, total, day,
    dayPct: lines.some((l) => l.day != null) && total - day > 0 ? (day / (total - day)) * 100 : null };
}

/* THE LINE (pure): what the coins held now were worth at each hour (24H and 1W: the coin files' hourly week), each day
   (1M and 1Y: their daily closes, two years) or each week (ALL: their weekly closes, the whole history), from the first
   moment every one of them has a price. A coin's price at a moment is its last close at or before it, carried two steps
   at most (one coin's hour falls a few minutes off another's; a day a source skipped); a moment some coin has no price
   for is left out. `flat` (the wallets' tokens with no history here) is added at every moment, as it is worth today.
   The line ends on the list's prices at `now` — the total over the chart — in the line's own step: the last moment's
   value replaced where `now` falls in it, a new moment where it falls after. A dollar coin whose file did not come is
   held at its price: a dollar either way — and a stablecoin is a dollar before its first close and across a gap too,
   so its short history (the list's dollar coins carry a year of closes, Bitcoin ten) never cuts the line's start. A
   coin whose closes did not come leaves the line empty (`missing`): a line without it would be someone else's
   holdings. A coin the list keeps no history for yet (the board's `chart: false`: new to the list, its file not
   written for a run or more) is held at today's worth throughout, as the wallets' other tokens are, and named in
   `flat`: found by the review of 16 December, one such coin left every span without a chart. `from` is where the span's window opens (the last day of an hourly week, the last 30 or 365 days, or the
   whole history); `cut` says a coin's history starts later than another's, so the line starts later than the
   longest one could. */
function cxHomeSeries(lines, files, range, now, flat = 0) {
  const hourly = range === "24H" || range === "1W", weekly = range === "ALL";
  const step = hourly ? 3600 : weekly ? 7 * 86400 : 86400;
  const fixed = [], moving = [], missing = [], flatIds = [];
  for (const l of lines || []) {
    const doc = files && files[l.id];
    let pts = [];
    if (hourly) {
      const sp = doc && doc.spark7, end = Number(doc && doc.spark_end);
      if (Array.isArray(sp) && sp.length > 1 && end > 0) {
        // The coin page's own reading of the week (cxSeries): CoinGecko's seven-day line is a price an hour (the
        // builder keeps at most 168), so its points go an hour apart back from its end and each takes the hour it
        // falls in. A coin listed this week covers its own days, not the whole week, and no point is stamped with an
        // hour still to come (the review of 16 December: 73 hourly points stretched over seven days showed a day's
        // 33% rise as 14%; a point rounded up to the next hour carried the price now and opened 24H 20 minutes short).
        pts = sp.map((v, i) => [Math.floor((end - (sp.length - 1 - i) * 3600) / 3600) * 3600, Number(v)]);
      }
    } else {
      const rows = doc && (weekly ? doc.weekly : doc.daily);
      if (Array.isArray(rows)) pts = rows.map((r) => [Number(r[0]), Number(r[4])]);
    }
    pts = pts.filter((p) => p[0] > 0 && p[1] > 0 && Number.isFinite(p[1])).sort((a, b) => a[0] - b[0]);
    if (pts.length) moving.push({ l, pts });
    else if (l.cash) fixed.push(l);
    else if (l.chart === false) { fixed.push(l); flatIds.push(l.id); }
    else missing.push(l.id);
  }
  const base = fixed.reduce((s2, l) => s2 + l.value, 0) + (flat > 0 ? flat : 0);
  const live = (lines || []).reduce((s2, l) => s2 + l.value, 0) + (flat > 0 ? flat : 0);
  const out = { t: [], v: [], missing, flat: flatIds, step, live, from: 0, start: null, cut: false, late: false };
  if (missing.length || !(lines || []).length) return out;
  const firsts = moving.filter((m) => !m.l.cash).map((m) => m.pts[0][0]);
  const cashFirsts = moving.filter((m) => m.l.cash).map((m) => m.pts[0][0]);
  const start = firsts.length ? Math.max(...firsts) : cashFirsts.length ? Math.min(...cashFirsts) : null;
  const grid = start == null ? [] : [...new Set(moving.flatMap((m) => m.pts.map((p) => p[0])))]
    .filter((t) => t >= start).sort((a, b) => a - b);
  const at = moving.map(() => 0);
  for (const g of grid) {
    let total = base, ok = true;
    moving.forEach((m, k) => {
      while (at[k] + 1 < m.pts.length && m.pts[at[k] + 1][0] <= g) at[k] += 1;
      const p = m.pts[at[k]];
      // What was held at that moment: a DCA plan's later buys taken back off (cxAmtAt).
      if (m.l.cash) total += cxAmtAt(m.l, g) * p[1];     // before its first close, its first; across a gap, its last
      else if (p[0] > g || g - p[0] > 2 * step) ok = false;
      else total += cxAmtAt(m.l, g) * p[1];
    });
    if (ok) { out.t.push(g); out.v.push(total); }
  }
  // Now, in the line's step: the hour, the UTC day, or the week's Monday (the weekly candles' own key).
  const dayN = Math.floor(now / 86400);
  const end = !(now > 0) ? null : weekly ? (dayN - ((dayN + 3) % 7)) * 86400 : Math.floor(now / step) * step;
  if (end != null) {
    if (!out.t.length || end > out.t[out.t.length - 1]) { out.t.push(end); out.v.push(live); }
    else out.v[out.v.length - 1] = live;
  }
  if (out.t.length < 2) return Object.assign(out, { t: [], v: [] });
  const last = out.t[out.t.length - 1];
  const span = { "24H": 86400, "1W": 7 * 86400, "1M": 30 * 86400, "1Y": 365 * 86400 }[range];
  const from = span ? out.t.findIndex((x) => x >= last - span) : 0;
  out.from = Math.max(0, Math.min(from, out.t.length - 2));
  out.start = out.t[0];
  // The line starts inside the span's window (a coin newer than the span): the move is from its start, and says so.
  out.late = !!span && out.t[0] > last - span + 2 * step;
  out.cut = firsts.length > 1 && Math.max(...firsts) - Math.min(...firsts) > 2 * step;
  return out;
}

/* What the move beside the balance is measured over: the span picked, or, when the line starts inside the span's
   window, since its first moment (an hour on the reader's clock for 24H and 1W, a day otherwise). Found by the review
   of 16 December: a coin with 100 days of closes read "up 100% 1Y" over 99 days. */
function cxHomeSpanLabel(s, range) {
  if (!s || !s.late || !(s.t[s.from] > 0)) return range === "ALL" ? "All" : range;
  const at = new Date(s.t[s.from] * 1000), hm = { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" };
  return "since " + (s.step < 86400
    ? (typeof tzTime === "function" ? tzTime(at, hm) : at.toLocaleString("en-US", hm))
    : at.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" }));
}

/* The move over the span picked: from where its window opens to the line's end (pure). */
function cxHomeMove(s) {
  if (!s || s.v.length < 2) return { chg: null, pct: null };
  const a = s.v[s.from], b = s.v[s.v.length - 1];
  return { chg: b - a, pct: a > 0 ? ((b - a) / a) * 100 : null };
}

/* The move beside the balance, the app's way: an arrow, the dollars and the percent in the move's colour, then what it
   is measured over. The arrow is drawn, not read: the words say which way. */
function cxHomeChgHTML(chg, pctv, label) {
  const tail = label ? ` <span class="cx-home-span">${cxEsc(label)}</span>` : "";
  if (chg == null || !Number.isFinite(chg)) return tail.trim();
  const cls = chg > 0 ? "cx-up" : chg < 0 ? "cx-down" : "cx-flat";
  const arrow = chg > 0 ? "↗" : chg < 0 ? "↘" : "";
  const word = chg > 0 ? "up " : chg < 0 ? "down " : "unchanged ";
  const p = pctv != null && Number.isFinite(pctv) ? ` (${Math.abs(pctv).toFixed(2)}%)` : "";
  return `<span class="${cls}">${arrow ? `<i class="cx-arrow" aria-hidden="true">${arrow}</i>` : ""}<span class="cx-sr">${word}</span>${cxCents(Math.abs(chg))}${p}</span>${tail}`;
}

/* What the line under the balance is, in words, with what it leaves out: short, under a chart that says the rest. */
function cxHomeNoteHTML(p, s, range, unread = 0, partly = 0) {
  const unit = range === "24H" || range === "1W" ? "hour" : range === "ALL" ? "week" : "day";
  const parts = [`Your coins as they are now, at each ${unit}’s prices: as if held all along, not what you held then.`];
  if ((s.cut || s.late) && s.start) {
    const one = p.lines.filter((l) => !l.cash).length === 1;
    parts.push(`It starts on ${cxDay(s.start)}, when ${one ? "your coin’s prices begin" : "all your coins have a price"}.`);
  }
  if (p.other > 0) {
    parts.push(`${p.otherN === 1 ? "One token" : `${p.otherN} tokens`} in your wallets priced by the explorer
      (${cxCents(p.other)}) ${p.otherN === 1 ? "counts" : "count"} at today’s worth throughout.`);
  }
  if (unread > 0) {
    parts.push(`${unread === 1 ? "One of your wallets" : `${unread} of your wallets`} could not be read just now and
      ${unread === 1 ? "is" : "are"} not counted (the Watchlist says why).`);
  }
  if (partly > 0) {
    parts.push(`Part of ${partly === 1 ? "one of your wallets" : `${partly} of your wallets`} could not be read just now
      (the Watchlist says which part).`);
  }
  if (s.flat && s.flat.length) {
    const names = s.flat.map((id) => cxEsc((p.lines.find((l) => l.id === id) || { name: id }).name));
    parts.push(`${names.join(", ")} ${s.flat.length === 1 ? "has" : "have"} no price history here yet and
      ${s.flat.length === 1 ? "counts" : "count"} at today’s worth throughout.`);
  }
  if (s.missing.length) {
    const names = s.missing.map((id) => (p.lines.find((l) => l.id === id) || { name: id }).name);
    parts.push(`Waiting for the prices of ${names.map(cxEsc).join(", ")}.`);
  } else {
    parts.push("Drag to go back in time; pinch or scroll to zoom.");
  }
  return parts.join(" ");
}

/* What the saved wallets hold of each coin of the list, as this visit read them. */
function cxHomeWalletAmts(coins) {
  const m = new Map();
  for (const read of cxHomeReads()) {
    for (const r of cxWalletValue(read, coins).priced) if (r.coin && r.amount > 0) m.set(r.coin, (m.get(r.coin) || 0) + r.amount);
  }
  return m;
}

/* The add-a-coin form: a coin of the list (wrapped coins left out, as the strips leave them out), the amount held and,
   if the reader likes, the average price paid. A coin already held fills in what was saved for it. */
function cxHomeFormHTML(d, open) {
  const coins = ((d && d.coins) || []).filter((c) => c.kind !== "wrapped" && c.price > 0)
    .slice().sort((a, b) => (a.rank || 1e9) - (b.rank || 1e9));
  if (!coins.length) return "";
  const held = cxHoldings(), f = CX.homeForm, inWal = cxHomeWalletAmts((d && d.coins) || []);
  const pick = coins.some((c) => c.id === f.coin) ? f.coin : coins[0].id;
  const h = held[pick], mine = f.coin === pick;
  // A draft is what the reader typed, an emptied box included (""); null is no draft, and the saved holding fills in.
  // Found by the review of 16 December: "" stood for no draft, so a cost the reader had cleared came back on the next
  // redraw (a wallet read, the poll) and Save kept it.
  const amt = mine && f.amt != null ? f.amt : h ? String(h.amt) : "";
  const cost = mine && f.cost != null ? f.cost : h && h.cost ? String(h.cost) : "";
  const sym = (coins.find((c) => c.id === pick) || {}).sym;
  const plan = h && cxDcaPlan(h.dca);
  const dcaV = {
    usd: mine && f.dca_usd != null ? f.dca_usd : plan ? String(plan.usd) : "",
    every: mine && f.dca_every != null ? f.dca_every : plan ? plan.every : "day",
    start: mine && f.dca_start != null ? f.dca_start : plan ? cxDayStr(plan.start) : "" };
  const said = h ? cxDcaSaidHTML(cxHeldNow({ [pick]: h })[pick], sym) : "";
  // A coin the wallets hold is counted already: what is typed is added to it (found by the review of 16 December, a
  // reader recording what they paid for a wallet's coins counted them twice and was not told).
  const w = inWal.get(pick);
  const wal = w ? `<p class="cx-note cx-home-hint">Your wallets hold ${cxWalletAmt(w)} ${cxEsc(sym)}, counted already: an
      amount typed here is added to it, for coins held elsewhere (on an exchange, say).</p>` : "";
  return `<form class="cx-home-form" id="cx-home-form" data-cx-home-form novalidate${open ? "" : " hidden"}>
    <label><span>Coin</span><select name="coin">${coins.map((c) => `<option value="${escapeAttr(c.id)}"${c.id === pick ? " selected" : ""}>${cxEsc(c.name)} (${cxEsc(c.sym)})${held[c.id] ? " · held" : ""}${inWal.get(c.id) ? " · in your wallets" : ""}</option>`).join("")}</select></label>
    <label><span>Amount held</span><input type="number" inputmode="decimal" step="any" min="0" name="amt" value="${escapeAttr(amt)}" placeholder="0.00"></label>${wal}
    <label><span>Average price paid, in dollars (optional)</span><input type="number" inputmode="decimal" step="any" min="0" name="cost" value="${escapeAttr(cost)}"></label>
    ${cxDcaFieldsHTML(dcaV, sym)}${said ? `<p class="cx-note">${said}</p>` : ""}
    <div class="cx-hold-act"><button type="submit" class="cx-rng on">Save</button>${h ? `<button type="button" class="cx-rng" data-cx-home-rm>Remove ${cxEsc(sym)}</button>` : ""}</div>
    <p class="cx-note" data-cx-home-say role="status" aria-live="polite">${cxEsc(CX.homeSay || "")}</p>
  </form>`;
}

/* The top of the Markets tab. Nothing held: the balance at nothing and the form to add a coin. Something held: the
   balance, the chart (drawn by cxDrawHome, which writes the move over the span picked beside the balance, from the
   line itself, so the number and the chart under it never disagree) with its spans, what the line is, and the crypto
   and the cash, each opening to its coins. */
function cxHomeHTML(d) {
  const p = cxHomeCoins(cxHeldNow(), cxHomeReads(), (d && d.coins) || []);
  const member = !(d && d.locked && d.locked.reads);
  const nWal = member ? cxWallets().length : 0;
  const has = p.lines.length > 0 || p.other > 0;
  const open = !has || CX.homeForm.open;
  const head = `<div class="cx-home-k">Your crypto <span class="cx-asof">this browser only</span></div>
    <b class="cx-home-total" data-cx-home-total>${cxCents(p.total)}</b>
    <div class="cx-home-chg" data-cx-home-chg></div>`;
  const wallets = `<button type="button" class="cx-rng" data-cx-home-wallets>${nWal ? `Your wallets (${nWal})` : "Add a wallet"}</button>`;
  if (!has) {
    const reading = nWal > 0 && cxWallets().some((a) => !CX.wal[a] || CX.wal[a].state === "reading");
    return `<section class="card cx-home cx-home-empty" data-cx-home aria-label="Your crypto">${head}
      <p class="cx-home-intro">${reading ? `Reading your ${nWal === 1 ? "wallet" : `${nWal} wallets`} from the chain…`
        : `Add the coins you hold${member ? ", or a wallet’s public address," : ""} to see what they are worth, how that has moved, and a chart of it you can drag back through time.`}</p>
      <div class="cx-home-act">${wallets}</div>${cxHomeFormHTML(d, true)}</section>`;
  }
  const li = (l) => `<li><a href="#crypto/${encodeURIComponent(l.id)}">${cxIcon(l, 24)}
      <span class="cx-home-name"><b>${cxEsc(l.name)}</b><small>${cxWalletAmt(l.amt)} ${cxEsc(l.sym)}${l.wal > 0 && l.amt - l.wal > 1e-12 ? ` · ${cxWalletAmt(l.wal)} in your wallets` : ""}</small></span>
      <span class="cx-home-val"><b>${cxCents(l.value)}</b>${cxPct(l.chg)}</span></a></li>`;
  const crypto = p.lines.filter((l) => !l.cash), cash = p.lines.filter((l) => l.cash);
  const other = p.other > 0 ? `<li class="cx-home-other"><span>${p.otherN === 1 ? "One token" : `${p.otherN} tokens`} in your wallets, priced by the explorer</span><b>${cxCents(p.other)}</b></li>` : "";
  const row = (key, label, sum, list, extra, none) => `<details class="cx-home-row" data-cx-home-row="${key}"${CX.homeOpen[key] ? " open" : ""}>
      <summary><span>${label}</span><b>${cxCents(sum)}</b></summary><ul>${list.map(li).join("")}${extra}${list.length || extra ? "" : `<li class="cx-note">${none}</li>`}</ul></details>`;
  const ranges = CX_HOME_RANGES.map((r) => `<button type="button" class="cx-rng${CX.homeRange === r ? " on" : ""}" data-cx-home-range="${r}"
      aria-pressed="${CX.homeRange === r}">${r === "ALL" ? "All" : r}</button>`).join("");
  return `<section class="card cx-home" data-cx-home aria-label="Your crypto">${head}
    <div class="cx-home-chart" data-cx-home-chart><div class="cx-chart-wait">Drawing your chart…</div></div>
    <div class="cx-ranges cx-home-ranges" role="group" aria-label="Span of the chart">${ranges}</div>
    <p class="cx-note cx-home-note" data-cx-home-note>${CX.homeNote || ""}</p>
    <div class="cx-home-rows">${row("crypto", "Crypto", p.crypto, crypto, other, "No coins besides stablecoins.")}${row("cash", "Cash <small>stablecoins</small>", p.cash, cash, "", p.other > 0 ? "None of the list’s dollar coins." : "No stablecoins held.")}</div>
    <div class="cx-home-act"><button type="button" class="cx-rng${open ? " on" : ""}" data-cx-home-add aria-expanded="${open}"
      aria-controls="cx-home-form">Add or change a coin</button>${wallets}</div>${cxHomeFormHTML(d, open)}</section>`;
}

/* Seconds to add to a moment so that TradingView's library, which reads every time as UTC, draws it on the site's
   clock: the zone picked in Settings where there is one (every other time on the site is printed in it, tzTime),
   else this device's own. Worked out for each moment, so the hours either side of a change of the clocks each get
   their own offset. */
function cxClockShift(t) {
  const tz = typeof settings === "function" ? (settings() || {}).tz : "";
  if (tz) {
    try {
      if (!cxClockShift._f || cxClockShift._f.tz !== tz) {
        cxClockShift._f = { tz, fmt: new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric",
          month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" }) };
      }
      const p = {};
      for (const x of cxClockShift._f.fmt.formatToParts(new Date(t * 1000))) p[x.type] = Number(x.value);
      const wall = Date.UTC(p.year, p.month - 1, p.day, p.hour % 24, p.minute, p.second) / 1000;
      if (isFinite(wall)) return Math.round(wall - Math.floor(t));
    } catch (e) { /* a zone this browser does not know: the device's own */ }
  }
  return -new Date(t * 1000).getTimezoneOffset() * 60;
}

/* The line's points on the reader's clock (pure): the library labels its times as UTC, so an hour's line is moved into
   the site's time first (cxClockShift), and `from` is where the span's window opens. The night the clocks go back, two hours read the same
   on the reader's clock: the later one stands, as it may be the price now (the review of 16 December: kept the
   earlier, a 24H line drawn that night in New York ended an hour stale). */
function cxHomeData(s, hourly) {
  const shift = (t) => (hourly ? t + cxClockShift(t) : t);
  const data = [];
  s.t.forEach((t, i) => {
    const time = shift(t), last = data[data.length - 1];
    if (last && time <= last.time) { if (time === last.time) last.value = s.v[i]; return; }
    data.push({ time, value: s.v[i] });
  });
  const opens = shift(s.t[s.from]);
  return { data, from: Math.max(0, data.findIndex((x) => x.time >= opens)) };
}

/* The chart: the line as TradingView draws it — the dates along the bottom to drag back through, a pinch or a wheel to
   zoom, the price on the right — opening on the span picked, or on the window the reader left it at. A finger drawn
   up or down the chart still scrolls the page (only a sideways drag moves the chart). The balance over the chart
   follows the crosshair: the worth at that moment, and the move from it to now. Times are drawn in the reader's own
   clock: the library labels its times as UTC, so an hour's line is moved into local time first. */
async function cxDrawHome(el) {
  const box = el && el.querySelector("[data-cx-home-chart]");
  if (!box) return;
  CX.homeDraw += 1;
  const me = CX.homeDraw;
  const d = CX.board || {};
  let p = cxHomeCoins(cxHeldNow(), cxHomeReads(), d.coins);
  const range = CX.homeRange;
  await Promise.all(p.lines.filter((l) => l.chart !== false).map((l) => cxEnsureFile(l.id)));   // no file to ask for
  if (me !== CX.homeDraw || !el.isConnected) return;
  // Again with the files in hand: a DCA plan's buys are priced at each day's close from them.
  p = cxHomeCoins(cxHeldNow(), cxHomeReads(), d.coins);
  const files = {};
  p.lines.forEach((l) => { files[l.id] = CX.file[l.id] ? CX.file[l.id].doc : null; });
  const s = cxHomeSeries(p.lines, files, range, Number(d.updated) || Math.floor(Date.now() / 1000), p.other);
  const note = el.querySelector("[data-cx-home-note]");
  // A saved wallet with no answer to count (its read failed, or the server turned it away) is said, not left out quietly.
  const unread = cxWallets().filter((a) => { const st = CX.wal[a]; return st && !st.data && st.state !== "reading"; }).length;
  // Kept for the next drawing of the top (the poll's, every five minutes), which starts with it rather than an empty
  // line: found by the review of 16 December, when the coin files had to be fetched again the note filled a moment
  // after the poll had put the scroll back, and everything under it moved 52 pixels up and down again.
  const partly = cxHomeReads().filter((read) => read.missing && read.missing.length).length;
  if (note) note.innerHTML = CX.homeNote = cxHomeNoteHTML(p, s, range, unread, partly);
  const total = el.querySelector("[data-cx-home-total]"), chg = el.querySelector("[data-cx-home-chg]");
  const label = cxHomeSpanLabel(s, range);
  const move = s.v.length > 1 ? cxHomeMove(s) : range === "24H" && p.dayPct != null ? { chg: p.day, pct: p.dayPct } : { chg: null, pct: null };
  const rest = () => {
    if (total) total.textContent = cxCents(p.total);
    if (chg) chg.innerHTML = cxHomeChgHTML(move.chg, move.pct, label);
  };
  rest();
  const drop = () => { if (CX.homeChart) { try { CX.homeChart.remove(); } catch (e) { /* gone with its box */ } CX.homeChart = null; } };
  if (s.t.length < 2) {
    drop();
    box.innerHTML = `<div class="cx-chart-wait">${s.missing.length ? "Waiting for your coins’ prices." : "Not enough prices yet to draw a line."}</div>`;
    return;
  }
  const lwc = typeof loadLightweightCharts === "function" ? await loadLightweightCharts() : null;
  if (me !== CX.homeDraw || !el.isConnected) return;
  drop();
  if (!lwc) { box.innerHTML = `<div class="cx-chart-wait">The chart did not load; it is tried again when the page next opens.</div>`; return; }
  box.innerHTML = "";
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const gold = tok("--gold", "#F5B93B");
  const hourly = range === "24H" || range === "1W";
  const { data, from } = cxHomeData(s, hourly);
  const chart = lwc.createChart(box, {
    autoSize: true,
    layout: { background: { type: "solid", color: "transparent" }, textColor: tok("--text-mute", "#8a8375"),
      fontFamily: tok("--font-sans", "sans-serif"), fontSize: 11, attributionLogo: true },
    grid: { vertLines: { visible: false }, horzLines: { color: tok("--border-soft", "#1d1b19") } },
    rightPriceScale: { borderVisible: false, scaleMargins: { top: 0.14, bottom: 0.06 } },
    timeScale: { borderVisible: false, timeVisible: hourly, secondsVisible: false, fixLeftEdge: true, fixRightEdge: true,
      lockVisibleTimeRangeOnResize: true },
    crosshair: { mode: lwc.CrosshairMode.Magnet },
    handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
    handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true },
    kineticScroll: { touch: true, mouse: false },
    // A finger held on the chart reads it; once lifted, a swipe scrolls the page again (the library's default keeps
    // the crosshair until the next tap, and the page will not scroll over the chart until then).
    trackingMode: { exitMode: lwc.TrackingModeExitMode.OnTouchEnd },
    localization: { locale: "en-US", priceFormatter: (v) => cxUsdR(v) },
  });
  CX.homeChart = chart;
  const series = chart.addSeries(lwc.AreaSeries, { lineColor: gold, lineWidth: 2, topColor: cxAlpha(gold, 0.3),
    bottomColor: cxAlpha(gold, 0), priceLineVisible: false, lastValueVisible: true, crosshairMarkerRadius: 4 });
  series.setData(data);
  const when = (time) => new Date(time * 1000).toLocaleString("en-US", hourly
    ? { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "UTC" }
    : { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
  const now = data[data.length - 1].value;
  chart.subscribeCrosshairMove((param) => {
    const pt = param && param.time != null && param.seriesData ? param.seriesData.get(series) : null;
    if (!pt || !(pt.value > 0)) { rest(); return; }
    if (total) total.textContent = cxCents(pt.value);
    if (chg) chg.innerHTML = cxHomeChgHTML(now - pt.value, ((now - pt.value) / pt.value) * 100, `since ${range === "ALL" ? "the week of " : ""}${when(pt.time)}`);
  });
  // The window: the span's own, or the one the reader dragged to (kept at the line's end if it was there).
  const ts = chart.timeScale(), n = data.length;
  const win = CX.homeWin && CX.homeWin.range === range ? CX.homeWin : null;
  const width = win ? win.to - win.from : n - 1 - from;
  ts.setVisibleLogicalRange(win && !win.atEnd ? { from: win.from, to: win.to } : { from: n - 1 - width, to: n - 1 });
  ts.subscribeVisibleLogicalRangeChange((r) => {
    if (r && me === CX.homeDraw) CX.homeWin = { range, from: r.from, to: r.to, atEnd: r.to >= n - 1.5 };
  });
}

/* The top drawn again in place (a coin saved or removed, a wallet read): its listeners go with the old one. */
function cxHomeRedraw() {
  if (typeof document === "undefined" || !document) return;
  const el = document.querySelector("#crypto-body [data-cx-home]");
  if (!el || !CX.board) return;
  const wrap = document.createElement("div");
  wrap.innerHTML = cxHomeHTML(CX.board).trim();
  const fresh = wrap.firstElementChild;
  if (!fresh) return;
  el.replaceWith(fresh);
  cxWireHome(fresh);
  cxDrawHome(fresh);
}

/* A redraw asked for by each wallet read, run once they stop arriving. */
function cxHomeSoon() {
  if (typeof setTimeout !== "function") return;
  clearTimeout(CX.homeSoon);
  CX.homeSoon = setTimeout(cxHomeRedraw, 400);
}

function cxWireHome(el) {
  if (!el) return;
  el.addEventListener("click", (ev) => {
    const rng = ev.target.closest("[data-cx-home-range]");
    if (rng) {
      CX.homeRange = rng.dataset.cxHomeRange;
      CX.homeWin = null;
      el.querySelectorAll("[data-cx-home-range]").forEach((b) => {
        b.classList.toggle("on", b === rng);
        b.setAttribute("aria-pressed", String(b === rng));
      });
      cxDrawHome(el);
      return;
    }
    const add = ev.target.closest("[data-cx-home-add]");
    if (add) {
      const form = el.querySelector("[data-cx-home-form]");
      if (!form) return;
      const open = form.hidden;
      form.hidden = !open;
      CX.homeForm.open = open;
      add.classList.toggle("on", open);
      add.setAttribute("aria-expanded", String(open));
      if (open) { const sel = form.querySelector("select"); if (sel) sel.focus(); }
      return;
    }
    if (ev.target.closest("[data-cx-home-rm]")) {
      const form = el.querySelector("[data-cx-home-form]");
      if (!form) return;
      cxSetHolding(form.coin.value, 0, 0);
      CX.homeForm = { open: true, coin: form.coin.value, amt: null, cost: null };
      CX.homeSay = "";
      cxHomeRedraw();
      if (CX.tab === "watch") cxRedrawList();
      return;
    }
    // The wallets live on the Watchlist (their form, each wallet's coins, what is and is not shared): open it there.
    if (ev.target.closest("[data-cx-home-wallets]")) {
      const tab = document.querySelector('#crypto-body [data-cx-tab="watch"]');
      if (tab) tab.click();
      const card = document.querySelector("#crypto-body .cx-wals");
      if (card) card.scrollIntoView({ behavior: state.quiet ? "auto" : "smooth", block: "start" });
    }
  });
  // A coin picked fills in what was saved for it; the draft outlives the page's five-minute redraw.
  el.addEventListener("change", (ev) => {
    const sel = ev.target.closest("[data-cx-home-form] select[name=coin]");
    if (!sel) return;
    CX.homeForm = { open: true, coin: sel.value, amt: null, cost: null };
    const form = el.querySelector("[data-cx-home-form]");
    if (!form) return;
    const wrap = document.createElement("div");
    wrap.innerHTML = cxHomeFormHTML(CX.board, true).trim();
    if (wrap.firstElementChild) {
      form.replaceWith(wrap.firstElementChild);
      const again = el.querySelector("[data-cx-home-form] select[name=coin]");
      if (again) again.focus();
    }
  });
  el.addEventListener("input", (ev) => {
    const f = ev.target.closest("[data-cx-home-form]");
    if (!f || !ev.target.name || ev.target.name === "coin") return;
    CX.homeForm = Object.assign({}, CX.homeForm, { open: true, coin: f.coin.value, [ev.target.name]: String(ev.target.value).slice(0, 40) });
  });
  el.addEventListener("submit", (ev) => {
    const form = ev.target.closest("[data-cx-home-form]");
    if (!form) return;
    ev.preventDefault();
    const amt = parseFloat(form.amt.value), cost = parseFloat(form.cost.value);
    if (!(amt > 0 && Number.isFinite(amt))) {
      CX.homeSay = "Type the amount you hold. To take a coin off, pick it and press Remove.";
      const say = form.querySelector("[data-cx-home-say]");
      if (say) say.textContent = CX.homeSay;
      return;
    }
    cxSetHolding(form.coin.value, amt, cost, cxDcaFromForm(form));
    CX.homeForm = { open: false, coin: "", amt: null, cost: null };
    CX.homeSay = "";
    cxHomeRedraw();
    if (CX.tab === "watch") cxRedrawList();
  });
  el.addEventListener("toggle", (ev) => {
    const row = ev.target && ev.target.closest ? ev.target.closest("[data-cx-home-row]") : null;
    if (row) CX.homeOpen[row.dataset.cxHomeRow] = row.open;
  }, true);
}

/* ---------- the room ---------- */
/* HOW MANY COINS, FROM THE LIST ITSELF (30 December 2026). The heading is written in index.html and went on saying "the
   top 100 coins" after the list grew to 250 (crypto_build.TOP). */
function cxTopCount(n) {
  const sub = document.querySelector("#view-crypto > .section-title .sub"), t = sub && sub.firstChild;
  if (t && t.nodeType === 3) t.nodeValue = t.nodeValue.replace(/\btop \d+ coins\b/, `top ${n} coins`);
}

async function renderCrypto(ask) {
  const host = document.getElementById("crypto-body");
  if (!host) return;
  // The board in hand is drawn at once while it is fresh (cxPoll asks for the next one): a tapped coin used to wait for
  // the network before its page came, and so did the list on the way back.
  const held = ask !== true && CX.board && CX.boardWho === cxWho() && Date.now() - CX.boardAt < CX_POLL_MS;
  const got = held ? { data: CX.board } : await fetchJSON(() => paidFetch("crypto.json"), "crypto");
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
  if (!held) cxKeep(d);
  cxTopCount(d.coins.length);
  setStandaloneSource(`Prices: ${d.list_source || "CoinGecko"} · candles: ${(d.attribution && d.attribution.candles || []).join(", ") || "—"}`,
                      `Crypto · ${cxAgo(d.updated)}`);
  const coin = state.cryptoCoin ? (d.coins || []).find((c) => c.id === state.cryptoCoin) : null;
  // A coin past the list (a search hit from the index): its short page, when the index knows it.
  const lite = state.cryptoCoin && !coin ? ((await cxLoadIndex()) || { rows: [] }).rows.find((r) => r.id === state.cryptoCoin) : null;
  if (state.cryptoCoin && coin) {
    host.innerHTML = cxNavHTML("markets") + cxCoinHTML(d, coin);
    cxWireCoin(host, d, coin);
    cxLoadCoin(host, coin);
  } else if (state.cryptoCoin && !coin) {
    host.innerHTML = cxNavHTML("markets") + (lite ? cxLiteHTML(lite) : cxLiteWaitHTML());
    cxLoadOffList(host, state.cryptoCoin, lite, d);
  } else if (state.cryptoTab === "news") {
    host.innerHTML = cxNavHTML("news") + cxNewsHTML(d.news || [], "The crypto press, newest first");
  } else {
    if (state.cryptoCoin && !coin) state.cryptoCoin = "";
    host.innerHTML = cxNavHTML("markets") + cxMarketHTML(d);
    cxWireMarket(host);
  }
  cxPoll();
}

/* The Crypto page's tabs: the market, the news, and Rocket Radar — its own page on the Crypto page since 15 December
   2026 (the owner), drawn by memes.js under this same row (memes.js calls this; its room brings this file). */
function cxNavHTML(on = "markets") {
  const tab = (key, label, href) => `<a class="cx-tab${on === key ? " on" : ""}" href="${href}"
    ${on === key ? 'aria-current="page"' : ""}>${label}</a>`;
  return `<nav class="cx-tabs" aria-label="Crypto">
    ${tab("markets", "Markets", "#crypto")}${tab("news", "News", "#crypto/news")}${tab("radar", "Rocket Radar", "#crypto/rocket-radar")}</nav>`;
}

/* Every five minutes while the page is on screen: the list moves, a coin's page keeps its chart. The build itself
   runs every five minutes, so polling faster would only fetch the same file again. On a coin's page only the price
   line is touched — redrawing the chart under a reader who is reading it, or has zoomed into it, would throw away
   what they were looking at. A hidden tab polls nothing. */
const CX_POLL_MS = 300000;
//: Whose copy it is: a member's carries the reads, so a sign-in or a plan that starts asks again.
const cxWho = () => `${boardMemWho()}|${isWalled()}`;
function cxKeep(d) { CX.board = d; CX.boardAt = Date.now(); CX.boardWho = cxWho(); }
function cxPoll() {
  if (CX.polled) return;
  CX.polled = setInterval(async () => {
    if (state.view !== "crypto" || document.hidden) return;
    if (state.cryptoCoin) {
      const got = await fetchJSON(() => paidFetch("crypto.json"), "crypto");
      if (!got.data) return;
      const was = new Map(((CX.board && CX.board.coins) || []).map((x) => [x.id, x.price]));
      cxKeep(got.data);
      const c = (got.data.coins || []).find((x) => x.id === state.cryptoCoin);
      const el = document.querySelector(".cx-coin-price");
      if (c && el) {
        el.innerHTML = `${cxUsd(c.price)} ${cxPct(c.chg_24h)}`;
        const mv = cxMoves(was, [c])[c.id];
        el.classList.remove("cx-tick-up", "cx-tick-down");
        if (mv) { void el.offsetWidth; el.classList.add(`cx-tick-${mv}`); }
      }
      return;
    }
    const y = window.scrollY, q = CX.q;
    const was = new Map(((CX.board && CX.board.coins) || []).map((x) => [x.id, x.price]));
    CX.stripDrawn = true;
    await renderCrypto(true);
    CX.q = q;
    window.scrollTo(0, y);
    const moved = cxMoves(was, (CX.board && CX.board.coins) || []);
    document.querySelectorAll("[data-cx-tick]").forEach((row) => {
      const mv = moved[row.dataset.cxTick];
      if (mv) row.classList.add(`cx-tick-${mv}`);
    });
  }, CX_POLL_MS);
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
  const m = d.market || {};
  const alt = m.altseason;
  const altTile = alt ? `<div class="cx-stat" title="How many of the ${alt.of} largest coins beat Bitcoin over the last ${alt.days} days: 75 or more is an altcoin season, 25 or under is Bitcoin’s">
      <span class="cx-stat-k">Altcoin season</span>
      <span class="cx-stat-v"><b>${alt.index}</b> <span class="cx-fng-l">${cxEsc(alt.label)}</span></span></div>` : "";
  const trendTile = m.btc_up == null ? "" : `<div class="cx-stat" title="Where Bitcoin closed against its 200-day average: the market’s long trend, which the outlook reads every coin against">
      <span class="cx-stat-k">Bitcoin’s trend</span>
      <span class="cx-stat-v ${m.btc_up ? "cx-up" : "cx-down"}">${m.btc_up ? "Above" : "Below"} its 200-day</span></div>`;
  const rec = cxRecordLine(d.read_record);
  return `${cxHomeHTML(d)}
    <div class="cx-hero">
      <h2 class="cx-title">Crypto market</h2>
      <div class="cx-stats" tabindex="0" role="group" aria-label="The market in numbers">${tiles}${fngTile}${altTile}${trendTile}</div>
    </div>
    ${cxMarketReportHTML(d)}
    ${cxStripHTML("Today’s most traded", cxMostTraded(d))}
    ${cxStripHTML("Top movers", cxTopMovers(d))}
    <div class="cx-bar">
      <div class="cx-filters" role="tablist" aria-label="Which coins">
        ${[["all", "All coins"], ["heatmap", "Heatmap"], ["signals", "Signals"], ["onchain", "On-chain"], ["compare", "Compare"], ["gainers", "Top gainers"], ["losers", "Top losers"],
           ["trending", "Trending"], ["watch", "Watchlist"], ["guide", "Guide"]]
          .map(([k, l]) => `<button type="button" class="cx-filter${CX.tab === k ? " on" : ""}" data-cx-tab="${k}" role="tab"
            aria-selected="${CX.tab === k}">${l}</button>`).join("")}
      </div>
      <label class="cx-search"${CX_PANEL_TABS.includes(CX.tab) ? " hidden" : ""}>${icon("search", 14)}<input type="search" placeholder="Search any coin" aria-label="Search any coin"
        value="${escapeAttr(CX.q)}" data-cx-q autocomplete="off" spellcheck="false"></label>
    </div>
    ${cxScreenHTML(d)}
    <div class="cx-table-wrap" data-cx-table>${cxListHTML(d)}</div>
    ${rec ? `<div class="cx-record-line">${rec}</div>` : ""}
    ${cxNewsHTML((d.news || []).slice(0, 8), "Latest headlines", true)}
    ${cxFootHTML(d, true)}`;
}

/* THE MARKET'S DAY (the owner's "game report", for the whole market): where the market stands — its fear or greed,
   Bitcoin's trend, whose season it is — how many coins rate bullish or bearish on the indicator board and moved up
   or down today, and, for members, which coins the daily reports lean on for the week ahead. Every line counts
   what the page already holds; nothing here is a new number. */
function cxMarketReportHTML(d) {
  const coins = (d.coins || []).filter((c) => c.kind === "coin");
  if (coins.length < 10) return "";
  const m = d.market || {};
  const fng = (d.fng || []).slice(-1)[0];
  const parts = [];
  if (m.btc_up != null) parts.push(`Bitcoin ${m.btc_up ? "above" : "below"} its 200-day average`);
  if (fng) parts.push(`Fear &amp; Greed ${fng.value} (${cxEsc(fng.label)})`);
  if (m.altseason) parts.push(`${cxEsc(m.altseason.label)} (altcoin index ${m.altseason.index})`);
  const bull = coins.filter((c) => /bullish/i.test(c.tech || "")).length;
  const bear = coins.filter((c) => /bearish/i.test(c.tech || "")).length;
  const rated = coins.filter((c) => c.tech).length;
  const up = coins.filter((c) => c.chg_24h > 0).length, down = coins.filter((c) => c.chg_24h < 0).length;
  const reads = d.reads || {};
  const by = new Map(coins.map((c) => [c.id, c]));
  const leaning = (way) => Object.entries(reads).filter(([id, r]) => r.o7 === way && by.has(id))
    .sort(([, a], [, b]) => (way === "up" ? b.o["7"] - a.o["7"] : a.o["7"] - b.o["7"]))
    .map(([id]) => by.get(id));
  const names = (list) => list.slice(0, 5).map((c) => `<a href="#crypto/${encodeURIComponent(c.id)}">${cxEsc(c.name)}</a>`).join(", ");
  const ups = leaning("up"), downs = leaning("down");
  const members = Object.keys(reads).length
    ? `<li>${ups.length || downs.length
        ? `The week ahead: the daily reports lean higher on ${ups.length} coin${ups.length === 1 ? "" : "s"}${ups.length ? ` (${names(ups)})` : ""} and lower on ${downs.length}${downs.length ? ` (${names(downs)})` : ""}; every other coin’s week is about the usual.`
        : "The week ahead: no coin’s daily report leans either way — every week reads about the usual."}</li>`
    : d.locked && d.locked.reads ? `<li class="cx-note">Members see which coins the daily reports lean on for the week ahead.</li>` : "";
  return `<section class="card cx-mreport" aria-label="The market today">
    <h3 class="cx-h3">The market today</h3>
    ${parts.length ? `<p class="cx-mreport-head">${parts.join(" · ")}</p>` : ""}
    <ul class="cx-report-lines">
      ${rated ? `<li>The indicator board rates ${bull} of ${rated} coins bullish and ${bear} bearish.</li>` : ""}
      <li>Over the last day ${up} coins rose and ${down} fell.</li>
      ${members}
    </ul></section>`;
}

/* The rows a list shows. Gainers and losers are the top 25 either way over the day, real coins only: a dollar coin
   that slipped a tenth of a cent is not a loser, and a wrapped coin is its underlying coin twice. Trending is
   CoinGecko's own list of what is being searched for; a trending coin outside the list is shown from what that
   list says about it and has no page of its own here (the build keeps chart files for the list's coins only). Search
   matches the name anywhere and the ticker from its start, so "eth" finds Ethereum and not every coin with "eth"
   in its ticker's middle. */
function cxRows(d) {
  let rows = (d.coins || []).slice();
  const q = CX.q.trim().toLowerCase();
  if (CX.tab === "gainers") rows = rows.filter((c) => c.kind === "coin" && c.chg_24h != null).sort((a, b) => b.chg_24h - a.chg_24h).slice(0, 25);
  else if (CX.tab === "losers") rows = rows.filter((c) => c.kind === "coin" && c.chg_24h != null).sort((a, b) => a.chg_24h - b.chg_24h).slice(0, 25);
  else if (CX.tab === "watch") { const w = cxWatch(), h = cxHoldings(); rows = rows.filter((c) => w.has(c.id) || h[c.id]); }
  else if (CX.tab === "trending") {
    const by = new Map(rows.map((c) => [c.id, c]));
    rows = (d.trending || []).map((t) => by.get(t.id) || Object.assign({ kind: "coin", spark: [], trendingOnly: true }, t));
  }
  if (q) { const words = cxAskable(q); rows = rows.filter((c) => cxMatches(c, q, words)); }
  if (CX.tab !== "trending") rows = cxScreen(rows);
  if (CX.tab === "all" || CX.tab === "watch") {
    const { key, dir } = CX.sort;
    rows.sort((a, b) => {
      const x = cxVal(a, key), y = cxVal(b, key);
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      return (typeof x === "string" ? x.localeCompare(y) : x - y) * dir;
    });
  }
  return rows;
}

function cxTableHTML(d) {
  if (CX.tab === "watch") return cxPortfolioHTML(d) + cxWalletsHTML(d) + cxTableRowsHTML(d);
  return cxTableRowsHTML(d);
}

function cxTableRowsHTML(d) {
  const rows = cxRows(d);
  const w = cxWatch();
  if (!rows.length) {
    const filtered = CX.net || CX.sector || CX.cap || CX.techf || CX.sig || CX.moodf;
    const why = CX.tab === "watch" ? "Star a coin, or add a holding on its page, to keep it here (on this device)." :
      CX.q ? `No coin on the list matches “${cxEsc(CX.q)}”.` :
      filtered ? "No coin on the list passes these filters." : "Nothing to show right now.";
    return `<div class="cx-empty">${why}</div>${cxMoreCoinsHTML(rows)}`;
  }
  // The sorted column's arrow is the site's own (styles.css draws it from aria-sort), so the label carries none.
  const th = (key, label, cls = "") => {
    const on = CX.sort.key === key;
    const sortable = CX.tab === "all" || CX.tab === "watch";
    return `<th class="${cls}" scope="col"${on ? ` aria-sort="${CX.sort.dir > 0 ? "ascending" : "descending"}"` : ""}>${sortable
      ? `<button type="button" class="cx-sort${on ? " on" : ""}" data-cx-sort="${key}">${label}</button>` : label}</th>`;
  };
  const cols = CX_VIEWS[CX.view] || CX_VIEWS.overview;
  const reads = (d && d.reads) || {};
  const body = rows.map((c) => {
    const kind = c.kind === "stable" ? `<span class="cx-kind">Stablecoin</span>` : c.kind === "wrapped" ? `<span class="cx-kind">Wrapped</span>` : "";
    const href = c.trendingOnly ? "" : `#crypto/${encodeURIComponent(c.id)}`;
    const name = `${cxIcon(c)}<span class="cx-name"><b>${cxEsc(c.name)}</b><span class="cx-sym">${cxEsc(c.sym)}</span>${kind}</span>`;
    return `<tr class="cx-row${href ? "" : " cx-row-off"}"${href ? ` data-cx-go="${escapeAttr(c.id)}"` : ""} data-cx-tick="${escapeAttr(c.id)}">
      <td class="cx-star-c"><button type="button" class="cx-star${w.has(c.id) ? " on" : ""}" data-cx-star="${escapeAttr(c.id)}"
        aria-pressed="${w.has(c.id)}" aria-label="${w.has(c.id) ? "Remove from" : "Add to"} watchlist: ${escapeAttr(c.name || "")}">★</button></td>
      <td class="cx-rank">${c.rank || ""}</td>
      <td class="cx-coin">${href ? `<a href="${href}" class="cx-coin-a">${name}</a>` : name}</td>
      ${cols.map((col) => `<td class="${col.cls}">${col.cell(c, reads[c.id])}</td>`).join("")}
    </tr>`;
  }).join("");
  const lockNote = cols.some((col) => col.members) && !Object.keys(reads).length && d && d.locked && d.locked.reads
    ? `<p class="cx-note cx-screen-lock">${icon("lock", 12)} The RSI, trend, chart-read and outlook columns are members’. <a href="#paywall" data-view="paywall">See the plans</a></p>` : "";
  // The table scrolls sideways in its own box (cx-table-scroll): the Technicals, Risk and Performance views are wider
  // than a tablet's column, and the list's box clips (16 December 2026: their right-hand columns, the members'
  // Week ahead among them, were cut off with no way to reach them).
  return `${lockNote}<div class="cx-table-scroll"><table class="cx-table cx-view-${escapeAttr(CX.view)}">
    <caption class="cx-sr">Top coins by market cap: ${cxEsc(cols.map((col) => col.label).join(", "))}</caption>
    <thead><tr><th class="cx-star-c" scope="col"><span class="cx-sr">Watchlist</span></th>${th("rank", "#", "cx-rank")}
      ${th("name", "Coin", "cx-coin")}${cols.map((col) => col.sort ? th(col.sort, col.label, col.cls) : `<th class="${col.cls}" scope="col">${col.label}</th>`).join("")}</tr></thead>
    <tbody>${body}</tbody></table></div>${cxPhoneListHTML(rows)}${cxMoreCoinsHTML(rows)}`;
}

/* THE SCREENER'S COLUMN SETS, the way the charting sites' screeners switch between them: the market at a glance, how
   each coin has moved over every span, and what the charts and the outlook say. Each column is its label, the key it
   sorts by (cxVal), its cell, and whether it is members' (the read and the outlook are; the indicator board is not). */
const CX_VIEWS = {
  overview: [
    { label: "Price", sort: "price", cls: "cx-num cx-price", cell: (c) => cxUsd(c.price) },
    { label: "1h", sort: "chg_1h", cls: "cx-num cx-h1", cell: (c) => cxPct(c.chg_1h) },
    { label: "24h", sort: "chg_24h", cls: "cx-num cx-h24", cell: (c) => cxPct(c.chg_24h) },
    { label: "7d", sort: "chg_7d", cls: "cx-num cx-d7", cell: (c) => cxPct(c.chg_7d) },
    { label: "Market cap", sort: "mcap", cls: "cx-num cx-mcap", cell: (c) => cxBig(c.mcap) },
    { label: "Volume (24h)", sort: "vol", cls: "cx-num cx-vol", cell: (c) => cxBig(c.vol) },
    { label: "Last 7 days", cls: "cx-sparkc", cell: (c) => cxSpark(c.spark) },
  ],
  performance: [
    { label: "Price", sort: "price", cls: "cx-num cx-price", cell: (c) => cxUsd(c.price) },
    { label: "24h", sort: "chg_24h", cls: "cx-num", cell: (c) => cxPct(c.chg_24h) },
    { label: "7d", sort: "chg_7d", cls: "cx-num", cell: (c) => cxPct(c.chg_7d) },
    { label: "30d", sort: "chg_30d", cls: "cx-num", cell: (c) => cxPct(c.chg_30d) },
    { label: "1y", sort: "chg_1y", cls: "cx-num", cell: (c) => cxPct(c.chg_1y, 0) },
    { label: "3 weeks", sort: "mom3", cls: "cx-num", cell: (c) => cxMomCell(c) },
    { label: "From its high", sort: "ath_chg", cls: "cx-num", cell: (c) => cxPct(c.ath_chg, 1) },
    { label: "Market cap", sort: "mcap", cls: "cx-num cx-mcap", cell: (c) => cxBig(c.mcap) },
  ],
  technicals: [
    { label: "Price", sort: "price", cls: "cx-num cx-price", cell: (c) => cxUsd(c.price) },
    { label: "Technicals", sort: "tech_r", cls: "cx-tc", cell: (c) => cxTechChip(c.tech) },
    { label: "Mood", sort: "mood", cls: "cx-tc", cell: (c) => cxMoodChip(c.mood, c.mood_b, true) },
    { label: "RSI 14", sort: "rsi", cls: "cx-num", members: true, cell: (c, r) => (r && r.rsi != null ? String(Math.round(r.rsi)) : "—") },
    { label: "200-day", sort: "d200", cls: "cx-tc", members: true,
      cell: (c, r) => (r && r.above_200 != null ? `<span class="${r.above_200 ? "cx-up" : "cx-down"}">${r.above_200 ? "Above" : "Below"}</span> <small>${r.days_200}d</small>` : "—") },
    { label: "Chart read", sort: "lean", cls: "cx-tc", members: true, cell: (c, r) => (r && r.label ? cxEsc(r.label) : "—") },
    { label: "Week ahead", sort: "o7", cls: "cx-num", members: true, cell: (c, r) => cxWeekCell(r) },
    { label: "Market cap", sort: "mcap", cls: "cx-num cx-mcap", cell: (c) => cxBig(c.mcap) },
  ],
  // How each coin moves (engine/cryptorisk), worked out once a day from its closes: free, like the board's verdict.
  risk: [
    { label: "Price", sort: "price", cls: "cx-num cx-price", cell: (c) => cxUsd(c.price) },
    { label: "Volatility 30d", sort: "vol_30", cls: "cx-num", cell: (c) => (c.vol_30 != null ? `${Math.round(c.vol_30)}%` : "—") },
    { label: "With Bitcoin", sort: "btc_corr", cls: "cx-num", cell: (c) => (c.btc_corr != null ? cxSigned(c.btc_corr, 2) : "—") },
    { label: "Beta", sort: "btc_beta", cls: "cx-num", cell: (c) => (c.btc_beta != null ? `${cxSigned(c.btc_beta, 2)}×` : "—") },
    { label: "Worst fall 1y", sort: "fall_365", cls: "cx-num", cell: (c) => cxPct(c.fall_365, 0) },
    { label: "Volume vs month", sort: "vol_x", cls: "cx-num", cell: (c) => cxVolX(c.vol_x) },
    { label: "From its high", sort: "ath_chg", cls: "cx-num", cell: (c) => cxPct(c.ath_chg, 0) },
    { label: "Market cap", sort: "mcap", cls: "cx-num cx-mcap", cell: (c) => cxBig(c.mcap) },
  ],
};

/* A coin's value for a sort key: its own field, or the members' read's (RSI, the 200-day, the read, the week). */
function cxVal(c, key) {
  const r = ((CX.board && CX.board.reads) || {})[c.id] || {};
  if (key === "rsi") return r.rsi;
  if (key === "o7") return r.o ? r.o["7"] : null;
  if (key === "lean") return r.score;
  if (key === "d200") return r.above_200 == null ? null : (r.above_200 ? 1 : -1) * (1000 - Math.min(999, r.days_200 || 0));
  return c[key];
}

/* The indicator board's verdict as a chip, in its own colour: TradingView's five bands in plain words. */
function cxTechChip(label) {
  if (!label) return `<span class="cx-flat">—</span>`;
  const tone = /bullish/i.test(label) ? "up" : /bearish/i.test(label) ? "down" : "flat";
  return `<span class="cx-chip cx-chip-${tone}${/strongly/i.test(label) ? " cx-chip-strong" : ""}">${cxEsc(label)}</span>`;
}

/* The week ahead in a cell: the chance of a higher price, coloured only where the report leans (its record earned
   it); otherwise plain, because a number off the usual that the record has not earned is not a lean. */
function cxWeekCell(r) {
  const p = r && r.o ? r.o["7"] : null;
  if (p == null) return "—";
  const cls = r.o7 === "up" ? "cx-up" : r.o7 === "down" ? "cx-down" : "";
  return `<span class="${cls}">${Math.round(p * 100)}%</span>`;
}

/* The market-cap bands of the screener's filter, the way the charting sites cut them. */
const CX_CAPS = { mega: [1e11, Infinity, "Over $100B"], large: [1e10, 1e11, "$10B–$100B"], mid: [1e9, 1e10, "$1B–$10B"],
  small: [1e8, 1e9, "$100M–$1B"], micro: [0, 1e8, "Under $100M"] };

/* The screener's filters on the list's rows: a network, a sector, a market-cap band, the indicator board's verdict,
   the coin's own Fear & Greed band, and (members) a signal. */
function cxScreen(rows) {
  let out = rows;
  if (CX.net) out = out.filter((c) => (c.cats || []).includes(CX.net));
  if (CX.sector) out = out.filter((c) => (c.cats || []).includes(CX.sector));
  if (CX.cap && CX_CAPS[CX.cap]) {
    const [lo, hi] = CX_CAPS[CX.cap];
    out = out.filter((c) => c.mcap != null && c.mcap >= lo && c.mcap < hi);
  }
  if (CX.techf) out = out.filter((c) => c.tech === CX.techf);
  if (CX.moodf) out = out.filter((c) => c.mood != null && (c.mood_b || cxMoodBand(c.mood)) === CX.moodf);
  if (CX.sig && CX_SIGNALS[CX.sig]) {
    const reads = (CX.board && CX.board.reads) || {};
    out = out.filter((c) => reads[c.id] && CX_SIGNALS[CX.sig][1](reads[c.id]));
  }
  return out;
}

/* COMPARE (free): up to four coins as one line each, rebased to 100 where the span starts, from their own daily
   closes; beside the chart each one's return, volatility and worst fall over the span, and how closely each pair
   moved (the correlation of their daily moves on the same days). */
const CX_CMP_RANGES = { "1M": 30, "3M": 90, "6M": 182, "1Y": 365, "2Y": 730, "4Y": 1461, ALL: 0 };
/* Past two years Compare reads each coin's weekly closes, which reach back to its start (the daily ones stop at two
   years); ALL runs from the first week every coin picked holds. */
const CX_CMP_WEEKLY = new Set(["4Y", "ALL"]);
const CX_CMP_COLORS = ["#f2a93b", "#5aa9e6", "#c879e0", "#4fc1b0"];

function cxCompareHTML(d) {
  const coins = (d.coins || []).filter((c) => c.chart && c.kind === "coin").slice(0, 100);
  if (!CX.cmp) CX.cmp = coins.slice(0, 4).map((c) => c.id);
  const pick = (i) => `<label class="cx-sel"><span><i class="cx-cmp-dot" style="background:${CX_CMP_COLORS[i]}"></i>Coin ${i + 1}</span>
    <select data-cx-cmp="${i}"><option value="">None</option>${coins.map((c) => `<option value="${escapeAttr(c.id)}"${CX.cmp[i] === c.id ? " selected" : ""}>${cxEsc(c.name)} (${cxEsc(c.sym)})</option>`).join("")}</select></label>`;
  return `<div class="cx-cmp">
    <div class="cx-cmp-bar">${[0, 1, 2, 3].map(pick).join("")}
      <div class="cx-ranges" role="group" aria-label="Span">${Object.keys(CX_CMP_RANGES).map((r) => `<button type="button"
        class="cx-rng${CX.cmpRange === r ? " on" : ""}" data-cx-cmp-range="${r}" aria-pressed="${CX.cmpRange === r}">${r}</button>`).join("")}</div></div>
    <div class="card cx-cmp-card"><div class="cx-readout" data-cx-cmp-ro></div>
      <div class="cx-cmp-chart" data-cx-cmp-box><div class="cx-chart-wait">Loading the coins…</div></div>
      <div data-cx-cmp-stats></div></div>
    <p class="cx-note cx-sig-foot" data-cx-cmp-note>Each line starts at 100 where the span starts: 150 is half as much again, 50 is half gone. From each coin’s own daily closes — what happened, not what will.</p></div>`;
}

/* The numbers behind Compare, from each coin's rows ([t, o, h, l, c, v]) over the last `days` days they all share
   (0: from the first step every coin holds): the lines rebased to 100, each coin's return, volatility (a year of 365
   days, or 52 weeks) and worst fall, and each pair's correlation over the steps both hold. `step` is the rows' own:
   1 for daily rows, 7 for weekly ones. Pure, so the page and the test read the same arithmetic. */
function cxCompareStats(list, days, step = 1) {
  const usable = list.filter((x) => (x.rows || []).length > 1);
  if (!usable.length) return { lines: [], stats: [], corr: [] };
  const DAY = 86400 * step;
  const end = Math.min(...usable.map((x) => Math.floor(x.rows[x.rows.length - 1][0] / DAY)));
  const start = days > 0 ? end - Math.ceil(days / step) : Math.max(...usable.map((x) => Math.floor(x.rows[0][0] / DAY)));
  const cut = usable.map((x) => {
    // Each step's close, and the row's own date (a week's Monday, not the step's start on the calendar).
    const by = new Map(), when = new Map();
    for (const r of x.rows) {
      const day = Math.floor(r[0] / DAY);
      if (day >= start && day <= end && r[4] > 0) { by.set(day, r[4]); when.set(day, r[0]); }
    }
    return { id: x.id, name: x.name, by, when, days: [...by.keys()].sort((a, b) => a - b) };
  }).filter((x) => x.days.length > 1);
  const rets = (x) => {
    const m = new Map();
    for (const day of x.days) if (x.by.has(day - 1)) m.set(day, Math.log(x.by.get(day) / x.by.get(day - 1)));
    return m;
  };
  const lines = [], stats = [], moves = [];
  for (const x of cut) {
    const first = x.by.get(x.days[0]), last = x.by.get(x.days[x.days.length - 1]);
    lines.push({ id: x.id, name: x.name, pts: x.days.map((day) => [x.when.get(day), (x.by.get(day) / first) * 100]) });
    const r = rets(x), xs = [...r.values()];
    const m = xs.reduce((a, v) => a + v, 0) / (xs.length || 1);
    const sd = xs.length > 1 ? Math.sqrt(xs.reduce((a, v) => a + (v - m) ** 2, 0) / (xs.length - 1)) : null;
    let peak = first, fall = 0;
    for (const day of x.days) {
      const v = x.by.get(day);
      if (v > peak) peak = v;
      fall = Math.min(fall, v / peak - 1);
    }
    stats.push({ id: x.id, name: x.name, ret: (last / first - 1) * 100, vol: sd == null ? null : sd * Math.sqrt(365 / step) * 100,
      fall: fall * 100 });
    moves.push(r);
  }
  const corr = [];
  for (let i = 0; i < moves.length; i += 1) {
    for (let j = i + 1; j < moves.length; j += 1) {
      const both = [...moves[i].keys()].filter((day) => moves[j].has(day));
      if (both.length < 10) { corr.push([i, j, null]); continue; }
      const a = both.map((day) => moves[i].get(day)), b = both.map((day) => moves[j].get(day));
      const ma = a.reduce((s2, v) => s2 + v, 0) / a.length, mb = b.reduce((s2, v) => s2 + v, 0) / b.length;
      let cov = 0, va = 0, vb = 0;
      for (let k = 0; k < a.length; k += 1) { cov += (a[k] - ma) * (b[k] - mb); va += (a[k] - ma) ** 2; vb += (b[k] - mb) ** 2; }
      corr.push([i, j, va > 0 && vb > 0 ? cov / Math.sqrt(va * vb) : null]);
    }
  }
  // Where the lines start: the latest of their first points (for ALL, the week every coin holds).
  return { lines, stats, corr, step, from: lines.length ? Math.max(...lines.map((l) => l.pts[0][0])) : null };
}

function cxCompareStatsHTML(res) {
  if (!res.stats.length) return "";
  const color = (id) => CX_CMP_COLORS[Math.max(0, (CX.cmp || []).indexOf(id))];
  const rows = res.stats.map((x) => `<tr><td><i class="cx-cmp-dot" style="background:${color(x.id)}"></i>${cxEsc(x.name)}</td>
    <td class="cx-num">${cxPct(x.ret, 1)}</td><td class="cx-num">${x.vol == null ? "—" : `${Math.round(x.vol)}%`}</td>
    <td class="cx-num">${cxPct(x.fall, 1)}</td></tr>`).join("");
  const pairs = res.corr.filter((p) => p[2] != null).map(([i, j, r]) => `<span class="cx-cmp-pair">${cxEsc(res.stats[i].name)} · ${cxEsc(res.stats[j].name)}
    <b>${cxSigned(r, 2)}</b></span>`).join(" ");
  return `<div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Coin</th><th scope="col">Return</th>
    <th scope="col">Volatility</th><th scope="col">Worst fall</th></tr></thead><tbody>${rows}</tbody></table></div>
    ${pairs ? `<p class="cx-note">How closely their ${res.step === 7 ? "weekly" : "daily"} moves went together (1 in step, 0 no tie): ${pairs}</p>` : ""}`;
}

/* One resize listener for the heatmap (ECharts), set up when it is first drawn, so turning a phone or resizing a
   window redraws it at its new width. The coin's chart and Compare are TradingView's, which size themselves to their
   box (autoSize), so turning a phone never leaves them clipped or narrow. */
function cxWatchResize() {
  if (CX._resize) return;
  CX._resize = true;
  window.addEventListener("resize", () => {
    if (CX.heat) { try { CX.heat.resize(); } catch (e) { /* gone with its box */ } }
  });
}

async function cxDrawCompare(table, d) {
  const box = table.querySelector("[data-cx-cmp-box]"), statsBox = table.querySelector("[data-cx-cmp-stats]");
  if (!box) return;
  const ids = (CX.cmp || []).filter(Boolean);
  const byId = new Map((d.coins || []).map((c) => [c.id, c]));
  await Promise.all(ids.filter((id) => !CX.file[id] || Date.now() - CX.file[id].at > 600000).map(async (id) => {
    try {
      const res = await boardFetch(`data/crypto/${encodeURIComponent(id)}.json`, { cache: "no-cache" });
      if (res.ok) CX.file[id] = { at: Date.now(), doc: await res.json() };
    } catch (e) { /* that coin is left out below */ }
  }));
  if (!box.isConnected) return;                    // the reader moved on while the files loaded
  const weekly = CX_CMP_WEEKLY.has(CX.cmpRange);
  const list = ids.map((id) => ({ id, name: (byId.get(id) || {}).name || id, rows: ((CX.file[id] || {}).doc || {})[weekly ? "weekly" : "daily"] || [] }));
  const span = CX_CMP_RANGES[CX.cmpRange];
  const res = cxCompareStats(list, span == null ? 365 : span, weekly ? 7 : 1);
  const note = table.querySelector("[data-cx-cmp-note]");
  if (note) {
    const since = res.from ? ` (${new Date(res.from * 1000).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" })})` : "";
    note.textContent = weekly
      ? `${CX.cmpRange === "ALL" ? `Each line starts at 100 in the first week every coin here holds${since}: a younger coin holds the others’ start back` : "Each line starts at 100 four years back, or in a younger coin’s first week"}. From each coin’s weekly closes, on a log scale: the same step up or down is the same move in percent. What happened, not what will.`
      : "Each line starts at 100 where the span starts: 150 is half as much again, 50 is half gone. From each coin’s own daily closes — what happened, not what will.";
  }
  if (statsBox) statsBox.innerHTML = cxCompareStatsHTML(res);
  const ro = table.querySelector("[data-cx-cmp-ro]");
  const drop = () => { if (CX.cmpChart) { try { CX.cmpChart.remove(); } catch (e) { /* gone with its box */ } CX.cmpChart = null; } };
  if (!res.lines.length) {
    drop();
    if (ro) ro.innerHTML = "";
    box.innerHTML = `<div class="cx-chart-wait">Pick a coin with a chart to compare.</div>`;
    return;
  }
  const me = (CX.cmpDraw = (CX.cmpDraw || 0) + 1);
  const lwc = typeof loadLightweightCharts === "function" ? await loadLightweightCharts() : null;
  if (me !== CX.cmpDraw || !box.isConnected) return;          // a newer drawing, or the reader moved on
  drop();
  if (!lwc) { box.innerHTML = ""; return; }
  box.innerHTML = "";
  box.style.height = `${window.innerWidth < 640 ? 260 : 340}px`;
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const soft = tok("--border-soft", "#1d1b19");
  const chart = lwc.createChart(box, {
    autoSize: true,
    layout: { background: { type: "solid", color: "transparent" }, textColor: tok("--text-mute", "#8a8375"),
      fontFamily: tok("--font-sans", "sans-serif"), fontSize: 11, attributionLogo: true },
    grid: { vertLines: { color: soft }, horzLines: { color: soft } },
    // Years of weekly closes run from a halving to a hundredfold: a log scale keeps both readable.
    rightPriceScale: { borderVisible: false, mode: weekly ? lwc.PriceScaleMode.Logarithmic : lwc.PriceScaleMode.Normal },
    timeScale: { borderVisible: false, fixLeftEdge: true, fixRightEdge: true, lockVisibleTimeRangeOnResize: true },
    crosshair: { mode: lwc.CrosshairMode.Normal },
    handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
    handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true },
    kineticScroll: { touch: true, mouse: false },
    // A finger held on the chart reads it; once lifted, a swipe scrolls the page again (the library's default keeps
    // the crosshair until the next tap, and the page will not scroll over the chart until then).
    trackingMode: { exitMode: lwc.TrackingModeExitMode.OnTouchEnd },
    localization: { locale: "en-US", timeFormatter: (t) => cxChartWhen(t, false) },
  });
  CX.cmpChart = chart;
  // Each line in its slot's colour, as the pickers' dots and the table's: a slot set to None leaves a gap, not a shift.
  const drawn = res.lines.map((l) => {
    const color = CX_CMP_COLORS[Math.max(0, CX.cmp.indexOf(l.id))];
    const se = chart.addSeries(lwc.LineSeries, { color, lineWidth: 2, priceLineVisible: false, lastValueVisible: true,
      priceFormat: { type: "custom", formatter: (v) => Number(v).toFixed(1), minMove: 0.1 } });
    se.setData(l.pts.map(([t, v]) => ({ time: t, value: v })));
    return { l, se, color };
  });
  chart.timeScale().fitContent();
  // The readout: each line's value on the day under the crosshair, or on the last day when nothing is pointed at.
  if (ro) {
    const lastDay = Math.max(...res.lines.map((l) => l.pts[l.pts.length - 1][0]));
    const say = (p) => {
      const t = p && p.point && p.time != null ? Number(p.time) : null;
      const items = drawn.map(({ l, se, color }) => {
        const pt = t != null ? (p.seriesData && p.seriesData.get(se)) : { value: l.pts[l.pts.length - 1][1] };
        return pt && pt.value != null ? `<span class="cx-ro-i" style="--c:${color}">${cxEsc(l.name)} <b>${Number(pt.value).toFixed(1)}</b></span>` : "";
      }).filter(Boolean);
      ro.innerHTML = `<span class="cx-ro-d">${res.step === 7 ? "Week of " : ""}${cxChartWhen(t != null ? t : lastDay, false)}</span> ${items.join(" ")}`;
    };
    say(null);
    chart.subscribeCrosshairMove(say);
  }
}

/* The tabs that are a panel of their own rather than the coin list: no search box, no screener, no row links. */
const CX_PANEL_TABS = ["heatmap", "signals", "onchain", "guide", "compare"];

/* The members' signal filters, over the compact reads the list page carries: [label, test]. */
const CX_SIGNALS = {
  overbought: ["Overbought (RSI 70+)", (r) => r.rsi != null && r.rsi >= 70],
  oversold: ["Oversold (RSI 30 or under)", (r) => r.rsi != null && r.rsi <= 30],
  above200: ["Above the 200-day", (r) => r.above_200 === true],
  below200: ["Below the 200-day", (r) => r.above_200 === false],
  weekup: ["Week leans higher", (r) => r.o7 === "up"],
  weekdown: ["Week leans lower", (r) => r.o7 === "down"],
  strongup: ["Strong uptrend", (r) => r.lean === "up" && r.strong],
  strongdown: ["Strong downtrend", (r) => r.lean === "down" && r.strong],
};

/* The screener's row: which columns, and the filters. Networks and sectors are CoinGecko's own categories, as many as
   the build has heard back about (d.categories: [label, "network" or "sector", how many listed coins are in it]). */
function cxScreenHTML(d) {
  const cats = d.categories || [];
  const opt = (v, label, on) => `<option value="${escapeAttr(v)}"${on ? " selected" : ""}>${cxEsc(label)}</option>`;
  const sel = (key, label, opts) => `<label class="cx-sel"><span>${label}</span><select data-cx-sel="${key}">${opts}</select></label>`;
  const views = [["overview", "Overview"], ["performance", "Performance"], ["technicals", "Technicals"], ["risk", "Risk"]];
  const nets = cats.filter((c) => c[1] === "network"), secs = cats.filter((c) => c[1] === "sector");
  const techs = ["Strongly bullish", "Bullish", "Neutral", "Bearish", "Strongly bearish"];
  const hide = !["all", "watch", "gainers", "losers"].includes(CX.tab);
  return `<div class="cx-screen" data-cx-screen${hide ? " hidden" : ""}>
    <div class="cx-views" role="group" aria-label="Columns">${views.map(([k, l]) => `<button type="button" class="cx-view${CX.view === k ? " on" : ""}"
      data-cx-view="${k}" aria-pressed="${CX.view === k}">${l}</button>`).join("")}</div>
    ${nets.length ? sel("net", "Network", opt("", "Any network", !CX.net) + nets.map(([l, , n]) => opt(l, `${l} (${n})`, CX.net === l)).join("")) : ""}
    ${secs.length ? sel("sector", "Sector", opt("", "Any sector", !CX.sector) + secs.map(([l, , n]) => opt(l, `${l} (${n})`, CX.sector === l)).join("")) : ""}
    ${sel("cap", "Market cap", opt("", "Any size", !CX.cap) + Object.entries(CX_CAPS).map(([k, v]) => opt(k, v[2], CX.cap === k)).join(""))}
    ${sel("techf", "Technicals", opt("", "Any rating", !CX.techf) + techs.map((t) => opt(t, t, CX.techf === t)).join(""))}
    ${(d.coins || []).some((c) => c.mood != null) ? sel("moodf", "Fear &amp; Greed", opt("", "Any mood", !CX.moodf)
      + CX_MOOD_BANDS.map((b) => opt(b, CX_FNG_WORDS[b], CX.moodf === b)).join("")) : ""}
    ${Object.keys(d.reads || {}).length ? sel("sig", "Signals", opt("", "Any signal", !CX.sig)
      + Object.entries(CX_SIGNALS).map(([k, [l]]) => opt(k, l, CX.sig === k)).join("")) : ""}
  </div>`;
}

/* SEARCH PAST THE LIST: the top ~2,500 coins by market cap (crypto_index.json), loaded the first time a search is
   typed. A coin outside the list opens a short page of its own (cxLiteHTML) — its price, rank, moves and market cap;
   the charts, the indicator board and the daily report cover the list's coins. */
function cxMoreCoinsHTML(rows) {
  const q = CX.q.trim().toLowerCase();
  if (q.length < 2 || CX.tab === "trending" || CX.tab === "watch") return "";
  if (!CX.index) {
    cxLoadIndex().then((idx) => { if (idx && CX.q.trim().toLowerCase() === q) cxRedrawList(); });
    return `<p class="cx-note cx-more-coins">Searching the top 2,500 coins…</p>`;
  }
  const shown = new Set(rows.map((c) => c.id));
  const listed = new Set(((CX.board && CX.board.coins) || []).map((c) => c.id));
  const words = cxAskable(q);
  const hits = CX.index.rows.filter((c) => !shown.has(c.id) && !listed.has(c.id) && cxMatches(c, q, words)).slice(0, 20);
  // Past the index, CoinGecko's own search (members'): every coin it lists, asked once the typing pauses — for the
  // words it can take (cxAskable), and only then said to be searching: a "$" or a bracket used to leave "Searching
  // CoinGecko…" up for good, the lookup having quietly declined to ask.
  const member = !(CX.board && CX.board.locked && CX.board.locked.reads);
  const ask = words;
  const remote = ask && CX.remote && CX.remote.q === ask ? CX.remote.got : null;
  if (member && ask && !remote && hits.length < 8) cxRemoteSearch(ask);
  const seen = new Set([...shown, ...listed, ...hits.map((c) => c.id)]);
  const far = remote && remote.data ? (remote.data.coins || []).filter((c) => !seen.has(c.id)).slice(0, 15) : [];
  const row = (c, img, sub, right) => `<li><a class="cx-prow" href="#crypto/${encodeURIComponent(c.id)}">
      ${cxIcon({ sym: c.sym, name: c.name, img }, 32)}
      <span class="cx-prow-l"><b>${cxEsc(c.name)}</b><span>${sub}</span></span>${right}</a></li>`;
  const near = hits.map((c) => row(c, c.img ? CX.index.base + c.img : null,
    `#${c.rank} · ${cxEsc(c.sym)}${c.mcap ? ` · ${cxShort(c.mcap)} mcap` : ""}`,
    `<span class="cx-prow-r"><b>${cxUsd(c.price)}</b>${cxPct(c.chg_24h)}</span>`)).join("");
  const farRows = far.map((c) => row(c, c.img, `${c.rank ? `#${c.rank} · ` : ""}${cxEsc(c.sym)} · on CoinGecko`, "")).join("");
  const note = !member ? `<p class="cx-note">Members can look up any coin CoinGecko lists, past the top 2,500.</p>`
    : remote && remote.busy ? `<p class="cx-note">CoinGecko lookups are at their limit for this minute; try again shortly.</p>`
    : ask && !remote && hits.length < 8 ? `<p class="cx-note">Searching CoinGecko…</p>` : "";
  if (!near && !farRows && !note) return "";
  return `<div class="card cx-more-coins"><h3 class="cx-h3">More coins matching “${cxEsc(CX.q.trim())}”</h3>
    ${near || farRows ? `<ul class="cx-plist cx-plist-all">${near}${farRows}</ul>` : ""}${note}</div>`;
}

/* What CoinGecko's search is asked for a typed search: letters, digits, spaces, dots and dashes, 2 to 40 of them (the
   server's own rule, engine/cryptolookup Q_RE), so "$pepe" asks for "pepe" and "pepe (sol)" for "pepe sol"; "" when
   nothing it can take is left (a name in another script). */
function cxAskable(typed) {
  const f = cxFold(typed);
  // A letter the search cannot take (another script, or one with no plain form in cxFold): what is left would be a
  // fragment of the name ("Đồng", before its "đ" read "d", asked for "ong", and every "Kong" and "Long" answered it),
  // so nothing is asked.
  if (/[^\P{L}a-z]/u.test(f)) return "";
  const q = f.replace(/[’']/g, "").replace(/[^a-z0-9 .\-]+/g, " ").replace(/\s+/g, " ").trim();
  return q.length >= 2 && q.length <= 40 ? q : "";
}

/* Lower case with the accents taken off ("Pokémon" reads "pokemon"), and the letters that carry no accent to take
   off read as their plain ones ("Đồng" reads "dong", "Øre" "ore"), so a search and a name meet halfway. */
const CX_PLAIN = { "đ": "d", "ð": "d", "ø": "o", "ł": "l", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i", "þ": "th",
  "ħ": "h", "ŧ": "t" };
function cxFold(s) {
  return String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[đðøłßæœıþħŧ]/g, (ch) => CX_PLAIN[ch]);
}

/* Whether a coin answers a search: its name anywhere, or its ticker from its start ("eth" finds Ethereum, not every
   ticker with "eth" inside it), on the text as typed or on the words CoinGecko is asked for (cxAskable) — so "$pepe"
   finds Pepe on the list as well as past it, where CoinGecko's own answer leaves the list's coins out. */
function cxMatches(c, q, words) {
  // Both sides folded: a name typed as listed ("Pokémon (SOL)", "비트코인") meets the listed name folded the same way.
  const name = cxFold(c.name), sym = cxFold(c.sym), f = cxFold(q);
  if (f && (name.includes(f) || sym.startsWith(f))) return true;
  return !!words && words !== f && (name.includes(words) || sym.startsWith(words));
}

/* CoinGecko's search for the typed words, once the typing has paused; the list redraws when it answers. */
function cxRemoteSearch(q) {
  if (!/^[a-z0-9 .\-]{2,40}$/.test(q)) return;
  clearTimeout(CX.remoteTimer);
  CX.remoteTimer = setTimeout(async () => {
    const got = await cxLookup(`/api/crypto/search?q=${encodeURIComponent(q)}`);
    CX.remote = { q, got };
    if (cxAskable(CX.q) === q) cxRedrawList();
  }, 450);
}

/* SECTORS AND NETWORKS: how each of CoinGecko's groups moved, the way the data sites rank their narratives. A
   group's move is its total market cap's: today's total over what the same coins were worth then (each coin's
   cap ÷ (1 + its move)), so a big coin counts for more, as it does in the market. Real coins only — a dollar coin
   never moves and a wrapped coin is its underlying coin twice — and a group needs three of them to be shown. */
const CX_SEC_MIN = 3;

function cxSectors(d, min = CX_SEC_MIN) {
  const kinds = new Map(((d && d.categories) || []).map(([name, kind]) => [name, kind === "network" ? "net" : "sector"]));
  const groups = new Map();
  for (const c of (d && d.coins) || []) {
    if (c.kind !== "coin" || !(c.mcap > 0)) continue;
    for (const name of c.cats || []) {
      if (!kinds.has(name)) continue;
      if (!groups.has(name)) groups.set(name, []);
      groups.get(name).push(c);
    }
  }
  const move = (coins, key) => {
    let now = 0, then = 0;
    for (const c of coins) {
      const v = c[key];
      if (v == null || !(v > -100)) continue;
      now += c.mcap;
      then += c.mcap / (1 + v / 100);
    }
    return then > 0 ? (now / then - 1) * 100 : null;
  };
  const out = { sector: [], net: [] };
  for (const [name, coins] of groups) {
    if (coins.length < min) continue;
    const day = coins.filter((c) => c.chg_24h != null).sort((a, b) => b.chg_24h - a.chg_24h);
    out[kinds.get(name)].push({ name, kind: kinds.get(name), n: coins.length, mcap: coins.reduce((t, c) => t + c.mcap, 0),
      chg_24h: move(coins, "chg_24h"), chg_7d: move(coins, "chg_7d"), chg_30d: move(coins, "chg_30d"),
      up: day.filter((c) => c.chg_24h > 0).length, of: day.length,
      best: day.length ? day[0] : null, worst: day.length ? day[day.length - 1] : null });
  }
  const key = ["chg_24h", "chg_7d", "chg_30d", "mcap"].includes(CX.secSort) ? CX.secSort : "chg_24h";
  for (const k of ["sector", "net"]) out[k].sort((a, b) => (b[key] == null ? -Infinity : b[key]) - (a[key] == null ? -Infinity : a[key]));
  return out;
}

function cxSectorsHTML(d) {
  const g = cxSectors(d);
  if (!g.sector.length && !g.net.length) return "";
  const th = (key, label, cls) => `<th scope="col" class="${cls}"${CX.secSort === key ? ` aria-sort="descending"` : ""}><button type="button"
    class="cx-sort${CX.secSort === key ? " on" : ""}" data-cx-sec-sort="${key}">${label}</button></th>`;
  const coin = (c) => (c ? `<a href="#crypto/${encodeURIComponent(c.id)}">${cxEsc(c.sym)}</a> ${cxPct(c.chg_24h, 1)}` : "—");
  const table = (rows, title) => (rows.length ? `<h4 class="cx-h4">${title}</h4><div class="cx-rec-wrap"><table class="cx-rec-t">
    <thead><tr><th scope="col">${title === "Sectors" ? "Sector" : "Network"}</th><th scope="col" class="cx-num cx-sec-n">Coins</th>
      ${th("mcap", "Market cap", "cx-num cx-sec-cap")}${th("chg_24h", "24h", "cx-num")}${th("chg_7d", "7d", "cx-num")}${th("chg_30d", "30d", "cx-num cx-sec-30")}
      <th scope="col" class="cx-num cx-sec-up">Up today</th><th scope="col">Best today</th><th scope="col" class="cx-sec-worst">Weakest today</th></tr></thead>
    <tbody>${rows.map((r) => `<tr><td><button type="button" class="cx-sec-go" data-cx-cat="${escapeAttr(r.name)}"
      data-cx-cat-kind="${r.kind}">${cxEsc(r.name)}</button></td><td class="cx-num cx-sec-n">${r.n}</td><td class="cx-num cx-sec-cap">${cxShort(r.mcap)}</td>
      <td class="cx-num">${cxPct(r.chg_24h, 1)}</td><td class="cx-num">${cxPct(r.chg_7d, 1)}</td><td class="cx-num cx-sec-30">${cxPct(r.chg_30d, 1)}</td>
      <td class="cx-num cx-sec-up">${r.up} of ${r.of}</td><td>${coin(r.best)}</td><td class="cx-sec-worst">${coin(r.worst)}</td></tr>`).join("")}</tbody></table></div>` : "");
  return `<div class="card cx-sec" data-cx-sectors><h3 class="cx-h3">Sectors and networks <span class="cx-asof">the list’s top coins, by CoinGecko’s groups</span></h3>
    ${table(g.sector, "Sectors")}${table(g.net, "Networks")}
    <p class="cx-note">A group’s move is its total market cap’s, so its biggest coins count the most; dollar and wrapped
      coins are left out, and a group needs ${CX_SEC_MIN} coins on the list to be shown. Tap a group for its coins.</p></div>`;
}

function cxRedrawList() {
  if (typeof document === "undefined" || !document) return;      // a node harness drawing the page's pieces
  // A panel tab (the heatmap, Compare…) draws its own chart in the same box and shows no search results: a search's
  // late answer redrawing the list there left an empty box, or Compare stuck on "Loading the coins…".
  if (CX_PANEL_TABS.includes(CX.tab)) return;
  const table = document.querySelector("#crypto-body [data-cx-table]");
  if (table && CX.board && !state.cryptoCoin) table.innerHTML = cxListHTML(CX.board);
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
    <div class="cx-strip">${coins.map((c, i) => `<a class="cx-tcard" href="#crypto/${encodeURIComponent(c.id)}" style="--i:${i}">
      <span class="cx-tcard-top">${cxIcon(c, 40)}${c.chg_7d != null ? `<span class="cx-tcard-7d" title="The line is the last seven days">7d ${cxPct(c.chg_7d, 1)}</span>` : ""}</span>
      ${cxSpark(c.spark, 180, 46, { area: true, draw: !CX.stripDrawn, up: c.chg_7d != null ? c.chg_7d >= 0 : undefined })}<span class="cx-tcard-n">${cxEsc(c.name)}</span>
      <span class="cx-tcard-p"><b>${cxUsd(c.price)}</b><span class="cx-tcard-d"><span class="cx-tcard-k">24h</span>${cxPct(c.chg_24h)}</span></span></a>`).join("")}</div></section>`;
}

/* A phone's list, the way Coinbase's reads: the coin's mark, its name with "market cap · volume" under it, and its
   price with its day on the right. The table's columns do not fit a phone; this is drawn beside the table and each
   screen shows one (crypto.css). The star lives on the coin's own page here. */
function cxPhoneListHTML(rows) {
  const plain = (v) => (v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`);
  return `<ul class="cx-plist">${rows.map((c) => {
    // The line under the name follows the screener's columns: size, every span's move, or the indicator board.
    let sub = [c.mcap ? `${cxShort(c.mcap)} mcap` : "", c.vol ? `${cxShort(c.vol)} vol` : ""].filter(Boolean).join(" · ");
    if (CX.view === "performance") sub = `7d ${plain(c.chg_7d)} · 30d ${plain(c.chg_30d)} · 1y ${plain(c.chg_1y)}`;
    else if (CX.view === "technicals" && (c.tech || c.mood != null)) {
      sub = [c.tech ? cxTechChip(c.tech) : "", c.mood != null ? cxMoodChip(c.mood, c.mood_b, true) : ""].filter(Boolean).join(" ");
    }
    const name = `${cxIcon(c, 40)}<span class="cx-prow-l"><b>${cxEsc(c.name)}</b><span>${sub || cxEsc(c.sym)}</span></span>
      <span class="cx-prow-r"><b>${cxUsd(c.price)}</b>${cxPct(c.chg_24h)}</span>`;
    return `<li data-cx-tick="${escapeAttr(c.id)}">${c.trendingOnly ? `<div class="cx-prow">${name}</div>`
      : `<a class="cx-prow" href="#crypto/${encodeURIComponent(c.id)}">${name}</a>`}</li>`;
  }).join("")}</ul>`;
}

/* What the list area shows for the chosen tab: the table, the heatmap's frame, or the members' signals. */
function cxListHTML(d) {
  if (CX.tab === "heatmap") {
    return `<div class="cx-heat" data-cx-heat role="img" aria-label="The top hundred coins as tiles sized by market cap and coloured by the day’s move"></div>
      <p class="cx-note cx-heat-note">Each tile is a coin, sized by its market cap (by its square root, so the smaller
      coins stay readable) and coloured by its move over 24 hours,
      green up and red down, deepest at 8% or more. Dollar coins and wrapped coins are left off: they would be the
      biggest tiles and never move. Tap a tile for the coin.</p>${cxSectorsHTML(d)}`;
  }
  if (CX.tab === "signals") return cxSignalsHTML(d);
  if (CX.tab === "onchain") return cxOnchainHTML(d);
  if (CX.tab === "guide") return cxGuideHTML();
  if (CX.tab === "compare") return cxCompareHTML(d);
  return cxTableHTML(d);
}

/* THE GUIDE: every measure on these pages in plain words — what it is, how the site works it out, and how it has
   been read — and how the members' daily report is made and graded. Static text: nothing here is fetched. */
const CX_GUIDE = [
  ["The list and the screener", [
    ["Market cap", "The price times the coins already out. The list ranks by it: the biggest coins first."],
    ["Fully diluted value", "The price times every coin there will ever be. Far above the market cap, it means many coins are still to come out — unlocks and rewards that add supply."],
    ["Volume (24h)", "How much of the coin changed hands in a day, in dollars. Volume ÷ market cap is the share that traded: a high share is a busy market, a very low one a thin market where prices can jump."],
    ["Networks and sectors", "CoinGecko’s own categories — which chains a coin lives on (Ethereum, Solana, BNB Chain, Base, Bitcoin, …) and what it is for (layer 1, memes, DeFi, AI, real-world assets, …)."],
    ["The four views", "Overview (price and moves), Performance (a day to a year, and how far below its high), Technicals (the indicator board’s verdict; members add RSI, the 200-day, the chart read and the week ahead) and Risk (how each coin moves)."],
    ["Compare", "Up to four coins as one line each, all starting at 100 where the span starts, with each one’s return, volatility and worst fall over the span, and how closely each pair’s daily moves went together."],
    ["Sectors and networks", "Under the heatmap: each of CoinGecko’s groups among the list’s coins, with its move over a day, a week and a month. A group’s move is its total market cap’s, so its biggest coins count the most — the way the market itself moves. Tap a group for its coins."],
    ["Your holdings", "Enter what you hold and what you paid on a coin’s page; the Watchlist adds it up at today’s prices — worth, the day’s move and the gain or loss. Kept in this browser only; nothing is sent to the site."],
    ["Your wallets (members)", "On the Watchlist: add a Bitcoin, Ethereum-style or Solana wallet by its public address — pasted, or shared by your browser wallet — and see what it holds at today’s prices. An Ethereum-style address is read on Ethereum, Base, Arbitrum, Optimism and Polygon at once. Read-only: an address shows what a wallet holds and can move nothing; the site never asks for a signature or a recovery phrase. Tokens no explorer prices are listed apart — most are unsolicited airdrops."],
    ["Buying a little at a time", "On each coin’s page: the same dollars every week or month from a year or more back, each buy at that day’s close — what it cost, what it bought and what it is worth now, against spending it all on the first day. Steady buying averages the price paid; it does not promise a better result than buying at once, and the card shows which did better over the span chosen."],
  ]],
  ["The chart", [
    ["Candles", "Each bar is a day (or a week): the body runs from the open to the close, the wicks to the high and low. Green closed higher, red lower."],
    ["Moving through the history", "Every candle held is on the chart; the span buttons only choose where it opens. Drag the chart to go back in time and “Latest →” to come back; drag the dates under it, pinch or scroll to zoom. Days go back two years; ALL opens the weekly candles over the whole history. 1D and 1W are candles an hour each, up to three weeks of them, where Coinbase lists the coin, and CoinGecko’s hourly line where it does not (a line, since it has no open, high or low). Volume, RSI and MACD sit in panes of their own under the price: drag the line between two panes to give one more room. The line over the chart reads out the candle under your finger or pointer — open, high, low, close, the move from the candle before — and each line drawn, in its own colour; the tag on the right edge is the last price."],
    ["Log scale", "Equal steps are equal percentages, so a move from $1 to $2 looks the same as one from $50,000 to $100,000 — the way to read a long history."],
    ["Priced in Bitcoin (In BTC)", "The coin’s close each day divided by Bitcoin’s close that day — the pair traders call ETH/BTC or SOL/BTC. A rising line means the coin beat Bitcoin, a falling one that holding Bitcoin did better, whatever the dollar price did. Drawn as a line, and the indicators read that line."],
    ["Range ahead (members)", "The daily outlook’s ranges drawn forward from the last close it read: a day, a week and a month on, the inner band is where half of all past days’ moves ended and the outer where nine in ten did — across every coin and every setup, not only days set up like today — sized to this coin’s own recent swings. The dashed line is the typical move, not a lean: the chances say which way history leans. Every day’s ranges are logged and graded as each horizon passes, and the note under the chart says how often they have held."],
    ["Moving averages", "The 50- and 200-day simple averages: the price above a rising 200-day is the textbook uptrend. The Hull average weighs recent days more heavily to follow turns with less lag. The 200-week average is the long anchor (see the long view)."],
    ["Bollinger bands", "The 20-day average with bands two standard deviations either side. Narrow bands — a squeeze — have often come before a big move, in either direction."],
    ["RSI (14)", "Relative Strength Index, 0 to 100: the size of up days against down days over 14 days. Above 70 is stretched up, below 30 stretched down; strong trends can stay stretched for weeks."],
    ["MACD (12-26-9)", "The gap between the 12- and 26-day exponential averages, with its own 9-day signal line. The line crossing its signal marks momentum turning; the bars show the gap between them."],
  ]],
  ["The indicator board", [
    ["How it votes", "TradingView’s published method. Fifteen moving averages each vote by where the price sits against them; ten oscillators (RSI, Stochastic, CCI, ADX, Awesome, Momentum, MACD, Stochastic RSI, Williams %R, Ultimate) each vote only at their own extreme or on their own turn, so most read neutral most days."],
    ["The verdict", "Each group’s rating is (bullish votes − bearish votes) ÷ the indicators counted, and the board is the two groups’ average: past ±0.5 it is “strongly”, inside ±0.1 neutral. It describes the chart as it stands; it is not a forecast."],
  ]],
  ["The long view", [
    ["200-week average", "The average of the last 200 weekly closes, about four years. Bitcoin’s cycle lows have sat on or near it."],
    ["Mayer multiple", "The price ÷ its 200-day average, with where today’s reading sits among every day held. High readings have come late in run-ups, low ones near lows."],
    ["Pi cycle lines", "The 111-day average against twice the 350-day average. The faster line crossing above has come within days of several of Bitcoin’s past tops (2013, 2017, April 2021) — and missed the November 2021 high."],
    ["2-year average × 1 and × 5", "Below the 2-year average has been Bitcoin’s historically cheap zone; above five times it, its historically dear one."],
    ["Golden-ratio levels", "The 350-day average times 1.6, 2, 3 and 5: levels where Bitcoin’s past runs have stalled."],
    ["Bull-market support band", "The 20-week simple and 21-week exponential averages. Bitcoin has held above the band through its bull runs and lost it in its bear markets."],
    ["Power-law fair value", "Bitcoin’s price against the time since its first block, both on log scales, has run close to a straight line. The site fits that line to the closes it holds and shows the fair value with a band one standard deviation either side; the Power law button draws them over Bitcoin’s chart. A fit of the past, not a law the future must keep."],
    ["Halving clock", "Every 210,000 blocks — about four years — the new bitcoins paid per block halve. The page shows the days since the last halving, the days to the next — counted from the chain’s own height and its recent pace of blocks — and where each cycle’s highest close came."],
    ["Halving cycles, side by side", "On Bitcoin’s page: each halving cycle’s weekly closes from the week its halving fell in, as a multiple of that week’s close, drawn against the days since, so the cycle under way can be laid over the finished ones. The closes held begin in 2015, so the 2012 cycle is not among them; three cycles are a small sample, and the chart shows them rather than predicting the fourth."],
    ["Altcoin season index", "Of the 50 largest coins (Bitcoin, dollar coins and wrapped coins aside), how many beat Bitcoin over the last 90 days: 75 or more is altcoin season, 25 or under Bitcoin season."],
  ]],
  ["How a coin moves", [
    ["Volatility", "How far the daily closes have swung, scaled to a year (crypto trades every day, so a year is 365 of them). Divide by about 19 for a typical day’s move."],
    ["Moves with Bitcoin", "The correlation of the coin’s daily moves with Bitcoin’s on the same days over 90 days: 1 is in step, 0 no tie, −1 the opposite way."],
    ["Volume against its month", "A coin’s volume on its newest complete day over the average of the thirty days before, from its own candles (so the units always match). Twice a usual day or more is a surge, listed on the Signals tab: the market noticed something, but volume alone does not say which way."],
    ["Momentum (three weeks)", "A coin’s return over the last three weeks, ranked among the list’s coins. Researchers built crypto’s momentum factor this way (Liu, Tsyvinski and Wu, 2022): the past three weeks’ winners, held a week. The Signals tab measures that rule on these coins every week, walk-forward — the top fifth against the bottom fifth the week after, year by year — and says when the gap is inside the noise."],
    ["Beta to Bitcoin", "How far the coin has moved, on average, for a 1% move in Bitcoin over the same 90 days: above 1 it swings harder than Bitcoin, below 1 softer."],
    ["Worst fall in a year", "The deepest drop from a close to a later, lower close within the last 365 days."],
    ["Month by month", "Each calendar month’s return, from the last close of the month before to its own last close, with each month’s average, middle and how often it rose. The month under way is marked. Months are few — a decade is ten Januaries — so read the table as history, not as a calendar to trade."],
  ]],
  ["On-chain", [
    ["Value locked", "The dollars deposited in each chain’s apps — lending, exchanges, staking — from DefiLlama, chain by chain and app by app; a DeFi token’s page shows its own apps’. Money arriving is activity; money leaving is the reverse."],
    ["Stablecoin supply", "Every dollar coin’s supply, from DefiLlama. New dollars arriving on-chain have tended to come before buying; dollars leaving, before selling."],
    ["DEX volume", "What changed hands on the decentralised exchanges over a day and a week, in all and by exchange."],
    ["Leverage", "Perpetual futures on Hyperliquid, the largest on-chain futures exchange: each coin’s open interest (the dollars riding on bets either way) and its funding — what the side with more bets pays the other every hour, shown as a yearly rate. Positive, the longs pay: the crowd leans higher. Funding running hot has tended to come near short-term tops, deeply negative near bottoms."],
    ["Bitcoin’s network", "From mempool.space: the fee to get into the next block (satoshis per virtual byte), the hash rate (the computing power securing the chain, in exahashes a second) and the next difficulty change (every 2,016 blocks, about two weeks, so that blocks keep coming about ten minutes apart)."],
  ]],
  ["Fear & Greed", [
    ["The index", "Alternative.me’s daily reading of the crypto market’s mood, 0 to 100, from volatility, momentum and volume, social media, Bitcoin’s dominance and search trends. Extreme fear has tended to come near lows and extreme greed near highs — but the market can sit at an extreme for weeks."],
    ["A coin’s own index", "The same idea for one coin, from its own daily candles: momentum (the close against its 30-day average), RSI, calm (the last two weeks’ swings — wild swings are fear), volume (the week’s against the month’s, signed by the week’s move) and how near the close is to its year’s high. Each part is judged against the coin’s own last year, so a coin that always swings hard is not in fear for swinging hard, and the parts are averaged into one score in the market index’s bands. It needs about five months of a coin’s candles."],
    ["What followed", "Every day of every coin’s history is put in its band, and the price a week and a month later counted: how often it was higher, and the middle move, beside the same over any day. The days overlap and cluster — a market-wide fright lands on many coins at once — so the gaps between bands say more than the decimals. A record of the past, not a forecast."],
  ]],
  ["The daily report (members)", [
    ["What it says", "For every coin on the list, every day: the chance of a higher price by tomorrow, in a week, a month and a year, beside the plain base rate (how often any coin was higher over that span), with the ranges the price stayed inside half the time and nine times in ten. Then what the chart, the board and the long view say, the levels to watch, the market around it, and what changed since yesterday."],
    ["Where the chances come from", "How often days set up like today — the six chart signals, and the market on the same side of Bitcoin’s 200-day average — were followed by a higher price, pooled over every coin and pulled toward the base rate when the history is thin."],
    ["When it leans", "A horizon only says “likelier higher” or “likelier lower” where the outlook beat the base rate on years it had never seen, and by at least three points. Otherwise it says “about the usual” or “not yet proven”. The year never leans: a decade of Bitcoin is only about ten independent looks at a year."],
    ["How it is graded", "Its record is walk-forward — each year predicted from the years before it only — and free to read on every coin’s report. Every day’s outlook is also logged and graded as each horizon passes: the live record, from 16 December 2026."],
  ]],
  ["What none of this is", [
    ["Not advice", "Every number here describes the past. Crypto prices can fall a long way, fast, and nothing on this page can promise otherwise. Never put in more than you can afford to lose."],
  ]],
];

function cxGuideHTML() {
  return `<div class="cx-guide">${CX_GUIDE.map(([title, items], i) => `<details class="card cx-guide-sec"${i === 0 ? " open" : ""}>
    <summary>${cxEsc(title)}</summary><dl>${items.map(([k, v]) => `<dt>${cxEsc(k)}</dt><dd>${cxEsc(v)}</dd>`).join("")}</dl></details>`).join("")}</div>`;
}

/* Bitcoin's network from mempool.space, as rows: the fee for the next block, the hash rate, the next difficulty change. */
function cxBtcNetRows(b, kv) {
  const eta = b.diff_eta ? new Date(b.diff_eta * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" }) : null;
  return [
    b.fee_fast != null ? kv("Fee for the next block", `${b.fee_fast} sat/vB <small>within the hour ${b.fee_hour ?? "—"} · least ${b.fee_min ?? "—"}</small>`) : "",
    b.hashrate_eh != null ? kv("Hash rate", `${b.hashrate_eh.toLocaleString("en-US")} EH/s${b.hashrate_chg_30d != null ? ` <small>${cxPct(b.hashrate_chg_30d, 1)} in a month</small>` : ""}`) : "",
    b.diff_change != null ? kv("Next difficulty change", `${cxPct(b.diff_change, 2)}${eta ? ` <small>about ${cxEsc(eta)}${b.diff_blocks_left != null ? `, ${Math.round(b.diff_blocks_left)} blocks away` : ""}</small>` : ""}`) : "",
    // The next halving, counted in blocks from the chain's height; its month from the recent pace of blocks.
    b.halving_height ? kv("Next halving", `block ${b.halving_height.toLocaleString("en-US")} <small>${Math.round(b.halving_blocks_left).toLocaleString("en-US")} blocks to go${b.halving_eta
      ? ` · about ${new Date(b.halving_eta * 1000).toLocaleDateString("en-US", { month: "short", year: "numeric", timeZone: "UTC" })} at the recent pace` : ""}</small>`) : "",
  ].join("");
}

/* A yearly funding rate in words' colours: positive (the longs pay) green-ish up, negative down, with its sign. */
function cxFunding(apr) {
  if (apr == null) return "—";
  return `<span class="${apr > 0 ? "cx-up" : apr < 0 ? "cx-down" : ""}">${apr > 0 ? "+" : ""}${cxSigned(apr, 1)}%</span>`;
}

/* A coin's own on-chain numbers, when the On-chain tab carries them: a chain's token (the value locked in its chain's
   apps), a dollar coin (its supply), Bitcoin (its network). Most coins have none, and get no card. */
function cxCoinOnchainHTML(d, c) {
  const o = d.onchain || {};
  const kv = (k, v) => `<div class="cx-kv"><span>${k}</span><b>${v}</b></div>`;
  const rows = [], from = [];
  const chains = o.chains || [];
  const i = chains.findIndex((ch) => ch.gecko_id && ch.gecko_id === c.id);
  if (i >= 0) {
    const ch = chains[i];
    rows.push(kv(`Value locked on ${cxEsc(ch.name)}`, `${cxBig(ch.tvl)} <small>#${i + 1} of the chains</small>`));
    if (ch.chg_7d != null || ch.chg_30d != null) rows.push(kv("Over a week · a month", `${cxPct(ch.chg_7d, 1)} · ${cxPct(ch.chg_30d, 1)}`));
    from.push("DefiLlama");
  }
  const app = (o.app_by_coin || {})[c.id];
  if (app) {
    const names = (app.apps || []).map(cxEsc).join(", ") + (app.more ? ` and ${app.more} more` : "");
    rows.push(kv("Value locked in its apps", `${cxBig(app.tvl)} <small>#${app.rank} of the apps</small>`));
    rows.push(kv("Over a day · a week", `${cxPct(app.chg_1d, 1)} · ${cxPct(app.chg_7d, 1)}`));
    rows.push(`<p class="cx-note">${names}</p>`);
    from.push("DefiLlama");
  }
  const st = ((o.stables || {}).coins || []).find((x) => x.gecko_id && x.gecko_id === c.id);
  if (st) {
    rows.push(kv("Supply on-chain", cxBig(st.supply)));
    rows.push(kv("Over a week · a month", `${cxPct(st.chg_7d, 2)} · ${cxPct(st.chg_30d, 2)}`));
    from.push("DefiLlama");
  }
  const perp = (o.perp_by_coin || {})[c.id];
  if (perp) {
    rows.push(kv("Funding, a year", `${cxFunding(perp.funding_apr)} <small>${perp.funding_apr > 0 ? "the longs pay" : perp.funding_apr < 0 ? "the shorts pay" : "even"}</small>`));
    rows.push(kv("Open interest", `${cxBig(perp.oi_usd)} <small>perpetual futures on Hyperliquid</small>`));
    from.push("Hyperliquid");
  }
  if (c.id === "bitcoin" && Object.keys(o.btc || {}).length) {
    rows.push(cxBtcNetRows(o.btc, kv));
    from.push("mempool.space");
  }
  if (!rows.length) return "";
  return `<div class="card cx-oc-coin"><h3 class="cx-h3">On-chain <span class="cx-asof">${[...new Set(from)].join(" · ")}</span></h3>${rows.join("")}</div>`;
}

/* HOW IT MOVES (engine/cryptorisk, free): how much the coin swings, how closely and how far it has followed Bitcoin,
   its worst fall in a year, and each calendar month's return — what the price did, never what it will do. */
/* BUYING A LITTLE AT A TIME (dollar-cost averaging), worked out on the coin's own closes: the same dollars every
   `every` days from `span` days back (or from the first close held, if the history is shorter), each buy at that
   close, and what the coins bought are worth at the latest close — against the same total spent at once on the
   first day. The buys keep a fixed calendar from the start: a date with no close buys on the next one held, and the
   dates after it stay where they were. Pure: closes in, sums out. */
function cxDca(daily, amt, every, span) {
  const rows = (daily || []).filter((r) => r[4] > 0);
  if (rows.length < 2 || !(amt > 0) || !(every >= 1)) return null;
  const last = rows[rows.length - 1];
  const start = Math.max(rows[0][0], last[0] - span * 86400);
  let k = 0, coins = 0, buys = 0, first = null;
  for (const r of rows) {
    if (r[0] < start + k * every * 86400) continue;
    if (!first) first = r;
    coins += amt / r[4];
    buys += 1;
    while (start + k * every * 86400 <= r[0]) k += 1;          // the next date on the calendar after this close
  }
  if (!buys) return null;
  const spent = buys * amt, worth = coins * last[4];
  const lump = (spent / first[4]) * last[4];
  return { buys, spent, coins, avg: spent / coins, worth, gain: worth - spent, gainPct: (worth / spent - 1) * 100,
    from: first[0], to: last[0], lump, lumpPct: (lump / spent - 1) * 100, short: rows[0][0] > last[0] - span * 86400 };
}

const CX_DCA_EVERY = [[7, "Every week"], [14, "Every two weeks"], [30, "Every month"]];
const CX_DCA_SPAN = [[365, "A year"], [730, "Two years"], [1461, "Four years"], [36500, "All the closes held"]];

/* Which closes the calculator reads: the daily ones, unless the span reaches back past them and the buys are a week
   or more apart — then the weekly closes, which go back years further. */
function cxDcaRows(doc, span, every) {
  const daily = (doc && doc.daily) || [], weekly = (doc && doc.weekly) || [];
  if (!daily.length) return { rows: weekly, weekly: weekly.length > 0, from: null };
  const from = daily[0][0], want = daily[daily.length - 1][0] - span * 86400;
  if (want < from && every >= 7 && weekly.length > 1 && weekly[0][0] < from) return { rows: weekly, weekly: true, from };
  return { rows: daily, weekly: false, from };
}

function cxDcaOutHTML(doc, c) {
  const src = cxDcaRows(doc, CX.dca.span, CX.dca.every);
  const r = cxDca(src.rows, CX.dca.amt, CX.dca.every, CX.dca.span);
  if (!r) return `<p class="cx-note">Not enough daily closes yet to work this out.</p>`;
  const kv = (k, v) => `<div class="cx-kv"><span>${k}</span><b>${v}</b></div>`;
  const signed = (v) => `<span class="${v > 0 ? "cx-up" : v < 0 ? "cx-down" : ""}">${v > 0 ? "+" : ""}${cxMoney(v)}</span>`;
  const amount = r.coins.toLocaleString("en-US", { maximumFractionDigits: r.coins >= 100 ? 2 : 6 });
  return `${kv("Spent", `${cxMoney(r.spent)} <small>${r.buys} buys, ${cxDay(r.from)} to ${cxDay(r.to)}</small>`)}
    ${kv(`${cxEsc(c.sym)} bought`, `${amount} <small>an average of ${cxUsd(r.avg)} each</small>`)}
    ${kv("Worth now", `${cxMoney(r.worth)} <small>${signed(r.gain)} · ${cxPct(r.gainPct, 1)}</small>`)}
    ${kv("All at once instead", `${cxMoney(r.lump)} <small>the same ${cxMoney(r.spent)} on ${cxDay(r.from)}: ${cxPct(r.lumpPct, 1)}</small>`)}
    ${src.weekly ? `<p class="cx-note">Worked on weekly closes, which reach further back than the daily ones held${src.from ? ` (from ${cxDay(src.from)})` : ""}.</p>` : ""}
    ${r.short ? `<p class="cx-note">The closes held start ${cxDay(r.from)}, so the span starts there.</p>` : ""}`;
}

function cxDcaHTML(doc, c) {
  if (c.kind !== "coin" || !(doc && ((doc.daily || []).length > 1 || (doc.weekly || []).length > 1))) return "";
  const opt = (list, v) => list.map(([k, l]) => `<option value="${k}"${k === v ? " selected" : ""}>${l}</option>`).join("");
  return `<div class="card cx-dca"><h3 class="cx-h3">Buying a little at a time <span class="cx-asof">from ${cxEsc(c.name)}’s own closes</span></h3>
    <form class="cx-dca-form" data-cx-dca-form novalidate>
      <label><span>Dollars each time</span><input type="number" inputmode="decimal" min="1" step="any" name="amt" value="${CX.dca.amt}"></label>
      <label><span>How often</span><select name="every">${opt(CX_DCA_EVERY, CX.dca.every)}</select></label>
      <label><span>Starting</span><select name="span">${opt(CX_DCA_SPAN, CX.dca.span)}</select></label>
    </form>
    <div data-cx-dca-out>${cxDcaOutHTML(doc, c)}</div>
    <p class="cx-note">Each buy at that day’s close, with no fees or spread; a sum of the past, not a forecast.</p></div>`;
}

function cxMovesHTML(doc, c) {
  const k = doc && doc.risk;
  if (c.kind !== "coin" || !k) return "";
  const kv = (label, v, tip) => `<div class="cx-kv"${tip ? ` title="${escapeAttr(tip)}"` : ""}><span>${label}</span><b>${v}</b></div>`;
  const rows = [];
  if (c.mom3 != null && c.mom_p != null) {
    rows.push(kv("Momentum, 3 weeks", `${cxPct(c.mom3, 1)} <small>beat ${c.mom_p}% of the list’s other coins${c.mom_f ? ` · ${cxEsc(CX_MOM_WORDS[c.mom_f] || "").toLowerCase()}` : ""}</small>`,
      "Its return over the last three weeks, ranked among the list’s coins (the Signals tab has the rule’s record)"));
  }
  if (k.vol_x != null) {
    rows.push(kv("Volume, newest day", `${cxVolX(k.vol_x)} <small>its average day over the month before</small>`,
      "The newest complete day’s volume over the average of the thirty days before it, from its own candles"));
  }
  if (k.vol_30 != null) {
    rows.push(kv("Volatility, 30 days", `${Math.round(k.vol_30)}% a year <small>about ${(k.vol_30 / Math.sqrt(365)).toFixed(1)}% a day</small>`,
      "How far the daily closes have swung, scaled to a year: the higher, the wilder the ride"));
  }
  if (k.vol_90 != null) rows.push(kv("Volatility, 90 days", `${Math.round(k.vol_90)}% a year`));
  if (k.btc_corr != null) {
    rows.push(kv("Moves with Bitcoin", `${cxSigned(k.btc_corr, 2)} <small>${cxCorrWords(k.btc_corr)}</small>`,
      "The correlation of the daily moves over 90 days: 1 is in step, 0 is no tie, −1 is the opposite way"));
  }
  if (k.btc_beta != null) {
    rows.push(kv("Beta to Bitcoin", `${cxSigned(k.btc_beta, 2)}× <small>a 1% move in Bitcoin has come with ${cxSigned(k.btc_beta, 1)}% here</small>`,
      "Over 90 days, on average: above 1 swings harder than Bitcoin, below 1 softer"));
  }
  const f = k.fall_365;
  if (f && f.pct != null) rows.push(kv("Worst fall in a year", `${cxPct(f.pct, 1)}${f.pct < 0 ? ` <small>${cxDay(f.from)} → ${cxDay(f.to)}</small>` : ""}`));
  const months = cxMonthsHTML(k.monthly);
  if (!rows.length && !months) return "";
  return `<div class="card cx-moves"><h3 class="cx-h3">How it moves</h3><div class="cx-moves-kv">${rows.join("")}</div>${months}
    <p class="cx-note">What the price has done, from its own closes; none of it says what it will do.</p></div>`;
}

/* A plain number with a true minus sign, as the months' table writes them. */
function cxSigned(v, d) { return `${v < 0 ? "−" : ""}${Math.abs(v).toFixed(d)}`; }

function cxCorrWords(r) {
  if (r >= 0.8) return "closely in step";
  if (r >= 0.5) return "mostly in step";
  if (r >= 0.2) return "loosely";
  if (r > -0.2) return "barely tied";
  return "the other way";
}

/* Each calendar month's return, a row a year (newest first) and a column a month, shaded by size; the year's own
   figure compounds the months shown, and the foot gives each month's average, middle and how often it rose. */
function cxMonthsHTML(m) {
  const done = (m && m.months) || [];
  if (done.length < 6) return "";
  const names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const byYear = {};
  for (const [y, mo, p] of done) (byYear[y] = byYear[y] || {})[mo] = p;
  const now = m.to_date;
  if (now) (byYear[now[0]] = byYear[now[0]] || {})[now[1]] = now[2];
  const shade = (p) => {
    const a = Math.abs(p), side = p > 0 ? "u" : "d";
    if (p === 0) return "";
    return `cx-mo-${side}${a >= 30 ? 4 : a >= 15 ? 3 : a >= 5 ? 2 : 1}`;
  };
  const fmt = (p) => `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(p).toFixed(0)}%`;
  const cell = (p, partial) => (p == null ? `<td class="cx-mo"></td>`
    : `<td class="cx-mo ${shade(p)}"${partial ? ` title="So far this month"` : ""}>${fmt(p)}${partial ? "<sup>*</sup>" : ""}</td>`);
  const years = Object.keys(byYear).map(Number).sort((a, b) => b - a);
  const body = years.map((y) => {
    const row = byYear[y];
    let total = 1;
    for (let i = 1; i <= 12; i += 1) if (row[i] != null) total *= 1 + row[i] / 100;
    const yp = (total - 1) * 100;
    return `<tr><th scope="row">${y}</th>${names.map((_, i) => cell(row[i + 1], now && now[0] === y && now[1] === i + 1)).join("")}
      <td class="cx-mo cx-mo-y ${shade(yp)}">${fmt(yp)}</td></tr>`;
  }).join("");
  const col = (i) => done.filter((x) => x[1] === i + 1).map((x) => x[2]).sort((a, b) => a - b);
  const mid = (xs) => (xs.length % 2 ? xs[(xs.length - 1) / 2] : (xs[xs.length / 2 - 1] + xs[xs.length / 2]) / 2);
  const foot = (label, fn) => `<tr><th scope="row">${label}</th>${names.map((_, i) => {
    const xs = col(i);
    return xs.length ? fn(xs) : "<td></td>";
  }).join("")}<td></td></tr>`;
  const avgRow = foot("Average", (xs) => { const a = xs.reduce((s, x) => s + x, 0) / xs.length; return `<td class="cx-mo ${shade(a)}">${fmt(a)}</td>`; });
  const midRow = foot("Middle", (xs) => { const a = mid(xs); return `<td class="cx-mo ${shade(a)}">${fmt(a)}</td>`; });
  const upRow = foot("Rose", (xs) => `<td class="cx-mo-n">${xs.filter((x) => x > 0).length}/${xs.length}</td>`);
  return `<div class="cx-rec-wrap cx-months-wrap"><table class="cx-months" aria-label="Each month’s return, by year">
    <thead><tr><th scope="col">Year</th>${names.map((n) => `<th scope="col">${n}</th>`).join("")}<th scope="col">Year</th></tr></thead>
    <tbody>${body}</tbody><tfoot>${avgRow}${midRow}${upRow}</tfoot></table></div>
    ${now ? `<p class="cx-note"><sup>*</sup> The month under way, to the last close.</p>` : ""}`;
}

/* ON-CHAIN (engine/sources/onchain, free): the measures the chain-data sites chart — where the money sits (value
   locked in each chain's apps), the dollars on-chain (stablecoin supply: new dollars arriving is the market's fuel),
   the decentralised exchanges' volume, and Bitcoin's own network (fees, hash rate, the next difficulty change). */
function cxOnchainHTML(d) {
  const o = d.onchain || {};
  const chains = o.chains || [], st = o.stables || {}, dx = o.dexs || {}, b = o.btc || {}, apps = o.apps || [];
  const perps = o.perps || [];
  if (!chains.length && !st.total && !dx.total_24h && !Object.keys(b).length && !apps.length && !perps.length) {
    return `<div class="cx-empty">The on-chain feeds have not answered yet: DefiLlama and mempool.space are asked every few minutes.</div>`;
  }
  const kv = (k, v) => `<div class="cx-kv"><span>${k}</span><b>${v}</b></div>`;
  const chainRows = chains.slice(0, 15).map((c, i) => `<tr><td class="cx-oc-rank">${i + 1}</td>
    <td>${cxEsc(c.name)}${c.sym ? ` <span class="cx-sym">${cxEsc(c.sym)}</span>` : ""}</td><td class="cx-num">${cxBig(c.tvl)}</td>
    <td class="cx-num">${cxPct(c.chg_1d, 1)}</td><td class="cx-num">${cxPct(c.chg_7d, 1)}</td><td class="cx-num">${cxPct(c.chg_30d, 1)}</td></tr>`).join("");
  const stables = (st.coins || []).map((c) => `<tr><td>${cxEsc(c.name)} <span class="cx-sym">${cxEsc(c.sym)}</span></td>
    <td class="cx-num">${cxBig(c.supply)}</td><td class="cx-num">${cxPct(c.chg_7d, 2)}</td><td class="cx-num">${cxPct(c.chg_30d, 2)}</td></tr>`).join("");
  const appRows = apps.map((a, i) => `<tr><td class="cx-oc-rank">${i + 1}</td>
    <td>${cxEsc(a.name)}${a.sym ? ` <span class="cx-sym">${cxEsc(a.sym)}</span>` : ""}<br><small class="cx-oc-cat">${cxEsc(a.category || "")}${(a.chains || []).length ? ` · ${cxEsc(a.chains.join(", "))}` : ""}</small></td>
    <td class="cx-num">${cxBig(a.tvl)}</td><td class="cx-num">${cxPct(a.chg_1d, 1)}</td><td class="cx-num">${cxPct(a.chg_7d, 1)}</td></tr>`).join("");
  const perpRows = perps.map((p) => `<tr><td>${cxEsc(p.sym)}</td><td class="cx-num">${cxBig(p.oi_usd)}</td>
    <td class="cx-num">${cxFunding(p.funding_apr)}</td><td class="cx-num">${p.vol_24h != null ? cxBig(p.vol_24h) : "—"}</td></tr>`).join("");
  const dexRows = (dx.protocols || []).slice(0, 8).map((p) => `<tr><td>${cxEsc(p.name)} <span class="cx-sym">${cxEsc((p.chains || []).join(", "))}</span></td>
    <td class="cx-num">${cxBig(p.vol_24h)}</td><td class="cx-num">${cxPct(p.chg_1d, 1)}</td></tr>`).join("");
  return `<div class="cx-onchain">
    ${chainRows ? `<div class="card cx-oc"><h3 class="cx-h3">Where the money sits <span class="cx-asof">value locked in each chain’s apps</span></h3>
      <div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col" class="cx-oc-rank">#</th><th scope="col">Chain</th><th scope="col">Value locked</th>
      <th scope="col">1d</th><th scope="col">7d</th><th scope="col">30d</th></tr></thead><tbody>${chainRows}</tbody></table></div></div>` : ""}
    ${appRows ? `<div class="card cx-oc"><h3 class="cx-h3">The largest apps <span class="cx-asof">value locked: lending, exchanges, staking</span></h3>
      <div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col" class="cx-oc-rank">#</th><th scope="col">App</th>
      <th scope="col">Value locked</th><th scope="col">1d</th><th scope="col">7d</th></tr></thead><tbody>${appRows}</tbody></table></div></div>` : ""}
    ${st.total ? `<div class="card cx-oc"><h3 class="cx-h3">The dollars on-chain <span class="cx-asof">stablecoin supply</span></h3>
      ${kv("All dollar stablecoins", `${cxBig(st.total)} <small>${cxPct(st.chg_7d, 2)} this week</small>`)}
      ${kv("Over a day · a month", `${cxPct(st.chg_1d, 2)} · ${cxPct(st.chg_30d, 2)}`)}
      ${stables ? `<div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Coin</th><th scope="col">Supply</th>
        <th scope="col">7d</th><th scope="col">30d</th></tr></thead><tbody>${stables}</tbody></table></div>` : ""}
      <p class="cx-note">New dollars arriving on-chain have tended to come before buying; dollars leaving, before selling.</p></div>` : ""}
    ${dx.total_24h ? `<div class="card cx-oc"><h3 class="cx-h3">Decentralised exchanges <span class="cx-asof">volume</span></h3>
      ${kv("The last day", `${cxBig(dx.total_24h)} <small>${cxPct(dx.chg_1d, 1)}</small>`)}
      ${dx.total_7d ? kv("The last week", cxBig(dx.total_7d)) : ""}
      ${dexRows ? `<div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Exchange</th><th scope="col">24h</th>
        <th scope="col">1d</th></tr></thead><tbody>${dexRows}</tbody></table></div>` : ""}</div>` : ""}
    ${perpRows ? `<div class="card cx-oc"><h3 class="cx-h3">Leverage <span class="cx-asof">perpetual futures on Hyperliquid</span></h3>
      <div class="cx-rec-wrap"><table class="cx-rec-t"><thead><tr><th scope="col">Coin</th><th scope="col">Open interest</th>
      <th scope="col">Funding, a year</th><th scope="col">24h volume</th></tr></thead><tbody>${perpRows}</tbody></table></div>
      <p class="cx-note">Funding is what the side with more bets pays the other, every hour: positive, the longs pay — the crowd leans higher. Funding running hot has tended to come near short-term tops, deeply negative near bottoms.</p></div>` : ""}
    ${Object.keys(b).length ? `<div class="card cx-oc"><h3 class="cx-h3">Bitcoin’s network</h3>${cxBtcNetRows(b, kv)}
      <p class="cx-note">The miners’ side: a rising hash rate is more machines securing the chain; fees climb when blocks are full.</p></div>` : ""}
  </div>
  <p class="cx-note cx-sig-foot">On-chain data from <a href="https://defillama.com" target="_blank" rel="noopener noreferrer">DefiLlama</a>,
    <a href="https://mempool.space" target="_blank" rel="noopener noreferrer">mempool.space</a> and
    <a href="https://hyperliquid.xyz" target="_blank" rel="noopener noreferrer">Hyperliquid</a>; facts about the market’s plumbing, not forecasts.</p>`;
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
  // The top hundred real coins: past that the tiles are too small to read at any screen size.
  const coins = (d.coins || []).filter((c) => c.kind === "coin" && c.mcap).slice(0, 100);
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
  cxWatchResize();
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
/* THE MARKET'S MOOD (free): Alternative.me's Fear & Greed now against a day, a week, a month and a year ago, with
   the feed's own label for each, and the year as a line between the fear (25) and greed (75) marks. */
const CX_FNG_WORDS = { EF: "Extreme fear", F: "Fear", N: "Neutral", G: "Greed", EG: "Extreme greed" };

function cxMoodHTML(d) {
  const year = d.fng_year || [];
  if (year.length < 2) return "";
  const byDay = new Map(year.map((r) => [r[0], r]));
  const last = year[year.length - 1];
  const at = (back) => {
    for (let k = 0; k <= 3; k += 1) {                  // the feed skips a day now and then: take the nearest before
      const r = byDay.get(last[0] - back - k);
      if (r) return r;
    }
    return null;
  };
  const cell = (label, r) => (r ? `<div class="cx-mood-c"><span>${label}</span><b class="${/G/.test(r[2]) ? "cx-up" : /F/.test(r[2]) ? "cx-down" : ""}">${r[1]}</b>
    <small>${cxEsc(CX_FNG_WORDS[r[2]] || "")}</small></div>` : "");
  const W = 600, H = 70;
  const pts = year.map((r, i) => `${(i / (year.length - 1) * W).toFixed(1)},${(H - r[1] / 100 * H).toFixed(1)}`).join(" ");
  const mark = (v) => `<line x1="0" x2="${W}" y1="${H - v / 100 * H}" y2="${H - v / 100 * H}" class="cx-mood-mark"/>`;
  return `<div class="card cx-mood"><h3 class="cx-h3">The market’s mood <span class="cx-asof">Fear &amp; Greed, Alternative.me</span></h3>
    <div class="cx-mood-row">${cell("Today", last)}${cell("Yesterday", at(1))}${cell("A week ago", at(7))}${cell("A month ago", at(30))}${cell("A year ago", at(365))}</div>
    <svg class="cx-mood-line" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"
      aria-label="The Fear and Greed index over the last ${year.length} days">${mark(25)}${mark(75)}<polyline points="${pts}"/></svg>
    <p class="cx-note">Under the lower line is fear, over the upper one greed. Extreme fear has tended to come near lows and extreme greed near highs — but the mood can sit at an extreme for weeks.</p></div>`;
}

function cxSignalsHTML(d) {
  return cxMoodHTML(d) + cxMoodBoardHTML(d) + cxMomentumHTML(d) + cxVolSurgeHTML(d) + cxSignalListsHTML(d);
}

/* VOLUME SURGES (engine/cryptorisk.volume_surge — free): each coin's newest complete day of volume against the month
   before it, on its own candles' series. A surge says the market noticed something; it does not say which way. */
const CX_SURGE = 2;                               // twice a usual day: the list's line

function cxVolX(x) {
  if (x == null) return "—";
  return `<span class="${x >= CX_SURGE ? "cx-surge" : ""}">${x >= 10 ? Math.round(x) : x.toFixed(1)}×</span>`;
}

function cxVolSurgeHTML(d) {
  const all = (d.coins || []).filter((c) => c.kind === "coin" && c.vol_x != null);
  if (all.length < 10) return "";
  const hot = all.filter((c) => c.vol_x >= CX_SURGE).sort((a, b) => b.vol_x - a.vol_x).slice(0, 8);
  const rows = hot.map((c) => `<li><a href="#crypto/${encodeURIComponent(c.id)}" class="cx-sig-a">
      ${cxIcon(c, 22)}<span class="cx-sig-n"><b>${cxEsc(c.name)}</b> <span class="cx-sym">${cxEsc(c.sym)}</span></span>
      <span class="cx-sig-t">${cxVolX(c.vol_x)} a usual day</span><span class="cx-num">${cxPct(c.chg_24h, 1)}</span></a></li>`).join("");
  return `<div class="card cx-surges"><h3 class="cx-h3">Volume surges <span class="cx-asof">the newest day against its month</span></h3>
    ${hot.length ? `<ul class="cx-sig-list">${rows}</ul>` : `<p class="cx-note">No coin on the list traded twice its usual day on the newest close.</p>`}
    <p class="cx-note">Each coin’s volume on its newest complete day over the average of the thirty days before, from
    its own candles. A surge says the market noticed something; it does not say which way — the day’s move beside it
    does.</p></div>`;
}

/* MOMENTUM ACROSS COINS (engine/cryptomomentum.py — free): each Sunday the list's coins ranked on their last three
   weeks' return, each fifth followed through the week after — the rule Liu, Tsyvinski and Wu published (2022),
   measured on the site's own coins, walk-forward. The page says what the record shows, the noise included: a gap
   inside two standard errors is called no reliable edge, whichever way it leans. */
const CX_MOM_WORDS = { 5: "Top fifth", 4: "Upper middle", 3: "Middle", 2: "Lower middle", 1: "Bottom fifth" };

/* A coin's three weeks in a cell: the return, the top and bottom fifths marked. */
function cxMomCell(c) {
  if (c.mom3 == null) return "—";
  const tag = c.mom_f === 5 ? ` <span class="cx-momtag cx-mom-top" title="Top fifth of the list on three weeks">▲</span>`
    : c.mom_f === 1 ? ` <span class="cx-momtag cx-mom-bot" title="Bottom fifth of the list on three weeks">▼</span>` : "";
  return `${cxPct(c.mom3, 1)}${tag}`;
}

/* What the record says, in words: which way the gap leans, and whether it is more than the weeks' noise. */
function cxMomVerdict(r) {
  if (!r || !r.weeks || r.se == null) return "";
  if (Math.abs(r.gap) < 2 * r.se) return "inside the noise of these weeks: no reliable edge from momentum alone";
  return r.gap > 0 ? "the past three weeks’ winners have tended to keep winning the week after"
    : "the past three weeks’ winners have tended to give some back the week after";
}

function cxMomentumHTML(d) {
  const coins = (d.coins || []).filter((c) => c.kind === "coin" && c.mom3 != null);
  const r = d.momentum_record;
  if (coins.length < 10 && !(r && r.weeks)) return "";
  const pt = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;
  const sorted = coins.slice().sort((a, b) => b.mom3 - a.mom3);
  const ends = Math.min(6, Math.floor(sorted.length / 2));
  const list = (rows) => `<ul class="cx-sig-list">${rows.map((c) => `<li><a href="#crypto/${encodeURIComponent(c.id)}" class="cx-sig-a">
      ${cxIcon(c, 22)}<span class="cx-sig-n"><b>${cxEsc(c.name)}</b> <span class="cx-sym">${cxEsc(c.sym)}</span></span>
      <span class="cx-num">${cxPct(c.mom3, 1)}</span></a></li>`).join("")}</ul>`;
  const lists = ends ? `<div class="cx-mb-cols"><div><h4 class="cx-h4">Leaders</h4>${list(sorted.slice(0, ends))}</div>
      <div><h4 class="cx-h4">Laggards</h4>${list(sorted.slice(-ends).reverse())}</div></div>` : "";
  let rec = `<p class="cx-note">The record waits for ten coins with three weeks of closes on the same Sundays.</p>`;
  if (r && r.weeks) {
    const years = Object.entries(r.years || {}).map(([y, s]) => `<tr><th scope="row">${cxEsc(y)}</th><td>${s.weeks}</td>
      <td>${pt(s.top)}</td><td>${pt(s.bottom)}</td><td class="${s.gap > 0 ? "cx-up" : s.gap < 0 ? "cx-down" : ""}">${pt(s.gap)}</td>
      <td>${Math.round(s.led * 100)}%</td></tr>`).join("");
    const recent = r.recent && r.recent.weeks ? `<p class="cx-note">The last ${r.recent.weeks} weeks: the top fifth ${pt(r.recent.top)} a week,
      the bottom ${pt(r.recent.bottom)}; the top led in ${Math.round(r.recent.led * 100)}% of them — ${cxMomVerdict(r.recent)}.</p>` : "";
    rec = `<p class="cx-mom-rec">Over ${r.weeks.toLocaleString("en-US")} weeks since ${cxDay(r.since)}, about ${Math.round(r.coins)} coins
      a week: the top fifth averaged <b>${pt(r.top)}</b> the week after, the bottom fifth <b>${pt(r.bottom)}</b>, every ranked
      coin ${pt(r.all)}. The top led in ${Math.round(r.led * 100)}% of the weeks, by ${pt(r.gap)} a week on average
      (± ${r.se != null ? r.se.toFixed(2) : "—"}, the middle week ${pt(r.mid_gap)}): ${cxMomVerdict(r)}.</p>${recent}
      <table class="cx-mom-years"><caption>Year by year</caption><thead><tr><th scope="col">Year</th><th scope="col">Weeks</th>
      <th scope="col">Top fifth</th><th scope="col">Bottom fifth</th><th scope="col">Gap</th><th scope="col">Top led</th></tr></thead>
      <tbody>${years}</tbody></table>`;
  }
  return `<div class="card cx-mom">
    <h3 class="cx-h3">Momentum <span class="cx-asof">the last three weeks’ winners, and what came next</span></h3>
    ${lists}${rec}
    <p class="cx-note">Each Sunday the list’s coins are ranked on their return over the last three weeks and each fifth is
    followed through the next week — the rule crypto researchers published, measured here on these coins and never
    fitted to them. The coins are today’s list, so coins that died or fell off it are missing from the past, which
    flatters what lasted. A record of the past, not a forecast.</p></div>`;
}

/* A COIN'S OWN FEAR & GREED (engine/cryptomood.py — free, like the indicator board): five parts, each judged against
   the coin's own last year, as one score in the market index's own bands; the parts as bars; the last 90 days; and
   what followed each band, pooled over every coin the site follows (the board's mood_record). */
const CX_MOOD_BANDS = ["EF", "F", "N", "G", "EG"];
const CX_MOOD_EDGES = [[0, 24, "EF"], [24, 46, "F"], [46, 54, "N"], [54, 75, "G"], [75, 100, "EG"]];
const CX_MOOD_PARTS = [
  ["mom", "Momentum", "The close against its 30-day average, against where the coin usually sits"],
  ["rsi", "RSI 14", "The 14-day relative strength index itself: 70 and up overbought, 30 and under oversold"],
  ["vol", "Calm", "The last 14 days’ swings against the year’s: wild swings read as fear, calm as confidence"],
  ["volu", "Volume", "The week’s volume against the month’s, signed by the week’s move: buying on a surge is greed"],
  ["high", "Near its high", "How close the close sits to its 365-day high, against how close it usually sits"],
];

/* A score's band, at the engine's own edges (24, 46, 54, 75). */
function cxMoodBand(v) {
  return v <= 24 ? "EF" : v <= 46 ? "F" : v <= 54 ? "N" : v <= 75 ? "G" : "EG";
}

/* A mood as a chip in its band's colour: the score, and the band's words unless `short`. */
function cxMoodChip(score, band, short = false) {
  if (score == null) return `<span class="cx-flat">—</span>`;
  const b = band || cxMoodBand(score);
  const words = CX_FNG_WORDS[b] || "";
  return `<span class="cx-mchip cx-m-${b}" title="${escapeAttr(words)}"><b>${Math.round(score)}</b>${short ? "" : ` ${cxEsc(words)}`}</span>`;
}

/* The dial: the five bands as arcs, the needle swept in from extreme fear to the score (CSS, and still for a reader
   who asks for less motion). The site's colour tokens, so it follows the light and dark themes. */
function cxMoodGauge(score) {
  const cx = 110, cy = 108, r = 88;
  const pt = (v) => {
    const a = Math.PI * (1 - v / 100);
    return [cx + r * Math.cos(a), cy - r * Math.sin(a)];
  };
  const arcs = CX_MOOD_EDGES.map(([a, b, code]) => {
    const [x1, y1] = pt(a + 0.7), [x2, y2] = pt(b - 0.7);
    return `<path class="cx-mg-arc cx-m-${code}" d="M${x1.toFixed(1)} ${y1.toFixed(1)} A${r} ${r} 0 0 1 ${x2.toFixed(1)} ${y2.toFixed(1)}"/>`;
  }).join("");
  const deg = ((Math.max(0, Math.min(100, score)) - 50) * 1.8).toFixed(1);
  return `<svg class="cx-mg" viewBox="0 0 220 120" aria-hidden="true">${arcs}
    <g class="cx-mg-needle" style="--a:${deg}deg"><path d="M${cx - 5} ${cy} L${cx} ${cy - r + 14} L${cx + 5} ${cy} Z"/></g>
    <circle class="cx-mg-hub" cx="${cx}" cy="${cy}" r="7"/></svg>`;
}

/* The last 90 days of the score over the five bands' stripes, placed by day (a missing day leaves its gap). */
function cxMoodStripHTML(hist, name) {
  if (!hist || hist.length < 2) return "";
  const W = 600, H = 80;
  const t0 = hist[0][0], t1 = hist[hist.length - 1][0];
  const x = (t) => ((t - t0) / Math.max(1, t1 - t0) * W).toFixed(1);
  const y = (v) => (H - v / 100 * H).toFixed(1);
  const zones = CX_MOOD_EDGES.map(([a, b, code]) => `<rect class="cx-ms-zone cx-m-${code}" x="0" width="${W}" y="${y(b)}" height="${((b - a) / 100 * H).toFixed(1)}"/>`).join("");
  return `<div class="cx-ms-wrap"><svg class="cx-ms" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"
    aria-label="${escapeAttr(`${name}’s own Fear and Greed over the last ${hist.length} days`)}">${zones}<polyline points="${hist.map(([t, v]) => `${x(t)},${y(v)}`).join(" ")}"/></svg>
    <div class="cx-ms-ax"><span>${cxDay(t0)}</span><span>The last ${hist.length} days</span><span>${cxDay(t1)}</span></div></div>`;
}

/* What followed each band, 7 and 30 days on, pooled over every coin's history (engine/cryptomood.record): how often
   the price was higher and the middle move, beside the same over any day. `only` keeps one band (a coin's page). */
function cxMoodRecordHTML(rec, only) {
  if (!rec || !rec["7"] || !rec["30"]) return "";
  const mv = (v) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(1)}%`;
  const cell = (s) => (s && s.up != null ? `${Math.round(s.up * 100)}%<small>middle ${mv(s.mid)}</small>`
    : `<span class="cx-flat">${s && s.n ? "too few days" : "—"}</span>`);
  const bands = only ? [only, "all"] : CX_MOOD_BANDS.concat("all");
  const rows = bands.map((b) => {
    const w = rec["7"][b], m = rec["30"][b];
    const name = b === "all" ? "Any day" : `<i class="cx-mdot cx-m-${b}"></i>${cxEsc(CX_FNG_WORDS[b])}`;
    return `<tr class="${b === only ? `on cx-m-${b}` : ""}"><th scope="row">${name}</th><td>${w && w.n != null ? w.n.toLocaleString("en-US") : "—"}</td>
      <td>${cell(w)}</td><td>${cell(m)}</td></tr>`;
  }).join("");
  return `<table class="cx-mood-rec"><caption>What followed, over every day of ${rec.coins} coins’ own history</caption>
    <thead><tr><th scope="col">The coin’s own index</th><th scope="col">Days</th><th scope="col">Higher a week on</th>
    <th scope="col">Higher a month on</th></tr></thead><tbody>${rows}</tbody></table>`;
}

/* The coin page's card. `doc` is the coin's own file (its parts and 90 days); before it comes, the list's score
   alone. `still` draws it without the sweep (the card redrawn when the file lands, after a first draw). */
function cxCoinMoodHTML(doc, c, d, still = false) {
  if (c.kind !== "coin") return "";
  const m = doc && doc.mood;
  const score = m ? m.score : c.mood;
  const title = `<h3 class="cx-h3">Fear &amp; Greed <span class="cx-asof">${cxEsc(c.name)}’s own, against its own year${m ? ` · the ${cxDay(m.day)} close` : ""}</span></h3>`;
  if (score == null) {
    if (!doc && c.chart) return `<div class="card cx-cmood">${title}<p class="cx-note">Loading…</p></div>`;
    // A coin looked up past the list: the site's runs work the index out for the list's coins only, and the lookup
    // has none — so nothing is coming, however long its history.
    if (c.offList) return `<div class="card cx-cmood">${title}<p class="cx-note">A coin’s own index is worked out
      every day for the coins on the list (not dollar coins or wrapped copies), not for a coin looked up past them.</p></div>`;
    // A file that already holds the months (one written before the index came in, after a deploy) waits for the
    // site's next run, not for months of candles the coin has had for years.
    if (doc && (doc.daily || []).length >= 150) return `<div class="card cx-cmood">${title}<p class="cx-note">${cxEsc(c.name)}’s own
      index comes with the site’s next run (within the hour).</p></div>`;
    return `<div class="card cx-cmood">${title}<p class="cx-note">${cxEsc(c.name)}’s own index waits for about five months
      of its daily candles: each part is judged against the coin’s own history.</p></div>`;
  }
  const band = (m && m.band) || c.mood_b || cxMoodBand(score);
  const week = m && m.week_ago != null ? m.week_ago : null;
  const delta = week != null ? Math.round(score) - Math.round(week) : null;
  const parts = (m && m.parts) || null;
  const bars = parts ? CX_MOOD_PARTS.map(([k, label, tip]) => {
    const v = parts[k];
    return `<div class="cx-mp" title="${escapeAttr(tip)}"><span class="cx-mp-k">${label}</span>${v == null
      ? `<span class="cx-mp-bar"></span><span class="cx-mp-v cx-flat">—</span>`
      : `<span class="cx-mp-bar"><i class="cx-m-${cxMoodBand(v)}" style="width:${Math.max(3, Math.min(100, v)).toFixed(0)}%"></i></span><span class="cx-mp-v">${Math.round(v)}</span>`}</div>`;
  }).join("") : "";
  return `<div class="card cx-cmood${still ? " cx-cmood-still" : ""}">${title}
    <div class="cx-cmood-top">
      <div class="cx-cmood-dial">${cxMoodGauge(score)}
        <div class="cx-cmood-read cx-m-${band}"><b>${Math.round(score)}</b><span>${cxEsc(CX_FNG_WORDS[band] || "")}</span></div>
        ${delta != null ? `<div class="cx-cmood-week">${delta > 0 ? "▲" : delta < 0 ? "▼" : "•"} ${Math.abs(delta)} from a week ago (${Math.round(week)})</div>` : ""}
      </div>
      ${bars ? `<div class="cx-mparts">${bars}</div>` : ""}
    </div>
    ${m ? cxMoodStripHTML(m.hist, c.name) : ""}
    ${cxMoodRecordHTML(d && d.mood_record, band)}
    <p class="cx-note">Each part is judged against ${cxEsc(c.name)}’s own last year, so a coin that always swings hard is
    not in fear for swinging hard. It describes the chart; the table says what followed before, not what will.</p></div>`;
}

/* EVERY COIN'S OWN MOOD (the Signals tab, free): how the list's coins spread over the five bands — a band opens the
   list filtered to it — the middle coin's score, the most fearful and the greediest, and the record by band. */
function cxMoodBoardHTML(d) {
  const coins = (d.coins || []).filter((c) => c.kind === "coin" && c.mood != null);
  if (coins.length < 5) return "";
  const bandOf = (c) => c.mood_b || cxMoodBand(c.mood);
  const count = Object.fromEntries(CX_MOOD_BANDS.map((b) => [b, 0]));
  coins.forEach((c) => { count[bandOf(c)] += 1; });
  const sorted = coins.slice().sort((a, b) => a.mood - b.mood);
  const mid = sorted[Math.floor((sorted.length - 1) / 2)].mood;
  const ends = Math.min(6, Math.floor(sorted.length / 2));        // a short list: no coin at both ends
  const seg = CX_MOOD_BANDS.filter((b) => count[b]).map((b) => `<button type="button" class="cx-mb-seg cx-m-${b}"
    style="flex-grow:${count[b]}" data-cx-mood-band="${b}" title="${escapeAttr(`${CX_FNG_WORDS[b]}: ${count[b]} coins`)}"
    aria-label="${escapeAttr(`${CX_FNG_WORDS[b]}: ${count[b]} coins — show them`)}"></button>`).join("");
  const legend = CX_MOOD_BANDS.map((b) => `<span class="cx-mb-l"><i class="cx-m-${b}"></i>${cxEsc(CX_FNG_WORDS[b])} <b>${count[b]}</b></span>`).join("");
  const list = (rows) => `<ul class="cx-sig-list">${rows.map((c) => `<li><a href="#crypto/${encodeURIComponent(c.id)}" class="cx-sig-a">
      ${cxIcon(c, 22)}<span class="cx-sig-n"><b>${cxEsc(c.name)}</b> <span class="cx-sym">${cxEsc(c.sym)}</span></span>
      ${cxMoodChip(c.mood, c.mood_b, true)}<span class="cx-num">${cxPct(c.chg_7d, 1)}</span></a></li>`).join("")}</ul>`;
  return `<div class="card cx-mboard">
    <h3 class="cx-h3">Every coin’s own mood <span class="cx-asof">${coins.length} coins, each against its own year</span></h3>
    <p class="cx-mb-mid">The middle coin reads ${cxMoodChip(mid, null)}. Tap a band for its coins.</p>
    <div class="cx-mb-bar" role="group" aria-label="The coins by their own Fear and Greed band">${seg}</div>
    <div class="cx-mb-legend">${legend}</div>
    <div class="cx-mb-cols"><div><h4 class="cx-h4">Most fearful</h4>${list(sorted.slice(0, ends))}</div>
      <div><h4 class="cx-h4">Greediest</h4>${list(sorted.slice(-ends).reverse())}</div></div>
    ${cxMoodRecordHTML(d.mood_record)}
    <p class="cx-note">The market’s index above is one number for all of crypto; these are each coin’s own, from its own
    candles, so a calm coin’s jump and a wild coin’s fall read alike. The days in the table overlap and cluster — a
    market-wide fright lands on many coins at once — so read the gaps between the bands, not the decimals.</p></div>`;
}

function cxSignalListsHTML(d) {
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
  const week = (r) => (r.o ? r.o["7"] : null);
  const groups = [
    ["Likelier higher this week", "the daily report leans higher a week out — only where the outlook’s record earned a lean",
      pick((r) => r.o7 === "up", ([, a], [, b]) => week(b) - week(a)), (r) => `${Math.round(week(r) * 100)}% higher`],
    ["Likelier lower this week", "the daily report leans lower a week out",
      pick((r) => r.o7 === "down", ([, a], [, b]) => week(a) - week(b)), (r) => `${Math.round((1 - week(r)) * 100)}% lower`],
    ["Indicator board: strongly bullish", "TradingView’s method: most moving averages and oscillators agree up",
      pick((r, c) => c.tech === "Strongly bullish", ([ca], [cb]) => (cb.tech_r || 0) - (ca.tech_r || 0)), (r) => "Strongly bullish"],
    ["Indicator board: strongly bearish", "most moving averages and oscillators agree down",
      pick((r, c) => c.tech === "Strongly bearish", ([ca], [cb]) => (ca.tech_r || 0) - (cb.tech_r || 0)), (r) => "Strongly bearish"],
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
    if (CX.tab === "compare") cxDrawCompare(table, CX.board);
    if (CX.tab === "watch") cxWalletsLoad(table);
  };
  if (CX.tab === "heatmap") cxDrawHeatmap(table && table.querySelector("[data-cx-heat]"), CX.board);
  if (CX.tab === "compare" && table) cxDrawCompare(table, CX.board);
  if (CX.tab === "watch" && table) cxWalletsLoad(table);
  // The top of the tab, the reader's own coins: a member's saved wallets are read here too, whatever tab is open,
  // since the balance counts them.
  const home = host.querySelector("[data-cx-home]");
  if (home) { cxWireHome(home); cxDrawHome(home); }
  if (table && cxWallets().length && !(CX.board && CX.board.locked && CX.board.locked.reads)) cxWalletsLoad(table, CX_WALLET_HOME_MS);
  // The wallets card's form: an address typed or pasted is added and read; the draft outlives the list's redraws.
  if (table) table.addEventListener("submit", (ev) => {
    const form = ev.target.closest("[data-cx-wal-form]");
    if (!form) return;
    ev.preventDefault();
    const input = form.querySelector('input[name="address"]');
    const why = cxAddWallet(input ? input.value : "");
    cxWalletSay(table, why);
    if (!why || (input && cxWalletWhy(input.value).secret)) {
      CX.walDraft = "";
      if (input) input.value = "";
    }
    cxWalletsPaint(table);
    cxWalletsLoad(table);
  });
  if (table) table.addEventListener("input", (ev) => {
    if (ev.target.closest("[data-cx-wal-form]")) {
      const typed = String(ev.target.value || "");
      CX.walDraft = cxWalletWhy(typed).secret ? "" : typed.slice(0, 120);
    }
  });
  // Compare's own controls live inside the panel, which is redrawn: listen on the panel's host instead.
  if (table) table.addEventListener("change", (ev) => {
    const pick = ev.target.closest("[data-cx-cmp]");
    if (!pick) return;
    CX.cmp[Number(pick.dataset.cxCmp)] = pick.value;
    redraw();
  });
  host.querySelectorAll("[data-cx-tab]").forEach((b) => b.addEventListener("click", () => {
    CX.tab = b.dataset.cxTab;
    const search = host.querySelector(".cx-search");
    if (search) search.hidden = CX_PANEL_TABS.includes(CX.tab);
    const screen = host.querySelector("[data-cx-screen]");
    if (screen) screen.hidden = !["all", "watch", "gainers", "losers"].includes(CX.tab);
    host.querySelectorAll("[data-cx-tab]").forEach((x) => {
      x.classList.toggle("on", x === b);
      x.setAttribute("aria-selected", String(x === b));
    });
    redraw();
  }));
  const q = host.querySelector("[data-cx-q]");
  if (q) q.addEventListener("input", () => { CX.q = q.value.slice(0, 40); redraw(); });
  // The screener: the column sets and the filters redraw the list in place; the controls stay put, so a reader
  // working down the filters never loses their place or their focus.
  host.querySelectorAll("[data-cx-view]").forEach((b) => b.addEventListener("click", () => {
    CX.view = b.dataset.cxView;
    host.querySelectorAll("[data-cx-view]").forEach((x) => {
      x.classList.toggle("on", x === b);
      x.setAttribute("aria-pressed", String(x === b));
    });
    redraw();
  }));
  host.querySelectorAll("[data-cx-sel]").forEach((el) => el.addEventListener("change", () => {
    CX[el.dataset.cxSel] = el.value;
    redraw();
  }));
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
    // The wallets card: remove one, read one again, or ask the reader's own browser wallet for its address.
    const walRm = ev.target.closest("[data-cx-wal-rm]");
    if (walRm) {
      cxRemoveWallet(walRm.dataset.cxWalRm);
      cxWalletsPaint(table);
      cxHomeSoon();
      return;
    }
    const walAgain = ev.target.closest("[data-cx-wal-again]");
    if (walAgain) {
      // Asked again now; a wallet with an answer keeps it while it is read.
      const addr = walAgain.dataset.cxWalAgain, st = CX.wal[addr];
      if (st && st.data) CX.wal[addr] = Object.assign({}, st, { at: 0 });
      else Reflect.deleteProperty(CX.wal, addr);
      cxWalletsLoad(table);
      return;
    }
    const walFrom = ev.target.closest("[data-cx-wal-from]");
    if (walFrom) {
      cxWalletFromBrowser(table, walFrom.dataset.cxWalFrom);
      return;
    }
    const sort = ev.target.closest("[data-cx-sort]");
    if (sort) {
      const key = sort.dataset.cxSort;
      CX.sort = { key, dir: CX.sort.key === key ? -CX.sort.dir : (key === "rank" || key === "name" ? 1 : -1) };
      redraw();
      return;
    }
    const rng = ev.target.closest("[data-cx-cmp-range]");
    if (rng) {
      CX.cmpRange = rng.dataset.cxCmpRange;
      redraw();
      return;
    }
    // The sectors card: a column re-sorts it in place (the heatmap above it is left as drawn).
    const secSort = ev.target.closest("[data-cx-sec-sort]");
    if (secSort) {
      CX.secSort = secSort.dataset.cxSecSort;
      const box = table.querySelector("[data-cx-sectors]");
      if (box) box.outerHTML = cxSectorsHTML(CX.board);
      return;
    }
    // A band of the coins' own mood opens the whole list filtered to it, on the Technicals columns (the score's).
    const moodBand = ev.target.closest("[data-cx-mood-band]");
    if (moodBand) {
      CX.moodf = moodBand.dataset.cxMoodBand;
      CX.view = "technicals";
      CX.q = "";
      const sel = host.querySelector('[data-cx-sel="moodf"]');
      if (sel) sel.value = CX.moodf;
      host.querySelectorAll("[data-cx-view]").forEach((x) => {
        x.classList.toggle("on", x.dataset.cxView === CX.view);
        x.setAttribute("aria-pressed", String(x.dataset.cxView === CX.view));
      });
      const all = host.querySelector('[data-cx-tab="all"]');
      if (all) all.click();
      return;
    }
    // A group opens the whole list filtered to it, the same as a coin page's chips (the other filter cleared).
    const cat = ev.target.closest("[data-cx-cat]");
    if (cat) {
      const net = cat.dataset.cxCatKind === "net";
      CX.net = net ? cat.dataset.cxCat : "";
      CX.sector = net ? "" : cat.dataset.cxCat;
      CX.q = "";
      for (const k of ["net", "sector"]) {
        const sel = host.querySelector(`[data-cx-sel="${k}"]`);
        if (sel) sel.value = CX[k];
      }
      const all = host.querySelector('[data-cx-tab="all"]');
      if (all) all.click();
      return;
    }
    if (ev.target.closest("a")) return;            // the link does its own work
    if (CX_PANEL_TABS.includes(CX.tab)) return;
    const row = ev.target.closest("[data-cx-go]");
    if (row) location.hash = `#crypto/${encodeURIComponent(row.dataset.cxGo)}`;
  });
}

/* ---------- one coin ---------- */
function cxCoinHTML(d, c) {
  cxFitRange(c);                                    // the span carried from the last coin, fitted to this one's chart
  const w = cxWatch();
  const stat = (k, v, tip) => `<div class="cx-kv"${tip ? ` title="${escapeAttr(tip)}"` : ""}><span>${k}</span><b>${v}</b></div>`;
  const supplyOf = (v) => (v == null ? "—" : `${cxBig(v, false)} ${cxEsc(c.sym)}`);
  const range24 = c.low_24h != null && c.high_24h != null && c.high_24h > c.low_24h
    ? `<div class="cx-range" aria-label="today’s range"><span>${cxUsd(c.low_24h)}</span><span class="cx-range-bar"><i style="left:${Math.max(0, Math.min(100, (c.price - c.low_24h) / (c.high_24h - c.low_24h) * 100)).toFixed(1)}%"></i></span><span>${cxUsd(c.high_24h)}</span></div>` : "";
  const news = (d.news || []).filter((h) => (h.coins || []).includes(c.id));
  const onchain = cxCoinOnchainHTML(d, c);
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
    ${cxJumpHTML(c, { onchain: !!onchain, news: news.length > 0 })}
    <div class="cx-report-slot" id="cx-sec-report" data-cx-report>${cxReportHTML(d, c, CX.deep && CX.deep.doc)}</div>
    <div class="card cx-chart-card" id="cx-sec-chart">
      <div class="cx-chart-bar" data-cx-chart-bar>${cxChartBarHTML(c)}</div>
      <div class="cx-readout" data-cx-readout></div>
      <div class="cx-chart" data-cx-chart tabindex="-1" role="group" aria-label="${cxEsc(c.name)} chart"><div class="cx-chart-wait">Loading the chart…</div></div>
      <div class="cx-chart-note" data-cx-chart-note></div>
    </div>
    <div class="cx-coin-grid">
      <div class="cx-tech-slot" id="cx-sec-tech" data-cx-tech>${cxTechHTML(CX.file[c.id] && CX.file[c.id].doc, c)}</div>
      <div class="cx-cmood-slot" id="cx-sec-mood" data-cx-mood>${cxCoinMoodHTML(CX.file[c.id] && CX.file[c.id].doc, c, d)}</div>
      <div class="card cx-stats-card" id="cx-sec-market">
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
        ${cxCatsHTML(d, c)}
        <div id="cx-sec-hold" data-cx-hold>${cxHoldingHTML(c)}</div>
      </div>
      <div class="cx-read-slot" id="cx-sec-read" data-cx-read>${cxReadHTML(d, c)}</div>
      <div class="cx-cycle-slot" id="cx-sec-cycle" data-cx-cycle>${cxCycleHTML(CX.file[c.id] && CX.file[c.id].doc, c)}</div>
      ${onchain ? `<div id="cx-sec-onchain">${onchain}</div>` : ""}
      <div class="cx-moves-slot" id="cx-sec-moves" data-cx-moves>${cxMovesHTML(CX.file[c.id] && CX.file[c.id].doc, c)}</div>
      <div class="cx-dca-slot" id="cx-sec-dca" data-cx-dca>${cxDcaHTML(CX.file[c.id] && CX.file[c.id].doc, c)}</div>
    </div>
    <div id="cx-sec-news">${cxNewsHTML(news, `Headlines about ${c.name}`, false, `No headline in the crypto press names ${c.name} right now.`)}</div>
    ${cxFootHTML(d, true)}`;
}

/* A COIN PAGE'S SECTIONS as a chip row that scrolls to each, the game page's way (its jumps rather than tabs, so
   nothing hides behind a tab nobody opens). The long view and the moves are a real coin's; the on-chain card and the
   headlines only when the page drew them; the holding form only for a coin with a price. */
function cxJumpHTML(c, has = {}) {
  const coin = c.kind === "coin";
  const jumps = [["cx-sec-report", "Report"], ["cx-sec-chart", "Chart"], ["cx-sec-tech", "Indicators"],
    coin && ["cx-sec-mood", "Fear &amp; Greed"], ["cx-sec-market", "Market"], c.price > 0 && ["cx-sec-hold", "Your holding"], ["cx-sec-read", "Direction read"],
    coin && ["cx-sec-cycle", "Long view"], has.onchain && ["cx-sec-onchain", "On-chain"], coin && ["cx-sec-moves", "How it moves"],
    coin && ["cx-sec-dca", "Buy over time"], has.news && ["cx-sec-news", "News"]].filter(Boolean);
  return `<nav class="std-chips cx-jump" aria-label="Sections of this coin">${jumps.map(([id, label]) =>
    `<button type="button" class="chip" data-jump="${id}">${label}</button>`).join("")}</nav>`;
}

/* The jump row against what the page holds now: a chip whose section is empty (a coin that carries no long view) is
   hidden. While the coin's own file is on its way (`coming`) every chip stands: hidden for that second, their coming
   back wrapped the row on to a second line and moved the page under it (36 px on an iPad). */
function cxSyncJump(host, coming) {
  host.querySelectorAll(".cx-jump [data-jump]").forEach((b) => {
    const el = document.getElementById(b.dataset.jump);
    b.hidden = !coming && (!el || !el.innerHTML.trim());
  });
}

/* A coin's networks and sectors as buttons that open the list filtered to them, and the sector's five largest other
   coins by name: one tap from a coin to its neighbours. */
function cxCatsHTML(d, c) {
  const cats = c.cats || [];
  if (!cats.length) return "";
  const kinds = new Map((d.categories || []).map(([label, kind]) => [label, kind]));
  const chips = cats.map((l) => `<button type="button" class="cx-chip cx-chip-flat cx-chip-go" data-cx-cat="${escapeAttr(l)}"
    data-cx-cat-kind="${kinds.get(l) === "network" ? "net" : "sector"}" title="Every coin in ${escapeAttr(l)}">${cxEsc(l)}</button>`).join("");
  const sector = cats.find((l) => kinds.get(l) === "sector") || cats[0];
  const peers = (d.coins || []).filter((x) => x.id !== c.id && (x.cats || []).includes(sector))
    .sort((a, b) => (a.rank || 1e9) - (b.rank || 1e9)).slice(0, 5);
  return `<div class="cx-cats">${chips}</div>${peers.length ? `<p class="cx-peers">Also in ${cxEsc(sector)}:
    ${peers.map((x) => `<a href="#crypto/${encodeURIComponent(x.id)}">${cxEsc(x.name)}</a>`).join(" · ")}</p>` : ""}`;
}

/* The read's past weekly calls on this coin, when the members' file carries them: [day, lean, move %, right]. */
function cxCalls(d, c) {
  const r = cxDeepRead(c);
  return r && r.history && (r.history.calls || []).length ? r.history : null;
}

/* A coin's whole read (reasons, levels, the week's range, its calls), its outlook and its report: the members' file. */
function cxDeepRead(c) {
  const doc = CX.deep && CX.deep.doc;
  return doc && doc.reads ? doc.reads[c.id] || null : null;
}

/* The members' file came back sealed: a free reader, or a lapsed one. */
function cxDeepLocked() {
  const doc = CX.deep && CX.deep.doc;
  return !!(doc && !doc.reads && doc.locked);
}

/* The direction read: members'. Free readers get what it is and its record — never the read itself. */
function cxReadHTML(d, c) {
  if (c.offList) return c.networks || c.desc || c.links ? cxAboutHTML(c) : "";
  if (c.kind === "stable") return `<div class="card cx-read cx-read-none"><h3 class="cx-h3">Direction read</h3>
    <p>${cxEsc(c.name)} is built to hold a dollar, so there is no direction to read. Its chart is how well it held.</p></div>`;
  if (c.kind === "wrapped") {
    const base = c.wraps && (d.coins || []).find((x) => x.sym === c.wraps && x.kind === "coin");
    return `<div class="card cx-read cx-read-none"><h3 class="cx-h3">Direction read</h3>
      <p>${cxEsc(c.name)} follows ${base ? `<a href="#crypto/${encodeURIComponent(base.id)}">${cxEsc(base.name)}</a>` : "the coin it wraps"}
      — its direction is that coin’s, and so is its read.</p></div>`;
  }
  const r = cxDeepRead(c);
  const recLine = cxRecordLine(d.read_record);
  if (!r) {
    const held = (d.locked && d.locked.reads) || cxDeepLocked();
    if (!held && !CX.deep && (d.reads || {})[c.id]) {
      return `<div class="card cx-read"><h3 class="cx-h3">Direction read</h3><p class="cx-note">Loading the read…</p></div>`;
    }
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

/* THE DAY'S REPORT (engine/cryptoreport.py, members'): the headline, the chance of a higher price a day, a week, a
   month and a year out with the ranges it is likely to trade in, what drives it, and what moved since yesterday —
   the owner's "game report" for every coin. Its words were chosen by its own record: a horizon leans only where
   the outlook beat the plain base rate on years it never saw. The record itself is free, under it. */
function cxReportHTML(d, c, deep) {
  if (c.kind !== "coin") return "";
  if (c.offList) {
    return `<div class="card cx-report"><h3 class="cx-h3">Today’s report</h3><p class="cx-note">The daily report
      covers the ${((d && d.coins) || []).length || 250} coins the site keeps every day’s history for. This page is
      CoinGecko’s, built when you opened it: a year of daily closes, the indicator board on closes, the long view a
      year allows, and where the coin lives.</p></div>`;
  }
  const recHTML = cxOutlookRecordHTML(d);
  if (cxDeepLocked() || (!deep && d.locked && d.locked.reads)) {
    return memberLockHTML("Today’s report",
      "Every coin, every day: the chance it is higher by tomorrow, in a week, a month and a year, the ranges it is "
      + "likely to trade in, what the charts, the indicator board and the cycles say, the levels to watch and what "
      + "changed since yesterday — every number measured on the coins’ own history and tested on years it never "
      + "saw. Members only.") + (recHTML ? `<div class="card cx-report cx-report-rec">${recHTML}</div>` : "");
  }
  if (!deep) {
    /* THE REPORT'S ROOM, KEPT WHILE IT IS ON ITS WAY (29 December 2026): it is the first card and the longest, and it
       landed half a second after the chart, over it: a member reading the chart had it taken away (a layout shift of
       0.65 on an iPad, 0.42 on a phone). Its shape stands there now, as tall as the report is (css .cx-report-wait).
       A coin with no daily candles has no report coming, and keeps the short card. */
    if (!CX.deepFailed && c.chart) {
      return `<div class="card cx-report cx-report-wait"><h3 class="cx-h3">Today’s report</h3>
        <p class="cx-note" role="status">Loading today’s report…</p>
        <div class="cx-hz" aria-hidden="true"><i></i><i></i><i></i><i></i></div><i class="cx-wait-lines" aria-hidden="true"></i></div>`;
    }
    return `<div class="card cx-report"><h3 class="cx-h3">Today’s report</h3><p class="cx-note">${CX.deepFailed
      ? "Today’s report did not load: the connection or the server failed, not the report. Open the coin again in a minute to try again."
      : "Loading today’s report…"}</p></div>`;
  }
  const r = cxDeepRead(c);
  const rep = r && r.report;
  if (!rep) {
    return `<div class="card cx-report"><h3 class="cx-h3">Today’s report</h3>
      <p class="cx-note">No report for ${cxEsc(c.name)} yet: the report waits for 201 days of its daily candles and the
      market’s own trend, and is written once a day after the daily close.</p>${recHTML}</div>`;
  }
  const week = (rep.horizons || []).find((t) => t.h === "7");
  const tone = week && week.lean === "up" ? "up" : week && week.lean === "down" ? "down" : "flat";
  const day = rep.date ? cxDay(Date.parse(rep.date + "T12:00:00Z") / 1000) : "";
  return `<div class="card cx-report cx-report-${tone}">
    <h3 class="cx-h3">Today’s report <span class="cx-asof">${cxEsc(day)} · from the ${cxDay(rep.as_of)} close</span></h3>
    <p class="cx-report-head">${cxEsc(rep.headline)}</p>
    <div class="cx-hz">${(rep.horizons || []).map(cxHorizonHTML).join("")}</div>
    <ul class="cx-report-lines">${(rep.lines || []).map((l) => `<li>${cxEsc(l)}</li>`).join("")}</ul>
    ${rep.changed ? `<p class="cx-report-changed">${cxEsc(rep.changed)}</p>` : ""}
    ${recHTML}
    <p class="cx-note">How to read it: each chance is how often past days set up like today — the same chart signals,
    the market on the same side of its long trend — were followed by a higher price that far ahead, across every coin
    the site holds. The ranges are where all past days’ moves landed, whatever the setup, sized to this coin’s own
    recent swings: they say how far, the chances which way. A summary of history, not advice.</p>
  </div>`;
}

/* One horizon's tile: the words (a lean only where earned), a bar of the chance against the usual, the ranges. */
function cxHorizonHTML(t) {
  const tone = t.lean === "up" ? "up" : t.lean === "down" ? "down" : "flat";
  const range = t.lo50 != null ? `<div class="cx-hz-r" title="Half of all past days’ moves, sized to this coin’s swings, ended inside this range"><span>50% range</span><b>${cxUsdR(t.lo50)} – ${cxUsdR(t.hi50)}</b></div>
    <div class="cx-hz-r" title="Nine in ten ended inside this one"><span>90% range</span><b>${cxUsdR(t.lo90)} – ${cxUsdR(t.hi90)}</b></div>` : "";
  const foot = t.h === "365" ? `${t.years || 0} year${t.years === 1 ? "" : "s"} of history behind it`
    : `${(t.n || 0).toLocaleString("en-US")} past days like today`;
  const p = Math.round(t.p * 100), base = Math.round(t.base * 100);
  return `<div class="cx-hz-t cx-hz-${tone}">
    <span class="cx-hz-l">${cxEsc(t.label)}</span>
    <b class="cx-hz-w">${cxEsc(t.words)}</b>
    <div class="cx-hz-bar" role="img" aria-label="${p}% chance of a higher price; usually ${base}%"><i style="width:${p}%"></i><em style="left:${base}%"></em></div>
    ${range}<small>${foot}</small></div>`;
}

/* The outlook's own record, free: every year predicted from the years before it only (walk-forward), and the live
   record of every day's outlook since the log began, graded as each horizon passes. */
function cxOutlookRecordHTML(d) {
  const rec = ((d && d.outlook_record) || {}).by_h || {};
  const live = ((d && d.live_record) || {}).by_h || {};
  const names = { 1: "A day", 7: "A week", 30: "A month", 365: "A year" };
  const signed = (v) => (v == null ? "—" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(1)}%`);
  const rows = ["1", "7", "30", "365"].filter((h) => rec[h]).map((h) => {
    const r = rec[h], l = live[h];
    return `<tr><th scope="row">${names[h]}${r.thin ? " <small>(thin)</small>" : ""}</th>
      <td class="cx-num">${(r.days || 0).toLocaleString("en-US")}</td>
      <td class="cx-num">${r.hit_rate == null ? "—" : pct(r.hit_rate)}</td>
      <td class="cx-num">${r.fixed_rate == null ? "—" : pct(r.fixed_rate)}</td>
      <td class="cx-num ${r.skill > 0 ? "cx-up" : "cx-down"}">${signed(r.skill)}</td>
      <td class="cx-num">${r.held50 != null ? `${pct(r.held50)} · ${pct(r.held90)}` : "—"}</td>
      <td class="cx-num">${l ? `${l.n.toLocaleString("en-US")} · ${l.hit_rate == null ? "—" : pct(l.hit_rate)}` : "—"}</td></tr>`;
  }).join("");
  if (!rows) return "";
  const yrs = (rec["7"] || rec["1"] || {}).years;
  const since = (d.live_record || {}).since;
  return `<details class="cx-rec"><summary>How this outlook has done</summary>
    <div class="cx-rec-wrap"><table class="cx-rec-t">
      <thead><tr><th scope="col">Ahead</th><th scope="col">Days tested</th><th scope="col">Right</th>
        <th scope="col">Best fixed guess</th><th scope="col">Skill</th><th scope="col">Ranges held (50% · 90%)</th>
        <th scope="col">Live: days · right</th></tr></thead><tbody>${rows}</tbody></table></div>
    <p class="cx-note">${yrs ? `Every year from ${yrs[0]} to ${yrs[1]}` : "Every year"} was predicted from the years
    before it only. “Right” counts the days the chance leaned a way and the price went that way; the fixed guess is
    the one direction the earlier years favoured, every day. Skill is how much closer the chances came than the plain
    base rate’s (0 is no better). Overlapping days are not independent calls, and the year has about one independent
    look a year. Live: ${since ? `every day’s outlook since ${cxEsc(since)}` : "every day’s outlook from the first one logged"},
    graded as its horizon passes.</p></details>`;
}

/* THE INDICATOR BOARD (engine/cryptotech.py, from the coin's own file — free): TradingView's method in plain words.
   Each moving average votes by which side of it the price closed on; each oscillator only at its own extremes or
   on its own turn. The dial is the two groups' average, in TradingView's bands. */
function cxTechHTML(doc, c, failed) {
  if (c.kind !== "coin") return "";
  if (!doc) return `<div class="card cx-tech"><h3 class="cx-h3">Technicals</h3><p class="cx-note">${failed
    ? `${cxEsc(c.name)}’s indicators did not load. <button type="button" class="cx-rng" data-cx-again>Try again</button>`
    : "Loading the indicator board…"}</p></div>`;
  const t = doc.tech;
  // The board reads the days that are over as the coin's candles know them: today's candle is in the file but not in
  // its count, and nor is yesterday's until the candles were fetched after midnight (twelve hours, for a coin drawn
  // from CoinGecko). A file from before the fetch time was kept is read by the clock.
  const asOf = Math.min(Date.now() / 1000, doc.fetched || Infinity);
  const over = (doc.daily || []).filter((r) => r[0] < Math.floor(asOf / 86400) * 86400).length;
  if (!t) return `<div class="card cx-tech"><h3 class="cx-h3">Technicals</h3><p class="cx-note">${over >= 30
    ? `${cxEsc(c.name)}’s indicator board comes with the site’s next run (within the hour).`
    : `The indicator board waits for 30 days of ${cxEsc(c.name)}’s daily candles.`}</p></div>`;
  const grp = (g, name) => (g && g.label ? `<div class="cx-tech-g"><span class="cx-tech-gn">${name}</span>${cxTechChip(g.label)}
    <span class="cx-tech-n"><span class="cx-down">${g.bear} bearish</span> · ${g.neutral} neutral · <span class="cx-up">${g.bull} bullish</span></span></div>` : "");
  const table = (rows) => `<table class="cx-tech-t"><tbody>${(rows || []).map((r) => `<tr><th scope="row">${cxEsc(r.name)}</th>
    <td class="cx-num">${cxNum(r.value)}</td><td class="${r.vote > 0 ? "cx-up" : r.vote < 0 ? "cx-down" : "cx-flat"}">${r.vote > 0 ? "Bullish" : r.vote < 0 ? "Bearish" : "Neutral"}</td></tr>`).join("")}</tbody></table>`;
  return `<div class="card cx-tech"><h3 class="cx-h3">Technicals <span class="cx-asof">daily, as of the ${cxDay(t.as_of)} close</span></h3>
    <div class="cx-tech-top">${cxDial(t.rating)}<div class="cx-tech-sum"><span class="cx-tech-k">Summary</span>${cxTechChip(t.label)}</div></div>
    ${grp(t.osc, "Oscillators")}${grp(t.ma, "Moving averages")}
    <details class="cx-tech-more"><summary>Every indicator</summary><div class="cx-tech-cols">
      <div><h4 class="cx-h4">Oscillators</h4>${table(t.osc && t.osc.rows)}</div>
      <div><h4 class="cx-h4">Moving averages</h4>${table(t.ma && t.ma.rows)}</div></div></details>
    <p class="cx-note">Each moving average votes by which side of it the price closed on; each oscillator votes only at
    its own extreme or turn, so most read neutral most days.${t.ohlc ? "" : " This coin has daily closes only (no high or low), so the board is what a close alone can give."}</p>
  </div>`;
}

/* An indicator's value: a price-sized number to its price's places, a small one to four figures. */
function cxNum(v) {
  if (v == null || !isFinite(v)) return "—";
  const a = Math.abs(v);
  return a >= 1000 ? Math.round(v).toLocaleString("en-US") : a >= 1 ? v.toFixed(2) : v.toPrecision(3);
}

/* The board's dial: a half circle in TradingView's five bands (their own edges, ±0.1 and ±0.5), the needle at the
   rating. Tinted fills from the site's tokens, so it follows the light and dark themes. */
function cxDial(rating) {
  const r = Math.max(-1, Math.min(1, rating || 0));
  const ang = (v) => Math.PI * (1 - (v + 1) / 2);
  const pt = (v, rad) => [50 + rad * Math.cos(ang(v)), 52 - rad * Math.sin(ang(v))];
  const arc = (a, b, cls) => {
    const [x1, y1] = pt(a, 40), [x2, y2] = pt(b, 40);
    return `<path class="${cls}" d="M${x1.toFixed(1)} ${y1.toFixed(1)} A40 40 0 0 1 ${x2.toFixed(1)} ${y2.toFixed(1)}" fill="none" stroke-width="9"/>`;
  };
  const [nx, ny] = pt(r, 33);
  return `<svg class="cx-dial" viewBox="0 0 100 58" aria-hidden="true">
    ${arc(-1, -0.5, "cx-dial-sb")}${arc(-0.5, -0.1, "cx-dial-b")}${arc(-0.1, 0.1, "cx-dial-n")}${arc(0.1, 0.5, "cx-dial-u")}${arc(0.5, 1, "cx-dial-su")}
    <line x1="50" y1="52" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" class="cx-dial-needle" stroke-width="3" stroke-linecap="round"/>
    <circle cx="50" cy="52" r="4" class="cx-dial-hub"/></svg>`;
}

/* THE LONG VIEW (engine/cryptocycle.py, from the coin's own file — free): the measures the cycle-chart sites made
   famous that need nothing but prices. Bitcoin's own history (its halvings, its power law) is said of Bitcoin only. */
function cxCycleHTML(doc, c) {
  const y = doc && doc.cycle;
  if (c.kind !== "coin" || !y || y.mayer == null) return "";
  const btc = c.id === "bitcoin";
  const kv = (k, v, tip) => `<div class="cx-kv"${tip ? ` title="${escapeAttr(tip)}"` : ""}><span>${k}</span><b>${v}</b></div>`;
  const x = (v) => (v == null ? "—" : `${v.toFixed(2)}×`);
  const rows = [];
  // The 200-week average needs four years of weekly closes; a younger coin (or one looked up with a year of
  // CoinGecko's closes) simply has no such row, rather than a row that says it cannot be worked out.
  if (y.wma200 != null) rows.push(kv("200-week average", `${cxUsd(y.wma200)} <small>price ${x(y.wma200_x)}</small>`,
    "The average of the last 200 weekly closes. Bitcoin’s cycle lows have sat on or near it"));
  rows.push(kv("Mayer multiple", `${y.mayer.toFixed(2)} <small>higher than on ${Math.round((y.mayer_pct || 0) * 100)}% of days held</small>`,
    "The price over its 200-day average"));
  if (y.bull_band) rows.push(kv("Bull-market support band", `${cxUsd(y.bull_band.sma20w)} – ${cxUsd(y.bull_band.ema21w)} <small>price ${cxEsc(y.bull_band.where)}</small>`,
    "The 20-week simple and 21-week exponential averages: held through bull runs, lost in bear markets"));
  if (y.ma2y) rows.push(kv("2-year average × 1 and × 5", `${cxUsd(y.ma2y.low)} – ${cxUsd(y.ma2y.high)} <small>price ${x(y.ma2y.x)} the average</small>`,
    "The band Bitcoin has spent most of its life inside"));
  if (y.pi_cycle) rows.push(kv("Pi cycle lines", `${y.pi_cycle.crossed ? "Crossed" : `${Math.abs(y.pi_cycle.gap * 100).toFixed(1)}% apart`}`,
    "The 111-day average against twice the 350-day: their crossing marked Bitcoin’s past cycle tops within days"));
  if (y.golden_ratio) rows.push(kv("Golden-ratio levels", `${cxUsd(y.golden_ratio["x1.6"])} · ${cxUsd(y.golden_ratio.x2)} · ${cxUsd(y.golden_ratio.x3)}`,
    "The 350-day average times 1.6, 2 and 3: where past rallies stalled"));
  if (btc && y.power_law) rows.push(kv("Power-law fair value", `${cxUsd(y.power_law.fair)} <small>price ${x(y.power_law.x)}; usual band ${cxUsd(y.power_law.low)} – ${cxUsd(y.power_law.high)}</small>`,
    "Log price against log days since the genesis block, fitted to the closes held"));
  if (btc && y.halving) {
    const done = (y.halving.cycles || []).filter((cy) => cy.done).map((cy) => cy.days);
    const now = (y.halving.cycles || []).find((cy) => !cy.done);
    // The days to the next halving: the chain's own count of blocks at their recent pace when the network feed has
    // it, else the long view's estimate (four years of blocks from the last halving).
    const net = CX.board && CX.board.onchain && CX.board.onchain.btc;
    const ahead = net && net.halving_eta > Date.now() / 1000 ? Math.round((net.halving_eta - Date.now() / 1000) / 86400) : y.halving.next_days;
    rows.push(kv("Halving clock", `Day ${y.halving.since_days} <small>next in about ${ahead} days${done.length ? ` · past cycles peaked on days ${done.join(" and ")}` : ""}${now ? ` · this cycle’s high so far on day ${now.days}` : ""}</small>`,
      "Days since the last halving; where the cycles held peaked"));
  }
  return `<div class="card cx-cycle"><h3 class="cx-h3">The long view <span class="cx-asof">as of the ${cxDay(y.as_of)} close</span></h3>
    ${rows.join("")}
    ${btc && y.halving ? cxHalvingChartHTML(cxHalvingPaths(doc.weekly, y.halving.cycles)) : ""}
    <p class="cx-note">Facts about the past, from the closes this site holds${btc ? " (Coinbase’s, from July 2015)" : ""}: each rests on a
    handful of cycles. The on-chain measures (realised price, MVRV) need data this site has no licence to republish,
    and are left out rather than guessed.</p></div>`;
}

/* BITCOIN'S HALVING CYCLES SIDE BY SIDE (free): each cycle's weekly closes from the week its halving fell in, as a
   multiple of that week's close, against the days since — the cycle-chart sites' best-known picture, from the closes
   held (Coinbase's begin in 2015, so the 2012 cycle is not among them). `cycles` is the long view's
   ({halving: epoch}); a cycle whose halving week is not held is left out rather than started late.
   [{halving, year, pts: [[days, multiple]], top, last, done}] oldest first. */
function cxHalvingPaths(weekly, cycles) {
  const hs = (cycles || []).map((cy) => cy && cy.halving).filter((h) => h > 0).sort((a, b) => a - b);
  const rows = weekly || [];
  const out = [];
  hs.forEach((h, i) => {
    const next = hs[i + 1] || Infinity;
    const start = rows.findIndex((r) => r[0] + 7 * 86400 > h);
    if (start < 0 || rows[start][0] > h || !(rows[start][4] > 0)) return;        // the halving's own week, held
    const base = rows[start][4];
    const pts = [];
    for (let k = start; k < rows.length && rows[k][0] < next; k += 1) {
      if (rows[k][4] > 0) pts.push([Math.max(0, Math.round((rows[k][0] + 6 * 86400 - h) / 86400)), rows[k][4] / base]);
    }
    if (pts.length < 2) return;
    const top = pts.reduce((a, b) => (b[1] > a[1] ? b : a));
    out.push({ halving: h, year: new Date(h * 1000).getUTCFullYear(), pts, top, last: pts[pts.length - 1], done: next !== Infinity });
  });
  return out;
}

/* The cycles drawn: lines in SVG stretched to the card (their strokes kept thin), labels in HTML so they stay
   readable on a phone; a log scale, so a doubling is the same height in every cycle. */
function cxHalvingChartHTML(paths) {
  if (!paths || paths.length < 2) return "";
  const W = 1000, H = 300, X = 1460;
  const ms = paths.flatMap((p) => p.pts.map((q) => q[1]));
  const lo = Math.log10(Math.min(...ms) * 0.85), hi = Math.log10(Math.max(...ms) * 1.15);
  const xp = (d) => Math.min(d, X) / X * 100;
  const yp = (m) => (1 - (Math.log10(m) - lo) / (hi - lo)) * 100;
  const ticks = [0.25, 0.5, 1, 2, 3, 5, 10, 20, 30, 50, 100].filter((m) => Math.log10(m) > lo && Math.log10(m) < hi);
  const grid = ticks.map((m) => `<line x1="0" x2="${W}" y1="${(yp(m) / 100 * H).toFixed(1)}" y2="${(yp(m) / 100 * H).toFixed(1)}" class="cx-hc-grid${m === 1 ? " cx-hc-one" : ""}"/>`).join("");
  const lines = paths.map((p, i) => `<polyline class="cx-hc-l${p.done ? i % 2 : "now"}" points="${p.pts.map(([d, m]) => `${(xp(d) / 100 * W).toFixed(1)},${(yp(m) / 100 * H).toFixed(1)}`).join(" ")}"/>`).join("");
  const yl = ticks.map((m) => `<span class="cx-hc-y" style="top:${yp(m).toFixed(2)}%">×${m}</span>`).join("");
  const xl = [1, 2, 3, 4].map((yr) => `<span class="cx-hc-x" style="left:${xp(yr * 365).toFixed(2)}%">Year ${yr}</span>`).join("");
  const now = paths.find((p) => !p.done);
  const dot = now ? `<span class="cx-hc-dot" style="left:${xp(now.last[0]).toFixed(2)}%;top:${yp(now.last[1]).toFixed(2)}%"></span>` : "";
  const xs = (m) => `×${m >= 10 ? m.toFixed(0) : m.toFixed(1)}`;
  // Said only where the closes held show it: every finished cycle's high under the one before.
  const done = paths.filter((p) => p.done);
  const shrinking = done.length >= 2 && done.every((p, i) => i === 0 || p.top[1] < done[i - 1].top[1]);
  const key = paths.map((p, i) => `<li><i class="cx-hc-k${p.done ? i % 2 : "now"}"></i>${p.year} halving: ${p.done
    ? `high ${xs(p.top[1])} on day ${p.top[0]}`
    : `<b>now ${xs(p.last[1])} on day ${p.last[0]}</b>, high so far ${xs(p.top[1])} on day ${p.top[0]}`}</li>`).join("");
  return `<div class="cx-hc"><h4 class="cx-h4">Halving cycles, side by side</h4>
    <div class="cx-hc-plot" role="img" aria-label="${escapeAttr(`Bitcoin's price as a multiple of its halving week's close, for the ${paths.map((p) => p.year).join(", ")} halvings`)}">
      <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">${grid}${lines}</svg>${yl}${xl}${dot}</div>
    <ul class="cx-hc-key">${key}</ul>
    <p class="cx-note">Each line is a cycle’s weekly closes over its halving week’s close, on a log scale.${shrinking
      ? ` Each finished cycle’s high has been lower than the one before (${done.map((p) => xs(p.top[1])).join(", then ")}).` : ""}
    A few cycles are all there is; where this one goes is not written in them.</p></div>`;
}

/* A coin past the list, found in the search index: what the index knows, and where the deeper tools stop. */
function cxLiteHTML(c) {
  const img = c.img && CX.index ? CX.index.base + c.img : null;
  return `
    <div class="cx-coin-head">
      <a class="cx-back" href="#crypto"><span aria-hidden="true">←</span> All coins</a>
      <div class="cx-coin-id">${cxIcon({ sym: c.sym, name: c.name, img }, 40)}<div><h2 class="cx-coin-name">${cxEsc(c.name)} <span class="cx-sym">${cxEsc(c.sym)}</span></h2>
        <span class="cx-rank-chip">#${c.rank || "—"}</span></div></div>
      <div class="cx-coin-price">${cxUsd(c.price)} ${cxPct(c.chg_24h)}</div>
      <div class="cx-coin-moves"><span><em>24h</em> ${cxPct(c.chg_24h, 1)}</span><span><em>7d</em> ${cxPct(c.chg_7d, 1)}</span>
        <span><em>Market cap</em> ${cxBig(c.mcap)}</span></div>
    </div>
    <div class="card cx-lite"><p>${cxEsc(c.name)} is number ${c.rank || "—"} by market cap. The charts, the indicator
      board, the long view and the daily report cover the ${(CX.board && CX.board.coins || []).length || 250} largest
      coins, where the daily candles and the history behind the outlook are held; this page shows what CoinGecko’s
      market list says about it, refreshed daily.</p>
      <p><a href="https://www.coingecko.com/en/coins/${encodeURIComponent(c.id)}" target="_blank" rel="noopener noreferrer">${cxEsc(c.name)} on CoinGecko <span aria-hidden="true">→</span></a></p></div>
    <div data-cx-lookup></div>
    ${cxFootHTML(CX.board || {})}`;
}

/* A coin known to neither the list nor the index (a CoinGecko search hit): a frame while its page is fetched. */
function cxLiteWaitHTML() {
  return `<div class="cx-coin-head"><a class="cx-back" href="#crypto"><span aria-hidden="true">←</span> All coins</a></div>
    <div data-cx-lookup><div class="card cx-lite"><p class="cx-note">Looking the coin up on CoinGecko…</p></div></div>`;
}

/* ANY COIN, ON DEMAND (members'; engine/cryptolookup behind /api/crypto/...): one call, its answer or why not. */
async function cxLookup(path) {
  try {
    const res = await boardFetch(path, { cache: "no-cache" });
    if (res.status === 401 || res.status === 402) return { locked: true };
    if (res.status === 503) return { busy: true };
    if (res.status === 404) return { missing: true };
    if (!res.ok) return { failed: true };
    return { data: await res.json() };
  } catch (e) { return { failed: true }; }
}

/* A coin past the list: a member gets its whole page, built from CoinGecko when asked (a year of closes, the
   indicator board on closes, the long view a year allows, the networks it lives on, its links); a free reader keeps
   the short page and a word on what members see. Nothing is invented when CoinGecko is busy or silent: the page
   says which. */
async function cxLoadOffList(host, id, lite, d) {
  const slot = () => host.querySelector("[data-cx-lookup]");
  const say = (html) => { const el = slot(); if (el) el.innerHTML = html; };
  if (d.locked && d.locked.reads) {
    say(memberLockHTML("Any coin, in full", "Members can open any coin CoinGecko lists: a year of its prices with "
      + "the indicators drawn on it, the indicator board, the networks it lives on with each contract address, and its "
      + "links. Members only."));
    return;
  }
  const got = await cxLookup(`/api/crypto/coin?id=${encodeURIComponent(id)}`);
  if (state.cryptoCoin !== id) return;                 // the reader moved on while it loaded
  if (got.data) {
    const doc = got.data;
    CX.file[id] = { at: Date.now(), doc: Object.assign({ source: "CoinGecko", ohlc: false }, doc) };
    const c = Object.assign({}, doc, { chart: (doc.daily || []).length > 1, offList: true });
    host.innerHTML = cxNavHTML("markets") + cxCoinHTML(d, c);
    cxWireCoin(host, d, c);
    cxLoadCoin(host, c);
    return;
  }
  say(`<div class="card cx-lite"><p class="cx-note">${got.locked ? "Looking up any coin is for members."
    : got.busy ? "CoinGecko lookups are at their limit for this minute; try again shortly."
    : got.missing ? "CoinGecko lists no coin by this name." : "CoinGecko did not answer just now; try again shortly."}</p></div>`);
}

/* A coin past the list, in full: the networks it lives on (with each contract address), its categories, its links
   and CoinGecko's own description, as plain text. */
function cxAboutHTML(c) {
  const nets = (c.networks || []).map(([net, addr]) => `<div class="cx-kv"><span>${cxEsc(net)}</span>
    <b class="cx-addr">${addr ? `<code>${cxEsc(addr)}</code>` : "its own chain"}</b></div>`).join("");
  const links = Object.entries(c.links || {}).map(([k, u]) => {
    const href = cxSafeLink(u);
    return href ? `<a href="${safeHref(href)}" target="_blank" rel="noopener noreferrer">${{ home: "Website", explorer: "Explorer", code: "Code" }[k] || "Link"} <span aria-hidden="true">→</span></a>` : "";
  }).filter(Boolean).join("");
  return `<div class="card cx-about"><h3 class="cx-h3">About ${cxEsc(c.name)} <span class="cx-asof">from CoinGecko</span></h3>
    ${c.desc ? `<p class="cx-about-d">${cxEsc(c.desc)}</p>` : ""}
    ${nets ? `<h4 class="cx-h4">Networks</h4>${nets}` : ""}
    ${(c.cats || []).length ? `<div class="cx-cats">${c.cats.map((l) => `<span class="cx-chip cx-chip-flat">${cxEsc(l)}</span>`).join("")}</div>` : ""}
    ${links ? `<div class="cx-about-links">${links}</div>` : ""}</div>`;
}

/* The price a coin's chart is drawn in: Bitcoin only where the coin can be priced in it — the switch is sticky across
   coins, and Bitcoin's own page, a dollar coin's or a wrapped coin's has no switch to undo it with. */
function cxQuoteOf(c) {
  return CX.quote === "BTC" && cxCanBtc(c) ? "BTC" : "USD";
}

/* The spans the chart offers for the candles and the price shown. */
function cxRangesFor(c) {
  return CX.interval === "W" ? ["1Y", "2Y", "4Y", "ALL"]
    : cxQuoteOf(c) === "BTC" ? ["1M", "3M", "1Y", "ALL"] : ["1D", "1W", "1M", "3M", "1Y", "2Y", "ALL"];
}

/* ALL is the whole history: on days it opens the weekly candles where they reach further back (cxIntervalFor). A
   span tapped, carried to another coin, or the price switched under it, asks again once the coin's file is in —
   unless the reader picked Days at ALL themselves. Weeks that ALL chose (not the reader) are asked again from days,
   so they go back to days where weeks reach no further or the chart is in Bitcoin: In BTC switched off and on at
   ALL, or Bitcoin's page between two coins in BTC, used to leave a coin in BTC, or a coin of a few days, on weeks. */
function cxFitAll(c) {
  if (CX.range === "ALL" && !CX.daysAtAll) {
    const from = CX.allWeeks ? "D" : CX.interval;
    const to = cxIntervalFor("ALL", from, cxQuoteOf(c), CX.file[c.id] && CX.file[c.id].doc);
    CX.allWeeks = from === "D" && to === "W";
    CX.interval = to;
  }
}

/* A span the chart does not offer now moves to the candles' usual one, so one span is always lit and the chart shows
   it: In BTC turned on at 2Y on weekly candles keeps 2Y (weeks offer it), Days after Weeks at 2Y in Bitcoin goes to
   3M, and a 1D picked on Bitcoin's own page does not carry an hourly dollar line onto the next coin's chart in BTC. */
function cxFitRange(c) {
  if (!cxRangesFor(c).includes(CX.range)) CX.range = CX.interval === "W" ? "2Y" : "3M";
}

/* The chart's controls: the candles (days or weeks), the scale, the span, and the indicators each interval offers. */
function cxChartBarHTML(c) {
  const weekly = CX.interval === "W";
  const inBtc = cxQuoteOf(c) === "BTC";
  const ranges = cxRangesFor(c);
  const inds = weekly
    ? [["ma", "MA 20·50·200 weeks"], ["hma", "Hull 9"], ["band", "Bull band"], ["bb", "Bollinger"], ["vol", "Volume"], ["rsi", "RSI"], ["macd", "MACD"]]
    : [["ma", "MA 20·50·200"], ["hma", "Hull 9"], ["w200", "200-week MA"], ["bb", "Bollinger"], ["vol", "Volume"], ["rsi", "RSI"], ["macd", "MACD"]]
      .concat(cxCalls(null, c) && !inBtc ? [["calls", "Read’s calls"]] : []);
  // Bitcoin's own: the power law fitted to its closes (the long view's fair value), drawn over every day shown.
  if (c.id === "bitcoin") inds.push(["pl", "Power law"]);
  // A member's own: the daily outlook's ranges drawn forward from the last close it read (daily candles, in dollars).
  const deep = cxDeepRead(c);
  if (!weekly && !inBtc && deep && cxAhead(deep.outlook)) inds.push(["ahead", "Range ahead"]);
  const btn = (attr, val, on, label, title = "") => `<button type="button" class="cx-rng${on ? " on" : ""}" ${attr}="${val}" aria-pressed="${on}"${title ? ` title="${escapeAttr(title)}"` : ""}>${label}</button>`;
  return `<div class="cx-ranges" role="group" aria-label="Candles and scale">
      ${btn("data-cx-interval", "D", !weekly, "Days", "A candle a day")}${btn("data-cx-interval", "W", weekly, "Weeks", "A candle a week, Monday to Sunday")}
      ${btn("data-cx-log", "1", CX.log, "Log", "Log scale: the same move in percent is the same height")}${cxCanBtc(c)
        ? btn("data-cx-quote", "BTC", inBtc, "In BTC", "Priced in Bitcoin: each close over Bitcoin’s close that day") : ""}</div>
    <div class="cx-ranges" role="group" aria-label="Chart range">${ranges.map((r) => btn("data-cx-range", r, CX.range === r, r)).join("")}</div>
    <div class="cx-inds" role="group" aria-label="Indicators">${inds.map(([k, l]) => `<button type="button" class="cx-ind${CX.ind[k] ? " on" : ""}"
      data-cx-ind="${k}" aria-pressed="${!!CX.ind[k]}">${l}</button>`).join("")}</div>`;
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
  // One listener on the chart's bar: it is redrawn when the candles switch between days and weeks (each has its own
  // spans and its own indicators), and listeners on its buttons would go with it.
  const bar = host.querySelector("[data-cx-chart-bar]");
  if (bar) bar.addEventListener("click", (ev) => {
    const b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.cxInterval) {
      CX.interval = b.dataset.cxInterval;
      cxFitRange(c);
      CX.daysAtAll = CX.interval === "D" && CX.range === "ALL";
      CX.allWeeks = false;                         // the reader's own candles, kept at ALL
      CX.win = null;
    } else if (b.dataset.cxLog) {
      CX.log = !CX.log;
    } else if (b.dataset.cxQuote) {
      CX.quote = CX.quote === "BTC" ? "USD" : "BTC";
      cxFitRange(c);
      cxFitAll(c);
      CX.win = null;
      bar.innerHTML = cxChartBarHTML(c);
      (CX.quote === "BTC" ? cxEnsureFile("bitcoin") : Promise.resolve()).then(() => cxDraw(host, c));
      return;
    } else if (b.dataset.cxRange) {
      CX.range = b.dataset.cxRange;
      CX.win = null;
      CX.daysAtAll = false;
      cxFitAll(c);
    } else if (b.dataset.cxInd) {
      CX.ind[b.dataset.cxInd] = !CX.ind[b.dataset.cxInd];
    } else {
      return;
    }
    bar.innerHTML = cxChartBarHTML(c);
    cxDraw(host, c);
  });
  const star = host.querySelector(".cx-coin-head [data-cx-star]");
  if (star) star.addEventListener("click", () => {
    const on = cxToggleWatch(c.id);
    star.classList.toggle("on", on);
    star.setAttribute("aria-pressed", String(on));
  });
  // The jump row: each chip scrolls its section to the top, under the site's bar (scroll-margin in the sheet). A
  // slot laid out as display: contents (the moves card spans the grid) has no box of its own: its card is the target.
  host.querySelectorAll(".cx-jump [data-jump]").forEach((b) => b.addEventListener("click", () => {
    const el = document.getElementById(b.dataset.jump);
    const to = el && (el.getClientRects().length ? el : el.firstElementChild);
    if (to) to.scrollIntoView({ behavior: state.quiet ? "auto" : "smooth", block: "start" });
  }));
  cxSyncJump(host, c.chart && !CX.file[c.id]);
  // The buy-over-time calculator: each input re-works the sums under the form, which keeps its focus.
  const dca = host.querySelector("[data-cx-dca]");
  if (dca) {
    const redo = (ev) => {
      const f = ev.target.closest("[data-cx-dca-form]");
      if (!f) return;
      const amt = parseFloat(f.amt.value);
      CX.dca = { amt: amt > 0 && amt < 1e9 ? amt : CX.dca.amt, every: Number(f.every.value) || 7, span: Number(f.span.value) || 365 };
      const out = dca.querySelector("[data-cx-dca-out]");
      if (out) out.innerHTML = cxDcaOutHTML(CX.file[c.id] && CX.file[c.id].doc, c);
    };
    dca.addEventListener("input", redo);
    dca.addEventListener("change", redo);
    dca.addEventListener("submit", (ev) => ev.preventDefault());
  }
  // The holding form: saved in this browser; the block redraws with what it is worth now.
  const hold = host.querySelector("[data-cx-hold]");
  if (hold) {
    hold.addEventListener("submit", (ev) => {
      ev.preventDefault();
      const f = ev.target;
      cxSetHolding(c.id, parseFloat(f.amt.value), parseFloat(f.cost.value), cxDcaFromForm(f));
      hold.innerHTML = cxHoldingHTML(c);
    });
    hold.addEventListener("click", (ev) => {
      if (!ev.target.closest("[data-cx-hold-clear]")) return;
      cxSetHolding(c.id, 0, 0);
      hold.innerHTML = cxHoldingHTML(c);
    });
  }
  // A network or sector chip opens the whole list filtered to it (the other filter cleared, so the list is its).
  host.querySelectorAll("[data-cx-cat]").forEach((b) => b.addEventListener("click", () => {
    const net = b.dataset.cxCatKind === "net";
    CX.net = net ? b.dataset.cxCat : "";
    CX.sector = net ? "" : b.dataset.cxCat;
    CX.tab = "all";
    CX.q = "";
    location.hash = "#crypto";
  }));
}

/* A coin's chart file is fetched when its page opens and kept ten minutes: the build rewrites a coin's file two or
   three times an hour where Coinbase lists it (each hourly and each daily fetch) and about once an hour for the rest,
   so asking more often only costs the reader's data. A coin with no candles yet (the build fills a few coins a run,
   stalest first) says so instead of drawing an empty frame. */
async function cxLoadCoin(host, c) {
  const d = CX.board || {};
  // The members' file first (a free reader's board already says it is sealed: no need to ask), then the coin's own.
  const deepAsk = d.locked && d.locked.reads ? null : cxLoadDeep();
  if (!c.chart) {
    const box = host.querySelector("[data-cx-chart]");
    if (box) box.innerHTML = `<div class="cx-chart-wait">No daily candles for ${cxEsc(c.name)} yet: the site asks for a few coins’ candles each run, so this fills within the hour.</div>`;
  } else {
    await cxEnsureFile(c.id);                       // a file that did not come: the chart says so below
  }
  if (deepAsk) await deepAsk;
  if (CX.quote === "BTC" && cxCanBtc(c)) await cxEnsureFile("bitcoin");
  if (state.cryptoCoin !== c.id) return;            // the reader moved on while it loaded
  const doc = CX.file[c.id] && CX.file[c.id].doc;
  const fill = (sel, html) => { const el = host.querySelector(sel); if (el) el.innerHTML = html; };
  fill("[data-cx-report]", cxReportHTML(d, c, CX.deep && CX.deep.doc));
  fill("[data-cx-read]", cxReadHTML(d, c));
  fill("[data-cx-tech]", cxTechHTML(doc || (c.chart ? null : {}), c, true));
  const again = host.querySelector("[data-cx-again]");
  if (again) again.onclick = () => { fill("[data-cx-tech]", cxTechHTML(null, c)); cxLoadCoin(host, c); };
  // The list's score drew the dial already: the file adds the parts and the 90 days without sweeping the needle twice.
  fill("[data-cx-mood]", cxCoinMoodHTML(doc || (c.chart ? null : {}), c, d, !!host.querySelector("[data-cx-mood] .cx-mg")));
  fill("[data-cx-cycle]", cxCycleHTML(doc, c));
  fill("[data-cx-moves]", cxMovesHTML(doc, c));
  fill("[data-cx-dca]", cxDcaHTML(doc, c));
  cxFitAll(c);                                      // ALL carried from another coin: this coin's candles
  fill("[data-cx-chart-bar]", cxChartBarHTML(c));
  cxSyncJump(host);
  cxDraw(host, c);
}

/* Bitcoin's power law at time t (seconds): 10 ^ (a + b · log10 days since the genesis block), k standard deviations
   of the fit's residuals above (k > 0) or below. pl is the long view's {fit: [a, b, sd], genesis}. */
function cxPowerLaw(pl, t, k) {
  const days = (t - pl.genesis) / 86400;
  if (!(days > 1)) return null;
  const [a, b, sd] = pl.fit;
  return 10 ** (a + b * Math.log10(days) + k * sd);
}

/* The series a range shows: daily candles for a month and up (indicators worked out over the whole history first,
   so a 200-day line starts where it should), the hourly seven-day line for a day or a week. */
/* A coin priced in Bitcoin: each candle's close over Bitcoin's close on the same UTC day (weekly candles: the same
   week, both keyed by their Monday), paired by the day itself, so a day either coin is missing is left out rather
   than slid against the next. A line, not candles: the two coins' highs and lows came at different moments, so
   their ratio has no true high or low. The coin's own volume is kept. */
function cxInBtc(rows, btcRows) {
  const day = (t) => Math.floor(t / 86400);
  const btc = new Map((btcRows || []).filter((r) => r[4] > 0).map((r) => [day(r[0]), r[4]]));
  const out = [];
  for (const r of rows || []) {
    const b = btc.get(day(r[0]));
    if (!(b > 0) || !(r[4] > 0)) continue;
    const v = r[4] / b;
    out.push([r[0], v, v, v, v, r[5]]);
  }
  return out;
}

/* Which coins can be priced in Bitcoin: a listed coin with candles of its own — not Bitcoin, a dollar coin or a
   wrapped coin (each is a constant against Bitcoin or against the dollar). */
function cxCanBtc(c) {
  return !!(c && c.id !== "bitcoin" && c.kind === "coin" && c.chart && !c.offList);
}

/* A coin's file with its daily and weekly closes priced in Bitcoin; no power law (Bitcoin's own). */
function cxBtcDoc(doc, btcDoc) {
  if (!doc || !btcDoc || !(btcDoc.daily || []).length) return null;
  return Object.assign({}, doc, { daily: cxInBtc(doc.daily, btcDoc.daily), weekly: cxInBtc(doc.weekly, btcDoc.weekly),
    ohlc: false, cycle: null, inBtc: true });
}

/* A coin's file, fetched once and kept ten minutes (Bitcoin's, for a chart priced in it). */
async function cxEnsureFile(id) {
  if (CX.file[id] && Date.now() - CX.file[id].at <= 600000) return CX.file[id].doc;
  try {
    const res = await boardFetch(`data/crypto/${encodeURIComponent(id)}.json`, { cache: "no-cache" });
    if (res.ok) CX.file[id] = { at: Date.now(), doc: await res.json() };
  } catch (e) { /* the chart's note says it stayed in dollars */ }
  return CX.file[id] ? CX.file[id].doc : null;
}

function cxSeries(doc, c, range) {
  // Priced in Bitcoin: the daily or weekly closes over Bitcoin's (the hourly spans have no pair: they stay in dollars).
  if (CX.quote === "BTC" && cxCanBtc(c) && range !== "1D" && range !== "1W") {
    const paired = cxBtcDoc(doc, CX.file.bitcoin && CX.file.bitcoin.doc);
    if (paired) doc = paired;
  }
  const inBtc = !!(doc && doc.inBtc);
  if (range === "1D" || range === "1W") {
    // Coinbase's hourly candles where it lists the coin (up to three weeks, shipped while they are fresh): the day is
    // the last 24, the week the last 168, and the reader can drag back through the rest.
    const hrs = inBtc ? [] : cxHourCandles(doc && doc.hourly);
    if (hrs.length >= 2) {
      const lastT = hrs[hrs.length - 1][0], span = range === "1D" ? 86400 : 7 * 86400;
      return { hourly: true, candles: true, daily: hrs, t: hrs.map((r) => r[0]), close: hrs.map((r) => r[4]),
        from: Math.max(0, hrs.findIndex((r) => r[0] > lastT - span)), ohlc: true, inBtc: false,
        at: Number(doc.hourly_at) || null };
    }
    // Elsewhere CoinGecko's line: a price an hour, with no open, high or low to draw a candle from.
    const own = !!(doc && doc.spark7 && doc.spark7.length);
    const pts = (own ? doc.spark7 : c.spark) || [];
    const end = (doc && doc.spark_end) || c.updated || Math.floor(Date.now() / 1000);
    // The coin file's line is a price an hour, back from its end (a coin listed this week has fewer than 168); the
    // board's 42 points are the week thinned out, so they spread over it.
    const step = own ? 3600 : pts.length > 1 ? (7 * 86400) / (pts.length - 1) : 3600;
    let t = pts.map((_, i) => end - (pts.length - 1 - i) * step);
    let v = pts.slice();
    if (range === "1D") {
      const from = t.findIndex((x) => x >= end - 86400);
      t = t.slice(Math.max(0, from));
      v = v.slice(Math.max(0, from));
    }
    return { hourly: true, t, close: v, inBtc };
  }
  // Weekly candles: the whole history (the 200-week line needs four years of them), spans of one to four years.
  const pl = doc && doc.cycle && doc.cycle.power_law && doc.cycle.power_law.fit ? doc.cycle.power_law : null;
  if (CX.interval === "W") {
    const weeks = (doc && doc.weekly) || [];
    const n = { "1Y": 52, "2Y": 104, "4Y": 208, ALL: weeks.length }[range] || 104;
    return { hourly: false, weekly: true, daily: weeks, t: weeks.map((r) => r[0]), close: weeks.map((r) => r[4]),
      from: Math.max(0, weeks.length - n), ohlc: !!(doc && doc.ohlc), pl, inBtc };
  }
  const daily = (doc && doc.daily) || [];
  const t = daily.map((r) => r[0]), close = daily.map((r) => r[4]);
  const n = { "1M": 30, "3M": 90, "1Y": 365, "2Y": 730, ALL: daily.length }[range] || 90;
  const deep = inBtc ? null : cxDeepRead(c);
  return { hourly: false, daily, t, close, from: Math.max(0, daily.length - n), ohlc: !!(doc && doc.ohlc),
    weeks: (doc && doc.weekly) || [], pl, inBtc, ahead: deep ? cxAhead(deep.outlook) : null };
}

/* Coinbase's hourly candles on the reader's own clock: the library draws every time as UTC, so each hour moves by the
   reader's offset at that hour, as the hourly line's do. The night the clocks go back, two hours read the same: they
   become one candle (the first's open, the second's close, the higher high, the lower low, both volumes) rather than
   one of them lost or the library refusing the repeated time. A candle missing a price is left out. */
function cxHourCandles(rows) {
  const out = [];
  for (const r of rows || []) {
    if (!Array.isArray(r) || r.length < 5 || [r[1], r[2], r[3], r[4]].some((x) => !(Number(x) > 0))) continue;
    const t = r[0] + cxClockShift(r[0]);
    const v = r[5] == null ? null : Number(r[5]);
    const last = out[out.length - 1];
    if (last && t <= last[0]) {
      if (t === last[0]) {
        last[2] = Math.max(last[2], r[2]);
        last[3] = Math.min(last[3], r[3]);
        last[4] = r[4];
        last[5] = last[5] == null && v == null ? null : (last[5] || 0) + (v || 0);
      }
      continue;
    }
    out.push([t, r[1], r[2], r[3], r[4], v]);
  }
  return out;
}

/* The chart's short panes (volume, RSI, MACD): each adds this many pixels to the chart's height, of which the pane
   takes all but the gap (the price pane keeps the gap). */
const CX_PANE_STEP = 82;
const CX_PANE_GAP = 12;

/* THE RANGE AHEAD (members): the daily outlook's ranges a day, a week and a month on — half of all past days' moves
   (every coin, any setup: engine/cryptooutlook keeps one shape, not one per setup) ended inside the inner band, nine
   in ten inside the outer, sized to the coin's own recent swings — drawn forward from the close it read. Between
   the horizons each bound runs straight in log price. [[t, lo90, lo50, mid, hi50, hi90]] a day from the close read
   (day 0, every bound at that close) to the furthest horizon with a range; null without two horizons to draw. */
function cxAhead(o) {
  if (!o || !o.h || !(o.price > 0) || o.as_of == null) return null;
  const pts = [[0, o.price, o.price, o.price, o.price, o.price]];
  for (const h of ["1", "7", "30"]) {
    const r = o.h[h];
    if (r && [r.lo90, r.lo50, r.hi50, r.hi90].every((v) => v > 0)) pts.push([Number(h), r.lo90, r.lo50, r.mid > 0 ? r.mid : null, r.hi50, r.hi90]);
  }
  if (pts.length < 2) return null;
  const out = [];
  for (let d = 0, k = 1; d <= pts[pts.length - 1][0]; d += 1) {
    while (pts[k][0] < d) k += 1;
    const a = pts[k - 1], b = pts[k];
    const f = (d - a[0]) / (b[0] - a[0]);
    out.push([o.as_of + d * 86400].concat([1, 2, 3, 4, 5].map((i) => (a[i] > 0 && b[i] > 0
      ? Math.exp(Math.log(a[i]) + f * (Math.log(b[i]) - Math.log(a[i]))) : null))));
  }
  return out;
}

/* Whether the weekly candles start well before the daily ones (the daily file carries two years): then the whole
   history is the weekly one. */
function cxWeeksReachFurther(doc) {
  const d = (doc && doc.daily) || [], w = (doc && doc.weekly) || [];
  return d.length > 0 && w.length > 0 && w[0][0] < d[0][0] - 8 * 86400;
}

/* The candles a span opens. ALL is the whole history: the daily candles here go back two years, so where the
   weekly ones reach further back, ALL on days opens those (as the charting sites do when zoomed all the way out). */
function cxIntervalFor(range, interval, quote, doc) {
  return range === "ALL" && interval === "D" && quote !== "BTC" && cxWeeksReachFurther(doc) ? "W" : interval;
}

/* A weekly line drawn on daily candles: each day takes its own week's value (weeks start on Monday, UTC), so the
   200-week average on a daily chart is the real 200-week average, not 1,400 days of one. */
function cxWeeklyOnDays(days, weeks, values) {
  const byWeek = new Map(weeks.map((w, i) => [w[0], values[i]]));
  return days.map((t) => {
    const monday = t - (((Math.floor(t / 86400) + 3) % 7) * 86400);
    const v = byWeek.get(monday);
    return v == null ? null : v;
  });
}

/* THE COIN'S CHART, on TradingView Lightweight Charts (the owner, 16 December 2026: "all the charts should look like
   trading views charts … go back into the history of the coin … the dates and shit at the bottom to where you can
   scroll through the chart"). Every candle held is on the time axis and the span picked only opens the window on its
   stretch: drag the chart to go back through all of it; drag the dates, pinch or scroll to zoom. What is drawn is
   worked out by cxChartModel as plain data (the tests read it without a browser) and drawn by cxDrawLwc. With no chart
   library (a blocked script, an old phone) the closes are a plain line, so the page still says where the price went. */
async function cxDraw(host, c) {
  const box = host.querySelector("[data-cx-chart]");
  const note = host.querySelector("[data-cx-chart-note]");
  if (!box) return;
  const doc = CX.file[c.id] && CX.file[c.id].doc;
  // A window the reader dragged to belongs to its coin: another coin opens on its own span.
  if (CX.winCoin !== c.id) { CX.win = null; CX.winCoin = c.id; }
  const s = cxSeries(doc, c, CX.range);
  const hist = cxCalls(CX.board, c);
  s.calls = hist && !s.inBtc ? hist.calls : null;
  const me = (CX.chartDraw = (CX.chartDraw || 0) + 1);
  const drop = () => { if (CX.chart) { try { CX.chart.remove(); } catch (e) { /* gone with its box */ } CX.chart = null; } };
  if ((s.close || []).length < 2) {
    drop();
    if (s.hourly || !c.chart) {
      box.innerHTML = `<div class="cx-chart-wait">No price line for this range yet.</div>`;
      return;
    }
    box.innerHTML = `<div class="cx-chart-wait">The chart did not load — it is tried again when the page next opens.</div>`;
    return;
  }
  const src = doc && doc.source ? `Candles: ${cxEsc(doc.source)}${doc.ohlc ? "" : " daily closes (no open, high or low, so a line)"}` : "";
  const unit = s.weekly ? "weeks" : "days";
  const one = s.weekly ? "week" : "day";
  const quote = s.inBtc
    ? `Priced in Bitcoin: each ${one}’s close over Bitcoin’s close that ${one}, ${s.close.length.toLocaleString("en-US")} ${unit} paired, drawn as a line (the two coins’ highs and lows came at different moments). A rising line is ${cxEsc(c.sym)} beating Bitcoin`
    : CX.quote === "BTC" && cxCanBtc(c) && !s.hourly ? "Bitcoin’s candles did not load, so this is in dollars" : "";
  // When the candles were fetched, on the site's clock (tzTime: the zone picked in Settings, else this device's).
  const asOf = s.at && typeof tzTime === "function" ? tzTime(s.at * 1000) : "";
  if (note) note.innerHTML = s.candles
    ? `Candles: ${cxEsc((doc && doc.source) || "Coinbase")}, an hour each, in your own time${asOf ? `, fetched at ${asOf}` : ""}. Drag the chart to go back up to three weeks; drag the dates under it, pinch or scroll to zoom. Moving averages 20, 50 and 200, Hull 9, Bollinger 20 × 2, RSI 14 and MACD 12/26/9 are worked out over the hours here; the 200-week average, the power law, the range ahead and the read’s calls are daily, on 1M and longer.`
    : s.hourly
    ? `Hourly prices over the last ${CX.range === "1D" ? "day" : "week"} (CoinGecko), in your own time: a line, since they carry no open, high or low. The indicators read daily candles: pick 1M or longer to see them.`
    : `${quote || src}. ${s.weekly ? "Weekly candles, Monday to Sunday (UTC), over the whole history held. " : "Daily candles, two years of them. "}Drag the chart to go back in time; drag the dates under it, pinch or scroll to zoom. Indicators at their textbook settings: moving averages 20, 50 and 200 ${unit}, Hull 9, Bollinger 20 × 2, RSI 14, MACD 12/26/9${s.weekly ? "; the bull-market band is the 20-week simple and 21-week exponential averages" : "; the 200-week average from the weekly closes"}${CX.log ? ". Log scale" : ""}.`;
  if (note && !s.hourly && !s.weekly && CX.ind.ahead && s.ahead) {
    const lr = ((CX.board && CX.board.live_record) || {}).by_h || {};
    const held = ["7", "30"].map((h) => lr[h] && lr[h].held50 != null && lr[h].held90 != null
      ? `${h === "7" ? "a week" : "a month"} on, ${Math.round(lr[h].held50 * 100)}% and ${Math.round(lr[h].held90 * 100)}% over ${lr[h].n.toLocaleString("en-US")} graded`
      : "").filter(Boolean);
    note.innerHTML += ` The shaded cone is the daily outlook’s range ahead, a day, a week and a month on: half of all past
      days’ moves — every coin, any setup, sized to this coin’s recent swings — ended inside the inner band, nine in ten
      inside the outer (the dashed line is the typical move, not a lean). The live record grades it as each horizon passes${held.length ? ` — held so far: ${held.join("; ")}` : " — too few graded yet to say how it holds"}.`;
  }
  const lwc = typeof loadLightweightCharts === "function" ? await loadLightweightCharts() : null;
  if (me !== CX.chartDraw || !box.isConnected) return;       // a newer drawing, or the reader moved on
  drop();
  if (!lwc) { box.innerHTML = cxSvgChart(s); return; }
  box.innerHTML = "";
  const panes = 1 + (s.hourly && !s.candles ? 0 : (CX.ind.vol ? 1 : 0) + (CX.ind.rsi ? 1 : 0) + (CX.ind.macd ? 1 : 0));
  const H = (window.innerWidth < 640 ? 300 : 380) + (panes - 1) * CX_PANE_STEP;
  box.style.height = `${H}px`;
  const m = cxChartModel(s, H);
  // The readout follows the crosshair across every pane and rests on the last candle when nothing is pointed at.
  const ro = host.querySelector("[data-cx-readout]");
  let show = null;
  if (ro) {
    // A new drawing starts the readout's height afresh; from there it only grows (cxReadoutShow).
    ro.dataset.cxTall = "0";
    ro.style.minHeight = "";
    show = (j) => cxReadoutShow(ro, cxReadoutHTML(m, s, j));
    show(null);
  }
  // The window the reader drags, pinches or zooms to: kept (by its first and last candle's dates) so switching an
  // indicator or the scale redraws the same stretch; a new span, interval or quote opens its own window.
  CX.chart = cxDrawLwc(lwc, box, m, { show, keep: (a, b, end) => { CX.win = { key: m.key, a: m.axis[a], b: m.axis[b], end: !!end }; } });
}

/* The time axis's height in pixels, which the price pane leaves for the dates under it. */
const CX_AXIS_H = 28;

/* A price on the chart's own axis, its last-price tag and the crosshair's label: whole dollars from $1,000 up (a log
   axis labels its exact bounds, 116,851.44), and under that as many decimals as the chart's smallest step has
   (cxMinMove), two at least: cents for a coin over a dollar, four figures for one under. A dollar coin's axis reads
   0.9995, 0.9996, 0.9997 (found by the review of 16 December: three figures printed every one of them, and the
   last price, as "1"); a coin at $0.0000123 reads 0.00001230. */
function cxTick(v, minMove = 0.01) {
  if (Math.abs(v) >= 1000) return Math.round(v).toLocaleString("en-US");
  const dp = Math.max(2, Math.min(12, Math.round(-Math.log10(minMove > 0 ? minMove : 0.01))));
  return v.toFixed(dp);
}

/* A big number in short form, for the MACD pane's axis. */
function cxCompact(v) {
  return Math.abs(v) >= 1e9 ? `${(v / 1e9).toFixed(1)}B` : Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(1)}M`
    : Math.abs(v) >= 1e3 ? `${(v / 1e3).toFixed(1)}K` : Math.abs(v) >= 1 ? String(Math.round(v * 100) / 100)
      : v === 0 ? "0" : v.toPrecision(2);
}

/* The smallest step a price on this chart moves by: a cent from a dollar up, four figures under one (a coin at
   $0.00001234 moves by $0.00000001), so the axis and the crosshair do not round a small coin's price to zero. */
function cxMinMove(vals) {
  let lo = Infinity;
  for (const v of vals || []) if (v > 0 && v < lo) lo = v;
  if (!isFinite(lo) || lo >= 1) return 0.01;
  return Math.pow(10, Math.floor(Math.log10(lo)) - 3);
}

/* The date under the crosshair, in full: "Jan 22, 2026"; an hour's, "Jan 22, 3:00 PM" (the hourly line's times are
   moved to the reader's own clock before they are drawn, so they are read back as UTC). */
function cxChartWhen(t, hourly) {
  return new Date(t * 1000).toLocaleString("en-US", hourly
    ? { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "UTC" }
    : { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
}

/* What the coin's chart draws, as plain data. `axis` is the time axis: every candle held, then the range ahead's days
   past the last one; every series is lined up with it (data[j] is axis[j]'s), so the crosshair's place on the axis
   reads every series at once. The window opens on the span picked (`open` to `shut`, places on the axis), or on the
   stretch the reader last dragged to on this coin, candles and quote. The panes: the price first and tallest; volume,
   RSI and MACD each a short pane under it, in that order, when switched on. Every indicator is worked out over the
   coin's WHOLE history and only then shown in the window, so the 200-day line on a three-month window is the real
   200-day line. Colours come from the site's own tokens, so the chart follows the light and dark themes. */
function cxChartModel(s, H = 420) {
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const up = tok("--good", "#2ebd85"), down = tok("--bad", "#f6465d"), mute = tok("--text-mute", "#8a8375");
  const text = tok("--text", "#e6dccb"), brand = tok("--brand", "#f2a93b");
  const cl = s.close;
  if (s.hourly && !s.candles) {
    // CoinGecko's hourly line on the reader's own clock (the library draws every time as UTC, and the readout reads
    // the hour back from the axis). The night the clocks go back, two hours read the same: the later one stands, as
    // it may be the price now (the top of the Markets tab keeps it the same way, cxHomeData).
    const axis = [], data = [];
    s.t.forEach((t, i) => {
      if (cl[i] == null) return;
      const time = t + cxClockShift(t), k = axis.length - 1;
      if (k >= 0 && time <= axis[k]) { if (time === axis[k]) data[k] = cl[i]; return; }
      axis.push(time);
      data.push(cl[i]);
    });
    const first = data[0], last = data[data.length - 1];
    return { hourly: true, fit: true, axis, open: 0, shut: axis.length - 1, key: "", log: false, up, down, mute,
      minMove: cxMinMove(data), last: null, panes: [{ id: "price", h: H - CX_AXIS_H, title: "" }],
      series: [{ name: "Price", kind: "area", main: true, pane: 0, data, color: last >= first ? up : down }] };
  }
  // The range ahead's days past the last candle join the axis, so every pane stays lined up under the cone.
  const ahead = !s.weekly && !s.hourly && CX.ind.ahead && s.ahead ? s.ahead : null;
  const lastT = s.t[s.t.length - 1];
  const future = ahead ? ahead.filter((r) => r[0] > lastT).map((r) => r[0]) : [];
  const axis = s.t.concat(future);
  // The window: the reader's own where it is this chart's (same coin, candles and quote), else the span's.
  const key = `${s.hourly ? "H" : s.weekly ? "W" : "D"}|${s.inBtc ? "BTC" : "USD"}|${s.t[0]}`;
  const kept = CX.win && CX.win.key === key ? CX.win : null;
  const near = (tt) => { const j = axis.findIndex((x) => x >= tt); return j < 0 ? axis.length - 1 : j; };
  const open = kept ? near(kept.a) : Math.max(0, Math.min(s.from, axis.length - 2));
  // A window that reached the last place reaches the last place again: a candle come in since, or the range ahead
  // switched back on, is shown, not left past the right edge (the review of 16 December; the top of the Markets tab
  // keeps its window the same way).
  const shut = kept ? (kept.end ? axis.length - 1 : Math.max(open + 1, near(kept.b))) : axis.length - 1;
  // The panes in pixels: each short pane its own, the price pane what they and the dates leave.
  const ids = ["price"].concat(CX.ind.vol ? ["vol"] : [], CX.ind.rsi ? ["rsi"] : [], CX.ind.macd ? ["macd"] : []);
  const LOW = CX_PANE_STEP - CX_PANE_GAP;
  const titles = { price: "", vol: "Volume", rsi: "RSI 14", macd: "MACD 12 · 26 · 9" };
  const panes = ids.map((id) => ({ id, title: titles[id],
    h: id === "price" ? Math.max(120, H - CX_AXIS_H - (ids.length - 1) * LOW) : LOW }));
  const series = [];
  const pi = 0;
  if (s.ohlc) {
    series.push({ name: "Price", kind: "candle", main: true, pane: pi, data: s.daily.map((r) => [r[1], r[2], r[3], r[4]]) });
  } else {
    series.push({ name: s.inBtc ? "Price in BTC" : "Price", kind: "line", main: true, pane: pi, data: cl.slice(), color: text, width: 2 });
  }
  // The last price on its axis, in the day's colour: its close against the close before.
  const lastC = cl[cl.length - 1], before = cl[cl.length - 2];
  const last = lastC > 0 ? { value: lastC, color: before > 0 && lastC < before ? down : up } : null;
  const line = (name, data, color, pane = pi, dashed = false) => series.push({ name, kind: "line", pane, data, color, dashed, width: 1 });
  const u = s.weekly ? "W" : s.hourly ? "H" : "";
  if (CX.ind.ma) {
    line(`MA 20${u}`, cxSma(cl, 20), "#e0b14a");
    line(`MA 50${u}`, cxSma(cl, 50), "#5aa9e6");
    line(`MA 200${u}`, cxSma(cl, 200), "#c879e0");
  }
  if (CX.ind.hma) line(`Hull 9${u}`, cxHma(cl, 9), "#4fc1b0");
  if (s.weekly && CX.ind.band) {
    line("Bull band 20W SMA", cxSma(cl, 20), "#e58b5a");
    line("Bull band 21W EMA", cxEma(cl, 21), "#e58b5a", pi, true);
  }
  if (!s.weekly && !s.hourly && CX.ind.w200 && (s.weeks || []).length >= 200) {
    const wk = s.weeks.map((r) => r[4]);
    line("200-week MA", cxWeeklyOnDays(s.t, s.weeks, cxSma(wk, 200)), "#ef6f9a");
  }
  if (CX.ind.pl && s.pl && !s.hourly) {
    line("Power law", s.t.map((tt) => cxPowerLaw(s.pl, tt, 0)), "#f2c14e");
    line("Power law +1 sd", s.t.map((tt) => cxPowerLaw(s.pl, tt, 1)), "#f2c14e", pi, true);
    line("Power law −1 sd", s.t.map((tt) => cxPowerLaw(s.pl, tt, -1)), "#f2c14e", pi, true);
  }
  if (CX.ind.bb) {
    const b = cxBollinger(cl);
    line("Bollinger upper", b.up, mute, pi, true);
    line("Bollinger mid", b.mid, mute, pi, true);
    line("Bollinger lower", b.lo, mute, pi, true);
  }
  if (ahead) {
    const at = new Map(axis.map((tt, j) => [tt, j]));
    const col = (k) => {
      const a = new Array(axis.length).fill(null);
      for (const r of ahead) {
        const j = at.get(r[0]);
        if (j != null && r[k] != null) a[j] = r[k];
      }
      return a;
    };
    const lo90 = col(1), lo50 = col(2), mid = col(3), hi50 = col(4), hi90 = col(5);
    // The bands fill between their bounds; they say nothing in the readout (the middle line says their ranges).
    const band = (name, lo, hi, alpha) => series.push({ name, kind: "band", pane: pi, quiet: true, color: brand, alpha,
      data: lo.map((v, j) => (v == null || hi[j] == null ? null : [v, hi[j]])) });
    band("Range ahead 90%", lo90, hi90, 0.13);
    band("Range ahead 50%", lo50, hi50, 0.27);
    series.push({ name: "Range ahead", kind: "line", pane: pi, color: brand, dashed: true, width: 1,
      data: mid.map((v, j) => (v == null ? null : { value: v,
        cxTip: `middle ${cxUsd(v)} · half the time ${cxUsd(lo50[j])}–${cxUsd(hi50[j])} · nine in ten ${cxUsd(lo90[j])}–${cxUsd(hi90[j])}` })) });
  }
  if (CX.ind.calls && s.calls && !s.weekly && !s.hourly) {
    const at = new Map(s.t.map((tt, j) => [tt, j]));
    const marks = [];
    for (const [tt, lean, move, right] of s.calls) {
      const j = at.get(tt);
      if (j == null) continue;
      marks.push({ at: j, lean, right, color: right ? up : down,
        cxTip: `Read: ${lean} · the next week ${move > 0 ? "+" : ""}${move.toFixed(1)}% · ${right ? "went its way" : "went the other way"}` });
    }
    if (marks.length) series.push({ name: "Read’s calls", kind: "marks", pane: pi, data: marks });
  }
  panes.forEach((p, i) => {
    if (p.id === "vol") {
      // Coloured by the day's own open and close; a close-only line — CoinGecko's closes, or a coin priced in Bitcoin,
      // whose ratio rows carry the close in every place — by its close against the day before.
      series.push({ name: "Volume", kind: "bars", pane: i, fmt: "volume",
        data: s.daily.map((r, j) => {
          const hex = (r[1] != null && !s.inBtc ? r[4] >= r[1] : j === 0 || r[4] >= s.daily[j - 1][4]) ? up : down;
          return { value: r[5], color: cxAlpha(hex, 0.6), hex };
        }) });
    } else if (p.id === "rsi") {
      series.push({ name: "RSI 14", kind: "line", pane: i, data: cxRsi(cl, 14), color: "#e0b14a", width: 1, fmt: "whole",
        fixed: [0, 100], levels: [70, 30] });
    } else if (p.id === "macd") {
      const m = cxMacd(cl);
      series.push({ name: "MACD histogram", kind: "bars", pane: i, fmt: "compact",
        data: m.hist.map((v) => (v == null ? null : { value: v, color: cxAlpha(v >= 0 ? up : down, 0.67), hex: v >= 0 ? up : down })) });
      series.push({ name: "MACD", kind: "line", pane: i, data: m.line, color: "#5aa9e6", width: 1, fmt: "compact" });
      series.push({ name: "Signal", kind: "line", pane: i, data: m.signal, color: "#e0b14a", width: 1, fmt: "compact" });
    }
  });
  // A log scale has no place for zero or less (a Bollinger band's lower line dips under zero after a run-up): those
  // points are left out of the price pane, as a log axis leaves them, instead of stretching the scale to nonsense.
  if (CX.log) {
    for (const se of series) {
      if (se.pane !== pi || (se.kind !== "line" && se.kind !== "band")) continue;
      se.data = se.data.map((v) => (v == null ? null : Array.isArray(v) ? (v[0] > 0 && v[1] > 0 ? v : null)
        : (typeof v === "object" ? v.value : v) > 0 ? v : null));
    }
  }
  // On a log scale nothing pulls the scale under a third of the lowest close held. Measured on Bitcoin's weekly
  // candles (16 December 2026): Coinbase's week of 10 April 2017 has a low of $0.06, and the Bollinger lower line
  // came within cents of zero after the 2017 run-up; either squeezed nine years of candles into the top fifth. The
  // wick is still drawn, running off the foot of the pane, as a chart scaled by hand shows it.
  let floor = null;
  if (CX.log) {
    let lo = Infinity;
    for (const v of cl) if (v > 0 && v < lo) lo = v;
    floor = isFinite(lo) ? lo / 3 : null;
  }
  return { hourly: !!s.hourly, axis, open, shut, key, log: !!CX.log, floor, up, down, mute, minMove: cxMinMove(cl), last, panes, series };
}

/* The range ahead's band as a series of TradingView's library: a fill between each day's low and high bound (the
   library draws lines, areas to the axis and candles, not a band between two lines). Its points are {time, lo, hi};
   the chart's own price scale fits them, so the cone is never cut off. */
function cxBandView(lwc) {
  let bars = [], range = null, opts = {}, spacing = 0;
  const renderer = {
    draw(target, toY) {
      if (!range || bars.length < 2) return;
      // The bars on screen are [first, last]; the library places only those (each bar's `time` is its place on the
      // time axis).
      const first = Math.max(0, range.from), last = Math.min(bars.length, range.to) - 1;
      if (last < first) return;
      // One point past each edge of the window, so the fill runs to the edge instead of stopping a day short. The
      // library leaves those two unplaced (no x, or the one from the last frame they were on screen: found by the
      // review of 16 December, a fill that folded back short of the edge after a drag), so they are placed from the
      // nearest bar on screen, a bar's width for each place along the axis.
      const xOf = (i) => (i < first ? bars[first].x - (bars[first].time - bars[i].time) * spacing
        : i > last ? bars[last].x + (bars[i].time - bars[last].time) * spacing : bars[i].x);
      target.useBitmapCoordinateSpace((sc) => {
        const hr = sc.horizontalPixelRatio, vr = sc.verticalPixelRatio, pts = [];
        for (let i = Math.max(0, first - 1); i <= Math.min(bars.length - 1, last + 1); i += 1) {
          const d = bars[i].originalData;
          const lo = toY(d.lo), hi = toY(d.hi);
          if (lo == null || hi == null) continue;
          pts.push([xOf(i) * hr, lo * vr, hi * vr]);
        }
        if (pts.length < 2) return;
        const ctx = sc.context;
        ctx.beginPath();
        pts.forEach(([x, , y], k) => (k ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
        for (let k = pts.length - 1; k >= 0; k -= 1) ctx.lineTo(pts[k][0], pts[k][1]);
        ctx.closePath();
        ctx.fillStyle = opts.fill;
        ctx.fill();
      });
    },
  };
  return {
    renderer: () => renderer,
    update: (data, o) => { bars = data.bars || []; range = data.visibleRange; spacing = data.barSpacing || 0; opts = o || {}; },
    priceValueBuilder: (row) => [row.lo, row.hi, row.hi],
    isWhitespace: (row) => row.lo == null || row.hi == null,
    defaultOptions: () => Object.assign({}, lwc.customSeriesDefaultOptions || {}, { fill: "rgba(245, 185, 59, 0.2)" }),
    destroy: () => {},
  };
}

/* A short pane's name in its top-left corner, drawn on the pane by the library itself (a pane primitive), so it moves
   and resizes with its pane and never takes the pointer. */
function cxPaneName(text, color, font) {
  const renderer = {
    draw: (target) => target.useMediaCoordinateSpace(({ context: ctx }) => {
      ctx.font = `600 10px ${font}`;
      ctx.fillStyle = color;
      ctx.textBaseline = "top";
      ctx.fillText(text, 8, 5);
    }),
  };
  const view = { zOrder: () => "top", renderer: () => renderer };
  return { paneViews: () => [view], updateAllViews: () => {} };
}

/* Draws a chart model (cxChartModel) into `box` with TradingView's library and returns the chart. hooks.show(j) hears
   the place on the axis under the crosshair (null when the pointer leaves); hooks.keep(a, b) the first and last place
   on screen whenever the window moves. The look follows TradingView's: candles in the site's up and down colours, the
   dates under the chart, each short pane named in its corner, the TradingView logo, linked, in the corner. */
function cxDrawLwc(lwc, box, m, hooks = {}) {
  const css = getComputedStyle(document.documentElement);
  const tok = (n, f) => (css.getPropertyValue(n) || "").trim() || f;
  const soft = tok("--border-soft", "#1d1b19"), brand = tok("--brand", "#f2a93b");
  const chart = lwc.createChart(box, {
    autoSize: true,
    layout: { background: { type: "solid", color: "transparent" }, textColor: m.mute, fontFamily: tok("--font-sans", "sans-serif"),
      fontSize: 11, attributionLogo: true,
      panes: { separatorColor: tok("--border", "#252321"), separatorHoverColor: cxAlpha(brand, 0.35), enableResize: true } },
    grid: { vertLines: { color: soft }, horzLines: { color: soft } },
    rightPriceScale: { borderVisible: false },
    // The whole history fits on a phone at ALL (596 weeks of Bitcoin in about 290 pixels); TradingView's least is 0.5.
    timeScale: { borderVisible: false, timeVisible: m.hourly, secondsVisible: false, fixLeftEdge: true, rightOffset: 3,
      minBarSpacing: 0.1, lockVisibleTimeRangeOnResize: true },
    crosshair: { mode: lwc.CrosshairMode.Normal },
    handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
    handleScale: { mouseWheel: true, pinch: true, axisPressedMouseMove: true, axisDoubleClickReset: true },
    kineticScroll: { touch: true, mouse: false },
    // A finger held on the chart reads it; once lifted, a swipe scrolls the page again (the library's default keeps
    // the crosshair until the next tap, and the page will not scroll over the chart until then).
    trackingMode: { exitMode: lwc.TrackingModeExitMode.OnTouchEnd },
    localization: { locale: "en-US", timeFormatter: (t) => cxChartWhen(t, m.hourly) },
  });
  const fmtOf = (se) => (se.fmt === "volume" ? { type: "volume" }
    : se.fmt === "whole" ? { type: "price", precision: 0, minMove: 1 }
      : se.fmt === "compact" ? { type: "custom", formatter: cxCompact, minMove: Math.max(1e-12, m.minMove / 100) }
        : { type: "custom", formatter: (v) => cxTick(v, m.minMove), minMove: m.minMove });
  const style = (se) => (se.dashed ? lwc.LineStyle.Dashed : lwc.LineStyle.Solid);
  // The price pane's scale on a log axis: never under the model's floor (a third of the lowest close).
  const floored = m.floor > 0 ? (base) => {
    const r = base();
    if (r && r.priceRange) r.priceRange.minValue = Math.max(r.priceRange.minValue, m.floor);
    return r;
  } : undefined;
  const points = (se, fn) => {
    const out = [];
    se.data.forEach((v, j) => { if (v != null) { const p = fn(v, j); if (p) out.push(p); } });
    return out;
  };
  let price = null;
  for (const se of m.series) {
    const pane = se.pane || 0;
    if (se.kind === "candle") {
      price = chart.addSeries(lwc.CandlestickSeries, { upColor: m.up, downColor: m.down, wickUpColor: m.up, wickDownColor: m.down,
        borderVisible: false, priceFormat: fmtOf(se), priceLineVisible: !!m.last, priceLineColor: m.last ? m.last.color : "",
        lastValueVisible: true, autoscaleInfoProvider: floored }, pane);
      // A place on the axis with no candle (the range ahead's days) is kept as an empty one, so places line up.
      price.setData(m.axis.map((t, j) => {
        const r = se.data[j];
        return r && r.every((x) => x != null) ? { time: t, open: r[0], high: r[1], low: r[2], close: r[3] } : { time: t };
      }));
    } else if (se.kind === "area") {
      price = chart.addSeries(lwc.AreaSeries, { lineColor: se.color, lineWidth: 2, topColor: cxAlpha(se.color, 0.33),
        bottomColor: cxAlpha(se.color, 0), priceFormat: fmtOf(se), priceLineVisible: false, lastValueVisible: true }, pane);
      // The hourly line's places are on the reader's clock already, each hour once (cxChartModel).
      price.setData(points(se, (v, j) => ({ time: m.axis[j], value: v })));
    } else if (se.kind === "line") {
      const ln = chart.addSeries(lwc.LineSeries, { color: se.color, lineWidth: se.width || 1, lineStyle: style(se),
        priceFormat: fmtOf(se), priceLineVisible: !!(se.main && m.last), priceLineColor: se.main && m.last ? m.last.color : "",
        lastValueVisible: !!se.main, crosshairMarkerVisible: !!se.main,
        autoscaleInfoProvider: se.fixed ? () => ({ priceRange: { minValue: se.fixed[0], maxValue: se.fixed[1] } })
          : pane === 0 ? floored : undefined }, pane);
      if (se.main) {
        price = ln;
        ln.setData(m.axis.map((t, j) => (se.data[j] != null ? { time: t, value: se.data[j] } : { time: t })));
      } else {
        // A gap stays a gap (an empty place on the axis), rather than a straight line drawn across it.
        ln.setData(m.axis.map((t, j) => {
          const v = se.data[j], value = v != null && typeof v === "object" ? v.value : v;
          return value != null && isFinite(value) ? { time: t, value } : { time: t };
        }));
      }
      for (const lv of se.levels || []) {
        ln.createPriceLine({ price: lv, color: m.mute, lineWidth: 1, lineStyle: lwc.LineStyle.Dashed, axisLabelVisible: true, title: "" });
      }
    } else if (se.kind === "band" && typeof chart.addCustomSeries === "function") {
      const b = chart.addCustomSeries(cxBandView(lwc), { fill: cxAlpha(se.color, se.alpha), priceLineVisible: false,
        lastValueVisible: false, priceFormat: fmtOf(se) }, pane);
      b.setData(points(se, (v, j) => ({ time: m.axis[j], lo: v[0], hi: v[1] })));
    } else if (se.kind === "bars") {
      const h = chart.addSeries(lwc.HistogramSeries, { priceFormat: fmtOf(se), priceLineVisible: false, lastValueVisible: false }, pane);
      h.setData(points(se, (v, j) => (v.value == null || !isFinite(v.value) ? null : { time: m.axis[j], value: v.value, color: v.color })));
    } else if (se.kind === "marks" && price && typeof lwc.createSeriesMarkers === "function") {
      lwc.createSeriesMarkers(price, se.data.map((k) => ({ time: m.axis[k.at], position: k.lean === "up" ? "belowBar" : "aboveBar",
        shape: k.lean === "up" ? "arrowUp" : "arrowDown", color: k.color, size: 1 })).sort((a, b) => a.time - b.time));
    }
  }
  if (m.log) chart.priceScale("right", 0).applyOptions({ mode: lwc.PriceScaleMode.Logarithmic });
  // Each pane's share of the height, and its name in its corner (the price pane's is the readout over the chart).
  const font = tok("--font-sans", "sans-serif");
  const ps = typeof chart.panes === "function" ? chart.panes() : [];
  m.panes.forEach((p, i) => {
    const pane = ps[i];
    if (!pane) return;
    pane.setStretchFactor(p.h);
    if (p.title && typeof pane.attachPrimitive === "function") pane.attachPrimitive(cxPaneName(p.title, m.mute, font));
  });
  // The readout hears the crosshair on every chart, the hourly line's too (found by the review of 16 December: the
  // line had no readout, and the crosshair's label is the price at the pointer's height, not the line's).
  if (hooks.show) {
    chart.subscribeCrosshairMove((p) => hooks.show(p && p.point && p.logical != null ? p.logical : null));
  }
  const ts = chart.timeScale();
  if (m.fit) {
    ts.fitContent();
    return chart;
  }
  ts.setVisibleLogicalRange({ from: m.open - 0.5, to: m.shut + 0.5 });
  const n = m.axis.length;
  // Dragged back in time, a button returns to the latest candle, as TradingView's does. It sits just left of the
  // price scale, which is as wide as its labels: 66 pixels for Bitcoin, 80 to 88 for a coin at $0.0000123, where a
  // fixed place covered the first digits of its prices (found by the review of 16 December). The scale's width is
  // read whenever the button shows and whenever the plot's width changes (a new width of the scale changes it too).
  const go = document.createElement("button");
  go.type = "button";
  go.className = "cx-latest";
  go.hidden = true;
  go.textContent = "Latest →";
  go.setAttribute("aria-label", "Back to the latest candle");
  go.addEventListener("click", () => ts.scrollToRealTime());
  box.appendChild(go);
  const place = () => {
    const w = chart.priceScale("right", 0).width();
    if (w > 0) go.style.right = `${Math.round(w) + 8}px`;
  };
  ts.subscribeSizeChange(place);
  ts.subscribeVisibleLogicalRangeChange((r) => {
    if (!r) return;
    const end = r.to >= n - 1.5;
    // Pressed from the keyboard, the button hides once the chart is back at the latest candle: the focus goes to the
    // chart it moved (its box takes focus, though not a place in the tab order), rather than falling to the page
    // (found by the review of 16 December: it fell to the page's body, and a screen reader said nothing).
    if (end && !go.hidden && document.activeElement === go) box.focus({ preventScroll: true });
    go.hidden = end;
    if (!go.hidden) place();
    const a = Math.max(0, Math.min(n - 1, Math.round(r.from + 0.5)));
    const b = Math.max(a, Math.min(n - 1, Math.round(r.to - 0.5)));
    if (hooks.keep) hooks.keep(a, b, r.to >= n - 1.5);
  });
  return chart;
}

/* The readout's height only ever grows while a chart is drawn: a readout that shrank as the pointer crossed a quieter
   day would move the chart under the pointer (measured before this: a layout shift of 0.06 on an iPad and 0.10 on a
   phone, past the line where a page counts as poor). Returns the height it now keeps. */
function cxReadoutShow(ro, html) {
  ro.innerHTML = html;
  const h = ro.offsetHeight, kept = Number(ro.dataset.cxTall || 0);
  if (h > kept) {
    ro.dataset.cxTall = String(h);
    ro.style.minHeight = `${h}px`;
    return h;
  }
  return kept;
}

/* THE READOUT (TradingView's legend): the candle under the crosshair, or the last one when nothing is pointed at — its
   date, open, high, low and close and the move from the close before — then every line drawn, with its value, in its
   own colour; a read's call on that day says what it called and how the week went; a day of the range ahead says its
   ranges. One line over the chart instead of a box over the candles it is about. `m` is the chart's model
   (cxChartModel), `j` a place on its axis. */
function cxReadoutHTML(m, s, j) {
  const axis = (m && m.axis) || [];
  if (!axis.length) return "";
  const at = Math.max(0, Math.min(axis.length - 1, j == null || !isFinite(j) ? s.t.length - 1 : Math.round(j)));
  // Whole dollars from $1,000 up (a bitcoin's cents are noise in a line this busy), cents from $1, four figures under.
  const num = (v) => (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString("en-US")
    : Math.abs(v) >= 1 ? Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 }) : Number(v).toPrecision(4));
  // A price on a chart that moves by less than a cent (a dollar coin, or a coin that has been under a dollar) reads to
  // the chart's own step, as its axis does: USD Coin at 1.00002 read "1" beside an axis of 1.0000 and 0.9999.
  const fine = m && m.minMove > 0 && m.minMove < 0.01;
  const px = (v) => (fine && Math.abs(v) < 1000 ? cxTick(v, m.minMove) : num(v));
  const big = (v) => (Math.abs(v) >= 1e9 ? `${(v / 1e9).toFixed(2)}B` : Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(2)}M`
    : Math.abs(v) >= 1e3 ? `${(v / 1e3).toFixed(1)}K` : num(v));
  // A move that rounds to nothing reads 0.00%, neither up nor down (a dollar coin's hour read "−0.00%" in red).
  const move = (now, before) => {
    if (!(now > 0) || !(before > 0)) return "";
    const pctMove = (now / before - 1) * 100, size = Math.abs(pctMove).toFixed(2);
    if (Number(size) === 0) return `<span class="cx-flat">0.00%</span>`;
    return `<span class="${pctMove >= 0 ? "cx-up" : "cx-down"}">${pctMove >= 0 ? "+" : "−"}${size}%</span>`;
  };
  const day = s.hourly ? cxChartWhen(axis[at], true)
    : new Date(axis[at] * 1000).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });
  const out = [`<span class="cx-ro-d">${s.weekly ? "Week of " : ""}${day}</span>`];
  for (const se of (m && m.series) || []) {
    if (se.quiet) continue;
    const raw = (se.data || [])[at];
    if (se.kind === "candle") {
      if (!Array.isArray(raw)) continue;
      const prev = at > 0 && Array.isArray(se.data[at - 1]) ? se.data[at - 1][3] : null;
      out.push(`<span class="cx-ro-ohlc">O <b>${px(raw[0])}</b> H <b>${px(raw[1])}</b> L <b>${px(raw[2])}</b> C <b>${px(raw[3])}</b></span>${move(raw[3], prev)}`);
    } else if (se.kind === "marks") {
      const mark = (se.data || []).find((k) => k && k.at === at);
      if (mark && mark.cxTip) out.push(`<span class="cx-ro-call">${escapeHtml(mark.cxTip)}</span>`);
    } else if (se.kind === "line" || se.kind === "bars" || se.kind === "area") {
      const v = raw != null && typeof raw === "object" ? raw.value : raw;
      if (v == null || !isFinite(v)) continue;
      const tip = raw && typeof raw === "object" && raw.cxTip;
      const col = se.color || (raw && raw.hex) || "";
      const prev = se.main && at > 0 ? se.data[at - 1] : null;
      out.push(`<span class="cx-ro-i"${/^#[0-9a-f]{6}$/i.test(col) ? ` style="--c:${col}"` : ""}>${escapeHtml(se.name)}
        <b>${escapeHtml(tip || (se.kind === "bars" ? big(v) : (se.pane || 0) === 0 ? px(v) : num(v)))}</b></span>${prev != null ? move(v, prev) : ""}`);
    }
  }
  return out.join(" ");
}

/* No chart library (a blocked script, an old phone): the closes as a plain line, so the page still says where the
   price went. */
function cxSvgChart(s) {
  const pts = (s.hourly && !s.candles ? s.close : s.close.slice(s.from)).filter((v) => v != null);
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

/* The page's foot: where every number comes from. `tv` on a page that draws a chart with TradingView's library adds
   its notice and a link to TradingView, as the library's licence asks of a page that uses it. */
function cxFootHTML(d, tv = false) {
  const a = d.attribution || {};
  const cand = (a.candles || []).join(" and ");
  return `<p class="cx-foot">Market data <a href="https://www.coingecko.com" target="_blank" rel="noopener noreferrer">provided by CoinGecko</a>${a.market && a.market !== "CoinGecko" ? ` (this copy from ${cxEsc(a.market)})` : ""}${cand ? ` · daily candles from ${cxEsc(cand)}` : ""}${a.fng ? ` · Fear &amp; Greed Index from <a href="https://alternative.me/crypto/fear-and-greed-index/" target="_blank" rel="noopener noreferrer">Alternative.me</a>` : ""}${(a.onchain || []).length ? ` · on-chain data from ${a.onchain.map((n) => n === "DefiLlama" ? `<a href="https://defillama.com" target="_blank" rel="noopener noreferrer">DefiLlama</a>` : n === "mempool.space" ? `<a href="https://mempool.space" target="_blank" rel="noopener noreferrer">mempool.space</a>`
      : n === "Hyperliquid" ? `<a href="https://hyperliquid.xyz" target="_blank" rel="noopener noreferrer">Hyperliquid</a>` : cxEsc(n)).join(" and ")}` : ""}.
    Prices refresh about every five minutes; updated ${cxAgo(d.updated)}. Nothing here is financial advice: every number describes the past.${tv
      ? ` Charts by TradingView Lightweight Charts™, Copyright © 2025 TradingView, Inc.,
    <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">tradingview.com</a>.` : ""}</p>`;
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
