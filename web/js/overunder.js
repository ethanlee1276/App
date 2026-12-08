/* OVER / UNDER — the one page (view "props"; js/overunder.js, loaded the first time it opens, with css/overunder.css).

   Ethan, 23 September 2026, on Rithmm: "I like how they have the over and under props shown side by side with a card
   view and a list view you can switch between." Ethan, 7 December 2026: "add a new page called the "over/under page"
   where we find picks where we think it will hit either the player lines over or under ... use all of our data to
   find those picks including the most likely picks data and sim games data and game reports data ... make sure it
   doesn't conflict other information ... we need too be selecting picks and props not just based off of the book
   line, but also on the matchup and all of that data." And on 8 December: "we already have an over/under page so we
   should be utizing that page obviously just make it better like u just did."

   So the page the sidebar always had is the one page, in three tabs:
     * OUR PICKS: the lines where our six reads agree (engine/overunder, web/data/over_under.json, written each refresh
       cycle): our number, the game's sim games at that very line, the game report's read, the matchup, the last ten
       games and the game script. A pick needs enough of them agreeing, none arguing hard the other way and our number
       not against it; never a side against one we posted anywhere else (the game reports and their parlays' legs,
       Most Likely, Edge, the matchup picks, the Long Shots), and a posted pick keeps its side until its game starts.
       Strong, then Solid, each card its reads one by one, the price shown beside our number and never counted.
     * EVERY PROP: every prop the board prices, both sides side by side as cards or a list (the 23 September page),
       the side OUR CALL takes lit in gold: the six reads' side, not merely the likelier one, with the call said under
       it (a pick, a lean short of one, a split, a listed player held) and which post held a side where one did.
     * PULLED: any pick taken down since it posted, with why.
   Members only, as every pick is: a reader without a plan is told how many there are. */

//: The file is asked for again this often while the page is up (the cycle writes it about once a minute).
const OU_POLL_MS = 90 * 1000;
const OU_TIERS = [["strong", "Strong", "Nearly every read agrees, and our number is at the Most Likely bar."],
                  ["solid", "Solid", "Most of the reads agree and none argues hard the other way."]];
const OU_STATUS = { pick: "Pick", lean: "Lean", split: "Split", held: "Held" };
let _ou = { data: null, at: 0, timer: null, seen: null, bets: [] };

const ovuPct = (x) => `${Math.round(100 * Number(x || 0))}%`;
const ovuOdds = (o) => { const n = Number(o); return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : `−${Math.abs(n)}`) : ""; };
const ovuNum = (x) => { const v = Number(x); return Number.isInteger(v) ? String(v) : v.toFixed(1); };
const ovuStarted = (c) => { const t = Date.parse((c || {}).starts_at || ""); return Number.isFinite(t) && t <= Date.now(); };
const ovuTeam = (s, a) => (typeof teamNameIn === "function" ? teamNameIn(s, a) : String(a || ""));
const ovuMarket = (c) => String(c.market_label || (typeof marketWord === "function" ? marketWord(c.market) : c.market) || "")
  .toLowerCase();

async function ovuLoad(force) {
  if (!force && _ou.data && Date.now() - _ou.at < OU_POLL_MS) return { data: _ou.data, failed: false };
  try {
    const res = await paidFetch("over_under.json");
    if (res.ok) {
      _ou.data = await res.json();
      _ou.at = Date.now();
      return { data: _ou.data, failed: false };
    }
    return { data: _ou.data, failed: res.status !== 404 };
  } catch (e) {
    return { data: _ou.data, failed: true };
  }
}

function ovuWhen(c) {
  if (typeof whenLabel === "function" && (c.date || c.kickoff)) return whenLabel(c.date || "", c.kickoff || c.starts_at || "");
  const t = Date.parse(c.starts_at || "");
  return Number.isFinite(t) && typeof tzTime === "function" ? tzTime(t) : "";
}

function ovuGameWords(sport, game) {
  const [away, home] = String(game || "").split("@");
  return away && home ? `${ovuTeam(sport, away)} at ${ovuTeam(sport, home)}` : String(game || "");
}

/* The game page's route, after its "#": written href="#…", so it can only ever open a page of ours. */
function ovuGamePath(c) {
  if (!c.away || !c.home || !c.sport) return "";
  return `game/${encodeURIComponent(c.sport)}/${encodeURIComponent(`${c.date || ""}_${c.away}@${c.home}`)}`;
}

function ovuFace(c, size) {
  if (typeof playerAvatar !== "function") return "";
  const map = typeof teamsIn === "function" ? teamsIn(c.sport) : undefined;
  return playerAvatar(c.player, c.team, { size, map, headshot: c.headshot });
}

/* Each read on its own line: the ones on the pick's side, the ones against it, and the ones that say nothing. */
function ovuReadsHTML(c) {
  const rows = (c.signals || []).map((s) => {
    const cls = s.agrees ? "agree" : s.side ? "against" : "quiet";
    const mark = s.agrees ? "✓" : s.side ? "✗" : "·";
    return `<li class="ovu-read ${cls}"><span class="ovu-mark" aria-hidden="true">${mark}</span>
      <span class="ovu-rk">${escapeHtml(s.label || "")}</span><span class="ovu-rt">${escapeHtml(s.text || "")}</span></li>`;
  }).join("");
  return rows ? `<ul class="ovu-reads" aria-label="The reads">${rows}</ul>` : "";
}

function ovuCardHTML(c) {
  const side = String(c.side || "").toLowerCase();
  const n = _ou.bets.push(c) - 1;
  const href = ovuGamePath(c);
  const when = ovuWhen(c);
  const agree = `${c.for} of ${(c.signals || []).filter((s) => s.side).length} reads on the ${side}`;
  const price = c.price_p != null ? ` · the price asks <b>${ovuPct(c.price_p)}</b>` : "";
  const past = c.priced_past ? `<span class="ovu-past">the price asks more than our number</span>` : "";
  const posted = (c.posted || []).length ? `<p class="ovu-posted">Same side as: ${escapeHtml(c.posted.join(" · "))}</p>` : "";
  const lock = c.locked ? `<p class="ovu-lock">Posted ${escapeHtml(typeof whenLabel === "function" && c.posted_at
    ? whenLabel("", c.posted_at) : "")} and kept on its side until the game starts${
    c.since ? `; since then, ${escapeHtml(c.since)}` : ""}.</p>` : "";
  return `<article class="ovu-card side-${escapeAttr(side)} tier-${escapeAttr(c.tier)}" data-ovu-id="${escapeAttr(c.id || "")}">
    <header class="ovu-head">${ovuFace(c, 44)}
      <span class="ovu-who"><button type="button" class="ovu-plr" data-player-page="${escapeAttr(slugify(c.player || ""))}"
        aria-label="${escapeAttr(`${c.player || ""}: open his page`)}"><b>${escapeHtml(c.player || "")}</b></button><span>${escapeHtml([c.team, c.position].filter(Boolean).join(" "))}${
        c.away ? ` · ${escapeHtml(ovuGameWords(c.sport, c.game))}` : ""}${when ? ` · ${escapeHtml(when)}` : ""}</span></span>
      <span class="ovu-tier tier-${escapeAttr(c.tier)}">${escapeHtml(c.tier_label || "")}</span></header>
    <div class="ovu-call"><span class="ovu-side">${side === "over" ? "Over" : "Under"}</span>
      <span class="ovu-line">${escapeHtml(ovuNum(c.line))}</span><span class="ovu-mkt">${escapeHtml(ovuMarket(c))}</span>
      <span class="ovu-price">${escapeHtml([ovuOdds(c.odds), c.book].filter(Boolean).join(" "))}</span></div>
    <p class="ovu-nums">Our number <b>${ovuPct(c.p)}</b>${price} · ${escapeHtml(agree)}${past ? ` · ${past}` : ""}</p>
    ${ovuReadsHTML(c)}${posted}${lock}
    <footer class="ovu-acts"><span class="ovu-bet" data-ovu-bet="${n}"></span>${
      href ? `<a class="btn ghost ovu-open" href="#${escapeAttr(href)}">Full game report</a>` : ""}</footer>
  </article>`;
}

function ovuPicksHTML(picks) {
  if (!picks.length) return "";
  return OU_TIERS.map(([tier, title, words]) => {
    const rows = picks.filter((c) => c.tier === tier);
    if (!rows.length) return "";
    return `<section class="ovu-tier-sec tier-${tier}"><h3 class="ovu-tier-h">${escapeHtml(title)} <span>${rows.length}</span></h3>
      <p class="ovu-tier-words">${escapeHtml(words)}</p>${rows.map(ovuCardHTML).join("")}</section>`;
  }).join("");
}

function ovuPulledHTML(pulled) {
  if (!pulled.length) return "";
  return `<p class="ovu-lead">Picks this page posted and then took down before their games, and why: a player listed on
    the injury report, or another of our posts (a game report, Most Likely, Edge) now on the other side.</p>
    <ul class="ovu-pulled">${pulled.map((x) => `<li><b>${escapeHtml(x.player || "")}</b> ${
      escapeHtml(`${String(x.side || "").toLowerCase()} ${ovuNum(x.line)} ${ovuMarket(x)}`)}<span>${escapeHtml(x.why || "")}</span></li>`)
      .join("")}</ul>`;
}

function ovuLockedHTML(data, sport) {
  const lg = (data.leagues || []).find((x) => x.sport === sport);
  const words = lg ? `${plural(lg.n_picks, "pick")} on ${plural(lg.n_lines, "player line")} tonight in ${lg.label || sport}. ` : "";
  return typeof memberLockHTML === "function" ? memberLockHTML("The Over/Under picks are for members",
    `${words}Every player line read six ways (our number, the sim games, the game report, the matchup, recent form and `
    + "the game script), a side on each, and a pick where they agree.") : "";
}

/* ---- EVERY PROP, BOTH SIDES, OUR CALL LIT ------------------------------------------------------------------- */
let _propsView = null;       // "cards" | "list", remembered per browser
let _propsMarket = "";

function propsViewMode() {
  if (_propsView) return _propsView;
  let v = "";
  try { v = localStorage.getItem("qb.propsView") || ""; } catch (e) {}
  _propsView = v === "list" ? "list" : "cards";
  return _propsView;
}

function ouHalfLine(line) {
  const n = Number(line);
  return Number.isFinite(n) && Math.abs(Math.abs(n % 1) - 0.5) < 1e-9;
}

//: One player line: the board row's and the page's call share it.
const ovuKey = (player, market, line) =>
  `${String(player || "").toLowerCase()}|${String(market || "").trim().toLowerCase()}|${Number(line)}`;

/* A side's price at the row's line: the row's own book on its own side; on the other, the same book when it posted it,
   else the best price at that line across the books the row carries (`all_lines`). */
function ouPrice(r, side) {
  const own = String((r || {}).side || "").toUpperCase() === "UNDER" ? "under" : "over";
  if (side === own) return { odds: r.odds, book: r.book || "" };
  const at = ((r || {}).all_lines || []).filter((l) =>
    l && Number(l.line) === Number(r.line) && l[`${side}_odds`] != null);
  const same = at.find((l) => l.book === r.book);
  const best = same || at.slice().sort((a, b) =>
    (mbDecimal(b[`${side}_odds`]) || 0) - (mbDecimal(a[`${side}_odds`]) || 0))[0] || null;
  return { odds: best ? best[`${side}_odds`] : null, book: best ? best.book : "" };
}

/* Both sides of a prop: each side's price and our chance on it. OUR SIDE is our call's (the six reads' side, a pick or
   a lean) where the page has one, else the row's own; a split or a held line lights neither. A side's chance is the
   row's own, or the rest of it ONLY on a half-point line, where a push cannot happen: on a whole number the two do
   not sum to one, and a number we did not compute is not drawn. */
function ouSides(r, call) {
  const own = String((r || {}).side || "").toUpperCase() === "UNDER" ? "under" : "over";
  const p = Number((r || {}).hit_prob);
  const known = r.hit_prob != null && Number.isFinite(p);
  const chance = (side) => (!known ? null : side === own ? p : ouHalfLine(r.line) ? 1 - p : null);
  const status = call && call.status;
  const callSide = call && (status === "pick" || status === "lean") ? String(call.side || "").toLowerCase() : "";
  const ours = callSide === "over" || callSide === "under" ? callSide : call ? "" : own;
  const out = { ours, call: call || null };
  ["over", "under"].forEach((side) => {
    out[side] = { ...ouPrice(r, side), prob: side === callSide && call.p != null ? Number(call.p) : chance(side),
                  ours: side === ours, by: callSide ? "call" : "row" };
  });
  return out;
}

function ouSideHTML(label, s) {
  const pct = s.prob == null ? "—" : `${(s.prob * 100).toFixed(0)}%`;
  const title = s.odds == null ? "No price posted on this side at this line"
    : `${s.book ? `${s.book} · ` : ""}${s.ours ? (s.by === "call" ? "our call — the side our reads take" : "our side — the chance is the model’s")
      : s.prob == null ? "no push-free line, so no chance drawn" : "the chance is the rest of ours"}`;
  return `<span class="ou-side${s.ours ? " ours" : ""}" title="${escapeAttr(title)}">
      <span class="ou-lab">${label}</span>
      <span class="ou-odds">${s.odds == null ? "—" : escapeHtml(oddsTxt(s.odds))}</span>
      <span class="ou-pct">${pct}</span></span>`;
}

function ouMarketLine(r) {
  return `${escapeHtml(r.market_label || marketWord(r.market))} <b>${escapeHtml(String(r.line))}</b>${
    r.projection != null && Number.isFinite(Number(r.projection))
      ? ` <span class="ou-proj">proj ${Number(r.projection).toFixed(1)}</span>` : ""}`;
}

/* Our call on the line, in words: the side and what it is (a pick, a lean short of one, a split, a listed player
   held), the reads each way, what stopped a lean short and which post held a side. Nothing where the page has no
   call (a league it does not read, a game under way). */
function ouCallHTML(call) {
  if (!call) return "";
  const side = String(call.side || "").toLowerCase();
  const word = call.status === "split" || !side ? "Split" : side === "over" ? "Over" : "Under";
  const kind = call.status === "pick" ? `Pick${call.tier_label ? ` · ${call.tier_label}` : ""}`
    : OU_STATUS[call.status] || "";
  const reads = call.for || call.against ? ` · ${call.for}–${call.against} reads` : "";
  const why = call.why_not && call.status !== "pick" ? `<span class="ou-call-why">${escapeHtml(call.why_not)}</span>` : "";
  const held = (call.fixed_by || []).length
    ? `<span class="ou-call-why">Side held by ${escapeHtml(call.fixed_by.join(" · "))}</span>` : "";
  return `<p class="ou-call st-${escapeAttr(call.status || "")}"><span class="ou-call-k">Our call</span>
    <b class="side-${escapeAttr(call.status === "split" ? "none" : side)}">${escapeHtml(word)}</b>
    <span class="ou-call-st">${escapeHtml(kind)}${escapeHtml(reads)}</span>${why}${held}</p>`;
}

function ouCardHTML(r, call) {
  const s = ouSides(r, call);
  return `<article class="card ou-card"${propAttrs(r)}>
    <div class="ou-head">${betMark(r, 36)}<div class="ou-who"><b>${escapeHtml(r.player)}</b>
      <span>${escapeHtml(teamName(r.team))}${r.opponent ? ` vs ${escapeHtml(teamName(r.opponent))}` : ""}</span></div></div>
    <div class="ou-mk">${ouMarketLine(r)}</div>${hitChipsHTML(r)}
    <div class="ou-sides">${ouSideHTML("Over", s.over)}${ouSideHTML("Under", s.under)}</div>
    ${ouCallHTML(call)}${betItHTML(r, "mini")}
  </article>`;
}

function ouRowHTML(r, call) {
  const s = ouSides(r, call);
  return `<div class="ou-row"${propAttrs(r)}>${betMark(r, 30)}
    <span class="ou-who"><b>${escapeHtml(r.player)}</b><span>${ouMarketLine(r)}</span></span>
    <span class="ou-sides">${ouSideHTML("O", s.over)}${ouSideHTML("U", s.under)}</span>${ouCallHTML(call)}</div>`;
}

//: Our calls first (picks Strong then Solid, then leans), then the rest by our chance.
const OU_RANK = { pick: 0, lean: 1, split: 2, held: 3 };
function ouOrder(rows, calls) {
  const key = (r) => {
    const c = calls.get(ovuKey(r.player, r.market, r.line));
    return [c ? OU_RANK[c.status] ?? 4 : 4, c && c.tier === "strong" ? 0 : 1, -(c && c.p != null ? c.p : Number(r.hit_prob) || 0)];
  };
  return rows.map((r) => [key(r), r]).sort((a, b) => a[0][0] - b[0][0] || a[0][1] - b[0][1] || a[0][2] - b[0][2])
    .map((x) => x[1]);
}

function ouEveryHTML(rows, calls) {
  if (!rows.length) return "";
  const count = {};
  rows.forEach((r) => { const m = r.market_label || marketWord(r.market); count[m] = (count[m] || 0) + 1; });
  const markets = Object.keys(count).sort((a, b) => count[b] - count[a]);
  if (_propsMarket && !count[_propsMarket]) _propsMarket = "";
  const shown = ouOrder(_propsMarket ? rows.filter((r) => (r.market_label || marketWord(r.market)) === _propsMarket) : rows,
                        calls);
  const mode = propsViewMode();
  const chip = (m, label) => `<button type="button" class="rec-bf${_propsMarket === m ? " active" : ""}"
      data-ou-mk="${escapeAttr(m)}" aria-pressed="${_propsMarket === m ? "true" : "false"}">${escapeHtml(label)}</button>`;
  const vbtn = (v, label) => `<button type="button" class="ou-view${mode === v ? " active" : ""}"
      data-ouv="${v}" aria-pressed="${mode === v ? "true" : "false"}">${label}</button>`;
  const callOf = (r) => calls.get(ovuKey(r.player, r.market, r.line)) || null;
  return `<div class="ou-bar">
      <div class="rec-bf-group" role="group" aria-label="Market">${chip("", `All ${rows.length}`)}${
        markets.length > 1 ? markets.map((m) => chip(m, `${m} ${count[m]}`)).join("") : ""}</div>
      <div class="ou-views" role="group" aria-label="View">${vbtn("cards", "Cards")}${vbtn("list", "List")}</div>
    </div>
    <p class="ou-note">The book’s price and our chance on both sides. Our call is lit in gold: the side our six reads
      take, which is not always the likelier one; a split lights neither. The other side’s chance is the rest of ours,
      drawn only on half-point lines, where a push can’t happen. Tap any prop for the charts and the reasons.</p>
    ${mode === "list"
      ? `<div class="hd-card ou-list">${shown.map((r) => ouRowHTML(r, callOf(r))).join("")}</div>`
      : `<div class="ou-grid">${shown.map((r) => ouCardHTML(r, callOf(r))).join("")}</div>`}`;
}

/* What a reader can see: the picks (their sides, prices and chances), every prop's call and prices, the pulled. */
function ovuSig(sport, picks, lines, pulled, locked, rows) {
  return JSON.stringify([sport, locked, _propsView, _propsMarket,
    picks.map((c) => [c.id, c.side, c.odds, c.p, c.for, c.tier, c.locked]),
    lines.map((x) => [x.id, x.side, x.status, x.p]), pulled.map((x) => x.id),
    rows.map((r) => [r.player, r.market, r.line, r.side, r.odds, r.hit_prob])]);
}

async function renderProps(opts = {}) {
  const host = document.getElementById("props-body");
  if (!host) return;
  const sport = state.sport;
  if (!host.querySelector(".ou-page")) host.innerHTML = `<div class="ou-page"><p class="ovu-lead">Reading every player line…</p></div>`;
  const got = await ovuLoad(!!opts.force);
  if (state.sport !== sport) return;                    // the league changed while the file was on its way
  const data = got.data || {};
  const rows = propsRows(state.data);
  const locked = !!(data.locked && (data.locked.picks || data.locked.lines));
  const mine = (x) => x && x.sport === sport;
  const picks = locked ? [] : (data.picks || []).filter((c) => mine(c) && !ovuStarted(c));
  const lines = locked ? [] : (data.lines || []).filter(mine);
  const pulled = locked ? [] : (data.pulled || []).filter((x) => mine(x) && !ovuStarted(x));
  const sig = ovuSig(sport, picks, lines, pulled, locked, rows);
  // THE SAME PAGE DRAWS NOTHING: the board refreshes every 30 seconds and the file about once a minute, and a redraw
  // under a reader's thumb is the glitchy scrolling Ethan sent a video of. Only a change a reader can see redraws.
  if (!opts.redraw && sig === _ou.seen && host.querySelector(".ou-page .ou-tabs")) { ovuArm(); return; }
  _ou.seen = sig;
  _ou.bets = [];
  // each line's call, a pick's with its tier (Strong, Solid) off the pick it is
  const pickOf = new Map(picks.map((c) => [c.id, c]));
  const calls = new Map(lines.map((x) => {
    const c = pickOf.get(x.id);
    return [ovuKey(x.player, x.market, x.line), c ? { ...x, tier: c.tier, tier_label: c.tier_label } : x];
  }));
  const lg = (data.leagues || []).find((x) => x.sport === sport);
  const sub = document.getElementById("overunder-sub");
  if (sub) {
    sub.textContent = lg && !locked
      ? `— ${plural(picks.length, "pick")}, and ${plural(rows.length || lg.n_lines, "prop")} with both sides and our call`
      : "— our picks, and every prop’s two sides with our call on each";
  }
  const legend = `<p class="board-legend ovu-legend"><b>Over / Under</b>: our call on every player line, read six ways
    (our number, the game’s 10,000 sim games at that very line, the game report’s read, the matchup, the last ten games
    and the game script), and the book’s price on both sides. A pick is where enough of the reads agree and none argues
    hard the other way, never a side our number is against, and never against a side we posted anywhere else: a game
    report’s picks and its parlays’ legs, Most Likely, Edge or the Long Shots. The price is shown beside our number; it
    is not one of the reads.</p>`;
  if (!rows.length && !picks.length && !locked) {
    host.innerHTML = `<div class="ou-page">${legend}${got.failed && !got.data && typeof outageHTML === "function"
      ? outageHTML("the Over / Under page", "over_under.json")
      : `<div class="empty-slate"><div class="es-icon">${icon("target", 30)}</div>
          <h3>${noMarketHeading()}</h3><p>${escapeHtml(lg && lg.next_game && typeof whenLabel === "function"
            ? `The next game starts ${whenLabel("", lg.next_game)}. Its lines land here, read and called, as the board prices them.`
            : "")}</p><p>${noMarketExplainer()}</p></div>`}</div>`;
    return;
  }
  const picksBody = locked ? ovuLockedHTML(data, sport)
    : ovuPicksHTML(picks) || `<p class="ovu-lead">No pick yet: no line on the board where enough of our reads agree.
        Every prop’s call is in the next tab, a lean short of a pick said with what stopped it.</p>`;
  // The legend says how a pick is made, so it opens the picks' tab; Every prop opens on its own bar and note, the
  // props a thumb's reach from the tabs.
  const body = subtabbedHTML("props", [
    ["picks", "Our picks", "Where our six reads agree", `${legend}${picksBody}`],
    ["every", "Every prop", "Both sides of every prop, and our call on each", ouEveryHTML(rows, calls)],
    ["pulled", "Pulled", "Picks taken down before their games, and why", ovuPulledHTML(pulled)]]);
  host.innerHTML = `<div class="ou-page"><div class="ou-tabs">${body}</div></div>`;
  if (typeof bindSubtabs === "function") bindSubtabs(host);
  if (typeof revealChildren === "function") revealChildren(host);
  host.querySelectorAll("[data-ovu-bet]").forEach((el) => {
    const c = _ou.bets[Number(el.dataset.ovuBet)];
    el.outerHTML = c && typeof betItHTML === "function"
      ? betItHTML({ ...c, side: String(c.side || "").toUpperCase(), model_prob: c.p, book_name: c.book }, "ovu-betit") : "";
  });
  host.querySelectorAll("[data-ou-mk]").forEach((b) => b.addEventListener("click", () => {
    _propsMarket = b.dataset.ouMk || "";
    renderProps({ redraw: true });
  }));
  host.querySelectorAll("[data-ouv]").forEach((b) => b.addEventListener("click", () => {
    _propsView = b.dataset.ouv === "list" ? "list" : "cards";
    try { localStorage.setItem("qb.propsView", _propsView); } catch (e) {}
    renderProps({ redraw: true });
  }));
  ovuArm();
}

function ovuArm() {
  clearTimeout(_ou.timer);
  _ou.timer = setTimeout(async () => {
    _ou.timer = null;
    if (state.view !== "props") return;
    if (document.hidden) { ovuArm(); return; }
    await ovuLoad(true);
    // a change it brings waits for a still page, as the board's polls do (app.js whenStill)
    const draw = () => { if (state.view === "props") renderProps({ background: true }); };
    if (typeof whenStill === "function") whenStill("overunder", draw); else draw();
  }, OU_POLL_MS);
}

window.renderProps = renderProps;
