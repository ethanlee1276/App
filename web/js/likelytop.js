/* MOST LIKELY'S CARDS SAY IT IN A LOOK (29 December 2026; the owner: "the Most Likely page better in every league").
   Fetched with the page's own line (js/prodline.js), never on a first visit. It adds to the cards js/app.js draws
   (obCardHTML, obRingHTML, obWhyLine), on the Most Likely page alone:

   WHAT THE PRICE NEEDS, ON THE RING. The ring fills to our chance; a mark on it stands at the chance the price has to
   have to break even, and the words under it say that number. A fill past the mark is a price that pays for our number;
   a fill short of it is a likely pick that costs too much.

   THE LAST TEN GAMES, AS BARS. Oldest to newest, tonight's line drawn across them, green where the pick would have won.
   The card's "7/10 L10" says how often; the bars say how lately and by how much.

   WHO HE PLAYS AND WHEN, BESIDE THE NAME. The page sorts by kickoff and no card said when that was.

   THE PICK OF THE DAY WEARS ITS NAME. The league's pick of the day is one of these cards (engine/potd build_likely)
   and nothing on the page said which.

   WHAT WE EXPECT, WHERE THE CARD HAD NO REASON. A pick whose matchup says nothing read "the model has no matchup step
   for this market" on its card. It says what we project and what the bet needs instead, and nothing when our projection
   sits on the wrong side of the line (the chance is then the market's as much as ours).

   A COLD RUN IS ANSWERED (30 December 2026). "1/5 L5" stood in red over a pick with nothing said about it. Every graded
   pick since 20 October whose player had cleared his number in none or one of his last five games, in the NBA, the NHL,
   the NFL and college basketball: 744, won 62.0% where we had said 60.3 (overs 429, 62.0 and 60.8; unders 315, 61.9 and
   59.6). So a run like that is no reason to leave the pick, and its card says so. Not said of a goal or a touchdown
   scorer, who misses most nights by nature, nor in a league it was not measured in. */
(function () {
  const TEN_W = 58, TEN_H = 18;
  let on = false;                                   // only while the Most Likely page draws itself

  //: The chance the price needs to break even, 0 to 1, or null.
  const needs = (r) => { const p = r && r.odds != null ? obImplied(r.odds) : null; return p > 0 && p < 1 ? p : null; };

  function markSVG(r) {
    const p = needs(r);
    return p == null ? "" : `<line class="lkt-need" x1="41" y1="24" x2="47" y2="24" transform="rotate(${(360 * p).toFixed(1)} 24 24)"/>`;
  }

  const recent = (r) => (r.recent_values || []).filter((v) => v != null && v !== "").map(Number).filter(Number.isFinite);   // newest first
  // The last ten games against tonight's number, oldest first: "" under five games, or for a bet with no number.
  function tenHTML(r) {
    const line = r.line == null ? NaN : Number(r.line);
    const vals = recent(r).slice(0, 10).reverse();
    if (r.kind === "game" || vals.length < 5 || !Number.isFinite(line)) return "";
    const under = String(r.side || "over").toLowerCase() === "under";
    const top = Math.max(line, ...vals) || 1, slot = TEN_W / vals.length;
    const won = (v) => (under ? v < line : v > line);
    const y = (TEN_H - (line / top) * TEN_H).toFixed(1);
    const bars = vals.map((v, i) => {
      const h = Math.max(1.5, (v / top) * TEN_H);
      return `<rect x="${(i * slot + .75).toFixed(1)}" y="${(TEN_H - h).toFixed(1)}" width="${(slot - 1.5).toFixed(1)}" height="${
        h.toFixed(1)}" rx="1"${won(v) ? ' class="lkt-hit"' : ""}/>`;
    }).join("");
    const said = `${under ? "Under" : "Over"} ${line} in ${vals.filter(won).length} of the last ${vals.length} games, oldest first: ${vals.join(", ")}`;
    return `<svg class="lkt-ten" width="${TEN_W}" height="${TEN_H}" viewBox="0 0 ${TEN_W} ${TEN_H}" role="img" aria-label="${escapeAttr(said)}"><title>${
      escapeHtml(said)}</title>${bars}<line x1="0" x2="${TEN_W}" y1="${y}" y2="${y}"/></svg>`;
  }

  function underHTML(r) {
    const p = needs(r), ten = tenHTML(r);
    if (p == null && !ten) return "";
    return `<span class="lkt-under">${p == null ? "" : `<span title="${
      escapeAttr(`${american(r.odds)} has to win ${Math.round(p * 100)}% of the time to break even: the mark on the ring`)}">needs ${Math.round(p * 100)}%</span>`}${ten}</span>`;
  }

  // "We expect 3.4 assists. He needs 3 or more." For a number the projection is on the right side of.
  function expectText(r) {
    const line = r.line == null ? NaN : Number(r.line), mu = r.projection == null ? NaN : Number(r.projection);
    if (r.kind === "game" || r.lane === "td" || !Number.isFinite(line) || !(mu > 0)) return "";
    const under = String(r.side || "over").toLowerCase() === "under";
    if (under ? mu >= line : mu <= line) return "";
    const said = Number.isInteger(line) ? (under ? line - 1 : line + 1) : (under ? Math.floor(line) : Math.ceil(line));
    if (said < 0) return "";
    const ours = mu >= 20 ? Math.round(mu) : mu.toFixed(1);
    // Between the line and the next whole number ("We expect 2.7. This needs 3 or more.") the two would seem to disagree.
    if (under ? mu > said && said > 0 : mu < said) return +ours === line ? "" : `We expect ${ours}, and the line is ${line}.`;
    return `We expect ${ours}. This needs ${said === 0 ? "none" : `${said} or ${under ? "fewer" : "more"}`}.`;
  }

  // The picks a cold run was measured on (above): the leagues, and the bets that are not long odds by nature.
  const COLD_IN = ["nba", "nhl", "nfl", "cbb"], RARE = ["goals", "anytime_td"];
  function coldText(r) {
    const line = r.line == null ? NaN : Number(r.line), five = recent(r).slice(0, 5);
    if (r.kind === "game" || !COLD_IN.includes(state.sport) || RARE.includes(r.market) || !(r.model_prob >= .5) || five.length < 5
      || !Number.isFinite(line)) return "";
    const under = String(r.side || "over").toLowerCase() === "under";
    if (five.filter((v) => (under ? v < line : v > line)).length > 1) return "";
    return under ? "Over this number lately. Unders like that have still won as often as we said."
      : "Cold lately. Picks this cold have still won as often as we said.";
  }

  // "vs MIA 8:30 PM", with the day when it is not today: the row's own start, else its game's on the board.
  function whenText(r) {
    if (r.kind === "game") return whenOf(r);
    const home = r.home || String(r.game || "").split("@")[1];
    return [r.opponent ? `${home === r.team ? "vs" : "at"} ${r.opponent}` : "", whenOf(r)].filter(Boolean).join(" ");
  }
  function whenOf(r) {
    const g = (((state || {}).data || {}).games || []).find((x) => r.game ? `${x.away}@${x.home}` === r.game
      : r.team && (x.home === r.team || x.away === r.team)) || {};
    const t = gameStartMs({ kickoff: r.kickoff || g.kickoff, date: /^\d{4}-\d\d-\d\d/.test(r.game_date || "") ? r.game_date : g.date });
    if (t == null) return "";
    const day = new Intl.DateTimeFormat("en-CA", tzOpts({ year: "numeric", month: "numeric", day: "numeric" }));
    return tzTime(t, day.format(t) === day.format(Date.now()) ? undefined : { weekday: "short", hour: "numeric", minute: "2-digit" });
  }

  // Is this card the league's Pick of the Day: the same man, bet, side and number, on a day the card calls a bet.
  function isPotd(r) {
    const d = ((state || {}).data || {}).pick_of_the_day || {}, p = d.pick;
    if (!p || p.below_bar || (d.verdict && d.verdict.call !== "bet")) return false;
    const key = (x) => [x.player || x.team, x.market, String(x.side || "").toLowerCase(), x.line == null ? "" : Number(x.line)].join("|");
    return key(p) === key(r);
  }

  const ring = obRingHTML, card = obCardHTML, why = obWhyLine, page = renderLikely;
  window.obRingHTML = (r) => (on ? ring(r).replace("</svg>", `${markSVG(r)}</svg>`) : ring(r));
  window.obWhyLine = (r) => {
    const own = why(r), said = (t) => (t ? `<span class="ob-plain ob-why1">${escapeHtml(t)}</span>` : "");
    return on ? (own || said(expectText(r))) + said(coldText(r)) : own;
  };
  window.obCardHTML = (r, rank, opts) => {
    const html = card(r, rank, opts);
    if (!on) return html;
    const when = whenText(r);
    const day = isPotd(r) ? `<span class="ml-tag lkt-day">${icon("star", 11)} Pick of the Day</span>` : "";
    return html.replace(/<\/span>(\s*<button class="ob-door")/, (m, door) => `${underHTML(r)}</span>${door}`)
      .replace(/(<span class="ob-what"><b>[^<]*)<\/b>/, (m, name) => `${when ? `${name} <small class="lkt-when">${escapeHtml(when)}</small></b>` : m}${day}`);
  };
  window.renderLikely = function (...a) {
    on = true;
    try { return page(...a); } finally { on = false; }
  };
  window.QBLikelyTop = { needs, tenHTML, expectText, coldText, whenText, isPotd };
  if (state.view === "likely") window.renderLikely();
})();
