/* OVER/UNDER — a side on every player line, and the picks where everything we have agrees
   (js/overunder.js, loaded the first time its page opens, with css/overunder.css).

   Ethan, 7 December 2026: "add a new page called the "over/under page" where we find picks where we think it will
   hit either the player lines over or under. For example is st browns receptions at 7, we would either pick if we
   think the under or over will hit ... use all of our data to find those picks including the most likely picks data
   and sim games data and game reports data ... make sure it doesn't conflict other information ... we need too be
   selecting picks and props not just based off of the book line, but also on the matchup and all of that data."

   ONE FILE, EVERY LEAGUE (engine/overunder, web/data/over_under.json, written each refresh cycle right after the
   Simplified View's feed): every priced player line still to play, read six ways (our number, the game's sim games at
   that very line, the game report's read, the matchup, the last ten games, the game script), with a side on each and
   a pick where enough of them agree, none argues hard the other way and our number is not against it. Never a side
   against one we posted (the game reports, Most Likely, Edge, the matchup picks, this page's own earlier picks), and a
   posted pick keeps its side until its game starts. This page draws the league on the sport row: the picks (Strong,
   then Solid, each card its reads one by one, the price shown beside our number and never counted), every line's call
   game by game, and any pick pulled since it posted, with why. Members only, as every pick is: a reader without a plan
   is told how many there are. */

//: The file is asked for again this often while the page is up (the cycle writes it about once a minute).
const OU_POLL_MS = 90 * 1000;
const OU_TIERS = [["strong", "Strong", "Nearly every read agrees, and our number is at the Most Likely bar."],
                  ["solid", "Solid", "Most of the reads agree and none argues hard the other way."]];
const OU_STATUS = { pick: "Pick", lean: "Lean", split: "Split", held: "Held" };
let _ou = { data: null, at: 0, timer: null, seen: null, bets: [] };

const ouPct = (x) => `${Math.round(100 * Number(x || 0))}%`;
const ouOdds = (o) => { const n = Number(o); return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : `−${Math.abs(n)}`) : ""; };
const ouNum = (x) => { const v = Number(x); return Number.isInteger(v) ? String(v) : v.toFixed(1); };
const ouStarted = (c) => { const t = Date.parse((c || {}).starts_at || ""); return Number.isFinite(t) && t <= Date.now(); };
const ouTeam = (s, a) => (typeof teamNameIn === "function" ? teamNameIn(s, a) : String(a || ""));
const ouMarket = (c) => String(c.market_label || (typeof marketWord === "function" ? marketWord(c.market) : c.market) || "")
  .toLowerCase();

async function ouLoad(force) {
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

function ouWhen(c) {
  if (typeof whenLabel === "function" && (c.date || c.kickoff)) return whenLabel(c.date || "", c.kickoff || c.starts_at || "");
  const t = Date.parse(c.starts_at || "");
  return Number.isFinite(t) && typeof tzTime === "function" ? tzTime(t) : "";
}

function ouGameWords(sport, game) {
  const [away, home] = String(game || "").split("@");
  return away && home ? `${ouTeam(sport, away)} at ${ouTeam(sport, home)}` : String(game || "");
}

/* The game page's route, after its "#": written href="#…", so it can only ever open a page of ours. */
function ouGamePath(c) {
  if (!c.away || !c.home || !c.sport) return "";
  return `game/${encodeURIComponent(c.sport)}/${encodeURIComponent(`${c.date || ""}_${c.away}@${c.home}`)}`;
}

function ouFace(c, size) {
  if (typeof playerAvatar !== "function") return "";
  const map = typeof teamsIn === "function" ? teamsIn(c.sport) : undefined;
  return playerAvatar(c.player, c.team, { size, map, headshot: c.headshot });
}

/* Each read on its own line: the ones on the pick's side, the ones against it, and the ones that say nothing. */
function ouReadsHTML(c) {
  const rows = (c.signals || []).map((s) => {
    const cls = s.agrees ? "agree" : s.side ? "against" : "quiet";
    const mark = s.agrees ? "✓" : s.side ? "✗" : "·";
    return `<li class="ou-read ${cls}"><span class="ou-mark" aria-hidden="true">${mark}</span>
      <span class="ou-rk">${escapeHtml(s.label || "")}</span><span class="ou-rt">${escapeHtml(s.text || "")}</span></li>`;
  }).join("");
  return rows ? `<ul class="ou-reads" aria-label="The reads">${rows}</ul>` : "";
}

function ouCardHTML(c) {
  const side = String(c.side || "").toLowerCase();
  const n = _ou.bets.push(c) - 1;
  const href = ouGamePath(c);
  const when = ouWhen(c);
  const agree = `${c.for} of ${(c.signals || []).filter((s) => s.side).length} reads on the ${side}`;
  const price = c.price_p != null ? ` · the price asks <b>${ouPct(c.price_p)}</b>` : "";
  const past = c.priced_past ? `<span class="ou-past">the price asks more than our number</span>` : "";
  const posted = (c.posted || []).length ? `<p class="ou-posted">Same side as: ${escapeHtml(c.posted.join(" · "))}</p>` : "";
  const lock = c.locked ? `<p class="ou-lock">Posted ${escapeHtml(typeof whenLabel === "function" && c.posted_at
    ? whenLabel("", c.posted_at) : "")} and kept on its side until the game starts${
    c.since ? `; since then, ${escapeHtml(c.since)}` : ""}.</p>` : "";
  return `<article class="ou-card side-${escapeAttr(side)} tier-${escapeAttr(c.tier)}" data-ou-id="${escapeAttr(c.id || "")}">
    <header class="ou-head">${ouFace(c, 44)}
      <span class="ou-who"><b>${escapeHtml(c.player || "")}</b><span>${escapeHtml([c.team, c.position].filter(Boolean).join(" "))}${
        c.away ? ` · ${escapeHtml(ouGameWords(c.sport, c.game))}` : ""}${when ? ` · ${escapeHtml(when)}` : ""}</span></span>
      <span class="ou-tier tier-${escapeAttr(c.tier)}">${escapeHtml(c.tier_label || "")}</span></header>
    <div class="ou-call"><span class="ou-side">${side === "over" ? "Over" : "Under"}</span>
      <span class="ou-line">${escapeHtml(ouNum(c.line))}</span><span class="ou-mkt">${escapeHtml(ouMarket(c))}</span>
      <span class="ou-price">${escapeHtml([ouOdds(c.odds), c.book].filter(Boolean).join(" "))}</span></div>
    <p class="ou-nums">Our number <b>${ouPct(c.p)}</b>${price} · ${escapeHtml(agree)}${past ? ` · ${past}` : ""}</p>
    ${ouReadsHTML(c)}${posted}${lock}
    <footer class="ou-acts"><span class="ou-bet" data-ou-bet="${n}"></span>${
      href ? `<a class="btn ghost ou-open" href="#${escapeAttr(href)}">Full game report</a>` : ""}</footer>
  </article>`;
}

function ouPicksHTML(picks) {
  if (!picks.length) return "";
  return OU_TIERS.map(([tier, title, words]) => {
    const rows = picks.filter((c) => c.tier === tier);
    if (!rows.length) return "";
    return `<section class="ou-tier-sec tier-${tier}"><h3 class="ou-tier-h">${escapeHtml(title)} <span>${rows.length}</span></h3>
      <p class="ou-tier-words">${escapeHtml(words)}</p>${rows.map(ouCardHTML).join("")}</section>`;
  }).join("");
}

/* Every line's call, game by game: the side our reads lean, our number on it, the reads each way and what stopped
   a lean short of a pick. */
function ouLinesHTML(sport, lines) {
  if (!lines.length) return "";
  const games = [];
  const by = {};
  lines.forEach((x) => { if (!by[x.game]) { by[x.game] = []; games.push(x.game); } by[x.game].push(x); });
  return `<p class="ou-lead">Every player line on the board, our call on each. A pick is in the Picks tab with its reads;
    a lean is a side short of a pick; split is reads that disagree; held is a listed player, waiting on the injury news.</p>
    ${games.map((g) => `<section class="ou-game"><h3 class="ou-game-h">${escapeHtml(ouGameWords(sport, g))}</h3>
      <ul class="ou-rows">${by[g].map((x) => {
        const side = String(x.side || "").toLowerCase();
        const call = x.status === "split" || !side ? "Split" : `${side === "over" ? "Over" : "Under"}`;
        return `<li class="ou-row st-${escapeAttr(x.status)}">
          <span class="ou-row-who"><b>${escapeHtml(x.player || "")}</b><span>${escapeHtml(x.team || "")}</span></span>
          <span class="ou-row-line">${escapeHtml(ouNum(x.line))} ${escapeHtml(ouMarket(x))}</span>
          <span class="ou-row-call side-${escapeAttr(x.status === "split" ? "none" : side)}"><b>${escapeHtml(call)}</b>${
            x.p != null && x.status !== "split" ? ` <span>${ouPct(x.p)}</span>` : ""}</span>
          <span class="ou-row-st">${escapeHtml(OU_STATUS[x.status] || "")}${x.for || x.against ? ` · ${x.for}–${x.against}` : ""}${
            x.why_not && x.status !== "pick" ? `<span class="ou-row-why">${escapeHtml(x.why_not)}</span>` : ""}${
            (x.fixed_by || []).length ? `<span class="ou-row-fixed">Side held by ${escapeHtml(x.fixed_by.join(" · "))}</span>` : ""}</span></li>`;
      }).join("")}</ul></section>`).join("")}`;
}

function ouPulledHTML(pulled) {
  if (!pulled.length) return "";
  return `<p class="ou-lead">Picks this page posted and then took down before their games, and why: a player listed on
    the injury report, or another of our posts (a game report, Most Likely, Edge) now on the other side.</p>
    <ul class="ou-pulled">${pulled.map((x) => `<li><b>${escapeHtml(x.player || "")}</b> ${
      escapeHtml(`${String(x.side || "").toLowerCase()} ${ouNum(x.line)} ${ouMarket(x)}`)}<span>${escapeHtml(x.why || "")}</span></li>`)
      .join("")}</ul>`;
}

function ouLockedHTML(data, sport) {
  const lg = (data.leagues || []).find((x) => x.sport === sport);
  const words = lg ? `${plural(lg.n_picks, "pick")} on ${plural(lg.n_lines, "player line")} tonight in ${lg.label || sport}. ` : "";
  return typeof memberLockHTML === "function" ? memberLockHTML("The Over/Under picks are for members",
    `${words}Every player line read six ways (our number, the sim games, the game report, the matchup, recent form and `
    + "the game script), a side on each, and a pick where they agree.") : "";
}

/* What a reader can see: the picks (their sides, prices and chances) and every line's call. */
function ouSig(sport, picks, lines, pulled, locked) {
  return JSON.stringify([sport, locked, picks.map((c) => [c.id, c.side, c.odds, c.p, c.for, c.tier, c.locked]),
    lines.map((x) => [x.id, x.side, x.status, x.p]), pulled.map((x) => x.id)]);
}

async function renderOverUnder(opts = {}) {
  const host = document.getElementById("overunder-body");
  if (!host) return;
  const sport = state.sport;
  if (!host.querySelector(".ou")) host.innerHTML = `<div class="ou"><p class="ou-lead">Reading every player line…</p></div>`;
  const got = await ouLoad(!!opts.force);
  if (state.view !== "overunder" && !opts.background) return;
  const data = got.data;
  if (!data) {
    host.innerHTML = `<div class="ou">${got.failed && typeof outageHTML === "function"
      ? outageHTML("the Over/Under page", "over_under.json")
      : `<div class="empty-slate"><div class="es-icon">${icon("chart", 30)}</div>
          <div class="es-title">The Over/Under page is on its way</div>
          <div class="es-sub">Every league’s player lines land here, read and called, as the boards build.</div></div>`}</div>`;
    return;
  }
  const locked = !!(data.locked && (data.locked.picks || data.locked.lines));
  const mine = (x) => x && x.sport === sport;
  const picks = locked ? [] : (data.picks || []).filter((c) => mine(c) && !ouStarted(c));
  const lines = locked ? [] : (data.lines || []).filter(mine);
  const pulled = locked ? [] : (data.pulled || []).filter((x) => mine(x) && !ouStarted(x));
  const sig = ouSig(sport, picks, lines, pulled, locked);
  // THE SAME CALLS DRAW NOTHING: the file is rewritten every cycle, and a redraw under a reader's thumb is the
  // glitchy scrolling Ethan sent a video of. Only a change a reader can see redraws.
  if (opts.background && sig === _ou.seen) return;
  _ou.seen = sig;
  _ou.bets = [];
  const sub = document.getElementById("overunder-sub");
  const lg = (data.leagues || []).find((x) => x.sport === sport);
  if (sub) sub.textContent = lg ? `— ${plural(lg.n_picks, "pick")} on ${plural(lg.n_lines, "player line")}` : "— every player line, called";
  const legend = `<p class="board-legend ou-legend"><b>Over/Under</b> reads every player line six ways: our number, the
    game’s 10,000 sim games at that very line, the game report’s read, the matchup, the last ten games and the game
    script. A pick is where enough of them agree and none argues hard the other way, never a side our number is
    against, and never against a side we posted on the game report, Most Likely or Edge. The price is shown beside our
    number; it is not one of the reads.</p>`;
  if (locked) {
    host.innerHTML = `<div class="ou">${legend}${ouLockedHTML(data, sport)}</div>`;
    return;
  }
  const body = subtabbedHTML("overunder", [
    ["picks", "Picks", "Where our reads agree", ouPicksHTML(picks)],
    ["lines", "Every line", "Our call on every player line", ouLinesHTML(sport, lines)],
    ["pulled", "Pulled", "Picks taken down before their games, and why", ouPulledHTML(pulled)]]);
  host.innerHTML = `<div class="ou">${legend}${body.trim() ? body : `<div class="empty-slate"><div class="es-icon">${icon("chart", 30)}</div>
      <div class="es-title">No player lines to call right now</div>
      <div class="es-sub">${escapeHtml(lg && lg.next_game && typeof whenLabel === "function"
        ? `The next game starts ${whenLabel("", lg.next_game)}. Its lines land here as the board prices them.`
        : "Each league’s player lines land here, read and called, as its board prices them.")}</div></div>`}</div>`;
  if (typeof bindSubtabs === "function") bindSubtabs(host);
  if (typeof revealChildren === "function") revealChildren(host);
  host.querySelectorAll("[data-ou-bet]").forEach((el) => {
    const c = _ou.bets[Number(el.dataset.ouBet)];
    el.outerHTML = c && typeof betItHTML === "function"
      ? betItHTML({ ...c, side: String(c.side || "").toUpperCase(), model_prob: c.p, book_name: c.book }, "ou-betit") : "";
  });
  ouArm();
}

function ouArm() {
  clearTimeout(_ou.timer);
  _ou.timer = setTimeout(async () => {
    _ou.timer = null;
    if (state.view !== "overunder") return;
    if (document.hidden) { ouArm(); return; }
    await ouLoad(true);
    if (state.view === "overunder") renderOverUnder({ background: true });
  }, OU_POLL_MS);
}

window.renderOverUnder = renderOverUnder;
