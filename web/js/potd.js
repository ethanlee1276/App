/* THE PICK OF THE DAY, EVERY LEAGUE — the one pick a reader without a plan
   is given (js/potd.js, loaded the first time its page opens).

   Ethan, 2026-10-30: "make the picks of the day free. just the pick of the
   day. not the best bet or anything like that." So this page is every
   league's card side by side, read from the one small file the refresh
   cycle writes beside the day's top pick (`day_top_pick.json`, `leagues`),
   and it is where a free account's Home tab lands (app.js _switchViewNow).

   WHAT IS NOT HERE IS THE POINT. The public copy of that file carries the
   pick on a day it is a bet and nothing else from the board (engine/gate
   free_potd): never the lean a card declined, never the board's best bet on
   a day the pick sits out — a member sees that line here, a reader without
   a plan sees that one exists — and never the pick tracked live, which is
   the Live tab's and a member's. */

// The leagues in the order a reader looks for them; a league with no card
// today (out of season, not built yet) is simply absent.
const PD_ORDER = ["nfl", "cfb", "nba", "cbb", "nhl", "mlb", "wnba", "ufc"];
// Whose number the fair is, in the home card's own words.
const PD_WITNESS = { exchange: "the exchange’s price", sharp: "the sharp book’s fair",
                     market: "the market’s fair", model: "our number" };
// The page re-reads the file while it stays open, as the boards rebuild.
const PD_REFRESH_MS = 180000;
// And once a minute while a pick's game is on, for its score.
const PD_LIVE_MS = 60000;
let _pdTimer = null, _pdLast = null;      // the last copy that came: a refresh that fails leaves the day's picks where they are
let _pdBare = "";                         // the page as it was last drawn, its games' lines apart

async function renderPotdPage() {
  const host = document.getElementById("potd-body");
  if (!host) return;
  clearTimeout(_pdTimer);
  const walled = isWalled();
  const sub = document.getElementById("potd-sub");
  if (sub) sub.textContent = walled ? "— one pick a day in every league, free" : "— every league’s pick today";
  if (!host.firstElementChild) host.innerHTML = `<div class="skeleton-card" aria-hidden="true"></div>`;
  // THE GAMES' SCORES, ASKED FOR WITH THE PICKS (30 December 2026). This page loads no board and a basketball pick
  // carries no start of its own, so unless the Live tab had been opened first nothing here knew its game was on: at
  // 7:43 PM the free page still offered "Bet it" on the Hawks and Bulls, thirty-three minutes in. The page waits a second
  // for them at the most; later ones land on the next look.
  const scores = typeof fetchFastLiveAll === "function" ? fetchFastLiveAll().catch(() => {}) : null;
  const got = await fetchJSON(() => paidFetch("day_top_pick.json"), "potd");
  const top = got.data || (got.failed && _pdLast) || {};
  if (got.data) _pdLast = got.data;
  // The home card's own line reads the same file; keep it as fresh.
  if (top && typeof top === "object" && "pick" in top) _topPickCache = top;
  const rec = await loadRecordOnce().catch(() => ({})) || {};
  await Promise.race([scores, new Promise((r) => setTimeout(r, 1000))]);
  if (state.view !== "potd") return;
  if (pdDraw(host, got.failed && !_pdLast ? outageHTML("the Pick of the Day", "potd") : pdPageHTML(top, rec, walled))) {
    pdAlertWire(host);
    pdShareWire(host, top || {}, rec);
  }
  const on = host.querySelector(".potd-inplay:not(.done)");
  _pdTimer = setTimeout(() => { if (state.view === "potd") renderPotdPage(); }, got.failed ? MISS_KEEP_MS : on ? PD_LIVE_MS : PD_REFRESH_MS);
}

/* The page drawn, or, where only a score or a period moved since, those lines alone: a button never goes from under a
   thumb for a basket. True when the whole page was drawn. */
function pdDraw(host, html) {
  const line = /<p class="potd-inplay[\s\S]*?<\/p>/g, bare = html.replace(line, "");
  const drawn = host.querySelectorAll(".potd-inplay"), now = html.match(line) || [];
  if (bare !== _pdBare || drawn.length !== now.length || !host.querySelector(".pd-card")) {
    host.innerHTML = html;
    _pdBare = bare;
    return true;
  }
  drawn.forEach((el, i) => {
    const t = document.createElement("template");
    t.innerHTML = now[i];
    if (t.innerHTML !== el.outerHTML) el.replaceWith(t.content);
  });
  return false;
}

/* TELL THIS PHONE WHEN IT IS UP (2026-11-03; Ethan, on the audit's "the
   free Pick of the Day travels": "an opt-in daily alert"). One switch, off
   until it is turned on: an alert once a day when the day's pick goes up,
   naming the league and the pick's record, never the pick
   (engine/pushalerts.potd_due). It joins whatever else this phone has on
   and turning it off leaves those as they were; Alerts lists it too. */
function pdAlertOn() {
  const saved = pushSaved() || {};
  return !!(saved.endpoint && (saved.topics || []).includes("potd"));
}
function pdAlertHTML() {
  const kind = pushKind();
  if (!kind) return "";
  if (kind === "home-screen") {
    return `<p class="card pd-alert">${icon("bell", 14)}<span class="pd-alert-t"><b>Today’s pick, as an alert</b>
      <small>On iPhone, Apple sends a site’s alerts only once it is on your Home Screen: tap Share, then <b>Add to Home Screen</b>, open it from there and turn this on.</small></span></p>`;
  }
  const on = pdAlertOn();
  return `<div class="card pd-alert">${icon("bell", 14)}<span class="pd-alert-t"><b>Today’s pick, as an alert</b>
      <small class="pd-alert-note" role="status">${on ? "On for this phone — once a day, when the pick goes up."
        : "Once a day, when the pick goes up: the league and the record, never the pick on your lock screen."}</small></span>
    ${setSwitch(on, `data-pd-alert aria-label="Today’s pick, as an alert"`)}</div>`;
}
function pdAlertWire(host) {
  const el = host.querySelector("[data-pd-alert]");
  if (!el) return;
  el.addEventListener("click", async () => {
    if (el.disabled) return;
    const saved = pushSaved() || {};
    const want = !pdAlertOn();
    // This phone's kinds as they are, with this one added or taken out.
    const base = saved.endpoint ? (saved.topics || []).concat(saved.mine || []) : [];
    const topics = base.filter((t) => t !== "potd").concat(want ? ["potd"] : []);
    const say = (msg) => { const n = host.querySelector(".pd-alert-note"); if (n) n.textContent = msg; };
    el.disabled = true;
    try {
      if (!topics.length) {
        await pushOff(saved);
        try { localStorage.removeItem(PUSH_KEY); } catch (e) {}
      } else {
        pushRemember(await pushOn(topics, saved.leagues));
      }
      if (want) { track("push_on", "potd"); buzz("tap"); }
      el.setAttribute("aria-checked", want ? "true" : "false");
      say(want ? "On for this phone — once a day, when the pick goes up." : "Off. Any other alerts on this phone are as they were.");
    } catch (err) {
      say(err && err.message ? err.message : "That did not work — try again.");
    } finally {
      el.disabled = false;
    }
  });
}

// When the file was written, on the site's one clock (tzTime: the reader's
// chosen zone, as every kickoff on the site).
function pdWhen(iso) {
  const t = new Date(String(iso || ""));
  if (isNaN(t)) return "";
  return `<p class="pd-when">Updated ${escapeHtml(tzTime(t))}</p>`;
}

function pdName(s) { return (SPORT_META[s] || {}).name || LEAGUE_LABEL[s] || String(s).toUpperCase(); }

// A card names a bet, rather than the nearest thing to one (potd.has_pick).
function pdIsBet(card) {
  const pick = (card || {}).pick, call = String(((card || {}).verdict || {}).call || "bet");
  return !!(pick && typeof pick === "object" && !String(pick.below_bar || "").trim() && call === "bet");
}

// W-L, units and hit rate, or "" before anything has settled.
function pdTally(r) {
  if (!r || !r.settled) return "";
  const u = Number(r.net_units || 0);
  return `${r.wins}-${r.losses}${r.pushes ? `-${r.pushes}` : ""} · ${u >= 0 ? "+" : MINUS}${Math.abs(u).toFixed(2)}u · ${
    Math.round((r.win_rate || 0) * 100)}% hit`;
}

/* THE CARD'S OWN TEAMS (engine/potd.team_marks; Ethan, 2026-11-14, a
   screenshot of this page: "missing logos and shit"). This page loads no
   league's board, so a college pick's school had no table to be found in:
   Rice wore a "RIC" text badge and the line read "RICE vs TULN". Each card
   now carries its teams' ESPN ids, names and colours, and they win over the
   league's own table wherever both have the team. */
function pdTeamName(sport, abbr, marks) {
  const m = marks && marks[abbr];
  const said = m && (m.nick || m.short);
  return said ? String(said).replace(/[<>"'`]/g, "") : teamNameIn(sport, abbr);
}
function pdTeamMark(sport, abbr, size, marks) {
  return marks && marks[abbr] && typeof teamMark === "function"
    ? teamMark(abbr, size, marks, sport) : teamMarkIn(sport, abbr, size);
}

// The pick's face: a player's photo, a side's logo, a total's league mark.
function pdMark(pick, sport, marks) {
  const m = String(pick.market || "").toLowerCase();
  if (m === "total") return leagueMark(sport, 44);
  if (["moneyline", "spread", "team_total"].includes(m) || (!pick.player && pick.team))
    return pdTeamMark(sport, pick.team || pick.player, 44, marks);
  return playerAvatar(pick.player, pick.team, { size: 44, headshot: pick.headshot });
}

// The board's best bet's face, beside its words: his photo, the side's logo,
// or the league's mark for a total (engine/potd.BOARD_BEST_FIELDS, `marks`).
function pdBestMark(bb, sport) {
  const m = String(bb.market || "").toLowerCase();
  let mark;
  if (m === "total") mark = leagueMark(sport, 18);
  else if (["moneyline", "spread", "team_total"].includes(m) || !bb.player) {
    const abbr = bb.team || String(bb.player || "").split(/\s+/)[0];
    mark = abbr ? pdTeamMark(sport, abbr, 18, bb.marks) : "";
  } else mark = playerAvatar(bb.player, bb.team, { size: 18, headshot: bb.headshot });
  return mark ? `<span class="pd-best-mark">${mark}</span>` : "";
}

/* OUR CHANCE, DRAWN, WITH THE CHANCE THE PRICE NEEDS MARKED ON IT (29 December 2026). The card said "63% our chance ·
   this price implies 66%" in a line of small print; Most Likely, where the pick comes from, draws the same two numbers as
   a ring with a mark on it (js/app.js obRingHTML, js/likelytop.js). The same ring here, for a pick whose number is ours. */
function pdRingHTML(pick, card) {
  const p = Number(pick.model_prob), need = pick.price_implied == null ? NaN : Number(pick.price_implied);
  if (typeof obRingHTML !== "function" || (pick.source !== "likely" && (card || {}).source !== "likely")
    || pick.model_prob == null || !(p > 0 && p < 1)) return "";
  const mark = need > 0 && need < 1
    ? `<line class="pd-need" x1="41" y1="24" x2="47" y2="24" transform="rotate(${(360 * need).toFixed(1)} 24 24)"/>` : "";
  return `<span class="pd-ringcol" aria-hidden="true">${obRingHTML({ model_prob: p, tier: pick.tier }).replace("</svg>", `${mark}</svg>`)}${
    mark ? `<small>needs ${Math.round(need * 100)}%</small>` : ""}</span>`;
}

function pdBetHTML(card, sport) {
  const pick = card.pick, marks = card.marks || null;
  const pays = pick.payout_units == null ? "" : `pays ${Number(pick.payout_units).toFixed(2)}u on 1u`;
  const vs = pick.opponent ? `${pdTeamName(sport, pick.team, marks)} vs ${pdTeamName(sport, pick.opponent, marks)}` : "";
  const price = pick.odds != null ? american(pick.odds) + (pick.book ? ` at ${escapeHtml(pick.book)}` : "") : escapeHtml(pick.book || "");
  const fair = pick.fair_prob == null ? null : Math.round(pick.fair_prob * 100);
  const theirs = pick.price_implied != null ? Math.round(pick.price_implied * 100) : null;
  // Our own number never leads (the home card's rule): a model-only pick is
  // refused by the engine, and the fair shown is whoever priced it.
  // A Likely Pick of the Day leads with our chance and the board it came from (app.js potdLikelyWhy).
  const likelyWhy = typeof potdLikelyWhy === "function" ? potdLikelyWhy(pick, card) : "";
  const why = likelyWhy ? `<p class="pd-fair">${likelyWhy}</p>`
    : fair == null || pick.evidence === "model" ? ""
    : `<p class="pd-fair"><b>${fair}%</b> ${PD_WITNESS[pick.evidence] || "the market’s fair"}${
        theirs != null ? ` · this price implies ${theirs}%` : ""}</p>`;
  // A graded pick has nothing left to bet, and nor has one whose game has started (2026-12-07: the home card's
  // rule, app.js potdPhase; this page loads no board, so the fast feed and its own kickoff say so); its card still
  // shares. Where the button stood, the game's state: in progress, with the score where the feed has it, or final
  // (16 December 2026, app.js potdInPlayHTML: "It should mention that that game is ongoing").
  const started = typeof potdStarted === "function" && potdStarted(pick, card, sport);
  const inPlay = started && !card.result && typeof potdInPlayHTML === "function" ? potdInPlayHTML(pick, card, sport) : "";
  return `<div class="pd-bet"><span class="pick-id">${pdMark(pick, sport, marks)}</span>
      <span class="pd-bet-t"><b>${potdBetText(pick, sport, marks)}</b>
        <small>${[price, pays, vs].filter(Boolean).join(" · ")}</small></span>${pdRingHTML(pick, card)}</div>
    ${why}${pick.price_why && !card.result && !started ? `<p class="pd-fair">${escapeHtml(pick.price_why)}</p>` : ""}${pick.posted_note && !card.result ? `<p class="pd-fair">${escapeHtml(pick.posted_note + (started ? "" : pick.posted_now))}</p>` : ""}<div class="pd-acts">${inPlay}${
      card.result || started ? "" : betItHTML(pick, "btn primary potd-betit")}
      <button type="button" class="btn ghost pd-share" data-pd-share="${escapeAttr(sport)}">Share card</button></div>`;
}

// How it went, once graded (launch._attach_potd_results puts it on the card).
function pdResultHTML(res) {
  if (!res || !["won", "lost", "push"].includes(res.status)) return "";
  const u = Number(res.units || 0);
  const word = res.status === "won" ? "Won" : res.status === "lost" ? "Lost" : "Push";
  return `<span class="pd-res ${res.status}">${word}${res.status === "push" ? ""
    : ` ${u >= 0 ? "+" : MINUS}${Math.abs(u).toFixed(2)}u`}</span>`;
}

/* THE PICK AS A PICTURE (2026-11-03; Ethan, on the audit's "the free Pick
   of the Day travels": "a share card — pick, price, result once settled").
   The site's own pick card (app.js shareCardCanvas, the one every board's
   Share card draws): who, the bet, the price at the book, then the fair
   and the price's chance — and once it has graded, how it went, win or
   lose, in place of the record so far. The footer is the site's claim:
   journaled at this price, graded in public. */
function pdShareData(card, sport, rec) {
  const pick = (card || {}).pick || {}, marks = (card || {}).marks || null;
  const plain = (html) => { const t = document.createElement("textarea"); t.innerHTML = String(html == null ? "" : html); return t.value; };
  const m = String(pick.market || "");
  const team = pick.team || pick.player || "";
  const bet = plain(potdBetText(pick, sport, marks));
  const isTeam = ["moneyline", "spread", "team_total", "total"].includes(m) || (!pick.player && !!pick.team);
  const who = m === "total"
    ? (pick.opponent ? `${plain(pdTeamName(sport, team, marks))} vs ${plain(pdTeamName(sport, pick.opponent, marks))}` : bet)
    : isTeam ? plain(pdTeamName(sport, team, marks)) : String(pick.player || "");
  const what = m === "total" ? bet : bet.startsWith(who) ? bet.slice(who.length).trim() || bet : bet;
  const day = String(card.date || "").slice(0, 10);
  const when = /^\d{4}-\d{2}-\d{2}$/.test(day)
    ? new Date(`${day}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : "";
  const facts = [];
  const likely = pick.source === "likely" || (card || {}).source === "likely";
  if (likely && pick.model_prob != null) facts.push(["Our chance", `${Math.round(pick.model_prob * 100)}%`]);
  else if (pick.fair_prob != null && pick.evidence !== "model") facts.push(["Fair", `${Math.round(pick.fair_prob * 100)}%`]);
  // The picture says "journaled at this price": the price it was posted at, not the one it has moved to since.
  const odds = pick.posted_odds != null ? pick.posted_odds : pick.odds, book = pick.posted_odds != null ? pick.posted_book : pick.book;
  const asks = pick.posted_odds != null ? obImplied(odds) : pick.price_implied;
  if (asks != null) facts.push(["Implied", `${Math.round(asks * 100)}%`]);
  const res = card.result;
  if (res && ["won", "lost", "push"].includes(res.status)) {
    const u = Number(res.units || 0);
    facts.push(["Result", res.status === "push" ? "Push"
      : `${res.status === "won" ? "Won" : "Lost"} ${u >= 0 ? "+" : MINUS}${Math.abs(u).toFixed(2)}u`,
      res.status === "won" ? "good" : res.status === "lost" ? "bad" : ""]);
  } else {
    const r = (((rec || {}).potd_by_sport) || {})[sport];
    if (r && r.settled) facts.push(["Record", `${r.wins}–${r.losses}${r.pushes ? `–${r.pushes}` : ""}`]);
  }
  return {
    title: who || bet, sub: [pdName(sport), "Pick of the Day", when].filter(Boolean).join(" · "),
    pick: what, odds: `${oddsTxt(odds)}${book ? ` · ${book}` : ""}`,
    facts, headshot: isTeam ? "" : String(pick.headshot || ""),
    initials: isTeam ? String(team).slice(0, 3).toUpperCase() : "",
  };
}
async function pdShare(card, sport, rec, btn) {
  const d = pdShareData(card, sport, rec);
  const was = btn.textContent;
  btn.textContent = "Drawing…";
  let canvas = null;
  try { canvas = await shareCardCanvas(d); } catch (e) { canvas = null; }
  if (!canvas) {
    btn.textContent = was;
    return tfToast("That card could not be drawn.");
  }
  exportCard(canvas, `pick-of-the-day-${sport}-qellysbook.png`, () => { btn.textContent = was; });
}
function pdShareWire(host, top, rec) {
  const leagues = (top && top.leagues) || {};
  host.querySelectorAll("[data-pd-share]").forEach((b) => b.addEventListener("click", () => {
    const card = leagues[b.dataset.pdShare];
    if (card && pdIsBet(card)) pdShare(card, b.dataset.pdShare, rec, b);
  }));
}

function pdCardHTML(sport, card, ctx) {
  const { rec, locked, walled, topSport } = ctx;
  const name = pdName(sport);
  const tally = pdTally(((rec || {}).potd_by_sport || {})[sport]);
  const days = ((((rec || {}).potd_days || {}).by_sport) || {})[sport];
  const often = days && days.slates ? `a pick on ${days.picked} of the last ${plural(days.slates, "slate")}` : "";
  const bet = pdIsBet(card);
  let body;
  if (card.off_day) {
    body = `<p class="pd-why">${icon("clock", 12)} ${escapeHtml(String(card.note || "Not a pick day for this league."))}</p>`;
  } else if (bet) {
    body = potdCallStrip(card) + pdBetHTML(card, sport);
  } else {
    // NO BET, said once (the strip carries the reason), then what a member
    // has on such a day — the board's best bet — or that one exists.
    const bb = card.board_best;
    const n = Number(locked[`leagues.${sport}.board_best`] || 0);
    body = potdCallStrip(card) + (bb
      ? `<p class="pd-best">${icon("star", 13)} Best on the board${bb.tonight ? " tonight" : ""}: ${pdBestMark(bb, sport)}<b>${escapeHtml(bb.label || "")}</b> ${
          bb.odds != null ? american(bb.odds) : ""}${bb.book ? ` at ${escapeHtml(bb.book)}` : ""}</p>`
      : n && walled
        ? `<p class="pd-best pd-locked">${icon("lock", 12)} Members see the board’s best bet tonight${
            n > 1 ? ` — one of ${n} staked` : ""}.</p>` : "");
  }
  const lead = sport === topSport && bet;
  return `<article class="card pd-card${lead ? " pd-lead" : ""}${bet ? " is-bet" : ""}">
    <header class="pd-head"><span class="pd-logo">${leagueMark(sport, 22)}</span>
      <b>${escapeHtml(name)}</b>${lead ? `<span class="pd-tag">Top pick today</span>` : ""}${bet ? pdResultHTML(card.result) : ""}</header>
    ${body}
    ${tally || often ? `<p class="pd-rec">${[tally ? `${escapeHtml(name)} Picks of the Day: ${tally}` : "", often].filter(Boolean).join(" · ")}</p>` : ""}
    ${walled ? "" : `<a class="pd-door" href="#${escapeAttr(sport)}">Open the ${escapeHtml(name)} board →</a>`}
  </article>`;
}

function pdPageHTML(top, rec, walled) {
  const leagues = top.leagues && typeof top.leagues === "object" ? top.leagues : {};
  const locked = top.locked && typeof top.locked === "object" ? top.locked : {};
  const topSport = pdIsBet(top) ? String(top.sport || "") : "";
  // The day's top pick first, then the leagues' other bets in the order the
  // ranking left them, then the cards that sat out, then the days off.
  const beat = (top.runners_up || []).map((p) => p.sport);
  const rank = (s) => {
    const c = leagues[s];
    if (s === topSport) return -1;
    if (pdIsBet(c)) return beat.includes(s) ? beat.indexOf(s) : 50;
    return c && c.off_day ? 200 : 100;
  };
  const shown = Object.keys(leagues).filter((s) => leagues[s] && typeof leagues[s] === "object")
    .sort((a, b) => rank(a) - rank(b) || PD_ORDER.indexOf(a) - PD_ORDER.indexOf(b));
  const all = (rec || {}).potd, days = (rec || {}).potd_days || {};
  const head = pdTally(all);
  // WHOSE NUMBER IT IS (29 December 2026). The line said "priced against a sharp book’s fair, never our model alone" for
  // thirteen days after the pick became the likeliest row on each league's own board (engine/likelypotd, 16 December).
  const byPrice = shown.filter((s) => pdIsBet(leagues[s]) && leagues[s].source !== "likely"
    && (leagues[s].pick || {}).source !== "likely");
  const lede = `<p class="pd-lede">One bet a day per league: the pick on its board we think is likeliest to hit, at −200 to
    +120, by our own numbers. Every one of them is graded on the Record, the misses with the wins.${
    byPrice.length ? ` Today’s ${escapeHtml(byPrice.map(pdName).join(" and "))} ${byPrice.length > 1 ? "picks are" : "pick is"}
    chosen by the price instead: the one furthest off a sharp book’s.` : ""}${
    head ? ` <b>So far: ${head}</b>${all.open ? ` (${all.open} riding)` : ""}.` : ""}${
    days.slates ? ` It named a pick on ${days.picked} of the last ${plural(days.slates, "slate day")}; the rest it sat out.` : ""}</p>`;
  const ctx = { rec, locked, walled, topSport };
  const cards = shown.length
    ? `<div class="pd-grid">${shown.map((s) => pdCardHTML(s, leagues[s], ctx)).join("")}</div>`
    : `<div class="card pd-empty">${icon("clock", 14)} No league has named today’s pick yet — each board names its own as it builds,
        and its card lands here when it does.</div>`;
  const when = pdWhen(top.generated_at);
  const lock = walled ? memberLockHTML("Everything else on the boards is for members",
    "The game reports’ picks and parlays, Most Likely, the Edge picks, every prop and game line we price, the Pick of the Day tracked live with its chance to cash, and Ask Qellys open with a plan.") : "";
  return lede + pdAlertHTML() + cards + when + lock;
}
