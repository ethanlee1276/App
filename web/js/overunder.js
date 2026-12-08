/* OVER / UNDER — the one page (view "props"; js/overunder.js, loaded the first time it opens, with css/overunder.css).

   Ethan, 7 December 2026: "add a new page called the "over/under page" where we find picks where we think it will hit
   either the player lines over or under ... use all of our data to find those picks including the most likely picks
   data and sim games data and game reports data ... make sure it doesn't conflict other information ... we need too
   be selecting picks and props not just based off of the book line, but also on the matchup and all of that data."
   On 8 December: "we already have an over/under page so we should be utizing that page obviously just make it better
   like u just did", so the new page took the old one's place; and of the old page's board, every prop's two sides
   side by side (23 September): "Also remove this over under page since we have the new one now". The board left
   that morning, and the page is the new one, in three tabs:
     * OUR PICKS: the lines where our six reads agree (engine/overunder, web/data/over_under.json, written each refresh
       cycle): our number, the game's sim games at that very line, the game report's read, the matchup, the last ten
       games and the game script. A pick needs enough of them agreeing, none arguing hard the other way and our number
       not against it; never a side against one we posted anywhere else (the game reports and their parlays' legs,
       Most Likely, Edge, the matchup picks, the Long Shots), and a posted pick keeps its side until its game starts.
       Strong, then Solid, each card its reads one by one, the price shown beside our number and never counted.
     * EVERY LINE: our call on every player line, game by game: the side and our chance on it, what the call is (a
       pick and its tier, a lean short of one, a split, a listed player held), the reads each way, what stopped a lean
       short and which post held a side where one did. Each name opens the player's page.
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
        aria-label="${escapeAttr(`${c.player || ""}: open the player page`)}"><b>${escapeHtml(c.player || "")}</b></button><span>${escapeHtml([c.team, c.position].filter(Boolean).join(" "))}${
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

/* Every player line, game by game, our call on each: the side and our chance on it, what the call is (a pick with its
   tier), the reads each way, what stopped a lean short of a pick and which post held a side. A name is a door to the
   player's page, as a pick card's is. */
function ovuLinesHTML(sport, lines, picks) {
  if (!lines.length) return "";
  const tier = new Map((picks || []).map((c) => [c.id, c.tier_label || ""]));
  const games = [];
  const by = {};
  lines.forEach((x) => { if (!by[x.game]) { by[x.game] = []; games.push(x.game); } by[x.game].push(x); });
  return `<p class="ovu-lead">Every player line on the board, our call on each. A pick is in Our picks with its reads; a
    lean is a side short of a pick; split is reads that disagree; held is a listed player, waiting on the injury news.
    Tap a name for the player’s page.</p>
    ${games.map((g) => `<section class="ovu-game"><h3 class="ovu-game-h">${escapeHtml(ovuGameWords(sport, g))}</h3>
      <ul class="ovu-rows">${by[g].map((x) => {
        const side = String(x.side || "").toLowerCase();
        const call = x.status === "split" || !side ? "Split" : `${side === "over" ? "Over" : "Under"}`;
        const kind = `${OU_STATUS[x.status] || ""}${x.status === "pick" && tier.get(x.id) ? ` · ${tier.get(x.id)}` : ""}`;
        return `<li class="ovu-row st-${escapeAttr(x.status)}">
          <span class="ovu-row-who"><button type="button" class="ovu-plr" data-player-page="${escapeAttr(slugify(x.player || ""))}"
            aria-label="${escapeAttr(`${x.player || ""}: open the player page`)}"><b>${escapeHtml(x.player || "")}</b></button><span>${
            escapeHtml(x.team || "")}</span></span>
          <span class="ovu-row-line">${escapeHtml(ovuNum(x.line))} ${escapeHtml(ovuMarket(x))}</span>
          <span class="ovu-row-call side-${escapeAttr(x.status === "split" ? "none" : side)}"><b>${escapeHtml(call)}</b>${
            x.p != null && x.status !== "split" ? ` <span>${ovuPct(x.p)}</span>` : ""}</span>
          <span class="ovu-row-st">${escapeHtml(kind)}${x.for || x.against ? ` · ${x.for}–${x.against}` : ""}${
            x.why_not && x.status !== "pick" ? `<span class="ovu-row-why">${escapeHtml(x.why_not)}</span>` : ""}${
            (x.fixed_by || []).length ? `<span class="ovu-row-fixed">Side held by ${escapeHtml(x.fixed_by.join(" · "))}</span>` : ""}</span></li>`;
      }).join("")}</ul></section>`).join("")}`;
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

/* What a reader can see: the picks (their sides, prices and chances), every line's call as its row says it, the pulled. */
function ovuSig(sport, picks, lines, pulled, locked) {
  return JSON.stringify([sport, locked, picks.map((c) => [c.id, c.side, c.odds, c.p, c.for, c.tier, c.locked]),
    lines.map((x) => [x.id, x.side, x.status, x.p, x.for, x.against, x.why_not || "", (x.fixed_by || []).join("|")]),
    pulled.map((x) => x.id)]);
}

async function renderProps(opts = {}) {
  const host = document.getElementById("props-body");
  if (!host) return;
  const sport = state.sport;
  if (!host.querySelector(".ou-page")) host.innerHTML = `<div class="ou-page"><p class="ovu-lead">Reading every player line…</p></div>`;
  const got = await ovuLoad(!!opts.force);
  if (state.sport !== sport) return;                    // the league changed while the file was on its way
  const data = got.data || {};
  const locked = !!(data.locked && (data.locked.picks || data.locked.lines));
  const mine = (x) => x && x.sport === sport;
  const picks = locked ? [] : (data.picks || []).filter((c) => mine(c) && !ovuStarted(c));
  const lines = locked ? [] : (data.lines || []).filter(mine);
  const pulled = locked ? [] : (data.pulled || []).filter((x) => mine(x) && !ovuStarted(x));
  const sig = ovuSig(sport, picks, lines, pulled, locked);
  // THE SAME PAGE DRAWS NOTHING: the board refreshes every 30 seconds and the file about once a minute, and a redraw
  // under a reader's thumb is the glitchy scrolling Ethan sent a video of. Only a change a reader can see redraws.
  if (!opts.redraw && sig === _ou.seen && host.querySelector(".ou-page .ou-tabs")) { ovuArm(); return; }
  _ou.seen = sig;
  _ou.bets = [];
  const lg = (data.leagues || []).find((x) => x.sport === sport);
  const sub = document.getElementById("overunder-sub");
  if (sub) {
    // a member counts what the page shows; a reader without a plan, what the file tells everyone
    const nPicks = locked ? (lg || {}).n_picks || 0 : picks.length;
    const nLines = locked ? (lg || {}).n_lines || 0 : lines.length;
    sub.textContent = nLines ? `— ${plural(nPicks, "pick")} on ${plural(nLines, "player line")}, our call on each`
      : "— our picks, and our call on every player line";
  }
  const legend = `<p class="board-legend ovu-legend"><b>Over / Under</b>: our call on every player line, read six ways
    (our number, the game’s 10,000 sim games at that very line, the game report’s read, the matchup, the last ten games
    and the game script). A pick is where enough of the reads agree and none argues
    hard the other way, never a side our number is against, and never against a side we posted anywhere else: a game
    report’s picks and its parlays’ legs, Most Likely, Edge or the Long Shots. The price is shown beside our number; it
    is not one of the reads.</p>`;
  if (!lines.length && !picks.length && !pulled.length && !locked) {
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
        Every line’s call is in the next tab, a lean short of a pick said with what stopped it.</p>`;
  // The legend says how a pick is made, so it opens the picks' tab; Every line opens on its own short note, the
  // lines a thumb's reach from the tabs.
  const body = subtabbedHTML("props", [
    ["picks", "Our picks", "Where our six reads agree", `${legend}${picksBody}`],
    ["lines", "Every line", "Our call on every player line, game by game", ovuLinesHTML(sport, lines, picks)],
    ["pulled", "Pulled", "Picks taken down before their games, and why", ovuPulledHTML(pulled)]]);
  host.innerHTML = `<div class="ou-page"><div class="ou-tabs">${body}</div></div>`;
  if (typeof bindSubtabs === "function") bindSubtabs(host);
  if (typeof revealChildren === "function") revealChildren(host);
  host.querySelectorAll("[data-ovu-bet]").forEach((el) => {
    const c = _ou.bets[Number(el.dataset.ovuBet)];
    el.outerHTML = c && typeof betItHTML === "function"
      ? betItHTML({ ...c, side: String(c.side || "").toUpperCase(), model_prob: c.p, book_name: c.book }, "ovu-betit") : "";
  });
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
