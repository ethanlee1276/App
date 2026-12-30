/* THE DETAIL PAGES — loaded the first time a game, a pick or a play-by-play page opens (app.js loadRoom,
   2026-10-24): a game's page and its written report, a pick's own page, and the play-by-play page.
   A classic script like app.js: it shares the page's globals, and each
   page's renderer here replaces app.js's stub of the same name. Every
   declaration was moved whole out of app.js, in order, with its own
   comments: nothing outside these pages calls any of it (chosen by
   TypeScript's own reading of the file, and checked by name against every
   other script and page). */
/* INACTIVES, 90 MINUTES BEFORE KICKOFF (every research write-up, 2026-10-07:
   "inactives come out about 6:45 PM ET — confirm Otton and Godwin are
   active"). The NFL posts them 90 minutes out; the game page says when,
   while the game is still ahead. The bare "HH:MM" kickoff is Eastern. */
function inactivesNote(g) {
  if (state.sport !== "nfl" || !g || !g.kickoff) return "";
  const st = String((g.live || {}).state || "scheduled");
  if (!["scheduled", "pre", "upcoming"].includes(st)) return "";
  // In the reader's own zone where the game's day makes the kickoff an instant (decision 13, 2026-11-21).
  const t = typeof etInstant === "function" ? etInstant(g.date, g.kickoff) : NaN;
  if (Number.isFinite(t)) return ` · <span class="gp-inactives">inactives ${escapeHtml(tzTime(t - 90 * 60e3))}</span>`;
  const m = /^(\d{1,2}):(\d{2})/.exec(String(g.kickoff));
  if (!m) return "";
  let mins = (+m[1]) * 60 + (+m[2]) - 90;
  if (mins < 0) mins += 24 * 60;
  const h = Math.floor(mins / 60), mm = String(mins % 60).padStart(2, "0");
  const ap = h >= 12 ? "PM" : "AM";
  return ` · <span class="gp-inactives">inactives ${(h % 12) || 12}:${mm} ${ap} ET</span>`;
}

function pulledAgo(iso) {
  const t = Date.parse(iso || "");
  if (!isFinite(t)) return "";
  const m = Math.max(0, Math.round((Date.now() - t) / 60000));
  // Units in words: the head is set in capitals, and "44m ago" read as "44M AGO" (walk 8, 2026-11-18).
  const d = Math.round(m / 1440);
  return m < 1 ? "just now" : m < 60 ? `${m} min ago` : m < 1440 ? `${Math.round(m / 60)} hr ago` : `${d} day${d === 1 ? "" : "s"} ago`;
}

function crowdLinesHTML(g, c) {
  const rows = [];
  const pct = pctPrice;
  // Polymarket's and, since 2026-09-27, Kalshi's (engine/crowd.kalshi_lines).
  for (const [cover, over, venue] of [["poly_home_cover", "poly_over", "Polymarket"],
                                      ["kalshi_home_cover", "kalshi_over", "Kalshi"]]) {
    if (c[cover] != null && c.spread_home_line != null) {
      const hl = Number(c.spread_home_line);
      const homeGives = hl < 0;
      const fav = homeGives ? g.home : g.away;
      const p = homeGives ? c[cover] : 1 - c[cover];
      rows.push({ bet: `<b>${escapeHtml(teamName(fav))} ${MINUS}${Math.abs(hl).toFixed(1)}</b> covers ${pct(p)}`, venue });
    }
    if (c[over] != null && c.total_line != null) {
      rows.push({ bet: `<b>Over ${Number(c.total_line).toFixed(1)}</b> ${pct(c[over])}`, venue });
    }
  }
  /* THE SAME LINE AT THE SAME PRICE ON BOTH IS ONE LINE (walk 14, 2026-11-18): the Colts–Texans page read "Over
     44.5 49% (+106) on Polymarket" and then the same words "on Kalshi". Said once, naming both. */
  const seen = new Map();
  rows.forEach((r) => (seen.has(r.bet) ? seen.get(r.bet).push(r.venue) : seen.set(r.bet, [r.venue])));
  return seen.size ? `<ul class="gp-crowd-lines">${[...seen].map(([bet, venues]) => `<li>${bet}
        <span class="mini">on ${venues.join(" and ")}</span></li>`).join("")}</ul>` : "";
}

/* WHERE THE MONEY IS GOING (engine/moneysplit). Ethan, 2026-09-28, with
   DraftKings' "% of bets placed" bars beside our game page: show "what
   percent of money is on what team and on what spread and on what
   Moneyline." A book's split is its own customers' and has no free feed,
   so these are the prediction markets' — Kalshi's and Polymarket's public
   tapes, the side each trade's taker bought — and the section says so.
   Away on the left, as the sportsbooks draw it. */
function gameMoneyHTML(g) {
  const m = (g && g.money) || null;
  if (!m || !(m.ml || m.spread || m.total)) return "";
  const pct = (p) => `${Math.round(Number(p) * 100)}%`;
  const num = (x) => `${x > 0 ? "+" : x < 0 ? MINUS : ""}${Math.abs(Number(x)).toFixed(1)}`;
  const usd = (x) => `$${Math.round(Number(x) || 0).toLocaleString("en-US")}`;
  const row = (kind, l, lk, r, rk, s) => {
    const lp = Number(s[lk]), rp = Number(s[rk]);
    return `<div class="gp-money-row">
      <div class="gp-money-top"><span><b>${pct(lp)}</b> ${escapeHtml(l)}</span>
        <span class="gp-money-kind">${kind}</span>
        <span>${escapeHtml(r)} <b>${pct(rp)}</b></span></div>
      <div class="gp-money-bar" role="img" aria-label="${escapeAttr(`${kind}: ${pct(lp)} of the money on ${l}, ${pct(rp)} on ${r}`)}">
        <i class="l" style="width:${(lp * 100).toFixed(1)}%"></i><i class="r" style="width:${(rp * 100).toFixed(1)}%"></i></div>
      <div class="gp-money-sub"><span>${pct(s[`${lk}_bets`])} of trades</span>
        <span>${usd(s.usd)} on ${Number(s.n).toLocaleString("en-US")} trades</span>
        <span>${pct(s[`${rk}_bets`])} of trades</span></div>
    </div>`;
  };
  const rows = [];
  if (m.ml) rows.push(row("Moneyline", g.away, "away", g.home, "home", m.ml));
  if (m.spread && m.spread.line != null) {
    const hl = Number(m.spread.line);
    rows.push(row("Spread", `${g.away} ${num(-hl)}`, "away", `${g.home} ${num(hl)}`, "home", m.spread));
  }
  if (m.total && m.total.line != null) {
    const t = Number(m.total.line).toFixed(1);
    rows.push(row("Total", `Over ${t}`, "over", `Under ${t}`, "under", m.total));
  }
  const venues = (m.venues || []).join(" and ") || "the prediction markets";
  return `<div class="gp-money">
    <div class="gp-crowd-head">Where the money is going <span class="mini">· % of money</span></div>
    ${rows.join("")}
    <p class="mini gp-money-note">From traders on ${escapeHtml(venues)}, not sportsbook customers: each trade
      counts for the side its buyer took, over each market’s latest trades before kickoff${m.at
        ? ` · updated ${escapeHtml(m.at)}` : ""}.</p>
  </div>`;
}

function crowdStripHTML(g) {
  const c = (g && g.crowd) || null;
  if (!c) return "";
  const cells = [["kalshi", "Kalshi"], ["polymarket", "Polymarket"], ["books", "Books"]]
    .filter(([k]) => c[k] != null);
  const lines = crowdLinesHTML(g, c);
  if (!cells.some(([k]) => k === "kalshi" || k === "polymarket")) {
    return lines ? `<div class="gp-crowd"><div class="gp-crowd-head">The prediction markets on this line</div>${lines}</div>` : "";
  }
  const pct = pctPrice;
  // THE GAP, ALWAYS (V-9). It used to print only at 3 points or more, so
  // "the markets agree" and "we did not say" looked the same.
  const gap = c.gap_pts == null ? ""
    : Math.abs(c.gap_pts) < 0.5
    ? `<p class="mini gp-crowd-gap">The prediction markets and the books agree on this one (within half a point).</p>`
    : `<p class="mini gp-crowd-gap">The prediction markets rate ${escapeHtml(teamName(c.gap_pts > 0 ? g.home : g.away))}
        ${Math.abs(c.gap_pts).toFixed(1)} points higher than the books do.</p>`;
  const when = pulledAgo(c.at);
  return `<div class="gp-crowd"><div class="gp-crowd-head">Win chance, every market${
      when ? ` <span class="mini">· exchange prices pulled ${escapeHtml(when)}</span>` : ""}</div>
    <table class="gp-crowd-t"><thead><tr><th scope="col" aria-label="Team"></th>${
      cells.map(([, l]) => `<th scope="col">${l}</th>`).join("")}</tr></thead>
    <tbody>${[["away", (p) => 1 - p], ["home", (p) => p]].map(([side, f]) => `<tr><th scope="row">${
      escapeHtml(teamName(g[side]))}</th>${cells.map(([k]) => `<td>${pct(f(c[k]))}</td>`).join("")}</tr>`).join("")}</tbody>
    </table>${gap}${lines}</div>`;
}
/* A COLLEGE GAME WHOSE PLAYER PROPS ARE NOT BOUGHT (9 December 2026; the owner: college basketball is "not getting
   any ... game report picks"). A college night is 50 to 150 games and the pull prices players on its biggest only
   (nba_build.college_board_games: the ranked teams and the power conferences first, eight a pull), which the board
   names in `board_games`. Every other game's page said "No prop prices for this game yet" and "Books usually post
   them on game day", a promise that never came true for it, since the pull never asks for its props. Such a game,
   still to tip, says so instead and how many games were bought (a bought game leaves the list once it tips, so a
   started one is never said to be unbought). Returns that count, or 0 where the game is bought or not a college
   game still to tip. */
function unboughtCollege(g) {
  const d = state.data || {};
  const bought = d.board_games;
  const st = ((g && g.live) || {}).state;
  if (state.sport !== "cbb" || !g || !Array.isArray(bought) || !bought.length || st === "live" || st === "final") return 0;
  return bought.includes(`${g.away}@${g.home}`) ? 0 : bought.length;
}
/* A STARTED GAME'S PICKS (engine/reportkeep, 2026-11-16; Ethan: "I want the
   parlay tab to still be there after the game, and people can go back and see
   ... if the picks hit or not"). The board takes a game's picks down at its
   start; the build keeps the ones this page drew (`kept_picks`), and where the
   board's own lists have none for the game, the page draws those, each saying
   how it went. */
function keptPicksFor(g) {
  return (((state.data || {}).kept_picks) || {})[`${g.away}@${g.home}`] || null;
}
//: The one board's rows kept from before this game's start (keptPicksFor).
function obKeptRows(g) {
  const kept = keptPicksFor(g);
  return ((kept && kept.likely) || []).filter(showableLikelyRow);
}
//: The one board's rows on this game: the board's own, else the ones kept from before its start.
function obRowsFor(g) {
  const own = oneBoardAllRows().filter((r) => r.game === `${g.away}@${g.home}`);
  return own.length ? own : obKeptRows(g);
}
function obGameHTML(g) {
  const k = `${g.away}@${g.home}`;
  const own = oneBoardAllRows().filter((r) => r.game === k);
  const rows = own.length ? own : obKeptRows(g);
  if (!rows.length) return "";
  return `<div id="gp-sec-matchup" class="matchup-picks one-board"><div class="section-title">Most likely · this game
      <span class="sub">— every pick in this game, with the four checks behind its tier</span></div>
    ${obTierSections(rows, { sort: false })}</div>`;
}
function gpMatchupHTML(g) {
  if (oneBoardOn()) return obGameHTML(g);
  const m = ((state.data || {}).matchup_picks || []).find((x) => x && x.away === g.away && x.home === g.home);
  if (!m || !((m.td || []).length || (m.props || []).length)) return "";
  return `<div id="gp-sec-matchup" class="matchup-picks"><div class="section-title">Matchup picks
      <span class="sub">— this game broken down offense against defense: its scorers, and the
      yards and catches for who could shine or struggle, where our number agrees</span></div>
    ${matchupGameHTML(m, { head: false })}</div>`;
}
function matchupPickCount(g) {
  if (oneBoardOn()) {
    const own = oneBoardAllRows().filter((r) => r.game === `${g.away}@${g.home}`);
    return own.length || obKeptRows(g).length;
  }
  const m = ((state.data || {}).matchup_picks || []).find((x) => x && x.away === g.away && x.home === g.home);
  return m ? (m.td || []).length + (m.props || []).length : 0;
}

/* The last N games, with the context the bar chart cannot draw. A bar
   says how big; this says who against, where, and in what weather —
   which is the difference between "he went under twice" and "he went
   under twice against the two best defenses he has seen". */
/* THE NUMBER WAS SHOPPED, and the page says so (2026-09-23, Ethan on
   Garrett Wilson UNDER 79.5 at −233 beside a defence ranked softest:
   "why is it offering an under prop"). An under takes the HIGHEST line
   any book posts (engine/odds.best_under_line — the cushion is what the
   −233 pays for), an over the lowest; the chart and the hit rate then
   read against that number. A reader comparing it with the defence needs
   the market's centre beside it. */
function shoppedLineNote(r) {
  const lines = ((r && r.all_lines) || []).map((l) => Number(l && l.line)).filter(Number.isFinite);
  const line = Number(r && r.line);
  if (lines.length < 2 || !Number.isFinite(line)) return "";
  const sorted = [...lines].sort((a, b) => a - b);
  const centre = sorted[Math.floor(sorted.length / 2)];
  const counting = Math.abs(centre) < 20;
  if (Math.abs(line - centre) < (counting ? 0.5 : 1)) return "";
  const over = String(r.side || "OVER").toUpperCase() === "OVER";
  const edge = over ? line <= sorted[0] : line >= sorted[sorted.length - 1];
  return `<p class="pp-shopped">Shopped number: this is the ${over ? "over" : "under"} at ${line}${
    edge ? `, the ${over ? "lowest" : "highest"} number any book posts` : ""} (${oddsTxt(r.odds)});
    the market’s center is ${centre}. The chart and the hit rate below read against ${line}.</p>`;
}

function propLogRows(r, logs, line, over, n) {
  const won = (v) => (over ? v > line : v < line);
  const sport = state.sport;
  return logs.slice(0, n).map((g) => {
    const v = Number(g.value);
    const ok = Number.isFinite(v) && won(v);
    const when = g.date ? String(g.date).slice(5)
      : (g.week != null ? `${g.season ? `’${String(g.season).slice(2)} ` : ""}Wk ${g.week}` : "—");
    const extra = [];
    if (g.wind != null) extra.push(`${g.wind} mph wind`);
    if (g.park) extra.push(String(g.park));
    if (g.park_hr != null) extra.push(`park ${Number(g.park_hr).toFixed(2)}× HR`);
    if (g.partial) extra.push(`left early${g.snaps != null ? ` · ${Math.round(g.snaps * 100)}% of snaps` : ""}`);
    return `<div class="pp-log">
      <span class="pp-when">${escapeHtml(when)}</span>
      <span class="pp-opp">${g.home ? "vs" : "@"} ${escapeHtml(
        typeof teamName === "function" ? teamName(g.opponent) : (g.opponent || "?"))}</span>
      <span class="pp-extra">${escapeHtml(extra.join(" · "))}</span>
      <span class="pp-val ${ok ? "pos" : "neg"}">${
        Number.isFinite(v) ? v : "—"}</span>
      <span class="pp-hit ${ok ? "pos" : "neg"}">${ok ? "CLEARED" : "MISSED"}</span>
    </div>`;
  }).join("");
}

/* The form ladder against tonight's number. Averages on their own are
   trivia; averages beside the line are the argument. */
function propFormRows(form, line, over) {
  const LABELS = [["last1", "Last game"], ["last3", "Last 3"],
                  ["last5", "Last 5"], ["last10", "Last 10"],
                  ["season", "This season"], ["career", "Career"],
                  ["vs_opponent", "vs tonight’s opponent"]];
  return LABELS.map(([k, label]) => {
    const v = (form || {})[k];
    if (v == null) return "";
    const side = over ? v > line : v < line;
    const diff = v - line;
    return `<div class="pp-form">
      <span class="pp-fk">${escapeHtml(label)}</span>
      <span class="pp-fv">${Number(v).toFixed(1)}</span>
      <span class="pp-fd ${side ? "pos" : "neg"}">${
        diff >= 0 ? "+" : ""}${diff.toFixed(1)} vs line</span>
    </div>`;
  }).join("");
}

/* The same page, for a bet that has a team instead of a player. It reuses
   `propAnalysis` rather than growing a second chart: the block already
   knows how to draw values against a threshold, and one chart with one
   set of rules is the only way two surfaces stay honest with each other.
   The labels come in as options because a run line is not an "over". */
function renderGameBetPage(b) {
  const host = document.getElementById("prop-body");
  const s = gameBetSeries(b);
  const nm = (t) => (typeof teamName === "function" ? teamName(t) : t);
  const kind = b.bet_type || b.market || "";
  const team = b.team || (b.side === "home" ? b.home : b.away);
  const mark = kind === "total" ? leagueMark(state.sport, 56) : teamMark(team, 56);
  /* ONE CHART, ONE CALL SITE. This page used to build its own
     prop-shaped row and pass its own options, and the two drifted: the
     fix that stopped the strip reading "SPREAD Spread" (2026-08-25)
     landed in `gameBetChart` and never reached here, and neither did
     `lineText` or `pill` — so the full page charted every spread with
     "LINE 0" and a baseline pill saying 0, while the card beside it on
     the board said "-3.5 COVERS" off the same series. Both surfaces
     draw through `gameBetChart` now; there is nothing left to drift. */
  const rows = (kind === "total" ? teamRecent(b.home) : teamRecent(team))
    .slice(0, 5);
  const won = (v) => (s ? (s.over ? v > s.line : v < s.line) : false);
  const val = (g) => kind === "team_total" ? g.scored
    : kind === "total" ? g.total : g.margin;
  const logRows = s ? rows.map((g) => {
    const v = val(g), ok = won(v);
    return `<div class="pp-log">
      <span class="pp-when">${escapeHtml(String(g.when).slice(5))}</span>
      <span class="pp-opp">${g.home ? "vs" : "@"} ${escapeHtml(nm(g.opponent))}</span>
      <span class="pp-extra">${escapeHtml(`${g.scored}–${g.allowed}`)}</span>
      <span class="pp-val ${ok ? "pos" : "neg"}">${v > 0 && kind !== "team_total"
        && kind !== "total" ? "+" : ""}${v}</span>
      <span class="pp-hit ${ok ? "pos" : "neg"}">${ok
        ? (s.legend[0]) : (s.legend[1])}</span>
    </div>`;
  }).join("") : "";
  /* A Most Likely game row (likely.from_game_bet, `kind: "game"`) is
     that board's pick: its chance, the book's number and the model's
     own rating head the page, not Model / Market / Edge — which for a
     row ranked on the market's number read 68.9% / 68.9% / +0.0%. */
  const likely = b.kind === "game";
  const likelyMetrics = `<div class="metrics">
        ${b.model_prob != null ? `<div class="metric primary"><div class="k">Chance</div>
          <div class="v pos">${wholePct(b.model_prob)}</div></div>` : ""}
        ${b.implied_prob != null ? `<div class="metric"><div class="k">Book implies</div>
          <div class="v">${wholePct(b.implied_prob)}</div></div>` : ""}
        ${b.win_prob != null ? `<div class="metric"><div class="k">Our model alone</div>
          <div class="v">${wholePct(b.win_prob)}</div></div>` : ""}
      </div>`;
  const edgeMetrics = `<div class="metrics">
        ${b.win_prob != null ? `<div class="metric"><div class="k">Model</div>
          <div class="v">${pct(b.win_prob)}</div></div>` : ""}
        ${b.fair_prob != null ? `<div class="metric"><div class="k">Market</div>
          <div class="v">${pct(b.fair_prob)}</div></div>` : ""}
        ${b.edge != null ? `<div class="metric primary"><div class="k">Edge</div>
          <div class="v ${b.edge >= 0 ? "pos" : "neg"}">${signedPct(b.edge)}</div></div>` : ""}
      </div>`;
  const warn = (b.warnings || []).filter((x) => !(likely && GAME_EDGE_ONLY.test(x))).slice(0, 4)
    .map((x) => `<li>${escapeHtml(x)}</li>`).join("");
  host.innerHTML = `
    <div class="pp-nav">
      <button class="btn-quiet gp-back" id="pp-back">${escapeHtml(detailBackLabel())}</button>
      <span class="pp-nav-right">
        <button class="btn ghost qb-share" data-card="${escapeAttr(gameBetId(b))}"
          >Share card</button>
      </span>
    </div>
    <article class="card pp-card">
      <div class="card-head">
        <div class="card-id">${mark}
          <div>
            <div class="player">${escapeHtml(b.pick_label || b.headline || "")}
              <span class="ml-odds">${oddsTxt(b.odds)}</span></div>
            <div class="subtitle">${b.away && b.home
              ? `${teamLinkHTML(state.sport, b.away, b.away)} @ ${teamLinkHTML(state.sport, b.home, b.home)}`
              : escapeHtml(b.matchup || "")}</div>
            <div class="pick">${escapeHtml(b.market_label || b.market || "")}</div>
          </div>
        </div>
        ${b.grade ? `<span class="grade ${gradeClass(b.grade)}">${
          escapeHtml(b.grade)}</span>` : ""}
      </div>
      ${likely ? likelyMetrics : edgeMetrics}
      ${whyGameHTML(b, likely)}
      ${s ? gameBetChart(b) : `
      ${panelEmpty("No recent results for this team yet — the chart needs at least three games we have ingested.")}`}
    </article>
    <div id="pp-sims"></div>

    ${logRows ? `<div class="section-title">Last ${rows.length} game${
      rows.length === 1 ? "" : "s"}
      <span class="sub">— ${escapeHtml(s.note)}, newest first.</span></div>
    <div class="card pp-logs">${logRows}</div>` : ""}

    ${warn ? `<div class="section-title minor">What argues against it
      <span class="sub">— the model’s own objections, not hidden.</span></div>
      <div class="card"><ul class="reasons">${warn}</ul></div>` : ""}`;
  const bk = document.getElementById("pp-back");
  if (bk) bk.addEventListener("click", detailBack);
  if (typeof fillMeters === "function") fillMeters(host);
  /* WHAT THE SIMS SAY (Ethan, 2026-12-02, beside DET ML −245: "when u click on a money line ... it shows why the
     outcome of the sim that makes the most sense and matches the money line"): how often this pick came in across the
     game's 10,000 simulations and the game shown that fits it (js/simgame.js pickSims), drawn when the sim room and
     the game's file arrive. */
  const simsEl = host.querySelector("#pp-sims");
  if (simsEl && typeof loadRoom === "function") {
    loadRoom("js/simgame.js", "css/simgame.css").then((ok) => {
      if (ok && simsEl.isConnected && window.QBSim && window.QBSim.pickSims) window.QBSim.pickSims(simsEl, b, state.sport);
    });
  }
}

/* The tiles a Most Likely pick leads with: its chance (the hero — the
   number the board ranked it on), the projection, and what the price
   implies beside it. */
function likelyMetricsHTML(lk, proj) {
  return `${lk.model_prob != null && Number.isFinite(Number(lk.model_prob))
    ? `<div class="metric primary"><div class="k">Chance</div>
      <div class="v pos">${wholePct(lk.model_prob)}</div></div>` : ""}
    ${proj}
    ${lk.implied_prob != null ? `<div class="metric"><div class="k">Book implies</div>
      <div class="v">${wholePct(lk.implied_prob)}</div></div>` : ""}`;
}

/* EVERY BET GETS ONE (Ethan, 2026-09-24, beside a Packers moneyline
   page that had none: "Every single bet we offer needs too have a why
   it's likely section"). A Most Likely pick brings its own row (`lk`);
   an Edge pick or a long shot is read off its own card — its chance, its
   line, its price — and the section says which board it is on. */
function whyBoardOf(r) {
  const d = state.data || {};
  if ((d.long_shots || []).includes(r) || (d.longshot_watch || []).includes(r)) return "longshot";
  return r.recommended === false ? "pass" : "edge";
}

/* A scorer bet (anytime touchdown, a home run) is yes-or-no, not a
   number against a line: its section reads like the Most Likely board's
   anytime rows (line null), never "0.2 home runs, 0.3 below the 0.5". */
const WHY_SCORER = /anytime|first_td|home_run/;

/* "On the board": how long the board has held a pick, and at what
   (engine/likely.HOLD_MARGIN). Shared by props and game bets. */
function whyHeldItem(lk, p) {
  const held = likelyHeld(lk);
  if (!held) return null;
  const was = Number(lk.first_prob);
  const moved = Math.abs(was - p) >= 0.005 && Number.isFinite(was)
    ? `${wholePct(was)} when it went up, ${wholePct(p)} now` : `${wholePct(p)} since it went up`;
  const side = String(lk.side || "").toLowerCase();
  return ["On the board", `${held.fresh ? `New — went up at ${escapeHtml(held.when)}`
    : `Since ${escapeHtml(held.when)}, held through every refresh`}: ${moved}.${lk.first_line != null
    ? ` It went up at ${escapeHtml(side)} ${escapeHtml(String(lk.first_line))}; that number no
      longer clears the board’s bars at its best price, so it shows at ${escapeHtml(String(lk.line))} —
      and goes back to ${escapeHtml(String(lk.first_line))} if it clears again.` : ""}${lk.locked && lk.lock_note
    ? ` Locked in: ${escapeHtml(lk.lock_note)}` : ""} A pick stays up until its game — only its game
    starting or its player being ruled out takes it down.`];
}

function pickCase(r, lk, x, g) {
  const side = String((lk && lk.side) || r.side || "").toLowerCase();
  const over = !/under|^no$/.test(side);
  const mkt = String(r.market || "").toLowerCase();
  const scorer = WHY_SCORER.test(mkt);
  const facts = ((x && x.facts) || []).filter((f) => !f.markets || f.markets.includes(mkt)
    || (scorer && f.markets.some((m) => WHY_SCORER.test(m))));
  const all = facts.slice();
  /* HIS RED-ZONE ROLE, first on a scorer (every touchdown scan opens with
     "6 red-zone carries, 3 inside the 5"). In our number: the chain reads
     it through his red-zone share and xFP. A back needs more touches a
     game than a receiver to count as a real goal-line role. */
  const gl = scorer && r.goal_line;
  if (gl && gl.games) {
    const per = ((gl.rz_car || 0) + (gl.rz_tgt || 0)) / gl.games;
    const rb = /^RB$/i.test(String((x && x.pos) || r.position || ""));
    const hi = rb ? 1.5 : 1.0, lo = rb ? 0.5 : 0.3;
    const chances = Number(r.rz_chances);
    all.push({ text: `${r.goal_line_text || "Red-zone work measured"}${
        Number.isFinite(chances) && chances > 0 ? ` — about ${chances.toFixed(1)} red-zone chances expected this week` : ""}`,
      sign: per >= hi ? 1 : per <= lo ? -1 : 0, in_number: true, kind: "goal_line" });
  }
  // His own games against this line.
  const line = Number((lk && lk.line != null ? lk.line : r.line));
  const logs = (r.logs || []).filter((gm) => Number.isFinite(Number(gm.value))).slice(0, 10);
  if (logs.length >= 4) {
    const anytime = scorer || !Number.isFinite(line);
    const hits = logs.filter((gm) => anytime ? Number(gm.value) > 0 : Number(gm.value) > line).length;
    const rate = hits / logs.length;
    all.push({ text: anytime ? `Scored in ${hits} of the last ${logs.length} games`
        : `Went over ${String(line)} in ${hits} of the last ${logs.length} games`,
      sign: rate >= 0.6 ? 1 : rate <= 0.4 ? -1 : 0, in_number: true, kind: "form" });
  }
  // THE LINE'S OWN MOVE (the breakdowns' "pushed from 78.5 to 84.5 — the
  // market already knows"): a line that rose has made the over dearer.
  const tape = (r.line_tape || []).filter((t) => t && t.line != null);
  if (tape.length >= 2 && !scorer) {
    const a = Number(tape[0].line), b = Number(tape[tape.length - 1].line);
    if (Number.isFinite(a) && Number.isFinite(b) && Math.abs(b - a) >= 0.5) {
      all.push({ text: `The line moved ${a} → ${b} in the last day — the market moved ${b > a ? "toward the over, so the over needs more now" : "toward the under, so the over needs less now"}`,
        sign: b > a ? -1 : 1, in_number: false, kind: "line" });
    }
  }
  const dir = over ? 1 : -1;
  const forBet = all.filter((f) => f.sign * dir > 0);
  const against = all.filter((f) => f.sign * dir < 0);
  const neutral = all.filter((f) => !f.sign);
  const opp = r.opponent || (g ? (g.home === r.team ? g.away : g.home) : "");
  const cov = g && g.scan && g.scan.coverage && g.scan.coverage[opp];
  const wr = /^(WR)$/i.test(String((x && x.pos) || r.position || ""));
  const te = /^(TE)$/i.test(String((x && x.pos) || r.position || ""));
  return { side, over, scorer, forBet, against, neutral, opp,
           corners: (wr || te) && cov ? (cov.corners || []) : [], te,
           lead: x && x.usage && (x.usage.tgt_share || 0) >= 0.2 };
}

function pickCaseHTML(r, lk, x, g, p) {
  const c = pickCase(r, lk, x, g);
  if (!c.forBet.length && !c.against.length && !c.corners.length) return "";
  const sideWord = c.scorer ? (c.over ? "touchdown" : "no touchdown")
    : `${c.over ? "over" : "under"}${(lk && lk.line != null) || r.line != null ? ` ${(lk && lk.line != null) ? lk.line : r.line}` : ""}`;
  const proj = Number(r.projection), line = Number(lk && lk.line != null ? lk.line : r.line);
  const num = (v) => Number(v).toFixed(1).replace(/\.0$/, "");
  const what = String(r.market_label || r.market || "").toLowerCase();
  let verdict = "";
  if (!c.scorer && Number.isFinite(proj) && Number.isFinite(line)) {
    const gap = proj - line;
    verdict = `We project ${num(proj)} ${escapeHtml(what)} — ${num(Math.abs(gap))} ${gap >= 0 ? "above" : "below"} the ${num(line)} line.`;
  } else if (Number.isFinite(p)) {
    verdict = `We give it ${wholePct(p)}.`;
  }
  const inAg = c.against.filter((f) => f.in_number), shownAg = c.against.filter((f) => !f.in_number);
  if (!c.against.length) {
    verdict += " Everything we read on this game points the same way.";
  } else if (!inAg.length) {
    verdict += ` What points the other way isn’t part of our number: each of ${shownAg.length === 1 ? "those facts" : "those facts"} was tested over four seasons and did not predict this stat — so it is shown, not counted.`;
  } else {
    verdict += ` ${inAg.length === 1 ? "One thing in our number pulls" : `${inAg.length} things in our number pull`} the other way, and ${
      inAg.length === 1 ? "it is" : "they are"} why this sits at ${Number.isFinite(p) ? wholePct(p) : "its chance"} and not higher.`;
  }
  /* THE PRICE IT IS WORTH (every breakdown's "fair -186, max playable
     -175"): our chance as odds, and the worst price that still leaves a
     3-point cushion over what the book's price implies. */
  if (Number.isFinite(p) && p > 0.05 && p < 0.97) {
    const am = (q) => q >= 0.5 ? `${MINUS}${Math.round(100 * q / (1 - q))}` : `+${Math.round(100 * (1 - q) / q)}`;
    const cap = Math.max(0.05, p - 0.03);
    verdict += ` At ${wholePct(p)} this is worth ${am(p)}; don’t take it past ${am(cap)}.`;
  }
  const li = (f) => `<li class="pc-fact${f.in_number ? "" : " pc-shown"}"><span>${escapeHtml(f.text)}</span><em>${
    f.in_number ? "in our number" : "shown — not in our number"}</em></li>`;
  const col = (title, list, cls) => list.length ? `<div class="pc-col ${cls}"><div class="pc-col-k">${title}</div>
    <ul>${list.map(li).join("")}</ul></div>` : "";
  let corners = "";
  if (c.corners.length) {
    const who = c.te
      ? `Tight ends draw linebackers and safeties more than corners; these are ${escapeHtml(c.opp)}’s corners for the snaps the tight end lines up wide.`
      : c.lead
      ? `As the team’s lead receiver, this player lines up outside on most snaps, so sees ${escapeHtml(c.opp)}’s outside corners most, and the nickel when moving inside.`
      : `${escapeHtml(c.opp)}’s corners — outside and in the slot.`;
    corners = `<div class="pc-cover"><div class="pc-col-k">Who covers the player</div><p class="pc-cover-note">${who}
      No free data publishes which corner shadows which receiver, so this is the room, not a confirmed assignment.</p>
      <div class="pc-table" role="table">
        <div class="pc-tr pc-th" role="row"><span>Corner</span><span>Targets</span><span>Catches</span><span>Yards</span><span>Yds/target</span><span>Rating</span><span>TD</span></div>
        ${c.corners.map((k) => `<div class="pc-tr" role="row"><span><b>${escapeHtml(k.name)}</b> ${escapeHtml(cornerSpot(k.spot))}${
          k.status ? ` · ${escapeHtml(listingSaid(k.status))}` : ""}${k.next_man_up ? " · fills in" : ""}</span><span>${k.targets ?? "—"}</span><span>${
          k.cmp ?? "—"}</span><span>${k.yds ?? "—"}</span><span>${k.yds_per_tgt != null ? num(k.yds_per_tgt) : "—"}</span><span>${
          k.rating != null ? num(k.rating) : "—"}</span><span>${k.td ?? "—"}</span></div>`).join("")}
      </div><p class="pc-cover-note">This season, in coverage (passer rating allowed: 158.3 is perfect, about 90 is league average).</p></div>`;
  }
  return `<section class="pick-case" aria-label="The case for the ${escapeHtml(sideWord)}">
    <div class="pc-head">The case for the ${escapeHtml(sideWord)}</div>
    ${verdict ? `<p class="pc-verdict">${verdict}</p>` : ""}
    <div class="pc-cols">${col(`Backs the ${escapeHtml(c.scorer ? (c.over ? "touchdown" : "no") : (c.over ? "over" : "under"))}`, c.forBet, "pc-for")}${
      col("Works against it", c.against, "pc-against")}</div>
    ${c.neutral.length ? `<details class="pc-more"><summary>Neutral here (${c.neutral.length})</summary><ul>${c.neutral.map(li).join("")}</ul></details>` : ""}
    ${corners}
  </section>`;
}

function whyLikelyHTML(v, r, lk) {
  const board = lk ? (lk.board || "likely") : whyBoardOf(r);
  if (!lk) {
    const scorer = WHY_SCORER.test(String(r.market || "")) && !(Number(r.line) >= 1);
    lk = { model_prob: r.hit_prob != null ? r.hit_prob : r.model_prob,
           line: scorer ? null : r.line, side: r.side, lineup_confirmed: r.lineup_confirmed,
           implied_prob: r.odds != null && Number(r.odds) ? impliedOf(r.odds) : null };
  }
  const items = [];
  const p = Number(lk.model_prob);
  const t = probTier(p);
  const over = String(v.side || "OVER").toUpperCase() === "OVER";
  const line = Number(v.line);
  const anytime = lk.line == null || !Number.isFinite(line);
  const what = String(r.market_label || r.market || "").toLowerCase();
  const num = (x) => Number(x).toFixed(1).replace(/\.0$/, "");
  if (Number.isFinite(p)) {
    items.push(["Our chance", `${wholePct(p)}${t ? ` — ${t.word}, the ${t.band} band`
      : p < 0.5 ? ` — it lands about ${Math.max(1, Math.round(p * 10))} times in 10` : ""}. ${lk.bet
      ? `Our number when this bet was placed; the Record page grades it at the price it was taken at.`
      : board === "likely"
      ? `The number this board is ranked on, calibrated against how its picks have landed; the
        Record page checks every band.`
      : `The model’s own number for this side, calibrated against how its picks have landed.`}`]);
  }
  const heldItem = whyHeldItem(lk, p);
  if (heldItem) items.push(heldItem);
  const proj = Number(r.projection);
  if (!anytime && Number.isFinite(proj)) {
    const gap = proj - line;
    const withIt = over ? gap > 0 : gap < 0;
    items.push(["The projection", `We have the player at ${num(proj)} ${escapeHtml(what)} —
      ${num(Math.abs(gap))} ${gap >= 0 ? "above" : "below"} the ${num(line)} line${withIt
        ? "" : ", the other side of it: the chance comes from how widely the games spread"}.`]);
  }
  const logs = (r.logs || []).filter((g) => Number.isFinite(Number(g.value))).slice(0, 10);
  if (logs.length >= 3) {
    const hit = (g) => anytime ? Number(g.value) > 0
      : over ? Number(g.value) > line : Number(g.value) < line;
    const hits = logs.filter(hit).length;
    const early = logs.filter((g) => g.partial);
    const missed = early.filter((g) => !hit(g)).length;
    items.push(["Recent games", `${anytime ? (/home_run/.test(String(r.market || "")) ? "Homered" : "Scored")
      : `${over ? "Over" : "Under"} ${num(line)}`} in
      ${hits} of the last ${logs.length}${early.length ? ` — ${early.length === 1
        ? `one was a game left early${missed ? ", and it is one of the misses" : ""}`
        : `${early.length} were games left early`}` : ""}.`]);
  }
  const c = r.chain;
  if (c && (c.steps || []).length) {
    const moved = c.steps.filter((s) => Math.abs(Number(s.mult) - 1) >= 0.02)
      .sort((a, b) => Math.abs(Number(b.mult) - 1) - Math.abs(Number(a.mult) - 1)).slice(0, 4);
    items.push(["What moved it", moved.length
      ? `<ul class="wl-moves">${moved.map((s) => {
          const m = Number(s.mult);
          // THE WHOLE REASON, every clause: a step can hold two effects
          // (the matchup step carries the defence AND the game-script
          // tilt), and its first clause alone printed "(×1.05)" beside a
          // +8% the reader could not reconcile.
          const why = String(s.why || "");
          return `<li><b class="${m >= 1 ? "pos" : "neg"}">${escapeHtml(s.label || s.key)}
            ${m >= 1 ? "+" : "−"}${Math.abs(Math.round((m - 1) * 100))}%</b>${why
            ? ` — ${escapeHtml(why.length > 240 ? why.slice(0, 237) + "…" : why)}` : ""}</li>`;
        }).join("")}</ul>`
      : "Nothing around the player — matchup, weather, who plays — moved the number by as much as 2%; it is the player’s own form."]);
  }
  if (v.odds != null) {
    const book = v.book ? `${escapeHtml(v.book)} ` : "";
    const fresh = !lk.bet && lk.price_refreshed;
    items.push(["The price", `${lk.bet ? "Placed at " : ""}${book}${escapeHtml(oddsTxt(v.odds))}${fresh
      ? ` now (posted at ${escapeHtml(oddsTxt(lk.posted_odds))}${lk.posted_book
          ? ` at ${escapeHtml(lk.posted_book)}` : ""}, the price it is graded at)`
      : lk.implied_prob != null
      ? ` implies ${wholePct(lk.implied_prob)}; we have it at ${wholePct(p)}` : ""}.${lk.rung === "alt"
      && lk.main_line != null ? ` An alternate line: the book’s main number is
        ${escapeHtml(String(lk.main_side || "").toLowerCase())} ${escapeHtml(String(lk.main_line))}${
        lk.main_odds != null ? ` at ${escapeHtml(oddsTxt(lk.main_odds))}` : ""}, and this one is
        the likelier rung of its ladder.` : ""}`]);
  }
  const cautions = [];
  const thin = ((state.data || {}).thin || {})[r.player];
  if (thin && thin.games) {
    cautions.push(`only ${thin.games} game${thin.games === 1 ? "" : "s"} this season to go on — shown, not staked`);
  }
  if (lk.lineup_confirmed === false) {
    cautions.push("the team’s lineup card is not out yet — the player is projected to play, and the pick is recorded only once it posts");
  }
  if (r.qb_card && r.qb_card.headline) cautions.push(escapeHtml(r.qb_card.headline));
  if (r.mate_card && r.mate_card.headline) cautions.push(escapeHtml(r.mate_card.headline));
  if (cautions.length) items.push(["Worth knowing", cautions.join("; ") + "."]);
  // What each kind of game does to it, by its own row's numbers: the bet a prop's page borrows may stand at another line.
  { const gs = scriptWhyItem(lk && lk.player ? { ...r, ...lk, kinds: lk.kinds } : r, p); if (gs) items.push(gs); }
  /* THE MATCHUP SCAN'S READ ON HIM, here with the rest of the reasons
     (Ethan, 2026-09-25: the scan said why St. Brown could do well and
     "Why it's likely" did not). */
  /* THE CASE (pickCaseHTML) replaces the read's flat list here: the same
     facts, sorted for this bet and each marked in-our-number or shown. */
  const rr = lk && lk.player ? { ...r, ...lk } : r;
  const x = pickScanRead(lk && lk.player ? { ...r, ...lk } : r);
  const caseHTML = typeof pickCaseHTML === "function"
    ? pickCaseHTML(rr, lk, x, typeof scriptGameOf === "function" ? scriptGameOf(rr) : null, p) : "";
  if (x && !caseHTML) {
    const bits = scanUsageBits(x);
    const said = scanReadForBet(x, (lk && lk.side) || r.side);
    items.push([`The matchup — ${escapeHtml(said ? said.text : x.label)}`,
      `${bits.length ? `<div class="ms-use">${escapeHtml(teamName(x.team))} ${escapeHtml(x.pos || "")} · ${
        escapeHtml(bits.join(" · "))}</div>` : ""}${scanWhyList(x)}`]);
  }
  return whySectionHTML(items, p, board, caseHTML);
}

function whyGameHTML(b, likely) {
  const items = [];
  const p = Number(likely ? b.model_prob : (b.win_prob != null ? b.win_prob : b.model_prob));
  const t = probTier(p);
  const kind = b.bet_type || b.market || "";
  const team = b.team || (b.side === "home" ? b.home : b.away);
  const nm = (x) => escapeHtml(typeof teamName === "function" ? teamName(x) : x);
  if (Number.isFinite(p)) {
    items.push(["Our chance", `${wholePct(p)}${t ? ` — ${t.word}, the ${t.band} band` : ""}. ${likely
      ? `The number this board is ranked on, calibrated against how its picks have landed; the
        Record page checks every band.`
      : `The model’s own number for this side.`}`]);
  }
  if (likely && b.rank_note) {
    items.push(["How it’s rated", escapeHtml(b.rank_note)]);
  } else if (!likely && b.win_prob != null && b.fair_prob != null) {
    items.push(["How it’s rated", `Our team model has it at ${wholePct(b.win_prob)}; the book’s price,
      with its margin taken out, says ${wholePct(b.fair_prob)}. The gap is the edge.`]);
  }
  const heldItem = likely ? whyHeldItem(b, p) : null;
  if (heldItem) items.push(heldItem);
  const s = gameBetSeries(b);
  if (s && (s.values || []).length >= 3) {
    const vals = s.values.slice(0, 10).map(Number).filter(Number.isFinite);
    const hits = vals.filter((v) => (s.over ? v > s.line : v < s.line)).length;
    const n = vals.length;
    const line = Number(b.line);
    const said = kind === "moneyline" ? `${nm(team)} won ${hits} of their last ${n}`
      : kind === "spread" ? `${nm(team)} covered ${escapeHtml(s.lineText || String(b.line))} in ${hits} of their last ${n}`
      : kind === "team_total" ? `${nm(team)} went ${s.over ? "over" : "under"} ${line} in ${hits} of their last ${n}`
      : `${nm(b.home)}’s last ${n} games went ${s.over ? "over" : "under"} ${line} in ${hits}`;
    items.push(["Recent games", `${said}.`]);
  }
  const notes = (likely ? likelyNotes(b) : (b.reasons || [])).slice(0, 5);
  if (notes.length) {
    items.push(["What goes into it", `<ul class="wl-moves">${notes.map((x) =>
      `<li>${escapeHtml(x.length > 240 ? x.slice(0, 237) + "…" : x)}</li>`).join("")}</ul>`]);
  }
  if (b.odds != null) {
    const implied = b.implied_prob != null ? Number(b.implied_prob)
      : Number(b.odds) ? impliedOf(b.odds) : null;
    items.push(["The price", `${b.book ? `${escapeHtml(b.book)} ` : ""}${escapeHtml(oddsTxt(b.odds))}${
      implied != null ? ` implies ${wholePct(implied)}` : ""}${Number.isFinite(p) ? `; we have it at ${wholePct(p)}` : ""}.`]);
  }
  return whySectionHTML(items, p, likely ? "likely" : b.recommended === false ? "pass" : "edge");
}

/* THE PICK A DOOR NAMES, resolved once for the pick page and for the
   player's page it now opens (pickOnPlayerHTML): the row, the board's
   reading of it (a Most Likely row, or the bet a Live row was placed at) and
   the side and line every part of the card reads. Null when the board no
   longer holds it. */
function pickTermsFor(id, likely, likelyId, bet) {
  // A Most Likely pick with no prop on the edge board is drawn from its
  // own row (likelyTarget) — the row is its own pick.
  const lkRow = likely && likelyId ? findLikelyProp(likelyId) : null;
  let r = findProp(id) || (likely ? findLikelyProp(id) : null);
  // NEVER ANOTHER OF THE PLAYER'S PROPS UNDER THIS PICK: the page draws the
  // tapped row's own market, or the row itself (Geno Smith, 2026-09-25).
  if (lkRow && (!r || r.player !== lkRow.player || r.market !== lkRow.market)) {
    r = likelyTarget(lkRow);
  }
  if (!r) return null;
  /* OPENED FROM MOST LIKELY, the page is that board's pick (2026-09-23,
     Ethan: "when I click on them it just shows charts, it doesn't show
     the page we show when you click on edge bets"). The pick page led
     with the EDGE board's reading of the same prop — "Edge +0.0%", a
     grade, a 66% that was not the 71% on the row they tapped — and the
     first explanation sat under the charts, sixty percent of the way
     down, opening "No credible market edge". Now: the row's own side,
     line, book, price and chance head the page; "Why it’s likely" comes
     straight after; the chart and the logs read against that line; and
     the edge board's gates and price refusals stay on the edge board. */
  const lk = likely ? (lkRow || likelyFor(r)) : betPickFor(r, bet);
  const v0 = lk && lk.line != null
    ? { ...r, side: lk.side || r.side, line: lk.line, odds: lk.odds, book: lk.book }
    : lk ? { ...r, odds: lk.odds, book: lk.book } : r;
  /* AN ANYTIME SCORER IS OVER 0.5 (2026-09-25). A Most Likely scorer row
     carries side "yes" and no line; read literally that was UNDER a line
     of 0 — "yes 0 Anytime TD", "ODDS (UNDER)", and a 0/10 hit rate on
     Amon-Ra St. Brown, who scores in half the games played (Ethan's
     screenshot). The bet is one touchdown or more, and every number here
     reads it so. */
  const scorer = WHY_SCORER.test(String(r.market || "")) && !(Number(v0.line) >= 1);
  const v = scorer
    ? { ...v0, side: /^(no|under)$/i.test(String(v0.side || "")) ? "UNDER" : "OVER", line: 0.5 }
    : v0;
  return { r, lk, v, scorer, tier: lk ? probTier(lk.model_prob) : null };
}
//: "Over 199.5 Passing Yds", or "Anytime TD · Yes".
function pickWordsHTML({ r, v, scorer }) {
  const what = escapeHtml(r.market_label || r.market || "");
  if (scorer) return `${what} · ${String(v.side).toUpperCase() === "OVER" ? "Yes" : "No"}`;
  const line = Number(v.line);
  return `${escapeHtml(v.side || "")} ${Number.isFinite(line) ? escapeHtml(String(line)) : ""} ${what}`;
}
function pickMetricsHTML({ r, lk }) {
  const proj = r.projection != null
    ? `<div class="metric"><div class="k">Projection</div><div class="v">${
        Number(r.projection).toFixed(1)}${r.proj_low != null
        ? ` <span class="sub">(${Number(r.proj_low).toFixed(0)}–${
            Number(r.proj_high).toFixed(0)})</span>` : ""}</div></div>` : "";
  /* EV deliberately absent: the chart's own stat row below carries it, and
     a number twice on one screen is the duplication Ethan had just finished
     pointing at on the prop cards. Three metrics also fill the row instead
     of wrapping one onto a second line by itself. */
  return `<div class="metrics">
        ${lk ? likelyMetricsHTML(lk, proj) : proj}
        ${!lk && r.hit_prob != null ? modelMetric(r, r.hit_prob) : ""}
        ${!lk && r.edge != null ? `<div class="metric primary"><div class="k">Edge</div>
          <div class="v ${r.edge >= 0 ? "pos" : "neg"}">${signedPct(r.edge)}</div></div>` : ""}
      </div>`;
}
/* THE CHART AGAINST THE PICK'S OWN LINE, DRAWN AS EVERY MARKET'S IS (9 December 2026; Ethan, over a player's page:
   "some player pages are stil using the old charts with no line too move ... we should not still have old shit on the
   site that's been replaced with new shit already"). The tapped pick headed the page with the old `propAnalysis`
   block while every market under it drew the new card's: its form tiles, its bars and a line the reader moves
   (app.js pricedProfileHTML, js/playerpage.js lineAdjFill). The pick draws the same, at its own line and side. Its row
   is kept apart (window._pickRows, and the slider's own key), so the market's card below, often the same market at
   the book's main number, moves on its own. */
function pickChartHTML({ r, v }) {
  const logs = r.logs || v.logs || [];
  return logs.length ? pickChart({ ...v, logs }) : "";
}

/* THE PICK A TAP OPENED, AT THE TOP OF THE PLAYER'S PAGE. Ethan, asked on
   2026-11-17 whether a pick on the Edge and Most Likely boards should keep
   opening this page or the player's: "always send too the new player page".
   So a tap on a player's pick opens the player's page (app.js openPick), and
   the pick comes with it, in its own board's terms: the side, line and price
   tapped, the chance, Bet it and Ask, why it's likely and the chart against
   that line. Drawn with this page's own pieces (pickTermsFor and the three
   above), so the two never tell a pick differently. The player's markets
   below it carry the rest (the books, the line's moves, the script, the
   checks, the sim lab). Null when the board no longer holds the pick. */
function pickOnPlayerHTML(p) {
  const t = p && pickTermsFor(p.id, p.likely, p.likelyId, p.bet);
  if (!t) return null;
  const { r, lk, v } = t;
  const board = lk && lk.bet ? lk.book_name : lk ? `Most Likely${t.tier ? ` · ${t.tier.word}` : ""}`
    : { longshot: "Long shot", pass: "Not an Edge pick at this price" }[whyBoardOf(r)] || "Edge";
  const label = `${r.player || ""} ${v.side || ""} ${v.line ?? ""} ${r.market_label || ""}`.replace(/\s+/g, " ").trim();
  return `<article class="card pp-card pp-tapped" aria-label="The pick you tapped">
      <div class="pp-tapped-k">The pick you tapped · ${escapeHtml(board)}</div>
      <div class="pick">${pickWordsHTML(t)}${v.book || v.odds != null ? ` <span class="pp-book">· ${
        escapeHtml([v.book, v.odds != null ? oddsTxt(v.odds) : ""].filter(Boolean).join(" "))}</span>` : ""}</div>
      ${lk && lk.bet ? `<div class="pp-board">Placed ${escapeHtml(oddsTxt(lk.odds))}${
        lk.placed_at ? ` · ${escapeHtml(placedStamp(lk.placed_at))}` : ""}</div>` : ""}
      ${pickWarnHTML(lk || r)}
      ${lk && lk.locked && lk.lock_note ? `<div class="lk-lock mini">${icon("lock", 12)} Locked in — ${escapeHtml(lk.lock_note)}</div>` : ""}
      <div class="pp-actions">${lk && lk.bet ? "" : betItHTML(lk || r, "btn primary")}
        <button class="btn ghost" data-ask-pick="${escapeAttr(propId(r))}" data-ask-label="${escapeAttr(label)}">Ask</button></div>
      ${pickMetricsHTML(t)}
      ${whyLikelyHTML(v, r, lk)}
      ${lk && lk.bet ? "" : shoppedLineNote(v)}
      ${pickChartHTML(t)}
    </article>`;
}

/* A shared link opened while the site was too busy to answer was opened by the page itself, which cannot know the
   league a game or a pick belongs to (app.js routeFromPath; 23 December 2026: tonight's NBA game read "not on the
   current slate" on a phone whose league was the NFL). The server can: this asks it for the same address. */
function askAgainHTML(kind, slug) {
  return /^[a-z0-9][a-z0-9-]*$/.test(slug || "")
    ? `<a class="btn ghost" href="/${kind}/${slug}">Ask for this ${kind} again</a>` : "";
}

function renderPropPage() {
  const host = document.getElementById("prop-body");
  if (!host) return;
  if (String(state.propId || "").startsWith("game|")) {
    /* `(state.data || {})`, and this one is REACHABLE. A shared game-bet
       link — #prop/game|… — is opened cold, and `initialView()` routes
       to it before `load()` has answered, so `state.data` is still null.
       `state.data.game_bets` then threw, and the throw was SILENT:
       renderPropPage runs inside document.startViewTransition, where an
       exception becomes a rejected promise the browser swallows. The
       reader got a blank page and the console said nothing.

       Measured: opening #prop/game|… with the board fetch blocked
       rendered an empty view, while the same link to a PLAYER prop
       rendered "That pick is not on tonight's board" correctly — because
       `allProps()` already guards and this line did not. */
    /* Both lists: a likelihood game row can be the OTHER side of the
       edge card — the side the board ranks where the edge board backed
       the other one on price — and it carries the card shape
       (likely.from_game_bet), so the same page draws it. */
    const b = findGameRow(state.propId);
    // Opened from Most Likely, that board's row — when both boards carry
    // the same id, findGameRow answers with the edge board's first.
    const lkRow = state.propLikely && ((state.data || {}).most_likely || [])
      .find((g) => g.kind === "game" && gameBetId(g) === state.propId);
    if (lkRow || b) return renderGameBetPage(lkRow || b);
  }
  const t = pickTermsFor(state.propId, state.propLikely, state.propLikelyId, state.propBet);
  /* STILL ON ITS WAY IS NOT "NOT THERE" (30 December 2026). A shared pick's link is opened before its board has come: for
     as long as that took, seconds on a slow phone, the first thing it said was "That pick is not on tonight’s board".
     The light copy comes first and does not carry every pick: only the whole board can say so. */
  if (!t && (!state.data || (state.lightBoard && _loadInFlight))) {
    host.innerHTML = `<p class="loading">Loading this pick…</p>`;
    if (state.data) _loadInFlight.finally(() => { if (state.view === "prop") renderPropPage(); });
    return;
  }
  if (!t) {
    // A bookmarked or stale link. Say so — a blank page reads as broken.
    host.innerHTML = (state.data || {}).unread
      ? `${outageHTML("this pick", state.sport)}<button class="btn ghost gp-back" id="pp-back">${escapeHtml(detailBackLabel())}</button>`
      : `<div class="empty-slate"><div class="es-icon">${icon("search", 30)}</div>
      <h3>That pick is not on tonight’s board</h3>
      <p>Props are rebuilt every slate, so a link to one only lives as long
      as the pick does.</p>
      ${askAgainHTML("pick", state.propId)}
      <button class="btn ghost gp-back" id="pp-back">${escapeHtml(detailBackLabel())}</button></div>`;
    const b0 = document.getElementById("pp-back");
    if (b0) b0.addEventListener("click", detailBack);
    return;
  }
  const { r, lk, v, tier } = t;
  const over = String(v.side || "OVER").toUpperCase() === "OVER";
  const line = Number(v.line);
  const logs = (r.logs || []).filter((g) => Number.isFinite(Number(g.value)));
  const N = 5;
  const shown = Math.min(N, logs.length);
  const reasons = (lk ? likelyNotes(r) : (r.reasons || [])).slice(0, 8)
    .map((x) => `<li>${escapeHtml(x)}</li>`).join("");
  /* SIX PILL BUTTONS WERE PILED ABOVE THIS CARD, wrapping into two
     rows on a phone (Ethan, 2026-08-25, circling them: "It feels cheap
     just having all these buttons here"). The cleanup is structural,
     not cosmetic: NAVIGATION (back, the player page) stays above the
     card as two quiet text links, and the ACTIONS on the pick (parlay,
     send, copy link, share card) become one hairline-divided strip
     INSIDE the card, under the pick's identity — where an action on a
     thing belongs. Every data-attribute survives; only the furniture
     moved. */
  const keep = ccKeep(host);
  host.innerHTML = `
    <div class="pp-nav">
      <button class="btn-quiet gp-back" id="pp-back">${escapeHtml(detailBackLabel())}</button>
      ${r.player ? `<button class="btn-quiet" data-player-page="${escapeAttr(slugify(r.player))}"
        >Player page →</button>` : ""}
    </div>
    <article class="card pp-card">
      <div class="card-head">
        <div class="card-id">${betMark(r, 56, 76)}
          <div>
            <div class="player">${escapeHtml(r.player || "")}
              <span class="ml-odds">${oddsTxt(v.odds)}</span></div>
            <div class="subtitle">${[r.position ? escapeHtml(r.position) : "",
              r.team ? teamLinkHTML(state.sport, r.team) : "",
              r.opponent ? `vs ${teamLinkHTML(state.sport, r.opponent)}` : ""]
              .filter(Boolean).join(" · ")}</div>
            <div class="pick">${pickWordsHTML(t)}${lk && v.book
              ? ` <span class="pp-book">· ${escapeHtml(v.book)}</span>` : ""}</div>
            ${lk && lk.bet ? `<div class="pp-board">${escapeHtml(lk.book_name)} · placed ${escapeHtml(oddsTxt(lk.odds))}${
                lk.placed_at ? ` · ${escapeHtml(placedStamp(lk.placed_at))}` : ""}</div>`
              : lk ? `<div class="pp-board">Most Likely${tier ? ` · ${escapeHtml(tier.word)}` : ""}</div>` : ""}
            ${pickWarnHTML(lk || r)}
            ${lk && lk.locked && lk.lock_note ? `<div class="lk-lock mini">${icon("lock", 12)} Locked in — ${escapeHtml(lk.lock_note)}</div>` : ""}
            ${/* Priced from the sharp book's own pair at this line
                  (betting.sharp_anchor_for) — on every NFL row since it
                  was built and drawn nowhere until the audit's L-7. */
              r.sharp_anchored ? `<div class="pp-sharp" title="The chance is read off the sharp book’s own two-way price at this line">Priced off the sharp book</div>` : ""}
          </div>
        </div>
        ${lk ? "" : r.grade ? `<span class="grade ${gradeClass(r.grade)}">${
          escapeHtml(r.grade)}</span>` : ""}
      </div>
      <div class="pp-actions">
        ${lk && lk.bet ? "" : betItHTML(lk || r, "btn primary")}
        ${/* ONE SHARE, NOT THREE (the site audit, 2026-09-24): Send,
              Copy link and Share card sat side by side, six buttons across
              a 390px phone. Share opens the three together under the
              strip (the [data-send-pick] listener). */""}
        <button class="btn ghost" data-send-pick aria-controls="fr-send-slot"
          >Share</button>
        <button class="btn ghost" data-explain aria-controls="pp-explain"
          >Explain</button>
        <button class="btn ghost" data-ask-pick="${escapeAttr(propId(r))}"
          data-ask-label="${escapeAttr(`${r.player || ""} ${v.side || ""} ${v.line ?? ""} ${r.market_label || ""}`.replace(/\s+/g, " ").trim())}"
          >Ask</button>
      </div>
      <div id="fr-send-slot"></div>
      <div id="pp-explain" class="pp-explain" hidden aria-live="polite"></div>
      ${pickMetricsHTML(t)}
      ${whyLikelyHTML(v, r, lk)}
      ${lk && lk.bet ? "" : shoppedLineNote(v)}
      ${pickChartHTML(t)}
    </article>

    ${booksTableHTML(r)}
    ${lineMoveHTML(r)}
    <div id="pp-books"></div>
    <div id="pp-lab"></div>

    ${shown ? `<div class="section-title">Last ${shown} game${shown === 1 ? "" : "s"}
      <span class="sub">— every one measured against tonight’s
      ${Number.isFinite(line) ? escapeHtml(String(line)) : "line"}, newest
      first, with who it came against.</span></div>
    <div class="card pp-logs">${propLogRows(r, logs, line, over, N)}</div>` : ""}

    ${(r.form && Object.keys(r.form).length) ? `<div class="section-title minor">Form
      <span class="sub">— the same player over longer windows, each read
      against the same number.</span></div>
    <div class="card pp-forms">${propFormRows(r.form, line, over)}</div>` : ""}

    ${chartSlot(r)}

    ${scriptCardHTML(r)}
    ${rippleCardHTML(r)}

    ${(() => { const vs = vsBlockHTML(r.player, state.sport, r.opponent || "");
      return vs ? `<div class="section-title minor">Versus
        <span class="sub">— the player’s games against ${escapeHtml(teamName(r.opponent || ""))}
        and any other club faced.</span></div>
      <div class="card">${vs}</div>` : ""; })()}

    ${r.mate_card ? `<div class="section-title minor">${mateCardHTML(r.mate_card, 1)}
        <span class="sub">— ${({ "Teammate out": "a teammate is ruled out, and what the model did with it",
          "Teammate back": "a teammate is back; the games without that teammate count for less",
          "Teammate questionable": "a teammate may not play, and what the model does if that teammate sits" })[mateCardHTML(r.mate_card, 1)]}.</span></div>
      ${mateCardHTML(r.mate_card)}` : ""}

    ${r.qb_card ? `<div class="section-title minor">Quarterback
        <span class="sub">— the team is not starting its usual one.</span></div>
      ${qbCardHTML(r.qb_card)}` : ""}

    ${r.matchup_card ? `<div class="section-title minor">Matchup
        <span class="sub">— what ${escapeHtml(r.matchup_card.opponent || r.opponent || "")}
        give up to the position, and what the model did with it.</span></div>
      ${matchupCardHTML(r)}` : ""}

    ${reasons ? `<div class="section-title minor">${lk ? "The model’s notes" : "Why this pick"}</div>
      <div class="card"><ul class="reasons">${reasons}</ul></div>` : ""}

    ${/* The three sections that answer "how does this thing think", in the
          order the question is actually asked: where the number came from,
          what it had to survive, and what happened the last time we were
          here. Each draws nothing when its data is absent, so a slate
          built before they existed renders exactly as it did. */
      chainHTML(r)}
    ${lk ? "" : checksHTML(r)}
    ${compsHTML(r)}
    ${simLabHTML(r)}`;
  keep(host);
  const b = document.getElementById("pp-back");
  if (b) b.addEventListener("click", detailBack);
  // The meters, and the pick's chart its slider (app.js fillMeters, js/playerpage.js lineAdjFill).
  if (typeof fillMeters === "function") fillMeters(host);
  // Every book's line and the steam (js/extras.js).
  // ...and the inventions' readings of this pick (js/extras.js pickLab).
  if (r.player && r.market) loadExtras().then((X) => X && (X.bookLines(document.getElementById("pp-books"), state.sport, r.player, r.market),
    X.pickLab(document.getElementById("pp-lab"), state.sport, r)));
}

/* ---------------- Venue panels ----------------
   A ballpark changes what identical contact produces — 310 feet in front
   of a 37-foot wall is a different game from 420 to center — so MLB gets
   the full treatment: the three factors the model actually prices with,
   the dimensions that explain them, and what the park is known for.
   An NFL field is 100 yards everywhere, so that page gets the far shorter
   list of things that genuinely vary: roof, altitude, surface. */
/* One accent color for every bar, deliberately. Coloring these green and
   red would have to answer "good for whom" — a park that adds 8% to
   strikeouts is good news on the over and bad news on the under, and the
   same holds for all three factors. Direction is carried by which side of
   the league-average tick the bar sits on, which is a fact rather than a
   judgement. */
function factorRow(label, v, hint) {
  if (v == null) return "";
  const pctOff = (v - 1) * 100;
  // The bar is centered on 1.00: right of the tick is above the average
  // park, left is below. Clamped at ±30% so Coors doesn't set a scale
  // nothing else on the board can use.
  const frac = Math.max(-1, Math.min(1, pctOff / 30));
  const w = Math.abs(frac) * 50;
  return `<div class="pk-factor" title="${escapeHtml(hint)}">
    <span class="pk-fk">${escapeHtml(label)}</span>
    <span class="pk-fbar"><i style="${frac >= 0
      ? `left:50%;width:${w}%` : `left:${50 - w}%;width:${w}%`}"></i>
      <b></b></span>
    <span class="pk-fv">${pctOff >= 0 ? "+" : ""}${pctOff.toFixed(0)}%</span>
  </div>`;
}

function parkPanel(g) {
  const p = g.park;
  if (!p) return "";
  const f = g.factors || {};
  const dim = (v) => v ? `${v}'` : "—";
  // Whole feet: walls are quoted that way ("the 37-foot Green Monster"),
  // and a decimal reads as false precision — 37.2' looks like a surveyed
  // figure rather than "37 feet 2 inches, rounded".
  //
  // Only walls that change how the park plays are worth the line. Standard
  // is 8 feet; PNC's 6-foot left field and Daikin's 7-foot right are noise
  // dressed up as a fact. A wall has to be genuinely low (Fenway's 5-foot
  // right field, 302 away) or genuinely tall to earn the mention.
  const notable = (v) => v && (Math.round(v) >= 12 || Math.round(v) <= 5);
  const wall = (v) => notable(v) ? ` · ${Math.round(v)}' wall` : "";
  const facts = [
    p.opened ? `Opened ${p.opened}` : "",
    p.capacity ? `${p.capacity.toLocaleString()} seats` : "",
    p.altitude_ft ? `${p.altitude_ft.toLocaleString()} ft elevation` : "",
    p.roof && p.roof !== "open" ? `${p.roof} roof` : "",
    p.surface === "turf" ? "turf" : "",
  ].filter(Boolean).join(" · ");
  return `<div class="pk-panel">
    <div class="pk-head">${escapeHtml(p.name)}<span class="pk-facts">${escapeHtml(facts)}</span></div>
    <div class="pk-dims">
      <div class="pk-dim"><span class="k">Left</span><span class="v">${dim(p.lf_ft)}</span>
        <span class="s">${escapeHtml(wall(p.lf_wall_ft).replace(" · ", ""))}</span></div>
      <div class="pk-dim"><span class="k">Center</span><span class="v">${dim(p.cf_ft)}</span><span class="s"></span></div>
      <div class="pk-dim"><span class="k">Right</span><span class="v">${dim(p.rf_ft)}</span>
        <span class="s">${escapeHtml(wall(p.rf_wall_ft).replace(" · ", ""))}</span></div>
    </div>
    <div class="pk-factors">
      ${factorRow("Home runs", f.hr, "Park home-run factor vs the league-average park. This is a model input.")}
      ${factorRow("Runs", f.run, "Park run factor vs the league-average park. This is a model input.")}
      ${factorRow("Strikeouts", f.k, "Park strikeout factor. Above average favors pitchers.")}
    </div>
    ${p.plays ? `<p class="pk-plays">${escapeHtml(p.plays)}</p>` : ""}
  </div>`;
}

/* What an indoor venue's note says beyond its roof and its surface, which the page says elsewhere: "Fixed dome,
   fast turf, historically one of the highest-scoring environments in the league." → "Historically one of the
   highest-scoring environments in the league."; NRG's "Retractable roof, usually closed against Gulf heat and
   humidity." → nothing. */
const ROOF_SAID = /\b(roof|dome|indoors|indoor game|weather|wind|rain|heat|humid\w*|temperatures?|conditions)\b|^(fast |slow )?(turf|grass)$/i;
function venueNoteBeyondRoof(note) {
  const kept = String(note || "").split(/\s*[.;:—,]\s*/)
    .map((c) => c.trim().replace(/^(and|so|but)\s+/i, ""))
    .filter((c) => c && !ROOF_SAID.test(c));
  if (!kept.length) return "";
  const said = kept.join(", ");
  return said[0].toUpperCase() + said.slice(1) + ".";
}

function stadiumPanel(g) {
  const s = g.stadium;
  if (!s || !s.name) return "";
  const indoors = s.roof === "dome" || s.roof === "retractable";
  /* EACH FACT ONCE (walk 14, 2026-11-18). NRG Stadium's panel said the roof four times — the conditions chip
     above it ("Retractable roof · expected closed"), its own chip, its note ("Retractable roof, usually closed
     against Gulf heat and humidity") and the weather card ("Retractable roof — read as closed: …") — and the turf
     twice, in the facts line and a chip. The surface is its chip; a roof is the conditions chip's and the weather
     card's, which says how the model read it; an indoor venue's note keeps what it says beyond the two. */
  const facts = [
    s.opened ? `Opened ${s.opened}` : "",
    s.capacity ? `${s.capacity.toLocaleString()} seats` : "",
  ].filter(Boolean).join(" · ");
  const tonight = stadiumTonightHTML(g);
  const plays = indoors && /roof|dome|indoor/i.test(tonight) ? venueNoteBeyondRoof(s.plays) : s.plays || "";
  return `<div class="pk-panel">
    <div class="pk-head">${escapeHtml(s.name)}${facts ? `<span class="pk-facts">${escapeHtml(facts)}</span>` : ""}</div>
    <div class="chips" style="margin-top:8px">
      ${indoors ? "" : `<span class="chip">${icon('cloud')} Open air</span>`}
      ${s.altitude_ft >= 2000
        ? `<span class="chip up" title="Thin air adds kicking range and lets the ball carry">${icon('mountain')} ${s.altitude_ft.toLocaleString()} ft</span>`
        : ""}
      <span class="chip">${s.surface === "turf" ? "Turf" : "Grass"}</span>
    </div>
    ${plays ? `<p class="pk-plays">${escapeHtml(plays)}</p>` : ""}
    ${tonight}
  </div>`;
}

/* TONIGHT, IN THE MODEL'S OWN WORDS (Ethan, 2026-09-24, beside Lambeau at
   69°F under a note about late-season cold: "we are giving misleading
   info here … make sure weather is linked correctly"). The venue note is
   the building; this is the forecast for this kickoff, at this stadium,
   and what the model did with it — `conditions.why`, the same
   engine/weather read every prop at the game was priced with, so the page
   cannot say one thing while the number does another. Temperature is
   named when it moved nothing, because a reader sees it in the chip above
   and will otherwise assume it counted. */
function stadiumTonightHTML(g) {
  const w = g.weather || {};
  // The engine's provenance tail ("(measured: the 2016-2025 effects …)")
  // is for the methodology page; the reader gets the effect.
  const why = ((g.conditions || {}).why || []).filter(Boolean)
    .map((x) => String(x).replace(/\s*\(measured[^)]*\)\s*$/, ""));
  const lines = [...why];
  if (!w.dome && w.measured !== false && w.temp_f != null
      && !why.some((x) => /°F/.test(x))) {
    lines.push(`${Math.round(w.temp_f)}°F — we don’t adjust for temperature: over ten seasons of games, `
      + "cold on its own showed no clear effect once wind, rain and snow were set apart.");
  }
  if (!lines.length) return "";
  // "Tonight's" sat over a 9:30 AM kickoff (2026-11-15): the kickoff's.
  return `<div class="pk-tonight"><div class="pk-tonight-k">The weather at kickoff, as the model used it</div>
    <ul>${lines.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul></div>`;
}

/* WHAT EACH KIND OF GAME DOES TO THIS PICK (engine/scriptodds.stamp; 29 December 2026), a bar a kind with the pick's own
   chance as the line across them. The owner, 4 October, on two good teams: "this could be more of a back and forth game and
   not a Bengals ahead game … we never show if it could be a back and forth game", so a game that stays close is said
   too. A rule of thumb stood here ("needs the Bengals behind … keep them off one parlay"); ten seasons did not bear it out. */
function scriptWhyItem(r, p) {
  const k = (r || {}).kinds, g = k ? scriptGameOf(r) : null, h = (g || {}).kinds || {}, words = h.words || [];
  const n = words.length, half = Math.floor((h.groups || [[0, 0]])[0][1] || 0);
  if (!n || !half || (k.p || []).length !== n || !Number.isFinite(p)) return null;
  const often = h.often.map(Number), seen = k.p.map((x, i) => i).filter((i) => often[i] >= 0.07);   // scriptodds.RARE
  const hi = seen.reduce((a, i) => (k.p[i] > k.p[a] ? i : a), seen[0]), lo = seen.reduce((a, i) => (k.p[i] < k.p[a] ? i : a), seen[0]);
  if (hi == null) return null;
  const at = (i) => `${/^a /.test(words[i]) ? "in" : "with"} ${escapeHtml(words[i])}`;
  const near = [half - 1, half], share = often[half - 1] + often[half];
  const close = share > 0 ? Math.round(near.reduce((a, i) => a + often[i] * k.p[i], 0) / share) : null;
  // A bar that seldom happens can stand past both numbers in the same drawing: the words then say which games they mean
  // (as the report's do, scriptodds.likely_words; without it "worst" was false beside its own bars).
  const least = Math.min(...k.p), most = Math.max(...k.p), past = least < k.p[lo] || most > k.p[hi];
  const said = k.t[hi] || k.t[lo]
    ? `${past ? "Of the games likely here: best" : "Best"} ${at(hi)}: ${k.p[hi]}%. ${past ? "Worst of them" : "Worst"} ${at(lo)}: ${k.p[lo]}%.`
    : `Much the same in every kind of game${least < k.p[lo] ? " likely here" : ""}: never under ${k.p[lo]}%.`;
  const cls = { 2: "u2", 1: "u1", "-1": "d1", "-2": "d2" }, own = Math.round(100 * p);
  // "DET by 8–14", "Low-scoring"; hockey's "0–4 goals" and baseball's "0–5 runs".
  const name = h.groups.flatMap(([t, m]) => Array(Number(m)).fill(t)).map((t, i) => (t === h.fav || t === h.dog ? `${t} by ${h.sub[i]}`
    : /^(Goals|Runs)$/.test(t) ? `${h.sub[i]} ${t.toLowerCase()}` : `${h.sub[i]}-scoring`));
  const row = (x, i) => `<div class="pk-kinds-r ${cls[k.t[i]] || ""}${often[i] < 0.07 ? " rare" : ""}${i === half || i === 2 * half ? " new" : ""}"><span>${
    escapeHtml(name[i])}</span><i style="--p:${Number(x)}"></i><b>${Number(x)}%</b></div>`;
  return ["Each kind of game", `${said}${close != null && h.close ? ` ${escapeHtml(h.close[0].toUpperCase() + h.close.slice(1))}, about ${
    Math.round(100 * share)}% likely, leaves it at ${close}%.` : ""}
    <div class="pk-kinds" style="--own:${own}" role="img" aria-label="${escapeAttr(words.map((w, i) => `${w}: ${k.p[i]}%`).join("; "))}">${k.p.map(row).join("")}
    </div><div class="mini">The mark on each bar is our own chance, ${own}%.${
      (state.data || {}).kinds_note ? ` ${escapeHtml(String(state.data.kinds_note).replace(/^How often.*?\. /, ""))}` : ""}</div>`];
}

/* The game page's sections as a chip row that scrolls to each one —
   the segmented-markets convention every book's event page uses
   (Popular / Game lines / Player props), done as jumps rather than
   tabs so nothing on the page is hidden behind a tab nobody opens.
   Only sections the page drew get a chip; one section needs no row. */
function gpJumpHTML(jumps) {
  const list = (jumps || []).filter(Boolean);
  if (list.length < 2) return "";
  return `<nav class="std-chips gp-jump" aria-label="Sections of this game">${
    list.map(([id, label]) => `<button type="button" class="chip" data-jump="${escapeAttr(id)}">${
      escapeHtml(label)}</button>`).join("")}</nav>`;
}

/* One line per team's bullpen: its season rank and, when the last two
   days worked it past the model's threshold, the workload (L-7). */
const PEN_TIRED = 6;
function mlbPenNotes(g) {
  const rank = g.bullpen_rank || {}, tired = g.bullpen_fatigue || {};
  return [g.away, g.home].map((t) => {
    const r = Number(rank[t]), f = Number(tired[t]);
    const bits = [];
    if (r > 0) bits.push(`ranks ${ordinal(r)} of 30`);
    if (f >= PEN_TIRED) bits.push(`tired — ${f.toFixed(1)} relief innings over two days (about 5 is normal)`);
    return bits.length ? `${t} bullpen ${bits.join(", ")}` : "";
  }).filter(Boolean);
}

/* EACH TEAM'S NAME IS ITS TEAM PAGE (Ethan, 2026-09-24, circling
   "Cardinals @ 49ers" on the game page: "when you click on the teams
   names it will pull you to the team page where it shows the whole teams
   data"). The same door the team search's chips use — [data-team-open],
   with the league on the button, since the game page knows it and
   `_teamState` may not. */
function gpTeamDoor(team, opp) {
  return `<button type="button" class="gp-team" data-team-sport="${escapeAttr(state.sport)}"
    data-team-open="${escapeAttr(team)}"${opp ? ` data-team-against="${escapeAttr(opp)}"` : ""} title="${escapeAttr(`${teamName(team)} team page`)}"
    >${teamMark(team, 26)} <span class="gp-team-name">${escapeHtml(teamName(team))}</span></button>`;
}

/* ═══ THE MATCHUP SCAN (2026-09-24) ════════════════════════════════════
   Ethan, with a Falcons @ Packers breakdown they wanted for every game:
   "ranking the defenses and offenses and looking at where exactly in the
   defense and offense is good and bad and what players could shine and
   what players could hurt". engine/gamescan builds it per game: the
   units ranked 1-32 (opponent-adjusted, blended with last season), the
   widest unit-vs-unit gaps, each defence's corners with what they have
   allowed, its scheme and pass rush, the injuries and what they open —
   all on the game, free — and, in the paid `scan_reads`, a read on
   every player with a prop and the props it points at. Nothing here
   moves a number: a reason joins the model once it is measured. */
const SCAN_UNITS = [["overall", "Overall", "offense", "defense"],
  ["passing", "Passing", "passing offense", "pass defense"],
  ["rushing", "Rushing", "run game", "run defense"],
  ["explosive", "Explosive plays", "big-play offense", "big-play defense"],
  ["pressure", "Protection vs pass rush", "pass protection", "pass rush"],
  ["success", "Success rate", "offense", "defense"],
  // 2026-10-04: conversions per third down; touchdowns per red-zone trip.
  ["third_down", "Third downs", "third-down offense", "third-down defense"],
  ["redzone", "Red-zone touchdowns", "red-zone offense", "red-zone defense"],
  // 2026-10-08: yards a target on short (under 10 air yards), intermediate
  // (10–19) and deep (20+) throws — the defence rated by zone, for the
  // receiver whose targets live in one of them (engine/sources/nflunits).
  ["short", "Short throws", "short passing game", "short-throw defense"],
  ["mid", "Intermediate throws", "intermediate passing game", "intermediate-throw defense"],
  ["deep", "Deep throws", "deep passing game", "deep-throw defense"],
  // College only (CFBD's advanced table): havoc is sacks, tackles for
  // loss and takeaways; line yards credit the blocking, stuffs the front.
  ["havoc", "Havoc", "ball security", "havoc"],
  ["line", "Line yards", "run blocking", "front"],
  ["stuff", "Runs stuffed at the line", "run game", "run-stopping front"]];

// The scan ranks the league it was given: 32 NFL teams, about 134 FBS.
const scanTeams = (scan) => ((scan && scan.method) || {}).teams || 32;

/* THE TALE OF THE TAPE (2026-09-25). Ethan, on the two cards this
   replaced: "it's hard to tell whose defense is good and whose defense is
   bad". Each card crossed one team's offense with the other's defense
   under two columns headed OFF and DEF, so every row had to be decoded,
   and "BUF EDGE" came in two colours. Now: one column per team, its
   offense ranks together and its defense ranks together, every rank with
   the word for it, and the two questions a reader has answered in a line
   at the top. The crossings — offense against the other defense — are
   the mismatch sentences under it, each naming the team with the edge. */
const TAPE_LABELS = {
  overall: ["Overall", "Overall"], passing: ["Passing", "Pass defense"],
  rushing: ["Rushing", "Run defense"], explosive: ["Big plays", "Big plays allowed"],
  pressure: ["Pass protection", "Pass rush"], success: ["Play success rate", "Stopping plays"],
  havoc: ["Ball security", "Havoc (sacks, TFLs, takeaways)"], line: ["Run blocking", "Run front"],
  stuff: ["Avoiding stuffed runs", "Stuffing runs"],
  third_down: ["Third-down conversions", "Third-down stops"],
  redzone: ["Red-zone TD rate", "Red-zone TDs allowed"],
  short: ["Short throws (yds a target)", "Short throws allowed"],
  mid: ["Intermediate throws", "Intermediate throws allowed"],
  deep: ["Deep throws", "Deep throws allowed"],
};

//: What a rank means, in a word, by quarter of the league.
function tapeTier(r, n = 32) {
  if (r == null) return null;
  const q = r / n;
  return q <= 0.25 ? ["good", "Strong"] : q <= 0.5 ? ["", "Above avg"]
    : q <= 0.75 ? ["", "Below avg"] : ["bad", "Weak"];
}

function tapeCell(r, n, now, raw) {
  const t = tapeTier(r, n);
  if (!t) return `<span class="tp-cell">—</span>`;
  /* THIS SEASON ALONE, under the blended rank (engine/gamescan
     _stamp_now_ranks): the blend is mostly last season after two games,
     so a defence 10th this year read "28th · Weak" with nothing beside
     it saying so (Ethan, 2026-09-27, on the Jets). */
  /* One short centred line under a hairline, on every cell that has one,
     so a row's two boxes match (Ethan, 2026-09-27: "fix how the boxes
     look and the wording, it looks buggy" — "17th this season" in mono
     wrapped to two left-aligned lines in a 92px cell). */
  const nowLine = now != null
    ? `<small class="tp-now">This season <span class="tp-now-n">${ordinal(now)}</span></small>` : "";
  // The season's own rate, where the raw table used to print it again
  // (seasonNumbersHTML, TAPE_RAW): the number, and its unadjusted rank when
  // that is not the rank above it.
  const rawLine = raw && raw.value != null
    ? `<small class="tp-now tp-raw">${Math.round(raw.value * 100)}%${raw.rank && raw.rank !== now ? ` · ${ordinal(raw.rank)} raw` : ""}</small>` : "";
  return `<span class="tp-cell ${t[0]}"><b>${ordinal(r)}</b><em>${t[1]}</em>${nowLine}${rawLine}</span>`;
}

/* THE RATES BOTH TABLES PRINTED (2026-10-25, the real CIN @ BAL page): the
   ranks table carried third downs and the red zone, and the raw table
   under it printed the same four rates again with their own ranks. Each
   now sits once, in its ranks row: {side: {unit: raw key}}. */
const TAPE_RAW = { off: { third_down: "third_off", redzone: "rz_off" },
                   def: { third_down: "third_def", redzone: "rz_def" } };

function tapeVerdict(scan, a, b, side) {
  const ra = ((((scan.units || {})[a] || {})[side] || {}).overall || {}).rank;
  const rb = ((((scan.units || {})[b] || {})[side] || {}).overall || {}).rank;
  if (ra == null || rb == null) return "";
  const word = side === "off" ? "offense" : "defense";
  if (Math.abs(ra - rb) < 3) {
    return `<div class="tp-verdict"><span>Better ${word}</span><b>About even</b>
      <em>${ordinal(ra)} and ${ordinal(rb)}</em></div>`;
  }
  const [w, wr, lr] = ra < rb ? [a, ra, rb] : [b, rb, ra];
  return `<div class="tp-verdict"><span>Better ${word}</span><b>${teamMark(w, 18)} ${escapeHtml(teamName(w))}</b>
    <em>${ordinal(wr)} vs ${ordinal(lr)}</em></div>`;
}

/* WHICH SEASON THESE RANKS ARE (2026-09-25). Ethan, on the Jets' defence
   ranked 27th going into week 4: "we are pulling incorrect information or
   stale information or 2025 information". They were mostly 2025's — the
   ratings leaned on last season until midseason and the card never said
   so. This line says the split — since 2026-09-27 the measured one,
   growing with this season's games (engine/gamescan.unit_share,
   scanblendfit.py), last season still in — Ethan, 2026-09-25: "2025 data
   should def be used".

   EACH TEAM'S OWN COUNT (2026-11-18). A bye leaves one side a game short,
   and this line said the smaller count, the raw table the larger and the
   note under it the home side's: IND@HOU read "9 games", "10 games" and
   "After 9 games" on one card. `gamesEach` says one count when the two
   match and each team's when they do not, and the split says its range. */
function gamesEach(away, home, ga, gh, prose = false) {
  const pl = (n) => `${n} game${n === 1 ? "" : "s"}`;
  if (ga === gh) return ga ? pl(ga) : "";
  return prose ? `${pl(ga)} for the ${teamName(away)} and ${gh} for the ${teamName(home)}`
    : `${teamName(away)} ${pl(ga)}, ${teamName(home)} ${gh}`;
}

function pctRange(xs) {
  const lo = Math.min(...xs), hi = Math.max(...xs);
  return lo === hi ? `${hi}%` : `${lo}–${hi}%`;
}

function tapeBasis(scan, away, home) {
  const u = (t) => ((scan.units || {})[t]) || {};
  const [ga, gh] = [away, home].map((t) => Number(u(t).games) || 0);
  const last = [away, home].map((t) => Math.round((1 - (u(t).blend ?? 1)) * 100));
  if (!ga && !gh) return "Last season’s numbers — no games yet this season";
  // College's `games` is plays over 70, not a count (engine/gamescan.
  // cfb_ratings, `basis: "plays"`): its card says the split alone.
  const g = [away, home].some((t) => u(t).basis === "plays") ? "" : gamesEach(away, home, ga, gh);
  return Math.max(...last) > 0
    ? `This season${g ? ` (${g})` : ""} with last season filling in — ${pctRange(last)} of each rank is last season`
    : !g ? "This season only" : ga === gh ? `This season only · ${g} each` : `This season only (${g})`;
}

/* …AND WHAT CHANGED ON EACH TEAM (2026-09-27). The engine names every
   new QB, head coach and coordinator (engine/teamchange); MEASURED
   (scanblendfit.py), only a new starting QB makes a season's own games
   predict more, so only that side's split moves (gamescan.unit_share).
   A side whose split moved says its share; a coaching change is named
   and says it left the split alone — never a percentage it did not
   cause. */
function tapeChanges(scan, away, home) {
  const lines = [];
  for (const t of [away, home]) {
    const u = ((scan.units || {})[t]) || {};
    const why = u.changed || {};
    const base = Math.round((u.blend ?? 0) * 100);
    const pct = (side) => Math.round((u[`blend_${side}`] ?? u.blend ?? 0) * 100);
    const said = new Set(), staff = [];
    for (const side of ["off", "def"]) {
      if (!(why[side] || []).length || pct(side) === base) continue;
      lines.push(`${teamName(t)} ${side === "off" ? "offense" : "defense"}: ${pct(side)}% this season — ${why[side].join("; ")}`);
      why[side].forEach((r) => said.add(r));
    }
    for (const side of ["off", "def"]) {
      for (const r of why[side] || []) if (!said.has(r) && !staff.includes(r)) staff.push(r);
    }
    if (staff.length) {
      lines.push(`${teamName(t)}: ${staff.join("; ")} — same split as every team (new coaches measured no faster change, 2022–25)`);
    }
  }
  return lines.map((l) => `<p class="tp-basis tp-changed">${escapeHtml(l)}</p>`).join("");
}

/* THIS SEASON'S RAW NUMBERS beside the adjusted ranks (engine/gamescan.
   season_numbers): the table every bettor's breakdown leads with. */
const SEASON_NUMBER_ROWS = [["pts_for", "Points scored a game", "n"], ["pts_against", "Points allowed a game", "n"],
  ["rush_allowed", "Rushing yards allowed a game", "n"], ["ypc_allowed", "Yards a carry allowed", "d"],
  ["third_off", "Third-down conversions", "p"], ["third_def", "Third downs allowed", "p"],
  ["rz_off", "Red-zone TD rate", "p"], ["rz_def", "Red-zone TD rate allowed", "p"],
  ["run_rate", "Run rate", "p"], ["sacks", "Sacks a game", "d"]];
function seasonNumbersHTML(scan, away, home, drawn = new Set()) {
  const nums = (scan && scan.numbers) || {};
  if (!nums[away] && !nums[home]) return "";
  const fmt = (c, kind) => !c || c.value == null ? "—"
    : kind === "p" ? `${Math.round(c.value * 100)}%` : kind === "d" ? Number(c.value).toFixed(1) : Number(c.value).toFixed(1);
  const cellOf = (t, k, kind) => { const c = (nums[t] || {})[k];
    return `<span class="tp-num">${fmt(c, kind)}${c && c.rank ? ` <em>${ordinal(c.rank)}</em>` : ""}</span>`; };
  const rows = SEASON_NUMBER_ROWS.filter(([k]) => !drawn.has(k) && ((nums[away] || {})[k] || (nums[home] || {})[k]))
    .map(([k, label, kind]) => `<div class="tp-row"><span class="tp-k">${escapeHtml(label)}</span>${cellOf(away, k, kind)}${cellOf(home, k, kind)}</div>`).join("");
  if (!rows) return "";
  const g = gamesEach(away, home, Number((nums[away] || {}).games) || 0, Number((nums[home] || {}).games) || 0);
  return `<div class="tp-group">This season, as played${g ? ` (${g})` : ""} — raw numbers, league rank</div>${rows}`;
}

function scanTapeHTML(scan, away, home) {
  const n = scanTeams(scan);
  const u = (t, side, k) => (((((scan.units || {})[t] || {})[side] || {})[k]) || {}).rank;
  const un = (t, side, k) => (((((scan.units || {})[t] || {})[side] || {})[k]) || {}).now_rank;
  const nums = scan.numbers || {};
  const drawn = new Set();
  const rawOf = (t, side, k) => { const key = (TAPE_RAW[side] || {})[k]; return key ? (nums[t] || {})[key] : null; };
  const group = (side, title) => {
    const rows = SCAN_UNITS.map(([k]) => {
      const ra = u(away, side, k), rh = u(home, side, k);
      if (ra == null && rh == null) return "";
      const label = (TAPE_LABELS[k] || [k, k])[side === "off" ? 0 : 1];
      const key = (TAPE_RAW[side] || {})[k];
      if (key && (rawOf(away, side, k) || rawOf(home, side, k))) drawn.add(key);
      return `<div class="tp-row"><span class="tp-k">${escapeHtml(label)}</span>
        ${tapeCell(ra, n, un(away, side, k), rawOf(away, side, k))}${tapeCell(rh, n, un(home, side, k), rawOf(home, side, k))}</div>`;
    }).join("");
    return rows ? `<div class="tp-group">${title}</div>${rows}` : "";
  };
  const offense = group("off", "Offense"), defense = group("def", "Defense");
  return `<div class="card ms-tape">
      <div class="tp-verdicts">${tapeVerdict(scan, away, home, "off")}${tapeVerdict(scan, away, home, "def")}</div>
      <p class="tp-basis">${escapeHtml(tapeBasis(scan, away, home))}</p>${tapeChanges(scan, away, home)}
      <div class="tp-row tp-head"><span class="tp-k">Rank of ${n}, 1 = best</span>
        <span class="tp-team">${teamMark(away, 22)}<b>${escapeHtml(teamName(away))}</b></span>
        <span class="tp-team">${teamMark(home, 22)}<b>${escapeHtml(teamName(home))}</b></span></div>
      ${offense}
      ${defense}
      ${seasonNumbersHTML(scan, away, home, drawn)}
    </div>`;
}

function scanEdgeLine(e, n) {
  const u = SCAN_UNITS.find(([k]) => k === e.unit) || [e.unit, e.label, "offense", "defense"];
  const offBetter = e.gap > 0;
  // "Packers’", not "Packers’s": most team names are plural.
  const poss = (t) => { const n = teamName(t); return /s$/.test(n) ? `${n}’` : `${n}’s`; };
  /* THIS SEASON ALONE beside the blended rank when the two sit a quarter
     of the league apart (engine/gamereport.edge_sentence, NOW_APART): the
     Giants' run defense read "30th" in November on a blend still leaning
     on last season, 13th on this season alone (12 November 2026). */
  const apart = Math.max(8, Math.round((n || 32) * 0.25));
  const rk = (r, now) => `${ordinal(r)}${now != null && Math.abs(now - r) >= apart ? `; ${ordinal(now)} this season alone` : ""}`;
  const a = `${poss(e.off)} ${u[2]} (${rk(e.off_rank, e.off_now)})`;
  const b = `${poss(e.def)} ${u[3]} (${rk(e.def_rank, e.def_now)})`;
  return offBetter ? [`Edge ${teamName(e.off)}`, `${a} against ${b}`]
    : [`Edge ${teamName(e.def)}`, `${b} against ${a}`];
}

/* A CORNER SAID ONE WAY (step AIH, 27 November 2026). The report, the game plan and these pages said one corner
   four ways ("LCB", "LCB corner", "Left CB", "Left corner") and a listing as its code ("ir"); now the words the
   report uses (engine/gamescan.CORNER_SPOT_WORDS, status_said), and a passer rating to the charting's one decimal. */
const CORNER_SPOT_WORDS = { LCB: "left cornerback", RCB: "right cornerback", NB: "nickel back" };
function cornerSpot(spot, cap) {
  const w = CORNER_SPOT_WORDS[String(spot || "").toUpperCase()] || "cornerback";
  return cap ? w.charAt(0).toUpperCase() + w.slice(1) : w;
}
const LISTING_SAID = { IR: "on injured reserve", PUP: "on the PUP list" };
function listingSaid(st) {
  const s = String(st || "").trim();
  return LISTING_SAID[s.toUpperCase()] || s.toLowerCase();
}
const ratingOne = (x) => Number(x).toFixed(1).replace(/\.0$/, "");

function scanCoverageHTML(scan, team) {
  const room = (scan.coverage || {})[team] || {};
  const sch = (scan.scheme || {})[team];
  const rush = (scan.rush || {})[team] || [];
  // THIS SEASON'S CHARTING (engine/sources/ftn, 2026-09-28): the blitz and
  // the box from FTN's file, current where the coverage line is a season
  // behind; and the offence's own habits under it.
  const ch = scan.charting || {};
  const cd = (ch.defense || {})[team];
  const co = (ch.offense || {})[team];
  // College has no defender files: no room, no scheme, no rushers, no card.
  if (!(room.corners || []).length && !(room.missing || []).length && !sch && !rush.length && !cd && !co) return "";
  const pct = pctRoundOr;
  const when = ch.season ? ` <span class="mini">(${escapeHtml(String(ch.season))} charting${ch.weeks ? `, ${ch.weeks} week${ch.weeks === 1 ? "" : "s"}` : ""}${ch.partial ? ` + part of week ${ch.partial}` : ""})</span>` : "";
  const nowLine = cd ? `Blitz ${pct(cd.blitz_rate)} of dropbacks · 8+ in the box ${pct(cd.heavy_box_rate)} of runs · light boxes ${pct(cd.light_box_rate)}` : "";
  const offLine = co ? `Play action ${pct(co.play_action_rate)} · motion ${pct(co.motion_rate)} · RPO ${pct(co.rpo_rate)} · screens ${pct(co.screen_rate)} · no-huddle ${pct(co.no_huddle_rate)}` : "";
  const corners = (room.corners || []).map((c) => {
    const spot = cornerSpot(c.spot, true);
    const st = c.status ? ` <span class="chip down">${escapeHtml(listingSaid(c.status))}</span>` : "";
    const now = c.targets ? `${c.targets} targets · ${c.yds_per_tgt ?? "—"} yds/target · ${c.rating != null ? ratingOne(c.rating) : "—"} rating allowed`
      : "no targets yet this season";
    const last = c.last && c.last.targets ? `last season ${c.last.targets} targets, ${c.last.rating != null ? ratingOne(c.last.rating) : "—"} rating` : "";
    const soft = room.weakest === c.name ? `<span class="ms-soft">Soft spot</span>` : "";
    return `<div class="ms-cb"><span class="ms-cb-spot">${escapeHtml(spot)}${c.next_man_up ? " · next man up" : ""}</span>
      <span class="ms-cb-who"><b>${escapeHtml(c.name)}</b>${st}${soft}</span>
      <span class="ms-cb-num">${escapeHtml(now)}${last ? `<br><span class="mini">${escapeHtml(last)}</span>` : ""}</span></div>`;
  }).join("");
  const out = (room.missing || []).map((m) => `${escapeHtml(cornerSpot(m.spot))} ${escapeHtml(m.name)}${m.status ? ` (${escapeHtml(listingSaid(m.status))})` : ""}`);
  const schLine = sch ? `Zone ${Math.round(sch.zone * 100)}% · man ${Math.round(sch.man * 100)}% · single-high (Cover 1/3) ${Math.round(sch.mofc * 100)}% · two-high or open middle ${Math.round(sch.mofo * 100)}% · blitz ${Math.round(sch.blitz * 100)}% · pressure ${Math.round(sch.pressure * 100)}%` : "";
  const rushLine = rush.length ? rush.map((r) => `${escapeHtml(r.name)} ${r.pressures} pressures${r.status ? ` (${escapeHtml(r.status.toLowerCase())})` : ""}`).join(" · ") : "";
  return `<div class="ms-cov card">
      <div class="ms-cov-head">${teamMark(team, 22)} <b>${escapeHtml(teamName(team))} defense</b></div>
      ${schLine ? `<p class="ms-cov-line"><b>How it covers</b> ${schLine}${scan.scheme_season ? ` <span class="mini">(${escapeHtml(String(scan.scheme_season))} charting)</span>` : ""}</p>` : ""}
      ${nowLine ? `<p class="ms-cov-line"><b>This season</b> ${nowLine}${when}</p>` : ""}
      ${offLine ? `<p class="ms-cov-line"><b>On offense</b> ${offLine}</p>` : ""}
      ${corners ? `<div class="ms-cbs">${corners}</div>` : ""}
      ${out.length ? `<p class="ms-cov-line"><b>Without</b> ${out.join(", ")}</p>` : ""}
      ${rushLine ? `<p class="ms-cov-line"><b>Pass rush</b> ${rushLine}</p>` : ""}
    </div>`;
}

/* HIS QUARTERBACK, ON HIS READ. Ethan, 2026-09-28, on Colston Loveland with
   Caleb Williams out: "are we using that in our picks … I don't see it
   displayed here like it's a factor for these players." It was used where
   it was measured (engine/qbchange: behind a downgrade a team's receivers
   lost ~10% of their yards and ~9% of their catches, every season 2022-25;
   tight ends, backs and touchdowns did not move enough to price) — and the
   read said none of it. Now it says who is throwing and what that did to
   this player's numbers, in the terms the board used. */
function scanQbLine(x) {
  const cards = ((state.data || {}).qb_changes) || [];
  const c = cards.find((k) => k && k.team === x.team);
  if (!c) return "";
  const pos = String(x.pos || "").toUpperCase();
  let what;
  if (c.status === "RETURNS") what = "The usual quarterback is back — nothing adjusted.";
  else if (pos === "QB") what = c.replacement && x.player === c.replacement
    ? `Starting in place of ${escapeHtml(c.starter)}.` : "";
  else if (pos === "WR" && c.tier === "downgrade")
    what = "Behind a quarterback this far below the starter, receivers lost about 10% of their yards and 9% of their catches over four seasons — taken off this player’s numbers.";
  else if (pos === "WR")
    what = "The quarterback coming in has thrown like the starter, so this player’s numbers are left as they are.";
  else if (pos === "RB")
    what = "Over five seasons (2021–25) teams behind a replacement ran only about 3% more often and their backs’ carries and yards did not move, so this player’s numbers are left alone. The touchdown chance still moves with the points the team is expected to score, which the lines set with the new quarterback in.";
  else if (pos === "TE")
    what = "Tight ends are the exception: behind a backup their catches rose about 5% over five seasons (2021–25) — the short, safe throw — but not by enough to price, so this player’s numbers are left alone. The touchdown chance still moves with the points the team is expected to score, which the lines set with the new quarterback in.";
  else
    what = "Over four seasons a quarterback change did not move these numbers enough to price, so this player’s are left alone. The touchdown chance still moves with the points the team is expected to score, which the lines set with the new quarterback in.";
  // THE TEAM'S OWN VOLUME, on every read of every team with a change
  // (Ethan, 2026-09-28: "you should do it for all the teams") — so "they'll
  // be losing and throw more" meets what those teams actually did.
  const vol = c.status !== "RETURNS" && c.volume ? `<span class="ms-read-qb-vol">${escapeHtml(c.volume)}.</span>` : "";
  return `<p class="ms-read-qb"><b>QB change:</b> ${escapeHtml(c.headline || "")}${what ? ` — ${what}` : ""}${vol ? ` ${vol}` : ""}</p>`;
}

function scanReadHTML(x) {
  const bits = scanUsageBits(x);
  const door = scanDoor(x);
  return `<div class="ms-read ${escapeHtml(x.read)}"${door.attrs}>
      <button type="button" class="ms-read-head"${door.attrs}>${playerAvatar(x.player, x.team, { size: 36, headshot: x.headshot })}
        <span class="ms-read-who"><b>${escapeHtml(x.player)}</b>
          <span>${escapeHtml(teamName(x.team))} ${escapeHtml(x.pos)}${bits.length ? ` · ${bits.join(" · ")}` : ""}</span></span>
        <span class="ms-read-tag ${SCAN_READ_TONE[x.read] || ""}">${escapeHtml(x.label)}</span></button>
      ${scanPickHTML(x)}${scanTdHTML(x)}
      ${scanQbLine(x)}
      ${scanWhyList(x)}
      <span class="ms-open">Open ${escapeHtml(door.what)} →</span>
    </div>`;
}

function scanMicroHTML(m) {
  const door = scanDoor({ player: m.player, team: m.team }, m.market);
  return `<div class="ms-micro"${door.attrs} role="link" tabindex="0">
      <span class="ms-micro-bet"><b>${escapeHtml(m.player)}</b> ${escapeHtml(m.side || "")} ${escapeHtml(String(m.line ?? ""))} ${escapeHtml(m.market_label || (m.market ? marketWord(m.market) : ""))}</span>
      <span class="ms-micro-price">${m.odds != null ? american(m.odds) : "—"}${m.book ? ` · ${escapeHtml(m.book)}` : ""}</span>
      <span class="ms-micro-p">${m.prob != null ? wholePct(m.prob) : "—"}</span>
      ${m.clears || m.edge_pick ? `<span class="ms-micro-tags">${m.clears ? `<span class="chip up">clears 65% · −250</span>` : ""}${
        m.edge_pick ? `<span class="chip up">edge pick</span>` : ""}</span>` : ""}
    </div>`;
}

/* THE GAME PLAN (engine/gameplan; Ethan, 2026-09-27: "focus on the way
   the ai thinks and finds its bets … the steps it goes through"). One
   game read in a bettor's order: the line and the script, who is out and
   where the work goes, the matchup, the plays that fit (volume first —
   catches and touchdowns are bets on a role), the plays to avoid, what
   changes the read before kickoff, and where our raw number disagrees
   with the market (named, never staked, on paper). Every row is one the
   board already prices; the plan is the order they are read in. Paid,
   like the reads: locked, the section says what it is. */
function gamePlanFor(g) {
  const d = state.data || {};
  return (d.game_plans || []).find((p) => p && p.away === g.away && p.home === g.home) || null;
}
function planRowHTML(r, kind) {
  const td = r.kind === "td" || r.market === "anytime_td";
  /* The read's tag rides only on a fit: on an avoid or a gap row the
     scan's "good matchup" beside "chasing last week" reads as a quarrel. */
  const base = kind === "fits" ? r : { ...r, no_read_tag: true };
  const shown = td ? { ...base, line: null, market_label: `Anytime TD${r.label ? ` · ${r.label}` : ""}` }
    : { ...base, market_label: `${r.market_label || marketWord(r.market)}${kind === "fits" && r.label ? ` · ${r.label}` : ""}` };
  const row = likelyRow(shown);
  const why = Array.isArray(r.why) ? r.why : r.why ? [r.why] : [];
  const tag = kind !== "fits" ? "" : r.on_board
    ? `<span class="chip up">${escapeHtml(r.tier_label || "on the Most Likely board")}</span>`
    : `<span class="chip">the read’s play — not on the board</span>`;
  return `<div class="sc-row gplan-row ${kind}">${td ? row.replace(/ data-open="[^"]*"/g, "") : row}
    ${tag || why.length ? `<ul class="sc-lines">${tag ? `<li class="gplan-tag">${tag}</li>` : ""}${
      why.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>` : ""}</div>`;
}
function gamePlanHTML(g, opts) {
  const d = state.data || {};
  const p = gamePlanFor(g);
  const locked = !p && d.locked && d.locked.game_plans && g.scan && g.scan.units;
  if (!p && !locked) return "";
  /* WITH THE GAME REPORT ON THE PAGE the plan keeps only its plays: the
     line, who is out, the matchup and what changes the read are the
     report's own sections, written out (one copy of everything). */
  const skip = new Set((opts && opts.skip) || []);
  const head = `<div class="section-title">Game plan
      <span class="sub">— ${skip.size ? "the plays; the read behind them is the game report above"
        : "this game read in order: the line, who is out, the matchup, the plays that fit, the plays to avoid, what changes the read, who scores"}</span></div>`;
  if (locked) {
    return `<div id="gp-sec-plan" class="ms gplan">${head}<div class="card ms-locked"><b>The game plan</b> —
      the seven steps, the plays that fit and the plays to avoid with our chance on each, is part of the
      subscription.</div></div>`;
  }
  const by = {};
  (p.steps || []).forEach((s) => { if (s && s.key && !skip.has(s.key)) by[s.key] = s; });
  const step = (s, body) => !s || !body ? "" : `<div class="card gplan-step gplan-${escapeHtml(s.key)}">
      <div class="ms-sub">${escapeHtml(s.title)}</div>${body}${s.note ? `<p class="ms-note">${escapeHtml(s.note)}</p>` : ""}</div>`;
  const lines = (s) => s && (s.lines || []).length
    ? `<ul class="gplan-lines">${s.lines.map((t) => `<li>${escapeHtml(t)}</li>`).join("")}</ul>` : "";
  const people = (s) => s && (s.rows || []).length ? s.rows.map((i) => `<div class="ms-inj-row">${
      i.player ? playerAvatar(i.player, i.team, { size: 32, headshot: i.headshot })
        : `<span class="gplan-wx">${icon("cloud", 18)}</span>`}
      <span class="ms-inj-who"><b>${escapeHtml(i.player || "Weather")}</b>${i.team
        ? ` <span class="mini">${escapeHtml(i.team)} ${escapeHtml(i.position || "")}</span>` : ""}
        ${i.status && i.status !== "weather" ? `<span class="chip ${String(i.status).toUpperCase() === "QUESTIONABLE"
          ? "" : "down"}">${escapeHtml(String(i.status).toLowerCase())}</span>` : ""}</span>
      <span class="ms-inj-opens">${escapeHtml(i.opens || i.text || "")}</span></div>`).join("") : "";
  const rows = (s, kind) => s && (s.rows || []).length
    ? `<div class="ml-rows">${s.rows.map((r) => planRowHTML(r, kind)).join("")}</div>` : "";
  const note = (t) => `<p class="ms-note">${t}</p>`;
  return `<div id="gp-sec-plan" class="ms gplan">${head}
    ${step(by.line, lines(by.line))}
    ${step(by.out, people(by.out) || note("Nobody of note is out or questionable."))}
    ${step(by.matchup, lines(by.matchup))}
    ${step(by.who, rows(by.who, "who"))}
    ${step(by.fits, rows(by.fits, "fits") || note("No play fits today: no read of this game leans a side where our number agrees at 55% or better at a price worth laying."))}
    ${step(by.avoid, rows(by.avoid, "avoid"))}
    ${step(by.watch, people(by.watch))}
    ${step(by.gap, rows(by.gap, "gap"))}
  </div>`;
}
function gameReportFor(g) {
  const d = state.data || {};
  if (_grFailed) return null;
  return (d.game_reports || []).find((r) => r && r.away === g.away && r.home === g.home) || null;
}
/* HOW WE DID, ON A FINISHED GAME (2026-11-16; Ethan: "when a game is already
   over and someone goes and clicks on this game page ... show ... what the
   outcome was of the game and if these props won or lost and if the parlays
   won or lost ... and if our game report and reads was correct").

   SAID PLAINLY, IN COLOR (GAMEFINAL1, 2026-11-16; Ethan, of this card on the
   finished Patriots at Lions page: "this page as well should have if the game
   report was correct or not and go over all that was right and wrong with the
   game report along if the parlays and picks did good. Also where I circled,
   its wording is weird and can be better and also we should color code shit
   like the other stuff"). The final; one verdict on the report (right, half
   right or wrong, on its pick to win and its reads); a row for each thing it
   said and each kind of bet — green where it held, red where it missed, amber
   in between, plain where it was the market's or is still waiting; then what
   it got right and what it got wrong, by name. The picks and parlays are the
   page's own when it still holds them (graded at their own lines, app.js
   pickResult), else the record's (engine/reportoutcome), each one listed. */
function gpResultsHTML(g, rows) {
  const gp = (((state.data || {}).game_parlays || {}).games || []).find((x) => x && x.home === g.home && x.away === g.away) || {};
  // The game page's own score sits right above this card: the card does not say it again.
  return gprCard(g, gameReportFor(g), rows, gp, { sport: state.sport, scored: true });
}
//: The card for a finished game: its report (graded), the picks the page draws and its tickets;
//: ``opts.map`` is an old game's own verdicts (engine/reportarchive), ``opts.sport`` its league
//: and ``opts.id`` the card's id. "" before the final.
function gprCard(g, rep, rows, gp, opts) {
  const fin = resFinal(g);
  if (!fin) return "";
  const o = opts || {}, map = o.map || null, sport = o.sport || state.sport;
  const graded = (rep && rep.graded) || {};
  const out = (rep && rep.outcome) || {};
  const call = gprCall(g, rep, fin);
  const picks = gprPicks(g, rows, out, map);
  const threes = gprTickets(g, gp, out, "threes", map), pairs = gprTickets(g, gp, out, "scorers", map);
  // Its two strongest picks together (engine/gameparlays.tickets_of, from 18 November), ahead of the three-leg tickets.
  const twos = gprTickets(g, gp, out, "twos", map);
  const scorerWord = ["nfl", "cfb"].includes(sport) ? "Touchdown parlays" : sport === "nhl" ? "Goal-scorer parlays"
    : "Scorer parlays";
  const v = gprVerdict(call, graded);
  const rowsHTML = [
    call && gprRow(call.right ? "good" : "bad", "Our pick to win", call.words),
    gprReadsRow(graded),
    gprPicksRow(picks),
    gprTicketsRow(twos, "2-leg parlays"),
    gprTicketsRow(threes, "3-leg parlays"),
    gprTicketsRow(pairs, scorerWord),
    gprInjuryRow(graded.injuries),
    gprTdRow(graded.tds),
    gprModelRow(graded.ratings, "Our ratings alone (unproven)"),
    gprModelRow(graded.sim, "Our simulation"),
    gprLinesRow(graded.score),
  ].filter(Boolean);
  const score = o.scored ? `<span class="gpr-team">How our report did</span>` : fin.home != null && fin.away != null
    ? `<span class="gpr-team${fin.away > fin.home ? " win" : ""}">${escapeHtml(teamName(g.away))} ${fin.away}</span>
       <span class="gpr-at">at</span>
       <span class="gpr-team${fin.home > fin.away ? " win" : ""}">${escapeHtml(teamName(g.home))} ${fin.home}</span>`
    : `<span class="gpr-team">The final score is not in yet</span>`;
  const verdict = v ? `<div class="gpr-verdict ${gprCls(v.tone)}" role="status">
      <span class="gpr-badge" aria-hidden="true">${gprIcon(v.tone)}</span>
      <span class="gpr-say"><b>${v.words}</b>${v.sub ? `<span class="gpr-sub">${escapeHtml(v.sub)}</span>` : ""}</span>
    </div>` : graded.status === "pending" ? `<div class="gpr-verdict ${gprCls("wait")}" role="status">
      <span class="gpr-badge" aria-hidden="true">${gprIcon("wait")}</span>
      <span class="gpr-say"><b>The report is graded once the box score is in</b></span></div>` : "";
  const cols = gprRightWrong(graded);
  const fromRecord = [picks, twos, threes, pairs].some((x) => x.from === "record");
  const note = !rowsHTML.length ? `<p class="gp-res-note">No pick of ours rode on this game.</p>`
    : `<p class="gp-res-note">${fromRecord ? "The picks and parlays are from our record, graded on the box score. "
      : "Each pick and parlay below says how it went at its own line. "}Every read in the report is marked right or
      wrong.</p>`;
  return `<div class="card gp-res" id="${escapeAttr(o.id || "gp-sec-results")}">
    <div class="gp-res-head"><span class="gp-res-k">Final</span>${score}</div>
    ${verdict}
    ${rowsHTML.length ? `<ul class="gpr-rows">${rowsHTML.join("")}</ul>` : ""}
    ${cols}
    ${note}
    <a class="gp-res-more" href="#reportpicks" data-rpk-facts-go="1">How every finished game’s report did</a>
  </div>`;
}
const GPR_ICON = { good: "check", bad: "cross", warn: "dash", info: "info", wait: "clock" };
//: Each tone's class, written whole (detail.css owns them: tests/test_a_rooms_styles_are_its_own).
const GPR_TONE = { good: "gpr-good", bad: "gpr-bad", warn: "gpr-warn", info: "gpr-info", wait: "gpr-wait" };
const gprCls = (tone) => GPR_TONE[tone] || GPR_TONE.wait;
function gprIcon(tone) {
  return typeof icon === "function" ? icon(GPR_ICON[tone] || "dot", 14) : "";
}
//: A share's tone: green at 60% or better, red at 40% or worse, amber between; plain with none.
function gprTone(right, of) {
  if (!of) return "wait";
  const r = right / of;
  return r >= 0.6 ? "good" : r <= 0.4 ? "bad" : "warn";
}
function gprRow(tone, k, v, more) {
  return `<li class="gpr-row ${gprCls(tone)}"><span class="gpr-mark" aria-hidden="true">${gprIcon(tone)}</span>
    <span class="gpr-k">${k}</span><span class="gpr-v">${v}</span>${more || ""}</li>`;
}
//: Our pick to win against the final: {right, words}, or null with no pick or a tie.
function gprCall(g, rep, fin) {
  if (fin.home == null || fin.away == null || fin.home === fin.away) return null;
  const sec = rep && (rep.sections || []).find((s) => s && s.key === "verdict");
  const b = sec && (sec.blocks || []).find((x) => x && x.type === "winner" && x.team);
  if (!b) return null;
  const won = fin.home > fin.away ? g.home : g.away;
  const hi = Math.max(fin.home, fin.away), lo = Math.min(fin.home, fin.away);
  const chance = Number(b.chance);
  const us = `${escapeHtml(teamName(b.team))}${Number.isFinite(chance) && chance > 0 ? ` (${Math.round(chance * 100)}%)` : ""}`;
  const right = b.team === won;
  return { right, words: right ? `<b>${us}</b> — won ${hi}–${lo}`
    : `<b>${us}</b> — ${escapeHtml(teamName(won))} won ${hi}–${lo}` };
}
//: The report's verdict: its pick to win counts twice (it is the headline), each read once.
function gprVerdict(call, graded) {
  let right = 0, of = 0;
  const bits = [];
  if (call) {
    of += 2;
    right += call.right ? 2 : 0;
    bits.push(call.right ? "picked the winner" : "missed the winner");
  }
  const n = Number(graded.graded) || 0, r = Number(graded.right) || 0;
  if (n) {
    of += n;
    right += r;
    bits.push(`${r} of ${n} reads right`);
  }
  if (!of) return null;
  const share = right / of;
  const tone = gprTone(right, of);
  const words = share === 1 ? "The report got this game right"
    : share === 0 ? "The report got this game wrong"
    : tone === "good" ? "The report got this game mostly right"
    : tone === "bad" ? "The report got this game mostly wrong" : "The report was half right on this game";
  const sub = bits.join(" · ");
  return { tone, words, sub: sub ? sub[0].toUpperCase() + sub.slice(1) : "" };
}
//: The reads, in all and by kind: "9 of 14 right" and a chip for each kind it graded.
function gprReadsRow(graded) {
  if (graded.status === "pending") return gprRow("wait", "The report’s reads", "Graded once the box score is in");
  const n = Number(graded.graded) || 0;
  if (!n) return "";
  const r = Number(graded.right) || 0;
  const chips = (graded.groups || []).filter((x) => x && Number(x.graded)).map((x) =>
    `<span class="gpr-chip ${gprCls(gprTone(Number(x.right) || 0, Number(x.graded)))}">${escapeHtml(x.what || x.key)}
      ${Number(x.right) || 0}/${Number(x.graded)}</span>`).join("");
  const sat = (graded.groups || []).reduce((s, x) => s + (Number((x || {}).dnp) || 0), 0);
  return gprRow(gprTone(r, n), "The report’s reads", `<b>${r} of ${n} right</b>${sat
    ? ` <span class="gpr-mute">· ${sat} didn’t play</span>` : ""}`, chips ? `<span class="gpr-chips">${chips}</span>` : "");
}
//: The game's picks: the page's own, graded at their own lines; else the record's (engine/reportoutcome).
function gprPicks(g, rows, out, map) {
  const n = { won: 0, lost: 0, push: 0, void: 0, pending: 0 };
  const seen = new Set();
  for (const r of rows || []) {
    // A read, not a bet (engine/gamereport.READ_ONLY, ZT): graded on the report, never counted as a pick.
    if (!r || (r.bettable === false && r.kind !== "game")) continue;
    const k = [resNorm(r.player || r.team), r.market, String(r.side || "").toLowerCase(), r.line].join("|");
    if (seen.has(k)) continue;
    seen.add(k);
    const x = pickResult(r, g, map || undefined);
    if (x) n[x.status] += 1;
  }
  if (seen.size || !(out.picks || []).length) return { n, list: [], from: "page" };
  const list = out.picks.filter((p) => p && p.market);
  for (const p of list) n[n[p.status] != null ? p.status : "pending"] += 1;
  return { n, list, from: "record" };
}
function gprCounts(n) {
  return [n.won && `<b class="gpr-won">${n.won} won</b>`, n.lost && `<b class="gpr-lost">${n.lost} lost</b>`,
    n.push && `${n.push} pushed`, n.void && `${n.void} void (didn’t play)`,
    n.pending && `<span class="gpr-mute">${n.pending} waiting on the box score</span>`].filter(Boolean).join(" · ");
}
function gprPicksRow(p) {
  const n = p.n;
  if (!n.won && !n.lost && !n.push && !n.void && !n.pending) return "";
  const tone = n.won + n.lost ? (n.won > n.lost ? "good" : n.won < n.lost ? "bad" : "warn") : "wait";
  const more = p.list.length ? `<details class="gpr-more"><summary>See each pick</summary><ul class="gpr-list">${
    p.list.map((x) => gprPickLI(x)).join("")}</ul></details>` : "";
  return gprRow(tone, "Our picks", gprCounts(n), more);
}
//: The game's tickets of one kind: the page's own, graded leg by leg; else the record's.
function gprTickets(g, gp, out, kind, map) {
  const page = ((gp || {})[kind] || []).map((t) => ticketResult(t.legs, g, map || undefined)).filter(Boolean);
  if (page.length) return { list: page, from: "page", legs: null };
  const rec = ((out.tickets || {})[kind] || []).filter((t) => t && (t.legs || []).length);
  return { list: rec, from: rec.length ? "record" : "page", legs: rec };
}
function gprTicketsRow(t, label) {
  if (!t.list.length) return "";
  const won = t.list.filter((x) => x.status === "won").length;
  const lost = t.list.filter((x) => x.status === "lost").length;
  const open = t.list.filter((x) => x.status === "pending" || x.status === "open").length;
  const tone = won + lost ? gprTone(won, won + lost) : "wait";
  const say = `<b>${won} of ${t.list.length} hit</b>${
    open ? ` <span class="gpr-mute">· ${open} waiting on the box score</span>` : ""}`;
  const more = t.legs && t.legs.length ? `<details class="gpr-more"><summary>See each ticket</summary><ul class="gpr-list">${
    t.legs.map((x, i) => `<li class="gpr-ticket ${gprCls(gprSt(x.status))}"><div class="gpr-ticket-h"><span class="gpr-mark"
      aria-hidden="true">${gprIcon(gprSt(x.status))}</span>Ticket ${i + 1}: ${gprStWord(x.status)}</div>
      <ul class="gpr-list gpr-legs">${(x.legs || []).map((l) => gprPickLI(l)).join("")}</ul></li>`).join("")}</ul></details>`
    : "";
  return gprRow(tone, label, say, more);
}
function gprSt(s) {
  return s === "won" ? "good" : s === "lost" ? "bad" : s === "push" || s === "void" ? "info" : "wait";
}
function gprStWord(s) {
  return s === "won" ? "won" : s === "lost" ? "lost" : s === "void" ? "void" : s === "push" ? "push" : "waiting";
}
//: One pick off the record in plain words, with how it went: "Jahmyr Gibbs over 74.5 rushing yards — 142".
const GPR_SCORE = { anytime_td: "to score a touchdown", anytime_goal: "to score a goal", goals: "to score a goal",
                    first_td: "to score the first touchdown" };
function gprPickWords(p) {
  const m = String(p.market || "");
  const side = String(p.side || "").toUpperCase();
  const down = side === "UNDER" || side === "NO";
  const num = (x) => { const v = Number(x); return Number.isInteger(v) ? String(v) : v.toFixed(1); };
  const club = escapeHtml(teamName(p.team || p.player || ""));
  if (p.game || RES_GAME_MARKETS.has(m)) {
    if (m === "moneyline") return `${club} to win`;
    if (m === "spread") {
      const ln = -Number(p.line);
      return Number.isFinite(ln) ? `${club} ${ln > 0 ? "+" : ln < 0 ? "−" : ""}${num(Math.abs(ln))}` : `${club} spread`;
    }
    if (m === "total") return `${down ? "Under" : "Over"} ${num(p.line)} total`;
    if (m === "team_total") return `${club} ${down ? "under" : "over"} ${num(p.line)}`;
  }
  const who = escapeHtml(p.player || "");
  // a line past one says its number: "to score 2+ goals", "under 1.5 goals" (js/report.js scoreWords)
  const many = m !== "first_td" && Number.isFinite(Number(p.line)) && p.line !== "" && p.line != null
    && Number(p.line) > 0.5;
  const unit = m === "anytime_td" ? "touchdowns" : "goals";
  if (GPR_SCORE[m] && many) {
    return `${who} ${down ? `under ${num(p.line)} ${unit}` : `to score ${Math.floor(Number(p.line)) + 1}+ ${unit}`}`;
  }
  if (GPR_SCORE[m]) return `${who} ${down ? "not " : ""}${GPR_SCORE[m]}`;
  const line = p.line == null ? "" : ` ${num(p.line)}`;
  return `${who} ${down ? "under" : "over"}${line} ${escapeHtml(marketWord(m).toLowerCase())}`;
}
function gprPickLI(p) {
  const st = String(p.status || "");
  const tone = gprSt(st);
  const m = String(p.market || "");
  const a = Number(p.actual);
  const did = p.actual == null || !Number.isFinite(a) ? (st === "void" ? "didn’t play" : st === "push" ? "push" : "")
    : GPR_SCORE[m] ? (a > 0 ? `scored${a > 1 ? ` ${a}` : ""}` : "didn’t score")
    : RES_GAME_MARKETS.has(m) ? "" : `had ${Number.isInteger(a) ? a : a.toFixed(1)}`;
  return `<li class="${gprCls(tone)}"><span class="gpr-mark" aria-hidden="true">${gprIcon(tone)}</span><span>${
    gprPickWords(p)}${did ? ` <span class="gpr-mute">— ${did}</span>` : ""}${
    st === "pending" || st === "open" ? ` <span class="gpr-mute">— waiting</span>` : ""}</span></li>`;
}
//: The injury report: green when everyone it listed did as it said and no regular sat off it.
function gprInjuryRow(inj) {
  if (!inj || !inj.words) return "";
  const right = Number(inj.right) || 0, wrong = Number(inj.wrong) || 0;
  const tone = right + wrong ? (!wrong ? "good" : right > wrong ? "warn" : "bad") : "info";
  const w = String(inj.words);
  return gprRow(tone, "The injury report", escapeHtml(w[0].toUpperCase() + w.slice(1)));
}
//: Touchdown chances: how many scored against how many our chances said would.
function gprTdRow(td) {
  if (!td || !Number(td.n)) return "";
  const n = Number(td.n), got = Number(td.scored) || 0, want = Number(td.expected) || 0;
  const tone = Math.abs(got - want) <= Math.max(1, 0.25 * n) ? "good" : "warn";
  return gprRow(tone, "Touchdown chances", `<b>${got} of ${n} scored</b> <span class="gpr-mute">· our chances said about ${
    want.toFixed(1)}</span>`);
}
//: Our ratings' and the simulation's own picks to win (shown beside the call, never counted in it).
function gprModelRow(x, label) {
  if (!x || !x.words || (x.status !== "right" && x.status !== "wrong")) return "";
  const w = String(x.words).replace(/^(right|wrong) — (they |it )?/, "");
  return gprRow(x.status === "right" ? "good" : "bad", label, `<b>${x.status === "right" ? "Right" : "Wrong"}</b> — ${
    escapeHtml(w)}`);
}
//: The lines against the final: the market's, never ours to be right or wrong about.
function gprLinesRow(sc) {
  if (!sc || !sc.words) return "";
  return gprRow("info", "The lines", escapeHtml(String(sc.words).replace(/^the lines had /, "")));
}
//: What the report got right and wrong, by name: its best calls and biggest misses, and anyone it missed.
function gprRightWrong(graded) {
  const item = (x) => {
    if (x && typeof x === "object") {
      const who = x.player ? `<b>${escapeHtml(x.player)}</b>${x.label ? ` <span class="gpr-mute">(${escapeHtml(x.label)})</span>` : ""} — ` : "";
      return `<li>${who}${escapeHtml(x.words || "")}</li>`;
    }
    return `<li>${escapeHtml(String(x || ""))}</li>`;
  };
  const good = (graded.best_rows || graded.best || []).map(item);
  const bad = (graded.worst_rows || graded.worst || []).map(item);
  for (const m of ((graded.injuries || {}).missed || [])) bad.push(item(m));
  if (!good.length && !bad.length) return "";
  const col = (tone, head, xs) => xs.length ? `<div class="gpr-col ${gprCls(tone)}"><div class="gpr-col-h">${
    gprIcon(tone)} ${head}</div><ul>${xs.join("")}</ul></div>` : "";
  return `<div class="gpr-cols">${col("good", "What it got right", good)}${col("bad", "What it got wrong", bad)}</div>`;
}
/* THE WAY BACK TO EVERY FINISHED GAME (js/reportpicks.js rpFactsHTML): the
   Final card's link opens Report Picks at "How our reports did". */
if (typeof window !== "undefined" && !window._rpkFactsBound) {
  window._rpkFactsBound = true;
  document.addEventListener("click", (e) => {
    const a = e.target.closest && e.target.closest("[data-rpk-facts-go]");
    if (a) window._rpWantFacts = true;
  });
}
/* EACH GAME'S WATCH BETWEEN ITS REPORT'S BUILDS (engine/reportwatch,
   2026-11-17; Ethan: "make sure the game reports keep a constant watch and
   update on nfl news and injuries"). The watcher writes a free file every
   five minutes; the game page, redrawn each minute with the board, reads it
   again at most every two (js/report.js newsRead, the Parlays page's read
   too), and redraws once more when it has moved. Its game's entry is the
   report's "Since this report was written" card (watchCardHTML). */
function reportWatchFor(g, sport) {
  const R = window.QBReport, id = state.gameId;
  if (!R || !R.newsRead) return null;                 // the report waits for that file too, and is drawn again with it
  R.newsRead().then((moved) => { if (moved && state.view === "game" && state.gameId === id) renderGamePage(); });
  return R.gameNews(sport, `${g.away}@${g.home}`);
}
/* A weather number the page can print: present and a real number (null reads as 0 to Number, and is none). */
function wxNum(v) { return v != null && v !== "" && Number.isFinite(Number(v)); }

/* BAD WEATHER, SAID FIRST (step AIO; Ethan, 27 November 2026, on Broncos at Steelers' page: "if the weather is going
   to be bad for that game, like high wind or rain or both or snow or whatever, it needs to be in red and shown at the
   top so people know instantly that this game is going to be a rainy game or a snowy game"). A red line under the
   game's date, and the same one at the top of its report, for an outdoor game whose forecast carries what our
   measurements say changes a game:
     * rain or snow when the chance of it is 60% or more, the bar the board itself calls likely (engine/nflwx
       PRECIP_LIKELY), snow at or below freezing (FREEZING_F);
     * for football, a wind of 13 mph or more at kickoff, the top of the forecast ranges the wind was measured in
       (engine/wxfit.FORECAST_RANGES).
   Each says what it has done to the numbers, measured on 2016-2025 games (engine/weather: WIND_FORECAST's "13+"
   row, RAIN, SNOW; tests/test_bad_weather_is_said_first.py holds these to them). No forecast (a dome, a roof read
   as closed, a game the pull never reached): no warning.
   A FREEZING GAME IS SAID TOO (step AIY; Ethan, 29 November 2026: "we need to do a cold weather warning for freezing
   games"): a football game at or below freezing (FREEZING_F) without snow, which has its own line. Measured first,
   as the wind and the rain were: cold on its own has not clearly moved players' numbers (engine/weather: FREEZE is
   empty) or the game's total against the closing line (52 games at 21-32°F ran 0.5 points under it, ±1.8), so the
   line says so and that our numbers are not changed for it. */
const WX_ALERT = {
  precipLikely: 0.6, freezingF: 32, windMph: 13,
  wind: { pass_td: 0.870, rec_yds: 0.926 },
  rain: { rec_yds: 0.869, pass_yds: 0.887 },
  snow: { rec_yds: 0.834, receptions: 0.805 },
};
function wxCut(x) { return Math.round((1 - Number(x)) * 100); }
/* {kinds, head, said, does} for a game whose forecast is bad, else null. */
function wxAlert(g, sport) {
  const w = (g && g.weather) || {};
  const football = sport === "nfl" || sport === "cfb";
  if (!football && sport !== "mlb") return null;
  const roof = String((g && g.roof) || "").toLowerCase();
  if (w.dome || w.retractable || (g && g.indoor) || roof === "dome" || roof === "closed") return null;
  if (w.measured === false || !wxNum(w.temp_f)) return null;
  const temp = Number(w.temp_f);
  const wind = wxNum(w.wind_mph) ? Number(w.wind_mph) : 0;
  const chance = wxNum(w.precip_chance) ? Number(w.precip_chance) : null;
  const likely = chance != null && chance >= WX_ALERT.precipLikely;
  const snow = !!w.snow || (likely && temp <= WX_ALERT.freezingF);
  const rain = !snow && (!!w.rain || (likely && temp > WX_ALERT.freezingF));
  const windy = football && wind >= WX_ALERT.windMph;
  const freezing = football && !snow && temp <= WX_ALERT.freezingF;
  if (!snow && !rain && !windy && !freezing) return null;
  const at = sport === "mlb" ? "first pitch" : "kickoff";
  // "Windy game", "Windy and rainy game", "Freezing game", "Windy and freezing game".
  const words = [windy && "windy", snow ? "snowy" : rain ? "rainy" : "", freezing && "freezing"].filter(Boolean);
  const head = `${(words.length > 1 ? `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}` : words[0])
    .replace(/^./, (c) => c.toUpperCase())} game`;
  const said = [];
  if (windy) said.push(`${Math.round(wind)} mph${w.wind_dir ? ` ${w.wind_dir}` : ""} wind`);
  const pct = chance != null ? Math.round(chance * 100) : null;
  // "an 80%", "an 11%", "a 70%": the article the number is said with.
  const art = pct != null && (pct === 8 || pct === 11 || pct === 18 || (pct >= 80 && pct <= 89)) ? "an" : "a";
  if (snow || rain) said.push(pct != null ? `${art} ${pct}% chance of ${snow ? "snow" : "rain"}`
    : `${snow ? "snow" : "rain"} likely`);
  const sentence = said.length ? `${said.join(" and ")} at ${at}, ${Math.round(temp)}°F` : `${Math.round(temp)}°F at ${at}`;
  const does = [];
  if (football && windy) {
    does.push(`Wind this strong has cut passing touchdowns about ${wxCut(WX_ALERT.wind.pass_td)}% and receiving yards about ${
      wxCut(WX_ALERT.wind.rec_yds)}%`);
  }
  if (football && snow) {
    does.push(`snow has cut receivers’ yards about ${wxCut(WX_ALERT.snow.rec_yds)}% and their catches about ${
      wxCut(WX_ALERT.snow.receptions)}%`);
  } else if (football && rain) {
    does.push(`rain has cut receivers’ yards about ${wxCut(WX_ALERT.rain.rec_yds)}% and passing yards about ${
      wxCut(WX_ALERT.rain.pass_yds)}%`);
  }
  const cold = !freezing ? "" : `${does.length ? "Cold" : "Below freezing, cold"} on its own has not clearly changed players’ ${
    ""}numbers or the game’s total against the closing line (NFL games, 2016–2025), so our numbers are not changed for it.`;
  const doesSaid = [!does.length ? "" : `${does.join("; ").replace(/^./, (c) => c.toUpperCase())
    } (NFL games, 2016–2025). Our player numbers for this game already include it.`, cold].filter(Boolean).join(" ");
  return { kinds: [windy && "wind", rain && "rain", snow && "snow", freezing && "cold"].filter(Boolean), head,
           said: sentence.replace(/^./, (c) => c.toUpperCase()), does: doesSaid };
}
function wxAlertHTML(g, sport) {
  const a = wxAlert(g, sport);
  if (!a) return "";
  return `<div class="wx-alert" role="alert"><span class="wx-alert-ico">${icon("warn", 16)}</span>
    <div><b class="wx-alert-head">${escapeHtml(a.head)}</b> <span class="wx-alert-said">${escapeHtml(a.said)}</span>${
      a.does ? `<p class="wx-alert-does">${escapeHtml(a.does)}</p>` : ""}</div></div>`;
}

/* THE SIM GAME HAS A PAGE OF ITS OWN (Ethan, 2026-12-01: "we offer it as a button when you click on the game to go
   look at the game report. There can be a button to take you to the sim page"). The game page carries the button
   near its top; the Sim Games page (#sim/<league>/<game>, js/simgame.js) plays the game, and tells a reader without
   a subscription what it holds, as the game report does. */
function simButtonHTML(g) {
  const slug = gameSlug(g);
  if (!slug) return "";
  return `<div id="gp-sec-sim" class="gp-sim-cta"><a class="gp-sim-go" href="#sim/${escapeAttr(state.sport)}/${escapeAttr(slug)}">
    <span class="gp-sim-play" aria-hidden="true">▶</span>
    <span class="gp-sim-words"><b>Watch the simulated game</b><small>${state.sport === "mlb"
      ? "The typical game of 10,000, played pitch by pitch in the ballpark: every pitch and every ball in play, both lineups, both box scores as they build and our picks counted across every game"
      : state.sport === "nhl"
      ? "The typical game of 10,000, played shot by shot on the rink: who is on the ice every shift, both box scores as they build and our picks counted across every game"
      : state.sport === "nba" || state.sport === "cbb" || state.sport === "wnba"
      ? "The typical game of 10,000, played possession by possession on the court: every shot where it was taken, who is on the floor, both box scores as they build and our picks counted across every game"
      : "The typical game of 10,000, played snap by snap: the box score as it builds, the win chance after every play and our picks counted across every game"}</small></span>
    <span class="gp-sim-arrow" aria-hidden="true">›</span></a></div>`;
}

function gameReportHTML(g, extras) {
  const d = state.data || {};
  const r = gameReportFor(g);
  // Every league's board writes a report for every game it holds
  // (engine/gamereport, engine/leaguereport), so a locked board teases
  // each of them.
  const locked = !r && !_grFailed && d.locked && d.locked.game_reports;
  if (!r && !locked) return "";
  // The game's own parlays, with the books that hold each leg, so every
  // ticket in the report can be bet whole (js/report.js parlayBet).
  const parlays = (((d.game_parlays || {}).games) || []).find((x) => x && x.home === g.home && x.away === g.away);
  if (parlays) extras = Object.assign({}, extras, { parlays });
  // A finished game: the report grades its picks, reads, tickets and call (app.js reportResults).
  const results = reportResults(g);
  if (results) extras = Object.assign({}, extras, { results });
  // Bad weather at the top of the report too (wxAlert), until the game is final.
  const wxa = results ? "" : wxAlertHTML(g, state.sport);
  if (wxa) extras = Object.assign({}, extras, { wxAlert: wxa });
  // What the watch has seen since the report was built (reportWatchFor).
  const watch = r && !results ? reportWatchFor(g, state.sport) : null;
  if (watch) extras = Object.assign({}, extras, { watch });
  if (window.QBReport) return window.QBReport.html(r, extras);
  const id = state.gameId;
  loadReport().then(() => { if (state.view === "game" && state.gameId === id) renderGamePage(); });
  return `<div id="gp-sec-report" class="gr"><p class="loading">Loading the game report…</p></div>`;
}

function matchupScanHTML(g) {
  const scan = g && g.scan;
  if (!scan || !scan.units) return "";
  const away = g.away, home = g.home;
  const d = state.data || {};
  const reads = (d.scan_reads || {})[`${away}@${home}`];
  const locked = !reads && d.locked && d.locked.scan_reads;
  const u0 = (scan.units || {})[home] || (scan.units || {})[away] || {};
  // The split itself is the card's top line (tapeBasis): said once.
  const blend = u0.blend != null && u0.games ? "The big number mixes in last season by the share above — the mix that best predicted the rest of a season when we tested it. “This season” under it is this season on its own." : "";
  /* ONE LIST OF MISMATCHES. The game plan's "The matchup" step says the
     scan's top three edges (engine/gameplan.matchup_lines); with a plan on
     the page this box keeps only the ones after them — Ethan, 2026-09-28:
     "remove the other duplicate the same way." */
  const planOn = !!gamePlanFor(g);
  const edges = (scan.edges || []).slice(planOn ? 3 : 0, 5);
  /* ONE INJURY LIST. The game plan's "Who is out, and where the work goes"
     step is built from these same rows (engine/gameplan.absences), so with
     a plan on the page this card was the list twice — Ethan, 2026-09-28,
     PHI@CHI: "We show the injuries twice." Without a plan (locked, or none
     built) the scan keeps its own. */
  const inj = planOn ? [] : (scan.injuries || []);
  const players = (reads && reads.players) || [];
  const micro = (reads && reads.microscope) || [];
  const n = scanTeams(scan);
  const adjusted = ((scan.method || {}).opponent_adjusted) !== false;
  const cov = scanCoverageHTML(scan, away) + scanCoverageHTML(scan, home);
  return `<div id="gp-sec-scan" class="ms">
    <div class="section-title">Matchup scan
      <span class="sub">— where each side is strong and weak, who could shine and who could struggle</span></div>
    ${scanTapeHTML(scan, away, home)}
    ${/* WHO THE BOOKS TOOK DOWN before kickoff (engine/pricedplayers):
          Zay Flowers, 2026-09-26, off every book while the report still
          read Questionable. No read for them below, and this says why. */
      (scan.pulled || []).length ? `<p class="ms-note ms-pulled"><b>Taken down by the books:</b> ${
        escapeHtml(scan.pulled.join(", "))} — priced in an earlier pull and on no book now, before kickoff.
        Treated as out: no read for ${scan.pulled.length === 1 ? "that player" : "them"} below, until the report or the books say otherwise.</p>` : ""}
    <p class="ms-note">Ranked 1–${n}, 1 best, ${adjusted ? "adjusted for the opponents each team has faced"
      : "not adjusted for schedule, so a soft schedule flatters a unit"}. ${escapeHtml(blend)}</p>
    ${edges.length ? `<div class="card ms-edges"><div class="ms-sub">${planOn ? "More mismatches" : "Biggest mismatches"}</div>
      <ul>${edges.map((e) => { const [who, what] = scanEdgeLine(e, n);
        return `<li class="${e.gap > 0 ? "off" : "def"}"><b>${escapeHtml(who)}</b> — ${escapeHtml(what)}</li>`; }).join("")}</ul></div>` : ""}
    ${inj.length ? `<div class="card ms-inj"><div class="ms-sub">Injuries and what they open</div>
      ${inj.map((i) => `<div class="ms-inj-row">${playerAvatar(i.player, i.team, { size: 32, headshot: i.headshot })}
        <span class="ms-inj-who"><b>${escapeHtml(i.player)}</b> <span class="mini">${escapeHtml(i.team || "")} ${escapeHtml(i.position || "")}</span>
          <span class="chip ${i.status === "QUESTIONABLE" ? "" : "down"}">${escapeHtml(i.status.toLowerCase())}</span></span>
        <span class="ms-inj-opens">${escapeHtml(i.opens || "")}</span></div>`).join("")}</div>` : ""}
    ${cov ? `<div class="ms-cov-row">${cov}</div>` : ""}
    ${players.length ? `<div class="ms-sub ms-sub-top">Who could shine, who could struggle</div>
      <div class="ms-reads">${players.map(scanReadHTML).join("")}</div>` : locked
      ? `<div class="card ms-locked"><b>Who could shine and who could struggle</b> — a read on every player with a prop,
          with the reasons for and against, is part of the subscription.</div>` : ""}
    ${micro.length ? `<div class="card ms-micros"><div class="ms-sub">Props under the microscope</div>
      <p class="ms-note">The markets the good reads point at, as this board prices them, likeliest first.</p>
      ${micro.map(scanMicroHTML).join("")}</div>` : ""}
    <p class="ms-note">${adjusted
      ? `Each player read counts only what the model measured to predict: the player’s share of the work, what this
      defense gives up in the bet’s own stat, and the points the lines expect the team to score — the same
      numbers already inside our chances, so the scan moves none of them. The rest is shown as “also
      noticed”: pressure, unit rankings, missed tackles, a starting corner out, a receiver’s zone-or-man
      split. Tested against the NFL’s 2022–2025 games, none predicted a player’s line beyond those. Coverage
      and pass-rush counts are this season’s (Pro Football Reference, via nflverse); man and zone rates come
      from the newest season charted.`
      : `None of this moves our numbers: the NFL versions of these reasons, tested against four seasons,
      added nothing to the model, and the college ones have not been measured. College units are
      CollegeFootballData’s advanced season numbers with garbage time taken out; there is no public
      coverage charting for college.`}</p>
  </div>`;
}

/* THE MLB MATCHUP SCAN on the game page (engine/mlb/scan; Ethan,
   2026-09-26: "who's going to struggle and who's going to do good ... left
   hand and right hand"). Each starter against the other lineup — his hand,
   strikeout rate, expected ERA and the slugging he allows to lefties and
   righties — the pens, the park, the wind and the umpire; then the read on
   every hitter and starter, in the football scan's own rows. */
function mlbScanHTML(g) {
  const t = g && g.mlb_tape;
  if (!t || !t.sides) return "";
  const d = state.data || {};
  const reads = (d.scan_reads || {})[`${g.away}@${g.home}`];
  const locked = !reads && d.locked && d.locked.scan_reads;
  const players = (reads && reads.players) || [];
  const pct = pctOr;
  const slg = (x) => x == null ? "—" : `.${Math.round(x * 1000)}`;
  const side = (team) => {
    const s = t.sides[team] || {}, sp = s.starter;
    const opp = team === g.home ? g.away : g.home;
    const lineK = (t.sides[opp] || {}).k_rate;
    const vh = (t.sides[opp] || {}).vs_hand;
    return `<div class="card mlb-tape-side">
      <div class="ms-sub">${escapeHtml(teamName(team))}</div>
      ${sp ? `<div class="mlb-tape-row"><b>${escapeHtml(sp.name)}</b> <span class="mini">${escapeHtml(sp.throws || "")}HP</span></div>
        <div class="mlb-tape-row">Strikes out ${pct(sp.k_rate)} · expected ERA ${Number(sp.xera).toFixed(2)}</div>
        <div class="mlb-tape-row">Slugging allowed: lefties ${slg(sp.slg_vs_l)} · righties ${slg(sp.slg_vs_r)}</div>
        ${s.mix ? `<div class="mlb-tape-row">Throws ${escapeHtml(s.mix)}</div>` : ""}
        <div class="mlb-tape-row">Facing a lineup that strikes out ${pct(lineK)}${vh ? ` and hits ${escapeHtml(vh.hand)}HP ${
          vh.factor >= 1 ? "+" : "−"}${Math.abs(Math.round((vh.factor - 1) * 100))}% vs its usual (${vh.hitters} hitters measured)` : ""}</div>`
        : `<div class="mlb-tape-row mini">Starter not announced yet</div>`}
      <div class="mlb-tape-row mini">Bullpen${s.pen_rank ? ` ranks ${s.pen_rank}` : ""}${
        s.pen_fatigue != null ? ` · ${Number(s.pen_fatigue).toFixed(1)} relief innings the last two days` : ""}</div>
    </div>`;
  };
  const env = [];
  if (t.park) env.push(`${escapeHtml(t.park.name)}: home runs ${Math.round((t.park.hr - 1) * 100) >= 0 ? "+" : ""}${Math.round((t.park.hr - 1) * 100)}%`);
  if (t.weather && !t.weather.roof_closed && t.weather.wind_mph) env.push(`wind ${Math.round(t.weather.wind_mph)} mph ${escapeHtml(t.weather.wind || "")}`);
  if (t.weather && t.weather.roof_closed) env.push("closed roof");
  if (t.umpire && t.umpire.name) env.push(`plate umpire ${escapeHtml(t.umpire.name)}`);
  return `<div id="gp-sec-scan" class="ms">
    <div class="section-title">Matchup scan
      <span class="sub">— each starter against the other lineup, and who could shine or struggle</span></div>
    <div class="mlb-tape">${side(g.away)}${side(g.home)}</div>
    ${env.length ? `<p class="ms-note">${env.join(" · ")}</p>` : ""}
    ${players.length ? `<div class="ms-sub ms-sub-top">Who could shine, who could struggle</div>
      <div class="ms-reads">${players.map(scanReadHTML).join("")}</div>` : locked
      ? `<div class="card ms-locked"><b>Who could shine and who could struggle</b> — a read on every hitter and
          starter, with the reasons for and against, is part of the subscription.</div>` : ""}
    <p class="ms-note">None of this moves our numbers: every piece — the hitter’s own split against this hand,
      the slugging the starter allows to the batter’s side, expected stats, the park by the batter’s hand, the wind,
      the pens and the umpire — is already inside the model’s chance. The read picks a side; career numbers
      against tonight’s starter are shown and never counted, the samples are too small.</p>
  </div>`;
}

/* THE NHL MATCHUP SCAN on the game page (engine/nhl/scan; Ethan,
   2026-10-03: "the who could do good and who could struggle and all that").
   Scalpy NHL 1.0's order: each side's probable starter first (goals saved
   above expected when the shot model has him), then goals, shots and 5-on-5
   expected goals for and against a game with their league ranks, rest and
   the expected goals; who is out; then the read on every key skater and both
   starters, in the football scan's own rows. */
function nhlScanHTML(g) {
  const t = g && g.nhl_tape;
  if (!t || !t.sides) return "";
  const d = state.data || {};
  const reads = (d.scan_reads || {})[`${g.away}@${g.home}`];
  const locked = !reads && d.locked && d.locked.scan_reads;
  const players = (reads && reads.players) || [];
  const n = t.teams || 32;
  const num = (v, dp = 2) => (v == null || !isFinite(Number(v)) ? "—" : Number(v).toFixed(dp));
  const rk = (r) => (r ? ` <span class="mini">${r} of ${n}</span>` : "");
  const sv = (v) => (v == null ? "" : ` · .${String(Math.round(Number(v) * 1000)).padStart(3, "0")} save rate`);
  const side = (team) => {
    const s = t.sides[team] || {}, r = s.ranks || {};
    const inj = (s.injuries || []).slice(0, 4);
    return `<div class="card mlb-tape-side">
      <div class="ms-sub">${escapeHtml(teamName(team))}</div>
      <div class="mlb-tape-row">${s.starter ? `<b>${escapeHtml(s.starter)}</b>${sv(s.starter_sv)}${
        s.starter_gsax != null ? ` · ${Number(s.starter_gsax) > 0 ? "+" : ""}${num(s.starter_gsax, 1)} saved above expected` : ""}${
        s.starter_sure ? "" : ` <span class="chip">not settled</span>`}` : `<span class="mini">Starter not known yet</span>`}</div>
      <div class="mlb-tape-row">Goals a game ${num(s.gf)}${rk(r.gf)} · allowed ${num(s.ga)}${rk(r.ga)}</div>
      <div class="mlb-tape-row">Shots a game ${num(s.sog_for, 1)}${rk(r.sog_for)} · allowed ${num(s.sog_against, 1)}${rk(r.sog_against)}</div>
      ${s.xgf_ev != null ? `<div class="mlb-tape-row">5-on-5 expected goals ${num(s.xgf_ev)}${rk(r.xgf_ev)} · allowed ${num(s.xga_ev)}${rk(r.xga_ev)}</div>` : ""}
      ${s.xg != null ? `<div class="mlb-tape-row">Expected tonight: ${num(s.xg)} regulation goals</div>` : ""}
      ${s.b2b ? `<div class="mlb-tape-row"><span class="chip down">Second night of a back-to-back</span></div>` : ""}
      ${inj.length ? `<div class="mlb-tape-row mini">Injury report: ${inj.map((i) => `${escapeHtml(i.player)} (${escapeHtml(String(i.status || "").toLowerCase())})`).join(", ")}</div>` : ""}
    </div>`;
  };
  // Each side's own games and split (gamesEach): LAK@BOS is 18 and 19.
  const both = [g.away, g.home].map((tm) => t.sides[tm] || {}).filter((s) => s.season_weight != null);
  const gpOf = (tm) => Number((t.sides[tm] || {}).gp_season) || 0;
  const gpSaid = gamesEach(g.away, g.home, gpOf(g.away), gpOf(g.home), true);
  const now = both.map((s) => Math.round(s.season_weight * 100));
  const blend = both.length && gpSaid
    ? `After ${gpSaid} this season, team strength is ${pctRange(now)} this season and ${pctRange(now.map((x) => 100 - x))} last season — early nights lean on the bigger sample.` : "";
  return `<div id="gp-sec-scan" class="ms">
    <div class="section-title">Matchup scan
      <span class="sub">— the starters, each side’s goals and shots, and who could shine or struggle</span></div>
    <div class="mlb-tape">${side(g.away)}${side(g.home)}</div>
    ${(t.pulled || []).length ? `<p class="ms-note ms-pulled"><b>Taken down by the books:</b> ${
      escapeHtml(t.pulled.join(", "))} — priced earlier, on no book now. Treated as out: no read below.</p>` : ""}
    ${blend ? `<p class="ms-note">${escapeHtml(blend)}</p>` : ""}
    ${players.length ? `<div class="ms-sub ms-sub-top">Who could shine, who could struggle</div>
      <div class="ms-reads">${players.map(scanReadHTML).join("")}</div>` : locked
      ? `<div class="card ms-locked"><b>Who could shine and who could struggle</b> — a read on every key skater and
          both starters, with the reasons for and against, is part of the subscription.</div>` : ""}
    <p class="ms-note">None of this moves our numbers: the opposing starter, the shots each side gives up,
      the expected goals and rest are already inside the model’s chance. The read picks a side for the Most
      Likely board, and a player who is out — on the report or taken down by every book — gets no read.</p>
  </div>`;
}

/* THE NBA MATCHUP SCAN on the game page (engine/nba/scan; Ethan, 2026-10-20:
   "offense vs defense ... matchup details ... key matchups and breakout
   players"). The engine formats the tape's rows — scoring, the ratings per
   100, pace, shooting, the threes, the glass, the turnovers, each with its
   rank — and writes the key matchups and the basis; this draws them in the
   football tape's own cells, then the reads. */
function nbaScanHTML(g) {
  // College football's tape where CFBD's scan has none (engine/cfb/scan) is drawn here too, in the same cells.
  const t = g && (g.nba_tape || g.cfb_tape);
  if (!t || !(t.rows || []).length) return "";
  const d = state.data || {};
  const reads = (d.scan_reads || {})[`${g.away}@${g.home}`];
  const players = (reads && reads.players) || [];
  const n = t.teams || 30;
  const cell = (v, r, plain) => `<span class="tp-cell ${plain ? "" : (tapeTier(r, n) || [""])[0]}"><b>${escapeHtml(v)}</b>${r ? `<em>${ordinal(r)}</em>` : ""}</span>`;
  const head = (tm) => `<span class="tp-team">${teamMark(tm, 22)}<b>${escapeHtml(teamName(tm))}</b></span>`;
  // The reads, or the members' word on them; a tape with neither (college football's own) promises none.
  const who = players.length || (!reads && d.locked && d.locked.scan_reads);
  return `<div id="gp-sec-scan" class="ms">
    <div class="section-title">Matchup scan <span class="sub">— offense against defense${who ? ", and who could shine or struggle" : ""}</span></div>
    <div class="card ms-tape"><div class="tp-row tp-head"><span class="tp-k">Rank of ${n}</span>${head(g.away)}${head(g.home)}</div>
      ${t.rows.map((r) => `<div class="tp-row"><span class="tp-k">${escapeHtml(r.label)}</span>${cell(r.a, r.ar, r.plain)}${cell(r.h, r.hr, r.plain)}</div>`).join("")}</div>
    ${(t.edges || []).length ? `<div class="card ms-edges"><div class="ms-sub">Key matchups</div>
      <ul>${t.edges.map((e) => `<li class="${e.tone === "def" ? "def" : "off"}">${escapeHtml(e.text)}</li>`).join("")}</ul></div>` : ""}
    ${t.note ? `<p class="ms-note">${escapeHtml(t.note)}</p>` : ""}
    ${players.length ? `<div class="ms-sub ms-sub-top">Who could shine, who could struggle</div>
      <div class="ms-reads">${players.map(scanReadHTML).join("")}</div>` : !reads && d.locked && d.locked.scan_reads
      ? `<div class="card ms-locked"><b>Who could shine, who could struggle, who could break out</b> — a read on every
          key player, with the reasons for and against, is part of the subscription.</div>` : ""}
    <p class="ms-note">${escapeHtml(t.basis || "")}</p>
  </div>`;
}

//: How old a play file still saying "live" may be before it is taken for a game that ended (pbpLeftLive).
const PBP_LEFT_LIVE_MS = 3 * 3600e3;
const PBP_LEFT_LIVE_ASKED = new Set();
function pbpLeftLive(d, strip, event, now = Date.now()) {
  if (!d || (d.live || {}).state !== "live") return false;
  const at = utcMs(d.generated_at);
  if (!Number.isFinite(at) || now - at < PBP_LEFT_LIVE_MS) return false;
  const g = (strip || []).find((x) => x && String(x.event_id || x.game_pk) === String(event));
  return !(g && (g.live || {}).state === "live");
}

function renderGamePage() {
  const host = document.getElementById("game-body");
  if (!host) return;
  // A deep link renders before the slate arrives; renderAll calls back.
  if (!state.data) { host.innerHTML = `<p class="loading">Loading the slate…</p>`; return; }
  let g = findGame(state.gameId);
  // The screen wears the game's two clubs while its page is the one open (app.js pageClubOn, GAMEWASH1);
  // a game not on the slate names none.
  if (state.view === "game" && typeof pageClubOn === "function") {
    pageClubOn(g && g.away && g.home ? `${state.sport}:${g.away}+${state.sport}:${g.home}` : "");
  }
  if (!g) {
    host.innerHTML = `${state.data.unread ? outageHTML("this game", state.sport) : `<div class="empty-slate"><div class="es-icon">${icon("stadium", 30)}</div>
      <div class="es-title">That game isn’t on the current slate</div>
      <div class="es-sub">Slates roll over each day. Head back to the board for
      today’s games.</div></div>
      ${askAgainHTML("game", state.gameId)}`}
      <button class="btn ghost gp-back" id="gp-back" style="margin-top:14px">${escapeHtml(detailBackLabel())}</button>`;
    const b = document.getElementById("gp-back");
    if (b) b.addEventListener("click", detailBack);
    return;
  }
  // Saved for later (app.js spoiledG): the page says the game is on, and
  // its score, its bases and its room wait until it is opened.
  if (spoiledG(state.sport, g)) g = { ...g, live: { state: (g.live || {}).state, period: (g.live || {}).period } };
  // The cards drawn below know they are on their own game's page
  // (app.js cardInGame): the matchup, the kickoff and the weather lines
  // the header carries are not printed again on every one of them.
  CARD_GAME = g;
  const mlb = state.sport === "mlb";
  const nba = state.sport === "nba" || state.sport === "wnba" || state.sport === "cbb";
  const w = g.weather || {};
  // Park factors. This line was DROPPED in the 08-11 desktop-sheet
  // rewrite while two Key-insights lines kept reading f.hr — and
  // because both sit behind `mlb &&`, the short-circuit hid the
  // ReferenceError from every NFL page while EVERY MLB game page
  // crashed blank for a week (Ethan, 2026-08-18: "it just takes you
  // to a blank screen"). A guard that only trips on one sport is why
  // the render sweep and the NFL-fixture tests stayed green.
  const f = g.factors || {};
  const live = g.live || {};
  const isLive = live.state === "live";
  const isFinal = live.state === "final";
  // A finished game's lines are its close, in every league (app.js closedLine, step ADT).
  const gl = isFinal ? closedLine(g) : g;

  // The picks kept from before the start (keptPicksFor), where the board's are gone.
  const kept = keptPicksFor(g) || {};
  const liveProps = (state.data.recommendations || [])
    .map((r) => ({ ...r, _ok: passesFilters(r) }))
    .filter((r) => propInGame(r, g));
  const props = liveProps.length ? liveProps : (kept.edge || []).map((r) => ({ ...r, _ok: true }));
  const shown = props.filter((r) => (state.gameShowAll ? true : r._ok));
  // A college game still to tip whose props the pull does not buy: how many it bought (0 otherwise).
  const unbought = props.length ? 0 : unboughtCollege(g);
  /* A LOCKED BOARD'S PROPS ARE PRICED, NOT ABSENT (9 December 2026). A reader without the subscription gets the
     board with its props taken out (`locked.recommendations` their count), and every game's Edge picks then said
     "No prop prices for this game yet" and "Books usually post them on game day" beside priced props: the
     section says what the page's other locked sections say. An unbought college game keeps its own words, which
     are true for every reader. */
  const propsLocked = !props.length && !unbought && !!((state.data || {}).locked || {}).recommendations;
  const liveBets = (state.data.game_bets || [])
    .map((b) => ({ ...b, _ok: passesGameBet(b) }))
    .filter((b) => b.home === g.home && b.away === g.away);
  const bets = liveBets.length ? liveBets : (kept.bets || []).map((b) => ({ ...b, _ok: passesGameBet(b) }));
  const betsShown = bets.filter((b) => (state.gameShowAll ? true : b._ok));
  const liveShots = (state.data.long_shots || []).filter((r) => propInGame(r, g));
  const shots = liveShots.length ? liveShots : (kept.shots || []).slice();
  /* THE OTHER BOARD, WHICH THIS PAGE HAS NEVER DRAWN. Ethan, 2026-09-09,
     looking at the Week 1 opener: "when you click on a game on the
     reccomended page and u scroll down to the reccomended props, is that
     showing just edge bets? if so, we need to show both edge bets and
     most likley bets."

     It was. `recommendations`, `game_bets` and `long_shots` are all one
     book — the edge book — and the likelihood board was never read here
     at all. On NE/SEA that meant a page showing one prop while two of
     its players sat on the Most Likely board, with nothing on screen to
     say the other rows existed.

     ITS OWN SECTION, AND OUT OF THE HEADLINE COUNT. The two books do not
     share a record and must not (tests/test_books_never_bleed.py); a
     page that adds them into one "Recommended" number is exactly where
     that separation would start to rot. So the tile is separate, the
     section is separate, and the wording says which book you are looking
     at — the same way Long shots already does.

     `showableLikelyRow` is the gate the Most Likely page itself applies,
     so a row refused there is refused here rather than surfacing on a
     page nobody thought to re-check. */
  const liveLikely = (state.data.most_likely || [])
    .filter(showableLikelyRow)
    .filter((r) => propInGame(r, g));
  const gameLikely = liveLikely.length ? liveLikely : (kept.shelf || []).filter(showableLikelyRow);
  const likelies = oneBoardOn() ? [] : gameLikely.filter((r) => !likelyDropped(r));
  // …the ones whose chance has fallen under the bar since (likelyDropped)…
  const droppedHere = gameLikely.filter(likelyDropped);
  // …and this game's picks that came off the board, with why (likelyPulled).
  const pulled = likelyPulled().filter((e) => (e.kind === "game"
    ? [e.home, e.away].includes(g.home) && [e.home, e.away].includes(g.away)
      || e.matchup === `${g.away} @ ${g.home}`
    : propInGame(e, g)));
  // The old shelf's two folds (dropped, pulled), counted once for the
  // jump row and the heading below.
  const offHere = droppedHere.length + pulled.length;

  // The header re-uses the same art the strip card draws, at full width.
  const art = mlb ? ballpark(g) : nba ? court(g) : state.sport === "nhl" ? rink(g) : stadium(g);
  const cond = nba ? "Indoor hardwood" : state.sport === "nhl" ? "Indoor ice"
    : w.dome ? (w.retractable ? "Retractable roof · expected closed" : "Indoor")
    // NO NUMBER, NO FORECAST (22 November 2026): a game the weather pull never reached, or one it reached
    // without a temperature, printed "NaN°F" and "NaNmph" here as a forecast, where the strip card says it
    // honestly (app.js wxKnown). It says so here too; a wind it lacks is left out.
    : !wxNum(w.temp_f) ? (g.indoor ? "Indoor" : "Outdoor · weather not pulled")
    // Same rule as the strip card: an unmeasured prior is not a forecast.
    : w.measured === false ? "Outdoor · weather not pulled"
    : `${Math.round(w.temp_f)}°F${wxNum(w.wind_mph) ? ` · ${Math.round(w.wind_mph)}mph${w.wind_dir ? " " + w.wind_dir : ""}` : ""}${
      isLive || isFinal ? "" : mlb ? " · first-pitch forecast" : " · kickoff forecast"}${
      // A game abroad reads MET Norway's forecast (engine/sources/metno),
      // and its licence asks for the credit wherever its data shows.
      w.source === "met-norway" ? " · weather data from MET Norway" : ""}`;
  const gpLines = gameMarketsHTML(g, { mlb, isFinal, open: true });
  const gpCrowd = isFinal ? "" : crowdStripHTML(g);
  const gpMoney = isFinal ? "" : gameMoneyHTML(g);
  // THE JUMP ROW BEFORE THE MARKETS ON A PHONE (DESIGN_QUEUE; the owner's yes, 9 December 2026). On a 390 phone the
  // markets' two panels, inside the hero, put the row of this game's sections (Sim game, the scan, Edge picks, long
  // shots) 1.4 screens down; the books keep theirs at the top of an event page. There the row comes straight after
  // the hero, and the panels after it in a card of their own. A wider screen keeps them beside the lines.
  const marketsAfter = isPhone() && !!(gpCrowd || gpMoney);
  // HOW THIS GAME'S PICKS HOLD UP (app.js gameKindsFold), whether or not the one board draws them: the same picks.
  const inKinds = g.kinds ? gameLikely.filter((r) => r.kinds && !likelyDropped(r)) : [];
  const gpScripts = inKinds.length > 1 ? gameKindsFold(g, inKinds, "gk") : "";
  const score = (side) => (live.home_score != null && (isLive || isFinal))
    ? `<b class="score">${side === "home" ? live.home_score : live.away_score}</b>` : "";

  // `plural` is app.js's (it forms "games" from "game" itself): a copy
  // here that needed both words printed "HOU 60% this season (9
  // undefined)" on the team shapes card (2026-11-18).

  // The hero wears the same venue art chain as the strip card (Ethan's
  // desktop event-page render, 2026-08-11): team photo, else the
  // colour-matched family render, else the drawing.
  //
  // AND A LIVE GAME GETS THE PHOTO TOO. Ethan, 2026-08-13: "when you
  // click on the stadium, it still shows the old stadium on this page."
  // The strip card had exactly this bug and exactly this cause — a
  // `!isLive` guard that suppressed the photograph and left the drawn
  // ballpark showing — and fixing it there left the game page, which is
  // where you land when you click the card, still doing it. So the same
  // stadium changed appearance between the strip and the page behind it,
  // which reads as two different venues rather than one bug.
  //
  // The drawing carried the live bases, which is why the guard existed.
  // The runner overlay carries them now, over the photo, so nothing is
  // lost by showing it.
  // The board card's own tag, so the strip and the page behind it can
  // never disagree about the venue.
  const gpPhoto = venuePhotoTag(state.sport, g.home, (window.ACTIVE_TEAMS || {})[g.home] || {}, false, true);
  // The render's GAME LINES table and KEY INSIGHTS panel. Lines come
  // straight off the slate; a cell without a real price shows a dash.
  // Insights are the game's own data fields, not narratives.
  const gpFav = spreadFav(gl);
  const gpSp = (side) => gl.spread == null ? "—"
    : `${side === gpFav ? "−" : "+"}${Math.abs(gl.spread).toFixed(1)}`;
  const gpMl = (v) => v == null ? "—" : american(v);
  // NOT TWICE (the 2026-09-27 sweep): the hero already draws these three
  // markets (gpLines, the Home card's grid) for any game not yet final,
  // and the card below repeated the same six numbers straight under it.
  // It stays for a finished game, where the hero draws none.
  const linesCard = !gpLines && (gl.spread != null || gl.total != null
                     || gl.away_ml != null || gl.home_ml != null) ? `
    <div class="card gp-lines"><div class="gp-panel-title">Game lines${gl.closed
      ? ` <span class="gp-panel-sub">— the last line before the game started</span>` : ""}</div>
      <div class="lb-table">
        <span class="lb-th"></span><span class="lb-th">Spread</span>
        <span class="lb-th">Total</span><span class="lb-th">ML</span>
        <span class="lb-tm">${teamMark(g.away, 20)} ${escapeHtml(g.away)}</span>
        <b>${gpSp(g.away)}</b><b>${gl.total != null ? "O " + gl.total.toFixed(1) : "—"}</b>
        <b>${gpMl(gl.away_ml)}</b>
        <span class="lb-tm">${teamMark(g.home, 20)} ${escapeHtml(g.home)}</span>
        <b>${gpSp(g.home)}</b><b>${gl.total != null ? "U " + gl.total.toFixed(1) : "—"}</b>
        <b>${gpMl(gl.home_ml)}</b>
      </div></div>` : "";
  const notes = [];
  // WHO IS OUT HAS ONE HOME. The game report's injuries section and the
  // game plan's "who is out" step both list them with what each absence
  // opens; this card listing the first four again under them was the
  // third copy (2026-10-25). It keeps them when neither is on the page.
  if (!gameReportFor(g) && !gamePlanFor(g)) (g.injuries || []).slice(0, 4).forEach((i) => notes.push(
    `${i.player} (${i.team} ${i.position || ""}) — ${i.status}`));
  if (g.lineups_confirmed === false) notes.push(lineupPendingWords(g));
  if (mlb && f.hr >= 1.05) notes.push(`Park boosts home runs +${Math.round((f.hr - 1) * 100)}%`);
  if (mlb && f.hr && f.hr <= 0.95) notes.push(`Park suppresses home runs ${Math.round((f.hr - 1) * 100)}%`);
  // The wind is not repeated here: the hero's conditions chip (`cond`)
  // prints it for every measured outdoor game, and the weather panel
  // under it says what the model did with it.
  if (!w.dome && w.measured !== false && (w.precip_chance || 0) >= 0.4) notes.push(
    `${Math.round(w.precip_chance * 100)}% precipitation chance`);
  if (g.doubleheader) notes.push(`Doubleheader — game ${g.game_number || 1}`);
  /* THE BULLPENS AND THE INJURED LIST (the site audit, 2026-09-24, L-7).
     Both were on every MLB board and drawn nowhere: the pen's season rank
     and its two-day workload are inputs to every hitter on this page
     (engine/mlb/bullpen.pen_multiplier), and a tired pen is the thing a
     bettor would most want said. Rank 1 is the best pen; a workload of
     6+ weighted relief innings is where the model starts to move. */
  if (mlb) notes.push(...mlbPenNotes(g));
  if (mlb) {
    const il = new Set(state.data.injured_list || []);
    const out = [...new Set(props.filter((r) => il.has(r.player)).map((r) => r.player))];
    if (out.length) notes.push(`On the injured list: ${out.slice(0, 4).join(", ")}${
      out.length > 4 ? ` and ${out.length - 4} more` : ""} — never a pick until activated`);
  }
  const notesCard = notes.length ? `
    <div class="card gp-notes"><div class="gp-panel-title">Key insights
        <span class="gp-panel-sub">— this game’s own data, not narratives</span></div>
      <ul class="gp-note-list">${notes.map((n) =>
        `<li>${escapeHtml(n)}</li>`).join("")}</ul></div>` : "";
  /* ONE SIMULATOR ON EVERY PAGE (7 December 2026; Ethan: "we are not showing the same info"): the board now hands
     the Sim Games' own numbers to the panel below (engine/simgameboard.report_sim, source "simgame"), the games the
     Sim Games page plays, and it says so; an older board's drive simulator reads as it did. */
  const simOwn = !!(g.sim && g.sim.source === "simgame");
  // The replay panel — the drive sim's diagnostics for THIS game, shares
  // and shape only. It prices nothing (engine/drivesim.ENABLED stays
  // False until the public reconciliation says otherwise), and the card
  // says so in its own words. PLAIN WORDS (2026-11-20, Ethan: "make sure
  // everything is easy to read"): the line under the bars said "both 0%
  // (+0.0pt vs independent legs)" and the note "the sim prices nothing
  // until the public reconciliation says it should". Both happening is
  // said only when the replay counted it, and how much likelier than two
  // unrelated bets only when that is a real difference.
  const sim = g.sim;
  const simCard = sim ? (() => {
    const share = (v) => `${Math.round(100 * (v || 0))}%`;
    const lift = Math.round(1000 * (sim.joint_lift || 0)) / 10;
    const both = sim.cover_and_over == null ? "" : ` · both happen ${share(sim.cover_and_over)}${
      Math.abs(lift) < 0.5 ? "" : `, ${Math.abs(lift).toFixed(1)} points ${lift > 0 ? "more" : "less"} often than two unrelated bets would`}`;
    const histLabels = [`${g.home} 15+`, `${g.home} 8–14`, `${g.home} 1–7`,
                        `${g.away} 1–7`, `${g.away} 8–14`, `${g.away} 15+`];
    const maxH = Math.max(...(sim.margin_hist || [0.001]), 0.001);
    return `
    <div class="card gp-sim"><div class="gp-panel-title">The replay
        <span class="gp-panel-sub">— this matchup run ${(sim.trials || 0).toLocaleString()}
        times, ${simOwn ? "play by play: the Sim Games’ own games" : "drive by drive"}</span></div>
      <div class="gp-sim-tiles">
        <span><b>${share(sim.p_home_win)}</b> ${escapeHtml(g.home)} wins</span>
        <span><b>${share(sim.one_score)}</b> one-score game</span>
        <span><b>${share(sim.blowout)}</b> decided by 14+</span>
      </div>
      <div class="gp-sim-viz" data-chart-room>
        <div class="gp-sim-gauge" data-echart-gauge="${escapeAttr(JSON.stringify({
          value: sim.p_home_win || 0,
          title: `${g.home} win share`,
        }))}"></div>
        <div class="gp-sim-hist" data-echart-hist="${escapeAttr(JSON.stringify({
          values: sim.margin_hist || [], labels: histLabels,
        }))}">${(sim.margin_hist || []).map((v, i) => `
        <div class="gp-sim-col" title="${escapeAttr(histLabels[i])} — ${(100 * v).toFixed(1)}% of replays">
          <span class="gp-sim-bar" style="height:${Math.max(3, 56 * v / maxH).toFixed(0)}px"></span>
          <span class="gp-sim-lbl">${escapeHtml(histLabels[i])}</span>
        </div>`).join("")}</div>
      </div>
      <p class="gp-sim-joint">${escapeHtml(g.home)} covers the spread ${share(sim.cover)} ·
        the game goes over ${share(sim.over)}${both}</p>
      <p class="gp-sim-note">${simOwn ? "The games are pulled toward the posted line"
        : "The replays start from the posted line"}, so they score about what
        the books expect; what they add is how the game tends to unfold around that. ${simOwn
        ? "They are the games the Sim Games page plays. " : ""}A picture
        of the game, not a pick: none of our prices come from it.</p>
    </div>`;
  })() : "";
  // Team shapes — the two-team radar (ECharts ladder, Ethan 2026-08-18).
  // Five measured axes, league percentiles from the last rankable
  // season's finals (engine/teamshape.py). The fallback INSIDE the
  // wrapper is the same numbers as a table, so an engine-less machine
  // still reads the comparison.
  const _shapes = (state.data || {}).team_shapes || {};
  const _sh = _shapes[g.home], _sa = _shapes[g.away];
  const shapeCard = _sh && _sa ? (() => {
    const season = state.data.team_shapes_season || "";
    const axes = ["offense", "defense", "form", "home_edge", "steadiness"];
    const names = { offense: "Offense", defense: "Defense", form: "Form",
                    home_edge: "Home edge", steadiness: "Steadiness" };
    /* WHICH SEASONS (2026-09-27). The build blends this season with last
       at the matchup scan's split (engine/teamshape.blended_shapes); the
       label says how much of each team's shape is this season. An older
       payload with one season still reads as it did. */
    const thisPct = (x) => x.blend ? Math.round(((x.blend.off + x.blend.def) / 2) * 100) : null;
    const sub = _sh.blend && _sa.blend
      ? `— ${season} blended with ${Number(season) - 1}, league percentiles · ${escapeHtml(g.home)} ${
          thisPct(_sh)}% this season (${plural(_sh.games, "game")}), ${escapeHtml(g.away)} ${
          thisPct(_sa)}% (${plural(_sa.games, "game")})`
      : `— ${season} measured profile, league percentiles (${_sh.games} and ${_sa.games} finals)`;
    const rows = axes.map((a) => `<tr><td>${names[a]}</td>
      <td class="num">${Number(_sh.pct[a]).toFixed(0)}</td>
      <td class="num">${Number(_sa.pct[a]).toFixed(0)}</td></tr>`).join("");
    return `
    <div class="card gp-shape"><div class="gp-panel-title">Team shapes
        <span class="gp-panel-sub">${sub}</span></div>
      <div class="gp-shape-radar" data-echart-radar="${escapeAttr(JSON.stringify({
        axes: axes.map((a) => names[a]),
        series: [
          { name: g.home, values: axes.map((a) => Number(_sh.pct[a]) || 0) },
          { name: g.away, values: axes.map((a) => Number(_sa.pct[a]) || 0) },
        ],
      }))}"><table class="agate gp-shape-tbl"><thead><tr><th></th>
          <th>${escapeHtml(g.home)}</th><th>${escapeHtml(g.away)}</th></tr></thead>
        <tbody>${rows}</tbody></table></div>
      <p class="gp-sim-note">${_sh.blend ? `Percentile against the whole league on this
        season and last, blended the way the matchup scan blends its ranks — this
        season counting for more as its games come in${/* A new starting QB is football's (engine/teamchange). */
        state.sport === "nfl" || state.sport === "cfb" ? ", faster for a new starting QB" : ""}` : "Percentile against the whole league on last season’s finals"}:
        offense is ${state.sport === "nhl" ? "goals" : "points"} scored, defense is ${state.sport === "nhl" ? "goals" : "points"} allowed (fewer ranks
        higher), form is the last five margins, home edge is home-minus-road
        margin, steadiness is low variance. Measured shape, not a projection.</p>
    </div>`;
  })() : "";
  /* WATCH, ONLY WHILE THE GAME IS ON (Ethan, 2026-10-07: "We should not
     show the 'watch' button until the game is live"). The fast file can
     know a game is live before the board does, so its row decides. */
  if (typeof fetchAllLive === "function") {
    fetchAllLive().then(() => {
      const slot = document.getElementById("gp-watch-slot");
      const row = liveRowFor(state.sport, g);
      // THE GAME'S CHAT BEFORE KICKOFF TOO (Real's pregame room and its
      // "who wins" poll): the same room the play-by-play page opens, keyed
      // by the fast scoreboard's own id for this game.
      if (row && (row.event_id || row.game_pk) && state.view === "game" && !spoiledG(state.sport, row))
        chatMount(state.sport, row.event_id || row.game_pk, row);
      if (isFinal) return;
      if (slot && row && state.view === "game") {
        slot.innerHTML = ((row.live || {}).state === "live" ? watchHTML(row, state.sport, "gp-watch") : "")
          + lockGameHTML(state.sport, row);
      }
    }).catch(() => {});
  }
  /* THE GAME REPORT LEADS WHEN THERE IS ONE (gameReportHTML): the matchup
     scan and the plan's narrative steps step aside, and the replay moves
     into the report's "How the game could go". */
  const report = gameReportFor(g);
  const reportHTML = gameReportHTML(g, { scripts: report && simCard ? simCard : "",
                                         url: cleanURL("game", gameSlug(g)), sport: state.sport });
  const planHTML = gamePlanHTML(g, report ? { skip: ["line", "out", "matchup", "watch"] } : null);
  /* THE SIM GAME, FIRST (js/simgame.js; Ethan, 2026-12-01: "visually see a fully simulated game ... the
     median of the 10000 games we simulate ... close too the top"): a button near the top of an NFL game's page
     opens the game on the Sim Games page (simButtonHTML). */
  const simOn = ["nfl", "cfb", "nhl", "nba", "cbb", "mlb", "wnba"].includes(state.sport) && g.home && g.away && g.date;
  host.innerHTML = `
    <div class="pp-nav">
      <button class="btn-quiet gp-back" id="gp-back">${escapeHtml(detailBackLabel())}</button>
      <span class="pp-nav-right">
        <span id="gp-pbp-slot"></span>
        ${shareBtn("game", gameSlug(g))}
        ${favBtn(g.away)}${favBtn(g.home)}
      </span>
    </div>
    ${/* THE PICK OF THE DAY'S LOOK (Ethan, 2026-09-24, beside the POTD
          card: "overlay the venue on this part like how we do for the pick
          of the day"). The venue fills the top of the card and fades into
          it; a gold eyebrow, the matchup in the headline serif, the when
          in mono — the potd-hero's dress on the game page's own pieces. */""}
    <div class="gp-hero is-hero" style="--ta:${escapeAttr(teamLight(g.away))};--tb:${escapeAttr(teamLight(g.home))}">
      <div class="gp-art">${art}${gpPhoto}
        ${mlb && isLive ? runnerOverlay(g) : ""}
        ${isLive ? `<div class="status-badge live"><span class="live-dot"></span>LIVE
          <span class="per">${escapeHtml(live.period || "")}</span></div>` : ""}
        ${isFinal ? `<div class="status-badge final">FINAL</div>` : ""}</div>
      <div class="gp-meta">
        <div class="gp-eyebrow">${icon("stadium", 14)} ${escapeHtml([
          (LEAGUE_LABEL[state.sport] || state.sport || "").toUpperCase(),
          g.week ? `Week ${g.week}` : "", isLive ? "Live" : isFinal ? "Final" : "",
          (g.stadium || {}).name || g.park_name || ""].filter(Boolean).join(" · "))}</div>
        <div class="gp-teams" role="heading" aria-level="1" data-page-name="${escapeAttr(`${teamName(g.away)} at ${teamName(g.home)}`)}">
          <span>${gpTeamDoor(g.away, g.home)} ${score("away")}</span>
          <span class="gp-at">@</span>
          <span>${gpTeamDoor(g.home, g.away)} ${score("home")}</span>
        </div>
        <div class="gp-sub">${escapeHtml(whenLabel(g.date, g.kickoff))}${inactivesNote(g)}</div>
        ${isFinal ? "" : wxAlertHTML(g, state.sport)}
        <div id="gp-watch-slot">${isLive ? watchHTML(liveRowFor(state.sport, g) || g, state.sport, "gp-watch") : ""}</div>
        ${/* THE CARD'S LINES, ON THE PAGE THE CARD OPENS (Ethan, 2026-09-24,
              circling the spread · ML · total grid on the Home card: "we
              should be showing the info I have circled"). The same
              function draws both, so they cannot disagree; the O/U and
              favourite chips it replaces stay only when it draws nothing. */
          gpLines}
        ${marketsAfter ? "" : gpCrowd + gpMoney}
        <div class="chips gp-chips">
          ${g.doubleheader ? `<span class="chip up">${icon("calendar", 11)} Doubleheader · Game ${g.game_number || 1}</span>` : ""}
          ${/* No total posted, no chip: a lone "O/U —" said nothing (2026-11-18). */""}
          ${gpLines || gl.total == null ? "" : `<span class="chip">O/U ${gl.total.toFixed(1)}</span>`}
          ${gpLines || !spreadFav(gl) || gl.spread == null ? ""
            : `<span class="chip">${escapeHtml(teamName(spreadFav(gl)))} −${Math.abs(gl.spread).toFixed(1)}</span>`}
          <span class="chip">${escapeHtml(cond)}</span>
          ${g.roof ? `<span class="chip">${escapeHtml(({ outdoors: "Outdoors", open: "Roof open",
            closed: "Roof closed", dome: "Dome", retractable: "Retractable roof" })[g.roof] || `Roof ${g.roof}`)}</span>` : ""}
          ${g.lineups_confirmed === false ? `<span class="chip">${icon('clock')} ${escapeHtml(lineupPendingWords(g, true))}</span>` : ""}
        </div>
        ${mlb ? parkPanel(g) : nba || state.sport === "nhl" ? "" : stadiumPanel(g)}
      </div>
    </div>

    ${gpResultsHTML(g, [...likelies, ...shown, ...betsShown, ...shots, ...obRowsFor(g)])}
    ${gpJumpHTML([
      // The picks first: they are inside the report, two screens under this row on a phone.
      String(reportHTML).includes('id="gr-card"') ? ["gr-card", "Our picks"] : null,
      simOn ? ["gp-sec-sim", "Sim game"] : null,
      linesCard || notesCard ? ["gp-sec-lines", "Lines & insights"] : null,
      reportHTML ? ["gp-sec-report", "Game report"] : null,
      planHTML ? ["gp-sec-plan", "Game plan"] : null,
      !report && ((g.scan && g.scan.units) || g.mlb_tape || g.nhl_tape || g.nba_tape || g.cfb_tape) ? ["gp-sec-scan", "Matchup scan"] : null,
      simCard && !report ? ["gp-sec-replay", "Replay"] : null,
      shapeCard ? ["gp-sec-shapes", "Team shapes"] : null,
      matchupPickCount(g) ? ["gp-sec-matchup", `${oneBoardOn() ? "Most likely" : "Matchup picks"} · ${matchupPickCount(g)}`] : null,
      // ONE "Most likely" CHIP (Ethan, 2026-10-01: "Most likely · 15" beside
      // "Most likely · 0"). With the one board on, the board's section is the
      // chip; this section only holds the pulled/dropped folds, so it is
      // offered only when the board has no picks in this game.
      (oneBoardOn() ? !matchupPickCount(g) && offHere : likelies.length || offHere)
        ? ["gp-sec-likely", `Most likely · ${likelies.length}`] : null,
      gpScripts ? ["gp-sec-scripts", "How they hold up"] : null,
      betsShown.length ? ["gp-sec-bets", `Game bets · ${betsShown.length}`] : null,
      ["gp-sec-props", shown.length ? `Edge picks · ${shown.length}` : "Edge picks"],
      shots.length ? ["gp-sec-shots", `Long shots · ${shots.length}`] : null,
    ])}
    ${marketsAfter ? `<div class="card gp-markets">${gpCrowd}${gpMoney}</div>` : ""}
    ${simOn ? simButtonHTML(g) : ""}
    ${linesCard || notesCard ? `<div class="gp-row" id="gp-sec-lines">${linesCard}${notesCard}</div>` : ""}
    ${pressurePairHTML(state.sport, g)}
    ${reportHTML}
    ${planHTML}
    ${report ? "" : matchupScanHTML(g) || mlbScanHTML(g) || nhlScanHTML(g) || nbaScanHTML(g)}
    ${simCard && !report ? `<div id="gp-sec-replay">${simCard}</div>` : ""}
    <div id="gp-lab"></div>
    ${shapeCard ? `<div id="gp-sec-shapes">${shapeCard}</div>` : ""}

    ${/* NO COUNT TILES (2026-10-25): Props analyzed, Edge picks, Edge game
          bets, Most likely and Long shots were five boxes of numbers the jump
          chips above already carry on each section's own button, mostly
          zeros. The one number no chip has — how many props were analyzed —
          is said where the props are. */""}
    ${gpMatchupHTML(g)}

    ${likelies.length || offHere ? `<div id="gp-sec-likely">${
        // Under the one board's own section its folds need no second
        // heading; without board picks here, the heading says so.
        oneBoardOn() && matchupPickCount(g) ? ""
        : oneBoardOn() ? `<div class="section-title">Most likely · this game
        <span class="sub">— nothing on the board in this game right now; the picks
        that came off are below</span></div>`
        : `<div class="section-title">Most likely to hit
        <span class="sub">— ranked by how often they land, not by how good the
        price is; kept in its own book, never in the headline record</span></div>`}
      ${likelies.length ? `<div class="cards gp-cards">${likelies.map(likelyCard).join("")}</div>` : ""}
      ${likelyDroppedHTML(droppedHere, { open: !likelies.length })}
      ${likelyPulledHTML(pulled, { title: "Pulled from this game", open: !likelies.length })}</div>` : ""}

    ${gpScripts ? `<div id="gp-sec-scripts"><div class="section-title">How the most likely picks hold up
        <span class="sub">— what a blowout, a close game, a low score and a high one each do to them</span></div>
      ${gpScripts}</div>` : ""}

    ${betsShown.length ? `<div id="gp-sec-bets"><div class="section-title">Game bets
        <span class="sub">— moneyline, spread and totals from the team model</span></div>
      <div class="cards gp-cards">${betsShown.map(gameBetCard).join("")}</div></div>` : ""}

    ${/* THE PRICED GAME MARKETS THIS GAME WAS TURNED DOWN ON. The props
          below have carried this line since they had one; the game
          markets never did, so a game the model priced three ways and
          refused three times rendered as a page with no game section at
          all — indistinguishable from a game no book had posted.
          It matters most on the college board, where `engine.cfb.model`
          promises a Group of Five game is "priced, shown with its number
          and its edge, never a play" and this page is where that promise
          is kept or broken. */""}
    ${bets.length > betsShown.length ? `<p class="list-note" style="margin-top:10px">
      ${plural(bets.length - betsShown.length, "priced game market",
               "priced game markets")} in this game
      ${bets.length - betsShown.length === 1 ? "was" : "were"} turned down
      (no power-conference side, edge under the tier’s bar, or a Pass grade). The
      number and the price are on ${bets.length - betsShown.length === 1
        ? "it" : "them"}; the money is not.
      <button class="btn ghost" id="gp-showbets" type="button"
        >Show ${bets.length - betsShown.length} anyway</button></p>` : ""}

    ${/* THE EDGE PICKS IN THIS GAME, as the Edge page draws them (Ethan,
          2026-09-27, crossing out the old "Player props" cards: "this is
          the old page still hiding in our new stuff") — one row each, the
          price and the EV in the pills, the full card one tap away. */""}
    ${/* A finished game has no prop to take: no "books haven't posted" under its final. */""}
    <div id="gp-sec-props">${isFinal && !shown.length ? "" : shown.length ? `
        <div class="section-title">Edge picks · this game
          <span class="sub">— ${plural(shown.length, "prop", "props")} that clear the edge bar; tap one for the full card</span></div>
        <div class="card" style="padding:0">${shown.map(edgePropRow).sort((a, b) => b.ev - a.ev).map(edgeRowHTML).join("")}</div>`
      : propsLocked ? `<div class="card ms-locked"><b>Edge picks</b> — the player props we price against the books,
          our chance on each and the ones that clear the edge bar, are part of the subscription.</div>`
      : `<div class="empty-slate es-part"><div class="es-icon">${icon("target", 30)}</div>
          ${/* One thing said once (2026-11-18): with no prices posted there was
                nothing to filter, so "no props clear the filters" over "books
                haven't posted prices" said the same nothing twice, the first wrongly. */""}
          <div class="es-title">${props.length ? "No player props clear the filters in this game"
            : unbought ? "No player props for this game tonight" : "No prop prices for this game yet"}</div>
          <div class="es-sub">${props.length
            ? `${plural(props.length, "prop was", "props were")} analyzed here and held — the edge under
               the bar, no real price, or the lineup not confirmed yet.`
            : unbought ? `We price player props for the night’s ${unbought} biggest college games, the ranked teams
               and the power conferences first, where the books post them. This game isn’t one of them, so it has
               its lines and its report but no prop picks.`
            : "Books usually post them on game day; the ones that clear the edge bar land here."}</div>
          ${props.length ? `<button class="btn ghost" id="gp-showall" style="margin-top:12px">
            Show all ${props.length} analyzed ${pluralWord(props.length, "prop")} anyway</button>` : ""}</div>`}</div>

    ${shots.length ? `<div id="gp-sec-shots"><div class="section-title">Long shots
        <span class="sub">— tracked in their own bucket, never in the headline record</span></div>
      <div class="cards gp-cards">${shots.map(longShotCard).join("")}</div></div>` : ""}

    ${props.length > shown.length && shown.length ? `<p class="list-note" style="margin-top:14px">
      ${plural(props.length - shown.length, "more analyzed prop", "more analyzed props")}
      in this game ${props.length - shown.length === 1 ? "is" : "are"} held
      (edge below the bar, no real price, or lineup unconfirmed).</p>` : ""}

    ${/* THE WAY BACK. The reveal was a one-way flip while the board
          carried a "show non-recommended" checkbox to undo it; that
          checkbox went on 2026-09-14, so the page that turns the reveal
          on is the page that has to turn it off. */""}
    ${state.gameShowAll && props.length ? `<p class="list-note" style="margin-top:14px">
      Showing every prop analyzed for this game, including the ones the model
      passed on. <button class="btn ghost" id="gp-hideall" type="button"
        >Show only the picks</button></p>` : ""}`;

  /* THE FREE TIER ON A GAME'S PAGE (2026-10-25, Ethan's call: "facts free,
     analysis paid"). A reader without a plan keeps the matchup, the time,
     the lines, the weather, the stadium, the injuries and the team shapes;
     the report, the plan, the scan, the replay, the scripts and every pick
     — whose data never reached this page for them (engine/gate) — give way
     to one card that says what is behind it. */
  if (isWalled()) {
    host.querySelectorAll(".gp-jump, #gp-sec-results, #gp-sec-report, #gp-sec-plan, #gp-sec-scan, #gp-sec-replay, #gp-sec-matchup, "
      + "#gp-sec-likely, #gp-sec-scripts, #gp-sec-bets, #gp-sec-props, #gp-sec-shots, #gp-lab, #gp-sec-sim").forEach((el) => el.remove());
    host.querySelectorAll(".list-note").forEach((el) => el.remove());
    const hero = host.querySelector(".gp-hero");
    if (hero) hero.insertAdjacentHTML("afterend", memberLockHTML("The analysis and every pick on this game",
      "Members read the written game report, the matchup scan and the game scripts, and see the Edge picks, the Most Likely picks and the long shots on this game — every one graded on the public Record."));
  }

  const back = document.getElementById("gp-back");
  if (back) back.addEventListener("click", detailBack);
  host.querySelectorAll(".gp-jump [data-jump], .gr-toc [data-jump]").forEach((b) =>
    b.addEventListener("click", () => {
      const el = document.getElementById(b.dataset.jump);
      if (el) el.scrollIntoView({ behavior: state.quiet ? "auto" : "smooth", block: "start" });
    }));
  // THE DOOR TO THE PLAY-BY-PLAY, for a game in progress or just over,
  // drawn only once its id has been found in the league's fast
  // scoreboard — a button that opens on "no game selected" is the fake
  // button Ethan's rule is about. The page it opens knows to come back
  // here.
  if ((isLive || isFinal) && LIVE_FAST[state.sport]) {
    const slot = document.getElementById("gp-pbp-slot");
    pbpIdFor(g, state.sport).then((id) => {
      if (!id || !slot || !slot.isConnected) return;
      slot.innerHTML = `<button type="button" class="btn ghost gp-pbp-door" id="gp-pbp-door">${
        isLive ? `<span class="live-dot sm"></span>Watch play-by-play` : "Play-by-play"} →</button>`;
      slot.firstElementChild.addEventListener("click", () => openPbp(state.sport, id, "game"));
    }).catch(() => {});
  }
  // "Go back to the board, find the toggle, come back" was three steps for
  // one intention. The button flips the same global toggle in place.
  // Two buttons, one intention: the props empty-slate's and the game
  // markets' held-note. Both flip the same global toggle in place.
  host.querySelectorAll("#gp-showall, #gp-showbets").forEach((b) =>
    b.addEventListener("click", () => {
      state.gameShowAll = true;
      renderGamePage();
    }));
  const hideAll = host.querySelector("#gp-hideall");
  if (hideAll) hideAll.addEventListener("click", () => {
    state.gameShowAll = false;
    renderGamePage();
  });
  fillMeters(host);
  host.querySelectorAll(".cards").forEach(revealChildren);
  loadExtras().then((X) => X && X.gameLab(document.getElementById("gp-lab"), state.sport, g));
  // The replay panel's gauge + histogram upgrade in place when the
  // vendored ECharts loads; the div bars above stay as the fallback. Not while the report is still on its way: until it is
  // in, what stands under it is a screen from the top, and the library would come for charts nobody is near (visuals.js
  // chartsNear). The report's arrival draws this page again.
  if (typeof mountEChartsPanels === "function" && !host.querySelector("#gp-sec-report > .loading")) mountEChartsPanels(host);
}

/* The game page's two-team table. Drawn from the cache when the league's
   standings are already in it; otherwise a placeholder that fills
   itself in when the file lands, so the page never waits on it. */
function pressurePairHTML(sport, g) {
  if (_standingsCache[sport] === undefined) {
    loadStandings(sport).then(() => {
      const host = document.getElementById("gp-pressure");
      if (host) host.outerHTML = pressurePairHTML(sport, g);
    });
    return `<div id="gp-pressure" hidden></div>`;
  }
  const pr = (_standingsCache[sport] || {}).pressure;
  if (!pr) return "";
  const rows = [g.away, g.home].map((t) => [t, pr.teams[t]]).filter(([, r]) => r);
  if (!rows.length) return "";
  const rates = pressureRatesOf(rows);
  return `
    <div class="card gp-pressure" id="gp-pressure"><div class="gp-panel-title">Under pressure</div>
      <p class="pbp-pr-sub">${escapeHtml(pressureSpan(pr))} · one-score means within ${
        escapeHtml(pressureUnit(pr))}</p>
      <div class="pr-table" style="--pr-n:${rates.length}">
        <span class="lb-th"></span>${rates.map(([, t]) =>
          `<span class="lb-th">${t}</span>`).join("")}
        ${rows.map(([t, r]) => `<span class="lb-tm">${teamMark(t, 20)}<span class="pr-tm">${
            escapeHtml(t)}<span class="k">${escapeHtml(r.span_record || r.record)}</span></span></span>${
          rates.map(([k]) => pressureCell(r, k)).join("")}`).join("")}
      </div>
      ${pr.note ? `<div class="pr-defs">${escapeHtml(pr.note)}</div>` : ""}
      <div class="pr-defs">${rates.map(([, t, n]) =>
        `<span><b>${t}</b> ${escapeHtml(n)}</span>`).join("")}</div>
    </div>`;
}

/* The rates either side has a number for. A league with no closing lines
   on file (basketball and baseball as stored) has only clutch: the other
   three were columns of dashes beside the note saying why (2026-11-18). */
function pressureRatesOf(rows) {
  const have = PRESSURE_RATES.filter(([k]) => rows.some(([, r]) => r && r[k] != null));
  return have.length ? have : PRESSURE_RATES;
}

/* ---- Under pressure, live, on the play-by-play page --------------------
   Ethan, 2026-09-08: "I know we added under pressure data for teams, like
   clutch win % and reliability % and comeback % and choke % and see if we
   can have that as live data as well like when games are going. That's
   something we should be showing on the live play by play page yeah? And
   use live data for it where we can."

   The rates are season counts (engine/pressure.py) and do not change
   during a game. What changes is the QUESTION the scoreboard asks of
   them — which is what `pressureSituation` reads for the live card's one
   line, and what this reads on every poll (PBP_POLL_MS) off the deep file's
   live block: the score, the period, the clock, who has the ball. It
   says which rate is being asked of whom and lights those two cells in
   the table; beside them sits the one live number this site holds that
   IS a probability — the live market's de-vigged moneyline, when the
   board tracks it for this game. Nothing here is a model number: a
   clutch rate is a count, and the market's number is the market's. Pure,
   run in node by tests/test_pbp_pressure.py. */
function pressureMoment({ sport, d, boardGame, pr }) {
  const teams = (pr && pr.teams) || {};
  const home = d.home, away = d.away;
  const h = teams[home], a = teams[away];
  if (!h || !a) return null;
  const lv = d.live || {};
  const g = { home, away, live: lv,
              favorite: (boardGame || {}).favorite, spread: (boardGame || {}).spread };
  const line = pressureSituation({ sport, g, pr });
  const live = lv.state === "live" && lv.home_score != null && lv.away_score != null;
  const margin = live ? Math.abs(lv.home_score - lv.away_score) : null;
  const one = live && margin <= (PRESSURE_ONE_SCORE[sport] || 0);
  const late = live && pressureLate(sport, lv.period);
  const fav = pressureFav(g);
  const dog = fav === home ? away : fav === away ? home : null;
  const lead = !live ? null
    : lv.home_score > lv.away_score ? home : lv.away_score > lv.home_score ? away : null;
  // WHICH RATE THE SCOREBOARD IS ASKING, of whom — the same reading the
  // sentence makes, as cells the table can light.
  const asks = [];
  if (live && fav && dog && lead && lead !== fav) {
    asks.push({ team: fav, rate: "reliability" }, { team: dog, rate: "comeback" });
  } else if (one && late && fav && dog) {
    asks.push({ team: fav, rate: "choke" }, { team: dog, rate: "clutch" });
  } else if (one && late) {
    asks.push({ team: home, rate: "clutch" }, { team: away, rate: "clutch" });
  } else if (!live) {
    asks.push({ team: home, rate: "clutch" }, { team: away, rate: "clutch" });
  }
  const chips = [];
  if (live) {
    const unit = sport === "mlb" ? (margin === 1 ? "run" : "runs") : "points";
    chips.push(one ? "one-score game" : `${margin}-${unit.replace(/s$/, "")} game`);
    if (late) chips.push(sport === "mlb" ? "late innings" : "late");
    if (fav && lead && lead !== fav) chips.push(`${fav} trails as the favorite`);
    if (lv.possession) chips.push(`${lv.possession} has the ball`);
  }
  // THE STATE IN WORDS, for the card's line (2026-10-28): the chips said it
  // in pills above a sentence that often said it again. It leads the line
  // only when the sentence does not already name it (a favourite trailing,
  // a one-score game late: pressureSituation's own readings).
  const F = fav ? teams[fav] : null, D = dog ? teams[dog] : null;
  const said = (F && D && lead && lead !== fav && F.reliability != null) || (one && late);
  let state = "";
  if (live && !said) {
    state = margin === 0 ? "Tied" : one ? (sport === "mlb" ? "One-run game" : "One-score game")
      : `${margin}-${sport === "mlb" ? "run" : "point"} game`;
    if (late) state += sport === "mlb" ? ", late innings" : ", late";
    if (fav && lead && lead !== fav) state = `${fav} trails as the favorite`;
  }
  const t = (boardGame || {}).line_track;
  const market = t && t.now != null ? { home, now: t.now, opened: t.opened } : null;
  return { line, asks, chips, state, live, market, fav, lead, margin, one, late };
}

function pbpModelWinProbHTML(d) {
  /* OUR live read of the game, beside the market's.
   *
   * `engine/livewp` computes this server-side and `livescore_build`
   * copies it onto the row the deep play-by-play file carries, so the
   * maths lives in exactly one place. Writing the normal CDF again in
   * JavaScript is the two-copies-of-one-rule mistake that left baseball
   * game cards with no book name for a fortnight.
   *
   * Absent for good reasons the page does not need to distinguish: a
   * pre-game card, overtime, a clock the feed did not give, or a sport
   * with no measured margin variance. No block, no card — never a
   * neutral 50%, which looks like information and is not.
   */
  const wp = ((d || {}).live || {}).win_prob;
  if (!wp || wp.home_win_prob == null) return "";
  const rows = [[wp.home, wp.home_win_prob], [wp.away, wp.away_win_prob]];
  return `<div class="card pbp-wp">
    <div class="pbp-rail-head">Win probability
      <span class="mini">${escapeHtml(wp.basis)}</span></div>
    ${rows.map(([t, p]) => `<div class="pbp-wp-row">
      <span class="pbp-wp-tm">${escapeHtml(String(t || ""))}</span>
      <span class="pbp-wp-bar"><i style="transform:scaleX(${
        Math.max(0, Math.min(1, Number(p))).toFixed(3)})"></i></span>
      <b>${p >= .995 ? "&gt;99" : p < .005 ? "&lt;1" : Math.round(Number(p) * 100)}%</b></div>`).join("")}
    ${wp.possession_blind ? `<p class="mini pbp-wp-blind">${escapeHtml(wp.caveat)}</p>` : ""}
    <p class="mini" style="opacity:.6">Ours, from the score and the clock — not a
      price, and nothing is staked on it.</p>
  </div>`;
}

/* YOUR ACTION AND THE PROPS' PACE (Ethan's research, 2026-10-29: the live
   page it specifies — a "My Action" strip of the reader's own bets with
   "needs" and CLV, a Prop Pace table, the market beside the model, and the
   21+ footer). Both are free: the reader's saved slips with each leg's
   number so far off the box (POST /api/chat/ticket, engine/sliplive) and,
   signed in, whether the ticket's price beat the close (engine/betclv);
   every prop priced on the game with its pace and the MARKET's chance
   watched live (GET /api/live/pace, engine/livepace — never our pick's).
   The chance on a ticket and the hedge stay on the Live tab, for members.
   Each is asked at most every thirty seconds while the page is open. */
const PBP_ACT = { room: "", at: 0, list: null }, PBP_PACE = { key: "", at: 0, doc: null, all: false };
function pbpActionMine() {
  if (typeof mbLoad !== "function") return [];
  return mbLoad().filter((b) => b && b.result === "pending" && b.src === "slip" && Array.isArray(b.legs) && b.legs.length)
    .slice(-10);
}
function pbpLegLine(l) {
  const word = typeof marketWord === "function" ? marketWord(l.market) : l.market;
  const num = (v) => (v == null || v === "" ? NaN : Number(v));      // null is no number, and Number(null) is 0
  const cur = num(l.current), line = num(l.line), side = String(l.side || "").toUpperCase();
  let now = l.state === "scheduled" || !l.state ? "not started" : l.note ? (l.state === "final" ? "no stat line" : "no stats yet") : "";
  if (Number.isFinite(cur)) {
    const go = side === "OVER" && Number.isFinite(line) && !l.result ? `, ${Math.max(0, Math.floor(line) + 1 - cur)} to go`
      : side === "UNDER" && Number.isFinite(line) && !l.result ? `, ${Math.max(0, Math.floor(line) - cur)} to spare` : "";
    now = `${cur}${go}`;
  }
  const res = l.result === "won" ? "✓" : l.result === "lost" ? "✗" : l.result ? "push" : "";
  return `<li class="pbp-act-leg${l.result === "won" ? " r-won" : l.result === "lost" ? " r-lost" : ""}"><b>${escapeHtml(l.player || "")}</b>
    ${escapeHtml(side && Number.isFinite(line) ? side[0].toLowerCase() : "")}${Number.isFinite(line) ? escapeHtml(line) : ""} ${escapeHtml(word || "")}
    <span class="pbp-act-now">${escapeHtml(now)}${res ? ` ${res}` : ""}</span></li>`;
}
function pbpActionHTML() {
  const t = PBP_ACT.list || [];
  if (!t.length) return "";
  const clv = (x) => x.clv == null ? "" : `<p class="mini pbp-act-clv ${x.clv >= 0 ? "good" : "warn"}">Your price ${
    x.clv >= 0 ? `beat the close by ${(x.clv * 100).toFixed(1)}%` : `${Math.abs(x.clv * 100).toFixed(1)}% worse than the close`}</p>`;
  return `<div class="pbp-rail-head">Your action <span class="mini">${t.length} ticket${t.length === 1 ? "" : "s"} in this game</span></div>
    ${t.map((x) => `<div class="pbp-act-tik"><div class="pbp-act-desc">${escapeHtml(x.desc || "")}${
      x.of > (x.legs || []).length ? `<span class="mini"> · ${(x.legs || []).length} of ${x.of} legs here</span>` : ""}</div>
      <ul>${(x.legs || []).map(pbpLegLine).join("")}</ul>${clv(x)}</div>`).join("")}
    <a class="pbp-act-go" href="#live">Your tickets live, with the chance and the hedge →</a>`;
}
async function pbpActionFill(league, event) {
  const box = document.getElementById("pbp-action");
  if (!box) return;
  const room = `${league}_${event}`, mine = pbpActionMine();
  if (!mine.length) { box.hidden = true; return; }
  const paint = () => {
    box.innerHTML = pbpActionHTML();
    box.hidden = !(PBP_ACT.list || []).length;
    if (!box.hidden && pbpActionFill.sweat !== room) { pbpActionFill.sweat = room; track("sweat", league); }
  };
  // What it said last stays up while it asks again (pbpPaceFill).
  if (PBP_ACT.room === room && PBP_ACT.list) { paint(); if (Date.now() - PBP_ACT.at < 30000) return; }
  try {
    const r = await fetch("/api/chat/ticket", { method: "POST", credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ room, tickets: mine.map((b) => ({ id: b.id, desc: b.desc, legs: b.legs })) }) });
    const v = r.ok ? await r.json() : null;
    if (v) Object.assign(PBP_ACT, { room, at: Date.now(), list: v.tickets || [] });
  } catch (e) { /* the page goes on without it */ }
  if (box.isConnected && PBP_ACT.room === room) paint();
}
function pbpPaceHTML() {
  const d = PBP_PACE.doc;
  const rows = (d && d.rows) || [];
  if (!rows.length || !["live", "final"].includes(d.state)) return "";
  const mine = new Set(pbpActionMine().flatMap((b) => b.legs.map((l) => String(l.player || "").toLowerCase())));
  const sorted = rows.slice().sort((a, b) => mine.has(b.player.toLowerCase()) - mine.has(a.player.toLowerCase()));
  const shown = PBP_PACE.all ? sorted : sorted.slice(0, 12);
  return `<div class="pbp-rail-head">Prop pace <span class="mini">${rows.length} prop${rows.length === 1 ? "" : "s"} on the game</span></div>
    <div class="pbp-pace-t" role="table" aria-label="Every prop priced on this game against its line">
      <div class="pbp-pace-r head" role="row"><span>Player</span><span>Line</span><span>Now</span><span>Pace</span><span>Over</span></div>
      ${shown.map((r) => `<div class="pbp-pace-r${mine.has(r.player.toLowerCase()) ? " mine" : ""}${r.result === "won" ? " r-won" : ""}" role="row">
        <span><b>${escapeHtml(r.player)}</b><span class="mini"> ${escapeHtml(r.market)}</span>${mine.has(r.player.toLowerCase()) ? `<span class="pbp-pace-tag">your bet</span>` : ""}</span>
        <span>${escapeHtml(r.line)}</span><span>${r.current == null ? "—" : escapeHtml(r.current)}</span>
        <span class="${r.pace == null ? "" : r.pace > Number(r.line) ? "good" : "warn"}">${r.pace == null ? "—" : escapeHtml(r.pace)}</span>
        <span>${pctRoundOr(r.chance)}</span></div>`).join("")}
    </div>
    ${rows.length > 12 ? `<button type="button" class="btn ghost pbp-pace-more" data-pace-all>${PBP_PACE.all ? "Fewer" : `All ${rows.length}`}</button>` : ""}
    <p class="mini pbp-pace-foot">Pace is the player’s number over the share of the game played. Over is the market’s own chance at
      the start, watched live — not our pick. Analytics, not guarantees.</p>`;
}
async function pbpPaceFill(league, event) {
  const box = document.getElementById("pbp-pace");
  if (!box) return;
  const key = `${league}_${event}`;
  const paint = () => {
    box.innerHTML = pbpPaceHTML();
    box.hidden = !box.innerHTML.trim();
    const more = box.querySelector("[data-pace-all]");
    if (more) more.addEventListener("click", () => { PBP_PACE.all = !PBP_PACE.all; paint(); });
  };
  // WHAT IT SAID LAST STAYS UP WHILE IT ASKS AGAIN (30 December 2026). Every redraw of the page begins with this card
  // empty, and past 30 seconds it waited for the server's answer before it drew: twice a minute 680px of card went, the
  // tabs and the plays under it jumped up by as much, and half a second later it all came back.
  if (PBP_PACE.key === key && PBP_PACE.doc) { paint(); if (Date.now() - PBP_PACE.at < 30000) return; }
  try {
    const r = await fetch(`/api/live/pace?league=${encodeURIComponent(league)}&event=${encodeURIComponent(event)}`,
      { credentials: "same-origin" });
    const v = r.ok ? await r.json() : null;
    if (v) Object.assign(PBP_PACE, { key, at: Date.now(), doc: v });
  } catch (e) { /* the page goes on without it */ }
  if (box.isConnected && PBP_PACE.key === key) paint();
}
// The market's chance for the home side at the start: the board's two
// moneylines with the margin taken out.
function pbpMarketHome(boardGame) {
  const dec = (o) => { const v = Number(o); return !Number.isFinite(v) || Math.abs(v) < 100 ? null : v > 0 ? 1 + v / 100 : 1 + 100 / Math.abs(v); };
  const h = dec((boardGame || {}).home_ml), a = dec((boardGame || {}).away_ml);
  return h && a ? (1 / h) / (1 / h + 1 / a) : null;
}
// The two cards' empty places, filled once the page is drawn (pbpActionFill,
// pbpPaceFill), in the shared layout and on the basketball and hockey pages.
function pbpMineSlotsHTML() {
  return `<div class="card pbp-action" id="pbp-action" hidden></div><div class="card pbp-pace" id="pbp-pace" hidden></div>`
    + `<div class="card pbp-split" id="pbp-split" hidden></div>`;
}
/* THE MEMBERS' SPLIT (engine/consensus, GET /api/split; the second paper:
   "Qellys consensus. The share of tracked bets on each side of a game ...
   only once it covers 50+ bets"): pooled counts of members' game-line
   legs, a market only with 50 or more, never anyone by name. Nothing while
   the site's two locks are shut, and nothing for a veiled game. */
const PBP_SPLIT = { key: "", at: 0, v: null };
async function pbpSplitFill(league) {
  const box = document.getElementById("pbp-split"), d = PBP_BIG.d;
  if (!box || !d || !d.home || !d.away) return;
  const key = `${league}:${d.away}@${d.home}`;
  if (PBP_SPLIT.key !== key || Date.now() - PBP_SPLIT.at > 300000) {
    const again = PBP_SPLIT.key === key;
    Object.assign(PBP_SPLIT, { key, at: Date.now(), v: again ? PBP_SPLIT.v : null });
    if (again) pbpSplitFill(league);       // what it said last stays up while it asks again (pbpPaceFill)
    try {
      const r = await fetch(`/api/split?sport=${encodeURIComponent(league)}&away=${encodeURIComponent(d.away)}&home=${
        encodeURIComponent(d.home)}`, { credentials: "same-origin" });
      if (r.ok) PBP_SPLIT.v = (await r.json()).split || null;
    } catch (e) { /* the page goes on without it */ }
  }
  const v = PBP_SPLIT.key === key ? PBP_SPLIT.v : null;
  if (!box.isConnected) return;
  box.hidden = !v;
  if (!v) return;
  const bar = (shares, n, label) => {
    const ks = Object.keys(shares);
    if (ks.length < 1) return "";
    const a = shares[ks[0]], b = ks[1] ? shares[ks[1]] : 1 - a;
    return `<div class="pbp-split-m"><span class="mini">${escapeHtml(label)} · ${n} bets</span>
      <div class="pbp-split-bar" role="img" aria-label="${escapeAttr(ks.map((k) => `${k} ${Math.round(shares[k] * 100)}%`).join(", "))}"><i style="width:${Math.round(a * 100)}%"></i></div>
      <div class="pbp-split-ends"><span>${escapeHtml(ks[0])} ${Math.round(a * 100)}%</span><span>${escapeHtml(ks[1] || "")} ${Math.round(b * 100)}%</span></div></div>`;
  };
  box.innerHTML = `<div class="pbp-rail-head">The members’ split <span class="mini">what members’ saved bets are on</span></div>
    ${v.sides ? bar(v.sides.share, v.sides.n, "Side") : ""}${v.totals ? bar(v.totals.share, v.totals.n, "Total") : ""}
    <p class="mini">Pooled from members’ saved parlays, shown once a market has 50 bets; never anyone by name. Not our pick.</p>`;
}
function pbpFootHTML() {
  return `<p class="pbp-foot">21+ · Analytics, not guarantees · Gambling problem? Call or text <b>1-800-GAMBLER</b> ·
    <a href="#record">Our whole record, losses too</a></p>`;
}

/* CREW WATCH (2026-10-28; docs/IDEAS.md). The NFL referee's crew, live:
   the flags thrown so far (every play the feed marks a penalty on, declined
   or offset ones too), the pace they are on once a quarter is played, and
   his games' average beside the league's (engine/nflrefs, on the board's
   game since 2026-10-24). Context, as the game report says of him: his
   record added nothing the closing line did not hold. Baseball's half is
   the plate umpire's zone (pbpUmpHTML). */
function pbpCrewHTML(d, league, boardGame) {
  if (league === "mlb") return pbpUmpHTML(d);
  const o = (boardGame || {}).officials || {}, lv = d.live || {};
  if (league !== "nfl" || !o.referee || (lv.state !== "live" && lv.state !== "final")) return "";
  const seen = new Set();
  const flags = [...(d.drives || []).flatMap((dr) => (dr && dr.plays) || []), ...(d.plays || [])]
    .filter((p) => p && p.penalty && !seen.has(p.id) && seen.add(p.id)).length;
  const rec = o.record || {}, lg = o.league || {};
  const q = Number(String(lv.period || "").replace(/\D/g, "")) || 0;
  const m = /^(\d+):(\d+)/.exec(String(lv.clock || ""));
  const played = lv.state === "final" || q > 4 ? 1 : q ? Math.min(1, ((q - 1) * 900 + 900 - (m ? m[1] * 60 + Number(m[2]) : 0)) / 3600) : 0;
  const pace = played >= 0.25 && played < 1 ? ` · on pace for ${Math.round(flags / played)}` : "";
  const avg = rec.flags != null ? `The crew’s games average ${Number(rec.flags).toFixed(1)} penalties${
    lg.flags != null ? ` (league ${Number(lg.flags).toFixed(1)})` : ""}${(rec.games || 0) < 12 ? ` over ${Number(rec.games || 0)} games` : ""}.` : "";
  return `<div class="card pbp-crew"><div class="pbp-rail-head">Crew watch <span class="mini">${escapeHtml(o.referee)}’s crew</span></div>
    <p class="pbp-crew-n"><b>${flags}</b> flag${flags === 1 ? "" : "s"} ${lv.state === "final" ? "in the game" : "so far"}${pace}</p>
    <p class="mini pbp-crew-why">${escapeHtml(avg)} Context only: a referee's record adds nothing the closing line doesn't hold.</p></div>`;
}

/* THE PLATE UMPIRE'S ZONE, LIVE: every called pitch the league's tracking
   located (a called strike, a ball, a ball in the dirt), against the
   rulebook zone with the batter's own top and bottom: a strike is a ball
   any part of which crosses it, so a miss is a called strike that never
   touched it or a ball that did. Who each miss went against: a strike that
   wasn't, the hitters; a ball that wasn't, the pitchers. Live only, with no
   season norm beside it: nothing here keeps a season of an umpire's calls. */
const UMP_R = 1.45 / 12, UMP_HALF = 17 / 24;
function pbpUmpHTML(d) {
  const lv = d.live || {};
  if (lv.state !== "live" && lv.state !== "final") return "";
  let n = 0, missed = 0;
  const cost = { away: 0, home: 0 };
  for (const p of d.events || []) {
    if (!p || p.kind !== "pitch" || !["C", "B", "*B"].includes(p.code) || p.px == null || p.pz == null || !p.sz) continue;
    n += 1;
    const out = Math.hypot(Math.max(0, Math.abs(p.px) - UMP_HALF), Math.max(0, p.sz[1] - p.pz, p.pz - p.sz[0]));
    if ((p.code === "C") === (out <= UMP_R)) continue;
    missed += 1;
    const bat = p.half === "T" ? "away" : "home";
    cost[p.code === "C" ? bat : bat === "away" ? "home" : "away"] += 1;
  }
  if (!n) return "";
  return `<div class="card pbp-crew"><div class="pbp-rail-head">Umpire watch <span class="mini">the plate umpire’s zone</span></div>
    <p class="pbp-crew-n"><b>${missed}</b> missed of ${n} called pitch${n === 1 ? "" : "es"} · ${Math.round((100 * (n - missed)) / n)}% right</p>
    <p class="mini pbp-crew-why">${missed ? `Against ${escapeHtml(d.away_abbr || d.away)} ${cost.away}, against ${escapeHtml(d.home_abbr || d.home)} ${cost.home}. ` : ""}By the league’s own pitch tracking, to the edge of the ball. Live only: no season of an umpire’s calls is kept here to set it beside.</p></div>`;
}

function pbpPressureHTML(d, league, boardGame) {
  const pr = (_standingsCache[league] || {}).pressure;
  if (!pr) return "";
  const m = pressureMoment({ sport: league, d, boardGame, pr });
  if (!m) return "";
  const teams = pr.teams || {};
  const asked = (t, k) => m.asks.some((x) => x.team === t && x.rate === k);
  const rows = [d.away, d.home].map((t) => [t, teams[t] || {}]);
  /* ONE THING TO A LINE (Ethan, 2026-10-28, the card's head circled on a
     live Brewers–Rays page: "the wording is getting cluttered"). The title
     wrapped beside "LIVE" run into the season note; a pill said "one-score
     game" over a sentence; the records broke at their hyphens; the footnote
     was full size and spoke of the fast loop. The title and LIVE share the
     head, the note is a quiet line under it, the state leads the sentence,
     and the footnote says only what the gold marks. */
  const rates = pressureRatesOf(rows);
  return `<div class="card pbp-pressure">
    <div class="pbp-rail-head">Under pressure${
      m.live ? `<span class="lb-live">${icon("dot", 10)} LIVE</span>` : ""}</div>
    <p class="pbp-pr-sub">${escapeHtml(pressureSpan(pr))} · one-score means within ${
      escapeHtml(pressureUnit(pr))}</p>
    <p class="pbp-pr-line">${m.state ? `<b>${escapeHtml(m.state)}</b> · ` : ""}${escapeHtml(m.line)}</p>
    ${m.market ? `<p class="pbp-pr-market">Live market: <b>${escapeHtml(d.home_abbr || d.home)} ${
      Number(m.market.now).toFixed(0)}%</b> to win, from ${
      Number(m.market.opened).toFixed(0)}% at the open — the market’s number, not ours.</p>` : ""}
    <div class="pr-table" style="--pr-n:${rates.length}">
      <span class="lb-th"></span>${rates.map(([, t]) =>
        `<span class="lb-th">${t}</span>`).join("")}
      ${rows.map(([t, r]) => `<span class="lb-tm">${teamMarkIn(league, t, 20)}<span class="pr-tm">${
          escapeHtml(t)}<span class="k">${escapeHtml(r.span_record || r.record || "")}</span></span></span>${
        rates.map(([k]) => pressureCell(r, k, asked(t, k) ? "pbp-pr-asked" : "")).join("")}`).join("")}
    </div>
    <div class="pr-defs">${rates.map(([, t, n]) =>
      `<span><b>${t}</b> ${escapeHtml(n)}</span>`).join("")}</div>
    <p class="pbp-pr-foot">From the finished games of the ${escapeHtml(pressureSpan(pr))}${
      m.asks.length ? " · gold is what the score is testing" : ""}.</p>
  </div>`;
}              // { view, y } while inside a detail

/* BACK GOES WHERE YOU CAME FROM. Ethan, 2026-09-28, on a pick page opened
   from the Most Likely page: "Back to the board … will just take me back
   to the home screen. It should take me back to the page I was previously
   on." Every detail page's Back used to switch to Home by name; it now
   returns to the page the detail was opened from (_boardReturn, which
   also restores the scroll), and says which page that is. A page opened
   cold — a pasted link — still goes Home. */
const BACK_NAMES = { recommended: "the board", likely: "Most Likely", edge: "Edge Picks",
  live: "Live", tonight: "Tonight", longshots: "Long Shots", props: "Player Props",
  scanner: "the scanner", futures: "Futures", team: "the team", players: "Players",
  injuries: "Injuries", record: "the Record" };
function detailBackLabel() {
  return `← Back to ${BACK_NAMES[detailBackView()] || "the board"}`;
}
/* The fast file's row for one game, any state — scheduled rows carry
   the carriers before kickoff (the Watch button on the game page). */
function liveRowFor(sport, g) {
  if (!g) return null;
  const hit = ((_liveAll && _liveAll.all) || []).find((x) => x.sport === sport
    && x.g && x.g.home === g.home && x.g.away === g.away);
  return hit ? hit.g : null;
}
/* `_pbpShowAll` used to live here, beside its readers. It is declared
   near the top of the file now — see the comment there. */
//: The tab the reader chose ("" until they choose one: the page opens on
//: its own first tab, a live game's on its plays). stats | plays |
//: standings | props, for every sport (GP_TABS).
let _pbpTab = "";
/* Both clubs' designations, matched on the injury feed's own club name
   — the team table's `name` — never on a nickname. */
function pbpInjuryRows(rows, league, d) {
  const teams = teamsForSport(league) || {};
  const nameOf = (abbr) => ((teams[abbr] || {}).name || "").toLowerCase();
  const want = new Set([nameOf(d.home), nameOf(d.away)].filter(Boolean));
  return (rows || []).filter((r) => r && !isReturnRow(r) && want.has(String(r.team || "").toLowerCase()));
}

/* THE GAME'S WIN CHANCE, PLAY BY PLAY — the line Real does not draw. The
   feed's own number after every play (ESPN's for football and basketball,
   MLB's per at-bat; engine/playmoments), the home side's chance across the
   middle, the swings of fifteen points or more dotted. Nothing here is our
   model's: it is the game's own win chance, free like the score. Absent
   until the feed has given a handful of plays a number. */
/* THE TEAM TOTALS (moved here from app.js 2026-10-25: only this page and the gamecast
   it loads draw them). The box score's own tables that sat here (pbpPlayersHTML and
   football's three groups), drawn only by baseball's old Player stats room, went on
   21 November (step AAN): every league's box score is the one game page's own
   (gpBoxCardHTML), and the fantasy points that led them are a card under it. */

//: A player's number off the box score (`d.players`), or NaN.
const pbpStat = (r, k) => Number(((r || {}).stats || {})[k]);

/* FANTASY POINTS, OFF THE SAME BOX (2026-10-27; the Fantasy room's "next":
   fantasy points on the live game pages; on the one game page's Stats tab,
   under the box scores, since 21 November, step AAN). Each player's points from the
   passing, rushing and receiving lines below: a point per 10 rushing or
   receiving yards and per 25 passing, 6 a rushing or receiving touchdown,
   4 a passing one, −2 an interception, and a catch a point in PPR, half in
   half-PPR. Fumbles, two-point tries and returns are not in this box score
   and are not counted; the note says so. */
function pbpFantasyPts(r, perCatch = 1) {
  const n = (k) => pbpStat(r, k) || 0;
  return n("pass_yds") * 0.04 + n("pass_td") * 4 - n("pass_int") * 2 + n("rush_yds") * 0.1 + n("rush_td") * 6
    + n("rec_yds") * 0.1 + n("rec_td") * 6 + n("receptions") * perCatch;
}

function pbpFantasyHTML(d, league) {
  if (!PBP_FOOTBALL.has(league)) return "";
  const top = (d.players || []).map((r) => ({ r, pts: pbpFantasyPts(r) })).filter((x) => x.pts >= 0.05)
    .sort((a, b) => b.pts - a.pts).slice(0, 8);
  if (!top.length) return "";
  const n = (r, k) => pbpStat(r, k) || 0;
  const words = (r) => [
    n(r, "pass_yds") ? `${n(r, "pass_yds")} pass yds${n(r, "pass_td") ? `, ${n(r, "pass_td")} TD` : ""}` : "",
    n(r, "rush_yds") || n(r, "rush_td") ? `${n(r, "rush_yds")} rush yds${n(r, "rush_td") ? `, ${n(r, "rush_td")} TD` : ""}` : "",
    n(r, "receptions") ? `${n(r, "receptions")}-${n(r, "rec_yds")}${n(r, "rec_td") ? `, ${n(r, "rec_td")} TD` : ""}` : "",
  ].filter(Boolean).join(" · ");
  const live = String(((d || {}).live || {}).state || "").toLowerCase();
  return `<div class="card gp-card pbp-ff"><div class="gp-card-head"><b>Fantasy points${
    live === "final" || live === "post" ? "" : " so far"}</b><span class="pbp-ff-k">PPR · half</span></div>
    <ol class="pbp-ff-list">${top.map(({ r, pts }, i) => `<li>
      <span class="pbp-ff-rank">${i + 1}</span>${teamMarkIn(league, r.team, 18)}
      <span class="pbp-ff-who"><b>${escapeHtml(r.player || "")}${r.position ? ` <span class="mini">${
        escapeHtml(r.position)}</span>` : ""}</b><span>${escapeHtml(words(r))}</span></span>
      <span class="pbp-ff-pts"><b>${pts.toFixed(1)}</b><span>${pbpFantasyPts(r, 0.5).toFixed(1)}</span></span>
    </li>`).join("")}</ol>
    <p class="pbp-ff-note">From the box score above. Fumbles, two-point tries and returns are not in it, so
      they are not counted; your league’s own scoring may differ.</p></div>`;
}

/* Seconds from a "2:44" clock, or 0. The drive's `elapsed` is ESPN's
   own `timeElapsed.displayValue`, so it is minutes and seconds and
   nothing else. */
function pbpClockSecs(txt) {
  const m = /^(\d+):(\d{2})$/.exec(String(txt || "").trim());
  return m ? Number(m[1]) * 60 + Number(m[2]) : 0;
}
const pbpSecsClock = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;

/* TEAM TOTALS, ADDED UP FROM THE DRIVES ALREADY ON THE PAGE.

   The Game info room was three weather chips and a Back button under
   half a screen of nothing (Ethan, 2026-09-10: "we should be showing
   more information"). Everything here is arithmetic over `d.drives` —
   the same block the rail renders play by play — so it needs no fetch,
   no second source and no estimate: drives, snaps, yards, the clock
   they burned, and the plays the parser already flagged as turnovers,
   penalties and scores.

   Returns null off football, where there are no drives to add up and
   inventing a shape for a payload nobody has probed is the failure this
   file keeps warning about. */
function pbpTeamTotals(d, league) {
  if (!PBP_FOOTBALL.has(league)) return null;
  const drives = d.drives || [];
  if (!drives.length) return null;
  const per = {};
  const of = (t) => (per[t] = per[t] || { drives: 0, plays: 0, yards: 0, secs: 0,
                                          turnovers: 0, penalties: 0, scores: 0 });
  drives.forEach((dr) => {
    if (!dr || !dr.team) return;
    const t = of(dr.team);
    t.drives += 1;
    // The drive's own count when it has one, the play list otherwise —
    // `offensive_plays` is ESPN's and excludes penalties, which is the
    // number a box score means by "plays".
    t.plays += Number(dr.offensive_plays) || (dr.plays || []).length;
    t.yards += Number(dr.yards) || 0;
    t.secs += pbpClockSecs(dr.elapsed);
    (dr.plays || []).forEach((pl) => {
      if (pl && pl.turnover) t.turnovers += 1;
      if (pl && pl.penalty) t.penalties += 1;
      if (pl && pl.scoring) t.scores += 1;
    });
  });
  return per;
}

function pbpTotalsHTML(d, league) {
  const per = pbpTeamTotals(d, league);
  if (!per) return "";
  const a = per[d.away], h = per[d.home];
  if (!a && !h) return "";
  const z = { drives: 0, plays: 0, yards: 0, secs: 0, turnovers: 0, penalties: 0, scores: 0 };
  const A = a || z, H = h || z;
  const rows = [
    ["Drives", A.drives, H.drives],
    ["Plays", A.plays, H.plays],
    ["Yards", A.yards, H.yards],
    ["Time of possession", pbpSecsClock(A.secs), pbpSecsClock(H.secs)],
    ["Scoring plays", A.scores, H.scores],
    ["Turnovers", A.turnovers, H.turnovers],
    ["Penalties", A.penalties, H.penalties],
  ];
  return `<div class="pbp-bx-wrap"><table class="pbp-bx pbp-tot">
    <thead><tr><th scope="col" class="pbp-bx-who">Team totals</th>
      <th scope="col">${escapeHtml(d.away_abbr || d.away || "")}</th>
      <th scope="col">${escapeHtml(d.home_abbr || d.home || "")}</th></tr></thead>
    <tbody>${rows.map(([label, x, y]) => `<tr>
      <th scope="row" class="pbp-bx-who">${escapeHtml(label)}</th>
      <td>${escapeHtml(String(x))}</td><td>${escapeHtml(String(y))}</td></tr>`).join("")}
    </tbody></table>
    <p class="mini" style="opacity:.6">Added up from the ${
      (d.drives || []).length} drive${(d.drives || []).length === 1 ? "" : "s"} on this page —
      nothing fetched, nothing estimated.</p></div>`;
}

/* WATCHING ON TV (2026-10-25). A broadcast runs ten to sixty seconds
   behind the feed, so the page and its chat told a reader about a
   touchdown their TV had not shown yet. "Watching on TV" holds both back
   by the delay they pick: the page keeps the last three minutes of the
   game's file as it fetched it and draws the copy from that long ago (the
   strip's chip for this game too), and the chat (js/chat.js chatReady)
   holds any message younger than the delay, the reader's own excepted.
   Kept on this device. The phone's alerts come from the box and are not
   held. */
const TV_KEY = "qb_tv_delay_v1";
const TV_CHOICES = [0, 10, 30, 60];
let _tv = { key: "", list: [] };
function tvDelay() {
  let n = 0;
  try { n = Number(localStorage.getItem(TV_KEY)) || 0; } catch (e) { n = 0; }
  n = TV_CHOICES.includes(n) ? n : 0;
  if (typeof window !== "undefined") window.QB_TV_DELAY = n;
  return n;
}
/* The copy to draw: the newest fetched at least the delay ago, or the
   oldest kept until the buffer is that deep. */
function tvPick(key, raw, d, now = Date.now()) {
  if (_tv.key !== key) _tv = { key, list: [] };
  if (raw && d && (!_tv.list.length || _tv.list[_tv.list.length - 1].raw !== raw)) _tv.list.push({ t: now, raw, d });
  _tv.list = _tv.list.filter((x, i, all) => now - x.t < 180000 || i === all.length - 1);
  const dl = tvDelay();
  if (!dl || !_tv.list.length) return { raw, d, held: 0 };
  const old = _tv.list.filter((x) => x.t <= now - dl * 1000);
  const use = old.length ? old[old.length - 1] : _tv.list[0];
  return { raw: use.raw, d: use.d, held: dl };
}
function pbpTvHTML(d) {
  if (!d || (d.live || {}).state !== "live") return "";
  const dl = tvDelay();
  return `<div class="pbp-tv" role="group" aria-label="Watching on TV: hold the page back"><span class="pbp-tv-q">Watching on TV? Delay</span>${
    TV_CHOICES.map((n) => `<button type="button" class="pbp-tv-b${n === dl ? " on" : ""}" data-tv="${n}" aria-pressed="${n === dl}"${
      n ? ` aria-label="${n} seconds behind"` : ""}>${n ? `${n}s` : "Off"}</button>`).join("")}${
    dl ? `<span class="pbp-tv-note">Plays and chat held ${dl}s so nothing spoils your TV</span>` : ""}<button type="button"
      class="pbp-tv-b pbp-big-go" data-big="on">Second screen</button></div>`;
}
/* SECOND SCREEN (Ethan's second research paper, 2026-10-29: "Second-screen
   mode: big-text live view built for a phone next to the TV, with alerts" —
   ESPN's StreamCenter, whose interactive panels doubled watch time). One
   tap from the TV row of a live game: the score as big as the phone allows,
   the period and clock, the last play, who the plays favour, and the
   reader's own legs in this game; the score flashes when it changes, the
   screen is kept awake while it is open, and it shows the page's own copy,
   so the TV delay holds it too. ×, Escape or leaving the game closes it. */
const PBP_BIG = { on: false, d: null, score: "", lock: null };
/* THE LAST PLAY IN THE WORDS THE LIST UNDER IT HAS (30 December 2026). It printed the feed's name for the kind of play and
   left out who did it: "Defensive Rebound" for "Josh Giddey grabs a defensive rebound", "TV Timeout" for "Media timeout",
   "Rush" for a football carry. Hockey's rows are the league's own events, as on the page. A substitution is no play. The
   feed's own word only where the sport's file has none. Escaped. */
function pbpBigSaid(d, last) {
  const league = (state.pbp || {}).league || "", ice = (d.rink || {}).events;
  let said = "";
  if (PBP_FOOTBALL.has(league)) said = last.event ? footballLine(last, d, true) : "";
  else {
    const w = liveWords(league, ice ? { ...d, rink_plays: ice } : d);
    const rows = w.say ? w.plays.filter((x) => x && x.event && !/substitution/i.test(x.event)) : [];
    // In a break the line over it says so ("Halftime"): this is then the last play itself, not "End of the 2nd quarter".
    for (let i = rows.length - 1, got; i >= 0; i--) {
      got = w.say(rows[i]);
      if (got && got.moment && (d.live || {}).hold) continue;
      said = got ? (got.moment ? escapeHtml(got.moment) : got.html || "") : "";
      break;
    }
  }
  return said || escapeHtml(String(last.desc || last.event || last.text || "").slice(0, 160));
}
function pbpBigHTML() {
  const d = PBP_BIG.d || {}, lv = d.live || {};
  const plays = (d.plays && d.plays.length ? d.plays : (d.events || []).filter((e) => e && e.kind === "atbat"))
    .filter((x) => x && typeof x === "object");
  const last = plays[plays.length - 1] || {};
  const said = pbpBigSaid(d, last);
  const wp = typeof last.wp === "number" ? last.wp : null;
  const legs = (PBP_ACT.list || []).flatMap((t) => t.legs || []);
  const side = (team, score) => `<div><span>${escapeHtml(team || "")}</span><b>${escapeHtml(score == null ? "–" : score)}</b></div>`;
  // Hockey's overtime is P4 in the file: OT here, as on the arena's boards (2OT and on in the playoffs, SO for a shootout).
  const per = /^P[4-9]$/.test(lv.period || "") ? pbpArenaPeriod(lv, "nhl", d) : lv.period;
  return `<div class="pbp-big-in">
    <button type="button" class="pbp-big-x" data-big="off" aria-label="Close the second screen">${icon("cross", 18)}</button>
    <div class="pbp-big-score">${side(d.away_abbr || d.away, scoreShown(lv) ? lv.away_score : null)}${
      side(d.home_abbr || d.home, scoreShown(lv) ? lv.home_score : null)}</div>
    <p class="pbp-big-clock">${escapeHtml((lv.state === "live" && lv.hold) || [per, lv.clock].filter(Boolean).join(" · ") || (lv.state === "final" ? "Final" : ""))}</p>
    ${said ? `<p class="pbp-big-last">${said}</p>` : ""}
    ${wp != null && lv.state !== "final" ? `<p class="pbp-big-wp">${escapeHtml((wp >= 50 ? d.home_abbr || d.home : d.away_abbr || d.away) || "")} ${Math.abs(wp - 50) >= 49.5 ? "&gt;99" : Math.round(wp >= 50 ? wp : 100 - wp)}% to win</p>` : ""}
    ${legs.length ? `<ul class="pbp-big-legs">${legs.map(pbpLegLine).join("")}</ul>` : ""}
    ${tvDelay() ? `<p class="pbp-big-note">${tvDelay()}s behind, with your TV</p>` : ""}</div>`;
}
/* ONE CLOCK ON A HOCKEY GAME'S PAGE (30 December 2026). Its file carries the league's own clock beside the scoreboard's, 12 and 6 seconds
   apart in two files of that night: the score showed the one, the arena's boards and the second screen the other. In a break the
   scoreboard says so itself and there is no clock to show (the league's then counts down to the next period), and a shootout has none.
   The period keeps the file's own name for it: overtime is P4 (livescore_build.NHL_PERIOD). */
function pbpOneClock(d) {
  const lv = (d || {}).live || {}, k = (d || {}).rink || {}, c = k.clock || {}, n = Number(c.period) || 0;
  // Which kind of game is only on the league's block; with no block, a clock that still runs is a playoff's second overtime.
  if (lv.state === "live" && lv.period === "P5" && (k.game_type ? k.game_type !== 3 : !/[1-9]/.test(lv.clock || ""))) return { ...d, live: { ...lv, clock: "" } };
  if (lv.state !== "live" || lv.hold || c.intermission || !c.left || !n || (n > 4 && k.game_type !== 3)) return d;
  return { ...d, live: { ...lv, period: `P${n}`, clock: String(c.left).replace(/^0(\d:)/, "$1") } };
}
async function pbpBigLock(on) {
  try {
    if (on && !PBP_BIG.lock && navigator.wakeLock) PBP_BIG.lock = await navigator.wakeLock.request("screen");
    if (!on && PBP_BIG.lock) { await PBP_BIG.lock.release(); PBP_BIG.lock = null; }
  } catch (e) { PBP_BIG.lock = null; }             // no wake lock: the phone's own timer stands
}
function pbpBigPaint() {
  let box = document.getElementById("pbp-big");
  if (!PBP_BIG.on || state.view !== "pbp" || !PBP_BIG.d) {
    if (box) box.remove();
    if (PBP_BIG.lock) pbpBigLock(false);
    PBP_BIG.on = PBP_BIG.on && state.view === "pbp";
    return;
  }
  const lv = PBP_BIG.d.live || {}, score = `${lv.away_score}-${lv.home_score}`;
  const scored = PBP_BIG.score && score !== PBP_BIG.score;
  PBP_BIG.score = score;
  if (!box) {
    box = document.createElement("div");
    box.id = "pbp-big";
    box.className = "pbp-big";
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-label", "Second screen");
    document.body.appendChild(box);
  }
  box.innerHTML = pbpBigHTML();
  // The alert: a score lights up and the phone taps once (no motion asked for, no glow).
  if (scored) {
    buzz("tap");
    const still = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;
    box.querySelectorAll(".pbp-big-score b").forEach((b) => b.animate && b.animate(
      still ? [{ color: "var(--brand)" }, { color: "var(--brand)" }]
        : [{ color: "var(--brand)", textShadow: "0 0 24px var(--brand)" }, { color: "var(--text)", textShadow: "none" }],
      { duration: 1400, easing: "ease-out" }));
  }
  pbpBigLock(true);
}
if (typeof document !== "undefined" && typeof document.addEventListener === "function" && !window._bigBound) {
  window._bigBound = true;
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("[data-big]");
    if (!b) return;
    PBP_BIG.on = b.dataset.big === "on";
    PBP_BIG.score = "";
    if (PBP_BIG.on) track("second_screen", (state.pbp || {}).league || "");
    pbpBigPaint();
  });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && PBP_BIG.on) { PBP_BIG.on = false; pbpBigPaint(); } });
  // Leaving the game closes it, by the phone's Back button too: it stayed over the next page, its score standing still (30 December 2026).
  if (window.addEventListener) window.addEventListener("hashchange", () => { if (PBP_BIG.on) { PBP_BIG.on = false; pbpBigPaint(); } });
  // A wake lock is let go when the page is hidden; asked for again on return.
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible" && PBP_BIG.on) { PBP_BIG.lock = null; pbpBigLock(true); }
  });
}
/* SPOILER-FREE LATER (the ideas list, 2026-10-28). "Watching later? Hide
   the score" saves a game for later on this device: its page draws a veil
   instead of the game (no score, no plays, no chart, no chat), and every
   card that draws a score asks first (app.js spoiledG), for 36 hours or
   until "Show the game". The phone's alerts come from the box and are not
   held, as the TV delay says of itself. */
const SPOIL_MS = 36 * 3600 * 1000;
function spoilSet(room, on, away, home, league) {
  let all = {};
  try { all = JSON.parse(localStorage.getItem(SPOIL_KEY) || "{}") || {}; } catch (e) { all = {}; }
  const now = Date.now();
  for (const k of Object.keys(all)) if (!all[k] || all[k].exp <= now) delete all[k];
  if (on) all[room] = { l: league, a: away, h: home, exp: now + SPOIL_MS };
  else delete all[room];
  try { localStorage.setItem(SPOIL_KEY, JSON.stringify(all)); } catch (e) { /* private mode: nothing kept */ }
}
function pbpSpoilHTML(d, league, event) {
  if (!d || !league || !event) return "";
  return `<button type="button" class="btn ghost pbp-spoil-go" data-spoil="${escapeAttr(`${league}_${event}`)}"
    data-l="${escapeAttr(league)}" data-a="${escapeAttr(d.away || "")}" data-h="${escapeAttr(d.home || "")}">Watching later? Hide the score</button>`;
}
function pbpSpoilVeilHTML(d, league, event) {
  return `<div class="card pbp-spoil">
    <p class="pbp-spoil-k">Spoiler-free</p>
    <h2 class="pbp-spoil-t">${escapeHtml(teamNameIn(league, d.away))} at ${escapeHtml(teamNameIn(league, d.home))}</h2>
    <p class="mini">You’re saving this one for later. Its score, its plays and its chat are hidden on this
      device, here and on every card, until you open it. Phone alerts come from the box and are not held.</p>
    <button type="button" class="btn primary" data-spoil-show="${escapeAttr(`${league}_${event}`)}">Show the game</button>
  </div>`;
}
if (typeof window !== "undefined" && !window._spoilBound) {
  window._spoilBound = true;
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("[data-spoil], [data-spoil-show]");
    if (!b) return;
    if (b.dataset.spoilShow) spoilSet(b.dataset.spoilShow, false);
    else spoilSet(b.dataset.spoil, true, b.dataset.a, b.dataset.h, b.dataset.l);
    if (typeof renderPbpPage === "function") renderPbpPage();
  });
}
if (typeof window !== "undefined" && !window._tvBound) {
  window._tvBound = true;
  document.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest("[data-tv]");
    if (!b) return;
    try { localStorage.setItem(TV_KEY, String(Number(b.dataset.tv) || 0)); } catch (err) {}
    tvDelay();
    if (typeof renderPbpPage === "function") renderPbpPage();
  });
}

/* WHILE YOU WERE AWAY (2026-10-25). Come back to a live game after a few
   minutes away and the page says what you missed before anything else:
   the score then and now, how far the win chance swung, and the biggest
   plays since you left, off the plays' own clock times (`at`, MLB's
   `time`) and their moment ratings (engine/playmoments). What you last saw
   is kept per game on this device only, for the forty newest games. */
const AWAY_KEY = "qb_seen_v1";
const AWAY_MIN_MS = 4 * 60 * 1000;
let _away = { key: "", card: "", marked: 0 };
function awaySeen() {
  try { return JSON.parse(localStorage.getItem(AWAY_KEY) || "{}") || {}; } catch (e) { return {}; }
}
//: A shootout's try is no play of the game. The builder says so too (espnplays.hoops_plays), but a game that ended before it did keeps its file for
//: 36 hours: "Walk-off · Dominic James — Missed" was the play of the game (30 December 2026). An overtime's fifth period has a clock.
function awayRows(d, league) {
  return (league === "mlb" ? (d.events || []).filter((e) => e && e.kind === "atbat") : (d.plays || []))
    .filter((r) => r && typeof r === "object" && !(league === "nhl" && Number(r.period) === 5 && /^[0:.]*$/.test(r.clock || "")));
}
function awayWp(rows) {
  for (let i = rows.length - 1; i >= 0; i--) if (typeof rows[i].wp === "number") return rows[i].wp;
  return null;
}
function awayWords(r, league) {
  const who = league === "mlb" ? r.batter : (Array.isArray(r.players) && r.players[0]) || r.player || "";
  const tag = { walkoff: "Walk-off", go_ahead: "Go-ahead", tying: "Game-tying" }[r.swing] || "";
  const yds = league !== "mlb" && Number(r.yards) ? ` ${r.yards > 0 ? "+" : ""}${r.yards} yds` : "";
  return `${tag ? `${tag} · ` : ""}${who ? `${who} — ` : ""}${r.event || "Play"}${yds}`;
}
function awayCardHTML(d, league, was) {
  const lv = d.live || {};
  const rows = awayRows(d, league);
  const since = rows.filter((r) => Date.parse(r.at || r.time || "") > was.t);
  if (!since.length) return "";
  const top = since.map((r, i) => [r, i]).sort((a, b) => (Number(b[0].rating) || 0) - (Number(a[0].rating) || 0))
    .slice(0, 3).sort((a, b) => a[1] - b[1]).map(([r]) => r);
  const mins = Math.round((Date.now() - was.t) / 60000);
  const wpNow = awayWp(rows), side = (wp) => (wp >= 50 ? d.home_abbr || d.home : d.away_abbr || d.away), pct = (wp) => (Math.abs(wp - 50) >= 49.5 ? "&gt;99" : Math.round(wp >= 50 ? wp : 100 - wp));
  const swing = lv.state !== "final" && typeof was.wp === "number" && typeof wpNow === "number" && Math.abs(wpNow - was.wp) >= 5
    ? `<span>Win chance: ${escapeHtml(side(was.wp))} ${pct(was.wp)}% → ${escapeHtml(side(wpNow))} ${pct(wpNow)}%</span>` : "";
  const score = was.a != null && was.h != null
    ? `<span>${escapeHtml(d.away_abbr || d.away)} ${Number(was.a)}–${Number(was.h)} ${escapeHtml(d.home_abbr || d.home)} → <b>${Number(lv.away_score)}–${Number(lv.home_score)}</b></span>` : "";
  return `<div class="card pbp-away" role="status">
    <div class="pbp-rail-head">While you were away <span class="mini">${mins < 90 ? `${mins} min` : `${Math.round(mins / 60)} hr`} · ${since.length} play${since.length === 1 ? "" : "s"}</span>
      <button type="button" class="pbp-away-x" data-away-x="1" aria-label="Dismiss">×</button></div>
    <div class="pbp-away-sum">${score}${swing}</div>
    <ol class="pbp-away-list">${top.map((r) => `<li${r.scoring ? ' class="is-score"' : ""}>${escapeHtml(awayWords(r, league))}</li>`).join("")}</ol>
  </div>`;
}
function pbpAwayHTML(d, league) {
  if (!d || !d.event_id) return "";
  const key = `${league}_${d.event_id}`;
  if (_away.key !== key) {
    const was = awaySeen()[key];
    _away = { key, card: "", marked: 0 };
    if (was && (d.live || {}).state === "live" && Date.now() - was.t > AWAY_MIN_MS) _away.card = awayCardHTML(d, league, was);
  }
  // What was seen, every twenty seconds while the page is open.
  if (Date.now() - _away.marked > 20000) {
    _away.marked = Date.now();
    const lv = d.live || {}, all = awaySeen();
    all[key] = { t: Date.now(), a: lv.away_score, h: lv.home_score, wp: awayWp(awayRows(d, league)) };
    Object.keys(all).sort((x, y) => all[y].t - all[x].t).slice(40).forEach((k) => delete all[k]);
    try { localStorage.setItem(AWAY_KEY, JSON.stringify(all)); } catch (e) {}
  }
  return _away.card;
}
if (typeof window !== "undefined" && !window._awayBound) {
  window._awayBound = true;
  document.addEventListener("click", (e) => {
    const x = e.target.closest && e.target.closest("[data-away-x]");
    if (!x) return;
    _away.card = "";
    const card = x.closest(".pbp-away");
    if (card) card.remove();
  });
}

/* THE GAME IN 30 SECONDS (2026-10-25). On a finished game, before the
   rooms: the final, the play of the game (the highest moment rating), a
   comeback when the winner's win chance sank below thirty, how often the
   lead changed and the biggest lead, and the night's best line from the
   box. All off the game's own file; Share hands the text to the phone's
   share sheet, or copies it. */
function recapTop(d, league) {
  const rows = d.players || [];
  const n = (r, k) => Number(((r || {}).stats || {})[k]) || 0;
  const L = (r) => (r && r.line) || {};
  const score = league === "mlb"
    ? (r) => (L(r).pitching ? 1.5 * (Number(L(r).pitching.k) || 0) : 3 * (Number((L(r).batting || {}).hr) || 0) + (Number((L(r).batting || {}).h) || 0) + (Number((L(r).batting || {}).rbi) || 0))
    : league === "nhl" ? (r) => 3 * n(r, "goals") + 2 * n(r, "assists") + n(r, "saves") / 10
    : league === "nfl" || league === "cfb" ? (r) => n(r, "pass_yds") / 2.5 + n(r, "rush_yds") + n(r, "rec_yds") + 20 * (n(r, "pass_td") + n(r, "rush_td") + n(r, "rec_td"))
    : (r) => n(r, "pts") + n(r, "reb") + n(r, "ast");
  const best = rows.slice().sort((a, b) => score(b) - score(a))[0];
  if (!best || score(best) <= 0) return "";
  const s = best.stats || {}, line = L(best);
  const words = line.batting ? `${line.batting.h || 0}-for-${line.batting.ab || 0}${line.batting.hr ? `, ${line.batting.hr} HR` : ""}${line.batting.rbi ? `, ${line.batting.rbi} RBI` : ""}`
    : line.pitching ? `${line.pitching.ip || 0} IP, ${line.pitching.k || 0} K`
    : league === "nhl" ? (s.saves ? `${s.saves} saves` : `${s.goals || 0} G, ${s.assists || 0} A`)
    : league === "nfl" || league === "cfb" ? [s.pass_yds && `${s.pass_yds} pass yds`, s.rush_yds && `${s.rush_yds} rush yds`, s.rec_yds && `${s.rec_yds} rec yds`,
      (s.pass_td || 0) + (s.rush_td || 0) + (s.rec_td || 0) ? `${(s.pass_td || 0) + (s.rush_td || 0) + (s.rec_td || 0)} TD` : ""].filter(Boolean).slice(0, 3).join(", ")
    : `${s.pts || 0} pts, ${s.reb || 0} reb, ${s.ast || 0} ast`;
  return `${best.player} (${best.team}): ${words}`;
}
function recapFacts(d, league) {
  const lv = d.live || {};
  const rows = awayRows(d, league);
  const a = Number(lv.away_score), h = Number(lv.home_score);
  if (!Number.isFinite(a) || !Number.isFinite(h)) return null;
  const won = h > a ? d.home : a > h ? d.away : "";
  // Among the plays whose swing was measured, and one that moved the game (engine/playmoments.play_of_the_game, POG_MIN).
  const swung = rows.filter((r) => typeof r.wpa === "number");
  const pog = (swung.length ? swung : rows).reduce((b, r) => ((Number(r.rating) || 0) > (Number((b || {}).rating) || 0) ? r : b), null);
  let changes = 0, lead = 0, big = { n: 0, side: "" }, low = 101;
  rows.forEach((r) => {
    const x = Number(r.away_score), y = Number(r.home_score);
    if (Number.isFinite(x) && Number.isFinite(y)) {
      const now = Math.sign(y - x);
      if (now && lead && now !== lead) changes++;
      if (now) lead = now;
      if (Math.abs(y - x) > big.n) big = { n: Math.abs(y - x), side: y > x ? d.home_abbr || d.home : d.away_abbr || d.away };
    }
    if (typeof r.wp === "number" && won) low = Math.min(low, won === d.home ? r.wp : 100 - r.wp);
  });
  return { a, h, won, pog: pog && Number(pog.rating) >= 2 ? pog : null, changes, big,
           comeback: won && low < 30 ? Math.max(1, Math.round(low)) : 0, top: recapTop(d, league) };
}
function pbpRecapHTML(d, league) {
  if (!d || (d.live || {}).state !== "final") return "";
  const f = recapFacts(d, league);
  if (!f) return "";
  const lines = [
    f.pog ? `<li><span>Play of the game</span>${escapeHtml(awayWords(f.pog, league))}<em>${Number(f.pog.rating).toFixed(1)}</em></li>` : "",
    f.comeback ? `<li><span>Comeback</span>${escapeHtml(f.won)} won after falling to ${f.comeback}% to win</li>` : "",
    f.changes ? `<li><span>Lead changes</span>${f.changes}${f.big.n ? ` · biggest lead ${escapeHtml(f.big.side)} by ${f.big.n}` : ""}</li>`
      : f.big.n ? `<li><span>Biggest lead</span>${escapeHtml(f.big.side)} by ${f.big.n}</li>` : "",
    f.top ? `<li><span>Best line</span>${escapeHtml(f.top)}</li>` : "",
  ].filter(Boolean);
  if (!lines.length) return "";
  const text = `${d.away_abbr || d.away} ${f.a}–${f.h} ${d.home_abbr || d.home}, final. ${f.pog ? `Play of the game: ${awayWords(f.pog, league)}. ` : ""}${
    f.comeback ? `${f.won} won after falling to ${f.comeback}% to win. ` : ""}${f.top ? `Best line: ${f.top}.` : ""}`;
  return `<div class="card pbp-recap">
    <div class="pbp-rail-head">The game in 30 seconds <button type="button" class="pbp-recap-share" data-recap-share="${escapeAttr(text)}">Share</button></div>
    <div class="pbp-recap-final">${escapeHtml(d.away_abbr || d.away)} <b>${f.a}</b> – <b>${f.h}</b> ${escapeHtml(d.home_abbr || d.home)}<span>Final</span></div>
    <ul class="pbp-recap-list">${lines.join("")}</ul></div>`;
}
if (typeof window !== "undefined" && !window._recapBound) {
  window._recapBound = true;
  document.addEventListener("click", async (e) => {
    const b = e.target.closest && e.target.closest("[data-recap-share]");
    if (!b) return;
    const text = `${b.dataset.recapShare} ${location.href}`;
    try {
      if (navigator.share) { await navigator.share({ title: "Qellys Book", text }); return; }
      await navigator.clipboard.writeText(text);
      b.textContent = "Copied";
    } catch (err) { /* the reader closed the sheet */ }
  });
}

/* CALL IT (2026-10-25, engine/callit). Before each at-bat or drive the
   reader calls how it ends; the box grades it off this game's own file a
   few seconds later, and the room keeps score. Free — no money, no prices,
   nothing the model thinks. The card is drawn from the last answer on every
   redraw, so it never blinks, and asks again at most every five seconds. */
const _ci = { key: "", at: 0, v: null, note: "", span: "week" };
const CI_LEAGUES = new Set(["mlb", "nfl", "cfb", "nba", "wnba", "nhl", "cbb"]);
const CI_WORD = { hit: "Hit", out: "Out", k: "Strikeout", walk: "Walk",
                  td: "Touchdown", fg: "Field goal", punt: "Punt", turnover: "Turnover",
                  three: "Three", two: "Two", ft: "Free throw",
                  goal: "Goal", save: "Save", block: "Blocked", miss: "Missed" };
function pbpCallItHTML(d, league) {
  if (!CI_LEAGUES.has(league) || (d.live || {}).state !== "live") return "";
  const key = `${league}/${d.event_id}`;
  if (_ci.key !== key) Object.assign(_ci, { key, at: 0, v: null, note: "" });
  if (Date.now() - _ci.at > 5000) ciFetch(key);
  // The trivia rides above it: a break is when nobody has a call to make.
  return `${pbpTriviaHTML(d, league)}<div class="card ci-card" data-ci-key="${escapeAttr(key)}">${ciBodyHTML(_ci.v)}</div>`;
}

/* TRIVIA IN THE STOPPAGES (2026-10-28, engine/trivia; docs/IDEAS.md), A QUIZ SINCE 8 DECEMBER 2026. Ethan, with the
   card's one question answered at halftime: "we can't just ask one question, we gotta keep asking questions since it's
   supposed too be a pass time. Make sure it's specific too the teams in that game". At a timeout, a break between
   periods or between innings: a question about the two teams playing (this game so far, their seasons, their last
   meeting, their records), names, numbers or the two sides to choose from; answer it and the right one shows with how
   the room answered, then the next question, as long as the break lasts: a tap on Next, or by itself after TR_NEXT_MS.
   A reader's score this game rides in the card's head. Free with an account, like Call it under it. The page asks
   only in a break (trStop reads the game's file the way engine/trivia.stoppage does) and once as it ends; once play
   is back on, the last break's question about the game so far shows with its answer for ten minutes to a reader who
   did not answer it. */
const _tr = { key: "", at: 0, v: null, note: "", stop: "", result: null, next: null, timer: 0 };
const TR_RUN_OUT = new Set(["0:00", "0.0", "0:00.0", "00:00"]);
//: How long an answer's result stays before the next question comes by itself.
const TR_NEXT_MS = 12000;
function trStop(d, league) {
  const lv = (d && d.live) || {};
  if (lv.state !== "live") return "";
  const period = String(lv.period || "").trim();
  if (league === "mlb") return /^(middle|mid|end)\b/i.test(period) ? `inn:${period}` : "";
  const hold = String(lv.hold || "").trim();
  if (hold && /halftime|end of|delay|suspend/i.test(hold)) return `hold:${period}:${hold.toLowerCase().slice(0, 24)}`;
  const plays = (d.plays || []).filter((p) => p && typeof p === "object");
  const last = plays[plays.length - 1] || {};
  if (/timeout|two[- ]minute/i.test(String(last.event || ""))) return `to:${last.id || plays.length}`;
  return TR_RUN_OUT.has(String(lv.clock || "").trim()) ? `brk:${period}` : "";
}
function pbpTriviaHTML(d, league) {
  const key = `${league}/${d.event_id}`, stop = trStop(d, league);
  if (_tr.key !== key) {
    clearTimeout(_tr.timer);
    Object.assign(_tr, { key, at: 0, v: null, note: "", stop: "", result: null, next: null, timer: 0 });
  }
  if (stop !== _tr.stop || (stop && Date.now() - _tr.at > 8000)) { _tr.stop = stop; trFetch(key); }
  return `<div class="card tr-card" data-tr-key="${escapeAttr(key)}"${trShown(_tr.v) ? "" : " hidden"}>${trBodyHTML(_tr.v)}</div>`;
}
function trShown(v) {
  if (_tr.result) return true;
  if (!v) return false;
  if (v.open || v.done) return true;
  const L = v.last;
  return !!(L && L.mine == null && Date.now() / 1000 - (L.at || 0) < 600);
}
function trBodyHTML(v) {
  const sc = (v && v.score) || null;
  const tally = sc && sc.answered ? `${sc.right} of ${sc.answered} right this game` : "free · while play is stopped";
  const head = `<div class="pbp-rail-head">Trivia <span class="mini tr-tally">${escapeHtml(tally)}</span></div>`;
  const R = _tr.result;
  const q = R || (v && (v.open || v.last));
  if (!q) {
    return v && v.done ? `${head}<p class="mini tr-why">That’s every question we have for this game. Well played.</p>` : head;
  }
  const done = q.answer != null, split = q.split || [];
  const total = split.reduce((a, n) => a + n, 0);
  const ask = !R && v && v.open && !done && v.signed_in;
  const opts = q.options.map((name, i) => {
    const pct = done && total ? Math.round((100 * (split[i] || 0)) / total) : null;
    const cls = `tr-opt${done && i === q.answer ? " is-right" : ""}${done && q.mine === i && i !== q.answer ? " is-wrong" : ""}`;
    const inner = `<span class="tr-name">${escapeHtml(name)}</span>${pct != null ? `<span class="tr-pct">${pct}%</span>` : ""}`;
    return ask ? `<button type="button" class="${cls}" data-tr-pick="${i}" data-tr-q="${escapeAttr(q.qkey)}">${inner}</button>`
      : `<div class="${cls}">${inner}</div>`;
  }).join("");
  const join = !R && v && v.open && !v.signed_in && !done
    ? `<button type="button" class="ci-pick ci-join" data-tr-join="1">Make a free account to answer</button>` : "";
  const said = q.mine == null ? "" : q.mine === q.answer ? "Right — " : "Not this time — ";
  const res = done ? `<p class="mini tr-why">${said}${escapeHtml(q.why)}${total ? ` · ${total} answered` : ""}</p>` : "";
  // After an answer: the next question a tap away (or on its own in a few seconds) while the break lasts, a word
  // that it will wait for the next break once play is back on, or the end of the game's questions.
  const more = !R ? "" : _tr.next && _tr.stop
    ? `<button type="button" class="ci-pick tr-next" data-tr-next="1">Next question</button>`
    : _tr.next ? `<p class="mini tr-why">Play’s back on — more questions at the next break.</p>`
    : `<p class="mini tr-why">That’s every question we have for this game. Well played.</p>`;
  const tag = q.tag ? `<p class="mini tr-tag">${escapeHtml(q.tag)}</p>` : "";
  return `${head}${!R && v && !v.open ? `<p class="mini tr-last">The last break’s question</p>` : tag}<p class="ci-q">${escapeHtml(q.text)}</p>
    <div class="tr-opts" role="group" aria-label="Your answer">${opts}</div>${join}${res}${more}${
    _tr.note ? `<p class="mini ci-note" role="status">${escapeHtml(_tr.note)}</p>` : ""}`;
}
function trPaint(key) {
  document.querySelectorAll(".tr-card").forEach((el) => {
    if (el.dataset.trKey !== key) return;
    el.innerHTML = trBodyHTML(_tr.v);
    el.hidden = !trShown(_tr.v);
  });
}
function trFetch(key) {
  _tr.at = Date.now();
  fetch(`/api/trivia/${key}`, { credentials: "same-origin", cache: "no-store" })
    .then((r) => (r.ok ? r.json() : null)).catch(() => null)
    .then((v) => { if (v && _tr.key === key) { _tr.v = v; trPaint(key); } });
}
// On to the next question: the one the answer brought back, while the break lasts (once play is back on it waits for
// the next break, which asks it again), the result put away and the reader's card read afresh.
function trAdvance(key) {
  clearTimeout(_tr.timer);
  if (_tr.key !== key) return;
  if (_tr.v && _tr.next && _tr.stop) _tr.v.open = _tr.next;
  else if (_tr.v && _tr.result && _tr.v.open && _tr.v.open.qkey === _tr.result.qkey) _tr.v.open = null;
  _tr.result = null;
  _tr.next = null;
  trPaint(key);
  trFetch(key);
}
if (typeof window !== "undefined" && !window._trBound) {
  window._trBound = true;
  document.addEventListener("click", async (e) => {
    const b = e.target.closest && e.target.closest("[data-tr-pick], [data-tr-join], [data-tr-next]");
    const card = b && b.closest(".tr-card");
    if (!card) return;
    if (b.dataset.trJoin) { switchView("signup"); return; }
    const key = card.dataset.trKey;
    if (b.dataset.trNext) { trAdvance(key); return; }
    card.querySelectorAll("[data-tr-pick]").forEach((x) => { x.disabled = true; });
    try {
      const r = await fetch(`/api/trivia/${key}`, { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ qkey: b.dataset.trQ, pick: Number(b.dataset.trPick) }) });
      const out = await r.json().catch(() => ({}));
      if (r.ok && _tr.key === key && _tr.v) {
        _tr.result = out;
        _tr.next = out.next || null;
        if (out.score) _tr.v.score = out.score;
        _tr.note = "";
        clearTimeout(_tr.timer);
        _tr.timer = setTimeout(() => trAdvance(key), TR_NEXT_MS);
        if (typeof buzz === "function") buzz("tap");
      } else _tr.note = out.error || "That didn’t go through — try again.";
    } catch (err) { _tr.note = "That didn’t go through — try again."; }
    trPaint(key);
  });
}
function ciBodyHTML(v) {
  const head = `<div class="pbp-rail-head">Call it <span class="mini">free · how does the next one end?</span></div>`;
  if (!v) return `${head}<p class="rail-quiet">Opening the next call…</p>`;
  const L = v.last;
  const last = !L ? "" : `<p class="ci-last${L.right === true ? " is-right" : L.right === false ? " is-wrong" : ""}">Last call: ${
    escapeHtml(CI_WORD[L.call] || L.call)} — ${L.right === true ? "right" : L.right === false
    ? `it was ${escapeHtml(CI_WORD[L.result] || L.result)}` : "no result, it doesn’t count"}</p>`;
  let body;
  if (!v.open) body = `<p class="rail-quiet">Locked — the next call opens when this one ends.</p>`;
  else if (!v.signed_in) {
    body = `<p class="ci-q">${escapeHtml(v.open.prompt)}</p>
      <button type="button" class="ci-pick ci-join" data-ci-join="1">Make a free account to play</button>`;
  } else {
    body = `<p class="ci-q">${escapeHtml(v.open.prompt)}</p><div class="ci-choices" role="group" aria-label="Your call">${
      v.open.choices.map(([k, label]) => `<button type="button" class="ci-pick${v.mine === k ? " is-mine" : ""}"
        data-ci-call="${escapeAttr(k)}" data-ci-unit="${escapeAttr(v.open.unit)}" aria-pressed="${v.mine === k}">${
        escapeHtml(label)}</button>`).join("")}</div>`;
  }
  const g = v.game || {};
  const meta = [g.total ? `${g.right} of ${g.total} right this game` : "", v.streak ? `${v.streak} in a row` : "",
    v.best > 1 ? `best ${v.best}` : ""].filter(Boolean);
  const board = (v.board || []).length ? `<p class="mini ci-sub">Best in this game</p><ol class="ci-board">${v.board.map((r) =>
    `<li><b>${escapeHtml(r.handle)}</b> ${r.right} of ${r.total}</li>`).join("")}</ol>` : "";
  // FIVE IN A ROW, AND EVERY FIVE AFTER: a card to share (the ideas list's "Called it").
  const share = v.streak >= 5 && v.streak % 5 === 0 ? `<button type="button" class="ci-share"
    data-ci-share="${escapeAttr(`I called ${v.streak} in a row on Qellys Book’s Call it.`)}">${escapeHtml(`${v.streak} in a row — share it`)}</button>` : "";
  return `${head}${last}${body}${_ci.note ? `<p class="mini ci-note" role="status">${escapeHtml(_ci.note)}</p>` : ""}${
    meta.length ? `<p class="mini ci-meta">${escapeHtml(meta.join(" · "))}</p>` : ""}${share}${board}${ciLadderHTML(v)}`;
}
/* THE LADDERS (engine/callit ladder): the best callers across every game,
   this week (the last seven days) and this season, ten graded calls to stand
   on one. The tab is remembered for the visit. */
function ciLadderHTML(v) {
  const span = _ci.span === "season" ? "season" : "week";
  const rows = (v && v[span]) || [];
  if (!((v && v.week) || []).length && !((v && v.season) || []).length) return "";
  return `<div class="ci-ladder"><div class="ci-ladder-tabs" role="tablist">${["week", "season"].map((s) =>
    `<button type="button" role="tab" class="ci-ladder-tab${s === span ? " on" : ""}" aria-selected="${s === span}"
      data-ci-span="${s}">${s === "week" ? "This week" : "Season"}</button>`).join("")}</div>${rows.length
    ? `<ol class="ci-board">${rows.map((r) => `<li><b>${escapeHtml(r.handle)}</b> ${r.right} of ${r.total}</li>`).join("")}</ol>`
    : `<p class="mini rail-quiet">Nobody has ten graded calls ${span === "week" ? "this week" : "this season"} yet.</p>`}</div>`;
}
function ciPaint(key) {
  document.querySelectorAll(".ci-card").forEach((el) => {
    if (el.dataset.ciKey === key) el.innerHTML = ciBodyHTML(_ci.v);
  });
}
function ciFetch(key) {
  _ci.at = Date.now();
  fetch(`/api/callit/${key}`, { credentials: "same-origin", cache: "no-store" })
    .then((r) => (r.ok ? r.json() : null)).catch(() => null)
    .then((v) => { if (v && _ci.key === key) { _ci.v = v; ciPaint(key); } });
}
if (typeof window !== "undefined" && !window._ciBound) {
  window._ciBound = true;
  document.addEventListener("click", async (e) => {
    const b = e.target.closest && e.target.closest("[data-ci-call], [data-ci-join], [data-ci-span], [data-ci-share]");
    const card = b && b.closest(".ci-card");
    if (!card) return;
    if (b.dataset.ciJoin) { switchView("signup"); return; }
    if (b.dataset.ciSpan) { _ci.span = b.dataset.ciSpan; ciPaint(card.dataset.ciKey); return; }
    if (b.dataset.ciShare) {
      const text = `${b.dataset.ciShare} ${location.origin}/#live`;
      try {
        if (navigator.share) await navigator.share({ title: "Qellys Book", text });
        else { await navigator.clipboard.writeText(text); b.textContent = "Copied"; }
      } catch (err) { /* the reader closed the sheet */ }
      return;
    }
    const key = card.dataset.ciKey;
    if (_ci.v && _ci.key === key) { _ci.v.mine = b.dataset.ciCall; _ci.note = ""; ciPaint(key); }
    try {
      const r = await fetch(`/api/callit/${key}`, { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ unit: b.dataset.ciUnit, call: b.dataset.ciCall }) });
      if (!r.ok) _ci.note = ((await r.json().catch(() => ({}))).error) || "That didn’t go through — try again.";
      else if (typeof buzz === "function") buzz("tap");
    } catch (err) { _ci.note = "That didn’t go through — try again."; }
    ciFetch(key);
  });
}

const WP_W = 320, WP_H = 110;
/* OURS WHERE THE FEED GIVES NONE (step AAZ, 21 November 2026; Ethan: "make sure everything is matching ...
   everything's laid out the same visually"). The line through the game is the feed's chance after each
   play, in football and basketball; ESPN gives none in hockey, so a hockey game had only our number now, as
   two bars, where every other sport had this line. The live build gives each hockey play our own chance
   after it (engine/livewp play_chances, `our_wp`: the score and the clock against the league's scoring
   rate, the bars' own number), and the line is drawn from it, saying it is ours; the bars then stand down,
   as they would say the same number twice (`pbpWinIsOurs`). */
function pbpWinRows(d, league) {
  const all = league === "mlb" ? (d.events || []).filter((e) => e && e.kind === "atbat") : (d.plays || []);
  const fed = all.filter((r) => r && typeof r.wp === "number");
  if (fed.length >= 4 || league === "mlb") return { rows: fed, ours: false };
  const mine = all.filter((r) => r && typeof r.our_wp === "number").map((r) => ({ ...r, wp: r.our_wp }));
  if (mine.length < 4) return { rows: fed, ours: false };
  // The feed's plays can trail the scoreboard by a play or two (a goal on the board before it is in the
  // list): while the game is on, the line ends on the scoreboard's own reading, the bars' number, so "now"
  // is never older than the score above it.
  const lv = d.live || {}, wp = lv.win_prob || {};
  if (lv.state === "live" && typeof wp.home_win_prob === "number") {
    const now = Math.round(1000 * wp.home_win_prob) / 10;
    mine.push({ wp: now, at: d.generated_at || (mine[mine.length - 1] || {}).at, live_now: true });
  }
  return { rows: mine, ours: true };
}
function pbpWinIsOurs(d, league) {
  return pbpWinRows(d, league).ours;
}
function pbpWinChartHTML(d, league, boardGame) {
  const { rows, ours } = pbpWinRows(d, league);
  if (rows.length < 4) return "";
  const W = WP_W, H = WP_H, n = rows.length;
  // When each play happened (ESPN's own stamp), so the room's vote can be
  // laid along the same plays (pbpRoomLine); left off if any play lacks it.
  const ats = rows.map((r) => Math.round(Date.parse(r.at || "") / 1000));
  const timed = ats.every((t) => t > 0);
  const x = (i) => ((i / (n - 1)) * W).toFixed(1);
  const y = (wp) => (H - (Math.max(0, Math.min(100, wp)) / 100) * H).toFixed(1);
  const last = rows[n - 1].wp;
  // A small school by its letters, never its "espn:131649" key.
  const hm = d.home_abbr || d.home || "", aw = d.away_abbr || d.away || "", lead = last >= 50 ? hm : aw;
  // Never "100% now": 41 seconds from the end of a game that was still on, the card said it (29 December 2026).
  // Past 99.5 it is ">99%", as a bet's own row has it; after the end the card says who won.
  const lv = d.live || {}, gap = Number(lv.home_score) - Number(lv.away_score), pct = (p) => (p >= 99.5 ? ">99" : p < 0.5 ? "<1" : Math.round(p));
  const says = lv.state !== "final" ? `${lead} ${pct(last >= 50 ? last : 100 - last)}% now` : gap ? `${gap > 0 ? hm : aw} won` : "";
  const swings = rows.map((r, i) => [r, i]).filter(([r]) => Math.abs(Number(r.wpa) || 0) >= 15).slice(-8);
  const mkt = typeof pbpMarketHome === "function" ? pbpMarketHome(boardGame) : null;
  return `<div class="card pbp-wpcard"${ours ? " data-wp-ours" : ""}>
    <div class="pbp-rail-head">Win chance <span class="mini">${escapeHtml(says)}</span></div>
    <svg class="pbp-wp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img"
      aria-label="${escapeAttr(`${hm || "Home"} win chance across the game, ${lv.state === "final" ? says || "final" : `${pct(last)}% now`}`)}"${timed
        ? ` data-ats="${ats.join(",")}" data-wps="${rows.map((r) => Math.round(r.wp)).join(",")}"
      data-home="${escapeAttr(hm)}" data-away="${escapeAttr(aw)}"` : ""}>
      <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" class="pbp-wp-mid"/>
      <polyline class="pbp-wp-line" fill="none" points="${rows.map((r, i) => `${x(i)},${y(r.wp)}`).join(" ")}"/>
      ${swings.map(([r, i]) => `<circle class="pbp-wp-dot" cx="${x(i)}" cy="${y(r.wp)}" r="3"/>`).join("")}
      ${timed ? `<polyline class="pbp-wp-room" fill="none" points=""/>` : ""}
      ${mkt != null ? `<line class="pbp-wp-mkt" x1="0" y1="${y(mkt * 100)}" x2="${W}" y2="${y(mkt * 100)}"/>` : ""}
    </svg>
    <div class="pbp-wp-key"><span>Above the line: ${escapeHtml(hm || "home")}</span>${timed
      ? `<span class="pbp-wp-roomkey" hidden>Dashed: the room’s vote</span>` : ""}<span>Below: ${escapeHtml(aw || "away")}</span></div>
    ${mkt != null ? `<p class="mini pbp-wp-mktkey">Dotted: the market at the start, ${escapeHtml(hm || "home")} ${Math.round(mkt * 100)}%
      (the two moneylines, margin out).</p>` : ""}
    ${timed ? `<p class="mini pbp-wp-says" hidden></p>` : ""}
    ${ours ? `<p class="mini" style="opacity:.6">Ours, from the score and the clock — not a price, and nothing is
      staked on it.</p>` : ""}
  </div>`;
}

/* THE ROOM AGAINST THE MATH (the ideas list, 2026-10-28): the game chat's
   who-wins vote through the game, dashed on the win-chance chart, and one
   sentence where the two were furthest apart — "the room had CIN at 30%
   when the math had them at 70%". Aggregates only, as the vote bar is;
   only marks with ten votes behind them, and a gap of fifteen points.
   The chat hands over its marks (js/chat.js chatVotePath, [at, home,
   away]); a mark before the first play is the split at kickoff. */
const ROOM_LINE_MIN_VOTES = 10, ROOM_LINE_GAP = 15;
function pbpRoomLine() {
  const svg = document.querySelector(".pbp-wpcard .pbp-wp[data-ats]");
  if (!svg) return;
  const card = svg.closest(".pbp-wpcard");
  const line = svg.querySelector(".pbp-wp-room");
  const key = card.querySelector(".pbp-wp-roomkey"), says = card.querySelector(".pbp-wp-says");
  const ats = svg.dataset.ats.split(",").map(Number), wps = svg.dataset.wps.split(",").map(Number);
  const n = ats.length;
  const marks = (typeof chatVotePath === "function" ? chatVotePath() : [])
    .filter((m) => m[1] + m[2] >= ROOM_LINE_MIN_VOTES);
  const before = marks.filter((m) => m[0] < ats[0]).pop();
  const path = (before ? [[ats[0], before[1], before[2]]] : []).concat(marks.filter((m) => m[0] >= ats[0]));
  if (path.length < 2 || n < 4) {
    line.setAttribute("points", "");
    key.hidden = says.hidden = true;
    return;
  }
  // The play a moment falls at, between the two plays either side of it.
  const at = (t) => {
    if (t >= ats[n - 1]) return n - 1;
    let i = 1;
    while (i < n - 1 && ats[i] < t) i++;
    const a = ats[i - 1], b = ats[i];
    return i - 1 + (b > a ? Math.min(1, Math.max(0, (t - a) / (b - a))) : 0);
  };
  const pts = path.map(([t, h, a]) => [at(t), (100 * h) / (h + a)]);
  line.setAttribute("points", pts.map(([i, p]) =>
    `${((i / (n - 1)) * WP_W).toFixed(1)},${(WP_H - (p / 100) * WP_H).toFixed(1)}`).join(" "));
  key.hidden = false;
  let best = null;
  for (const [i, room] of pts) {
    const math = wps[Math.max(0, Math.min(n - 1, Math.round(i)))];
    if (!best || Math.abs(room - math) > best.gap) best = { gap: Math.abs(room - math), room, math };
  }
  if (best.gap < ROOM_LINE_GAP) { says.hidden = true; return; }
  // Said of the side the math favoured at that moment.
  const home = best.math >= 50;
  const pct = (v) => Math.round(home ? v : 100 - v);
  says.textContent = `The room had ${home ? svg.dataset.home : svg.dataset.away} at ${pct(best.room)}% `
    + `when the math had them at ${pct(best.math)}%.`;
  says.hidden = false;
}

/* A PLAYER'S BIRTHDAY ON HIS GAME (Ethan, 2026-10-25, on Real: "It shows
   players' birthdays and stuff like that"). Off the published rosters by
   the box (engine/rosters.attach_birthdays), never guessed; absent when
   nobody on either side was born on the day. */
function pbpBirthdaysHTML(d) {
  const b = (d && d.birthdays) || [];
  if (!b.length) return "";
  return `<p class="pbp-bday"><span aria-hidden="true">🎂</span> ${b.slice(0, 3).map((x) =>
    `<b>${escapeHtml(x.player)}</b> (${escapeHtml(x.team)}) turns ${Number(x.age)}`).join(" · ")} today</p>`;
}

/* LIVE INJURIES (Ethan, 2026-10-25, on Real: "It has live injuries"): a
   status that came onto ESPN's injury list for this game after the box
   first looked at it (livescore_build._injuries_since) — a man who went
   down, or whose status changed — and when. The full lists stay on the
   Injuries tab. */
function pbpNewInjuriesHTML(d) {
  const rows = ((d && d.injuries_live) || []).filter((r) => r && r.seen).slice(-3).reverse();
  if (!rows.length) return "";
  return `<p class="pbp-inj-new"><span class="pbp-inj-tag">Injury</span> ${rows.map((r) =>
    `<b>${escapeHtml(r.player)}</b> (${escapeHtml(r.team)}) — ${escapeHtml(r.status)}${r.detail ? `, ${escapeHtml(r.detail)}` : ""}${
      pbpTime(r.seen) ? ` · ${escapeHtml(pbpTime(r.seen))}` : ""}`).join(" · ")}</p>`;
}

function pbpInjuriesHTML(d, league) {
  const rows = pbpInjuryRows((((_injBoard || {}).sports) || {})[league], league, d);
  if (!rows.length) return `<p class="rail-quiet">No designations listed for either club on the injury board.</p>`;
  return `<div class="inj-list">${rows.map((r) => injRow(r, true)).join("")}</div>`;
}

function pbpTabsHTML(active, tabs) {
  return `<div class="pbp-tabs">${(tabs || GP_TABS).map(([k, label]) =>
    `<button type="button" class="pbp-tab${k === active ? " active" : ""}" data-pbp-tab="${k}">${label}</button>`).join("")}</div>`;
}

/* Where Back goes from the play-by-play, and what it says. The game
   page only when there is still a game to go back to. */
function pbpBack() {
  const from = state.pbpFrom;
  if (from === "recommended") return { view: "recommended", label: "← Back to the board" };
  if (from === "game" && state.gameId) return { view: "game", label: "← Back to the game" };
  // A game opened off a team's schedule goes back to that team's page.
  if (from === "team" && _teamState && _teamState.team) {
    return { view: "team", label: `← Back to the ${teamNameIn(_teamState.sport, _teamState.team)}` };
  }
  return { view: "live", label: "← Back to Live" };
}

function pbpStripHTML(league, games, current) {
  if (!games.length) return "";
  const chip = (g) => {
    const lv = g.live || {}, hid = spoiledG(league, g);
    const id = String(g.event_id || g.game_pk || "");
    const on = !!id && id === current;
    const door = !!id && (lv.state === "live" || lv.state === "final");
    /* A GAME NOT UNDER WAY OPENS ITS GAME PAGE (Ethan, 2026-09-24,
       circling the 3:10 and 6:05 chips: "I should be able to click on
       the games up here as well and it takes us to the normal game
       page"). There is no play-by-play before first pitch, so the chip
       was disabled; it now opens the board's game when the board has it. */
    const bg = !door && state.sport === league && state.data
      ? ((state.data.games || []).find((x) => x.home === g.home && x.away === g.away) || null) : null;
    // A game starting inside the hour counts down to it ("in 12:34"), ticked
    // by the page's one timer (pbpCountStart); later ones say the time.
    const start = Date.parse(lv.start_time || ""), left = start - Date.now();
    const head = lv.state === "live" ? `<span class="lb-live">${icon("dot", 8)} LIVE</span>`
      : lv.state === "final" ? `<span class="pbp-chip-final">FINAL</span>`
      : left > 0 && left <= PBP_COUNT_MS ? `<span class="pbp-chip-time" data-pbp-count="${start}" data-pbp-pre="in "
          data-pbp-done="Starting">in ${pbpCountdown(left)}</span>`
      : `<span class="pbp-chip-time">${escapeHtml(pbpTime(lv.start_time) || "TBD")}</span>`;
    // A school below Division I by its own abbreviation, never its
    // "espn:<id>" key (livescores.parse, 2026-11-14); the mark keys on the code.
    const row = (abbr, score, label) => `<span class="pbp-chip-row">${teamMarkIn(league, abbr, 16)}<em>${
      escapeHtml(label || abbr || "")}</em><b>${score != null ? score : ""}</b></span>`;
    // No score before the game has one: the feed's 0 at 1:00 PM is not a
    // score (scoreShown, app.js).
    const sc = !hid && scoreShown(lv);
    return `<button type="button" class="pbp-chip${on ? " active" : ""}${door || bg ? " door" : ""}"${
      door ? ` data-pbp="${escapeAttr(id)}"` : bg ? ` data-pbp-game="${escapeAttr(gameId(bg))}"
      title="Open this game’s page"` : " disabled"}>
      <div class="pbp-chip-head">${head}</div>
      ${row(g.away, sc ? lv.away_score : null, g.away_abbr)}${row(g.home, sc ? lv.home_score : null, g.home_abbr)}
      <div class="pbp-chip-foot">${escapeHtml(lv.state === "live" ? liveSaid(lv)[0] : "")}</div>
    </button>`;
  };
  return `<div class="pbp-strip" role="list">${games.map(chip).join("")}</div>`;
}

/* ON A GAME PAGE THE LEAGUE ROW HOPS GAMES (Ethan, 2026-10-27, on the
   Cavaliers' page: "you should be able to click on the sport up top and
   bounce between like pages"). Another league's button opens that league's
   game in progress, the first on its strip; with none on, its latest final
   (the game in 30 seconds, and the strip's next starts); with neither, the
   Live tab on that league, which says so. Back still goes where the first
   game page was opened from, and the newest tap wins. */
let _pbpHopSeq = 0;
async function pbpHop(league) {
  const ticket = ++_pbpHopSeq;
  markSportRow(league);
  let games = [];
  try { games = await pbpStripGames(league); } catch (e) { games = []; }
  if (ticket !== _pbpHopSeq || state.view !== "pbp") return;
  const id = (g) => String(g.event_id || g.game_pk || "");
  const at = (s) => games.filter((g) => (g.live || {}).state === s && id(g));
  const pick = at("live")[0] || at("final").slice(-1)[0];
  if (pick) { openPbp(league, id(pick), state.pbpFrom); return; }
  _liveChip = league;
  _liveChipSport = state.sport;
  switchView("live");
}

/* --- the situation strip: who is up, the count, the bases, who is throwing --- */
function pbpFaces(league) {
  if (state.sport !== league || !state.data) return {};
  const out = {};
  [...(state.data.recommendations || []), ...(state.data.long_shots || []),
   ...(state.data.most_likely || [])].forEach((r) => {
    if (r && r.player && r.headshot && !out[String(r.player).toLowerCase()])
      out[String(r.player).toLowerCase()] = r.headshot;
  });
  return out;
}
function pbpFaceHTML(name, faces) {
  const src = name ? faces[String(name).toLowerCase()] : "";
  return src ? `<img class="pbp-face" src="${escapeAttr(src)}" alt="" loading="lazy">`
    : `<span class="pbp-face pbp-face-blank">${icon("user", 16)}</span>`;
}
function pbpSituationHTML(d, league, faces) {
  if (league !== "mlb") return "";
  const lv = d.live || {};
  const cur = d.current || {};
  const count = (lv.balls != null && lv.strikes != null) ? `${lv.balls}-${lv.strikes}` : "";
  const outs = lv.outs != null ? `${lv.outs} out${lv.outs === 1 ? "" : "s"}` : "";
  const half = cur.half === "T" ? "Top" : cur.half === "B" ? "Bottom" : "";
  // THE TEAM BADGES (Ethan's render, 2026-09-06): his AT BAT / PITCHING
  // panels carry the club's mark, which is the fastest way to read who is
  // hitting on a page where the two names are strangers to most readers.
  // Derived, never guessed — the batting side is whichever half it is,
  // and the pitching side is the other one. With no half known, neither
  // badge draws rather than picking one at random.
  const batTeam = cur.half === "T" ? d.away : cur.half === "B" ? d.home : "";
  const pitTeam = cur.half === "T" ? d.home : cur.half === "B" ? d.away : "";
  const badge = (abbr) => abbr
    ? `<span class="pbp-sit-badge">${teamMarkIn(league, abbr, 22)}</span>` : "";
  return `
    <div class="pbp-sit">
      <div class="pbp-sit-side">
        ${badge(batTeam)}
        ${pbpFaceHTML(cur.batter, faces)}
        <div><div class="k">AT BAT${batTeam ? ` · ${escapeHtml(batTeam)}` : ""}</div>
          <b>${escapeHtml(cur.batter || "—")}</b>
          <div class="mini">${cur.pitches != null && cur.batter ? `${cur.pitches} pitch${cur.pitches === 1 ? "" : "es"} this at-bat` : ""}</div></div>
      </div>
      <div class="pbp-sit-mid">
        ${miniDiamond(lv.bases)}
        <b class="pbp-count">${escapeHtml(count || "–")}</b>
        <div class="mini">${escapeHtml([half && cur.inning ? `${half} ${pbpOrd(cur.inning)}` : "", outs].filter(Boolean).join(" · "))}</div>
      </div>
      <div class="pbp-sit-side pbp-sit-right">
        <div><div class="k">PITCHING${pitTeam ? ` · ${escapeHtml(pitTeam)}` : ""}</div>
          <b>${escapeHtml(cur.pitcher || "—")}</b></div>
        ${pbpFaceHTML(cur.pitcher, faces)}
        ${badge(pitTeam)}
      </div>
    </div>`;
}

/* --- the rail --- */
/* The groups a sport is read in, newest first. Rows inside a football
   drive stay in order — a drive is read forwards; rows inside a period or
   a half-inning are newest first, like a feed.
   In js/detail.js since 29 November 2026 (step AIW): only the game page's
   rail draws it, and the first visit's budget needed the room. */
function pbpGroups(d) {
  const plays = d.plays || [];
  const live = d.live || {};
  if (d.league === "nfl" || d.league === "cfb") {
    // How the drive ended, in the summary's own word when it has one
    // ("Touchdown", "Punt" — espnplays._drive_result) and derived
    // otherwise: a drive head that said SCORE could not tell a touchdown
    // from a field goal.
    /* THE NEWEST PLAY ON TOP (Ethan, 2026-11-15, on the live NE @ DET rail:
       "I feel like the live right here is moving the wrong way. The most
       recent play should be at the top"). The drives were newest first but
       each drive's plays read forwards, so the play just run sat at the
       bottom of the top drive, under the ones before it. Every other
       sport's list already read newest first, inside its groups too. */
    return (d.drives || []).slice().reverse().map((dr, i) => {
      const rows = (dr.plays || []).slice().reverse();
      const n = dr.offensive_plays || rows.length;
      const tag = (i === 0 && live.state === "live" && !dr.result) ? "IN PROGRESS"
        : driveResultWord(dr) || (dr.scoring ? "SCORE" : rows.some((p) => p.turnover) ? "TURNOVER" : "");
      return {
        head: `${dr.team || "—"} drive`,
        sub: `${n} play${n === 1 ? "" : "s"}, ${dr.yards || 0} yd${dr.yards === 1 ? "" : "s"}${
          dr.elapsed && dr.elapsed !== "0:00" ? `, ${dr.elapsed}` : ""}`,
        tag: tag.toUpperCase(), rows,
      };
    });
  }
  // Baseball and basketball: group by the label the card already prints
  // (T6 / Q3), in the order the plays arrived, then show newest first.
  const label = d.league === "mlb"
    ? (p) => `${p.half || ""}${p.inning || ""}`
    : d.league === "nhl" ? (p) => hockeyPeriod(p.period)
    : d.league === "cbb" ? (p) => halfPeriod(p.period)
    : (p) => (p.period ? (p.period <= 4 ? `Q${p.period}` : `OT${p.period - 4}`) : "");
  const groups = [];
  const byKey = {};
  plays.forEach((p) => {
    const k = label(p);
    if (!byKey[k]) { byKey[k] = { head: k || "—", sub: "", tag: "", rows: [] }; groups.push(byKey[k]); }
    byKey[k].rows.push(p);
  });
  groups.forEach((g) => g.rows.reverse());
  return groups.reverse();
}

/* The open bets on THIS game, from the board's tracker — which is the
   viewed league's, so another league's page has none to show.
   This and the rest of the picks rail (pbpPropsHTML and its helpers, down to it) are in js/detail.js since
   2 December 2026: only the game page draws them (gpPicksHTML, gpRailPicksHTML), and the first visit's
   budget needed the room. */
function pbpPropRows(rows, d) {
  return (rows || []).filter((r) => r && r.game && r.game.home === d.home && r.game.away === d.away);
}

/* OUR PICKS ON THIS GAME. Ethan, 2026-09-26, the room circled on a
   Wyoming–Hawai'i page: "instead of posting live bets, we should just be
   displaying the most likely bets and edge bets that were placed on that
   game in that tab instead." The room was the tracker's open tickets as
   one flat list — "Hawai'i Moneyline · placed −125 · tracking" — with no
   word for which board a ticket came from, so it read as a live bet.

   Now it is the two boards' picks on this game under their own heads,
   the way the Live tab splits them: the Pick of the Day first when it is
   on this game, then Most Likely, then Edge. A pick the journal holds
   was placed, and carries the tracker's word (tracking, CLEARED,
   BUSTED…) and its live numbers; a board pick the journal does not hold
   says it is on the board. Matched on player, market and side (a game
   market on its market: one game carries one moneyline pick), so a
   placed pick is drawn once. */
const PBP_GAME_MARKETS = new Set(["moneyline", "spread", "total", "team_total"]);
function pbpPickKey(r) {
  const n = (s) => String(s || "").toLowerCase().trim();
  return `${n(r.player)}|${n(r.market)}|${n(r.side)}`;
}
function pbpMarketOf(r) {
  return String(r.market || r.bet_type || "").toLowerCase();
}
function pbpGameMarket(r) {
  return r.kind === "game" || PBP_GAME_MARKETS.has(pbpMarketOf(r));
}
function pbpMergePicks(placed, board) {
  const keys = new Set(placed.map(pbpPickKey));
  const markets = new Set(placed.filter(pbpGameMarket).map(pbpMarketOf));
  return [...placed.map((r) => ({ r, placed: true })),
          ...board.filter((b) => (pbpGameMarket(b) ? !markets.has(pbpMarketOf(b)) : !keys.has(pbpPickKey(b))))
            .map((r) => ({ r, placed: false }))];
}
function pbpOurPicks(d) {
  const data = state.data || {};
  const g = { home: d.home, away: d.away };
  const placed = liveTrackerRows(pbpPropRows(data.live_picks, d));
  const likelyBoard = oneBoardOn()
    ? oneBoardAllRows().filter((r) => r.game === `${d.away}@${d.home}`)
    : (data.most_likely || []).filter(showableLikelyRow).filter((r) => propInGame(r, g) && !likelyDropped(r));
  const edgeBoard = [
    ...(data.recommendations || []).filter(passesFilters).filter((r) => propInGame(r, g)),
    ...(data.game_bets || []).filter(passesGameBet).filter((b) => b.home === d.home && b.away === d.away),
  ];
  return {
    potd: liveTrackerRows(pbpPropRows(data.live_potd, d)).map((r) => ({ r, placed: true })),
    likely: pbpMergePicks(placed.filter((r) => isLikelyBook(r.category)), likelyBoard),
    edge: pbpMergePicks(placed.filter((r) => !isLikelyBook(r.category)), edgeBoard),
    // The game report's own picks on this game, tracked as the rest are (step AAS: `live_report`).
    report: liveTrackerRows(pbpPropRows(data.live_report, d)).map((r) => ({ r, placed: true })),
    // …and the Over/Under page's (8 December 2026: `live_overunder`).
    overunder: liveTrackerRows(pbpPropRows(data.live_overunder, d)).map((r) => ({ r, placed: true })),
  };
}
function pbpPickRowHTML({ r, placed }, book) {
  const word = ({ cleared: "CLEARED", busted: "BUSTED", dead: "NO CHANCES LEFT", won_pending: "WON", lost_pending: "LOST",
                  push_pending: "PUSH", final_pending: "FINAL", tracking: "tracking", upcoming: "upcoming", unmapped: "unplaced" })[r.status] || r.status;
  const tone = ["cleared", "won_pending"].includes(r.status) ? "var(--good)"
    : ["busted", "dead", "lost_pending"].includes(r.status) ? "var(--bad)" : "var(--text-mute)";
  const label = r.pick_label ? escapeHtml(r.pick_label)
    : r.lane === "td" ? `${escapeHtml(r.player)} Anytime TD`
    : trackerBetText({ ...r, market_label: r.market_label || r.market });
  const chance = r.model_prob != null ? r.model_prob : r.hit_prob;
  const sub = placed
    ? `placed ${american(r.odds)}${r.current != null ? ` · now ${escapeHtml(String(r.current))}` : ""}${
        r.live_prob != null ? ` · ${Math.round(r.live_prob * 100)}% live` : ""}${r.category === "longshot" ? " · long shot" : ""}`
    : `${r.odds != null ? american(r.odds) : ""}${chance != null ? ` · ${Math.round(chance * 100)}% our chance` : ""}${
        r.tier ? ` · ${escapeHtml(((OB_TIERS.find(([k]) => k === r.tier) || [])[1]) || r.tier)}` : ""}`.replace(/^ · /, "");
  const door = placed ? ridingAttrs(r) : book === "likely" ? likelyOpen(r) : pbpGameMarket(r) ? "" : propAttrs(r);
  return `<div class="pbp-prop-row${door ? " openable" : ""}"${door}>
      <span class="pick-id">${betMark(r, 24)}</span>
      <span class="pbp-prop-main"><b>${label}</b><span class="mini">${sub}</span></span>
      ${placed ? `<b style="color:${tone}">${escapeHtml(word)}</b>` : `<span class="mini pbp-pick-board">on the board</span>`}
    </div>`;
}
function pbpPropsHTML(d, league) {
  if (isWalled()) {
    return memberLockHTML("Our picks on this game",
      "Members see the Edge picks, the Most Likely picks, the game report’s picks, the Over/Under picks and the Pick of the Day on this game, each tracked live with its chance to cash.");
  }
  // The game report's own tickets, followed leg by leg (reportLiveSlot): every league's, whichever board is open.
  const tickets = reportLiveSlot(d, league);
  if (state.sport !== league) {
    return `<p class="rail-quiet">Our picks are kept on each league’s own board — open the ${escapeHtml(lgCode(league))} tab to see them on this game.</p>${tickets}`;
  }
  const { potd, likely, edge, report, overunder } = pbpOurPicks(d);
  const group = (list, title, book, empty) => `<div class="pbp-picks-group">
      <div class="pbp-picks-head">${title}<span class="mini">${list.length}</span></div>
      ${list.length ? list.map((x) => pbpPickRowHTML(x, book)).join("") : `<p class="rail-quiet">${empty}</p>`}</div>`;
  // The game report's picks, just above its tickets (step AAS); a game whose report posted none shows no head.
  const reportGroup = (list) => (list.length ? group(list, "Game report picks", "report", "") : "");
  // The Over/Under page's picks on this game, under the report's (none, no head).
  const ouGroup = (list) => (list.length ? group(list, "Over/Under picks", "overunder", "") : "");
  if (!potd.length && !likely.length && !edge.length) {
    return `<p class="rail-quiet">No Most Likely or edge picks on this game.</p>${reportGroup(report)}${ouGroup(overunder)}${tickets}`;
  }
  return `${potd.length ? group(potd, "Pick of the Day", "potd", "") : ""}
    ${group(likely, "Most Likely", "likely", "No Most Likely pick on this game.")}
    ${group(edge, "Edge picks", "edge", "No edge pick on this game.")}${reportGroup(report)}${ouGroup(overunder)}${tickets}`;
}

const PBP_CALL_KIND = (code) => {
  const c = String(code || "");
  if (["B", "*B", "V", "I", "P"].includes(c)) return "ball";
  if (["F", "R", "L", "T", "O"].includes(c)) return "foul";
  if (["X", "D", "E", "J", "Z", "H"].includes(c)) return "inplay";
  return "strike";
};
function pbpBaseballGroups(d) {
  const rows = (d.events && d.events.length) ? d.events
    : (d.plays || []).map((p) => ({ ...p, kind: "atbat" }));
  const groups = []; const byKey = {};
  rows.forEach((r) => {
    const k = `${r.half || ""}${r.inning || ""}`;
    if (!byKey[k]) {
      const batting = r.half === "T" ? d.away : r.half === "B" ? d.home : "";
      const head = r.inning ? `${r.half === "T" ? "Top" : r.half === "B" ? "Bottom" : ""} ${pbpOrd(r.inning)}`.trim() : "—";
      byKey[k] = { head, sub: batting ? `${batting} batting` : "", tag: "", rows: [], batting };
      groups.push(byKey[k]);
    }
    byKey[k].rows.push(r);
  });
  groups.forEach((g) => g.rows.reverse());
  return groups.reverse();
}
/* The game's chat room: the deep file's own key (js/chat.js). An old game
   (engine/gamearchive) has none, so its plays carry no thread bubble. */
const pbpRoom = (d, league) => {
  if (d && d.archive) return "";
  const id = (d && (d.event_id || d.game_pk)) || (state.pbp || {}).event;
  return id ? `${league}_${id}` : "";
};

function pbpRowHTML(r, league, batting, room) {
  const when = pbpTime(r.time);
  if (r.kind === "pitch") {
    const kind = PBP_CALL_KIND(r.code);
    const detail = [r.speed != null ? `${Number(r.speed).toFixed(0)} mph` : "", r.pitch || ""].filter(Boolean).join(" ");
    const cnt = (r.balls != null && r.strikes != null) ? ` · ${r.balls}-${r.strikes}` : "";
    return `<div class="pbp-row pitch">
      <span class="pbp-dot ${kind}"></span>
      <span class="pbp-what"><b>${escapeHtml(r.call || "Pitch")}</b>${detail ? ` · ${escapeHtml(detail)}` : ""}${cnt}
        <span class="pbp-who">${escapeHtml(r.batter || "")}</span></span>
      <span class="pbp-time">${escapeHtml(when)}</span></div>`;
  }
  const h = r.hit || null;
  const hitTxt = h ? [h.launch_speed != null ? `${Number(h.launch_speed).toFixed(1)} mph` : "",
                      h.distance != null ? `${Math.round(h.distance)} ft` : ""].filter(Boolean).join(" · ") : "";
  const rbi = r.rbi ? ` <span class="lb-rbi">${r.rbi} RBI</span>` : "";
  return `<div class="pbp-row atbat${r.scoring ? " scoring" : ""}">
    <span class="pbp-mark">${teamMarkIn(league, batting, 18)}</span>
    <span class="pbp-what"><b>${escapeHtml(r.event || "")}</b>${rbi}
      <span class="pbp-who">${escapeHtml(r.batter || "")}${hitTxt ? ` · ${escapeHtml(hitTxt)}` : ""}</span></span>
    <span class="pbp-time">${escapeHtml(when)}</span>${room ? chatPlayBadge(room, r) : ""}</div>`;
}

/* `o.plays` and `o.say`, where the sport reads a feed of its own or has its
   own words for a play (gpKit `rows`, `say`): the list beside the page is
   then the same rows, in the same words, as its Play-By-Play room. */
function pbpRailHTML(d, league, o) {
  const opt = o || {};
  const PEEK = 40;
  const mlb = league === "mlb";
  const groups = mlb ? pbpBaseballGroups(d) : pbpGroups(opt.plays ? { ...d, plays: opt.plays } : d);
  const total = groups.reduce((a, g) => a + g.rows.length, 0);
  let budget = _pbpShowAll ? Infinity : PEEK;
  const shown = [];
  for (const g of groups) {
    if (budget <= 0) break;
    const rows = g.rows.slice(0, budget);
    budget -= rows.length;
    shown.push({ ...g, rows });
  }
  const group = (g) => `
    <div class="pbp-group">
      <div class="pbp-group-head"><span><b>${escapeHtml(g.head)}</b>${
        g.sub ? ` — ${escapeHtml(g.sub)}` : ""}</span>${
        g.tag ? `<span class="pbp-tag${/TURNOVER|INTERCEPTION|FUMBLE|SAFETY/.test(g.tag) ? " turnover" : /TOUCHDOWN|FIELD GOAL|SCORE/.test(g.tag) ? " score" : g.tag === "IN PROGRESS" ? " live" : ""}">${escapeHtml(g.tag)}</span>` : ""}</div>
      ${mlb ? g.rows.map((r) => pbpRowHTML(r, league, g.batting, pbpRoom(d, league))).join("")
            : (playsHTML({ plays: g.rows, home: d.home, away: d.away, home_abbr: d.home_abbr, away_abbr: d.away_abbr, league,
                           room: pbpRoom(d, league), say: opt.say }) || `<p class="rail-quiet" style="margin:0 0 8px">No plays yet.</p>`)}
    </div>`;
  const more = total - shown.reduce((a, g) => a + g.rows.length, 0);
  return `${shown.length ? shown.map(group).join("") : `<div class="card">${panelEmpty("Nothing has happened yet.")}</div>`}
    ${more > 0 ? `<button class="btn ghost" type="button" id="pbp-more">View full play by play (${total}) →</button>` : ""}`;
}

/* THE PARK'S SCOREBOARD, LIT (Ethan, 2026-10-25, circling the blank board
   on the photograph: "for the mlb live view, we should display the live
   score where I circled … make it look good and blend it and make it look
   like it's a real mlb score board").

   THE SCREEN IS MEASURED OFF THE PHOTOGRAPH, like the wall marks and the
   bags (app.js PBP_PHOTO, PBP_BASES above): the inside of the board's white
   frame, corner by corner, read off a half-unit grid in the same 240x150
   box at twelve times zoom, then drawn back over the picture to check it
   sits on the frame. The board faces a little to the right, so its left
   edge stands taller than its right (16.6 units to 15.1).

   SO IT IS DRAWN IN PERSPECTIVE, not pasted flat on top. SVG has no
   projective transform, so the board is laid out in a flat 100x50 face
   and every piece of it rides the screen's own projective map: a point
   goes through it exactly, and each piece of text takes the map's local
   slope at its anchor — the way a painter's lettering leans with the
   wall it is painted on. Lines between two points are exact (a
   projective map keeps straight lines straight).

   WHAT IT SHOWS IS WHAT THE LIVE FEED HOLDS: both teams and their runs,
   the inning and its half, the runners on base, balls, strikes and outs,
   and a lamp beside the team at bat. A real board's hits and errors are not in our live
   state, so they are not drawn rather than drawn as zeros. Before the
   first pitch it shows the first pitch; at the end, FINAL; in a delay,
   the delay. A run that has just scored flashes once, as boards do.
   Decorative to a screen reader: the score above the photograph says
   all of this in words. */
const PBP_BOARD = [[20.3, 24.1], [52.9, 24.7], [52.9, 39.8], [21.0, 40.7]];   // TL TR BR BL
const PBP_BOARD_LED = { amber: "#FFC94A", white: "#F4F6FA", dim: "#8C95A8", off: "#262B36",
                        ball: "#3DDC84", strike: "#FF5A4E", panel: "#05070C", rule: "#FFFFFF",
                        face: "#07080C", clock: "#FFD34A", lamp: "#FF3B30", shot: "#120707" };
// The three bags on the board's face (base, x, y): second at the top.
const PBP_BOARD_BASES = [[1, 96.2, 15], [2, 91.2, 10], [3, 86.2, 15]];
let _pbpBoardLast = null;

/* The projective map from the board's flat face (0..1 by 0..1) onto the
   screen's four corners, with its slope at the point (Heckbert's square
   to quad). */
function pbpBoardMap(quad = PBP_BOARD) {
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = quad;
  const dx1 = x1 - x2, dx2 = x3 - x2, dx3 = x0 - x1 + x2 - x3;
  const dy1 = y1 - y2, dy2 = y3 - y2, dy3 = y0 - y1 + y2 - y3;
  const den = dx1 * dy2 - dx2 * dy1;
  const g = (dx3 * dy2 - dx2 * dy3) / den, h = (dx1 * dy3 - dx3 * dy1) / den;
  const a = x1 - x0 + g * x1, b = x3 - x0 + h * x3, d = y1 - y0 + g * y1, e = y3 - y0 + h * y3;
  return (u, v) => {
    const w = g * u + h * v + 1, X = (a * u + b * v + x0) / w, Y = (d * u + e * v + y0) / w;
    return { X, Y, xu: (a - X * g) / w, yu: (d - Y * g) / w, xv: (b - X * h) / w, yv: (e - Y * h) / w };
  };
}

/* A team's colour that shows on a black board: its primary, or its
   secondary when the primary is a navy or a black that would vanish. */
function pbpBoardColor(abbr, league = "mlb") {
  const table = (typeof teamsForSport === "function" && teamsForSport(league))
    || (typeof MLB_TEAMS !== "undefined" ? MLB_TEAMS : {});
  const t = (table && table[abbr]) || {};
  // A colour shows on the board's black when it stands 3:1 off it, the
  // contrast a mark needs to be seen (WCAG's for a graphic): the Bucs' and
  // the Reds' red do, the Brewers' and the Cowboys' navy do not. A team with
  // none that bright keeps its brightest past 2:1 (the Jets' green, the
  // Texans' red) before it falls to the board's grey.
  const lum = (hex) => {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ""));
    if (!m) return 0;
    const n = parseInt(m[1], 16);
    const ch = (c) => (c /= 255) <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    return 0.2126 * ch(n >> 16) + 0.7152 * ch((n >> 8) & 255) + 0.0722 * ch(n & 255);
  };
  const off = (c) => (lum(c) + 0.05) / (lum(PBP_BOARD_LED.panel) + 0.05);
  // College's table names its second colour `alt` (cfbdata.parse_teams).
  const all = [t.primary, t.secondary, t.tertiary, t.alt].filter(Boolean);
  const pick = all.find((c) => off(c) >= 3) || all.filter((c) => off(c) >= 2).sort((a, b) => off(b) - off(a))[0];
  return pick || PBP_BOARD_LED.dim;
}

/* BIG MOMENTS (Ethan, 2026-10-25: "keep adding life to the app"). A home
   run, a touchdown, a field goal, a takeaway: the play that just happened
   goes up on the board the way a stadium's board shouts it, and a home run
   or a touchdown sets off fireworks over the stands.

   Only a play that lands while the page is open counts. The board keeps
   the newest play it drew and when it drew it; the page asks again every
   five seconds and redraws at least every thirty (PBP_POLL_MS, _pbpDrawn),
   so a newer play drawn under forty seconds later is news.
   A page left and come back to does not celebrate what it missed, and a
   first drawing celebrates nothing. Every play since the last drawing is
   read, not only the newest, so a touchdown and its extra point landing
   in one pass still read TOUCHDOWN.

   ONCE UP, IT STAYS UP until the next pass (eleven seconds): the page is
   redrawn for other reasons too (the slate finishing loading, a tab
   picked), and a redraw keeps the word and runs the fireworks on from
   where they had got to (--t, the time since the play, in css/detail.css)
   rather than wiping them or starting them over. */
const PBP_MOMENT_MS = 40000, PBP_MOMENT_UP_MS = 11000;
const PBP_MOMENTS = [                    // football, the biggest first: word, the play, fireworks
  ["TOUCHDOWN", (p) => p.scoring && /touchdown/i.test(p.event || ""), true],
  ["FIELD GOAL", (p) => p.scoring && /field goal/i.test(p.event || ""), false],
  ["SAFETY", (p) => p.scoring && /safety/i.test(p.event || ""), false],
  ["INTERCEPTION", (p) => p.turnover && /interception/i.test(p.event || ""), false],
  ["FUMBLE", (p) => p.turnover && /fumble/i.test(p.event || ""), false],
];
// The sport a league plays, for the plays it reads and the moments it has.
const pbpSportOf = (league) => league === "nfl" || league === "cfb" ? "football"
  : league === "nba" || league === "wnba" || league === "cbb" ? "hoops" : league === "nhl" ? "hockey" : "baseball";
// A game clock in seconds: "5:10", "0.4", "45.2" (app.js pbpClockSecs is
// a drive's length, and reads only a plain m:ss).
function pbpGameClockSecs(c) {
  const s = String(c == null ? "" : c).trim();
  const m = /^(\d+):(\d{1,2}(?:\.\d+)?)$/.exec(s);
  if (m) return Number(m[1]) * 60 + Number(m[2]);
  return /^\d+(?:\.\d+)?$/.test(s) ? Number(s) : null;
}
/* Hockey's strength on the ice: the side on the power play and the side
   whose net is empty. The power play is the page's own when it hands one
   over (rinkcast works it out from the penalties when the feed is silent),
   else the feed's block, else the newest event's situation code (away
   goalie, away skaters, home skaters, home goalie: nhlrink.situation, a
   pulled goalie's extra man not counted as a power play). */
function pbpRinkSit(d, opt = {}) {
  const rk = (d && d.rink) || {}, s = rk.situation || {};
  const side = (abbr) => (abbr && abbr === d.home ? "home" : abbr && abbr === d.away ? "away" : "");
  const code = String(((rk.events || []).filter((r) => r && r.sc).pop() || {}).sc || "");
  let pp = opt.pp !== undefined ? opt.pp || "" : side(s.pp), en = "";
  if (/^[01][3-6][3-6][01]$/.test(code)) {
    const [ag, ask, hsk, hg] = code.split("").map(Number);
    const a = ask - (ag === 0 ? 1 : 0), h = hsk - (hg === 0 ? 1 : 0);
    if (opt.pp === undefined && s.pp === undefined) pp = h > a ? "home" : a > h ? "away" : "";
    en = ag === 0 ? "away" : hg === 0 ? "home" : "";
  }
  return { pp, en, left: opt.ppLeft != null ? pbpCountdown(opt.ppLeft * 1000) : s.left || "" };
}
function pbpMoment(d, league, prev, opt = {}) {
  const lv = (d && d.live) || {}, sport = pbpSportOf(league);
  const plays = sport === "football" ? (d.plays || []).filter((r) => r && r.kind === "football")
    : sport === "hoops" ? (d.plays || []).filter((r) => r && r.kind === "hoops")
    : sport === "hockey" ? (((d.rink || {}).events) || []).filter((r) => r && r.id != null)
    : (d.events || []).filter((r) => r && r.kind === "atbat");
  const keyOf = (r) => String((sport === "baseball" ? r.at_bat : r.id) ?? "");
  const key = plays.length ? keyOf(plays[plays.length - 1]) : "";
  const sit = sport === "hockey" ? pbpRinkSit(d, opt) : null;
  const was = prev && prev.moment;
  if (was && prev.play === key && prev.state === lv.state && Date.now() - was.at < PBP_MOMENT_UP_MS) return { ...was, sit };
  const out = { key, word: "", big: false, side: "", at: Date.now(), sit };
  if (!prev || !(Date.now() - prev.at < PBP_MOMENT_MS)) return out;
  // Every play since the last drawing (none drawn yet: every play is new).
  let fresh = [];
  if (key && prev.play != null && prev.play !== key) {
    const seen = plays.findIndex((r) => keyOf(r) === prev.play);
    fresh = seen >= 0 ? plays.slice(seen + 1) : prev.play === "" ? plays : plays.slice(-1);
  }
  const sideOf = (team) => (team && team === d.home ? "home" : team && team === d.away ? "away" : "");
  const lead = (a, h) => (a > h ? "away" : h > a ? "home" : "");
  const set = (word, big, side) => Object.assign(out, { word, big, side: side || "" });
  if (sport === "football") {
    const hit = PBP_MOMENTS.find(([, is]) => fresh.some(is));
    if (hit) set(hit[0], hit[2]);
  } else if (sport === "baseball") {
    const hr = fresh.filter((r) => r.event_type === "home_run").pop();
    if (hr) set(hr.rbi >= 4 ? "GRAND SLAM" : "HOME RUN", true, hr.half === "T" ? "away" : "home");
  } else if (sport === "hoops") {
    // A make at the horn (a field goal with a second or less left) beats a
    // three, a three a dunk, a dunk the lead changing hands, that a timeout.
    const made = fresh.filter((r) => r.shot && r.scoring && Number(r.points) >= 2);
    const horn = made.filter((r) => { const s = pbpGameClockSecs(r.clock); return s != null && s <= 1; }).pop();
    const three = made.filter((r) => Number(r.points) === 3).pop();
    const dunk = made.filter((r) => /dunk/i.test(r.event || "")).pop();
    const timeout = fresh.filter((r) => /timeout/i.test(r.event || "")).pop();
    const before = lead(prev.away, prev.home), now = lead(lv.away_score, lv.home_score);
    if (horn) set("BUZZER BEATER", true, sideOf(horn.team));
    else if (three) set("3-POINTER", false, sideOf(three.team));
    else if (dunk) set("DUNK", false, sideOf(dunk.team));
    else if (before && now && before !== now) set("LEAD CHANGE", false, now);
    else if (timeout) set("TIMEOUT", false, sideOf(timeout.team));
  } else {
    const goal = fresh.filter((r) => r.kind === "goal").pop();
    const had = prev.sit || {};
    if (goal) set("GOAL", true, sideOf(goal.team));
    else if (sit.pp && sit.pp !== had.pp) set("POWER PLAY", false, sit.pp);
    else if (sit.en && sit.en !== had.en) set("EMPTY NET", false, sit.en);
  }
  // THE FINAL HORN, seen live: every game's last moment, whatever led to it
  // (a walk-off or a buzzer-beater says so instead).
  if (!out.word && prev.state === "live" && lv.state === "final") set("FINAL", true, lead(lv.away_score, lv.home_score));
  // Fireworks burn in the colours of the side whose score went up.
  if (out.big && !out.side) out.side = lv.home_score > prev.home ? "home" : lv.away_score > prev.away ? "away" : "";
  return out;
}
// What a board remembers between drawings: the score, the state, the
// strength on the ice, the newest play and when, and a moment that is up.
function pbpBoardKeep(id, lv, moment) {
  return { id, away: lv.away_score, home: lv.home_score, state: lv.state, sit: moment.sit || null,
           play: moment.key, at: Date.now(), moment: moment.word ? moment : null };
}

/* The fireworks: bursts over the stands, rings of sparks in the board's
   gold, white and the scoring side's colour, opening one after another
   (css/detail.css runs them; reduced motion never shows them). The spots
   are each photograph's sky and upper deck, clear of its boards. */
const PBP_BOOM_MS = 5200;                // the last burst's second fade ends by then
const PBP_BOOM_SPOTS = {
  mlb: [[150, 10, 13], [100, 15, 11], [198, 17, 12], [126, 27, 9], [176, 8, 10]],
  football: [[62, 30, 12], [178, 30, 12], [120, 42, 10], [40, 12, 9], [200, 12, 9]],
};
function pbpBoomSVG(spots, color, since = 0, unit = 1, inline = false) {
  const L = PBP_BOARD_LED, f = (n) => n.toFixed(2);
  const inks = [L.amber, color || L.white, L.white];
  const bursts = spots.map(([x, y, r], i) => {
    const sparks = Array.from({ length: 16 }, (_, k) => {
      const a = (k / 16) * Math.PI * 2 + i * 0.4, c = Math.cos(a), s = Math.sin(a);
      return `<line x1="${f(c * r * .3)}" y1="${f(s * r * .3)}" x2="${f(c * r)}" y2="${f(s * r)}"/>`
        + `<circle cx="${f(c * r * 1.1)}" cy="${f(s * r * 1.1)}" r="${f(.55 * unit)}" stroke="none"/>`;
    }).join("");
    return `<g transform="translate(${x} ${y})"><g class="pbp-boom-b" stroke="${inks[i % 3]}" fill="${inks[i % 3]}"
      stroke-width="${f(.45 * unit)}" stroke-linecap="round">${sparks}</g></g>`;
  }).join("");
  return inline ? `<g class="pbp-boom" style="--t:${Math.round(since)}ms">${bursts}</g>`
    : `<svg class="pbp-boom" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true"
    style="--t:${Math.round(since)}ms">${bursts}</svg>`;
}

/* THE LAST HOUR, COUNTED DOWN. Inside an hour of the start a game counts
   to it a second at a time: its chip in the strip along the top of every
   live page ("in 12:34"), and both boards when the page is the game's own
   ("FIRST PITCH IN 12:34", "KICKOFF IN 4:05"; a game's file is written
   once it is live, so that is the rarer of the two). The number is drawn
   with the moment it counts to, and one timer for the page (pbpCountStart,
   started by renderPbpPage when there is one to run) ticks every number on
   it. At zero the page asks for the games again; from ten minutes out a
   game's own page asks every five seconds (pbpStartsSoon), so its board
   goes live without a refresh. */
const PBP_COUNT_MS = 60 * 60000;
let _pbpCountTimer = null;
function pbpCountdown(ms) {
  const s = Math.max(0, Math.ceil(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  const two = (n) => String(n).padStart(2, "0");
  return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`;
}
function pbpCountStart() {
  if (_pbpCountTimer) return;
  _pbpCountTimer = setInterval(() => {
    const els = document.querySelectorAll("[data-pbp-count]");
    if (!els.length || state.view !== "pbp") { clearInterval(_pbpCountTimer); _pbpCountTimer = null; return; }
    let rang = false;
    els.forEach((el) => {
      const left = Number(el.dataset.pbpCount) - Date.now();
      if (left > 0) { el.textContent = (el.dataset.pbpPre || "") + pbpCountdown(left); return; }
      el.removeAttribute("data-pbp-count");
      el.textContent = el.dataset.pbpDone || "";
      rang = true;
    });
    if (rang) renderPbpPage();
  }, 1000);
}
// From ten minutes before the start to an hour after it (a game that never
// starts stops being asked about).
function pbpStartsSoon(lv) {
  if (!lv || lv.state === "live" || lv.state === "final" || !lv.start_time) return false;
  const left = Date.parse(lv.start_time) - Date.now();
  return left < 10 * 60000 && left > -60 * 60000;
}

/* THE WIND OVER THE PARK (Ethan, 2026-10-25). The header says "12 mph
   blowing out"; here it is seen: streaks running over the outfield the way
   the wind runs, out toward the wall or in toward the plate, more of them
   and faster the harder it blows. Only what the feed holds is drawn:
   baseball's wind is its relation to the park, so "out" and "in" are
   drawn; a crosswind's side is not held, so it is not (the header still
   says it), nor a wind under 5 mph, nor one under a closed roof. Each
   streak runs over the outfield grass, from the back of the infield's
   dirt (y 79-95 on the photograph) over the wall (app.js PBP_PHOTO: centre
   field's at 120,58, the poles at 26,72 and 216,73), centre field first. */
const PBP_GUSTS = [
  [119, 94, 119.5, 74, 120, 52], [104, 95, 94, 76, 82, 58], [134, 95, 145, 76, 157, 58],
  [90, 100, 72, 86, 52, 74], [148, 100, 166, 86, 186, 74],
];
function pbpWindSVG(w) {
  const mph = Number((w || {}).wind_mph) || 0, dir = String((w || {}).wind_dir || "").trim().toLowerCase();
  if (!w || w.dome || mph < 5 || (dir !== "out" && dir !== "in")) return "";
  const band = mph < 10 ? "pbp-wind-light" : mph < 15 ? "pbp-wind-brisk" : "pbp-wind-strong";
  const gusts = PBP_GUSTS.slice(0, band === "pbp-wind-light" ? 3 : 5).map(([x0, y0, cx, cy, x1, y1]) => dir === "out"
    ? `<path d="M${x0} ${y0}Q${cx} ${cy} ${x1} ${y1}"/>` : `<path d="M${x1} ${y1}Q${cx} ${cy} ${x0} ${y0}"/>`).join("");
  return `<svg class="pbp-wind ${band}" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true"
    fill="none" stroke="${PBP_BOARD_LED.white}" stroke-linecap="round">${gusts}</svg>`;
}

function pbpBoardSVG(d, league = "mlb", boardGame = null) {
  if (league === "nfl" || league === "cfb") return pbpFieldBoardSVG(d, league);
  const lv = (d && d.live) || {};
  const away = String(d.away || ""), home = String(d.home || "");
  if (!away || !home) return "";
  const L = PBP_BOARD_LED, map = pbpBoardMap();
  const W = 100, H = 50;
  const f = (n) => n.toFixed(2);
  const pt = (x, y) => { const m = map(x / W, y / H); return `${f(m.X)},${f(m.Y)}`; };
  const at = (x, y, inner) => {
    const m = map(x / W, y / H);
    return `<g transform="matrix(${f(m.xu / W)} ${f(m.yu / W)} ${f(m.xv / H)} ${f(m.yv / H)} ${f(m.X)} ${f(m.Y)})">${inner}</g>`;
  };
  const line = (x1, y1, x2, y2) => {
    const [a, b] = [pt(x1, y1).split(","), pt(x2, y2).split(",")];
    return `<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${L.rule}" stroke-opacity=".12" stroke-width=".18"/>`;
  };
  const live = lv.state === "live", final = lv.state === "final";
  const per = String(lv.period || "");
  const inn = /^(top|bottom|bot|middle|mid|end)\b\D*(\d+)/i.exec(per);
  const half = inn ? inn[1].toLowerCase().slice(0, 3) : "";
  const batting = live && half === "top" ? "away" : live && half === "bot" ? "home" : "";
  // A run that scored since the last time this board was drawn flashes.
  const id = `mlb:${away}@${home}`;
  const prev = _pbpBoardLast && _pbpBoardLast.id === id ? _pbpBoardLast : null;
  const moment = pbpMoment(d, "mlb", prev);
  _pbpBoardLast = pbpBoardKeep(id, lv, moment);
  const row = (side, abbr, runs, cy) => {
    const fresh = prev && runs != null && prev[side] != null && runs !== prev[side];
    // Two digits step down a size, so a twelve keeps clear of "ARI".
    const r = runs != null && (live || final) ? String(runs) : "", rs = r.length > 1 ? 15 : 21;
    return (batting === side ? at(3.2, cy, `<path d="M-1.4 -2.2 L1.8 0 L-1.4 2.2 Z" fill="url(#pbp-mlb-gold)"/>`) : "")
      + at(6.6, cy, `<rect x="-1.2" y="-6" width="2.4" height="12" rx=".6" fill="${pbpBoardColor(abbr)}"
          filter="url(#pbp-mlb-glow)"/>`)
      + at(10.5, cy, `<text y="5.4" font-size="15.5" fill="url(#pbp-mlb-silver)" letter-spacing=".5"
          filter="url(#pbp-mlb-glow)">${escapeHtml(abbr)}</text>`)
      + (r ? at(62, cy, `<text class="pbp-lit-num${fresh ? " pbp-sb-new" : ""}" y="${f(rs * 0.35)}" font-size="${rs}"
          text-anchor="end" fill="url(#pbp-mlb-gold)" filter="url(#pbp-mlb-glow)">${escapeHtml(r)}</text>`) : "");
  };
  // The right side: the inning and the count, or what stands in for them.
  // A word is sized to its room (the column's 30 of 36 units unless told
  // otherwise), never past it.
  let side = "";
  // Lit words wear the photograph's gold or silver and glow; a dim one is
  // the board's grey.
  const word = (txt, y, max, fill, mono, cx = 82, room = 30, attrs = "") => {
    const size = Math.min(max, room / (Math.max(1, txt.length) * 0.62));
    const ink = fill === L.amber ? "url(#pbp-mlb-gold)" : fill === L.white ? "url(#pbp-mlb-silver)" : fill;
    return at(cx, y, `<text${mono ? ' class="pbp-lit-num"' : ""} font-size="${f(size)}" text-anchor="middle"
      fill="${ink}"${fill !== L.dim ? ' filter="url(#pbp-mlb-glow)"' : ""}${attrs}>${escapeHtml(txt)}</text>`);
  };
  const hold = typeof liveHoldWord === "function" ? liveHoldWord(lv) : "";
  if (moment.word) {
    // HOME RUN across the column, blinking, until the next pass redraws it.
    const [a, b] = moment.word.split(" ");
    side = `<g class="pbp-sb-moment" style="--t:${Date.now() - moment.at}ms">${b
      ? word(a, 19.5, 14, L.amber, true, 82, 34) + word(b, 37, 14, L.amber, true, 82, 34)
      : word(a, 28.5, 14, L.amber, true, 82, 34)}</g>`;
  } else if (live && hold) {
    // "Delayed — Rain": the state, and under it why.
    const [what, why] = hold.split(/\s[\u2014-]\s/);
    side = word(what.toUpperCase(), why ? 24 : 28, 8, L.amber) + (why ? word(why.toUpperCase(), 33.5, 6.4, L.dim) : "");
  } else if (live && inn) {
    // The inning on the left of the column (x 64-82), the runners on its
    // right, the count under both.
    const n = inn[2], two = n.length > 1;
    side = half === "top" || half === "bot"
      ? at(two ? 67.3 : 67.8, 13, `<path d="${half === "top" ? "M-3 2.2 L0 -2.6 L3 2.2 Z" : "M-3 -2.2 L0 2.6 L3 -2.2 Z"}"
          fill="url(#pbp-mlb-gold)"${two ? ' transform="scale(.8)"' : ""}/>`) + at(two ? 76 : 75.6, 13, `<text class="pbp-lit-num"
            y="${two ? 3.5 : 5.1}" font-size="${two ? 10 : 14.5}" text-anchor="middle" fill="url(#pbp-mlb-gold)"
            filter="url(#pbp-mlb-glow)">${escapeHtml(n)}</text>`)
      : word(half === "mid" ? "MID" : "END", 9.6, 6.4, L.dim, false, 74.5, 15)
        + word(n, 22.4, 12, L.amber, true, 74.5, 15);
    // THE RUNNERS (Ethan, 2026-10-25: "next to the score we added on the
    // board, should also show the batters on base"), the way a board and
    // a broadcast draw them: three bags, second at the top, first on the
    // right, lit where `live.bases` has a runner. The same base numbers
    // the photograph's own bag markers read (app.js pbpBasesSVG).
    const on = new Set(lv.bases || []);
    side += PBP_BOARD_BASES.map(([bag, x, y]) => at(x, y, `<rect x="-2.2" y="-2.2" width="4.4" height="4.4"
        transform="rotate(45)" fill="${on.has(bag) ? L.amber : L.off}"${
        on.has(bag) ? ' filter="url(#pbp-mlb-glow)"' : ""}/>`)).join("");
    const lamps = (label, cy, lit, of, color) => at(69, cy, `<text y="2.3" font-size="6.4" text-anchor="middle"
        fill="${L.dim}">${label}</text>`) + Array.from({ length: of }, (_, i) => at(75 + i * 6.5, cy,
        `<circle r="2.2" fill="${i < (lit || 0) ? color : L.off}"/>`)).join("");
    side += `<g filter="url(#pbp-mlb-glow)">${lamps("B", 30, lv.balls, 3, L.ball) + lamps("S", 37.5, lv.strikes, 2, L.strike)
      + lamps("O", 45, lv.outs, 2, L.strike)}</g>`;
  } else if (final) {
    side = word("FINAL", 28.5, 11, L.white);
  } else if (!live && lv.start_time && typeof tzTime === "function") {
    const start = Date.parse(lv.start_time), left = start - Date.now();
    if (left > 0 && left <= PBP_COUNT_MS) {
      side = word("FIRST", 12.5, 6, L.dim) + word("PITCH IN", 19, 6, L.dim) + word(pbpCountdown(left), 32, 11,
        L.amber, true, 82, 30, ` data-pbp-count="${start}" data-pbp-done="NOW"`);
    } else {
      // "7:10 PM": the time lit, its half of the day small under it.
      const [clock, ampm] = String(tzTime(lv.start_time)).split(/\s+/);
      side = word("FIRST", 12.5, 6, L.dim) + word("PITCH", 19, 6, L.dim) + word(clock || "", 31.5, 11, L.amber, true)
        + (ampm ? word(ampm.toUpperCase(), 40.5, 6, L.dim) : "");
    }
  }
  return `<svg class="pbp-board" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    <defs>${pbpLitDefs("pbp-mlb", 0.75, 0.12)}<linearGradient id="pbp-sb-sheen" x1="0" y1="0" x2=".35" y2="1">
      <stop offset="0" stop-color="${L.rule}" stop-opacity=".07"/><stop offset=".5" stop-color="${L.rule}" stop-opacity="0"/>
    </linearGradient></defs>
    <polygon points="${PBP_BOARD.map(([x, y]) => `${x},${y}`).join(" ")}" fill="${L.panel}" fill-opacity=".9"/>
    <polygon points="${PBP_BOARD.map(([x, y]) => `${x},${y}`).join(" ")}" fill="url(#pbp-sb-sheen)"/>
    ${line(3, 25, 61, 25)}${line(64, 4, 64, 46)}
    ${row("away", away, lv.away_score, 13.5)}${row("home", home, lv.home_score, 36.5)}
    ${side}
  </svg>${pbpWindSVG((boardGame || {}).weather)}${moment.big && Date.now() - moment.at < PBP_BOOM_MS
    ? pbpBoomSVG(PBP_BOOM_SPOTS.mlb, pbpBoardColor(moment.side === "away" ? away : home), Date.now() - moment.at) : ""}${
    pbpMomentBannerHTML(d, "mlb")}`;
}

/* THE FOOTBALL FIELD'S BOARD, LIT (Ethan, 2026-10-25: "keep going with any
   more ideas like that" — after the ballpark's scoreboard).

   THE CENTRE-HUNG BOARD over the field photographs (all four: the pro and
   college fields, either side on offence) has a main screen carrying our
   crown and wordmark, and a framed screen on each side. A real stadium's
   centre-hung board puts the teams on its side screens, so ours does: the
   away team on the left, the home team on the right, each with a stripe
   of its colour, its score, and a football under the side that has the
   ball. The crown stays; the wordmark under it becomes the game: the
   quarter and the clock and the down ("Q3 4:12 · 3RD & 8"), HALFTIME,
   FINAL, or the kickoff before it.

   What it shows is what the live state holds, and a score that has just
   changed flashes, as on the ballpark's board. How it is drawn into the
   photograph is the note under this one. */
/* PART OF THE BOARD, NOT ON IT (Ethan, 2026-10-25, their phone's screenshot:
   "it looks ugly ... It looks like you place stickers or something on top
   of it ... Make sure it looks real and blended in"). Two things made the
   first draft a sticker. Its panels were cards of our own (a grey border,
   rounded corners, a code font's digits) laid over the photograph's
   screens; and on their phone the picture's box came out 1.5:1, where every
   drawing kept the picture's 1.6:1 and slid off it (all of them now cover
   and sit on the bottom, as the photograph does: preserveAspectRatio
   "xMidYMax slice", css/styles.css .pbp-photo says the same).

   So the screens here are the photograph's own. Its gold frames stay; only
   the face inside each is painted, in that face's own black (sampled off
   each of the four renders), its edge feathered into the picture. On it,
   the board's own lettering: the team in the wordmark's silver, the score
   in the logo's gold, both glowing as the logo does. The wordmark's line
   on the main screen becomes the game in the wordmark's own hand.

   THE FOUR RENDERS AGREE on the frames to a pixel or two (the side
   screens' gold lines at 85.6-98.7 and 140.4-153.8, 13.1 to 26.6 down)
   and on the wordmark (107.6-132.0 x 22.3-25.3 between them). The faces
   painted sit half a unit inside the lines; the logo they cover is
   88.1-96.0 x 15.6-23.1. Which render is up is pbpFieldHTML's
   choice: the newest play's team, else the possession. */
const PBP_FIELD_BOARD = {
  away: [86.3, 13.8, 98, 26],            // a side screen's face: x0 y0 x1 y1
  home: [141.1, 13.8, 153.1, 26],
  line: [107, 21.7, 132.6, 25.9],        // the wordmark's line, with a margin
};
// Each render's screens' own black: the side faces, the main face.
const PBP_FIELD_FACES = {
  "nfl-home": ["#07090E", "#080A0E"], "nfl-away": ["#08080D", "#0C0D11"],
  "cfb-home": ["#04080D", "#08090D"], "cfb-away": ["#04060A", "#07080D"],
};
// The boards' lit lettering, in the photographs' own colours: the logo's
// gold, the wordmark's silver, the glow both have, a painted face's edge.
// The filters work in sRGB: in the default linear space, at eight bits, a
// face as dark as (8, 10, 14) comes back (13, 13, 13), a grey box on the
// screen it was painted to match.
function pbpLitDefs(id = "pbp-lit", glow = 0.28, soft = 0.2) {
  return `<linearGradient id="${id}-gold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF3C8"/>
      <stop offset=".52" stop-color="#F3C24E"/><stop offset="1" stop-color="#BD8428"/></linearGradient>
    <linearGradient id="${id}-silver" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/>
      <stop offset="1" stop-color="#C3C8D0"/></linearGradient>
    <filter id="${id}-glow" x="-25%" y="-45%" width="150%" height="190%" color-interpolation-filters="sRGB">
      <feGaussianBlur in="SourceGraphic" stdDeviation="${glow}" result="b"/>
      <feComponentTransfer in="b" result="g"><feFuncA type="linear" slope=".6"/></feComponentTransfer>
      <feMerge><feMergeNode in="g"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="${id}-soft" x="-10%" y="-25%" width="120%" height="150%" color-interpolation-filters="sRGB">
      <feGaussianBlur stdDeviation="${soft}"/></filter>`;
}

function pbpFieldBoardSVG(d, league) {
  const lv = (d && d.live) || {};
  const away = String(d.away || ""), home = String(d.home || "");
  if (!away || !home) return "";
  const L = PBP_BOARD_LED, f = (n) => n.toFixed(2);
  const live = lv.state === "live", final = lv.state === "final";
  const id = `${league}:${away}@${home}`;
  const prev = _pbpBoardLast && _pbpBoardLast.id === id ? _pbpBoardLast : null;
  const moment = pbpMoment(d, league, prev);
  _pbpBoardLast = pbpBoardKeep(id, lv, moment);
  const hold = live && typeof liveHoldWord === "function" ? liveHoldWord(lv) : "";
  const last = (d.plays || []).filter((r) => r && r.kind === "football").pop();
  const who = (last && last.team) || lv.possession || "";
  const [faceInk, mainInk] = PBP_FIELD_FACES[`${league === "cfb" ? "cfb" : "nfl"}-${who && who === away ? "away" : "home"}`];
  const screen = (side, abbr, pts) => {
    const [x0, y0, x1, y1] = PBP_FIELD_BOARD[side], cx = (x0 + x1) / 2;
    const fresh = prev && pts != null && prev[side] != null && pts !== prev[side];
    const ball = live && !hold && lv.possession && lv.possession === abbr;     // no one has it at the half
    const s = pts != null && (live || final) ? String(pts) : "";
    return `<rect x="${x0}" y="${y0}" width="${f(x1 - x0)}" height="${f(y1 - y0)}" fill="${faceInk}" filter="url(#pbp-lit-soft)"/>
      <text class="pbp-lit-name" x="${f(cx)}" y="${f(y0 + 3.6)}" font-size="2.7" text-anchor="middle" letter-spacing=".3"
        fill="url(#pbp-lit-silver)" filter="url(#pbp-lit-glow)">${escapeHtml(abbr)}</text>
      <rect x="${f(cx - 2.6)}" y="${f(y0 + 4.5)}" width="5.2" height=".32" rx=".16" fill="${pbpBoardColor(abbr, league)}"
        filter="url(#pbp-lit-glow)"/>${s ? `
      <text class="pbp-lit-num${fresh ? " pbp-sb-new" : ""}" x="${f(cx)}" y="${f(y0 + 10.5)}"
        font-size="${s.length > 2 ? 5 : 6.6}" text-anchor="middle" fill="url(#pbp-lit-gold)" filter="url(#pbp-lit-glow)">${
        escapeHtml(s)}</text>` : ""}${ball ? `
      <g class="pbp-sb-ball" transform="translate(${f(cx)} ${f(y1 - .7)})" filter="url(#pbp-lit-glow)"><ellipse rx="1" ry=".55"
        fill="url(#pbp-lit-gold)"/><path d="M-.45 0H.45M-.22 -.2V.2M0 -.2V.2M.22 -.2V.2" stroke="${faceInk}" stroke-width=".13"/></g>` : ""}`;
  };
  // The main screen's line: what the game is doing now.
  const per = String(lv.period || "");
  let msg = "", count = "";
  if (moment.word) {
    msg = moment.word;
  } else if (hold) {
    // "Halftime", "Delayed", "End of 3rd" (ESPN's "End of 3rd Quarter", shortened).
    msg = hold.split(/\s[\u2014-]\s/)[0].replace(/\s+quarter$/i, "").toUpperCase();
  } else if (live) {
    const q = /^Q(\d+)$/.exec(per), n = q ? +q[1] : 0;
    const quarter = n > 4 ? (n === 5 ? "OT" : `${n - 4}OT`) : per;
    const down = String(lv.detail || "").split(/\s+at\s+/i)[0].toUpperCase();
    msg = [quarter + (lv.clock ? ` ${lv.clock}` : ""), down].filter((x) => x.trim()).join(" · ");
  } else if (final) {
    msg = (per || "Final").toUpperCase();
  } else if (lv.start_time && typeof tzTime === "function") {
    const start = Date.parse(lv.start_time), left = start - Date.now();
    msg = left > 0 && left <= PBP_COUNT_MS ? `KICKOFF IN ${pbpCountdown(left)}` : `KICKOFF ${tzTime(lv.start_time)}`;
    if (left > 0 && left <= PBP_COUNT_MS) count = ` data-pbp-count="${start}" data-pbp-pre="KICKOFF IN " data-pbp-done="KICKOFF"`;
  }
  // In the wordmark's hand: its height (3.4) and its wide spacing for a
  // short line, set closer and smaller for a long one so it keeps to the
  // wordmark's width.
  const [lx0, ly0, lx1, ly1] = PBP_FIELD_BOARD.line;
  const ls = msg.length <= 12 ? 0.3 : 0.1;
  const size = Math.min(3.4, (lx1 - lx0 - 1.4) / (Math.max(1, msg.length) * (0.5 + ls)));
  const line = msg ? `<rect x="${lx0}" y="${ly0}" width="${f(lx1 - lx0)}" height="${f(ly1 - ly0)}" fill="${mainInk}"
      filter="url(#pbp-lit-soft)"/>
    <text class="pbp-lit-line${moment.word ? ` pbp-sb-moment" style="--t:${Date.now() - moment.at}ms` : ""}"
      x="${f((lx0 + lx1) / 2 + size * ls / 2)}" y="25.1" font-size="${f(size)}" letter-spacing="${f(size * ls)}"
      text-anchor="middle" fill="url(#pbp-lit-${moment.word ? "gold" : "silver"})" filter="url(#pbp-lit-glow)"${count}>${
      escapeHtml(msg)}</text>` : "";
  return `<svg class="pbp-board" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    <defs>${pbpLitDefs()}</defs>
    ${screen("away", away, lv.away_score)}${screen("home", home, lv.home_score)}
    ${line}
  </svg>${moment.big && Date.now() - moment.at < PBP_BOOM_MS
    ? pbpBoomSVG(PBP_BOOM_SPOTS.football, moment.side ? pbpBoardColor(moment.side === "away" ? away : home, league) : "",
      Date.now() - moment.at) : ""}${pbpMomentBannerHTML(d, league)}`;
}

/* THE ARENAS, LIT (Ethan, 2026-10-25: "do the nba and nhl next ... make
   sure all additions and features and changes we have added and done has
   been done to all sports"). js/hoopscast.js and js/rinkcast.js draw over
   their arena photographs in the renders' 1672 x 941 (the files are the
   same picture at 1280 x 720), and each page shows a window of it: a wide
   screen the floor and the stands under the centre-hung board (basketball
   from y 230 down, so only the board's ring band shows; hockey nearly all
   of it), a phone the floor alone. So each arena is lit where its page
   shows it, measured off the picture:

   BASKETBALL (both leagues play in the one arena). The board's ring band
   (693-981 x 277-309) and the scorer's table along the far sideline
   (660-1018 x 556-584) carry the game: "LAL 10 · Q2 5:10 · BOS 8". The
   shot clocks over both baskets were painted 5:24 and 18 and never moved;
   they carry the game clock now, and the quarter in the red beneath it.
   The shot clock itself is in no feed we read, so it is not drawn.

   HOCKEY. The last-play card covers the main screen's left half on a wide
   screen, down to y 256, so the score rides the board's ring band under
   its screens (708-961 x 289-323) and the period and clock its lit halo
   beneath (centre 836,366), with the power play or an empty net under
   them. The centre panel of the far boards (755-922 x 576-595) is the one
   piece of them every phone window holds, and carries the score there. A
   goal says GOAL on the main screen and lights the red lamp behind the net
   it went in: rinkcast's own goal lines at (294, 682) and (1391, 682), the
   away side shooting at the left, the home side at the right.

   A big moment goes up on all of them (pbpMoment), with fireworks for a
   buzzer-beater, a goal and the final horn; on a phone, where all of this
   is a few pixels high, the moment also gets its banner. What a board
   shows is what the feed holds: timeouts, fouls and the bonus stay on the
   page's own scoreboard. */
const PBP_ARENA = {
  hoops: {
    ring: [693, 277, 981, 309],
    table: [660, 556, 1018, 584],
    // The shot clocks' faces inside their frames (TL TR BR BL): the left
    // basket's leans in from the left, the right one's from the right.
    clocks: [[[314.8, 460], [347.5, 454.2], [347.5, 499.9], [316.1, 511]],
             [[1328.5, 454.2], [1359.9, 460], [1358.5, 510.4], [1327.2, 499.9]]],
    boom: [[260, 430, 70], [1410, 430, 70], [520, 470, 56], [1150, 470, 56], [836, 480, 60]],
    // Each surface's own dark, sampled off the render: the band, the table,
    // the shot clocks' red-black faces.
    ink: { ring: "#090807", table: "#14100E", clock: "#330600" },
  },
  hockey: {
    ring: [708, 289, 961, 323],
    halo: [836, 366, 96, 23],                                 // cx cy rx ry
    boards: [755, 576, 922, 595],
    screen: [[663.6, 115], [1009.7, 115], [994.1, 283.6], [679.3, 283.6]],
    nets: { away: [294, 682, 252], home: [1391, 682, 1433] },  // the goal line, and the lamp's x behind it
    boom: [[260, 340, 70], [1410, 340, 70], [500, 420, 56], [1170, 420, 56], [836, 505, 50]],
    ink: { ring: "#080400", halo: "#1A0A00", boards: "#1E1307", screen: "#171009" },
  },
};
// The period as an arena's boards say it: Q2, OT, 2OT; 1ST, 3RD, OT, SO.
function pbpArenaPeriod(lv, league, d) {
  const per = String((lv || {}).period || "");
  if (league === "nhl") {
    const m = /^P(\d+)$/.exec(per), n = m ? +m[1] : 0;
    if (!n) return per.toUpperCase();
    if (n <= 3) return ["1ST", "2ND", "3RD"][n - 1];
    return n === 4 ? "OT" : (((d || {}).rink || {}).game_type === 3 ? `${n - 3}OT` : "SO");
  }
  // College basketball's halves read H1, H2 (its overtimes, H3 on, OT).
  const m = /^([QH])(\d+)$/.exec(per), n = m ? +m[2] : 0, reg = m && m[1] === "H" ? 2 : 4;
  return !n ? per.toUpperCase() : n <= reg ? `${m[1]}${n}` : n === reg + 1 ? "OT" : `${n - reg}OT`;
}
// What the game is doing, in a board's words; inside the last hour, counted.
function pbpArenaStatus(d, league) {
  const lv = (d && d.live) || {};
  const hold = lv.state === "live" && typeof liveHoldWord === "function" ? liveHoldWord(lv) : "";
  if (hold) return { text: hold.split(/\s[\u2014-]\s/)[0].replace(/\s+(quarter|period)$/i, "").toUpperCase() };
  if (lv.state === "live") return { text: [pbpArenaPeriod(lv, league, d), lv.clock || ""].filter(Boolean).join(" ") };
  if (lv.state === "final") return { text: String(lv.period || "Final").toUpperCase() };
  if (lv.start_time) {
    const start = Date.parse(lv.start_time), left = start - Date.now(), word = league === "nhl" ? "PUCK DROP" : "TIP-OFF";
    if (left > 0 && left <= PBP_COUNT_MS) return { text: `${word} IN ${pbpCountdown(left)}`, start, pre: `${word} IN `, done: word };
    if (typeof tzTime === "function") return { text: `${word} ${tzTime(lv.start_time)}` };
  }
  return { text: "" };
}
// One lit line across a rectangle of the picture: the board's own black
// over what was painted there, the words centred and sized to fit (the
// face is mono, so a character is 0.6 of its size). `parts` colour it.
function pbpLedLine([x0, y0, x1, y1], parts, max, blink = null, ink = PBP_BOARD_LED.face) {
  const f = (n) => n.toFixed(1);
  const n = parts.map((p) => p.t).join("").length;
  const size = Math.min(max, (x1 - x0) * 0.92 / (Math.max(1, n) * 0.58));
  return `<rect x="${x0}" y="${y0}" width="${f(x1 - x0)}" height="${f(y1 - y0)}" fill="${ink}" filter="url(#pbp-ar-soft)"/>
    <text class="pbp-ar-line${blink != null ? ` pbp-sb-moment" style="--t:${blink}ms` : ""}" x="${f((x0 + x1) / 2)}"
      y="${f((y0 + y1) / 2 + size * 0.36)}" font-size="${f(size)}" letter-spacing="${f(size * 0.05)}" text-anchor="middle"
      filter="url(#pbp-ar-glow)">${parts.map((p) => `<tspan fill="${p.c}"${p.a || ""}>${escapeHtml(p.t)}</tspan>`).join("")}</text>`;
}
// Words on a screen the picture sees at an angle, drawn on its own face
// (W 100 by H across) and carried onto the picture by its four corners.
function pbpOnQuad(quad, H, inner) {
  const map = pbpBoardMap(quad), W = 100, f = (n) => n.toFixed(3);
  return inner.map(([x, y, svg]) => {
    const m = map(x / W, y / H);
    return `<g transform="matrix(${f(m.xu / W)} ${f(m.yu / W)} ${f(m.xv / H)} ${f(m.yv / H)} ${f(m.X)} ${f(m.Y)})">${svg}</g>`;
  }).join("");
}
// A shot clock: the game clock in yellow over the period in red, LED
// digits on the clock's own red-black face.
function pbpShotClockSVG(quad, top, bottom, ink = PBP_BOARD_LED.shot) {
  const L = PBP_BOARD_LED, fit = (s, max) => Math.min(max, 92 / (Math.max(1, s.length) * 0.6)).toFixed(1);
  const glyph = (s, max, fill) => `<text class="pbp-sb-num" font-size="${fit(s, max)}" text-anchor="middle" fill="${fill}"
    filter="url(#pbp-ar-glow)">${escapeHtml(s)}</text>`;
  return `<polygon points="${quad.map(([x, y]) => `${x},${y}`).join(" ")}" fill="${ink}" filter="url(#pbp-ar-soft)"/>` + pbpOnQuad(quad, 150, [
    ...(top ? [[50, 52, glyph(top, 40, L.clock)]] : []), ...(bottom ? [[50, 124, glyph(bottom, 56, L.strike)]] : [])]);
}
function pbpArenaSVG(d, league, opt = {}) {
  const lv = (d && d.live) || {};
  const away = String((d && d.away) || ""), home = String((d && d.home) || "");
  if (!away || !home) return "";
  const hockey = league === "nhl", A = hockey ? PBP_ARENA.hockey : PBP_ARENA.hoops, L = PBP_BOARD_LED;
  const id = `${league}:${away}@${home}`;
  const prev = _pbpBoardLast && _pbpBoardLast.id === id ? _pbpBoardLast : null;
  const moment = pbpMoment(d, league, prev, opt);
  _pbpBoardLast = pbpBoardKeep(id, lv, moment);
  const since = Date.now() - moment.at, blink = moment.word ? since : null;
  const st = pbpArenaStatus(d, league);
  // A count drawn here ticks on the page's one timer (renderPbpPage hands
  // these pages over before it would start it).
  if (st.start && typeof document !== "undefined") pbpCountStart();
  const T = (t) => ({ t, c: "url(#pbp-ar-silver)" }), N = (n) => ({ t: String(n), c: "url(#pbp-ar-gold)" });
  const S = (t) => ({ t, c: L.dim });
  const now = st.text ? { t: st.text, c: "url(#pbp-ar-gold)",
    a: st.start ? ` data-pbp-count="${st.start}" data-pbp-pre="${st.pre}" data-pbp-done="${st.done}"` : "" } : null;
  // A score once the game has one (app.js scoreShown, written out: the
  // boards run on their own in tests); before tip it is the names alone.
  const scored = (lv.state === "live" || lv.state === "final") && lv.away_score != null && lv.home_score != null;
  const shout = moment.word ? [{ t: moment.word, c: "url(#pbp-ar-gold)" }, ...(moment.side ? [S(" · "), T(d[`${moment.side}_abbr`] || d[moment.side])] : [])] : null;
  let out = "";
  if (!hockey) {
    // On the board, a school below Division I by its abbreviation (the id
    // above keeps the codes the moment's own key is built from).
    const aw = d.away_abbr || away, hm = d.home_abbr || home;
    const game = shout || [T(scored ? `${aw} ` : aw), ...(scored ? [N(lv.away_score)] : []),
      ...(now ? [S(" · "), now] : []), S(" · "), T(scored ? `${hm} ` : hm), ...(scored ? [N(lv.home_score)] : [])];
    const top = lv.state === "live" ? String(lv.clock || "") : lv.state === "final" ? "0.0" : "";
    const bottom = lv.state === "live" ? pbpArenaPeriod(lv, league, d) : lv.state === "final" ? "FINAL" : "";
    out = pbpLedLine(A.ring, game, 22, blink, A.ink.ring) + pbpLedLine(A.table, game, 19, blink, A.ink.table)
      + A.clocks.map((q) => pbpShotClockSVG(q, top, bottom, A.ink.clock)).join("");
  } else {
    const score = shout || (scored ? [T(`${away} `), N(lv.away_score), S(" – "), N(lv.home_score), T(` ${home}`)]
      : [T(away), S(" · "), T(home)]);
    const [cx, cy, rx, ry] = A.halo, sit = moment.sit || {};
    const strength = lv.state !== "live" ? "" : sit.en ? `${d[sit.en]} EMPTY NET`
      : sit.pp ? `${d[sit.pp]} POWER PLAY${sit.left ? ` ${sit.left}` : ""}` : "";
    const fit = (s, room, max) => Math.min(max, room / (Math.max(1, s.length) * 0.6)).toFixed(1);
    const halo = `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="${A.ink.halo}" filter="url(#pbp-ar-soft)"/>${now
      ? `<text class="pbp-lit-num" x="${cx}" y="${(strength ? cy - 2 : cy + 8).toFixed(1)}" font-size="${fit(now.t, 168, 25)}"
        text-anchor="middle" fill="url(#pbp-ar-gold)" filter="url(#pbp-ar-glow)"${now.a}>${escapeHtml(now.t)}</text>` : ""}${strength
      ? `<text x="${cx}" y="${cy + 16}" font-size="${fit(strength, 156, 15)}" text-anchor="middle" letter-spacing=".6"
        fill="url(#pbp-ar-silver)" filter="url(#pbp-ar-glow)">${escapeHtml(strength)}</text>` : ""}`;
    out = pbpLedLine(A.ring, score, 24, blink, A.ink.ring) + halo + pbpLedLine(A.boards, score, 15, blink, A.ink.boards);
    if (moment.word === "GOAL" && moment.side) {
      // The main screen says it, and the lamp behind the net it went in burns.
      const [x, y, lx] = A.nets[moment.side];
      out += `<polygon points="${A.screen.map(([px, py]) => `${px},${py}`).join(" ")}" fill="${A.ink.screen}"
        filter="url(#pbp-ar-soft)"/>
        <g class="pbp-sb-moment" style="--t:${since}ms">${pbpOnQuad(A.screen, 50, [
          [50, 31, `<text class="pbp-lit-num" font-size="27" text-anchor="middle" fill="url(#pbp-ar-gold)">GOAL</text>`],
          [50, 44, `<text font-size="9" text-anchor="middle" fill="${pbpBoardColor(d[moment.side], league)}" letter-spacing=".8">${
            escapeHtml(d[moment.side])}</text>`]])}</g>
        <g class="pbp-lamp" style="--t:${since}ms"><ellipse cx="${x}" cy="${y - 18}" rx="110" ry="70" fill="url(#pbp-ar-lamp)"/>
          <rect x="${lx - 10}" y="${y - 84}" width="20" height="14" rx="5" fill="${L.lamp}" filter="url(#pbp-ar-glow)"/></g>`;
    }
  }
  return `<defs>${pbpLitDefs("pbp-ar", 2.2, 1.6)}<radialGradient id="pbp-ar-lamp"><stop offset="0" stop-color="${L.lamp}" stop-opacity=".6"/>
      <stop offset="1" stop-color="${L.lamp}" stop-opacity="0"/></radialGradient></defs>
    <g class="pbp-board pbp-arena">${out}</g>${moment.big && since < PBP_BOOM_MS
      ? pbpBoomSVG(A.boom, moment.side ? pbpBoardColor(d[moment.side], league) : "", since, 6.5, true) : ""}`;
}
/* THE BIG MOMENT ON A PHONE. A phone shows every picture whole or cropped
   to its play, and a board's words there are a few pixels high: the moment
   gets a lit banner over the picture in the boards' own face, in, three
   blinks and out (css/detail.css; a wide screen reads the boards). It sits
   where its picture has room: the ballpark's sky, under the field's board,
   an arena's corner. */
function pbpMomentBannerHTML(d, league) {
  const m = _pbpBoardLast && _pbpBoardLast.id === `${league}:${d.away}@${d.home}` ? _pbpBoardLast.moment : null;
  if (!m || !m.word || !(Date.now() - m.at < PBP_MOMENT_UP_MS)) return "";
  const where = league === "nfl" || league === "cfb" ? " pbp-mb-below" : league === "mlb" ? "" : " pbp-mb-left";
  const team = m.side ? String(d[m.side] || "") : "";
  return `<div class="pbp-moment-banner${where}" style="--t:${Date.now() - m.at}ms" aria-hidden="true"><b>${
    escapeHtml(m.word)}</b>${team ? `<span>${escapeHtml(team)}</span>` : ""}</div>`;
}

/* THE SCOREBOARD, THE BASKETBALL PAGE'S FOR EVERY SPORT (Ethan, 2026-10-27,
   circling the NBA's: "The background and shit looks so good compared too the
   nfl one. We want all of these too look like nba for all sports").
   js/hoopscast.js draws it for basketball and js/rinkcast.js for hockey; this
   is the same board for football and baseball: each club's colour washed in
   from its own edge, its crest, its city over its name in capitals with its
   record, the score in the display face with the ball beside the side that
   has it, and the clock in the middle. */
/* Each side's colour, as the hockey page picks it (js/rinkcast.js
   clubColours): a club's first colour when it reads on the dark card; a first
   colour a little too dark (the Eagles' midnight green, the Bills', the Cubs'
   and the Royals' blue) lifted until it does, same hue; one far too dark (a
   navy) or black gives way to the club's next colour that reads, and a club
   with only silver behind its navy (the Cowboys, the Colts, the Yankees) lifts
   its navy. The away side takes another of its colours when the two would
   look alike. The basketball page keeps its simpler rule: its clubs' colours
   read as they are, and football's and baseball's navies, by that rule, all
   went grey. */
const PBP_READS = 0.065, PBP_LIFT_FROM = 0.03, PBP_LIFT_TO = 0.1, PBP_HUED = 0.04;
function pbpHexRgb(hex) {
  const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || "").trim());
  if (!m) return null;
  const n = parseInt(m[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function pbpLuma(c) {
  const f = (x) => { x /= 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
  return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
}
const pbpLin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); };
const pbpByte = (v) => Math.round(Math.max(0, Math.min(1, v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055)) * 255);
function pbpOklab(c) {
  const [r, g, b] = c.map(pbpLin);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
          0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
}
function pbpFromOklab([L, a, b]) {
  const l = Math.pow(L + 0.3963377774 * a + 0.2158037573 * b, 3);
  const m = Math.pow(L - 0.1055613458 * a - 0.0638541728 * b, 3);
  const s = Math.pow(L - 0.0894841775 * a - 1.291485548 * b, 3);
  return [pbpByte(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s), pbpByte(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
          pbpByte(-0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)];
}
const pbpHex = (c) => "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
const pbpHued = (c) => { const [, a, b] = pbpOklab(c); return Math.hypot(a, b) >= PBP_HUED; };
/* The same hue, lighter, until it reads. */
function pbpLift(c) {
  const [L, a, b] = pbpOklab(c);
  for (let l = L; l <= 0.96; l += 0.02) { const out = pbpFromOklab([l, a, b]); if (pbpLuma(out) >= PBP_LIFT_TO) return pbpHex(out); }
  return pbpHex(c);
}
/* A club's colours in the order the board would use them. A college's
   second colour is its "alt" (cfbdata.parse_teams). */
function pbpClubColours(t) {
  const cs = [t.primary, t.secondary, t.tertiary, t.alt].map(pbpHexRgb).filter(Boolean);
  if (!cs.length) return [];
  const [first, ...rest] = cs;
  const reads = (c) => pbpLuma(c) >= PBP_READS;
  const out = [];
  if (reads(first)) out.push(pbpHex(first));
  else if (pbpHued(first) && pbpLuma(first) >= PBP_LIFT_FROM) out.push(pbpLift(first));
  rest.filter((c) => pbpHued(c) && reads(c)).forEach((c) => out.push(pbpHex(c)));
  if (!reads(first) && pbpHued(first) && pbpLuma(first) < PBP_LIFT_FROM) out.push(pbpLift(first));
  rest.filter((c) => !pbpHued(c) && reads(c)).forEach((c) => out.push(pbpHex(c)));
  // Nothing reads at all (the table's two Jets greens): the first, lifted.
  if (!out.length) out.push(pbpLift(first));
  return out.filter((c, i) => out.indexOf(c) === i);
}
function pbpSideColours(league, d) {
  const table = teamsIn(league) || {};
  const apart = (a, b) => { const x = pbpHexRgb(a), y = pbpHexRgb(b);
    return !x || !y || Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]) >= 90; };
  const homes = pbpClubColours(table[d.home] || {}), aways = pbpClubColours(table[d.away] || {});
  // A club the page has no colours for is grey, never the site's own gold.
  const home = homes[0] || "var(--text-mute)";
  const away = aways.find((c) => apart(c, home)) || aways[0] || "var(--text-mute)";
  return { home, away };
}
/* Whose ball it is: football's drive in progress, baseball's half at bat. */
function pbpBallSide(d, league, lv) {
  if (lv.state !== "live") return "";
  if (league === "mlb") {
    const h = (d.current || {}).half;
    return h === "T" ? "away" : h === "B" ? "home" : "";
  }
  const t = (d.drive || {}).team;
  return t && t === d.home ? "home" : t && t === d.away ? "away" : "";
}
/* The middle: the quarter and the clock with the down and distance under
   them, or the inning with its runners, outs and count. */
//: What a game's start is called before it has one.
const GP_START_WORD = { mlb: "First pitch", nba: "Tip-off", wnba: "Tip-off", cbb: "Tip-off", nhl: "Puck drop" };
function pbpBoardMidHTML(d, league, lv, opts) {
  if (lv.state === "final") {
    const extra = league === "mlb" ? ((d.current || {}).inning > 9 ? `F/${(d.current || {}).inning}` : "")
      : (/\d*OT|SO$/i.exec(String(lv.period || "")) || [""])[0];           // "Final/2OT" and "Final/SO" are the feed's own words
    return `<span class="pbp-sb-per">Final</span><b class="pbp-sb-clock">${escapeHtml(extra)}</b>`;
  }
  if (lv.state !== "live") {
    return `<span class="pbp-sb-per">${GP_START_WORD[league] || "Kickoff"}</span>
      <b class="pbp-sb-clock">${escapeHtml(pbpTime(lv.start_time) || "—")}</b>`;
  }
  /* A HOLD READS AS ONE, NEVER AS LIVE (tests/test_a_delayed_game_says_so):
     its word stands where the quarter or the inning was ("Delayed",
     "Halftime"), the feed's reason follows with where play stopped
     ("2nd quarter · Lightning"), and nothing pulses. The box blanks the
     frozen clock and down with it. */
  const hold = lv.state === "live" && liveHoldWord(lv) ? liveHoldWord(lv) : "";
  const [word, ...why] = hold ? hold.split(/\s[\u2014-]\s/) : [""];
  // "Halftime" and "End of 3rd" already say where play stopped.
  const stopped = (where) => (hold && !holdPlaced(word) ? where : "");
  const live = hold ? "" : `<span class="pbp-sb-live">${icon("dot", 8)} Live</span>`;
  const sit = (bits) => (bits.filter(Boolean).length
    ? `<span class="pbp-sb-sit">${escapeHtml(bits.filter(Boolean).join(" · "))}</span>` : "");
  if (league === "mlb") {
    const cur = d.current || {};
    const half = cur.half === "T" ? "Top" : cur.half === "B" ? "Bottom" : "";
    const inning = half && cur.inning ? `${half} ${pbpOrd(cur.inning)}` : (lv.period || "");
    const outs = lv.outs != null ? `${lv.outs} out${lv.outs === 1 ? "" : "s"}` : "";
    const count = lv.balls != null && lv.strikes != null ? `${lv.balls}-${lv.strikes}` : "";
    return `<span class="pbp-sb-per">${escapeHtml(word || inning)}</span>
      <span class="pbp-sb-bases">${miniDiamond(lv.bases)}</span>
      ${sit([stopped(inning), outs, hold ? "" : count])}${sit(why)}${live}`;
  }
  // "Q3", "H2", "P2": the 3rd quarter, the 2nd half, the 2nd period.
  const q = /^[QHP](\d+)$/.exec(String(lv.period || ""));
  const quarter = q ? gpPeriodName(league, Number(q[1]), d) : (lv.period || "");
  return `<span class="pbp-sb-per">${escapeHtml(word || quarter)}</span>
    <b class="pbp-sb-clock">${escapeHtml(hold ? "" : (lv.clock || ""))}</b>
    ${hold ? sit([stopped(quarter), ...why]) : sit([(opts || {}).noDetail ? "" : lv.detail])}${live}`;
}
/* The two names a side, the big one and the line over it: a pro club's city
   over its nickname ("Cincinnati" / "Bengals"); a college goes by its school
   ("Ole Miss"), so the school is the big one and the mascot goes over it
   ("Rebels", what the full name has after the school). A college the page has
   no table for yet (pbpCfbTeamsWarm) shows its full name until it lands. */
function pbpSideNames(league, t, full) {
  // The city is the full name before the nickname: the table's "NY Jets"
  // and "LA Rams" would say the nickname twice.
  const name = String(t.name || "");
  // College basketball names its school as college football does (engine/cbbteams.school_named).
  if (league !== "cfb" && league !== "cbb") {
    return { big: t.nick || full,
             small: t.nick && name.endsWith(` ${t.nick}`) ? name.slice(0, -t.nick.length - 1) : (t.loc || "") };
  }
  const school = t.nick || "", base = name.startsWith(`${t.loc} `) ? t.loc : school;
  return { big: school || full,
           small: base && name.startsWith(`${base} `) ? name.slice(base.length + 1) : "" };
}
/* College's 134 identities ride in its board file, not a checked-in table
   (app.js _cfbTeams). A game page opened straight from a link or an alert,
   with no college board read yet, has no crests, colours or school names
   for its scoreboard, so the board is read once and the page drawn again. */
let _pbpCfbWarm = null;
function pbpCfbTeamsWarm() {
  if (_cfbTeams || _pbpCfbWarm || typeof LIVE_FEEDS === "undefined") return;
  _pbpCfbWarm = boardFetch(LIVE_FEEDS.cfb, { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : null))
    .then((b) => {
      if (!b || !b.teams || _cfbTeams) return;
      _cfbTeams = b.teams;
      if (state.view === "pbp" && (state.pbp || {}).league === "cfb") renderPbpPage();
    })
    .catch(() => {});
}
/* …and college basketball's, its board read the same way (app.js _cbbTeams). */
let _pbpCbbWarm = null;
function pbpCbbTeamsWarm() {
  if (_cbbTeams || _pbpCbbWarm || typeof LIVE_FEEDS === "undefined" || !LIVE_FEEDS.cbb) return;
  _pbpCbbWarm = boardFetch(LIVE_FEEDS.cbb, { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : null))
    .then((b) => {
      if (!b || !b.teams || _cbbTeams) return;
      _cbbTeams = b.teams;
      if (state.view === "pbp" && (state.pbp || {}).league === "cbb") renderPbpPage();
    })
    .catch(() => {});
}
/* ON MY LOCK SCREEN, A GAME (engine/gameactivity, deploy/ios/native
   GameActivity; docs/RETENTION.md). The apps people open during a game own
   it on the lock screen (ESPN's, theScore's, the NBA's): in the iOS app, a
   game that has not ended can sit there and in the Dynamic Island as a Live
   Activity, its score and clock sent by the box as it runs and ended at the
   final. Only where the app's plugin is, signed in (the box keeps the token
   for the member), and from an hour and a half before the start: Apple ends
   an activity after eight hours. The score, the clock, the situation —
   never a pick. */
const LOCK_GAMES = "qb.lockgames";
const _lockRows = {};
function gameLockPlugin() {
  const C = typeof window !== "undefined" && window.Capacitor;
  return C && C.isNativePlatform && C.isNativePlatform() && C.Plugins && C.Plugins.GameActivity;
}
function gameLocked(key) {
  try { return Date.now() - ((JSON.parse(localStorage.getItem(LOCK_GAMES) || "{}") || {})[key] || 0) < 12 * 36e5; }
  catch (e) { return false; }
}
function gameLockState(lv) {
  const st = String(lv.state || "pre"), live = st === "live" || st === "in";
  return { away: Number(lv.away_score) || 0, home: Number(lv.home_score) || 0, status: live ? "live" : "pre",
           clock: (live ? [lv.period, lv.clock].filter(Boolean).join(" ") : String(lv.detail || "")).slice(0, 40) || "Not started",
           last: live ? String(lv.detail || "").slice(0, 90) : "", poss: live ? String(lv.possession || "").toUpperCase().slice(0, 6) : "" };
}
function lockGameHTML(league, row) {
  const lv = (row && row.live) || {}, ev = row && (row.event_id || row.game_pk);
  if (!gameLockPlugin() || !ev || !(_acctUser && _acctUser.signed_in)) return "";
  const st = String(lv.state || "pre"), start = Date.parse(lv.start_time || "");
  if (st === "final" || st === "post" || (st === "pre" && !(start - Date.now() < 90 * 6e4))) return "";
  const key = `${league}:${ev}`, on = gameLocked(key);
  _lockRows[key] = row;
  return `<button type="button" class="btn ghost gp-lock${on ? " on" : ""}" data-lock-game="${escapeAttr(key)}"${
    on ? " disabled" : ""}>${icon("bell", 14)} ${on ? "On your lock screen" : "On my lock screen"}</button>`;
}
if (typeof document !== "undefined" && !window._lockGameBound) {
  window._lockGameBound = true;
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest && e.target.closest("[data-lock-game]");
    if (!btn || btn.disabled) return;
    const P = gameLockPlugin(), key = btn.dataset.lockGame, row = _lockRows[key];
    if (!P || !row) return;
    const [league, event] = key.split(":");
    btn.disabled = true;
    try {
      const got = await P.start({ league, event, away: String(row.away || ""), home: String(row.home || ""),
        awayColor: teamVivid(row.away), homeColor: teamVivid(row.home), state: gameLockState(row.live || {}) });
      const res = await fetch("/api/push/game-activity", { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ league, event, token: got.token }) });
      if (!res.ok) throw new Error("not kept");
      try {
        const m = JSON.parse(localStorage.getItem(LOCK_GAMES) || "{}") || {};
        m[key] = Date.now();
        localStorage.setItem(LOCK_GAMES, JSON.stringify(m));
      } catch (err) {}
      btn.classList.add("on");
      btn.innerHTML = `${icon("bell", 14)} On your lock screen`;
      buzz("tap");
    } catch (err) {
      btn.disabled = false;
      btn.textContent = "Couldn’t start it — try again";
    }
  });
}
/* EACH SIDE'S TIMEOUTS LEFT (Ethan, 2026-11-16, circling the score on a
   live Panthers @ Saints page, and the bar at the top of the screen: "Add so
   we can see how many timeouts each team has"). Three bars for each side,
   as a broadcast's scorebug draws them, one lit for each timeout left:
   under the club's name and record at the top of the page, under its crest
   in the bar (under the score itself they ran into the clock's lines on a
   phone). The scoreboard's count (livescores `timeouts`), else the game
   summary's (espnplays.hoops_situation). Two in an NFL overtime period, one
   in a college one. Football only, while the game is on; a count the feeds
   did not give draws nothing. */
function gpTimeouts(d, league, lv) {
  if (!PBP_FOOTBALL.has(league) || lv.state !== "live") return null;
  const t = lv.timeouts || ((d || {}).situation || {}).timeouts;
  const n = (v) => (v == null || !isFinite(Number(v)) ? null : Math.max(0, Math.round(Number(v))));
  if (!t || n(t.home) == null || n(t.away) == null) return null;
  const q = /^Q(\d+)$/.exec(String(lv.period || "")), ot = !!q && Number(q[1]) > 4;
  const total = Math.max(ot ? (league === "cfb" ? 1 : 2) : 3, n(t.home), n(t.away));
  return { home: n(t.home), away: n(t.away), total };
}
function gpTimeoutsHTML(n, total, cls) {
  return `<span class="${cls}" role="img" aria-label="${n} timeout${n === 1 ? "" : "s"} left">${
    Array.from({ length: total }, (_, i) => `<i${i < n ? ' class="on"' : ""}></i>`).join("")}</span>`;
}
/* A TOUCHDOWN, FLASHED (Ethan, 2026-11-16: "Yes" to a touchdown flash on
   the score at the top). When a touchdown lands while the game's page is
   open, the scoring side's score at the top, and in the bar that stays
   when you scroll, lights up with TOUCHDOWN over it for a few seconds.
   Only a new one, seen happen: never on opening the page or coming back
   to it (the page's "While you were away" says what was missed), never a
   score that came in while the tab was hidden, and never on a game saved
   for later, whose veil draws no score at all. It reads the copy on the
   screen, so a reader on a TV delay sees it when the TV does. Six points
   for one side between two draws is the touchdown (two field goals cannot
   both happen inside one), and where the plays are on file a touchdown
   not yet seen among them has to be there too, so a stalled feed catching
   up on two field goals does not flash. Kept per page visit only. */
const GP_TD_MS = 4500;                                   // how long it shows
const GP_TD_FRESH_MS = 120000;                           // a draw older than this: a return, not a moment
const GP_TD = { key: "", away: null, home: null, at: 0, live: false, seen: new Set(), flash: null };
function gpTdPlays(d) {
  return ((d || {}).plays || []).filter((p) => p && p.scoring && /touchdown/i.test(String(p.event || "")));
}
function gpTouchdownSeen(league, d, lv, now) {
  if (!PBP_FOOTBALL.has(league) || !d) return null;
  const t = now == null ? Date.now() : now;
  const key = `${league}:${d.event_id || ""}`;
  const num = (v) => (v == null || v === "" || !isFinite(Number(v)) ? null : Number(v));
  const a = num(lv.away_score), h = num(lv.home_score);
  const hidden = typeof document !== "undefined" && !!document.hidden;
  const tds = gpTdPlays(d);
  if (GP_TD.key !== key) {
    GP_TD.key = key; GP_TD.flash = null; GP_TD.seen = new Set(tds.map((p) => String(p.id)));
  } else if (GP_TD.live && !hidden && t - GP_TD.at < GP_TD_FRESH_MS && a != null && h != null
             && GP_TD.away != null && GP_TD.home != null) {
    const da = a - GP_TD.away, dh = h - GP_TD.home;
    const rose = da >= 6 && da >= dh ? "away" : dh >= 6 ? "home" : null;
    const unseen = tds.filter((p) => !GP_TD.seen.has(String(p.id)));
    if (rose && (!(d.plays || []).length || unseen.length)) {
      GP_TD.flash = { key, side: rose, start: t };
      unseen.forEach((p) => GP_TD.seen.add(String(p.id)));
    }
  }
  GP_TD.away = a; GP_TD.home = h; GP_TD.at = t; GP_TD.live = lv.state === "live";
  return GP_TD.flash;
}
/* How long this side's flash has run (ms), or null: the score's markup
   starts its animation that far in, so a redraw mid-flash carries on
   rather than starting it again. */
function gpTdFor(d, league, ha, now) {
  const f = GP_TD.flash, t = now == null ? Date.now() : now;
  if (!f || f.side !== ha || f.key !== `${league}:${(d || {}).event_id || ""}`) return null;
  return t - f.start < GP_TD_MS ? Math.max(0, t - f.start) : null;
}
function gpTdWordHTML(league, d, ha, say, word = "Touchdown") {
  const name = teamNameIn(league, d[ha]) || d[ha] || "";
  return `<span class="gp-td-word"${say ? ` role="status" aria-label="${escapeAttr(`${word}, ${name}`)}"` : ' aria-hidden="true"'}>${escapeHtml(word)}</span>`;
}
/* A GOAL, FLASHED (2026-11-17, on hockey's own page then; here since
   2026-11-21, when every sport's page became this one). The touchdown's
   flash for hockey: when a side's score rises while the game's page is open,
   live and on screen, that side's score lights up with GOAL over it, in the
   same markup and for the same few seconds. Only a goal seen happen: never
   on opening the page or coming back to it (a draw more than two minutes
   after the last is a return), never one that came in while the tab was
   hidden, and never a shootout's deciding goal, which settles the game but
   is no goal in the run of play. It reads the score on the screen, so a
   reader on a TV delay sees it when the TV does. Kept per page visit only. */
const GP_GOAL = { key: "", away: null, home: null, at: 0, live: false, flash: null };
const gpGoalKey = (d) => String((d || {}).event_id || `${(d || {}).away}@${(d || {}).home}`);
function gpGoalSeen(d, lv, now) {
  if (!d) return null;
  const t = now == null ? Date.now() : now, key = gpGoalKey(d);
  const num = (v) => (v == null || v === "" || !isFinite(Number(v)) ? null : Number(v));
  const a = num(lv.away_score), h = num(lv.home_score);
  const per = Number(((d.rink || {}).clock || {}).period) || Number((/^P?(\d)/i.exec(String(lv.period || "")) || [])[1]) || 0;
  const shootout = per >= 5 || /\bSO\b|shootout/i.test(`${lv.period || ""} ${lv.detail || ""}`);
  const hidden = typeof document !== "undefined" && !!document.hidden;
  if (GP_GOAL.key !== key) {
    GP_GOAL.key = key; GP_GOAL.flash = null;
  } else if (GP_GOAL.live && !hidden && !shootout && t - GP_GOAL.at < GP_TD_FRESH_MS && a != null && h != null
             && GP_GOAL.away != null && GP_GOAL.home != null) {
    const da = a - GP_GOAL.away, dh = h - GP_GOAL.home;
    const rose = da >= 1 && da >= dh ? "away" : dh >= 1 ? "home" : null;
    if (rose) GP_GOAL.flash = { key, side: rose, start: t };
  }
  GP_GOAL.away = a; GP_GOAL.home = h; GP_GOAL.at = t; GP_GOAL.live = lv.state === "live";
  return GP_GOAL.flash;
}
function gpGoalFor(d, ha, now) {
  const f = GP_GOAL.flash, t = now == null ? Date.now() : now;
  if (!f || f.side !== ha || f.key !== gpGoalKey(d)) return null;
  return t - f.start < GP_TD_MS ? Math.max(0, t - f.start) : null;
}
/* A score seen change (the page calls it once a draw, before the score is
   drawn), and the flash a side wears now: how far in it is (ms) and its
   word, or null. One pair for every sport, so the score at the top and the
   bar that stays when you scroll never ask which sport they are. */
function gpScoreSeen(league, d, lv, now) {
  return PBP_FOOTBALL.has(league) ? gpTouchdownSeen(league, d, lv, now) : league === "nhl" ? gpGoalSeen(d, lv, now) : null;
}
function gpFlashFor(d, league, ha, now) {
  const hockey = league === "nhl";
  const t = PBP_FOOTBALL.has(league) ? gpTdFor(d, league, ha, now) : hockey ? gpGoalFor(d, ha, now) : null;
  return t == null ? null : { t, word: hockey ? "Goal" : "Touchdown" };
}
/* WHAT A SPORT HANDS THE SCORE (2026-11-21, one page for every sport: gpKit).
   The score reads the same for every sport; a sport says only what is its
   own: `ball`, the side with it ("home", "away" or ""), with its `ballIcon`
   and `ballTitle`; `marks`, a line under each side (basketball's bonus,
   fouls and timeouts: words, so they take the side's whole width, where
   football's three timeout pips sit under its record); and `mid`, a line
   under the clock (hockey's shots on goal and power play). Football's and
   baseball's are worked out here when none is handed in. */
function pbpBoardHTML(d, league, lv, opts) {
  const o = opts || {};
  const table = teamsIn(league) || {};
  const col = pbpSideColours(league, d);
  const ball = o.ball != null ? o.ball : pbpBallSide(d, league, lv);
  if (league === "cfb") pbpCfbTeamsWarm();
  if (league === "cbb") pbpCbbTeamsWarm();
  const tos = o.marks ? null : gpTimeouts(d, league, lv);
  const pips = tos ? { away: gpTimeoutsHTML(tos.away, tos.total, "pbp-sb-tos"), home: gpTimeoutsHTML(tos.home, tos.total, "pbp-sb-tos") } : {};
  const own = o.marks || {};
  const named = (ha, abbr = d[ha]) => (ha === "home" ? d.home_name : d.away_name) || teamNameIn(league, abbr) || abbr || "";
  const side = (ha) => {
    const abbr = d[ha], t = table[abbr] || {};
    const full = named(ha);
    const { big, small } = pbpSideNames(league, t, full);
    const score = ha === "home" ? lv.home_score : lv.away_score;
    const rec = (d.records || {})[abbr];
    const has = ball === ha ? `<span class="pbp-sb-ball" title="${escapeHtml(o.ballTitle || (league === "mlb" ? "At bat" : "Ball"))}">${
      icon(o.ballIcon || (league === "mlb" ? "baseball" : "football"), 14)}</span>` : "";
    // A final dims the side that lost, as the score's own page does (GP1).
    const other = ha === "home" ? lv.away_score : lv.home_score;
    const lost = lv.state === "final" && score != null && other != null && Number(score) < Number(other);
    // A touchdown or a goal just seen (gpScoreSeen).
    const fl = gpFlashFor(d, league, ha);
    return `<div class="pbp-sb-side ${ha}${lost ? " lost" : ""}${fl ? " gp-td" : ""}"${
      fl ? ` style="--td-t:-${Math.round(fl.t)}ms"` : ""}>
        <span class="pbp-sb-crest">${teamMarkIn(league, abbr, 56)}</span>
        <div class="pbp-sb-team">${small ? `<span class="pbp-sb-loc">${escapeHtml(small)}</span>` : ""}
          <b class="pbp-sb-nick">${escapeHtml(big)}</b>${rec ? `<span class="pbp-sb-rec">${escapeHtml(rec)}</span>` : ""}${
          pips[ha] || ""}${fl ? gpTdWordHTML(league, d, ha, true, fl.word) : ""}</div>
        <b class="pbp-sb-pts">${has}${score != null ? escapeHtml(String(score)) : "–"}</b>${
        own[ha] ? `<div class="pbp-sb-marks">${own[ha]}</div>` : ""}</div>`;
  };
  // Live, the Watch button names the carrier; the pill is for before and after.
  const carrier = (d.tv || [])[0] && lv.state !== "live" ? `<span class="pbp-sb-tv">${escapeHtml((d.tv || [])[0])}</span>` : "";
  // A final says the day it was played, the live loop's file as the archive's (22 November 2026): the Knicks'
  // win read "updated 10 hr ago" the next morning where the NFL's finals read "Sun, Nov 16".
  const ago = d.archive || lv.state === "final" ? pbpPlayedOn(d) || pbpAgo(d.generated_at) : pbpAgo(d.generated_at);
  return `<div class="card pbp-hero" style="--ca:${col.away};--ch:${col.home}">
      ${/* The page's name, for whoever hears it: the score above it is drawn in pieces. */""}
      <h1 class="gp-sr">${escapeHtml(`${named("away")} at ${named("home")}`)}</h1>
      ${side("away")}
      <div class="pbp-sb-mid">${pbpBoardMidHTML(d, league, lv, { noDetail: o.noDetail })}${o.mid || ""}${carrier}${ago ? `<span class="pbp-sb-ago">${escapeHtml(ago)}</span>` : ""}</div>
      ${side("home")}
      ${lv.state === "live" ? watchHTML(d, league, "pbp-watch") : ""}
      ${o.noLock ? "" : lockGameHTML(league, { event_id: (state.pbp || {}).event, home: d.home, away: d.away, live: lv })}
      ${pbpNewInjuriesHTML(d)}${pbpBirthdaysHTML(d)}${o.more || ""}
    </div>`;
}

/* A game's document from the server's archive (engine/gamearchive, the
   /api/game route), read once per game per visit: a final does not change,
   and one still being played is the live loop's file, not this. */
const PBP_ARCHIVE = new Map();
/* An old game says the day it was played where a live one says how fresh
   its file is ("updated 5s ago" on last month's game reads as nonsense),
   and the year once it is not this one (a team's past meetings). */
function pbpPlayedOn(d) {
  // The live loop's file has no date of its own: its start, as the reader's day.
  let iso = /^\d{4}-\d{2}-\d{2}/.test(String(d.date || "")) ? String(d.date) : "";
  const t = iso ? NaN : utcMs((d.live || {}).start_time || "");
  if (isFinite(t)) {
    const x = new Date(t);
    iso = `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  }
  const day = formatGameDate(iso), y = iso.slice(0, 4);
  return day && y !== String(new Date().getFullYear()) ? `${day}, ${y}` : day;
}
async function pbpArchived(league, event) {
  const key = `${league}_${event}`;
  // A team's schedule already asked for it (js/more.js openPastGame).
  const handed = (window.QB_PAST_GAMES || {})[key];
  if (handed && handed.event_id) PBP_ARCHIVE.set(key, handed);
  if (PBP_ARCHIVE.has(key)) return PBP_ARCHIVE.get(key);
  let doc = null;
  try {
    const r = await fetch(`/api/game?league=${encodeURIComponent(league)}&event=${encodeURIComponent(event)}`,
                          { credentials: "same-origin" });
    doc = r.ok ? await r.json() : null;
    pbpArchived.lost = r.status >= 500;            // "no such game" is an answer; a server or a feed that is down is not
  } catch (e) { doc = null; pbpArchived.lost = true; }
  if (doc && doc.event_id) PBP_ARCHIVE.set(key, doc);
  return doc && doc.event_id ? doc : null;
}

/* OUR REPORT ON AN OLD GAME (engine/reportarchive, 2026-11-16; Ethan:
   "people should be able to go back and still look at this data and see if
   we were right or not"). A finished game's report, graded on its box score
   (every read right or wrong, "How this report did" first), with its tickets
   and the record's verdict on each pick, kept for good; a member reads it
   under the score of the game's page long after the board has moved on. */
const PBP_REPORTS = new Map();
async function pbpOurReportFill(league, d) {
  const slot = document.getElementById("pbp-our-report");
  if (!slot || !d || !d.archive || (d.live || {}).state !== "final") return;
  const day = String(d.date || "").slice(0, 10);
  const key = `${league}|${day}|${d.away}|${d.home}`;
  let doc = PBP_REPORTS.get(key);
  if (doc === undefined) {
    try {
      const q = new URLSearchParams({ league, date: day, away: d.away || "", home: d.home || "" });
      const r = await fetch(`/api/report_archive?${q}`, { credentials: "same-origin" });
      doc = r.ok ? await r.json() : r.status === 402 ? { locked: true } : null;
    } catch (e) { doc = null; }
    PBP_REPORTS.set(key, doc);
  }
  if (!doc || !slot.isConnected) return;
  if (doc.locked) {
    slot.innerHTML = `<div class="card ms-locked"><b>Our report on this game</b> — written before it and graded after
      it: every read right or wrong, every pick and parlay won or lost — is part of the subscription.</div>`;
    return;
  }
  const R = await loadReport();
  if (!R || !R.html || !slot.isConnected || !doc.report) return;
  const fin = doc.final || {};
  const g = { home: doc.home, away: doc.away, date: doc.date, kickoff: doc.kickoff,
              live: { state: "final", home_score: fin.home, away_score: fin.away } };
  // THE SAME VERDICT AS THE GAME'S OWN PAGE (gprCard, GAMEFINAL1): right or
  // wrong, what it got right and wrong, and how the picks and parlays did.
  const rows = Object.values(doc.picks || {}).flat();
  slot.innerHTML = `<div class="section-title">Our report on this game
      <span class="sub">— written before it, graded after it</span></div>
    ${gprCard(g, doc.report, rows, doc.parlays || {}, { map: doc.results || {}, sport: doc.sport, id: "pbp-our-verdict" })}
    ${R.html(doc.report, { embedded: true, sport: doc.sport, parlays: doc.parlays || null,
                           results: reportResults(g, doc.results || {}) })}`;
  revealChildren(slot);
}

/* THE GAME ON THE SCREEN OUTLIVES A LOST REQUEST (30 December 2026). The page asks for its file every five seconds, and one
   request a phone lost put "No play-by-play for this game yet" over a game that was being watched, until the next one
   came back. The last copy that came is kept: it stays up, its tabs work, and its own "updated … ago" says how old it
   is. With no copy to keep, the page says it could not load the game, with a Retry, instead of saying there is none. */
let _pbpKept = { key: "", d: null, raw: "" };

async function renderPbpPage(tick) {
  const host = document.getElementById("pbp-body");
  if (!host) return;
  if (_pbpTimer) { clearTimeout(_pbpTimer); _pbpTimer = null; }
  const { league, event } = state.pbp || {};
  // A game's page opened, once a game a load (engine/analytics: a count by league).
  if (!tick && league && renderPbpPage.seen !== `${league}:${event}`) {
    renderPbpPage.seen = `${league}:${event}`;
    track("game_view", league);
  }
  const way = pbpBack();
  const back = `<button class="btn ghost gp-back" id="pbp-back" style="margin-top:14px">${way.label}</button>`;
  const wire = () => {
    // The game chat's card under the scoreboard (js/chat.js chatEntryPaint),
    // filled the moment the page is drawn, whichever layout drew it.
    if (typeof chatEntryPaint === "function") chatEntryPaint();
    pbpRoomLine();
    pbpActionFill(league, event);
    pbpPaceFill(league, event);
    pbpBigPaint();
    pbpSplitFill(league);
    const b = document.getElementById("pbp-back");
    if (b) b.addEventListener("click", () => { markBackNav(); switchView(way.view); });
    host.querySelectorAll(".pbp-chip.door").forEach((el) =>
      el.addEventListener("click", () => (el.dataset.pbpGame
        ? openGame(el.dataset.pbpGame) : openPbp(league, el.dataset.pbp))));
    const m = document.getElementById("pbp-more");
    if (m) m.addEventListener("click", () => { _pbpShowAll = true; renderPbpPage(); });
    const g = document.getElementById("pbp-game-door");
    if (g) g.addEventListener("click", () => openGame(g.dataset.gid));
    host.querySelectorAll("[data-pbp-tab]").forEach((b) =>
      b.addEventListener("click", () => { _gpJump = "gpJump" in b.dataset; _pbpTab = b.dataset.pbpTab; renderPbpPage(); }));
  };
  if (!league || !event) {
    gpWashOff();
    host.innerHTML = `${emptySlate("stadium", "No game selected",
      "Open a game in progress from the Live tab or the board to read its play-by-play.")}${back}`;
    wire();
    return;
  }
  let d = null;
  let strip = [];
  let raw = "";
  let lost = false;                                // nothing answered: not the same as no such game
  try {
    // Through boardFetch, like every other board file: a fetch that
    // fails here must count toward the wire-down banner, not vanish.
    // `no-cache`: asked of the server every time, and a 304 with no body
    // when the file has not been rewritten since the last ask.
    const [res, games] = await Promise.all([
      boardFetch(`data/pbp/${encodeURIComponent(league)}_${encodeURIComponent(event)}.json`,
                 { cache: "no-cache" }),
      pbpStripGames(league),
      // The league's standings, for the two teams' under-pressure rates
      // (2026-09-08): cached after the first read, so the card draws
      // synchronously with the rest of the page on every pass.
      pressureWarm([league]),
    ]);
    strip = games;
    lost = res.status >= 500;
    if (res.ok) { raw = await res.text(); d = JSON.parse(raw); }
  } catch (e) { d = null; lost = true; if (_pbpStrip.league === league) strip = _pbpStrip.games; }
  const kept = `${league}_${event}`;
  if (!d && lost && _pbpKept.key === kept) { d = _pbpKept.d; raw = _pbpKept.raw; }
  // A GAME PAST ITS LIVE FILE (Ethan, 2026-10-30: "We should be able to go
  // to each specific game and see all this type of data that espn offers").
  // The live loops write this file while a game is on and prune it a day
  // and a half later, so every older game — a team's schedule, a link from
  // last week's chat — had nothing here. The server builds the same
  // document for any game from the same feed (engine/gamearchive), and a
  // final is kept there for good.
  if (!d && league && event) {
    const got = await pbpArchived(league, event);
    if (got) { d = got; raw = JSON.stringify(got); } else if (pbpArchived.lost) lost = true;
  }
  if (d) _pbpKept = { key: kept, d, raw };
  // A LIVE FILE LEFT BEHIND (22 November 2026): a game that ended between two of the live loop's passes kept its
  // last live copy (livescore_build.left_live writes it once more now): the Knicks' 97-96 win read LIVE, "End of
  // 4th Quarter" and "Call it" the next morning. A copy still saying live, hours old, of a game the strip does not
  // have live is read from the archive instead, which builds it final from the feed (engine/gamearchive).
  // Asked once a visit: a game the archive cannot build keeps its file (and the strip's final, below), and the
  // page's five-second poll does not ask the server again each time.
  if (d && league && event && !PBP_LEFT_LIVE_ASKED.has(`${league}_${event}`) && pbpLeftLive(d, strip, event)) {
    const got = await pbpArchived(league, event);
    if (got) { d = got; raw = JSON.stringify(got); } else PBP_LEFT_LIVE_ASKED.add(`${league}_${event}`);
  }
  if (state.view !== "pbp") return;                // moved on while fetching
  // Watching on TV: the copy from the reader's delay ago, and this game's
  // chip on the strip with it (tvPick).
  const tvHeld = tvPick(`${league}_${event}`, raw, d);
  raw = tvHeld.raw;
  d = tvHeld.d;
  PBP_BIG.d = null;
  d = pbpOneClock(d);
  if (tvHeld.held && d) {
    strip = (strip || []).map((g) => (String(g.event_id || g.game_pk) === String(event)
      ? { ...g, live: { ...(g.live || {}), ...(d.live || {}) } } : g));
  }
  // Saved for later: the veil instead of the game, and no chat for it.
  if (d && spoiledG(league, { event_id: event, away: d.away, home: d.home })) {
    // No room, and so no chat bar at the foot of the page either (chatFab
    // takes it down once the room is gone).
    if (typeof chatReset === "function") { chatReset(); chatFab(); }
    host.innerHTML = pbpSpoilVeilHTML(d, league, event) + back;
    gpWashOff();
    wire();
    return;
  }
  // The second screen shows this copy: held for the TV, never a veiled game's.
  PBP_BIG.d = d;
  // The clubs' colours under the page (GP1), whichever layout draws on them.
  if (d) gpWashOn(league, d); else gpWashOff();
  // The game's chat: its button on every game page, whichever layout draws
  // below (js/chat.js keeps the conversation across redraws). Not on an old
  // game's page (engine/gamearchive): last month's game is read, not
  // watched, so it has no room, no card and no bar.
  if (d && d.archive) { if (typeof chatReset === "function") { chatReset(); chatFab(); } }
  else chatMount(league, event, d);
  // ONE CLOCK. Two draws in flight at once (the slate's own reload lands
  // while a poll is fetching) each armed a timer of their own, and from
  // then on the page polled twice as often as it said; the newest arming
  // replaces any other.
  const again = () => {
    if (_pbpTimer) clearTimeout(_pbpTimer);
    // An old game's final (engine/gamearchive) is drawn once: nothing on it
    // will change, and a poll every five seconds would ask for a file the
    // live loop pruned days ago.
    if (d && d.archive && (d.live || {}).state === "final") return;
    _pbpTimer = setTimeout(() => {
      _pbpTimer = null;
      if (state.view === "pbp") renderPbpPage(true);
    }, PBP_POLL_MS);
  };
  /* NOTHING NEW, NOTHING REDRAWN. The poll runs every five seconds and the
     box rewrites the file every eight to ten, so about every other poll
     brings back exactly what is on the screen; redrawing it anyway would
     reset the page under a reader's thumb for nothing. Only the timer's
     own polls skip — a tab, a toggle or "show all" always draws — and
     never for longer than half a minute, so the "updated … ago" line
     still shows a loop that has stopped writing. */
  const drawn = `${league}|${event}|${raw}|${JSON.stringify(strip)}`;
  if (tick === true && d && drawn === _pbpDrawn.key && Date.now() - _pbpDrawn.at < 30000) {
    again();
    return;
  }
  _pbpDrawn = { key: drawn, at: Date.now() };
  const stripHTML = pbpStripHTML(league, strip, event);
  // A chip counting down its last hour: the page's timer ticks it, whichever
  // way the page goes on to draw itself (each draws it synchronously).
  if (stripHTML.includes("data-pbp-count")) pbpCountStart();
  if (!d) {
    host.innerHTML = `${stripHTML}${lost ? outageHTML("this game") : emptySlate("stadium", "No play-by-play for this game yet",
      "The game's feed has nothing for it right now. A game in progress gets its plays "
      + "on the next pass; one that has not started has none yet; and if the feed was "
      + "unreachable, opening the game again in a minute asks it again.")}${back}`;
    wire();
    again();                                       // it may appear on the next pass
    return;
  }
  /* A FINISHED GAME SAYS FINAL (2026-10-25, PIT @ NO in London: the deep
     file's last write held the scoreboard at "Q4 0:34, live" under a play
     list that ended "End of Game", and the page read LIVE all afternoon).
     The league's fast scoreboard, already fetched for the strip, has the
     final; so does a play list whose last entry is the end of the game. */
  // Baseball's rows name a game by its game_pk (live_build), every other league's by its event_id.
  const fast = (strip || []).find((g) => String(g.event_id || g.game_pk) === String(event));
  const ended = ((d.plays || []).slice(-1)[0] || {}).event === "End of Game";
  if ((d.live || {}).state === "live" && ((!tvHeld.held && fast && (fast.live || {}).state === "final") || ended)) {
    // The game's own file is written once more after the end, later than the scoreboard: its last plays and the whole box score.
    // It is asked for until it says final too, for ten minutes at most (30 December 2026: a page left open stopped at the
    // scoreboard's word and kept the box score of a moment before the end).
    if (Date.now() - Date.parse(d.generated_at) < 10 * 60000) again();
    // The in-game win chance goes with the clock it was read at: a final
    // has no "99.9% with 0:34 left".
    d.live = { ...d.live, ...((fast || {}).live || {}), state: "final", period: "Final", clock: "", detail: "",
               win_prob: undefined };
  }
  const lv = d.live || {};
  // The league's board, when the visitor is standing on it: faces, the
  // park's facts, the weather, the live win-probability track.
  const boardGame = (state.sport === league && state.data)
    ? ((state.data.games || []).find((x) => x.home === d.home && x.away === d.away) || null) : null;
  const faces = pbpFaces(league);
  /* ONE PAGE FOR EVERY SPORT (gpPageHTML; the other sports on 2026-11-21 and
     baseball the same day): each league draws the football page's rooms, its
     own parts handed in (gpKit). js/gamecast.js holds the cards they share
     (the newest play, the leaders, the scoring) and baseball's pitch zone:
     loaded on the first game opened, and the page drawn again when it lands. */
  const tabs = GP_TABS;
  const tab = tabs.some(([k]) => k === _pbpTab) ? _pbpTab : lv.state === "live" ? "plays" : tabs[0][0];
  const GC = window.QBGamecast || null;
  if (!window.QBGamecast) {
    loadGamecast().then((mod) => { if (mod && state.view === "pbp") renderPbpPage(); });
  }
  /* A FINISHED GAME IS ITS RECORD, NOT ITS PICTURE (Ethan, 2026-10-30, the
     field circled on yesterday's Panthers @ Packers: "why do we have the
     game cast on this screen. It's just supposed to be the espn page with the
     past game data"). The field or the ballpark draws the play in progress;
     a final has none, so its page is ESPN's: the score, the recap, the
     leaders, the scoring and the tabs. */
  // WHAT IS OPEN NOW STAYS OPEN THROUGH THIS REDRAW (20 November 2026). A fold remembers its state from its
  // "toggle" event (gpWire), which comes a moment after the tap and never reaches a fold this line removes,
  // so the ⋯ menu a reader opened just before the live poll's redraw came back shut (the gate's spoiler test
  // caught it on a busy box). Each fold's state as it stands is kept first; a new game clears them all
  // (gpPageHTML, `_gpFor`).
  host.querySelectorAll("details[data-gp-key]").forEach((el) => _gpOpen.set(el.dataset.gpKey, el.open));
  // The sport's own parts (gpKit), and what this redraw must leave as it is (gpHoldTake).
  const kit = gpKit({ d, league, lv, GC, boardGame, faces, event });
  const held = gpHoldTake(host, `${league}:${event}`);
  host.innerHTML = gpPageHTML({ d, league, lv, tab, tabs, GC, boardGame, faces, stripHTML, back, event, kit });
  gpHoldGive(host, held);
  wire();
  gpWire(host);
  if (typeof kit.wire === "function") kit.wire(host);
  // An old game's final: our report on it, graded, under the score (pbpOurReportFill).
  if (d.archive && lv.state === "final") {
    const hero = host.querySelector(".pbp-hero");
    if (hero) hero.insertAdjacentHTML("afterend", `<div id="pbp-our-report"></div>`);
    pbpOurReportFill(league, d);
  }
  if (host.querySelector("[data-pbp-count]")) pbpCountStart();
  if (lv.state === "live" || pbpStartsSoon(lv)) again();
}

/* ======================================================================
   THE GAME PAGE IN THE CLUBS' COLOURS (Ethan, 2026-11-01, four screenshots
   of Apple Sports on Vikings @ Lions, live in the fourth: "Look at this live
   play by play and live box score and stat page, I want ours too look just
   like this. I love how they use the team color for the background").
   Drawn in our own style, with nothing of Apple's own (no logo, no button of
   theirs):

     - the page sits on the two clubs' colours, the away side's from the
       left and the home side's from the right, deepening to the page's own
       dark further down. The wash is the view's (gpWashOn), so every sport's
       page wears it, and the page is dark on it in either theme;
     - the score is big on the wash itself: each club its crest, its name and
       its record, the ball beside the side that has it (pbpBoardHTML);
     - football draws the field under the score: the yard numbers, each end
       zone in its club's colour, the drive so far, the line of scrimmage,
       the line to gain in yellow, and the down over it ("4th & 5 · DET 25");
     - the line score, period by period, under that;
     - the rooms behind tabs, as theirs: Stats (the odds, the team stats in
       the two colours, each side's box score, the game's facts), Play-By-
       Play (drive by drive, newest first), Standings (the two divisions),
       and ours beside them (Our picks);
     - scrolled past the score, a compact bar keeps the score, the clock,
       the field and the tabs at the top of the screen;
     - every card is a dark glass over the colours. No blur: a smooth
       gradient under it looks the same, and blur is what crashed his
       phone (styles.css, .topbar).
   ====================================================================== */
// OKLab lightness a wash colour is held under: white type reads on it at
// 4.5:1 or better (relative luminance about L cubed, 0.18 at 0.56), so the
// Lions' blue and the Vikings' purple stay theirs and a club's gold or
// orange is deepened to it.
const GP_DEEP_L = 0.56;
// Two clubs' colours closer than this in OKLab read as one wash.
const GP_APART = 0.1;
// A club the page has no colours for: a warm grey, never the site's gold.
const GP_GREY = "#3d3a36";
function gpDeep(c) {
  const [L, a, b] = pbpOklab(c);
  return pbpHex(pbpFromOklab([Math.min(L, GP_DEEP_L), a, b]));
}
/* A club's colours for the wash in the order it would use them: its first
   unless that is black (no colour to wash with), then the others with some
   hue, then the rest; each deepened until white reads on it. */
function gpClubWash(t) {
  const cs = [t.primary, t.secondary, t.tertiary, t.alt].map(pbpHexRgb).filter(Boolean);
  const black = (c) => pbpOklab(c)[0] < 0.2 && !pbpHued(c);
  const order = [...cs.slice(0, 1).filter((c) => !black(c)), ...cs.slice(1).filter((c) => pbpHued(c) && !black(c)),
                 ...cs.filter((c) => !black(c))];
  return [...new Set(order.map(gpDeep))];
}
function gpWashColours(league, d) {
  const table = teamsIn(league) || {};
  const far = (x, y) => {
    const p = pbpOklab(pbpHexRgb(x)), q = pbpOklab(pbpHexRgb(y));
    return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) >= GP_APART;
  };
  const homes = gpClubWash(table[d.home] || {}), aways = gpClubWash(table[d.away] || {});
  const home = homes[0] || GP_GREY;
  const away = aways.find((c) => far(c, home)) || aways[0] || GP_GREY;
  return { home, away };
}
/* The wash is the view's own layer, not the page's markup: every sport's
   page draws over it (gpPageHTML, and baseball's rooms), and leaving the view
   takes it away (app.js _switchViewNow). */
function gpWashOn(league, d) {
  const view = document.getElementById("view-pbp");
  if (!view) return;
  if (!view.querySelector(":scope > .gp-wash")) view.insertAdjacentHTML("afterbegin", `<div class="gp-wash" data-wash aria-hidden="true"></div>`);
  const { away, home } = gpWashColours(league, d);
  document.body.style.setProperty("--wa", away);
  document.body.style.setProperty("--wh", home);
  view.classList.add("gp-on");
  document.body.classList.add("gp-on");
  gpPin();
}
function gpWashOff() {
  const view = typeof document !== "undefined" && document.getElementById("view-pbp");
  if (view) view.classList.remove("gp-on");
  if (typeof document !== "undefined" && document.body) document.body.classList.remove("gp-on");
  const top = typeof document !== "undefined" && document.querySelector(".topbar");
  if (top) { top.style.removeProperty("--gp-x"); top.style.removeProperty("--gp-y"); }
}
/* ONE PICTURE ACROSS THE TOP (detail.css): the site's bar and the compact
   score bar paint the wash's own screen-sized picture, pinned to the
   screen's corner, so each needs to know where it sits on the screen.
   Measured on every draw (gpWashOn, gpWire) and again when the screen or
   the column changes size: the phone turned, the sidebar slid away. The
   compact bar slides up and down, never sideways, so where it rests is its
   row's sticky top. Beside its list (body.two-pane, detail.css BESIDE ITS
   LIST) that top is counted in the page's own pane, from inside its
   padding, and the pane rides up under the bar as the window scrolls past
   the league row: measured again on the window's scroll there. */
let _gpPinRO = null, _gpPinRaf = 0;
function gpPaneTop(view) {
  if (!document.body.classList.contains("two-pane")) return 0;
  return view.getBoundingClientRect().top + (parseFloat(getComputedStyle(view).paddingTop) || 0);
}
function gpPinSoon() {
  if (!_gpPinRaf) _gpPinRaf = requestAnimationFrame(() => { _gpPinRaf = 0; gpPin(); });
}
function gpPin() {
  const view = document.getElementById("view-pbp");
  if (!view || !view.classList.contains("gp-on")) return;
  const at = (el, y) => {
    const r = el.getBoundingClientRect();
    if (!r.width) return;
    el.style.setProperty("--gp-x", `${-Math.round(r.left)}px`);
    el.style.setProperty("--gp-y", `${-Math.round(y)}px`);
  };
  const top = document.querySelector(".topbar");
  if (top) at(top, 0);
  const bar = view.querySelector(".gp-compact"), stick = view.querySelector(".gp-stick");
  if (bar && stick) at(bar, (parseFloat(getComputedStyle(stick).top) || 0) + gpPaneTop(view));
  if (!_gpPinRO && typeof ResizeObserver !== "undefined") {
    _gpPinRO = new ResizeObserver(() => gpPin());
    _gpPinRO.observe(view);
    window.addEventListener("resize", gpPin);
    window.addEventListener("scroll", () => { if (document.body.classList.contains("two-pane")) gpPinSoon(); },
      { passive: true });
  }
}

// The bar's way back and the menu's three dots, drawn here: the icon set
// (app.js ICON_PATHS) has neither.
const GP_BACK_SVG = `<svg class="ic" viewBox="0 0 16 16" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2"
  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M10 3.5 5.5 8l4.5 4.5"/></svg>`;
const GP_MORE_SVG = `<svg class="ic" viewBox="0 0 16 16" width="18" height="18" fill="currentColor" aria-hidden="true"
  focusable="false"><circle cx="3.2" cy="8" r="1.5"/><circle cx="8" cy="8" r="1.5"/><circle cx="12.8" cy="8" r="1.5"/></svg>`;

/* ---------------- the field under the score ----------------
   Home's end zone on the left and away's on the right, the way the drive
   card, the drive chart and the ground's picture all draw the field on
   this page (gamecast fieldSVG; the picture's camera is fixed), each end
   zone named. `yard` counts from the home goal line (gamecast spotWord:
   under fifty is home's half). Only while the ball is live and the feed
   has its spot (`gpFieldModel`); between plays the big field stays with no
   ball on it (`gpFieldIdle`). A game not started and a final draw none. */
const GP_FD_W = 1000, GP_FD_EZ = 1000 / 12;
const gpFieldX = (y) => GP_FD_EZ + Number(y) * (GP_FD_W - 2 * GP_FD_EZ) / 100;
function gpFieldModel(d, league, lv) {
  if (!PBP_FOOTBALL.has(league) || lv.state !== "live" || liveHoldWord(lv)) return null;
  const los = Number(lv.yard_line);
  if (lv.yard_line == null || !isFinite(los) || los < 0 || los > 100) return null;
  const off = lv.possession || (d.drive || {}).team || "";
  const dir = off && off === d.home ? 1 : off && off === d.away ? -1 : 0;
  if (!dir) return null;
  // The scoreboard's words for the next snap ("4th & 5 at DET 25"); "& Goal"
  // is the goal line itself (gamecast nextSnap reads them the same way).
  const m = /^(.*?)\s+at\s+/.exec(String(lv.detail || ""));
  const g = /&\s*(goal|\d+)/i.exec(m ? m[1] : "");
  const goal = !!(g && /goal/i.test(g[1]));
  const gain = !g ? null : goal ? (dir > 0 ? 100 : 0) : Math.max(0, Math.min(100, los + dir * Number(g[1])));
  const dr = d.drive && d.drive.team === off ? d.drive : null;
  const start = dr && dr.start_yard_line != null && isFinite(Number(dr.start_yard_line)) ? Number(dr.start_yard_line) : null;
  const words = String(lv.detail || "").replace(/\s+at\s+/, " · ").trim();
  return { los, dir, off, gain, goal, start, words, dr };
}
/* THE FIELD STAYS UP BETWEEN PLAYS (25 December 2026; the owner, just after a field goal: "the live page isn't showing the
   field"). The feed has no spot after a score, on a kickoff and through a hold, and the whole field went with it. It is
   drawn with no ball and no lines then, and says what it waits for: a spot is never guessed. */
function gpFieldIdle(d, league, lv) {
  if (!PBP_FOOTBALL.has(league) || lv.state !== "live") return null;
  return { los: null, start: null, gain: null, words: liveHoldWord(lv) || "Waiting for the next snap" };
}
const gpF = (v) => Number(v).toFixed(1);
function gpFieldSVG(m, d, mini) {
  const H = mini ? 34 : 112, X = gpFieldX, top = mini ? 4 : 32, foot = H - (mini ? 4 : 8);
  let lines = "", nums = "";
  for (let y = 10; y <= 90; y += 10) {
    lines += `M${gpF(X(y))} ${top}V${foot}`;
    if (!mini) nums += `<text class="gp-fd-num" x="${gpF(X(y))}" y="24">${y > 50 ? 100 - y : y}</text>`;
  }
  const ez = (side, x0) => `<rect class="gp-fd-ez ${side}" x="${gpF(x0)}" y="0" width="${gpF(GP_FD_EZ)}" height="${H}"/>`
    + (mini ? "" : `<text class="gp-fd-ezt" x="${gpF(x0 + GP_FD_EZ / 2)}" y="${gpF(H / 2 + 9)}">${escapeHtml(d[side] || "")}</text>`);
  const mid = mini ? H / 2 : (top + foot) / 2;
  let band = "";
  if (m.start != null && Math.abs(m.start - m.los) >= 1) {
    const a = X(m.start), b = X(m.los), bh = mini ? 10 : 24;
    band = `<rect class="gp-fd-drive" x="${gpF(Math.min(a, b))}" y="${gpF(mid - bh / 2)}" width="${gpF(Math.abs(a - b))}" height="${bh}" rx="${bh / 2}"/>`;
  }
  const xl = X(m.los);
  const gain = m.gain != null ? `<line class="gp-fd-gain" x1="${gpF(X(m.gain))}" y1="${top - (mini ? 2 : 4)}" x2="${gpF(X(m.gain))}" y2="${foot + 2}"/>` : "";
  const los = `<line class="gp-fd-los" x1="${gpF(xl)}" y1="${top - (mini ? 2 : 4)}" x2="${gpF(xl)}" y2="${foot + 2}"/>`;
  const rx = mini ? 13 : 21, ry = mini ? 8 : 12.5;
  const ball = `<g class="gp-fd-ball" transform="translate(${gpF(xl)} ${gpF(mid)})"><ellipse rx="${rx}" ry="${ry}"/>`
    + `<path d="M${gpF(-rx * 0.45)} 0H${gpF(rx * 0.45)}M${gpF(-rx * 0.2)} ${gpF(-ry * 0.4)}v${gpF(ry * 0.8)}M${gpF(rx * 0.2)} ${gpF(-ry * 0.4)}v${gpF(ry * 0.8)}"/></g>`;
  const label = `${m.words || "Ball"} — ${m.off} has the ball${m.gain != null && !m.goal ? ", the line to gain in yellow" : ""}`;
  return `<svg class="gp-fd${mini ? " mini" : ""}" viewBox="0 0 ${GP_FD_W} ${H}" role="img" aria-label="${escapeAttr(label)}">`
    + `<rect class="gp-fd-turf" x="0" y="0" width="${GP_FD_W}" height="${H}"/>${ez("home", 0)}${ez("away", GP_FD_W - GP_FD_EZ)}`
    + `<path class="gp-fd-yl" d="${lines}"/><path class="gp-fd-fifty" d="M${gpF(X(50))} ${top}V${foot}"/>${nums}${band}${gain}${los}${ball}</svg>`;
}
/* ---------------- the field, in 3D ----------------
   THE FIELD AS A CAMERA SEES IT (Ethan, 2026-11-16, with FanDuel's tracker
   beside ours: "I like fanduels render and how it looks 3d. I want ours too
   look like that"; the night before, on the drawn field the Last play card
   had then: "the goal posts are off compared too the field"). That field
   leaned its yard lines to fake depth and stood its posts upright on top,
   so nothing tied the two together.

   Here every mark is a point on a real field, in yards: X from the home end
   line (-10) to the away end line (110), as the strip's spots run (0 is the
   home goal line); Y from the near sideline (0) to the far one (53⅓); Z up.
   All of it goes through one pinhole camera standing behind the near
   sideline at midfield, 87 yards back and 48 up, held level with the
   picture shifted down onto the field, the way an architect's camera keeps
   a building's walls straight. So the far sideline is narrower than the
   near one, the yard lines run to one vanishing point, the posts stand
   straight up, and they stand where a field's do: their bases two yards
   behind each end line and the crossbar ten feet up over it, because they
   are drawn by the same camera as the grass under them. Paint
   on the grass (the numbers, the names in the end zones, the logo at
   midfield) is set letter by letter on the camera's local slope there, so
   the far letters shrink as the field does. */
const GP3_W = 160 / 3;                                    // 53⅓ yards, sideline to sideline
//: Where the camera stands: midfield, behind the near sideline, and how high.
const GP3_CAM = { x: 50, back: 87, up: 48 };
function gp3(x, y, z = 0) {
  const depth = y + GP3_CAM.back;
  return [1000 * (x - GP3_CAM.x) / depth, 1000 * (GP3_CAM.up - z) / depth];
}
//: The camera's slope at a point on the grass: screen units per yard along X and along Y.
function gp3J(x, y) {
  const p = gp3(x, y), a = gp3(x + 0.01, y), b = gp3(x, y + 0.01);
  return [(a[0] - p[0]) / 0.01, (a[1] - p[1]) / 0.01, (b[0] - p[0]) / 0.01, (b[1] - p[1]) / 0.01, p[0], p[1]];
}
//: The post: its base two yards behind the end line, the crossbar ten feet up over
//: the end line, 18½ feet wide, the uprights 35 feet above it (NFL rule 1, section 2).
const GP3_POST = { back: 2, bar: 10 / 3, half: 18.5 / 6, up: 35 / 3, pad: 2.2 };
const GP3_BOX = (() => {
  const pts = [[-14, -4, -2.5], [114, -4, -2.5], [-14, GP3_W + 4, 0], [114, GP3_W + 4, 0],
               [-10 - GP3_POST.back, GP3_W / 2 - GP3_POST.half, GP3_POST.bar + GP3_POST.up],
               [110 + GP3_POST.back, GP3_W / 2 + GP3_POST.half, GP3_POST.bar + GP3_POST.up]].map(([x, y, z]) => gp3(x, y, z));
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const x0 = Math.min(...xs) - 8, y0 = Math.min(...ys) - 8;
  return { x0, y0, w: Math.max(...xs) + 8 - x0, h: Math.max(...ys) + 14 - y0 };
})();
function gpField3dSVG(m, d, league) {
  const f = (v) => v.toFixed(1);
  const P = (x, y, z = 0) => gp3(x, y, z).map(f).join(" ");
  const quad = (x0, x1, y0, y1, z = 0) => `M${P(x0, y0, z)}L${P(x1, y0, z)}L${P(x1, y1, z)}L${P(x0, y1, z)}Z`;
  const W = GP3_W, mid = W / 2;
  // Paint on the grass: `k` yards to the font's em, turned `turn` quarter-turns
  // from reading along +X with its top toward the far sideline.
  const paint = (x, y, k, turn, txt, cls, extra = "") => {
    const [a, b, c, dd, e, g] = gp3J(x, y);
    const R = [[1, 0, 0, -1], [0, 1, 1, 0], [-1, 0, 0, 1], [0, -1, -1, 0]][turn];
    const ux = R[0] * k, uy = R[1] * k, vx = R[2] * k, vy = R[3] * k;   // text's right and down, in yards
    const mtx = [a * ux + c * uy, b * ux + dd * uy, a * vx + c * vy, b * vx + dd * vy, e, g].map((v) => +v.toFixed(3));
    return `<text class="${cls}" transform="matrix(${mtx.join(" ")})"${extra}>${txt}</text>`;
  };
  // The turf: five-yard bands mown light and dark, the end zones in the clubs' colours.
  let turf = "";
  for (let x = 0; x < 100; x += 5) turf += `<path class="gp3-mow${(x / 5) % 2 ? " b" : ""}" d="${quad(x, x + 5, 0, W)}"/>`;
  const zone = (side, x0) => {
    const name = String(teamNameIn(league, d[side]) || d[side] || "").toUpperCase();
    const cx = x0 + 5, n = name.length, step = Math.min(3.9, (W - 8) / Math.max(1, n));
    const k = Math.min(5.2, step * 1.25);
    let letters = "";
    // Along the end zone, tops toward its end line: home's read up the field, away's down it.
    [...name].forEach((ch, i) => {
      const t = (i - (n - 1) / 2) * step;
      letters += side === "home" ? paint(cx + k * 0.36, mid + t, k, 1, escapeHtml(ch), "gp3-ezt")
        : paint(cx - k * 0.36, mid - t, k, 3, escapeHtml(ch), "gp3-ezt");
    });
    return `<path class="gp3-ez ${side}" d="${quad(x0, x0 + 10, 0, W)}"/>${letters}`;
  };
  // The white paint: the yard lines narrowing with the field, the goal lines wider.
  let lines = "";
  for (let x = 5; x < 100; x += 5) lines += quad(x - 0.13, x + 0.13, 0, W);
  const goals = quad(-0.22, 0.22, 0, W) + quad(99.78, 100.22, 0, W);
  const border = quad(-10, 110, -0.3, 0) + quad(-10, 110, W, W + 0.3) + quad(-10.3, -10, -0.3, W + 0.3) + quad(110, 110.3, -0.3, W + 0.3);
  let ticks = "";
  for (let x = 1; x < 100; x++) {
    if (x % 5 === 0) continue;
    for (const [y0, y1] of [[0.4, 1.1], [23.25, 23.92], [29.41, 30.08], [W - 1.1, W - 0.4]]) ticks += quad(x - 0.07, x + 0.07, y0, y1);
  }
  // The numbers, 2 yards tall, their tops 9 yards in from each sideline; the
  // arrows point to the nearer goal. The far side's read from the far sideline.
  let nums = "";
  for (let x = 10; x <= 90; x += 10) {
    const v = String(x > 50 ? 100 - x : x);
    for (const [y, turn] of [[8, 0], [W - 8, 2]]) {
      const s = turn ? -1 : 1;
      const cls = turn ? "gp3-num far" : "gp3-num";
      nums += paint(x - 1.05 * s, y - 0.85 * s, 2.7, turn, v[0], cls) + paint(x + 1.05 * s, y - 0.85 * s, 2.7, turn, v[1], cls);
      if (x !== 50) {
        const ax = x < 50 ? x - 2.35 : x + 2.35, dir = x < 50 ? -1 : 1;
        nums += `<path class="gp3-arrow${turn ? " far" : ""}" d="M${P(ax + dir * 0.75, y)}L${P(ax - dir * 0.15, y - 0.45)}L${P(ax - dir * 0.15, y + 0.45)}Z"/>`;
      }
    }
  }
  // The home club's mark at midfield, painted on the grass.
  const logo = typeof logoUrl === "function" ? logoUrl(d.home, league, 64) : "";
  let mark = "";
  if (logo) {
    const [a, b, c, dd, e, g] = gp3J(50, mid), s = 9;
    mark = `<image class="gp3-logo" href="${safeHref(logo)}" x="-0.5" y="-0.5" width="1" height="1" preserveAspectRatio="xMidYMid meet"`
      + ` transform="matrix(${[a * s, b * s, -c * s, -dd * s, e, g].map((v) => +v.toFixed(3)).join(" ")})"/>`;
  }
  // The drive, a ribbon in the offence's colour down the middle of the field
  // from where it started to the ball; the line of scrimmage, the line to
  // gain and the ball.
  // It fades in from the start, so it reads the way the offence is going.
  const [fx0] = m.start != null ? gp3(m.start, mid) : [0], [fx1] = gp3(m.los, mid);
  const band = m.start != null && Math.abs(m.start - m.los) >= 1
    ? `<linearGradient id="gp3-fade" gradientUnits="userSpaceOnUse" x1="${f(fx0)}" y1="0" x2="${f(fx1)}" y2="0">`
      + `<stop class="gp3-fade" offset="0" stop-opacity=".18"/><stop class="gp3-fade" offset="1" stop-opacity=".9"/></linearGradient>`
      + `<path class="gp3-drive" fill="url(#gp3-fade)" d="${quad(Math.min(m.start, m.los), Math.max(m.start, m.los), mid - 2.6, mid + 2.6)}"/>`
      + `<path class="gp3-drive-start" d="${quad(m.start - 0.3, m.start + 0.3, mid - 2.6, mid + 2.6)}"/>` : "";
  const bar = (x, cls, glow) => `<path class="${glow}" d="${quad(x - 0.9, x + 0.9, 0, W)}"/><path class="${cls}" d="${quad(x - 0.3, x + 0.3, 0, W)}"/>`;
  const gain = m.gain != null && !m.goal ? bar(m.gain, "gp3-gain", "gp3-gain-glow") : "";
  const los = m.los == null ? "" : bar(m.los, "gp3-los", "gp3-los-glow");
  // The ball sits on the line, lifted off the grass over its own shadow, in
  // a ring of light on the turf so the eye finds it at a glance.
  const J = gp3J(m.los == null ? 50 : m.los, mid), s = Math.hypot(J[0], J[1]), [bx, by] = gp3(m.los == null ? 50 : m.los, mid, 1.2);
  const ring = (r, cls) => `<ellipse class="${cls}" cx="${f(J[4])}" cy="${f(J[5])}" rx="${f(s * r)}" ry="${f(Math.abs(J[3]) * r)}"/>`;
  const ball = m.los == null ? "" : ring(5.5, "gp3-halo") + ring(2.1, "gp3-shadow")
    + `<g class="gp3-ball" transform="translate(${f(bx)} ${f(by)}) scale(${f(s / 7)})">`
    + `<ellipse rx="15" ry="9.5"/><path class="gp3-ball-hi" d="M-9 -4.5Q0 -8.6 9 -4.5"/>`
    + `<path d="M-6 0H6M-3 -3.4v6.8M0 -3.4v6.8M3 -3.4v6.8"/></g>`;
  // The posts: a padded base behind the end line, the gooseneck forward to it,
  // the crossbar over it and the uprights.
  const post = (xEnd, out) => {
    const xb = xEnd + out * GP3_POST.back, zb = GP3_POST.bar, zt = zb + GP3_POST.up, h = GP3_POST.half;
    const neck = `M${P(xb, mid, 0)}L${P(xb, mid, zb - 0.7)}Q${P(xb, mid, zb)} ${P(xEnd + out * 1.2, mid, zb)}L${P(xEnd, mid, zb)}`;
    const frame = `M${P(xEnd, mid - h, zt)}L${P(xEnd, mid - h, zb)}L${P(xEnd, mid + h, zb)}L${P(xEnd, mid + h, zt)}`;
    const [px, py] = gp3(xb, mid, 0), [, ty] = gp3(xb, mid, GP3_POST.pad), pw = Math.hypot(...gp3J(xb, mid).slice(0, 2)) * 1.1;
    return `<ellipse class="gp3-shadow" cx="${f(px)}" cy="${f(py)}" rx="${f(pw * 1.6)}" ry="${f(pw * 0.5)}"/>`
      + `<path class="gp3-post-back" d="${neck}${frame}"/><path class="gp3-post" d="${neck}${frame}"/>`
      + `<rect class="gp3-pad" fill="url(#gp3-padfill)" x="${f(px - pw / 2)}" y="${f(ty)}" width="${f(pw)}" height="${f(py - ty)}" rx="${f(pw / 2)}"/>`;
  };
  const B = GP3_BOX;
  const [, nearY] = gp3(50, -4), [, farY] = gp3(50, W + 4);
  const label = m.los == null ? `The field — ${m.words}` : `${m.words || "Ball"} — ${m.off} has the ball${m.gain != null && !m.goal ? ", the line to gain in yellow" : ""}`;
  return `<svg class="gp-fd gp3" viewBox="${f(B.x0)} ${f(B.y0)} ${f(B.w)} ${f(B.h)}" role="img" aria-label="${escapeAttr(label)}">`
    + `<defs><linearGradient id="gp3-depth" gradientUnits="userSpaceOnUse" x1="0" y1="${f(farY)}" x2="0" y2="${f(nearY)}">`
    + `<stop offset="0" stop-color="#000" stop-opacity=".34"/><stop offset=".55" stop-color="#000" stop-opacity=".08"/>`
    + `<stop offset="1" stop-color="#fff" stop-opacity=".05"/></linearGradient>`
    + `<linearGradient id="gp3-padfill" x1="0" x2="1"><stop offset="0" stop-color="#1c2a44"/><stop offset=".45" stop-color="#3f5a8c"/>`
    + `<stop offset="1" stop-color="#16213a"/></linearGradient>`
    + `<filter id="gp3-soft" x="-20%" y="-200%" width="140%" height="500%"><feGaussianBlur stdDeviation="9"/></filter></defs>`
    + `<ellipse class="gp3-under" cx="0" cy="${f(nearY + 6)}" rx="${f(B.w * 0.46)}" ry="16" filter="url(#gp3-soft)"/>`
    + `<path class="gp3-edge" d="M${P(-14, -4, 0)}L${P(114, -4, 0)}L${P(114, -4, -2.5)}L${P(-14, -4, -2.5)}Z"/>`
    + `<path class="gp3-apron" d="${quad(-14, 114, -4, W + 4)}"/>`
    + `<path class="gp3-turf" d="${quad(-10, 110, 0, W)}"/>${turf}${zone("home", -10)}${zone("away", 100)}`
    + `<path class="gp3-depth" d="${quad(-14, 114, -4, W + 4)}" fill="url(#gp3-depth)"/>`
    + mark + band
    + `<path class="gp3-paint" d="${lines}${goals}${border}"/><path class="gp3-tick" d="${ticks}"/>${nums}`
    + `${gain}${los}${ball}${post(-10, -1)}${post(110, 1)}`
    + `<path class="gp3-rim" d="M${P(-14, -4, 0)}L${P(114, -4, 0)}"/></svg>`;
}

function gpDriveWords(dr) {
  const n = Number(dr.plays || dr.offensive_plays || 0), y = Number(dr.yards || 0);
  return [`${n} play${n === 1 ? "" : "s"}`, `${y} yard${y === 1 ? "" : "s"}`, dr.elapsed || ""].filter(Boolean).join(", ");
}
function gpFieldHTML(d, league, lv) {
  const m = gpFieldModel(d, league, lv) || gpFieldIdle(d, league, lv);
  if (!m) return "";
  const drive = m.dr ? `<div class="gp-fd-foot">${escapeHtml(teamNameIn(league, m.off))} drive · ${escapeHtml(gpDriveWords(m.dr))}</div>` : "";
  return `<div class="gp-field" style="--off:var(${m.off === d.home ? "--wh" : "--wa"})">
      ${m.words ? `<div class="gp-fd-words">${escapeHtml(m.words)}</div>` : ""}
      ${gpField3dSVG(m, d, league)}${drive}</div>`;
}

/* ---------------- the line score ----------------
   Period by period, the scoreboard's total last. The summary's own line
   (livescore_build pbp_doc `linescores`, every sport since 2026-11-01);
   a football or hockey file written before it is read off its plays, each
   period's last score less the one before, and the newest period takes
   whatever the scoreboard has that the plays have not caught up to. A
   period with no play on file cannot be read, and then there is no line
   rather than a wrong one. */
//: College basketball (2026-11-13): two halves.
const GP_REG = { nfl: 4, cfb: 4, nba: 4, wnba: 4, nhl: 3, cbb: 2, mlb: 9 };
function gpLinesFromPlays(d, lv) {
  const last = {};
  (d.plays || []).forEach((p) => {
    if (p && p.period != null && p.away_score != null && p.home_score != null && isFinite(Number(p.period))) last[Number(p.period)] = p;
  });
  const pers = Object.keys(last).map(Number);
  if (!pers.length) return null;
  const away = [], home = [];
  let a0 = 0, h0 = 0;
  for (let k = 1; k <= Math.max(...pers); k++) {
    const p = last[k];
    if (!p) return null;
    const a = Number(p.away_score), h = Number(p.home_score);
    away.push(a - a0); home.push(h - h0);
    a0 = a; h0 = h;
  }
  const ta = Number(lv.away_score), th = Number(lv.home_score);
  if (lv.away_score != null && lv.home_score != null && isFinite(ta) && isFinite(th)) {
    away[away.length - 1] += ta - a0;
    home[home.length - 1] += th - h0;
  }
  return away.concat(home).some((v) => !isFinite(v) || v < 0) ? null : { away, home };
}
function gpLines(d, league, lv) {
  const ls = d.linescores || {};
  const own = (t) => (Array.isArray(ls[t]) ? ls[t].map(Number) : null);
  const away = own(d.away), home = own(d.home);
  if (away && home && (away.length || home.length)) return { away, home };
  if (league === "mlb") return gpBaseballLines(d, lv);
  return GP_REG[league] && league !== "nba" && league !== "wnba" && league !== "cbb" ? gpLinesFromPlays(d, lv) : null;
}
function gpPeriodNow(league, lv) {
  if (lv.state !== "live") return 0;
  const p = String(lv.period || "");
  const q = /(\d+)/.exec(p);
  if (/OT/i.test(p)) return (GP_REG[league] || 4) + (q ? Number(q[1]) : 1);
  return q ? Number(q[1]) : 0;
}
function gpLineHTML(d, league, lv) {
  if (lv.state !== "live" && lv.state !== "final") return "";
  const L = gpLines(d, league, lv);
  if (!L) return "";
  const reg = GP_REG[league] || 4;
  const n = Math.max(reg, L.away.length, L.home.length);
  const cols = Array.from({ length: n }, (_, i) => i + 1);
  const name = (k) => (k <= reg || league === "mlb" ? String(k) : league === "nhl" && k > reg + 1 ? "SO" : k === reg + 1 ? "OT" : `${k - reg}OT`);
  const now = gpPeriodNow(league, lv);
  const done = lv.state === "final";
  const tot = (ha) => (ha === "home" ? lv.home_score : lv.away_score);
  // The period being played is what the ones before it leave of the score: the periods ride in the play file, a step behind the scoreboard ("7" in
  // the first quarter and 9 in all, 30 December 2026; read between two play files 16 of 94 sides did not add up, 13 of the NBA's 44).
  if (now && league !== "mlb") ["away", "home"].forEach((ha) => {
    const left = Number(tot(ha)) - L[ha].slice(0, now - 1).reduce((n, v) => n + v, 0);
    if (L[ha].length >= now && tot(ha) != null && left >= 0) L[ha][now - 1] = left;
  });
  const win = done && Number(lv.home_score) !== Number(lv.away_score)
    ? (Number(lv.home_score) > Number(lv.away_score) ? "home" : "away") : "";
  const row = (ha) => `<tr class="${win && win !== ha ? "lost" : ""}"><th scope="row"><span class="gp-ls-team">${teamMarkIn(league, d[ha], 20)}<span>${
    escapeHtml(d[`${ha}_abbr`] || d[ha] || "")}</span></span></th>${cols.map((k) => {
      const v = L[ha][k - 1];
      return `<td${k === now ? ' class="now"' : ""}>${v == null || (!done && k > now && now) ? "" : escapeHtml(String(v))}</td>`;
    }).join("")}<td class="t">${tot(ha) == null ? "" : escapeHtml(String(tot(ha)))}</td></tr>`;
  return `<div class="card gp-line"><table class="gp-ls">
      <thead><tr><th scope="col"><span class="gp-sr">Team</span></th>${cols.map((k) =>
        `<th scope="col"${k === now ? ' class="now"' : ""}>${name(k)}</th>`).join("")}<th scope="col" class="t">${league === "mlb" ? "R" : "T"}</th></tr></thead>
      <tbody>${row("away")}${row("home")}</tbody></table></div>`;
}

/* ---------------- the compact bar ----------------
   Scrolled past the score, the score stays: both crests and numbers, the
   clock, the field and the tabs, held at the top of the screen (a sticky
   row of no height, so it takes no room until it shows). Shown and hidden
   by watching the big score leave the screen (gpWire), and drawn already
   shown on a redraw while the reader is down the page, so the five-second
   poll never flickers it. Its tabs join it only once the page's own tabs
   have gone under it, so the two rows never show at once. */
let _gpStuck = false, _gpTabsStuck = false, _gpObs = null, _gpTabsObs = null;
function gpClockWord(league, lv) {
  if (lv.state === "final") { const x = /\d*OT|SO$/i.exec(String(lv.period || "")); return x ? `Final/${x[0]}` : "Final"; }
  if (lv.state !== "live") return pbpTime(lv.start_time) || "";
  const hold = liveHoldWord(lv);
  if (hold) return hold.split(/\s[—-]\s/)[0];
  return liveSaid(lv).join(" ").trim();
}
function gpCompactHTML(d, league, lv, tabs, tab, kit) {
  const tos = gpTimeouts(d, league, lv);
  const side = (ha) => {
    const s = ha === "home" ? lv.home_score : lv.away_score;
    const mark = teamMarkIn(league, d[ha], 24);
    const fl = gpFlashFor(d, league, ha);
    return `<span class="gp-c-side ${ha}${fl ? " gp-td" : ""}"${fl ? ` style="--td-t:-${Math.round(fl.t)}ms"` : ""}>${
      tos ? `<span class="gp-c-crest">${mark}${gpTimeoutsHTML(tos[ha], tos.total, "gp-c-tos")}</span>` : mark}<b>${
      s != null ? escapeHtml(String(s)) : "–"}</b>${fl ? gpTdWordHTML(league, d, ha, false, fl.word) : ""}</span>`;
  };
  const m = gpFieldModel(d, league, lv);
  // The down and the spot ride under the clock, so the top of the screen
  // says them wherever the page is scrolled (the drive card below no
  // longer repeats them; gamecast driveViewHTML `top`). Another sport's
  // line there is its own (`down`: hockey's power play).
  const words = (m && m.words) || (kit || {}).down || "";
  const down = words ? `<span class="gp-c-down">${escapeHtml(words)}</span>` : "";
  return `<div class="gp-stick"><div class="gp-compact${_gpStuck ? " on" : ""}${_gpTabsStuck ? " tabs-on" : ""}"${_gpStuck ? "" : " inert"}>
      <div class="gp-c-row"><button type="button" class="gp-c-back" data-gp-back aria-label="${escapeAttr(pbpBack().label.replace(/^←\s*/, ""))}">${GP_BACK_SVG}</button>
        ${side("away")}<span class="gp-c-mid">${escapeHtml(gpClockWord(league, lv))}${down}</span>${side("home")}<span class="gp-c-end"></span></div>
      ${m ? `<div class="gp-c-field" style="--off:var(${m.off === d.home ? "--wh" : "--wa"})">${gpFieldSVG(m, d, true)}</div>` : ""}
      <div class="gp-c-tabs" role="tablist">${tabs.map(([k, label]) => `<button type="button" role="tab" class="gp-ctab${k === tab ? " active" : ""}"
        aria-selected="${k === tab}" data-pbp-tab="${k}" data-gp-jump>${label}</button>`).join("")}</div>
    </div></div>`;
}
/* How far below the screen the compact bar's two watchers count as in
   (gpWire): further than any page here runs. */
const GP_IN_BELOW = "100000px";

function gpWire(host) {
  if (_gpObs) { _gpObs.disconnect(); _gpObs = null; }
  if (_gpTabsObs) { _gpTabsObs.disconnect(); _gpTabsObs = null; }
  const hero = host.querySelector(".gp .pbp-hero"), bar = host.querySelector(".gp-compact");
  const tabRow = host.querySelector(".gp .pbp-tabs");
  if (!hero || !bar) return;
  const set = (on) => {
    if (on === _gpStuck && bar.classList.contains("on") === on) return;
    _gpStuck = on;
    bar.classList.toggle("on", on);
    bar.inert = !on;
  };
  gpPin();
  // Each watches one line across the top of the screen, and everything
  // below that line counts as in (the root runs GP_IN_BELOW down past the
  // screen): only gone up past it is out. Watching the screen alone, a
  // jump from below it to above it in one go (the place a page puts back,
  // a tab picked in the bar) never crosses anything, and nothing fires.
  // BESIDE ITS LIST THE LINE IS THE PANE'S (14 December 2026; the owner's open iPhone Duo on its side, the game's tabs
  // half drawn under its bar). The two lines are 96px and 84px down the screen, which is where a window that scrolls
  // puts the bar. Beside a list the page scrolls in its own pane, whose top is 113px down (the top bar and the league
  // row), with the bar pinned there: the page's own row of tabs went up under the bar, out of sight but still "in"
  // until it passed a line above the pane, so for a stretch of scrolling neither row of tabs showed, only the page
  // row's foot peeking out under the bar. There the pane is the root, and each line is where the bar's score row
  // ends: under it a row is gone. A pane's top, not the screen's, wherever it stands.
  const pane = document.body.classList.contains("two-pane") ? host.closest(".view") : null;
  const ctabs = bar.querySelector(".gp-c-tabs");
  const rowH = pane ? Math.max(40, Math.round(bar.offsetHeight - (ctabs ? ctabs.offsetHeight : 0))) : 0;
  const line = (px) => (pane ? { root: pane, rootMargin: `-${rowH}px 0px ${GP_IN_BELOW} 0px` }
    : { rootMargin: `-${px}px 0px ${GP_IN_BELOW} 0px` });
  if (typeof IntersectionObserver !== "undefined") {
    _gpObs = new IntersectionObserver((es) => {
      const e = es[es.length - 1];
      if (!e.boundingClientRect.height) return;        // the view is hidden: keep what it shows
      set(!e.isIntersecting);
    }, line(96));
    _gpObs.observe(hero);
    if (tabRow) {
      _gpTabsObs = new IntersectionObserver((es) => {
        const e = es[es.length - 1];
        if (!e.boundingClientRect.height) return;
        _gpTabsStuck = !e.isIntersecting;
        bar.classList.toggle("tabs-on", _gpTabsStuck);
      }, line(84));
      _gpTabsObs.observe(tabRow);
    }
  }
  const back = bar.querySelector("[data-gp-back]");
  if (back) back.addEventListener("click", () => { const b = document.getElementById("pbp-back"); if (b) b.click(); });
  // A tab chosen from the bar opens at its top, under the bar: in the page's own pane beside its list (body.two-pane),
  // which scrolls where the window does not.
  if (_gpJump) {
    _gpJump = false;
    const tabs = host.querySelector(".gp .pbp-tabs");
    const pane = document.body.classList.contains("two-pane") ? host.closest(".view") : null;
    const lift = (bar.offsetHeight || 0) + 8;
    if (tabs && pane) {
      const to = tabs.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop - lift;
      pane.scrollTo(0, Math.max(0, to));
    } else if (tabs) window.scrollTo(0, Math.max(0, tabs.getBoundingClientRect().top + window.scrollY - lift));
  }
  // The ⋯ menu closes on a tap anywhere else, as a menu does.
  if (!window._gpMoreBound) {
    window._gpMoreBound = true;
    document.addEventListener("click", (e) => {
      const open = document.querySelector(".gp-more[open]");
      if (open && !open.contains(e.target)) open.open = false;
    });
  }
  // What a reader opened stays open through the poll's redraws (a drive, a
  // long box score), and what they closed stays closed.
  if (!host._gpToggle) {
    host._gpToggle = true;
    host.addEventListener("toggle", (e) => {
      const k = e.target && e.target.dataset && e.target.dataset.gpKey;
      if (k) _gpOpen.set(k, e.target.open);
    }, true);
  }
}
let _gpJump = false;
const _gpOpen = new Map();
const gpOpenAttr = (key, dflt) => ((_gpOpen.has(key) ? _gpOpen.get(key) : dflt) ? " open" : "");

/* ---------------- the ⋯ menu ----------------
   The page's own switches, out of the way of the score: watching on TV (the
   delay and the second screen), hiding the score for later, the lock
   screen. Nothing in it, no button. */
function gpMoreHTML(d, league, event) {
  const lv = d.live || {};
  const inner = `${pbpTvHTML(d)}${pbpSpoilHTML(d, league, event)}${lockGameHTML(league, { event_id: event, home: d.home, away: d.away, live: lv })}`;
  if (!inner.trim()) return "";
  return `<details class="gp-more" data-gp-key="more"${gpOpenAttr("more", false)}><summary class="gp-more-btn" aria-label="More for this game">${GP_MORE_SVG}</summary>
      <div class="gp-more-panel">${inner}</div></details>`;
}

/* ---------------- Stats ----------------
   Theirs top to bottom: the odds, the team stats, each side's box score,
   the game's facts. Ours folded in where they belong: the win chance with
   the odds, the pressure rates beside the stats, the injuries and the crew
   with the facts. A final opens on its scoring plays — the record of the
   game (Ethan, 2026-10-30: "the espn page with the past game data"). */
function gpStatsHTML(d, league, boardGame, faces, GC, kit) {
  const k = kit || {};
  const lv = d.live || {};
  const scoring = lv.state === "final" && GC && GC.scoring
    ? `${GC.scoring(d, league)}${GC.leaders ? GC.leaders(d, league, faces) : ""}` : "";
  // The win chance through the game: with the plays while the ball is live
  // (gpPlaysHTML), here once it is over, as the record of how it swung.
  const win = lv.state === "live" ? "" : `${pbpWinChartHTML(d, league, boardGame)}${
    pbpWinIsOurs(d, league) ? "" : pbpModelWinProbHTML(d)}`;
  // A sport's own count of the game stands in for the summary's (hockey's,
  // off the league's events: `teamStats`, `boxes`), and what only it has
  // follows the box scores (`statsExtra`: a shot chart's zones, the trends).
  return `${scoring}${gpOddsHTML(d, league, boardGame)}${win}${k.teamStats != null ? k.teamStats : gpTeamStatsHTML(d, league)}${
    k.boxes != null ? k.boxes : `${gpBoxHTML(d, league, faces, "away")}${gpBoxHTML(d, league, faces, "home")}`}${
    pbpFantasyHTML(d, league)}${k.statsExtra || ""}${
    pbpPressureHTML(d, league, boardGame)}${gpInfoHTML(d, league, boardGame)}${
    pbpCrewHTML(d, league, boardGame)}${gpInjuriesHTML(d, league)}`;
}

/* The odds: spread, total and moneyline a side, as a book's card prints
   them. Live, the newest in-game quote the live pull kept (app.js
   liveLineOf, the same reading as the game cards: every spread the home
   side's, signed); before the game, the board's pregame numbers; after it,
   the line it closed at (the opener when no close was kept). The line track
   (opened → now) under it. */
function gpOddsHTML(d, league, g) {
  if (!g) return "";
  const lv = d.live || {};
  const num = (v) => (v != null && v !== "" && isFinite(Number(v)) ? Number(v) : null);
  const price = (v) => (num(v) ? num(v) : null);
  let sp = null, total = null, aMl = null, hMl = null, tag = "";
  const L = lv.state === "live" && typeof liveLineOf === "function" ? liveLineOf(g) : null;
  const open = g.line_open || null;
  if (L) {
    sp = num(L.spread); total = price(L.total); aMl = price(L.away_ml); hMl = price(L.home_ml);
    tag = `Live${L.books ? ` · ${L.books} books` : ""}`;
  } else if (lv.state !== "live" && lv.state !== "final") {
    const s = g.spread_posted === false ? null : num(g.spread);
    sp = s == null ? null : g.favorite ? (g.favorite === g.home ? -Math.abs(s) : Math.abs(s)) : s;
    total = g.total_posted === false ? null : price(g.total);
    aMl = price(g.away_ml); hMl = price(g.home_ml);
    tag = "Pregame";
  } else if (lv.state === "final" && open && open.close) {
    // A FINISHED GAME'S LINE IS ITS CLOSE (step ADT; on this card, step AIC): the line the Record grades it against,
    // as the game cards show it (app.js closedLine), the opener under it.
    const c = open.close;
    sp = num(c.spread_home); total = price(c.total); aMl = price(c.away_ml); hMl = price(c.home_ml);
    tag = "Closing line";
  } else if (open) {
    sp = num(open.spread_home); total = price(open.total); aMl = price(open.away_ml); hMl = price(open.home_ml);
    tag = "Opening line";
  }
  if (lv.state === "live" && !L && sp == null) tag = "No live line yet";
  if (sp == null && total == null && aMl == null && hMl == null && !g.line_track) return "";
  const spTxt = (v) => (v == null ? "—" : v === 0 ? "PK" : `${v < 0 ? MINUS : "+"}${Math.abs(v).toFixed(1)}`);
  const ml = (v) => (v == null ? "—" : american(v));
  const row = (ha) => {
    const home = ha === "home";
    return `<tr><th scope="row"><span class="gp-ls-team">${teamMarkIn(league, d[ha], 20)}<span>${escapeHtml(d[`${ha}_abbr`] || d[ha] || "")}</span></span></th>
      <td>${spTxt(sp == null ? null : home ? sp : -sp)}</td><td>${total == null ? "—" : `${home ? "U" : "O"} ${total}`}</td><td>${ml(home ? hMl : aMl)}</td></tr>`;
  };
  const opened = open && tag !== "Opening line" && num(open.spread_home) != null
    ? `<p class="gp-note">Opened ${escapeHtml(open.spread_home < 0 ? d.home : d.away)} ${MINUS}${Math.abs(open.spread_home).toFixed(1)}${
        price(open.total) ? ` · total ${open.total}` : ""}</p>` : "";
  const track = g.line_track && typeof lineTrackHTML === "function" ? `<div class="gp-odds-track">${lineTrackHTML(g)}</div>` : "";
  const table = sp != null || total != null || aMl != null || hMl != null ? `<table class="gp-odds">
      <thead><tr><th scope="col"><span class="gp-sr">Team</span></th><th scope="col">Spread</th><th scope="col">Total</th><th scope="col">Money</th></tr></thead>
      <tbody>${row("away")}${row("home")}</tbody></table>` : "";
  return `<div class="card gp-card gp-oddscard"><div class="gp-card-head"><b>Betting odds</b><span>${escapeHtml(tag)}</span></div>
      ${table}${opened}${track}</div>`;
}

/* Team stats in the two colours: the away value, the stat, the home value,
   and a bar a side growing out from the middle, the bigger number filling
   its half. The football card leads with the stats people look for and
   folds the rest under "More". A rate is compared as a rate ("3-9" third
   downs is a third), a clock as seconds, "5-40" penalties by their count;
   anything else that is not a bare number has no bar. */
const GP_TS_KEY = ["firstDowns", "totalYards", "netPassingYards", "rushingYards", "thirdDownEff", "fourthDownEff",
                   "redZoneAttempts", "turnovers", "totalPenaltiesYards", "sacksYardsLost", "possessionTime"];
const GP_TS_READ = { thirdDownEff: "rate", fourthDownEff: "rate", redZoneAttempts: "rate", completionAttempts: "rate",
                     possessionTime: "clock", totalPenaltiesYards: "first", sacksYardsLost: "first",
                     "fieldGoalsMade-fieldGoalsAttempted": "rate", "threePointFieldGoalsMade-threePointFieldGoalsAttempted": "rate",
                     "freeThrowsMade-freeThrowsAttempted": "rate" };
/* The other sports' lead rows (2026-11-21, one page for every sport), in the
   order their own box scores are read; the rest fold under "More", as
   football's do. A shooting line reads as its rate with the makes and tries
   beside it ("55% 42/77": GP_TS_PCT), and a few of the summary's labels are
   said in plainer words (GP_TS_WORD). */
const GP_TS_HOOPS = ["fieldGoalsMade-fieldGoalsAttempted", "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                     "freeThrowsMade-freeThrowsAttempted", "totalRebounds", "assists", "totalTurnovers", "steals", "blocks",
                     "pointsInPaint", "fastBreakPoints", "largestLead"];
const GP_TS_LEAD = { nba: GP_TS_HOOPS, wnba: GP_TS_HOOPS, cbb: GP_TS_HOOPS,
                     nhl: ["shotsTotal", "faceoffPercent", "powerPlayGoals", "powerPlayOpportunities", "hits", "blockedShots",
                           "takeaways", "giveaways", "penaltyMinutes"] };
const GP_TS_PCT = new Set(["fieldGoalsMade-fieldGoalsAttempted", "threePointFieldGoalsMade-threePointFieldGoalsAttempted",
                           "freeThrowsMade-freeThrowsAttempted"]);
const GP_TS_WORD = { "fieldGoalsMade-fieldGoalsAttempted": "Field goals", "threePointFieldGoalsMade-threePointFieldGoalsAttempted": "3-pointers",
                     "freeThrowsMade-freeThrowsAttempted": "Free throws", totalTurnovers: "Turnovers", pointsInPaint: "Points in the paint",
                     fastBreakPoints: "Fast break points", largestLead: "Largest lead", shotsTotal: "Shots on goal",
                     faceoffPercent: "Faceoff %", powerPlayGoals: "Power play goals", powerPlayOpportunities: "Power plays",
                     blockedShots: "Blocked shots", penaltyMinutes: "Penalty minutes" };
function gpStatNum(name, v) {
  const s = String(v == null ? "" : v).trim();
  const how = GP_TS_READ[name];
  if (how === "rate") { const m = /^(\d+)\s*[-/]\s*(\d+)$/.exec(s); return m ? (Number(m[2]) ? Number(m[1]) / Number(m[2]) : 0) : null; }
  if (how === "clock") { const m = /^(\d+):(\d{2})$/.exec(s); return m ? Number(m[1]) * 60 + Number(m[2]) : null; }
  if (how === "first") { const m = /^(\d+)/.exec(s); return m ? Number(m[1]) : null; }
  return /^-?\d+(\.\d+)?%?$/.test(s) ? parseFloat(s) : null;
}
function gpTeamStatsHTML(d, league) {
  const ts = d.team_stats || {};
  const A = ts[d.away] || [], H = ts[d.home] || [];
  if (!A.length && !H.length) {
    const own = typeof pbpTotalsHTML === "function" ? pbpTotalsHTML(d, league) : "";
    return own ? `<div class="card gp-card"><div class="gp-card-head"><b>Team stats</b></div>${own}</div>` : "";
  }
  const byName = (rows) => { const m = new Map(); rows.forEach((r) => { const k = r.name || r.label; if (k && !m.has(k)) m.set(k, r); }); return m; };
  const a = byName(A), h = byName(H);
  const names = [...new Set([...a.keys(), ...h.keys()])];
  const lead = PBP_FOOTBALL.has(league) ? GP_TS_KEY.filter((k) => names.includes(k))
    : GP_TS_LEAD[league] ? GP_TS_LEAD[league].filter((k) => names.includes(k)) : names.slice(0, 8);
  const rest = names.filter((k) => !lead.includes(k));
  // "42-77" as its rate, the makes and tries beside it; anything else as the summary wrote it.
  const shown = (k, v) => {
    const m = GP_TS_PCT.has(k) ? /^(\d+)\s*[-/]\s*(\d+)$/.exec(String(v).trim()) : null;
    return m ? `${Number(m[2]) ? Math.round((100 * Number(m[1])) / Number(m[2])) : 0}%<small>${m[1]}/${m[2]}</small>` : escapeHtml(String(v));
  };
  const row = (k) => {
    const ra = a.get(k), rh = h.get(k);
    const av = ra ? ra.value : "—", hv = rh ? rh.value : "—";
    return gpTsRowHTML(GP_TS_WORD[k] || (ra || rh).label || k, shown(k, av), shown(k, hv), gpStatNum(k, av), gpStatNum(k, hv));
  };
  return gpTsCardHTML(d, league, lead.map(row).join(""), rest.map(row).join(""));
}
/* One row and one card for every sport's team stats: the two values (markup
   already: a rate carries its makes and tries), the stat's name between
   them, and a bar a side where the two can be compared (`x`, `y`: numbers,
   or null for none). A sport that counts its own game (hockey, off the
   league's events) builds its rows with these too. */
function gpTsRowHTML(label, av, hv, x, y) {
  let bars = "";
  if (x != null && y != null && x >= 0 && y >= 0) {
    const top = Math.max(x, y) || 1;
    // Whole class names, built first: a name written straight onto a
    // template ("a${…}") reads as a run-time prefix to the room check
    // (tests/test_a_rooms_styles_are_its_own).
    const ca = x >= y && x > 0 ? "a lead" : "a", ch = y >= x && y > 0 ? "h lead" : "h";
    bars = `<div class="gp-ts-bars" aria-hidden="true"><span class="${ca}"><i style="width:${Math.round((x / top) * 100)}%"></i></span><span class="${ch}"><i style="width:${Math.round((y / top) * 100)}%"></i></span></div>`;
  }
  return `<div class="gp-ts"><div class="gp-ts-row"><b>${av}</b><span>${escapeHtml(label)}</span><b>${hv}</b></div>${bars}</div>`;
}
function gpTsCardHTML(d, league, lead, rest) {
  const more = rest ? `<details class="gp-more-stats" data-gp-key="ts-more"${gpOpenAttr("ts-more", false)}><summary>More team stats</summary>${
    rest}</details>` : "";
  return `<div class="card gp-card gp-tscard"><div class="gp-card-head gp-ts-head"><span class="gp-ls-team">${teamMarkIn(league, d.away, 22)}<span>${
    escapeHtml(d.away_abbr || d.away || "")}</span></span><b>Team stats</b><span class="gp-ls-team home"><span>${escapeHtml(d.home_abbr || d.home || "")}</span>${
    teamMarkIn(league, d.home, 22)}</span></div>${lead}${more}</div>`;
}

/* Each side's box score, a card a club: its groups in the order a box score
   is read (passing, rushing, receiving, the kicking game, the defence),
   each a table under its own name, a player's first initial and surname so
   a phone has room for the numbers. A long group (the defence) shows its
   first eight and folds the rest. */
const GP_BOX_ORDER = ["passing", "rushing", "receiving", "kicking", "punting", "kickReturns", "puntReturns",
                      "interceptions", "fumbles", "defensive"];
const GP_BOX_TITLE = { passing: "Passing", rushing: "Rushing", receiving: "Receiving", kicking: "Kicking", punting: "Punting",
  kickReturns: "Kick returns", puntReturns: "Punt returns", interceptions: "Interceptions", fumbles: "Fumbles", defensive: "Defense",
  forwards: "Forwards", defenses: "Defense", goalies: "Goalies" };
const GP_BOX_LABEL = { TOT: "TCKL", SACKS: "SACK", "QB HTS": "QBH", HT: "HIT", BS: "BLK" };
const GP_BOX_ROWS = 8;
function gpShortName(n) {
  const parts = String(n || "").trim().split(/\s+/);
  if (parts.length < 2) return String(n || "");
  return `${parts[0][0]}. ${parts.slice(1).join(" ")}`;
}
/* THE OTHER SPORTS' BOX SCORES (2026-11-21, one page for every sport). The
   summary's basketball table is one group with no name and fourteen columns,
   and its hockey tables twenty-one in the order the feed lists them; each
   is read here in the order its own box score is (GP_BOX_COLS), basketball's
   as its starters and its bench (the summary marks a starter). */
const GP_BOX_HOOPS = ["MIN", "PTS", "REB", "AST", "FG", "3PT", "FT", "STL", "BLK", "TO", "PF", "+/-"];
const GP_BOX_SKATER = ["G", "A", "SOG", "+/-", "TOI", "HT", "BS", "PIM"];
const GP_BOX_COLS = { "": GP_BOX_HOOPS, forwards: GP_BOX_SKATER, defenses: GP_BOX_SKATER, goalies: ["SA", "SV", "GA", "SV%", "TOI"] };
function gpBoxHTML(d, league, faces, ha) {
  const team = d[ha];
  const box = (d.box || []).find((b) => b && b.team === team);
  if (!box || !(box.groups || []).length) return "";
  const rank = (g) => { const i = GP_BOX_ORDER.indexOf(String(g.name || "")); return i < 0 ? GP_BOX_ORDER.length : i; };
  const groups = [];
  box.groups.slice().sort((x, y) => rank(x) - rank(y)).forEach((g) => {
    const rows = (g.rows || []).filter((r) => (r.stats || []).some((s) => s && s !== "--"));
    if (!rows.length) return;
    const all = g.labels || [], name = String(g.name || "");
    // The columns this table reads, where the sport has an order of its own; else the summary's, as they come.
    const want = GP_BOX_COLS[name] && !PBP_FOOTBALL.has(league) ? GP_BOX_COLS[name].filter((l) => all.includes(l)) : null;
    const labels = want && want.length ? want : all;
    const at = labels.map((l) => all.indexOf(l));
    const cut = (list, key, title) => ({ key, title, labels: labels.map((l) => GP_BOX_LABEL[l] || l),
      rows: list.map((r) => ({ name: r.name || "", pos: r.pos || "", cells: at.map((i) => (r.stats || [])[i]) })) });
    const title = GP_BOX_TITLE[name] || titleCaseWords(name);
    const starters = rows.filter((r) => r.starter);
    if (!name && starters.length && starters.length < rows.length) {
      groups.push(cut(starters, `${ha}-starters`, "Starters"), cut(rows.filter((r) => !r.starter), `${ha}-bench`, "Bench"));
    } else groups.push(cut(rows, `${ha}-${name}`, title || "Players"));
  });
  return gpBoxCardHTML(league, team, groups, PBP_FOOTBALL.has(league));
}
/* One card for a side's box score, whichever sport's and whoever counted it
   (the summary's, above; hockey's own, off the league's box: js/rinkcast.js):
   each group a compact table under its own name, `labels` its columns and
   each row a name, a position and its `cells`; a long group shows its first
   eight and folds the rest. `short` writes a first initial and the surname
   (football's, so a phone has room for the numbers). */
function gpBoxCardHTML(league, team, groups, short) {
  const tables = (groups || []).map((g) => {
    const rows = g.rows || [];
    if (!rows.length) return "";
    const tr = (r) => `<tr><th scope="row" title="${escapeAttr(r.name || "")}">${escapeHtml(short ? gpShortName(r.name) : (r.name || ""))}${
      r.pos ? ` <span class="gp-pos">${escapeHtml(r.pos)}</span>` : ""}</th>${(g.labels || []).map((_l, i) =>
        `<td>${escapeHtml((r.cells || [])[i] == null ? "—" : trueMinus(r.cells[i]))}</td>`).join("")}</tr>`;
    const head = `<thead><tr><th scope="col">${escapeHtml(g.title || "")}</th>${(g.labels || []).map((l) => `<th scope="col">${escapeHtml(l)}</th>`).join("")}</tr></thead>`;
    const key = `bx-${g.key}`;
    const extra = rows.length > GP_BOX_ROWS ? `<details class="gp-bx-more" data-gp-key="${escapeAttr(key)}"${gpOpenAttr(key, false)}><summary>All ${rows.length}</summary>
        <div class="gp-bx-wrap"><table class="gp-bx">${head}<tbody>${rows.slice(GP_BOX_ROWS).map(tr).join("")}</tbody></table></div></details>` : "";
    return `<div class="gp-bx-wrap"><table class="gp-bx">${head}<tbody>${rows.slice(0, GP_BOX_ROWS).map(tr).join("")}</tbody></table></div>${extra}`;
  }).filter(Boolean).join("");
  if (!tables) return "";
  return `<div class="card gp-card gp-boxcard"><div class="gp-card-head"><span class="gp-ls-team">${teamMarkIn(league, team, 24)}<b>${
    escapeHtml(teamNameIn(league, team))}</b></span><span>Box score</span></div>${tables}</div>`;
}
function titleCaseWords(s) {
  return String(s || "").replace(/([a-z])([A-Z])/g, "$1 $2").replace(/^./, (c) => c.toUpperCase());
}

/* The game's facts: when, on what, where, and the weather the board has. */
function gpInfoHTML(d, league, g) {
  const lv = d.live || {};
  const rows = [];
  const t = Date.parse(lv.start_time || "");
  if (isFinite(t)) {
    let when = "";
    try { when = tzTime(t, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" }); } catch (e) { when = pbpTime(lv.start_time); }
    if (when) rows.push(["Time", when]);
  }
  const tv = [...(d.tv || []), ...(d.tv_local || [])].filter((x, i, all) => x && all.indexOf(x) === i);
  if (tv.length) rows.push(["TV", tv.join(", ")]);
  const v = d.venue || {}, park = (g || {}).stadium || (g || {}).park || {};
  const where = v.name ? [v.name, [v.city, v.state].filter(Boolean).join(", ")].filter(Boolean).join(" · ")
    : (park.name || (typeof venueWords === "function" ? venueWords((g || {}).venue) : "") || "");
  if (where) rows.push(["Location", where]);
  const wx = (g || {}).weather || {};
  if (wx.dome) rows.push(["Weather", "Indoors"]);
  else if (wx.temp_f != null) {
    rows.push(["Weather", [`${Math.round(wx.temp_f)}°F`, wx.wind_mph != null ? `wind ${Math.round(wx.wind_mph)} mph${wx.wind_dir ? ` ${wx.wind_dir}` : ""}` : ""]
      .filter(Boolean).join(", ")]);
  }
  const ref = ((g || {}).officials || {}).referee;
  if (ref) rows.push(["Referee", ref]);
  if (!rows.length) return "";
  return `<div class="card gp-card gp-info"><div class="gp-card-head"><b>Game information</b></div>
      <dl class="gp-info-list">${rows.map(([k, val]) => `<div><dt>${escapeHtml(k)}</dt><dd>${escapeHtml(String(val))}</dd></div>`).join("")}</dl></div>`;
}
function gpInjuriesHTML(d, league) {
  const body = typeof pbpInjuriesHTML === "function" ? pbpInjuriesHTML(d, league) : "";
  if (!body || /No designations listed/.test(body)) return "";
  return `<div class="card gp-card"><div class="gp-card-head"><b>Injuries</b><span>both clubs</span></div>${body}</div>`;
}

/* ---------------- Play-By-Play ----------------
   Drive by drive, newest first, under the quarter it began in: each drive
   its crest, how it ended, the play that ended it in our words and "10
   plays, 49 yards, 4:52", the score it left; open it for every play. The
   drive on now is open. While the ball is live the tracking leads, as it
   did above the tabs before: Call it (the free guess at the next play),
   the drive card running its snaps, the ground's picture of the same drive
   (pbpParkHTML, one clock with the card), the last play, and the win chance
   with the room's read of it; then the whole game's drive chart over the
   list. */
function gpPeriodWord(league, n) {
  const k = Number(n) || 0, reg = GP_REG[league] || 4;
  if (!k) return "";
  if (league === "mlb") return `${pbpOrd(k)} inning`;
  if (k <= reg) return `${pbpOrd(k)} ${league === "nhl" ? "period" : league === "cbb" ? "half" : "quarter"}`;
  return k === reg + 1 ? "Overtime" : `${k - reg}OT`;
}
/* …and for this game: hockey's fifth period is the shootout in the regular
   season (the league's own game type, 3 in the playoffs, where it is a
   second overtime). */
function gpPeriodName(league, n, d) {
  if (league === "nhl" && Number(n) > 4 && Number(((d || {}).rink || {}).game_type || 2) !== 3) return "Shootout";
  return gpPeriodWord(league, n);
}
function gpDrivesHTML(d, league) {
  const lv = d.live || {};
  const drives = (d.drives || []).slice().reverse();
  if (!drives.length) return `<div class="card">${panelEmpty("Nothing has happened yet.")}</div>`;
  let at = null;
  return drives.map((dr, i) => {
    const per = Number(dr.period) || 0;
    const head = per !== at ? `<div class="gp-q">${escapeHtml(gpPeriodWord(league, per))}</div>` : "";
    at = per;
    const rows = (dr.plays || []).filter(Boolean);
    const n = dr.offensive_plays || rows.length;
    const now = i === 0 && lv.state === "live" && !dr.result;
    const result = driveResultWord(dr) || (dr.scoring ? "Score" : rows.some((p) => p.turnover) ? "Turnover" : now ? "Drive in progress" : "");
    const snaps = rows.filter((p) => p.kind === "football" && footballWords(p, d).snap);
    const key = snaps.find((p) => p.scoring) || snaps[snaps.length - 1];
    const words = key ? (typeof footballLine === "function" ? footballLine(key, d) : footballWords(key, d).title) : "";
    const last = rows.slice().reverse().find((p) => p.away_score != null && p.home_score != null) || {};
    const score = last.away_score != null ? `<span class="gp-dr-score"><span>${escapeHtml(d.away_abbr || d.away || "")} <b>${last.away_score}</b></span><span>${
      escapeHtml(d.home_abbr || d.home || "")} <b>${last.home_score}</b></span></span>` : "";
    const id = `dr-${dr.id || `${per}-${i}`}`;
    const tone = /turnover|interception|fumble|safety|downs/i.test(result) ? " bad" : dr.scoring ? " score" : now ? " live" : "";
    return `${head}<details class="card gp-dr${tone}" data-gp-key="${escapeAttr(id)}"${gpOpenAttr(id, now)}>
        <summary class="gp-dr-head">${teamMarkIn(league, dr.team, 28)}
          <span class="gp-dr-t"><b>${escapeHtml(result || teamNameIn(league, dr.team))}</b>${words ? `<span class="gp-dr-play">${escapeHtml(words)}</span>` : ""}
            <span class="gp-dr-meta">${n} play${n === 1 ? "" : "s"}, ${Number(dr.yards || 0)} yard${Number(dr.yards) === 1 ? "" : "s"}${dr.elapsed ? `, ${escapeHtml(dr.elapsed)}` : ""}</span></span>
          ${score}</summary>
        ${/* The newest play on top, as the rail reads (app.js pbpGroups); the
             drive's key play and its score above are read in game order. */
          playsHTML({ plays: rows.slice().reverse(), home: d.home, away: d.away, league, room: pbpRoom(d, league) })
          || `<p class="rail-quiet">No plays yet.</p>`}</details>`;
  }).join("");
}
/* PERIOD BY PERIOD, FOR A SPORT WITH NO DRIVES (2026-11-21, one page for every
   sport). Football's plays fold into its drives; a basketball or hockey game
   has none, and listed whole it runs four hundred rows down the page. So
   each period is the card a drive is: its name, what each side scored in
   it, how many plays, the score it left; open it for every play, the newest
   on top, in the same rows a drive's are (app.js playsHTML). The period
   being played is open, and what a reader opens stays open through the
   poll. `o.plays` are the rows when the sport reads a feed of its own
   (hockey's, the league's events), and `o.say` its words for one (js/
   hoopscast.js, js/rinkcast.js); without them the game file's own. */
function gpPeriodsHTML(d, league, o) {
  const opt = o || {};
  const lv = d.live || {};
  const plays = (opt.plays || d.plays || []).filter((p) => p && p.event && Number(p.period) > 0);
  if (!plays.length) return `<div class="card">${panelEmpty("Nothing has happened yet.")}</div>`;
  const pers = [...new Set(plays.map((p) => Number(p.period)))].sort((x, y) => x - y);
  // The score each period left, read off its plays in order (a period with
  // no score on any row leaves the one before it).
  const left = {};
  let a = 0, h = 0;
  pers.forEach((per) => {
    plays.forEach((p) => {
      if (Number(p.period) === per && p.away_score != null && p.home_score != null) { a = Number(p.away_score); h = Number(p.home_score); }
    });
    left[per] = [a, h];
  });
  const newest = pers[pers.length - 1];
  // The newest period catches up with the scoreboard, as the line score does.
  if (lv.away_score != null && lv.home_score != null && isFinite(Number(lv.away_score)) && isFinite(Number(lv.home_score))) {
    left[newest] = [Math.max(left[newest][0], Number(lv.away_score)), Math.max(left[newest][1], Number(lv.home_score))];
  }
  const aw = d.away_abbr || d.away || "", hm = d.home_abbr || d.home || "";
  const reg = GP_REG[league] || 4;
  return pers.slice().reverse().map((per) => {
    const rows = plays.filter((p) => Number(p.period) === per);
    const now = per === newest && lv.state === "live";
    const [ta, th] = left[per], [pa, ph] = left[pers[pers.indexOf(per) - 1]] || [0, 0];
    // A shootout's are its tries that went in (rinkcast.js rowOf's `made`): no goals of the game, and it stood at 0 to 0 however many did.
    const tries = rows.some((p) => p.made != null), went = (t) => rows.filter((p) => p.made && p.team === t).length;
    const name = gpPeriodName(league, per, d);
    const mark = per <= reg || league === "mlb" ? String(per) : name === "Shootout" ? "SO" : per === reg + 1 ? "OT" : `${per - reg}OT`;
    const id = `per-${per}`;
    return `<details class="card gp-dr${now ? " live" : ""}" data-gp-key="${id}"${gpOpenAttr(id, now)}>
        <summary class="gp-dr-head"><span class="gp-dr-per" aria-hidden="true">${escapeHtml(mark)}</span>
          <span class="gp-dr-t"><b>${escapeHtml(name.charAt(0).toUpperCase() + name.slice(1))}</b><span class="gp-dr-play">${
            escapeHtml(tries ? `${aw} ${went(d.away)}, ${hm} ${went(d.home)}` : `${aw} ${ta - pa}, ${hm} ${th - ph}`)}</span>
            <span class="gp-dr-meta">${rows.length} play${rows.length === 1 ? "" : "s"}</span></span>
          <span class="gp-dr-score"><span>${escapeHtml(aw)} <b>${ta}</b></span><span>${escapeHtml(hm)} <b>${th}</b></span></span></summary>
        ${playsHTML({ plays: rows.slice().reverse(), home: d.home, away: d.away, home_abbr: d.home_abbr, away_abbr: d.away_abbr, league,
                      room: opt.room === false ? "" : pbpRoom(d, league), say: opt.say })
          || `<p class="rail-quiet">No plays yet.</p>`}</details>`;
  }).join("");
}
/* THE PLAY-BY-PLAY TAB, LIVE (Ethan, 2026-11-01, with another app's drive
   card: "It's cool too look at (ours) but it's still hard to understand
   exactly what's happening in the game so we need to fix that and make it
   less confusing"). One card says what is happening (gamecast.js
   driveViewHTML): the drive, the down, the ball on a field in the clubs'
   colours with the last play drawn on it, and that play in words with the
   people in it. It replaces the bar chart of the drive, the strip that
   said "Ball on" again, and the Last play card of its own. Ethan's
   photograph keeps its place under the win chance, running the drive on
   their render as before.
   EACH THING ONCE (Ethan, 2026-11-15, on the live NE @ DET page: "we dont
   need the drive chart since we have one at the top of the screen. go look
   through the live page bc it seems likes there is alot of repeated
   stuff"). While the ball is live the field under the score (gpFieldHTML,
   and its small copy at the top of the screen, gpCompactHTML) says the
   down, the spot and the drive. So, while the game is on: no drive chart
   (a final keeps it, with no field above it); the card heads itself with
   the last play and leaves out the down, the spot and the drive line;
   the photograph leaves out its own "Ball on" strip; and the card's win
   chip goes when our Win probability card is drawn below it. */
/* ---------------- the play right now ----------------
   While the game is on, under the score: the play in words with the people
   in it (gamecast driveView, no field of its own: the strip under the score
   says where the ball is and the drive, `top`), and the win chance after it
   — the chart through the game and our number. A game not being played has
   none of it. ONE FIELD (Ethan, 2026-11-15, circling the stadium photograph
   with the play drawn on it and its "Ball on" strip: "remove this since we
   have the other field"): the strip under the score is the page's field. */
function gpNowHTML(d, league, faces, boardGame, GC, top, kit) {
  if ((d.live || {}).state !== "live") return "";
  const g = GC || {};
  // Our number now, unless the line through the game is ours already and says it (`pbpWinIsOurs`).
  const ours = pbpWinIsOurs(d, league) ? "" : pbpModelWinProbHTML(d);
  // Football's card is its drive's (gamecast driveView); another sport's is
  // the same card with its own words in it (gpKit `now`).
  const card = kit && kit.now != null ? kit.now : g.driveView ? g.driveView(d, league, faces, { top, win: !!ours }) : "";
  return `${card}${pbpWinChartHTML(d, league, boardGame)}${ours}`;
}

/* ---------------- Play-By-Play ----------------
   The game so far, drive by drive, newest first (gpDrivesHTML); a final
   opens on its drive chart (Ethan, 2026-10-30: "the espn page with the past
   game data"). The play in progress is above the tabs (gpNowHTML). */
function gpPlaysHTML(d, league, GC, kit) {
  // A sport with no drives reads period by period (gpPeriodsHTML): its own rows and its own words where it has them.
  if (!PBP_FOOTBALL.has(league)) return gpPeriodsHTML(d, league, { plays: (kit || {}).rows, say: (kit || {}).say });
  const chart = (d.live || {}).state !== "live" && GC && GC.gameChart ? GC.gameChart(d, league) : "";
  return `${chart}${gpDrivesHTML(d, league)}`;
}

/* ---------------- Standings ----------------
   The two clubs' divisions, as the league's standings page counts them
   (data/standings_<league>.json, the file the pressure card already
   reads): wins, losses, ties where there are any, the percentage, points
   for and against, the streak; the two clubs in this game lit. A league
   counted as one table (college) shows the two clubs' own rows. */
function gpStandingsHTML(d, league) {
  const st = typeof _standingsCache !== "undefined" ? _standingsCache[league] : undefined;
  if (st === undefined) {
    if (typeof loadStandings === "function") {
      loadStandings(league).then(() => { if (state.view === "pbp" && _pbpTab === "standings") renderPbpPage(); });
    }
    return `<div class="card"><p class="rail-quiet">Loading the standings…</p></div>`;
  }
  const mine = (t) => t.team === d.home || t.team === d.away;
  const groups = ((st || {}).groups || []).filter((g) => (g.teams || []).some(mine));
  if (!groups.length) return `<div class="card">${panelEmpty("No standings on file for this league yet.")}</div>`;
  const hockey = league === "nhl";
  const pct = (t) => { const g = (t.wins || 0) + (t.losses || 0) + (t.ties || 0); return g ? ((t.wins || 0) + (hockey ? 0 : (t.ties || 0) / 2)) / g : 0; };
  const pctTxt = (v) => (v >= 1 ? "1.000" : v.toFixed(3).replace(/^0/, ""));
  const strk = (n) => (!n ? "—" : n > 0 ? `W${n}` : `L${-n}`);
  return groups.map((g) => {
    const all = (g.teams || []).slice().sort((x, y) => (x.rank || 99) - (y.rank || 99));
    const big = all.length > 20;
    const teams = big ? all.filter(mine) : all;
    const ties = !hockey && teams.some((t) => t.ties);
    const cols = hockey ? ["W", "L", "OTL", "PTS", "DIFF", "STRK"] : ["W", "L", ...(ties ? ["T"] : []), "PCT", "PF", "PA", "STRK"];
    const cell = (t, c) => {
      const diff = Math.round((t.points_for || 0) - (t.points_against || 0));
      switch (c) {
        case "W": return t.wins || 0;
        case "L": return t.losses || 0;
        case "T": case "OTL": return t.ties || 0;
        case "PTS": return 2 * (t.wins || 0) + (t.ties || 0);
        case "PCT": return pctTxt(pct(t));
        case "PF": return Math.round(t.points_for || 0);
        case "PA": return Math.round(t.points_against || 0);
        case "DIFF": return `${diff > 0 ? "+" : diff < 0 ? MINUS : ""}${Math.abs(diff)}`;
        default: return strk(t.streak);
      }
    };
    const rows = teams.map((t) => `<tr class="${mine(t) ? "on" : ""}"><th scope="row"><span class="gp-ls-team">${big && t.rank ? `<i class="gp-rank">${t.rank}</i>` : ""}${
      teamMarkIn(league, t.team, 20)}<span>${escapeHtml(teamNameIn(league, t.team))}</span></span></th>${cols.map((c) => `<td>${escapeHtml(String(cell(t, c)))}</td>`).join("")}</tr>`).join("");
    return `<div class="card gp-card gp-stand"><div class="gp-card-head"><b>${escapeHtml(big ? "Records" : (g.label || "Standings"))}</b>${
      st.season ? `<span>${escapeHtml(String(st.season))} season</span>` : ""}</div>
      <div class="gp-bx-wrap"><table class="gp-st"><thead><tr><th scope="col">Team</th>${cols.map((c) => `<th scope="col">${c}</th>`).join("")}</tr></thead>
      <tbody>${rows}</tbody></table></div></div>`;
  }).join("");
}

/* ---------------- Our picks ----------------
   The boards' picks on this game as the Live tab words them, tracked, and
   the way to the full game page for the lines, the props, the long shots. */
function gpPicksHTML(d, league, boardGame) {
  const door = boardGame ? `<button type="button" class="btn ghost gp-door" id="pbp-game-door" data-gid="${escapeAttr(gameId(boardGame))}">Full game page — lines, props, long shots →</button>` : "";
  return `${typeof pbpPropsHTML === "function" ? pbpPropsHTML(d, league) : ""}${door}`;
}

/* ======================================================================
   ONE PAGE FOR EVERY SPORT (Ethan, 2026-11-21: "go work on the nba and CFB
   and all other sports live page to try to match nfl. We have put a lot of
   work into nfls live page and nfl in general so all sports in all aspects
   should be trying to match nfl and that should be automatic when we do any
   visual changes and anything in that aspect").

   The football page WAS one of three. Basketball and hockey each drew a page
   of their own (js/hoopscast.js, js/rinkcast.js): a scoreboard, an arena and
   three cards with tabs of their own, restyled by hand to look like this one
   (css: "basketball, hockey: the same score on the wash"), so nothing done
   here ever reached them: no bar that stays when you scroll, no ⋯ menu, no
   card for the play right now, no Standings, a footer in the middle of the
   page. Now every sport is drawn by gpPageHTML (baseball too, the same day), top to bottom
   as football's is, and a sport brings only what is its own (gpKit):

     stage       the picture under the score (football's field, basketball's
                 and hockey's arenas);
     now         the newest play, in words, on the card every sport's is
                 drawn on (gamecast nowCardHTML);
     rows, say   its plays, where it reads a feed of its own (hockey's, the
                 league's events), and its words for one. Football's
                 Play-By-Play is its drives; the others read period by
                 period (gpPeriodsHTML), and the list beside the page is
                 the same rows in the same words (pbpRailHTML);
     teamStats, boxes, statsExtra
                 what its Stats room counts itself or adds;
     ball, ballIcon, ballTitle, marks, mid, down, live
                 the little a score says that is one sport's (pbpBoardHTML,
                 gpCompactHTML), and the clock where its own feed has a
                 newer one than the scoreboard's (`live`: hockey's);
     wire        its own buttons.

   Baseball's parts are made here (gpBaseballKit), from the MLB builder's own
   file, which is a shape of its own.
   ====================================================================== */
const GP_TABS = [["stats", "Stats"], ["plays", "Play-By-Play"], ["standings", "Standings"], ["props", "Our picks"]];
/* A sport's own file, loaded with its styles the first time one of its
   games opens; the page is drawn at once on the parts every game file can
   make and again when the file lands. Hockey's reads the league's own
   events (`rink`, livescore_build.nhl_rink_pass): a game without them is
   the plain page. A file that will not load leaves the sport on it. */
const GP_SPORT_FILE = { nba: "hoopscast", wnba: "hoopscast", cbb: "hoopscast", nhl: "rinkcast" };
const GP_SPORT_MOD = { hoopscast: "QBHoops", rinkcast: "QBRink" };
const GP_SPORT_STAGE = { hoopscast: "court", rinkcast: "rink" };
const _gpSportFile = {};
function gpSportMod(league, d) {
  const name = GP_SPORT_FILE[league];
  if (!name || (name === "rinkcast" && !(d || {}).rink)) return { mod: null, wait: "" };
  const mod = window[GP_SPORT_MOD[name]];
  if (mod) return { mod, wait: "" };
  if (!_gpSportFile[name] && typeof document !== "undefined") {
    _gpSportFile[name] = "loading";
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = `css/${name}.css`;
    document.head.appendChild(css);
    const el = document.createElement("script");
    el.src = `js/${name}.js`;
    const done = (how) => () => { _gpSportFile[name] = how; if (state.view === "pbp") renderPbpPage(); };
    el.addEventListener("load", done("ready"));
    el.addEventListener("error", done("failed"));
    document.head.appendChild(el);
  }
  return { mod: null, wait: _gpSportFile[name] === "loading" ? GP_SPORT_STAGE[name] : "" };
}
/* The parts any game file can make: the newest play on the shared card (its
   plays are the file's own, period by period: gpPlaysHTML). */
function gpPlainKit(o) {
  const GC = o.GC || {};
  return { now: GC.plainNow ? GC.plainNow(o.d, o.league, o.faces) : "" };
}
function gpKit(o) {
  const { d, league } = o;
  if (PBP_FOOTBALL.has(league)) return { stage: gpFieldHTML(d, league, o.lv) };
  if (league === "mlb") {
    try { return gpBaseballKit(o); } catch (e) { console.error("gpKit", league, e); return { now: "" }; }
  }
  const plain = gpPlainKit(o);
  const { mod, wait } = gpSportMod(league, d);
  if (!mod || typeof mod.parts !== "function") {
    return wait ? { ...plain, stage: `<div class="card gp-stage-wait"><p class="rail-quiet">Loading the ${wait}…</p></div>` } : plain;
  }
  // A part that throws leaves the page on the plain ones for this draw, and says so where it can be read.
  try { return { ...plain, ...mod.parts(o) }; } catch (e) { console.error("gpKit", league, e); return plain; }
}
/* BASEBALL'S PARTS OF THE ONE PAGE (2026-11-21; Ethan: "all other sports live
   page to try to match nfl ... that should be automatic when we do any visual
   changes"). Baseball drew four rooms of its own (Game info, Our picks,
   Injuries, Player stats) under a ballpark card; it is the one page now, and
   brings what is its own, built from the MLB builder's own file (live_build
   .mlb_doc) and never a number that file does not hold:
     stage      the ballpark card: the venue line, the photograph with the
                ball in play, who is up and who is pitching, and the at-bat
                pitch by pitch (gamecast `zone`); a final has none, as every
                sport's final has no picture;
     now        the newest at-bat on the shared card, in a sentence, with the
                batter's and the pitcher's lines so far from the box score;
     rows, say  the at-bats as the Play-By-Play tab's inning cards, each said
                as a sentence (`gpAtBatWords`);
     teamStats, boxes   the box score's batting and pitching lines (`players`).
   The line score is read off the at-bats, inning by inning (`gpBaseballLines`). */
// The at-bat's words (gpAtBatWords) are app.js's: the Live tab's cards say them too.
/* A player's line so far, from the box score's own counts (engine/mlb/livestats `_card_line`). */
function gpBaseballLine(row) {
  const L = (row || {}).line || {};
  const bat = L.batting, pit = L.pitching;
  if (pit) return [pit.ip != null ? `${pit.ip} IP` : "", pit.k != null ? `${pit.k} K` : "", pit.er != null ? `${pit.er} ER` : ""].filter(Boolean).join(", ");
  if (bat && bat.ab != null) {
    return [`${bat.h || 0}-${bat.ab}`, bat.hr ? `${bat.hr} HR` : "", bat.rbi ? `${bat.rbi} RBI` : "", bat.bb ? `${bat.bb} BB` : ""].filter(Boolean).join(", ");
  }
  return "";
}
function gpBaseballLines(d, lv) {
  const rows = (d.plays || []).filter((p) => p && Number(p.inning) > 0 && p.away_score != null && p.home_score != null);
  if (!rows.length) return null;
  const n = Math.max(...rows.map((p) => Number(p.inning)));
  const away = [], home = [];
  let a0 = 0, h0 = 0;
  for (let k = 1; k <= n; k++) {
    const top = rows.filter((p) => Number(p.inning) === k && p.half === "T");
    const bot = rows.filter((p) => Number(p.inning) === k && p.half === "B");
    // A half not batted (the home side ahead after the top of the ninth) is left empty, as a box score leaves it.
    const a1 = top.length ? Number(top[top.length - 1].away_score) : a0;
    const h1 = bot.length ? Number(bot[bot.length - 1].home_score) : h0;
    away.push(top.length ? a1 - a0 : null);
    home.push(bot.length ? h1 - h0 : null);
    a0 = a1; h0 = h1;
  }
  return away.concat(home).some((v) => v != null && (!isFinite(v) || v < 0)) ? null : { away, home };
}
function gpBaseballKit(o) {
  const { d, league, lv, boardGame, faces } = o;
  const GC = o.GC || {};
  const live = lv.state === "live";
  const batting = (p) => (p.half === "T" ? d.away : p.half === "B" ? d.home : "");
  const half = (p) => (p.half === "T" ? "Top" : p.half === "B" ? "Bottom" : "");
  const people = d.players || [];
  const rowOf = (name) => people.find((r) => r && r.player === name) || null;
  // The picture under the score while the game is to play or on: the ballpark, who is up, the at-bat's pitches.
  const hit = (d.events || []).slice().reverse().find((r) => r && r.kind === "atbat" && r.hit) || null;
  const stage = lv.state === "final" ? "" : gpStageHTML("pbp-parkcard", "", `${pbpParkHeadHTML(league, boardGame)}${
    pbpParkHTML(d, league, boardGame, hit)}${live ? pbpSituationHTML(d, league, faces) : ""}${live && GC.zone ? GC.zone(d) : ""}`);
  const plays = (d.plays || []).filter((p) => p && p.event);
  const last = plays[plays.length - 1];
  let now = "";
  if (live && last && GC.playNow) {
    const said = gpAtBatWords(last);
    const person = (name, role) => {
      const r = rowOf(name);
      return { name, line: gpBaseballLine(r), where: [r ? r.team : "", r && r.position ? r.position : role].filter(Boolean).join(", ") };
    };
    now = GC.playNow(d, league, faces, { team: batting(last), when: [half(last), last.inning ? pbpOrd(Number(last.inning)) : ""].filter(Boolean).join(" "),
      kind: String(last.event || "At-bat"), said: said.text,
      people: [last.batter ? person(last.batter, "batting") : null, last.pitcher ? person(last.pitcher, "pitching") : null].filter(Boolean) });
  }
  const rows = plays.map((p) => ({ ...p, kind: "atbat", period: Number(p.inning) || 0, team: batting(p) }));
  // The box score's lines, each side's batters in their order and its pitchers.
  const side = (team) => people.filter((r) => r && r.team === team);
  const batRows = (team) => side(team).filter((r) => ((r.line || {}).batting || {}).ab != null)
    .sort((x, y) => (Number(x.spot) || 99) - (Number(y.spot) || 99))
    .map((r) => { const b = r.line.batting; return { name: r.player, pos: r.position || "", cells: [b.ab, b.h, b.rbi, b.bb, b.k, b.hr] }; });
  const pitRows = (team) => side(team).filter((r) => (r.line || {}).pitching)
    .map((r) => { const q = r.line.pitching; return { name: r.player, pos: "", cells: [q.ip, q.k, q.er, q.bb, q.p] }; });
  const boxes = ["away", "home"].map((ha) => gpBoxCardHTML(league, d[ha], [
    { key: `${ha}-bat`, title: "Batting", labels: ["AB", "H", "RBI", "BB", "K", "HR"], rows: batRows(d[ha]) },
    { key: `${ha}-pit`, title: "Pitching", labels: ["IP", "K", "ER", "BB", "P"], rows: pitRows(d[ha]) }], false)).join("");
  const sum = (team, k) => side(team).reduce((a, r) => a + (Number(((r.line || {}).batting || {})[k]) || 0), 0);
  const ts = (label, k) => { const a = sum(d.away, k), h = sum(d.home, k); return gpTsRowHTML(label, String(a), String(h), a, h); };
  const teamStats = people.length ? gpTsCardHTML(d, league, `${ts("Hits", "h")}${ts("Home runs", "hr")}${ts("Runs batted in", "rbi")}`,
    `${ts("Walks", "bb")}${ts("Strikeouts", "k")}${ts("At-bats", "ab")}`) : "";
  const outs = lv.outs != null ? `${lv.outs} out${lv.outs === 1 ? "" : "s"}` : "";
  const count = lv.balls != null && lv.strikes != null ? `${lv.balls}-${lv.strikes}` : "";
  return { stage, now, rows: rows.length ? rows : null, say: (p) => (p && p.kind === "atbat" ? { html: gpAtBatWords(p).html } : null),
           teamStats, boxes, ballIcon: "baseball", ballTitle: "At bat", down: live && !liveHoldWord(lv) ? [outs, count].filter(Boolean).join(" · ") : "" };
}

/* THE PAGE'S OWN BOXES, FOR A SPORT'S PARTS. A sport's file writes what is
   inside its picture and its cards, in its own class names and its own
   stylesheet; the boxes themselves are the page's, made here, so their
   look is one sport's as much as another's and a change to it is made
   once: the card its picture sits in under the score (`gpStageHTML`), a
   card of the Stats room with its head (`gpCardHTML`; nothing to show, no
   card), and under the clock a plain note and a chip in a side's colour
   (`gpNoteHTML`, `gpChipHTML`). `cls` and `style` are the sport's own. */
function gpStageHTML(cls, style, inner) {
  return `<div class="card gp-stage ${escapeAttr(cls || "")}"${style ? ` style="${escapeAttr(style)}"` : ""}>${inner}</div>`;
}
function gpCardHTML(title, sub, body, cls, style) {
  if (!body) return "";
  return `<div class="card gp-card ${escapeAttr(cls || "")}"${style ? ` style="${escapeAttr(style)}"` : ""}>
      <div class="gp-card-head"><b>${escapeHtml(title)}</b>${sub ? `<span>${escapeHtml(sub)}</span>` : ""}</div>${body}</div>`;
}
const gpNoteHTML = (text) => (text ? `<span class="gp-sb-note">${escapeHtml(text)}</span>` : "");
const gpChipHTML = (text, colour) => (text ? `<span class="gp-sb-chip"${colour ? ` style="--gp-chip-c:${escapeAttr(colour)}"` : ""}>${escapeHtml(text)}</span>` : "");
/* WHAT A REDRAW MUST NOT REPAINT OR MOVE (the arenas' rule since 2026-10-15,
   the page's now). A new <picture> paints black until it decodes, a blink
   every few seconds on a live game, so the one on the screen is put back in
   the new page's place for it (`data-gp-hold`, named); and a box a reader
   has scrolled inside keeps its place (`data-gp-scroll`, named: a view the
   reader has just changed has another name, and starts at its top). Only
   for the game already on the screen. */
let _gpHeldFor = "";
function gpHoldTake(host, key) {
  const same = _gpHeldFor === key;
  _gpHeldFor = key;
  if (!same) return null;
  return { pics: [...host.querySelectorAll("[data-gp-hold]")].map((el) => [el.dataset.gpHold, el]),
           tops: [...host.querySelectorAll("[data-gp-scroll]")].map((el) => [el.dataset.gpScroll, el.scrollTop || 0]) };
}
function gpHoldGive(host, held) {
  if (!held) return;
  const find = (attr, name) => [...host.querySelectorAll(`[${attr}]`)].find((el) => el.getAttribute(attr) === name);
  held.pics.forEach(([name, old]) => { const fresh = find("data-gp-hold", name); if (fresh && fresh !== old) fresh.replaceWith(old); });
  held.tops.forEach(([name, top]) => { const el = top ? find("data-gp-scroll", name) : null; if (el) el.scrollTop = top; });
}
let _gpFor = "";
function gpPageHTML(o) {
  const { d, league, lv, tab, tabs, GC, boardGame, faces, stripHTML, back, event } = o;
  // Another game opens at its top: no compact bar carried over from the last.
  if (_gpFor !== `${league}:${event}`) { _gpFor = `${league}:${event}`; _gpStuck = false; _gpTabsStuck = false; _gpOpen.clear(); }
  gpScoreSeen(league, d, lv);
  const kit = o.kit || gpKit(o);
  const stage = kit.stage || "";
  // The clock the score shows: the scoreboard's, or the sport's own where it has one.
  const at = kit.live ? { ...lv, ...kit.live } : lv;
  const panel = tab === "stats" ? gpStatsHTML(d, league, boardGame, faces, GC, kit)
    : tab === "plays" ? gpPlaysHTML(d, league, GC, kit)
    : tab === "standings" ? gpStandingsHTML(d, league)
    : gpPicksHTML(d, league, boardGame);
  /* TOP TO BOTTOM, THE ORDER A FAN ASKS IN (Ethan, 2026-11-15: "re organize
     it so it feels good and flows nice and makes the most sense"): the score
     and where the ball is (the strip, the page's one field); the play that
     just happened, in words, and who that leaves winning; the reader's own bets
     on the game; then the things to do (call the next play, the chat); and
     last the rooms behind the tabs, the game so far drive by drive among
     them. The play right now sat inside the Play-By-Play tab, under the
     chat, and went away on every other tab. */
  return `
    ${stripHTML}
    <div class="pbp-layout pbp-has-tabs gp" data-league="${escapeAttr(league)}">
      <div class="pbp-main">
        ${gpCompactHTML(d, league, at, tabs, tab, kit)}
        ${pbpBoardHTML(d, league, at, { more: gpMoreHTML(d, league, event), noDetail: !!stage && PBP_FOOTBALL.has(league), noLock: true,
                                        ball: kit.ball, ballIcon: kit.ballIcon, ballTitle: kit.ballTitle, marks: kit.marks, mid: kit.mid })}
        ${stage}
        ${gpLineHTML(d, league, at)}
        ${pbpAwayHTML(d, league)}${pbpRecapHTML(d, league)}
        ${gpNowHTML(d, league, faces, boardGame, GC, !!stage, kit)}
        ${pbpMineSlotsHTML()}
        ${lv.state === "live" ? pbpCallItHTML(d, league) : ""}
        ${d.archive ? "" : `<div class="gch-entry-slot"></div>`}
        ${pbpTabsHTML(tab, tabs)}
        <div class="pbp-panel" data-pbp-panel="${tab}">${panel}</div>
        ${back}
        ${pbpFootHTML()}
      </div>
      <aside class="pbp-rail">
        ${tab === "plays" ? gpRailPicksHTML(d, league) : `<div class="card pbp-railcard">
          <div class="pbp-rail-head">Play by play <span class="mini">${(kit.rows || d.plays || []).length} on file</span></div>
          ${pbpRailHTML(d, league, { plays: kit.rows, say: kit.say })}
        </div>`}
      </aside>
    </div>`;
}
/* ONE PLAY LIST ON A DESKTOP TOO (Ethan, 2026-11-15, a desktop screenshot of
   the live NE @ DET page: "alot of repeated stuff"). The rail beside the page
   lists the plays so the other tabs keep them in view; on the Play-By-Play
   tab the page itself is that list, drive by drive, and the two sat side by
   side. There the rail holds our picks on the game instead, tracked live —
   the Our picks tab's own list, so on every tab the rail shows the one thing
   the tab does not. A phone folds the rail away (styles: .pbp-has-tabs
   .pbp-railcard), as it always has: its tabs are one tap apart. */
function gpRailPicksHTML(d, league) {
  return `<div class="card pbp-railcard gp-rail-picks">
    <div class="pbp-rail-head">Our picks on this game</div>
    ${typeof pbpPropsHTML === "function" ? pbpPropsHTML(d, league) : ""}
  </div>`;
}

/* FROM app.js, 2026-11-19 (the first visit's budget; Ethan, asked whether to raise it or trim it: "probably trim it"):
   only this file draws these, so they load with it. */
/* One rate's cell: the percentage and, under it, the games it came from
   ("15 of 24"), so a number on a thin base says so where it stands. */
function pressureCell(r, k, cls) {
  const of = ((r && r.of) || {})[k];
  return `<b${cls ? ` class="${cls}"` : ""}>${pressurePct((r || {})[k])}${
    of && of[1] ? `<small class="pr-of">${of[0]} of ${of[1]}</small>` : ""}</b>`;
}

/* MOVED FROM app.js (7 December 2026), the first visit's budget kept (tests/test_the_first_paint_has_a_budget.py,
   384 KB): the game page's and the pick page's own helpers, which only this file calls. The bet a Live row opened
   (betPickFor) and the Most Likely row behind a pick (likelyFor) for pickTermsFor, a scan read's reasons
   (scanWhyList) for the read cards, and the venue chip in the park card's head (pbpParkHeadHTML). */
/* The bet a Live or riding row opened, as the pick page draws it: the
   same shape as a Most Likely row (`likelyFor`), so every part of the
   page that reads the pick — the header, the chance, the chart's line,
   "Why it's likely" — reads the bet. Only for the player and stat it was
   opened on. */
function betPickFor(r, b = state.propBet) {
  if (!b || !r || b.player !== r.player || b.market !== r.market) return null;
  const odds = Number(b.odds);
  return { bet: true, side: b.side, line: b.line, odds: b.odds, book: b.book || "",
    model_prob: b.prob, placed_at: b.at || "",
    implied_prob: Number.isFinite(odds) && odds ? impliedOf(odds) : null,
    board: isLikelyBook(b.category) ? "likely" : "edge",
    // Which book tracked it — these are the site's picks, not the reader's.
    book_name: isLikelyBook(b.category) ? "Most Likely" : b.category === "potd" ? "Pick of the Day"
      : b.category === "longshot" ? "Long shot" : ["main", "paper"].includes(b.category) ? "Edge"
      : "Our pick" };
}

/* The Most Likely row for this prop: one per player and market. */
function likelyFor(r) {
  const rows = ((state.data || {}).most_likely || []);
  return rows.find((x) => x && x.kind !== "game" && x.player === r.player
                          && x.market === r.market) || null;
}

/* A read's reasons: the counted ones, then what was noticed and not
   counted (engine/gamescan.player_read). */
function scanWhyList(x) {
  if (!(x.pro || []).length && !(x.con || []).length && !(x.notes || []).length) return "";
  return `<ul class="ms-why">
        ${(x.pro || []).map((t) => `<li class="pro">${escapeHtml(t)}</li>`).join("")}
        ${(x.con || []).map((t) => `<li class="con">${escapeHtml(t)}</li>`).join("")}
        ${(x.notes || []).length ? `<li class="ms-why-k">Also noticed — not counted${["nfl", "cfb"].includes(state.sport) ? ", no lift when tested" : ""}</li>
          ${x.notes.map((t) => `<li class="note">${escapeHtml(t)}</li>`).join("")}` : ""}</ul>`;
}

function pbpParkHeadHTML(league, boardGame) {
  const isFootball = PBP_FOOTBALL.has(league);
  if (league !== "mlb" && !isFootball) return "";
  const g = boardGame || {};
  // Baseball's venue is a MODEL INPUT and rides in `park`; football's is
  // context and rides in `stadium` (engine/stadiums.py says why). Same
  // header, each league's own field — not one renamed to suit the other.
  const park = (isFootball ? g.stadium : g.park) || {};
  const w = g.weather || {};
  const name = park.name || g.park_name || "";
  const bits = [];
  if (w.temp_f != null) bits.push(`${Math.round(w.temp_f)}°F`);
  if (w.wind_mph != null) {
    bits.push(`${Math.round(w.wind_mph)} mph${pbpWindWord(w.wind_dir)}`);
  }
  // Adjective first, and not by preference: the OTHER word order is a
  // reason prefix in engine/knowledge.py. That registry is the site's
  // single home for classifying a reason, and the browser is forbidden
  // from carrying its keys so a mirrored classifier can never drift from
  // it — tests/test_knowledge.py enforces that against this file, which
  // is how the first spelling of this line was caught. A weather label
  // is not a reason and has no business colliding with one. The game
  // page already words the same fact this way round.
  if (w.dome) bits.push("closed roof");
  if (!name && !bits.length) return "";
  // THE LOCKUP AND THE VENUE PILL (Ethan's render, 2026-09-06). His
  // header is our mark beside the section name on the left and the venue
  // boxed on the right — the conditions belong TO the venue, and loose
  // text beside a heading did not say so. brandMarkHTML is the same file
  // the masthead uses, so the two can never drift apart.
  return `<div class="pbp-parkhead">
    <div class="pbp-parkhead-t">${brandMarkHTML(26)}
      <div><b>${isFootball ? "THE FIELD" : "THE PARK"}</b><span>REAL DATA. REAL PLAYS.</span></div></div>
    ${name || bits.length ? `<div class="pbp-parkhead-v">
      ${name ? `<b>${escapeHtml(name)}</b>` : ""}
      ${bits.length ? `<span>${escapeHtml(bits.join(" · "))}</span>` : ""}
    </div>` : ""}
  </div>`;
}

/* MOVED FROM app.js (2026-12-07, the first visit's budget: the Over/Under page's menu row, page and switch were 216 B over):
   the batted ball's tiles and the park's facts, drawn only by the game page's park, below. */
/* THE FOUR NUMBERS UNDER THE BALL (Ethan's render, 2026-09-06).
 *
 * Exit velocity, launch angle, distance, batted-ball type — every one of
 * them already parsed out of the play feed by engine/mlb/sources/pbp.py
 * and carried on the hit row, and none of them shown anywhere. They were
 * being used to DRAW the arc and then thrown away.
 *
 * Rendered only for a ball actually put in play. A walk has no exit
 * velocity, and four tiles of "—" is worse than no tiles: it reads as
 * broken rather than as inapplicable. */
function pbpBattedHTML(hitRow) {
  const h = (hitRow || {}).hit;
  if (!h || (h.launch_speed == null && h.distance == null
             && h.launch_angle == null && !h.trajectory)) return "";
  // A MARK PER TILE (Ethan's render, 2026-09-06). Four dark boxes of
  // numbers read as a table; the render gives each one a glyph so the
  // eye finds "how hard" and "how far" without reading the labels. Drawn
  // from the site's own icon set at the same 1.7px stroke — the file's
  // rule, and the reason there is no icon library here.
  const tile = (ic, k, v, u) => v === "" ? "" : `<div class="pbp-bb-tile">
      <div class="k">${icon(ic, 12)}${escapeHtml(k)}</div>
      <b>${escapeHtml(String(v))}${u ? `<span>${escapeHtml(u)}</span>` : ""}</b></div>`;
  return `<div class="pbp-bb">
    ${tile("gauge", "EXIT VELOCITY", h.launch_speed != null ? Number(h.launch_speed).toFixed(1) : "", " MPH")}
    ${tile("angle", "LAUNCH ANGLE", h.launch_angle != null ? `${Math.round(h.launch_angle)}°` : "", "")}
    ${tile("rising", "DISTANCE", h.distance != null ? Math.round(h.distance) : "", " FT")}
    ${tile("glove", "BATTED BALL", PBP_TRAJ[h.trajectory] || (h.trajectory
        ? String(h.trajectory).replace(/_/g, " ") : ""), "")}
  </div>`;
}


/* THE PARK, AS THE THING THAT CHANGES THE ANSWER.
 *
 * Ethan's render puts the dimensions and the park factors on the page,
 * and they belong there for a reason beyond decoration: the factors are
 * what the MODEL prices with (engine/mlb/pipeline.py ships hr/run/k), so
 * showing them is showing the reader an input, not a garnish.
 *
 * `k` is the STRIKEOUT factor and is labelled as such. The render called
 * its third tile "Extra Base Factor" — we do not hold that number, and
 * putting our strikeout factor under someone else's label would be the
 * kind of quiet mislabelling this file has been burned by before. */
function pbpParkFactsHTML(park, boardGame) {
  const f = (boardGame || {}).factors || {};
  const dims = [["LF", park.lf_ft], ["CF", park.cf_ft], ["RF", park.rf_ft]]
    .filter(([, v]) => v);
  // Named the way the render names them — "HR Factor", not "HR" — and the
  // third one is OURS. His card's third tile reads "Extra Base Factor";
  // we hold the STRIKEOUT factor and nothing else, so it goes under its
  // own name. Copying his label onto our number would be the one kind of
  // lie this page exists to avoid.
  const facs = [["HR Factor", f.hr], ["Runs Factor", f.run], ["Strikeout Factor", f.k]]
    .filter(([, v]) => v != null);
  if (!dims.length && !facs.length) return "";
  return `<div class="pbp-pf">
    ${facs.length ? `<div class="pbp-pf-box"><div class="pbp-pf-head">PARK FACTORS</div>
      <div class="pbp-pf-facs">${facs.map(([k, v]) => `<div class="pbp-pf-fac">
        <b>${Number(v).toFixed(2)}</b>
        <div class="k">${escapeHtml(k)}</div>
        <div class="mini">vs. MLB avg 1.00</div></div>`).join("")}</div></div>` : ""}
    ${dims.length ? `<div class="pbp-pf-box"><div class="pbp-pf-head">FIELD DIMENSIONS</div>
      <div class="pbp-pf-dims">${dims.map(([k, v]) => `<div class="pbp-pf-dim">
        <div class="k">${escapeHtml(k)}</div><b>${v} ft</b></div>`).join("")}</div></div>` : ""}
  </div>`;
}

/* MOVED FROM js/app.js (9 December 2026, the first visit's budget, when every prop card's chart joined the boot
   path): the play-by-play's numbers, read only here. Each one's measurement is told where it sat, in app.js, beside
   the note that names it: the football field's camera fit (PBP_FIELD), the play's colours (PBP_PLAY_HUE), the
   bags on the park photograph (PBP_BASES) and the wind in words (PBP_WIND). */
const PBP_FIELD = {
  qb: [117.6, 131],          // where the passer takes the snap, in the same grid
  los: 115.4, goal: 61,
  A: 37.775, B: -2279.86, C: 29.37,
};
const PBP_PLAY_HUE = { score: "#ffd24a", turnover: "#ff8a5c", normal: "#ffd24a" };
const PBP_BASES = {1: [184, 99], 2: [120, 82.5], 3: [54, 99]};
const PBP_WIND = {out: "blowing out", in: "blowing in", cross: "crosswind"};

/* The runners on base, on the park photograph's own bags (app.js PBP_BASES): only the baseball page draws them,
   so they travel with it (moved off the boot path on 8 December 2026, tests/test_the_first_paint_has_a_budget.py). */
function pbpBasesSVG(live) {
  const on = new Set((live || {}).bases || []);
  const marks = [1, 2, 3].filter((n) => on.has(n)).map((n) => {
    const [x, y] = PBP_BASES[n];
    return `<g class="pbp-onbase" transform="translate(${x},${y})">
      <rect x="-4.6" y="-4.6" width="9.2" height="9.2" rx="1" transform="rotate(45)"
        fill="var(--brand)" fill-opacity="0.30" stroke="var(--brand)" stroke-width="1.2"/>
      <circle r="1.9" fill="var(--brand)"/></g>`;
  }).join("");
  if (!marks) return "";
  return `<svg class="pbp-runners" viewBox="0 0 240 150"
    preserveAspectRatio="xMidYMax slice" aria-hidden="true">${marks}</svg>`;
}

/* The park photograph with its wall numbers (moved here with the runners on 8 December 2026, the only file that
   draws it). */
function pbpPhotoHTML(game) {
  const p = game.park || {};
  const mark = (key, pt, dy) => {
    const ft = Number(p[key + "_ft"]);
    if (!ft) return "";
    // Small on purpose. These sit ON a photograph of a crowd and a wall;
    // at the size the first pass used they read as three buttons stuck
    // over the picture rather than as numbers painted on the fence.
    //
    // THE POSITION UNDER THE NUMBER (Ethan's render, 2026-09-06). His
    // chips carry "336 / LF", and the label is what makes three numbers
    // over a wall legible: 336, 396 and 322 mean nothing in a row until
    // you know which is the line and which is the alley. The label is
    // derived from the field name that supplied the number, so it cannot
    // drift off the value it describes.
    return `<g transform="translate(${pt[0]},${pt[1] + dy})">
      <rect x="-9" y="-6.4" width="18" height="12.8" rx="2.4" fill="#0b0f1c" opacity="0.84"
        stroke="rgba(233,237,251,.18)" stroke-width="0.4"/>
      <text x="0" y="0.5" text-anchor="middle" font-size="5.5" font-weight="700"
        fill="#e9edfb" font-family="system-ui">${ft}</text>
      <text x="0" y="4.9" text-anchor="middle" font-size="3.1" font-weight="700"
        fill="#9aa4c0" letter-spacing="0.35"
        font-family="system-ui">${key.toUpperCase()}</text></g>`;
  };
  return `<picture>
      <source type="image/webp" srcset="img/park/park-night@640.webp 640w, img/park/park-night.webp 1280w"
        sizes="(max-width: 700px) 100vw, 700px">
      <img class="pbp-photo" src="img/park/park-night.jpg"
        srcset="img/park/park-night@640.jpg 640w, img/park/park-night.jpg 1280w"
        sizes="(max-width: 700px) 100vw, 700px" alt="" decoding="async">
    </picture>
    <svg class="pbp-photomarks" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice"
         aria-hidden="true">
      ${mark("lf", PBP_PHOTO.lf, 0)}${mark("cf", PBP_PHOTO.cf, -2)}${mark("rf", PBP_PHOTO.rf, 0)}
    </svg>`;
}

/* THE PLAY, DRAWN ON THE FIELD (app.js PBP_PLAY_HUE and the note above it): only the game page draws it, so it
   travels with it (moved off the boot path on 8 December 2026, tests/test_the_first_paint_has_a_budget.py). */
function pbpPlaySVG(play, g) {
  const p = play || {};
  const yards = Number(p.yards);
  if (!isFinite(yards)) return "";
  const still = typeof matchMedia === "function"
    && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const id = "ply" + Math.random().toString(36).slice(2, 7);
  const hue = p.scoring ? PBP_PLAY_HUE.score
    : p.turnover ? PBP_PLAY_HUE.turnover : PBP_PLAY_HUE.normal;
  const [x0, y0] = PBP_FIELD.qb;
  const y1 = yards > 0 ? pbpFieldY(yards) : PBP_FIELD.los;
  const len = Math.abs(y0 - y1);
  // The play in the site's words (footballWords): the verb and the yards
  // in the title, the down it was snapped on under it.
  const title = footballWords(p, g).title;
  const detail = p.down ? `${pbpOrd(p.down)} & ${p.distance != null ? (Number(p.distance) === 0 ? "Goal" : p.distance) : "?"}` : "";
  const cw = Math.max(40, Math.min(118, 11 + Math.max(title.length, detail.length) * 3.3));
  const ch = title && detail ? 19 : 12;
  const [bx, by] = pbpCalloutBox([x0, y1], cw, ch);
  return `
  <svg class="pbp-arc" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    ${yards > 0 ? `<path id="${id}" d="M${x0} ${y0.toFixed(1)} L${x0} ${y1.toFixed(1)}"
      fill="none" stroke="${hue}" stroke-width="1.6" stroke-linecap="round" opacity="0.95"${
      still ? "" : ` stroke-dasharray="${len.toFixed(1)}" stroke-dashoffset="${len.toFixed(1)}"`}>
      ${still ? "" : `<animate attributeName="stroke-dashoffset" from="${len.toFixed(1)}" to="0" dur="1.1s" fill="freeze"/>`}
    </path>
    <circle r="2.4" fill="#fff3cd"${still ? ` cx="${x0}" cy="${y1.toFixed(1)}"` : ""}>
      ${still ? "" : `<animateMotion dur="1.1s" fill="freeze"><mpath href="#${id}"/></animateMotion>`}
    </circle>` : ""}
    <circle cx="${x0}" cy="${y1.toFixed(1)}" r="6.4" fill="none" stroke="${hue}"
      stroke-width="0.7" opacity="0.42"/>
    <circle cx="${x0}" cy="${y1.toFixed(1)}" r="3.6" fill="none" stroke="${hue}"
      stroke-width="1" opacity="0.85"/>
    <g>
      <rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${cw.toFixed(1)}" height="${ch}"
        rx="3" fill="#0c1020" opacity="0.88" stroke="${hue}" stroke-opacity="0.55" stroke-width="0.5"/>
      <text x="${(bx + 5).toFixed(1)}" y="${(by + 7.6).toFixed(1)}" font-size="5.6"
        font-weight="700" fill="${hue}" font-family="system-ui">${escapeHtml(title)}</text>
      ${detail ? `<text x="${(bx + 5).toFixed(1)}" y="${(by + 15.2).toFixed(1)}"
        font-size="4.9" font-weight="600" fill="#e9edfb"
        font-family="system-ui">${escapeHtml(detail)}</text>` : ""}</g>
  </svg>`;
}

/* The batted ball's flight over the park (app.js pbpFlight and pbpCalloutBox): only the game page draws it, so it
   travels with it (moved off the boot path on 8 December 2026, tests/test_the_first_paint_has_a_budget.py). */
function pbpArcSVG(hit, park, opts) {
  const f = pbpFlight(hit, park, opts);
  if (!f) return "";
  const still = typeof matchMedia === "function"
    && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const id = "arc" + Math.random().toString(36).slice(2, 7);
  const d = `M${f.H[0].toFixed(1)} ${f.H[1].toFixed(1)} Q${f.C[0].toFixed(1)} ${f.C[1].toFixed(1)} ${f.L[0].toFixed(1)} ${f.L[1].toFixed(1)}`;
  // THE CALLOUT LANDS WHERE THE BALL DOES (Ethan's render, 2026-09-06).
  // It used to sit at the arc's CONTROL point — the apex of the curve —
  // as one run-on line, which put the caption in open sky with nothing
  // under it. His render anchors it beside the landing spot, titled by
  // what the ball was and detailed underneath, so the label and the mark
  // it describes are read as one thing.
  const title = PBP_TRAJ[hit.trajectory]
    || (hit.trajectory ? String(hit.trajectory).replace(/_/g, " ") : "");
  const detail = [hit.launch_speed != null ? `${Number(hit.launch_speed).toFixed(1)} MPH` : "",
    hit.distance != null ? `${Math.round(hit.distance)} FT` : ""].filter(Boolean).join(" • ");
  const cw = Math.max(40, Math.min(104, 11 + Math.max(title.length, detail.length) * 3.5));
  const ch = title && detail ? 19 : 12;
  const [chipX, chipY] = pbpCalloutBox(f.L, cw, ch);
  return `
  <svg class="pbp-arc" viewBox="0 0 240 150" preserveAspectRatio="xMidYMax slice" aria-hidden="true">
    <path id="${id}" d="${d}" fill="none" stroke="#ffd24a" stroke-width="1.6"
      stroke-linecap="round" opacity="0.95"${still ? "" : ` stroke-dasharray="${f.len.toFixed(1)}" stroke-dashoffset="${f.len.toFixed(1)}"`}>
      ${still ? "" : `<animate attributeName="stroke-dashoffset" from="${f.len.toFixed(1)}" to="0" dur="1.2s" fill="freeze"/>`}
    </path>
    <circle r="2.4" fill="#fff3cd"${still ? ` cx="${f.L[0].toFixed(1)}" cy="${f.L[1].toFixed(1)}"` : ""}>
      ${still ? "" : `<animateMotion dur="1.2s" fill="freeze"><mpath href="#${id}"/></animateMotion>`}
    </circle>
    <circle cx="${f.L[0].toFixed(1)}" cy="${f.L[1].toFixed(1)}" r="6.4" fill="none"
      stroke="#ffd24a" stroke-width="0.7" opacity="0.42"/>
    <circle cx="${f.L[0].toFixed(1)}" cy="${f.L[1].toFixed(1)}" r="3.6" fill="none"
      stroke="${f.over ? "#ffd24a" : "#ffffff"}" stroke-width="1" opacity="0.8"/>
    <g>
      <rect x="${chipX.toFixed(1)}" y="${chipY.toFixed(1)}" width="${cw.toFixed(1)}" height="${ch}"
        rx="3" fill="#0c1020" opacity="0.88" stroke="#ffd24a" stroke-opacity="0.55" stroke-width="0.5"/>
      ${title ? `<text x="${(chipX + 5).toFixed(1)}" y="${(chipY + 7.6).toFixed(1)}" font-size="5.6"
        font-weight="700" fill="#ffd24a" font-family="system-ui">${escapeHtml(title)}</text>` : ""}
      ${detail ? `<text x="${(chipX + 5).toFixed(1)}" y="${(chipY + (title ? 15.2 : 8.2)).toFixed(1)}"
        font-size="4.9" font-weight="600" fill="#e9edfb"
        font-family="system-ui">${escapeHtml(detail)}</text>` : ""}</g>
  </svg>`;
}

/* Moved here from js/app.js on 7 December 2026, the only file that draws it (the game page's park, field or court with its live markers), to keep the
   first visit inside its budget when the Simplified View's switch joined the boot path. */
/* The park (or field, or court) with the live markers the art already
   draws, in the league's own colours, and the ball in flight over it. */
function pbpParkHTML(d, league, boardGame, hitRow, opts) {
  const o = opts || {};
  const game = {
    home: d.home, away: d.away, live: d.live || {},
    roof: (boardGame || {}).roof, surface: (boardGame || {}).surface,
    factors: (boardGame || {}).factors, altitude_ft: (boardGame || {}).altitude_ft,
    // THE DIMENSIONS, which the art never received. `ballpark()` has been
    // able to draw a real wall since this commit; without this line it
    // would still have drawn the generic one for every park.
    park: (boardGame || {}).park || {},
  };
  // MLB gets the PHOTOGRAPH (Ethan's render, ours, with our scoreboard);
  // the other leagues keep the vector art. The photo is a backdrop, so
  // everything that moves is drawn over it rather than in it.
  // FOOTBALL GETS A PHOTOGRAPH TOO (Ethan, 2026-09-07, with two field
  // renders; "this is also for cfb as well"). Both codes, because the
  // college and pro play feeds are the same shape from the same source —
  // PBP_FOOTBALL is the one list, so neither can be wired up alone.
  // NOT ON THE FOOTBALL PAGE since 2026-11-15 (Ethan, circling it: "remove
  // this since we have the other field"): the live page's one field is the
  // strip under the score (detail.js gpFieldHTML). The football drawing is
  // kept here with its tests, one line from coming back (detail.js gpNowHTML).
  const isFootball = PBP_FOOTBALL.has(league);
  const photo = league === "mlb" || isFootball;
  const keep = window.ACTIVE_TEAMS;
  window.ACTIVE_TEAMS = teamsForSport(league);          // the art reads it
  let art = "";
  try {
    art = league === "mlb" ? pbpPhotoHTML(game)
      : isFootball ? pbpFieldHTML(d, league, hitRow)
      : (league === "nba" || league === "wnba" || league === "cbb") ? court(game, { w: 640, h: 400 })
      : league === "nhl" ? rink(game, { w: 640, h: 400 })
      : stadium(game, { w: 640, h: 400 });
  } catch (e) { art = ""; }
  window.ACTIVE_TEAMS = keep;
  // THE DRIVE OR THE AT-BAT ON THE PHOTOGRAPH (Ethan, 2026-10-15: "All
  // the animations should work flawlessly with the stadium art and field
  // art"): js/gamecast.js draws the run the card below is running, on one
  // clock with it, and this keeps its single play or batted ball for when
  // the module has none to draw (or has not loaded).
  const fx = window.QBGamecast && QBGamecast.art && QBGamecast.art(d, league, hitRow, boardGame);
  const arc = fx || (league === "mlb" && hitRow && hitRow.hit
    ? pbpArcSVG(hitRow.hit, (boardGame || {}).park, { photo })
    : isFootball && hitRow ? pbpPlaySVG(hitRow, d) : "");
  const park = (boardGame || {}).park || {};
  const w = (boardGame || {}).weather || {};
  const wx = w.temp_f != null ? `${Math.round(w.temp_f)}°F${w.wind_mph != null
    ? ` · ${Math.round(w.wind_mph)} mph${w.wind_dir ? " " + escapeHtml(w.wind_dir) : ""}` : ""}` : "";
  // The venue chip moved INTO the card header (pbpParkHeadHTML): on the
  // art it sat over grass in the same corner the wall numbers now use.
  // Kept for the leagues that have no header — football and hoops still
  // want the venue somewhere.
  const chip = !photo && (park.name || (boardGame || {}).park_name || wx)
    ? `<div class="pbp-parkchip">${escapeHtml(park.name || (boardGame || {}).park_name || "")}${
        wx ? `<span>${wx}</span>` : ""}</div>` : "";
  // Runners are baseball's, and the coordinates are the photograph's; so
  // are the boards (detail.js pbpBoardSVG, the page's own file): the
  // ballpark's scoreboard and the field's centre-hung one, lit with the
  // live score, with the wind and the big moments' fireworks over them.
  // FOOTBALL HAS NO TILES UNDER THE FIELD ANY MORE (Ethan, 2026-10-25:
  // "a lot of repeated information that doesn't need to be there"). They
  // were the play's yards, its type, its down and the side with the ball —
  // the call-out on the photograph, the Last play card and the header
  // already say every one of them. The strip stays: where the ball is.
  // UNLESS THE PAGE ALREADY SAYS IT (Ethan, 2026-11-15: "alot of repeated
  // stuff"): the football page passes `strip: false` while its field under
  // the score is drawn (detail.js gpFieldModel), which shows the same spot.
  // A college feed with no scoreboard spot has no such field, and keeps it.
  const runners = league === "mlb" ? pbpBasesSVG(d.live) : "";
  const board = (league === "mlb" || isFootball) && typeof pbpBoardSVG === "function" ? pbpBoardSVG(d, league, boardGame) : "";
  return `<div class="pbp-park">${art}${board}${runners}${arc}${chip}</div>
    ${isFootball && o.strip !== false ? pbpFieldPosHTML(d, hitRow) : ""}
    ${isFootball ? "" : pbpBattedHTML(hitRow)}
    ${pbpParkFactsHTML(park, boardGame)}`;
}

/* MOVED FROM js/app.js (8 December 2026, the first visit's budget): drawn only here. PBP_FIELD and PBP_WIND stay
   in app.js, read by both. */
/* The stadium photograph: this league's field, with the side that has
 * the ball on offence.
 *
 * FOUR FRAMES, TWO AXES. Ethan, 2026-09-07, after the first pass put an
 * NFL shield at midfield on college games: "Good catch on the nfl logos.
 * Here is the correct renders for CFB. Stick with away wearing black and
 * home wearing white." So the league picks the pair and possession picks
 * the frame, and the file name says both — a picker that reads one axis
 * and forgets the other is exactly how the shield got onto a college
 * card in the first place.
 *
 * The league comes from the CALLER, not from `d.league`: the caller is
 * already routing on it, and a deep file whose own field disagreed with
 * the page it is drawn on should not quietly change the picture.
 *
 * All four frames share one calibration. That is measured, not assumed —
 * the three anchors fitted on the pro render land on the linemen, the
 * midfield mark and the goal line of the college ones too (scratch:
 * cfb_grid.png).
 *
 * `live.possession` is the abbreviation of the team with the ball, and
 * livescore_build only writes it when ESPN's situation block parsed —
 * so an unknown possession is a real state, not a missing field. With
 * nothing to go on the home-ball frame draws: it is a DEFAULT, not a
 * claim about who has the ball, and nothing else on the page reads it. */
function pbpFieldHTML(d, league, play) {
  const lv = d.live || {};
  // THE PICTURE DEPICTS THE PLAY THE CARD IS CAPTIONING, so it follows
  // that play's team first and the scoreboard's possession second.
  //
  // Ethan's Louisville-Ole Miss screenshot, 2026-09-07: the tiles said
  // POSSESSION LOU — the away side — while the photograph showed white
  // jerseys on offence, which is the HOME frame. Two sources, and the
  // one this read was empty. `live.possession` comes from the
  // scoreboard's `situation` block, which college payloads routinely
  // omit; the play's `team` comes from the drive it belongs to, resolved
  // through `_side_key` into the same vocabulary as `home`/`away`, and
  // it was right on that card.
  //
  // Preferring the play is not just a fallback, it is the more correct
  // reading: the arc, the caption and the tiles all describe one play,
  // and the field under them should be that play's field.
  const who = (play && play.team) || lv.possession || "";
  const away = who && who === d.away;
  const code = PBP_FOOTBALL.has(league) ? league : "nfl";
  const stem = `field-${code}-${away ? "away" : "home"}-ball`;
  return `<picture>
      <source type="image/webp" srcset="img/field/${stem}@640.webp 640w, img/field/${stem}.webp 1280w"
        sizes="(max-width: 700px) 100vw, 700px">
      <img class="pbp-photo" src="img/field/${stem}.jpg"
        srcset="img/field/${stem}@640.jpg 640w, img/field/${stem}.jpg 1280w"
        sizes="(max-width: 700px) 100vw, 700px" alt="" decoding="async">
    </picture>`;
}

/* How far up the picture a play of `yards` reaches. */
function pbpFieldY(yards) {
  const d = Math.max(0, Number(yards) || 0);
  const y = PBP_FIELD.A - PBP_FIELD.B / (d + PBP_FIELD.C);
  // Never past the back of the end zone, however long the play was — the
  // caption carries the real number, the picture only has so much grass.
  return Math.max(PBP_FIELD.goal - 4, y);
}

/* WHERE THE BALL IS, ON A HUNDRED YARDS OF FIELD.
 * ---------------------------------------------------------------------
 * Ethan, 2026-09-07: "is there a way for both nfl and cfb to move the
 * players up the field depending on where the ball is on the field. its
 * a little hard to judge where the ball is on the field since the
 * players on the render stay in the same spot."
 *
 * The players cannot move — they are pixels in a photograph. So the
 * thing he actually needs, which is field position at a glance, is drawn
 * as a field instead of implied by one.
 *
 * IT READS `live.yard_line` AND NOTHING ELSE. That field exists for
 * exactly this, and engine/models.py states its convention once because
 * every consumer depends on it: 0-100 from the HOME team's own goal
 * line, so 0 is home's end zone, 50 is midfield, 100 is the away end
 * zone — "the field is drawn left-to-right with the home end zone on
 * the left, so x is a straight function of this number". This is that
 * function.
 *
 * It is emphatically NOT the play's own `yard_line`, which is ESPN's raw
 * `start.yardLine`. engine/sources/livescores.py refuses to draw with
 * that one: "its zero point is not documented and differs between the
 * endpoints — read wrong it puts the ball on the opposite forty, which
 * on a drawing is not a rounding error, it is the other team driving."
 *
 * No spot, no strip. `yard_line` is written only when the parse resolved
 * the side, so its absence is a fact about the feed rather than a gap to
 * paper over — the same rule the wall numbers and the batted-ball tiles
 * follow. */
function pbpFieldPosHTML(d, play) {
  const lv = (d || {}).live || {};
  // TWO SOURCES, AND THEY ARE NOT THE SAME FACT.
  //
  // `live.yard_line` is the scoreboard's spot for the NEXT snap.
  // `play.spot` is where the play this card is captioning was SNAPPED
  // FROM. On a forty-yard completion they are forty yards apart, so
  // they are never blended and the caption always says which one drew.
  //
  // The scoreboard leads because it answers the question the strip
  // asks — where is the ball NOW. It comes from ESPN's `situation`
  // block, which college payloads routinely omit entirely; that
  // absence is why Ethan saw no marker at all on a live Louisville
  // game, 2026-09-07: "I'm not seeing that yard line marker thing to
  // show where the ball is at." The play carries its own spot from
  // `yardsToEndzone` and is what college has.
  //
  // The spot and the arrow come from the SAME reading. Taking a
  // position from one source and a direction from the other is how a
  // strip ends up drawing a team driving the wrong way.
  const sb = Number(lv.yard_line);
  const fromBoard = isFinite(sb) && sb >= 0 && sb <= 100;
  const yard = fromBoard ? sb : Number((play || {}).spot);
  if (!isFinite(yard) || yard < 0 || yard > 100) return "";
  const W = 240, PAD = 16, span = W - PAD * 2;          // end zones at the ends
  const x = (n) => PAD + (n / 100) * span;
  // Home defends 0, so home's offence drives toward 100 and the away
  // offence drives toward 0. Unknown possession draws no arrow rather
  // than picking a direction.
  const pos = (fromBoard ? lv.possession : (play || {}).team) || "";
  const dir = pos && pos === d.home ? 1 : pos && pos === d.away ? -1 : 0;
  const ticks = [10, 20, 30, 40, 50, 60, 70, 80, 90].map((n) => `
    <line x1="${x(n).toFixed(1)}" y1="6" x2="${x(n).toFixed(1)}" y2="26"
      stroke="rgba(233,237,251,.18)" stroke-width="${n === 50 ? 0.8 : 0.4}"/>
    <text x="${x(n).toFixed(1)}" y="21" text-anchor="middle" font-size="5"
      fill="rgba(233,237,251,.42)" font-family="system-ui">${n > 50 ? 100 - n : n}</text>`).join("");
  const bx = x(yard);
  // The spot as a person would say it. `yard` counts up from the home
  // goal line, so under fifty is home's half and over fifty is away's,
  // and the number on the marker counts back down from midfield —
  // which is the same arithmetic `spot_to_yard_line` does in reverse.
  const side = yard < 50 ? (d.home || "") : yard > 50 ? (d.away || "") : "";
  const mark = Math.round(yard > 50 ? 100 - yard : yard);
  const where = side ? `${side} ${mark}` : "MIDFIELD";
  // Named for what it is, because the two sources are different facts.
  const cap = fromBoard ? `BALL ON ${where}` : `SNAP AT ${where}`;
  return `<div class="pbp-fpos">
    <svg viewBox="0 0 240 32" preserveAspectRatio="none" aria-hidden="true">
      <rect x="${PAD}" y="6" width="${span}" height="20" fill="rgba(46,110,60,.30)"/>
      <rect x="0" y="6" width="${PAD}" height="20" fill="rgba(233,237,251,.10)"/>
      <rect x="${W - PAD}" y="6" width="${PAD}" height="20" fill="rgba(233,237,251,.10)"/>
      ${ticks}
      <line x1="${bx.toFixed(1)}" y1="4" x2="${bx.toFixed(1)}" y2="28"
        stroke="var(--brand)" stroke-width="1.6"/>
      <circle cx="${bx.toFixed(1)}" cy="16" r="2.6" fill="var(--brand)"/>
      ${dir ? `<path d="M${(bx + dir * 9).toFixed(1)} 16 L${(bx + dir * 4.5).toFixed(1)} 12.6 L${(bx + dir * 4.5).toFixed(1)} 19.4 Z" fill="var(--brand)" opacity="0.9"/>` : ""}
      <text x="${PAD / 2}" y="19" text-anchor="middle" font-size="5.4" font-weight="700"
        fill="rgba(233,237,251,.62)" font-family="system-ui">${escapeHtml(d.home || "")}</text>
      <text x="${(W - PAD / 2).toFixed(1)}" y="19" text-anchor="middle" font-size="5.4"
        font-weight="700" fill="rgba(233,237,251,.62)"
        font-family="system-ui">${escapeHtml(d.away || "")}</text>
    </svg>
    <div class="pbp-fpos-cap">${escapeHtml(cap)}</div>
  </div>`;
}

/* The wind's direction as a phrase, or nothing.
 *
 * Two leagues ship two different things in the same field. Baseball's is
 * the wind's relation to the PARK — "out", "in", "cross" — because that
 * is what changes a home-run price. Football's is a compass bearing,
 * because a crosswind at Ford Field is not a thing and a 15 mph
 * northwester in Buffalo is. Both are real; neither is the other.
 *
 * Anything that is neither a known relation nor a bearing prints
 * nothing. That is the rule the raw-token bug taught: a card that says
 * "12 mph in" because a token went through unread is worse than a card
 * that says "12 mph". */
function pbpWindWord(dir) {
  if (!dir) return "";
  const d = String(dir).trim();
  if (PBP_WIND[d.toLowerCase()]) return " " + PBP_WIND[d.toLowerCase()];
  return /^[NSEW]{1,3}$/i.test(d) ? " " + d.toUpperCase() : "";
}

