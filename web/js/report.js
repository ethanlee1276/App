/* Qellys Book — the game report, drawn on the game page.
   ==========================================================================
   Ethan, 2026-10-19: "I want a full layed out detailed explanation for
   every nfl game just like how the report is. Obv keep out the prop picks
   but everything else it valuable information too have typed out so the
   user can just read it."

   engine/gamereport writes the report from what the board holds and this
   draws it block by block: paragraphs, headings, lists, tables, notes, and
   the players in the scan's own card shape. Each player opens his player
   page. Since 2026-11-14 the report also carries each game's parlays
   (engine/gameparlays; Ethan: "for each game ... make 4 3-leg parlays ...
   and 3 2-leg touchdown parlays"), the one place it names a price: every
   leg is a pick the board already posts, and the ticket says the price to
   take it at.

   LOADED ON FIRST USE (app.js loadReport), like js/extras.js and
   js/slip.js: the first game page with a report asks for it, so the
   site's first paint carries none of it. It runs in the page's global
   scope beside app.js and uses its helpers (escapeHtml, escapeAttr,
   slugify, teamName, playerAvatar) by name, only when drawing. */
(function () {
  "use strict";

  const TONE = { favorable: "up", unfavorable: "down", up: "up", down: "down" };

  /* WHO GETS THE BALL, IN COLOUR (Ethan, 2026-11-15, circling DET's "who
     gets the ball" line: "we can make the letters of there name green or
     red depending on in they are a breakout or favorite candidate or a
     unfavorable matchup"), AND THEN THE WHOLE REPORT ("Make the game report
     less confusing too I liked the names colored it made it easier to
     read"). A block's `names` (engine/gamereport.color_names) says each
     named player's matchup read: his name is green for a breakout
     candidate or a favorable matchup, red for an unfavorable one, plain for
     a neutral one, the same in every section, and every one opens the
     player's page. Its `marks` colour the injury words (out and doubtful
     red, questionable amber); a line's lead-in ("Who gets the targets:",
     "Kickoff:") is bold, so its subject stands out; and a rank is green in
     the league's top third and red in its bottom third, in a table and in a
     sentence alike (Ethan, 2026-11-15, "(3rd in the league)" and "(28th)"
     circled: "if it's good, then green, if it's bad, then red"). */
  const isWordChar = (ch) => !!ch && /[\p{L}\p{N}]/u.test(ch);
  const MARK = { down: "down", warn: "warn", up: "up" };
  function nameTag(name, v, inner) {
    const tone = TONE[(v || {}).tone] || "";
    const label = String((v || {}).label || "");
    return `<span class="gr-name${tone ? ` ${tone}` : ""}" data-open="player:${escapeAttr(slugify(name))}"${
      label ? ` title="${escapeAttr(label)}"` : ""}>${inner}${tone && label
      ? `<span class="gr-sr"> (${escapeHtml(label.toLowerCase())})</span>` : ""}</span>`;
  }
  /* The league's size for the report being drawn (engine/gamereport
     "rank_of"): a rank in a sentence is judged against it. */
  let RANK_OF = 0;
  /* A FINISHED GAME'S RESULTS (app.js pickResult, engine/gameresults;
     Ethan, 2026-11-16: "show ... if these props won or lost and if the
     parlays won or lost and what legs won and lost and if our game report
     and reads was correct"): the game page hands the report its grader
     once the game is over ({final, home, away, grade, words, ticket}), and
     every pick, read pick, parlay leg and ticket, and the call, says how it
     went. Null before the final, and on a page that grades nothing. */
  let RESULTS = null;
  /* A GAME UNDER WAY OR OVER (engine/reportkeep: its report and tickets kept
     from before the start, `kept`): its tickets are still drawn, each saying
     how it went, but there is nothing left to bet, so no "Bet it". */
  let CLOSED = false;
  /* THE PICKS' FACES (29 December 2026). "Our picks for this game" was the one list of bets with no face and no ring on it;
     a pick names its player but carries no photo, and the same report's parlay legs and player reads do. */
  let FACES = {};
  const facesOf = (r) => {
    const out = {}, add = (x) => { if (x && x.player && x.headshot) out[x.player] = x.headshot; };
    ((r || {}).sections || []).forEach((s) => ((s || {}).blocks || []).forEach((b) => ((b || {}).items || []).forEach((t) => {
      add(t);
      ((t || {}).legs || []).forEach(add);
    })));
    return out;
  };
  const pickFace = (v, sport) => {
    const b = v.bet || {}, ring = typeof chanceRing === "function" && v.chance ? chanceRing(v.chance, "gr-ring") : "";
    const face = v.player ? (typeof playerAvatar === "function" ? playerAvatar(v.player, v.team, { size: 34, headshot: v.headshot || FACES[v.player] }) : "")
      : /total/.test(b.market || "") && b.market !== "team_total" ? (typeof leagueMark === "function" ? leagueMark(sport, 30) : "")
      : v.team && typeof teamMarkIn === "function" ? teamMarkIn(sport, v.team, 30) : "";
    return face ? `<span class="gr-parlay-face" aria-hidden="true">${ring}${face}</span>` : "";
  };
  /* His last five games against the number: the ones that would have won it stand out, the rest are quiet. The sentence is
     the report's own (engine/gamereport.card_form); with no line or side to judge by it reads as it did. */
  const formHTML = (v) => {
    const b = v.bet || {}, side = String(b.side || "").toLowerCase(), line = b.line == null || b.line === "" ? NaN : Number(b.line);
    const text = escapeHtml(v.form);
    if (!Number.isFinite(line) || !["over", "under"].includes(side)) return text;
    return text.replace(/\((last \d+: )([\d., ]+)\)/, (m, lead, vals) => `(${lead}${vals.split(", ").map((x) =>
      ((side === "over" ? Number(x) > line : Number(x) < line) ? `<b class="hit">${x}</b>` : x)).join(", ")})`);
  };
  //: …or started by the reader's own clock, before the build that says so (24 December 2026). The clock speaks for a
  //: day: an older board is the build's to say; and a fresh scoreboard still before the start outranks it, for a late
  //: tip (app.js gameKickedOff).
  const begun = (g) => {
    const t = g && typeof gameStartMs === "function" ? gameStartMs(g) : null;
    const ago = Number.isFinite(t) ? Date.now() - t : -1;
    return ago >= 0 && ago < 864e5 && (typeof gameKickedOff !== "function" || gameKickedOff(g));
  };
  /* AN SGPX TICKET IS FOR BETTING UNTIL THE FIRST OF ITS GAMES STARTS (engine/sgpx ``starts_at``) AND IS LISTED UNTIL THE
     LAST DOES (``leaves_at``; 27 December 2026, the owner: one with "a game that is still waiting to start ... can still
     stay"). A set's blocks without the tickets whose games have all started: a heading goes with its last card and the
     opening line with the set's last heading. */
  const sgpxGoing = (t) => Date.parse((t || {}).starts_at) <= Date.now();
  function openSgpx(blocks) {
    const out = [], all = blocks || [];
    let lead = null, head = null, cards = 0;
    all.forEach((b, i) => {
      if (!b) return;
      if (b.type === "p" && (all[i + 1] || {}).type === "h") { lead = b; head = null; return; }
      if (b.type === "h") { head = b; return; }
      if (b.type !== "parlays") {
        if (b.type !== "note" || cards) out.push(b);
        return;
      }
      const items = (b.items || []).filter((t) => !(Date.parse((t || {}).leaves_at || (t || {}).starts_at) <= Date.now()));
      if (!items.length) return;
      out.push(...[lead, head].filter(Boolean), Object.assign({}, b, { items }));
      lead = head = null;
      cards += items.length;
    });
    return out;
  }
  function sgpxBlocks(blocks, posted) {
    const was = RESULTS, shut = CLOSED;
    RESULTS = null;
    CLOSED = false;
    POSTED = posted || null;                   // {sport, since}: each leg names its own game
    try { return openSgpx(blocks).map(block).join(""); } finally {
      RESULTS = was;
      CLOSED = shut;
      POSTED = null;
    }
  }
  /* A PAGE LEFT OPEN OVER A START (24 December 2026): ``draw`` runs again as the next of ``times`` (epoch ms) comes, so
     what can no longer be bet goes then and not at the page's next poll. The scoreboard is asked first, for up to 2.5 s
     (a late tip is not a start yet; app.js tipWatch draws again when it goes up), nothing is drawn under a moving thumb
     (whenStill), and the reader's place and folds are kept. A slower answer that says otherwise draws it again as it
     lands. The Parlays page, Report Picks and a game's page each arm it as they draw. */
  const _starts = {};
  // True when the answer moves a game across its start: the ball not up yet, or up after all.
  async function askScores() {
    const sport = state.sport, url = state.static ? "" : LIVE_FAST[sport];
    if (!url) return false;
    const begun = () => ((state.data || {}).games || []).map((g) => +gameKickedOff(g)).join();
    const was = begun();
    try {
      const r = await boardFetch(url, { cache: "no-cache" });
      if (r.ok) _tipRead = { league: sport, at: Date.now(), games: (await r.json()).games || [] };
    } catch (e) { /* the clock decides */ }
    tipWatch();
    return begun() !== was;
  }
  /* The page's cards by what they are, with where each is on the screen. placeKeep keeps how far down the page the
     reader is, which moves them when what has gone stood above; a browser's own hold does not outlive a redraw, and
     Safari has none. */
  function cardsAt(view) {
    const n = {}, out = new Map();
    for (const el of document.querySelectorAll(["[id^=gp-sec-]", ".gr-sec", ".gr-parlay", ".bp-card", ".rpk-game"]
      .map((s) => `#view-${view} ${s}`).join())) {
      const r = el.getBoundingClientRect();
      if (!r.height) continue;
      // Without its place in the list, which moves up as those above it leave.
      const rank = el.querySelector(".bp-rank"), text = el.textContent.replace(rank ? rank.textContent : "", "");
      const key = el.id || text.replace(/Bet it|\s+/g, " ").replace(/ +/g, " ").slice(0, 160);
      n[key] = (n[key] || 0) + 1;
      out.set(`${key}#${n[key]}`, r.top);
    }
    return out;
  }
  async function redraw(view, draw) {
    if (state.view !== view) return;
    const place = placeHold(), was = state.quiet;
    // What is on the screen, the first card from its top down before one that began above it.
    const seen = window.scrollY > 0 ? [...cardsAt(view)].filter(([, top]) => top < window.innerHeight)
      .sort(([, a], [, b]) => (a < 0) - (b < 0) || (a < 0 ? b - a : a - b)) : [];
    state.quiet = true;
    try { draw(); } finally { state.quiet = was; }
    // The Bet it buttons and the report's own cards are filled in just after: the place is kept once they are.
    await loadReport();
    await null;
    placeKeep(place);
    const now = seen.length && state.view === view ? cardsAt(view) : null;
    const kept = now && seen.find(([key]) => now.has(key));
    if (kept) window.scrollBy({ top: now.get(kept[0]) - kept[1], behavior: "instant" });
  }
  function startWatch(view, times, draw) {
    clearTimeout(_starts[view]);
    const at = Math.min(...times.filter((t) => t > Date.now()));
    if (!Number.isFinite(at)) return;
    const again = () => redraw(view, draw);
    // A wait past what a timer holds (24 days) would fire at once.
    _starts[view] = setTimeout(async () => {
      if (state.view !== view) return;
      let late = false;
      const asked = askScores();
      asked.then((moved) => { if (late && moved) whenStill(`start-${view}`, again); });
      await Promise.race([asked, new Promise((done) => setTimeout(done, 2500))]);
      late = true;
      whenStill(`start-${view}`, again);
    }, Math.min(at - Date.now() + 500, 2 ** 31 - 1));
  }
  const sgpxStarts = (blocks) => (blocks || []).flatMap((b) => ((b && b.type === "parlays" && b.items) || [])
    .flatMap((t) => [Date.parse((t || {}).starts_at), Date.parse((t || {}).leaves_at)]));
  const RES_TAG = { won: "gr-res won", lost: "gr-res lost", push: "gr-res even", void: "gr-res even",
                    pending: "gr-res even" };
  function resTag(bet) {
    if (!RESULTS || !bet || typeof RESULTS.grade !== "function") return "";
    const x = RESULTS.grade(bet);
    if (!x) return "";
    const words = typeof RESULTS.words === "function" ? RESULTS.words(x, bet) : x.status;
    return ` <span class="${RES_TAG[x.status] || RES_TAG.pending}">${escapeHtml(words)}</span>`;
  }
  //: A go-to scorer's touchdown on a finished game, once the record has graded
  //: one on him ("Scored", "Didn't score"); nothing before, and nothing when
  //: the record has none.
  function scorerTag(bet) {
    const x = RESULTS && bet && typeof RESULTS.grade === "function" ? RESULTS.grade(bet) : null;
    if (!x || !["won", "lost", "void"].includes(x.status)) return "";
    const words = x.status === "void" ? "Didn’t play" : x.status === "won"
      ? `Scored${Number(x.actual) > 1 ? ` ${Number(x.actual)}` : ""}` : "Didn’t score";
    return ` <span class="${RES_TAG[x.status]}">${escapeHtml(words)}</span>`;
  }
  /* WAS THE READ RIGHT (engine/reportgrade, 2026-11-16; Ethan: "we should
     report on if they actually did good or not, and if we were correct in our
     game report"). A finished game's report carries each read's grade: a
     player's number in the stat his read leans on against his own average, a
     team's against its own; right in green, wrong in red, the rest plain. */
  function gradeLine(gr) {
    if (!gr || !gr.words) return "";
    // A touchdown chance that scored reads as a hit (engine/reportfacts): a
    // chance is never right or wrong, but a reader wants the hit in green.
    const cls = gr.status === "right" || gr.status === "hit" ? "gr-graded won"
      : gr.status === "wrong" ? "gr-graded lost" : "gr-graded";
    return `<span class="${cls}">${escapeHtml(gr.words)}</span>`;
  }
  /* THE LINES AGAINST THE FINAL (engine/reportfacts.score_check, 2026-11-16;
     Ethan: "see if the data we were giving them were correct or not"): what
     the spread and the total said, what happened, who covered, which side of
     the total. Off the call's own `expect`, read before the game. */
  function winnerLinesHTML(b) {
    const f = RESULTS && RESULTS.final, e = b && b.expect;
    if (!f || f.home == null || f.away == null || !e) return "";
    const sp = Number(e.spread), tot = Number(e.total), home = RESULTS.home, away = RESULTS.away;
    const h = Number(f.home), a = Number(f.away), bits = [], after = [];
    if (e.spread != null && Number.isFinite(sp) && sp !== 0) {
      const fav = sp < 0 ? home : away, dog = fav === home ? away : home, line = Math.abs(sp);
      const fm = fav === home ? h - a : a - h;
      bits.push(`${teamName(fav)} ${e.fixed ? `−${line}` : `by ${line}`}`);
      after.push(fm > line ? `${teamName(fav)} covered` : fm === line ? "a push on the spread"
        : `${teamName(dog)} covered${fm < 0 ? " and won outright" : ""}`);
    }
    if (e.total != null && Number.isFinite(tot)) {
      bits.push(`total ${tot}`);
      after.push(h + a > tot ? "it went over" : h + a < tot ? "it went under" : "a push on the total");
    }
    if (!bits.length) return "";
    return `<div class="gr-res-lines">The lines: ${escapeHtml(bits.join(", "))} — ${escapeHtml(after.join("; "))}</div>`;
  }
  //: A ticket's verdict from its legs (app.js ticketResult): every leg that played won, or one lost.
  function ticketTag(legs) {
    if (!RESULTS || typeof RESULTS.ticket !== "function") return "";
    const bets = (legs || []).map((l) => l.bet || l);
    const x = bets.length && bets.every(Boolean) ? RESULTS.ticket(bets) : null;
    if (!x) return "";
    const won = (x.legs || []).filter((y) => y.status === "won").length;
    const words = { won: "Ticket won", lost: `Ticket lost · ${won} of ${bets.length} legs hit`, push: "Ticket void",
                    pending: "Final — waiting on the box score" }[x.status] || "";
    return words ? ` <span class="${RES_TAG[x.status] || RES_TAG.pending}">${escapeHtml(words)}</span>` : "";
  }
  const resNormR = (s) => String(s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
  //: The same fighter, as two feeds spell him: accents, case, a "Jr." and
  //: the order of his names aside, else the same surname and initial.
  function sameFighter(x, y) {
    const w = (s) => String(s || "").split(/\s+/).map(resNormR).filter((t) => t && !/^(jr|sr|ii|iii|iv)$/.test(t));
    const a = w(x), b = w(y);
    if (!a.length || !b.length) return false;
    if (a.join("") === b.join("") || [...a].sort().join(" ") === [...b].sort().join(" ")) return true;
    return a[a.length - 1] === b[b.length - 1] && a[0][0] === b[0][0];
  }
  //: Under the call on a finished game: right or wrong, with the score, and our ratings' own.
  function winnerResultHTML(b) {
    // A UFC fight (more.js ufcOutcome): right or wrong by who won, or no
    // winner; nothing when the winner is neither name the call says.
    if (RESULTS && RESULTS.ufc) {
      if (!RESULTS.winner) return `<div class="gr-res-call">${escapeHtml(RESULTS.how || "No winner")}</div>`;
      const mine = sameFighter(RESULTS.winner, b.team), theirs = sameFighter(RESULTS.winner, b.other);
      if (mine === theirs) return "";
      return `<div class="${mine ? "gr-res-call won" : "gr-res-call lost"}">${mine ? "Right" : "Wrong"}: ${
        escapeHtml(RESULTS.how || `${RESULTS.winner} won`)}</div>`;
    }
    const f = RESULTS && RESULTS.final;
    if (!f || f.home == null || f.away == null) return "";
    const score = `${teamName(RESULTS.away)} ${f.away}, ${teamName(RESULTS.home)} ${f.home}`;
    if (f.home === f.away) return `<div class="gr-res-call even">Final: ${escapeHtml(score)} — a tie</div>`;
    const won = f.home > f.away ? RESULTS.home : RESULTS.away;
    const right = won === b.team;
    const r = b.ratings;
    const ratings = r && !r.even ? ` · our ratings alone: ${r.team === won ? "right" : "wrong"}` : "";
    return `<div class="${right ? "gr-res-call won" : "gr-res-call lost"}">${right ? "Right" : "Wrong"}: ${
      escapeHtml(teamName(won))} won — ${escapeHtml(score)}${escapeHtml(ratings)}</div>`;
  }
  /* Green in the top third of a league of n, red in the bottom third. */
  function rankTone(r, n) {
    if (!(r > 0) || !(n > 0)) return "";
    const q = Math.ceil(n / 3);
    return r <= q ? "up" : r > n - q ? "down" : "";
  }
  /* THE RANKS IN A SENTENCE, where 1st is the best: "(4th)", "(3rd in the
     league)", "(12th in the country)", "(30th in the league; 13th this
     season alone)", "(24th, allowing 3.4 a carry)", "(13th of 49 running
     backs)", "ranks 22nd", "the league's 5th-ranked pass rush", and "the
     third-worst", "the best rate". A rank with no good or bad side of its
     own ("8th-most plays", "the 11th-fewest shots", "the third-highest
     total") is left plain. */
  const RANK_RE = "\\(\\d+(?:st|nd|rd|th)(?=(?: in the (?:league|country))?[);]|,| of \\d)"
    + "|ranks \\d+(?:st|nd|rd|th)\\b"
    + "|\\d+(?:st|nd|rd|th)(?= this season alone\\b|-ranked\\b)"
    + "|(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|\\d+(?:st|nd|rd|th))-(?:best|worst)\\b"
    + "|the (?:best|worst)(?= rate| in the)";
  function rankPaint(m, rest) {
    if (/(best|worst)$/.test(m)) {
      return m.replace(/(?:[a-z0-9]+-)?(?:best|worst)$/, (w) => `<span class="gr-rank ${/best/.test(w) ? "up" : "down"}">${w}</span>`);
    }
    const k = /(\d+)(?:st|nd|rd|th)/.exec(m);
    const tone = rankTone(Number(k[1]), Number((/^ of (\d+)/.exec(rest) || [])[1]) || RANK_OF);
    return tone ? m.replace(k[0], `<span class="gr-rank ${tone}">${k[0]}</span>`) : m;
  }
  /* THE OTHER NUMBERS WITH A GOOD AND A BAD SIDE, each for the team or
     player its sentence is about: what a defense gives up ("gives up the
     second-most points" red, "allows the sixth-fewest" green — the near
     third of the league only, as a rank), a result ("W 23-13" green, "L
     21-45" red), a goalie's form ("has stopped 4.2 more goals than expected"
     green, "has let in 3.4" red), a lineup against tonight's hand ("5%
     better than its average" green), and rest ("the rest edge" green, "the
     second night of a back-to-back" and a bullpen that "is tired" red). No
     capture groups: the painter reads the match's offset off its arguments. */
  const ORD = "(?:second|third|fourth|fifth|sixth|seventh|eighth|ninth|\\d+(?:st|nd|rd|th))";
  const GOOD_RE = `(?:gives? up|allows?|allowed|gave up) the (?:${ORD}-)?(?:most|fewest)\\b`
    + "|[WL] \\d+-\\d+"
    + "|(?:stopped|let in) \\d+(?:\\.\\d+)? more goals? than expected"
    + "|\\d+% (?:better|worse) than its average"
    + "|the rest edge|the second night of a back-to-back|is tired";
  const GOOD_ONE = new RegExp(`^(?:${GOOD_RE})$`);
  const WORD_ORD = { second: 2, third: 3, fourth: 4, fifth: 5, sixth: 6, seventh: 7, eighth: 8, ninth: 9 };
  function goodPaint(m) {
    const give = /^(.* the )((?:([a-z0-9]+)-)?(most|fewest))$/.exec(m);
    if (give) {
      const n = give[3] ? WORD_ORD[give[3]] || parseInt(give[3], 10) : 1;
      const q = RANK_OF > 0 ? Math.ceil(RANK_OF / 3) : 0;
      if (!(n > 0) || n > q) return m;
      return `${give[1]}<span class="gr-rank ${give[4] === "most" ? "down" : "up"}">${give[2]}</span>`;
    }
    const up = /^(?:W |stopped |\d+% better|the rest edge)/.test(m);
    return `<span class="gr-mark ${up ? "up" : "down"}">${m}</span>`;
  }
  /* Text with its named players, marked words and ranks drawn: one pass,
     longest first, so a name inside a longer one is left alone, and only
     where it stands whole. A table's cell passes ranks false: its table
     says its own league size (`rankCell`), or its ranks have no good side. */
  function painted(text, names, marks, ranks = true) {
    const out = escapeHtml(text);
    const by = new Map();
    Object.keys(names || {}).filter(Boolean).forEach((k) => by.set(escapeHtml(k), ["name", k]));
    Object.keys(marks || {}).filter((k) => k && MARK[marks[k]]).forEach((k) => {
      if (!by.has(escapeHtml(k))) by.set(escapeHtml(k), ["mark", k]);
    });
    const keys = [...by.keys()].sort((x, y) => y.length - x.length);
    const alts = keys.map((k) => k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).concat(ranks ? [RANK_RE, GOOD_RE] : []);
    if (!alts.length) return out;
    const re = new RegExp(alts.join("|"), "g");
    return out.replace(re, (m, at, str) => {
      if (isWordChar(str[at - 1]) || isWordChar(str[at + m.length])) return m;
      const hit = by.get(m);
      if (!hit) return GOOD_ONE.test(m) ? goodPaint(m) : rankPaint(m, str.slice(at + m.length));
      const [kind, k] = hit;
      return kind === "name" ? nameTag(k, names[k], m) : `<span class="gr-mark ${MARK[marks[k]]}">${m}</span>`;
    });
  }
  /* A line's lead-in, up to its first colon, in bold: "Who gets the
     targets:", "Kickoff:", "Script A, DET by 8 to 14 (17% of …):",
     "Amon-Ra St. Brown (WR):". Only a short one with no sentence inside it
     (a sentence ends on a word or a number, not on "St." or "D.J."). */
  function named(text, names, marks, lead, ranks = true) {
    const t = String(text == null ? "" : text);
    const m = lead ? /^([^:]{2,60}?):\s/.exec(t) : null;
    if (!m || /(?:[a-z]{3,}|\d)[.!?]\s/.test(m[1])) return painted(t, names, marks, ranks);
    const head = t.slice(0, m[1].length + 1);
    return `<b class="gr-lead">${painted(head, names, marks, ranks)}</b>${painted(t.slice(head.length), names, marks, ranks)}`;
  }
  /* A rank in a table ("+0.19 · 4th", "3.60 (3rd)") in its colour: the
     top third of the league green, the bottom third red (`rankTone`). */
  /* OUR RATINGS ALONE, ON THE CALL (Ethan, 2026-11-16, asked whether to show
     our own ratings' pick beside the call anyway: "Yes"). Shown, never
     followed: tagged unproven, and the call's own list says why
     (engine/gamereport.ratings_why). */
  function winnerRatingsHTML(r, pct) {
    if (!r || r.chance == null) return "";
    const p = Math.max(0, Math.min(1, Number(r.chance) || 0));
    const what = r.even ? "an even game" : `<b>${escapeHtml(r.name || teamName(r.team))}</b> ${pct(p)}`;
    return `<div class="gr-winner-alt"><span>Our ratings alone: ${what}${r.same === false ? ", the other side" : ""}</span>`
      + `<span class="gr-winner-tag">Unproven</span></div>`;
  }
  function rankCell(cell, of) {
    const t = String(cell == null ? "" : cell);
    const m = /^(.*?)( · |\s\()(\d+)(st|nd|rd|th)(\)?)$/.exec(t);
    const n = Number(of) || 0;
    if (!m || !n) return null;
    const tone = rankTone(Number(m[3]), n);
    return `${escapeHtml(m[1] + m[2])}${tone ? `<span class="gr-rank ${tone}">` : ""}${escapeHtml(m[3] + m[4])}${
      tone ? "</span>" : ""}${escapeHtml(m[5])}`;
  }
  /* The key, once, at the top of a report that colours anything: read off
     the drawn sections, so it names only the colours a reader will see. */
  function colourKey(body) {
    const has = (cls, tones) => new RegExp(`class="${cls} (?:${tones})"`).test(body);
    const names = has("gr-name", "up|down");
    const ranks = has("gr-rank", "up|down");
    const words = has("gr-mark", "up|down");
    const amber = has("gr-mark", "warn");
    if (!names && !ranks && !words && !amber) return "";
    const bits = [];
    if (names || ranks || words) {
      bits.push(`<span class="gr-name up">Green</span> is good for the team or player it’s about and
        <span class="gr-name down">red</span> is bad, so a red number on a defense is good news for the
        offense facing it.`);
    }
    if (names) {
      bits.push(`<span class="gr-name up">Green names</span> are a breakout candidate or a favorable matchup,
        <span class="gr-name down">red names</span> an unfavorable one; tap a name for the player’s page.`);
    }
    if (ranks) {
      bits.push(`A <span class="gr-rank up">green rank</span> is in the league’s top third, a
        <span class="gr-rank down">red rank</span> in its bottom third (1st is the best).`);
    }
    if (amber) bits.push(`<span class="gr-mark warn">Amber</span> is a player listed as questionable.`);
    return `<p class="gr-key"><b class="gr-lead">Reading the colors:</b> ${bits.join(" ")}</p>`;
  }

  /* What a league's report holds, for the reader without the paid key
     (engine/gamereport, engine/leaguereport). */
  const HOOPS = "the line and what it means, rest and travel, who carries each team, where each " +
    "defense gives, the injury report and what to check before tip-off";
  const HOLDS = {
    nfl: "the line and what it means, how the units rank, how each team plays, who is out and what it " +
      "opens, who’s guarding who, the trenches, the red zone, coaching and the schedule, how the game " +
      "could go and the players to watch",
    mlb: "the line and what it means, the pitching matchup, how each lineup hits tonight’s hand, the pens, " +
      "the park, the weather and the umpire, and the hitters set up to shine or struggle",
    nhl: "the line and what it means, the tale of the tape, the goalies, the injury report, and the " +
      "skaters set up to shine or struggle",
    nba: HOOPS, wnba: HOOPS, cbb: HOOPS,
  };
  HOLDS.cfb = HOLDS.nfl;

  /* His season, his last games, a trend and his red-zone work
     (engine/gamereport.form_lines): [[label, [lines]]]. */
  function form(rows) {
    if (!(rows || []).length) return "";
    return `<dl class="gr-form">${rows.map(([k, lines]) => `<div class="gr-form-row"><dt>${escapeHtml(k)}</dt>
      <dd>${(lines || []).map((l) => `<span>${escapeHtml(l)}</span>`).join("")}</dd></div>`).join("")}</dl>`;
  }

  /* The sections that read open — our picks for the game (the research's
     card, engine/gamereport.sec_card) and the short version; the rest fold
     to their titles. */
  // How the report did, on a finished game (engine/reportgrade), reads first.
  // …and if the starter plays or sits (step ABS): the biggest open question about the game, never folded away.
  // …and what each kind of game does to our picks (engine/gamereport.sec_kinds): what to look for before betting them.
  const OPEN_SECTIONS = ["graded", "card", "swing", "kinds", "short"];

  /* A rank as a bar's length: 1st the longest, last the shortest. */
  function rankWidth(rank, n) {
    const r = Number(rank), of = Number(n);
    if (!(r > 0) || !(of > 0)) return 0;
    return Math.max(4, Math.round(((of - r + 1) / of) * 100));
  }
  /* EACH OFFENSE AGAINST THE DEFENSE IT FACES, unit by unit (engine/
     gamereport._edge_chart): two bars a row, the longer the better, in
     the rank's own colour — and the edge, where the ranks sit far apart. */
  function matchbars(b) {
    const n = Number(b.rank_of) || RANK_OF;
    const bar = (rank, who) => {
      const tone = rankTone(Number(rank), n);
      return `<div class="gr-bar${tone ? ` ${tone}` : ""}"><span class="gr-bar-fill" style="--w:${rankWidth(rank, n)}%"></span>
        <span class="gr-bar-txt">${escapeHtml(who)} <b>${escapeHtml(ordinal(rank))}</b></span></div>`;
    };
    return `<div class="gr-chart gr-match">${(b.sides || []).map((sd) => `<div class="gr-match-side">
      <div class="gr-chart-head">${escapeHtml(teamName(sd.off))} offense <span>vs ${escapeHtml(teamName(sd.def))} defense</span></div>
      ${(sd.rows || []).map((row) => `<div class="gr-match-row">
        <div class="gr-match-label">${escapeHtml(row.label)}${row.edge
          ? ` <span class="gr-edge">edge ${escapeHtml(row.edge)}</span>` : ""}</div>
        ${bar(row.off, sd.off)}${bar(row.def, sd.def)}</div>`).join("")}</div>`).join("")}
      ${b.note ? `<p class="gr-note">${escapeHtml(b.note)}</p>` : ""}</div>`;
  }
  function ordinal(n) {
    const k = Math.abs(Number(n)) % 100;
    const suf = k >= 11 && k <= 13 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[k % 10] || "th");
    return `${n}${suf}`;
  }

  /* ONE SLIP FOR THE WHOLE TICKET (engine/socialfeed.combine_links, the
     feed's tail, here for the page): every leg's link at the same address,
     each carrying its selection as `name[0]=value` keys (FanDuel's
     `marketId[0]` / `selectionId[0]`), renumbered [0], [1], [2] and joined.
     Any other shape — another path, an unindexed selection, keys that
     disagree — is "" and the legs are offered one by one, never guessed. */
  function slipCombine(urls) {
    if (!(urls || []).length || urls.some((u) => !u)) return "";
    if (urls.length === 1) return urls[0];
    let base = null, plain = null;
    const indexed = [];
    for (let i = 0; i < urls.length; i++) {
      let u;
      try { u = new URL(urls[i]); } catch (e) { return ""; }
      if (u.protocol !== "https:" || u.hash) return "";
      const here = u.origin + u.pathname;
      if (base === null) base = here; else if (here !== base) return "";
      const q = [...u.searchParams.entries()];
      const idx = q.filter(([k]) => /^\w+\[0\]$/.test(k));
      const rest = q.filter(([k]) => !/^\w+\[\d+\]$/.test(k)).map(([k, v]) => `${k}=${v}`).sort().join("&");
      if (!idx.length || idx.length + q.filter(([k]) => !/^\w+\[\d+\]$/.test(k)).length !== q.length) return "";
      if (plain === null) plain = rest; else if (rest !== plain) return "";
      idx.forEach(([k, v]) => indexed.push([`${k.slice(0, -3)}[${i}]`, v]));
    }
    const enc = (x) => encodeURIComponent(x).replace(/%5B/g, "[").replace(/%5D/g, "]");
    const keep = plain ? plain.split("&").map((kv) => kv.split("=")).map(([k, v]) => `${enc(k)}=${enc(v || "")}`) : [];
    return `${base}?${keep.concat(indexed.map(([k, v]) => `${enc(k)}=${enc(v)}`)).join("&")}`;
  }
  /* BET THE WHOLE TICKET (Ethan, 2026-11-15: "add bet it buttons that adds the
     whole parlay too your sports book. Both td parlays and player prop
     parlays"). The ticket's legs carry the books that hold each one
     (engine/betlinks, `bet_links`); a book holding every leg in a form that
     joins gets one tile for the whole slip, a book holding every leg in a
     form that does not gets a tile per leg (they stack on the book's slip),
     and the rest are front doors. The sheet is the site's own Bet it sheet
     (app.js betSheetShow); no store app opens a sportsbook. */
  /* A BOOK THAT WON'T TAKE THE TICKET IS NOT OFFERED (8 December 2026; engine/gameparlays.main_books ``refused``:
     DraftKings will not take an over on assists beside an under on steals, FanDuel does). Its tiles and its door
     leave the sheet, and the sheet says why. */
  /* FanDuel's and DraftKings' word on a ticket, in the card's corner (bestparlays.js bpMainsHTML's, the same marks). */
  function mainsHTML(m) {
    const marks = [["fanduel", "FanDuel"], ["draftkings", "DraftKings"]].filter(([k]) => m && m[k]).map(([k, name]) => {
      const v = m[k], ok = v.ok === true ? "yes" : v.ok === false ? "no" : "unknown";
      return `<span class="bp-mb ${ok}" title="${escapeAttr(v.why || "")}"><b aria-hidden="true">${
        ok === "yes" ? "✓" : ok === "no" ? "✗" : "?"}</b> ${name}${v.ok === true && v.how === "yourway"
        ? ` <i class="bp-yw">· Your Way</i>` : ""}<span class="sr-only">: ${escapeHtml(v.why || "")}</span></span>`;
    });
    return marks.length ? `<span class="bp-mains">${marks.join("")}</span>` : "";
  }
  /* HOW A BOOK TAKES IT, UNDER THE LEGS (9 December 2026; bestparlays.js bpWayHTML's line): FanDuel's Your Way sets
     each leg's number on its own slip, or a book takes a leg at a number of its own that wins whenever ours does. */
  function mainsWays(m) {
    return [["fanduel"], ["draftkings"]].map(([k]) => (m || {})[k])
      .filter((v) => v && v.ok === true && (v.how === "yourway" || v.how === "kinder")).map((v) => v.why);
  }
  /* …and in the Bet it sheet, why a book won't take it where that is not a refused pair (those are `barred`): a
     card's ✗ says it in a title, which a phone never shows; the sheet is where a reader goes to place it. */
  function mainsNot(m) {
    return [["fanduel"], ["draftkings"]].map(([k]) => (m || {})[k])
      .filter((v) => v && v.ok === false && !v.refused && v.why).map((v) => v.why);
  }
  function parlayBet(legs, what, mains) {
    if (typeof bookTileHTML !== "function" || typeof bookHomeTilesHTML !== "function") return "";
    if ((typeof storeApp === "function" && storeApp()) || !(legs || []).length) return "";
    const n = legs.length;
    const ok = (u) => typeof u === "string" && u.toLowerCase().startsWith("https://");
    const key = (t) => (typeof bookKey === "function" && bookKey(t)) || String(t || "").toLowerCase().replace(/[^a-z0-9]/g, "");
    const barred = Object.entries(mains || {}).filter(([, v]) => v && v.refused);
    const per = legs.map((l) => {
      const m = new Map();
      (l.bet_links || []).forEach((x) => { if (x && ok(x[1]) && !m.has(x[0]) && !barred.some(([k]) => k === key(x[0]))) m.set(x[0], [x[1], x[2]]); });
      return m;
    });
    const books = [];
    per.forEach((m) => m.forEach((_, t) => { if (!books.includes(t)) books.push(t); }));
    const rows = books.map((t) => {
      const cells = per.map((m) => m.get(t) || null);
      const have = cells.filter(Boolean).length;
      return { t, cells, have, one: have === n ? slipCombine(cells.map((c) => c[0])) : "" };
    }).sort((a, b) => (b.have - a.have) || ((b.one ? 1 : 0) - (a.one ? 1 : 0)) || String(a.t).localeCompare(String(b.t)));
    const whole = rows.filter((r) => r.one);
    const each = rows.filter((r) => !r.one && r.have === n);
    const tile1 = whole.map((r) => bookTileHTML(r.t, r.one, null, `all ${n} legs · one slip`, ""));
    const tile2 = each.flatMap((r) => r.cells.map((c, i) => bookTileHTML(r.t, c[0], c[1], "bet slip", `Leg ${i + 1} of ${n}`)));
    const doors = bookHomeTilesHTML(whole.concat(each).map((r) => (typeof bookKey === "function" ? bookKey(r.t) : r.t)));
    return `<span class="betit-box gr-betit"><button type="button" class="betit" aria-haspopup="dialog">Bet it</button>
      <template class="betit-tpl"><div class="betit-head"><b>Bet it</b><span>${escapeHtml(what || "")}</span></div>
        ${tile1.length ? `<p class="betit-h">The whole ticket, one slip</p><div class="betit-grid">${tile1.join("")}</div>` : ""}
        ${tile2.length ? `<p class="betit-h">${tile1.length ? "Or leg by leg" : "Leg by leg"}</p><div class="betit-grid">${tile2.join("")}</div>` : ""}
        ${doors ? `<p class="betit-h">${tile1.length || tile2.length ? "Or key it in at" : "Key it in at"}</p><div class="betit-grid pages">${doors}</div>` : ""}
        ${barred.length ? `<p class="betit-fine">${escapeHtml(barred.map(([, v]) => v.why).join(". "))}.</p>` : ""}
        ${mainsWays(mains).length ? `<p class="betit-fine">${escapeHtml(mainsWays(mains).join(". "))}.</p>` : ""}
        ${mainsNot(mains).length ? `<p class="betit-fine">${escapeHtml(mainsNot(mains).join(". "))}.</p>` : ""}
        <p class="betit-fine">${tile2.length ? "A tile tagged by leg carries that leg only; add each one and they stack on the same slip as a parlay. " : ""}A same-game parlay is priced by the book, and pays less than the legs' own prices multiplied. Opens the book in a new tab; you place the bet there. Prices move — check before you place. 21+ · Gambling problem? 1-800-GAMBLER</p></template></span>`;
  }

  /* WHAT ONE MISS COSTS (29 December 2026). A card said how likely each leg is and how likely all of them are, and not
     what happens the rest of the time: the usual parlay that loses, loses by a single leg, and one leg is the whole bet.
     Of 100 parlays like it, how many miss by one leg and how many by more: with the chance printed on the card (``pct``),
     which is not said again, they make the hundred. From the legs' own chances and our chance of the lot. */
  function outOf(ps, joint, pct) {
    const p = (ps || []).map(Number), all = Number(joint);
    if (![2, 3].includes(p.length) || !p.every((x) => x > 0 && x < 1) || !(all > 0 && all < 1)) return null;
    const apart = p.reduce((a, x) => a * x, 1);
    const one = p.reduce((a, x) => a + (apart / x) * (1 - x), 0);
    // Two legs: exact whatever ties them. Three: what is left once all three land, shared as legs taken apart share it.
    const near = p.length === 2 ? p[0] + p[1] - 2 * all : (one * (1 - all)) / (1 - apart);
    const win = pct == null ? Math.round(100 * all) : pct;
    const miss = Math.max(0, Math.min(100 - win, Math.round(100 * near)));
    return { win, one: miss, more: 100 - win - miss, words: `${miss} in 100 miss by one leg, ${100 - win - miss} by ${
      p.length === 2 ? "both" : "more"}. One miss loses it.` };
  }
  const outOfHTML = (x) => (x ? `<span class="of100-bar" aria-hidden="true"><i style="width:${x.win}%"></i><i class="one" style="width:${
    x.one}%"></i></span><span>${escapeHtml(x.words)}</span>` : "");

  /* …AND WHAT IT COSTS A READER WHO BETS MORE THAN ONE OF THEM (29 December 2026). A game's three lean on the same few legs:
     of the 666 games that posted two three-leg tickets or more, 16 November to 28 December, every one had a leg on two of
     them, and 65% of the 839 tickets one leg lost were lost by a leg another of the game's tickets wore too (45% of 971
     two-leg ones). Said once above them, for the legs on the most of them. ``ts``: a ticket each, its legs as [who, the
     leg's own words]; ``gone``: how many more stand there with a man ruled out, not to be bet and not counted. */
  function sharedLegs(ts, gone) {
    const by = new Map(), n = (ts || []).length;
    (ts || []).forEach((legs) => new Map(legs.map((l) => [l[1] || l[0], l])).forEach((l, k) => {
      by.set(k, { who: l[0] || l[1], pick: k, n: (by.get(k) || { n: 0 }).n + 1 });
    }));
    const most = Math.max(0, ...[...by.values()].map((x) => x.n));
    if (n < 2) return "";
    const these = (k) => (gone ? `the ${k} you can still bet` : `these ${k}`);
    if (most < 2) return `No leg is on two of ${these(n)}, so one miss costs one parlay.`;
    const top = [...by.values()].filter((x) => x.n === most);
    // Two of one player's legs are told apart by their numbers.
    const named = top.slice(0, 3).map((x) => ([...by.values()].filter((y) => y.who === x.who).length > 1 ? x.pick : x.who));
    if (top.length > 3) named.push(`${top.length - 3} more`);
    const who = named.length < 3 ? named.join(" and ") : `${named.slice(0, -1).join(", ")} and ${named[named.length - 1]}`;
    const all = most === n;
    return `If you bet more than one: ${who} ${top.length > 1 ? "are each" : "is"} on ${all ? `${n === 2 ? `both${gone ? "" : " of these"}` : `all ${n}`}${gone ? " you can still bet" : ""}`
      : `${most} of ${these(n)}`}, so one miss there loses ${n === 2 ? "both" : all ? "every one" : `${most} of them`}.`;
  }

  /* WHAT THE GAME'S TOTAL SAYS, above its touchdown parlays (29 December 2026; engine/gameparlays.td_outlook): each side's
     expected points and touchdowns off the over/under and the spread, a football for each touchdown and a part of one for
     the rest, then how often scorers have landed together at a total like it. */
  function tdLine(b) {
    const sides = (b.teams || []).filter((t) => t && t.team && Number(t.tds) >= 0);
    if (sides.length !== 2) return "";
    const all = Math.round(sides.reduce((n, t) => n + Number(t.tds), 0) * 10) / 10;
    const mark = (t) => (typeof teamMarkIn === "function" ? teamMarkIn(b.sport, t.team, 22) : "");
    const name = (t) => (typeof teamNameIn === "function" ? teamNameIn(b.sport, t.team) : teamName(t.team));
    const most = Math.min(7, Math.max(...sides.map((t) => Number(t.tds)))); // both strips start at one line
    return `<div class="gr-tdl" style="--m:${most}"><div class="gr-tdl-head"><b>Over/under ${escapeHtml(String(b.total))}</b><span>about ${
      escapeHtml(String(all))} touchdowns expected</span></div>
      ${sides.map((t) => `<div class="gr-tdl-side">${mark(t)}<span class="gr-tdl-who"><b>${escapeHtml(name(t))}</b>
        <small>${escapeHtml(String(t.points))} points expected</small></span>
        <span class="gr-tdl-balls" style="--n:${Math.min(7, Number(t.tds))}" aria-hidden="true"></span>
        <b class="gr-tdl-n">${Number(t.tds).toFixed(1)}</b></div>`).join("")}
      ${b.land_text ? `<p class="gr-note">${escapeHtml(b.land_text)}</p>` : ""}</div>`;
  }

  /* HOW EACH PICK HOLDS UP (29 December 2026; engine/gamereport.sec_kinds, engine/scriptodds). A row a pick, a column a kind
     of game: the favorite's rout on the left to the underdog's on the right, then a low-scoring and a high-scoring game.
     Over each column stands how often that game happens here, and each cell is greener or redder the further it lands
     from the pick's own chance; the number is always printed. On a phone the pick's name stands over its own cells. */
  function heatHTML(b) {
    const h = b.heat, rows = b.rows || [], n = (h.sub || []).length, was = heatWas(h);
    if (!n || !rows.length) return "";
    const most = Math.max(...(h.often || []).map(Number), 0.01), on = (i) => (was.at.includes(i) ? " was" : "");
    const side = (t) => t === h.fav || t === h.dog;
    const mark = (t) => (side(t) && typeof teamMarkIn === "function" ? teamMarkIn(b.sport, t, 16) : "");
    const cls = { 2: "u2", 1: "u1", "-1": "d1", "-2": "d2" };
    return `<div class="gr-heat-wrap">${b.title ? `<div class="gr-table-title">${escapeHtml(b.title)}</div>` : ""}
      <div class="gr-heat" role="table" style="--hn:${n}">
        <div class="gr-heat-row" role="row"><span class="gr-heat-corner" role="columnheader">${escapeHtml((b.head || [])[0] || "")}</span>${
          (h.groups || []).map(([g, k]) => `<span class="gr-heat-g" role="columnheader" aria-colspan="${Number(k)}" style="grid-column:span ${Number(k)}">${
            mark(g)}${escapeHtml(g)}${side(g) ? " wins by" : ""}</span>`).join("")}</div>
        <div class="gr-heat-row" role="row"><span class="gr-heat-corner" role="columnheader">Our chance</span>${h.sub.map((s, i) => `<span class="gr-heat-s${on(i)}" role="columnheader">
            <span class="gr-heat-often"><i style="height:${Math.max(6, Math.round((100 * Number(h.often[i] || 0)) / most))}%"></i></span>
            <small>${Math.round(100 * Number(h.often[i] || 0))}%</small><b>${escapeHtml(s)}</b></span>`).join("")}</div>
        ${rows.map((r, j) => `${(b.parts || {})[j] ? `<div class="gr-heat-row" role="row"><span class="gr-heat-part" role="rowheader" aria-colspan="${n + 1}">${
          escapeHtml(b.parts[j])}</span></div>` : ""}<div class="gr-heat-row" role="row"><span class="gr-heat-name" role="rowheader">${(b.opens || [])[j]
          ? `<button class="gr-heat-open" type="button"${b.opens[j]}>${escapeHtml(String(r[0]))}</button>`
          : `<span>${named(String(r[0]), b.names, null, false, false)}</span>`} <b>${escapeHtml(String(r[1]))}</b></span>${
          r.slice(2).map((c, i) => `<span class="gr-heat-c ${cls[((h.tone || [])[j] || [])[i]] || ""}${on(i)}" role="cell">${escapeHtml(String(c))}</span>`).join("")}</div>`).join("")}
      </div>${was.words ? `<p class="gr-heat-was">${escapeHtml(was.words)}</p>` : ""}${b.note ? `<p class="gr-note">${escapeHtml(b.note)}</p>` : ""}</div>`;
  }
  /* THE SAME GRID OVER THE PICKS THAT STAND OUTSIDE A REPORT (29 December 2026; engine/scriptodds.stamp): a game's Most
     Likely picks, on the Most Likely page and on the game's own page. The owner, 24 September: "there could be 10 different
     most likely bets for one game but … they can all fall into a different game script … clarify what falls under what game
     script … figure out how we can organize that for the user." So how the game could go comes first, then what its picks
     share, and each pick stands under the kind of game it does best in, by what ten seasons show and not by a rule of
     thumb. ``rows``: the page's own picks; ``open(r)``: the attribute that opens one. */
  function kindsHTML(sport, g, rows, opts) {
    const k = (g && g.kinds) || {}, words = k.words || [], often = (k.often || []).map(Number), shown = RESULTS;
    const mine = (rows || []).filter((r) => r && r.kinds && words.length && (r.kinds.p || []).length === words.length);
    if (!mine.length) return "";
    const all = words.map((w, i) => i), usual = all.filter((i) => often[i] >= 0.07);
    const best = (r) => {
      const i = (usual.length ? usual : all).reduce((a, x) => (r.kinds.p[x] > r.kinds.p[a] ? x : a));
      return (r.kinds.t || [])[i] > 0 ? i : 99;
    };
    const parts = {}, flat = [], by = new Map();
    mine.slice().sort((a, b) => Number(b.model_prob) - Number(a.model_prob)).forEach((r) => {
      const i = best(r);
      by.set(i, (by.get(i) || []).concat(r));
    });
    [...by].sort((a, b) => b[1].length - a[1].length || a[0] - b[0]).forEach(([i, rs]) => {
      parts[flat.length] = i === 99 ? "Much the same in every kind of game" : `Best ${/^a /.test(words[i]) ? "in" : "with"} ${words[i]}`;
      flat.push(...rs);
    });
    const open = (opts && opts.open) || (() => "");
    RESULTS = null;                       // a finished game's own columns are its report's: these picks are for one still to come
    try {
      return `<div class="gr-kinds"><ul class="gr-list">${(k.lines || []).map((t) => `<li>${named(t, null, null, true)}</li>`).join("")}</ul>${
        heatHTML({ sport, head: ["Pick"], heat: { ...k, tone: flat.map((r) => r.kinds.t) }, parts, opens: flat.map(open), note: opts && opts.note,
          rows: flat.map((r) => [pickWords(r), `${Math.round(100 * Number(r.model_prob))}%`, ...r.kinds.p.map((p) => `${p}%`)]) })}</div>`;
    } finally { RESULTS = shown; }
  }
  //: Which kinds a finished game turned out to be: the columns to mark and the words under the grid.
  function heatWas(h) {
    const f = RESULTS && RESULTS.final, none = { at: [], words: "" };
    if (!f || f.home == null || f.away == null || !(h.cuts || []).length) return none;
    const home = RESULTS.home, a = Number(f.away), x = Number(f.home), k = h.cuts.length;
    if (![home, RESULTS.away].includes(h.fav) || !Number.isFinite(a + x)) return none;
    const m = h.fav === home ? x - a : a - x, at = [], said = [];
    if (m !== 0) {
      const i = h.cuts.findIndex((c) => Math.abs(m) >= c);
      if (i >= 0) {
        at.push(m > 0 ? i : 2 * k - 1 - i);
        said.push(`${teamName(m > 0 ? h.fav : h.dog)} by ${Math.abs(m)}`);
      }
    }
    if (h.low != null && a + x <= Number(h.low)) { at.push(2 * k); said.push(`low-scoring, ${a + x} in all`); }
    else if (h.high != null && a + x >= Number(h.high)) { at.push(2 * k + 1); said.push(`high-scoring, ${a + x} in all`); }
    return at.length ? { at, words: `What it turned out to be: ${said.join(" and ")}. The outlined columns are that kind of game.` } : none;
  }

  /* HOW YOU SEE IT (30 December 2026). Every reader has a view on the game, and its parlays stood in one order for all of
     them. Tap a kind of game and they go best fit first, each with two numbers side by side: as posted, and if you are
     right. Both come with the parlay (engine/scriptodds: its chance in each kind of game, measured on past seasons), so a
     tap asks nobody for anything. Nothing we posted changes, only the order on this screen while a button is pressed; a
     second tap gives ours back. One piece of code for a game's own report and the Parlays page's By game tab.
     ``kinds``: the game's half (scriptodds.head): how often each kind of game happens here, the favorite's biggest win first
     to the underdog's, then a low-scoring and a high-scoring one. "By 8 or more" starts where the report's own words start
     it (scriptodds.could: the last cut but one, 3 in hockey), and what is under it is close. */
  const SEE = new Map();     // a game: the button pressed, on either page, for this visit
  const SEE_MOVES = 5;       // points some parlay has to move under a button for the buttons to be worth their place
  const SEE_HINT = "Tap one: the parlays below go best fit first, size by size, each with its chance if you are right.";
  /* WHAT A CALL IS WORTH, said under it (measured 30 December 2026 on our own graded parlays, 16 November to 28 December:
     5,456 of them in 824 games of five leagues, every button called on every game). When the call was right the parlays it
     moved up 5 points or more had been posted at 29.7 in 100, we said 39.5 and 43.4 landed (1,212 times; 40.6 and 47.5 in
     the two halves); when it was wrong they landed 28.5 where we had posted 30.3 (4,102). For somebody who calls each kind
     of game as often as it happens, the first of the list landed no more than the first of ours (two-leg 43.6 and 44.9 in
     100, three-leg 30.9 and 31.4), so it says that as well. */
  const SEE_NOTE = "Checked on 824 finished games: when the call was right, the parlays it lifted 5 points or more landed 43 times in 100, where we had posted 30. When it was wrong, 28. No strong view? Our own order did as well.";
  function seeButtons(kinds, sport) {
    const h = kinds || {}, often = (h.often || []).map(Number), cuts = (h.cuts || []).map(Number), k = cuts.length, m = 2 * k;
    if (k < 2 || !h.fav || !h.dog || often.length < m || !often.every((x) => x >= 0)) return [];
    const by = cuts[k - 2], near = by - 1, unit = { nhl: " goals", mlb: " runs" }[sport] || "";
    const club = (t) => (typeof teamNameIn === "function" ? teamNameIn(sport, t) : teamName(t));
    const at = (a, b) => often.map((x, i) => i).slice(a, b), win = (t) => `${club(t)} by ${by} or more`;
    const close = near > 2 ? `${near} or fewer` : near > 1 ? "1 or 2" : "1";
    const out = [{ key: "fav", team: h.fav, at: at(0, k - 1), label: win(h.fav), say: win(h.fav) },
      { key: "close", at: at(k - 1, k + 1), label: `Decided by ${close}`, say: `A game decided by ${close}` },
      { key: "dog", team: h.dog, at: at(k + 1, m), label: win(h.dog), say: win(h.dog) }];
    if (h.low != null && often.length > m) {
      out.push({ key: "low", at: [m], label: `Low-scoring, ${Math.floor(Number(h.low))}${unit} or fewer`, say: "A low-scoring game" });
    }
    if (h.high != null && often.length > m + 1) {
      out.push({ key: "high", at: [m + 1], label: `High-scoring, ${Math.ceil(Number(h.high))}${unit} or more`, say: "A high-scoring game" });
    }
    out.forEach((b) => { b.share = Math.round(100 * b.at.reduce((n, i) => n + often[i], 0)); });
    out[1].share = Math.max(0, 100 - out[0].share - out[2].share);    // who wins by how much: the three say 100
    return out;
  }
  /* A parlay's chance if the call is right: its chances in the button's columns, each weighed by how often it happens. */
  function seeChance(p, fav, kinds, b) {
    const h = kinds || {}, often = (h.often || []).map(Number), m = 2 * (h.cuts || []).length;
    let q = (p || []).map(Number);
    if (!b || !q.length || q.length !== often.length || !q.every((x) => x >= 0)) return null;
    // Posted while the other side was the favorite: its winning columns are turned round (scriptodds.turned).
    if (fav && fav !== h.fav) q = q.slice(0, m).reverse().concat(q.slice(m));
    const w = b.at.reduce((n, i) => n + often[i], 0);
    return w > 0 ? Math.round(100 * b.at.reduce((n, i) => n + q[i] * often[i], 0) / w) : null;
  }
  //: What a card carries for it: the block it stays in, its chance as posted, then its chance under each button.
  function seeTag(kinds, sport, t) {
    const now = seeButtons(kinds, sport).map((b) => seeChance(t.p, t.fav, kinds, b));
    return `${t.g || 0}|${t.as}|${now.length && now.every((x) => x != null) ? now.join(",") : ""}`;
  }
  //: …read back under the nth button (none pressed: -1, and no second number).
  function seeRead(tag, n) {
    const [g, as, now] = String(tag).split("|");
    return { g: Number(g), as, now: now && n >= 0 ? Number(now.split(",")[n]) : null };
  }
  /* The places of one list's cards (``tags``, in our own order) once the nth button is pressed: best fit first inside each
     block, one we have not measured at the block's end, and with none pressed our own order as it stood. */
  function seeOrder(tags, n) {
    const xs = tags.map((t) => seeRead(t, n)), fit = (i) => (xs[i].now == null ? -1 : xs[i].now), at = xs.map((x, i) => i);
    return n < 0 ? at : at.sort((a, b) => xs[a].g - xs[b].g || fit(b) - fit(a) || a - b);
  }
  /* The row above a game's parlays (``ts``: {as, p, fav} each). "" with fewer than two we have measured; one quiet line
     where no button moves any of them. */
  function seeRowHTML(kinds, sport, ts, key) {
    const btns = seeButtons(kinds, sport);
    const read = (ts || []).map((t) => [t.as, btns.map((b) => seeChance(t.p, t.fav, kinds, b))])
      .filter(([, now]) => now.length && now.every((x) => x != null));
    if (read.length < 2) return "";
    if (!read.some(([as, now]) => now.some((x) => Math.abs(x - as) >= SEE_MOVES))) {
      return `<p class="gr-see-none">How this game goes changes little for these parlays.</p>`;
    }
    const mark = (b) => (b.team && typeof teamMarkIn === "function" ? teamMarkIn(sport, b.team, 18) : "");
    const one = (b) => `<button type="button" class="gr-see-b" data-see-b="${b.key}" data-say="${
      escapeAttr(`${b.say} happens about ${b.share} times in 100 here.`)}" aria-pressed="false"><b>${escapeHtml(b.label)}</b><span>${
      mark(b)}${b.share} in 100</span><i aria-hidden="true" style="--n:${b.share}%"></i></button>`;
    const row = (xs) => (xs.length ? `<div class="gr-see-row">${xs.map(one).join("")}</div>` : "");
    return `<div class="gr-see" data-gr-see="${escapeAttr(key)}" role="group" aria-label="How do you see this game?">
      <p class="gr-see-q">How do you see this game?</p><div class="gr-see-rows">${row(btns.slice(0, 3))}${row(btns.slice(3))}</div>
      <p class="gr-see-say" role="status">${SEE_HINT}</p><p class="gr-see-note" hidden>${SEE_NOTE}</p></div>`;
  }
  /* What is pressed, put on the page: the cards move inside their own block (three-leg, two-leg, scorers; one with a man
     ruled out stays last), and each says its two numbers. The cards themselves move, so what is open in one stays open. */
  function seeShow(row, glide) {
    const on = SEE.get(row.dataset.grSee), btns = [...row.querySelectorAll("[data-see-b]")], n = btns.findIndex((b) => b.dataset.seeB === on);
    btns.forEach((b, i) => b.setAttribute("aria-pressed", String(i === n)));
    row.querySelector(".gr-see-say").textContent = n < 0 ? SEE_HINT
      : `${btns[n].dataset.say} The parlays below go best fit first, size by size. Tap it again for our order.`;
    row.querySelector(".gr-see-note").hidden = n < 0;
    const cards = [...(row.closest(".bp-game-sec, .gr-sec") || document).querySelectorAll("[data-see]")], lists = new Map();
    const from = glide ? cards.map((c) => c.getBoundingClientRect()) : [];
    cards.forEach((c, i) => {
      if (c._seeAt == null) c._seeAt = i;
      lists.set(c.parentElement, (lists.get(c.parentElement) || []).concat(c));
    });
    lists.forEach((cs, list) => {
      const ours = cs.slice().sort((a, b) => a._seeAt - b._seeAt), want = seeOrder(ours.map((c) => c.dataset.see), n).map((i) => ours[i]);
      if (want.some((c, i) => c !== cs[i])) want.forEach((c) => list.appendChild(c));
      want.forEach((c, i) => {
        const { as, now } = seeRead(c.dataset.see, n), rank = c.querySelector(".bp-rank");
        let line = c.querySelector(".gr-see-line");
        if (rank) { rank.textContent = String(i + 1); rank.setAttribute("aria-label", `Number ${i + 1}`); }
        if (now == null) { if (line) line.remove(); return; }
        if (!line) {
          line = document.createElement("p");
          line.className = "gr-see-line";
          (c.querySelector(".gr-parlay-odds, .bp-posted") || c.firstElementChild).after(line);
        }
        line.innerHTML = `<span>${as}% as posted.</span> <span><b class="${now > as ? "up" : now < as ? "down" : ""}">${now}%</b> if you are right.</span>`;
      });
    });
    if (!glide) return;
    cards.forEach((c, i) => {
      const to = c.getBoundingClientRect(), x = from[i].left - to.left, y = from[i].top - to.top;
      if (Math.abs(x) + Math.abs(y) > 2 && typeof c.animate === "function") {
        c.animate([{ transform: `translate(${x}px, ${y}px)` }, { transform: "none" }], { duration: 260, easing: "cubic-bezier(.2, .7, .2, 1)" });
      }
    });
  }
  function seeTap(b) {
    const row = b.closest("[data-gr-see]"), key = row && row.dataset.grSee;
    if (!key) return;
    if (SEE.get(key) === b.dataset.seeB) SEE.delete(key);
    else SEE.set(key, b.dataset.seeB);
    seeShow(row, !(typeof reduceMotion !== "undefined" && reduceMotion));
  }
  /* A report's: the game's half off its own grid (engine/gamereport.sec_kinds), for the parlays drawn while it stands here,
     and none once the game has begun. */
  let SEE_AT = null;
  const seeOf = (r) => (CLOSED ? null : (((r.sections || []).find((s) => s && s.key === "kinds") || {}).blocks || [])
    .map((b) => b && b.heat).find(Boolean) || null);
  const seeItem = (t, out) => {
    const m = /^(\d{1,3})% by our numbers/.exec(String(t.price_line || ""));      // the number its own card prints
    return { g: out ? 1 : 0, as: m ? Number(m[1]) : Math.round(100 * Number(t.joint || 0)), p: t.kinds, fav: t.kinds_fav };
  };
  /* The Parlays page's: the slot above a game's cards filled and each card given its numbers (js/bestparlays.js draws both
     before this file is in). ``ts``: a parlay each, in the order of the cards. */
  function seePut(slot, kinds, sport, key, ts) {
    slot.innerHTML = seeRowHTML(kinds, sport, ts, key);
    const row = slot.querySelector("[data-gr-see]"), box = slot.parentElement;
    if (!row || !box) return;
    [...box.querySelectorAll(".bp-card")].forEach((c, i) => { if (ts[i]) c.dataset.see = seeTag(kinds, sport, ts[i]); });
    if (SEE.has(key)) seeShow(row);
  }

  /* THE SAFER VERSION OF A PARLAY (29 December 2026; engine/saferlines). The owner's research for the Giants at Lions game
     asked for less of the same men than our report did: six of its seven legs came in, and every player-prop parlay of
     ours lost. So under each two- and three-leg parlay stand the same men at easier numbers, all at one book, with how
     often that lands and what it pays drawn beside ours. Shown, never posted: the record keeps it apart. SAFER_NOTE is
     engine/saferlines.NOTE, said once under a game's parlays. */
  const SAFER_NOTE = "A safer version is the same players at easier numbers, all at one book. Played back over 2,218 of our parlays since mid-November it would have landed 51 times in 100 where ours landed 36. It pays less, so it did no better for money: with the legs’ prices multiplied both came out behind, and the easier numbers’ prices in that test were worked out, not real. We count it apart from our record. A book’s own price for a parlay is usually lower than its legs multiplied, more so with three.";
  function saferHTML(s) {
    const legs = (s && s.legs) || [], ours = (s && s.ours) || {};
    if (!legs.length) return "";
    // Before the game: what it pays at the legs' prices now, and nothing where the book took one of them down.
    const shut = !CLOSED && legs.some((m) => m.gone), pays = shut ? "" : (!CLOSED && s.pays_now) || s.pays;
    const pct = (p) => Math.round(Math.max(0, Math.min(1, Number(p) || 0)) * 100);
    const row = (name, p, pays, cls) => `<p class="${cls}"><span>${name}</span><span class="gr-safer-bar" aria-hidden="true"><i style="width:${
      pct(p)}%"></i></span><span><b>${pct(p)}%</b> to land</span><span>${pays ? `pays ${escapeHtml(pays)}` : ""}</span></p>`;
    // Before the game each leg at the book's price now, as the parlay's own legs are; a number it lists no longer says so.
    const price = (m) => (!CLOSED && m.gone ? `<span class="gr-safer-px gone">not listed now</span>`
      : `<span class="gr-safer-px">${escapeHtml(oddsWords(!CLOSED && m.now ? m.now : m.odds))}</span>`);
    return `<div class="gr-safer"><p class="gr-safer-head"><b>Safer version</b><span>${escapeHtml(s.book || "")}</span></p>
      <ul>${legs.map((m) => `<li${m.moved ? "" : ' class="same"'}><span>${escapeHtml(m.pick || "")}</span>${price(m)}</li>`).join("")}</ul>
      <div class="gr-safer-both">${row("Safer", s.joint, pays, "safe")}${
        ours.joint ? row("As posted", ours.joint, ours.pays, "ours") : ""}</div>${
        shut ? `<p class="gr-safer-take">The safer one can’t be placed now: ${escapeHtml(s.book || "its book")} no longer lists all of it</p>`
        : s.take && !CLOSED ? `<p class="gr-safer-take">Take the safer one at ${escapeHtml(s.take)} or better</p>` : ""}</div>`;
  }
  //: …and once the game is over, whether it landed: each easier number against what the man really did ("" where a leg
  //: has no number yet, or fewer than two of them played). ``bets``: the parlay's own legs; ``rs``: their results.
  function saferEnd(s, bets, rs) {
    const legs = (s && s.legs) || [];
    if (!legs.length || legs.length !== bets.length) return "";
    const live = [];
    for (let i = 0; i < legs.length; i++) {
      const r = rs[i] || {}, did = r.actual == null || r.actual === "" ? NaN : Number(r.actual);
      if (!Number.isFinite(did)) {
        if (r.status === "void") continue;
        return "";
      }
      const over = ["OVER", "YES"].includes(String((bets[i] || {}).side || "").toUpperCase());
      live.push({ hit: over ? did > Number(legs[i].line) : did < Number(legs[i].line), pick: legs[i].pick || "", did });
    }
    if (live.length < 2) return "";
    const missed = live.filter((l) => !l.hit);
    return `<p class="gr-safer-end ${missed.length ? "lost" : "won"}">${icon(missed.length ? "cross" : "check", 13)}<span><b>The safer version ${
      missed.length ? "missed" : "landed"}</b>${missed.length ? `: ${escapeHtml(missed.map((l) => `${l.pick} (${l.did})`).join(", "))}`
      : `${s.pays && live.length === legs.length ? ` at ${escapeHtml(s.pays)}` : ""}: ${escapeHtml(live.map((l) => l.pick).join(", "))}`}</span></p>`;
  }

  function block(b) {
    if (!b || !b.type) return "";
    if (b.type === "matchbars") return matchbars(b);
    if (b.type === "tdline") return tdLine(b);
    /* WHO WE THINK WINS (engine/gamereport.sec_verdict, Ethan 2026-11-16): the
       call, and its chance as a bar split between the two clubs. */
    if (b.type === "winner") {
      const p = Math.max(0, Math.min(1, Number(b.chance) || 0)), pct = (x) => `${Math.round(x * 100)}%`;
      // The other side's share is what the call's leaves, so the two say 100 (70% and 30%, never 31%).
      const rest = `${100 - Math.round(p * 100)}%`;
      const us = b.name || teamName(b.team), them = b.other_name || teamName(b.other);
      return `<div class="gr-winner">
        <div class="gr-winner-head"><span class="gr-winner-k">${escapeHtml(b.word || "Our call")}</span>
          <b class="gr-winner-team">${escapeHtml(us)}</b><span class="gr-winner-p">${pct(p)} to win</span></div>
        <div class="gr-winner-bar" role="img" aria-label="${escapeAttr(`${us} ${pct(p)}, ${them} ${rest}`)}"><i style="width:${(p * 100).toFixed(1)}%"></i></div>
        <div class="gr-winner-legend"><span>${escapeHtml(us)} ${pct(p)}</span><span>${escapeHtml(them)} ${rest}</span></div>
        ${winnerRatingsHTML(b.ratings, pct)}
        ${winnerResultHTML(b)}
        ${winnerLinesHTML(b)}
      </div>`;
    }
    // A game's "parlays post at Sun 11:45 AM ET" (step ABH) carries its post time: said in the reader's zone.
    if (b.type === "p") return `<p class="gr-p">${named(b.post_at ? postNote({ threes_note: b.text, post_at: b.post_at }) : b.text,
      b.names, b.marks, true)}${gradeLine(b.grade)}</p>`;
    /* HOW THESE READS HAVE DONE (engine/reportrecord.track_lines): a graded
       section's kind of read, its record on finished games so far. */
    if (b.type === "track") return `<p class="gr-track">${escapeHtml(b.text)}</p>`;
    if (b.type === "h") return `<h4 class="gr-h">${escapeHtml(b.text)}</h4>`;
    /* THE NEWS ABOUT THE TWO CLUBS (engine/gamereport.sec_news): each
       headline as its publisher wrote it, opening on their site. */
    if (b.type === "headlines") return newsListHTML(b.items || []);
    if (b.type === "note") return `<p class="gr-note">${named(b.text, b.names, b.marks)}</p>`;
    if (b.type === "list") {
      return `<ul class="gr-list">${(b.items || []).map((t, i) => `<li>${named(t, b.names, b.marks, true)}${
        gradeLine((b.grades || [])[i])}</li>`).join("")}</ul>`;
    }
    if (b.type === "table" && b.fold) {
      // EVERY NUMBER, ONE TAP UNDER THE CHART that draws its ranks.
      return `<details class="gr-fold-tbl"><summary>${b.heat ? "" : "Every number: "}${escapeHtml(b.title || "the table")}</summary>${
        block(Object.assign({}, b, { fold: false, title: b.heat ? "" : b.title }))}</details>`;
    }
    if (b.type === "table" && b.heat) return heatHTML(b);
    if (b.type === "table") {
      const head = b.head || [];
      return `<div class="gr-table-wrap">${b.title ? `<div class="gr-table-title">${escapeHtml(b.title)}</div>` : ""}
        <table class="agate gr-table"><thead><tr>${head.map((h, i) =>
          `<th${i ? ' class="num"' : ""}>${escapeHtml(h)}</th>`).join("")}</tr></thead>
        <tbody>${(b.rows || []).map((r) => `<tr>${r.map((c, i) =>
          `<td${i ? ' class="num"' : ""}>${(i && b.rank_of && !(b.rank_skip || []).includes(r[0])
            && rankCell(c, b.rank_of)) || named(String(c), b.names, null, false, false)}</td>`).join("")}</tr>`).join("")}</tbody></table>
        ${b.note ? `<p class="gr-note">${escapeHtml(b.note)}</p>` : ""}</div>`;
    }
    if (b.type === "verdicts" || b.type === "players") {
      return `<div class="gr-people">${(b.items || []).map((v) => {
        const tone = TONE[v.verdict || v.tone] || "";
        const door = v.player ? ` data-open="player:${escapeAttr(slugify(v.player))}"` : "";
        const who = [v.team ? teamName(v.team) : "", v.pos, v.role].filter(Boolean).join(" · ");
        // His name in his read's colour where the block says it (the
        // basketball report's "Who carries each team"); the card opens him.
        const nt = b.type === "players" ? ((b.names || {})[v.player] || {}) : {};
        const ntone = TONE[nt.tone] || "";
        return `<div class="gr-person ${tone}"${door}>
          <div class="gr-person-head">${playerAvatar(v.player, v.team, { size: 36, headshot: v.headshot })}
            <span class="gr-person-who"><b${ntone ? ` class="gr-name ${ntone}" title="${escapeAttr(nt.label || "")}"` : ""}>${
              b.type === "verdicts" ? named(v.title, b.names) : escapeHtml(v.player)}${ntone && nt.label
              ? `<span class="gr-sr"> (${escapeHtml(String(nt.label).toLowerCase())})</span>` : ""}</b>
              <span>${escapeHtml(who)}</span></span>
            ${v.label ? `<span class="ms-read-tag ${tone}">${escapeHtml(v.label)}</span>` : ""}
            ${v.status ? `<span class="ms-read-tag gr-status">${escapeHtml(v.status)}</span>` : ""}</div>
          ${b.type === "verdicts"
            ? ((v.why || []).length ? `<ul class="gr-why">${v.why.map((w, i) => `<li>${named(w, b.names, null, true)}${
                i === 0 && v.scorer_bet ? scorerTag(v.scorer_bet) : ""}</li>`).join("")}</ul>` : "")
            : v.text ? `<p class="gr-person-text">${named(v.text, b.names)}</p>` : ""}
          ${v.pick ? `<p class="gr-person-pick">${named(v.pick, b.names)}${v.bet ? resTag(v.bet) : ""}</p>` : ""}
          ${gradeLine(v.grade)}
          ${form(v.form)}
        </div>`;
      }).join("")}</div>`;
    }
    /* WHAT WE LEFT OFF, AND WHY (engine/leftoff, 29 December 2026): the parlays' own backups and who is next in line,
       then the bets we would otherwise like, each with the one thing that kept it off. None is a pick: each carries its
       bet as `off`, and a finished game marks it off the same results the picks are marked by. */
    if (b.type === "left") {
      const went = (b.items || []).map((v) => v.off && RESULTS && typeof RESULTS.grade === "function" ? RESULTS.grade(v.off) : null)
        .filter((x) => x && (x.status === "won" || x.status === "lost"));
      const won = went.filter((x) => x.status === "won").length;
      return `${went.length > 1 ? `<p class="gr-left-went">${won} of these ${went.length} landed.</p>` : ""}
        <div class="gr-people">${(b.items || []).map((v) => {
          const tone = TONE[v.tone] || "";
          const said = [v.team ? teamName(v.team) : "", v.price, v.chance ? `we say ${Math.round(100 * v.chance)}%` : ""];
          return `<div class="gr-person ${tone}"${v.player ? ` data-open="player:${escapeAttr(slugify(v.player))}"` : ""}>
            <div class="gr-person-head">${playerAvatar(v.player, v.team, { size: 36, headshot: v.headshot })}
              <span class="gr-person-who"><b>${named(v.title, b.names)}</b>
                <span>${escapeHtml(said.filter(Boolean).join(" · "))}</span></span>
              <span class="ms-read-tag ${tone}">${escapeHtml(v.label)}</span></div>
            <p class="gr-person-text">${named(v.why, b.names)}${resTag(v.off)}</p>
          </div>`;
        }).join("")}</div>`;
    }
    /* OUR PICKS FOR THIS GAME (engine/gamereport.sec_card, 2026-11-15): the
       research's card — each pick, best first, with its price, our chance,
       the most to pay, how often he cleared it, why, and how its kind hit. */
    if (b.type === "picks") {
      // A finished game's pick wears how it went, as a settled ticket's leg does (step ACC): green or red.
      const went = (v) => {
        const x = v.bet && RESULTS && typeof RESULTS.grade === "function" ? RESULTS.grade(v.bet) : null;
        return x && (x.status === "won" || x.status === "lost") ? ` ${x.status}` : "";
      };
      return `<ol class="gr-picks">${(b.items || []).map((v) => [v, pickFace(v, (POSTED || {}).sport)]).map(([v, face]) => `<li class="gr-pick${
        face ? " faced" : ""}${went(v)}"${v.player ? ` data-open="player:${escapeAttr(slugify(v.player))}"` : ""}>
        <div class="gr-pick-head">${face}<span class="gr-pick-n">${escapeHtml(String(v.rank || ""))}</span>
          <b class="gr-pick-what">${named(v.pick || "", b.names)}</b>${v.price
            ? ` <span class="gr-pick-px">${escapeHtml(!CLOSED && v.now_price ? v.now_price : v.price)}</span>` : ""}${v.tier
            ? ` <span class="gr-pick-tier">${escapeHtml(v.tier)}</span>` : ""}${v.read_only
            ? ` <span class="gr-pick-read">Read, not a bet</span>` : ""}${v.price_grade && v.price_grade.grade
            // The price against our number (engine/pricegrade; the NBA's and hockey's picks).
            ? ` <span class="gr-pick-grade ${escapeAttr(v.price_grade.grade)}">${escapeHtml(v.price_grade.label || "")}</span>`
            : ""}${v.bet ? resTag(v.bet) : ""}</div>
        ${pickWas(v, b.group)}${legNewsHTML(newsOn(Object.assign({ team: (v.bet || {}).team }, v)), "gr-leg-news")}
        ${v.read_only ? `<p class="gr-pick-readwhy">${escapeHtml(v.read_only)}</p>` : ""}
        ${v.numbers ? `<p class="gr-pick-num">${escapeHtml(v.numbers)}</p>` : ""}
        ${v.price_grade && v.price_grade.words ? `<p class="gr-pick-gradewhy">${escapeHtml(v.price_grade.words)}</p>` : ""}
        ${v.form ? `<p class="gr-pick-form">${formHTML(v)}</p>` : ""}
        ${(v.why || []).length ? `<ul class="gr-why">${v.why.map((w) => `<li>${named(w, b.names, b.marks, true)}</li>`).join("")}</ul>` : ""}
        ${v.kind ? `<p class="gr-pick-kind">${escapeHtml(v.kind)}</p>` : ""}</li>`).join("")}</ol>`;
    }
    /* EACH GAME'S PARLAYS (engine/gameparlays, 2026-11-14): its two strongest
       picks as two-leg tickets (2026-11-18), two or three three-leg tickets and
       three scorer pairs, each leg with its price, our chance and why, the
       script the ticket needs, its backups and caveats. */
    if (b.type === "parlays") {
      const items = (xs) => (xs || []).map((x) => `<li>${escapeHtml(x)}</li>`).join("");
      /* THE TICKET'S CHANCE, DRAWN (19 November 2026; Ethan: "make sure it looks the best it can and we are
         using the best graphics"). The price line opened with the number in a row of small grey words
         ("49% by our numbers · fair +104 · take it at +114 or better"): the one figure a reader weighs a
         ticket by read like a footnote. The number now stands large beside a bar filled to it, toned by
         how likely the ticket is (40% and up, 25% and up, a long shot), and the rest of the line follows.
         The number is the line's own (the build's rounding), so the two cannot disagree. */
      /* THE LEAST PRICE TO TAKE, ON ITS OWN (22 December 2026). A read of the season's graded game tickets had the
         four leagues' at +9% to +28% at our take price and, at the legs' own prices multiplied, the NFL's and the
         NBA's under water: the price a book pays decides a ticket, and the card said it mid-line in small grey
         words. Before the game it stands in a box of its own, with what the legs multiply to now and whether a book
         is likely to pay enough after its same-game cut (engine/parlays BEST_CASE_SGP_TAX, WORST_CASE_SGP_TAX). The
         box says it once: the price line's own words on it and the caveat that says the same are left out. */
      const TAKE_RE = /(?:^|\s*·\s*)take it at ([+\u2212-]\d+) or better/, OWN_RE = /own prices multiplied pay/;
      const decOf = (w) => {
        const m = /(?:^|\s)([+\u2212-])(\d{3,})(?=\s|$)/.exec(String(w || ""));
        return !m ? null : m[1] === "+" ? 1 + Number(m[2]) / 100 : 1 + 100 / Number(m[2]);
      };
      const takeSays = (t) => {
        const m = !CLOSED && TAKE_RE.exec(String(t.price_line || ""));
        const need = m && decOf(m[1]);
        if (!need) return null;
        const legs = t.legs || [], out = { words: m[1], tone: "", now: "" };
        // Legs of different games (an SGPX ticket) take no same-game cut; a leg no book lists now has no price.
        if (cross || ![2, 3].includes(legs.length) || legs.some((l) => l.now_gone)) return out;
        const decs = legs.map((l) => decOf(l.now || l.price));
        if (decs.some((d) => !d)) return out;
        const pays = decs.reduce((a, d) => a * d, 1), two = legs.length === 2;
        const best = pays * (two ? 0.96 : 0.88), worst = pays * (two ? 0.85 : 0.70);
        const multiplied = `The legs multiply to ${oddsWords(Math.round(pays >= 2 ? (pays - 1) * 100 : -100 / (pays - 1)))} now`;
        out.tone = best < need ? "short" : worst >= need ? "clears" : "close";
        out.now = best < need ? `${multiplied}. Even a small same-game cut puts that under our price: likely a pass.`
          : worst >= need ? `${multiplied}, enough even after a big same-game cut.`
          : `${multiplied}. After a book’s same-game cut it can land on either side, so check first.`;
        return out;
      };
      const takeBox = (say) => (say ? `<div class="gr-parlay-take${say.tone ? ` ${say.tone}` : ""}"><b>Only at ${
        escapeHtml(say.words)} or better</b><span>Pass if your book pays less for the whole parlay.${
        say.now ? ` ${escapeHtml(say.now)}` : ""}</span></div>` : "");
      const caveats = (t) => ((takeSays(t) || {}).now ? (t.caveats || []).filter((c) => !OWN_RE.test(String(c)))
        : t.caveats || []);
      const odds = (t, say) => {
        let line = String(t.price_line || "");
        if (say) {
          line = line.replace(TAKE_RE, "");
          if (say.now) line = line.split(" · ").filter((x) => !OWN_RE.test(x)).join(" · ");
        }
        const m = /^(\d{1,3})% by our numbers\s*/.exec(line);
        if (!m) return line ? `<p class="gr-parlay-price">${escapeHtml(line)}</p>` : "";
        const pct = Math.min(100, Number(m[1])), rest = line.slice(m[0].length).replace(/^·\s*/, "");
        const of = CLOSED || (cross && sgpxGoing(t)) ? null : outOf((t.legs || []).map((l) => l.chance), pct / 100, pct);
        return `<div class="gr-parlay-odds ${pct >= 40 ? "hi" : pct >= 25 ? "mid" : "lo"}"><b>${pct}%</b>
          <span class="gr-parlay-meter" aria-hidden="true"><i style="width:${pct}%"></i>${of ? `<i class="one" style="width:${of.one}%"></i>` : ""}</span><span>by our numbers</span></div>
          ${of ? `<p class="gr-parlay-of">${escapeHtml(of.words)}</p>` : ""}
          ${rest ? `<p class="gr-parlay-price">${escapeHtml(rest)}</p>` : ""}`;
      };
      // Each leg wears its player's face (the club's helmet where the board has none), as the picks above do, in the
      // ring that fills to his chance: the Parlays page's own (29 December 2026; the owner: "Use headshots instead").
      const face = (l) => (l.player && typeof playerAvatar === "function"
        ? `<span class="gr-parlay-face">${typeof chanceRing === "function" && l.chance ? chanceRing(l.chance, "gr-ring") : ""}${
          playerAvatar(l.player, l.team, { size: 34, headshot: l.headshot })}</span>` : "");
      /* A FINISHED GAME'S TICKET, SETTLED (step ACC; Ethan's screenshot of a betting app's "Recently Settled"
         list): each leg in its box, green when it won and red when it lost, the ticket green or red as a whole,
         the units it won or lost at the price the card said to take it at (the record's price,
         engine/parlayledger: take_dec). What the card said before the game is one tap under it. */
      /* The market in the reader's words ("Passing Yards"): the board's leg carries them; a leg the report
         wrote says them in its own words ("Joe Burrow over 249.5 passing yards", gameparlays.pick_words). */
      const label = (t, l, bet) => {
        if (bet.market_label || bet.game) return bet.market_label || "";
        const own = (t.bet_legs || []).find((x) => x && x.player === bet.player && x.market === bet.market);
        if (own && own.market_label) return own.market_label;
        const said = String(l.pick || ""), line = bet.line == null || bet.line === "" ? "" : String(Number(bet.line));
        const head = `${[bet.player, String(bet.side || "").toLowerCase(), line].filter(Boolean).join(" ")} `;
        return bet.player && said.startsWith(head)
          ? said.slice(head.length).replace(/(^|[\s+(-])([a-z])/g, (m, p, c) => p + c.toUpperCase()) : "";
      };
      const settled = (t) => {
        if (!RESULTS || typeof RESULTS.ticket !== "function" || typeof settledTicketHTML !== "function") return "";
        const bets = (t.legs || []).map((l) => (l.bet ? Object.assign({}, l.bet, {
          market_label: label(t, l, l.bet) || undefined, headshot: l.bet.headshot || l.headshot }) : null));
        const x = bets.length && bets.every(Boolean) ? RESULTS.ticket(bets) : null;
        if (!x) return "";
        const why = (t.legs || []).filter((l) => (l.why || []).length)
          .map((l) => `<div class="gr-parlay-sub">${escapeHtml(l.pick || "")}</div><ul class="gr-why">${items(l.why)}</ul>`).join("");
        const more = `${saferEnd(t.safer, bets, x.legs || [])}<details class="st-tix-more"><summary>How we built it</summary>${odds(t)}${t.cls
          ? `<p class="gr-parlay-classwhy"><span class="gr-parlay-class ${escapeAttr(t.cls)}">${escapeHtml(t.cls_label || "")}</span>${
            t.cls_why ? ` ${escapeHtml(t.cls_why)}` : ""}</p>` : ""}${why}${
          t.script ? `<p class="gr-parlay-script">${escapeHtml(t.script)}</p>` : ""}${
          t.rule_note ? `<p class="gr-parlay-rule${t.td_rule ? " ok" : ""}">${escapeHtml(t.rule_note)}</p>` : ""}${
          (t.links || []).length ? `<ul class="gr-list gr-parlay-links">${items(t.links)}</ul>` : ""}</details>`;
        // The price the card said to take it at: its decimal on the Report Picks page, its American odds in a report.
        const take = Number(t.take_dec) > 1 ? Number(t.take_dec) : Number(t.take) > 0 ? 1 + Number(t.take) / 100
          : Number(t.take) < 0 ? 1 + 100 / Math.abs(Number(t.take)) : null;
        return settledTicketHTML({ title: t.title, status: x.status, dec: take, more,
          legs: bets.map((bet, i) => ({ bet, res: (x.legs || [])[i] || null, words: ((t.legs || [])[i] || {}).pick, open: true })) },
        { sport: RESULTS.sport, home: RESULTS.home, away: RESULTS.away, final: RESULTS.final, date: RESULTS.date });
      };
      /* AN SGPX TICKET (engine/sgpx, step ACI) joins legs from different games: each leg says its game, and
         this game's result grades none of the others, so the card is never drawn settled here. */
      const cross = b.kind === "sgpx";
      /* A day ticket's leg from a later game says it was picked before that game's inactives (engine/sgpx, step
         ACM), or in college before that game posted (step ACO): the words come with the leg. */
      const gameTag = (l) => (cross && l.game
        ? ` <span class="gr-parlay-game">${escapeHtml(String(l.game).replace("@", " at "))}${
          l.early ? ` · ${escapeHtml(typeof l.early === "string" ? l.early : "picked before its inactives")}` : ""}</span>`
        : "");
      const bettable = (b.items || []).filter((t) => !(t.legs || []).some((l) => (newsOn(l, t) || {}).out));
      const both = CLOSED || cross ? "" : sharedLegs(bettable.map((t) => (t.legs || []).map((l) => [l.player, l.pick])),
        (b.items || []).length - bettable.length);
      return `${both ? `<p class="gr-parlay-both">${escapeHtml(both)}</p>` : ""}<div class="gr-parlays">${(b.items || []).map(goodSpares).map((t) => {
        const done = !cross && settled(t);
        if (done) return done;
        const news = (t.legs || []).map((l) => newsOn(l, t)), outs = news.filter((n) => n && n.out);
        return `<div class="gr-parlay"${SEE_AT && !cross ? ` data-see="${escapeAttr(seeTag(SEE_AT.kinds, SEE_AT.sport, seeItem(t, outs.length)))}"` : ""}>
        <div class="gr-parlay-head"><span class="gr-parlay-title"><b>${escapeHtml(t.title || "")}</b>${t.cls
          ? ` <span class="gr-parlay-class ${escapeAttr(t.cls)}">${escapeHtml(t.cls_label || "")}</span>` : ""}</span>${
          cross ? "" : ticketTag(t.legs)}${!CLOSED ? mainsHTML(t.mains) : ""}${(t.bet_legs || []).length && !CLOSED && !t.one_book_gone && !(cross && sgpxGoing(t)) && !outs.length
          ? parlayBet(t.bet_legs, `${t.title || "Parlay"} · ${(t.legs || []).map((l) => l.pick).filter(Boolean).join(" + ")}`, t.mains) : ""}</div>
        ${outs.length && !(cross && sgpxGoing(t)) ? `<p class="gr-parlay-out">${escapeHtml(outWords(outs, spareFor(t, outs[0].player)))}</p>` : ""}
        ${odds(t, takeSays(t))}${takeBox(takeSays(t))}
        ${cross && !CLOSED && sgpxGoing(t) ? `<p class="gr-parlay-book gone">A game in it has started, so it is too late to bet this one as posted. Follow it on the Live tab.</p>` : ""}
        ${t.cls_why ? `<p class="gr-parlay-classwhy">${escapeHtml(t.cls_why)}</p>` : ""}
        ${t.one_book && !CLOSED ? `<p class="gr-parlay-book${t.one_book_gone ? " gone" : ""}">${escapeHtml(t.one_book)}</p>` : ""}
        ${!CLOSED && mainsWays(t.mains).length ? `<p class="gr-parlay-way">${escapeHtml(mainsWays(t.mains).join(". "))}.</p>` : ""}
        <ol class="gr-parlay-legs">${(t.legs || []).map((l, i) => `<li${l.player
          ? ` data-open="player:${escapeAttr(slugify(l.player))}"` : ' class="bare"'}>
          <span class="gr-parlay-pick"><span class="gr-parlay-who">${face(l)}<b>${named(l.pick || "", b.names)}</b></span>${gameTag(l)}${l.price
            ? ` <span class="gr-parlay-px">${escapeHtml(!CLOSED && l.now ? l.now : l.price)}</span>${!CLOSED && l.now && l.now !== l.price
              ? ` <span class="gr-parlay-was">posted ${escapeHtml(l.price)}</span>` : ""}` : ""}${l.chance
            ? ` <span class="gr-parlay-p">${Math.round(Number(l.chance) * 100)}%</span>` : ""}${l.research != null
            ? ` <span class="gr-parlay-r" title="Our research score: the team’s expected points, the defense faced, the usage and red-zone work, the matchup read and the game script">research score ${escapeHtml(String(l.research))} of ${escapeHtml(String(l.research_of || 13))}</span>` : ""}${
            l.bet ? resTag(l.bet) : ""}</span>
          ${legNewsHTML(news[i], "gr-leg-news")}${!CLOSED && l.now_gone ? `<p class="gr-parlay-gone">${escapeHtml(l.now_gone)}</p>` : ""}
          ${(l.why || []).length ? `<ul class="gr-why">${items(l.why)}</ul>` : ""}</li>`).join("")}</ol>
        ${outs.length ? "" : saferHTML(t.safer)}
        ${t.script ? `<p class="gr-parlay-script">${escapeHtml(t.script)}</p>` : ""}
        ${t.rule_note ? `<p class="gr-parlay-rule${t.td_rule ? " ok" : ""}">${escapeHtml(t.rule_note)}</p>` : ""}
        ${(t.links || []).length ? `<ul class="gr-list gr-parlay-links">${items(t.links)}</ul>` : ""}
        ${(t.backups || []).length ? `<div class="gr-parlay-sub">Backups</div><ul class="gr-list">${items(backupLines(t))}</ul>` : ""}
        ${caveats(t).length ? `<div class="gr-parlay-sub">Caveats</div><ul class="gr-list">${items(caveats(t))}</ul>` : ""}
        </div>`;
      }).join("")}</div>`;
    }
    return "";
  }

  /* THE REPORT AS PLAIN TEXT — what "Copy the report" puts on the
     clipboard, in the page's reading order (engine/gamereport.to_text is
     the box's copy of the same walk). Tables go row by row with dots
     between the cells: a message app's font is not monospaced, so padded
     columns would not line up anyway. */
  function toText(r, url) {
    const out = [r.title + (r.when ? ` — ${r.when}` : ""), "The Qellys Book game report"];
    for (const s of r.sections || []) {
      const own = s.key === "sgpx" && !r.kept ? openSgpx(s.blocks) : s.blocks || [];
      if (s.key === "sgpx" && !own.length) continue;
      out.push("", String(s.title || "").toUpperCase());
      for (const b of own) {
        if (!b || !b.type) continue;
        if (b.type === "p" || b.type === "note" || b.type === "tdline" || b.type === "track") out.push(b.text);
        else if (b.type === "winner") {
          out.push(`${b.word || "Our call"}: ${b.name || b.team} — ${Math.round(Number(b.chance || 0) * 100)}% to win`);
          const r = b.ratings;
          if (r && r.chance != null) out.push(`Our ratings alone (unproven): ${r.even ? "an even game" : `${r.name || r.team} ${Math.round(Number(r.chance) * 100)}%`}`);
        }
        else if (b.type === "h") out.push("", b.text);
        else if (b.type === "headlines") (b.items || []).forEach((n) => out.push(`• ${n.source ? `${n.source}: ` : ""}${n.headline}${n.href ? ` (${n.href})` : ""}`));
        else if (b.type === "list") (b.items || []).forEach((t) => out.push(`• ${t}`));
        else if (b.type === "table" && b.heat) { // a line a pick, not ten columns (gamereport.to_text says the same)
          if (b.title) out.push(b.title);
          (b.heat.said || []).forEach((t) => out.push(`• ${t}`));
          if (b.note) out.push(`(${b.note})`);
        } else if (b.type === "table") {
          if (b.title) out.push(b.title);
          [b.head || [], ...(b.rows || [])].forEach((row) => out.push(row.join("  ·  ")));
          if (b.note) out.push(`(${b.note})`);
        } else if (b.type === "verdicts" || b.type === "players") {
          for (const v of b.items || []) {
            const who = [v.team, v.pos].filter(Boolean).join(" ");
            out.push(b.type === "verdicts"
              ? `• ${v.title} — ${v.label}${v.role ? ` (${v.role})` : ""}`
              : `• ${v.player}${who ? ` (${who})` : ""}${v.label ? ` — ${v.label}` : ""}${v.status ? ` (${v.status})` : ""}${v.text ? `: ${v.text}` : ""}`);
            (v.why || []).forEach((w) => out.push(`    – ${w}`));
            if (v.pick) out.push(`    ${v.pick}`);
            (v.form || []).forEach(([k, lines]) => out.push(`    ${k}: ${(lines || []).join(" | ")}`));
          }
        } else if (b.type === "left") {
          for (const v of b.items || []) {
            out.push(`• ${v.title}${v.price ? ` (${v.price})` : ""}${v.chance ? `, ${Math.round(100 * v.chance)}%` : ""} [${v.label}]: ${v.why}`);
          }
        } else if (b.type === "picks") {
          for (const v of b.items || []) {
            out.push(`${v.rank}. ${v.pick}${v.price ? ` — ${!r.kept && v.now_price && v.now_price !== v.price
              ? `${v.now_price} now (posted at ${v.price})` : v.price}` : ""}${v.tier ? ` [${v.tier}]` : ""}${
              v.read_only ? " [a read, not a bet]" : ""}${v.price_grade && v.price_grade.label ? ` [${v.price_grade.label}]` : ""}`);
            [v.numbers, v.form].filter(Boolean).forEach((x) => out.push(`    ${x}`));
            (v.why || []).forEach((w) => out.push(`    – ${w}`));
            if (v.kind) out.push(`    ${v.kind}`);
          }
        } else if (b.type === "parlays") {
          for (const t of b.items || []) {
            out.push(`• ${t.title}: ${t.price_line || ""}`);
            for (const l of t.legs || []) {
              out.push(`    – ${l.pick}${l.price ? ` (${!r.kept && l.now && l.now !== l.price ? `${l.now} now, posted ${l.price}`
                : l.price})` : ""}${l.chance ? `, ${Math.round(Number(l.chance) * 100)}%` : ""}${
                l.research != null ? `, our research score ${l.research} of ${l.research_of || 13}` : ""}`);
              (l.why || []).forEach((w) => out.push(`        · ${w}`));
            }
            if (t.script) out.push(`    ${t.script}`);
            if (t.rule_note) out.push(`    ${t.rule_note}`);
            const s = t.safer; // engine/saferlines.text says the same in the box's copy
            if (s && (s.legs || []).length) out.push(`    Safer version, ${Math.round(Number(s.joint || 0) * 100)}%: ${
              s.legs.map((m) => `${m.pick} ${oddsWords(m.odds)}`).join(" + ")}. The legs multiplied pay ${s.pays} at ${s.book}${s.take ? `; take it at ${s.take} or better` : ""}`);
            backupLines(t).forEach((x) => out.push(`    Backup: ${x}`));
            (t.caveats || []).forEach((x) => out.push(`    Caveat: ${x}`));
          }
        }
      }
    }
    if (url) out.push("", url);
    return out.join("\n");
  }

  /* WHAT SHARE SENDS: the game, its kickoff and its line, and the link —
     the public facts and nothing of the report. Whoever it is forwarded
     to reads the share text before anybody has paid for anything (the
     same rule as app.js pickSlug). */
  function teaser(r) {
    return [r.title + (r.when ? ` — ${r.when}` : ""), r.line ? r.line[0].toUpperCase() + r.line.slice(1) : "",
            "Our full game report is on Qellys Book."].filter(Boolean).join(". ").replace(/\.\./g, ".");
  }

  function said(btn, msg) {
    const was = btn.textContent;
    btn.textContent = msg;
    setTimeout(() => { btn.textContent = was; }, 1600);
  }

  /* The clipboard first, on a phone too: "Copy" that opens a share sheet
     is not what the button says. Where there is no clipboard (an insecure
     context, an app without the permission) the share sheet is the way
     out; where there is neither, the button says so. */
  async function copy(text, btn) {
    try {
      await navigator.clipboard.writeText(text);
      said(btn, "Copied");
      return;
    } catch (e) { /* no clipboard here */ }
    if (navigator.share) {
      try { await navigator.share({ text }); } catch (e) { /* dismissed */ }
      return;
    }
    said(btn, "Copy didn’t work");
  }

  async function share(r, url, btn) {
    const text = teaser(r);
    if (navigator.share) {
      try { await navigator.share({ title: r.title, text, url }); } catch (e) { /* dismissed */ }
      return;
    }
    copy(url ? `${text}\n${url}` : text, btn);
  }

  /* The reports drawn this visit, by game, for the two buttons. */
  const shown = new Map();
  if (typeof document !== "undefined") {
    document.addEventListener("click", (e) => {
      const see = e.target.closest && e.target.closest("[data-see-b]");
      if (see && see.dataset && see.dataset.seeB) { seeTap(see); return; }
      const down = e.target.closest && e.target.closest("[data-gr-changes]");
      if (down && down.dataset && down.dataset.grChanges) {
        const sec = document.getElementById("gr-changes");
        if (sec) { sec.open = true; sec.scrollIntoView({ block: "start", behavior: "smooth" }); }
        return;
      }
      const all = e.target.closest && e.target.closest("[data-gr-all]");
      if (all && all.dataset && all.dataset.grAll) {
        // EVERY SECTION AT ONCE: open them all, or fold them back.
        const box = typeof all.closest === "function" ? all.closest(".gr") : null;
        const card = box && box.querySelector(".gr-card");
        const folds = card ? [...card.querySelectorAll("details.gr-fold")] : [];
        const open = folds.some((d) => !d.open);
        folds.forEach((d) => { d.open = open; });
        all.textContent = open ? "Fold the sections" : "Open every section";
        return;
      }
      const b = e.target.closest && e.target.closest("[data-gr-copy], [data-gr-share]");
      if (!b) return;
      const hit = shown.get(b.dataset.grCopy || b.dataset.grShare);
      if (!hit) return;
      e.preventDefault();
      if (b.dataset.grCopy) copy(toText(hit.r, hit.url), b);
      else share(hit.r, hit.url, b);
    });
  }

  /* The report (r), or — for a reader without the paid key — what it
     holds. */
  /* ---------------- the watch between builds ----------------
     Ethan, 2026-11-17: "make sure the game reports keep a constant watch and
     update on nfl news and injuries". engine/reportwatch looks at the injury
     report and the news every five minutes; the report's own "Latest news
     and injury moves" holds what it saw when the report was built
     (`watch_at`), and this card, at the top, what has landed since. The game
     page reads the watch again while it stays open (detail.js
     reportWatchFor), so a player ruled out at noon is on the page at noon. */
  const AGO = (t) => {
    const s = Math.max(0, (Date.now() - t) / 1000);
    return s < 90 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : s < 86400 ? `${Math.round(s / 3600)} hr ago`
      : `${Math.round(s / 86400)} d ago`;
  };
  const FLAG = { injury: "Injury", roster: "Roster" };
  function newsListHTML(items) {
    return `<ul class="gr-news">${items.map((n) => {
      const at = Date.parse(n.at || "");
      const flag = FLAG[n.flag] ? `<span class="gr-news-flag ${escapeAttr(n.flag)}">${FLAG[n.flag]}</span>` : "";
      const head = escapeHtml(n.headline || n.title || "");
      const link = String(n.href || n.link || "");
      return `<li>${flag}${/^https?:\/\//.test(link)
        ? `<a href="${escapeAttr(link)}" target="_blank" rel="noopener noreferrer">${head}</a>` : head}
        <span class="gr-news-src">${escapeHtml(n.source || "")}${Number.isFinite(at) ? ` · ${AGO(at)}` : ""}</span></li>`;
    }).join("")}</ul>`;
  }
  const RW_DESIGNATIONS = ["probable", "questionable", "doubtful", "game-time decision"];
  function moveWords(u) {
    const was = String(u.from || "").toLowerCase(), now = String(u.to || "").toLowerCase();
    // A listed player's newest word, his designation unchanged (engine/reportwatch.lean, step ABT).
    if (u.word === "in" || u.word === "out") {
      return `${now}${u.injury ? ` (${String(u.injury).toLowerCase()})` : ""}, now expected to ${
        u.word === "in" ? "play" : "miss the game"}${u.by ? `, per ${u.by}` : ""}`;
    }
    // Under ESPN's bare "Day-To-Day", the league's own word for the game (step ABU).
    if (RW_DESIGNATIONS.includes(u.word)) {
      return `${now}${u.injury ? ` (${String(u.injury).toLowerCase()})` : ""}, now listed ${u.word} for the game${
        u.by ? `, per ${u.by}` : ""}`;
    }
    if (now === "active") return was ? `cleared to play (was ${was})` : "cleared to play";
    return `${was ? `${was} to ${now}` : `newly listed ${now}`}${u.injury ? ` (${String(u.injury).toLowerCase()})` : ""}`;
  }
  /* THE WATCH'S FILE, one read for every page that uses it, again at most every two minutes: ``newsRead`` says whether it
     moved. ``gameNews`` is a game's own entry in it. */
  const NEWS_MS = 120000;
  const _news = { doc: null, at: 0, ask: null, timer: {}, turn: {} };
  function newsRead() {
    if (_news.ask) return _news.ask;
    if (Date.now() - _news.at < NEWS_MS) return Promise.resolve(false);
    _news.ask = fetch("data/report_watch.json", { cache: "no-cache" }).then((r) => (r.ok ? r.json() : null)).then((doc) => {
      const moved = !!doc && String(doc.generated_at || "") !== String((_news.doc || {}).generated_at || "");
      if (doc) _news.doc = doc;
      return moved;
    }).catch(() => false).finally(() => { _news.at = Date.now(); _news.ask = null; });
    return _news.ask;
  }
  function gameNews(sport, game) {
    const lg = ((_news.doc || {}).leagues || {})[sport], entry = lg && (lg.games || {})[game];
    return entry ? Object.assign({ checked_at: lg.checked_at }, entry) : null;
  }
  /* NEWS ON A POSTED LEG (29 December 2026). A posted ticket never changes, so once a man on it was ruled out the site went
     on offering the bet: 108 of the 6,693 tickets graded since 16 November had a leg that never counted, 38 of the 150
     three-leg football touchdown SGPX among them. Every page that draws one now says under his leg what the watch has seen
     since it posted, and when. A ticket with a man out says not to bet it as written, has no Bet it, and goes under the
     others; it never leaves, and the Record grades it as it posted. A man ruled out in the quarter of an hour before was
     missed by the build that posted him, and counts too. College clubs name few injuries: no news is said to be nothing. */
  const NEWS_LATE_MS = 15 * 60000;
  const NEWS_OUT = /^(out|ir|pup|nfi)\b|reserve|suspen|unable to perform/i;
  const newsTone = (u) => (u.word === "out" || u.word === "doubtful" ? "down" : u.word === "in" || u.word === "probable" ? "up"
    : u.word === "questionable" || u.word === "game-time decision" ? "warn"
    : /out|reserve|ir\b|doubtful|suspend/i.test(u.to || "") ? "down"
    : /active/i.test(u.to || "") ? "up" : "warn");
  function legNews(sport, game, l, since) {
    const t0 = Date.parse(since || ""), who = slugify((l || {}).player || "");
    if (!who || !Number.isFinite(t0)) return null;
    const last = ((gameNews(sport, game) || {}).updates || [])
      .filter((u) => slugify(u.player || "") === who && (!l.team || !u.team || u.team === l.team))
      .map((u) => ({ u, at: Date.parse(u.at || "") || 0 })).sort((a, b) => b.at - a.at)[0];
    if (!last) return null;
    const { u, at } = last, to = String(u.to || "").toLowerCase();
    const out = u.word ? u.word === "out" : NEWS_OUT.test(to);
    if (at <= t0 - (out ? NEWS_LATE_MS : 0)) return null;
    const hurt = u.injury ? ` (${String(u.injury).toLowerCase()})` : "";
    const said = u.word === "out" ? `Expected to miss the game${hurt}` : u.word === "in" ? "Expected to play"
      : u.word ? `Now ${u.word}${hurt}` : to === "active" ? "Cleared to play"
      : to === "out" ? `Ruled out${hurt}` : /reserve|^ir\b/.test(to) ? `On injured reserve${hurt}` : `Now ${to}${hurt}`;
    return { out, tone: newsTone(u), player: u.player, words: `${said} · seen ${tzTime(new Date(at))}` };
  }
  const legNewsHTML = (n, cls) => (n ? `<span class="${cls} ${n.tone}">${escapeHtml(n.words)}</span>` : "");
  //: What a ticket with ``outs`` (its men ruled out) says for itself, and with one man out the leg its card had ready for the
  //: place (``spare``: engine/gameparlays.backups, "Isaiah Likely over 2.5 receptions (-180, 64%)").
  const outWords = (outs, spare) => (outs.length ? `Don’t bet this one as written: ${outs.map((n) => n.player).join(" and ")} ${
    outs.length === 1 ? "is" : "are"} out, so ${outs.length === 1 ? "that leg" : "those legs"} won’t count. If you already have it, your book should drop the leg and lower the price.${
    spare && outs.length === 1 ? ` Our backup for that leg, as we posted it: ${spare}. News like this moves prices, so check it first.` : ""}` : "");
  //: A report card's own backup for a man, off its lines ("If Malik Nabers is out or that number moves: …").
  const spareFor = (t, name) => ((t.backups || []).map((x) => String(x).split(" is out or that number moves: "))
    .find(([who, leg]) => leg && slugify(who.replace(/^If /, "")) === slugify(name)) || [])[1] || "";
  /* A page of posted tickets reads the watch as it draws and every two minutes while it is open. ``drawn`` is the news it
     has just drawn as one string and ``said()`` the news now: it is drawn again only when they differ, once the reader is
     still. */
  function newsWatch(view, drawn, said, draw) {
    const turn = _news.turn[view] = (_news.turn[view] || 0) + 1;
    clearTimeout(_news.timer[view]);
    const look = async () => {
      if (!document.hidden) await newsRead();
      if (state.view !== view || turn !== _news.turn[view]) return;
      const now = said();
      if (now !== drawn) { drawn = now; whenStill(`news-${view}`, () => redraw(view, draw)); }
      _news.timer[view] = setTimeout(look, NEWS_MS + 500);
    };
    look();
  }
  //: The posted tickets being drawn: their league, their game ("AWAY@HOME", an SGPX leg names its own) and when they went up.
  let POSTED = null;
  //: The page's own state; a report drawn outside the page (the tests, the box's copy) has none.
  const board = () => (typeof state === "undefined" ? {} : state);
  //: When the SGPX with ``game`` in it went up, from the board in hand.
  const sgpxSince = (game) => ((((board().data || {}).sgpx || {}).slots || [])
    .find((e) => e && e.posted_at && (e.games || []).includes(game)) || {}).posted_at || "";
  const newsOn = (l, t) => (CLOSED || !POSTED ? null
    : legNews(POSTED.sport, l.game || POSTED.game, l, (t || {}).posted_at || POSTED.since));
  //: Is this backup's own man out, whenever it was seen? ``line`` is the ticket's ("If … moves: Cam Skattebo over 11.5 …").
  const spareOut = (line) => !CLOSED && !!POSTED && ((gameNews(POSTED.sport, POSTED.game) || {}).updates || []).some((u) => {
    const who = slugify(u.player || "");
    return !!who && slugify(String(line).split(" moves: ").pop()).startsWith(`${who}-`)
      && !!(legNews(POSTED.sport, POSTED.game, { player: u.player }, "1970-01-01") || {}).out;
  });
  const goodSpares = (t) => ((t.backups || []).some(spareOut) ? Object.assign({}, t, { backups: t.backups.filter((x) => !spareOut(x)) }) : t);
  /* WHAT A MOVE TOUCHES (2026-11-17). A player ruled out at noon may be in
     the report's own bets: its picks, a read's pick, a parlay's leg. The card
     names each beside the move, with the parlay's backup leg for that player
     where the ticket has one, so a reader does not bet a pick the next update
     will change. Keyed by the name's slug, as the page's player links are. */
  function stakesOf(r) {
    const out = new Map();
    const put = (name, line) => {
      const k = slugify(name || "");
      if (!k || !line) return;
      if (!out.has(k)) out.set(k, []);
      if (!out.get(k).includes(line)) out.get(k).push(line);
    };
    ((r && r.sections) || []).forEach((s) => ((s && s.blocks) || []).forEach((b) => ((b && b.items) || []).forEach((it) => {
      if (!it) return;
      if (b.type === "parlays") {
        (it.legs || []).forEach((l) => {
          if (!l || !l.player) return;
          const lead = `If ${l.player} is out or that number moves: `;
          const backup = (it.backups || []).find((x) => String(x).startsWith(lead));
          put(l.player, `${it.title}: ${l.pick}${backup ? ` (its backup: ${String(backup).slice(lead.length)})` : ""}`);
        });
      } else if (it.player && it.pick) put(it.player, it.pick);
    })));
    return out;
  }
  function watchCardHTML(w, since, stakes, posted) {
    const t0 = Date.parse(since || "") || 0;
    const fresh = (x) => (Date.parse(x.at || "") || 0) > t0;
    const ups = (w.updates || []).filter(fresh).slice(0, 5);
    const news = (w.news || []).filter(fresh).slice(0, 4);
    const checked = Date.parse(w.checked_at || "");
    const when = Number.isFinite(checked) ? `checked ${AGO(checked)}` : "";
    if (!ups.length && !news.length) {
      return `<p class="gr-watch-quiet">${icon("check", 13)} ${STILL
        || "No new injury moves or headlines since this report was written"}${when ? ` · ${when}` : ""}</p>`;
    }
    return `<div class="card gr-watch" role="status">
      <div class="gr-watch-h"><b>Since this report was written</b>${when ? `<span>${escapeHtml(when)}</span>` : ""}</div>
      ${ups.length ? `<ul class="gr-watch-ups">${ups.map((u) => {
        const bets = newsTone(u) === "up" ? [] : ((stakes && stakes.get(slugify(u.player || ""))) || []);
        return `<li class="${newsTone(u)}"><span class="gr-name" data-open="player:${
          escapeAttr(slugify(u.player || ""))}">${escapeHtml(u.player || "")}</span> <span class="gr-watch-team">${
          escapeHtml(u.team || "")}</span> ${escapeHtml(moveWords(u))}${bets.length
          ? `<span class="gr-watch-stake">In this report: ${bets.map(escapeHtml).join("; ")}. ${posted
            ? `What we posted never changes, so don’t bet ${bets.length > 1 ? "these" : "it"} as written.`
            : `Wait for the next update before betting ${bets.length > 1 ? "these" : "it"}.`}</span>` : ""}</li>`;
      }).join("")}</ul>` : ""}
      ${news.length ? newsListHTML(news) : ""}
    </div>`;
  }

  /* NEW SINCE YOU LAST LOOKED (30 December 2026). A report is read in the afternoon and bet in the evening, and in between
     the prices and the injury report move: on 28 December eight of nine NBA games' lines had moved between 3:41 PM and
     7:12 PM. "What changed" says all of it since the report was first written, folded, to a reader who has never seen the
     report and to one who read it an hour ago alike. Somebody who comes back gets, at the top, what is new FOR THEM: what
     the report has written down since they last had it open, and our picks if those have posted since.
       * What they had on the screen is kept on this device only, for the sixty newest reports: when, the newest change it
         told them, and whether our picks were up. The change's own time and not the reader's clock decides what is new: a
         build is stamped minutes before it reaches the site.
       * Opened again within ten minutes is the same visit (a tap away and back, a page drawn again), so the card stands.
       * A page counts once it has stood open five seconds, and never in a tab nobody is looking at.
       * A number that moved twice is said once, from where the reader left it, and not at all when it is back there.
       * Who is out comes first, then the starters and lineups, the line, the forecast and the reads. */
  const READ_KEY = "qb_report_read_v1", READ_KEEP = 60, READ_GAP_MS = 10 * 60000, READ_AFTER_MS = 5000, SINCE_MAX = 6;
  //: This visit's report: {key, base: what the reader had on the screen before, stand: what is on it now, timer}.
  let READING = { key: "", base: null, stand: null, timer: 0 };
  //: The watch's quiet line for a reader who comes back to a report nothing has moved on (html, watchCardHTML).
  let STILL = "";
  const readNotes = () => {
    try { const x = JSON.parse(localStorage.getItem(READ_KEY)); return x && typeof x === "object" ? x : {}; } catch (e) { return {}; }
  };
  const readKey = (sport, r) => `${sport}|${r.game}|${String(r.date || "").slice(0, 10)}`;
  const etMs = (s) => (typeof stampMs === "function" ? stampMs(s) : Date.parse(s));
  //: What a report tells its reader now: its changes, oldest first, each with its time, and when its picks posted. Null
  //: when a change carries no time (a report from before engine/gamereport.sec_changes stamped them): nothing is known.
  function standOf(r) {
    const by = (k) => (r.sections || []).find((s) => s && s.key === k) || {};
    const moves = [];
    let at = NaN;
    for (const b of by("changes").blocks || []) {
      if (b && b.type === "h") {
        at = b.at ? etMs(b.at) : NaN;
        if (!Number.isFinite(at)) return null;
      } else if (b && b.type === "list" && Number.isFinite(at)) {
        moves.unshift(...(b.items || []).map((text) => ({ at, text: String(text) })));
      }
    }
    return { moves, s: moves.length ? moves[moves.length - 1].at : 0, p: by("card").posted_at || "" };
  }
  function markRead() {
    const { key, base, stand } = READING;
    if (!key || typeof document === "undefined" || document.visibilityState === "hidden" || typeof state === "undefined" || state.view !== "game") return;
    const all = readNotes();
    all[key] = { now: { t: Date.now(), s: stand.s, p: stand.p }, was: base };
    Object.keys(all).sort((a, b) => all[b].now.t - all[a].now.t).slice(READ_KEEP).forEach((k) => delete all[k]);
    try { localStorage.setItem(READ_KEY, JSON.stringify(all)); } catch (e) { /* private mode: nothing kept */ }
  }
  //: What this reader had on the screen before this visit; the visit's own start when it is their first.
  function readBase(sport, r, stand) {
    const key = readKey(sport, r), now = Date.now(), kept = readNotes()[key];
    const old = kept && kept.now && Number.isFinite(kept.now.t) ? kept : null, gone = !!old && now - old.now.t > READ_GAP_MS;
    if (READING.key !== key || (gone && !READING.timer)) {                      // opened, or looked at again after a while
      if (READING.timer) clearTimeout(READING.timer);
      READING = { key, base: !old ? { t: now, s: stand.s, p: stand.p } : gone ? old.now : old.was || old.now, stand, timer: 0 };
      if (typeof document !== "undefined" && typeof setTimeout === "function") {
        READING.timer = setTimeout(() => { READING.timer = 0; markRead(); }, READ_AFTER_MS);
      }
      return READING.base;
    }
    READING.stand = stand;
    if (!READING.timer) markRead();
    return READING.base;
  }
  /* The moves since then as lines, each once. Every sentence is engine/reportlog.diff's own: a chain ("from A to B", then
     "from B to C") is said from the first's beginning to the last's end. */
  const OUT_WORD = /^(out|on injured reserve|doubtful|on the pup list|suspended|inactive)\b/i;
  function foldMoves(moves) {
    const lines = new Map(), man = (w) => { const m = /^(.*?)(?: \(([^)]*)\))?$/.exec(w); return { who: m[1], team: (m[2] || "").split(" ")[0] }; };
    const set = (key, line) => { lines.delete(key); if (line) lines.set(key, line); };
    moves.forEach(({ at, text }) => {
      const t = text.replace(/\.$/, "");
      let m;
      if ((m = /^(.+?) (?:was listed (.+)|is now (.+?) \(listed (.+?) before\)|came off the injury report \(listed (.+?) before\))$/.exec(t))) {
        const key = `inj|${m[1]}`, had = lines.get(key), from = had ? had.from : m[4] || m[5] || "", to = m[2] || m[3] || "";
        const tone = !to ? "up" : OUT_WORD.test(to) ? "down" : "warn";
        set(key, { at, from, to, tone, rank: tone === "down" ? 0 : 3, ...man(m[1]), same: from === to,
                   text: `${m[1]} ${!to ? `came off the injury report (listed ${from} before)` : from ? `is now ${to} (listed ${from} before)` : `is listed ${to}`}` });
      } else if ((m = /^(Every book took down its|The books have) props on (.+?)( again)?$/.exec(t))) {
        const key = `props|${m[2]}`, down = !m[3], had = lines.get(key), from = had ? had.from : !down;
        set(key, { at, from, tone: down ? "down" : "up", rank: 1, ...man(m[2]), props: down, same: from === down, text: t });
      } else if ((m = /^(.+?) (did not practice|was limited in practice|practiced fully) \(/.exec(t))) {
        set(`prac|${m[1]}`, { at, tone: "", rank: 6, ...man(m[1]), text: t });
      } else if ((m = /^((?:The spread|The total|Kickoff|Our simulator|The forecast|The read on .+?) (?:moved|went)(?: \S+)? from )(.+?)( ET| to win)?$/.exec(t))) {
        // From A to B: the one " to " between them, never the one inside "unfavorable, one to avoid".
        const words = m[2].replace(/ to avoid/g, " to\u00a0avoid"), cut = words.indexOf(" to ");
        const key = `move|${m[1]}`, had = lines.get(key), from = had ? had.from : words.slice(0, cut), to = words.slice(cut + 4);
        const who = /^The read on (.+?) went/.exec(m[1]), sky = /^The forecast/.test(m[1]);
        set(key, { at, from, tone: "", rank: who ? 7 : sky || /^Our/.test(m[1]) ? 5 : 4, ...(who ? man(who[1]) : {}), same: from === to,
                   ico: sky ? "cloud" : /^Kick/.test(m[1]) ? "clock" : "chart", text: `${m[1]}${from} to ${to}${m[3] || ""}` });
      } else {
        const club = /^([A-Z][A-Z0-9&]{1,4})(?:'s| named its) /.exec(t), qb = /^(.+?) starts for (\S+) \(/.exec(t), sky = /^The first forecast/.test(t);
        set(`else|${t}`, { at, tone: "", rank: qb ? 0 : sky ? 5 : 2, club: club ? club[1] : "", ico: sky ? "cloud" : "people", text: t,
                           ...(qb ? { who: qb[1], team: qb[2] } : {}) });
      }
    });
    // A man who is out needs no second line for the props that came down with him.
    [...lines].forEach(([k, x]) => { const i = x.props && lines.get(`inj|${k.slice(6)}`); if (i && i.tone === "down") lines.delete(k); });
    return [...lines.values()].filter((x) => !x.same).sort((a, b) => a.rank - b.rank || b.at - a.at);
  }
  //: The report's own picks and its game's parlays, all of them or one man's, as words: "5 picks and 9 parlays".
  function betsHere(r, who) {
    const n = (key, type, holds) => (((r.sections || []).find((s) => s && s.key === key) || {}).blocks || [])
      .filter((b) => b && b.type === type && !b.group).flatMap((b) => b.items || []).filter((x) => x && (!who || holds(x))).length;
    const his = (x) => !!x && slugify(x.player || "") === slugify(who);
    const one = n("card", "picks", his), par = n("parlays", "parlays", (t) => (t.legs || []).some(his));
    const many = (k, w) => (k ? `${k} ${w}${k === 1 ? "" : "s"}` : "");
    return { one, n: one + par, words: [many(one, "pick"), many(par, "parlay")].filter(Boolean).join(" and ") };
  }
  function sinceLines(r, base, stand) {
    const out = foldMoves(stand.moves.filter((m) => m.at > base.s));
    if (stand.p && !base.p) {
      const all = betsHere(r), at = Date.parse(stand.p);
      if (all.one) {
        out.unshift({ rank: -1, tone: "ours", ico: "ticket", text: `Our picks are in: ${all.words}${
          Number.isFinite(at) && typeof tzTime === "function" ? `, posted ${tzTime(at)}` : ""}` });
      }
    }
    return out;
  }
  function sinceHTML(r, sport) {
    const stand = standOf(r);
    STILL = "";
    if (!stand) return "";
    const base = readBase(sport, r, stand), lines = sinceLines(r, base, stand), ago = AGO(base.t);
    if (!lines.length) {
      // Said only of a report written again since they looked: one that was not knows nothing newer.
      if (Date.now() - base.t > READ_GAP_MS && etMs(r.built_at || "") > base.t) STILL = `Nothing big has moved since you last looked, ${ago}`;
      return "";
    }
    const pic = (x) => (x.who && typeof playerAvatar === "function" ? playerAvatar(x.who, x.team, { size: 28, headshot: FACES[x.who] })
      : x.club && typeof teamMarkIn === "function" ? teamMarkIn(sport, x.club, 26) : `<i class="gr-since-dot">${icon(x.ico || "chart", 15)}</i>`);
    const said = (x) => (x.who ? escapeHtml(x.text).replace(escapeHtml(x.who), (w) => `<span class="gr-name" data-open="player:${escapeAttr(slugify(x.who))}">${w}</span>`)
      : escapeHtml(x.text));
    // What we posted here with a man who is out since: the report was written again and still holds it, because it never changes.
    const held = (x) => {
      const h = stand.p && x.tone === "down" && x.who ? betsHere(r, x.who) : { n: 0 };
      return h.n ? `<span class="gr-watch-stake">In ${h.words} we posted here. What we posted never changes, so don’t bet ${h.n > 1 ? "those" : "it"} as written.</span>` : "";
    };
    const rest = lines.length - SINCE_MAX;
    return `<div class="card gr-since" role="status">
      <div class="gr-watch-h"><b>New since you last looked</b><span>${escapeHtml(ago)}</span></div>
      <ul class="gr-since-list">${lines.slice(0, SINCE_MAX).map((x) => `<li${x.tone ? ` class="${x.tone}"` : ""}><span class="gr-since-pic" aria-hidden="true">${
        pic(x)}</span><span class="gr-since-said">${said(x)}${held(x)}</span></li>`).join("")}</ul>
      ${rest > 0 ? `<button type="button" class="btn ghost gr-since-all" data-gr-changes="1">${rest} more under What changed</button>` : ""}</div>`;
  }
  //: How many of those a list can say of a report (Report Picks): since the reader last had it open, before it starts.
  function newSince(sport, r) {
    const kept = r && !r.kept && !begun(r) ? readNotes()[readKey(sport, r)] : null, stand = kept && kept.now ? standOf(r) : null;
    return stand ? sinceLines(r, kept.now, stand).length : 0;
  }

  /* NO FEATURED BADGE (15 December 2026; the owner: "we don't need to have the featured badge ... the featured
     treatment ... is just going to be the normal treatment for all game reports"). A Lions game's, a Thursday
     night's or a Monday night's report said so at its top from 19 November (FEATURED1); every game's report gets
     that treatment now (engine/gamereport.card_deep_on), and their own record stays on Report Picks. */

  function html(r, extras) {
    // A UFC fight's report (engine/ufc/report, 2026-11-16; Ethan: "Yes" to a
    // written fight report), drawn inside its card on the UFC tab: several
    // on one page, so no page-wide ids, and no game page to share.
    const fight = !!(extras && extras.fight);
    // AN OLD GAME'S REPORT (engine/reportarchive), drawn on its play-by-play
    // page beside whatever else is open: no page-wide ids, nothing to share.
    const solo = fight || !!(extras && extras.embedded);
    const head = fight ? `<div class="section-title">The fight report
      <span class="sub">— ${r && r.minutes ? `about ${r.minutes} min to read · ` : ""}the fight written out from the card’s
      own numbers</span></div>` : `<div class="section-title">The game report
      <span class="sub">— ${r && r.minutes ? `about ${r.minutes} min to read · ` : ""}${r && r.kept
        // A started game's report is the one it had before the start (engine/reportkeep).
        ? `as written before the game started, last updated ${escapeHtml(r.kept)}`
        // A finished game's locked teaser: it was written before the game, not from tonight's board.
        : !r && extras && extras.results ? "the whole game written out before it started"
        : "the whole game written out from tonight’s board"}</span></div>`;
    if (!r) {
      const holds = HOLDS[(extras && extras.sport) || ""] || HOLDS.nfl;
      // The heading above names it; the card says what it holds, once.
      return `<div id="gp-sec-report" class="gr">${head}<div class="card ms-locked">What it holds — ${holds} — is
        part of the subscription.</div></div>`;
    }
    RANK_OF = Number(r.rank_of) || 0;
    RESULTS = (extras && extras.results) || null;
    FACES = facesOf(r);
    CLOSED = !!(r.kept || RESULTS);
    if (begun(r)) CLOSED = true;
    if (!CLOSED && typeof renderGamePage === "function" && !(extras && extras.fight)) {
      startWatch("game", [gameStartMs(r)].concat(...(r.sections || []).filter((s) => s && s.key === "sgpx")
        .map((s) => sgpxStarts(s.blocks))), renderGamePage);
    }
    const secs = (r.sections || []).map((s) => (s && s.key === "sgpx" && !CLOSED ? Object.assign({}, s, { blocks: openSgpx(s.blocks) }) : s))
      .filter((s) => s && (s.blocks || []).length);
    const sport = (extras && extras.sport) || board().sport;
    const body = secs.map((s) => {
      let blocks = s.blocks || [];
      let extra = "";
      POSTED = fight ? null : { sport, game: r.game, since: s.posted_at || (s.key === "sgpx" ? sgpxSince(r.game) : "") };
      // The simulation card draws the same simulated games the report's
      // table lists, as a gauge and a histogram; with it here the table
      // steps aside.
      if (s.key === "scripts" && extras && extras.scripts) {
        blocks = blocks.filter((b) => b.type !== "table");
        extra = `<div class="gr-extra">${extras.scripts}</div>`;
      }
      // Each ticket's legs, with the books that hold them, from the board's
      // game parlays (the report's cards are in the tickets' own order).
      const gp = extras && extras.parlays;
      if (gp && s.key === "parlays") {
        blocks = blocks.map((b) => b.type !== "parlays" ? b : Object.assign({}, b, {
          items: (b.items || []).map((t, i) => Object.assign({}, t, {
            bet_legs: ((gp[{ three: "threes", two: "twos" }[b.kind] || "scorers"] || [])
              .filter((t) => !/^scorers/.test(b.kind) || ((t.legs || []).length === 3) === (b.kind === "scorers3"))[i] || {}).legs || [] })) }));
      }
      // How the reader sees the game, over its parlays: a tap lines them all up by it (seeRowHTML).
      const kinds = s.key === "parlays" && !fight ? seeOf(r) : null, seeKey = `${sport}|${r.game}|${String(r.date || "").slice(0, 10)}`;
      const see = kinds ? seeRowHTML(kinds, sport, blocks.filter((b) => b && b.type === "parlays").flatMap((b) => b.items || [])
        .map((t) => seeItem(t)), seeKey) : "";
      SEE_AT = see ? { kinds, sport } : null;
      const inner = `${see}${blocks.map(block).join("")}${extra}`;
      SEE_AT = null;
      // Drawn again with a button pressed (news, a price): what was pressed stands before the page is painted.
      if (see && SEE.has(seeKey)) Promise.resolve().then(() => document.querySelectorAll("[data-gr-see]").forEach((x) => seeShow(x)));
      // ONE SECTION OPEN, THE REST ONE TAP AWAY (Ethan, 2026-11-15: "it still
      // feels all cluttered and hard to digest everything"). The short
      // version reads first; every other section folds to its title, and
      // the titles are the report's contents.
      if (OPEN_SECTIONS.includes(s.key) || secs.length < 3) {
        return `<section class="gr-sec"${solo ? "" : ` id="gr-${escapeAttr(s.key)}"`}><h3 class="gr-title">${escapeHtml(s.title)}</h3>
        ${inner}</section>`;
      }
      // A fold's answer beside its title (engine/gamereport.section_hint: "Who we think wins · Lions 60%"),
      // so the folded titles read as the report's findings; hidden once the fold is open and says it itself.
      return `<details class="gr-sec gr-fold"${solo ? "" : ` id="gr-${escapeAttr(s.key)}"`}><summary class="gr-title"><span>${
        escapeHtml(s.title)}</span>${s.hint ? `<span class="gr-hint">${escapeHtml(s.hint)}</span>` : ""
        }<span class="row-fold-chev" aria-hidden="true"></span></summary><div class="gr-fold-body">${
        inner}</div></details>`;
    }).join("");
    POSTED = null;
    const url = (extras && extras.url) || "";
    shown.set(r.game, { r, url });
    const folded = secs.length >= 3;
    const tools = `<div class="gr-tools">
      <button type="button" class="btn ghost" data-gr-copy="${escapeAttr(r.game)}">Copy the report</button>${
        solo ? "" : `<button type="button" class="btn ghost" data-gr-share="${escapeAttr(r.game)}">Share this game</button>`}${
        folded ? `<button type="button" class="btn ghost" data-gr-all="1">Open every section</button>` : ""}</div>`;
    // The watch's newest, over the report, until the game is under way.
    const fresh = !CLOSED && !solo ? sinceHTML(r, sport) : ((STILL = ""), "");
    const watch = extras && extras.watch && !CLOSED && !solo ? watchCardHTML(extras.watch, r.watch_at, stakesOf(r),
      (r.sections || []).some((s) => s && s.posted_at)) : STILL ? `<p class="gr-watch-quiet">${icon("check", 13)} ${STILL}</p>` : "";
    // Bad weather first, in red (detail.js wxAlertHTML, step AIO).
    const wx = !solo && extras && extras.wxAlert ? extras.wxAlert : "";
    // How its kinds of read have done this season, the report's first line (engine/reportrecord.top_line).
    const top = r.track_top ? `<p class="gr-track gr-track-top">${escapeHtml(r.track_top)}</p>` : "";
    return `<div${solo ? "" : ' id="gp-sec-report"'} class="gr">${head}${wx}${tools}${fresh}${watch}<div class="card gr-card">${forecastHTML(r, sport, fight)}${top}${colourKey(body)}${body}</div></div>`;
  }

  /* THE GAME AT A GLANCE (29 December 2026). The report opened on a wall of words and its answer, who wins and by what
     score, was a fold's small print. Now its first thing is a scoreboard: the visitors on the left and the home side on
     the right, as every score here is laid, each with the points the spread and total put it at, and under them each
     one's chance to win as one bar shared between them. Every number is the "Who we think wins" section's own
     (engine/gamereport.sec_verdict): nothing is worked out here that its words do not say. A league whose spread is one
     fixed number (hockey, baseball) has no points a side, so its chances are the big numbers and the total is said. */
  function sidePoints(x) {
    // As the words write it (gamereport._num): one place, a tie to the even one, no ".0".
    const t = x * 10, down = Math.floor(t), half = Math.abs(t - down - 0.5) < 1e-9;
    return String((half ? down + (down % 2) : Math.round(t)) / 10);
  }
  function forecastHTML(r, sport, fight) {
    const sec = !fight && (r.sections || []).find((s) => s && s.key === "verdict");
    const b = sec && (sec.blocks || []).find((x) => x && x.type === "winner" && x.team && x.chance != null);
    if (!b || !r.away || !r.home || ![r.away, r.home].includes(b.team)) return "";
    // The section's own sentence first ("a 69% chance"): the chance beside it is cut to three places, and .685 alone
    // cannot say whether it was 68 or 69.
    const words = (sec.blocks || []).map((x) => ((x && x.items) || [])[0]).join(" "), said = /to win, an? (\d+)% chance/.exec(words);
    const fav = said ? Number(said[1]) : Math.round(Math.max(0, Math.min(1, Number(b.chance) || 0)) * 100);
    const e = b.expect || {}, sp = Number(e.spread), tot = Number(e.total);
    const points = !e.fixed && e.spread != null && e.total != null && Number.isFinite(sp + tot);
    const unit = { nfl: "points", cfb: "points", nba: "points", cbb: "points", wnba: "points", nhl: "goals", mlb: "runs" }[sport] || "";
    const side = (t, home) => {
      const p = t === b.team ? fav : 100 - fav, pts = points ? sidePoints((tot + (home ? -sp : sp)) / 2) : "";
      return { t, p, pts, name: t === b.team ? b.name || teamName(t) : b.other_name || teamName(t) };
    };
    const a = side(r.away, false), h = side(r.home, true);
    const club = (x, cls) => `<div class="gr-glance-club ${cls}">${typeof teamMarkIn === "function" ? teamMarkIn(sport, x.t, 40) : ""}
      <span class="gr-glance-name">${escapeHtml(x.name)}</span></div>`;
    const big = (x) => `<b class="gr-glance-n${x.t === b.team ? " fav" : ""}">${points ? x.pts : `${x.p}%`}</b>`;
    const label = `${a.name} ${points ? `${a.pts} points, ` : ""}${a.p}% to win; ${h.name} ${points ? `${h.pts} points, ` : ""}${h.p}% to win`;
    return `<div class="gr-glance" role="img" aria-label="${escapeAttr(`${CLOSED ? "What we expected" : "What we expect"}: ${label}`)}">
      <p class="gr-glance-k">${CLOSED ? "What we expected" : "What we expect"}</p>
      <div class="gr-glance-row">${club(a, "away")}${big(a)}<span class="gr-glance-dash" aria-hidden="true"></span>${big(h)}${club(h, "home")}</div>
      <div class="gr-glance-bar"><i class="${a.t === b.team ? "fav" : ""}" style="width:${a.p}%"></i><i class="${
        h.t === b.team ? "fav" : ""}" style="width:${h.p}%"></i></div>
      <div class="gr-glance-legend"><span>${points ? `${a.p}% to win` : ""}</span><span>${escapeHtml(b.word || "")}${
        !points && Number.isFinite(tot) && e.total != null && unit ? `${b.word ? " · " : ""}${tot} ${unit} in all` : ""}</span><span>${
        points ? `${h.p}% to win` : ""}</span></div>
      ${points ? `<p class="gr-glance-why">The score is what the point spread and the total add up to.</p>` : ""}</div>`;
  }

  /* EACH GAME'S PARLAYS, AS THE REPORT'S OWN CARDS (gameTickets, drawn on the
     Report Picks page): the board's tickets (engine/gameparlays) in the words
     engine/gameparlays.card writes for the report. The Parlays page that drew
     every game's at once left 2026-11-16, and its renderer with it. */
  const SCORE = { anytime_td: "to score a touchdown", anytime_goal: "to score a goal", goals: "to score a goal" };
  const SCORE_UNIT = { anytime_td: "touchdowns", anytime_goal: "goals", goals: "goals" };
  /* A scorer leg BY ITS SIDE AND LINE, as engine/gameparlays.score_words says it (7 December 2026: the card said
     "Bo Horvat to score a goal −230" for his under 0.5 goals, the books' no, when they had him to score at +170).
     A no or an under is "not to score a goal"; a line past one says its number ("to score 2+ goals"). */
  function scoreWords(m, side, line) {
    const down = /^(under|no)$/i.test(String(side || "").trim());
    const ln = line == null || line === "" ? NaN : Number(line);
    if (Number.isFinite(ln) && ln > 0.5) {
      return down ? `under ${ln} ${SCORE_UNIT[m]}` : `to score ${Math.floor(ln) + 1}+ ${SCORE_UNIT[m]}`;
    }
    return `${down ? "not " : ""}${SCORE[m]}`;
  }
  function pickWords(l) {
    const m = String(l.market || "");
    if (SCORE[m]) return `${l.player} ${scoreWords(m, l.side, l.line)}`;
    const line = l.line == null ? "" : ` ${l.line}`;
    return `${l.player || ""} ${String(l.side || "").toLowerCase()}${line} ${
      String(l.market_label || m.replace(/_/g, " ")).toLowerCase()}`.replace(/\s+/g, " ").trim();
  }
  function oddsWords(o) {
    const n = Number(o);
    return Number.isFinite(n) && n ? (n > 0 ? `+${n}` : String(n)) : "";
  }
  /* A TICKET'S BACKUPS, EACH REPLACEMENT ONCE (19 November 2026). Each leg names the next-best leg that fits
     the other two, and a game with one good spare named it three times: "If Malik Nabers is out or that number
     moves: Cam Skattebo over 11.5 rush attempts (-200, 67%)", then the same for the other two legs. The lines
     stay one a leg in the data (the watch card finds a player's backup by its opening words, watchPicks); the
     card joins the legs that share a replacement, and says "any leg" when all of them do. */
  function backupLines(t) {
    const sep = " is out or that number moves: ";
    const by = new Map();
    ((t && t.backups) || []).forEach((x) => {
      const line = String(x), i = line.indexOf(sep);
      const who = i > 3 && line.startsWith("If ") ? line.slice(3, i) : "";
      const leg = who ? line.slice(i + sep.length) : line;
      if (!by.has(leg)) by.set(leg, []);
      if (who) by.get(leg).push(who);
    });
    const n = ((t && t.legs) || []).length;
    return [...by].map(([leg, who]) => (!who.length ? leg
      : who.length === 1 ? `If ${who[0]}${sep}${leg}`
      : who.length === n && n > 2 ? `If any leg is out or its number moves: ${leg}`
      : `If ${who.slice(0, -1).join(", ")} or ${who[who.length - 1]}${sep}${leg}`));
  }
  /* A POSTED PICK AT THE BOOK'S PRICE NOW (16 December 2026; the owner: "We will take the picks at the price we get
     them then never remove the picks and just update the prices for the user"). Once a game's picks post, its card
     and its tickets are held as they posted while the books move; the engine writes each pick's and each leg's best
     price in the latest pull at its own number (engine/gamereport.price_card_now: now_price, now_gone;
     engine/gameparlays.price_legs, now_words: now, now_gone), and the page shows that price first and the one it
     posted at beside it. A game under way or over shows the price it posted at alone. A card pick is graded at the
     price it posted at (engine/reportbets.journal); a value pick is an Edge pick, graded in the Edge book. */
  function pickWas(v, group) {
    if (CLOSED || !v || !v.price) return "";
    const graded = group === "value" ? "" : ", the price it is graded at";
    if (v.now_price && v.now_price !== v.price) {
      return `<p class="gr-pick-was">Posted at ${escapeHtml(v.price)}${graded}</p>`;
    }
    if (v.now_gone) return `<p class="gr-pick-was gone">${escapeHtml(v.now_gone)}. Posted at ${escapeHtml(v.price)}${graded}</p>`;
    return "";
  }
  //: A board leg's price now in the engine's card words (engine/gameparlays.now_words), for the tickets drawn here.
  function nowWords(l) {
    if (!l) return {};
    if (l.now_listed === true && l.now_odds != null) {
      return { now: [oddsWords(l.now_odds), l.now_book || ""].filter(Boolean).join(" ") };
    }
    if (l.now_listed !== false) return {};
    const scorer = ["anytime_td", "anytime_goal", "goals"].includes(String(l.market || ""));
    const line = l.line == null || l.line === "" || scorer ? "it" : String(Number(l.line));
    const near = Array.isArray(l.now_near) && l.now_near.length === 3
      ? ` (the nearest number a book has is ${Number(l.now_near[0])}, ${l.now_near[1]} ${oddsWords(l.now_near[2])})` : "";
    return { now_gone: `No book in our latest pull lists ${line} now${near}` };
  }
  //: A ticket's class in words (engine/gameparlays.CLASS_WORDS).
  const CLASS_WORDS = { safe: "Safe", balanced: "Balanced", pop: "Pop", long: "Long shot" };
  // Each ticket says its size: "Three-leg parlay", "Two-leg parlay", "Touchdown pair" (step ACG), with its number
  // where the game has two or more of that kind (gameparlays.numbered).
  function card(t, n, kind, sport) {
    const pct = (x) => `${Math.round(Number(x || 0) * 100)}%`;
    // One name everywhere (step ACG): the engine's card, the Live tab and Report Picks say it the same way.
    const title = kind === "three" ? `Three-leg parlay ${n}` : kind === "two" ? `Two-leg parlay ${n}`
      : (t.legs || []).length === 3 ? `Three-leg touchdown parlay ${n}`
      : `${["nfl", "cfb"].includes(sport) ? "Touchdown" : "Scorer"} pair ${n}`;
    const name = title.trim();
    // The legs-unrelated chance only where it differs (a link counted): beside an equal number it says it twice.
    const unrel = pct(t.independent) !== pct(t.joint) ? ` (${pct(t.independent)} if the legs were unrelated)` : "";
    let price = `${pct(t.joint)} by our numbers${unrel} · fair ${
      t.fair_words || ""} · take it at ${t.take_words || ""} or better`;
    // Said once: a ticket no book is likely to pay enough for says so under Caveats, with both prices.
    if (t.naive_words && !(t.caveats || []).some((c) => /own prices multiplied pay/.test(String(c)))) {
      price += ` · the legs’ own prices multiplied pay ${t.naive_words}, and a book’s same-game price pays less`;
    }
    // The kind of game that hurts it most and its best one, measured (engine/scriptodds.needs_words); else the older line.
    const script = (t.kinds || {}).hurts || (t.script ? `What it needs: ${t.script}${t.script_chance != null
      ? ` — about ${pct(t.script_chance)} likely by the lines` : ""}` : "");
    /* The touchdown rule on a pair (engine/gameparlays.card: each scorer 40%
       or better), the same words the report prints. */
    const low = !["three", "two"].includes(kind) && ["nfl", "cfb"].includes(sport)
      ? (t.legs || []).filter((l) => Number(l.p || 0) < 0.40) : null;
    const rule = low == null ? {} : { td_rule: !low.length, rule_note: !low.length
      ? "Both scorers are 40% or better — our touchdown rule"
      : `Below our touchdown rule (40% a scorer): ${low.map((l) => `${l.player} ${pct(l.p)}`).join(", ")}` };
    /* Safe, Balanced, Pop or a long shot, and the one book that has every leg
       (engine/gameparlays.label_tickets; Ethan's v3.1 instructions, sections 10 and 1). */
    const klass = t.class && CLASS_WORDS[t.class]
      ? { cls: t.class, cls_label: CLASS_WORDS[t.class], cls_why: t.class_why || "" } : {};
    return {
      title: name, price_line: price, script, links: t.links || [], caveats: t.caveats || [], ...rule, ...klass,
      // The least price the card says to take it at: the record grades a ticket at it (a settled ticket's units).
      take_dec: t.take_dec || null,
      // …and its safer version beside it (engine/saferlines.words).
      safer: t.safer && (t.safer.legs || []).length ? { ...t.safer, ours: { joint: t.joint, pays: t.naive_words } } : null,
      one_book: (t.one_book || {}).words || "", one_book_gone: !!(t.one_book || {}).gone, mains: t.mains || null,
      legs: (t.legs || []).map((l) => ({ pick: pickWords(l), player: l.player, team: l.team, headshot: l.headshot,
        price: [oddsWords(l.odds), l.book || ""].filter(Boolean).join(" "), ...nowWords(l), chance: l.p, why: l.why || [],
        research: l.research, research_of: l.research_of, bet: l })),
      backups: (t.backups || []).map((b) => `If ${b.for} is out or that number moves: ${pickWords(b.leg || {})} (${
        oddsWords((b.leg || {}).odds)}, ${pct((b.leg || {}).p)})`),
      bet_legs: t.legs || [],
    };
  }
  //: A HELD GAME'S POST TIME IN THE READER'S ZONE (step ABF; Ethan's answer to decision 13, every start
  //: said in the reader's zone): the engine says it in Eastern time (gameparlays.hold_until_post, "post at
  //: Sun 11:45 AM ET"), and the page says it as it says every start, from the game's `post_at`.
  function postNote(g) {
    const note = String((g && g.threes_note) || "");
    const t = Date.parse((g && g.post_at) || "");
    if (!note || !Number.isFinite(t) || typeof tzTime !== "function") return note;
    try {
      const o = typeof tzOpts === "function" ? tzOpts({ weekday: "short" }) : { weekday: "short" };
      const day = new Intl.DateTimeFormat(undefined, o).format(new Date(t));
      return note.replace(/\bat (Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{1,2}:\d{2} (AM|PM) ET\b/, `at ${day} ${tzTime(new Date(t))}`);
    } catch (e) { return note; }
  }
  //: One game's tickets, its three-leg parlays, its two-leg ones, then its scorer pairs, each
  //: graded once the game is over (opts.results: game → the grader, app.js);
  //: the Report Picks page draws them under the game's bets (js/reportpicks.js).
  function gameTickets(g, sport, opts) {
    const was = RESULTS, shut = CLOSED;
    RESULTS = (opts && typeof opts.results === "function" && opts.results(g)) || null;
    CLOSED = !!((g && g.kept) || RESULTS);
    if (begun(g)) CLOSED = true;
    POSTED = g ? { sport, game: `${g.away}@${g.home}`, since: g.posted_at } : null;
    try {
      // Every game posts three three-leg tickets, three two-leg ones and, in football and hockey, its scorers'
      // (THREELEG1, 2026-11-19; the owner again on 28 December, a few hours after it went to one of each: "there
      // should always be 3"; three-leg touchdown ones too where the total is high enough, gameparlays.TD3_TOTAL;
      // basketball's books post no scorer); a game that could make fewer says why
      // under the ones it made (engine/gameparlays._report_note, build_game). "On paper" shows a game
      // from before 19 November, when a league's tickets could be held (a hold since retired).
      const no = (all, t) => { // its number among its own size, "" where it is the only one
        const like = all.filter((o) => o.legs.length === t.legs.length);
        return like.length > 1 ? 1 + like.indexOf(t) : "";
      };
      const twos = (g.twos || []).length
        ? block({ type: "parlays", items: g.twos.map((t, i, all) => card(t, no(all, t), "two", sport)) })
          + (g.twos_note ? `<p class="gr-note">${escapeHtml(g.twos_note)}</p>` : "")
        : g.twos_paper ? `<p class="gr-note">Two-leg parlays: on paper for now, built and graded but not posted.</p>`
        : g.twos_note ? `<p class="gr-note">No two-leg parlay: ${escapeHtml(g.twos_note)}</p>` : "";
      const easier = [...(g.threes || []), ...(g.twos || [])].some((t) => t.safer && (t.safer.legs || []).length);
      // The three-leg tickets first, then the two-leg ones, then the scorer pairs.
      return `${(g.threes || []).length ? block({ type: "parlays", items: g.threes.map((t, i, all) => card(t, no(all, t), "three", sport)) })
          + (g.threes_note ? `<p class="gr-note">${escapeHtml(g.threes_note)}</p>` : "")
        : g.threes_paper ? `<p class="gr-note">Three-leg parlays: on paper for now, built and graded but not posted.</p>`
        : `<p class="gr-note">${escapeHtml(postNote(g) || "No three-leg ticket without a conflict in this game.")}</p>`}${twos}${
          easier ? `<p class="gr-note">${escapeHtml(SAFER_NOTE)}</p>` : ""}
        ${(g.scorers || []).length ? (!CLOSED && g.td_outlook ? block(Object.assign({ sport }, g.td_outlook, { type: "tdline" })) : "")
          + block({ type: "parlays", items: g.scorers.map((t, i, all) => card(t, no(all, t), "scorers", sport)) }) : ""}${
          g.scorers_note ? `<p class="gr-note">${escapeHtml(g.scorers_note)}</p>` : ""}`;
    } finally { RESULTS = was; CLOSED = shut; POSTED = null; }
  }
  /* OUR REPORT PARLAYS, LIVE (engine/reportlive, GET /api/report_live; 20 November 2026). The Live tab followed
     the Edge and Most Likely picks and the slips a reader saved; the tickets every game report builds were
     followed nowhere once their game started. Each game under way with its posted tickets: where each stands,
     a dot a leg, and under it each leg's number so far beside what it still needs. The words are the engine's
     (`words`, `need`, `pick`); this draws them, for a member: a reader without the membership never loads this
     script for it (app.js reportLiveLockHTML draws their lock card), and a game saved for later keeps its
     numbers to itself (opts.spoiled, app.js). */
  // "void": the game is over and he was not in it, so his leg came off (engine/sliplive SAT_OUT_LEAGUES).
  const LIVE_LEG = { won: "In", lost: "Missed", push: "Push", void: "Void" };
  const LIVE_TICKET = { won: "Won", lost: "Lost", push: "Push", void: "Void", alive: "Alive" };
  /* A bet before its game (engine/reportlive UPCOMING, 9 December 2026: every bet on the Live tab from its posting):
     when it starts, in the reader's own time, with the day when it is not today ("Starts 7:30 PM", "Starts Thu 1:00 PM"). */
  function startWords(iso, lead = "Starts") {
    const t = new Date(iso);
    if (!iso || isNaN(t)) return "";
    const hm = t.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
    const day = t.toDateString() === new Date().toDateString() ? "" : `${t.toLocaleDateString(undefined, { weekday: "short" })} `;
    return `${lead} ${day}${hm}`;
  }
  // ``more.tags``: a report pick's own tags beside its words (`livePicksHTML`); a ticket's leg has none. ``more.face`` and
  // ``more.foot``: the list over the panel draws its own face (a bet of another league) and says who needs it (`needRow`).
  function liveLegHTML(l, key, more) {
    const under = l.side === "under" || l.side === "no";
    // The pick's own words, the player's name set apart ("Jalen Brunson" · "over 24.5 points").
    const who = String(l.player || ""), said = String(l.pick || "");
    const rest = who && said.startsWith(who) ? said.slice(who.length).trim() : said;
    // Decided: a chip; still live: what it needs. Both at the end of its number's row.
    const mark = LIVE_LEG[l.result];
    const chip = mark ? `<span class="grl-chip ${escapeAttr(l.result)}">${mark}</span>` : "";
    // An SGPX leg not started says when its own game does (each of its legs is from its own game).
    const say = l.need || l.note || (l.start && l.game ? startWords(l.start) : "");
    const need = (mark && l.result !== "void") || !say ? ""
      : `<span class="grl-need${l.need ? "" : " quiet"}">${escapeHtml(say)}</span>`;
    const line = Number(l.line), cur = Number(l.current);
    // The number so far ticks to its new value on the next read (visuals.js mountLiveTicks): red when an under's climbs.
    const has = l.current == null ? "" : `<span class="grl-has">Has <b data-tick="rl:${escapeAttr(key)}" data-tick-v="${
      escapeAttr(String(l.current))}"${under ? ' data-tick-mode="invert"' : ""}>${escapeHtml(String(l.current))}</b>${
      line > 0.5 ? ` of ${escapeHtml(String(l.line))}` : ""}</span>`;
    const bar = l.current != null && line > 0.5
      ? `<span class="grl-prog" aria-hidden="true"><i style="width:${Math.max(0, Math.min(100, Math.round(100 * cur / line)))}%"></i></span>` : "";
    // A report's game pick (a side, a total) wears its club's mark or the league's (app.js betMark); a prop, the face.
    const face = more && more.face != null ? more.face : l.game_bet && typeof betMark === "function" ? betMark(l, 24)
      : playerAvatar(l.player, l.team, { size: 24, headshot: l.headshot });
    return `<li class="grl-leg${l.result ? ` r-${escapeAttr(l.result)}` : ""}${under ? " under" : ""}">
      <div class="grl-leg-h"><span class="gr-parlay-who"><span class="gr-parlay-face">${
        face}</span><b>${escapeHtml(who || said)}</b></span>${
        who && rest ? `<span class="grl-pick">${escapeHtml(rest)}</span>` : ""}${
        // An SGPX leg's game (engine/reportlive.sgpx_tickets): each leg of one ticket is from its own game.
        l.game ? ` <span class="gr-parlay-game">${escapeHtml(String(l.game).replace("@", " at "))}</span>` : ""}${
        (more && more.tags) || ""}</div>
      ${has || bar || need || chip ? `<div class="grl-leg-m">${has}${bar}${need}${chip}</div>` : ""}${(more && more.foot) || ""}</li>`;
  }
  /* A REPORT'S PICKS, LIVE (engine/reportlive._pick, 7 December 2026): every pick the game's report posted, read
     off the same live files as a ticket's leg, each with where the report posted it ("Our picks", "Matchup read"…),
     the price it was posted at, and "Read" on a pick the record passes by (a market we rank but cannot price). */
  function pickTags(p) {
    const odds = p.odds == null || p.odds === "" ? ""
      : typeof american === "function" ? american(Number(p.odds)) : String(p.odds);
    return `<span class="grl-tags">${p.source ? `<span class="grl-tag">${escapeHtml(p.source)}</span>` : ""}${
      odds ? `<span class="grl-tag odds">${escapeHtml(odds)}</span>` : ""}${
      p.read_only ? `<span class="grl-tag read" title="A read, not a bet: on the report and followed here; the record passes it by">Read</span>` : ""}</span>`;
  }
  // How a game's picks stand, in a few words: "2 in · 1 missed · 4 to go"; what a finished game has not decided is
  // "unsettled" (22 December 2026): nothing is still to go in it.
  function pickTally(picks, over) {
    const n = (r) => picks.filter((p) => p.result === r).length;
    const left = picks.filter((p) => !LIVE_LEG[p.result]).length;
    return [[n("won"), "in"], [n("lost"), "missed"], [n("push"), "pushed"], [n("void"), "didn’t play"],
      [left, over ? "unsettled" : "to go"]]
      .filter(([k]) => k).map(([k, w]) => `${k} ${w}`).join(" · ");
  }
  // How a game's tickets stand: "1 won · 2 alive · 3 lost"; one whose games are over with a leg undecided (``over``,
  // engine/reportlive.standing) is "unsettled", not alive.
  function ticketTally(tickets) {
    const at = (t) => (t.over ? "over" : t.state);
    return ["won", "alive", "over", "lost", "push", "void"].map((s) => [tickets.filter((t) => at(t) === s).length, s])
      .filter(([k]) => k).map(([k, s]) => `${k} ${s === "over" ? "unsettled" : LIVE_TICKET[s].toLowerCase()}`).join(" · ");
  }
  function liveTicketHTML(t, key) {
    const state = LIVE_TICKET[t.state] ? t.state : "alive";
    const dots = (t.legs || []).map((l) => `<i${l.result ? ` class="${escapeAttr(l.result)}${
      l.result === "void" ? " push" : ""}"` : ""}></i>`).join("");
    // An SGPX ticket none of whose games has started says when its first one does.
    const words = t.phase === "upcoming" && t.start ? startWords(t.start, "First game") : t.words || LIVE_TICKET[state];
    return `<div class="grl-t s-${state}">
      <div class="grl-t-h"><b>${escapeHtml(t.title || "Parlay")}</b><span class="grl-dots" aria-hidden="true">${dots}</span>
        <span class="grl-t-st">${escapeHtml(words)}</span></div>
      <ol class="grl-legs">${(t.legs || []).map((l, i) => liveLegHTML(l, `${key}|${i}`)).join("")}</ol></div>`;
  }
  function liveGameHTML(g, league, opts) {
    const live = g.state === "live";
    const key = `${league}|${g.away}@${g.home}`;
    // THE SGPX GROUP (step ACN): tickets across games, under their own name, never veiled as one game is.
    if (g.sgpx) {
      return `<div class="card grl-game${live ? " live" : ""}">
        <div class="grl-game-h"><b>${escapeHtml(g.title || "SGPX parlays")}</b><span class="grl-clock${live ? " live" : ""}">${
          live ? "Live" : "Final"}</span><span class="grl-lg">${escapeHtml(String(league).toUpperCase())}</span></div>
        ${(g.tickets || []).map((t, i) => liveTicketHTML(t, `${key}|sgpx${i}`)).join("")}</div>`;
    }
    const veiled = opts && typeof opts.spoiled === "function" && opts.spoiled(league, g);
    const score = !veiled && g.away_score != null && g.home_score != null
      ? `${escapeHtml(g.away)} ${escapeHtml(String(g.away_score))} – ${escapeHtml(String(g.home_score))} ${escapeHtml(g.home)}`
      : `${escapeHtml(g.away)} at ${escapeHtml(g.home)}`;
    const tickets = g.tickets || [], picks = g.picks || [];
    // ONE GAME, EVERY BET ITS REPORT POSTED (7 December 2026): its picks, then its tickets, under one head that says
    // the game is being played (the tab's own live mark, beside the clock). COMPACT on the Live tab (``opts.show``:
    // Ethan, "a compact menu that shows one or 2 then u gotta click down too see the rest"): its first picks, and the
    // rest with its tickets a tap away, in a fold the tab keeps open across its redraws (``opts.open``).
    const show = (opts && opts.show) || 0;
    const fold = (k, summary, inner) => {
      const fk = `rl:${league}:${g.away}@${g.home}:${k}`;
      const open = opts && typeof opts.open === "function" && opts.open(fk);
      return inner ? `<details class="lv-more grl-more" data-lv="${escapeAttr(fk)}"${open ? " open" : ""}><summary>${
        summary}</summary>${inner}</details>` : "";
    };
    const pickRows = (a, b) => picks.slice(a, b).map((p, i) => liveLegHTML(p, `${key}|p${i + a}`, { tags: pickTags(p) })).join("");
    const ranked = lostLast(tickets);
    const ticketRows = (a, b) => ranked.slice(a, b).map(([t, i]) => liveTicketHTML(t, `${key}|${t.kind}${i}`)).join("");
    const picksHead = picks.length ? `<div class="grl-sub"><b>Picks</b><span class="mini">${picks.length}</span><span class="grl-sub-st">${
        escapeHtml(pickTally(picks, g.state === "final"))}</span></div>` : "";
    const parlaysHead = tickets.length ? `<div class="grl-sub"><b>Parlays</b><span class="mini">${tickets.length}</span><span class="grl-sub-st">${
        escapeHtml(ticketTally(tickets))}</span></div>` : "";
    const list = (rows) => rows ? `<ol class="grl-legs grl-picks">${rows}</ol>` : "";
    let body;
    if (!show) body = picksHead + list(pickRows(0)) + parlaysHead + ticketRows(0);
    else if (picks.length) {
      const more = Math.max(0, picks.length - show);
      const words = [more ? `${more} more ${more === 1 ? "pick" : "picks"}` : "",
        tickets.length ? (tickets.length === 1 ? "the parlay" : `the ${tickets.length} parlays`) : ""].filter(Boolean).join(" and ");
      body = picksHead + list(pickRows(0, show)) + fold("more", `Show ${words}`, list(pickRows(show)) + parlaysHead + ticketRows(0));
    } else {
      const more = tickets.length - 1;
      body = parlaysHead + ticketRows(0, 1) + fold("more", `Show ${more} more ${more === 1 ? "parlay" : "parlays"}`, ticketRows(1));
    }
    // A game still to come (engine/reportlive UPCOMING): its start where the clock goes, its bets as they are posted.
    const soon = g.state === "upcoming";
    return `<div class="card grl-game${live ? " live" : ""}">
      <div class="grl-game-h"><b>${score}</b>${live && !veiled ? `<span class="grl-on"><span class="live-dot"></span>Live</span>` : ""}<span class="grl-clock${live ? " live" : ""}">${
        escapeHtml(veiled ? "Spoiler-free" : soon ? startWords(g.start) || "Not started" : g.clock || (live ? "Live" : "Final"))}</span><span class="grl-lg">${
        escapeHtml(String(league).toUpperCase())}</span></div>
      ${veiled ? `<p class="gr-note">You saved this game for later, so its bets wait with it: open the game to see them.</p>`
        : body}</div>`;
  }
  /* A LOST PARLAY GOES TO THE BOTTOM OF ITS LIST (28 December 2026; the owner: "any parlays that have lost should always
     be pushed too the bottom of the list"): [ticket, its posted place], the rest in the order they were posted. */
  const lostLast = (tickets) => tickets.map((t, i) => [t, i])
    .sort((a, b) => (a[0].state === "lost") - (b[0].state === "lost") || a[1] - b[1]);
  function liveTickets(doc, opts) {
    if (!doc || doc.locked || !(doc.tickets > 0 || doc.picks > 0)) return "";
    const head = `<div class="section-title">Game report bets, live
      <span class="sub">— every bet a game report posted, its picks and its parlays, followed while the games are played</span></div>`;
    // The games under way or over (a game still to come is the Live tab's panel's, liveLeague).
    const on = (g) => g.state !== "upcoming";
    const games = (doc.leagues || []).flatMap((x) => (x.games || []).filter(on));
    const tally = [games.flatMap((g) => g.picks || []).length ? `Picks: ${pickTally(games.flatMap((g) => g.picks || []))}` : "",
      games.flatMap((g) => g.tickets || []).length ? `Parlays: ${ticketTally(games.flatMap((g) => g.tickets || []))}` : ""]
      .filter(Boolean).join(" — ");
    return `<div class="grl">${head}${tally ? `<p class="grl-tally">${escapeHtml(tally)}</p>` : ""}
      ${(doc.leagues || []).map((x) => (x.games || []).filter(on).map((g) => liveGameHTML(g, x.league, opts)).join("")).join("")}</div>`;
  }
  /* ONE LEAGUE'S GAMES, for the Live tab's report panel (app.js renderLivePicks, 7 December 2026): every game being
     played, then the finished ones folded under one line until the record grades them, as the tab's other panels
     fold theirs. "" when the league has no game followed. */
  function liveLeague(doc, league, opts) {
    if (!doc || doc.locked) return "";
    // The league's report games; its SGPX tickets are their own panel (`liveSgpx`).
    const games = (((doc.leagues || []).find((x) => x.league === league) || {}).games || []).filter((g) => !g.sgpx);
    if (!games.length) return "";
    const on = games.filter((g) => g.state === "live"), done = games.filter((g) => g.state === "final");
    const soon = games.filter((g) => g.state === "upcoming").sort((a, b) => String(a.start || "").localeCompare(String(b.start || "")));
    // A fold the Live tab keeps as the reader left it (opts.open), closed by default: the finals too since 22 December
    // 2026 (the owner: "not disappearing when the game is over"), a tap away with nothing being played.
    const open = (k, dflt) => (opts && typeof opts.open === "function" ? opts.open(k, dflt) : dflt);
    // The panel opens on the games being played, else on the next ones to start; the games still to come, and the
    // finished ones, each fold under one line.
    const lead = on.length ? on : soon, later = on.length ? soon : [];
    const show = (opts && opts.show) || lead.length;
    const draw = (list) => list.map((g) => liveGameHTML(g, league, opts)).join("");
    const more = lead.length > show ? `<details class="lv-more" data-lv="${escapeAttr(`rl:${league}:games`)}"${
        open(`rl:${league}:games`, false) ? " open" : ""}><summary>Show ${lead.length - show} more ${
        lead.length - show === 1 ? "game" : "games"}</summary>${draw(lead.slice(show))}</details>` : "";
    const next = later.length ? `<details class="lv-more grl-soon" data-lv="${escapeAttr(`rl:${league}:soon`)}"${
        open(`rl:${league}:soon`, false) ? " open" : ""}><summary>${later.length} ${
        later.length === 1 ? "game" : "games"} still to come — their bets as posted</summary>${draw(later)}</details>` : "";
    const fold = done.length ? `<details class="lv-done grl-done" data-lv="${escapeAttr(`rl:${league}:done`)}"${
        open(`rl:${league}:done`, false) ? " open" : ""}><summary>${done.length} finished ${
        done.length === 1 ? "game" : "games"} — waiting on the official result<span class="lv-done-note">graded on the Record page</span></summary>${
        draw(done)}</details>` : "";
    return `<div class="grl grl-panel">${draw(lead.slice(0, show))}${more}${next}${fold}</div>`;
  }
  /* THE SGPX PARLAYS, THEIR OWN PANEL ON THE LIVE TAB (9 December 2026). Ethan: "the same game parlay X parlays are
     not showing on the live page ... make sure those are also shown in the parlay format, like how we have the game
     report bets". engine/reportlive.sgpx_tickets follows every posted ticket from its posting: each one here leg by
     leg as a report's are, a leg's own game beside it, the ones being played first, then the ones still to come, the
     finished ones folded. ``{html, n, live}``: html "" when the league posted none; null without a read to draw. */
  function liveSgpx(doc, league, opts) {
    if (!doc || doc.locked) return null;
    const g = ((((doc.leagues || []).find((x) => x.league === league) || {}).games) || []).find((x) => x.sgpx);
    const ts = (g && g.tickets) || [];
    if (!ts.length) return { html: "", n: 0, live: 0 };
    const rank = { live: 0, upcoming: 1 };
    const all = lostLast(ts);
    const going = all.filter(([t]) => t.phase !== "final")
      .sort((a, b) => (a[0].state === "lost") - (b[0].state === "lost") || (rank[a[0].phase] || 0) - (rank[b[0].phase] || 0) || a[1] - b[1]);
    const done = all.filter(([t]) => t.phase === "final");
    const open = (k, dflt) => (opts && typeof opts.open === "function" ? opts.open(k, dflt) : dflt);
    const show = (opts && opts.show) || going.length;
    const draw = (list) => list.map(([t, i]) => liveTicketHTML(t, `${league}|sgpx${i}`)).join("");
    const k = `rl:${league}:sgpx`, rest = going.length - show;
    const more = rest > 0 ? `<details class="lv-more grl-more" data-lv="${escapeAttr(`${k}:more`)}"${open(`${k}:more`, false) ? " open" : ""}><summary>Show ${
        rest} more SGPX ${rest === 1 ? "parlay" : "parlays"}</summary>${draw(going.slice(show))}</details>` : "";
    const fold = done.length ? `<details class="lv-done grl-done" data-lv="${escapeAttr(`${k}:done`)}"${open(`${k}:done`, false) ? " open" : ""}><summary>${
        done.length} finished — waiting on the official result<span class="lv-done-note">graded on the Record page</span></summary>${draw(done)}</details>` : "";
    const live = ts.filter((t) => t.phase === "live").length;
    return { html: `<div class="grl grl-panel"><div class="card grl-game${live ? " live" : ""}">${draw(going.slice(0, show))}${more}${fold}</div></div>`,
             n: ts.length, live };
  }
  /* THE LIVE TAB'S REPORT PANEL FROM ONE READ (app.js renderLivePicks): the league's games drawn (`liveLeague`, ""
     when it has none), the games drawn ("AWAY@HOME": the journal's rows of those are not drawn a second time), how
     many are being played, the panel's last line for when it draws them (`foot`, given how many of the journal's
     picks are on games still to come), and the other leagues followed the same way (`also`). Here and not in app.js
     because it is only asked for once the read has a bet to draw, and that is when this script is loaded. */
  function livePanel(doc, league, opts) {
    needSoon(doc, opts);
    if (!doc || doc.locked) return null;
    const lg = (opts && opts.lg) || ((s) => String(s).toUpperCase());
    const n = (k, w) => `${k} ${w}${k === 1 ? "" : "s"}`;
    const games = (((doc.leagues || []).find((x) => x.league === league) || {}).games || []).filter((g) => !g.sgpx);
    const count = (k) => games.reduce((a, g) => a + (g[k] || []).length, 0);
    const others = (doc.leagues || []).filter((x) => x.league !== league && (x.games || []).length)
      .map((x) => `${lg(x.league)} (${n(x.games.length, "game")})`);
    const on = games.filter((g) => g.state === "live").length, soon = games.filter((g) => g.state === "upcoming").length;
    return {
      html: liveLeague(doc, league, opts), keys: games.map((g) => `${g.away}@${g.home}`),
      live: on, sgpx: liveSgpx(doc, league, opts),
      foot: (left) => `${n(games.length, "game")} followed (${on} being played${soon ? `, ${soon} still to come` : ""}; ${
        n(count("picks"), "pick")}, ${n(count("tickets"), "parlay")})${
        left ? ` and ${n(left, "pick")} on other games still to come` : ""} on today’s card. A report’s card pick is a Most Likely pick too, so it is in that panel as well; a pick marked Read is on the report and followed here, and the record passes it by (a market we rank but cannot price yet). Numbers update every few seconds while a game runs; everything settles on the official result once its game ends.`,
      also: others.length ? ` Followed on their own leagues’ Live tabs too: ${escapeHtml(others.join(", "))}.` : "",
    };
  }
  /* WHO WE NEED NOW, OVER THE PANEL (30 December 2026). On a busy night the tab is a long scroll of parlays, one league
     at a time, and the same player stands on ten of them: on 28 December 160 parlays came down to 121 bets, ten of
     which were on 74 of them. One list across every league: the bets our parlays in play still need, the ones on the
     most parlays first, each with its number so far. It reads the answer the panel reads (app.js `_rl.doc`), so it
     asks for nothing, and it is counted by our parlays, never by anybody's money.

     A bet is its league, game, player (or club), market, side and number. A parlay is in play once a game of it has
     started. It still needs a bet while it is alive and nothing has decided that bet; a bet of a finished game waits
     for the official result and nobody can root for it, so it is no row. ``spoiled``: a game saved for later keeps its
     bets to itself, and so does an SGPX parlay with a leg in it. Null with no parlay of ours in play. */
  function needNow(doc, spoiled) {
    if (!doc || doc.locked) return null;
    const bets = new Map(), on = new Set();
    const x = { on: 0, alive: 0, won: 0, lost: 0, push: 0, void: 0, over: 0, soon: 0, saved: false };
    (doc.leagues || []).forEach(({ league, games }) => {
      const at = new Map((games || []).filter((g) => !g.sgpx).map((g) => [`${g.away}@${g.home}`, g])), hid = new Map();
      const saved = (k) => {                                  // asked once a game: it reads the browser's storage
        if (!hid.has(k)) hid.set(k, !!(spoiled && k && spoiled(league, at.get(k) || { away: k.split("@")[0], home: k.split("@")[1] })));
        return hid.get(k);
      };
      (games || []).forEach((g) => (g.tickets || []).forEach((t) => {
        const legs = t.legs || [], where = (l) => (g.sgpx ? l.game || "" : `${g.away}@${g.home}`);
        if ((g.sgpx ? t.phase : g.state) === "upcoming") { x.soon += 1; return; }
        if (legs.some((l) => saved(where(l)))) { x.saved = true; return; }
        const alive = t.state === "alive" && !t.over;
        x[alive ? "alive" : t.over ? "over" : t.state] += 1;
        legs.forEach((l) => {
          // A leg of a game the answer does not list is on now only when the engine says what it needs (reportlive._leg).
          const game = where(l), now = at.get(game), state = now ? now.state : l.start ? "upcoming" : l.need ? "live" : "final";
          if (state === "live" && game) on.add(`${league}|${game}`);
          const key = [league, game, l.player || l.team, l.market, l.side, Number(l.line)].join("|");
          let b = bets.get(key);
          if (!b) bets.set(key, b = { key, lg: league, game, g: now, state, l, n: 0, last: 0, all: 0 });
          b.all += 1;
          if (alive && !l.result && state !== "final") { b.n += 1; b.last += t.left === 1; }
        });
      }));
    });
    if (!bets.size) return null;
    const all = [...bets.values()], name = (b) => `${b.l.player || b.l.pick || ""}|${b.key}`;
    const by = (n) => (p, q) => n(q) - n(p) || (name(p) < name(q) ? -1 : 1);       // the same order every time
    const been = (r) => all.filter((b) => b.l.result === r).sort(by((b) => b.all));
    return Object.assign(x, { on: on.size, won_bets: been("won"), lost_bets: been("lost"),
      // The games being played first, then the most parlays, then the most that need nothing else.
      need: all.filter((b) => b.n).sort(by((b) => (b.state === "live") * 1e6 + b.n * 1e3 + b.last)) });
  }
  /* How our parlays in play stand, in a sentence: the lost ones in the same breath and at the same size as the rest. The
     games are "theirs": on a college night more are being played than hold a parlay of ours. */
  function needWords(x) {
    const n = (k, cls, one, many) => `${k ? `<b class="n-${cls}">${k}</b>` : "none"} ${k > 1 ? many : one}`;
    const more = [x.over && `${x.over} ${x.over > 1 ? "wait" : "waits"} for the official result`, x.push && `${x.push} pushed`,
      x.void && `${x.void} ${x.void > 1 ? "are" : "is"} void`].filter(Boolean).map((w) => `, ${w}`).join("");
    if (!x.alive) return `${n(x.won, "won", "landed", "landed")}, ${n(x.lost, "lost", "lost", "lost")}${more}. Nothing left to need.`.replace(/^n/, "N");
    return `<b class="n-alive">${x.alive}</b> of our parlays ${x.alive > 1 ? "are" : "is"} still alive, ${
      n(x.won, "won", "has landed", "have landed")}, ${n(x.lost, "lost", "has lost", "have lost")}${more}. ${
      x.on ? `${x.on} of their games ${x.on > 1 ? "are" : "is"} being played.` : "None of their games is being played now."}`;
  }
  // A bet's game, with its clock, or when it starts.
  function needWhere(b, kind) {
    const clock = b.g && b.g.state !== "upcoming" && b.g.clock;
    return `${typeof lgCode === "function" ? lgCode(b.lg) : String(b.lg).toUpperCase()} ${b.game.replace("@", " at ")}${
      clock ? `, ${clock}` : !kind && b.l.start ? `, ${startWords(b.l.start, "starts")}` : ""}`;
  }
  /* A bet's row: the tab's own (liveLegHTML), then how many parlays are on it, and its game (``where``). A college player
     who missed is not named in the list of misses: the club and the bet are. */
  function needRow(b, kind, where = needWhere(b, kind)) {
    const l = b.l, who = String(l.player || ""), says = (k, w) => `${k} ${w}${k === 1 ? "" : "s"}`;
    const shy = kind === "lost" && who && !l.game_bet && (b.lg === "cfb" || b.lg === "cbb");
    const leg = shy ? { ...l, player: "", pick: `${l.team || "A"} player ${String(l.pick || "").split(who).join("").trim()}` } : l;
    const last = b.n === 1 ? "It needs nothing else" : `${b.last} ${b.last === 1 ? "needs" : "need"} nothing else`;
    return liveLegHTML({ ...leg, game: "" }, `need|${b.key}`, { face: "", foot:
      `<div class="need-foot"><b>${kind ? `On ${says(b.all, "parlay")}` : `On ${b.n} live ${b.n === 1 ? "parlay" : "parlays"}`}</b>${
        !kind && b.last ? `<span>${last}</span>` : ""}<span class="need-game">${escapeHtml(where)}</span></div>` });
  }
  // …and its face, or the club's or the league's mark: this list holds every league, not only the one in view.
  function needFace(b, kind) {
    const l = b.l, map = typeof teamsIn === "function" ? teamsIn(b.lg) : undefined;
    if (l.game_bet || (kind === "lost" && (b.lg === "cfb" || b.lg === "cbb")))
      return l.market === "total" ? leagueMark(b.lg, 24) : teamMark(l.team, 24, map, b.lg);
    return playerAvatar(l.player, l.team, { size: 24, headshot: l.headshot, map });
  }
  //: The rows shown before "Show all"; how often the list looks for a newer answer (the page asks every 15 seconds); and
  //: after how long without one it says how old its numbers are (eight answers missed).
  const NEED_SHOW = 6, NEED_MS = 3000, NEED_OLD_MS = 120000;
  const NEED = { doc: null, box: null, spoiled: null, timer: 0, open: {}, old: false };
  /* WHEN AN ANSWER REACHED THIS PAGE, kept with the answer: an ask that fails moves `_rl.at` on and leaves the old answer
     standing, and one read ahead of the tab can be an hour old by the time the tab is opened. The page's own clock tells
     how old it is (asleep in a pocket counts too); the time said is when the site made it, where it says so. */
  const needCame = (doc) => doc.came || (doc.came = _rl.at || Date.now());
  const needOld = () => Date.now() - needCame(NEED.doc) >= NEED_OLD_MS;
  /* WHAT THE READER OPENED STAYS OPEN: through every new answer, in every league (the list is the same one in each) and
     after leaving the app. ``k``: "won", "lost" or "all"; ``now``: what the reader just made of it. It is kept where the
     site keeps every fold (app.js FOLDKEEP1), and written there at the tap: the page puts its folds back as it remembers
     them with the next frame, which can come before it has heard of the tap, and a fold of this list would not shut. */
  function needOpen(k, now) {
    const id = `#need-${k}|1`, site = typeof _foldMemo !== "undefined" && typeof placeAddr === "function" ? _foldMemo : null;
    if (now !== undefined) NEED.open[k] = now;
    if (site) {
      const at = placeAddr(), as = NEED.open[k];
      if (as === undefined) NEED.open[k] = (site[at] || {})[id];                  // as it was left; nothing touched, nothing written
      else { (site[at] = site[at] || {})[id] = as; Object.values(site).forEach((m) => { if (id in m) m[id] = as; }); }
    }
    return !!NEED.open[k];
  }
  /* NOTHING FLICKERS (a member watches this for hours): a row that says what it said is left alone, and one that changed
     has only the changed words put into it, so its face never loads again, its bar grows from where it stood and its
     number ticks (visuals.js mountLiveTicks). */
  function needMorph(was, now) {
    [...was.attributes].forEach((a) => { if (!now.hasAttribute(a.name)) was.removeAttribute(a.name); });
    [...now.attributes].forEach((a) => { if (was.getAttribute(a.name) !== a.value) was.setAttribute(a.name, a.value); });
    if (now.classList.contains("gr-parlay-face")) return;
    const old = [...was.childNodes], put = [...now.childNodes];
    put.forEach((y, i) => {
      const x = old[i];
      if (!x) was.appendChild(y);
      else if (x.nodeName !== y.nodeName || (x.classList && x.classList[0]) !== (y.classList && y.classList[0])) x.replaceWith(y);
      else if (y.nodeType === 1) needMorph(x, y);
      else if (x.data !== y.data) x.data = y.data;
    });
    old.slice(put.length).forEach((x) => x.remove());
  }
  function needList(ol, bets, kind) {
    const had = ol._rows || new Map(), rows = new Map(), fresh = [];
    bets.forEach((b) => {
      const html = needRow(b, kind, ""), was = had.get(b.key), row = was && was.html === html ? was : { html, li: was && was.li };
      if (row !== was) fresh.push([b, row]);
      rows.set(b.key, row);
    });
    if (fresh.length) {
      const t = document.createElement("template");
      t.innerHTML = fresh.map(([, row]) => row.html).join("");
      [...t.content.children].forEach((li, i) => {
        const [b, row] = fresh[i];
        if (row.li) return needMorph(row.li, li);
        li.querySelector(".gr-parlay-face").innerHTML = needFace(b, kind);
        row.li = li;
      });
    }
    // The clock moves with every answer and the rest of a row seldom does: it is put in by itself (every row open, 199 of
    // them on a processor slowed four times: a new answer 116 ms, 220 with the clocks in the rows' own words).
    bets.forEach((b) => {
      const row = rows.get(b.key), where = needWhere(b, kind);
      if (row.where === where) return;
      const el = row.at || (row.at = row.li.querySelector(".need-game"));
      if (el.firstChild) el.firstChild.data = where; else el.textContent = where;       // no new piece for the page to look over
      row.where = where;
    });
    // Another order, or another bet in it: the rows that stay glide to their new place and a new one comes up in its own
    // (a long list opened whole is put right without it: 199 rows gliding cost a slow phone 130 ms).
    const same = had.size === rows.size && [...had.keys()].every((k, i) => k === bets[i].key);
    const from = same || !ol._rows || rows.size > 2 * NEED_SHOW || (typeof reduceMotion !== "undefined" && reduceMotion) ? null
      : new Map([...had].map(([k, { li }]) => [k, li.getBoundingClientRect()]));
    let at = ol.firstChild;
    rows.forEach(({ li }) => {
      if (at && at !== li && at.nextSibling === li) { at.remove(); at = li; }      // the one before it went, or is further down now
      if (li === at) at = at.nextSibling; else ol.insertBefore(li, at);
    });
    while (at) { const gone = at; at = at.nextSibling; gone.remove(); }
    ol._rows = rows;
    if (from) rows.forEach(({ li }, k) => {
      const was = from.get(k), now = was && li.getBoundingClientRect(), x = was && was.left - now.left, y = was && was.top - now.top;
      if (typeof li.animate !== "function" || (was && Math.abs(x) + Math.abs(y) < 2)) return;
      li.animate(was ? [{ transform: `translate(${x}px, ${y}px)` }, { transform: "none" }] : [{ opacity: 0 }, { opacity: 1 }],
        { duration: 280, easing: "cubic-bezier(.2, .7, .2, 1)" });
    });
    return fresh.map(([, row]) => row.li);
  }
  /* The box as it stands for one count: every part of it put right in place, the folds only while they are open. Both
     folds stand there from the first minute, so the first pick in and the first one missed push nothing down. */
  function needFill(x) {
    const box = NEED.box, at = (k) => box.querySelector(`[data-need="${k}"]`);
    const say = (k, html) => { const el = at(k); if (el._said !== html) { el._said = html; el.innerHTML = html; } };
    say("sum", needWords(x));
    [["alive", x.alive + x.over], ["won", x.won], ["lost", x.lost]].forEach(([k, n]) => { at(k).hidden = !n; at(k).style.setProperty("--n", n); });
    const more = at("all"), n = x.need.length, all = needOpen("all");
    const moved = needList(at("list"), all ? x.need : x.need.slice(0, NEED_SHOW));
    more.hidden = n <= NEED_SHOW;
    say("all", all ? "Show the top six" : `Show all ${n}`);
    more.setAttribute("aria-expanded", String(all));
    ["won", "lost"].forEach((k) => {
      const head = at(`${k}-head`), d = head.parentElement, bets = x[`${k}_bets`];
      say(`${k}-head`, `${k === "won" ? "Already in" : "Missed"}: ${bets.length || "none yet"}${bets.length ? bets.length === 1 ? " pick" : " picks" : ""}`);
      d.classList.toggle("none", !bets.length);
      head.tabIndex = bets.length ? 0 : -1;
      if (needOpen(k) || d.open) moved.push(...needList(at(`${k}-list`), bets, k));
    });
    // Said in the place of the first sentence, which is the longer one: the line comes and goes and moves nothing.
    NEED.old = needOld();
    const old = x.on && NEED.old && typeof tzTime === "function"
      ? `No new numbers since ${escapeHtml(tzTime(new Date(NEED.doc.at > 0 ? 1000 * NEED.doc.at : NEED.doc.came)))}.` : "";
    say("small", `${old || "Counted by our parlays, not by your money."}${x.soon ? ` ${x.soon} more ${
      x.soon === 1 ? "waits for its game" : "wait for their games"} to start.` : ""}${
      x.saved ? " A game you saved for later is left out." : ""}`);
    if (typeof mountLiveTicks === "function") moved.forEach(mountLiveTicks);
  }
  const NEED_BOX = `<div class="section-title">Who we need now <span class="sub">The picks our live parlays still need most</span></div>
    <div class="card need"><p class="need-sum" data-need="sum"></p>
      <p class="need-bar" aria-hidden="true"><i class="alive" data-need="alive"></i><i class="won" data-need="won"></i><i class="lost" data-need="lost"></i></p>
      <ol class="grl-legs need-list" data-need="list"></ol>
      <button type="button" class="more-picks need-all" data-need="all"></button>
      <div class="need-folds">${["won", "lost"].map((k) => `<details class="need-fold ${k}" id="need-${k}"><summary data-need="${k}-head"></summary>
        <ol class="grl-legs need-list" data-need="${k}-list"></ol></details>`).join("")}</div>
      <p class="need-small" data-need="small"></p></div>`;
  /* THE LIST DRAWN, OR PUT RIGHT, IN ITS PLACE UNDER THE SCOREBOARD (#live-report: empty for a member; for anyone else it
     holds the lock card, and this never touches it). NOTHING JUMPS: when the reader is further down the page, the page
     is scrolled by what the list grew or shrank; when they are looking at it, it keeps its height until they are not.
     ``mine``: the reader's own tap, whose change of height is what they asked for. */
  function needPlace() {
    const host = typeof document !== "undefined" && typeof _rl !== "undefined" && document.getElementById("live-report");
    return host && typeof host.getBoundingClientRect === "function" ? host : null;
  }
  function needDraw(doc, mine) {
    const host = doc && !doc.locked && needPlace();
    if (!host) return;
    NEED.doc = doc;
    const next = host.nextElementSibling, from = next && next.getBoundingClientRect().top, past = from < 90;     // under the bar
    const seen = !!NEED.box && !past && NEED.box.getBoundingClientRect().top < window.innerHeight;
    // It comes with the first game and goes with the last: not from under the eyes of someone looking at it.
    const x = needNow(doc, NEED.spoiled), show = x && (x.on || seen);
    if (!show && !NEED.box) return;
    if (NEED.box) NEED.box.style.minHeight = "";
    if (!show) { NEED.box.remove(); NEED.box = null; }
    else {
      if (!NEED.box) {
        NEED.box = document.createElement("section");
        NEED.box.className = "need-box";
        NEED.box.innerHTML = NEED_BOX;
        ["won", "lost"].forEach((k) => { NEED.box.querySelector(`#need-${k}`).open = needOpen(k); });
        NEED.box.addEventListener("click", needTap);
        NEED.box.addEventListener("toggle", needToggle, true);
      }
      if (NEED.box.parentNode !== host) host.replaceChildren(NEED.box);
      if (_rl.html === null) _rl.html = "";                                     // drawn before the page's own first turn here
      needFill(x);
    }
    if (mine || !next) return;
    const by = next.getBoundingClientRect().top - from;
    if (past) { if (by) window.scrollBy(0, by); }
    else if (by < -1 && seen && NEED.box) NEED.box.style.minHeight = `${NEED.box.getBoundingClientRect().height - by}px`;
  }
  function needTap(e) {
    const more = e.target.closest('[data-need="all"]'), head = e.target.closest("summary"), fold = head && head.parentElement;
    if (fold && fold.classList.contains("none")) return e.preventDefault();       // nothing in it yet
    // Filled before it opens, so nobody sees it empty.
    if (fold) { needOpen(fold.id.slice(5), !fold.open); needDraw(NEED.doc, true); }
    if (!more) return;
    needOpen("all", !needOpen("all"));
    needDraw(NEED.doc, true);
    // Closed again from far down: the top of the list, not whatever moved up under the button.
    if (!needOpen("all") && NEED.box.getBoundingClientRect().top < 0) document.getElementById("live-report").scrollIntoView();
  }
  function needToggle(e) {
    const k = e.target.id.slice(5), open = e.target.open;                         // the browser's own doing: a word looked up on the page
    if (needOpen(k) !== open) { needOpen(k, open); needDraw(NEED.doc, true); }
  }
  /* Drawn with the panel under it, in the same frame, then on its own: another league's numbers do not draw the panel
     again (app.js reportLiveDraw), so while the tab is open and in view it looks every few seconds whether a newer
     answer has come, and puts it in once the page is still. It stops with the tab; the next panel starts it. */
  function needSoon(doc, opts) {
    if (opts && opts.spoiled) NEED.spoiled = opts.spoiled;
    if (typeof _rl !== "undefined" && _rl.doc) needCame(_rl.doc);                  // before the tab's own ask can fail
    try { needDraw(doc); } catch (e) { setTimeout(() => { throw e; }, 0); }        // said, and the panel still draws
    if (!(doc && doc.locked) && needPlace() && !NEED.timer) NEED.timer = setTimeout(needLook, NEED_MS);
  }
  function needLook() {
    NEED.timer = 0;
    if (typeof state === "undefined" || state.view !== "live") return;
    NEED.timer = setTimeout(needLook, NEED_MS);
    if (document.hidden || !_rl.doc || _rl.doc.locked) return;
    // An answer read ahead that the tab did not open on is too old for the list too: both wait for the tab's own ask.
    const doc = () => (_rl.ahead ? NEED.doc : _rl.doc);
    if (doc() === NEED.doc && (!NEED.box || NEED.old || !needOld())) return;       // drawn again once, to say how old it is
    const draw = () => { if (state.view === "live") needDraw(doc()); };
    if (typeof whenStill === "function") whenStill("need-now", draw); else draw();
  }
  //: One game's tickets for its live page's picks rail (app.js reportLiveSlot): the page has the score already.
  function liveGame(doc, league, away, home) {
    const g = ((((doc || {}).leagues || []).find((x) => x.league === league) || {}).games || [])
      .find((x) => x.away === away && x.home === home);
    // Before the start the game's page carries its report, parlays and all; the rail follows them from the start.
    if (!g || g.state === "upcoming" || !(g.tickets || []).length) return "";
    return `<div class="pbp-picks-head">Our report parlays<span class="mini">${g.tickets.length}</span></div>
      <div class="grl grl-rail">${lostLast(g.tickets).map(([t, i]) => liveTicketHTML(t, `${league}|${away}@${home}|${t.kind}${i}`)).join("")}</div>`;
  }
  // parlayBet: the Best Parlays page's cards wear the same Bet it button (js/bestparlays.js, 21 November 2026).
  window.QBReport = { html, block, toText, teaser, gameTickets, slipCombine, liveTickets, liveGame, liveLeague, livePanel, liveSgpx,
    parlayBet };
  // …and an SGPX set as Report Picks draws it, only what a book still takes; ``startWatch``: a page's own clock.
  Object.assign(window.QBReport, { sgpxBlocks, startWatch });
  // …what each kind of game does to a game's Most Likely picks (the Most Likely page and the game's own page).
  Object.assign(window.QBReport, { kindsHTML });
  // …and the news on a posted leg, for the pages with cards of their own (Parlays, Simple, Report Picks).
  Object.assign(window.QBReport, { newsRead, gameNews, legNews, legNewsHTML, outWords, newsWatch, outOf, outOfHTML, sharedLegs, newSince });
  // …and how the reader sees a game, above its cards on the Parlays page.
  Object.assign(window.QBReport, { seeButtons, seeChance, seeTag, seeOrder, seeRowHTML, seePut });
  // …and who our parlays in play still need, over the Live tab's panel.
  Object.assign(window.QBReport, { needNow, needWords, needRow });
})();
