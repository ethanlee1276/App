/* QELLYS BOOK SIMPLIFIED VIEW — the feed (js/simple.js, loaded the first time it opens, with css/simple.css).

   Ethan, 7 December 2026: "We can have a mode called Kelly's Book Simplified View and Kelly's Book Advanced View.
   Kind of think of Coinbase and Coinbase Advanced, how it's the same app but two different views ... a more
   simplified view for the site, which would be just being able to scroll up and down kind of like Instagram, and it
   will be a feed with the best parlays and picks listed at the top ... all sports included. So we could have the
   best NFL parlay and best NHL parlay in the same spot up top, and you scroll through kind of like a feed to find the
   best picks and parlays."

   ONE FILE, EVERY LEAGUE (engine/simplefeed, web/data/simple_feed.json, written each refresh cycle): each league's
   posted report parlays in its Best Parlays order and its Most Likely picks in that board's order. The page weaves
   them into one column: the day's Top Pick first (free, as on every Home), then each league's best parlay, then each
   league's best pick, then the rest in rounds (each league's second parlay and second pick, then the third ...), so
   the scroll moves through every sport rather than finishing one before the next. A row of leagues (the stories row)
   narrows it to one league; Everything, Parlays or Picks narrows it to one kind. Cards come a page at a time as the
   reader nears the end. A game under way leaves the feed by its own clock, between refreshes too.

   Each card says, plainly: the league and the game, when it starts in the reader's zone, what to bet, our chance,
   the price, the book, why (one tap), Bet it (the site's own sheet: a parlay's whole slip where a book holds every
   leg, js/report.js parlayBet), and the game's full page. A reader without a plan is told how many parlays and picks
   each league has and where the plans are, as every locked board says. */

const SF_LEAGUES = ["nfl", "cfb", "mlb", "nba", "cbb", "wnba", "nhl"];
//: Cards drawn at a time; the next page is drawn as the reader nears the end.
const SF_PAGE = 10;
//: The feed is asked for again this often while it is on screen (the cycle writes it about once a minute).
const SF_POLL_MS = 90 * 1000;
//: Scrolled past this, a changed feed waits behind the "New picks and parlays" button instead of redrawing.
const SF_HOLD_Y = 240;
const SF_KINDS = [["all", "Everything"], ["parlays", "Parlays"], ["sgpx", "SGPX"], ["picks", "Picks"]];
let _sf = { data: null, at: 0, league: "all", kind: "all", shown: SF_PAGE, order: [], bets: [], timer: null,
            seen: null, io: null };

const sfPct = (x) => `${Math.round(100 * Number(x || 0))}%`;
const sfOdds = (o) => { const n = Number(o); return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : `−${Math.abs(n)}`) : ""; };
const sfLabel = (s) => ({ nfl: "NFL", cfb: "CFB", mlb: "MLB", nba: "NBA", cbb: "NCAAB", wnba: "WNBA", nhl: "NHL" })[s]
  || String(s || "").toUpperCase();
// The league's own mark, as the Pick of the Day page and the game cards draw it (an emoji until 29 December 2026).
const sfLogo = (s, n = 16) => (typeof leagueMark === "function" ? leagueMark(s, n) : "");
const sfStarted = (c) => { const t = Date.parse((c || {}).starts_at || ""); return Number.isFinite(t) && t <= Date.now(); };
const sfTeam = (s, a) => (typeof teamNameIn === "function" ? teamNameIn(s, a) : String(a || ""));

/* A leg or a pick in words: "Bo Horvat", "under 0.5 goals" (a scorer "to score a goal"; a game line its label). */
function sfWhat(l) {
  const m = String(l.market || "");
  const down = ["UNDER", "NO"].includes(String(l.side || "").toUpperCase());
  const num = (x) => { const v = Number(x); return Number.isInteger(v) ? String(v) : v.toFixed(1); };
  const score = { anytime_td: "to score a touchdown", anytime_goal: "to score a goal", goals: "to score a goal",
                  first_td: "to score the first touchdown" }[m];
  if (l.kind === "game" && l.pick_label) return String(l.pick_label);
  if (score && (l.line == null || Number(l.line) <= 0.5 || m === "first_td")) return `${down ? "not " : ""}${score}`;
  const label = String(l.market_label || m.replace(/_/g, " ")).toLowerCase();
  return `${down ? "under" : "over"}${l.line == null || l.line === "" ? "" : ` ${num(l.line)}`} ${label}`;
}

/* When the game starts, in the reader's zone ("Sun, Dec 7 · 8:20 PM"), from the board's own date and clock. */
function sfWhen(c) {
  if (typeof whenLabel === "function" && (c.date || c.kickoff)) return whenLabel(c.date || "", c.kickoff || c.starts_at || "");
  const t = Date.parse(c.starts_at || "");
  return Number.isFinite(t) && typeof tzTime === "function" ? tzTime(t) : "";
}

function sfGameWords(c) {
  if (c.type === "sgpx") return (c.games || []).length > 1 ? `Across ${c.games.length} games` : "";
  if (!c.away || !c.home) return "";
  return `${sfTeam(c.sport, c.away)} at ${sfTeam(c.sport, c.home)}`;
}

/* The game's own page, in its own league (`#game/<sport>/<id>`: entityRoute switches the league first). */
/* The game page's route, after its "#": the link is written href="#…", so it can only ever open a page of ours. */
function sfGamePath(c) {
  if (!c.away || !c.home || !c.sport) return "";
  const id = `${c.date || ""}_${c.away}@${c.home}`;
  return `game/${encodeURIComponent(c.sport)}/${encodeURIComponent(id)}`;
}

/* What a reader can see of the feed, card by card: which cards, in which order, at which price and chance. */
function sfSig(order, feed, locked) {
  return JSON.stringify([_sf.league, _sf.kind, locked, locked ? feed.locked : 0,
    order.map((x) => [x.c.id, x.best ? 1 : 0, x.c.odds, x.c.p, x.c.joint, x.c.take_words, sfNewsWords(x.c)])]);
}

/* THE ORDER OF THE FEED: each league's best SGPX ticket, then each league's best parlay, then each league's best
   pick, then the rest in rounds (an SGPX, a parlay and a pick a league each round). SGPX first (8 December 2026;
   Ethan: "those are clearly the ones that do the best with our record, is those and the other parlays. So we want to
   prioritize those for the users"; engine/simplefeed.sgpx). The Parlays chip holds the SGPX tickets too. */
function sfOrder(feed, league, kind) {
  const by = {};
  const lane = (c) => (c.kind === "parlay" ? (c.type === "sgpx" ? "sgpx" : "parlays") : "picks");
  const add = (c) => { if (c && c.sport && !sfStarted(c)) (by[c.sport] = by[c.sport] || { sgpx: [], parlays: [], picks: [] })[lane(c)].push(c); };
  ((feed || {}).parlays || []).forEach(add);
  ((feed || {}).picks || []).forEach(add);
  Object.values(by).forEach((x) => ["sgpx", "parlays"].forEach((k) => x[k].sort((a, b) => !!sfOuts(a).length - !!sfOuts(b).length)));
  const leagues = SF_LEAGUES.filter((s) => by[s] && (league === "all" || league === s));
  const take = (k) => kind === "all" || kind === k || (kind === "parlays" && k === "sgpx");
  const out = [];
  if (take("sgpx")) leagues.forEach((s) => { if (by[s].sgpx[0]) out.push({ c: by[s].sgpx[0], best: true }); });
  if (take("parlays")) leagues.forEach((s) => { if (by[s].parlays[0]) out.push({ c: by[s].parlays[0], best: true }); });
  if (take("picks")) leagues.forEach((s) => { if (by[s].picks[0]) out.push({ c: by[s].picks[0], best: true }); });
  const most = Math.max(0, ...leagues.map((s) => Math.max(by[s].sgpx.length, by[s].parlays.length, by[s].picks.length)));
  for (let r = 1; r < most; r++) {
    leagues.forEach((s) => {
      if (take("sgpx") && by[s].sgpx[r]) out.push({ c: by[s].sgpx[r] });
      if (take("parlays") && by[s].parlays[r]) out.push({ c: by[s].parlays[r] });
      if (take("picks") && by[s].picks[r]) out.push({ c: by[s].picks[r] });
    });
  }
  return out;
}

/* FANDUEL AND DRAFTKINGS ON EVERY PARLAY (8 December 2026; engine/gameparlays.main_books): ✓ the book takes it, ✗ it
   won't, ? not checked; why in the mark's title (the Best Parlays cards' marks). FanDuel's mark on a ticket its Your
   Way builds wears the name (9 December 2026). */
function sfMainsHTML(m) {
  const marks = [["fanduel", "FanDuel"], ["draftkings", "DraftKings"]].filter(([k]) => m && m[k]).map(([k, name]) => {
    const v = m[k], ok = v.ok === true ? "yes" : v.ok === false ? "no" : "unknown";
    return `<span class="bp-mb ${ok}" title="${escapeAttr(v.why || "")}"><b aria-hidden="true">${
      ok === "yes" ? "✓" : ok === "no" ? "✗" : "?"}</b> ${name}${v.ok === true && v.how === "yourway"
      ? ` <i class="bp-yw">· Your Way</i>` : ""}<span class="sr-only">: ${escapeHtml(v.why || "")}</span></span>`;
  });
  return marks.length ? `<span class="bp-mains">${marks.join("")}</span>` : "";
}

/* A card's top line: its league, its game and when, and our chance on the right (as every Best Parlays card). */
function sfHeadHTML(c, p, words) {
  const when = sfWhen(c);
  return `<header class="sf-head">
      <span class="sf-lg lg-${escapeAttr(c.sport)}" aria-label="${escapeAttr(sfLabel(c.sport))}">${sfLogo(c.sport)
        ? `<span aria-hidden="true">${sfLogo(c.sport)}</span>` : ""}${escapeHtml(sfLabel(c.sport))}</span>
      <span class="sf-game"><b>${escapeHtml(sfGameWords(c))}</b>${when ? `<span>${escapeHtml(when)}</span>` : ""}</span>
      ${p != null ? `<span class="sf-chance" aria-label="${escapeAttr(`${words}: ${sfPct(p)}`)}"><b>${sfPct(p)}</b><span>${
        escapeHtml(words)}</span></span>` : ""}
    </header>`;
}

function sfFace(name, team, sport, headshot, size) {
  if (typeof playerAvatar !== "function") return "";
  const map = typeof teamsIn === "function" ? teamsIn(sport) : undefined;
  return playerAvatar(name, team, { size, map, headshot });
}

/* NEWS ON ITS MEN (js/report.js legNews; 29 December 2026): what the injury report has said since the parlay went up, under
   the leg it is about. One with a man ruled out has no Bet it and is its league's last. */
function sfNews(c) {
  const R = window.QBReport;
  return R && R.legNews && c.kind === "parlay" ? (c.legs || []).map((l) => R.legNews(c.sport, l.game || c.game, l, c.posted_at)) : [];
}
const sfOuts = (c) => sfNews(c).filter((n) => n && n.out);
const sfNewsWords = (c) => sfNews(c).filter(Boolean).map((n) => `${n.player} ${n.words}`).join();
const sfNewsKey = () => ((_sf.data || {}).parlays || []).filter((c) => !sfStarted(c)).map(sfNewsWords).filter(Boolean).sort().join();
const sfNewsHTML = (n) => (n ? window.QBReport.legNewsHTML(n, "sf-leg-news") : "");
const sfOutHTML = (outs) => (outs.length ? `<p class="sf-out">${escapeHtml(window.QBReport.outWords(outs))}</p>` : "");

/* A leg reads lower on its ticket than on its own card where the book's chance is the lower of the two. */
function sfHeldHTML(legs) {
  const held = legs.filter((l) => l.own != null && l.p != null);
  return held.length ? `<li>Each leg counts at the lower of our chance and the book’s: ${
    held.map((l) => `${escapeHtml(l.player)} ${sfPct(l.p)} (ours ${sfPct(l.own)})`).join("; ")}</li>` : "";
}

function sfParlayHTML(c, best) {
  const legs = c.legs || [], news = sfNews(c), outs = sfOuts(c);
  const n = _sf.bets.push({ legs, mains: c.mains || null,
    what: `${c.title} · ${legs.map((l) => `${l.player} ${sfWhat(l)}`).join(" + ")}` }) - 1;
  const href = sfGamePath(c);
  const why = legs.map((l) => (l.why || [])[0] ? `<li><b>${escapeHtml(l.player)}:</b> ${escapeHtml(l.why[0])}</li>` : "").join("") + sfHeldHTML(legs);
  const book = c.book_words || (c.book ? `${c.book} has every leg` : "");
  return `<article class="sf-card sf-parlay tier-${escapeAttr(c.tier)}" data-sf-id="${escapeAttr(c.id || "")}">
    ${sfHeadHTML(c, c.joint, "all legs hit")}
    <div class="sf-title">${best ? `<span class="sf-best">${icon("trophy", 12)} Best ${escapeHtml(sfLabel(c.sport))} parlay</span>` : ""}
      <span class="sf-kind">${escapeHtml(c.title || "Parlay")}</span>
      <span class="sf-tier tier-${escapeAttr(c.tier)}">${escapeHtml(c.tier_label || "")}</span>${sfMainsHTML(c.mains)}</div>${sfOutHTML(outs)}
    <div class="sf-body">
      <ol class="sf-legs">${legs.map((l, i) => `<li>
        ${sfFace(l.player, l.team, c.sport, l.headshot, 36)}
        <span class="sf-leg-what"><b>${escapeHtml(l.player || "")}</b><span>${escapeHtml(sfWhat(l))}</span>${sfNewsHTML(news[i])}</span>
        <span class="sf-leg-num">${l.odds != null ? `<span class="sf-px">${escapeHtml(sfOdds(l.odds))}</span>` : ""}${
          l.p != null ? `<span class="sf-lp">${sfPct(l.p)}</span>` : ""}</span></li>`).join("")}</ol>
    </div>
    <p class="sf-line">${c.take_words ? `Only at <b>${escapeHtml(c.take_words)}</b> or better: pass if your book pays less` : ""}${
      book ? `${c.take_words ? " · " : ""}${escapeHtml(book)}` : ""}</p>
    ${why ? `<details class="sf-why"><summary>Why these legs</summary><ul>${why}</ul></details>` : ""}
    <footer class="sf-acts">${outs.length ? "" : `<span class="sf-bet" data-sf-bet="${n}"></span>`}${
      href ? `<a class="btn ghost sf-open" href="#${escapeAttr(href)}">Full game report</a>` : ""}</footer>
  </article>`;
}

/* AN SGPX TICKET ON THE FEED (engine/simplefeed.sgpx): the parlay card's shape, its legs from different games, each
   leg saying its game; no single game report to open. */
function sfSgpxHTML(c, best) {
  const legs = c.legs || [], news = sfNews(c), outs = sfOuts(c);
  const n = _sf.bets.push({ legs, mains: c.mains || null,
    what: `${c.title} · ${legs.map((l) => `${l.player} ${sfWhat(l)}`).join(" + ")}` }) - 1;
  const why = legs.map((l) => (l.why || [])[0] ? `<li><b>${escapeHtml(l.player)}:</b> ${escapeHtml(l.why[0])}</li>` : "").join("") + sfHeldHTML(legs);
  const book = c.book_words || (c.book ? `${c.book} has every leg` : "");
  const game = (g) => { const [a, h] = String(g || "").split("@"); return a && h ? `${sfTeam(c.sport, a)} at ${sfTeam(c.sport, h)}` : ""; };
  return `<article class="sf-card sf-parlay sf-sgpx" data-sf-id="${escapeAttr(c.id || "")}">
    ${sfHeadHTML(c, c.joint, "all legs hit")}
    <div class="sf-title">${best ? `<span class="sf-best">${icon("trophy", 12)} Best ${escapeHtml(sfLabel(c.sport))} SGPX</span>` : ""}
      <span class="sf-kind">${escapeHtml(c.title || "SGPX parlay")}</span>${sfMainsHTML(c.mains)}</div>${sfOutHTML(outs)}
    <div class="sf-body">
      <ol class="sf-legs">${legs.map((l, i) => `<li>
        ${sfFace(l.player, l.team, c.sport, l.headshot, 36)}
        <span class="sf-leg-what"><b>${escapeHtml(l.player || "")}</b><span>${escapeHtml(sfWhat(l))}</span>${
          game(l.game) ? `<span class="sf-leg-game">${escapeHtml(game(l.game))}</span>` : ""}${sfNewsHTML(news[i])}</span>
        <span class="sf-leg-num">${l.odds != null ? `<span class="sf-px">${escapeHtml(sfOdds(l.odds))}</span>` : ""}${
          l.p != null ? `<span class="sf-lp">${sfPct(l.p)}</span>` : ""}</span></li>`).join("")}</ol>
    </div>
    <p class="sf-line">${c.take_words ? `Only at <b>${escapeHtml(c.take_words)}</b> or better: pass if your book pays less` : ""}${
      book ? `${c.take_words ? " · " : ""}${escapeHtml(book)}` : ""}</p>
    ${why ? `<details class="sf-why"><summary>Why these legs</summary><ul>${why}</ul></details>` : ""}
    ${outs.length ? "" : `<footer class="sf-acts"><span class="sf-bet" data-sf-bet="${n}"></span></footer>`}
  </article>`;
}

function sfPickHTML(c, best) {
  const href = sfGamePath(c);
  const bet = typeof betItHTML === "function" ? betItHTML({ ...c, model_prob: c.p }, "sf-betit") : "";
  const price = [sfOdds(c.odds), c.book].filter(Boolean).join(" · ");
  const why = (c.why || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("");
  return `<article class="sf-card sf-pick tier-${escapeAttr(c.tier)}" data-sf-id="${escapeAttr(c.id || "")}">
    ${sfHeadHTML(c, c.p, "our chance")}
    <div class="sf-title">${best ? `<span class="sf-best">${icon("star", 12)} Best ${escapeHtml(sfLabel(c.sport))} pick</span>` : ""}
      <span class="sf-kind">${escapeHtml(c.lane === "td" ? "Scorer" : c.kind === "game" ? "Game line"
        : c.kind === "overunder" ? "Over/Under" : "Player prop")}</span>
      <span class="sf-tier tier-${escapeAttr(c.tier)}">${escapeHtml(c.tier_label || "")}</span></div>
    <div class="sf-body sf-pick-body">
      ${c.kind === "game" ? "" : sfFace(c.player, c.team, c.sport, c.headshot, 56)}
      <span class="sf-pick-what"><b>${escapeHtml(c.kind === "game" ? (c.pick_label || c.player || "") : (c.player || ""))}</b>
        <span>${escapeHtml(c.kind === "game" ? (c.market_label || "") : sfWhat(c))}</span>
        ${price ? `<span class="sf-px-line">${escapeHtml(price)}</span>` : ""}</span>
    </div>
    ${why ? `<details class="sf-why"><summary>Why</summary><ul>${why}</ul></details>` : ""}
    <footer class="sf-acts">${bet}${href ? `<a class="btn ghost sf-open" href="#${escapeAttr(href)}">Full game report</a>` : ""}</footer>
  </article>`;
}

function sfCardHTML(x) {
  return x.c.kind === "parlay" ? (x.c.type === "sgpx" ? sfSgpxHTML(x.c, x.best) : sfParlayHTML(x.c, x.best))
    : sfPickHTML(x.c, x.best);
}

/* EVERY LEAGUE'S PICK OF THE DAY, the feed's first cards (day_top_pick.json, free since 2026-10-30).

   16 December 2026, the owner: "I want to make sure that we can have more than one pick of the day, as in like if
   we make a pick of the day for NBA and there's also NFL games on that day, there can be a pick of the day for NFL
   as well. I don't want to limit to just one pick of the day." The engine names one a league (engine/potd.build)
   and the file carries every league's card (`leagues`), but this feed drew the day's one Top Pick and none of the
   others. Now every league whose card is a bet today has its card here: the Top Pick first and named so, then the
   rest in the order the cross-league ranking left them (`runners_up`), then the leagues' own order.

   AND THE DAY'S PICK STAYS ON THE FEED ALL DAY ("once we make that selection for the pick of the day, it needs to
   stay like that"). Until then a card whose game had started left the feed. Now it stays: once the game starts,
   Bet it gives way to the game's state (app.js potdInPlayHTML: in progress, with the score where the feed has it,
   or final), and once graded the card says how it went. */
const SF_POTD_RESULT = { won: "Won", lost: "Lost", push: "Push" };
async function sfTopPickHTML() {
  if (typeof loadTopPickOnce !== "function") return "";
  let top = null;
  try { top = await loadTopPickOnce(); } catch (e) { top = null; }
  if (!top || typeof top !== "object") return "";
  const leagues = top.leagues && typeof top.leagues === "object" ? top.leagues : {};
  const isBet = (c) => {
    const p = (c || {}).pick, call = String(((c || {}).verdict || {}).call || "bet");
    return !!(c && !c.off_day && p && typeof p === "object" && !String(p.below_bar || "").trim() && call === "bet");
  };
  const lead = top.pick && !top.pick.below_bar ? String(top.sport || top.pick.sport || "") : "";
  const beat = (top.runners_up || []).map((p) => p && p.sport);
  const rank = (s) => (s === lead ? -1 : beat.includes(s) ? beat.indexOf(s) : 50 + SF_LEAGUES.indexOf(s));
  const sports = Object.keys(leagues).filter((s) => isBet(leagues[s])).sort((a, b) => rank(a) - rank(b));
  // An older file with no league cards: the Top Pick alone, as the feed drew it before.
  if (!sports.length && lead) return sfPotdCardHTML(lead, { pick: top.pick, result: top.result }, true);
  return sports.map((s) => sfPotdCardHTML(s, leagues[s], s === lead)).join("");
}

/* THE DAY'S PICKS FOLLOW THEIR GAMES (30 December 2026). The feed loads no scoreboard, and a basketball pick carries no
   start of its own: the NBA's still said "Bet it" at 7:43 PM, thirty-three minutes into its game, and a feed left open
   said it all night. The scoreboards are read once the feed is drawn and again at every look (with the day's file
   ``again``, for how each pick went), and only the row under a pick is changed. */
async function sfPotdKeepUp(host, again) {
  if (typeof fetchFastLiveAll !== "function" || !host.querySelector("[data-sf-potd]")) return;
  if (again) _topPickCache = null;
  await fetchFastLiveAll().catch(() => {});
  const t = document.createElement("template"), who = (x) => x.querySelector(".sf-pick-what b").textContent;
  t.innerHTML = await sfTopPickHTML();
  t.content.querySelectorAll("[data-sf-potd]").forEach((now) => {
    const el = host.querySelector(`[data-sf-potd="${now.dataset.sfPotd}"]`);
    if (!el) return;
    if (who(el) !== who(now)) { el.replaceWith(now); return; }
    const a = el.querySelector(".sf-acts"), b = now.querySelector(".sf-acts");
    if (a.innerHTML !== b.innerHTML) a.innerHTML = b.innerHTML;
  });
}

/* Its face, as every other pick on the feed has one (29 December 2026): the player's photo, a side's mark, a total's
   league. The card's own teams first (engine/potd.team_marks): this page loads no college board. */
function sfPotdFace(pick, s, marks) {
  const m = String(pick.market || "").toLowerCase(), team = pick.team || pick.player;
  if (m === "total") return typeof leagueMark === "function" ? leagueMark(s, 56) : "";
  if (["moneyline", "spread", "team_total"].includes(m) || !pick.player) {
    return typeof teamMarkIn !== "function" ? "" : marks && marks[team] ? teamMark(team, 56, marks, s) : teamMarkIn(s, team, 56);
  }
  return sfFace(pick.player, pick.team, s, pick.headshot, 56);
}

function sfPotdCardHTML(s, card, isTop) {
  const pick = card.pick;
  const words = typeof potdBetText === "function" ? potdBetText(pick, s, card.marks || null)
    : escapeHtml(pick.player || "");
  const res = card.result && SF_POTD_RESULT[card.result.status] ? card.result : null;
  const started = !res && typeof potdStarted === "function" && potdStarted(pick, card, s);
  const u = res ? Number(res.units || 0) : 0;
  const state = res ? `<p class="potd-inplay done" role="status"><b>${SF_POTD_RESULT[res.status]}</b>${
      res.status === "push" ? "" : ` ${u >= 0 ? "+" : "−"}${Math.abs(u).toFixed(2)}u`}</p>`
    : started && typeof potdInPlayHTML === "function" ? potdInPlayHTML(pick, card, s) : "";
  const bet = res || started || typeof betItHTML !== "function" ? "" : betItHTML(pick, "sf-betit");
  const p = pick.model_prob != null ? Number(pick.model_prob) : null;
  return `<article class="sf-card sf-top" data-sf-potd="${escapeAttr(s)}">
    <header class="sf-head"><span class="sf-lg lg-${escapeAttr(s)}">${sfLogo(s) ? `<span aria-hidden="true">${sfLogo(s)}</span>` : ""}${
      escapeHtml(sfLabel(s))}</span><span class="sf-game"><b>${isTop ? "Today’s Top Pick" : "Pick of the Day"}</b><span>${
      isTop ? "The strongest pick in any league today" : `The ${escapeHtml(sfLabel(s))} pick today`}</span></span>${
      p != null && Number.isFinite(p) ? `<span class="sf-chance"><b>${sfPct(p)}</b><span>our chance</span></span>` : ""}</header>
    <div class="sf-body sf-pick-body">${sfPotdFace(pick, s, card.marks)}<span class="sf-pick-what"><b>${words}</b>${
      pick.odds != null ? `<span class="sf-px-line">${escapeHtml([sfOdds(pick.odds), pick.book].filter(Boolean).join(" · "))}</span>` : ""}</span></div>
    <footer class="sf-acts">${state}${bet}<a class="btn ghost sf-open" href="#potd">Every league’s pick</a></footer>
  </article>`;
}

function sfLockedHTML(feed) {
  const lg = (feed.leagues || []).filter((x) => x.n_parlays || x.n_picks);
  const lines = lg.map((x) => `<li><span class="sf-lg lg-${escapeAttr(x.sport)}">${sfLogo(x.sport)
    ? `<span aria-hidden="true">${sfLogo(x.sport)}</span>` : ""}${escapeHtml(x.short || sfLabel(x.sport))}</span>
      ${escapeHtml([x.n_parlays ? plural(x.n_parlays, "parlay") : "", x.n_picks ? plural(x.n_picks, "pick") : ""]
        .filter(Boolean).join(" and "))}</li>`).join("");
  return `${typeof memberLockHTML === "function" ? memberLockHTML("The feed is for members",
    "Every league’s best parlays and picks on one list, best first: each with our chance, the price, the book and why.") : ""}
    ${lines ? `<ul class="sf-locked">${lines}</ul>` : ""}`;
}

function sfChipsHTML(feed) {
  const counts = {};
  (feed.parlays || []).concat(feed.picks || []).forEach((c) => { if (!sfStarted(c)) counts[c.sport] = (counts[c.sport] || 0) + 1; });
  const leagues = SF_LEAGUES.filter((s) => counts[s]);
  if (_sf.league !== "all" && !leagues.includes(_sf.league)) _sf.league = "all";
  const all = Object.values(counts).reduce((a, b) => a + b, 0);
  const stories = [["all", "All", all], ...leagues.map((s) => [s, sfLabel(s), counts[s]])].map(([k, label, n]) =>
    `<button type="button" class="sf-story${_sf.league === k ? " on" : ""}" data-sf-league="${escapeAttr(k)}" aria-pressed="${_sf.league === k}">
      <span class="sf-ring">${k === "all" ? icon("star", 18) : sfLogo(k) ? `<span aria-hidden="true">${sfLogo(k, 26)}</span>` : escapeHtml(label)}</span>
      <span class="sf-story-t">${escapeHtml(label)}</span><span class="sf-story-n">${n}</span></button>`).join("");
  const kinds = SF_KINDS.map(([k, label]) => `<button type="button" class="sf-k${_sf.kind === k ? " on" : ""}" data-sf-kind="${k}"
      aria-pressed="${_sf.kind === k}">${escapeHtml(label)}</button>`).join("");
  return `<div class="sf-stories" role="group" aria-label="Leagues">${stories}</div>
    <div class="sf-kinds" role="group" aria-label="Kinds">${kinds}</div>`;
}

/* Each Bet it on a parlay card: the report's own button (js/report.js parlayBet), once that file is in. */
function sfFillBets(host) {
  const spans = host.querySelectorAll("[data-sf-bet]");
  if (!spans.length || typeof loadReport !== "function") return;
  loadReport().then((R) => {
    if (!R || typeof R.parlayBet !== "function") return;
    host.querySelectorAll("[data-sf-bet]").forEach((el) => {
      const b = _sf.bets[Number(el.dataset.sfBet)];
      el.outerHTML = b ? R.parlayBet(b.legs, b.what, b.mains) || "" : "";
    });
  }).catch(() => {});
}

/* The next page of cards, appended (never a redraw of the ones above it: nothing the reader is looking at moves). */
function sfMore(host) {
  const list = host.querySelector(".sf-list");
  if (!list) return;
  // The next ones still to start: the order may be from before a start (a change waiting behind the button).
  const next = [];
  while (next.length < SF_PAGE && _sf.shown < _sf.order.length) {
    const x = _sf.order[_sf.shown++];
    if (!sfStarted(x.c)) next.push(x);
  }
  list.insertAdjacentHTML("beforeend", next.map(sfCardHTML).join(""));
  sfFillBets(list);
  const end = host.querySelector(".sf-end");
  if (end) end.hidden = _sf.shown < _sf.order.length;
}

function sfWatchEnd(host) {
  if (_sf.io) { _sf.io.disconnect(); _sf.io = null; }
  const sentinel = host.querySelector(".sf-sentinel");
  if (!sentinel || typeof IntersectionObserver !== "function") return;
  _sf.io = new IntersectionObserver((entries) => {
    if (entries.some((e) => e.isIntersecting) && state.view === "simple") sfMore(host);
  }, { rootMargin: "900px 0px" });
  _sf.io.observe(sentinel);
}

function sfAge(feed) {
  const t = Date.parse((feed || {}).generated_at || "");
  if (!Number.isFinite(t) || typeof ageText !== "function") return "";
  return `Updated ${ageText(Math.max(0, (Date.now() - t) / 1000))} ago`;
}

async function sfLoad(force) {
  if (!force && _sf.data && Date.now() - _sf.at < SF_POLL_MS) return { data: _sf.data, failed: false };
  try {
    const res = await paidFetch("simple_feed.json");
    if (res.ok) {
      _sf.data = await res.json();
      _sf.at = Date.now();
      return { data: _sf.data, failed: false };
    }
    return { data: _sf.data, failed: res.status !== 404, missing: res.status === 404 };
  } catch (e) {
    return { data: _sf.data, failed: true };
  }
}

async function renderSimple(opts = {}) {
  const host = document.getElementById("view-simple");
  if (!host) return;
  if (!host.querySelector(".sf")) {
    host.innerHTML = `<div class="sf"><div class="sf-intro"><h2 class="sf-h">The best right now</h2>
      <p class="sf-sub">Loading every league’s best parlays and picks…</p></div></div>`;
  }
  // The day's Top Pick beside the feed, not after it (app.js switchView asked for it as the view opened).
  const topAsk = opts.background ? null : sfTopPickHTML();
  const got = await sfLoad(!!opts.force);
  if (state.view !== "simple" && !opts.background) return;
  const feed = got.data;
  if (!feed) {
    sfDrawn();
    host.innerHTML = `<div class="sf">${got.failed && typeof outageHTML === "function"
      ? outageHTML("the feed", "simple_feed.json")
      : `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div>
          <div class="es-title">The feed is on its way</div>
          <div class="es-sub">Every league’s best parlays and picks land here as the boards build. The full site is a tap away: Advanced, at the top.</div></div>`}</div>`;
    return;
  }
  const locked = !!(feed.locked && (feed.locked.parlays || feed.locked.picks));
  const order = locked ? [] : sfOrder(feed, _sf.league, _sf.kind);
  const sig = sfSig(order, feed, locked);
  if (opts.background) {
    const sub = host.querySelector(".sf-age");
    if (sub) sub.textContent = sfAge(feed);
    sfArm();
    sfPotdKeepUp(host, true);
    // THE SAME CARDS DRAW NOTHING: the file is rewritten every cycle, but a redraw is only for a change a reader
    // can see (a card in or out, a price or a chance moved).
    if (sig === _sf.seen) return;
    // AND NEVER UNDER A READER'S THUMB (Ethan: "scrolling up and down on certain pages looks very glitchy"). Scrolled
    // into the feed, the change waits behind a button at the top, as a feed app's new posts do; back at the top,
    // the next refresh draws it.
    const pill = host.querySelector(".sf-new");
    if (pill && window.scrollY > SF_HOLD_Y) { pill.hidden = false; sfNoBets(host); return; }
  }
  _sf.order = order;
  _sf.bets = [];
  _sf.seen = sig;
  const top = await (topAsk || sfTopPickHTML());
  const first = _sf.order.slice(0, Math.max(SF_PAGE, opts.keep ? _sf.shown : 0));
  _sf.shown = first.length;
  const empty = !locked && !_sf.order.length;
  host.innerHTML = `<div class="sf">
    <div class="sf-new-wrap"><button type="button" class="sf-new" data-sf-new hidden><span aria-hidden="true">↑</span> New picks and parlays</button></div>
    <div class="sf-intro"><p class="sf-eyebrow">Qellys Book · Simplified View</p><h2 class="sf-h">The best right now</h2>
      <p class="sf-sub">Every league’s best parlays and picks, best first. <span class="sf-age">${escapeHtml(sfAge(feed))}</span></p></div>
    ${locked ? "" : sfChipsHTML(feed)}
    <div class="sf-list">${top}${locked ? sfLockedHTML(feed) : first.map(sfCardHTML).join("")}</div>
    ${empty ? `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div>
      <div class="es-title">Nothing still to play right now</div>
      <div class="es-sub">${escapeHtml(sfNextWords(feed))}</div></div>` : ""}
    <div class="sf-sentinel" aria-hidden="true"></div>
    <p class="sf-end set-note" ${_sf.shown < _sf.order.length ? "hidden" : ""}>${_sf.order.length
      ? "That’s the whole feed for now. It refreshes as the boards build and the next games’ parlays post." : ""}</p>
  </div>`;
  sfFillBets(host);
  sfWatchEnd(host);
  sfNewsWatch();
  sfArm();
  sfDrawn();
  sfPotdKeepUp(host);
}

/* The injury report's news on the parlays drawn, looked at again every two minutes (js/report.js newsWatch). */
function sfNewsWatch() {
  if (!((_sf.data || {}).parlays || []).length || typeof loadReport !== "function") return;
  const drawn = sfNewsKey();
  loadReport().then((R) => { if (R && R.newsWatch) R.newsWatch("simple", drawn, sfNewsKey, () => renderSimple({ background: true, keep: true })); })
    .catch(() => {});
}

/* The feed is on screen: the league's board, held behind it at start (app.js boardAfterFeed), may load now. */
function sfDrawn() {
  try { window.dispatchEvent(new Event("qb:simple-drawn")); } catch (e) { /* an old browser: its timer lets it go */ }
}

/* An empty feed says when the next one fills it: the next game anywhere, and the next parlays to post. */
function sfNextWords(feed) {
  const next = (feed.leagues || []).map((x) => Date.parse(x.next_game || "")).filter(Number.isFinite).sort((a, b) => a - b)[0];
  const post = (feed.leagues || []).map((x) => Date.parse(x.next_post || "")).filter(Number.isFinite).sort((a, b) => a - b)[0];
  const at = (t) => (typeof whenLabel === "function" ? whenLabel("", new Date(t).toISOString()) : new Date(t).toLocaleString());
  return [next ? `The next game starts ${at(next)}.` : "", post ? `The next parlays post ${at(post)}.` : "",
          "Picks and parlays land here as each league’s board builds."].filter(Boolean).join(" ");
}

/* A card that stays under a reader's thumb past its start offers no bet any more (24 December 2026; the owner: "those
   parlays are still showing as able too bet"), nor does one with a man ruled out: its button goes, the card where it is. */
function sfNoBets(host) {
  const gone = new Map(_sf.order.map((x) => [String(x.c.id || ""), sfStarted(x.c) ? "Its game has started: no longer up to bet"
    : sfOuts(x.c).length ? `${sfOuts(x.c)[0].player} is out: don’t bet this one as written` : ""]).filter(([, why]) => why));
  host.querySelectorAll("[data-sf-id]").forEach((el) => {
    if (!gone.has(el.dataset.sfId) || el.dataset.sfOff) return;
    el.dataset.sfOff = "1";
    const acts = el.querySelector(".sf-acts");
    if (!acts) return;
    // The row keeps its height: what the reader is looking at does not move.
    acts.style.minHeight = `${acts.offsetHeight}px`;
    [...acts.children].forEach((b) => { if (!b.classList.contains("sf-open")) b.remove(); });
    acts.insertAdjacentHTML("afterbegin", `<span class="sf-line">${escapeHtml(gone.get(el.dataset.sfId))}</span>`);
  });
}

/* Looked at again every SF_POLL_MS, and as the next card on the page starts. */
function sfArm() {
  clearTimeout(_sf.timer);
  const next = Math.min(..._sf.order.map((x) => Date.parse(x.c.starts_at || "")).filter((t) => t > Date.now()));
  _sf.timer = setTimeout(async () => {
    _sf.timer = null;
    if (state.view !== "simple") return;
    if (document.hidden) { sfArm(); return; }
    await sfLoad(true);
    if (state.view === "simple") renderSimple({ background: true, keep: true });
  }, Math.min(SF_POLL_MS, next - Date.now() + 500));
}

/* Back to the page after a start it slept through: the started cards lose their Bet it at once, then the usual look. */
function sfBack() {
  const host = document.getElementById("view-simple");
  if (document.hidden || state.view !== "simple" || !host || !_sf.data) return;
  sfNoBets(host);
  renderSimple({ background: true, keep: true });
}
document.addEventListener("visibilitychange", sfBack);
window.addEventListener("pageshow", (e) => { if (e.persisted) sfBack(); });

document.addEventListener("click", (e) => {
  const t = e.target;
  if (!t || !t.closest) return;
  const lg = t.closest("[data-sf-league]");
  if (lg) {
    _sf.league = lg.dataset.sfLeague || "all";
    _sf.shown = SF_PAGE;
    renderSimple();
    return;
  }
  const k = t.closest("[data-sf-kind]");
  if (k) {
    _sf.kind = k.dataset.sfKind || "all";
    _sf.shown = SF_PAGE;
    renderSimple();
    return;
  }
  if (t.closest("[data-sf-new]")) {
    // "instant", not "auto": the sheet scrolls the page smoothly, and the feed is redrawn at once.
    _sf.shown = SF_PAGE;
    window.scrollTo({ top: 0, behavior: "instant" });
    renderSimple();
  }
});

window.renderSimple = renderSimple;
