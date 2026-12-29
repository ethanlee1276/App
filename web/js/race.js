/* THE RACES (Ethan, 2026-10-29: "do all 3"; the NFL's, 2026-11-03: "do all
   of them"; college basketball's, 2026-11-14: "make it like nba cup ... I
   want all the features like this is a complete sport") — the NFL's and
   college football's playoff races, the NBA Cup and the NCAA tournament,
   one page each league, loaded the first time it
   opens (app.js loadRoom). A classic script like app.js: it shares the
   page's globals, and `renderRace` here replaces app.js's stub.

   WHAT IS WHOSE. The field if it started today, the standings and the
   point differentials are facts — the poll, the scoreboard — and every
   reader of the file gets them. The chances, each game left at our price
   and the games that swing the race are our model's, and a reader without
   a plan is served the file with them emptied (engine/gate,
   PAID_KEYS_BY_FILE); the page says what is behind them, never a number. */

const RACE_FILES = { nfl: "nfl_race.json", cfb: "cfp_race.json", nba: "nba_cup.json", cbb: "ncaa_race.json",
                     nhl: "nhl_race.json" };
const RACE_ON = { nfl: "NFL playoffs", cfb: "College Football Playoff" };     // once its bracket is set it is not a race
const RACE_TITLES = { nfl: "NFL playoff race", cfb: "College Football Playoff race", nba: "NBA Cup",
                      cbb: "NCAA tournament", nhl: "NHL playoff race" };

/* A chance as a reader takes it in: whole points, and never "0%" or
   "100%" for something a run of the season merely did not see happen —
   a thousand draws that never put a team in the field say "<1%", because
   the next thousand might. Only a settled fact prints as a certainty. */
function rcPct(x) {
  if (x == null || !isFinite(x)) return "—";
  if (x <= 0) return "0%";
  if (x >= 1) return "100%";
  return x < 0.005 ? "<1%" : x >= 0.995 ? ">99%" : `${Math.round(x * 100)}%`;      // 0.995 itself rounds to 100
}

function rcDay(iso) {
  const s = String(iso || "").slice(0, 10);
  return (typeof formatGameDate === "function" && formatGameDate(s)) || s;
}
/* "Jan 17", where two or three days share a line. */
function rcShortDay(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ""));
  return m ? new Date(+m[1], +m[2] - 1, +m[3]).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "";
}

async function rcLoad(name) {
  try {
    const res = await paidFetch(name);
    return res.ok ? await res.json() : null;
  } catch (e) { return null; }
}

/* The model's half was emptied for this reader (engine/gate.redact). */
function rcLocked(d) {
  return !!(d && d.locked) && !Object.keys(d.chances || {}).length;
}

/* ---------------- what every league's race draws with ----------------
   RACE3 (2026-12-28; the owner: "Make the playoff charts look better ... the site can use better graphics
   and animations"). */

/* A club's own light (app.js teamLight: its colour, lifted until it shows on the page), for its tile and its
   bars. A club with no colour on file wears the site's gold (race.css). */
function rcTone(team) {
  const c = team && typeof teamLight === "function" ? teamLight(team) : "";
  return /^#[0-9a-f]{6}$/i.test(c) ? `--c:${c}` : "";
}

/* WHAT IS SETTLED FOR A CLUB, IN WORDS (the engine's `settled`: proved over every way the games left can go,
   never read off the simulation). "" while it is all still to play for. */
const RC_STATE = { top: "Top seed", division: "Division won", in: "Clinched", out: "Out" };
function rcStateOf(d, team) {
  const s = (d.settled || {})[team] || {};
  return s.out ? "out" : s.top ? "top" : s.division ? "division" : s.in ? "in" : "";
}
/* THE CLUBS JUST OUTSIDE, for the line under the bracket: a club that is out for certain is not just outside (the box
   above has it under Out), and with nobody left to name there is no line. */
function rcHunt(d, conf) {
  return (((d.today || {})[conf] || {}).hunt || []).filter((x) => rcStateOf(d, x.team) !== "out");
}
/* The same, said about a team you follow. */
const RC_SAID = { top: "the top seed is theirs", division: "their division is won", in: "a playoff place is clinched", out: "out of the race for certain" };
/* The tick a settled club wears on its mark: green for a place, gold for its division or the top seed. */
function rcTick(state) {
  return state && state !== "out"
    ? `<i class="rc-ck${state === "in" ? "" : " rc-ck-gold"}" title="${escapeHtml(RC_STATE[state])}"></i>` : "";
}

/* A bar as long as its share: drawn at full length and scaled, so it can grow without moving the page. */
function rcBar(share, team, cls) {
  const w = Math.max(0, Math.min(1, Number(share) || 0));
  return `<span class="rc-bar${cls ? ` ${cls}` : ""}" aria-hidden="true"><i style="--w:${w.toFixed(3)};${rcTone(team)}"></i></span>`;
}

/* A generic cup: no league's own trophy. */
function rcCupSVG() {
  return `<svg class="rc-cup-art" viewBox="0 0 64 76" aria-hidden="true" focusable="false">
    <defs><linearGradient id="rcCupGold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFF3C4"/>
      <stop offset=".45" stop-color="#FFC437"/><stop offset="1" stop-color="#B87400"/></linearGradient></defs>
    <path d="M18 13H7a13 13 0 0 0 14 19M46 13h11a13 13 0 0 1-14 19" fill="none" stroke="url(#rcCupGold)" stroke-width="4.5" stroke-linecap="round"/>
    <path d="M15 5h34v16c0 12-7 21-17 21s-17-9-17-21z" fill="url(#rcCupGold)"/>
    <path d="M22 11c0 13 2 20 7 25" fill="none" stroke="#fff" stroke-opacity=".6" stroke-width="3" stroke-linecap="round"/>
    <path d="M29 41h6l2.4 13H26.6z" fill="#B87400"/>
    <rect x="19" y="53" width="26" height="6" rx="2" fill="url(#rcCupGold)"/>
    <rect x="14" y="59" width="36" height="9" rx="2.5" fill="url(#rcCupGold)"/></svg>`;
}

/* PRESS A CLUB, SEE ITS RACE: a club on the bracket or the board goes to its own row (its chances, or its
   place in the standings for a reader without a plan), opened and lit. A club with no row on the page is not
   a button to press. The bars grow as they come into view, once; still for a reader who asked for less motion. */
function rcRowOf(host, team) {
  return [...host.querySelectorAll("[data-rc-row]")].find((r) => r.dataset.rcRow === team) || null;
}
function rcGo(host, team) {
  const row = rcRowOf(host, team);
  if (!row) return;
  if (row.tagName === "DETAILS") row.open = true;
  const still = typeof reduceMotion === "undefined" || reduceMotion;
  row.scrollIntoView({ behavior: still ? "auto" : "smooth", block: "center" });
  row.classList.remove("rc-lit");
  void row.offsetWidth;
  row.classList.add("rc-lit");
}
/* A division under a club's name: hockey's longest by the league's own short word, since "Metropolitan" is cut on a
   phone and a tablet. */
function rcDiv(name) { return name === "Metropolitan" ? "Metro" : String(name || ""); }
/* A NAME IS WHOLE OR IT IS THE CLUB'S LETTERS (29 December 2026: "Seahawk…", "SE… 41", "Golden K…" on a laptop). What
   fits hangs on the screen, the score beside it and the name itself, so it is measured on the page: a name that is cut
   loses its star, then is set smaller, twice, then gives way to its letters, and letters that are cut lose the seed
   (race.css): one step at a time, for every tile at once. Again when the bracket's width changes, and once when the
   fonts are in. */
const RC_FIT = ["rc-bk-lean", "rc-bk-snug", "rc-bk-small", "rc-bk-short", "rc-bk-bare"];
function rcFitNames(host) {
  const names = [...host.querySelectorAll(".rc-bk-side[data-rc-go] .rc-bk-who b")];
  names.forEach((b) => b.closest(".rc-bk-side").classList.remove(...RC_FIT));
  let cut = names;
  RC_FIT.forEach((step) => {
    // by its pieces' own edges: a cut of under a pixel still ends a name in dots, and scrollWidth rounds it away
    cut = cut.filter((b) => Math.max(...[...b.children].map((x) => x.getBoundingClientRect().right)) > b.getBoundingClientRect().right);
    cut.forEach((b) => b.closest(".rc-bk-side").classList.add(step));
  });
}
function rcFitOn(host) {
  const bracket = host.querySelector(".rc-bk-wrap");
  if (!bracket) return;
  rcFitNames(host);
  if (document.fonts && document.fonts.status === "loading") document.fonts.ready.then(() => rcFitNames(host));
  if (typeof ResizeObserver !== "function") return;
  let wide = bracket.clientWidth;
  new ResizeObserver(() => {
    if (bracket.clientWidth === wide) return;
    wide = bracket.clientWidth;
    rcFitNames(host);
  }).observe(bracket);
}

function rcWire(host) {
  rcFitOn(host);
  host.querySelectorAll("[data-rc-go]").forEach((b) => {
    if (!rcRowOf(host, b.dataset.rcGo)) b.disabled = true;
    else b.addEventListener("click", () => rcGo(host, b.dataset.rcGo));
  });
  host.querySelectorAll("[data-rc-full]").forEach((b) => b.addEventListener("click", () => {
    const grid = b.parentElement.querySelector(".rc-divs");
    const full = grid.classList.toggle("rc-full");
    b.setAttribute("aria-expanded", String(full));
    b.textContent = full ? "Show less" : b.dataset.rcFull;
  }));
  if (typeof reduceMotion === "undefined" || reduceMotion || typeof IntersectionObserver !== "function") return;
  const io = new IntersectionObserver((seen) => seen.forEach((e) => {
    if (!e.isIntersecting) return;
    e.target.classList.remove("rc-asleep");
    io.unobserve(e.target);
  }), { rootMargin: "0px 0px -6% 0px" });
  host.querySelectorAll(".rc-wake").forEach((el) => { el.classList.add("rc-asleep"); io.observe(el); });
}

async function renderRace() {
  const host = document.getElementById("race-body");
  if (!host) return;
  const sport = state.sport;
  const title = document.getElementById("race-title");
  const sub = document.getElementById("race-sub");
  const mode = sport === "nba" ? rcNbaMode() : "";
  const season = sport === "nhl" || mode === "playoffs";
  const file = mode ? RC_NBA_MODES[mode].file : RACE_FILES[sport];
  if (title) title.childNodes[0].nodeValue = `${(mode ? RC_NBA_MODES[mode].title : RACE_TITLES[sport]) || "Playoff race"} `;
  if (!file) {
    if (sub) sub.textContent = "";
    host.innerHTML = `<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div><h3>No race for this league</h3>
      <p>The race pages are the NFL’s, the NBA’s, the NHL’s and college football’s playoffs, the NBA Cup and the NCAA tournament.</p></div>`;
    return;
  }
  const modes = mode ? rcNbaModesHTML(mode) : "";
  const wire = () => host.querySelectorAll("[data-rc-mode]").forEach((b) => b.addEventListener("click", () => {
    if (b.dataset.rcMode === rcNbaMode()) return;
    state.raceNba = b.dataset.rcMode;
    renderRace();
  }));
  host.innerHTML = `${modes}<div class="rc-wait" role="status">Loading the race…</div>`;
  wire();
  const d = await rcLoad(file);
  if (state.view !== "race" || state.sport !== sport || (mode && rcNbaMode() !== mode)) return;
  if (!d && _wire.get(`data/${file}`) === false) {
    host.innerHTML = modes + outageHTML("the race", file);
    wire();
    return;
  }
  if (!d || (!d.today && !d.groups)) {
    host.innerHTML = `${modes}<div class="empty-slate"><div class="es-icon">${icon("trophy", 30)}</div><h3>The race has not been built yet</h3>
      <p>${sport === "cbb"
        ? "It is played out on the college basketball build once the season’s schedule has been read off the scoreboard; the next one fills this page."
        : season
          ? "It is played out with the season projections, once a day; the next one fills this page."
          : `It is played out on every ${sport === "nba" ? "NBA" : sport === "nfl" ? "NFL" : "college"} build; the next one fills this page.`}</p></div>`;
    wire();
    return;
  }
  if (season) {
    if (sub) sub.textContent = sport === "nba"
      ? `— 20 teams, 10 a conference, four of them through the play-in. Our ratings play the rest of the season ${Number(d.sims || 0).toLocaleString()} times.`
      : `— 16 teams, 8 a conference: three from each division and two wild cards. Our ratings play the rest of the season ${Number(d.sims || 0).toLocaleString()} times.`;
    host.innerHTML = modes + seasonRaceHTML(sport, d);
    wire();
    rcWire(host);
    return;
  }
  if (title && (d.bracket || {}).set && RACE_ON[sport]) title.childNodes[0].nodeValue = `${RACE_ON[sport]} `;
  if (sub) sub.textContent = sport === "cbb"
    ? ((d.bracket || {}).set
      ? `— the 68 the committee named. Our ratings play the bracket out ${Number(d.sims || 0).toLocaleString()} times.`
      : `— 68 teams: every conference’s champion and the committee’s at-large picks. Our ratings play the rest of the season ${Number(d.sims || 0).toLocaleString()} times.`)
    : sport === "nba"
    ? `— the groups, the differential tiebreaker and our chances, ${Number(d.sims || 0).toLocaleString()} tournaments played out.`
    : sport === "nfl"
      ? ((d.bracket || {}).champion ? "— the fourteen, and how it went."
        : `— 14 teams, 7 a conference. Our ratings play the ${(d.bracket || {}).set ? "playoffs out" : "rest of the season"} ${Number(d.sims || 0).toLocaleString()} times.`)
      : (d.bracket || {}).set
        ? `— the twelve the committee named. Our game model plays the playoff out ${Number(d.sims || 0).toLocaleString()} times.`
        : `— 12 teams. Our game model plays the rest of the season ${Number(d.sims || 0).toLocaleString()} times.`;
  host.innerHTML = modes + (sport === "nba" ? cupHTML(d) : sport === "nfl" ? nflHTML(d) : sport === "cbb" ? ncaaHTML(d) : cfpHTML(d));
  wire();
  rcWire(host);
}

/* ---------------- college football ---------------- */

/* ---------------- a bracket, drawn as one ----------------
   BRACKET1 (2026-11-17; Ethan, on the NFL playoff race's seed lists: "the
   playoff page should be layed out as a bracket and not this chart"). The
   rounds left to right, each game a card centred beside the games that feed
   it, a line from each to the game it feeds, the way a bracket is read. A
   round is {title, groups}: each group the games that feed one game of the
   next round, two, or one where a seed waits on a single winner. A side is
   {team, seed, name, meta} or {tbd, meta}: who is not known yet is said in
   words ("Lowest seed left"), never guessed. A mirrored bracket (the NFC,
   beside the AFC where there is room) runs right to left (race.css
   .rc-bk-mirror). */
function rcBkSide(sport, s) {
  const meta = s && s.meta ? `<small>${escapeHtml(s.meta)}${s.why ? `<span class="rc-bk-why"> · ${escapeHtml(s.why)}</span>` : ""}</small>` : "";
  if (!s || !s.team) {
    const tbd = escapeHtml((s && s.tbd) || "To be decided").replace(/ v /g, "\u00a0v\u00a0");   // no line ends inside "2 v 3"
    return `<div class="rc-bk-side rc-bk-tbd"><i class="rc-bk-dot" aria-hidden="true"></i><span class="rc-bk-who"><b>${
      s && s.ab ? `<span class="rc-bk-nm">${tbd}</span><span class="rc-bk-ab" aria-hidden="true">${escapeHtml(s.ab)}</span>` : tbd}</b>${meta}</span></div>`;
  }
  const done = s.won === true ? " rc-bk-won" : s.won === false ? " rc-bk-lost" : "";
  const mine = rcFollows(sport, s.team);
  return `<button type="button" class="rc-bk-side${done}${mine ? " rc-bk-mine" : ""}" style="${rcTone(s.team)}" data-rc-go="${
    escapeHtml(s.team)}"><span class="rc-bk-mark">${teamMarkIn(sport, s.team, 24)}${rcTick(s.state)}</span><span class="rc-bk-who"><b><span class="rc-bk-seed">${
    escapeHtml(String(s.seed || ""))}</span><span class="rc-bk-nm">${escapeHtml(s.name || s.team)}</span><span class="rc-bk-ab" aria-hidden="true">${
    escapeHtml(s.team)}</span>${
    mine ? `<span class="rc-bk-star" title="A team you follow" aria-label="a team you follow">★</span>` : ""}</b>${meta}</span>${
    s.score != null ? `<span class="rc-bk-score">${escapeHtml(String(s.score))}</span>`
      : s.p != null ? `<span class="rc-bk-odds">${rcPct(s.p)}</span>` : ""}</button>`;
}
/* A game: its two sides, and under them, when it has one, its note (the
   night, the site, the final, our line), already escaped by its maker. */
function rcBkGameHTML(sport, g) {
  return `<div class="rc-bk-game${g.done ? " rc-bk-done" : ""}">${g.cup ? rcCupSVG() : ""}${(g.sides || []).map((x) => rcBkSide(sport, x)).join("")}${
    g.note ? `<div class="rc-bk-note">${g.note}</div>` : ""}</div>`;
}
/* A KNOCKOUT GAME OFF THE ENGINE (cfprace's and nbacup's bracket): each side its club, seed and score, the winner
   marked once it is final, who is not known yet in words (`tbd`, home's then away's); under it "Final", the night and
   the site, each a piece that never breaks in two. A game still to play has our chance of each side winning it where
   the scores will go (a member's: the free copy carries no bracket_lines). */
function rcKoGame(sport, d, g, tbd, nm, where) {
  if (!g) return { sides: [{ tbd: tbd[0] }, { tbd: tbd[1] }] };
  const line = g.done ? null : (d.bracket_lines || {})[g.id];
  const side = (team, seed, score, i) => (team
    ? { team, seed, name: nm(team), score, won: g.done ? g.winner === team : null, p: line ? (i ? 1 - line.p_home : line.p_home) : null }
    : { tbd: tbd[i] || "To be decided" });
  const note = (g.done ? `<b class="rc-bk-fin">${g.overtime ? "Final, OT" : "Final"}</b> ` : "")
    + [g.date ? rcDay(g.date) : "", where].filter(Boolean).map((x) => `<span>${escapeHtml(x)}</span>`).join(" ");
  return { done: !!g.done, note, sides: [side(g.home, g.home_seed, g.home_score, 0), side(g.away, g.away_seed, g.away_score, 1)] };
}
/* What the numbers beside the sides are, under a bracket that has some. */
function rcLineKeyHTML(d) {
  return Object.keys(d.bracket_lines || {}).length
    ? `<p class="rc-key"><span>The % beside a team is our chance that it wins that game.</span></p>` : "";
}

function rcBkRoundsHTML(sport, rounds, mirror) {
  return `<div class="rc-bk-scroll"><div class="rc-bk-rounds${mirror ? " rc-bk-mirror" : ""}">${rounds.map((r) => `<div class="rc-bk-col">
      <div class="rc-bk-colh">${escapeHtml(r.title)}</div>
      <div class="rc-bk-games">${r.groups.map((grp) => `<div class="rc-bk-pair${grp.length === 1 ? " rc-bk-one" : ""}">${
        grp.map((g) => rcBkGameHTML(sport, g)).join("")}</div>`).join("")}</div></div>`).join("")}</div></div>`;
}

/* COLLEGE FOOTBALL'S TWELVE, IN TWO HALVES (2026-12-28). The 1 and 4 seeds' side over the 2 and 3 seeds' side, and
   the last game under its cup: at the right of both where there is room, and on a phone between them, each half's
   three rounds across the screen, so no round is a swipe away. */
function rcHalvesHTML(sport, label, halves, fin, d) {
  const half = (x, i) => `<section class="rc-bk-conf rc-bk-${i ? "r" : "l"}" aria-label="${escapeHtml(`${label}: ${x.name}`)}">${rcBkRoundsHTML(sport, x.rounds)}</section>`;
  return `<div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-solo rc-bk-live">${half(halves[0], 0)}
      <section class="rc-bk-c" aria-label="${escapeHtml(fin.title)}">${rcBkRoundsHTML(sport, [{ title: fin.title, groups: [[{ ...fin.game, cup: true }]] }])}</section>
      ${half(halves[1], 1)}</div>${rcLineKeyHTML(d)}</div>`;
}

/* THE FIELD IF IT STARTED TODAY. The four bye seeds in one column, each
   with the first-round game whose winner it meets (1 meets 8/9, 2 meets
   7/10, 3 meets 6/11, 4 meets 5/12, the 2026 bracket), and the four
   first-round games in the next, at the better seed's campus. Each team
   wears the reason it is in — a conference leader, the Group of Six's best,
   Notre Dame in the top twelve, or at large — because "why is that team
   here" is the first question a bracket gets. */
function cfpBracketHTML(d) {
  const t = d.today || {};
  const by = {};
  (t.seeds || []).forEach((s) => { by[s.seed] = s; });
  const fr = ((d.format || {}).first_round || [[5, 12], [6, 11], [7, 10], [8, 9]]);
  const side = (n) => {
    const s = by[n];
    return s ? { team: s.team, seed: n, name: s.name, meta: [s.rank ? `#${s.rank}` : "", s.record].filter(Boolean).join(" · ") }
      : { tbd: `The ${n} seed` };
  };
  // Each bye seed meets this first-round game's winner (engine/cfprace QUARTERS), drawn in the
  // order the semifinals pair them (SEMIS): 1 with 4's side, 2 with 3's.
  const meets = { 1: [8, 9], 2: [7, 10], 3: [6, 11], 4: [5, 12] };
  const first = (n) => fr.find(([x, y]) => meets[n].includes(x) && meets[n].includes(y)) || meets[n];
  const half = (pair) => ({ name: `the ${pair[0]} and ${pair[1]} seeds’ side`, rounds: [
    { title: "First round", groups: pair.map((n) => [{ sides: first(n).map(side) }]) },
    { title: "Quarterfinals", groups: [pair.map((n) => ({ sides: [side(n), { tbd: `${meets[n].join("/")} winner` }] }))] },
    { title: "Semifinals", groups: [[{ sides: pair.map((n) => ({ tbd: `${n} v ${meets[n].join("/")} winner` })) }]] },
  ] });
  const fin = { title: "National title", game: { sides: [{ tbd: "Semifinal winner" }, { tbd: "Semifinal winner" }] } };
  const poll = (d.poll || {}).name || "the poll";
  const out = (t.first_four_out || []).map((x) => `${escapeHtml(x.name || x.team)}${x.rank ? ` (#${x.rank})` : ""}`).join(", ");
  return `<div class="section-title">If it started today
      <span class="sub">— ${escapeHtml(poll)} as the ranking, today’s conference leaders as the champions.</span></div>
    ${rcHalvesHTML("cfb", "The College Football Playoff if it started today", [half([1, 4]), half([2, 3])], fin, {})}
    <p class="rc-note">The top four seeds wait out the first round; 5 through 12 play it on the better seed’s campus,
      and the quarterfinals on are in the bowls.${out ? ` First four out: ${out}.` : ""}</p>`;
}

/* A PLAYOFF UNDER WAY, shared by college football's and the NFL's. Every club still in it, best chance first: its
   chance to win it all beside its chance to reach each round somebody has yet to reach. `left` is [{team, seed, name,
   record}], `cols` [chance's key, heading]. */
function rcReachHTML(sport, left, ch, cols, title, nm) {
  const open = cols.filter(([k]) => left.some((x) => ((ch[x.team] || {})[k] || 0) < 1));
  const cell = (p) => `<span class="rc-sv"><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  return `<div class="section-title">Our chances
        <span class="sub">— every team still in it, with every result so far kept.</span></div>
      <div class="rc-cq"><div class="rc-duo rc-even">${rcTitleHTML(sport, Object.fromEntries(left.map((x) => [x.team, ch[x.team] || {}])), title, nm)}${
        open.length ? `<div class="rc-card rc-flush rc-race rc-wake${open.length > 2 ? " rc-sn3" : ""}" style="--n:${open.length}">
        <div class="rc-row rc-sn rc-head"><span>To reach the</span>${open.map(([, label]) => `<span>${label}</span>`).join("")}</div>
        ${left.map((x) => {
          const c = ch[x.team] || {};
          return `<div class="rc-row rc-sn" data-rc-row="${escapeHtml(x.team)}" style="${rcTone(x.team)}"><span class="rc-who">${teamMarkIn(sport, x.team, 26)}<span><b><i class="rc-bk-seed">${x.seed}</i>${
            escapeHtml(x.name || x.team)}</b><small>${escapeHtml(x.record || "")}</small></span></span>${open.map(([k]) => cell(c[k])).join("")}</div>`;
        }).join("")}
      </div>` : ""}</div></div>`;
}
/* The field, a tile a club: its seed, its record, how it got in (`bid`), and how it ended (`end(team)`: "" while it has
   not). `rowed(team)`: the tile is where a press on the bracket goes, when no table above has the club. */
function rcFieldHTML(sport, seeds, gone, end, rowed) {
  return `<ol class="rc-tw">${seeds.map((x) => `<li class="rc-tw-t${gone(x.team) ? " rc-gone" : ""}" style="${rcTone(x.team)}"${
      rowed(x.team) ? ` data-rc-row="${escapeHtml(x.team)}"` : ""}>${teamMarkIn(sport, x.team, 30)}<span><b><i class="rc-bk-seed">${x.seed}</i>${escapeHtml(x.name || x.team)}</b><small>${
      escapeHtml(x.record || "")} · ${escapeHtml(x.bid || "")}</small>${end(x.team) ? `<small>${escapeHtml(end(x.team))}</small>` : ""}</span></li>`).join("")}</ol>`;
}

const RC_CFB_CONF = (c) => (c === "FBS Independents" ? "Independent" : c || "");
function cfpTeamsHTML(d) {
  const ch = d.chances || {}, rem = d.remaining || {};
  const rows = (d.teams || []).filter((r) => ch[r.team]);
  if (!rows.length) return "";
  const cell = (p, lead) => `<span class="rc-sv${lead ? " rc-sv-lead" : ""}"><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  const mini = (label, p) => `<span class="rc-mm"><small>${label}</small><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  return `<div class="section-title">The contenders
      <span class="sub">— each one’s chances, and every game it has left at our price. Tap a team.</span></div>
    <div class="rc-cq"><div class="rc-duo"><div class="rc-card rc-flush rc-race rc-wake">
      <div class="rc-row rc-sr rc-head"><span>Team</span><span>In</span><span>Bye</span><span>Conf</span><span>Title</span></div>
      ${rows.map((r) => {
        const c = ch[r.team];
        const games = rem[r.team] || [];
        const ifOut = c.in_if_win_out != null ? ` · in ${rcPct(c.in_if_win_out)} of the times it does` : "";
        return `<details class="rc-team${c.playoff < 0.005 ? " rc-gone" : ""}" data-rc-row="${escapeHtml(r.team)}" style="${rcTone(r.team)}">
          <summary class="rc-row rc-sr">
            <span class="rc-who">${teamMarkIn("cfb", r.team, 26)}<span><b>${r.rank ? `#${r.rank} ` : ""}${escapeHtml(r.name || r.team)}</b>
              <small>${escapeHtml(r.record)}<span class="rc-dv"> · ${escapeHtml(RC_CFB_CONF(r.conference))}</span></small></span></span>
            ${cell(c.playoff, true)}${cell(c.bye)}${cell(c.conf)}${cell(c.title)}</summary>
          <div class="rc-games">
            <div class="rc-minis">${mini("Playoff", c.playoff)}${mini("Conference", c.conf)}${mini("Title", c.title)}${mini("Wins out", c.win_out)}</div>
            ${games.length ? games.map((g) => `<span class="rc-game">${escapeHtml(rcDay(g.date))} ·
              ${g.home ? "vs" : g.neutral ? "vs" : "at"} ${escapeHtml(g.opp)}
              <b class="${g.p >= 0.5 ? "pos" : "neg"}">${rcPct(g.p)}</b></span>`).join("")
              : `<span class="rc-game">No regular-season games left.</span>`}
            <p class="rc-note">Projected ${c.proj ? `${c.proj[0]}–${c.proj[1]}` : "—"}${
              c.seed != null ? ` · average seed ${c.seed} when in` : ""} · wins out ${rcPct(c.win_out)}${ifOut}.</p>
          </div></details>`;
      }).join("")}
    </div>${rcTitleHTML("cfb", ch, "To win the national title", (t) => (rows.find((x) => x.team === t) || {}).name || t)}</div></div>`;
}

/* THE GAMES THAT SWING IT: each of this week's games that moves the field
   most, with every team it moves — that team's chance to get in if the
   home side wins, and if it loses. The better of the two is green for that
   team, so a reader scanning for their own side sees at once whom to
   root for, including in games their team is not playing in. */
function cfpSwingHTML(d) {
  const sw = d.swing || [];
  if (!sw.length) return "";
  const nm = (t) => {
    const r = (d.teams || []).find((x) => x.team === t);
    return (r && r.name) || t;
  };
  return `<div class="section-title">The games that swing it
      <span class="sub">— this week’s games that move the field most: each team’s chance to make it, either way the game goes.</span></div>
    <div class="rc-grid">${sw.map((g) => rcSwingCardHTML("cfb", g, nm, "To get in")).join("")}</div>`;
}

/* The conferences, folded: seventeen schools to a table is a long way down a phone. Each bar says who leads it, or
   who won it once the title games are played, and opens on its table. */
function cfpStandingsHTML(d) {
  const st = d.standings || {};
  const confs = Object.keys(st);
  if (!confs.length) return "";
  // Each champion is the engine's (a title game that is final); a copy built before it said so still names the
  // Power Four's by the bid that put each in the field.
  const won = { ...(d.champions || {}) };
  ((d.bracket || {}).seeds || []).forEach((x) => { const m = /^(.+) champion$/.exec(x.bid || ""); if (m && !won[m[1]]) won[m[1]] = x.team; });
  const over = !!(d.bracket && d.bracket.set) || confs.every((c) => won[c]);
  return `<div class="section-title">The conferences
      <span class="sub">— ${over ? "each one’s champion, and its table by conference record." : "by conference record; the top two meet in each title game."} Tap one to open it.</span></div>
    <div class="rc-cq"><div class="rc-duo rc-folds">${confs.map((c) => {
      const first = st[c].find((r) => r.team === won[c]) || (over ? null : st[c][0]);
      return `<details class="rc-card rc-flush rc-conf">
      <summary class="rc-conf-h"><span>${escapeHtml(c)}</span>${first ? `<span class="rc-conf-w">${teamMarkIn("cfb", first.team, 20)}<b>${
        escapeHtml(first.name || first.team)}</b><small>${won[c] ? "won it" : escapeHtml(first.conf)}</small></span>` : ""}<i class="rc-caret" aria-hidden="true"></i></summary>
      <div class="rc-row rc-crow rc-head"><span>Team</span><span>Conf</span><span>All</span></div>
      ${st[c].map((r, k) => `<div class="rc-row rc-crow${r.team === won[c] ? " rc-first" : ""}" style="${rcTone(r.team)}"><span class="rc-who"><i class="rc-place">${k + 1}</i>${teamMarkIn("cfb", r.team, 20)}
        <span>${r.rank ? `#${r.rank} ` : ""}${escapeHtml(r.name || r.team)}</span></span>
        <span class="rc-p">${escapeHtml(r.conf)}</span><span class="rc-p">${escapeHtml(r.all)}</span></div>`).join("")}
    </details>`;
    }).join("")}</div></div>`;
}

/* THE PLAYOFF ITSELF, FROM SELECTION DAY (engine/cfprace.playoff_bracket,
   2026-11-03; Ethan, on the audit's "College Football Playoff bracket after
   selection day": "do all of them"). The twelve the committee named, every
   round — the first round on the higher seed's campus, the quarterfinals
   and on in the bowls — each score as it lands with the winner in bold, and
   the champion on top. Our line on each game still to play and each team's
   chance to reach each round are a member's (`bracket_lines`, `chances`). */
function cfpPlayoffHTML(d, locked) {
  const b = d.bracket || {};
  const seeds = b.seeds || [];
  const nm = (t) => (seeds.find((x) => x.team === t) || {}).name || t;
  const fr = b.first_round || [], qf = b.quarterfinals || [], sf = b.semifinals || [], nights = b.nights || {};
  const frLabel = (id) => { const g = fr.find((x) => x.id === id); return g ? `Winner of ${g.home_seed} v ${g.away_seed}` : "To be decided"; };
  // Where each beaten team went out, off the results.
  const ROUND = { first_round: "the first round", quarterfinals: "the quarterfinals", semifinals: "the semifinals", final: "the title game" };
  const fell = {};
  [...fr, ...qf, ...sf, b.final].forEach((g) => { if (g && g.done) fell[g.winner === g.home ? g.away : g.home] = g.round; });

  // The bracket as the engine plays it (engine/cfprace QUARTERS, SEMIS): the 1 and 4 seeds' sides meet in
  // one semifinal and the 2 and 3 seeds' in the other, each quarterfinal with the first-round game that
  // feeds it beside it. A game not on the scoreboard yet has its round's nights.
  const when = (g) => (g.date ? "" : (nights[g.round] || []).map(rcDay).join(" or "));
  const where = (g) => [when(g), g.neutral ? g.bowl : g.home ? `at ${nm(g.home)}` : "at the higher seed"].filter(Boolean).join(" · ");
  const game = (g, tbd) => rcKoGame("cfb", d, g, tbd, nm, g ? where(g) : "");
  const half = (a, z, semi, name) => {
    const qs = [qf[a], qf[z]].filter(Boolean);
    return { name, rounds: [
      { title: "First round", groups: qs.map((q) => [game(fr.find((x) => x.id === (q.from || [])[0]), ["", ""])]) },
      { title: "Quarterfinals", groups: [qs.map((q) => game(q, ["", frLabel((q.from || [])[0])]))] },
      { title: "Semifinals", groups: [[game(semi, ["Quarterfinal winner", "Quarterfinal winner"])]] },
    ] };
  };
  const fin = { title: "National championship", game: game(b.final, ["Semifinal winner", "Semifinal winner"]) };

  // Our chances: the teams still in it, and only the rounds somebody has yet to reach.
  const ch = d.chances || {};
  const left = seeds.filter((x) => !fell[x.team]).sort((x, y) => ((ch[y.team] || {}).title || 0) - ((ch[x.team] || {}).title || 0));
  const cols = [["quarterfinals", "Quarter&shy;finals"], ["semifinals", "Semi&shy;finals"], ["final", "Title game"]];
  const odds = b.champion ? "" : locked ? memberLockHTML("Our chances are for members",
      "Each team’s chance to reach the quarterfinals, the semifinals and the title game and to win it all — and our line on every playoff game still to play.")
    : rcReachHTML("cfb", left, ch, cols, "To win it all", nm);
  return `${b.champion ? `<div class="rc-card rc-champ">${rcCupSVG()}${teamMarkIn("cfb", b.champion, 34)}<b>${escapeHtml(nm(b.champion))} win the national championship</b></div>` : ""}
    <div class="section-title">The College Football Playoff
      <span class="sub">— the committee’s twelve: the first round on campus, the rest in the bowls.</span></div>
    ${rcHalvesHTML("cfb", "The College Football Playoff", [half(0, 3, sf[0], "the 1 and 4 seeds’ side"), half(1, 2, sf[1], "the 2 and 3 seeds’ side")], fin, d)}
    ${odds}
    <div class="section-title">The twelve
      <span class="sub">— how each got in${b.champion ? ", and how far it went" : Object.keys(fell).length ? ", and who is still playing" : ""}.</span></div>
    <div class="rc-cq">${rcFieldHTML("cfb", seeds, (t) => fell[t], (t) => (fell[t] ? `Out in ${ROUND[fell[t]] || "the playoff"}` : t === b.champion ? "Won the title" : ""),
      (t) => locked || fell[t] || b.champion)}</div>
    ${cfpStandingsHTML(d)}
    ${d.generated_at ? `<p class="rc-note">Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.</p>` : ""}`;
}

function cfpHTML(d) {
  const locked = rcLocked(d);
  const a = d.assumptions || {};
  if (d.bracket && d.bracket.set) return cfpPlayoffHTML(d, locked);
  return `${cfpBracketHTML(d)}
    ${locked ? memberLockHTML("Our chances are for members",
      "Every contender’s chance to make the twelve, earn a bye, win its conference and win it all — each game it has left at our price, and the games this week that swing the field.")
      : cfpTeamsHTML(d) + cfpSwingHTML(d)}
    ${cfpStandingsHTML(d)}
    <p class="rc-note">The 2026 format: the four Power Four champions and the highest-ranked Group of Six team get in
      automatically, Notre Dame does in the top 12, and the rest are at large; seeded 1–12 straight off the
      committee’s final ranking, with 1–4 off the first round. ${locked ? "" : `Our final ranking in each run is a stand-in for the
      committee — a team’s rating plus ${a.win_points || 8} points for every win above what an elite team would manage
      against the same schedule, and ${a.champ_points || 4} for a title. Those two weights are assumptions, not a fit to
      past committees. Title games are between the two best conference records, ties to the better rating.`}
      ${d.generated_at ? `Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.` : ""}</p>`;
}

/* ---------------- the NFL ----------------
   Ethan, 2026-11-03 (the audit's list: "an NFL playoff race ... each team's
   chance at the playoffs, the seeds if it ended today, and the Sunday games
   that swing it"): "do all of them". engine/nflrace plays the rest of the
   season out; the seeds and the standings are the results', free, and the
   chances, the games left at our price and the swing games are members'. */

const RC_NFL_CONFS = ["AFC", "NFC"];

function rcNflName(t) { return (typeof teamNameIn === "function" && teamNameIn("nfl", t)) || t; }

/* IF THE SEASON ENDED TODAY, AS A BRACKET (BRACKET1, 2026-11-17; Ethan: "the
   playoff page should be layed out as a bracket and not this chart"). Each
   conference's seven as the playoffs run: the 1 seed's bye, then 4 v 5, 3 v 6
   and 2 v 7 at the better seed; the divisional round; the conference's title
   game; and the Super Bowl between the two. The rounds after the first say
   who meets whom, not who wins: the divisional round is reseeded, the 1 seed
   at home to the lowest seed left and the other two winners at the better
   seed's, so its games are said that way. AFC on the left and the NFC
   mirrored on the right where there is room, one above the other on a phone;
   then the clubs just outside and how far back of the seventh they are. */
/* YOUR TEAMS ON THE BRACKET (2026-11-17): a team you follow (Settings, or
   the star on its page) is lit wherever the bracket draws it, and the NFL's
   race says first where each of yours stands: its seed if the season ended
   today, how far back of the 7 seed, and, for a member, its chance to get in. */
function rcFollows(sport, team) {
  return !!team && typeof isFavTeam === "function" && isFavTeam(team, sport);
}
/* The NFL clubs a reader follows, a line each: `say(team)` is what is said after its name, [words, a bar's share], or
   nothing. */
function rcNflFollowed(say) {
  const rows = (typeof settings === "function" ? settings().teams || [] : [])
    .filter((k) => String(k).startsWith("nfl:")).map((k) => String(k).slice(4)).map((team) => {
      const [said, share] = say(team) || [];
      return said ? `<li>${teamMarkIn("nfl", team, 30)}<span><b>${escapeHtml(rcNflName(team))}</b>: ${said}${
        share != null ? rcBar(share, team) : ""}</span></li>` : "";
    }).filter(Boolean);
  return rows.length ? `<div class="rc-card rc-mine"><b>Your teams</b><ul class="rc-mine-list">${rows.join("")}</ul></div>` : "";
}
function rcNflMineHTML(d) {
  const t = d.today || {};
  return rcNflFollowed((team) => {
    let where = "";
    for (const c of RC_NFL_CONFS) {
      const s = ((t[c] || {}).seeds || []).find((x) => x.team === team);
      const h = ((t[c] || {}).hunt || []).find((x) => x.team === team);
      if (s) where = `the ${c}’s ${s.seed} seed if the season ended today`;
      else if (h && h.back != null) where = h.back > 0 ? `${h.back} game${h.back === 1 ? "" : "s"} back of the ${c}’s 7 seed`
        : `level with the ${c}’s 7 seed, out on the tiebreaker`;
      if (where) break;
    }
    const ch = ((d.chances || {})[team] || {}).playoffs, state = rcStateOf(d, team);
    const odds = state ? `, ${RC_SAID[state]}` : ch != null ? `, ${rcPct(ch)} to make the playoffs` : "";
    if (!where && !odds) return null;
    return state === "out" ? [RC_SAID.out] : [`${escapeHtml(where || "outside the race today")}${odds}`, ch];
  });
}
function rcNflSeedSide(s, d) {
  if (!s) return { tbd: "Seed open" };
  const why = String(s.why || "").replace(/^(AFC|NFC)\s+/, "");
  return { team: s.team, seed: s.seed, name: rcNflName(s.team), meta: s.record, why, state: rcStateOf(d || {}, s.team) };
}

/* IN, STILL RACING, OUT (2026-12-28; the owner: "We're showing teams have a 100% clinch chance when they
   actually don't"). Every club of each conference in one of three lanes, from what the engine has proved, so
   a reader without a plan sees it too; the best place first. Nothing to draw until one club is settled.
   `places` is how many of a conference get in; `lineup` a conference's clubs as they stand, best first. */
function rcBoardHTML(sport, d, confs, places, lineup) {
  const st = d.settled || {};
  if (!Object.values(st).some((x) => x && (x.in || x.out))) return "";
  const lanes = [["in", "In", "rc-bd-in"], ["race", "Racing", "rc-bd-race"], ["out", "Out", "rc-bd-out"]];
  const by = {};
  confs.forEach((c) => {
    const order = lineup(c).slice(), lane = { in: [], race: [], out: [] };
    (d.teams || []).filter((r) => r.conference === c).forEach((r) => { if (!order.includes(r.team)) order.push(r.team); });
    order.forEach((team) => { const s = st[team] || {}; lane[s.out ? "out" : s.in ? "in" : "race"].push(team); });
    by[c] = lane;
  });
  const note = (k, lane) => {
    const left = places - lane.in.length;
    return k === "in" ? `${lane.in.length} of ${places}` : k === "out" ? `${lane.out.length}`
      : left > 0 ? `${lane.race.length} for ${left} ${left === 1 ? "spot" : "spots"}` : `${lane.race.length}`;
  };
  const mark = (team, k) => `<button type="button" class="rc-bd-t" style="${rcTone(team)}" data-rc-go="${escapeHtml(team)}" title="${
    escapeHtml(rcName(sport, team))}">${teamMarkIn(sport, team, 30)}${k === "in" ? rcTick(rcStateOf(d, team)) : ""}</button>`;
  // A lane neither conference has a club in is no lane: early on nobody is out.
  const used = lanes.filter(([k]) => confs.some((c) => by[c][k].length));
  return `<div class="section-title">Where it stands
      <span class="sub">— in and out are proved: no result the games left can have, ties included, changes them.</span></div>
    <div class="rc-cq"><div class="rc-card rc-board" style="--lanes:${used.length}" role="group" aria-label="Which clubs are in, still racing and out">
    ${confs.map((c) => `<section class="rc-bd-c"><b class="rc-bd-k">${escapeHtml(c)}</b>${used.map(([k, name, cls], i) => (by[c][k].length
      ? `<div class="rc-bd-l ${cls}" style="--lane:${i + 2}"><span class="rc-bd-n"><b>${name}</b><small>${note(k, by[c])}</small></span><span class="rc-bd-m">${
        by[c][k].map((team) => mark(team, k)).join("")}</span></div>` : "")).join("")}</section>`).join("")}
  </div></div>`;
}
function rcNflBoardHTML(d) {
  const t = d.today || {};
  return rcBoardHTML("nfl", d, RC_NFL_CONFS, 7, (c) => [...((t[c] || {}).seeds || []), ...((t[c] || {}).hunt || [])].map((x) => x.team));
}
/* What the ticks on a bracket mean, under it, once a club wears one. */
function rcKeyHTML(d, teams, gold) {
  const st = teams.map((x) => rcStateOf(d, x)), has = (l) => st.some((x) => l.includes(x));
  return has(["in", "division", "top"]) ? `<p class="rc-key"><span><i class="rc-ck"></i> in for certain</span>${
    gold && has(["division", "top"]) ? `<span><i class="rc-ck rc-ck-gold"></i> ${gold}</span>` : ""}</p>` : "";
}
function rcNflSeedsHTML(d) {
  const t = d.today || {};
  const conf = (c) => {
    const by = {};
    ((t[c] || {}).seeds || []).forEach((s) => { by[s.seed] = s; });
    const side = (n) => rcNflSeedSide(by[n], d);
    const rounds = [
      { title: "Wild Card", groups: [
          [{ sides: [side(1), { tbd: "Bye", meta: "rests this round" }] },
           { sides: [side(4), side(5)] }],
          [{ sides: [side(3), side(6)] },
           { sides: [side(2), side(7)] }]] },
      { title: "Divisional", groups: [[
          { sides: [by[1] ? { ...side(1), meta: "at home", why: "", state: "" } : { tbd: "The 1 seed" },
                    { tbd: "Lowest seed left" }] },
          { sides: [{ tbd: "Wild Card winner" }, { tbd: "Wild Card winner" }] }]] },
      { title: `${c} title game`, groups: [[{ sides: [{ tbd: "Divisional winner" }, { tbd: "Divisional winner" }] }]] },
    ];
    return `<section class="rc-bk-conf rc-bk-${c === "AFC" ? "l" : "r"}" aria-label="${escapeHtml(`${c} if the season ended today`)}">
      <div class="rc-bk-k">${c}</div>${rcBkRoundsHTML("nfl", rounds, c === "NFC")}</section>`;
  };
  const hunt = RC_NFL_CONFS.map((c) => {
    const h = rcHunt(d, c);
    // "Back" is games behind the 7 seed (engine/nflrace back()); said in full once, then short.
    const back = (b, first) => (b == null ? "" : b > 0 ? `, ${b} game${b === 1 ? "" : "s"} back${first ? " of the 7 seed" : ""}`
      : `, level${first ? " with the 7 seed" : ""}`);
    return h.length ? `<p class="rc-note"><b>Just outside in the ${c}:</b> ${h.map((x, i) =>
      `${escapeHtml(rcNflName(x.team))} ${escapeHtml(x.record)}${back(x.back, !i)}`).join("; ")}.</p>` : "";
  }).join("");
  return `<div class="section-title">If the season ended today
      <span class="sub">— the four division leaders seeded 1–4, then the three best records left. Only the 1 seed rests the first weekend.</span></div>
    <div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-fit">
      ${conf("AFC")}
      <section class="rc-bk-c" aria-label="The Super Bowl"><div class="rc-bk-k">Super Bowl</div>${rcBkRoundsHTML("nfl",
        [{ title: "Neutral site", groups: [[{ cup: true, sides: [{ tbd: "AFC champion" }, { tbd: "NFC champion" }] }]] }])}</section>
      ${conf("NFC")}
    </div>${rcKeyHTML(d, RC_NFL_CONFS.flatMap((c) => ((t[c] || {}).seeds || []).map((x) => x.team)), "has won its division")}</div>
    <p class="rc-note">Every game is at the better seed’s home until the Super Bowl. The divisional round is reseeded:
      the 1 seed hosts the lowest seed left, and the other two winners meet.</p>
    ${hunt}`;
}

/* WHAT CLINCHES THIS WEEK (29 December 2026): for each club the coming week can settle a place for, the results that
   do it, a plain sentence to a place ("The Broncos take the AFC West with a win, or a Chiefs loss"). The engine proves
   each one over every way the rest of the season can go (nflrace.clinching), so they are facts and every reader gets
   them; a club it could not settle is not named. */
const RC_PRIZE = {
  top: (r) => `<em class="rc-cl-won">take the ${escapeHtml(r.conference || "")}’s top seed</em>`,
  division: (r) => `<em class="rc-cl-won">take the ${escapeHtml(r.division || "division")}</em>`,
  in: () => `<em class="rc-cl-in">are in</em>`,
  out: () => `<em class="rc-cl-out">are out</em>`,
};
/* "a", "a and b", "a, b and c". */
function rcListed(xs, word) {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} ${word} ${xs[xs.length - 1]}`;
}
/* One way to it, as its pieces: the club's own game, then the others that have to be lost and won. */
function rcWayBits(w, me) {
  const club = (t) => `<span class="rc-cl-t">${teamMarkIn("nfl", t, 16)}${escapeHtml(rcNflName(t))}</span>`;
  const an = (t) => `${/^[AEIOU]/.test(rcNflName(t)) ? "an" : "a"} ${club(t)}`;
  const the = (rs, word) => rcListed(rs.map((r) => `the ${club(r.team)}`), word);
  const all = (w.all || []).filter((r) => r.tie !== false), others = all.filter((r) => r.team !== me);
  const bits = all.filter((r) => r.team === me).map((r) => `a ${r.win ? "win" : "loss"}${
    r.vs ? ` ${r.win ? "over" : "to"} the ${club(r.opp)}` : ""}`);
  [false, true].forEach((win) => {
    const some = others.filter((r) => r.win === win && !r.vs);
    if (some.length === 1) bits.push(`${an(some[0].team)} ${win ? "win" : "loss"}`);
    else if (some.length) bits.push(`${win ? "wins" : "losses"} by ${the(some, "and")}`);
  });
  others.filter((r) => r.vs).forEach((r) => bits.push(`${an(r.team)} ${r.win ? "win over" : "loss to"} the ${club(r.opp)}`));
  if ((w.any || []).length) bits.push(`a ${w.any[0].win ? "win" : "loss"} by ${the(w.any, "or")}`);
  const even = (w.all || []).filter((r) => r.tie === false), level = even.map((r) => ` (if ${club(r.team)} at ${club(r.opp)} is not a tie)`);
  if (!bits.length) return [`unless ${rcListed(even.map((r) => `the ${club(r.team)} and the ${club(r.opp)} tie`), "or")}`, false, true];
  return [rcListed(bits, "and") + level.join(""), bits.length < 2 && !level.length];
}
function rcNflClinchHTML(d) {
  const rows = ((d.clinch || {}).rows || []).filter((r) => (r.ways || []).length && RC_PRIZE[r.prize]);
  if (!rows.length) return "";
  const of = {};
  (d.teams || []).forEach((r) => { of[r.team] = r; });
  const said = (r, first) => {
    const ways = r.ways.map((w) => rcWayBits(w, r.team));
    // Single results read as a list; a way of more than one result keeps its own "or".
    const short = ways.every(([, one]) => one), last = ways.length - 1;
    return `<p>${first ? `<b>The ${escapeHtml(rcNflName(r.team))}</b>` : "They"} ${RC_PRIZE[r.prize](of[r.team] || {})} ${
      (ways.find((x) => x[2]) || [`with ${ways.map(([x], i) => (i && (!short || i === last) ? `or ${x}` : x)).join(", ")}`])[0]}.</p>`;
  };
  const confs = RC_NFL_CONFS.map((c) => {
    const mine = rows.filter((r) => (of[r.team] || {}).conference === c), teams = [...new Set(mine.map((r) => r.team))];
    return teams.length ? `<section class="rc-card rc-flush rc-cl" aria-label="What clinches this week in the ${c}"><div class="rc-conf-h">${c}</div>
      <ul class="rc-cl-l">${teams.map((t) => `<li style="${rcTone(t)}"><button type="button" class="rc-cl-m" data-rc-go="${escapeHtml(t)}" title="${
        escapeHtml(rcNflName(t))}">${teamMarkIn("nfl", t, 34)}</button><div>${
        mine.filter((r) => r.team === t).map((r, i) => said(r, !i)).join("")}</div></li>`).join("")}</ul></section>` : "";
  }).join("");
  return `<div class="section-title">What clinches this week
      <span class="sub">— week ${escapeHtml(String((d.clinch || {}).week || ""))}’s results that settle a place, whatever else happens.</span></div>
    <div class="rc-cq"><div class="rc-cls">${confs}</div></div>
    <p class="rc-note">Each is proved over every way the rest of the season can go. Ties are not counted${
      rows.some((r) => r.more) ? ", and a club with more ways than fit is shown its shortest" : ""}.</p>`;
}

/* ON A CLUB'S ROW, THE DAY ITS PLACE CAN BE SETTLED (29 December 2026): "Can clinch Sunday", off the same proved ways as
   the list above, which says how. Its own win comes before anybody else's help, and the most that win can bring; a club
   that can only fall out says that. The day is the last of that way's games. */
const RC_WEEKDAY = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
function rcNflSoonHTML(d, team) {
  const rank = ["top", "division", "in", "out"];
  const best = ((d.clinch || {}).rows || []).filter((r) => r.team === team && rank.includes(r.prize)).flatMap((r) => (r.ways || []).map((w) => {
    const all = w.all || [], one = (w.any || []).map((x) => x.date).sort().slice(0, 1);      // any one of them will do
    return { prize: r.prize, own: all.some((x) => x.team === team && x.tie !== false), n: all.length + one.length,
             day: all.map((x) => x.date).concat(one).sort().pop() };
  })).sort((x, y) => (x.prize === "out") - (y.prize === "out") || y.own - x.own || x.n - y.n || rank.indexOf(x.prize) - rank.indexOf(y.prize))[0];
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec((best || {}).day || "");
  if (!m) return "";
  const day = RC_WEEKDAY[new Date(+m[1], +m[2] - 1, +m[3]).getDay()], club = (d.teams || []).find((x) => x.team === team) || {};
  const said = best.prize === "out" ? (best.own && best.n === 1 ? "Out with a loss" : "Could be out")
    : best.prize === "top" ? "Can take the 1 seed"
    : best.prize === "division" && ((d.settled || {})[team] || {}).in ? `Can win the ${String(club.division || "division").replace(/^(AFC|NFC)\s+/, "")}`
    : "Can clinch";
  return `<small class="rc-soon">${escapeHtml(said)} ${day}</small>`;
}

/* A CLUB'S CHANCE AT EACH SEED (2026-12-28): seven cells, 1 to 7, each as bright as its chance; seeds 1 to 4 are
   the division winners' and 5 to 7 the wild cards', so one strip says the division, the bye and the place at once.
   The numbers are printed where a cell has room for them, and read out in full; a cell steps up at one half, where its
   number changes to the dark ink, so the number reads on every shade. */
function rcSeedsHTML(seeds) {
  const ps = seeds || [];
  if (ps.length !== 7) return `<span class="rc-seeds"></span>`;
  const said = ps.map((p, i) => (p > 0 ? `${i + 1} seed ${rcPct(p)}` : "")).filter(Boolean).join(", ");
  return `<span class="rc-seeds" role="img" aria-label="Chance of each seed: ${said || "none"}">${ps.map((p) =>
    `<i class="${p >= 0.5 ? "rc-hi" : ""}" style="--p:${p > 0 ? (p < 0.5 ? 0.12 + 0.74 * p : 0.2 + 0.8 * Math.min(1, p)).toFixed(3) : 0}">${
      p >= 0.005 ? `<b>${p < 1 ? Math.min(99, Math.round(p * 100)) : 100}</b>` : ""}</i>`).join("")}</span>`;
}

/* One conference's race: every club still in it, best chance first, with its chance at each seed; under each
   its games left at our price. The clubs that are out share one line at the foot, not a row of noughts each. */
function rcNflTeamsHTML(d, c) {
  const ch = d.chances || {}, rem = d.remaining || {};
  const all = (d.teams || []).filter((r) => r.conference === c && ch[r.team]);
  if (!all.length) return "";
  const out = all.filter((r) => rcStateOf(d, r.team) === "out");
  const rows = all.filter((r) => !out.includes(r));
  const div = (r) => String(r.division || "").replace(/^(AFC|NFC)\s+/, "");
  const mini = (label, p, team) => `<span class="rc-mm"><small>${label}</small><b>${rcPct(p)}</b>${rcBar(p, team)}</span>`;
  return `<div class="rc-card rc-flush rc-race rc-wake">
    <div class="rc-conf-h">${c}</div>
    <div class="rc-row rc-rr rc-head"><span>Team</span><span class="rc-seeds rc-seeds-h" aria-hidden="true">${
      [1, 2, 3, 4, 5, 6, 7].map((n) => `<i>${n}</i>`).join("")}</span><span>In</span></div>
    ${rows.map((r) => {
      const x = ch[r.team], state = rcStateOf(d, r.team);
      const games = rem[r.team] || [];
      return `<details class="rc-team" data-rc-row="${escapeHtml(r.team)}" style="${rcTone(r.team)}">
        <summary class="rc-row rc-rr">
          <span class="rc-who">${teamMarkIn("nfl", r.team, 26)}<span><b>${escapeHtml(rcNflName(r.team))}</b>
            <small>${escapeHtml(r.record)}${state === "division" ? ` <em class="rc-st rc-st-gold">Won <span class="rc-dv">the </span>${escapeHtml(div(r))}</em>`
              : state ? `<span class="rc-dv"> · ${escapeHtml(div(r))}</span> <em class="rc-st${state === "top" ? " rc-st-gold" : ""}">${RC_STATE[state]}</em>`
              : ` · ${escapeHtml(div(r))}`}</small>${rcNflSoonHTML(d, r.team)}</span></span>
          ${rcSeedsHTML(x.seeds)}
          <span class="rc-p rc-lead${x.playoffs >= 1 ? " rc-sure" : ""}">${x.playoffs >= 1 ? "In" : rcPct(x.playoffs)}</span></summary>
        <div class="rc-games">
          <div class="rc-minis">${mini("Division", x.division, r.team)}${mini("1 seed", x.bye, r.team)}${
            mini(`${c} title`, x.conference, r.team)}${mini("Super Bowl", x.title, r.team)}</div>
          ${games.length ? games.map((g) => `<span class="rc-gm"><small>Wk ${g.week}</small>${teamMarkIn("nfl", g.opp, 18)}<span>${
            g.home ? "vs" : g.neutral ? "vs" : "at"} ${escapeHtml(rcNflName(g.opp))}</span>${rcBar(g.p, r.team)}
            <b class="${g.p >= 0.5 ? "pos" : "neg"}">${rcPct(g.p)}</b></span>`).join("")
            : `<span class="rc-game">No regular-season games left.</span>`}
          <p class="rc-note">Projected ${x.proj ? `${x.proj[0]}–${x.proj[1]}` : "—"}${
            x.seed != null ? ` · average seed ${x.seed} when in` : ""}. Bars are our chance to win each game left.</p>
        </div></details>`;
    }).join("")}
    ${out.length ? `<div class="rc-outs"><b>Out</b><span>${out.map((r) => `<span class="rc-outs-t" title="${escapeHtml(rcNflName(r.team))}" data-rc-row="${
      escapeHtml(r.team)}">${teamMarkIn("nfl", r.team, 20)}</span>`).join("")}</span></div>` : ""}
  </div>`;
}

/* WHO WINS IT ALL: the best chances at the title (eight on a phone, fourteen beside the race), each bar in its
   club's colour, the longest the leader's. */
function rcTitleHTML(sport, ch, name, of) {
  const all = Object.entries(ch || {}).filter(([, x]) => x && x.title > 0).sort((a, b) => b[1].title - a[1].title);
  const top = all.filter(([, x], i) => i < 5 || x.title >= 0.005).slice(0, 14);
  if (!top.length) return "";
  const most = top[0][1].title;
  return `<div class="rc-card rc-flush rc-wake rc-title">
    <div class="rc-conf-h">${rcCupSVG()}<span>${escapeHtml(name)}</span></div>
    ${top.map(([team, x], i) => `<button type="button" class="rc-tt${i ? "" : " rc-tt-1"}" data-rc-go="${escapeHtml(team)}">${teamMarkIn(sport, team, i ? 22 : 30)}<span class="rc-tt-n">${
      escapeHtml(of(team))}</span>${rcBar(x.title / most, team, "rc-bar-lg")}<b>${rcPct(x.title)}</b></button>`).join("")}
  </div>`;
}

/* A GAME THAT SWINGS IT: the two sides over a bar split by our line, each in its colour; then every club it
   moves, with its chance to get in either way the game goes, each a bar, the better way green, so a reader
   sees at once whom to root for, in games their own team is not playing in too. */
function rcSwingCardHTML(sport, g, nm, lead) {
  const home = g.home_name || nm(g.home), away = g.away_name || nm(g.away);
  const p = Number(g.p_home) || 0;
  const cell = (v, best) => `<span class="rc-sv${best ? " rc-sv-up" : ""}"><b class="${best ? "pos" : ""}">${rcPct(v)}</b>${rcBar(v)}</span>`;
  return `<div class="rc-card rc-wake rc-swing"><div class="rc-sw-in"><div>
    <div class="rc-sw-h"><span>${teamMarkIn(sport, g.away, 28)}<b>${escapeHtml(away)}</b></span><small>${g.neutral ? "vs" : "at"}</small>
      <span><b>${escapeHtml(home)}</b>${teamMarkIn(sport, g.home, 28)}</span></div>
    <div class="rc-split" aria-hidden="true"><i style="flex-grow:${(1 - p).toFixed(3)};${rcTone(g.away)}"></i><i style="flex-grow:${p.toFixed(3)};${rcTone(g.home)}"></i></div>
    <p class="rc-sw-n"><b>${rcPct(1 - p)}</b><span>${escapeHtml(rcDay(g.date))} · our line</span><b>${rcPct(p)}</b></p></div>
    <div><div class="rc-row rc-sw rc-head"><span>${escapeHtml(lead)}</span><span title="if ${escapeHtml(away)} win">${teamMarkIn(sport, g.away, 16)} win</span><span title="if ${
      escapeHtml(home)} win">${teamMarkIn(sport, g.home, 16)} win</span></div>
    ${(g.moves || []).map((m) => `<div class="rc-row rc-sw"><span class="rc-who">${teamMarkIn(sport, m.team, 20)}<span>${escapeHtml(nm(m.team))}</span></span>
      ${cell(m.if_away, m.if_away > m.if_home)}${cell(m.if_home, m.if_home > m.if_away)}</div>`).join("")}</div>
  </div></div>`;
}
function rcNflSwingHTML(d) {
  const sw = d.swing || [];
  if (!sw.length) return "";
  return `<div class="section-title">The games that swing it
      <span class="sub">— week ${escapeHtml(String(d.week || ""))}’s games that move the field most: each club’s chance to make it, either way the game goes.</span></div>
    <div class="rc-grid">${sw.map((g) => rcSwingCardHTML("nfl", g, rcNflName, "To get in")).join("")}</div>`;
}

/* The eight divisions, in the order the tiebreakers stand them: the leader on its own colour, a tick on a
   club that has clinched, a club that is out faded. Two to a row on a phone with the records alone; the
   button under them opens the division and conference records and the points. */
function rcNflStandingsHTML(d) {
  const st = d.standings || {};
  const divs = Object.keys(st);
  if (!divs.length) return "";
  const more = "Show division and conference records";
  return `<div class="section-title">The divisions
      <span class="sub">— ${(d.bracket || {}).set ? "how they finished; the winner of each took a top-four seed." : "in tiebreaker order; the leader of each takes a top-four seed."}</span></div>
    <div class="rc-cq"><div class="rc-divs">${divs.map((k) => `<div class="rc-card rc-flush">
      <div class="rc-conf-h">${escapeHtml(k)}</div>
      <div class="rc-row rc-drow rc-head"><span>Team</span><span>W-L</span><span class="rc-x">Div</span><span class="rc-x">Conf</span><span class="rc-x">Diff</span></div>
      ${st[k].map((r, i) => {
        const diff = (r.pf || 0) - (r.pa || 0), state = rcStateOf(d, r.team);
        return `<div class="rc-row rc-drow${i === 0 ? " rc-first" : ""}${state === "out" ? " rc-gone" : ""}" data-rc-row="${escapeHtml(r.team)}" style="${rcTone(r.team)}"><span class="rc-who"><span class="rc-bk-mark">${
          teamMarkIn("nfl", r.team, 20)}${rcTick(state)}</span><span>${escapeHtml(rcNflName(r.team))}${rcNflSoonHTML(d, r.team)}</span></span>
          <span class="rc-p">${escapeHtml(r.record)}</span><span class="rc-p rc-x">${escapeHtml(r.div)}</span>
          <span class="rc-p rc-x">${escapeHtml(r.conf)}</span>
          <span class="rc-p rc-x rc-pd ${diff > 0 ? "pos" : diff < 0 ? "neg" : ""}">${diff > 0 ? "+" : ""}${diff}</span></div>`;
      }).join("")}</div>`).join("")}</div>
    <button type="button" class="rc-full-b" data-rc-full="${more}" aria-expanded="false">${more}</button></div>`;
}

/* THE PLAYOFFS THEMSELVES, FROM THE LAST REGULAR GAME ON (engine/nflrace.playoffs, 29 December 2026; the owner: "Make
   the playoff charts look better ... better graphics"). The same bracket with its results in it: each score big and the
   loser faded, the winner on into its next game as soon as that is certain, the Super Bowl last and its champion over
   the page. The divisional round is reseeded, so a side not settled yet says who it can still be and never guesses. The
   results are every reader's; our line on each game to come and each club's chance to reach each round are members'. */
const RC_NFL_ROUND = { wild_card: "the Wild Card round", divisional: "the divisional round", championship: "the conference title game", super_bowl: "the Super Bowl" };
function nflPlayoffHTML(d, locked) {
  const b = d.bracket || {}, t = d.today || {}, ch = d.chances || {}, sb = b.super_bowl || {}, nm = rcNflName;
  const confs = RC_NFL_CONFS.map((c) => ({ c, wc: [], divisional: [], championship: {}, ...(b[c] || {}) }));
  const games = [...confs.flatMap((x) => x.wild_card || []), ...confs.flatMap((x) => x.divisional), ...confs.map((x) => x.championship), sb];
  const seeds = RC_NFL_CONFS.flatMap((c) => ((t[c] || {}).seeds || []).map((x) => ({ ...x, conf: c, name: nm(x.team),
    bid: String(x.why || "").replace(/^(AFC|NFC) (\w+) winner$/, "Won the $1 $2") })));
  // A game's day; until it has one, its round's: "Jan 23 or Jan 24", and three of them as a span.
  const when = (g) => {
    const days = g.date ? [] : ((b.nights || {})[g.round] || []).map(rcShortDay);
    return g.date ? rcDay(g.date) : days.length > 2 ? `${days[0]} to ${days[days.length - 1]}` : days.join(" or ");
  };
  // Who an open side can still be: one game's winner, or either of two seeds; more than that is the round's own words.
  const open = (g, may, words) => {
    if (may.length !== 2) return words;
    const from = games.find((x) => !x.done && x.conference === g.conference && x.home_seed && x.away_seed
      && Math.min(x.home_seed, x.away_seed) === may[0] && Math.max(x.home_seed, x.away_seed) === may[1]);
    return from ? `Winner of ${may[0]} v ${may[1]}` : `The ${may[0]} or ${may[1]}\u00a0seed`;
  };
  const game = (g, words) => rcKoGame("nfl", d, g, [open(g, g.home_may || [], words[0]), open(g, g.away_may || [], words[1])], nm,
    [g.date ? "" : when(g), g.site].filter(Boolean).join(" · "));
  const conf = (x) => {
    const top = ((t[x.c] || {}).seeds || [])[0] || {};
    const wc = (x.wild_card || []).map((g) => game(g, ["", ""]));
    return `<section class="rc-bk-conf rc-bk-${x.c === "AFC" ? "l" : "r"}" aria-label="${escapeHtml(`The ${x.c}’s playoffs`)}">
      <div class="rc-bk-k">${x.c}</div>${rcBkRoundsHTML("nfl", [
        { title: "Wild Card", groups: [[{ sides: [{ team: top.team, seed: top.seed, name: nm(top.team) }, { tbd: "Bye", meta: "rests this round" }] }, wc[0] || {}],
          wc.slice(1)] },
        { title: "Divisional", groups: [[game(x.divisional[0] || {}, ["The 1 seed", "Lowest seed left"]),
          game(x.divisional[1] || {}, ["Wild Card winner", "Wild Card winner"])]] },
        { title: "Title game", groups: [[game(x.championship, ["Divisional winner", "Divisional winner"])]] },
      ], x.c === "NFC")}</section>`;
  };

  // Where each club stands: out in the round it lost, or in its next game.
  const fell = {}, next = {};
  games.forEach((g) => {
    if (g.done) fell[g.winner === g.home ? g.away : g.home] = g;
    else [g.home, g.away].forEach((x) => { if (x && !next[x]) next[x] = g; });
  });
  const left = seeds.filter((x) => !fell[x.team]).sort((x, y) => ((ch[y.team] || {}).title || 0) - ((ch[x.team] || {}).title || 0));
  const mine = rcNflFollowed((team) => {
    const s = seeds.find((x) => x.team === team), was = fell[team], g = next[team];
    if (!s) {
      const r = (d.teams || []).find((x) => x.team === team);
      return r ? [`missed the playoffs at ${escapeHtml(r.record)}`] : null;
    }
    if (team === b.champion) return ["won the Super Bowl"];
    if (was) {
      const [us, them] = was.home === team ? [was.home_score, was.away_score] : [was.away_score, was.home_score];
      return [`out in ${RC_NFL_ROUND[was.round]}, ${them}–${us} to the ${escapeHtml(nm(was.winner))}`];
    }
    const opp = g && (g.home === team ? g.away : g.home), title = (ch[team] || {}).title;
    const to = !g ? `the ${s.conf}’s ${s.seed} seed` : opp
      ? `${g.neutral ? `the ${escapeHtml(nm(opp))} in the Super Bowl` : `${g.home === team ? "home to" : "at"} the ${escapeHtml(nm(opp))} in ${RC_NFL_ROUND[g.round]}`} (${escapeHtml(when(g))})`
      : `through to ${RC_NFL_ROUND[g.round]} (${escapeHtml(when(g))})`;
    return [`${to}${title != null ? `, ${rcPct(title)} to win the Super Bowl` : ""}`, title];
  });
  const played = games.filter((g) => g.done).length, on = games.find((g) => !g.done);
  const odds = b.champion ? "" : locked ? memberLockHTML("Our chances are for members",
      "Each club’s chance to reach the divisional round, its conference title game and the Super Bowl and to win it, and our line on every playoff game still to play.")
    : rcReachHTML("nfl", left, ch, [["divisional", "Divi&shy;sional"], ["championship", "Conf title"], ["conference", "Super Bowl"]], "To win the Super Bowl", nm);
  return `${b.champion ? `<div class="rc-card rc-champ">${rcCupSVG()}${teamMarkIn("nfl", b.champion, 34)}<b>The ${escapeHtml(nm(b.champion))} win the Super Bowl</b></div>` : ""}
    ${on ? `<p class="rc-note rc-lede">${played ? `${played} of ${games.length} playoff games played` : "The bracket is set"} · next, ${RC_NFL_ROUND[on.round]}.</p>` : ""}
    ${mine}
    <div class="section-title">The NFL playoffs
      <span class="sub">— every game at the better seed’s home until the Super Bowl.</span></div>
    <div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-live rc-bk-ko rc-bk-last">
      ${conf(confs[0])}
      ${conf(confs[1])}
      <section class="rc-bk-c" aria-label="The Super Bowl"><div class="rc-bk-k">Super Bowl</div>${rcBkRoundsHTML("nfl",
        [{ title: "Neutral site", groups: [[{ ...game(sb, ["AFC champion", "NFC champion"]), cup: true }]] }])}</section>
    </div>${rcLineKeyHTML(d)}</div>
    <p class="rc-note">The divisional round is reseeded: the 1 seed meets the lowest seed left, and the other two winners meet.</p>
    ${odds}
    <div class="section-title">The fourteen
      <span class="sub">— how each got in${b.champion ? ", and how far it went" : played ? ", and who is still playing" : ""}.</span></div>
    <div class="rc-cq rc-tw7">${RC_NFL_CONFS.map((c) => `<section aria-label="${escapeHtml(`The ${c}’s seven`)}"><div class="rc-bk-k">${c}</div>${
      rcFieldHTML("nfl", seeds.filter((x) => x.conf === c), (x) => fell[x], (x) => (fell[x] ? `Out in ${RC_NFL_ROUND[fell[x].round]}` : x === b.champion ? "Won the Super Bowl" : ""),
        (x) => locked || fell[x] || b.champion)}</section>`).join("")}</div>
    ${rcNflStandingsHTML(d)}
    <p class="rc-note">Ties in the standings are broken by ${escapeHtml(d.tiebreakers || "the league’s own steps")}.
      ${locked || b.champion ? "" : "Each game left is played at our win chance off the same ratings as the Futures page, with every result so far kept."}
      ${d.generated_at ? `Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.` : ""}</p>`;
}

function nflHTML(d) {
  const locked = rcLocked(d);
  if ((d.bracket || {}).set) return nflPlayoffHTML(d, locked);
  return `<p class="rc-note rc-lede">Week ${escapeHtml(String(d.week || "—"))} next · ${plural(Number(d.games_played || 0).toLocaleString(), "game")} played,
      ${Number(d.games_left || 0).toLocaleString()} left in the regular season.</p>
    ${rcNflMineHTML(d)}
    ${rcNflBoardHTML(d)}
    ${rcNflSeedsHTML(d)}
    ${rcNflClinchHTML(d)}
    ${locked ? memberLockHTML("Our chances are for members",
      "Every club’s chance to make the playoffs, win its division, take the 1 seed and win the Super Bowl — each game it has left at our price, and the week’s games that swing the field.")
      : `<div class="section-title">The race
          <span class="sub">— each club’s chance at each seed, 1 to 7 (1 to 4 win their divisions), and to be in at all. Tap a club for its games left.</span></div>
        <div class="rc-cq"><div class="rc-grid rc-races">${RC_NFL_CONFS.map((c) => rcNflTeamsHTML(d, c)).join("")}${
          rcTitleHTML("nfl", d.chances, "To win the Super Bowl", rcNflName)}</div></div>${rcNflSwingHTML(d)}`}
    ${rcNflStandingsHTML(d)}
    <p class="rc-note">Ties in the standings are broken by ${escapeHtml(d.tiebreakers || "the league’s own steps")}.
      ${locked ? "" : `Each game left is played at our win chance off the same ratings as the Futures page; they stay where
      they are for the rest of the season, and no game is drawn as a tie. The playoffs are played out too: the Wild Card round
      at the higher seed, the divisional round reseeded, the Super Bowl on neutral ground. A club reads “In” only once it is
      proved in; until then the most a chance says is &gt;99%.`}
      ${d.generated_at ? `Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.` : ""}</p>`;
}

/* ---------------- the NBA's and the NHL's playoff races ----------------
   RACE2 (2026-11-17; Ethan, yes to "NHL and NBA playoff race pages ... seeds
   free, chances for members"). engine/seasonrace, off the Futures page's own
   season simulation, which plays each league's own format: the NBA's
   play-in and its fixed 1 v 8 / 4 v 5 bracket, the NHL's division bracket
   with two wild cards a conference. The field if it ended today and the
   standings are the results', free; the chances are members'. */

function rcName(sport, t) { return (typeof teamNameIn === "function" && teamNameIn(sport, t)) || t; }

/* The NBA keeps two races on one page: its Cup, which runs to mid-December,
   and the playoffs. The Cup leads while it is being played; the reader's
   own pick stands for the visit. */
const RC_NBA_MODES = { playoffs: { file: "nba_race.json", title: "NBA playoff race" },
                       cup: { file: "nba_cup.json", title: "NBA Cup" } };
function rcNbaMode() {
  if (state.raceNba && RC_NBA_MODES[state.raceNba]) return state.raceNba;
  const now = new Date();
  const m = now.getMonth() + 1;
  return m === 11 || (m === 12 && now.getDate() <= 17) ? "cup" : "playoffs";
}
function rcNbaModesHTML(mode) {
  return `<div class="rc-modes" role="tablist" aria-label="Which NBA race">${Object.entries(RC_NBA_MODES).map(([k, m]) =>
    `<button type="button" class="rc-mode${k === mode ? " active" : ""}" role="tab" aria-selected="${k === mode}"
      data-rc-mode="${k}">${escapeHtml(k === "cup" ? "NBA Cup" : "Playoff race")}</button>`).join("")}</div>`;
}

function rcSeasonSide(sport, d, s, label) {
  if (!s) return { tbd: label || "Place open" };
  return { team: s.team, seed: label || s.seed, name: rcName(sport, s.team), meta: s.record, why: sport === "nhl" ? `${s.points} pts` : "",
           state: rcStateOf(d, s.team) };
}

/* THE NBA IF THE SEASON ENDED TODAY. Each conference's play-in first —
   7 v 8 for the seventh seed, 9 v 10, then 7–8's loser against 9–10's
   winner for the eighth — and then its bracket, fixed from the first round:
   1 v 8 and 4 v 5 meet in one semifinal, 3 v 6 and 2 v 7 in the other. The
   bracket leads, whole, the two conferences facing each other across the
   Finals; the play-in is a block of its own under it (2026-12-28), so the
   bracket's lines meet in the middle. */
function rcNbaBracketHTML(d) {
  const t = d.today || {};
  const confs = Object.keys(t);
  const conf = (c, i, playIn) => {
    const by = {};
    ((t[c] || {}).seeds || []).forEach((s) => { by[s.seed] = s; });
    const side = (n) => rcSeasonSide("nba", d, by[n]);
    const name = (n) => (by[n] ? rcName("nba", by[n].team) : `the ${n} seed`);
    const cls = `rc-bk-${i ? "r" : "l"}`;
    if (playIn) {
      return `<section class="rc-bk-conf ${cls}" aria-label="${escapeHtml(`The ${c}’s play-in if the season ended today`)}">${rcBkRoundsHTML("nba", [
        { title: "Play-in", groups: [[{ sides: [side(7), side(8)], note: "winner: the 7 seed" }, { sides: [side(9), side(10)], note: "the loser is out" }]] },
        { title: "For the 8 seed", groups: [[{ sides: [{ tbd: "7 v 8 loser", meta: `${name(7)} or ${name(8)}` },
                                                       { tbd: "9 v 10 winner", meta: `${name(9)} or ${name(10)}` }] }]] },
      ], i === 1)}</section>`;
    }
    const rounds = [
      { title: "First round", groups: [
          [{ sides: [side(1), { tbd: "The 8 seed", ab: "8 seed", meta: "off the play-in" }] }, { sides: [side(4), side(5)] }],
          [{ sides: [side(3), side(6)] }, { sides: [side(2), { tbd: "The 7 seed", ab: "7 seed", meta: "off the play-in" }] }]] },
      { title: "Semifinals", groups: [[
          { sides: [{ tbd: "1 v 8 winner" }, { tbd: "4 v 5 winner" }] },
          { sides: [{ tbd: "3 v 6 winner" }, { tbd: "2 v 7 winner" }] }]] },
      { title: `${c} finals`, groups: [[{ sides: [{ tbd: "Semifinal winner" }, { tbd: "Semifinal winner" }] }]] },
    ];
    return `<section class="rc-bk-conf ${cls}" aria-label="${escapeHtml(`The ${c} if the season ended today`)}">
      <div class="rc-bk-k">${escapeHtml(c)}</div>${rcBkRoundsHTML("nba", rounds, i === 1)}</section>`;
  };
  const hunt = confs.map((c) => {
    const h = rcHunt(d, c);
    const back = (b, first) => (b == null ? "" : b > 0 ? `, ${b} game${b === 1 ? "" : "s"} back${first ? " of the 10 seed" : ""}`
      : `, level${first ? " with the 10 seed" : ""}`);
    return h.length ? `<p class="rc-note"><b>Just outside in the ${escapeHtml(c)}:</b> ${h.map((x, i) =>
      `${escapeHtml(rcName("nba", x.team))} ${escapeHtml(x.record)}${back(x.back, !i)}`).join("; ")}.</p>` : "";
  }).join("");
  return `<div class="section-title">If the season ended today
      <span class="sub">— the six best records in each conference straight in, the next four into the play-in for the last two places.</span></div>
    <div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-fit">
      ${confs[0] ? conf(confs[0], 0) : ""}
      <section class="rc-bk-c" aria-label="The NBA Finals"><div class="rc-bk-k">NBA Finals</div>${rcBkRoundsHTML("nba",
        [{ title: "Best of seven", groups: [[{ cup: true, sides: [{ tbd: `${confs[0] || "East"} champion` }, { tbd: `${confs[1] || "West"} champion` }] }]] }])}</section>
      ${confs[1] ? conf(confs[1], 1) : ""}
    </div>${rcKeyHTML(d, confs.flatMap((c) => ((t[c] || {}).seeds || []).map((x) => x.team)), "has won its division")}
    <div class="rc-pi-h"><b>The play-in</b><small>7 to 10 play for each conference’s last two places</small></div>
    <div class="rc-bk rc-bk-pi">${confs.slice(0, 2).map((c, i) => conf(c, i, true)).join("")}</div></div>
    <p class="rc-note">Every series is best of seven, with home court to the better record. The bracket is fixed: no reseeding after a round.</p>
    ${hunt}`;
}

/* One conference's places as they stand, best first: each division's top three, then the wild cards. */
function rcNhlLineup(e) {
  const v = Object.values((e || {}).divisions || {});
  return [0, 1, 2].flatMap((k) => v.map((x) => x[k])).concat((e || {}).wild_cards || []).filter(Boolean).map((x) => x.team);
}

/* THE NHL IF THE SEASON ENDED TODAY. Each division's top three, then two
   wild cards a conference; the division winner with the better record
   draws the lower wild card, the other winner the first, and 2 meets 3 in
   each division. The bracket stays inside the divisions until the
   conference final. */
function rcNhlBracketHTML(d) {
  const t = d.today || {};
  const confs = Object.keys(t);
  const conf = (c, i) => {
    const e = t[c] || {};
    const find = (team) => {
      for (const v of Object.values(e.divisions || {})) { const s = v.find((x) => x.team === team); if (s) return [s, `${s.seed}`]; }
      const w = (e.wild_cards || []).find((x) => x.team === team);
      return w ? [w, "WC"] : [null, ""];
    };
    const side = (team) => { const [s, label] = find(team); return rcSeasonSide("nhl", d, s, label); };
    const fr = e.first_round || [];
    if (fr.length !== 2) {
      return `<section class="rc-bk-conf rc-bk-${i ? "r" : "l"}"><div class="rc-bk-k">${escapeHtml(c)}</div>
        <p class="rc-note">Not every division has three clubs with a game played yet.</p></section>`;
    }
    const div = (x) => rcDiv(x.division);
    const rounds = [
      { title: "First round", groups: fr.map((x) => x.games.map(([a, b]) => ({ sides: [side(a), side(b)] }))) },
      { title: "Second round", groups: [fr.map((x) => ({ sides: [{ tbd: "1 v WC winner", meta: div(x) },
                                                                  { tbd: "2 v 3 winner", meta: div(x) }] }))] },
      { title: `${c} final`, groups: [[{ sides: [{ tbd: `${div(fr[0])} champion` }, { tbd: `${div(fr[1])} champion` }] }]] },
    ];
    return `<section class="rc-bk-conf rc-bk-${i ? "r" : "l"}" aria-label="${escapeHtml(`The ${c} Conference if the season ended today`)}">
      <div class="rc-bk-k">${escapeHtml(c)}<small>${escapeHtml(fr.map((x) => x.division).join(" over "))}</small></div>${rcBkRoundsHTML("nhl", rounds, i === 1)}</section>`;
  };
  const hunt = confs.map((c) => {
    const h = rcHunt(d, c);
    const why = (x, first) => {
      const back = x.back == null ? "" : x.back > 0 ? `, ${x.back} point${x.back === 1 ? "" : "s"} back${first ? " of the second wild card" : ""}`
        : `, level on points${first ? " with the second wild card" : ""}`;
      const hand = x.in_hand > 0 ? ` with ${x.in_hand} game${x.in_hand === 1 ? "" : "s"} in hand` : "";
      return back + hand;
    };
    return h.length ? `<p class="rc-note"><b>Just outside in the ${escapeHtml(c)} Conference:</b> ${h.map((x, i) =>
      `${escapeHtml(rcName("nhl", x.team))} ${escapeHtml(x.record)}${why(x, !i)}`).join("; ")}.</p>` : "";
  }).join("");
  return `<div class="section-title">If the season ended today
      <span class="sub">— the top three in each division, then the two best records left in each conference as wild cards.</span></div>
    <div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-fit rc-bk-2l">
      ${confs[0] ? conf(confs[0], 0) : ""}
      <section class="rc-bk-c" aria-label="The Stanley Cup Final"><div class="rc-bk-k">Stanley Cup Final</div>${rcBkRoundsHTML("nhl",
        [{ title: "Best of seven", groups: [[{ cup: true, sides: [{ tbd: `${confs[0] || "Eastern"} champion` }, { tbd: `${confs[1] || "Western"} champion` }] }]] }])}</section>
      ${confs[1] ? conf(confs[1], 1) : ""}
    </div>${rcKeyHTML(d, confs.flatMap((c) => rcNhlLineup(t[c])), "has won its division")}</div>
    <p class="rc-note">Every series is best of seven, with home ice to the better record. A record is wins, regulation losses and overtime losses; a win is two points and an overtime loss one.</p>
    ${hunt}`;
}

/* Where each team you follow stands: its place if the season ended today,
   or how far back it is; for a member, its chance to make the playoffs. */
function rcSeasonMineHTML(sport, d) {
  const mine = (typeof settings === "function" ? settings().teams || [] : [])
    .filter((k) => String(k).startsWith(`${sport}:`)).map((k) => String(k).slice(sport.length + 1));
  const t = d.today || {};
  const rows = mine.map((team) => {
    let where = "";
    for (const [c, e] of Object.entries(t)) {
      if (sport === "nba") {
        const s = (e.seeds || []).find((x) => x.team === team);
        if (s) where = s.seed <= 6 ? `the ${c}’s ${s.seed} seed if the season ended today` : `in the ${c}’s play-in as the ${s.seed} seed`;
      } else {
        for (const [dv, v] of Object.entries(e.divisions || {})) {
          const s = v.find((x) => x.team === team);
          if (s) where = `${s.seed === 1 ? "first" : s.seed === 2 ? "second" : "third"} in the ${dv} if the season ended today`;
        }
        const w = (e.wild_cards || []).find((x) => x.team === team);
        if (w) where = `the ${c}’s ${w.seed === 1 ? "first" : "second"} wild card if the season ended today`;
      }
      const h = (e.hunt || []).find((x) => x.team === team);
      if (!where && h && h.back != null) {
        where = sport === "nba" ? (h.back > 0 ? `${h.back} game${h.back === 1 ? "" : "s"} back of the ${c}’s 10 seed` : `level with the ${c}’s 10 seed`)
          : (h.back > 0 ? `${h.back} point${h.back === 1 ? "" : "s"} back of the ${c}’s second wild card` : `level on points with the ${c}’s second wild card`);
      }
      if (where) break;
    }
    const ch = ((d.chances || {})[team] || {}).playoffs, state = rcStateOf(d, team);
    const odds = state ? `, ${RC_SAID[state]}` : ch != null ? `, ${rcPct(ch)} to make the playoffs` : "";
    const said = state === "out" ? RC_SAID.out : `${escapeHtml(where || "outside the race today")}${odds}`;
    return where || odds ? `<li>${teamMarkIn(sport, team, 30)}<span><b>${escapeHtml(rcName(sport, team))}</b>: ${
      said}${ch != null && state !== "out" ? rcBar(ch, team) : ""}</span></li>` : "";
  }).filter(Boolean);
  return rows.length ? `<div class="rc-card rc-mine"><b>Your teams</b><ul class="rc-mine-list">${rows.join("")}</ul></div>` : "";
}

/* WHERE A SEASON IS HEADED: the wins (or points) a club has, as a solid bar, and the range nine runs in ten end in,
   as a band beyond it, on one line from nought to the most a season holds. */
function rcRangeHTML(sport, x, have, team) {
  const nba = sport === "nba", most = nba ? 82 : 168, [lo, hi] = x.proj || [];
  if (lo == null || hi == null) return "";
  const at = (v) => `${Math.max(0, Math.min(100, 100 * v / most)).toFixed(1)}%`;
  return `<div class="rc-span" style="${rcTone(team)}"><small>Projected ${nba ? "wins" : "points"}</small><b>${lo}–${hi}${
    x.mean != null ? ` <small>about ${Math.round(x.mean)}</small>` : ""}</b>
    <span class="rc-span-t" aria-hidden="true">${have != null ? `<i style="left:0;width:${at(have)}"></i>` : ""}<i class="rc-span-b" style="left:${at(lo)};right:calc(100% - ${at(hi)})"></i></span></div>`;
}

/* One conference's race for a member: every club, best chance first, each chance a number over its own bar in the
   club's colour; under each club where its season is headed. A club no run got in stands faded. */
function rcSeasonTeamsHTML(sport, d, c) {
  const ch = d.chances || {}, st = {};
  Object.values(d.standings || {}).forEach((v) => v.forEach((r) => { st[r.team] = r; }));
  const rows = (d.teams || []).filter((r) => r.conference === c && ch[r.team])
    .sort((a, b) => (ch[b.team].playoffs || 0) - (ch[a.team].playoffs || 0) || (ch[b.team].title || 0) - (ch[a.team].title || 0));
  if (!rows.length) return "";
  const nba = sport === "nba";
  const cell = (p, lead) => `<span class="rc-sv${lead ? " rc-sv-lead" : ""}"><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  const mini = (label, p) => `<span class="rc-mm"><small>${label}</small><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  return `<div class="rc-card rc-flush rc-race${nba ? " rc-race-nba" : ""} rc-wake">
    <div class="rc-conf-h">${escapeHtml(c)}</div>
    <div class="rc-row rc-sr rc-head"><span>Team</span><span>In</span><span>${nba ? "Play-in" : "Div"}</span><span>Conf</span><span>${nba ? "Title" : "Cup"}</span></div>
    ${rows.map((r) => {
      const x = ch[r.team], s = st[r.team] || {}, state = rcStateOf(d, r.team);
      const have = nba ? Number(String(r.record || "").split("-")[0]) : s.points;
      return `<details class="rc-team${x.playoffs < 0.005 ? " rc-gone" : ""}" data-rc-row="${escapeHtml(r.team)}" style="${rcTone(r.team)}">
        <summary class="rc-row rc-sr">
          <span class="rc-who">${teamMarkIn(sport, r.team, 26)}<span><b>${escapeHtml(rcName(sport, r.team))}</b>
            <small>${escapeHtml(r.record)}${state ? ` · <em class="rc-st${state === "in" ? "" : " rc-st-gold"}">${RC_STATE[state]}</em>`
              : `<span class="rc-dv"> · ${escapeHtml(rcDiv(r.division))}</span>`}</small></span></span>
          ${cell(x.playoffs, true)}${cell(nba ? x.playin : x.division)}${cell(x.conference)}${cell(x.title)}</summary>
        <div class="rc-games"><div class="rc-minis">${mini("Playoffs", x.playoffs)}${mini("Division", x.division)}${
          mini("Conference", x.conference)}${mini(nba ? "NBA title" : "Stanley Cup", x.title)}</div>
          ${rcRangeHTML(sport, x, Number.isFinite(have) ? have : null, r.team)}</div></details>`;
    }).join("")}
  </div>`;
}

/* The tables that decide the seeds: the NBA's conferences, in seed order (its divisions seed nothing), and the NHL's
   divisions, in points: a club straight in has its place in green, the play-in's and the wild cards' in gold, and the
   last place in is ruled off. */
function rcSeasonStandingsHTML(sport, d) {
  const st = d.standings || {}, keys = Object.keys(st);
  if (!keys.length) return "";
  const nba = sport === "nba", wild = {};
  Object.values(d.today || {}).forEach((e) => (e.wild_cards || []).forEach((w) => { wild[w.team] = w.seed; }));
  const cls = nba ? "rc-srow-nba" : "rc-srow-nhl";
  const pct = (r) => (r.pct != null ? Number(r.pct).toFixed(3).replace(/^0/, "") : "—");
  return `<div class="section-title">${nba ? "The conferences" : "The divisions"}
      <span class="sub">— ${nba ? "in seed order; 1–6 straight in, 7–10 into the play-in." : "in points; the top three of each are in, and the two best left in each conference take the wild cards (WC)."}</span></div>
    <div class="rc-cq"><div class="rc-duo">${keys.map((k) => `<div class="rc-card rc-flush rc-race">
      <div class="rc-conf-h">${escapeHtml(k)}</div>
      <div class="rc-row rc-srow ${cls} rc-head"><span>Team</span><span>${nba ? "W-L" : "Record"}</span>${nba ? `<span class="rc-x">Pct</span>` : "<span>Pts</span><span>RW</span>"}<span${nba ? "" : ` class="rc-x"`} title="The last ten games">L10</span><span class="rc-x">Streak</span><span>Diff</span></div>
      ${st[k].map((r, i) => {
        const n = nba ? r.seed : i + 1, sure = nba ? n <= 6 : n <= 3, near = nba ? n > 6 && n <= 10 : !!wild[r.team];
        const cut = nba ? (n === 6 || n === 10) : n === 3;
        const diff = Number(r.diff || 0), state = rcStateOf(d, r.team);
        return `<div class="rc-row rc-srow ${cls}${i === 0 ? " rc-first" : ""}${cut ? " rc-cut" : ""}${state === "out" ? " rc-gone" : ""}" style="${rcTone(r.team)}" data-rc-row="${
          escapeHtml(r.team)}"><span class="rc-who"><i class="rc-place${sure ? " rc-place-in" : near ? " rc-place-near" : ""}">${
          nba || sure ? n : near ? "WC" : ""}</i><span class="rc-bk-mark">${teamMarkIn(sport, r.team, 20)}${rcTick(state)}</span><span>${escapeHtml(rcName(sport, r.team))}</span></span>
          <span class="rc-p">${escapeHtml(r.record || "")}</span>${nba ? `<span class="rc-p rc-x">${pct(r)}</span>`
            : `<span class="rc-p rc-lead">${r.points ?? "—"}</span><span class="rc-p">${r.reg_wins ?? "—"}</span>`}
          <span class="rc-p${nba ? "" : " rc-x"}">${escapeHtml(r.last10_label || "—")}</span><span class="rc-p rc-x">${escapeHtml(r.streak_label || "—")}</span>
          <span class="rc-p rc-pd ${diff > 0 ? "pos" : diff < 0 ? "neg" : ""}">${diff > 0 ? "+" : ""}${Math.round(diff)}</span></div>`;
      }).join("")}</div>`).join("")}</div></div>`;
}

function seasonRaceHTML(sport, d) {
  const locked = rcLocked(d);
  const confs = Object.keys(d.today || {});
  const what = sport === "nba"
    ? "Every club’s chance to make the playoffs, land in the play-in, win the conference and win the title, and its projected wins."
    : "Every club’s chance to make the playoffs, win its division, win the conference and win the Stanley Cup, and its projected points.";
  const lineup = (c) => { const e = (d.today || {})[c] || {}; return (sport === "nba" ? (e.seeds || []).map((x) => x.team) : rcNhlLineup(e)).concat((e.hunt || []).map((x) => x.team)); };
  return `<p class="rc-note rc-lede">${plural(Number(d.games_played || 0).toLocaleString(), "game")} played, ${Number(d.games_left || 0).toLocaleString()} left in the regular season.</p>
    ${rcSeasonMineHTML(sport, d)}
    ${rcBoardHTML(sport, d, confs, 8, lineup)}
    ${sport === "nba" ? rcNbaBracketHTML(d) : rcNhlBracketHTML(d)}
    ${locked ? memberLockHTML("Our chances are for members", what)
      : `<div class="section-title">The race
          <span class="sub">— each club’s chances out of the same seasons the Futures page plays. Tap a club for its projected finish.</span></div>
        <div class="rc-cq"><div class="rc-grid rc-races">${confs.map((c) => rcSeasonTeamsHTML(sport, d, c)).join("")}${
          rcTitleHTML(sport, d.chances, sport === "nba" ? "To win the title" : "To win the Stanley Cup", (t) => rcName(sport, t))}</div></div>`}
    ${rcSeasonStandingsHTML(sport, d)}
    <p class="rc-note">Ties are broken by ${escapeHtml(d.tiebreakers || "the league’s own steps")}. The table is ${escapeHtml(d.source || "counted from our games")}.
      ${locked ? "" : `Each game left is played at our win chance off the ratings the Futures page uses; they stay where they
      are for the rest of the season. The playoffs are played out too, in the league’s own format.`}
      ${d.generated_at ? `Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.` : ""}</p>`;
}

/* ---------------- the NBA Cup ---------------- */

/* ONE GROUP: the table in the league's own order (the engine applies the
   tiebreakers, so the rows already stand as they would be read out), the
   differential in its own coloured column because it is the tiebreaker
   most often reached, and for a member each game left listed once, the side
   we favour with our chance and the margin we expect, since a margin is
   what moves the differential. */
function cupGroupHTML(name, rows, d, locked) {
  const ch = d.chances || {}, rem = d.remaining || {};
  const today = d.today || {};
  // NO ONE LEADS BEFORE A GAME IS PLAYED: at 0-0 the order is our rating's,
  // and a tag would put a claim on it (the 2026-10-30 audit, the night
  // before group play).
  const started = (d.played || 0) > 0;
  const leader = started ? (today.winners || {})[name] : "";
  const wild = started ? Object.values(today.wildcards || {}) : [];
  // Once group play is over the tags are results, and there is nothing left to play or to put a chance on.
  const over = !!(d.bracket || {}).set;
  const left = [];
  rows.forEach((r) => (rem[r.team] || []).forEach((g) => { if (g.home) left.push({ ...g, team: r.team }); }));
  return `<div class="rc-card rc-flush">
    <div class="rc-conf-h">${escapeHtml(name)}</div>
    <div class="rc-row rc-cup rc-head"><span>Team</span><span>W-L</span><span>Diff</span><span>Pts</span>${over ? "" : "<span>Left</span>"}${
      locked || over ? "" : "<span>Adv</span>"}</div>
    ${rows.map((r) => `<div class="rc-row rc-cup${r.team === leader ? " rc-first" : over && !wild.includes(r.team) ? " rc-gone" : ""}" style="${rcTone(r.team)}">
      <span class="rc-who">${teamMarkIn("nba", r.team, 22)}<span>${escapeHtml(teamNameIn("nba", r.team))}${
        r.team === leader ? `<small class="pos">${over ? "won the group" : "leads the group"}</small>`
          : wild.includes(r.team) ? `<small class="pos">${over ? "took the wild card" : "holds the wild card"}</small>` : ""}</span></span>
      <span class="rc-p">${r.w}-${r.l}</span>
      <span class="rc-p rc-pd ${r.pd > 0 ? "pos" : r.pd < 0 ? "neg" : ""}">${r.pd > 0 ? "+" : ""}${r.pd}</span>
      <span class="rc-p">${r.pf}</span>${over ? "" : `<span class="rc-p">${r.left}</span>`}
      ${locked || over ? "" : `<span class="rc-p rc-lead">${rcPct((ch[r.team] || {}).advance)}</span>`}</div>`).join("")}
    ${!locked && left.length ? `<details class="rc-left"><summary>Group games left, at our price<i class="rc-caret" aria-hidden="true"></i></summary>
      ${left.sort((x, y) => (x.date < y.date ? -1 : 1)).map((g) => `<span class="rc-game">${escapeHtml(rcDay(g.date))} ·
        ${escapeHtml(teamNameIn("nba", g.opp))} at ${escapeHtml(teamNameIn("nba", g.team))}
        <b>${escapeHtml(teamNameIn("nba", g.p >= 0.5 ? g.team : g.opp))} ${rcPct(Math.max(g.p, 1 - g.p))}</b>
        <small>by ${Math.abs(g.margin).toFixed(1)}</small></span>`).join("")}</details>` : ""}
  </div>`;
}

/* THE WILD CARD RACE, by conference: every club that is not leading its
   group, best record first, then the differential, then points — the
   league's order for the wild card, which has no head-to-head because the
   clubs come from different groups. The holder is the engine's own pick,
   so this list and the tag can never disagree about who holds it. */
function cupWildHTML(d) {
  const g = d.groups || {}, today = d.today || {};
  return ["East", "West"].map((conf) => {
    const leaders = Object.entries(today.winners || {}).filter(([k]) => k.startsWith(conf)).map(([, t]) => t);
    const rest = Object.entries(g).filter(([k]) => k.startsWith(conf)).flatMap(([, rows]) => rows)
      .filter((r) => !leaders.includes(r.team))
      .sort((a, b) => (b.w - b.l) - (a.w - a.l) || b.w - a.w || b.pd - a.pd || b.pf - a.pf).slice(0, 4);
    return `<div class="rc-card rc-flush"><div class="rc-conf-h">${conf} wild card</div>
      ${rest.map((r) => `<div class="rc-row rc-crow${(d.bracket || {}).set && (today.wildcards || {})[conf] !== r.team ? " rc-gone" : ""}"><span class="rc-who">${teamMarkIn("nba", r.team, 22)}
        <span>${escapeHtml(teamNameIn("nba", r.team))}${(d.played || 0) > 0 && (today.wildcards || {})[conf] === r.team ? `<small class="pos">${(d.bracket || {}).set ? "took it" : "holds it today"}</small>` : ""}</span></span>
        <span class="rc-p">${r.w}-${r.l}</span><span class="rc-p rc-pd ${r.pd > 0 ? "pos" : r.pd < 0 ? "neg" : ""}">${r.pd > 0 ? "+" : ""}${r.pd}</span></div>`).join("")}
    </div>`;
  }).join("");
}

/* TO WIN THE CUP: the clubs still in it, over the rounds somebody has yet to reach; a club that is out has no line,
   and a champion ends the section. */
function cupOddsHTML(d) {
  const ch = d.chances || {};
  const nm = (t) => teamNameIn("nba", t);
  const rows = Object.entries(ch).filter(([, c]) => c.cup > 0).sort((a, b) => b[1].cup - a[1].cup || b[1].advance - a[1].advance).slice(0, 10);
  if (!rows.length || (d.bracket || {}).champion) return "";
  const cols = [["advance", "Quarter&shy;finals"], ["semis", "Semi&shy;finals"], ["final", "Final"]].filter(([k]) => rows.some(([, c]) => c[k] < 1));
  return `<div class="section-title">To win the Cup
      <span class="sub">— our chances through every round, for the clubs still in it.</span></div>
    <div class="rc-cq"><div class="rc-duo rc-even">${rcTitleHTML("nba", Object.fromEntries(rows.map(([t, c]) => [t, { title: c.cup }])), "To lift the Cup", nm)}${
      cols.length ? `<div class="rc-card rc-flush rc-race rc-wake${cols.length > 2 ? " rc-sn3" : ""}" style="--n:${cols.length}">
      <div class="rc-row rc-sn rc-head"><span>To reach the</span>${cols.map(([, label]) => `<span>${label}</span>`).join("")}</div>
      ${rows.map(([t, c]) => `<div class="rc-row rc-sn" data-rc-row="${escapeHtml(t)}" style="${rcTone(t)}"><span class="rc-who">${teamMarkIn("nba", t, 26)}<b>${escapeHtml(nm(t))}</b></span>${
        cols.map(([k]) => `<span class="rc-sv"><b>${rcPct(c[k])}</b>${rcBar(c[k])}</span>`).join("")}</div>`).join("")}
    </div>` : ""}</div></div>`;
}

/* THE KNOCKOUT ROUNDS (engine/nbacup.bracket, 2026-11-03; Ethan, on the
   audit's "NBA Cup knockout bracket": "do all of them"). Each conference's
   quarterfinals (1 v 4 and 2 v 3, at the higher seed) and its semifinal (the
   winners, at the better seed's arena), then the final in Indianapolis —
   the scores as they land, the winner of each game in bold, the champion
   on top once there is one. While group play runs it is the bracket if it
   ended today. Our line on each game still to play is a member's
   (`bracket_lines`, emptied for anyone else). */
function cupBracketHTML(d) {
  const b = d.bracket || {};
  const confs = b.conferences || {};
  if (!confs.East || !confs.West) return "";
  // A club by the name the rest of the page has for it, so it fits its tile on a phone too, and its seed beside it in
  // every round it reaches (the engine gives a semifinal's once both its clubs are known, and the final's never).
  const nm = (t) => teamNameIn("nba", t), champ = b.champion;
  const seed = Object.fromEntries(["East", "West"].flatMap((c) => (confs[c].seeds || []).map((s) => [s.team, s.seed])));
  const where = (g) => (g.site === "home" ? (g.home && g.away ? `at the ${nm(g.home)}` : "at the better seed") : `in ${g.site}`);
  const game = (g, tbd) => rcKoGame("nba", d, g && { ...g, home_seed: seed[g.home], away_seed: seed[g.away] }, tbd, nm, g ? where(g) : "");
  // Each conference's side: its two quarterfinals (1 v 4, 2 v 3) feeding its semifinal; the West mirrors the
  // East across the final where there is room (race.css .rc-bk-mirror).
  const half = (c) => `<section class="rc-bk-conf rc-bk-${c === "East" ? "l" : "r"}" aria-label="The ${c}">
      <div class="rc-bk-k">${c}</div>${rcBkRoundsHTML("nba", [
        { title: "Quarterfinals",
          groups: [confs[c].quarterfinals.map((g) => game(g, ["", ""]))] },
        { title: "Semifinal",
          groups: [[game(confs[c].semifinal, ["Winner of 1 v 4", "Winner of 2 v 3"])]] }], c === "West")}</section>`;
  return `<div class="section-title">${b.set ? "The knockout rounds" : "If group play ended today"}
      <span class="sub">— ${b.set
        ? "the eight, the quarterfinals at the higher seed, each semifinal at the better seed’s arena, the final in Indianapolis."
        : "each conference’s group winners seeded by record, its wild card fourth; the quarterfinals at the higher seed."}</span></div>
    ${champ ? `<div class="rc-card rc-champ">${rcCupSVG()}${teamMarkIn("nba", champ, 34)}<b>${escapeHtml((d.names || {})[champ] || nm(champ))} win the NBA Cup</b></div>` : ""}
    <div class="rc-bk-wrap rc-stage"><div class="rc-bk rc-bk-ko">${half("East")}
      <section class="rc-bk-c" aria-label="The final"><div class="rc-bk-k">The final</div>${rcBkRoundsHTML("nba",
        [{ title: "Championship", groups: [[{ ...game(b.final, ["East champion", "West champion"]), cup: true }]] }])}</section>
      ${half("West")}</div>${rcLineKeyHTML(d)}</div>`;
}

function cupHTML(d) {
  const locked = rcLocked(d);
  // Once group play is over the bracket leads the page; before, it follows
  // the groups as the bracket if group play ended today.
  const set = !!((d.bracket || {}).set);
  const g = d.groups || {};
  const ko = d.knockouts || {};
  // Each round's nights, both of a two-night round (the bracket's own).
  const nights = (d.bracket || {}).nights || {};
  const span = (k) => ((nights[k] || []).length ? nights[k] : [ko[k]]).filter(Boolean).map(rcDay).join(" – ");
  const win = d.window || [];
  const started = (d.played || 0) > 0;
  return `<p class="rc-note rc-lede">${started ? `${plural(d.played, "group game")} played, ${d.games_left} left` : "Group play has not started"}
      · group nights ${escapeHtml(rcDay(win[0]))} – ${escapeHtml(rcDay(win[1]))} · quarterfinals ${escapeHtml(span("quarterfinals"))}
      and semifinals ${escapeHtml(span("semifinals"))} at the better seed’s arena · the final ${escapeHtml(rcDay(ko.final))}, Indianapolis.</p>
    ${set ? cupBracketHTML(d) : ""}
    <div class="section-title">The groups
      <span class="sub">— each group’s winner goes through, and the best of the rest in each conference.</span></div>
    <div class="rc-grid rc-groups">${Object.entries(g).map(([name, rows]) => cupGroupHTML(name, rows, d, locked)).join("")}</div>
    <div class="section-title">The wild card race
      <span class="sub">— no head-to-head here: record, then point differential, then points.</span></div>
    <div class="rc-grid rc-groups">${cupWildHTML(d)}</div>
    ${set ? "" : cupBracketHTML(d)}
    <div class="rc-card rc-tie"><b>How a tie is broken</b>
      <ol class="rc-tb">${(d.tiebreakers || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ol>
      <p class="rc-note">A group game that goes to overtime counts zero in the differential, so a team cannot run it up
        in extra time — and its overtime points count toward nothing.</p></div>
    ${(d.bracket || {}).champion ? "" : locked ? memberLockHTML("Our chances are for members",
      "Every team’s chance to win its group, take the wild card, reach the final and win the Cup — every group game left at our price and margin, and our line on every knockout game.")
      : cupOddsHTML(d)}
    ${d.generated_at ? `<p class="rc-note">Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.</p>` : ""}`;
}

/* ---------------- college basketball: the NCAA tournament ----------------
   Ethan, 2026-11-14: "make it like nba cup and shit I want all the features
   like this is a complete sport." engine/ncaarace plays the season out: the
   field if it ended today, the bubble and the conference races are free;
   each school's chances, its games ahead at our price, the games that swing
   the field and our line on every tournament game are members'. From
   selection Sunday the page is the bracket itself, off the scoreboard. */

/* A school's name as a reader knows it ("Duke", not "Blue Devils"): the
   board's table first (every school a build has seen), then the race's own
   names, then the code. */
function ncNm(d, t) {
  if (!t) return "";
  const c = ((typeof teamsForSport === "function" && teamsForSport("cbb")) || {})[t];
  return (c && (c.short || c.name)) || ((d && d.names) || {})[t] || String(t);
}

/* One place in a projected region, a tile in its school's colour: the mark, the seed and the name, and under them its
   place in the poll, its record and "auto" for today's automatic bid. A First Four pair is both schools on one tile. */
function ncTile(d, rows, seed) {
  if (!rows || !rows.length) return `<div class="rc-rg-t"><span></span><span><b><i class="rc-bk-seed">${seed}</i>To be decided</b></span></div>`;
  const [a, b] = rows;
  const rec = (r) => `<span class="rc-rec">${escapeHtml(r.record || "")}</span>`;
  return `<div class="rc-rg-t" style="${rcTone(a.team)}">${teamMarkIn("cbb", a.team, 24)}<span><b><i class="rc-bk-seed">${seed}</i>${escapeHtml(ncNm(d, a.team))}${
    b ? ` / ${escapeHtml(ncNm(d, b.team))}` : ""}</b><small>${b ? `<span class="rc-tag">First Four</span> ${rec(a)}, ${rec(b)}`
      : `${a.rank ? `#${a.rank} · ` : ""}${rec(a)}${a.bid === "auto" ? `<span class="rc-tag">auto</span>` : ""}`}</small></span></div>`;
}

/* THE FIELD IF THE SEASON ENDED TODAY: four regions, each named for its 1
   seed (the committee names the real ones on selection Sunday), each with
   its eight first-round games in bracket order, a game to a line; the last
   four's stage under the cup in the middle of them. */
function ncFieldHTML(d) {
  const t = d.today || {};
  const rows = t.field || [];
  if (!rows.length) return "";
  const by = [{}, {}, {}, {}];
  rows.forEach((r) => {
    if (r.region == null || !r.seed || !by[r.region]) return;
    (by[r.region][r.seed] = by[r.region][r.seed] || []).push(r);
  });
  const fr = (d.format || {}).first_round || [[1, 16], [8, 9], [5, 12], [4, 13], [6, 11], [3, 14], [7, 10], [2, 15]];
  const tops = t.region_tops || [];
  const auto = (d.format || {}).auto || 0;
  // Whose "#7" it is: ESPN's poll when the build read it (engine/ncaarace `poll`).
  const pn = (d.poll || {}).name;
  const poll = pn && pn !== "the scoreboard's" ? `; the # under a school is its place in the ${escapeHtml(pn)}` : "";
  const nt = d.nights || {};
  const day = (k) => { const x = [].concat(nt[k] || [])[0]; return x ? escapeHtml(rcDay(x)) : ""; };
  const region = (i) => `<div class="rc-rg" style="${rcTone(tops[i])}">
      <div class="rc-rg-h">${tops[i] ? teamMarkIn("cbb", tops[i], 26) : ""}<b>${tops[i] ? `${escapeHtml(ncNm(d, tops[i]))}’s region` : `Region ${i + 1}`}</b></div>
      ${fr.map(([a, b]) => `<div class="rc-rg-m">${ncTile(d, by[i][a], a)}${ncTile(d, by[i][b], b)}</div>`).join("")}
    </div>`;
  return `<div class="section-title">If the season ended today
      <span class="sub">— ${auto} conference leaders as the automatic bids (“auto”), the rest at large by our selection score, seeded on the S-curve${poll}.</span></div>
    <div class="rc-bk-wrap rc-stage"><div class="rc-rgs">${region(0)}${region(1)}
      <div class="rc-rg-c">${rcCupSVG()}<p><b>The Final Four</b>The four regions’ winners${d.site ? ` in ${escapeHtml(d.site)}` : ""}${
        day("f4") ? `, ${day("f4")}` : ""}${day("final") ? `; the title game ${day("final")}` : ""}.</p></div>
      ${region(2)}${region(3)}</div></div>`;
}

/* THE BUBBLE: the last four in and the first four out, either side of the cut. */
function ncBubbleHTML(d) {
  const t = d.today || {};
  const list = (title, rows, cls) => (rows && rows.length) ? `<div class="rc-bub${cls}"><b>${title}</b>
    <ol>${rows.map((r) => `<li class="rc-rg-t" style="${rcTone(r.team)}">${teamMarkIn("cbb", r.team, 24)}<span><b>${escapeHtml(ncNm(d, r.team))}</b><small><span class="rc-rec">${
      escapeHtml(r.record || "")}</span> · ${escapeHtml(r.conf || "")}</small></span></li>`).join("")}</ol></div>` : "";
  const inside = list("Last four in", t.last_four_in, "");
  const out = list("First four out", t.first_four_out, " rc-bub-out") + list("Next four out", t.next_four_out, " rc-bub-far");
  return inside || out ? `<div class="section-title">The bubble
      <span class="sub">— either side of the cut today. The last four in play the First Four in Dayton.</span></div>
    <div class="rc-cq"><div class="rc-bubs">${inside}${inside && out ? `<i class="rc-bub-cut"><span>the cut</span></i>` : ""}${out}</div></div>` : "";
}

/* THE CONTENDERS: every school in today's field and the likeliest of the
   rest, each one's chances, and under it its next games at our price. The
   first NC_SHOWN are open; the rest — mostly one-bid leagues' hopefuls,
   each at its conference's automatic bid — fold under one line. */
const NC_SHOWN = 36;
function ncTeamsHTML(d) {
  const ch = d.chances || {}, rem = d.remaining || {};
  const rows = (d.teams || []).filter((r) => ch[r.team]);
  if (!rows.length) return "";
  const cell = (p, lead) => `<span class="rc-sv${lead ? " rc-sv-lead" : ""}"><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  const mini = (label, p) => `<span class="rc-mm"><small>${label}</small><b>${rcPct(p)}</b>${rcBar(p)}</span>`;
  const one = (r) => {
        const c = ch[r.team];
        const games = rem[r.team] || [];
        return `<details class="rc-team" data-rc-row="${escapeHtml(r.team)}" style="${rcTone(r.team)}">
          <summary class="rc-row rc-sr">
            <span class="rc-who">${teamMarkIn("cbb", r.team, 26)}<span><b>${r.rank ? `#${r.rank} ` : ""}${escapeHtml(ncNm(d, r.team))}</b>
              <small><span class="rc-rec">${escapeHtml(r.record)}</span> · ${escapeHtml(r.conf || "")}</small></span></span>
            ${cell(c.field, true)}${cell(c.top4)}${cell(c.f4)}${cell(c.title)}</summary>
          <div class="rc-games">
            <div class="rc-minis">${mini("Auto bid", c.auto)}${mini("Top 4 seed", c.top4)}${mini("Sweet 16", c.s16)}${mini("Final Four", c.f4)}</div>
            ${games.length ? games.map((g) => `<span class="rc-game">${escapeHtml(rcDay(g.date))} ·
              ${g.home || g.neutral ? "vs" : "at"} ${escapeHtml(ncNm(d, g.opp))}
              <b class="${g.p >= 0.5 ? "pos" : "neg"}">${rcPct(g.p)}</b></span>`).join("")
              : `<span class="rc-game">No regular-season games left.</span>`}
            <p class="rc-note">Projected ${c.proj ? `${c.proj[0]}–${c.proj[1]}` : "—"}${
              c.conf_proj ? `, ${c.conf_proj[0]}–${c.conf_proj[1]} in its conference` : ""}${
              c.seed != null ? ` · average seed ${c.seed} when in` : ""}.</p>
          </div></details>`;
  };
  const shown = rows.slice(0, NC_SHOWN), rest = rows.slice(NC_SHOWN);
  return `<div class="section-title">The contenders
      <span class="sub">— each school’s chance to make the field, earn a top-four seed, reach the Final Four and win it all. Tap a school.</span></div>
    <div class="rc-cq"><div class="rc-wide">${rcTitleHTML("cbb", ch, "To win the national title", (t) => ncNm(d, t))}</div>
      <div class="rc-duo rc-halves">${[shown.slice(0, Math.ceil(shown.length / 2)), shown.slice(Math.ceil(shown.length / 2))].map((list, i) => (list.length ? `<div class="rc-card rc-flush rc-race rc-wake">
      <div class="rc-row rc-sr rc-head"><span>School</span><span>Field</span><span>Top 4</span><span>Final 4</span><span>Title</span></div>
      ${list.map(one).join("")}</div>` : "")).join("")}</div>
      ${rest.length ? `<details class="rc-card rc-flush rc-more"><summary>Every other school with a chance (${rest.length})<i class="rc-caret" aria-hidden="true"></i></summary>
        ${rest.map(one).join("")}</details>` : ""}</div>`;
}

/* THE GAMES THAT SWING IT: the coming days' games that move the field
   most, each school they move and its chance either way, the better way
   green — a team not in the game is listed only when the move is too big
   for chance (engine/ncaarace.swings). */
function ncSwingHTML(d) {
  const sw = d.swing || [];
  if (!sw.length) return "";
  return `<div class="section-title">The games that swing it
      <span class="sub">— the next few days’ games that move the bubble most: each school’s chance to make the field, either way the game goes.</span></div>
    <div class="rc-grid">${sw.map((g) => rcSwingCardHTML("cbb", g, (t) => ncNm(d, t), "To get in")).join("")}</div>`;
}

/* EVERY CONFERENCE'S RACE: its schools by conference record, today's leader
   (or, once its tournament is played, its champion) marked; for a member,
   each school's chance at the automatic bid. Folded, one line each. */
function ncConfHTML(d, locked) {
  const cs = d.conferences || {};
  const keys = Object.keys(cs);
  if (!keys.length) return "";
  const bids = d.bids || {};
  return `<div class="section-title">The conference races
      <span class="sub">— by conference record. Every conference’s tournament champion goes in automatically.</span></div>
    <div class="rc-cq"><div class="rc-duo rc-folds">${keys.map((k) => {
      const c = cs[k];
      const lead = c.champion || c.leader;
      return `<details class="rc-card rc-flush rc-conf">
        <summary class="rc-conf-h"><span>${escapeHtml((c.name || k).replace(/ Conference$/, ""))}</span>${lead ? `<span class="rc-conf-w">${teamMarkIn("cbb", lead, 20)}<b>${
          escapeHtml(ncNm(d, lead))}</b><small>${c.champion ? "won it" : "leads"}</small></span>` : ""}<i class="rc-caret" aria-hidden="true"></i></summary>
        ${c.auto_bid === false ? `<p class="rc-note rc-pad">No automatic bid to the tournament.</p>` : ""}
        <div class="rc-row rc-crow rc-head"><span>School</span><span>Conf</span><span>All</span>${locked ? "" : "<span>Bid</span>"}</div>
        ${(c.teams || []).map((r, i) => `<div class="rc-row rc-crow${r.team === lead ? " rc-first" : ""}" style="${rcTone(r.team)}">
          <span class="rc-who"><i class="rc-place">${i + 1}</i>${teamMarkIn("cbb", r.team, 20)}<span>${r.rank ? `#${r.rank} ` : ""}${escapeHtml(ncNm(d, r.team))}${
            r.out ? "<small>out of its tournament</small>" : ""}</span></span>
          <span class="rc-p">${escapeHtml(r.conf_record)}</span><span class="rc-p">${escapeHtml(r.record)}</span>${
          locked ? "" : `<span class="rc-p">${r.team === c.champion ? "in" : rcPct(bids[r.team] || 0)}</span>`}</div>`).join("")}
      </details>`;
    }).join("")}</div></div>`;
}

/* ONE BRACKET GAME: both schools with their seeds and, once it is played,
   the score with the winner bold; our line on a game still to play is a
   member's. A side not yet decided says where it comes from. */
function ncSlotSide(d, team, seed, score, won, tbd) {
  if (!team) return `<div class="rc-side rc-empty"><span></span><span class="rc-seed">${seed || ""}</span><span class="rc-name">${escapeHtml(tbd || "To be decided")}</span></div>`;
  return `<div class="rc-side${won === true ? " rc-won" : won === false ? " rc-lost" : ""}">${teamMarkIn("cbb", team, 22)}
    <span class="rc-seed">${seed || ""}</span><b class="rc-name">${escapeHtml(ncNm(d, team))}</b>
    ${score != null ? `<span class="rc-score">${escapeHtml(String(Math.round(score)))}</span>` : ""}</div>`;
}
function ncSlotHTML(d, s, tbd, where) {
  if (!s) return "";
  const line = s.id ? (d.bracket_lines || {})[s.id] : null;
  const done = !!s.w;
  const note = [where || "", s.date ? rcDay(s.date) : "", done ? "final score" : ""].filter(Boolean).join(" · ");
  return `<div class="rc-match rc-ko${done ? " rc-done" : ""}">
    ${ncSlotSide(d, s.a, s.sa, s.as, done ? s.w === s.a : null, (tbd || [])[0])}
    ${ncSlotSide(d, s.b, s.sb, s.bs, done ? s.w === s.b : null, (tbd || [])[1])}
    ${note || (line && !done) ? `<span class="rc-host">${escapeHtml(note)}${
      line && !done ? `${note ? " · " : ""}our line ${escapeHtml(ncNm(d, line.home))} <b>${rcPct(line.p_home)}</b>` : ""}</span>` : ""}</div>`;
}

/* THE BRACKET, FROM SELECTION SUNDAY: the First Four, each region's four
   rounds, the Final Four and the title game, every result as it lands and
   the champion on top; then each school's chance to go on, for members. */
function ncBracketHTML(d, locked) {
  const b = d.bracket || {};
  const nights = d.nights || {};
  const span = (k) => [].concat(nights[k] || []).map(rcDay).join(" – ");
  const ROUND = [["r64", "First round"], ["r32", "Second round"], ["s16", "Sweet 16"], ["e8", "Elite Eight"]];
  const ch = d.chances || {};
  const seeds = b.seeds || {};
  const alive = Object.keys(seeds).filter((t) => ch[t]).sort((x, y) => (ch[y].title || 0) - (ch[x].title || 0)
    || (ch[y].f4 || 0) - (ch[x].f4 || 0));
  const odds = locked ? memberLockHTML("Our chances are for members",
      "Each school’s chance to reach the second round, the Sweet 16, the Elite Eight and the Final Four and to win it all — and our line on every tournament game still to play.")
    : `<div class="section-title">Our chances
        <span class="sub">— each of the 68 to reach each round and win it all, every result in kept.</span></div>
      <div class="rc-card rc-flush">
        <div class="rc-row rc-head"><span>School</span><span>R32</span><span>S16</span><span>E8</span><span>F4</span><span>Title</span></div>
        ${alive.map((t) => {
          const c = ch[t];
          return `<div class="rc-row"><span class="rc-who">${teamMarkIn("cbb", t, 20)}<span><b>${seeds[t][0]} ${escapeHtml(ncNm(d, t))}</b>
            <small>${escapeHtml(seeds[t][1])}</small></span></span>
            <span class="rc-p">${rcPct(c.r32)}</span><span class="rc-p">${rcPct(c.s16)}</span><span class="rc-p">${rcPct(c.e8)}</span>
            <span class="rc-p">${rcPct(c.f4)}</span><span class="rc-p rc-lead">${rcPct(c.title)}</span></div>`;
        }).join("")}
      </div>`;
  const semis = b.semis || [];
  return `${b.champion ? `<div class="rc-card rc-champ">${teamMarkIn("cbb", b.champion, 28)}<b>${escapeHtml(ncNm(d, b.champion))} win the national championship</b></div>` : ""}
    ${(b.first_four || []).length ? `<div class="section-title">The First Four · ${escapeHtml(span("first_four"))}
        <span class="sub">— in Dayton; each winner takes its place in the first round.</span></div>
      <div class="rc-grid">${b.first_four.map((s) => ncSlotHTML(d, s, null, `${s.region || ""} ${s.sa} seed`.trim())).join("")}</div>` : ""}
    ${(b.regions || []).map((reg) => `<div class="section-title">The ${escapeHtml(reg.name)} region</div>
      <div class="rc-brk">${reg.rounds.map((rnd, k) => `<div class="rc-col"><div class="rc-col-h">${ROUND[k][1]} · ${escapeHtml(span(ROUND[k][0]))}</div>
        ${rnd.map((s) => ncSlotHTML(d, s, k ? ["Winner of the game before", "Winner of the game before"] : ["First Four winner", "First Four winner"])).join("")}</div>`).join("")}</div>`).join("")}
    <div class="section-title">The Final Four · ${escapeHtml(d.site || "")}
      <span class="sub">— ${semis.length ? semis.map((p) => `${escapeHtml(p[0])} against ${escapeHtml(p[1])}`).join(", ") : ""}${
        b.semis_from === "ours" ? " (our reading of the committee’s order until the scoreboard lists the games)" : ""}.</span></div>
    <div class="rc-brk">
      <div class="rc-col"><div class="rc-col-h">National semifinals · ${escapeHtml(span("f4"))}</div>
        ${(b.final_four || []).map((s, i) => ncSlotHTML(d, s, semis[i] ? [`${semis[i][0]} champion`, `${semis[i][1]} champion`] : [])).join("")}</div>
      <div class="rc-col"><div class="rc-col-h">National championship · ${escapeHtml(span("final"))}</div>
        ${ncSlotHTML(d, b.final, ["Semifinal winner", "Semifinal winner"])}</div>
    </div>
    ${odds}`;
}

function ncNoteHTML(d, locked) {
  const a = d.assumptions || {};
  const built = d.generated_at ? ` Built ${escapeHtml(String(d.generated_at).replace("T", " ").slice(0, 16))}.` : "";
  return `<p class="rc-note">The 2026–27 tournament: 68 teams, every Division I conference’s tournament champion and
      the committee’s at-large picks, seeded 1–16 in four regions; the First Four in Dayton, then six rounds to the
      title game in ${escapeHtml(d.site || "the Final Four’s city")}. ${locked ? "" : `Our selection score is a stand-in for the
      committee: our rating plus ${a.resume_points || 1.5} points for every win above what the
      ${a.bubble_rank || 45}th-best team would manage against the same schedule. On the last three seasons it named 104 of
      the 110 teams the committee took at large and seeded the field within 0.7 of a line on average. Conference
      tournaments not yet played are stood in for by each conference’s top eight, and the committee’s rule against early
      meetings of conference rivals is not modelled.`}${d.prior && d.prior.schools === 0
        ? " Last season’s games are not on the box yet, so every school started this season even."
        : ""}${built}</p>`;
}

function ncaaHTML(d) {
  const locked = rcLocked(d);
  if (d.bracket && d.bracket.set) return ncBracketHTML(d, locked) + ncConfHTML(d, locked) + ncNoteHTML(d, locked);
  const nt = d.nights || {};
  return `<p class="rc-note rc-lede">${plural(d.played || 0, "game")} played, ${Number(d.games_left || 0).toLocaleString()} left
      before the conference tournaments · Selection Sunday ${escapeHtml(rcDay(nt.selection))} · the Final Four
      ${escapeHtml(rcDay([].concat(nt.f4 || [])[0]))}${d.site ? `, ${escapeHtml(d.site)}` : ""}.</p>
    ${ncFieldHTML(d)}
    ${ncBubbleHTML(d)}
    ${locked ? memberLockHTML("Our chances are for members",
      "Every contender’s chance to make the field, earn a top-four seed, reach the Sweet 16 and the Final Four and win it all — each game it has ahead at our price, every school’s chance at its conference’s automatic bid, and the games that swing the bubble.")
      : ncTeamsHTML(d) + ncSwingHTML(d)}
    ${ncConfHTML(d, locked)}
    ${ncNoteHTML(d, locked)}`;
}
