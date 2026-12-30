/* BEST PARLAYS — every parlay the game reports posted, ranked best to worst
   (js/bestparlays.js, loaded the first time its page opens).

   Ethan, 2026-11-21: "Add a feature where it takes the best two leg and three
   leg parlays for each sport and ranks them like how we rank the most likely
   picks for the best parlays to the worst parlays to pick. I want that on a
   separate page and I want player prop parlays and touchdown parlays to have
   their own separate sections for users to scroll through and look through".

   The ranking is the engine's (engine/gameparlays.rank_parlays, the board's
   `game_parlays.ranked`), made the way the Most Likely board ranks a pick:
   each ticket's checks, a tier from how they agree (Top parlays, Strong,
   Worth a look), then our chance inside the tier (a football scorer pair's
   research first). This page draws it for the league on the sport row: a
   section for the player-prop parlays, the two-leg and the three-leg ones
   each ranked on their own, and a section for the scorer pairs (football's
   touchdown pairs, hockey's goal scorers). Each ticket is a card: its place,
   its game, its legs with their prices and our chance of each, our chance of
   the whole ticket, its class, the one book that has it whole, the price to
   take it at, and what keeps it out of the tier above; the card opens its
   game and the report, and its Bet it button puts the ticket on a book's
   slip (js/report.js parlayBet, the button every report parlay wears: Ethan,
   2026-11-15, "add bet it buttons that adds the whole parlay too your sports
   book. Both td parlays and player prop parlays"). A game already under way leaves the list (this page is
   for picking). Members only, as the reports' parlays are. */

const BP_TIERS = [["top", "Top parlays", "Every check agrees."],
                  ["strong", "Strong", "All but one check agrees."],
                  ["look", "Worth a look", "Two checks or more are against it."]];
const BP_TIER_WORD = { top: "Top parlay", strong: "Strong", look: "Worth a look" };
//: What each check against a ticket says (engine/gameparlays.RANK_AGAINST, the same keys).
const BP_AGAINST = {
  class: "a long shot by the classes (under 25% together)",
  class2: "not Safe or Balanced (every leg 60%+ and 36%+ together)",
  book: "no one book has every leg at its number",
  own: "a leg is one of the game’s other props, not a report pick",
  price: "a book’s same-game price likely pays less than it needs",
  together: "it needs the game to go another way from this game’s other tickets",
  rule: "a scorer is under our touchdown rule (40%)",
  floor: "under the pair’s bar together",
  stand_in: "a stand-in scorer fills a place",
};
const BP_CLASS = { safe: "Safe", balanced: "Balanced", pop: "Pop", long: "Long shot" };
const BP_SCORE = { anytime_td: "to score a touchdown", anytime_goal: "to score a goal", goals: "to score a goal",
                   first_td: "to score the first touchdown" };
//: Cards a tier shows before "Show all".
const BP_PAGE = 20;
let _bpSize = "twos", _bpTier = { props: "all", scorers: "all" };
const _bpAll = new Set();
//: Each drawn card's ticket for its Bet it button, by the slot's number (filled once js/report.js is in).
let _bpBet = [];

const bpPct = (x) => `${Math.round(100 * Number(x || 0))}%`;
const bpOdds = (o) => { const n = Number(o); return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : `${MINUS}${Math.abs(n)}`) : ""; };
/* A POSTED LEG AT THE BOOK'S PRICE NOW (16 December 2026; the owner: "We will take the picks at the price we get them
   then never remove the picks and just update the prices for the user"). A posted ticket is held as it posted while
   the books move, so its legs read one price and the book another. The engine writes each leg's best price in the
   latest pull at its own number and side (engine/gameparlays.price_legs: now_odds, now_book), and that is the price
   shown, the one it went up at beside it; where the books have moved off its number, the leg says so under it and
   keeps its own price. */
function bpLegPriceHTML(l) {
  const was = [bpOdds(l.odds), l.book || ""].filter(Boolean).join(" ");
  if (l.now_listed !== true || l.now_odds == null) return `<span class="bp-leg-price">${escapeHtml(was)}</span>`;
  const now = [bpOdds(l.now_odds), l.now_book || ""].filter(Boolean).join(" ");
  return `<span class="bp-leg-price">${escapeHtml(now)}${was && was !== now
    ? `<small class="bp-leg-was">posted ${escapeHtml(was)}</small>` : ""}</span>`;
}
function bpLegGoneHTML(l) {
  if (l.now_listed !== false) return "";
  // A scorer carries no number of his own (engine/gameparlays._SCORE_WORDS): "it".
  const line = l.line == null || l.line === "" || ["anytime_td", "anytime_goal", "goals"].includes(String(l.market || ""))
    ? " it" : ` ${Number(l.line)}`;
  const near = Array.isArray(l.now_near) && l.now_near.length === 3
    ? ` (the nearest number a book has is ${Number(l.now_near[0])}, ${l.now_near[1]} ${bpOdds(l.now_near[2])})` : "";
  return `<span class="bp-leg-gone">No book in our latest pull lists${escapeHtml(line)} now${escapeHtml(near)}</span>`;
}
//: A leg as [who, what]: "Malik Nabers", "over 4.5 receptions" (or "to score a touchdown").
function bpLegParts(l) {
  const m = String(l.market || "");
  const down = ["UNDER", "NO"].includes(String(l.side || "").toUpperCase());
  const num = (x) => { const v = Number(x); return Number.isInteger(v) ? String(v) : v.toFixed(1); };
  // a line past one says its number: "to score 2+ goals", "under 1.5 goals" (js/report.js scoreWords)
  const many = BP_SCORE[m] && m !== "first_td" && l.line != null && l.line !== "" && Number(l.line) > 0.5;
  const unit = m === "anytime_td" ? "touchdowns" : "goals";
  const what = many ? (down ? `under ${num(l.line)} ${unit}` : `to score ${Math.floor(Number(l.line)) + 1}+ ${unit}`)
    : BP_SCORE[m] ? `${down ? "not " : ""}${BP_SCORE[m]}`
    : `${down ? "under" : "over"}${l.line == null ? "" : ` ${num(l.line)}`} ${String(l.market_label || marketWord(m)).toLowerCase()}`;
  return [String(l.player || ""), what];
}
const bpLegWords = (l) => { const [who, what] = bpLegParts(l); return `<b>${escapeHtml(who)}</b> ${escapeHtml(what)}`; };
const bpLegText = (l) => bpLegParts(l).join(" ");
//: The scorer pairs in this league: the section's name, one pair's name and the tab's line
//: (football's touchdown pairs, hockey's goal scorers).
function bpPairWords(sport) {
  return ["nfl", "cfb"].includes(sport) ? ["Touchdown parlays", "touchdown pair", "Two players, each to score a touchdown"]
    : sport === "nhl" ? ["Goal-scorer parlays", "goal-scorer pair", "Two players, each to score a goal"]
    : ["Scorer parlays", "scorer pair", "Two players, each to score"];
}
//: A ranked ticket's game among the board's parlays: the entry the ranking names (`gi`), else the first
//: with its clubs; and the board's game for it, by its clubs, then its date and kickoff when two games
//: share them (a doubleheader).
function bpEntry(d, e) {
  const games = ((d || {}).game_parlays || {}).games || [];
  const at = games[e.gi];
  return at && `${at.away}@${at.home}` === e.game ? at
    : games.find((x) => x && `${x.away}@${x.home}` === e.game) || null;
}
function bpGame(d, key, x) {
  const [away, home] = String(key || "").split("@");
  const same = ((d && d.games) || []).filter((g) => g && g.away === away && g.home === home);
  const day = (v) => String(v || "").slice(0, 10);
  const pick = same.length > 1 && x
    ? same.find((g) => (!x.date || day(g.date) === day(x.date)) && (!x.kickoff || g.kickoff === x.kickoff)) : null;
  return pick || same[0] || null;
}
/* A game under way or over: the board's live word on it, or its own start by the reader's clock (24 December 2026: a
   build lands up to a quarter of an hour after a tip, and until it did a started game's parlays still said "Bet it").
   The clock speaks for a day; an older board is the build's to say. */
const bpStarted = (g) => {
  const s = ((g || {}).live || {}).state;
  if (s === "live" || s === "final") return true;
  const t = g && typeof gameStartMs === "function" ? gameStartMs(g) : null;
  const ago = Number.isFinite(t) ? Date.now() - t : -1;
  // …and past its printed start it stays while a fresh scoreboard says the ball is not up (app.js gameKickedOff).
  return ago >= 0 && ago < 864e5 && (typeof gameKickedOff !== "function" || gameKickedOff(g));
};

// WHEN THE NEXT GAME'S PARLAYS POST, in the reader's zone (step ABF): its clock, and its day as well when that
// is not today there, so a Saturday evening's "next at 11:45 AM" reads as Sunday's.
function bpNextWhen(t) {
  if (!Number.isFinite(t) || typeof tzTime !== "function") return "";
  try {
    const o = typeof tzOpts === "function" ? tzOpts({ year: "numeric", month: "2-digit", day: "2-digit" })
      : { year: "numeric", month: "2-digit", day: "2-digit" };
    const day = (x) => new Intl.DateTimeFormat("en-CA", o).format(new Date(x));
    if (day(t) !== day(Date.now()) && typeof whenLabel === "function") return whenLabel("", new Date(t).toISOString());
  } catch (e) { /* the clock alone */ }
  return tzTime(new Date(t));
}

/* NEWS ON ITS MEN (js/report.js legNews; 29 December 2026): what the injury report has said since the ticket went up, under
   the leg it is about. One with a man ruled out has no Bet it and goes under the others. A leg whose game is under way is
   the live read's. */
function bpNews(d, t, game, since) {
  const R = window.QBReport;
  return (t.legs || []).map((l) => {
    const key = l.sgpx_game || game;
    return R && R.legNews && !bpStarted(bpGame(d, key)) ? R.legNews(state.sport, key, l, since) : null;
  });
}
const bpOuts = (news) => (news || []).filter((n) => n && n.out);
const bpNewsHTML = (n) => (n ? window.QBReport.legNewsHTML(n, "bp-leg-news") : "");
/* WHO TO PUT IN FOR A MAN WHO IS OUT (29 December 2026): the ticket's own backup for each of its legs (engine/gameparlays.
   backups), the legs that share one together: [[the men, "Isaiah Likely over 2.5 receptions (−180, 64%)"]]. One who is out
   himself is not named; an SGPX ticket has none. */
function bpSpares(t, game) {
  const R = window.QBReport, by = new Map();
  (t.backups || []).filter((b) => b && b.for && b.leg).forEach((b) => {
    if (R && R.legNews && (R.legNews(state.sport, game, b.leg, "1970-01-01") || {}).out) return;
    const leg = `${bpLegText(b.leg)} (${[bpOdds(b.leg.odds), bpPct(b.leg.p)].filter(Boolean).join(", ")})`;
    by.set(leg, (by.get(leg) || []).concat(String(b.for)));
  });
  return [...by].map(([leg, who]) => [who, leg]);
}
function bpSpareLines(t, spares) {
  const all = (t.legs || []).length;
  return spares.map(([who, leg]) => `If ${who.length === all && all > 1 ? (all === 2 ? "either one" : "any of them")
    : who.length > 1 ? `${who.slice(0, -1).join(", ")} or ${who[who.length - 1]}` : who[0]} is out, put in ${leg}.`);
}
const bpOutHTML = (outs, spares) => `<p class="bp-out">${escapeHtml(window.QBReport.outWords(outs,
  ((spares || []).find(([who]) => who.some((w) => slugify(w) === slugify(outs[0].player))) || [])[1]))}</p>`;
const bpNewsKey = (d) => [...["twos", "threes", "scorers"].flatMap((k) => bpRows(d, k)), ...bpSgpxRows(d, "twos"), ...bpSgpxRows(d, "threes")]
  .flatMap((r) => r.news.filter(Boolean).map((n) => `${n.player} ${n.words}`)).sort().join();
/* The ranked tickets of one kind still to play, each with its ticket, its game and the news on its men: [{e, t, g, news}]. */
function bpRows(d, kind) {
  const ranked = (((d || {}).game_parlays || {}).ranked || {})[kind] || [];
  const out = [];
  ranked.forEach((e) => {
    const x = bpEntry(d, e);
    const t = x && (x[kind] || [])[e.i];
    const g = bpGame(d, e.game, x);
    if (!t || (t.legs || []).length < 2 || bpStarted(g)) return;
    const news = bpNews(d, t, e.game, x.posted_at);
    out.push({ e, t, g, x, news, out: bpOuts(news).length ? 1 : 0 });
  });
  return out.sort((a, b) => a.out - b.out);
}

/* FANDUEL AND DRAFTKINGS ON EVERY TICKET (8 December 2026; Ethan: "put in the corner of that bet if that's something
   that can or cannot be bet on FanDuel or can or cannot be bet on DraftKings ... so users know before they try to put
   the bet in"). In the card's corner, each main book's word (engine/gameparlays.main_books): ✓ it lists every leg at
   its number, ✗ it won't take it (two legs it refuses together, or a leg it lists at another number or not at all),
   ? not checked (a leg's price there isn't in our pull). Why, in the mark's title and, for a refusal, under the legs. */
const BP_MAIN = [["fanduel", "FanDuel"], ["draftkings", "DraftKings"]];
/* YOUR WAY AND A KINDER NUMBER, SAID ON THE CARD (9 December 2026; Ethan: "u can parlay some of the picks together
   with the 'your way' feature on FanDuel so maybe note that on the parlays that can be used with that feature").
   FanDuel's mark on a ticket its Your Way builds wears the name, and under the legs a line says how: Your Way sets
   each leg's number on its own slip, or the book takes a leg at a number of its own that wins whenever ours does
   (engine/gameparlays.main_books ``how``). A title is never seen on a phone; this line is. */
function bpMainsHTML(t) {
  const m = (t && t.mains) || {};
  const marks = BP_MAIN.filter(([k]) => m[k]).map(([k, name]) => {
    const v = m[k], ok = v.ok === true ? "yes" : v.ok === false ? "no" : "unknown";
    return `<span class="bp-mb ${ok}" title="${escapeAttr(v.why || "")}"><b aria-hidden="true">${
      ok === "yes" ? "✓" : ok === "no" ? "✗" : "?"}</b> ${name}${v.ok === true && v.how === "yourway"
      ? ` <i class="bp-yw">· Your Way</i>` : ""}<span class="sr-only">: ${escapeHtml(v.why || "")}</span></span>`;
  });
  return marks.length ? `<span class="bp-mains">${marks.join("")}</span>` : "";
}
function bpRefusedHTML(t) {
  const m = (t && t.mains) || {};
  const said = BP_MAIN.filter(([k]) => m[k] && m[k].refused).map(([k]) => m[k].why);
  return said.length ? `<p class="bp-refused">${escapeHtml(said.join(". "))}.</p>` : "";
}
function bpWayHTML(t) {
  const m = (t && t.mains) || {};
  const said = BP_MAIN.filter(([k]) => m[k] && m[k].ok === true && (m[k].how === "yourway" || m[k].how === "kinder"))
    .map(([k]) => m[k].why);
  return said.length ? `<p class="bp-way">${escapeHtml(said.join(". "))}.</p>` : "";
}
/* WHEN A PARLAY WENT UP, AND WHETHER IT IS NEW (25 December 2026; the owner: "add on the parlay page what time the parlay
   was posted and if it's new or older bc it's hard too tell if new sgpx parlays are being posted"). New for its first
   hour; the clock is the reader's. A ticket the board has no time for says nothing. */
const BP_NEW_MS = 36e5;
function bpPostedHTML(at) {
  const t = Date.parse(at || ""), ago = Date.now() - t;
  if (!Number.isFinite(t)) return "";
  const min = Math.max(0, Math.round(ago / 6e4)), hrs = Math.floor(min / 60);
  const since = min < 1 ? "just now" : min < 60 ? `${min} min ago` : hrs < 24 ? `${hrs} hr ago` : "";
  const isNew = ago < BP_NEW_MS;
  return `<p class="bp-posted${isNew ? " new" : ""}">${isNew ? "<b>New</b>" : ""}<span>Posted ${escapeHtml(bpNextWhen(t))}${
    since ? ` · ${since}` : ""}</span></p>`;
}
/* FACES, CRESTS AND A RING THAT FILLS TO THE CHANCE (28 December 2026; the owner: "The site can use better graphics").
   The cards were words alone, a page of them one grey column. Each leg opens on its player, on the club's colour, in a
   ring filled as far as our chance of the leg; the club's mark sits at the corner; the head wears the clubs' marks and
   the whole ticket in a ring of its own. Every number a ring draws is printed beside it, so all of it is hidden from a
   screen reader. A face or a mark that does not load leaves its initials on the club's colour. Written light (a disc and
   an <img>, not visuals.js's drawn helmet): a busy night's page holds hundreds of legs
   over its five lists, and this is some 900 characters where the helmet and its photo are 2,100. */
const bpRing = (p) => chanceRing(p, "bp-ring");
/* WHAT ONE MISS COSTS (js/report.js outOf, 29 December 2026): of 100 parlays like it, how many win, miss by one leg, miss
   by more. Its place is held until that file is in, so nothing under it moves. */
const bpOfHTML = (t) => {
  const x = [(t.legs || []).map((l) => l.p), t.joint], R = window.QBReport, own = R ? R.outOfHTML(R.outOf(...x)) : "";
  return R && !own ? "" : `<div class="bp-of" data-bp-of="${escapeAttr(JSON.stringify(x))}">${own}</div>`;
};
function bpDisc(cls, word, club, img) {
  return `<span class="${cls}${img && img.up ? " art-on" : ""}" data-i="${escapeAttr(word)}" style="--club:${
    escapeAttr(club.primary)};--ink:${idealText(club.primary)}">${img ? `<img alt="" ${img.attrs} data-onload="art-on" data-onerr="${
    img.miss}">` : ""}</span>`;
}
const bpLogo = (code, sport, px) => {
  const url = logoUrl(team(code, teamsForSport(sport)).id || code, sport, px);
  return url ? { attrs: `src="${escapeAttr(url)}" loading="lazy" decoding="async"`, miss: "remove" } : null;
};
//: A club's mark: its logo, its code on its colour until that lands.
const bpCrest = (code, sport, cls = "bp-crest", px = 28) =>
  bpDisc(cls, String(code || "").slice(0, 3), team(code, teamsForSport(sport)), bpLogo(code, sport, px));
function bpFaceHTML(l, sport) {
  const shot = !storeArt() && l.headshot ? facePreview(l.headshot, 34) : "";
  const img = shot ? Object.assign(faceImg(shot, l.headshot), { miss: "swapFull" }) : null;
  return `<span class="bp-pic" aria-hidden="true">${bpRing(l.p)}${
    bpDisc("bp-face", initials(l.player || l.team || ""), team(l.team, teamsForSport(sport)), img)}${
    l.team && l.player ? bpCrest(l.team, sport, "bp-club", 18) : ""}</span>`;
}
const bpCrests = (codes, sport) => {
  const own = [...new Set(codes.filter(Boolean))].slice(0, 3);
  return own.length ? `<span class="bp-crests" aria-hidden="true">${own.map((c) => bpCrest(c, sport)).join("")}</span>` : "";
};
const bpDial = (p) => `<div class="bp-p"><span class="bp-dial">${bpRing(p)}<b>${bpPct(p)}</b></span><span>our chance</span></div>`;
function bpCardHTML(row, n, kind, sport) {
  const { e, t, g, x, news = [] } = row, outs = bpOuts(news), spares = bpSpares(t, e.game);
  const [away, home] = e.game.split("@");
  const when = g ? whenLabel(g.date, g.kickoff) : "";
  const cls = kind !== "scorers" && t.class && BP_CLASS[t.class] ? t.class : "";
  const ob = t.one_book || {};
  const against = (e.against || []).map((k) => BP_AGAINST[k]).filter(Boolean);
  const size = kind === "twos" ? "Two-leg parlay" : kind === "threes" ? "Three-leg parlay"
    : (t.legs || []).length === 3 ? "Three-leg touchdown parlay" : bpPairWords(sport)[1].replace(/^./, (c) => c.toUpperCase());
  const research = kind === "scorers" && (t.legs || []).some((l) => l.research != null)
    ? (t.legs || []).reduce((a, l) => a + (Number(l.research) || 0), 0) : null;
  return `<article class="bp-card tier-${escapeAttr(e.tier)}">
    <div class="bp-head">
      <span class="bp-rank" aria-label="Number ${n}">${n}</span>${bpCrests([away, home], sport)}
      <div class="bp-game"><b>${escapeHtml(teamName(away))} at ${escapeHtml(teamName(home))}</b>
        <span>${escapeHtml([size, when].filter(Boolean).join(" · "))}</span></div>
      ${bpDial(t.joint)}
    </div>
    ${bpPostedHTML((x || {}).posted_at)}${outs.length ? bpOutHTML(outs, spares) : ""}
    <div class="bp-chips"><span class="bp-tier tier-${escapeAttr(e.tier)}">${escapeHtml(BP_TIER_WORD[e.tier] || "")}</span>${
      cls ? `<span class="bp-class ${escapeAttr(cls)}" title="${escapeAttr(t.class_why || "")}">${escapeHtml(BP_CLASS[cls])}</span>` : ""}${
      research != null ? `<span class="bp-research">Research ${research}</span>` : ""}${
      t.filled || t.stand_ins ? `<span class="bp-fill">A leg from beyond the report’s picks</span>` : ""}${bpMainsHTML(t)}</div>
    <ol class="bp-legs">${(t.legs || []).map((l, i) => `<li>${bpFaceHTML(l, sport)}
      <span class="bp-leg-what">${bpLegWords(l)}${bpNewsHTML(news[i])}${bpLegGoneHTML(l)}</span>
      ${bpLegPriceHTML(l)}
      <span class="bp-leg-p">${bpPct(l.p)}</span></li>`).join("")}</ol>
    ${bpOfHTML(t)}
    <p class="bp-line">${t.take_words ? `Only at <b>${escapeHtml(t.take_words)}</b> or better: pass if your book pays less` : ""}${
      t.fair_words ? `${t.take_words ? " · " : ""}fair ${escapeHtml(t.fair_words)}` : ""}</p>
    ${ob.words ? `<p class="bp-book${ob.book ? " has" : ""}">${escapeHtml(ob.words)}</p>` : bpRefusedHTML(t)}
    ${bpWayHTML(t)}
    ${outs.length ? "" : bpSaferHTML(t)}
    ${bpWhyHTML(t, spares)}
    ${against.length ? `<p class="bp-why">${e.tier === "strong" ? "One check against it" : "Against it"}: ${escapeHtml(against.join("; "))}.</p>` : ""}
    <div class="bp-acts">${outs.length ? "" : `<span class="bp-bet" data-bp-bet="${_bpBet.push({ legs: t.legs || [], mains: t.mains || null,
      what: `${size} · ${(t.legs || []).map(bpLegText).join(" + ")}` }) - 1}"></span>`}${
      g ? `<button type="button" class="btn ghost bp-open" data-gid="${escapeAttr(gameId(g))}">Open the game and its report</button>` : ""}</div>
  </article>`;
}

/* WHY THIS PARLAY, ON A TAP (28 December 2026; the owner: "you should be able to click on these parlays and when you do it
   will give you a more in depth reasoning on why the legs themselves work along side why the legs work with each other").
   All of it came with the ticket: each leg's reasons (``why``, as its report lists them), what one leg does for another
   (``links``, engine/gameparlays.pair_link), the kind of game it needs and how likely the lines make it, and what our chance
   of the whole ticket is beside the legs taken apart. A tap anywhere on the card but its own buttons opens it. */
const _bpWhyOpen = new Set();
function bpTogetherWords(t) {
  const out = (t.links || []).map((x) => String(x)).filter(Boolean);
  const games = bpLegGames(t).filter(Boolean).length, joint = Number(t.joint), alone = Number(t.independent);
  if (games > 1 && games === (t.legs || []).length) {
    out.push("Each leg is from a different game, so one going wrong does not drag the others down with it.");
  }
  if (joint > 0 && alone > 0) {
    const a = bpPct(joint), b = bpPct(alone), n = t.legs.length, all = n === 2 ? "both" : `all ${n}`;
    out.push(a === b ? `We give ${all} legs ${a} together, the same as if they had nothing to do with each other.`
      : joint > alone ? `They help each other: ${all} hit ${a} of the time by our numbers, up from ${b} if they had nothing to do with each other.`
      : `They get in each other’s way a little: ${all} hit ${a} of the time by our numbers, down from ${b} if they had nothing to do with each other.`);
  }
  if (t.script && !(t.kinds || {}).hurts) out.push(`The game it needs: ${t.script}${t.script_chance != null ? `, about ${bpPct(t.script_chance)} likely by the lines` : ""}.`);
  if (t.class_why) out.push(String(t.class_why));
  return out;
}
function bpWhyHTML(t, spares = []) {
  const list = (xs) => `<ul>${xs.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>`;
  const legs = (t.legs || []).map((l) => `<h4>${bpLegWords(l)} <span>${bpPct(l.p)}</span></h4>${
    (l.why || []).length ? list(l.why.map(String)) : `<p>Our numbers alone picked this one: no written reason came with it.</p>`}`).join("");
  // The kind of game that hurts it most, and its best one (engine/scriptodds), measured: the first thing that could go wrong.
  const hurts = (t.kinds || {}).hurts;
  const together = bpTogetherWords(t), risks = (hurts ? [`${hurts}.`] : []).concat((t.caveats || []).map(String)).filter(Boolean);
  const key = (t.legs || []).map((l) => [l.player, l.market, l.side, l.line, l.sgpx_game || ""].join("|")).join("+");
  return `<details class="bp-more-why" data-bp-why="${escapeAttr(key)}"${_bpWhyOpen.has(key) ? " open" : ""}>
    <summary>Why this parlay</summary>
    <h3>Why each leg</h3>${legs}
    ${together.length ? `<h3>Why they go together</h3>${list(together)}` : ""}
    ${risks.length ? `<h3>What could go wrong</h3>${list(risks)}` : ""}
    ${spares.length ? `<h3>If someone is out</h3>${list(bpSpareLines(t, spares))}` : ""}</details>`;
}
//: The same players at easier numbers, all at one book (29 December; engine/saferlines, js/report.js saferHTML), one line until
//: a tap opens it (app.js foldKeys keeps it open): the list ranks what we posted, and this is not posted.
function bpSaferHTML(t) {
  const s = t.safer || {}, legs = s.legs || [];
  if (!legs.length) return "";
  const odds = (w) => escapeHtml(String(w || "").replace("-", MINUS)), pays = (w) => `pays ${odds(w)}`; // the engine's words, in this page's minus sign
  const gone = legs.some((m) => m.gone);         // its line says so while it is shut, too
  return `<details class="bp-safer">
    <summary>Safer version: ${bpPct(s.joint)} to land, ${gone ? "not all listed now" : pays(s.pays_now || s.pays)}</summary>
    <ul>${legs.map((m) => `<li>${escapeHtml(m.pick || "")} <span>${m.gone ? "not listed now" : escapeHtml(bpOdds(m.now || m.odds))}</span></li>`).join("")}</ul>
    <p>The same players at easier numbers, all at ${escapeHtml(s.book || "one book")}.${s.take && !gone ? ` Take it at ${odds(s.take)} or better.` : ""}${t.naive_words
      ? ` The parlay above lands ${bpPct(t.joint)} of the time and ${pays(t.naive_words)}, its legs multiplied the same way.` : ""}</p></details>`;
}
function bpWhyBind(host) {
  host.querySelectorAll("[data-bp-why]").forEach((el) => {
    const card = el.closest(".bp-card"), key = el.dataset.bpWhy;
    const keep = () => { if (el.open) _bpWhyOpen.add(key); else _bpWhyOpen.delete(key); };
    // A card already redrawn away says nothing: its late "toggle" would write over what the new one knows.
    el.addEventListener("toggle", () => { if (el.isConnected) keep(); });
    card.addEventListener("click", (e) => {
      if (e.target.closest("button, a, summary, input, select, details, .bp-bet, .betit")) return;
      if (String(window.getSelection ? window.getSelection() : "")) return;      // words being copied
      el.open = !el.open;
      keep();                                    // at the tap: "toggle" comes later, and a redraw can land before it
    });
  });
}

/* SGPX ON THE RANKED PAGE (engine/sgpx, steps ACI and ACM; Ethan, 22 November: "make sure the spgx are layed out on
   the same page with the game report picks"): every posted SGPX ticket, a window's and the day's, as the cards
   above, each leg with its game; one book that has every leg first, then our chance.

   TWO-LEG AND THREE-LEG, EACH RANKED ON ITS OWN (step AIP; Ethan, 27 November: "It should also be ranking the best
   2 leg parlays and best 3 leg parlays. And also sgx parlays should also have 2 leg versions as well"): the SGPX
   tab has the player-prop tab's size switch, its two-leg tickets (engine/sgpx "props2", "tds2") and its
   three-leg ones each ranked best to worst. */
const BP_SGPX_KINDS = { twos: ["props2", "tds2"], threes: ["props", "tds"] };
const BP_SGPX_WORD = { props: "parlay", tds: "touchdown parlay", props2: "two-leg parlay",
                       tds2: "two-leg touchdown parlay" };
// …in its league's words: a hockey scorer ticket is a goal scorer parlay (engine/sgpx SCORER_WORDS, the entry's
// ``scorer``; every league since 8 December 2026).
function bpSgpxWord(e, k) {
  return String(BP_SGPX_WORD[k] || "parlay").replace("touchdown", (e && e.scorer) || "touchdown");
}
let _bpSgpxSize = "twos";
/* OFF THIS PAGE ONCE EVERY GAME OF IT HAS STARTED (27 December 2026; the owner: "When games are live, they should not
   show on this page unless they are parlayed with a game that is still waiting to start"). The board keeps every posted
   ticket through its games for the Live tab. From the first start (engine/sgpx ``starts_at``) no book takes it as posted,
   so it stays without its Bet it, under the ones still to bet; from the last (``leaves_at``) it goes. A board built
   before ``leaves_at``, or a ticket no build could time, is read off its own games. */
const bpGoing = (t) => !!t.begun || Date.parse(t.starts_at) <= Date.now();
const bpLegGames = (t) => [...new Set((t.legs || []).map((l) => String(l.sgpx_game || "")))];
function bpOver(d, t) {
  const last = Date.parse(t.leaves_at);
  return !!t.over || (Number.isFinite(last) ? last <= Date.now() : bpLegGames(t).every((k) => bpStarted(bpGame(d, k))));
}
/* A STARTED TICKET'S LEGS, LIVE (28 December 2026; the owner: "it should be marked red if one of the legs has lost already
   or green if one of the legs has won already and show that live line like how we do on the live page"). The Live tab's own
   read (app.js reportLiveAhead, engine/reportlive.sgpx_tickets) carries every posted SGPX leg: its number so far, what it
   needs, and its result once decided. Each leg of a ticket under way has a slot, filled from that read when it lands and
   again every BP_LIVE_MS while this page is in view, in place, so nothing on the page is drawn again under a finger. */
const BP_LIVE_MS = 15000;
let _bpLiveTimer = 0, _bpLegs = [];
function bpLiveLeg(doc, sport, l) {
  if (!doc || doc.locked) return null;
  const low = (v) => String(v || "").toLowerCase();
  const g = (((doc.leagues || []).find((x) => x.league === sport) || {}).games || []).find((x) => x.sgpx);
  // A scorer's leg is followed as over a half, whatever its row says (reportlive SCORER_MARKETS).
  return ((g && g.tickets) || []).flatMap((t) => t.legs || []).find((x) => x.game === l.sgpx_game && x.market === l.market
    && low(x.player) === low(l.player) && low(x.side) === low(l.side)
    && (Number(x.line) === Number(l.line) || Number(x.line) === 0.5)) || null;
}
const BP_LEG_MARK = { won: "Won", lost: "Lost", push: "Push" };
function bpLiveLegHTML(x) {
  if (!x) return "";
  const mark = BP_LEG_MARK[x.result], line = Number(x.line), cur = Number(x.current);
  const under = x.side === "under" || x.side === "no";
  const has = x.current == null ? "" : `<span class="bp-now">${mark ? "" : "Now "}<b>${escapeHtml(String(x.current))}</b>${
    line > 0.5 ? ` of ${escapeHtml(String(x.line))}` : ""}</span>`;
  const bar = x.current != null && line > 0 ? `<span class="bp-bar${under ? " under" : ""}" aria-hidden="true"><i style="width:${
    Math.max(0, Math.min(100, Math.round(100 * cur / line)))}%"></i></span>` : "";
  const start = x.start ? Date.parse(x.start) : NaN;
  const say = mark ? "" : x.need || x.note || (bpNextWhen(start) ? `Starts ${bpNextWhen(start)}` : "");
  return `${mark ? `<span class="bp-mark">${mark}</span>` : ""}${has}${bar}${say ? `<span class="bp-need">${escapeHtml(say)}</span>` : ""}`;
}
/* Where the ticket stands, off its legs: lost at the first that missed, else how many are in. */
function bpLiveTicket(legs) {
  const n = (r) => legs.filter((x) => x && x.result === r).length;
  if (n("lost")) return ["lost", "This parlay has lost."];
  return n("won") ? ["won", `${n("won")} of ${legs.length} legs in, still alive.`] : ["", ""];
}
/* A lost parlay goes under every other on its list (28 December 2026; the owner: "any parlays that have lost should
   always be pushed too the bottom of the list"): 1 once the live read says a leg missed. The page is drawn again the
   moment that is news (bpLive), and only then. */
const bpLost = (t) => (bpGoing(t) && _rl.doc
  && bpLiveTicket((t.legs || []).map((l) => bpLiveLeg(_rl.doc, state.sport, l)))[0] === "lost" ? 1 : 0);
const bpLostKey = (d) => ["twos", "threes"].map((k) => bpSgpxRows(d, k).filter((r) => r.lost)
  .map((r) => `${r.e.id || r.e.label}|${r.k}|${r.n}`).join()).join(";");
let _bpLostDrawn = "";
function bpLiveFill(host, doc, sport) {
  if (state.data && bpLostKey(state.data) !== _bpLostDrawn) return renderBestParlays();
  host.querySelectorAll("[data-bp-live]").forEach((el) => {
    const x = bpLiveLeg(doc, sport, _bpLegs[Number(el.dataset.bpLive)] || {}), html = bpLiveLegHTML(x);
    if (!html || el._bpHtml === html) return;
    el.innerHTML = el._bpHtml = html;
    el.parentElement.classList.remove("r-won", "r-lost");
    if (BP_LEG_MARK[x.result]) el.parentElement.classList.add(`r-${x.result}`);
  });
  host.querySelectorAll("[data-bp-stands]").forEach((el) => {
    const [cls, words] = bpLiveTicket(el.dataset.bpStands.split(",").map((i) => bpLiveLeg(doc, sport, _bpLegs[Number(i)] || {})));
    if (el.textContent === words) return;
    el.textContent = words;
    el.className = `bp-stands ${cls}`;
  });
}
async function bpLive() {
  clearTimeout(_bpLiveTimer);
  const host = document.getElementById("bestparlays-body");
  if (!host || state.view !== "bestparlays" || !_bpLegs.length || typeof reportLiveAhead !== "function") return;
  if (_rl.doc) bpLiveFill(host, _rl.doc, state.sport);
  await reportLiveAhead();
  if (_rl.doc) bpLiveFill(host, _rl.doc, state.sport);
  clearTimeout(_bpLiveTimer);
  // Another page's read still out and none in hand (reportLiveAhead steps aside for it): looked at again in a moment.
  _bpLiveTimer = setTimeout(bpLive, _rl.busy && !_rl.doc ? 1500 : BP_LIVE_MS);
}
function bpGoingHTML(d, t) {
  const up = bpLegGames(t).filter((k) => bpStarted(bpGame(d, k))).map((k) => k.replace("@", " at "));
  return `<p class="bp-going">${escapeHtml(up.length ? `${up.join(" and ")} ${up.length === 1 ? "has" : "have"}` : "A game in it has")
    } started, so it is too late to bet this one as posted.</p>`;
}
function bpSgpxRows(d, size) {
  const rows = [];
  (((d || {}).sgpx || {}).slots || []).filter((e) => e && e.posted_at).forEach((e) => (BP_SGPX_KINDS[size] || []).forEach((k) =>
    (e[k] || []).forEach((t, i) => {
      if ((t.legs || []).length < 2 || bpOver(d, t)) return;
      const news = bpNews(d, t, "", t.posted_at || e.posted_at);
      rows.push({ e, k, t, n: i + 1, going: bpGoing(t) ? 1 : 0, lost: bpLost(t), news, out: bpOuts(news).length ? 1 : 0 });
    })));
  const whole = (r) => ((r.t.one_book || {}).book ? 0 : 1);
  return rows.sort((a, b) => a.lost - b.lost || a.going - b.going || a.out - b.out || whole(a) - whole(b)
    || Number(b.t.joint) - Number(a.t.joint));
}
function bpSgpxCardHTML(row, n) {
  const { e, k, t, news = [] } = row;
  const title = `SGPX ${e.day ? "day " : ""}${bpSgpxWord(e, k)} ${row.n}`;
  // A day ticket says what it is (Ethan, 8 December: "I'm just confused on what they are"): its legs span the day's
  // start windows and it posts with the first, so a later game's legs are picked before that game posts its own.
  const sw = startWord(state.sport);
  const where = t.later ? `From ${e.label}’s later games · posted after the first ones started`
    : e.day ? `Across ${e.label}’s ${sw.replace(" ", "-")} windows · posted with the first`
    : `${sw[0].toUpperCase()}${sw.slice(1)} ${e.label}`;
  const ob = t.one_book || {};
  const going = !!row.going, outs = going ? [] : bpOuts(news);
  const at = going ? (t.legs || []).map((l) => _bpLegs.push(l) - 1) : [];
  return `<article class="bp-card">
    <div class="bp-head">
      <span class="bp-rank" aria-label="Number ${n}">${n}</span>${bpCrests((t.legs || []).map((l) => l.team), state.sport)}
      <div class="bp-game"><b>${escapeHtml(title)}</b><span>${escapeHtml(where)}</span></div>
      ${bpDial(t.joint)}
    </div>
    ${bpPostedHTML(t.posted_at || e.posted_at)}${outs.length ? bpOutHTML(outs) : ""}
    ${!going && bpMainsHTML(t) ? `<div class="bp-chips">${bpMainsHTML(t)}</div>` : ""}
    <ol class="bp-legs">${(t.legs || []).map((l, i) => `<li>${bpFaceHTML(l, state.sport)}
      <span class="bp-leg-what">${bpLegWords(l)}<span class="bp-leg-game">${escapeHtml(
        String(l.sgpx_game || "").replace("@", " at "))}${l.sgpx_early
          ? ` · ${escapeHtml(l.sgpx_early_words || "picked before its inactives")}` : ""}</span>${bpNewsHTML(news[i])}${bpLegGoneHTML(l)}</span>
      ${bpLegPriceHTML(l)}
      <span class="bp-leg-p">${bpPct(l.p)}</span>${going ? `<span class="bp-live" data-bp-live="${at[i]}"></span>` : ""}</li>`).join("")}</ol>
    ${going ? `<p class="bp-stands" data-bp-stands="${at.join(",")}"></p>${bpGoingHTML(state.data, t)}${bpWhyHTML(t)}</article>` : `${bpOfHTML(t)}<p class="bp-line">${t.take_words ? `Only at <b>${escapeHtml(t.take_words)}</b> or better: pass if your book pays less` : ""}${
      t.fair_words ? `${t.take_words ? " · " : ""}fair ${escapeHtml(t.fair_words)}` : ""}</p>
    ${ob.words ? `<p class="bp-book${ob.book ? " has" : ""}">${escapeHtml(ob.words)}</p>` : bpRefusedHTML(t)}
    ${bpWayHTML(t)}
    ${(t.caveats || []).length ? `<p class="bp-why">${escapeHtml(String(t.caveats[0]))}.</p>` : ""}
    ${bpWhyHTML(t)}
    ${outs.length ? "" : `<div class="bp-acts"><span class="bp-bet" data-bp-bet="${_bpBet.push({ legs: t.legs || [], mains: t.mains || null,
      what: `${title} · ${(t.legs || []).map(bpLegText).join(" + ")}` }) - 1}"></span></div>`}
  </article>`}`;
}

/* ONE LIST, EVERY KIND RANKED TOGETHER (step AIZ; Ethan, 29 November 2026: "1 combined best parlays list ranked every
   type together"). The first tab: the report's player-prop parlays, its scorer pairs and the SGPX tickets on one
   list, the two-leg and the three-leg tickets each ranked on their own (a two-leg ticket's chance is higher for being
   shorter, so one list of both would only sort them by size). One rule fits every kind, the SGPX list's: a ticket one
   book has whole first, then our chance of the whole ticket. The tiers are the report tickets' own (an SGPX ticket
   spans games, and the same-game checks do not apply to it), so each card keeps its kind and its tier chip. */
let _bpAllSize = "twos";
function bpAllRows(d, size) {
  const rows = [];
  const add = (type, r) => rows.push({ type, r, joint: Number(r.t.joint) || 0, whole: (r.t.one_book || {}).book ? 0 : 1 });
  bpRows(d, size).forEach((r) => add(size, r));
  bpRows(d, "scorers").forEach((r) => { if (((r.t.legs || []).length === 2) === (size === "twos")) add("scorers", r); });
  bpSgpxRows(d, size).forEach((r) => add("sgpx", r));
  return rows.sort((a, b) => (a.r.lost || 0) - (b.r.lost || 0) || (a.r.going || 0) - (b.r.going || 0) || a.r.out - b.r.out
    || a.whole - b.whole || b.joint - a.joint);
}

/* NO PLAYER TWICE (30 December 2026). The likeliest parlays lean on the same few players: from 16 November to 28 December
   a night's three likeliest two-leg parlays shared a player on 85 of 115 league nights, and on 41 of them one player's
   miss took down two or more of the three. One tap walks this list from its top and leaves out every parlay with a
   player who is on one above it. It is a way to read the list and not a better bet: over those nights the three kept
   won 163 of 345 (our chances said 154) and the three as listed 154 (said 158). Nights with none of the three: 21
   against 30. A parlay keeps its place on the whole list, and nothing is ranked again. */
let _bpOnce = false;
function bpEachOnce(rows) {
  const on = new Set();
  return rows.filter((x) => {
    const men = (x.r.t.legs || []).map((l) => slugify((l || {}).player || (l || {}).pick || "")).filter(Boolean);
    if (men.some((m) => on.has(m))) return false;
    men.forEach((m) => on.add(m));
    return true;
  });
}

/* GAME BY GAME (14 December 2026; the owner: "It feels like the game parlays are kind of in a bunch of different spots
   and it's kind of hard to find them"). The ranked tabs answer "what's best tonight"; this one answers "what do we have
   on this game": every report ticket still to play, the three-leg, the two-leg and the scorer pairs, under its game,
   the games in the order they start, each game's tickets by size (three-leg first, as its report lists them) and then
   our chance of the whole ticket. The cards are the ranked tabs' own, so each keeps its tier, its book marks and its
   Bet it button; the SGPX tickets span games and keep their own tab. */
const BP_GAME_KINDS = [["threes", 0], ["twos", 1], ["scorers", 2]];
function bpStartOf(g) {
  const k = String((g || {}).kickoff || "");
  const t = Date.parse(k.includes("T") ? k : `${String((g || {}).date || "").slice(0, 10)}T${k || "00:00"}`);
  return Number.isFinite(t) ? t : Infinity;
}
function bpGameRows(d) {
  const by = new Map();
  BP_GAME_KINDS.forEach(([kind, order]) => bpRows(d, kind).forEach((r) => {
    const key = `${r.e.game}|${(r.g && r.g.date) || ""}`;
    if (!by.has(key)) by.set(key, { game: r.e.game, g: r.g, rows: [] });
    by.get(key).rows.push({ kind, order, r });
  }));
  return [...by.values()]
    .map((x) => Object.assign(x, { rows: x.rows.sort((a, b) => a.r.out - b.r.out || a.order - b.order || (Number(b.r.t.joint) || 0) - (Number(a.r.t.joint) || 0)) }))
    .sort((a, b) => bpStartOf(a.g) - bpStartOf(b.g) || a.game.localeCompare(b.game));
}
/* HOW THE LIST IS MADE IS A FOLD (28 December 2026): on a phone of 844 px the six-line paragraph put the first
   ticket at 619; it starts at 534 now. One open or shut for every tab, kept over the page's own redraws. */
let _bpHow = false;
const bpHowHTML = (words) => `<details class="bp-how"${_bpHow ? " open" : ""}><summary>How these are built</summary>
    <p class="bp-lead">${words}</p></details>`;
/* The leg on the most of a game's parlays, and what its miss costs a reader on more than one (js/report.js sharedLegs, 29
   December 2026). Written once that file is in: this tab is never the one the page opens on. */
const bpSharedHTML = (rows) => {
  const x = rows.filter((y) => !y.r.out).map((y) => (y.r.t.legs || []).map((l) => [l.player, bpLegText(l)])), R = window.QBReport;
  const at = [x, rows.length - x.length];                     // …and how many have a man ruled out: shown last, not counted
  return x.length < 2 ? "" : `<p class="bp-shared" data-bp-shared="${escapeAttr(JSON.stringify(at))}">${R ? escapeHtml(R.sharedLegs(...at)) : ""}</p>`;
};
//: …and how the reader sees the game, a tap that lines its cards up (js/report.js seePut, 30 December 2026): the same wait.
// Each game keeps the league it was drawn for: another league can be chosen while that file is still on its way.
let _bpSee = [];
const bpSeeHTML = (x, sport) => (x.g && x.g.kinds ? `<div class="bp-see" data-bp-see="${_bpSee.push([sport, x]) - 1}"></div>` : "");
function bpSeeFill(host, R) {
  host.querySelectorAll("[data-bp-see]:empty").forEach((el) => {
    const [sport, x] = _bpSee[Number(el.dataset.bpSee)] || [];
    if (x) R.seePut(el, x.g.kinds, sport, `${sport}|${x.game}|${String(x.g.date || "").slice(0, 10)}`, x.rows.map(({ r, order }) => ({
      g: (r.out ? 9 : 0) + order, as: Math.round(100 * Number(r.t.joint || 0)), p: (r.t.kinds || {}).p, fav: (r.t.kinds || {}).fav })));
  });
}
function bpByGameHTML(d, sport) {
  const games = bpGameRows(d);
  if (!games.length) return "";
  return `${bpHowHTML(`Every game’s parlays under its game, in the order the games start: the three-leg tickets, then the two-leg, then the ${
    escapeHtml(bpPairWords(sport)[0].toLowerCase())}, each best first by our chance of the whole ticket. The same cards as the ranked tabs, with the same Bet it button.`)}
    ${games.map((x) => {
      const [away, home] = x.game.split("@");
      const name = `${teamName(away)} at ${teamName(home)}`;
      const when = x.g ? whenLabel(x.g.date, x.g.kickoff) : "";
      return `<section class="bp-game-sec" aria-label="${escapeAttr(name)}">
        <h3 class="bp-game-h">${escapeHtml(name)} <span>${escapeHtml([when, plural(x.rows.length, "parlay")].filter(Boolean).join(" · "))}</span></h3>
        ${bpSharedHTML(x.rows)}${bpSeeHTML(x, sport)}
        <div class="bp-grid">${x.rows.map((y, i) => bpCardHTML(y.r, i + 1, y.kind, sport)).join("")}</div>
      </section>`;
    }).join("")}`;
}

/* One section: its tier chips, then each tier's tickets best to worst, numbered down the whole list. */
function bpSectionHTML(rows, kind, sport, section) {
  if (!rows.length) return "";
  const tier = BP_TIERS.some(([k]) => k === _bpTier[section]) ? _bpTier[section] : "all";
  const count = (k) => rows.filter((r) => r.e.tier === k).length;
  const chips = [["all", "All", rows.length], ...BP_TIERS.map(([k, title]) => [k, title, count(k)])]
    .filter(([k, , n]) => n || k === tier)
    .map(([k, title, n]) => `<button type="button" class="bp-chip tier-${k}${k === tier ? " on" : ""}" data-bp-tier="${k}"
      data-bp-section="${section}" aria-pressed="${k === tier}">${escapeHtml(title)} <span>${n}</span></button>`).join("");
  const groups = BP_TIERS.map(([k, title, words]) => {
    const mine = rows.map((r, i) => [r, i + 1]).filter(([r]) => r.e.tier === k);
    if (!mine.length || (tier !== "all" && tier !== k)) return "";
    const key = `${section}:${kind}:${k}`;
    const shown = _bpAll.has(key) ? mine : mine.slice(0, BP_PAGE);
    return `<section class="bp-tier-sec tier-${k}" aria-label="${escapeAttr(title)}">
      <h3 class="bp-tier-h">${escapeHtml(title)} <span>${mine.length}</span></h3>
      <p class="bp-tier-words">${escapeHtml(words)}</p>
      <div class="bp-grid">${shown.map(([r, n]) => bpCardHTML(r, n, kind, sport)).join("")}</div>
      ${shown.length < mine.length ? `<button type="button" class="btn more-picks bp-more" data-bp-all="${escapeAttr(key)}">Show all ${
        mine.length}</button>` : ""}
    </section>`;
  }).join("");
  return `<div class="bp-chips-row" role="group" aria-label="Tiers">${chips}</div>${groups}`;
}

/* THE PAGE KEEPS ITS OWN CLOCK: drawn again when the next game on it starts, so its tickets go then and not at the
   next build or the next visit (js/report.js startWatch). */
function bpWatch(d, sgpx, news) {
  if (typeof loadReport !== "function") return;
  const mine = new Set(((d.game_parlays || {}).games || []).map((x) => `${x.away}@${x.home}`));
  const at = (d.games || []).filter((g) => mine.has(`${g.away}@${g.home}`)).map(gameStartMs)
    .concat(sgpx.flatMap((r) => [Date.parse(r.t.starts_at), Date.parse(r.t.leaves_at)]));
  loadReport().then((R) => {
    if (R && R.startWatch) R.startWatch("bestparlays", at, renderBestParlays);
    if (R && R.newsWatch) R.newsWatch("bestparlays", news, () => bpNewsKey(state.data), renderBestParlays);
  }).catch(() => {});
}

/* A NORMAL NIGHT, SAID BEFORE IT (30 December 2026). About 7 in 10 of our parlays lose on a normal night and this page never
   said so. Over the tabs: how many are posted for the board's next day of games, and how many of those land on a normal
   one; the Record answers in the same words once they are played. The sum and its numbers are engine/nightrange.py's,
   which says how each was measured (tests/test_a_normal_night_is_said_before_and_after.py holds the two together).
   ``tickets``: [[our chance, [[bet, our chance of it], ...]], ...]. */
const BP_NIGHT = { tenth: 1.2816, wider: 1.2, range: 20, least: 5 };
function bpNightSpan(tickets) {
  const c = tickets.map((t) => t[0]), n = c.length, on = new Map(), both = new Map(), add = (list) => list.reduce((s, x) => s + x, 0);
  tickets.forEach(([chance, bets], i) => new Map(bets).forEach((p, bet, mine) => {
    if (!on.has(bet)) on.set(bet, []);
    on.get(bet).push([i, Number(p) || chance ** (1 / mine.size)]);
  }));
  on.forEach((held) => {                                                  // each pair of parlays, and every bet they share
    const p = add(held.map((x) => x[1])) / held.length;
    held.forEach(([a], i) => held.slice(i + 1).forEach(([b]) => both.set(`${a} ${b}`, (both.get(`${a} ${b}`) || 1) * p)));
  });
  let spread = add(c.map((x) => x * (1 - x)));
  both.forEach((p, pair) => { const [a, b] = pair.split(" ").map((i) => c[i]); spread += 2 * (Math.min(a * b / p, a, b) - a * b); });
  const said = add(c), half = BP_NIGHT.tenth * BP_NIGHT.wider * Math.sqrt(spread);
  return n < BP_NIGHT.range ? { n, said } : { n, said, lo: Math.max(0, Math.round(said - half)), hi: Math.min(n, Math.round(said + half)) };
}
/* Every posted parlay with its game day (an SGPX parlay's is its last game's) and first start, each once however many lists
   hold it, by its bets as the journal knows one (engine/parlayledger.legs_key). One whose game is on still counts. */
function bpNightRows(d) {
  const rows = new Map(), day = (v) => String(v || "").slice(0, 10), add = (t, on, at) => {
    const bets = (t.legs || []).map((l) => [[String(l.player || "").trim().toLowerCase(), l.market, String(l.side || "").toUpperCase(),
      Number(l.line) || 0].join("|"), l.p]);
    if (bets.length > 1 && on) rows.set(`${on} ${bets.map((b) => b[0]).sort().join("::")}`, { on, at, ticket: [Number(t.joint) || 0, bets] });
  };
  const posted = (list) => (list || []).filter((x) => x && x.posted_at);
  posted((d.game_parlays || {}).games).forEach((x) => BP_GAME_KINDS.forEach(([k]) =>
    (x[k] || []).forEach((t) => add(t, day(x.date), gameStartMs(x)))));
  posted((d.sgpx || {}).slots).forEach((e) => Object.values(BP_SGPX_KINDS).flat().forEach((k) =>
    (e[k] || []).forEach((t) => add(t, (t.legs || []).map((l) => day(l.game_date)).sort().pop(), Date.parse(t.starts_at)))));
  return [...rows.values()];
}
function bpNightHTML(d) {
  const today = etToday(), all = bpNightRows(d), on = all.map((r) => r.on).filter((x) => x >= today).sort()[0];
  const mine = all.filter((r) => r.on === on), n = mine.length;
  if (n < BP_NIGHT.least || mine.some((r) => !r.ticket[0])) return "";
  const s = bpNightSpan(mine.map((r) => r.ticket)), said = Math.round(s.said);
  if (!said) return "";
  // Tonight's where every game of theirs starts from 5 PM in the East; an afternoon's are today's; a later day has its name.
  const late = on === today && mine.every((r) => r.at >= etInstant(on, "17:00")), night = late ? "night" : "day";
  const when = late ? "tonight" : on === today ? "today" : new Date(`${on}T12:00`).toLocaleDateString(undefined, { weekday: "long" });
  return `<p class="bp-lead bp-night">We have posted ${n} ${escapeHtml(sportLabel(state.sport).replace(/^the /, ""))} parlays for ${escapeHtml(when)}. On a normal ${
    night} <b>${s.hi == null ? `about ${said}` : `${s.lo} to ${s.hi}`}</b> of them ${s.hi == null && said === 1 ? "lands" : "land"}.${
    s.hi < n / 2 ? ` Most lose, on good ${night}s too.` : ""}</p>`;
}

async function renderBestParlays() {
  const host = document.getElementById("bestparlays-body");
  if (!host) return;
  const d = state.data;
  if (!d) return;
  const sport = state.sport, news = bpNewsKey(d);
  const sub = document.getElementById("bestparlays-sub");
  _bpBet = [];
  _bpSee = [];
  _bpLegs = [];
  _bpLostDrawn = bpLostKey(d);
  if (d.locked && d.locked.game_parlays) {
    host.innerHTML = memberLockHTML("The best parlays are for members", "Every parlay our game reports posted, and the SGPX "
      + "tickets that join the best picks across games, ranked best to worst, with its legs, our chance and the one book that "
      + "has it whole. How the reports’ parlays and the SGPX have done is free, on the Record page.");
    return;
  }
  const ranked = (d.game_parlays || {}).ranked;
  if (d.unread) { host.innerHTML = outageHTML("the parlays", sport); return; }      // no copy of the board answered
  if (!ranked) {
    host.innerHTML = `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div>
      <div class="es-title">No parlays ranked on this board yet</div>
      <div class="es-sub">Every game report’s parlays land here, ranked best to worst, as the board builds them.</div></div>`;
    return;
  }
  const twos = bpRows(d, "twos"), threes = bpRows(d, "threes"), pairs = bpRows(d, "scorers");
  const size = _bpSize === "threes" || !twos.length ? (threes.length ? "threes" : "twos") : "twos";
  const [pairTitle, , pairHint] = bpPairWords(sport);
  const football = ["nfl", "cfb"].includes(sport);
  const sizeChips = [["twos", "Two-leg", twos.length], ["threes", "Three-leg", threes.length]].filter(([, , n]) => n)
    .map(([k, label, n]) => `<button type="button" class="bp-size${k === size ? " on" : ""}" data-bp-size="${k}" aria-pressed="${k === size}">${
      escapeHtml(label)} <span>${n}</span></button>`).join("");
  const props = twos.length || threes.length
    ? `<div class="bp-size-row" role="group" aria-label="Parlay size">${sizeChips}</div>
       ${bpHowHTML(`Tier first, as on Most Likely, then our chance of the whole ticket. The checks: its class, one book has every leg, every leg is the report’s pick, the price can pay it, and it needs the same game as the other tickets. Once a game’s tickets post, they stay as posted until it starts, and the Record counts them as posted.`)}
       ${bpSectionHTML(size === "twos" ? twos : threes, size, sport, "props")}`
    : "";
  const scorers = pairs.length
    ? `<p class="bp-lead">Tier first, then ${
        football ? "our research on the two scorers, then " : ""}our chance both score. The checks: ${
        football ? "each scorer at our 40% touchdown rule" : "the pair clears our bar together"}, no stand-in, and it needs the same game as the other tickets.</p>
       ${bpSectionHTML(pairs, "scorers", sport, "scorers")}`
    : "";
  const left = ranked.left_off || {};
  const started = (d.games || []).filter(bpStarted).length;
  // THE POST TIME (engine/gameparlays.hold_until_post, step ABD): a game's parlays post once, shortly before
  // it starts, from the newest news and lines, and never change; until then it is not listed, and the page
  // says when the next one posts.
  const nextAt = ranked.next_post ? Date.parse(ranked.next_post) : NaN;
  const waiting = left.waiting ? `${left.waiting === 1 ? "1 game’s" : `${left.waiting} games’`} parlays post later, about ${
    Number(ranked.post_lead) || 90} minutes before each starts, once the news is in${
    bpNextWhen(nextAt) ? ` (the next at ${bpNextWhen(nextAt)})` : ""}` : "";
  const sgPosted = ((d.sgpx || {}).slots || []).filter((e) => e && e.posted_at)
    .reduce((n, e) => n + ["props", "props2", "tds", "tds2"].reduce((m, k) => m + (e[k] || []).length, 0), 0);
  // When the next ones post from the later games (engine/sgpx `later_tickets`).
  const sgNext = (((d.sgpx || {}).slots || []).find((e) => e && e.next_note) || {}).next_note || "";
  const sgGone = sgPosted - bpSgpxRows(d, "twos").length - bpSgpxRows(d, "threes").length;
  const foot = [waiting, started ? `${plural(started, "game")} already under way ${started === 1 ? "is" : "are"} not listed` : "",
                sgGone > 0 ? `${plural(sgGone, "SGPX ticket")} whose games have all started ${sgGone === 1 ? "is" : "are"} on the Live tab, then the Record` : "",
                left.gone ? `${plural(left.gone, "ticket")} with a leg no book lists now ${left.gone === 1 ? "is" : "are"} left off` : ""]
    .filter(Boolean).join(" · ");
  if (sub) sub.textContent = "— every report parlay, ranked best to worst";
  // The SGPX tickets, two-leg and three-leg each ranked on its own, behind the same switch as the props (step AIP).
  const sg2 = bpSgpxRows(d, "twos"), sg3 = bpSgpxRows(d, "threes");
  const sgSize = _bpSgpxSize === "threes" || !sg2.length ? (sg3.length ? "threes" : "twos") : "twos";
  const sg = sgSize === "twos" ? sg2 : sg3;
  bpWatch(d, sg2.concat(sg3), news);
  const sgChips = [["twos", "Two-leg", sg2.length], ["threes", "Three-leg", sg3.length]].filter(([, , n]) => n)
    .map(([k, label, n]) => `<button type="button" class="bp-size${k === sgSize ? " on" : ""}" data-bp-sgpx-size="${k}" aria-pressed="${
      k === sgSize}">${escapeHtml(label)} <span>${n}</span></button>`).join("");
  const sgpx = sg.length
    ? `<div class="bp-size-row" role="group" aria-label="SGPX parlay size">${sgChips}</div>
       ${bpHowHTML(`Our strongest picks from different games, combined, the two-leg and the three-leg tickets each ranked on their own: a ${startWord(state.sport).replace(" ", "-")} window’s tickets post once its games have posted their picks, the day’s with its first games and again from the later ones as games start. One book that has every leg first, then our chance of the whole ticket.`)}
       <div class="bp-grid">${sg.map((r, i) => bpSgpxCardHTML(r, i + 1)).join("")}</div>`
    : sgGone > 0
    ? `<p class="bp-lead">Every SGPX parlay posted so far has had all its games start, so there is none to bet now. The Live tab follows them through their games; the Record has them after.${
      sgNext ? ` ${escapeHtml(sgNext)}.` : ""}</p>`
    : "";
  const al2 = bpAllRows(d, "twos"), al3 = bpAllRows(d, "threes");
  const alSize = _bpAllSize === "threes" || !al2.length ? (al3.length ? "threes" : "twos") : "twos";
  const alFull = alSize === "twos" ? al2 : al3;
  alFull.forEach((x, i) => { x.place = i + 1; });
  const alOnce = bpEachOnce(alFull), once = _bpOnce && alOnce.length < alFull.length;
  const al = once ? alOnce : alFull;
  const alKey = `all:${alSize}${once ? ":once" : ""}`;
  const alShown = _bpAll.has(alKey) ? al : al.slice(0, BP_PAGE);
  const alChips = [["twos", "Two-leg", al2.length], ["threes", "Three-leg", al3.length]].filter(([, , n]) => n)
    .map(([k, label, n]) => `<button type="button" class="bp-size${k === alSize ? " on" : ""}" data-bp-all-size="${k}" aria-pressed="${
      k === alSize}">${escapeHtml(label)} <span>${n}</span></button>`).join("");
  // The kinds this board has, named as their tabs are: "the reports’ player-prop parlays, touchdown parlays and SGPX".
  const kinds = [[["twos", "threes"], "the reports’ player-prop parlays"], [["scorers"], pairTitle.toLowerCase()],
                 [["sgpx"], "the SGPX tickets (our strongest picks from different games, combined)"]].filter(([ts]) => al2.concat(al3).some((x) => ts.includes(x.type))).map(([, w]) => w);
  const kindWords = kinds.length > 1 ? `${kinds.slice(0, -1).join(", ")} and ${kinds[kinds.length - 1]}` : kinds[0] || "";
  const all = al.length
    ? `<div class="bp-top"><div class="bp-size-row" role="group" aria-label="Parlay size, every kind">${alChips}</div>${
        alOnce.length < alFull.length ? `<button type="button" class="bp-size bp-once${once ? " on" : ""}" data-bp-once="1" aria-pressed="${once}">No player twice</button>` : ""}
       ${bpHowHTML(`Every kind on one list: ${escapeHtml(kindWords)}, the two-leg and the three-leg tickets each ranked on their own. A ticket one book has whole first, then our chance of the whole ticket; each card says its kind, and a report ticket its tier. Once a game’s tickets post, they stay as posted until it starts. No player twice leaves out every parlay with a player who is on one above it: from November 16 to December 28 one player’s miss took down two or more of a night’s three likeliest two-leg parlays on 41 of 115 nights.`)}</div>
       ${once ? `<p class="bp-lead bp-once-say" role="status">${al.length} of ${alFull.length} parlays, best first. No player is on two of these, so one player’s bad game can lose you only one.</p>` : ""}
       <div class="bp-grid">${alShown.map((x) => x.type === "sgpx" ? bpSgpxCardHTML(x.r, x.place) : bpCardHTML(x.r, x.place, x.type, sport)).join("")}</div>
       ${alShown.length < al.length ? `<button type="button" class="btn more-picks bp-more" data-bp-all="${escapeAttr(alKey)}">Show all ${
         al.length}</button>` : ""}`
    : "";
  const body = subtabbedHTML("bestparlays", [
    ["all", "All parlays", "Every kind, ranked together", all, "All"],
    ["games", "By game", "Every game’s parlays under its game", bpByGameHTML(d, sport)],
    ["props", "Player prop parlays", "Two-leg and three-leg tickets", props, "Props"],
    ["scorers", pairTitle, pairHint, scorers, /goal/i.test(pairTitle) ? "Goals" : /home run/i.test(pairTitle) ? "HRs" : "TDs"],
    ["sgpx", "SGPX parlays", "Our strongest picks from different games, combined", sgpx, "SGPX"]]);
  // A ranking that failed says so (engine/gameparlays RANK_ERROR): its empty lists are not a quiet day.
  host.innerHTML = body.trim()
    ? `${bpNightHTML(d)}${body}${foot ? `<p class="set-note bp-foot">${escapeHtml(foot)}.</p>` : ""}`
    : ranked.error
    ? `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div>
        <div class="es-title">The ranking did not build on this board</div>
        <div class="es-sub">Each game’s parlays are still on its report; this page ranks them again when the board next builds.</div></div>`
    : `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div>
        <div class="es-title">No parlays to rank right now</div>
        <div class="es-sub">${escapeHtml(foot ? `${foot}.` : "The game reports post their parlays with the board; they land here, ranked, as it builds.")}</div></div>`;
  bindSubtabs(host);
  bpLive();
  bpWhyBind(host);
  if (typeof revealChildren === "function") revealChildren(host);
  // Each card's Bet it button, the report's own (js/report.js parlayBet), once that file is in.
  if ((_bpBet.length || host.querySelector("[data-bp-of]:empty")) && typeof loadReport === "function") loadReport().then((R) => {
    if (!R || typeof R.parlayBet !== "function") return;
    host.querySelectorAll("[data-bp-shared]:empty").forEach((el) => { el.textContent = R.sharedLegs(...JSON.parse(el.dataset.bpShared)); });
    bpSeeFill(host, R);
    host.querySelectorAll("[data-bp-of]:empty").forEach((el) => {
      el.innerHTML = R.outOfHTML(R.outOf(...JSON.parse(el.dataset.bpOf)));
      if (!el.innerHTML) el.remove();
    });
    host.querySelectorAll("[data-bp-bet]").forEach((el) => {
      const b = _bpBet[Number(el.dataset.bpBet)];
      el.outerHTML = b ? R.parlayBet(b.legs, b.what, b.mains) || "" : "";
    });
  });
  host.querySelectorAll(".bp-how").forEach((f) => { f.ontoggle = () => { _bpHow = f.open; }; });
  host.querySelectorAll("[data-bp-size]").forEach((b) => b.addEventListener("click", () => {
    _bpSize = b.dataset.bpSize;
    renderBestParlays();
  }));
  host.querySelectorAll("[data-bp-sgpx-size]").forEach((b) => b.addEventListener("click", () => {
    _bpSgpxSize = b.dataset.bpSgpxSize;
    renderBestParlays();
  }));
  host.querySelectorAll("[data-bp-all-size]").forEach((b) => b.addEventListener("click", () => {
    _bpAllSize = b.dataset.bpAllSize;
    renderBestParlays();
  }));
  host.querySelectorAll("[data-bp-once]").forEach((b) => b.addEventListener("click", async () => {
    _bpOnce = !once;
    await renderBestParlays();
    const again = host.querySelector("[data-bp-once]");       // the page is drawn anew: a keyboard stays on its button
    if (again) again.focus({ preventScroll: true });
  }));
  host.querySelectorAll("[data-bp-tier]").forEach((b) => b.addEventListener("click", () => {
    _bpTier[b.dataset.bpSection] = b.dataset.bpTier;
    renderBestParlays();
  }));
  host.querySelectorAll("[data-bp-all]").forEach((b) => b.addEventListener("click", () => {
    _bpAll.add(b.dataset.bpAll);
    renderBestParlays();
  }));
}
