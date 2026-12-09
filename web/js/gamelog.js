/* GAME LOGS (js/gamelog.js, loaded the first time one opens).

   Ethan, 2026-11-16, with ESPN's game log for Joe Burrow: "we should have game
   logs for every player too that you can look up and see for each player."
   From any player's page (app.js chartDoor, "Game log"): his season a line a
   game, the newest first: the day (and the week, in football), the opponent and
   where, the result and the score, and the league's own columns grouped the way
   a box score groups them (engine/gamelog, /api/players/gamelog). Then the
   season's totals and per-game averages, and what each column means. A season
   picker where his file holds more than one. In a sheet over the page, as his
   charts are, so the page's own redraw every minute never takes it away. */

const GL_CACHE = new Map();
const GL_SPORT = { nfl: "NFL", cfb: "College Football", nba: "NBA", wnba: "WNBA", cbb: "College Basketball",
  nhl: "NHL", mlb: "MLB" };

async function glFetch(sport, player, season, team) {
  const key = `${sport}|${player}|${season || ""}|${team || ""}`;
  if (GL_CACHE.has(key)) return GL_CACHE.get(key);
  let body = null;
  try {
    const q = new URLSearchParams({ sport, player });
    if (season) q.set("season", String(season));
    // His club: a name two players share is his club's games (step AFF).
    if (team) q.set("team", String(team));
    const r = await fetch(`/api/players/gamelog?${q}`);
    body = r.ok ? await r.json() : null;
  } catch (e) { body = null; }
  if (body && body.player) GL_CACHE.set(key, body);
  return body;
}

//: The rate columns, always to a tenth (7.0, not 7).
const GL_RATES = ["CMP%", "AVG", "RTG", "FG%", "3P%", "FT%", "SV%"];
//: A cell as the column says it: counts whole, rates to a tenth, time on ice as m:ss, a true minus.
function glCell(v, label) {
  if (v == null || v === "") return "—";
  if (typeof v === "string") return v;
  let out;
  if (label === "TOI") {
    const m = Math.floor(v), s = Math.round((v - m) * 60);
    out = `${m}:${String(s === 60 ? 0 : s).padStart(2, "0")}`;
  } else if (label === "MIN") out = String(Math.round(v));
  else out = GL_RATES.includes(label) ? v.toFixed(1) : Number.isInteger(v) ? String(v) : v.toFixed(1);
  return typeof trueMinus === "function" ? trueMinus(out) : out;
}
/* IN THE CLUB'S COLOURS, WITH HIS FACE (LOGLOOK1, 2026-11-16; Ethan: "in the game
   log use team colors and headshots and shit how like espn looks and how the
   colors looks on the live page"). The sheet opens on a band of his club's
   colour toward night, his face and his club's mark large and faint behind him,
   as his page's header does (playerpage.css .plr-hero); the sheet sits on his
   club's wash, as a live game's page sits on its two clubs'; every game carries
   the other club's mark, and the result is a green or red pill. */
//: His club's colour as CSS reads it (a feed may write it without its hash), or "".
function glClubColor(sport, team) {
  const t = (typeof teamsIn === "function" ? teamsIn(sport) || {} : {})[team] || {};
  const raw = String(t.primary || "").trim();
  return /^#?[0-9a-f]{6}$/i.test(raw) ? (raw[0] === "#" ? raw : `#${raw}`) : "";
}
//: A club's mark at a size, where the page can draw one.
function glMark(sport, team, size) {
  return team && sport && typeof teamMarkIn === "function" ? teamMarkIn(sport, team, size) : "";
}
//: The game, held at the left while the stats scroll: the week (football) or the day,
//: and under it the other club's mark, the opponent and where, with the day in football.
function glGame(g, sport, season) {
  const d = g.date ? new Date(`${g.date}T12:00:00`) : null;
  const day = d && !isNaN(d) ? d.toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "";
  const mark = glMark(sport, g.opponent, 16);
  const opp = `${g.home ? "vs" : "@"} ${mark ? `<i class="gl-opp">${mark}</i>` : ""}${escapeHtml(g.opponent || "")}`;
  const round = glRound(sport, season, g.week, true);
  return g.week ? `<b>${round || `Wk ${g.week}`}</b><span>${opp}${day ? ` · ${escapeHtml(day)}` : ""}</span>`
    : `<b>${escapeHtml(day || g.date || "")}</b><span>${opp}</span>`;
}
//: An NFL playoff game by its round, not its week number (nflverse files the 18-week seasons' playoffs, 2021
//: on, as weeks 19 to 22): "Divisional", or "DIV" where a row has room for a tag. "" for any other game.
function glRound(sport, season, week, short) {
  const w = Number(week);
  if (sport !== "nfl" || !(Number(season) >= 2021) || !(w >= 19 && w <= 22)) return "";
  return (short ? { 19: "WC", 20: "DIV", 21: "CONF", 22: "SB" } : { 19: "Wild Card", 20: "Divisional",
    21: "Conference title game", 22: "Super Bowl" })[w];
}
//: The result as a pill, green for a win and red for a loss: "W 35-10".
function glResult(g) {
  if (!g.result) return "";
  const cls = g.result === "W" ? "gl-w" : g.result === "L" ? "gl-l" : "gl-t";
  return `<span class="gl-pill ${cls}">${escapeHtml(g.result)}</span> ${escapeHtml(g.score || "")}`;
}

function glTableHTML(d) {
  const groups = d.groups || [];
  const cols = groups.flatMap((g) => g.cols.map((c) => ({ ...c, id: `${g.key}.${c.key}` })));
  const titled = groups.some((g) => g.title);
  const head = `<thead>${titled ? `<tr class="gl-groups"><th class="gl-fix"></th><th></th>${groups.map((g) =>
      `<th colspan="${g.cols.length}">${escapeHtml(g.title)}</th>`).join("")}</tr>` : ""}
    <tr><th class="gl-fix gl-day">Game</th><th>Result</th>${cols.map((c) =>
      `<th class="num" title="${escapeAttr(c.title)}">${escapeHtml(c.label)}</th>`).join("")}</tr></thead>`;
  const rows = (d.games || []).map((g) => {
    const res = glResult(g);
    const cells = g.dnp ? `<td class="gl-dnp" colspan="${cols.length}">Did not play</td>`
      : g.pending ? `<td class="gl-dnp" colspan="${cols.length}">Box score not in yet</td>`
      : g.no_line ? `<td class="gl-dnp" colspan="${cols.length}">No stats recorded</td>`
      : cols.map((c) => `<td class="num">${escapeHtml(glCell((g.values || {})[c.id], c.label))}</td>`).join("");
    return `<tr><td class="gl-fix gl-day">${glGame(g, d.sport, d.season)}</td><td class="gl-res">${res}</td>${cells}</tr>`;
  }).join("");
  const sumRow = (label, vals) => `<tr class="gl-sum"><td class="gl-fix gl-day">${escapeHtml(label)}</td><td></td>${cols.map((c) =>
    `<td class="num">${escapeHtml(glCell((vals || {})[c.id], c.label))}</td>`).join("")}</tr>`;
  const foot = d.played ? `<tfoot>${sumRow(`Season · ${plural(d.played, "game")}`, d.totals)}${
    sumRow("Per game", d.per_game)}</tfoot>` : "";
  return `<div class="gl-scroll"><table class="agate gl-table">${head}<tbody>${rows}</tbody>${foot}</table></div>`;
}
//: What each column means, each label once.
function glGlossaryHTML(d) {
  const seen = new Map();
  (d.groups || []).forEach((g) => g.cols.forEach((c) => {
    const k = `${c.label}|${c.title}`;
    if (!seen.has(k)) seen.set(k, `<li><b>${escapeHtml(c.label)}</b> ${escapeHtml(c.title)}${
      g.title && (d.groups || []).length > 1 ? ` <span>(${escapeHtml(g.title.toLowerCase())})</span>` : ""}</li>`);
  }));
  return seen.size ? `<div class="gl-gloss"><h4>What the columns mean</h4><ul>${[...seen.values()].join("")}</ul></div>` : "";
}
//: The log: in the sheet, under a band in his club's colours with his face; on his
//: page (``opts.inPage``), under the page's own header, the season and its picker alone.
function glBodyHTML(d, sport, opts) {
  if (!d || !d.player || !(d.games || []).length) {
    return `<p class="gl-empty">No games are on file for this player yet. A game is added once its box score is in.</p>`;
  }
  const o = opts || {};
  const pick = (d.seasons || []).length > 1 ? `<label class="gl-season">Season <select data-gl-season>${d.seasons.map((s) =>
    `<option value="${s}"${s === d.season ? " selected" : ""}>${s}</option>`).join("")}</select></label>` : "";
  const who = [d.team, d.position, GL_SPORT[sport] || String(sport || "").toUpperCase()].filter(Boolean).join(" · ");
  if (o.inPage) {
    return `<div class="gl-head gl-head-in"><h3>Game log <span>${escapeHtml(String(d.season))}</span></h3>${pick}</div>
      ${glTableHTML({ ...d, sport: d.sport || sport })}${glGlossaryHTML(d)}`;
  }
  const color = glClubColor(sport, d.team);
  const face = typeof playerAvatar === "function"
    ? playerAvatar(d.player, d.team, { size: 72, headshot: d.headshot || null,
                                       map: typeof teamsIn === "function" ? teamsIn(sport) : undefined }) : "";
  return `<header class="gl-head gl-band"${color ? ` style="--gl-c:${escapeAttr(color)}"` : ""}>
      ${d.team ? `<span class="gl-band-mark" aria-hidden="true">${glMark(sport, d.team, 150)}</span>` : ""}
      ${face ? `<div class="gl-face">${face}</div>` : ""}
      <div class="gl-who"><h3>${escapeHtml(d.player)} <span>Game log</span></h3>
        <p>${glMark(sport, d.team, 18)}${escapeHtml(who)} · ${escapeHtml(String(d.season))}</p>${pick}</div>
    </header>
    ${glTableHTML({ ...d, sport: d.sport || sport })}${glGlossaryHTML(d)}`;
}
//: The sheet sits on his club's wash, as a live game's page sits on its two clubs'.
function glWash(ov, d, sport) {
  const color = d && d.team ? glClubColor(sport, d.team) : "";
  ov.classList.toggle("gl-club", !!color);
  if (color) ov.style.setProperty("--gl-c", color);
  else ov.style.removeProperty("--gl-c");
}

function glClose() {
  const ov = document.getElementById("gl-overlay");
  if (!ov) return;
  if (ov._let) { ov._let(); ov._let = null; }       // the page back, and the keys to what opened the log
  ov.classList.remove("open", "gl-club");
  ov.style.removeProperty("--gl-c");
  ov.innerHTML = "";
  if (typeof lockScroll === "function") lockScroll(false);
  document.removeEventListener("keydown", glKey);
}
function glKey(e) { if (e.key === "Escape") glClose(); }

async function glOpen(player, sport) {
  if (!player || !sport) return;
  let ov = document.getElementById("gl-overlay");
  if (!ov) {
    ov = document.createElement("div");
    ov.id = "gl-overlay";
    document.body.appendChild(ov);
    ov.addEventListener("click", (e) => {
      if (e.target === ov || (e.target.closest && e.target.closest(".gl-x"))) glClose();
    });
    ov.addEventListener("change", async (e) => {
      const sel = e.target.closest && e.target.closest("[data-gl-season]");
      if (!sel || !ov._gl) return;
      const body = ov.querySelector(".gl-body");
      if (body) body.innerHTML = `<p class="gl-empty">Loading ${escapeHtml(sel.value)}…</p>`;
      const d = await glFetch(ov._gl.sport, ov._gl.player, sel.value);
      if (body && ov._gl) {
        body.innerHTML = glBodyHTML(d, ov._gl.sport);
        glWash(ov, d, ov._gl.sport);
      }
    });
  }
  ov._gl = { player, sport };
  ov.innerHTML = `<div class="gl" role="dialog" aria-modal="true" aria-label="${escapeAttr(`Game log — ${player}`)}">
    <button class="gl-x" type="button" aria-label="Close">×</button>
    <div class="gl-body"><p class="gl-empty">Loading ${escapeHtml(player)}’s game log…</p></div></div>`;
  ov.classList.add("open");
  if (typeof lockScroll === "function") lockScroll(true);
  document.addEventListener("keydown", glKey);
  const x = ov.querySelector(".gl-x");
  /* THE KEYS STAY IN THE LOG (9 December 2026, the audit's keyboard pass: the More sheet, Bet it and a player's peek
     each let Tab walk on into the page under them). While the log is open the page under it is out of the keys'
     reach, and closing hands them back to what opened it (app.js keysHold); a page without that helper still starts
     them on the close button. */
  if (!ov._let && typeof keysHold === "function") ov._let = keysHold(ov, x);
  else if (x) x.focus({ preventScroll: true });
  const d = await glFetch(sport, player);
  const body = ov.querySelector(".gl-body");
  if (body && ov._gl && ov._gl.player === player) {
    body.innerHTML = glBodyHTML(d, sport);
    glWash(ov, d, sport);
  }
}
