/* Qellys Book — the Sim Game: the Sim Games page (#sim) and each game's own simulated game.
   ==========================================================================
   Ethan, 2026-12-01, with a screen recording of another site's simulator:
   "I want too add a feature starting with nfl where users can visually see a
   fully simulated game like this video. We will take the median of the 10000
   games we simulate and display it visually like this with touchdowns and all
   that shit. ... add is so it can be seen on the game report page close too the
   top. And also dive deaper into it and add more features and ideas too it too
   make it better then intended"

   engine/simgame plays each game 10,000 times, snap by snap, anchored to the
   line's points and the board's own projections, and keeps the median game and
   five of its kin (simgame_build.py writes one members' file a game,
   nfl_sim_<date>_<away>_<home>.json, served at /api/board/<name>). This draws
   one of those games: the field in perspective with twenty-two players, every
   run, throw, kick and turnover moving on it, the scoreboard, the play ticker,
   a banner on every score and turnover (the scorer's face, confetti on a
   touchdown), the win probability after each play, and each team's box score
   as it builds. Under it: what the 10,000 games said (who wins, covers, goes
   over, the finals that came up most, the spread of margins), each player's
   range, and every pick the board posts on this game counted across the games
   played — beside the board's own chance, never in place of it.

   LOADED ON FIRST USE (the Sim Games page, app.js renderSim through loadRoom), like
   js/report.js: a page without an NFL game never fetches it. It runs in the
   page's global scope and uses app.js helpers by name where they exist
   (escapeHtml, teamMarkIn, teamsForSport, paidFetch, facePreview, logoUrl), each
   with a plain fallback. */
(function () {
  "use strict";

  // ---- what a recorded play holds (engine/simgame FIELDS) ----------------------------------
  const Q = 0, CLK = 1, CA = 2, POS = 3, DN = 4, DIST = 5, YL = 6, KIND = 7, YDS = 8, A = 9, B = 10, FL = 11,
    SH = 12, SA = 13, WP = 14, T1 = 15, T2 = 16, RT = 17, AIR = 18;
  // A throw's route (engine/simroutes.ROUTES, in its order) as the play's words say it, and its shape: (yards
  // downfield, yards toward the middle) from where the receiver lines up, the last point where the ball meets him.
  const ROUTE_WORDS = ["QUICK OUT", "HITCH", "GO ROUTE", "SCREEN", "DIG", "DEEP OUT", "DRAG", "SLANT", "POST",
    "SWING", "CORNER", "WHEEL", "ANGLE"];
  const ROUTE_PATH = [
    (a) => [[0, 0], [Math.max(a, 3), 0], [Math.max(a, 3), -5]],
    (a) => [[0, 0], [a + 2, 0], [a, 1]],
    (a) => [[0, 0], [a, -1.5]],
    (a) => [[0, 0], [Math.min(a, 0) - 1, 2]],
    (a) => [[0, 0], [a, 0], [a, 9]],
    (a) => [[0, 0], [a, 0], [a, -7]],
    (a) => [[0, 0], [2, 3], [Math.max(a, 3), 15]],
    (a) => [[0, 0], [2, 0], [Math.max(a, 4), 6]],
    (a) => [[0, 0], [Math.min(a * 0.5, 12), 0], [a, 9]],
    (a) => [[0, 0], [0, -4], [Math.max(a, 0), -9]],
    (a) => [[0, 0], [Math.min(a * 0.5, 12), 0], [a, -9]],
    (a) => [[0, 0], [2, -6], [a, -9]],
    (a) => [[0, 0], [3, -3], [Math.max(a, 2), 3]],
  ];
  const routeOf = (r) => (r.length > AIR && r[RT] >= 0 && r[RT] < ROUTE_WORDS.length ? r[RT] : -1);
  const onRoute = (r) => (routeOf(r) >= 0 && !(r[FL] & F.HAIL) ? ` ON A ${ROUTE_WORDS[routeOf(r)]}` : "");
  const RUN = 0, PASS = 1, INC = 2, SACK = 3, INT = 4, PUNT = 5, FG = 6, KO = 7, XP = 8, TWO = 9, KNEEL = 10,
    SPIKE = 11, PEN = 12, TOUT = 13, MARK = 14;
  const F = { TD: 1, FIRST: 2, TURN: 4, FUM: 8, SAFETY: 16, OOB: 32, TB: 64, GOOD: 128, DEF: 256, DOWNS: 512,
    ONSIDE: 1024, HAIL: 2048, RET: 4096, FAIR: 8192, SCR: 16384 };
  const M_TWO_MIN = 1, M_QUARTER = 2, M_HALF = 3, M_OT = 4, M_FINAL = 5;
  // engine/simgame.PEN_KINDS' names, in its order; a foul by the offence moves the ball back (its yards below zero)
  const PEN_NAMES = ["False start", "Offensive holding", "Defensive offside", "Pass interference", "Defensive holding",
    "Delay of game", "Illegal formation", "Personal foul", "Roughing the passer", "Personal foul"];
  // EACH KIND'S OWN AVERAGE (engine/simgame.kind_average, 2026-12-03; Ethan: "If we should be using the average outcome of
  // each of theses sims for each one or just 1 of 10,000"): a game to watch is one game, the middle of its own kind;
  // beside it, the average of that kind's games: the score, and the lines that moved most from every game's (in the
  // typical game, the lines the board prices), each with the book's line where the board has one.
  const AVG_STATS = { pass_yds: "pass yds", rush_yds: "rush yds", rec_yds: "rec yds", receptions: "catches" };
  const AVG_PROP = {};
  const avgKey = (n) => String(n || "").toLowerCase().replace(/[^a-z]/g, "");
  const kindCount = (sim, kind) => {
    const trials = Number(sim.trials || 10000).toLocaleString();
    const a = ((sim.replays || {})[kind] || {}).avg;
    return kind === "typical" ? `OUR FINAL, FROM ${trials} SIMS`
      : a && a.n ? `${Number(a.n).toLocaleString()} OF ${trials} SIMS` : `ONE OF ${trials} SIMS`;
  };
  function kindAvgHTML(sim, kind) {
    const g = (sim.replays || {})[kind] || {}, a = g.avg;
    if (!a || !a.n) return "";
    const fix = (v) => (Math.round(Number(v) * 10) / 10).toFixed(1);
    const players = new Map((sim.players || []).map((p) => [String(p.i), p]));
    const lines = new Map();
    for (const pr of sim.props || []) {
      const k = `${avgKey(pr.player)}|${pr.market}`;
      if (pr.line != null && !lines.has(k)) lines.set(k, pr.line);
    }
    const rows = [];
    for (const [i, ls] of Object.entries(a.lines || {})) {
      const p = players.get(i);
      if (!p) continue;
      for (const [s, v] of Object.entries(ls)) {
        const all = ((p.lines || {})[s] || {}).mean;
        if (all == null || !AVG_STATS[s]) continue;
        rows.push({ p, s, v: Number(v), all: Number(all), line: lines.get(`${avgKey(p.name)}|${AVG_PROP[s] || s}`) });
      }
    }
    const typical = kind === "typical";
    const pick = typical
      ? rows.filter((r) => r.line != null).sort((x, y) => y.all - x.all).slice(0, 3)
      : rows.filter((r) => Math.abs(r.v - r.all) >= Math.max(0.5, 0.08 * r.all))
        .sort((x, y) => Math.abs(y.v - y.all) / Math.max(1, y.all) - Math.abs(x.v - x.all) / Math.max(1, x.all)).slice(0, 3);
    const who = (r) => {
      const bits = [];
      if (!typical) bits.push(`${fix(r.all)} in all`);
      if (r.line != null) bits.push(`line ${r.line}`);
      return `${esc(String(r.p.name || "").split(" ").slice(-1)[0])} <b>${fix(r.v)}</b> ${AVG_STATS[r.s]}${bits.length ? ` (${bits.join(", ")})` : ""}`;
    };
    const n = Number(a.n).toLocaleString();
    const shown = typical ? "The game shown ends on our final."
      : g.cut != null ? "The game shown is the likeliest of them, at a score books list."
        : "The game shown is the one nearest their middle.";
    return `<div class="sg-avg"><span>${typical ? `On average across all ${n}` : `On average in these ${n}`}: <b>${esc(sim.away)} ${
      fix(a.away)}, ${esc(sim.home)} ${fix(a.home)}</b>${pick.length ? ` · ${pick.map(who).join(" · ")}` : ""}.</span> <small>${shown}</small></div>`;
  }
  const KINDS = [
    ["typical", "Typical game"], ["upset", "Upset"], ["thriller", "Nail-biter"], ["shootout", "Shootout"],
    ["defense", "Defensive battle"], ["blowout", "Blowout"]];
  const MARKET = { pass_yds: "Pass Yds", pass_att: "Pass Att", pass_cmp: "Completions", pass_td: "Pass TDs",
    pass_int: "Interceptions", receptions: "Receptions", rec_yds: "Rec Yds", rush_att: "Carries",
    rush_yds: "Rush Yds", rush_rec_yds: "Rush + Rec Yds", pass_rush_yds: "Pass + Rush Yds", anytime_td: "Anytime TD" };
  const SPEEDS = [1, 2, 4, 8];

  // ---- small helpers -----------------------------------------------------------------------
  const esc = (v) => (typeof escapeHtml === "function" ? escapeHtml(String(v == null ? "" : v))
    : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]));
  const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = (t) => { t = clamp(t, 0, 1); return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; };
  const seg = (p, a, b) => clamp((p - a) / (b - a), 0, 1);
  // The point a fraction ``t`` of the way along a path of [x, y] points, by its length.
  const along = (pts, t) => {
    const len = [0];
    for (let n = 1; n < pts.length; n++) len.push(len[n - 1] + Math.hypot(pts[n][0] - pts[n - 1][0], pts[n][1] - pts[n - 1][1]));
    const want = clamp(t, 0, 1) * len[len.length - 1];
    for (let n = 1; n < pts.length; n++) {
      if (want <= len[n] || n === pts.length - 1) {
        const u = len[n] > len[n - 1] ? (want - len[n - 1]) / (len[n] - len[n - 1]) : 1;
        return [lerp(pts[n - 1][0], pts[n][0], clamp(u, 0, 1)), lerp(pts[n - 1][1], pts[n][1], clamp(u, 0, 1))];
      }
    }
    return pts[0];
  };
  const pct = (x, d = 0) => `${(100 * (Number(x) || 0)).toFixed(d)}%`;
  /* THE ONE TYPICAL SCORE (7 December; Ethan: "the typical score we say we recommended is different from the typical
     score the sim produces"): the typical game's own final, on the list's card, the game's page and the record alike;
     each side's median, which no one game need score, only for a file played before its typical game was kept. */
  const typOf = (sim) => {
    const t = ((sim && sim.replays) || {}).typical || {}, m = (sim && sim.median) || {};
    return t.away != null && t.home != null ? [t.away, t.home] : [m.away, m.home];
  };
  const ord = (n) => ["", "1ST", "2ND", "3RD", "4TH"][n] || `${n}TH`;
  const clockText = (s) => { s = Math.max(0, Math.round(s)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  /* THE LEAGUE ON SHOW (2026-12-02: college football's Sim Game beside the NFL's). Set by mount and renderSim; one
     viewer plays at a time. College's overtime has no clock and counts its periods (OT, 2OT, ...), and its box score
     counts a sack as the passer's carry (engine/simgame.rules). */
  let LG = "nfl";
  const setLeague = (l) => { LG = ["cfb", "nhl", "nba", "cbb", "ufc", "mlb", "wnba"].includes(l) ? l : "nfl"; };
  const qText = (q) => (q >= 5 ? (LG === "cfb" && q > 5 ? `${q - 4}OT` : "OT") : `Q${q}`);
  const clockOf = (r, s) => (LG === "cfb" && r[Q] >= 5 ? "" : clockText(s));
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  function short(name) {
    const parts = String(name || "").trim().split(/\s+/);
    if (parts.length < 2) return String(name || "").toUpperCase();
    return `${parts[0][0]}.${parts.slice(1).join(" ").toUpperCase()}`;
  }
  function last(name) {
    const parts = String(name || "").trim().split(/\s+/).filter((w) => !/^(jr\.?|sr\.?|ii|iii|iv|v)$/i.test(w));
    return (parts[parts.length - 1] || "").toUpperCase();
  }
  function teamInfo(code) {
    const t = (typeof teamsForSport === "function" ? teamsForSport(LG) : {})[code] || {};
    // a college school carries its first colour and an alternate (the board's teams), no third
    return { code, nick: t.nick || t.school || code, name: t.name || code, primary: t.primary || "#5a6b7d",
      secondary: t.secondary || t.alt || "#202020", tertiary: t.tertiary || "#cccccc" };
  }
  function mark(code, size) {
    return typeof teamMarkIn === "function" ? teamMarkIn(LG, code, size) : `<b class="sg-code">${esc(code)}</b>`;
  }
  function rgb(hex) {
    const m = /^#?([0-9a-f]{6})$/i.exec(String(hex || ""));
    if (!m) return [90, 107, 125];
    const v = parseInt(m[1], 16);
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
  }
  const dist3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const luma = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
  /* THE CLUBS' COLOURS, two ways. `brandColours`: each club as its own badge — the scoreboard, the
     banner, the box score and the end zones — the away side stepping to its second (or third) colour when
     the two firsts are near each other, and a colour too dark for the field lifted. `sideColours`: the
     jerseys the players wear on the field, where the two sides must never look alike. Of each club's three
     colours (its first preferred, the home side's most), and a white road jersey for the away side, the
     pair furthest apart whose colours both stand off the turf; a colour near black is lifted a little
     first, so the choice is made on what is drawn. Two navy clubs (the Cowboys at the Seahawks) used to
     take the field in silver and a lifted slate, grey beside grey. */
  function brandColours(away, home) {
    let a = away.primary, h = home.primary;
    if (dist3(rgb(a), rgb(h)) < 110) {
      const alt = [away.secondary, away.tertiary].find((c) => dist3(rgb(c), rgb(h)) >= 110 && luma(rgb(c)) > 40);
      if (alt) a = alt;
    }
    const lift = (c) => (luma(rgb(c)) < 38 ? mix(c, "#ffffff", 0.35) : c);
    return [lift(a), lift(h)];
  }
  const GRASS = [[52, 135, 61], [43, 113, 51], [45, 120, 53]];
  const ROAD_WHITE = "#f2f4f3";
  function sideColours(away, home) {
    const options = (t, road) => {
      const out = [];
      [t.primary, t.secondary, t.tertiary].forEach((c, rank) => {
        if (!/^#?[0-9a-f]{6}$/i.test(String(c || ""))) return;
        const v = luma(rgb(c)) < 30 ? mix(c, "#ffffff", 0.22) : c;
        if (!out.some((o) => dist3(rgbOf(o.c), rgbOf(v)) < 20)) out.push({ c: v, rank });
      });
      if (!out.length) out.push({ c: "#5a6b7d", rank: 0 });
      if (road) out.push({ c: ROAD_WHITE, rank: 3 });
      return out;
    };
    const reads = (c) => Math.min(...GRASS.map((g) => dist3(rgbOf(c), g)));
    let best = null;
    for (const x of options(away, true)) {
      for (const y of options(home, false)) {
        const s = Math.min(dist3(rgbOf(x.c), rgbOf(y.c)), 220) + 0.4 * Math.min(reads(x.c), 140)
          + 0.4 * Math.min(reads(y.c), 140) - 25 * x.rank - 40 * y.rank;
        if (!best || s > best.s) best = { s, a: x.c, h: y.c };
      }
    }
    return [best.a, best.h];
  }
  //: A jersey light enough that its number is written dark (the white road jersey, a silver one).
  const lightKit = (c) => luma(rgbOf(c)) > 170;
  //: A colour as [r, g, b], from "#rrggbb" or from what mix() writes.
  function rgbOf(c) {
    const m = /^rgb\((\d+),\s*(\d+),\s*(\d+)\)$/.exec(String(c || ""));
    return m ? [+m[1], +m[2], +m[3]] : rgb(c);
  }
  function mix(c1, c2, t) {
    const a = rgb(c1), b = rgb(c2);
    return `rgb(${Math.round(lerp(a[0], b[0], t))},${Math.round(lerp(a[1], b[1], t))},${Math.round(lerp(a[2], b[2], t))})`;
  }
  function seeded(n) {
    let s = (n * 2654435761) >>> 0;
    return () => { s = (s ^ (s << 13)) >>> 0; s = (s ^ (s >>> 17)) >>> 0; s = (s ^ (s << 5)) >>> 0; return s / 4294967296; };
  }

  // ---- the file ------------------------------------------------------------------------------
  function fileFor(g) {
    const date = String(g.date || "").replace(/[^0-9-]/g, "").slice(0, 10);
    // a bout: its two men, sixteen letters each, the red corner first (engine/simfightboard.file_name)
    if (LG === "ufc") {
      const man = (n) => String(n || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase().slice(0, 16);
      return `ufc_sim_${date}_${man(g.away)}_${man(g.home)}.json`;
    }
    const code = (c) => String(c || "").replace(/[^A-Za-z0-9]/g, "").slice(0, 6).toUpperCase();
    // a doubleheader's later game has its own file (engine/simgameboard.file_name)
    const leg = Number(g.game_number || 1);
    return `${LG}_sim_${date}_${code(g.away)}_${code(g.home)}${leg > 1 && leg < 10 ? `_G${leg}` : ""}.json`;
  }
  const CACHE = new Map(), ASKED = new Map();
  // the viewer and the parlay builder ask for the same file at once: one fetch answers both
  function loadSim(name) {
    const hit = CACHE.get(name);
    if (hit && Date.now() - hit.at < 10 * 60 * 1000) return Promise.resolve(hit.doc);
    if (!ASKED.has(name)) ASKED.set(name, fetchSim(name).finally(() => ASKED.delete(name)));
    return ASKED.get(name);
  }
  async function fetchSim(name) {
    let res;
    try {
      res = typeof paidFetch === "function" ? await paidFetch(name) : await fetch(`/api/board/${name}`);
    } catch (e) { return { error: "net" }; }
    if (!res || !res.ok) return { error: res && (res.status === 401 || res.status === 402) ? "locked" : "missing" };
    try {
      const doc = await res.json();
      if (!doc || !doc.replays) return { error: doc && doc.locked ? "locked" : "missing" };
      CACHE.set(name, { at: Date.now(), doc });
      return doc;
    } catch (e) { return { error: "missing" }; }
  }

  // ---- the play's words ------------------------------------------------------------------------
  function words(sim, r, nxt) {
    const ro = sim.roster || [];
    const nm = (i) => (i >= 0 && ro[i] ? short(ro[i][0]) : "");
    const codes = [sim.away, sim.home];
    const team = codes[r[POS]], other = codes[1 - r[POS]];
    const fl = r[FL];
    const k = r[KIND], y = r[YDS];
    const yards = (v) => (v === 0 ? "NO GAIN" : `${v}`);
    // who made the stop, as a box score writes it: "(GARDNER)", "(GARDNER, WILLIAMS)" when two shared it
    const has = (f) => r.length > f && r[f] >= 0;
    const by = () => (has(T1) ? ` (${nm(r[T1])}${has(T2) ? `, ${nm(r[T2])}` : ""})` : "");
    const tail = (s) => s + (fl & F.TD && !(fl & F.DEF) ? " — TOUCHDOWN" : "")
      + (fl & F.SAFETY ? " — SAFETY" : "")
      + (fl & F.FUM && fl & F.TURN ? ` — FUMBLE, ${other} BALL` : "")
      + (fl & F.DOWNS ? " — TURNOVER ON DOWNS" : "")
      + (fl & F.FIRST && !(fl & F.TD) && k !== PEN ? " — FIRST DOWN" : "");
    if (k === RUN) {
      const who = nm(r[A]);
      if (fl & F.SCR) return { tag: "RUN", tone: "run", text: tail(`${who} SCRAMBLES FOR ${yards(y)}${by()}`) };
      return { tag: fl & F.TD ? "SCORE" : "RUN", tone: fl & F.TD ? "score" : "run",
        text: tail(fl & F.TD ? `${who} ${y}-YD TD RUN` : `${who} RUSH FOR ${yards(y)}${by()}`) };
    }
    if (k === PASS) {
      if (fl & F.TD) return { tag: "SCORE", tone: "score", text: `${nm(r[A])} ${y}-YD TD PASS TO ${nm(r[B])}${onRoute(r)}${fl & F.HAIL ? " — HAIL MARY!" : ""}` };
      return { tag: "PASS", tone: "pass", text: tail(`${nm(r[A])} PASS TO ${nm(r[B])}${onRoute(r)} FOR ${yards(y)}${by()}`) };
    }
    if (k === INC) {
      const pd = has(T1) ? ` — BROKEN UP BY ${nm(r[T1])}` : "";
      return { tag: "INCOMPLETE", tone: "dim", text: tail(`${nm(r[A])} PASS INCOMPLETE${r[B] >= 0 ? ` TO ${nm(r[B])}${onRoute(r)}` : ""}${pd}${fl & F.HAIL ? " (HAIL MARY)" : ""}`) };
    }
    if (k === SACK) {
      return { tag: fl & F.SAFETY ? "SCORE" : "SACK", tone: fl & F.SAFETY ? "score" : "bad",
        text: tail(`${nm(r[A])} SACKED${has(T1) ? ` BY ${nm(r[T1])}` : ""} FOR ${y}`) };
    }
    if (k === INT) {
      return { tag: "TURNOVER", tone: "bad", text: `${nm(r[A])} PASS INTERCEPTED${has(T1) ? ` BY ${nm(r[T1])}` : ""}${r[B] >= 0 ? ` (INTENDED FOR ${nm(r[B])}${onRoute(r)})` : ""}`
        + (fl & F.TD ? ` — RETURNED FOR A ${other} TOUCHDOWN` : `, ${other} BALL`) };
    }
    if (k === PUNT) {
      const how = fl & F.TD ? ` — RETURNED FOR A ${other} TOUCHDOWN` : fl & F.TB ? " — TOUCHBACK" : fl & F.FAIR ? " — FAIR CATCH" : ` — RETURNED${by()}`;
      return { tag: fl & F.TD ? "SCORE" : "PUNT", tone: fl & F.TD ? "score" : "kick", text: `${team} PUNTS ${y} YDS${how}` };
    }
    if (k === FG) return { tag: fl & F.GOOD ? "SCORE" : "KICK", tone: fl & F.GOOD ? "score" : "bad",
      text: `${nm(r[A])} ${y}-YD FIELD GOAL ${fl & F.GOOD ? "IS GOOD" : "IS NO GOOD"}` };
    if (k === KO) {
      if (fl & F.ONSIDE) {
        const kept = nxt && nxt[POS] === r[POS];
        return { tag: "KICK", tone: kept ? "score" : "kick", text: `${team} ONSIDE KICK — ${kept ? `RECOVERED BY ${team}!` : `${other} RECOVERS`}` };
      }
      if (fl & F.TD) return { tag: "SCORE", tone: "score", text: `KICKOFF RETURNED FOR A ${other} TOUCHDOWN!` };
      if (fl & F.TB) return { tag: "KICK", tone: "kick", text: `${nm(r[A]) || team} KICKS OFF — TOUCHBACK` };
      const spot = nxt ? nxt[YL] : 25;
      return { tag: "KICK", tone: "kick", text: `${nm(r[A]) || team} KICKS OFF — RETURNED TO THE ${other} ${spot}${by()}` };
    }
    if (k === XP) return { tag: "SCORE", tone: fl & F.GOOD ? "score" : "bad", text: `${nm(r[A])} EXTRA POINT ${fl & F.GOOD ? "IS GOOD" : "IS NO GOOD"}` };
    if (k === TWO) return { tag: "SCORE", tone: fl & F.GOOD ? "score" : "bad", text: `${team} TWO-POINT TRY ${fl & F.GOOD ? "IS GOOD" : "FAILS"}` };
    if (k === KNEEL) return { tag: "RUN", tone: "dim", text: `${nm(r[A])} KNEELS` };
    if (k === SPIKE) return { tag: "PASS", tone: "dim", text: `${nm(r[A])} SPIKES IT TO STOP THE CLOCK` };
    if (k === PEN) {
      const off = y < 0;
      return { tag: "PENALTY", tone: "flag", text: `FLAG: ${PEN_NAMES[r[B]] || "Penalty"}`.toUpperCase()
        + ` ON ${off ? team : other}, ${Math.abs(y)} YARD${Math.abs(y) === 1 ? "" : "S"}${fl & F.FIRST ? " — FIRST DOWN" : ""}` };
    }
    if (k === TOUT) return { tag: "TIMEOUT", tone: "dim", text: `TIMEOUT ${codes[r[POS]]} (${y} LEFT)` };
    if (k === MARK) {
      const t = { [M_TWO_MIN]: "TWO-MINUTE WARNING", [M_QUARTER]: `END OF ${qText(r[Q])}`, [M_HALF]: "HALFTIME",
        [M_OT]: r[Q] >= 5 ? `${qText(r[Q])}${r[Q] >= 7 ? " — A TRY FOR TWO EACH" : " — EACH SIDE FROM THE 25"}`
        : "END OF REGULATION — OVERTIME", [M_FINAL]: "FINAL" }[y] || "";
      return { tag: y === M_FINAL ? "FINAL" : "CLOCK", tone: "dim", text: y === M_FINAL ? `FINAL: ${sim.away} ${r[SA]}, ${sim.home} ${r[SH]}` : t };
    }
    return { tag: "PLAY", tone: "dim", text: "" };
  }

  /* The banner a play earns, or null. */
  function banner(sim, r, nxt) {
    const fl = r[FL], k = r[KIND];
    const codes = [sim.away, sim.home];
    const w = words(sim, r, nxt);
    const scorer = fl & F.DEF ? 1 - r[POS] : r[POS];
    if (fl & F.TD) {
      const who = k === PASS ? r[B] : k === RUN ? r[A] : -1;
      return { title: "TOUCHDOWN", side: scorer, sub: w.text, face: who, confetti: true, big: true };
    }
    if (fl & F.SAFETY) return { title: "SAFETY", side: 1 - r[POS], sub: w.text, big: true };
    if (k === FG) return { title: fl & F.GOOD ? "FIELD GOAL" : "NO GOOD", side: r[POS], sub: w.text, face: r[A], good: !!(fl & F.GOOD) };
    if (k === INT) return { title: "INTERCEPTION", side: 1 - r[POS], sub: w.text, bad: true };
    if (fl & F.FUM && fl & F.TURN) return { title: "FUMBLE", side: 1 - r[POS], sub: w.text, bad: true };
    if (fl & F.DOWNS) return { title: "TURNOVER ON DOWNS", side: 1 - r[POS], sub: w.text, bad: true };
    if (k === KO && fl & F.ONSIDE && nxt && nxt[POS] === r[POS]) return { title: "ONSIDE KICK!", side: r[POS], sub: w.text };
    if (k === TWO && fl & F.GOOD) return { title: "TWO-POINT TRY GOOD", side: r[POS], sub: w.text };
    if (k === SACK) return { title: "SACK", side: 1 - r[POS], sub: w.text, small: true };
    if ((k === PASS || k === RUN) && r[YDS] >= 25) return { title: "BIG PLAY", side: r[POS], sub: w.text, face: k === PASS ? r[B] : r[A], small: true };
    if (k === MARK && r[YDS] === M_HALF) return { title: "HALFTIME", side: -1, sub: `${codes[0]} ${r[SA]} · ${codes[1]} ${r[SH]}`, small: true };
    if (k === MARK && r[YDS] === M_OT) return r[Q] >= 5
      ? { title: qText(r[Q]), side: -1, sub: `Still tied ${r[SH]}–${r[SA]}`, small: true }
      : { title: "OVERTIME", side: -1, sub: `Tied ${r[SH]}–${r[SA]} after four quarters`, small: true };
    return null;
  }

  // ---- the box score, built play by play (the same counting as engine/simgame.play) ---------
  const BOX0 = { pa: 0, pc: 0, py: 0, ptd: 0, pint: 0, ra: 0, ry: 0, rtd: 0, tg: 0, rec: 0, recy: 0, rectd: 0, fgm: 0,
    fga: 0, xpm: 0, xpa: 0, sk: 0, sky: 0, rl: null, recl: null, fgl: 0,
    solo: 0, ast: 0, dsk: 0, tfl: 0, pd: 0, qbh: 0, dint: 0, ff: 0, dtd: 0 };
  function boxThrough(plays, upto) {
    const box = new Map();
    const row = (i) => { if (!box.has(i)) box.set(i, Object.assign({}, BOX0)); return box.get(i); };
    const has = (r, f) => r.length > f && r[f] >= 0;
    for (let j = 0; j <= upto && j < plays.length; j++) {
      const r = plays[j], k = r[KIND], fl = r[FL], y = r[YDS];
      // a touchdown the offense scored: never one the defense ran back after a fumble (F.DEF)
      const own = fl & F.TD && !(fl & F.DEF);
      if (k === RUN) { const s = row(r[A]); s.ra++; s.ry += y; s.rl = s.rl == null ? y : Math.max(s.rl, y); if (own) s.rtd++; }
      else if (k === PASS) {
        const q = row(r[A]); q.pa++; q.pc++; q.py += y; if (own) q.ptd++;
        const t = row(r[B]); t.tg++; t.rec++; t.recy += y; t.recl = t.recl == null ? y : Math.max(t.recl, y);
        if (own) t.rectd++;
      } else if (k === INC) { row(r[A]).pa++; if (r[B] >= 0) row(r[B]).tg++; }
      else if (k === INT) { const q = row(r[A]); q.pa++; q.pint++; if (r[B] >= 0) row(r[B]).tg++; }
      else if (k === SACK) {
        const q = row(r[A]); q.sk++; q.sky -= y;
        if (LG === "cfb") { q.ra++; q.ry += y; }                 // a college box counts it as his carry
      }
      else if (k === KNEEL) { const s = row(r[A]); s.ra++; s.ry -= 1; }
      else if (k === SPIKE) row(r[A]).pa++;
      else if (k === FG) { const s = row(r[A]); s.fga++; if (fl & F.GOOD) { s.fgm++; s.fgl = Math.max(s.fgl, y); } }
      else if (k === XP) { const s = row(r[A]); s.xpa++; if (fl & F.GOOD) s.xpm++; }
      // the defence (a replay's own credits: engine/simgame.credit_defense)
      if (!has(r, T1) && !has(r, T2)) continue;
      if ((k === RUN || k === PASS) && has(r, T1)) {
        if (has(r, T2)) { row(r[T1]).ast++; row(r[T2]).ast++; } else row(r[T1]).solo++;
        if (k === RUN && y < 0) row(r[T1]).tfl++;
        if (fl & F.FUM) row(r[T1]).ff++;
      } else if ((k === KO || k === PUNT) && has(r, T1)) {
        // the kick cover's stop on a return
        if (has(r, T2)) { row(r[T1]).ast++; row(r[T2]).ast++; } else row(r[T1]).solo++;
      } else if (k === SACK && has(r, T1)) {
        const d = row(r[T1]); d.dsk++; d.solo++; d.tfl++; d.qbh++; if (fl & F.FUM) d.ff++;
      } else if (k === INT && has(r, T1)) { const d = row(r[T1]); d.dint++; if (fl & F.DEF) d.dtd++; }
      else if (k === INC) { if (has(r, T1)) row(r[T1]).pd++; if (has(r, T2)) row(r[T2]).qbh++; }
    }
    return box;
  }

  /* THE GAME IN BRIEF (2026-12-02): the game shown, told the way a game story is written: the final, the score that put
     the winner ahead for good (and the hole it climbed out of, and how often the lead changed hands), and the game's
     leaders off its own box score. It gives the ending away, so it sits closed under the field until it is opened.
     One game of the 10,000 (the median, or the kind picked), never a forecast of its own. */
  const ORDINAL = ["first", "second", "third", "fourth"];
  const SMALL_N = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const nWord = (n, one, many) => `${n >= 0 && n < 10 ? SMALL_N[n] : n} ${n === 1 ? one : many || `${one}s`}`;
  // the same, with "a" or "an" for one ("a touchdown", "an interception")
  const nA = (n, one, many) => (n === 1 ? `${/^[aeiou]/.test(one) ? "an" : "a"} ${one}` : nWord(n, one, many));
  function scoreWords(sim, r) {
    const ro = sim.roster || [];
    const full = (i) => (i >= 0 && ro[i] ? String(ro[i][0]) : "");
    const k = r[KIND], fl = r[FL], y = Math.abs(Number(r[YDS]) || 0);
    const has = (f) => r.length > f && r[f] >= 0;
    if (fl & F.SAFETY) return "a safety";
    if (fl & F.TD && !(fl & F.DEF) && k === RUN) return `${full(r[A])}’s ${y}-yard touchdown run`;
    if (fl & F.TD && !(fl & F.DEF) && k === PASS) return `${full(r[A])}’s ${y}-yard touchdown pass to ${full(r[B])}`;
    if (k === FG && fl & F.GOOD) return `${full(r[A])}’s ${y}-yard field goal`;
    if (fl & F.TD) {
      if (k === INT) return `${has(T1) ? `${full(r[T1])}’s` : "an"} interception return for a touchdown`;
      if (k === KO) return "a kickoff return for a touchdown";
      if (k === PUNT) return "a punt return for a touchdown";
      return "a fumble return for a touchdown";
    }
    if (k === TWO && fl & F.GOOD) return "a two-point conversion";
    if (k === XP && fl & F.GOOD) return "the extra point";
    return "a score";
  }
  function recapOf(sim, game) {
    const plays = (game && game.plays) || [];
    const fa = Number(game && game.away), fh = Number(game && game.home);
    if (!plays.length || !Number.isFinite(fa) || !Number.isFinite(fh)) return "";
    const codes = [sim.away, sim.home], ro = sim.roster || [];
    const ot = !!game.ot;
    const out = [];
    if (fa === fh) {
      out.push(`${esc(codes[0])} and ${esc(codes[1])} played to a ${fa}–${fh} tie${ot ? " through overtime" : ""}.`);
    } else {
      const w = fh > fa ? 1 : 0;
      // the lead through the game, the winner's side of it: the deepest hole, how often the lead changed hands, and
      // the score that put it ahead for good
      let pa = 0, ph = 0, prev = 0, worst = 0, took = -1, swaps = 0, sign = 0, first = -1;
      plays.forEach((r, j) => {
        const sa = Number(r[SA]), sh = Number(r[SH]);
        if (!Number.isFinite(sa) || !Number.isFinite(sh) || (sa === pa && sh === ph)) return;
        if (first < 0) first = j;
        const m = w === 1 ? sh - sa : sa - sh;
        if (m > 0 && prev <= 0) took = j;
        const s = Math.sign(m);
        if (s && sign && s !== sign) swaps++;
        if (s) sign = s;
        worst = Math.min(worst, m);
        prev = m; pa = sa; ph = sh;
      });
      out.push(`${esc(codes[w])} beat ${esc(codes[1 - w])} ${Math.max(fa, fh)}–${Math.min(fa, fh)}${ot ? " in overtime" : ""}.`);
      if (took >= 0) {
        const r = plays[took];
        const when = r[Q] >= 5 ? "in overtime" : r[Q] === 4 && Number(r[CA]) <= 0 ? "as time ran out"
          : `with ${clockText(r[CA])} left in the ${ORDINAL[r[Q] - 1]} quarter`;
        const how = esc(scoreWords(sim, r));
        out.push(took === first ? `${esc(codes[w])} scored first, on ${how} ${when}, and never gave up the lead.`
          : `${esc(codes[w])} ${worst <= -8 ? `came back from ${-worst} points down and ` : ""}went ahead for good on ${how} ${
            when}${swaps >= 2 ? `, after the lead had changed hands ${swaps === 2 ? "twice" : nWord(swaps, "time")}` : ""}.`);
      }
    }
    // the leaders, off the game's own box score
    const box = boxThrough(plays, plays.length - 1);
    const top = (stat, ok) => {
      let best = null;
      box.forEach((s, i) => { if (ro[i] && ok(s) && (!best || s[stat] > best[1][stat])) best = [i, s]; });
      return best;
    };
    const who = (i) => `${esc(ro[i][0])} (${esc(codes[ro[i][1]] || "")})`;
    const lead = [];
    const qb = top("py", (s) => s.pa >= 10);
    if (qb) {
      const s = qb[1];
      lead.push(`${who(qb[0])} threw for ${s.py} yards${s.ptd ? ` and ${nA(s.ptd, "touchdown")}` : ""}${
        s.pint ? `, with ${nA(s.pint, "interception")}` : ""}`);
    }
    const rb = top("ry", (s) => s.ra >= 5);
    if (rb) lead.push(`${who(rb[0])} ran for ${rb[1].ry} yards${rb[1].rtd ? ` and ${nA(rb[1].rtd, "score")}` : ""}`);
    const wr = top("recy", (s) => s.rec >= 2);
    if (wr) {
      lead.push(`${who(wr[0])} caught ${wr[1].rec} for ${wr[1].recy} yards${
        wr[1].rectd ? ` and ${nA(wr[1].rectd, "touchdown")}` : ""}`);
    }
    const pass = top("dsk", (s) => s.dsk >= 2), pick = top("dint", (s) => s.dint >= 2);
    if (pass) lead.push(`${who(pass[0])} had ${nWord(pass[1].dsk, "sack")}`);
    if (pick) lead.push(`${who(pick[0])} picked off ${nWord(pick[1].dint, "pass", "passes")}`);
    if (lead.length) out.push(`${lead.join("; ")}.`);
    return `<p>${out.join(" ")}</p>`;
  }

  // ---- the field ------------------------------------------------------------------------------
  /* Drawn as the live play-by-play field is drawn (detail.js gpField3dSVG): a pinhole camera
     behind the near sideline, and every bit of paint laid on the grass through the camera's slope
     at its spot, so the clubs' names sit inside their end zones and the posts stand at their real
     size. This camera sits higher than the live field's, so the whole field fills a taller box. A
     play's Y runs from the far sideline (0) to the near one; the camera's y runs from the near. */
  const FIELD_W = 53.33;
  const homeRight = (q) => q === 1 || q === 3 || q >= 5;
  const attackRight = (q, pos) => (pos === 1) === homeRight(q);
  const absX = (q, pos, yl) => (attackRight(q, pos) ? yl : 100 - yl);
  //: The posts (the live field's GP3_POST): the base two yards behind the end line, the crossbar
  //: ten feet up over it, 18½ feet wide, the uprights 35 feet above the bar.
  const POST = { back: 2, bar: 10 / 3, half: 18.5 / 6, up: 35 / 3, pad: 2.2 };
  //: Yards behind the near sideline and up: for a wide box (a desktop) and a tall one (a phone).
  const CAMS = { wide: { back: 130, up: 160 }, tall: { back: 100, up: 200 } };
  /* FOLLOW THE BALL. On a phone the whole field is about three pixels a yard and the players are specks, so
     there the picture is drawn larger and follows the ball (a gliding camera over the same field); a button on
     the field switches between it and the whole field, on any screen. */
  const zoomFor = (w) => (w < 600 ? 2.2 : 1.7);
  const camFor = (w) => (w < 600 ? CAMS.tall : CAMS.wide);

  /* The camera's own units and the box the field fills: the apron's corners and the posts' tops. */
  function camBox(cam) {
    const raw = (x, y, z) => { const d = y + cam.back; return [(1000 * (x - 50)) / d, (1000 * (cam.up - z)) / d]; };
    const pts = [[-14, -4, -2.5], [114, -4, -2.5], [-14, FIELD_W + 4, 0], [114, FIELD_W + 4, 0],
      [-10 - POST.back, FIELD_W / 2 - POST.half, POST.bar + POST.up],
      [110 + POST.back, FIELD_W / 2 + POST.half, POST.bar + POST.up]].map(([x, y, z]) => raw(x, y, z));
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    return { raw, x0: Math.min(...xs), y0: Math.min(...ys), x1: Math.max(...xs), y1: Math.max(...ys) };
  }

  function Geo(w, h) {
    const cam = camFor(w), box = camBox(cam), pad = 6;
    const s = Math.min((w - 2 * pad) / (box.x1 - box.x0), (h - 2 * pad) / (box.y1 - box.y0));
    const ox = (w - s * (box.x1 - box.x0)) / 2 - s * box.x0, oy = (h - s * (box.y1 - box.y0)) / 2 - s * box.y0;
    const at = (x, y, z = 0) => { const [a, b] = box.raw(x, y, z); return [ox + s * a, oy + s * b]; };
    return {
      w, h, at,
      // The camera's slope at a spot: pixels per yard along x, then along y, and the spot itself.
      J(x, y, z = 0) {
        const d = y + cam.back, k = (s * 1000) / d, [e, f] = at(x, y, z);
        return [k, 0, (-k * (x - 50)) / d, (-k * (cam.up - z)) / d, e, f];
      },
      // A play's place (Y from the far sideline, Z yards up): where it is and pixels per yard there.
      p(X, Y, Z = 0) {
        const y = FIELD_W - Y, [sx, sy] = at(X, y, Z);
        return [sx, sy, (s * 1000) / (y + cam.back)];
      },
    };
  }

  /* Twenty-two places for a snap at absolute yard X0 going ``dir``: [x, y]
     pairs, offense first (LT LG C RG RT TE QB RB WR1 WR2 SLOT), then defense
     (four linemen, three backers, two corners, two safeties). */
  function formation(X0, dir, shotgun) {
    const o = [[0.7, 23.6], [0.7, 25.1], [0.7, 26.65], [0.7, 28.2], [0.7, 29.7], [0.9, 31.4],
      [shotgun ? 5 : 1.2, 26.65], [shotgun ? 5.2 : 6.5, shotgun ? 24.4 : 26.65], [1, 6.5], [1, 47.2], [1.6, 13.5]];
    const d = [[1.1, 23.4], [1.1, 25.9], [1.1, 27.6], [1.1, 30.1], [4.8, 20.5], [4.6, 26.65], [4.8, 33.0],
      [6.5, 7.2], [6.5, 46.4], [12.5, 18.5], [12.5, 35.2]];
    return o.map(([dx, y]) => [X0 - dir * dx, y]).concat(d.map(([dx, y]) => [X0 + dir * dx, y]));
  }

  /* Where everybody is ``p`` of the way through play ``i``: {pl: [[x, y, side, tag]], ball: [x, y, h],
     carrier, label, flag}. */
  function frame(st, i, p) {
    const sim = st.sim, plays = st.game.plays;
    let r = plays[i];
    let k = r[KIND];
    // a timeout or a mark shows the next snap's set-up, still
    if (k === TOUT || k === MARK) {
      let j = i + 1;
      while (j < plays.length && (plays[j][KIND] === TOUT || plays[j][KIND] === MARK)) j++;
      if (j >= plays.length) { j = i - 1; while (j > 0 && (plays[j][KIND] === TOUT || plays[j][KIND] === MARK)) j--; }
      if (j < 0 || j >= plays.length) return null;
      return frame(st, j, plays[j][KIND] === TOUT || plays[j][KIND] === MARK ? 0 : (j < i ? 1 : 0));
    }
    const nxt = plays[i + 1];
    const q = r[Q], pos = r[POS], dir = attackRight(q, pos) ? 1 : -1;
    const fl = r[FL], y = r[YDS];
    const rnd = seeded(i + 7);
    const off = pos, def = 1 - pos;
    const X = (yl) => absX(q, pos, yl);
    const nextStart = () => (nxt && nxt[KIND] !== MARK && nxt[KIND] !== TOUT ? absX(nxt[Q], nxt[POS], nxt[YL]) : null);
    if (k === KO) {
      const Xk = X(35), land = clamp(X(35 + y), -8, 108);
      const recv = clamp(nextStart() == null ? X(75) : nextStart(), -9, 109);
      const pl = [];
      for (let n = 0; n < 11; n++) {                      // the kicking team runs down
        const yy = 3 + n * 4.75;
        const x = lerp(Xk - dir * (n === 5 ? 6 : 1), lerp(Xk, recv, 0.85), ease(seg(p, 0.15, 0.95)));
        pl.push([x, n === 5 ? 26.65 : yy, off, n === 5 ? "K" : ""]);
      }
      const retY = 26.65 + (rnd() - 0.5) * 8;
      for (let n = 0; n < 11; n++) {                      // the return team sets up deep
        const base = [Xk + dir * (12 + (n % 4) * 3), 6 + n * 4.3];
        const x = lerp(base[0], recv - dir * (2 + (n % 3)), ease(seg(p, 0.45, 0.95)));
        pl.push([x, lerp(base[1], retY + (n - 5) * 1.4, ease(seg(p, 0.5, 0.95))), def, ""]);
      }
      const ret = fl & F.TB ? null : [lerp(land, recv, ease(seg(p, 0.62, 0.95))), retY];
      if (ret) pl.push([ret[0], ret[1], def, "R"]);
      let ball;
      if (p < 0.6) { const t = seg(p, 0.15, 0.6); ball = [lerp(Xk, land, t), lerp(26.65, retY, t), Math.sin(Math.PI * t) * 22]; }
      else ball = ret ? [ret[0], ret[1], 1] : [land, 26.65, 0];
      return { pl, ball, label: ret && p > 0.6 ? { at: ret, text: "RETURN" } : null };
    }
    if (k === PUNT) {
      const X0 = X(r[YL]), land = clamp(X(r[YL] + y), -8, 108);
      const recv = clamp(nextStart() == null ? land : nextStart(), -9, 109);
      const pl = formation(X0, dir, true).map(([x, yy], n) => {
        if (n < 11) return [lerp(x, lerp(x, land, 0.75), ease(seg(p, 0.3, 0.95))), yy, off, n === 6 ? "P" : ""];
        return [lerp(x, recv - dir * (2 + (n % 4)), ease(seg(p, 0.35, 0.95))), lerp(yy, 26.65 + (n - 16) * 1.5, ease(seg(p, 0.4, 0.95))), def, ""];
      });
      pl[6] = [X0 - dir * 14, 26.65, off, "P"];
      const retting = !(fl & (F.TB | F.FAIR));
      const ret = [lerp(land, recv, retting ? ease(seg(p, 0.62, 0.95)) : 0), 26.65];
      pl.push([ret[0], ret[1], def, "R"]);
      let ball;
      if (p < 0.2) ball = [lerp(X0, X0 - dir * 14, seg(p, 0.1, 0.2)), 26.65, 1];
      else if (p < 0.62) { const t = seg(p, 0.2, 0.62); ball = [lerp(X0 - dir * 14, land, t), 26.65, Math.sin(Math.PI * t) * 20]; }
      else ball = fl & F.TB ? [land, 26.65, 0] : [ret[0], ret[1], 1];
      return { pl, ball, label: p > 0.62 && retting ? { at: ret, text: "RETURN" } : null };
    }
    if (k === FG || k === XP) {
      const X0 = X(r[YL]), hold = X0 - dir * 7;
      const goalX = dir > 0 ? 110 : -10;
      const good = !!(fl & F.GOOD);
      const pl = formation(X0, dir, false).map(([x, yy], n) => [n >= 11 ? lerp(x, X0 + dir * 0.5, ease(seg(p, 0.2, 0.5))) : x, yy, n < 11 ? off : def, ""]);
      pl[6] = [hold, 26.65, off, "H"];
      pl[7] = [hold - dir * 2, 25.4, off, "K"];
      const t = seg(p, 0.25, 0.78), t2 = seg(p, 0.78, 0.95);
      const missY = (rnd() < 0.5 ? -1 : 1) * (4.2 + rnd() * 3);
      // in yards: up to 12 high and 8 high as it crosses the end line, so a good kick goes between
      // the uprights (the crossbar 3⅓ up, their tops 15), then drops into the net behind them
      const ball = p < 0.25 ? [lerp(X0, hold, seg(p, 0.12, 0.25)), 26.65, 0.5]
        : t < 1 ? [lerp(hold, goalX, t), 26.65 + (good ? 0 : missY * t),
          Math.sin(Math.PI * t * 0.77) * 12 + 0.5 * (1 - t)]
          : [goalX + dir * 2.5 * t2, 26.65 + (good ? 0 : missY * (1 + 0.1 * t2)), 7.95 - 5 * t2];
      return { pl, ball, label: { at: [hold - dir * 2, 25.4], text: last((sim.roster[r[A]] || [""])[0]) || "K" } };
    }
    // ---- a play from scrimmage (run, pass, sack, kneel, spike, penalty, two-point try)
    const X0 = X(r[YL]);
    const passing = k === PASS || k === INC || k === INT || k === SACK || k === SPIKE || (k === RUN && fl & F.SCR)
      || (k === TWO && r[B] >= 0);
    const base = formation(X0, dir, passing || k === SPIKE);
    const endX = k === PEN ? X(r[YL] + y) : clamp(X(r[YL] + y), -9.5, 109.5);
    const pl = base.map(([x, yy], n) => [x, yy, n < 11 ? off : def, ""]);
    const ro = sim.roster || [];
    const posOf = (pi) => (pi >= 0 && ro[pi] ? ro[pi][2] : "");
    // which dot is the man the play is about
    const recDot = (pi) => {
      const ps = posOf(pi);
      if (ps === "TE") return 5;
      if (ps === "RB" || ps === "FB" || ps === "HB") return 7;
      const order = (st.wrOrder[pos] || []);
      const at = order.indexOf(pi);
      return at === 1 ? 9 : at === 2 ? 10 : 8;
    };
    const go = ease(seg(p, 0.18, 0.95));
    let ball = [X0, 26.65, 0.3];
    let carrier = -1;
    let route = null;
    let labelText = "";
    const snap = seg(p, 0.12, 0.2);
    // the lines engage, receivers run their routes
    for (let n = 0; n < 5; n++) pl[n][0] = base[n][0] + dir * 0.8 * ease(seg(p, 0.18, 0.4));
    for (let n = 11; n < 15; n++) pl[n][0] = base[n][0] - dir * 0.5 * ease(seg(p, 0.18, 0.4));
    if (k === KNEEL || k === SPIKE) {
      pl[6] = [lerp(base[6][0], X0 - dir * 1, snap), 26.65, off, "QB"];
      carrier = 6;
      ball = [pl[6][0], 26.65, k === SPIKE && p > 0.4 ? 0 : 1];
      labelText = last((ro[r[A]] || [""])[0]);
    } else if (k === PEN) {
      const flagAt = [X0 + dir * (y < 0 ? -3 : 3), 26.65 + (rnd() - 0.5) * 10];
      const moved = ease(seg(p, 0.55, 0.9));
      ball = [lerp(X0, endX, moved), 26.65, 0];
      return { pl, ball, flag: p > 0.25 ? flagAt : null, label: null };
    } else if (passing && k !== RUN) {
      const dropX = X0 - dir * 7;
      pl[6] = [lerp(base[6][0], dropX, ease(seg(p, 0.15, 0.38))), 26.65, off, "QB"];
      // routes
      const depth = [14, 17, 10];
      for (let n = 8; n < 11; n++) {
        const t = ease(seg(p, 0.18, 0.7));
        pl[n][0] = base[n][0] + dir * depth[n - 8] * t;
        pl[n][1] = lerp(base[n][1], base[n][1] + (base[n][1] < 26.65 ? 5 : -5), t);
      }
      pl[5][0] = base[5][0] + dir * 7 * ease(seg(p, 0.18, 0.6));
      pl[7][0] = lerp(base[7][0], X0 + dir * 2, ease(seg(p, 0.2, 0.6)));
      pl[7][1] = lerp(base[7][1], 14, ease(seg(p, 0.2, 0.6)));
      if (k === SACK) {
        const sackX = endX;
        pl[6][0] = lerp(pl[6][0], sackX, ease(seg(p, 0.38, 0.8)));
        for (let n = 11; n < 15; n++) { pl[n][0] = lerp(pl[n][0], sackX + dir * (n - 12) * 0.6, ease(seg(p, 0.25, 0.8))); pl[n][1] = lerp(pl[n][1], 26.65 + (n - 13) * 1.2, ease(seg(p, 0.25, 0.8))); }
        carrier = 6;
        ball = [pl[6][0], pl[6][1], 1];
        labelText = last((ro[r[A]] || [""])[0]);
      } else {
        const td = recDot(r[B]);
        const rk = routeOf(r);
        const air = rk >= 0 ? r[AIR] : k === INT ? y : k === PASS ? (fl & F.HAIL ? y : clamp(Math.round(y * (0.45 + rnd() * 0.4)), 1, Math.max(1, y))) : 8 + Math.round(rnd() * 10);
        const catchX = clamp(X(r[YL] + air), -9, 109);
        let catchY = clamp(base[td][1] + (base[td][1] < 26.65 ? 4 : -4) + (rnd() - 0.5) * 6, 3, 50);
        if (rk >= 0) {
          // the route he runs (engine/simroutes), from where he lines up to where the ball meets him
          const inward = base[td][1] < 26.65 ? 1 : -1;
          route = ROUTE_PATH[rk](air).map(([d, s], n) => (n === 0 ? [base[td][0], base[td][1]]
            : [clamp(X(r[YL] + d), -9, 109), clamp(base[td][1] + inward * s, 1.5, 51.8)]));
          catchY = route[route.length - 1][1];
          route[route.length - 1][0] = catchX;
          const onPath = along(route, ease(seg(p, 0.18, 0.62)));
          pl[td][0] = onPath[0];
          pl[td][1] = onPath[1];
        } else {
          // the target runs to where the ball is going
          pl[td][0] = lerp(base[td][0], catchX, ease(seg(p, 0.18, 0.62)));
          pl[td][1] = lerp(base[td][1], catchY, ease(seg(p, 0.18, 0.62)));
        }
        const throwT = seg(p, 0.4, 0.62);
        if (p < 0.4) { ball = [pl[6][0], 26.65, 1.4]; carrier = 6; }
        else if (p < 0.62) ball = [lerp(dropX, catchX, throwT), lerp(26.65, catchY, throwT), 1.6 + Math.sin(Math.PI * throwT) * Math.min(12, 3 + Math.abs(catchX - dropX) * 0.25)];
        if (k === PASS) {
          // the catch, then the run after it
          const after = ease(seg(p, 0.62, 0.93));
          const endY = clamp(catchY + (rnd() - 0.5) * 10, 2, 51);
          if (p >= 0.62) { pl[td][0] = lerp(catchX, endX, after); pl[td][1] = lerp(catchY, endY, after); ball = [pl[td][0], pl[td][1], 1]; carrier = td; }
          labelText = last((ro[r[B]] || [""])[0]);
        } else if (k === INC) {
          if (p >= 0.62) ball = [catchX + dir * 2 * seg(p, 0.62, 0.75), catchY, Math.max(0, 1.6 - 6 * seg(p, 0.62, 0.72))];
          labelText = last((ro[r[B]] || [""])[0]);
        } else if (k === INT) {
          const thief = catchY < 26.65 ? 18 : 19;      // a corner on the target's side
          const back = nextStart();
          const retX = fl & F.TD ? (dir > 0 ? -5 : 105) : back == null ? catchX : back;
          pl[thief][0] = lerp(base[thief][0], catchX, ease(seg(p, 0.2, 0.62)));
          pl[thief][1] = lerp(base[thief][1], catchY, ease(seg(p, 0.2, 0.62)));
          if (p >= 0.62) { pl[thief][0] = lerp(catchX, retX, ease(seg(p, 0.62, 0.95))); ball = [pl[thief][0], pl[thief][1], 1]; carrier = thief; }
          labelText = "INTERCEPTED";
        }
        // the corners and safeties follow the ball
        const target = [pl[td][0], pl[td][1]];
        for (let n = 17; n < 22; n++) {
          if (carrier === n) continue;
          const w = ease(seg(p, 0.25, 0.95)) * 0.8;
          pl[n][0] = lerp(pl[n][0], target[0] + dir * (n - 19) * 0.7, w);
          pl[n][1] = lerp(pl[n][1], target[1] + (n - 19) * 1.6, w);
        }
        for (let n = 15; n < 17; n++) {
          const w = ease(seg(p, 0.4, 0.95)) * 0.6;
          pl[n][0] = lerp(pl[n][0], ball[0], w); pl[n][1] = lerp(pl[n][1], ball[1] + (n - 15.5) * 3, w);
        }
      }
    } else {
      // a carry (a scramble starts as a dropback)
      const qbRun = r[A] >= 0 && posOf(r[A]) === "QB";
      const c = qbRun ? 6 : 7;
      const gapY = 26.65 + (rnd() - 0.5) * 14;
      const endY = clamp(gapY + (rnd() - 0.5) * 14, 2, 51);
      if (!qbRun) {
        pl[6][0] = lerp(base[6][0], X0 - dir * 3, snap);
        const hand = seg(p, 0.2, 0.34);
        const toLine = ease(seg(p, 0.3, 0.5));
        const downfield = ease(seg(p, 0.5, 0.93));
        pl[c][0] = lerp(lerp(base[c][0], X0 - dir * 3, hand), endX < X0 === dir > 0 ? endX : X0, toLine);
        if (p > 0.5) pl[c][0] = lerp(X0, endX, downfield);
        pl[c][1] = p < 0.5 ? lerp(base[c][1], gapY, toLine) : lerp(gapY, endY, downfield);
        ball = p < 0.25 ? [X0, 26.65, 0.5] : [pl[c][0], pl[c][1], 1];
      } else {
        const drop = ease(seg(p, 0.15, 0.35));
        const run = ease(seg(p, 0.38, 0.93));
        pl[c][0] = p < 0.38 ? lerp(base[6][0], X0 - dir * (fl & F.SCR ? 6 : 2), drop) : lerp(X0 - dir * (fl & F.SCR ? 6 : 2), endX, run);
        pl[c][1] = p < 0.38 ? 26.65 : lerp(26.65, endY, run);
        ball = [pl[c][0], pl[c][1], 1];
      }
      carrier = c;
      labelText = last((ro[r[A]] || [""])[0]);
      for (let n = 8; n < 11; n++) pl[n][0] = base[n][0] + dir * 5 * ease(seg(p, 0.18, 0.6));
    }
    // the defence closes on the ball
    if (carrier >= 0 && k !== SACK) {
      for (let n = 11; n < 22; n++) {
        if (n === carrier) continue;
        const w = ease(seg(p, 0.3, 0.95)) * (n < 15 ? 0.55 : n < 18 ? 0.75 : 0.65);
        const off2 = ((n * 37) % 7 - 3) * 0.8;
        pl[n][0] = lerp(pl[n][0], ball[0] + dir * (1.2 + Math.abs(off2) * 0.3), w);
        pl[n][1] = lerp(pl[n][1], ball[1] + off2, w);
      }
    }
    if (carrier >= 0 && pl[carrier]) pl[carrier][3] = "*";
    const at = carrier >= 0 ? [pl[carrier][0], pl[carrier][1]] : [ball[0], ball[1]];
    return { pl, ball, label: labelText ? { at, text: labelText } : null, route };
  }

  const FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';

  /* Paint on the grass (the live field's paint()): ``k`` yards to the font's em, turned ``turn``
     quarter-turns from reading along +x with its top toward the far sideline. The caller sets the
     font at 100px, centred on its baseline. */
  function paintOn(ctx, g, x, y, k, turn, txt) {
    const [a, b, c, d, e, f] = g.J(x, y);
    const R = [[1, 0, 0, -1], [0, 1, 1, 0], [-1, 0, 0, 1], [0, -1, -1, 0]][turn];
    const ux = R[0] * k, uy = R[1] * k, vx = R[2] * k, vy = R[3] * k;   // the text's right and down, in yards
    ctx.save();
    ctx.transform((a * ux + c * uy) / 100, (b * ux + d * uy) / 100,
      (a * vx + c * vy) / 100, (b * vx + d * vy) / 100, e, f);
    ctx.fillText(txt, 0, 0);
    ctx.restore();
  }
  //: Patches of grass, [x0, x1, y0, y1] in the camera's yards, filled as one.
  function fillQuads(ctx, g, quads, style, alpha = 1) {
    ctx.beginPath();
    quads.forEach(([x0, x1, y0, y1]) => {
      [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].forEach(([x, y], n) => {
        const [a, b] = g.at(x, y);
        n ? ctx.lineTo(a, b) : ctx.moveTo(a, b);
      });
      ctx.closePath();
    });
    ctx.globalAlpha = alpha; ctx.fillStyle = style; ctx.fill(); ctx.globalAlpha = 1;
  }
  function shape(ctx, g, pts) {
    ctx.beginPath();
    pts.forEach(([x, y, z], n) => { const [a, b] = g.at(x, y, z || 0); n ? ctx.lineTo(a, b) : ctx.moveTo(a, b); });
    ctx.closePath();
  }
  function pill(ctx, x, y, w, h, r) {
    r = Math.max(0, Math.min(r, w / 2, h / 2));
    ctx.beginPath();
    ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }

  /* THE WEATHER ON THE FIELD (2026-12-02; Ethan: "if it's raining, we'll show a little rain like animations going
     over the field the whole time. If it's snowing, we'll show a snowy football field alongside little snowflakes
     falling. And if it's windy, we can show a little wind animation"): the file's kickoff forecast
     (engine/simgame.weather_of: rain or snow when the chance is 60% or more, the boards' own rule) drawn the whole
     game: the turf whitened under snow and darkened wet under rain, the rain or snow falling across it on its own
     layer, slanted and carried by the wind, and a strong wind's streaks. A reader who asks for less motion gets it
     still. */
  const TURF = { base: "#2d7835", light: "#34873d", dark: "#2b7133", apron: "#1b4824" };
  const mixHex = (hex, to, k) => {
    const a = rgbOf(hex), b = rgbOf(to);
    return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * k)).join(",")})`;
  };
  function turfOf(w) {
    if (w && !w.dome && w.snow) {
      return { key: "snow", base: mixHex(TURF.base, "#f2f6f8", 0.68), light: mixHex(TURF.light, "#f2f6f8", 0.72),
        dark: mixHex(TURF.dark, "#f2f6f8", 0.62), apron: mixHex(TURF.apron, "#e6ecef", 0.6) };
    }
    if (w && !w.dome && w.rain) {
      return { key: "rain", base: mixHex(TURF.base, "#0c2a1c", 0.28), light: mixHex(TURF.light, "#0c2a1c", 0.26),
        dark: mixHex(TURF.dark, "#0c2a1c", 0.3), apron: mixHex(TURF.apron, "#08160f", 0.3) };
    }
    return Object.assign({ key: "dry" }, TURF);
  }
  //: The wind (mph) at which a dry day's streaks show.
  const WIND_SHOWN = 12;
  function wxWords(w) {
    if (!w) return "";
    if (w.dome) return "Indoors";
    const bits = [];
    if (w.snow) bits.push(`Snow likely (${pct(w.precip_chance)})`);
    else if (w.rain) bits.push(`Rain likely (${pct(w.precip_chance)})`);
    bits.push(`${Math.round(Number(w.temp_f))}°F`, `wind ${Math.round(Number(w.wind_mph) || 0)} mph`);
    if (!w.rain && !w.snow && Number(w.precip_chance) >= 0.2) bits.push(`${pct(w.precip_chance)} chance of rain`);
    return bits.join(" · ");
  }
  /* A football game's forecast on its list card, off the board row's own weather and read as the sims read it
     (engine/simgameboard.weather_input): rain or snow likely from a 60% chance, snow at or below 32°F, a wind from
     WIND_SHOWN; "" under a roof, with no forecast or on a calm, dry day. */
  function wxTagOf(w) {
    if (!w || typeof w !== "object" || w.dome || w.measured === false) return "";
    const t = Number(w.temp_f), likely = (Number(w.precip_chance) || 0) >= 0.6, wind = Math.round(Number(w.wind_mph) || 0);
    const snow = !!w.snow || (likely && t <= 32), rain = (!!w.rain || (likely && t > 32)) && !snow;
    const bits = [snow ? "Snow likely" : rain ? "Rain likely" : ""].filter(Boolean);
    if (wind >= WIND_SHOWN) bits.push(`${bits.length ? "wind" : "Wind"} ${wind} mph`);
    return bits.join(" · ");
  }
  /* What the board's own weather step did to the game's throws and runs (engine/simgame.board_weather, the file's
     `weather_play`: a catch's factor, the designed runs'), said under a percent of a move: "" for none. */
  function wxPlayWords(wp) {
    if (!Array.isArray(wp)) return "";
    const pc = (x) => Math.round(Math.abs(x) * 100 + 1e-9);
    const c = Number(wp[0]) < 1 ? pc(1 - Number(wp[0])) : 0, r = Number(wp[1]) > 1 ? pc(Number(wp[1]) - 1) : 0;
    if (!c && !r) return "";
    const said = [c ? `every throw is caught ${c}% less often than on a dry, calm day` : "",
      r ? `the teams run ${r}% more, in place of throws, for as many snaps` : ""].filter(Boolean).join(" and ");
    return `; ${said} (the board’s own weather step: ten NFL seasons, at the forecast’s chance)`;
  }
  function startWeather(st) {
    const field = st.el.querySelector("#sg-field"), cv = field && field.querySelector(".sg-wx");
    const w = st.sim.weather, wind = w && !w.dome ? Math.max(0, Number(w.wind_mph) || 0) : 0;
    const rain = !!(w && !w.dome && w.rain), snow = !!(w && !w.dome && w.snow);
    if (!cv) return;
    if (!rain && !snow && wind < WIND_SHOWN) { cv.hidden = true; return; }
    const ctx = cv.getContext && cv.getContext("2d");
    if (!ctx) return;
    const gust = Math.min(wind, 35) / 35, still = reduced();
    let W = 0, H = 0, parts = [];
    const one = (fresh) => {
      const p = { x: Math.random() * W, y: fresh ? -10 - Math.random() * 30 : Math.random() * H,
        z: 0.5 + Math.random() * 0.5, ph: Math.random() * 6.3 };
      return p;
    };
    const count = () => Math.round((snow ? 110 : rain ? 160 : 10 + 20 * gust) * Math.min(1.6, Math.max(0.5, W / 700)));
    const size = () => {
      const r = field.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 2);
      W = Math.max(1, r.width); H = Math.max(1, r.height);
      cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      parts = Array.from({ length: count() }, () => one(false));
    };
    const frame = () => {
      ctx.clearRect(0, 0, W, H);
      if (rain) {
        ctx.strokeStyle = "rgba(205,222,255,.42)"; ctx.lineWidth = 1; ctx.beginPath();
        for (const p of parts) {
          const v = 9 + 6 * p.z, dx = v * (0.08 + 0.5 * gust);
          if (!still) { p.y += v; p.x += dx; }
          if (p.y > H + 12 || p.x > W + 20) Object.assign(p, one(true), { x: Math.random() * (W + 40) - 40 });
          ctx.moveTo(p.x, p.y); ctx.lineTo(p.x - dx * 1.4, p.y - v * 1.4);
        }
        ctx.stroke();
      } else if (snow) {
        ctx.fillStyle = "rgba(255,255,255,.86)";
        for (const p of parts) {
          if (!still) {
            p.ph += 0.03;
            p.y += 0.5 + 1.1 * p.z; p.x += Math.sin(p.ph) * 0.5 + gust * 2.2 * p.z;
          }
          if (p.y > H + 4 || p.x > W + 6) Object.assign(p, one(true), { x: Math.random() * (W + 40) - 40 });
          ctx.beginPath(); ctx.arc(p.x, p.y, 0.9 + 1.7 * p.z, 0, 6.3); ctx.fill();
        }
      }
      if (wind >= WIND_SHOWN) {
        ctx.strokeStyle = "rgba(255,255,255,.27)"; ctx.lineWidth = 1.5; ctx.beginPath();
        const n = Math.round(6 + 12 * gust);
        for (let i = 0; i < n && i < parts.length; i++) {
          const p = parts[i], len = 40 + 60 * p.z;
          if (!still && !rain && !snow) { p.x += 3 + 9 * gust * p.z; if (p.x > W + len) { p.x = -len; p.y = Math.random() * H; } }
          const y = rain || snow ? (p.y * 1.7) % H : p.y;
          ctx.moveTo(p.x - len, y); ctx.quadraticCurveTo(p.x - len / 2, y - 3, p.x, y);
        }
        ctx.stroke();
      }
      if (!still && cv.isConnected) st.wxRaf = requestAnimationFrame(frame);
    };
    size();
    if (st.wxRaf) cancelAnimationFrame(st.wxRaf);
    if ("ResizeObserver" in window) new ResizeObserver(() => { size(); if (still) frame(); }).observe(field);
    frame();
  }

  /* The grass and its paint for one size and one pair of end zones, drawn once and kept: they
     change only when the ends change at a quarter's turn. Two layers, the grass and then the paint,
     so the drive's ribbon can lie between them as it does on the live field. */
  function fieldLayer(st, g, leftTeam) {
    const { w, h, dpr } = st.cv, sim = st.sim, col = st.brand;           // the end zones in the clubs' own colours
    const names = [sim.away, sim.home].map((c) => String(teamInfo(c).nick || c).toUpperCase().slice(0, 12));
    if (st._logo === undefined) {                          // the home club's mark at midfield, as the live field has
      st._logo = null;
      const url = typeof logoUrl === "function" ? logoUrl(sim.home, LG, 64) : "";
      if (url) {
        const img = new Image();
        img.onload = () => { st._logo = img; st._field = null; if (!st.playing) draw(st); };
        img.src = url;
      }
    }
    // drawn as sharp as the camera will look at it, up to a canvas 4,096 pixels wide
    const zr = st.zoom ? Math.max(1, Math.min(zoomFor(w), 4096 / (w * dpr))) : 1;
    const turf = turfOf(sim.weather);
    const key = [w, h, dpr, zr, leftTeam, col.join(), names.join(), st._logo ? 1 : 0, turf.key].join("|");
    if (st._field && st._field.key === key) return st._field;
    const layer = () => {
      const cv = document.createElement("canvas");
      cv.width = Math.round(w * dpr * zr); cv.height = Math.round(h * dpr * zr);
      const c = cv.getContext("2d");
      c.setTransform(dpr * zr, 0, 0, dpr * zr, 0, 0);
      return [cv, c];
    };
    const [grass, ctx0] = layer(), [paintCv, ctx1] = layer();
    let ctx = ctx0;
    const W = FIELD_W, mid = W / 2;
    // the stadium, the field's shadow on it and the field's near edge
    const sky = ctx.createLinearGradient(0, 0, 0, h);
    sky.addColorStop(0, "#07130d"); sky.addColorStop(1, "#0b1f14");
    ctx.fillStyle = sky; ctx.fillRect(0, 0, w, h);
    const [ex0, ey] = g.at(-14, -4, -2.5), [ex1] = g.at(114, -4, -2.5);
    ctx.save(); ctx.translate((ex0 + ex1) / 2, ey + 3); ctx.scale((ex1 - ex0) * 0.5, Math.max(8, h * 0.05));
    const under = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    under.addColorStop(0, "rgba(0,0,0,.55)"); under.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = under; ctx.beginPath(); ctx.arc(0, 0, 1, 0, Math.PI * 2); ctx.fill(); ctx.restore();
    shape(ctx, g, [[-14, -4, 0], [114, -4, 0], [114, -4, -2.5], [-14, -4, -2.5]]);
    ctx.fillStyle = "#0b0f14"; ctx.fill();
    // the apron, the turf, mown light and dark every five yards
    fillQuads(ctx, g, [[-14, 114, -4, W + 4]], turf.apron);
    fillQuads(ctx, g, [[-10, 110, 0, W]], turf.base);
    const light = [], dark = [];
    for (let x = 0; x < 100; x += 5) ((x / 5) % 2 ? dark : light).push([x, x + 5, 0, W]);
    fillQuads(ctx, g, light, turf.light); fillQuads(ctx, g, dark, turf.dark);
    // the end zones in the colours of the clubs defending them this quarter, each name painted along
    // its zone, tops toward the end line, sized to fit (the live field's zone())
    ctx.textAlign = "center"; ctx.textBaseline = "alphabetic";
    [[-10, leftTeam, 1], [100, 1 - leftTeam, 3]].forEach(([x0, side, turn]) => {
      fillQuads(ctx, g, [[x0, x0 + 10, 0, W]], col[side]);
      const name = names[side], n = name.length, cx = x0 + 5;
      const step = Math.min(3.9, (W - 8) / Math.max(1, n)), k = Math.min(5.2, step * 1.25);
      ctx.font = `900 100px ${FONT}`; ctx.fillStyle = "rgba(255,255,255,.92)";
      [...name].forEach((ch, i) => {
        const t = (i - (n - 1) / 2) * step;
        if (turn === 1) paintOn(ctx, g, cx + k * 0.36, mid + t, k, 1, ch);
        else paintOn(ctx, g, cx - k * 0.36, mid - t, k, 3, ch);
      });
    });
    // the light falling off toward the far side
    const farY = g.at(50, W + 4)[1], nearY = g.at(50, -4)[1];
    const depth = ctx.createLinearGradient(0, farY, 0, nearY);
    depth.addColorStop(0, "rgba(0,0,0,.34)"); depth.addColorStop(0.55, "rgba(0,0,0,.08)");
    depth.addColorStop(1, "rgba(255,255,255,.05)");
    fillQuads(ctx, g, [[-14, 114, -4, W + 4]], depth);
    if (st._logo) {
      const [a, b, c, d, e, f] = g.J(50, mid), s = 9;
      ctx.save(); ctx.globalAlpha = 0.3; ctx.transform(a * s, b * s, -c * s, -d * s, e, f);
      ctx.drawImage(st._logo, -0.5, -0.5, 1, 1); ctx.restore();
    }
    ctx = ctx1;
    // the white paint: yard lines, the goal lines wider, the border; then the ticks. A line keeps at
    // least half a pixel either side, so it shows on a phone.
    const u = g.J(50, mid)[0];
    const lw = Math.max(0.13, 0.55 / u), gw = Math.max(0.22, 0.8 / u), tw = Math.max(0.07, 0.4 / u);
    const paint = [[-gw, gw, 0, W], [100 - gw, 100 + gw, 0, W],
      [-10, 110, -0.3, 0], [-10, 110, W, W + 0.3], [-10.3, -10, -0.3, W + 0.3], [110, 110.3, -0.3, W + 0.3]];
    for (let x = 5; x < 100; x += 5) paint.push([x - lw, x + lw, 0, W]);
    fillQuads(ctx, g, paint, "#f4f6f1", 0.9);
    const ticks = [];
    for (let x = 1; x < 100; x++) {
      if (x % 5 === 0) continue;
      for (const [y0, y1] of [[0.4, 1.1], [23.25, 23.92], [29.41, 30.08], [W - 1.1, W - 0.4]]) {
        ticks.push([x - tw, x + tw, y0, y1]);
      }
    }
    fillQuads(ctx, g, ticks, "#f4f6f1", 0.55);
    // the numbers, two yards tall, their tops nine yards in from each sideline, the arrows pointing
    // to the nearer goal; the far side's read from the far sideline
    ctx.font = `800 100px ${FONT}`;
    for (let x = 10; x <= 90; x += 10) {
      const v = String(x > 50 ? 100 - x : x);
      for (const [y, turn] of [[8, 0], [W - 8, 2]]) {
        const sg = turn ? -1 : 1;
        ctx.fillStyle = turn ? "rgba(244,246,241,.45)" : "rgba(244,246,241,.84)";
        paintOn(ctx, g, x - 1.05 * sg, y - 0.85 * sg, 2.7, turn, v[0]);
        paintOn(ctx, g, x + 1.05 * sg, y - 0.85 * sg, 2.7, turn, v[1]);
        if (x !== 50) {
          const ax = x < 50 ? x - 2.35 : x + 2.35, dir = x < 50 ? -1 : 1;
          shape(ctx, g, [[ax + dir * 0.75, y], [ax - dir * 0.15, y - 0.45], [ax - dir * 0.15, y + 0.45]]);
          ctx.fillStyle = turn ? "rgba(244,246,241,.45)" : "rgba(244,246,241,.72)"; ctx.fill();
        }
      }
    }
    // a rim of light along the near edge
    const [r0x, r0y] = g.at(-14, -4), [r1x, r1y] = g.at(114, -4);
    ctx.beginPath(); ctx.moveTo(r0x, r0y); ctx.lineTo(r1x, r1y);
    ctx.strokeStyle = "rgba(255,255,255,.16)"; ctx.lineWidth = 1.5; ctx.stroke();
    st._field = { key, grass, paint: paintCv };
    return st._field;
  }

  /* The first snap of the drive that play ``i`` is in: back through its own side's snaps, over
     timeouts and the turn of a quarter, to a kick, a change of hands or the half. */
  function driveStart(plays, i) {
    const r = plays[i];
    let first = r;
    for (let j = i - 1; j >= 0; j--) {
      const s = plays[j], k = s[KIND];
      if (k === TOUT || (k === MARK && (s[YDS] === M_TWO_MIN || s[YDS] === M_QUARTER))) continue;
      if (![RUN, PASS, INC, SACK, KNEEL, SPIKE, PEN].includes(k) || s[POS] !== r[POS] || s[FL] & F.TURN) break;
      first = s;
    }
    return first;
  }

  /* A goal post as the live field stands it: the padded base behind the end line, the gooseneck
     forward to it, the crossbar over it and the uprights. */
  function drawPost(ctx, g, xEnd, out) {
    const mid = FIELD_W / 2, xb = xEnd + out * POST.back, zb = POST.bar, zt = zb + POST.up, hw = POST.half;
    const u = g.J(xb, mid)[0], [px, py] = g.at(xb, mid, 0), pw = u * 1.1;
    ctx.beginPath(); ctx.ellipse(px, py, pw * 1.6, pw * 0.5, 0, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(0,0,0,.4)"; ctx.fill();
    const trace = () => {
      ctx.beginPath();
      let [x, y] = g.at(xb, mid, 0); ctx.moveTo(x, y);
      [x, y] = g.at(xb, mid, zb - 0.7); ctx.lineTo(x, y);
      const [cx, cy] = g.at(xb, mid, zb), [nx, ny] = g.at(xEnd + out * 1.2, mid, zb);
      ctx.quadraticCurveTo(cx, cy, nx, ny);
      [x, y] = g.at(xEnd, mid, zb); ctx.lineTo(x, y);
      [x, y] = g.at(xEnd, mid - hw, zt); ctx.moveTo(x, y);
      [x, y] = g.at(xEnd, mid - hw, zb); ctx.lineTo(x, y);
      [x, y] = g.at(xEnd, mid + hw, zb); ctx.lineTo(x, y);
      [x, y] = g.at(xEnd, mid + hw, zt); ctx.lineTo(x, y);
    };
    ctx.lineCap = "round"; ctx.lineJoin = "round";
    trace(); ctx.strokeStyle = "#6f540d"; ctx.lineWidth = Math.max(2.4, u * 0.9); ctx.stroke();
    trace(); ctx.strokeStyle = "#f7cf4f"; ctx.lineWidth = Math.max(1.3, u * 0.52); ctx.stroke();
    const ty = g.at(xb, mid, POST.pad)[1];
    const fill = ctx.createLinearGradient(px - pw / 2, 0, px + pw / 2, 0);
    fill.addColorStop(0, "#1c2a44"); fill.addColorStop(0.45, "#3f5a8c"); fill.addColorStop(1, "#16213a");
    pill(ctx, px - pw / 2, ty, pw, py - ty, pw / 2); ctx.fillStyle = fill; ctx.fill();
  }

  function drawField(st, g, play, at, fr, conf) {
    const { ctx, w, h } = st.cv;
    const q = play ? play[Q] : 1;
    const col = st.colours, W = FIELD_W, mid = W / 2;
    const leftTeam = homeRight(q) ? 1 : 0;                 // the home side attacks right, so defends the left
    const layers = fieldLayer(st, g, leftTeam);
    const snap = play && [RUN, PASS, INC, SACK, INT, KNEEL, SPIKE, PEN].includes(play[KIND]);
    const dpr = st.cv.dpr || 1;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    // the camera: the whole field, or larger and gliding after the ball
    const zm = st.zoom ? zoomFor(w) : 1;
    let cx = w / 2, cy = h / 2;
    if (zm > 1) {
      // aimed half way up a kick, so the ball and its shadow both stay in the picture
      const b = fr && fr.ball;
      const [tx, ty] = b ? g.p(b[0], b[1], Math.max(0, b[2] || 0) / 2) : st.cam ? [st.cam.x, st.cam.y] : [w / 2, h / 2];
      const now = typeof performance !== "undefined" ? performance.now() : Date.now();
      const cam = st.cam || (st.cam = { x: tx, y: ty, t: now });
      // it glides a quarter second behind the ball (less at a faster speed), and sits on it when paused
      const k = !st.playing || reduced() ? 1 : 1 - Math.exp(-Math.max(0, now - cam.t) * (st.speed || 1) / 240);
      cam.x += (tx - cam.x) * k; cam.y += (ty - cam.y) * k; cam.t = now;
      cx = clamp(cam.x, w / (2 * zm), w - w / (2 * zm)); cy = clamp(cam.y, h / (2 * zm), h - h / (2 * zm));
      ctx.setTransform(dpr * zm, 0, 0, dpr * zm, dpr * (w / 2 - zm * cx), dpr * (h / 2 - zm * cy));
    }
    const view = (x, y) => [w / 2 + zm * (x - cx), h / 2 + zm * (y - cy)];
    ctx.drawImage(layers.grass, 0, 0, w, h);
    // the drive so far, as the live field shows it: a ribbon in the offence's colour from where it
    // began, fading in toward the ball, its first spot marked in white
    if (snap) {
      const pos = play[POS], los = absX(q, pos, play[YL]);
      const start = absX(q, pos, driveStart(st.game.plays, at)[YL]);
      if (Math.abs(start - los) >= 1) {
        const c = rgbOf(col[pos]).map((v) => Math.round(lerp(v, 255, 0.22))).join(",");
        const fade = ctx.createLinearGradient(g.at(start, mid)[0], 0, g.at(los, mid)[0], 0);
        fade.addColorStop(0, `rgba(${c},.18)`); fade.addColorStop(1, `rgba(${c},.9)`);
        fillQuads(ctx, g, [[Math.min(start, los), Math.max(start, los), mid - 2.6, mid + 2.6]], fade);
        fillQuads(ctx, g, [[start - 0.3, start + 0.3, mid - 2.6, mid + 2.6]], "#ffffff", 0.85);
      }
    }
    ctx.drawImage(layers.paint, 0, 0, w, h);
    // the line of scrimmage and the line to gain, glowing as the live field's do
    if (snap) {
      const los = absX(play[Q], play[POS], play[YL]);
      const dir = attackRight(play[Q], play[POS]) ? 1 : -1;
      const bar = (x, c) => {
        fillQuads(ctx, g, [[x - 0.9, x + 0.9, 0, W]], c, 0.3);
        fillQuads(ctx, g, [[x - 0.3, x + 0.3, 0, W]], c);
      };
      bar(los, "#7cc0ff");
      if (play[DN] && play[YL] + play[DIST] < 100) bar(los + dir * play[DIST], "#ffd84d");
    }
    // the players, far side first; a man behind a post is hidden by it, a man in front hides it
    const man = ([X, Y, side, tag]) => {
      const [sx, sy, u] = g.p(X, Y);
      const r = Math.max(2.6, u * 0.95), J = g.J(X, W - Y);
      const flat = clamp(Math.abs(J[3]) / J[0], 0.3, 1) * 0.5;   // the grass's own squash, then half again
      ctx.beginPath(); ctx.ellipse(sx, sy, r * 1.1, r * 1.1 * flat, 0, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(0,0,0,.35)"; ctx.fill();
      const [bx, by] = g.p(X, Y, r / u);
      const light = lightKit(col[side]);                 // a white or silver jersey: dark trim, gold for the ball
      ctx.beginPath(); ctx.arc(bx, by, r, 0, Math.PI * 2);
      ctx.fillStyle = col[side]; ctx.fill();
      ctx.lineWidth = tag === "*" ? Math.max(2, r * 0.45) : Math.max(1, r * 0.22);
      ctx.strokeStyle = tag === "*" ? (light ? "#ffd60a" : "#ffffff")
        : light ? "rgba(12,18,14,.6)" : "rgba(255,255,255,.75)";
      ctx.stroke();
      if (tag && tag !== "*" && w * zm > 520) {
        ctx.fillStyle = light ? "#0c120e" : "#fff"; ctx.font = `800 ${Math.round(r * 0.95)}px ${FONT}`;
        ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(tag, bx, by);
      }
    };
    // the route the target runs, on the grass under the players, as the route chart draws it
    if (fr && fr.route && fr.route.length > 1) {
      ctx.save();
      ctx.beginPath();
      fr.route.forEach(([x, y], n) => { const [sx, sy] = g.p(x, y); n ? ctx.lineTo(sx, sy) : ctx.moveTo(sx, sy); });
      ctx.setLineDash([6, 5]);
      ctx.lineWidth = Math.max(1.5, w * 0.0025);
      ctx.strokeStyle = "rgba(255,255,255,.75)";
      ctx.stroke();
      ctx.restore();
    }
    const dots = fr ? fr.pl.slice().sort((a, b) => a[1] - b[1]) : [];
    dots.filter((d) => W - d[1] > mid).forEach(man);
    drawPost(ctx, g, -10, -1); drawPost(ctx, g, 110, 1);
    dots.filter((d) => W - d[1] <= mid).forEach(man);
    if (!fr) return;
    // the flag
    if (fr.flag) {
      const [fx, fy, u] = g.p(fr.flag[0], fr.flag[1]), s = Math.max(6, u * 1.2);
      ctx.fillStyle = "#ffd60a"; ctx.fillRect(fx - s / 2, fy - s * 0.9, s, s * 0.7);
    }
    // the ball, its height in yards, over its shadow when it is in the air
    const [X, Y, Z] = fr.ball, [gx, gy, bu] = g.p(X, Y);
    const rx = Math.max(3.5, bu * 0.95), ry = Math.max(2.2, bu * 0.58);
    if (Z > 0.3) {
      ctx.beginPath(); ctx.ellipse(gx, gy, rx * 1.1, ry * 0.7, 0, 0, Math.PI * 2);
      ctx.fillStyle = "rgba(0,0,0,.35)"; ctx.fill();
    }
    const [bx, by] = g.p(X, Y, Math.max(0, Z) + ry / bu);
    ctx.save(); ctx.translate(bx, by); ctx.rotate(-0.5);
    ctx.beginPath(); ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
    ctx.fillStyle = "#8a4b22"; ctx.fill(); ctx.strokeStyle = "#f3e6d8"; ctx.lineWidth = 1; ctx.stroke();
    if (rx >= 5) { ctx.beginPath(); ctx.moveTo(-rx * 0.38, 0); ctx.lineTo(rx * 0.38, 0); ctx.stroke(); }
    ctx.restore();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);               // the words and the confetti are drawn on the glass
    // the name over the man with the ball
    if (fr.label && fr.label.text) {
      const [ax, ay, lu] = g.p(fr.label.at[0], fr.label.at[1]);
      const [lx, ly] = view(ax, ay);
      const txt = fr.label.text;
      ctx.font = `800 ${Math.max(9, Math.round(w * 0.016))}px ${FONT}`;
      const tw = ctx.measureText(txt).width + 8;
      const ty = Math.max(9, ly - zm * Math.max(2.6, lu * 0.95) * 2.4 - 10);
      const tx = clamp(lx, tw / 2 + 2, w - tw / 2 - 2);
      ctx.fillStyle = "rgba(8,12,10,.82)"; ctx.fillRect(tx - tw / 2, ty - 8, tw, 15);
      ctx.fillStyle = "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(txt, tx, ty);
    }
    // confetti
    if (conf && conf.length) {
      conf.forEach((c) => { ctx.fillStyle = c.c; ctx.save(); ctx.translate(c.x, c.y); ctx.rotate(c.r); ctx.fillRect(-c.s / 2, -c.s / 4, c.s, c.s / 2); ctx.restore(); });
    }
  }

  // ---- the win probability ------------------------------------------------------------------
  // a play's place in the game, in seconds (college's overtime periods have no clock: a few minutes' room each)
  function gameSec(r) {
    if (r[Q] <= 4) return (r[Q] - 1) * 900 + (900 - r[CA]);
    return LG === "cfb" ? 3600 + (r[Q] - 5) * 240 + Math.min(239, (900 - r[CA]) / 2) : 3600 + (600 - r[CA]);
  }
  function wpSVG(st, upto) {
    const sim = st.sim, plays = st.game.plays;
    const W = 600, H = 120, pad = 6;
    const span = plays.some((r) => r[Q] >= 5) ? 4200 : 3600;
    const xOf = (s) => pad + (W - 2 * pad) * clamp(s / span, 0, 1);
    const yOf = (wp) => pad + (H - 2 * pad) * (1 - wp);
    const pts = [[xOf(0), yOf(sim.p_home_win)]];
    for (let j = 0; j <= upto && j < plays.length; j++) pts.push([xOf(gameSec(plays[j])), yOf(plays[j][WP] / 1000)]);
    const line = pts.map(([x, y], n) => `${n ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join("");
    const lastPt = pts[pts.length - 1];
    const mid = yOf(0.5);
    const area = `${line}L${lastPt[0].toFixed(1)},${mid}L${pts[0][0]},${mid}Z`;
    const ticks = [[0, "KICK"], [900, "Q2"], [1800, "HALF"], [2700, "Q4"], [3600, span > 3600 ? "OT" : "FINAL"]]
      .concat(span > 3600 ? [[4200, "FINAL"]] : []);
    const [ca, ch] = st.colours;
    return `<svg class="sg-wp-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Win probability through the game">
      <defs><clipPath id="sg-top"><rect x="0" y="0" width="${W}" height="${mid}"/></clipPath>
        <clipPath id="sg-bot"><rect x="0" y="${mid}" width="${W}" height="${H - mid}"/></clipPath></defs>
      ${ticks.map(([s]) => `<line x1="${xOf(s)}" x2="${xOf(s)}" y1="${pad}" y2="${H - pad}" class="sg-wp-grid"/>`).join("")}
      <line x1="${pad}" x2="${W - pad}" y1="${mid}" y2="${mid}" class="sg-wp-mid"/>
      <path d="${area}" fill="${esc(ch)}" fill-opacity=".38" clip-path="url(#sg-top)"/>
      <path d="${area}" fill="${esc(ca)}" fill-opacity=".38" clip-path="url(#sg-bot)"/>
      <path d="${line}" class="sg-wp-line"/>
      <line x1="${lastPt[0].toFixed(1)}" y1="${lastPt[1].toFixed(1)}" x2="${lastPt[0].toFixed(1)}" y2="${lastPt[1].toFixed(1)}" class="sg-wp-dot"/>
    </svg>
    <div class="sg-wp-ticks">${ticks.map(([s, t]) => `<span style="left:${(100 * xOf(s) / W).toFixed(2)}%">${t}</span>`).join("")}</div>`;
  }

  // ---- the page ------------------------------------------------------------------------------
  let ACTIVE = null;                                      // the one viewer drawing (one game page at a time)
  /* THE KIND A LINK OPENS ON (2026-12-02): "#sim/<league>/<game>/<kind>" — a pick page's link to the game that fits
     its pick (pickSims) — starts the viewer on that kind of game; with none, or one the file has not got, the typical
     game, as before. Set by renderSim from the address; every league's viewer asks it (KIT.startKind). */
  let START_KIND = "";
  const startKind = (sim) => (START_KIND && sim && sim.replays && sim.replays[START_KIND] ? START_KIND : "typical");

  function stateFor(sim, kind) {
    const game = sim.replays[kind] || sim.replays.typical;
    const order = [[], []];
    // each side's receivers by how much the 10,000 games threw to them, for the three wide dots
    (sim.players || []).filter((p) => p.pos === "WR").sort((a, b) => ((b.lines.rec_yds || {}).mean || 0) - ((a.lines.rec_yds || {}).mean || 0))
      .forEach((p) => order[p.side].push(p.i));
    return { sim, kind, game, i: 0, p: 0, playing: false, speed: 1, conf: [], hold: 0, wrOrder: order };
  }

  function mount(el, ctx) {
    if (!el) return;
    setLeague(ctx.league || appState().sport);
    const g = ctx.game || {};
    el.dataset.game = ctx.slug || "";
    const hockey = LG === "nhl", hoops = LG === "nba" || LG === "cbb" || LG === "wnba", fight = LG === "ufc";
    const diamond = LG === "mlb";
    const head = ctx.bare ? "" : fight ? `<div class="section-title">Sim fight <span class="sub">— the typical fight of 10,000,
      fought five seconds at a time from tonight’s prices and each man’s numbers</span></div>`
      : `<div class="section-title">Sim game <span class="sub">— our final: the typical game of 10,000 simulations,
      played ${hockey ? "shot by shot from tonight’s line, each team’s shooters and goalies"
        : hoops ? "possession by possession from tonight’s line, each team’s rotation and shooters"
        : diamond ? "pitch by pitch from tonight’s line, both lineups and the starters"
        : "snap by snap from tonight’s line and our board’s projections"}</span></div>`;
    if (ctx.locked) {
      el.innerHTML = `${head}<div class="card ms-locked sg-locked">${lockedHTML(g)}</div>`;
      return;
    }
    // THE UFC'S FIGHTS (2026-12-02) are fought in the octagon, drawn to the card's own cage (js/simfight.js, loaded the
    // first time)
    if (fight) {
      const go = () => window.QBSimFight.mount(el, ctx, KIT, head);
      if (window.QBSimFight) { go(); return; }
      el.innerHTML = `${head}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated fight…</div>`;
      if (typeof loadRoom === "function") loadRoom("js/simfight.js").then((ok) => { if (ok && window.QBSimFight && el.isConnected) go(); });
      return;
    }
    // THE NHL'S GAME (2026-12-02) is played on the live hockey page's arena (js/simrink.js, loaded the first time)
    if (hockey) {
      const go = () => window.QBSimRink.mount(el, ctx, KIT, head);
      if (window.QBSimRink) { go(); return; }
      el.innerHTML = `${head}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
      if (typeof loadRoom === "function") loadRoom("js/simrink.js").then((ok) => { if (ok && window.QBSimRink && el.isConnected) go(); });
      return;
    }
    // THE MLB'S GAME (2026-12-02) is played in the live baseball page's ballpark, pitch by pitch (js/simdiamond.js, loaded
    // the first time)
    if (diamond) {
      const go = () => window.QBSimDiamond.mount(el, ctx, KIT, head);
      if (window.QBSimDiamond) { go(); return; }
      el.innerHTML = `${head}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
      if (typeof loadRoom === "function") loadRoom("js/simdiamond.js").then((ok) => { if (ok && window.QBSimDiamond && el.isConnected) go(); });
      return;
    }
    // THE NBA'S GAME (2026-12-02) is played on the live basketball page's court (js/simcourt.js, loaded the first time);
    // college basketball's on the same court by college's rules (the file says its league)
    if (hoops) {
      const go = () => window.QBSimCourt.mount(el, ctx, KIT, head);
      if (window.QBSimCourt) { go(); return; }
      el.innerHTML = `${head}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
      if (typeof loadRoom === "function") loadRoom("js/simcourt.js").then((ok) => { if (ok && window.QBSimCourt && el.isConnected) go(); });
      return;
    }
    el.innerHTML = `${head}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
    // the game as the board has it, or the version the page's switch picked (an if-he-sits file: showSits)
    Promise.all([loadSim(ctx.file || fileFor(g)), skippedOf(g)]).then(([doc, why]) => {
      if (!el.isConnected && !document.body.contains(el)) return;
      if (!doc || doc.error) {
        el.innerHTML = `${head}<div class="card ${doc && doc.error === "locked" ? "ms-locked sg-locked" : "sg-wait"}">${
          doc && doc.error === "locked" ? lockedHTML(g)
          : notYet(why, "This game has not been simulated yet. The simulator plays every game on the board 10,000 times, the soonest first, and again whenever its line or projections move; this page shows the game as soon as its turn comes.")}</div>`;
        return;
      }
      build(el, doc, head, ctx);
    });
  }

  function lockedHTML(g) {
    if (LG === "ufc") {
      return `<div class="sg-tease"><div class="sg-tease-art" aria-hidden="true"><span></span><span></span><span></span></div>
      <div><b>Watch ${esc(g.away)} against ${esc(g.home)} before it happens.</b> Members see the typical fight of 10,000
      simulations in the octagon, five seconds at a time — every strike where it landed, every knockdown, takedown and
      submission attempt, the round clock and both men's fight stats as they build, the judges' cards — plus the upset,
      the knockout, the submission and the war, and every market we price on this fight counted across the 10,000 fights.
      It is part of the subscription.</div></div>`;
    }
    if (LG === "nba" || LG === "cbb" || LG === "wnba") {
      return `<div class="sg-tease"><div class="sg-tease-art" aria-hidden="true"><span></span><span></span><span></span></div>
      <div><b>Watch ${esc(g.away)} at ${esc(g.home)} before it is played.</b> Members see the typical game of 10,000 simulations
      possession by possession on the court — every shot where it was taken, every three, dunk and free throw, who is on
      the floor through each rotation, the win probability through the game, both box scores as they build — plus the
      upset, the nail-biter and the shootout, and every one of our picks on this game counted across the 10,000 games.
      It is part of the subscription.</div></div>`;
    }
    if (LG === "mlb") {
      return `<div class="sg-tease"><div class="sg-tease-art" aria-hidden="true"><span></span><span></span><span></span></div>
      <div><b>Watch ${esc(g.away)} at ${esc(g.home)} before it is played.</b> Members see the typical game of 10,000 simulations
      pitch by pitch in the ballpark — every pitch where it crossed the plate, every ball in play where it came down, the
      runners, the count and the outs, both lineups with each man's line, the win probability through the game, both box
      scores as they build — plus the upset, the slugfest, the pitchers' duel and extra innings, and every one of our picks
      on this game counted across the 10,000 games. It is part of the subscription.</div></div>`;
    }
    if (LG === "nhl") {
      return `<div class="sg-tease"><div class="sg-tease-art" aria-hidden="true"><span></span><span></span><span></span></div>
      <div><b>Watch ${esc(g.away)} at ${esc(g.home)} before it is played.</b> Members see the typical game of 10,000 simulations
      shot by shot on the rink — every goal, save, power play and pulled goalie, who is on the ice every shift, the win
      probability through the game, both box scores as they build — plus the upset, the nail-biter and the goalie duel,
      and every one of our picks on this game counted across the 10,000 games. It is part of the subscription.</div></div>`;
    }
    return `<div class="sg-tease"><div class="sg-tease-art" aria-hidden="true"><span></span><span></span><span></span></div>
      <div><b>Watch ${esc(g.away)} at ${esc(g.home)} before it is played.</b> Members see the typical game of 10,000 simulations
      snap by snap — every touchdown, turnover and field goal on the field, the win probability after each play, the box
      score as it builds — plus the upset, the shootout and the blowout, and every one of our picks on this game counted
      across the 10,000 games. It is part of the subscription.</div></div>`;
  }

  function build(el, sim, head, ctx) {
    const prev = ACTIVE && ACTIVE.sim && ACTIVE.sim.key === sim.key && ACTIVE.sim.home === sim.home ? ACTIVE : null;
    // a link naming a kind opens on it, even over the same game left playing another (START_KIND)
    const want = startKind(sim);
    const st = prev && (!START_KIND || prev.kind === want) ? Object.assign(prev, { el }) : stateFor(sim, want);
    st.el = el;
    // the heading it was built under, kept for a rebuild (a kind's tab): the Sim Games page's viewer has none (bare)
    st.head = head || "";
    const away = teamInfo(sim.away), home = teamInfo(sim.home);
    st.colours = sideColours(away, home);
    st.brand = brandColours(away, home);
    ACTIVE = st;
    const kinds = KINDS.filter(([k]) => sim.replays[k]);
    const fav = sim.p_home_win >= 0.5 ? sim.home : sim.away, dog = fav === sim.home ? sim.away : sim.home;
    // a tail kind's own cut, as its file says it (engine/simgame.tail_cut, 2026-12-02: the outer fifth, its game one a book
    // lists); a file played before it keeps its words
    const kindCut = (k, more, fewer, old) => {
      const c = (sim.replays[k] || {}).cut;
      return c == null ? old : more ? `${c} or more ${more}` : `${c} or fewer ${fewer}`;
    };
    const kindSub = { typical: typicalSub(sim, "the median of all 10,000"), upset: `${dog} wins`, thriller: "by 3 or fewer, or overtime",
      shootout: kindCut("shootout", "points", "", "the top tenth of scoring"),
      defense: kindCut("defense", "", "points", "the bottom tenth of scoring"),
      blowout: `${fav} by ${(sim.replays.blowout || {}).cut ?? 17} or more` };
    const recap = recapOf(sim, st.game);
    el.innerHTML = `${head}
      <div class="sg" style="--sg-a:${esc(st.brand[0])};--sg-h:${esc(st.brand[1])}">
        <div class="sg-top">
          <div class="sg-brand"><span class="sg-dot"></span><b>${st.kind === "typical" ? "THE TYPICAL GAME" : esc((KINDS.find(([k]) => k === st.kind) || [, ""])[1]).toUpperCase()}</b>
            <small>${kindCount(sim, st.kind)}</small></div>
          <div class="sg-board" id="sg-board"></div>
          <div class="sg-kinds" role="tablist" aria-label="Which simulated game">${kinds.map(([k, t]) => `<button type="button" role="tab"
            class="sg-kind${k === st.kind ? " on" : ""}" data-sg-kind="${k}" aria-selected="${k === st.kind}">${esc(t)}<small>${esc(kindSub[k] || "")}${
              k !== "typical" ? ` · ${pct(sim.replays[k].share)}` : ""}</small></button>`).join("")}</div>
        </div>
        ${kindAvgHTML(sim, st.kind)}
        <div class="sg-main">
          <div class="sg-left">
            <div class="sg-field" id="sg-field"><canvas id="sg-canvas" aria-label="The simulated game on the field"></canvas>
              <canvas class="sg-wx" aria-hidden="true"></canvas>${sim.weather ? `<span class="sg-wx-tag">${esc(wxWords(sim.weather))}</span>` : ""}
              <button type="button" class="sg-zoom" data-sg="zoom" aria-pressed="false">Follow the ball</button>
              <div class="sg-banner" id="sg-banner" aria-live="polite"></div>
              <button type="button" class="sg-start" id="sg-start"><span>▶</span>Watch the ${st.kind === "typical" ? "typical" : esc((KINDS.find(([k]) => k === st.kind) || [, ""])[1].replace(/^the\s+/i, "")).toLowerCase()} game</button>
            </div>
            <div class="sg-ticker" id="sg-ticker"></div>
            <div class="sg-controls">
              <button type="button" class="sg-btn" data-sg="back" title="Previous play" aria-label="Previous play">⏮</button>
              <button type="button" class="sg-btn sg-play" data-sg="play" title="Play or pause" aria-label="Play">▶</button>
              <button type="button" class="sg-btn" data-sg="next" title="Next play" aria-label="Next play">⏭</button>
              <button type="button" class="sg-btn sg-wide" data-sg="score" title="Jump to the next score">Next score</button>
              <button type="button" class="sg-btn sg-wide" data-sg="drive" title="Jump to the next possession">Next drive</button>
              <button type="button" class="sg-btn sg-wide" data-sg="touch" title="Jump to his next touch" hidden>Next touch</button>
              <input type="range" class="sg-scrub" id="sg-scrub" min="0" max="${st.game.plays.length - 1}" value="${st.i}" aria-label="Play by play">
              <button type="button" class="sg-btn sg-wide" data-sg="speed" title="Speed">${st.speed}×</button>
              <button type="button" class="sg-btn sg-wide" data-sg="final" title="Skip to the final">Final</button>
            </div>
            <div class="sg-wp" id="sg-wp"></div>
          </div>
          <aside class="sg-box" id="sg-box" aria-label="Live box score"></aside>
        </div>
        ${recap ? `<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>${recap}</details>` : ""}
        <section class="sg-boxscore" id="sg-boxscore" aria-label="Box score"></section>
        <div class="sg-more" id="sg-more"></div>
        <p class="sg-foot">A simulation, not a pick: each team’s points average what tonight’s line implies, and each player’s share,
          yards and touchdown chance are pulled to our board’s own projections. The counts below sit beside our picks, never in place of them.
          ${sim.built_at ? `Played ${esc(String(sim.built_at).replace("T", " ").slice(0, 16))}.` : ""}</p>
      </div>`;
    wire(st);
    sizeCanvas(st);
    renderStatic(st);
    paintAll(st, true);
    holdField(st);
    startWeather(st);
    if (st.playing) loop(st);
  }

  function wire(st) {
    const el = st.el;
    el.querySelectorAll("[data-sg-kind]").forEach((b) => b.addEventListener("click", () => {
      const k = b.getAttribute("data-sg-kind");
      if (k === st.kind) return;
      const fresh = stateFor(st.sim, k);
      Object.assign(st, { kind: k, game: fresh.game, i: 0, p: 0, playing: false, conf: [], hold: 0, _stats: null });
      // THE HEADING IT WAS BUILT UNDER (2026-12-02; Ethan's screenshot: every kind's tab on the Sim Games page threw
      // "null is not an object (evaluating 'st.el.querySelector(".section-title").outerHTML')" and drew nothing): that
      // page's viewer is built bare, with no heading to read back
      build(st.el, st.sim, st.head, {});
      play(st);
    }));
    const start = el.querySelector("#sg-start");
    if (start) {
      start.hidden = st.i > 0 || st.playing;
      start.addEventListener("click", () => play(st));
    }
    el.querySelectorAll("[data-sg]").forEach((b) => b.addEventListener("click", () => {
      const a = b.getAttribute("data-sg");
      if (a === "play") (st.playing ? pause : play)(st);
      else if (a === "next") { pause(st); step(st, 1); startGone(st); }
      else if (a === "back") { pause(st); step(st, -1); startGone(st); }
      else if (a === "score") jumpTo(st, (r) => r[SH] + r[SA] > st.game.plays[st.i][SH] + st.game.plays[st.i][SA]);
      else if (a === "drive") { const pos = st.game.plays[st.i][POS]; jumpTo(st, (r) => [RUN, PASS, INC, SACK, INT, KNEEL].includes(r[KIND]) && r[POS] !== pos); }
      else if (a === "touch") jumpTo(st, (r) => touchOf(r, st.follow));
      else if (a === "final") { pause(st); st.i = st.game.plays.length - 1; st.p = 1; st.hold = 0; paintAll(st, true); }
      else if (a === "speed") { st.speed = SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length]; b.textContent = `${st.speed}×`; }
      else if (a === "zoom") { st.zoom = !st.zoom; st.cam = null; zoomLabel(st); draw(st); }
    }));
    const scrub = el.querySelector("#sg-scrub");
    if (scrub) scrub.addEventListener("input", () => { pause(st); st.i = Number(scrub.value) || 0; st.p = 1; st.hold = 0; startGone(st); paintAll(st, true); });
    // FOLLOW A PLAYER (2026-12-02): a row of the live box panel follows its man; "Next touch" jumps to his next play
    const bx = el.querySelector("#sg-box");
    if (bx) {
      const follow = (e) => {
        const row = e.target.closest && e.target.closest("[data-sg-follow]");
        if (!row) return;
        const i = Number(row.getAttribute("data-sg-follow"));
        st.follow = st.follow === i ? null : i;
        followLabel(st);
        renderBox(st, st.i);
      };
      bx.addEventListener("click", follow);
      bx.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); follow(e); } });
    }
    followLabel(st);
    const field = el.querySelector("#sg-field");
    if (field && "ResizeObserver" in window) {
      const ro = new ResizeObserver(() => { sizeCanvas(st); draw(st); });
      ro.observe(field);
    }
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver((es) => { st.visible = es.some((e) => e.isIntersecting); });
      io.observe(el);
    }
  }

  // a play that is the followed man's: his carry, his throw (or the sack he took), a ball thrown to him, his kick
  const TOUCHES = [RUN, PASS, INC, SACK, INT, FG, XP, TWO, KNEEL, SPIKE];
  const touchOf = (r, p) => p != null && p >= 0 && TOUCHES.includes(r[KIND]) && (r[A] === p || r[B] === p);
  function followLabel(st) {
    const b = st.el && st.el.querySelector('[data-sg="touch"]');
    if (!b) return;
    const who = st.follow != null && (st.sim.roster || [])[st.follow];
    b.hidden = !who;
    b.textContent = who ? `Next: ${short(who[0])}` : "Next touch";
    b.setAttribute("title", who ? `Jump to ${who[0]}’s next touch` : "Jump to his next touch");
  }
  function zoomLabel(st) {
    const b = st.el && st.el.querySelector('[data-sg="zoom"]');
    if (!b) return;
    b.textContent = st.zoom ? "Whole field" : "Follow the ball";
    b.setAttribute("aria-pressed", st.zoom ? "true" : "false");
  }

  function sizeCanvas(st) {
    const cv = st.el.querySelector("#sg-canvas");
    if (!cv) return;
    const wrap = cv.parentElement;
    const w = Math.max(280, wrap.clientWidth || 600);
    // as tall as the camera's box needs at this width
    const box = camBox(camFor(w));
    const h = Math.round(clamp(((w - 12) * (box.y1 - box.y0)) / (box.x1 - box.x0) + 12, 200, 460));
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    cv.style.height = `${h}px`;
    const ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    st.cv = { el: cv, ctx, w, h, dpr };
    st.geo = Geo(w, h);
    st._field = null;
    st.cam = null;
    if (st.zoom === undefined) st.zoom = w < 600;          // a phone follows the ball from the start
    zoomLabel(st);
  }

  function play(st) {
    if (st.i >= st.game.plays.length - 1 && st.p >= 1) { st.i = 0; st.p = 0; }
    st.playing = true;
    const s = st.el.querySelector("#sg-start"); if (s) s.hidden = true;
    renderControls(st);
    loop(st);
  }
  function pause(st) { st.playing = false; renderControls(st); }
  function step(st, d) {
    st.i = clamp(st.i + d, 0, st.game.plays.length - 1);
    st.p = 1; st.hold = 0; st.conf = [];
    paintAll(st, true);
  }
  function jumpTo(st, pred) {
    pause(st);
    const plays = st.game.plays;
    for (let j = st.i + 1; j < plays.length; j++) {
      if (pred(plays[j])) { st.i = j; st.p = 1; st.hold = 0; startGone(st); paintAll(st, true); return; }
    }
    st.i = plays.length - 1; st.p = 1; startGone(st); paintAll(st, true);
  }
  // a reader who has moved into the game (a jump, a step, the scrubber) no longer needs the field's start button
  function startGone(st) {
    const s = st.el && st.el.querySelector("#sg-start");
    if (s && st.i > 0 && st.i < st.game.plays.length - 1) s.hidden = true;
  }

  function duration(r) {
    const k = r[KIND];
    if (k === TOUT) return 900;
    if (k === MARK) return r[YDS] === M_FINAL ? 2200 : 1500;
    if (k === XP || k === TWO) return 1700;
    if (k === KO || k === PUNT) return 3000;
    if (k === PEN) return 1700;
    if (k === KNEEL || k === SPIKE) return 1300;
    return 2500;
  }

  let RAF = 0;
  function loop(st) {
    cancelAnimationFrame(RAF);
    let lastT = performance.now();
    const tick = (now) => {
      if (ACTIVE !== st || !st.el || !document.body.contains(st.el)) return;
      const dt = Math.min(100, now - lastT); lastT = now;
      if (st.playing && st.visible !== false) {
        const plays = st.game.plays;
        const r = plays[st.i];
        const sp = st.speed * (reduced() ? 4 : 1);
        if (st.p < 1) {
          const was = st.p;
          st.p = Math.min(1, st.p + (dt * sp) / duration(r));
          if (was < 0.9 && st.p >= 0.9) { paintAll(st, false); }
          if (st.p >= 1) {
            const bn = banner(st.sim, r, plays[st.i + 1]);
            st.hold = bn ? (bn.big ? 2400 : bn.small ? 1100 : 1700) : 250;
            if (bn && bn.confetti && !reduced()) burst(st, bn.side);
            showBanner(st, bn);
          }
        } else if (st.hold > 0) {
          st.hold -= dt * Math.max(1, sp * 0.75);
        } else if (st.i < plays.length - 1) {
          st.i += 1; st.p = reduced() ? 1 : 0; showBanner(st, null);
          paintAll(st, false);
        } else {
          st.playing = false; renderControls(st); paintAll(st, true);
        }
      }
      stepConfetti(st, dt);
      if (st.visible !== false) draw(st);
      if (st.playing || (st.conf && st.conf.length)) RAF = requestAnimationFrame(tick);
    };
    RAF = requestAnimationFrame(tick);
  }

  function burst(st, side) {
    const { w, h } = st.cv;
    const cols = [st.colours[side] || "#fff", "#ffffff", "#ffd60a", mix(st.colours[side] || "#fff", "#ffffff", 0.4)];
    for (let n = 0; n < 110; n++) {
      st.conf.push({ x: w * (0.2 + Math.random() * 0.6), y: -10 - Math.random() * h * 0.3, vx: (Math.random() - 0.5) * 0.15,
        vy: 0.05 + Math.random() * 0.12, r: Math.random() * 3, vr: (Math.random() - 0.5) * 0.02, s: (4 + Math.random() * 5) * clamp(w / 900, 0.55, 1),
        c: cols[n % cols.length], life: 2600 });
    }
  }
  function stepConfetti(st, dt) {
    if (!st.conf || !st.conf.length) return;
    st.conf.forEach((c) => { c.x += c.vx * dt; c.y += c.vy * dt; c.vy += 0.00012 * dt; c.r += c.vr * dt; c.life -= dt; });
    st.conf = st.conf.filter((c) => c.life > 0 && c.y < st.cv.h + 20);
  }

  function draw(st) {
    if (!st.cv) return;
    const plays = st.game.plays;
    const r = plays[st.i];
    const fr = frame(st, st.i, reduced() ? 1 : st.p);
    let shown = r, at = st.i;
    if (r[KIND] === TOUT || r[KIND] === MARK) {
      let j = st.i + 1;
      while (j < plays.length && (plays[j][KIND] === TOUT || plays[j][KIND] === MARK)) j++;
      if (plays[j]) { shown = plays[j]; at = j; }
    }
    drawField(st, st.geo, shown, at, fr, st.conf);
    // the scoreboard's clock runs with the play
    const clk = st.el.querySelector("#sg-clock");
    if (clk && r) clk.textContent = clockOf(r, lerp(r[CLK], r[CA], clamp(st.p, 0, 1)));
  }

  function showBanner(st, bn) {
    const el = st.el.querySelector("#sg-banner");
    if (!el) return;
    if (!bn) { el.className = "sg-banner"; el.innerHTML = ""; return; }
    const sim = st.sim;
    const codes = [sim.away, sim.home];
    const side = bn.side;
    const faceURL = bn.face != null && bn.face >= 0 ? (sim.faces || {})[String(bn.face)] : "";
    const face = faceURL ? `<span class="sg-face"><img src="${esc(typeof facePreview === "function" ? facePreview(faceURL, 96) : faceURL)}" alt="" loading="eager" decoding="async"></span>` : "";
    el.style.setProperty("--sg-c", side >= 0 ? st.brand[side] : "#888");
    el.className = `sg-banner on${bn.big ? " big" : ""}${bn.small ? " small" : ""}${bn.bad ? " bad" : ""}${bn.good === false ? " miss" : ""}`;
    el.innerHTML = `<div class="sg-ban-in">${side >= 0 ? `<span class="sg-ban-team">${mark(codes[side], 22)}<b>${esc(codes[side])}</b></span>` : ""}
      ${face}<div class="sg-ban-words"><strong>${esc(bn.title)}</strong><small>${esc(bn.sub || "")}</small></div></div>`;
  }

  function renderControls(st) {
    const b = st.el.querySelector('[data-sg="play"]');
    if (b) { b.textContent = st.playing ? "❚❚" : "▶"; b.setAttribute("aria-label", st.playing ? "Pause" : "Play"); }
    // over: the field offers the game again, and the other games
    const s = st.el.querySelector("#sg-start");
    if (s && !st.playing && st.i >= st.game.plays.length - 1 && st.p >= 1) {
      s.hidden = false;
      s.innerHTML = "<span>↻</span>Watch it again";
    }
  }

  /* Everything that changes a play at a time: the scoreboard, the ticker, the
     scrubber, the win chart and the box score. `done` says the play is over
     (its score and lines count). */
  function paintAll(st, done) {
    const plays = st.game.plays;
    const r = plays[st.i];
    const counted = done || st.p >= 0.9 ? st.i : st.i - 1;
    const prevR = counted >= 0 ? plays[counted] : null;
    const sim = st.sim;
    const sh = prevR ? prevR[SH] : 0, sa = prevR ? prevR[SA] : 0;
    // the scoreboard
    const board = st.el.querySelector("#sg-board");
    const away = teamInfo(sim.away), home = teamInfo(sim.home);
    const k = r[KIND];
    const dd = k === KO ? "KICKOFF" : k === XP ? "EXTRA POINT" : k === TWO ? "TWO-POINT TRY" : k === MARK ? (r[YDS] === M_FINAL ? "FINAL" : "")
      : k === TOUT ? "TIMEOUT" : r[DN] ? `${ord(r[DN])} & ${r[YL] + r[DIST] >= 100 ? "GOAL" : r[DIST]}` : "";
    const ball = (side) => (k !== MARK && r[POS] === side ? `<i class="sg-ball" title="Ball">●</i>` : "");
    if (board) {
      board.innerHTML = `<div class="sg-team a" style="--c:${esc(st.brand[0])}">${mark(sim.away, 26)}<span><b>${esc(sim.away)}</b><small>AWAY</small></span><em>${sa}</em>${ball(0)}</div>
        <div class="sg-clockbox">${k === MARK && r[YDS] === M_FINAL ? `<b>FINAL${r[Q] >= 5 ? `/${qText(r[Q])}` : ""}</b><small></small>`
          : `<b>${qText(r[Q])} <span id="sg-clock">${clockOf(r, st.p >= 1 ? r[CA] : r[CLK])}</span></b><small>${esc(dd)}</small>`}</div>
        <div class="sg-team h" style="--c:${esc(st.brand[1])}">${ball(1)}<em>${sh}</em><span><b>${esc(sim.home)}</b><small>HOME</small></span>${mark(sim.home, 26)}</div>`;
    }
    // the ticker
    const tk = st.el.querySelector("#sg-ticker");
    if (tk) {
      const w = words(sim, r, plays[st.i + 1]);
      tk.innerHTML = `<span class="sg-tag ${w.tone}">${esc(w.tag)}</span><span class="sg-text">${esc(w.text)}</span><span class="sg-n">${st.i + 1} / ${plays.length}</span>`;
    }
    const scrub = st.el.querySelector("#sg-scrub");
    if (scrub) scrub.value = String(st.i);
    // the win chart
    const wp = st.el.querySelector("#sg-wp");
    if (wp) {
      const cur = prevR ? prevR[WP] / 1000 : sim.p_home_win;
      wp.innerHTML = `<div class="sg-wp-head"><span>LIVE WIN PROBABILITY</span><span><b style="color:${esc(st.colours[0])}">${esc(sim.away)} ${pct(1 - cur)}</b>
        <b style="color:${esc(st.colours[1])}">${esc(sim.home)} ${pct(cur)}</b></span></div>${wpSVG(st, counted)}`;
    }
    renderBox(st, counted);
    renderBoxScore(st, counted);
    renderControls(st);
    if (done || st.i === plays.length - 1) renderMore(st, counted);
    holdTall(st.el, SG_HOLD, () => holdField(st));
  }

  /* THE BOX SCORE, AS THE LIVE PAGE'S IS (Ethan, 2026-12-01: "a full player stat chart ... like what we have for the
     live page. It's a normal stat chart"): each team's passing, rushing, receiving, defence and kicking, drawn by the
     live page's own card (detail.js gpBoxCardHTML), building as the game plays. Beside it, the same chart for every
     player's typical line across all the games played. */
  const pctx = (a, b) => (b ? ((100 * a) / b).toFixed(1) : "0.0");
  const avg1 = (a, b) => (b ? (a / b).toFixed(1) : "0.0");
  function rating(s) {
    if (!s.pa) return "0.0";
    const c = clamp((s.pc / s.pa - 0.3) * 5, 0, 2.375), y = clamp((s.py / s.pa - 3) * 0.25, 0, 2.375);
    const t = clamp((s.ptd / s.pa) * 20, 0, 2.375), i = clamp(2.375 - (s.pint / s.pa) * 25, 0, 2.375);
    return (((c + y + t + i) / 6) * 100).toFixed(1);
  }
  function gameGroups(sim, box, side) {
    const ro = sim.roster || [];
    const mine = [];
    box.forEach((s, i) => { if (ro[i] && ro[i][1] === side) mine.push([i, s]); });
    const nm = (i) => ro[i][0], ps = (i) => (ro[i][2] === "DEF" ? "" : ro[i][2]);
    const grp = (key, title, labels, rows) => (rows.length ? { key: `sim-${side}-${key}`, title, labels, rows } : null);
    const by = (f) => (a, b) => f(b[1]) - f(a[1]);
    return [
      grp("pass", "Passing", ["C/ATT", "YDS", "AVG", "TD", "INT", "SACKS", "RTG"], mine.filter(([, s]) => s.pa).sort(by((s) => s.pa))
        .map(([i, s]) => ({ name: nm(i), pos: ps(i), cells: [`${s.pc}/${s.pa}`, s.py, avg1(s.py, s.pa), s.ptd, s.pint, `${s.sk}-${s.sky}`, rating(s)] }))),
      grp("rush", "Rushing", ["CAR", "YDS", "AVG", "TD", "LONG"], mine.filter(([, s]) => s.ra).sort(by((s) => s.ry))
        .map(([i, s]) => ({ name: nm(i), pos: ps(i), cells: [s.ra, s.ry, avg1(s.ry, s.ra), s.rtd, s.rl == null ? 0 : s.rl] }))),
      grp("rec", "Receiving", ["REC", "YDS", "AVG", "TD", "LONG", "TGTS"], mine.filter(([, s]) => s.tg).sort(by((s) => s.recy * 10 + s.rec))
        .map(([i, s]) => ({ name: nm(i), pos: ps(i), cells: [s.rec, s.recy, avg1(s.recy, s.rec), s.rectd, s.recl == null ? 0 : s.recl, s.tg] }))),
      grp("def", "Defense", ["TOT", "SOLO", "SACKS", "TFL", "PD", "QB HTS", "INT"],
        mine.filter(([, s]) => s.solo + s.ast + s.dsk + s.pd + s.qbh + s.dint).sort(by((s) => (s.solo + s.ast) * 10 + s.dsk * 5 + s.dint * 5 + s.pd))
          .map(([i, s]) => ({ name: nm(i), pos: ps(i), cells: [s.solo + s.ast, s.solo, s.dsk, s.tfl, s.pd, s.qbh, s.dint] }))),
      grp("kick", "Kicking", ["FG", "PCT", "LONG", "XP", "PTS"], mine.filter(([, s]) => s.fga || s.xpa)
        .map(([i, s]) => ({ name: nm(i), pos: ps(i), cells: [`${s.fgm}/${s.fga}`, pctx(s.fgm, s.fga), s.fgl || 0, `${s.xpm}/${s.xpa}`, 3 * s.fgm + s.xpm] }))),
    ].filter(Boolean);
  }
  // Every player's typical line across the games played: the median, and the average for scores and turnovers; a
  // defender's is his own over his last games, his tackles scaled to this game's expected snaps.
  function allGroups(sim, side) {
    const mine = (sim.players || []).filter((p) => p.side === side);
    const L = (p, k, q) => ((p.lines[k] || {})[q] == null ? 0 : p.lines[k][q]);
    const m1 = (p, k) => (Number(L(p, k, "mean")) || 0).toFixed(1);
    const grp = (key, title, labels, rows) => (rows.length ? { key: `simall-${side}-${key}`, title, labels, rows } : null);
    const tdc = (p) => (p.td != null ? pct(p.td) : "—");
    const opp = (sim.players || []).filter((p) => p.side !== side);
    const events = opp.reduce((a, p) => a + (Number(L(p, "rush_att", "mean")) || 0) + (Number(L(p, "receptions", "mean")) || 0), 0);
    const dfs = ((sim.defense || [])[side] || []).slice();
    const tkAll = dfs.reduce((a, d) => a + d[1], 0) || 1;
    // the combined tackles a run or catch brings to the men the sim seats (engine/simgame: TACKLES_PER_PLAY times
    // LISTED_TACKLES); a sim from before it, the same
    const tkRate = Number(sim.tackle_rate) || 1.29;
    const ro = sim.roster || [];
    return [
      grp("pass", "Passing", ["C/ATT", "YDS", "RANGE", "TD", "INT"], mine.filter((p) => p.lines.pass_att).sort((a, b) => L(b, "pass_att", "mean") - L(a, "pass_att", "mean"))
        .map((p) => ({ name: p.name, pos: p.pos, cells: [`${L(p, "pass_cmp", "p50")}/${L(p, "pass_att", "p50")}`, L(p, "pass_yds", "p50"),
          `${L(p, "pass_yds", "p10")}–${L(p, "pass_yds", "p90")}`, m1(p, "pass_td"), m1(p, "pass_int")] }))),
      grp("rush", "Rushing", ["CAR", "YDS", "RANGE", "TD"], mine.filter((p) => p.lines.rush_att && L(p, "rush_att", "mean") >= 0.5)
        .sort((a, b) => L(b, "rush_yds", "mean") - L(a, "rush_yds", "mean"))
        .map((p) => ({ name: p.name, pos: p.pos, cells: [L(p, "rush_att", "p50"), L(p, "rush_yds", "p50"), `${L(p, "rush_yds", "p10")}–${L(p, "rush_yds", "p90")}`, m1(p, "rush_td")] }))),
      grp("rec", "Receiving", ["REC", "YDS", "RANGE", "TGTS", "TD %"], mine.filter((p) => p.lines.targets && L(p, "targets", "mean") >= 0.5)
        .sort((a, b) => L(b, "rec_yds", "mean") - L(a, "rec_yds", "mean"))
        .map((p) => ({ name: p.name, pos: p.pos, cells: [L(p, "receptions", "p50"), L(p, "rec_yds", "p50"), `${L(p, "rec_yds", "p10")}–${L(p, "rec_yds", "p90")}`,
          L(p, "targets", "p50"), tdc(p)] }))),
      grp("def", "Defense", ["TOT", "SACKS", "INT", "PD"], dfs.filter((d) => ro[d[0]]).slice(0, 12)
        .map((d) => ({ name: ro[d[0]][0], pos: "", cells: [((d[1] / tkAll) * events * tkRate).toFixed(1), d[2].toFixed(2), d[3].toFixed(2), d[4].toFixed(2)] }))),
      grp("kick", "Kicking", ["FG", "XP"], mine.filter((p) => p.pos === "K")
        .map((p) => ({ name: p.name, pos: p.pos, cells: [m1(p, "fg_made"), m1(p, "xp_made")] }))),
    ].filter(Boolean);
  }
  function renderBoxScore(st, upto) {
    const el = st.el.querySelector("#sg-boxscore");
    if (!el) return;
    if (typeof gpBoxCardHTML !== "function") {
      // the live page's card lives with the game page (detail.js): fetched once, then drawn
      if (!st._bxsAsked && typeof loadRoom === "function") {
        st._bxsAsked = true;
        loadRoom("js/detail.js", "css/detail.css").then((ok) => { if (ok && ACTIVE === st) holdField(st); });
      }
      return;
    }
    const sim = st.sim, mode = st.bxs || "game";
    st._bxsUpto = upto;
    if (mode === "all" && el.dataset.mode === "all") return;        // the same across the game: drawn once
    el.dataset.mode = mode;
    const box = mode === "game" ? boxThrough(st.game.plays, upto) : null;
    const card = (side) => gpBoxCardHTML(LG, [sim.away, sim.home][side], mode === "game" ? gameGroups(sim, box, side) : allGroups(sim, side), true)
      || `<div class="card sg-bxs-none"><p class="sg-quiet">No plays for ${esc([sim.away, sim.home][side])} yet.</p></div>`;
    const n = Number(sim.trials || 10000).toLocaleString();
    el.innerHTML = `<div class="sg-bxs-head"><h4>Box score</h4><div class="sg-bxs-tabs" role="tablist" aria-label="Which box score">
        <button type="button" role="tab" data-sg-bxs="game" aria-selected="${mode === "game"}" class="${mode === "game" ? "on" : ""}">This game</button>
        <button type="button" role="tab" data-sg-bxs="all" aria-selected="${mode === "all"}" class="${mode === "all" ? "on" : ""}">Across all ${n}</button></div></div>
      <div class="sg-bxs-cards">${card(0)}${card(1)}</div>
      <p class="sg-quiet">${mode === "game" ? "The game on the field, play by play: it fills in as the game is played."
        : `Each player's typical line across the ${n} games: the median, the 10th to 90th percentile of his yards, and his
          average touchdowns and interceptions. A defender's line is his own over his last eight games, his tackles scaled to
          this game's expected plays.`}</p>`;
    el.querySelectorAll("[data-sg-bxs]").forEach((b) => b.addEventListener("click", () => {
      st.bxs = b.getAttribute("data-sg-bxs");
      renderBoxScore(st, st._bxsUpto == null ? st.i : st._bxsUpto);
    }));
  }

  function renderBox(st, upto) {
    const el = st.el.querySelector("#sg-box");
    if (!el) return;
    const sim = st.sim;
    const box = boxThrough(st.game.plays, upto);
    const ro = sim.roster || [];
    const byMean = (stat) => (a, b) => (((b.lines[stat] || {}).mean) || 0) - (((a.lines[stat] || {}).mean) || 0);
    const players = sim.players || [];
    const side = (o) => {
      const mine = players.filter((p) => p.side === o);
      const qb = mine.filter((p) => p.pos === "QB").sort(byMean("pass_att"))[0];
      const backs = mine.filter((p) => p.pos !== "QB" && p.pos !== "K").sort(byMean("rush_att")).slice(0, 2);
      const catches = mine.filter((p) => p.pos !== "QB" && p.pos !== "K").sort(byMean("rec_yds")).slice(0, 3);
      const rows = [];
      const line = (label, p, text, td) => rows.push(`<div class="sg-bx-row${td ? " td" : ""}${st.follow === p.i ? " on" : ""}" data-sg-follow="${p.i}"
        role="button" tabindex="0" aria-pressed="${st.follow === p.i}" title="Follow ${esc(p.name)}"><small>${label}</small><b>${esc(short(p.name).replace(/^(\w)\./, "$1."))}</b><span>${text}</span></div>`);
      if (qb) {
        const s = box.get(qb.i) || {};
        line("PASS", qb, `${s.pc || 0}/${s.pa || 0} · ${s.py || 0} YDS${s.ptd ? ` · ${s.ptd} TD` : ""}${s.pint ? ` · ${s.pint} INT` : ""}`, s.ptd || 0);
      }
      const shownRush = new Set();
      backs.forEach((p) => { const s = box.get(p.i) || {}; shownRush.add(p.i); line("RUSH", p, `${s.ra || 0} CAR · ${s.ry || 0} YDS${s.rtd ? ` · ${s.rtd} TD` : ""}`, s.rtd || 0); });
      if (qb) { const s = box.get(qb.i) || {}; if ((s.ra || 0) >= 3 || s.rtd) line("RUSH", qb, `${s.ra || 0} CAR · ${s.ry || 0} YDS${s.rtd ? ` · ${s.rtd} TD` : ""}`, s.rtd || 0); }
      const shownRec = new Set();
      catches.forEach((p) => { const s = box.get(p.i) || {}; shownRec.add(p.i); line(p.pos === "TE" ? "TE" : p.pos === "RB" ? "REC" : "WR", p, `${s.rec || 0} REC · ${s.recy || 0} YDS${s.rectd ? ` · ${s.rectd} TD` : ""}`, s.rectd || 0); });
      // anyone else who scores joins the list
      box.forEach((s, pi) => {
        if (!ro[pi] || ro[pi][1] !== o) return;
        const p = { i: pi, name: ro[pi][0], pos: ro[pi][2] };
        if (s.rtd && !shownRush.has(pi) && p.pos !== "QB") line("RUSH", p, `${s.ra} CAR · ${s.ry} YDS · ${s.rtd} TD`, 1);
        if (s.rectd && !shownRec.has(pi)) line("REC", p, `${s.rec} REC · ${s.recy} YDS · ${s.rectd} TD`, 1);
      });
      const kick = players.find((p) => p.side === o && p.pos === "K");
      if (kick) { const s = box.get(kick.i) || {}; if (s.fga || s.xpm) line("KICK", kick, `${s.fgm || 0}/${s.fga || 0} FG · ${s.xpm || 0} XP`, 0); }
      return rows.join("");
    };
    el.innerHTML = `<div class="sg-bx-title">LIVE BOX SCORE</div>
      <div class="sg-bx-team" style="--c:${esc(st.brand[0])}">${mark(sim.away, 18)}<b>${esc(sim.away)}</b></div>${side(0)}
      <div class="sg-bx-team" style="--c:${esc(st.brand[1])}">${mark(sim.home, 18)}<b>${esc(sim.home)}</b></div>${side(1)}${
      picksNowHTML(sim, box, upto >= st.game.plays.length - 1)}`;
  }
  /* OUR PICKS IN THIS GAME (2026-12-02): each pick we post on the game, followed through the game on the field — his
     number so far against the line, and once this game has settled it, won or lost (an over once it clears the line,
     an under once it passes it, the rest at the final). One game of the 10,000: the share of all of them in which each
     came in is in the table under the field. */
  const PICK_STAT = { pass_yds: (s) => s.py, pass_att: (s) => s.pa, pass_cmp: (s) => s.pc, pass_td: (s) => s.ptd,
    pass_int: (s) => s.pint, rush_yds: (s) => s.ry, rush_att: (s) => s.ra, receptions: (s) => s.rec,
    rec_yds: (s) => s.recy, rush_rec_yds: (s) => (s.ry || 0) + (s.recy || 0),
    pass_rush_yds: (s) => (s.py || 0) + (s.ry || 0), anytime_td: (s) => (s.rtd || 0) + (s.rectd || 0) };
  const nameKey = (n) => String(n || "").toLowerCase().replace(/[^a-z]/g, "");
  function picksNowHTML(sim, box, done) {
    const ro = sim.roster || [];
    const idx = new Map(ro.map((r, i) => [nameKey(r[0]), i]));
    const rows = (sim.props || []).map((r) => {
      const f = PICK_STAT[r.market], i = idx.get(nameKey(r.player));
      const line = r.market === "anytime_td" ? 0.5 : Number(r.line);
      if (!f || i == null || !Number.isFinite(line)) return "";
      // a no is an under (7 December 2026: a scorer's no read as his yes everywhere)
      const v = Number(f(box.get(i) || {}) || 0), under = /^(under|no)$/i.test(String(r.side || "").trim());
      const state = v > line ? (under ? "miss" : "hit") : !done ? "" : v === line ? "push" : under ? "hit" : "miss";
      const what = r.market === "anytime_td" ? (under ? "No TD" : "Anytime TD") : `${under ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      const now = r.market === "anytime_td" ? (v ? `${v} TD` : "—") : `${v}`;
      // the man as the box score names him (the board may spell him another way)
      return `<div class="sg-bx-row sg-pk${state ? ` ${state}` : ""}"><small>${esc(what.toUpperCase())}</small><b>${
        esc(short(ro[i][0]))}</b><span>${esc(now)}${state === "hit" ? " ✓" : state === "miss" ? " ✗" : ""}</span></div>`;
    }).filter(Boolean);
    return rows.length ? `<div class="sg-bx-title sg-pk-title">OUR PICKS IN THIS GAME</div>${rows.join("")}` : "";
  }

  /* Under the field: the scoring so far, the drives, the key moments once the
     game is over, and what the 10,000 games said. */
  /* THE SAME PARTS ON EVERY LEAGUE'S PAGE (7 December 2026; Ethan: "every sports sim page looks a little different,
     but we should be using all the same shit, and it should all look the same"). Basketball's, hockey's and baseball's
     pages carry a line score and the night's best; football's had neither. The line score: each quarter's points off
     the plays (an overtime column once one is played), the total the score so far. */
  function lineScoreHTML(st, upto) {
    const sim = st.sim, plays = st.game.plays, codes = [sim.away, sim.home];
    const ends = [];
    let last = [0, 0], maxQ = 4;
    for (let j = 0; j <= upto && j < plays.length; j++) {
      const r = plays[j];
      maxQ = Math.max(maxQ, r[Q]);
      ends[r[Q]] = [r[SA], r[SH]];
      last = [r[SA], r[SH]];
    }
    const byQ = [];
    let prev = [0, 0];
    for (let q = 1; q <= maxQ; q++) {
      if (!ends[q]) { byQ.push(null); continue; }
      byQ.push([ends[q][0] - prev[0], ends[q][1] - prev[1]]);
      prev = ends[q];
    }
    const heads = byQ.map((_, k) => `<th class="num">${esc(qText(k + 1))}</th>`).join("");
    const row = (o) => `<tr><td><b>${esc(codes[o])}</b></td>${byQ.map((x) => `<td class="num">${x ? x[o] : ""}</td>`).join("")}<td class="num"><b>${last[o]}</b></td></tr>`;
    return `<section class="sg-panel"><h4>Line score</h4><table class="sg-table"><thead><tr><th></th>${heads}<th class="num">T</th></tr></thead>
      <tbody>${row(0)}${row(1)}</tbody></table></section>`;
  }
  /* THE GAME'S BEST, by the box score's own sum (as basketball's and baseball's and hockey's three stars): yards,
     scores, catches and turnovers for the offense, sacks, takeaways and stops for the defense, kicks for the kicker. */
  function bestHTML(st, upto) {
    const sim = st.sim, codes = [sim.away, sim.home];
    const box = boxThrough(st.game.plays, upto);
    const byIdx = new Map((sim.players || []).map((p) => [p.i, p]));
    const scored = [];
    box.forEach((x, i) => {
      const p = byIdx.get(i);
      if (!p) return;
      const v = x.py / 25 + 4 * x.ptd - 2 * x.pint + x.ry / 10 + 6 * x.rtd + x.recy / 10 + 6 * x.rectd + 0.5 * x.rec
        + 2 * x.dsk + 3 * x.dint + 6 * x.dtd + 2 * x.ff + 0.5 * x.solo + 0.25 * x.ast + 0.5 * x.pd + 3 * x.fgm + x.xpm;
      scored.push([v, i]);
    });
    scored.sort((a, b) => b[0] - a[0]);
    const lineOf = (x) => {
      const bits = [];
      if (x.pa) bits.push(`${x.pc}/${x.pa}, ${x.py} pass yds${x.ptd ? `, ${x.ptd} TD` : ""}${x.pint ? `, ${x.pint} INT` : ""}`);
      if (x.ra >= 3 || x.rtd) bits.push(`${x.ra} car, ${x.ry} yds${x.rtd ? `, ${x.rtd} TD` : ""}`);
      if (x.rec) bits.push(`${x.rec} rec, ${x.recy} yds${x.rectd ? `, ${x.rectd} TD` : ""}`);
      if (x.dsk || x.dint || x.solo + x.ast >= 5) {
        bits.push([x.solo + x.ast ? `${x.solo + x.ast} tackles` : "", x.dsk ? `${x.dsk} sack${x.dsk === 1 ? "" : "s"}` : "",
          x.dint ? `${x.dint} INT` : ""].filter(Boolean).join(", "));
      }
      if (x.fga || x.xpa) bits.push(`${x.fgm}/${x.fga} FG, ${x.xpm} XP`);
      return bits.join(" · ");
    };
    const rows = scored.slice(0, 3).filter(([v]) => v > 0).map(([, i], n) => {
      const p = byIdx.get(i), x = box.get(i);
      return `<li><span class="srk-star">${"★".repeat(3 - n)}</span><b>${esc(p.name)}</b> <small>${esc(codes[p.side])} · ${esc(p.pos)} · ${esc(lineOf(x))}</small></li>`;
    }).join("");
    return rows ? `<section class="sg-panel"><h4>Best in the game <small>by the box score's own sum</small></h4><ol class="sg-list srk-stars">${rows}</ol></section>` : "";
  }

  function renderMore(st, upto) {
    const el = st.el.querySelector("#sg-more");
    if (!el) return;
    const sim = st.sim, plays = st.game.plays;
    const over = upto >= plays.length - 1;
    // scoring plays so far
    const scores = [];
    for (let j = 0; j <= upto; j++) {
      const r = plays[j], pr = j ? plays[j - 1] : null;
      const before = pr ? pr[SH] + pr[SA] : 0;
      if (r[SH] + r[SA] > before && r[KIND] !== XP && r[KIND] !== TWO) {
        const w = words(sim, r, plays[j + 1]);
        const side = r[FL] & F.DEF || r[FL] & F.SAFETY ? 1 - r[POS] : r[POS];
        scores.push(`<li><span class="sg-sc-q">${qText(r[Q])} ${clockOf(r, r[CA])}</span><span class="sg-sc-t" style="--c:${esc(st.brand[side])}">${esc([sim.away, sim.home][side])}</span>
          <span class="sg-sc-w">${esc(w.text)}</span><span class="sg-sc-s">${r[SA]}–${r[SH]}</span></li>`);
      }
    }
    // the drives so far
    const drives = [];
    let cur = null;
    for (let j = 0; j <= upto; j++) {
      const r = plays[j];
      if (![RUN, PASS, INC, SACK, INT, KNEEL, SPIKE, PUNT, FG].includes(r[KIND])) continue;
      if (!cur || cur.pos !== r[POS]) {
        if (cur) drives.push(cur);
        cur = { pos: r[POS], start: r, plays: 0, yds: 0, end: "", q: r[Q], clk: r[CLK] };
      }
      if (r[KIND] !== PUNT && r[KIND] !== FG) { cur.plays++; cur.yds += r[KIND] === INT ? 0 : r[YDS]; }
      cur.last = r;
      const fl = r[FL];
      cur.end = r[KIND] === PUNT ? "Punt" : r[KIND] === FG ? (fl & F.GOOD ? "Field goal" : "Missed FG") : fl & F.TD && !(fl & F.DEF) ? "Touchdown"
        : r[KIND] === INT ? "Interception" : fl & F.FUM && fl & F.TURN ? "Fumble" : fl & F.DOWNS ? "Downs" : fl & F.SAFETY ? "Safety" : r[KIND] === KNEEL ? "End of half" : cur.end;
    }
    if (cur) drives.push(cur);
    const driveRows = drives.slice(-8).reverse().map((d) => {
      const secs = Math.max(0, (d.q === d.last[Q] ? d.clk - d.last[CA] : d.clk + (900 - d.last[CA])));
      return `<li><span class="sg-sc-t" style="--c:${esc(st.brand[d.pos])}">${esc([sim.away, sim.home][d.pos])}</span>
        <span>${d.plays} play${d.plays === 1 ? "" : "s"} · ${d.yds} yds · ${clockText(secs)}</span><b class="${/Touchdown|Field goal/.test(d.end) ? "up" : /Interception|Fumble|Downs|Missed|Safety/.test(d.end) ? "down" : ""}">${esc(d.end || "…")}</b></li>`;
    }).join("");
    // key moments, once it is over: the five biggest swings
    let moments = "";
    if (over) {
      const sw = [];
      let w0 = sim.p_home_win * 1000;
      plays.forEach((r, j) => {
        if (r[KIND] === TOUT || r[KIND] === MARK) return;
        sw.push([Math.abs(r[WP] - w0), j, r[WP] - w0]); w0 = r[WP];
      });
      sw.sort((a, b) => b[0] - a[0]);
      moments = sw.slice(0, 5).filter((x) => x[0] >= 40).map(([, j, d]) => {
        const r = plays[j];
        const w = words(sim, r, plays[j + 1]);
        const who = d > 0 ? 1 : 0;
        return `<li><button type="button" class="sg-moment" data-sg-at="${j}"><span class="sg-sc-q">${qText(r[Q])} ${clockOf(r, r[CLK])}</span>
          <span class="sg-sc-w">${esc(w.text)}</span><b style="color:${esc(st.colours[who])}">${esc([sim.away, sim.home][who])} +${Math.round(Math.abs(d) / 10)}%</b></button></li>`;
      }).join("");
    }
    el.innerHTML = `<div class="sg-grid">
        ${lineScoreHTML(st, upto)}
        <section class="sg-panel"><h4>Scoring</h4>${scores.length ? `<ol class="sg-list">${scores.join("")}</ol>` : `<p class="sg-quiet">No points yet.</p>`}</section>
        <section class="sg-panel"><h4>Drives <small>newest first</small></h4>${driveRows ? `<ol class="sg-list">${driveRows}</ol>` : `<p class="sg-quiet">The opening kickoff is next.</p>`}</section>
        ${moments ? `<section class="sg-panel"><h4>Key moments <small>the biggest swings in win probability — tap to see the play</small></h4><ol class="sg-list">${moments}</ol></section>` : ""}
        ${over ? bestHTML(st, upto) : ""}
      </div>
      ${statsHTML(st)}`;
    el.querySelectorAll("[data-sg-at]").forEach((b) => b.addEventListener("click", () => {
      pause(st); st.i = Number(b.getAttribute("data-sg-at")) || 0; st.p = 0; play(st);
    }));
  }

  // ---- what the 10,000 games said ----------------------------------------------------------
  function statsHTML(st) {
    if (st._stats) return st._stats;
    const sim = st.sim;
    const codes = [sim.away, sim.home];
    const [ca, ch] = st.brand;
    const hw = sim.p_home_win, aw = 1 - hw;
    const spread = Number(sim.spread), total = Number(sim.total);
    const favHome = spread <= 0;
    const coverText = favHome ? `${sim.home} ${spread.toFixed(1)}` : `${sim.away} ${(-spread).toFixed(1)}`;
    const coverP = favHome ? sim.p_home_cover : 1 - sim.p_home_cover - (sim.p_push || 0);
    const tileCells = [
      [`${sim.away} wins`, pct(aw, 1), ca], [`${sim.home} wins`, pct(hw, 1), ch],
      [`${coverText} covers`, pct(coverP, 1), ""], [`Over ${total.toFixed(1)}`, pct(sim.p_over, 1), ""],
      ["Overtime", pct(sim.p_ot, 1), ""],
      [`${(sim.p_first || {}).home >= (sim.p_first || {}).away ? sim.home : sim.away} scores first`,
        pct(Math.max((sim.p_first || {}).home || 0, (sim.p_first || {}).away || 0), 1), ""],
      // who leads at the half (7 December 2026: every league's page says it; a file played before has none)
      ...(sim.first_half ? [[`${(sim.first_half.home || 0) >= (sim.first_half.away || 0) ? sim.home : sim.away} leads at the half`,
        pct(Math.max(sim.first_half.home || 0, sim.first_half.away || 0), 1), ""]] : []),
    ].map(([t, v, c]) => `<div class="sg-tile"${c ? ` style="--c:${esc(c)}"` : ""}><b>${v}</b><small>${esc(t)}</small></div>`).join("");
    // the margins, as bars: the home side's wins to the right
    const hist = sim.margin_hist || [];
    const n = hist.reduce((a, b) => a + b, 0) || 1;
    const top = Math.max(...hist, 1);
    const shown = st.game.home - st.game.away;
    const bars = hist.map((c, j) => {
      const m = j - 30;
      const hgt = (c / top) * 100;
      const col = m > 0 ? ch : m < 0 ? ca : "#9aa";
      return `<span class="sg-bar${m === clamp(shown, -30, 30) ? " here" : ""}" style="height:${hgt.toFixed(1)}%;--c:${esc(col)}" title="${m > 0 ? `${sim.home} by ${m}` : m < 0 ? `${sim.away} by ${-m}` : "Tied"}: ${pct(c / n, 1)}"></span>`;
    }).join("");
    const lineAt = clamp(-spread, -30, 30);
    // the totals, as bars (three points a bar, as basketball's): over the line in green, the shown game lit
    const th = (sim.total_hist || []).slice().sort((a, b) => a[0] - b[0]);
    const tt = Math.max(...th.map(([, c]) => c), 1), ntt = th.reduce((a, [, c]) => a + c, 0) || 1;
    const gameTotal = st.game.home + st.game.away;
    const tbars = th.map(([b, c]) => `<span class="sg-bar${gameTotal >= b && (gameTotal < b + 3 || b >= 90) ? " here" : ""}" style="height:${(c / tt * 100).toFixed(1)}%;--c:${b + 1.5 > total ? "#4ade80" : "#9aa"}"
        title="${b}–${b + 2} points: ${pct(c / ntt, 1)}"></span>`).join("");
    const finals = (sim.finals || []).slice(0, 6).map(([a, h, c]) => `<li><b>${esc(sim.away)} ${a} – ${h} ${esc(sim.home)}</b><span>${pct(c / (sim.trials || 1), 1)}</span></li>`).join("");
    // the players' ranges
    const pl = (sim.players || []).filter((p) => p.pos !== "K");
    const range = (l) => (l ? `${l.p50} <small>(${l.p10}–${l.p90})</small>` : "—");
    const rows = (o) => pl.filter((p) => p.side === o).sort((a, b) => {
      const v = (p) => (p.lines.pass_yds || {}).mean * 2 || (p.lines.rec_yds || {}).mean || 0 + (p.lines.rush_yds || {}).mean || 0;
      return ((b.lines.pass_yds || {}).mean || 0) * 3 + ((b.lines.rush_yds || {}).mean || 0) + ((b.lines.rec_yds || {}).mean || 0)
        - (((a.lines.pass_yds || {}).mean || 0) * 3 + ((a.lines.rush_yds || {}).mean || 0) + ((a.lines.rec_yds || {}).mean || 0)) || v(b) - v(a);
    }).slice(0, 6).map((p) => {
      const L = p.lines;
      const main = p.pos === "QB" ? `Pass yds ${range(L.pass_yds)}` : ((L.rec_yds || {}).mean || 0) >= ((L.rush_yds || {}).mean || 0)
        ? `Rec yds ${range(L.rec_yds)} · Rec ${range(L.receptions)}` : `Rush yds ${range(L.rush_yds)} · Car ${range(L.rush_att)}`;
      return `<tr><td><b>${esc(short(p.name))}</b> <small>${esc(p.pos)}</small></td><td>${main}</td><td class="num">${p.td == null ? "—" : pct(p.td)}</td></tr>`;
    }).join("");
    // the board's picks on this game, counted across the games played
    const props = (sim.props || []).slice().sort((a, b) => (b.hit || 0) - (a.hit || 0));
    const propRows = props.map((r) => {
      const side = String(r.side || "").toLowerCase(), down = side === "under" || side === "no";
      const what = r.market === "anytime_td" ? (down ? "No TD" : "Anytime TD") : `${down ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      const ours = r.hit_prob != null ? pct(r.hit_prob) : "—";
      const tone = r.hit >= 0.55 ? "up" : r.hit < 0.45 ? "down" : "";
      return `<tr><td><b>${esc(short(r.player))}</b> <small>${esc(r.team || "")}</small></td><td>${esc(what)}<small class="sg-kindtag">${r.kind === "edge" ? "Edge" : "Most likely"}</small>${losesHTML(r)}</td>
        <td class="num">${ours}</td><td class="num ${tone}"><b>${pct(r.hit)}</b></td></tr>`;
    }).join("");
    // the game's posted parlays, each counted across the games played: every leg in the same game
    const TICKET = { threes: "Three-leg parlay", twos: "Two-leg parlay", scorers: "Touchdown pair" };
    const legDown = (l) => /^(under|no)$/i.test(String(l.side || "").trim());
    const legWords = (l) => (l.market === "anytime_td" ? `${short(l.player)} ${legDown(l) ? "no TD" : "anytime TD"}`
      : `${short(l.player)} ${legDown(l) ? "under" : "over"} ${l.line} ${MARKET[l.market] || l.market}`);
    const parlayRows = (sim.parlays || []).map((t) => `<tr><td><b>${esc(`${TICKET[t.kind] || "Parlay"} ${t.n}`)}</b>
        <small class="sg-legs">${(t.legs || []).map((l) => esc(legWords(l))).join(" · ")}</small></td>
        <td class="num">${t.joint != null ? pct(t.joint) : "—"}</td><td class="num"><b>${pct(t.hit)}</b></td>
        <td class="num">${pct(t.apart)}</td></tr>`).join("");
    // who's guarding who: each side's wide receivers and the corner they meet most (engine/simgame._seat_coverage)
    const SPOT = { LCB: "left corner", RCB: "right corner", NB: "slot corner" };
    const byIdx = new Map((sim.players || []).map((p) => [p.i, p]));
    const guardRows = (o) => ((sim.coverage || [])[o] || []).map((g) => ({ g, p: byIdx.get(g.r) }))
      .filter((x) => x.p).sort((a, b) => ((b.p.lines.rec_yds || {}).mean || 0) - ((a.p.lines.rec_yds || {}).mean || 0))
      .slice(0, 4).map(({ g, p }) => {
        const allowed = g.tg ? `has allowed ${pct(g.cmp)} caught, ${Number(g.ypt).toFixed(1)} yds a target (${g.tg} targets)`
          : "no targets on him yet";
        const tone = g.lift >= 0.03 ? "up" : g.lift <= -0.03 ? "down" : "";
        return `<tr><td><b>${esc(short(p.name))}</b> <small>${esc(p.pos)}</small></td>
          <td><b>${esc(short(g.cb))}</b> <small>${esc(SPOT[g.spot] || g.spot)}, ${pct(g.share)} of his throws</small>
            <br><small>${allowed}</small></td><td class="num ${tone}">${range(p.lines.rec_yds)}</td></tr>`;
      }).join("");
    const guardTable = (o) => {
      const body = guardRows(o);
      return body ? `<section class="sg-panel"><h4>${esc(teamInfo(codes[o]).nick)} receivers, ${esc(teamInfo(codes[1 - o]).nick)} corners</h4>
        <table class="sg-table"><thead><tr><th>Receiver</th><th>Corner on him most</th>
        <th class="num">Rec yds in the sim</th></tr></thead><tbody>${body}</tbody></table></section>` : "";
    };
    const guard = (sim.coverage || []).length ? `<h4>Who's guarding who <small>each wide receiver against
      the corners on the side he is thrown to; a corner who has allowed more lifts his catches and yards in the sim, one
      who has allowed less holds them down (half the difference, the board's own number still setting a priced
      man's)</small></h4><div class="sg-grid">${guardTable(0)}${guardTable(1)}</div>` : "";
    st._stats = `<div class="sg-said">
      <h4>What the ${Number(sim.trials || 10000).toLocaleString()} games said</h4>
      <div class="sg-tiles">${tileCells}</div>
      <div class="sg-grid">
        <section class="sg-panel"><h4>Final margin <small>each bar a final margin; the shown game is lit; the dashed line is the spread</small></h4>
          <div class="sg-hist" role="img" aria-label="How often each final margin came up">${bars}
            <i class="sg-hist-line" style="left:${((lineAt + 30.5) / 61 * 100).toFixed(2)}%"></i></div>
          <div class="sg-hist-ax"><span>${esc(codes[0])} by 30+</span><span>tied</span><span>${esc(codes[1])} by 30+</span></div>
          <p class="sg-quiet">Our final (the typical game): ${esc(sim.away)} ${typOf(sim)[0]}, ${esc(sim.home)} ${typOf(sim)[1]} · average ${sim.points.away.toFixed(1)}–${sim.points.home.toFixed(1)}
            (the line says ${sim.implied.away.toFixed(1)}–${sim.implied.home.toFixed(1)})</p></section>
        ${tbars ? `<section class="sg-panel"><h4>Total points <small>over ${total.toFixed(1)} in green; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each total came up">${tbars}</div>
          <div class="sg-hist-ax"><span>${th[0][0]}</span><span>${total.toFixed(1)}</span><span>${th[th.length - 1][0] + 2}</span></div></section>` : ""}
        <section class="sg-panel"><h4>Most common finals</h4><ol class="sg-finals">${finals}</ol></section>
      </div>
      <div class="sg-grid">
        <section class="sg-panel"><h4>${esc(teamInfo(sim.away).nick)} in the sim <small>median (10th–90th), touchdown chance</small></h4><table class="sg-table"><tbody>${rows(0)}</tbody></table></section>
        <section class="sg-panel"><h4>${esc(teamInfo(sim.home).nick)} in the sim <small>median (10th–90th), touchdown chance</small></h4><table class="sg-table"><tbody>${rows(1)}</tbody></table></section>
      </div>
      ${guard}
      ${propRows ? `<section class="sg-panel sg-props"><h4>Our picks on this game, across the ${Number(sim.trials || 10000).toLocaleString()} games
        <small>our chance beside the share of simulated games the pick came in</small></h4>
        <table class="sg-table"><thead><tr><th>Player</th><th>Pick</th><th class="num">Our chance</th><th class="num">In the sim</th></tr></thead><tbody>${propRows}</tbody></table></section>` : ""}
      ${parlayRows ? `<section class="sg-panel sg-props"><h4>This game's parlays, across the ${Number(sim.trials || 10000).toLocaleString()} games
        <small>our chance for each ticket beside the share of simulated games in which every leg came in; apart: the
        legs' own shares multiplied, as if one leg said nothing of another</small></h4>
        <table class="sg-table"><thead><tr><th>Ticket</th><th class="num">Our chance</th><th class="num">In the sim</th>
        <th class="num">Apart</th></tr></thead><tbody>${parlayRows}</tbody></table></section>` : ""}
    </div>`;
    return st._stats;
  }

  function renderStatic() { /* the tabs and controls are drawn by build; kept for symmetry */ }

  // ---- THE SIM GAMES PAGE (app.js renderSim: #sim lists the games, #sim/<league>/<game> plays one) -------------
  /* Ethan, 2026-12-01: "users should be able too go use that sim game feature at any point ... the simulation page
     will be its own separate page, the tab menu that you can select, and there'll be a list of every game that you
     can simulate." The list is the league's board: every game, when it starts and its line, and for a member what the
     10,000 games said (simgame_build's index). Each game opens a page of its own with the viewer on it. */
  const INDEX_NAME = { nfl: "nfl_simindex.json", cfb: "cfb_simindex.json", nhl: "nhl_simindex.json",
    nba: "nba_simindex.json", cbb: "cbb_simindex.json", ufc: "ufc_simindex.json", mlb: "mlb_simindex.json",
    wnba: "wnba_simindex.json" };
  // The record (engine/simrecord): each game's last pregame sim, graded once its final and box score are in.
  // The UFC's (engine/simfightrecord): each bout's last sim before the bell, graded once its result is in.
  const RECORD_NAME = { nfl: "nfl_simrecord.json", cfb: "cfb_simrecord.json", nhl: "nhl_simrecord.json",
    nba: "nba_simrecord.json", cbb: "cbb_simrecord.json", ufc: "ufc_simrecord.json", mlb: "mlb_simrecord.json",
    wnba: "wnba_simrecord.json" };
  const INDEX = { at: 0, doc: null, league: "" }, RECORD = { at: 0, doc: null, league: "" };
  async function loadKept(cache, name, league, ok) {
    if (!name) return null;
    if (cache.doc && cache.league === league && Date.now() - cache.at < 5 * 60 * 1000) return cache.doc;
    try {
      const res = typeof paidFetch === "function" ? await paidFetch(name) : await fetch(`/api/board/${name}`);
      if (!res || !res.ok) return null;
      const doc = await res.json();
      if (!doc || !ok(doc)) return null;
      Object.assign(cache, { at: Date.now(), doc, league });
      return doc;
    } catch (e) { return null; }
  }
  const loadIndex = (league) => loadKept(INDEX, INDEX_NAME[league], league, (d) => Array.isArray(d.games) || Array.isArray(d.fights));
  /* Why a game on the board will not be simulated (simgame_build index_doc `skipped`): too few of a side's games on
     file to play it, as a college game against a school whose box scores we do not hold. "" when it will be. */
  const skipWhy = (s) => {
    // a bout: a man with no fight record of ours (no dossier, no fight)
    if (LG === "ufc") {
      const who = (s.missing || []).filter(Boolean);
      return who.length ? `we hold no fight record for ${who.join(" or ")}` : "we hold no fight record for one of the two men";
    }
    const names = (s.short || []).map((c) => nameOf(LG, c)).filter(Boolean);
    return names.length ? `we hold too few of ${names.join(" and ")}’s games to play it`
      : "we hold too few of one side’s games to play it";
  };
  const skippedOf = (g) => loadIndex(LG).then((ix) => {
    const f = fileFor(g), s = ((ix || {}).skipped || []).find((x) => x && x.file === f);
    return s ? skipWhy(s) : "";
  }).catch(() => "");
  const notYet = (why, usual) => (why ? `This game will not be simulated: ${why}.` : usual);
  const loadRecord = (league) => loadKept(RECORD, RECORD_NAME[league], league, (d) => !!d.summary);
  const appState = () => (typeof state !== "undefined" && state ? state : {});
  /* The UFC card's bouts as the list's games (ufc_build `sim_bouts`): the red corner as `away`, the blue as `home`, so
     a bout's address and file read like a game's; its day the card's in the East, as the build names its file. */
  const etDay = (iso) => {
    const t = Date.parse(String(iso || ""));
    return Number.isFinite(t) ? new Date(t - 5 * 3600 * 1000).toISOString().slice(0, 10) : "";
  };
  const boutGames = (d) => (d.sim_bouts || []).filter((b) => b && b.a && b.b).map((b) => ({ away: b.a, home: b.b,
    date: etDay(b.commence) || String(d.event_date || "").slice(0, 10), kickoff: b.commence || "", division: b.division || "",
    rounds: b.rounds || 3, a_odds: b.a_odds, b_odds: b.b_odds, venue: b.venue || "", fight: true }));
  const boardGames = () => {
    const d = appState().data || {};
    return (LG === "ufc" ? boutGames(d) : d.games || []).filter((g) => g && g.home && g.away && g.date);
  };
  const slugOf = (g) => (typeof gameSlug === "function" ? gameSlug(g)
    : `${g.away}-${g.home}-${String(g.date).slice(5, 7)}${String(g.date).slice(8, 10)}`.toLowerCase());
  const startOf = (g) => {
    const t = typeof kickInstant === "function" ? kickInstant(g) : NaN;
    return Number.isFinite(t) ? t : Date.parse(`${String(g.date).slice(0, 10)}T12:00:00`);
  };
  const whenOf = (g) => (typeof whenLabel === "function" ? whenLabel(g.date, g.kickoff) : `${g.date} ${g.kickoff || ""}`);
  const lineOf = (g) => {
    // a bout: each man's price
    if (g.fight) {
      const ml = (o) => (o == null || o === "" ? "" : typeof american === "function" ? american(Number(o)) : (Number(o) > 0 ? `+${o}` : `${o}`));
      return [ml(g.a_odds) && `${lastOf(g.away)} ${ml(g.a_odds)}`, ml(g.b_odds) && `${lastOf(g.home)} ${ml(g.b_odds)}`].filter(Boolean).join(" · ");
    }
    const bits = [], sp = Number(g.spread);
    // the board's spread is the home side's (college's board names no favorite: its sign does)
    const fav = g.favorite || (sp < 0 ? g.home : sp > 0 ? g.away : "");
    if (fav && g.spread != null && sp) bits.push(`${fav} −${Math.abs(sp)}`);
    else if (g.spread != null && sp === 0) bits.push("Pick ’em");
    if (g.total != null) bits.push(`O/U ${g.total}`);
    return bits.join(" · ");
  };
  const markOf = (league, code, size) => (league === "ufc" ? "" : typeof teamMarkIn === "function" ? teamMarkIn(league, code, size) : "");
  const lastOf = (name) => String(name || "").trim().split(/\s+/).filter((w) => !/^(jr\.?|sr\.?|ii|iii|iv)$/i.test(w)).pop() || String(name || "");
  const nameOf = (league, code) => (league === "ufc" ? String(code || "") : typeof teamNameIn === "function" ? teamNameIn(league, code) : String(code || ""));
  const startedOf = (g) => (g.fight ? startOf(g) < Date.now() : typeof gameKickedOff === "function" ? gameKickedOff(g) : startOf(g) < Date.now());
  // OVER BY THE CLOCK TOO (4 December; Ethan: "the sim games are still saying they are going on even tho the games are
  // over"). A game reads final when the live feed says so, and with ESPN refusing the box the NFL's never did: Chiefs
  // at Rams said "under way" the morning after. A game past its league's longest real length is over.
  const GAME_HOURS = { nfl: 4.5, cfb: 5, nba: 3.5, cbb: 3, wnba: 3, nhl: 3.5, mlb: 5 };
  const overOf = (g, league) => ["post", "final"].includes((g.live || {}).state)
    || (startOf(g) > 0 && Date.now() - startOf(g) > (GAME_HOURS[league] || 4) * 3600e3);

  const SGL_TABS = ["games", "finals", "record"];
  let _sglTab = "games";
  // a tab tapped: its pane shown, the others hidden, the choice kept for the list's next redraw
  function wireTabs(host) {
    if (!host || host._sglWired) return;
    host._sglWired = true;
    host.addEventListener("click", (e) => {
      const b = e.target && e.target.closest ? e.target.closest("[data-sgl-tab]") : null;
      if (!b || !host.contains(b)) return;
      _sglTab = b.dataset.sglTab;
      host.querySelectorAll("[data-sgl-tab]").forEach((x) => {
        const on = x.dataset.sglTab === _sglTab;
        x.classList.toggle("active", on);
        x.setAttribute("aria-selected", on ? "true" : "false");
      });
      host.querySelectorAll("[data-sgl-pane]").forEach((x) => { x.hidden = x.dataset.sglPane !== _sglTab; });
    });
  }
  // a members' pane with nothing to draw: what it holds, for a member, or that there is nothing yet
  function paneNote(el, what) {
    if (!el) return;
    const d = appState().data || {};
    el.hidden = false;
    el.innerHTML = d.locked && d.locked.game_reports
      ? `<p class="sgl-lede">Members see ${what} here. It is part of the subscription.</p>`
      : `<p class="sgl-lede">Nothing here yet: ${what} fill in as the games are simulated and graded.</p>`;
  }
  function listHTML(league) {
    const games = boardGames().slice().sort((a, b) => startOf(a) - startOf(b));
    const lede = league === "ufc" ? `<p class="sgl-lede">Every bout on the card is fought 10,000 times, five seconds at a
      time — where the fight is, what each man lands from his own numbers, the knockdowns, takedowns and submission
      attempts, and three judges scoring every round — from tonight's prices, our method model and each man's record, in
      this card's own cage. Open one to watch the typical fight in the octagon, with both men's fight stats as they build,
      the judges' cards, how and when the 10,000 fights ended and each of our markets counted across them.</p>`
      : league === "mlb" ? `<p class="sgl-lede">Every game on the board is played 10,000 times, plate appearance by
      plate appearance, from its line, both lineups, the probable starters and the bullpens behind them, each hitter's
      own results against each pitcher's by hand, this park, the weather and the plate umpire, and our board's
      projections. Open one to watch the typical game in the ballpark pitch by pitch, with every ball in play where it
      came down, both box scores as they build, the win chance through the game and each of our picks counted across all
      10,000 games.</p>`
      : league === "nhl" ? `<p class="sgl-lede">Every game on the board is played 10,000 times, shift by shift and
      shot by shot, from its line, each team's shooters and goalies, and our board's projections. Open one to watch the
      typical game on the rink, with who is on the ice every shift, both box scores as they build, the win chance through
      the game and each of our picks counted across all 10,000 games.</p>`
      : league === "nba" ? `<p class="sgl-lede">Every game on the board is played 10,000 times, possession by possession,
      from its line, each team's rotation, its players' own shots and our board's projections. Open one to watch the
      typical game on the court, with every shot where it was taken, who is on the floor, both box scores as they build,
      the win chance through the game and each of our picks counted across all 10,000 games.</p>`
      : league === "wnba" ? `<p class="sgl-lede">Every game on the board is played 10,000 times, possession by
      possession, by the WNBA's rules — four 10-minute quarters, a 24-second clock, six fouls and out — from its line,
      each team's rotation, its players' own numbers and our board's projections. Open one to watch the typical game on
      the court, with every shot, who is on the floor, both box scores as they build, the win chance through the game
      and each of our picks counted across all 10,000 games.</p>`
      : league === "cbb" ? `<p class="sgl-lede">Every game on the board is played 10,000 times, possession by possession,
      by college's rules — two halves, a 30-second clock, five fouls and out, the one-and-one — from its line, each
      team's rotation, its players' own shots and our board's projections. The soonest games are played first, so a big
      night's list fills through the day. Open one to watch the typical game on the court, with every shot where it was
      taken, who is on the floor, both box scores as they build, the win chance through the game and each of our picks
      counted across all 10,000 games.</p>`
      : `<p class="sgl-lede">Every game on the board is played 10,000 times, snap by snap, from its line and our
      board's projections. Open one to watch the typical game on the field, with its box score as it builds, the win
      chance after every play and each of our picks counted across all 10,000 games.</p>`;
    /* THE PAGE IN THREE TABS (7 December 2026; Ethan: "the sim pages are very glitch trying too scroll"): the record
       and the final scores land after the list, and they sat above it, so a reader already scrolling the games was
       pushed down by a thousand pixels when they did. Each is a tab of its own now, drawn into its own pane, and the
       games' tab never moves under the reader. A fight has no final score, so the UFC's page has no such tab. */
    const tab = SGL_TABS.includes(_sglTab) && !(league === "ufc" && _sglTab === "finals") ? _sglTab : "games";
    const tabs = [["games", league === "ufc" ? "Fights" : "Games"], ...(league === "ufc" ? [] : [["finals", "Final scores"]]),
      ["record", "Record"]];
    const bar = `<div class="subnav-wrap sgl-tabs"><div class="subnav" role="tablist" aria-label="Sim Games">${tabs.map(([k, t]) =>
      `<button type="button" role="tab" class="subnav-btn${k === tab ? " active" : ""}" data-sgl-tab="${k}" aria-selected="${
        k === tab}">${t}</button>`).join("")}</div></div>`;
    const pane = (k, inner) => `<div class="sgl-pane" data-sgl-pane="${k}"${k === tab ? "" : " hidden"}>${inner}</div>`;
    const wait = `<p class="sgl-lede sgl-wait">Loading…</p>`;
    const rec = pane("record", `<section class="sgr" id="sg-record">${wait}</section>`);
    // every final score we recommend (showFinals): a fight has no final score
    const finals = league === "ufc" ? "" : pane("finals", `<section class="sgr sgf" id="sg-finals">${wait}</section>`);
    if (!games.length) {
      return `${lede}${bar}${pane("games", `<p class="empty">${league === "ufc" ? "No card inside the next eight days yet. The list fills when the bouts are priced."
        : "No games are on the board right now. The list fills as the week's lines post."}</p>`)}${finals}${rec}`;
    }
    let day = "", out = "";
    games.forEach((g) => {
      const slug = slugOf(g);
      if (!slug) return;
      const [d, clock] = String(whenOf(g)).split(" · ");
      if (d !== day) { out += `${day ? "</div>" : ""}<h3 class="sgl-day">${esc(d)}</h3><div class="sgl-grid">`; day = d; }
      const started = startedOf(g), line = lineOf(g);
      const wx = (league === "nfl" || league === "cfb") && !started ? wxTagOf(g.weather) : "";
      const div = g.fight ? [String(g.division || "").replace(/_/g, " "), `${g.rounds || 3} rounds`].filter(Boolean).join(" · ") : "";
      out += `<a class="sgl-card" href="#sim/${esc(league)}/${esc(slug)}" data-sim-file="${esc(fileFor(g))}">
        <span class="sgl-teams"><span class="sgl-team">${markOf(league, g.away, 28)}<b>${esc(nameOf(league, g.away))}</b></span>
          <span class="sgl-at">${g.fight ? "vs" : "at"}</span><span class="sgl-team">${markOf(league, g.home, 28)}<b>${esc(nameOf(league, g.home))}</b></span></span>${
          div ? `<span class="sgl-meta">${esc(div)}</span>` : ""}
        <span class="sgl-meta">${esc(clock || "")}${line ? `${clock ? " · " : ""}${esc(line)}` : ""}${
          started ? ` · <em>${overOf(g, league) ? "final" : "under way"}</em>` : ""}</span>${
          wx ? `<span class="sgl-wx">${esc(wx)}</span>` : ""}
        <span class="sgl-sim"></span>
        <span class="sgl-go"><span aria-hidden="true">▶</span>${g.fight ? (started ? "Watch the pre-fight sim" : "Watch the fight")
          : started ? "Watch the pregame sim" : "Watch the sim"}</span></a>`;
    });
    return `${lede}${bar}${pane("games", `<p class="sgl-progress" id="sgl-progress" hidden></p>${out}${day ? "</div>" : ""}`)}${
      finals}${rec}`;
  }
  // How the sims have done (members): the record's roll-up, and its newest games one line each.
  const n1 = (x) => (x == null ? "—" : Number(x).toFixed(1));
  /* THE FINAL SCORE TRACKER (engine/simrecord.score_track; Ethan, 3 December: "a final score tracker for all sport so
     we can see if we ever get the final score right"): the typical score against the real final, every graded game.
     GAME BY GAME (engine/simrecord SCORE_GAMES, 7 December; Ethan: "you should be able too click on all of these and it
     shows all the scores it missed and what the scores actually were"): each tile, each kind of sim game shown and each
     game called exactly opens on its games, every score the page showed beside the real final. */
  const scoreOf = (g, xy) => `${g.a} ${xy[0]}, ${g.h} ${xy[1]}`;
  const kindRank = (k) => { const i = WATCH_ORDER.indexOf(k); return i < 0 ? 99 : i; };
  const upFirst = (x) => (x ? x[0].toUpperCase() + x.slice(1) : x);
  function scoreMark(xy, f, within) {
    const da = Math.abs(xy[0] - f[0]), dh = Math.abs(xy[1] - f[1]);
    return !da && !dh ? `<em class="sgr-hit">✓ exact</em>` : da <= within && dh <= within ? `<em class="sgr-push">close</em>`
      : `<em class="sgr-miss">✗ missed</em>`;
  }
  const gameHead = (g) => `${esc(g.a)} at ${esc(g.h)}${g.d ? ` · ${esc(String(g.d).slice(0, 10))}` : ""}`;
  // the sims' own odds on a score they showed (engine/simgame.score_odds, 7 December): how often their games ended
  // on it, and close to it
  const oddsWords = (o) => (Array.isArray(o) && o.length === 2
    ? ` (the sims gave it ${pct(o[0], o[0] < 0.1 ? 1 : 0)} exact, ${pct(o[1])} close)` : "");
  // one game against one score the page showed: what it showed, the real final, and how near
  const scoreLine = (g, said, xy, within, more = "", kind = "", mark = "") => `<li class="sgr-game"><b>${gameHead(g)}</b>
    <span>${esc(said)}: ${esc(scoreOf(g, xy))}${esc(oddsWords(((g.o || {})[kind])))}</span><span>Final: ${
    esc(scoreOf(g, g.f))} ${mark || scoreMark(xy, g.f, within)}${more}</span></li>`;
  // what the sims expected a count to come to (the sum of their own odds over the games they priced)
  const pricedWords = (k) => `${k} ${k === 1 ? "game" : "games"} they priced`;
  // a small count to two places, so a twentieth reads 0.05 rather than an "expected 0.0" that sounds like none
  const expNum = (x) => { const v = Number(x); return v <= 0 ? "0" : v < 0.01 ? "under 0.01" : v.toFixed(v < 0.1 ? 2 : 1); };
  const expWords = (x, priced, n) => (x == null || !priced ? ""
    : `the sims expected ${expNum(x)}${priced < n ? ` in the ${pricedWords(priced)}` : ""}`);
  // and the typical game's miss on a side's score (engine/simgame.score_expect), beside the real miss over the games
  // they priced where only some were
  const missWords = (t, unit) => (t.exp_miss == null || !t.miss_priced ? ""
    : `the sims expected ${n1(t.exp_miss)} ${unit}${t.miss_priced < t.n
      ? ` in the ${pricedWords(t.miss_priced)}, which missed by ${n1(t.miss_of_priced)}` : ""}`);
  // the likeliest scores, the real final's own marked where it was one of them
  function likelyWords(g) {
    const hit = (g.l || []).some((xy) => xy[0] === g.f[0] && xy[1] === g.f[1]);
    const two = (xy) => `${Number(xy[0])}–${Number(xy[1])}`;
    return `${(g.l || []).map((xy) => (xy[0] === g.f[0] && xy[1] === g.f[1] ? `<b class="sgr-hit">${two(xy)}</b>` : two(xy)))
      .join(" · ")} ${hit ? `<em class="sgr-hit">✓ the final was one of them</em>`
      : `<em class="sgr-miss">✗ the final was not one of them</em>`}`;
  }
  // one game against everything its page showed: the typical score, each sim game, the likeliest scores
  function gameScoresHTML(g, within) {
    const rows = [];
    if (g.t) rows.push(`<li>Our final: ${esc(scoreOf(g, g.t))} ${scoreMark(g.t, g.f, within)}</li>`);
    // the typical game is the typical score above (one score, 7 December): each other kind under it
    Object.entries(g.s || {}).filter(([k]) => k !== "typical" || !g.t).sort((x, y) => kindRank(x[0]) - kindRank(y[0]))
      .forEach(([k, xy]) => rows.push(`<li>${esc(upFirst(watchWords(k) || k))}: ${esc(scoreOf(g, xy))} ${
        scoreMark(xy, g.f, within)}</li>`));
    if ((g.l || []).length) rows.push(`<li>Our ${g.l.length} likeliest (${esc(g.a)}–${esc(g.h)}): ${likelyWords(g)}</li>`);
    return `<ul class="sgr-said">${rows.join("")}</ul>`;
  }
  /* EVERY FINAL SCORE WE SHOWED, ONE VERDICT (8 December 2026; Ethan, on COL at NYI, our final 4–2 and the real one
     2–1, marked missed: "We missed the typical final score, but we did get the defensive battle final score correct
     because I bet that and I won that ... we need to record every single final score, and if we get any of those
     correct"). A game's real final is checked against every score its page showed: our final, each other sim game
     (the upset, the defensive battle, the blowout...) and the likeliest scores, as the record counts it
     (engine/simrecord.called_by). */
  function calledOf(g, within) {
    const src = [];
    if (Array.isArray(g.t)) src.push(["typical", g.t]);
    Object.entries(g.s || {}).filter(([k, xy]) => k !== "typical" && Array.isArray(xy))
      .sort((x, y) => kindRank(x[0]) - kindRank(y[0])).forEach((e) => src.push(e));
    (g.l || []).forEach((xy) => { if (Array.isArray(xy)) src.push(["likely", xy]); });
    const f = g.f, uniq = (xs) => [...new Set(xs)];
    const exact = uniq(src.filter(([, xy]) => xy[0] === f[0] && xy[1] === f[1]).map(([k]) => k));
    const close = uniq(src.filter(([, xy]) => Math.abs(xy[0] - f[0]) <= within && Math.abs(xy[1] - f[1]) <= within)
      .map(([k]) => k));
    return { exact, close, scores: new Set(src.map(([, xy]) => `${xy[0]}-${xy[1]}`)).size };
  }
  const sourceWords = (k) => (k === "typical" ? "our final" : k === "likely" ? "our likeliest scores" : watchWords(k) || k);
  const andWords = (xs) => (xs.length < 3 ? xs.join(" and ") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
  // the mark after a game's real final: our final's own where it hit, else the other score that called it ("✓ the
  // defensive battle called it exactly · our final missed"), else how near the nearest came
  function finalVerdict(g, within) {
    const c = calledOf(g, within), ours = Array.isArray(g.t);
    const others = (ks) => ks.filter((k) => k !== "typical").map(sourceWords);
    if (ours && c.exact.includes("typical")) {
      const also = others(c.exact);
      return `<em class="sgr-hit">✓ exact</em>${also.length ? ` · ${esc(andWords(also))} too` : ""}`;
    }
    if (c.exact.length) {
      return `<em class="sgr-hit">✓ ${esc(andWords(others(c.exact)))} called it exactly</em>${
        ours ? ` · our final ${c.close.includes("typical") ? "close" : "missed"}` : ""}`;
    }
    if (ours && c.close.includes("typical")) return `<em class="sgr-push">close</em>`;
    if (c.close.length) return `<em class="sgr-push">close: ${esc(andWords(others(c.close)))}</em>${ours ? " · our final missed" : ""}`;
    return c.scores > 1 ? `<em class="sgr-miss">✗ missed by all ${c.scores} of our scores</em>` : `<em class="sgr-miss">✗ missed</em>`;
  }
  // a row that opens on its games (the row as it read, then the list); ``key`` ties a tile to it
  const openRow = (head, sub, list, key = "") => `<li class="sgr-game sgr-open"><details${key ? ` data-sgr-list="${key}"` : ""}>
    <summary><b>${head}</b><span>${sub}</span></summary><ul class="sgr-games">${list}</ul></details></li>`;
  function scoreTrackHTML(rec) {
    const t = (rec.summary || {}).score;
    if (!t || !t.n) return "";
    const unit = rec.league === "nhl" ? "goals" : rec.league === "mlb" ? "runs" : "pts";
    const within = Number(t.within) || 0, units = within === 1 ? unit.replace(/s$/, "") : unit;
    const games = (Array.isArray(t.games) ? t.games : []).filter((g) => g && Array.isArray(g.f) && g.f.length === 2);
    // the lists say how many of the graded games they hold where the record keeps only the newest
    const of = (k, n) => (n > k ? `the newest ${k} of ${n}` : `${k} ${k === 1 ? "game" : "games"}`);
    // each count beside what the sims expected it to come to (their own odds, engine/simgame.score_odds)
    const cells = [[`${t.exact} of ${t.n}`, "final scores called exactly by our final", "typ",
      expWords(t.exp_exact, t.priced, t.n)],
      [`${t.close} of ${t.n}`, `both teams within ${within} ${units} of our final`, "typ", expWords(t.exp_close, t.priced, t.n)],
      [`${t.winner} of ${t.n}`, "our final had the right winner", "typ", expWords(t.exp_winner, t.win_priced, t.n)],
      [`${n1(t.side_miss)} ${unit}`, "average miss on a team's score", "typ", missWords(t, unit)]];
    // EVERY SCORE WE SHOW (3 December; Ethan: "we show like 6 different sims so we need too be tracking every
    // score we reccomend"): each game a page plays (the typical game, the upset, the nail-biter...) and its list of
    // the likeliest final scores, against the real final (engine/simrecord._every_score_shown)
    const sh = t.shown, lk = t.likely, ev = t.every;
    // EVERY FINAL SCORE WE SHOWED, ONE COUNT (8 December, engine/simrecord._every_score): first, the games one of them
    // called, our final or any other, and which ones did
    const srcRank = (k) => (k === "typical" ? -1 : k === "likely" ? 999 : kindRank(k));
    if (ev && ev.n) {
      const by = Object.entries(ev.by || {}).sort((x, y) => srcRank(x[0]) - srcRank(y[0]))
        .map(([k, v]) => `${sourceWords(k)} ${v}`).join(" · ");
      cells.unshift([`${ev.exact} of ${ev.n}`, "games one of our final scores called exactly", "all",
        expWords(ev.exp_exact, ev.priced, ev.n), by ? `by ${by}` : ""]);
    } else if (sh && sh.n) cells.push([`${sh.any_exact} of ${sh.n}`, "games where one of the sim games shown hit the final exactly", "all",
      expWords(sh.exp_exact, sh.priced, sh.n)]);
    // the sim games' close calls, beside what the sims' own games said of them (score_exp)
    if (sh && sh.n) cells.push([`${sh.any_close} of ${sh.n}`, `games where one of the sim games shown had both teams within ${
      within} ${units}`, "all", expWords(sh.exp_close, sh.close_priced, sh.n)]);
    if (lk && lk.n) cells.push([`${lk.hit} of ${lk.n}`, `games whose final was in our ${lk.of} likeliest scores`, "likely",
      expWords(lk.exp, lk.priced, lk.n)]);
    const typ = games.filter((g) => Array.isArray(g.t)), lik = games.filter((g) => (g.l || []).length);
    const all = games.filter((g) => g.s || (ev && (Array.isArray(g.t) || (g.l || []).length)));
    const lists = { typ: typ.length, all: all.length, likely: lik.length };
    const tiles = cells.map(([x, l, key, ex, by]) => {
      const body = `<b>${esc(x)}</b><span>${esc(l)}</span>${by ? `<small class="sgr-exp">${esc(by)}</small>` : ""}${
        ex ? `<small class="sgr-exp">${esc(ex)}</small>` : ""}`;
      return lists[key] ? `<button type="button" class="sgr-tile sgr-tap" data-sgr-open="${key}">${body}</button>`
        : `<div class="sgr-tile">${body}</div>`;
    }).join("");
    const winWords = (g) => {
      const [ta, th] = g.t, [fa, fh] = g.f;
      if (ta === th || fa === fh) return "";
      return (th > ta) === (fh > fa) ? " · right winner" : " · wrong winner";
    };
    const open = [];
    if (typ.length) open.push(openRow("Our final, game by game", esc(of(typ.length, t.n)),
      typ.map((g) => scoreLine(g, "Our final", g.t, within, esc(winWords(g)), "typical", finalVerdict(g, within))).join(""), "typ"));
    if (all.length) open.push(openRow(ev && ev.n ? "Every final score we showed, game by game" : "Every sim game shown, game by game",
      esc(of(all.length, ev && ev.n ? ev.n : sh.n)),
      all.map((g) => `<li class="sgr-game"><b>${gameHead(g)}</b><span>Final: ${esc(scoreOf(g, g.f))}${
        ev && ev.n ? ` ${finalVerdict(g, within)}` : ""}</span>${gameScoresHTML(g, within)}</li>`).join(""), "all"));
    if (lik.length) open.push(openRow(`Our ${esc(lk.of)} likeliest scores, game by game`, esc(of(lik.length, lk.n)),
      lik.map((g) => `<li class="sgr-game"><b>${gameHead(g)}</b><span>Our ${g.l.length} likeliest (${esc(g.a)}–${esc(g.h)}): ${
        likelyWords(g)}</span><span>Final: ${esc(scoreOf(g, g.f))}</span></li>`).join(""), "likely"));
    // each kind of sim game shown, its own games under it
    // the typical game is the typical score the tiles above grade (one score, 7 December): the other kinds here, each
    // a way the game could go rather than a forecast, beside what the sims expected of its score
    const kinds = sh && sh.kinds ? Object.entries(sh.kinds).filter(([k]) => k !== "typical")
      .sort((a, b) => b[1].n - a[1].n || kindRank(a[0]) - kindRank(b[0])).map(([k, v]) => {
        const ex = v.priced ? ` · the sims expected ${expNum(v.exp_exact)} and ${expNum(v.exp_close)}${
          v.priced < v.n ? ` in the ${v.priced} games they priced` : ""}` : "";
        const head = esc(watchWords(k) || k);
        const sub = `exact ${esc(v.exact)} of ${esc(v.n)} · close ${esc(v.close)} of ${esc(v.n)}${esc(ex)}`;
        const mine = all.filter((g) => Array.isArray((g.s || {})[k]));
        return mine.length ? openRow(head, sub, mine.map((g) => scoreLine(g, upFirst(watchWords(k) || k), g.s[k], within, "", k)).join(""))
          : `<li class="sgr-game"><b>${head}</b><span>${sub}</span></li>`;
      }).join("") : "";
    // the games called exactly, each opening on everything its page showed
    const called = (ev && Array.isArray(ev.hits) ? ev.hits.map((g) => [g[0], g[1], g[2], g[3], g[4],
      andWords((g[5] || []).map(sourceWords))])
      : (t.exact_games || []).map((g) => [...g, "our final"])
        .concat(((sh || {}).hits || []).filter((g) => g[5] !== "typical")
          .map((g) => [g[0], g[1], g[2], g[3], g[4], watchWords(g[5]) || g[5]]))
        .concat(((lk || {}).hits || []).map((g) => [...g, "our likeliest scores"])))
      .sort((a, b) => String(a[0] || "").localeCompare(String(b[0] || ""))).slice(-8).reverse();
    const hits = called.map((c) => {
      const g = games.find((x) => x.a === c[1] && x.h === c[2] && String(x.d || "") === String(c[0] || ""));
      const head = `${esc(c[1])} ${esc(c[3])}, ${esc(c[2])} ${esc(c[4])}`, sub = `${esc(c[0] || "")} · called exactly by ${esc(c[5])}`;
      return g ? `<li class="sgr-game sgr-open"><details><summary><b>${head}</b><span>${sub}</span></summary>${
        gameScoresHTML(g, within)}</details></li>` : `<li class="sgr-game"><b>${head}</b><span>${sub}</span></li>`;
    }).join("");
    return `<h3 class="sgl-day">Final score tracker</h3><div class="sgr-tiles">${tiles}</div>${
      open.length ? `<ul class="sgr-games">${open.join("")}</ul>` : ""}${
      kinds ? `<h4 class="sgr-sub">Each other sim game shown</h4><p class="sgr-note">Each is one way the game could go (the
        upset, the blowout...), not a forecast: its score lands close only when the game goes that way, so the sims
        expect it to miss most nights.</p><ul class="sgr-games">${kinds}</ul>` : ""}${hits ? `<ul class="sgr-games">${hits}</ul>` : ""}`;
  }
  function gradedLine(r) {
    const t = r.typical || {}, f = r.final || {}, pH = Number(r.p_home_win) || 0;
    const fav = pH >= 0.5 ? r.home : r.away, mark = r.winner == null ? "" : r.winner ? "✓" : "✗";
    const inside = r.inside ? ` · ${r.inside[0]} of ${r.inside[1]} player lines inside their range` : "";
    return `<li class="sgr-game"><b>${esc(r.away)} at ${esc(r.home)}</b>
      <span>Sim: ${esc(r.away)} ${esc(t.away)}, ${esc(r.home)} ${esc(t.home)} (${esc(fav)} ${pct(pH >= 0.5 ? pH : 1 - pH)})</span>
      <span>Final: ${esc(r.away)} ${esc(f.away)}, ${esc(r.home)} ${esc(f.home)}
        <em class="${r.winner ? "sgr-hit" : "sgr-miss"}">${mark}</em>${
        Array.isArray(r.called) ? (r.called.length ? ` · called exactly by ${esc(andWords(r.called.map(sourceWords)))}` : "")
          : `${t.away != null && Number(t.away) === Number(f.away) && Number(t.home) === Number(f.home) ? " · final score called exactly" : ""}${
            (r.shown_exact || []).length ? ` · ${esc((r.shown_exact || []).map((k) => watchWords(k) || k).join(" and "))} called it exactly` : ""}${
            r.likely_hit ? " · in our likeliest scores" : ""}`}${esc(inside)}</span></li>`;
  }
  /* The fights' record (engine/simfightrecord): who the sims made the favourite and how often they were right, the
     chance they gave the way each fight really ended, the distance, each man's numbers against his range, and our
     markets on each fight. */
  function fightLine(r) {
    const res = r.result || {}, names = [r.a, r.b], w = Number(res.winner);
    const fav = (Number(r.p_a_win) || 0) >= (Number(r.p_b_win) || 0) ? 0 : 1;
    const HOW = { ko: "KO/TKO", sub: "submission", dec: "decision", draw: "a draw" };
    const said = String(r.likeliest || "");
    const saidWords = said === "draw" ? "a draw" : said ? `${lastOf(names[said[0] === "a" ? 0 : 1])} by ${HOW[said.slice(2)] || said.slice(2)}` : "";
    const what = w < 0 ? "A draw" : `${lastOf(names[w])} by ${HOW[res.how] || res.how}${res.how !== "dec" && res.round ? `, round ${res.round}` : ""}`;
    const mark = r.winner_right == null ? "" : r.winner_right ? "✓" : "✗";
    const inside = r.inside ? ` · ${r.inside[0]} of ${r.inside[1]} numbers inside their range` : "";
    return `<li class="sgr-game"><b>${esc(r.a)} vs ${esc(r.b)}</b>
      <span>Sim: ${esc(lastOf(names[fav]))} ${pct(fav ? r.p_b_win : r.p_a_win)}${saidWords ? ` · likeliest ${esc(saidWords)}` : ""}</span>
      <span>Result: ${esc(what)} <em class="${r.winner_right ? "sgr-hit" : "sgr-miss"}">${mark}</em>${
        r.p_way != null ? ` · the sims gave that ending ${pct(r.p_way)}` : ""}${esc(inside)}</span></li>`;
  }
  function fightRecordHTML(rec) {
    const s = rec.summary || {};
    const head = `<h3 class="sgl-day">How the sims have done</h3>`;
    if (!s.fights) {
      return `${head}<p class="sgl-lede">The record starts with this card. Each bout's last sim before the bell is kept, then
        graded once the result is in: who it made the favourite, the chance it gave the way the fight really ended, whether
        it went the distance, and whether each man's real numbers landed inside the range the 10,000 fights gave him.</p>`;
    }
    const w = s.winner || {}, b = s.brier || {}, ways = s.ways || {}, tiles = [];
    tiles.push([`${w.right} of ${w.of}`, "favourites won"]);
    if (s.said_way != null) tiles.push([pct(s.said_way), "average chance the sims gave the real ending"]);
    if (b.win != null && b.market != null) tiles.push([`${Number(b.win).toFixed(3)}`, `winner score (lower is better; the prices ${Number(b.market).toFixed(3)})`]);
    const how = [["ko", "knockouts"], ["sub", "submissions"], ["dec", "decisions"]].filter(([k]) => ways[k] && ways[k].said != null)
      .map(([k, l]) => `${l} ${pct(ways[k].seen)} (said ${pct(ways[k].said)})`).join(" · ");
    if (how) tiles.push([pct((s.distance || {}).went), `went the distance (the sims said ${pct((s.distance || {}).said)})`]);
    const ln = Object.values(s.lines || {});
    const nIn = ln.reduce((a, x) => a + x.inside * x.n, 0), nAll = ln.reduce((a, x) => a + x.n, 0);
    if (nAll) tiles.push([pct(nIn / nAll), "of each man's numbers inside their range (8 in 10 is right)"]);
    if (s.props) tiles.push([pct(s.props.won), `of our markets came in (the sims said ${pct(s.props.sim)})`]);
    return `${head}<div class="sgr-tiles">${tiles.map(([x, l]) => `<div class="sgr-tile"><b>${esc(x)}</b><span>${esc(l)}</span></div>`).join("")}</div>${
      how ? `<p class="sgl-lede">How the fights really ended: ${esc(how)}.</p>` : ""}<ul class="sgr-games">${(rec.fights || []).slice(0, 8).map(fightLine).join("")}</ul>`;
  }
  function recordHTML(rec) {
    if (rec.league === "ufc") return fightRecordHTML(rec);
    const s = rec.summary || {};
    const head = `<h3 class="sgl-day">How the sims have done</h3>`;
    if (!s.games) {
      return `${head}<p class="sgl-lede">The record starts with this week's games. Each game's last sim before kickoff is kept,
        then graded once the final and the box score are in: who it picked, how far off its score was, and whether
        each player's real line landed inside the range the 10,000 games gave him.</p>`;
    }
    const w = s.winner || {}, e = s.abs_err || {}, recTiles = [];
    const unit = rec.league === "nhl" ? "goals" : rec.league === "mlb" ? "runs" : "pts";
    // these three open on every graded game, the sims' score against the final (7 December: each tile opens)
    recTiles.push([`${w.right} of ${w.of}`, "winners called", "graded"]);
    recTiles.push([`${n1(e.margin)} ${unit}`, "average miss on the margin", "graded"]);
    recTiles.push([`${n1(e.total)} ${unit}`, "average miss on the total", "graded"]);
    const pl = Object.values(s.players || {});
    const nIn = pl.reduce((a, b) => a + b.inside * b.n, 0), nAll = pl.reduce((a, b) => a + b.n, 0);
    if (nAll) recTiles.push([pct(nIn / nAll), "of player lines inside their range (8 in 10 is right)"]);
    if (s.tds) {
      const said = n1(s.tds.said * s.tds.n);
      recTiles.push(rec.league === "mlb" ? [`${Math.round(s.tds.scored * s.tds.n)} homered`, `hitters with a home run (the sims expected ${said})`]
        : ["nba", "cbb", "wnba"].includes(rec.league)
          ? [`${Math.round(s.tds.scored * s.tds.n)} double-doubles`, `players with a double-double (the sims expected ${said})`]
        : [`${Math.round(s.tds.scored * s.tds.n)} scored`, `${rec.league === "nhl" ? "goal" : "touchdown"} scorers (the sims expected ${said})`]);
    }
    if (s.props) {
      recTiles.push([pct(s.props.won), `of our picks won (the sims said ${pct(s.props.sim)}${
        s.props.ours != null ? `, our number ${pct(s.props.ours)}` : ""})`]);
      // Do the sims price our picks better than our own number? Each one's score on the same graded picks (Brier:
      // the average squared miss), the question a sim must answer before it could ever move a pick.
      if (s.props.brier_sim != null && s.props.brier_ours != null) {
        const ahead = Number(s.props.brier_sim) < Number(s.props.brier_ours) ? "the sims ahead" : "our number ahead";
        recTiles.push([`${Number(s.props.brier_sim).toFixed(3)} vs ${Number(s.props.brier_ours).toFixed(3)}`,
          `the sims’ score on our ${s.props.scored != null ? s.props.scored : s.props.n} graded picks against our own
            number’s (lower is better: ${ahead})`]);
      }
    }
    // OUR POSTED PARLAYS (engine/simrecord summary.parlays, 2026-12-02): how many won, beside what the sims said with
    // every leg in one game, our posted chance, and the legs' own chances multiplied as if one said nothing of another
    const P = s.parlays;
    if (P && P.n) {
      const said = [P.sim != null ? `the sims said ${pct(P.sim)}` : "", P.ours != null ? `our chance ${pct(P.ours)}` : "",
        P.apart != null ? `the legs taken apart ${pct(P.apart)}` : ""].filter(Boolean).join(", ");
      recTiles.push([pct(P.won), `of our ${P.n} posted parlays won${said ? ` (${said})` : ""}`]);
      if (P.brier_sim != null && P.brier_ours != null) {
        const best = [["the sims", P.brier_sim], ["our chance", P.brier_ours], ["the legs apart", P.brier_apart]]
          .filter(([, b]) => b != null).sort((a, b) => Number(a[1]) - Number(b[1]))[0][0];
        recTiles.push([`${Number(P.brier_sim).toFixed(3)} vs ${Number(P.brier_ours).toFixed(3)}`,
          `the sims’ score on our ${P.scored != null ? P.scored : P.n} graded parlays against our posted chance’s
            (lower is better: ${best} ahead)`]);
      }
    }
    // THE BUILDER'S LINKED PAIRS (engine/simrecord summary.linked): did the pairs the sims said ride together come in
    // together as often as the sims said, or only as often as the legs apart?
    const Lk = s.linked;
    if (Lk && Lk.n) {
      const closer = Lk.brier_together != null && Lk.brier_apart != null
        ? (Number(Lk.brier_together) <= Number(Lk.brier_apart) ? "; the sims’ count closer" : "; the legs apart closer") : "";
      recTiles.push([pct(Lk.both), `of the builder’s ${Lk.n} linked pairs came in together (the sims said ${pct(Lk.together)},
        the legs apart ${pct(Lk.apart)}${closer})`]);
    }
    const graded = rec.games || [];
    const tileOf = ([b, l, key]) => (key && graded.length
      ? `<button type="button" class="sgr-tile sgr-tap" data-sgr-open="${key}"><b>${esc(b)}</b><span>${esc(l)}</span></button>`
      : `<div class="sgr-tile"><b>${esc(b)}</b><span>${esc(l)}</span></div>`);
    const every = graded.length ? `<ul class="sgr-games">${openRow("Every graded game, the sims’ score against the final",
      esc(graded.length < s.games ? `the newest ${graded.length} of ${s.games}` : `${graded.length} ${graded.length === 1 ? "game" : "games"}`),
      graded.map(gradedLine).join(""), "graded")}</ul>` : "";
    const top = `${head}<div class="sgr-tiles">${recTiles.map(tileOf).join("")}</div>${every}`;
    return `${top}${scoreTrackHTML(rec)}${byStatHTML(s.props)}${learnedHTML(rec.learned)}<ul class="sgr-games">${
      graded.slice(0, 8).map(gradedLine).join("")}</ul>`;
  }
  /* OUR PICKS STAT BY STAT (engine/simrecord summary props.by_market, 2026-12-02): the sims' score against our number's
     on each stat's graded picks, the stats with five or more first; where the sims would have to beat our number before
     they could ever move a pick of that kind. */
  function byStatHTML(P) {
    const rows = Object.entries((P && P.by_market) || {})
      .filter(([, r]) => r && Number(r.n) >= 5 && r.brier_sim != null && r.brier_ours != null)
      .sort((a, b) => Number(b[1].n) - Number(a[1].n)).slice(0, 10);
    if (!rows.length) return "";
    return `<ul class="sgr-games sgr-learned"><li class="sgr-head">Our picks stat by stat: the sims’ score against our
      number’s (lower is better)</li>${rows.map(([mk, r]) => `<li class="sgr-game"><b>${esc(PICK_WORDS[mk] || mk)}</b><span>${
      Number(r.n)} picks, ${pct(r.won)} won · ${Number(r.brier_sim).toFixed(3)} vs ${Number(r.brier_ours).toFixed(3)}, ${
      Number(r.brier_sim) < Number(r.brier_ours) ? "the sims ahead" : "our number ahead"}</span></li>`).join("")}</ul>`;
  }
  /* WHAT THE SIMS LEARNED (engine/simfit, 2026-12-02; Ethan: "make sure our sims are learning too get better and more
     accurate"): each stat's real lines against the ranges the sims showed, and the stretch the next games' ranges take
     from it. A stat moves only once enough lines are in (min_n), and only the width of a player's range ever moves:
     his middle is the board's projection. */
  const STAT_WORDS = { pass_att: "Pass attempts", pass_cmp: "Completions", pass_yds: "Passing yards", rush_att: "Carries",
    rush_yds: "Rushing yards", targets: "Targets", receptions: "Receptions", rec_yds: "Receiving yards",
    sog: "Shots on goal", blocks: "Blocked shots", saves: "Saves", shots_against: "Shots faced", toi: "Ice time",
    min: "Minutes", pts: "Points", reb: "Rebounds", ast: "Assists", total_bases: "Total bases",
    pa: "Plate appearances", outs: "Outs recorded", strikeouts_pitched: "Pitchers’ strikeouts" };
  /* Each market a graded pick can be on (engine/simrecord MARKET_STATS), as the page says it. */
  const PICK_WORDS = { ...MARKET, sog: "Shots on Goal", goals: "Goals", assists: "Assists", points: "Points",
    blocks: "Blocked Shots", saves: "Saves", anytime_goal: "Anytime Goal", goals_against: "Goals Against",
    shots_against: "Shots Faced", pts: "Points", reb: "Rebounds", ast: "Assists", fg3m: "Threes", stl: "Steals",
    blk: "Blocks", tov: "Turnovers", pra: "Pts + Reb + Ast", pts_reb: "Pts + Reb", pts_ast: "Pts + Ast",
    reb_ast: "Reb + Ast", hits: "Hits", total_bases: "Total Bases", home_runs: "Home Runs", strikeouts: "Strikeouts",
    outs: "Outs Recorded", pitcher_outs: "Outs Recorded", double_double: "Double-double",
    triple_double: "Triple-double" };
  const ticketName = (kind, n) => `${({ threes: "Three-leg parlay", twos: "Two-leg parlay",
    scorers: LG === "nhl" ? "Goal-scorer pair" : "Touchdown pair" })[kind] || "Parlay"} ${n == null ? "" : n}`.trim();
  function learnedHTML(L) {
    const rows = Object.entries((L && L.stats) || {}).filter(([, r]) => r && r.n);
    if (!rows.length) return "";
    const min = Number(L.min_n) || 150;
    const items = rows.map(([st, r]) => {
      const w = Number(r.width) || 1;
      const said = w > 1.0001 ? `ranges ${Math.round((w - 1) * 100)}% wider from here`
        : w < 0.9999 ? `ranges ${Math.round((1 - w) * 100)}% narrower from here`
        : r.n < min ? `still learning (${r.n} of ${min} lines in)` : "ranges right as they are";
      // the misses' sides (one in ten each way is right), where the fit says them
      const sides = r.below != null && r.above != null ? `; ${pct(r.below)} under it, ${pct(r.above)} over it` : "";
      return `<li class="sgr-game"><b>${esc(STAT_WORDS[st] || st)}</b><span>${pct(r.inside)} of real lines inside the range
        (8 in 10 is right${sides}) · ${esc(said)}</span></li>`;
    });
    return `<ul class="sgr-games sgr-learned"><li class="sgr-head">What the sims learned</li>${items.join("")}</ul>`;
  }
  function showRecord(host, rec) {
    const el = host.querySelector("#sg-record");
    if (!el || !rec) return;
    el.innerHTML = recordHTML(rec);
    el.hidden = false;
    // a tracker tile opens its games' list below the tiles (scoreTrackHTML); one handler however often the record lands
    el.onclick = (e) => {
      const b = e.target && e.target.closest ? e.target.closest("[data-sgr-open]") : null;
      if (!b || !el.contains(b)) return;
      const d = el.querySelector(`details[data-sgr-list="${b.dataset.sgrOpen}"]`);
      if (!d) return;
      d.open = true;
      if (d.scrollIntoView) d.scrollIntoView({ block: "nearest", behavior: "smooth" });
    };
  }
  /* EVERY FINAL SCORE WE RECOMMEND (Ethan, 7 December 2026: "there is no spot in the sims too see all final scores we
     recommend, so there needs to be a spot for that"). One list of each game's final as we call it: the typical game's
     final, the one score its card, its page and the record all say. The games still to come and under way first,
     soonest first, each with where it stands; then the graded games, newest first, beside the real final. Each part
     shows a few and folds the rest under one line, as the Live tab does. Members' (the index and the record are). */
  const FINALS_SHOWN = 4;
  // A board game's live score: { over, xy: [away, home], at } once it has started, else null.
  function liveScoreOf(g) {
    const L = (g && g.live) || {}, st = String(L.state || "");
    if (L.away_score == null || L.home_score == null) return null;
    const xy = [Number(L.away_score), Number(L.home_score)];
    if (!xy.every(Number.isFinite)) return null;
    if (st === "final" || st === "post") return { over: true, xy };
    if (st === "live" || st === "in") return { over: false, xy, at: [L.period, L.clock].filter(Boolean).join(" ") };
    return null;
  }
  // Whether our final's winner is the real one ("" for a tie on either side).
  const winnerMark = (tp, f) => (tp[0] === tp[1] || f[0] === f[1] ? ""
    : (tp[1] > tp[0]) === (f[1] > f[0]) ? `<em class="sgr-hit">✓ winner</em>` : `<em class="sgr-miss">✗ winner</em>`);
  // The games to list: { ahead: [...], graded: [...] }, each row { away, home, date, tp, pH, slug, live, final }.
  function finalsRows(ix, rec) {
    const day = (d) => String(d || "").slice(0, 10);
    const key = (a, h, d) => `${a}@${h}@${day(d)}`;
    // every other score each graded game showed (the tracker's games: each sim game's final, the likeliest scores), so
    // its line checks the real final against all of them (8 December)
    const shownOf = new Map(((((rec || {}).summary || {}).score || {}).games || []).filter((g) => g && g.a && g.h)
      .map((g) => [key(g.a, g.h, g.d), g]));
    const graded = ((rec || {}).games || []).filter((r) => r && r.final && r.typical && r.typical.away != null
      && r.typical.home != null && r.final.away != null && r.final.home != null)
      .map((r) => {
        const tg = shownOf.get(key(r.away, r.home, r.date)) || {};
        return { away: r.away, home: r.home, date: day(r.date), tp: [Number(r.typical.away), Number(r.typical.home)],
          pH: Number(r.p_home_win), final: [Number(r.final.away), Number(r.final.home)], s: tg.s, l: tg.l, o: tg.o };
      });
    const seen = new Set(graded.map((r) => key(r.away, r.home, r.date)));
    const board = new Map(boardGames().filter((g) => !g.fight).map((g) => [fileFor(g), g]));
    const ahead = [];
    ((ix || {}).games || []).forEach((r) => {
      const tp = Array.isArray(r.typical) && r.typical.length === 2 ? r.typical.map(Number) : null;
      if (!r || !tp || !tp.every(Number.isFinite) || seen.has(key(r.away, r.home, r.date))) return;
      const g = board.get(r.file) || null;
      // the index carries each game's other scores (its sim games' finals, its likeliest: simgame_build.index_doc)
      ahead.push({ away: r.away, home: r.home, date: day(r.date), tp, pH: Number(r.p_home_win), g, s: r.shown, l: r.likely,
        slug: g ? slugOf(g) : "", live: g ? liveScoreOf(g) : null, start: g ? startOf(g) : Date.parse(`${day(r.date)}T12:00:00`) });
    });
    // a game the board has as over joins the finished ones (its final known, the record's grade still to come)
    const over = ahead.filter((x) => x.live && x.live.over);
    const still = ahead.filter((x) => !(x.live && x.live.over)).sort((a, b) => a.start - b.start);
    const done = over.map((x) => ({ ...x, final: x.live.xy, pending: true })).concat(graded)
      .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0));
    return { ahead: still, graded: done };
  }
  function finalsLine(x, within) {
    const ours = `${esc(x.away)} ${esc(x.tp[0])}, ${esc(x.home)} ${esc(x.tp[1])}`;
    const pH = Number.isFinite(x.pH) ? x.pH : null;
    const fav = pH == null ? "" : ` · ${esc(pH >= 0.5 ? x.home : x.away)} wins ${pct(pH >= 0.5 ? pH : 1 - pH)}`;
    const day = x.g ? whenOf(x.g) : x.date ? whenOf({ date: x.date, kickoff: "" }) : "";
    const head = x.slug ? `<a class="sgf-go" href="#sim/${esc(LG)}/${esc(x.slug)}"><b>${esc(x.away)} at ${esc(x.home)}</b>${
      day ? `<span>${esc(day)}</span>` : ""}</a>`
      : `<span class="sgf-go"><b>${esc(x.away)} at ${esc(x.home)}</b>${day ? `<span>${esc(day)}</span>` : ""}</span>`;
    const f = x.final;
    // the real final against every score the game showed, our final first (finalVerdict), each one under a fold
    const g = { a: x.away, h: x.home, f, t: x.tp, s: x.s, l: x.l, o: x.o };
    const every = f && (Object.keys(x.s || {}).some((k) => k !== "typical") || (x.l || []).length)
      ? `<details class="sgf-all"><summary>Every score we showed</summary>${gameScoresHTML(g, within)}</details>` : "";
    const now = f ? `<span>Final: ${esc(x.away)} ${esc(f[0])}, ${esc(x.home)} ${esc(f[1])} ${finalVerdict(g, within)}${
      winnerMark(x.tp, f)}${x.pending ? " · on the record once its box score is in" : ""}</span>${every}`
      : x.live ? `<span class="sgf-live">Now: ${esc(x.away)} ${esc(x.live.xy[0])}, ${esc(x.home)} ${esc(x.live.xy[1])}${
        x.live.at ? ` · ${esc(x.live.at)}` : ""}</span>` : "";
    return `<li class="sgr-game sgf-game">${head}<span>Our final: <b class="sgf-score">${ours}</b>${fav}</span>${now}</li>`;
  }
  function finalsHTML(ix, rec) {
    const { ahead, graded } = finalsRows(ix, rec);
    if (!ahead.length && !graded.length) return "";
    const within = Number((((rec || {}).summary || {}).score || {}).within) || 0;
    const part = (title, rows, sub, key) => {
      if (!rows.length) return "";
      const shown = rows.slice(0, FINALS_SHOWN).map((x) => finalsLine(x, within)).join("");
      const rest = rows.slice(FINALS_SHOWN);
      return `<li class="sgr-head">${esc(title)} <span class="sgf-n">${esc(sub)}</span></li>${shown}${rest.length
        ? `<li class="sgr-game sgr-open sgf-more"><details data-sgf="${key}"><summary><b>Show ${rest.length} more</b></summary>
          <ul class="sgr-games">${rest.map((x) => finalsLine(x, within)).join("")}</ul></details></li>` : ""}`;
    };
    // the record's own count of our finals (the final score tracker's), so this line and its tiles say one thing
    const t = ((rec || {}).summary || {}).score || {}, ev = t.every || {};
    // every score we showed (8 December): the games one of them called first, then our final's own
    const gradedSub = t.n && ev.n ? `the record: one of our scores called it exactly in ${ev.exact} of ${ev.n}, our final in ${
      t.exact}; winner right in ${t.winner} of ${t.n}`
      : t.n ? `the record: winner right in ${t.winner} of ${t.n}, ${t.close} close, ${t.exact} exact`
        : `${graded.length} ${graded.length === 1 ? "game" : "games"}`;
    return `<h3 class="sgl-day">Final scores we recommend</h3>
      <p class="sgl-lede">Our final score for each game: the final of its typical game, the one its card, its page and the
        record all say. The games to come first, then how each finished one ended, checked against every score the game
        showed: our final, each other sim game and the likeliest scores.</p>
      <ul class="sgr-games sgf-list">${part("Coming up and under way", ahead,
        `${ahead.length} ${ahead.length === 1 ? "game" : "games"}`, "ahead")}${part("Finished", graded, gradedSub, "graded")}</ul>`;
  }
  // The list's folds stay as the reader left them while the index and the record land again.
  const _sgfOpen = new Set();
  function showFinals(host, ix, rec) {
    const el = host.querySelector("#sg-finals");
    if (!el) return false;
    const html = finalsHTML(ix, rec);
    if (!html) return false;
    el.hidden = false;
    el.innerHTML = html;
    el.querySelectorAll("details[data-sgf]").forEach((d) => {
      if (_sgfOpen.has(d.dataset.sgf)) d.open = true;
      d.addEventListener("toggle", () => { if (d.open) _sgfOpen.add(d.dataset.sgf); else _sgfOpen.delete(d.dataset.sgf); });
    });
    return true;
  }
  // What the 10,000 games said, on each card (members): the typical final and who wins how often.
  const HOW_WORDS =["KO/TKO", "submission", "decision", "split decision", "majority decision", "a draw"];
  function decorate(host, ix) {
    if (!ix) return;
    if (Array.isArray(ix.fights)) {
      // a bout: the typical fight's ending, and each man's chance (red and blue)
      const fights = new Map(ix.fights.map((r) => [r.file, r]));
      host.querySelectorAll(".sgl-card[data-sim-file]").forEach((a) => {
        const r = fights.get(a.dataset.simFile), slot = a.querySelector(".sgl-sim");
        const skip = !r && slot ? (ix.skipped || []).find((x) => x && x.file === a.dataset.simFile) : null;
        if (skip) { slot.innerHTML = `<span class="sgl-said">Not simulated: ${esc(skipWhy(skip))}</span>`; return; }
        if (!r || !slot) return;
        const pa = Number(r.p_a_win) || 0, pb = Number(r.p_b_win) || 0, t = r.typical || {};
        const who = t.winner === 0 ? r.a : t.winner === 1 ? r.b : "";
        const how = HOW_WORDS[t.method] || "";
        const when = t.method != null && t.method < 2 ? `, round ${t.round} (${clockText(t.secs)})` : "";
        slot.innerHTML = `<span class="sgl-said">Our call: <b>${who ? `${esc(lastOf(who))} by ${esc(how)}${esc(when)}` : "a draw"}</b>
          · ${esc(lastOf(pa >= pb ? r.a : r.b))} wins ${pct(Math.max(pa, pb))}</span><span class="sgl-bar" aria-hidden="true"><i
          style="flex:${pa.toFixed(3)};background:#e0303e"></i><i style="flex:${pb.toFixed(3)};background:#2f7bf6"></i></span>`;
      });
      return;
    }
    const by = new Map((ix.games || []).map((r) => [r.file, r]));
    host.querySelectorAll(".sgl-card[data-sim-file]").forEach((a) => {
      const r = by.get(a.dataset.simFile), slot = a.querySelector(".sgl-sim");
      const skip = !r && slot ? (ix.skipped || []).find((x) => x && x.file === a.dataset.simFile) : null;
      if (skip) { slot.innerHTML = `<span class="sgl-said">Not simulated: ${esc(skipWhy(skip))}</span>`; return; }
      if (!r || !slot || !(r.typical || r.median)) return;
      const tp = Array.isArray(r.typical) && r.typical.length === 2 ? r.typical : [r.median.away, r.median.home];
      const pH = Number(r.p_home_win) || 0, fav = pH >= 0.5 ? r.home : r.away, pF = pH >= 0.5 ? pH : 1 - pH;
      const [cA, cH] = brandColours(teamInfo(r.away), teamInfo(r.home));
      // a questionable starter's game is played both ways (showSits): the list says so
      const sits = (r.sits || []).filter((m) => m && m.starter);
      slot.innerHTML = `<span class="sgl-said">Our final: <b>${esc(r.away)} ${esc(tp[0])}, ${esc(r.home)} ${esc(tp[1])}</b>
        · ${esc(fav)} wins ${pct(pF)}</span><span class="sgl-bar" aria-hidden="true"><i style="flex:${(1 - pH).toFixed(3)};background:${esc(cA)}"></i><i
        style="flex:${pH.toFixed(3)};background:${esc(cH)}"></i></span>${sits.length ? `<span class="sgl-sits">Also played if ${
        esc(sits.map((m) => m.starter).join(" or "))} sits</span>` : ""}`;
    });
    // HOW FAR THE SLATE HAS GOT (2026-12-02): a big night's list fills game by game, soonest first, so the list says
    // how many of its games are played so far rather than leaving the rest blank
    const prog = typeof host.querySelector === "function" ? host.querySelector("#sgl-progress") : null;
    if (prog) {
      const skip = new Set((ix.skipped || []).map((x) => x && x.file));
      const list = boardGames().filter((g) => slugOf(g) && !g.fight);
      const done = list.filter((g) => by.has(fileFor(g)) && !startedOf(g)).length;
      const left = list.filter((g) => !by.has(fileFor(g)) && !skip.has(fileFor(g)) && !startedOf(g)).length;
      prog.hidden = !left;
      prog.textContent = left ? `${done} of the ${done + left} games still to start here are simulated so far. The other ${
        left} are being played, the soonest first, and each shows here when it is done.` : "";
    }
  }
  function gameHTML(league, g, slug) {
    const line = lineOf(g);
    if (g.fight) {
      const div = [String(g.division || "").replace(/_/g, " "), `${g.rounds || 3} rounds`, g.venue].filter(Boolean).join(" · ");
      return `<div class="sgp" data-game="${esc(slug)}">
      <div class="sgp-nav"><a class="btn-quiet sgp-back" href="#sim">‹ All sim fights</a>
        <a class="btn-quiet" href="#ufc">The fight card ›</a></div>
      <div class="sgp-head"><span class="sgl-team"><b>${esc(g.away)}</b></span><span class="sgl-at">vs</span>
        <span class="sgl-team"><b>${esc(g.home)}</b></span>
        <small>${esc(whenOf(g))}${div ? ` · ${esc(div)}` : ""}${line ? ` · ${esc(line)}` : ""}</small></div>
      <div id="sgp-graded"></div>
      <div id="sgp-viewer" class="sg-slot"></div></div>`;
    }
    return `<div class="sgp" data-game="${esc(slug)}">
      <div class="sgp-nav"><a class="btn-quiet sgp-back" href="#sim">‹ All sim games</a>
        <a class="btn-quiet" href="#game/${esc(slug)}">The game report ›</a></div>
      <div class="sgp-head"><span class="sgl-team">${markOf(league, g.away, 34)}<b>${esc(nameOf(league, g.away))}</b></span>
        <span class="sgl-at">at</span><span class="sgl-team">${markOf(league, g.home, 34)}<b>${esc(nameOf(league, g.home))}</b></span>
        <small>${esc(whenOf(g))}${line ? ` · ${esc(line)}` : ""}</small></div>
      <div id="sgp-graded"></div>
      <div id="sgp-moved"></div>
      <div id="sgp-conditions"></div>
      <div id="sgp-sits"></div>
      <div id="sgp-viewer" class="sg-slot"></div>
      <div id="sgp-build"></div></div>`;
  }
  /* PLAYED ON AN OLDER LINE (2026-12-02): a game's sims are played on the line as it stood (the file's spread and
     total). When the board's has moved half a point or more since, and the game has not started, the page says so: the
     box plays the game again on the new line (simgame_build: a moved line is a new key), as its passes get to it. */
  function movedNote(doc, g) {
    if (!doc || doc.error || !g || g.fight || startedOf(g)) return "";
    const num = (x) => (x == null || x === "" || !Number.isFinite(Number(x)) ? null : Number(x));
    const moved = (a, b) => num(a) != null && num(b) != null && Math.abs(num(a) - num(b)) >= 0.5;
    if (!moved(doc.spread, g.spread) && !moved(doc.total, g.total)) return "";
    const then = lineOf({ home: g.home, away: g.away, spread: doc.spread, total: doc.total }), now = lineOf(g);
    if (!then || !now || then === now) return "";
    return `<p class="sgp-moved">These sims were played on ${esc(then)}. The line has moved to ${esc(now)} since, and
      the game is played again on it as the simulations work through the slate.</p>`;
  }
  /* INJURIES AND WEATHER IN THESE SIMS (2026-12-02; Ethan: "If they are questionable but looking like they will play,
     then we include them in the sim but if they are on IR or confirmed out then we don't use them ... a little warning
     saying injuries may vary"): above the game, before it starts, who its sims play without and who they play through
     a tag (the file's "injuries", engine/simgameboard.injury_note, off the board's own injury rows), the warning that
     injuries change until the clubs confirm them (the game is played again when a man goes in or out), and a football
     game's weather and what the sims do with it. */
  const CONFIRM_WORDS = { nfl: "NFL inactives come out 90 minutes before kickoff",
    cfb: "the schools' availability reports come out before kickoff" };
  const STATUS_SAID = { ir: "injured reserve", il: "injured list", gtd: "a game-time decision", pup: "PUP",
    nfi: "NFI", ltir: "long-term injured reserve" };
  const saidStatus = (x) => STATUS_SAID[String(x || "").toLowerCase()] || String(x || "").toLowerCase();
  function conditionsNote(doc, g) {
    if (!doc || doc.error || !g || g.fight || startedOf(g)) return "";
    const inj = doc.injuries || {}, out = inj.out || [], inn = inj.in || [];
    const who = (rows) => rows.slice(0, 16).map(([player, team, status]) => `${esc(player)} (${esc(team || "")}${
      status ? `, ${esc(saidStatus(status))}` : ""})`).join(", ");
    const lines = [];
    if (out.length) lines.push(`<b>Not in these sims:</b> ${who(out)}.`);
    if (inn.length) lines.push(`<b>In them though listed:</b> ${who(inn)}.`);
    const when = CONFIRM_WORDS[LG];
    lines.push(`<span class="sgp-inj-warn">Injuries can change until the clubs confirm who plays${when ? ` (${esc(when)})`
      : ""}; a player listed out, doubtful or on injured reserve is left out, one listed questionable or day-to-day is
      in, and the game is played again when one goes in or out.</span>`);
    const w = doc.weather;
    if (w && !w.dome && (LG === "nfl" || LG === "cfb")) {
      lines.push(`<b>Weather:</b> ${esc(wxWords(w))}. Every kick plays in that wind (ten NFL seasons of kicks: a field
        goal’s chance falls with the wind and its length, and teams try fewer long ones)${wxPlayWords(doc.weather_play)};
        the line sets the score and each player’s projection carries the board’s weather step too.`);
    }
    return `<div class="sgp-inj">${lines.map((x) => `<p>${x}</p>`).join("")}</div>`;
  }
  /* RULED OUT SINCE THESE SIMS WERE PLAYED (2026-12-02; Ethan: "I see Puka Nacua in the rams vs chiefs sim but he's
     out for mcl surgery ... make sure we never run into that issue again for any sport"): the file's players against
     the injury report as it stands now (data/injuries.json, the app's own cached read, loadInjuryBoard), named in red
     above the game until the sims are played again without them (simgame_build plays such a game before any other
     change). Matched as the server matches (engine/simgameboard._norm: accents folded, a trailing Jr. or III dropped),
     on every status it reads as out (simgameboard.OUT_WORDS). */
  const OUT_NOW = ["out", "doubtful", "injured reserve", "ir", "il", "injured list", "7-day il", "10-day il",
    "15-day il", "60-day il", "ltir", "long-term injured reserve", "long term injured reserve", "suspended",
    "suspension", "pup", "physically unable to perform", "non-football injury", "nfi", "reserve", "inactive",
    "not with team", "out for season", "out indefinitely", "g league"];
  const NAME_FOLD = { "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ð": "d", "ß": "ss", "æ": "ae",
    "Æ": "Ae", "œ": "oe", "Œ": "Oe", "þ": "th", "Þ": "Th", "ı": "i" };
  const NAME_SUFFIX = new Set(["jr", "sr", "ii", "iii", "iv", "v"]);
  function normName(name) {
    const s = String(name || "").replace(/[łŁøØđĐðßæÆœŒþÞı]/g, (c) => NAME_FOLD[c]).normalize("NFKD")
      .replace(/\p{M}/gu, "");
    const words = s.toLowerCase().replace(/\./g, " ").replace(/[^a-z0-9 ]/g, "").split(/\s+/).filter(Boolean);
    while (words.length > 1 && NAME_SUFFIX.has(words[words.length - 1])) words.pop();
    return words.join("");
  }
  const outWord = (status) => {
    const x = String(status || "").trim().toLowerCase();
    return OUT_NOW.some((w) => x === w || x.startsWith(`${w} `));
  };
  // [[player as the file names him, status]] for each of the file's players the report now has out
  function ruledOutNow(doc, board, league) {
    const out = new Map();
    for (const r of ((((board || {}).sports || {})[league]) || [])) {
      if (r && r.player && outWord(r.status)) out.set(normName(r.player), r.status);
    }
    if (!out.size) return [];
    const seen = new Set(), got = [];
    for (const r of (doc && doc.roster) || []) {
      const k = normName(r && r[0]);
      if (k && out.has(k) && !seen.has(k)) { seen.add(k); got.push([r[0], out.get(k)]); }
    }
    return got;
  }
  function staleOutHTML(rows) {
    if (!rows.length) return "";
    const who = rows.slice(0, 8).map(([p, st]) => `${esc(p)} (${esc(saidStatus(String(st || "").toLowerCase()))})`);
    return `<p class="sgp-inj-stale"><b>Ruled out since these sims were played:</b> ${who.join(", ")}. The sims are being
      played again without them; until then these games still include them.</p>`;
  }
  // the warning into ``el`` (first), once the report is read, if the reader is still on the page
  function checkOutNow(el, doc, g) {
    if (!el || !doc || doc.error || !g || g.fight || startedOf(g) || typeof loadInjuryBoard !== "function") return;
    const lg = LG;
    loadInjuryBoard().then((board) => {
      const html = el.isConnected ? staleOutHTML(ruledOutNow(doc, board, lg)) : "";
      if (html) el.insertAdjacentHTML("afterbegin", html);
    }).catch(() => {});
  }
  /* IF HE SITS (2026-12-02; simgame_build plays it, engine/simgameboard.sits_inputs): a game whose starting
     quarterback is listed questionable is played a second time as the board's if-he-sits version has it — his backup
     starts, his receivers move by what the board measured, and the line moves by what the market did in the same
     spot. The page offers both; the parlay builder stays on the game as the board has it. */
  const STATUS_WORDS = { QUESTIONABLE: "questionable", GTD: "a game-time decision" };
  function sitsNote(m, g) {
    const team = nameOf(LG, m.team), pts = Math.abs(Number(m.points) || 0);
    const line = lineOf({ home: g.home, away: g.away, spread: m.spread, total: m.total });
    const move = pts
      ? `the line gives ${esc(team)} ${pts} fewer points, what the market took off a team in 250 first starts behind a
        backup like him (2016–2025); those teams then scored what the new line said`
      : "the line holds: in 140 first starts behind a backup as good as the starter (2016–2025), the market did not move";
    const status = STATUS_WORDS[String(m.status || "").toUpperCase()] || "questionable";
    return `${esc(m.starter)} is listed ${esc(status)}. In this version ${esc(m.replacement)} starts, ${esc(team)}’s
      receivers are priced as the board prices them behind him, and ${move}${line ? ` (${esc(line)})` : ""}.${
      m.news && m.news.text ? ` <q>${esc(m.news.text)}</q>` : ""}`;
  }
  function sitsHTML(sits, on, g) {
    const btn = (file, label, sub) => `<button type="button" class="sgp-sit${on === file ? " on" : ""}" data-file="${
      esc(file)}" aria-pressed="${on === file}">${esc(label)}<small>${esc(sub)}</small></button>`;
    const starters = sits.map((m) => m.starter).join(" and ");
    const picked = sits.find((m) => m.file === on);
    return `<div class="sgp-sits" role="group" aria-label="Who starts at quarterback">${
      btn("", `If ${starters} ${sits.length > 1 ? "play" : "plays"}`, "as the board has it")}${
      sits.map((m) => btn(m.file, `If ${m.starter} sits`, `${m.replacement} starts`)).join("")}</div>${
      picked ? `<p class="sgp-sits-note">${sitsNote(picked, g)}</p>` : ""}`;
  }
  function showSits(host, g, slug, ix, ctx) {
    const el = host.querySelector("#sgp-sits");
    const row = ((ix || {}).games || []).find((x) => x && x.file === fileFor(g));
    const sits = ((row || {}).sits || []).filter((m) => m && m.file && m.starter && m.replacement);
    const page = host.querySelector(".sgp");
    if (!el || !sits.length || !page || page.dataset.game !== slug) return;
    let on = "";
    el.innerHTML = sitsHTML(sits, on, g);
    el.addEventListener("click", (e) => {
      const b = e.target.closest(".sgp-sit");
      if (!b || b.dataset.file === on) return;
      on = b.dataset.file || "";
      el.innerHTML = sitsHTML(sits, on, g);
      const build = host.querySelector("#sgp-build"), note = host.querySelector("#sgp-moved");
      const cond = host.querySelector("#sgp-conditions");
      if (build) build.hidden = !!on;
      if (note) note.hidden = !!on;
      if (cond) cond.hidden = !!on;
      mount(host.querySelector("#sgp-viewer"), { ...ctx, file: on || undefined });
    });
  }
  function showGraded(host, g, rec) {
    if (g.fight) {
      const el = host.querySelector("#sgp-graded");
      const r = ((rec || {}).fights || []).find((x) => x.a === g.away && x.b === g.home && String(x.date || "") === String(g.date || ""));
      if (el && r) el.innerHTML = `<ul class="sgr-games sgr-one"><li class="sgr-head">How this sim did</li>${fightLine(r)}</ul>`;
      return;
    }
    const el = host.querySelector("#sgp-graded");
    const r = ((rec || {}).games || []).find((x) => x.away === g.away && x.home === g.home
      && String(x.date || "") === String(g.date || "").slice(0, 10));
    if (!el || !r) return;
    el.innerHTML = `<ul class="sgr-games sgr-one"><li class="sgr-head">How this sim did</li>${gradedLine(r)}</ul>${
      gradedPlayersHTML(r)}${gradedPicksHTML(r)}`;
  }
  /* WHICH PLAYERS THE SIMS HAD RIGHT (engine/simrecord LINE_DAYS, 2026-12-02; Ethan: "record all that dtat too too see
     what we get right and wrong"): a finished game's page lists every graded player's real line beside the range its
     10,000 games gave, while the game's page is kept: inside it, above it or below it. */
  function gradedPlayersHTML(r) {
    const rows = ((r && r.lines) || []).filter((x) => Array.isArray(x) && x.length >= 7 && x[3] != null && x[5] != null);
    if (!rows.length) return "";
    const sideOf = (s) => (s === 0 || s === "away" || (s != null && s === r.away) ? 0 : 1);
    const one = (x, side) => {
      const [name, , st, p10, p50, p90, real] = x, v = Number(real);
      const [word, mark, cls] = v < Number(p10) ? ["below", "↓", "sgr-miss"] : v > Number(p90) ? ["above", "↑", "sgr-miss"]
        : ["inside", "✓", "sgr-hit"];
      return `<tr><td>${esc(name)}<small class="sgr-sub">${esc(side ? r.home : r.away)} · ${esc(STAT_WORDS[st] || st)}</small></td>
        <td class="num">${esc(p50)} <small>(${esc(p10)}–${esc(p90)})</small></td>
        <td class="num">${esc(v)}<em class="${cls}" title="${word} the range">${mark}</em></td></tr>`;
    };
    const body = [0, 1].map((side) => rows.filter((x) => sideOf(x[1]) === side).map((x) => one(x, side)).join("")).join("");
    const nIn = rows.filter((x) => Number(x[6]) >= Number(x[3]) && Number(x[6]) <= Number(x[5])).length;
    return `<div class="sgr-lines"><p class="sgr-head">Each player against the sims’ range · ${nIn} of ${rows.length} inside
      (8 in 10 is right)</p><table><thead><tr><th>Player</th><th class="num">Sims: median (10th–90th)</th>
      <th class="num">Real</th></tr></thead><tbody>${body}</tbody></table></div>`;
  }
  /* OUR PICKS AND PARLAYS AGAINST THE SIMS (engine/simrecord record_doc "picks" and "parlays", 2026-12-02): a finished
     game's page lists each of our graded picks and posted parlays on it, our chance beside the share of the 10,000
     games in which it came in, and how it really went. */
  function gradedPicksHTML(r) {
    const picks = ((r && r.picks) || []).filter((x) => Array.isArray(x) && x.length >= 7);
    const tickets = ((r && r.parlays) || []).filter((x) => Array.isArray(x) && x.length >= 6);
    if (!picks.length && !tickets.length) return "";
    const how = (v) => (v === 1 ? ["won", "✓", "sgr-hit"] : v === 0 ? ["lost", "✗", "sgr-miss"] : ["pushed", "–", "sgr-push"]);
    const chance = (v) => (v == null ? "—" : pct(v));
    const mark = (v) => { const [word, m, cls] = how(Number(v)); return `<em class="${cls}" title="${word}">${m}</em>`; };
    const pickRows = picks.map(([player, mkt, side, line, ours, sims, result, kind]) => {
      const under = ["under", "no"].includes(String(side || "").toLowerCase());
      const what = /^(anytime_|double_double$|triple_double$)/.test(String(mkt)) ? `${under ? "No " : ""}${PICK_WORDS[mkt] || mkt}`
        : `${under ? "Under" : "Over"} ${line} ${PICK_WORDS[mkt] || mkt}`;
      return `<tr><td>${esc(player)}<small class="sgr-sub">${esc(what)}${kind ? ` · ${kind === "edge" ? "Edge" : kind === "scorer" ? "Goal scorer" : kind === "longshot" ? "Long shot" : "Most likely"}`
        : ""}</small></td><td class="num">${chance(ours)}</td><td class="num">${chance(sims)}</td><td class="num">${mark(result)}</td></tr>`;
    }).join("");
    const ticketRows = tickets.map(([kind, n, ours, sims, , result]) => `<tr><td>${esc(ticketName(kind, n))}</td>
      <td class="num">${chance(ours)}</td><td class="num">${chance(sims)}</td><td class="num">${mark(result)}</td></tr>`).join("");
    const head = [picks.length ? `${picks.filter((x) => Number(x[6]) === 1).length} of ${picks.length} picks won` : "",
      tickets.length ? `${tickets.filter((t) => Number(t[5]) === 1).length} of ${tickets.length} parlays won` : ""]
      .filter(Boolean).join(" · ");
    return `<div class="sgr-lines sgr-picks"><p class="sgr-head">Our picks against the sims · ${head}</p><table><thead><tr>
      <th>Pick</th><th class="num">Ours</th><th class="num">Sims</th><th class="num">Result</th></tr></thead><tbody>${pickRows}${
      ticketRows}</tbody></table></div>`;
  }
  /* BUILD YOUR OWN PARLAY (2026-12-02): every priced prop on the game as the 10,000 games played it (the file's "legs",
     engine/simgame.leg_bits: [player, team, market, line, a bit a game for the over, one for a push]). A reader picks
     legs and the page counts the games in which every one came in, a pushed leg dropping out as a book settles it
     (every leg pushed: no result), beside the legs' own shares multiplied as if one said nothing of another. Counted,
     never priced: a book prices a same-game parlay its own way. */
  const BUILD_MAX = 6;
  const BUILD = { game: "", picks: [] };
  const BITS = new Map();
  function bitsOf(b64) {
    if (!b64) return null;
    let v = BITS.get(b64);
    if (!v) {
      const raw = typeof atob === "function" ? atob(b64) : Buffer.from(b64, "base64").toString("binary");
      v = new Uint8Array(raw.length);
      for (let i = 0; i < raw.length; i++) v[i] = raw.charCodeAt(i);
      BITS.set(b64, v);
    }
    return v;
  }
  const bitAt = (a, t) => (a ? (a[t >> 3] >> (t & 7)) & 1 : 0);
  function shareOf(b64, n) {
    const a = bitsOf(b64);
    if (!a || !n) return 0;
    let c = 0;
    for (let i = 0; i < a.length; i++) for (let x = a[i]; x; x &= x - 1) c += 1;
    return c / n;
  }
  // picks [[leg index, "over"|"under"]]: the games every leg came in (won), the games with every leg pushed (void),
  // each leg's own share and the shares multiplied (apart).
  // WHAT SINKS IT (2026-12-02): with two legs or more, each leg's "rest" (the share of the games in which every other
  // leg came in: the parlay with it taken off) and its "only" (the games in which it was the one leg that missed, the
  // rest coming in), off the same games; the leg with the most "only" games is the one that sank the parlay most.
  function buildCount(doc, picks) {
    const legs = (doc && doc.legs) || [], n = Number((doc || {}).trials) || 0;
    const sel = picks.map(([i, side]) => ({ over: bitsOf((legs[i] || [])[4]), push: bitsOf((legs[i] || [])[5]),
      under: side === "under" }));
    const each = sel.map(() => 0), rest = sel.map(() => 0), only = sel.map(() => 0);
    const res = new Int8Array(sel.length);                        // this game: 1 came in, -1 missed, 0 pushed
    let won = 0, voids = 0;
    for (let t = 0; t < n; t++) {
      let lost = 0, hits = 0;
      for (let k = 0; k < sel.length; k++) {
        const L = sel[k];
        if (bitAt(L.push, t)) { res[k] = 0; continue; }
        if (L.under ? !bitAt(L.over, t) : bitAt(L.over, t)) { res[k] = 1; hits += 1; each[k] += 1; }
        else { res[k] = -1; lost += 1; }
      }
      if (!lost) { if (hits) won += 1; else voids += 1; }
      if (sel.length > 1 && lost <= 1) {
        for (let k = 0; k < sel.length; k++) {
          // the rest came in: no other leg missed, and one of them came in (every other one pushed: no result)
          if (lost - (res[k] < 0 ? 1 : 0) || !(hits - (res[k] > 0 ? 1 : 0))) continue;
          rest[k] += 1;
          if (res[k] < 0) only[k] += 1;
        }
      }
    }
    const of = (c) => (n ? c / n : 0), shares = each.map(of);
    return { n, won, voids, each: shares, apart: shares.reduce((a, b) => a * b, 1), rest: rest.map(of), only: only.map(of) };
  }
  // the leg that sank the parlay most (three legs or more): its index on the slip, or -1 when no leg was ever the one
  function sinkerOf(c) {
    let k = -1;
    (c.only || []).forEach((x, j) => { if (x > 0 && (k < 0 || x > c.only[k])) k = j; });
    return (c.only || []).length > 2 ? k : -1;
  }
  function fairOdds(p) {
    if (!(p > 0 && p < 1)) return "—";
    const v = Math.round(p >= 0.5 ? -100 * p / (1 - p) : 100 * (1 - p) / p);
    return typeof oddsTxt === "function" ? oddsTxt(v) : `${v > 0 ? "+" : ""}${v}`;
  }
  const isScorer = (mkt) => /^anytime_/.test(String(mkt || ""));
  /* THE GAME'S OWN LINES (2026-12-02): the file's "game_legs" (engine/simgame.game_leg_bits: ["", home, market, line,
     the home side's or the over's bits, the push's]) ride after the props, so the engine's pairs keep their indexes,
     each carrying the away side for its words. A side or the total counts with a player's line as the games went. */
  const GAME_LEGS = new Set(["moneyline", "spread", "total"]);
  const isGameLeg = (leg) => !!leg && !leg[0] && GAME_LEGS.has(leg[2]);
  const TOTAL_UNIT = { nhl: "goals", mlb: "runs" };
  function withGameLegs(doc) {
    const extra = ((doc && doc.game_legs) || []).filter((g) => Array.isArray(g) && !g[0] && GAME_LEGS.has(g[2]))
      .map((g) => ["", g[1] || "", g[2], g[3], g[4], g[5], doc.away || ""]);
    return extra.length ? Object.assign({}, doc, { legs: [...((doc && doc.legs) || []), ...extra] }) : doc;
  }
  const signedLine = (v) => (v > 0 ? `+${v}` : v < 0 ? `−${Math.abs(v)}` : "pick’em");
  // a game leg's side in words: the home side or the over is "over", the away side or the under "under"
  function gameSideWords(leg, side) {
    const [, home, mkt, line] = leg, under = side === "under", away = leg[6] || "";
    if (mkt === "total") return `${under ? "Under" : "Over"} ${line} ${TOTAL_UNIT[LG] || "points"}`;
    const who = under ? away : home;
    return mkt === "moneyline" ? `${who} to win` : `${who} ${signedLine(under ? -Number(line) : Number(line))}`;
  }
  // a scorer's leg says its own words: "anytime TD" or "no TD" (a goal's the same)
  const SCORER_WORDS = { anytime_td: ["anytime TD", "no TD"], anytime_goal: ["anytime goal", "no goal"] };
  function buildLegWords(leg, side) {
    const [player, , mkt, line] = leg, under = side === "under";
    if (isGameLeg(leg)) return gameSideWords(leg, side);
    if (isScorer(mkt)) return `${short(player)} ${(SCORER_WORDS[mkt] || [PICK_WORDS[mkt] || mkt, `no ${PICK_WORDS[mkt] || mkt}`])[under ? 1 : 0]}`;
    return `${short(player)} ${under ? "under" : "over"} ${line} ${PICK_WORDS[mkt] || mkt}`;
  }
  // A leg's hits as bytes, a bit a game: the over's bits, or for an under the games it neither went over nor pushed
  const POP = new Uint8Array(256).map((_, i) => { let c = 0; for (let x = i; x; x &= x - 1) c += 1; return c; });
  function hitsOf(doc, i, side) {
    const leg = ((doc && doc.legs) || [])[i] || [], n = Number((doc || {}).trials) || 0, size = (n + 7) >> 3;
    const over = bitsOf(leg[4]), push = bitsOf(leg[5]), out = new Uint8Array(size);
    for (let b = 0; b < size; b++) {
      const o = over ? over[b] || 0 : 0;
      out[b] = side === "under" ? ~(o | (push ? push[b] || 0 : 0)) & 255 : o;
    }
    if (side === "under" && n % 8) out[size - 1] &= (1 << (n % 8)) - 1;          // no game past the last
    return out;
  }
  const popOf = (a) => { let c = 0; for (let b = 0; b < a.length; b++) c += POP[a[b]]; return c; };
  // WHAT RIDES WITH A LEG: with one leg on the slip, the other legs on the game that came in with it most often
  // against their shares multiplied (at least 15% more often, together in at least one game in twenty), best first;
  // the same player's same stat at another line is left out (it says nothing new).
  /* TWO UNDERS THE BOOKS WILL NOT PARLAY (8 December 2026; Ethan: "we can't parlay under steals and under blocks
     together"): a steals under beside a blocks under, whoever's (engine/parlays.NO_UNDER_PAIR). The engine suggests
     no such pair; a file kept from before is held to the same, the riders never offer one, and a slip that has both
     says so. */
  const NO_UNDER_PAIR = ["stl", "blk"];
  const booksRefuse = (ma, sa, mb, sb) => sa === "under" && sb === "under" && ma !== mb
    && NO_UNDER_PAIR.includes(ma) && NO_UNDER_PAIR.includes(mb);
  function ridersOf(doc, pick, top = 3) {
    const legs = (doc && doc.legs) || [], n = Number((doc || {}).trials) || 0;
    const [ai, aside] = pick, a = legs[ai];
    if (!a || !n) return [];
    const A = hitsOf(doc, ai, aside), pa = popOf(A) / n;
    const out = [];
    legs.forEach((leg, i) => {
      if (i === ai || (leg[0] === a[0] && leg[2] === a[2])) return;
      if (isGameLeg(leg) && isGameLeg(a) && leg[2] !== "total" && a[2] !== "total") return;
      ["over", "under"].forEach((side) => {
        if (booksRefuse(a[2], aside, leg[2], side)) return;
        const B = hitsOf(doc, i, side);
        let both = 0;
        for (let b = 0; b < A.length; b++) both += POP[A[b] & B[b]];
        const pb = popOf(B) / n, together = both / n, apart = pa * pb;
        if (together >= 0.05 && apart > 0 && together >= apart * 1.15) out.push({ i, side, together, apart, lift: together / apart });
      });
    });
    return out.sort((x, y) => y.lift - x.lift || y.together - x.together).slice(0, top);
  }
  /* SAVE TO MY BETS (2026-12-02): a parlay built here goes into My Bets as a slip (js/slip.js entryOf's shape), so the
     Live tab follows it and the box score settles it as any saved slip (server _ask_track, engine/slipgrade.clean_slip).
     The markets a saved slip may carry are slipgrade's own (tests/test_sim_builder holds the two lists together); a
     scorer's leg is a yes or a no there. */
  const SLIP_MARKETS = new Set(["pass_yds", "pass_td", "pass_att", "pass_cmp", "pass_int", "rush_yds", "rush_att",
    "rec_yds", "receptions", "rush_rec_yds", "pass_rush_yds", "anytime_td", "pts", "reb", "ast", "pra", "pts_reb",
    "pts_ast", "reb_ast", "fg3m", "stl", "blk", "tov", "hits", "total_bases", "home_runs", "strikeouts", "outs", "sog",
    "points", "goals", "assists", "blocks", "anytime_goal", "saves", "moneyline", "spread", "total"]);
  const myBets = () => (typeof mbLoad === "function" && typeof mbSave === "function" ? { load: mbLoad, save: mbSave } : null);
  const keyOf = (t) => { let h = 5381; for (let i = 0; i < t.length; i++) h = ((h * 33) ^ t.charCodeAt(i)) >>> 0; return `sg${h.toString(36)}`; };
  function slipLegs(doc, picks) {
    return picks.map(([i, side]) => {
      const [player, team, mkt, line] = doc.legs[i], scorer = isScorer(mkt);
      if (isGameLeg(doc.legs[i])) {
        const total = mkt === "total", away = side === "under";
        return { sport: LG, player: "", team: total ? "" : away ? doc.legs[i][6] || "" : team,
          game: `${doc.away} @ ${doc.home}`, market: mkt, side: total ? side : "team",
          line: mkt === "spread" ? (away ? -Number(line) : Number(line)) : total ? Number(line) : 0, odds: null,
          text: buildLegWords(doc.legs[i], side) };
      }
      return { sport: LG, player, team, game: `${doc.away} @ ${doc.home}`, market: mkt,
        side: scorer ? (side === "under" ? "no" : "yes") : side, line: scorer ? 0.5 : Number(line), odds: null,
        text: buildLegWords(doc.legs[i], side) };
    });
  }
  const slipKeyOf = (doc, picks) => keyOf(slipLegs(doc, picks).map((l) => [l.player || l.team, l.market, l.side, l.line].join(":"))
    .sort().join("|") + `|${doc.away}@${doc.home}|${String(doc.date || "").slice(0, 10)}`);
  function slipEntry(doc, picks, odds, stake) {
    const legs = slipLegs(doc, picks), desc = `${legs.length}-leg parlay: ${legs.map((l) => l.text).join(" + ")}`;
    return { id: Date.now() + "" + Math.floor(Math.random() * 1e4), book: "Other", sport: LG.toUpperCase(),
      date: String(doc.date || "").slice(0, 10), desc: desc.length > 160 ? `${desc.slice(0, 159)}…` : desc, stake, odds,
      result: "pending", src: "slip", slip_key: slipKeyOf(doc, picks), from: "sim", legs };
  }
  function saveHTML(doc, picks) {
    const b = myBets();
    if (!b || picks.length < 2) return "";
    if (!picks.every(([i]) => SLIP_MARKETS.has((doc.legs[i] || [])[2]))) {
      return `<p class="sgb-note">A leg on this slip can’t be followed live yet, so it can’t be saved to My Bets.</p>`;
    }
    const key = slipKeyOf(doc, picks), have = b.load().find((x) => x && x.slip_key === key);
    if (have) return `<p class="sgb-note">Saved to My Bets${have.result === "pending" ? " · followed on the Live tab" : ""}.</p>`;
    return `<div class="sgb-save"><label>Your book’s price <input data-sgb-odds inputmode="text" placeholder="+450"></label>
      <label>Stake $<input data-sgb-stake inputmode="decimal" placeholder="10"></label>
      <button type="button" class="btn-quiet sgb-save-btn">Save to My Bets</button>
      <span class="sgb-note">We follow it on the Live tab and settle it in My Bets when the box score does.</span></div>`;
  }
  function saveSlip(el, doc) {
    const b = myBets(), box = el.querySelector(".sgb-save");
    if (!b || !box) return;
    const note = box.querySelector(".sgb-note");
    const parseOdds = typeof mbParseOdds === "function" ? mbParseOdds : (x) => (Math.abs(parseFloat(x)) >= 100 ? Math.round(parseFloat(x)) : null);
    const odds = parseOdds((box.querySelector("[data-sgb-odds]") || {}).value);
    const stake = Number(String((box.querySelector("[data-sgb-stake]") || {}).value || "").replace(/[$,\s]/g, ""));
    if (!odds) { note.textContent = "Type the price your book gave the parlay, like +450."; return; }
    if (!(stake > 0)) { note.textContent = "Type the stake you placed it for."; return; }
    const bets = b.load(), key = slipKeyOf(doc, BUILD.picks);
    if (!bets.some((x) => x && x.slip_key === key)) {
      bets.push(slipEntry(doc, BUILD.picks, odds, stake));
      b.save(bets);
      // a count, never the bet
      if (typeof window.track === "function") window.track("bet_logged", "sim");
    }
    paintSlip(el, doc);
  }
  /* WATCH IT COME IN (2026-12-02): each game shown above carries its own verdict on every prop the builder lists
     (engine/simgame.mark_shown: a character a prop, "1" over, "0" under, "2" a push, read off the game as it was
     played, never off the 10,000 games' bits, which the learned ranges stretch), and its number among the 10,000 (its
     seed) for the game's own lines. A slip whose every leg came in during a shown game offers to play that game in the
     viewer above. */
  const WATCH_ORDER = ["typical", "upset", "thriller", "shootout", "defense", "grinder", "goalfest", "duel", "slugfest",
    "blowout", "extras", "comeback"];
  const WATCH_WORDS = { typical: "the typical game", upset: "the upset", thriller: "the nail-biter",
    shootout: "the shootout", defense: "the defensive battle", grinder: "the grinder", goalfest: "the goal fest",
    slugfest: "the slugfest", blowout: "the blowout", extras: "the extra-innings game", comeback: "the comeback" };
  const watchWords = (k) => (k === "duel" ? (LG === "mlb" ? "the pitchers’ duel" : "the goalie duel") : WATCH_WORDS[k] || "");
  // the shown games in which every leg came in, a pushed leg dropping out as a book settles it
  function watchKinds(doc, picks) {
    const reps = (doc && doc.replays) || {}, legs = (doc && doc.legs) || [], n = Number((doc || {}).trials) || 0;
    const props = legs.filter((l) => !isGameLeg(l)).length;
    if (!picks.length) return [];
    return WATCH_ORDER.filter((k) => {
      const g = reps[k], v = g && typeof g.legs === "string" ? g.legs : "", t = g ? Number(g.seed) : -1;
      if (!watchWords(k) || v.length !== props || !(Number.isInteger(t) && t >= 0 && t < n)) return false;
      let hits = 0;
      for (const [i, side] of picks) {
        const leg = legs[i];
        if (!leg) return false;
        // the game's own lines are no player's, so the 10,000 games' bits are the game's own
        const c = isGameLeg(leg) ? (bitAt(bitsOf(leg[5]), t) ? "2" : bitAt(bitsOf(leg[4]), t) ? "1" : "0") : v[i];
        if (c === "2") continue;
        if (c !== (side === "under" ? "0" : "1")) return false;
        hits += 1;
      }
      return hits > 0;
    });
  }
  function watchSlipHTML(doc, picks) {
    const ks = watchKinds(doc, picks);
    if (!ks.length) return "";
    const who = picks.length === 1 ? "It" : "Every leg";
    const where = ks.length === 1 ? `${watchWords(ks[0])} above` : `${SMALL_N[ks.length] || ks.length} of the games above`;
    return `<div class="sgb-watch"><p class="sgl-lede">${who} came in during ${esc(where)}.</p>${ks.map((k) => `<button
      type="button" class="btn-quiet sgb-watch-btn" data-watch="${esc(k)}">▶ Watch ${esc(watchWords(k))}</button>`).join("")}</div>`;
  }
  // the kind picked plays in the viewer above (its own tab, which starts it), or from the start if it is the one shown
  function watchKind(host, k) {
    const v = host && host.querySelector("#sgp-viewer");
    if (!v) return;
    const attrs = ["data-sg-kind", "data-scr-kind", "data-srk-kind", "data-sdm-kind"];
    const tab = [...v.querySelectorAll(".sg-kind")].find((b) => attrs.some((a) => b.getAttribute(a) === k));
    if (tab && !tab.classList.contains("on")) tab.click();
    else {
      const start = v.querySelector(".sg-start");
      if (start && !start.hidden) start.click();
    }
    if (typeof v.scrollIntoView === "function") v.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  function buildSlipHTML(doc, picks) {
    if (!picks.length) return `<p class="sgb-empty">No legs yet: pick a side, an Over or an Under below (up to ${BUILD_MAX}).</p>`;
    const c = buildCount(doc, picks), p = c.n ? c.won / c.n : 0, settled = c.n - c.voids;
    // with three legs or more, each leg says how the rest did without it
    const rows = picks.map(([i, side], k) => `<li><span>${esc(buildLegWords(doc.legs[i], side))}${picks.length > 2
      ? `<small class="sgb-wo">without it, the rest came in ${pct(c.rest[k], 1)}</small>` : ""}</span>
      <b>${pct(c.each[k])}</b><button type="button" class="sgb-x" data-drop="${k}" aria-label="Take this leg off">×</button></li>`).join("");
    const lean = picks.length < 2 ? "" : p > c.apart * 1.1 ? "These legs tend to come in together"
      : p < c.apart * 0.9 ? "These legs tend to pull against each other" : "These legs come in together about as often as apart";
    const sk = sinkerOf(c);
    const sinker = sk < 0 ? "" : `<p class="sgl-lede">${esc(buildLegWords(doc.legs[picks[sk][0]], picks[sk][1]))} sank it most
      often: the only leg to miss in ${pct(c.only[sk], 1)} of the games. Without it, the rest came in together in
      ${pct(c.rest[sk], 1)}.</p>`;
    return `<ul class="sgb-picked">${rows}</ul>
      <div class="sgr-tiles sgb-out">
        <div class="sgr-tile"><b>${pct(p, 1)}</b><span>of the ${c.n.toLocaleString()} games had every leg come in</span></div>
        ${picks.length > 1 ? `<div class="sgr-tile"><b>${pct(c.apart, 1)}</b><span>the legs taken apart (each one’s own share
          multiplied)</span></div>` : ""}
        <div class="sgr-tile"><b>${esc(settled > 0 && c.won ? fairOdds(c.won / settled) : "—")}</b><span>fair odds by the
          sims’ count</span></div></div>
      ${lean ? `<p class="sgl-lede">${esc(lean)}.</p>` : ""}${refusedHTML(doc, picks)}${sinker}${watchSlipHTML(doc, picks)}${
        picks.length === 1 ? ridersHTML(doc, picks[0]) : ""}
      ${saveHTML(doc, picks)}<button type="button" class="btn-quiet sgb-clear">Clear the slip</button>`;
  }
  // a slip holding a steals under and a blocks under: the books will not take it as one ticket
  /* A PAIR ONE BOOK WON'T TAKE (engine/parlays.REFUSED_PAIRS' rows some books refuse; 8 December 2026: DraftKings
     would not take an over on assists beside an under on steals, FanDuel did). The pair stays on offer, and a slip
     holding it says which book won't take it. [market, side, market, side, book, words] */
  const ONE_BOOK_REFUSES = [["ast", "over", "stl", "under", "DraftKings", "an over on assists beside an under on steals"]];
  const bookRefuses = (ma, sa, mb, sb) => ONE_BOOK_REFUSES.find(([m1, s1, m2, s2]) =>
    (ma === m1 && sa === s1 && mb === m2 && sb === s2) || (ma === m2 && sa === s2 && mb === m1 && sb === s1));
  function refusedHTML(doc, picks) {
    const legs = (doc && doc.legs) || [];
    const hit = picks.some(([i, si], k) => picks.some(([j, sj], m) => m > k && legs[i] && legs[j]
      && booksRefuse(legs[i][2], si, legs[j][2], sj)));
    if (hit) return `<p class="sgl-lede sgb-refused">The books will not take a steals under and a blocks under on one
      ticket: take one of them off to bet this.</p>`;
    const one = [];
    picks.forEach(([i, si], k) => picks.forEach(([j, sj], m) => {
      const r = m > k && legs[i] && legs[j] && bookRefuses(legs[i][2], si, legs[j][2], sj);
      if (r && !one.includes(r)) one.push(r);
    }));
    return one.length ? `<p class="sgl-lede sgb-refused">${one.map((r) => esc(`${r[4]} won't take ${r[5]} on one ticket`))
      .join(". ")}: bet this one at another book.</p>` : "";
  }
  function ridersHTML(doc, pick) {
    const rows = ridersOf(doc, pick);
    if (!rows.length) return "";
    return `<p class="sgl-lede">Legs that ride with it in the sims:</p><ul class="sgb-riders">${rows.map((r) => `<li>
      <button type="button" class="btn-quiet sgb-add" data-leg="${r.i}" data-side="${r.side}">+ ${esc(buildLegWords(doc.legs[r.i], r.side))}</button>
      <small>together ${pct(r.together)} · apart ${pct(r.apart)}</small></li>`).join("")}</ul>`;
  }
  function builderHTML(doc) {
    const legs = (doc && doc.legs) || [], n = Number((doc || {}).trials) || 0;
    if (!legs.length || !n) return "";
    const by = new Map();
    const btn = (i, side, word, share) => `<button type="button" class="sgb-side" data-leg="${i}" data-side="${side}"
          aria-pressed="false">${word} <small>${pct(share)}</small></button>`;
    const sharesOf = (i) => {
      const o = shareOf(legs[i][4], n);
      return [o, Math.max(0, 1 - o - shareOf(legs[i][5], n))];
    };
    const gameIdx = legs.map((leg, i) => (isGameLeg(leg) ? i : -1)).filter((i) => i >= 0);
    const gameHTML = gameIdx.length ? `<div class="sgb-p sgb-game" data-find="${esc(`the game moneyline to win spread total
      over under ${doc.away || ""} ${doc.home || ""}`.toLowerCase().replace(/\s+/g, " "))}"><div class="sgb-who"><b>The game</b>
      <small>${esc(`${doc.away || ""} @ ${doc.home || ""}`)}</small></div><div class="sgb-chips">${gameIdx.map((i) => {
        const [o, u] = sharesOf(i), mkt = legs[i][2];
        const what = mkt === "moneyline" ? "To win" : mkt === "spread" ? "Spread" : `Total ${legs[i][3]}`;
        const word = (side) => (mkt === "total" ? (side === "under" ? "Under" : "Over") : esc(gameSideWords(legs[i], side)
          .replace(/ to win$/, "")));
        return `<span class="sgb-chip"><em>${esc(what)}</em>${btn(i, "over", word("over"), o)}${btn(i, "under", word("under"), u)}</span>`;
      }).join("")}</div></div>` : "";
    legs.forEach((leg, i) => {
      if (isGameLeg(leg)) return;
      const k = `${leg[1] || ""}|${leg[0]}`;
      if (!by.has(k)) by.set(k, []);
      by.get(k).push(i);
    });
    // the away side's players first, then the home side's, each in the board's order
    const side = (idx) => { const t = legs[idx[0]][1]; return t === doc.away ? 0 : t === doc.home ? 1 : 2; };
    const players = [...by.entries()].sort((a, b) => side(a[1]) - side(b[1])).map(([k, idx]) => {
      const [player, team] = [legs[idx[0]][0], legs[idx[0]][1]];
      const chips = idx.map((i) => {
        const [, , mkt, line] = legs[i], [o, u] = sharesOf(i);
        const what = isScorer(mkt) ? (PICK_WORDS[mkt] || mkt) : `${PICK_WORDS[mkt] || mkt} ${line}`;
        return `<span class="sgb-chip"><em>${esc(what)}</em>${btn(i, "over", isScorer(mkt) ? "Yes" : "Over", o)}${
          btn(i, "under", isScorer(mkt) ? "No" : "Under", u)}</span>`;
      }).join("");
      // found by his name, his club or any of his props' words ("rush", "receptions")
      const find = [player, team, ...idx.map((i) => PICK_WORDS[legs[i][2]] || legs[i][2])].join(" ").toLowerCase();
      return `<div class="sgb-p" data-find="${esc(find)}"><div class="sgb-who"><b>${esc(player)}</b>
        <small>${esc(team || "")}</small></div><div class="sgb-chips">${chips}</div></div>`;
    }).join("");
    // the pairs the engine found riding together most (engine/simgame.leg_pairs), each a button that adds both
    const sideWord = (x) => (x ? "under" : "over");
    const pairs = ((doc && doc.pairs) || []).filter((x) => Array.isArray(x) && legs[x[0]] && legs[x[2]]
      && !booksRefuse(legs[x[0]][2], sideWord(x[1]), legs[x[2]][2], sideWord(x[3])));
    const pairRow = ([i, si, j, sj, together, apart]) => `<li>
        <button type="button" class="btn-quiet sgb-pair" data-a="${i}:${sideWord(si)}" data-b="${j}:${sideWord(sj)}">+ ${
          esc(buildLegWords(legs[i], sideWord(si)))} and ${esc(buildLegWords(legs[j], sideWord(sj)))}</button>
        <small>together ${pct(together)} · apart ${pct(apart)}</small></li>`;
    // the first three open, the rest a tap away (a phone's screen is short)
    const pairsHTML = pairs.length ? `<p class="sgl-lede">The pairs on this game that came in together most often beyond
      their chances multiplied:</p><ul class="sgb-riders sgb-pairs">${pairs.slice(0, 3).map(pairRow).join("")}</ul>${
      pairs.length > 3 ? `<details class="sgb-more"><summary>${pairs.length - 3} more ${pairs.length - 3 === 1 ? "pair" : "pairs"}</summary>
        <ul class="sgb-riders sgb-pairs">${pairs.slice(3).map(pairRow).join("")}</ul></details>` : ""}` : "";
    return `<section class="sgb" aria-label="Build a parlay from this game">
      <h3 class="sgl-day">Build a parlay from this game</h3>
      <p class="sgl-lede">Pick any legs on this game, the winner, the spread and the total among them: the sims count the
        games in which every one came in together, so legs that move together (a passer and his receiver, a side and its
        back) count as they really go. Each side shows the share of the
        ${n.toLocaleString()} games it came in. The sims’ count, not a price: a book prices a same-game parlay its own way.</p>
      <div class="sgb-slip" aria-live="polite"></div>${pairsHTML}
      <input type="search" class="sgb-find" placeholder="Find a player, a club or a stat" aria-label="Find a player, a club or a stat">
      <div class="sgb-list">${gameHTML}${players}</div></section>`;
  }
  function paintSlip(el, doc) {
    const slip = el.querySelector(".sgb-slip");
    if (slip) slip.innerHTML = buildSlipHTML(doc, BUILD.picks);
    el.querySelectorAll(".sgb-side").forEach((b) => {
      const on = BUILD.picks.some(([i, side]) => String(i) === b.dataset.leg && side === b.dataset.side);
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  function showBuilder(host, doc0, slug) {
    const el = host.querySelector("#sgp-build");
    if (!el || !doc0 || doc0.error) return;
    const doc = withGameLegs(doc0);
    const html = builderHTML(doc);
    if (!html) return;
    if (BUILD.game !== slug) { BUILD.game = slug; BUILD.picks = []; }
    el.innerHTML = html;
    paintSlip(el, doc);
    el.addEventListener("click", (e) => {
      const side = e.target.closest(".sgb-side, .sgb-add"), drop = e.target.closest(".sgb-x");
      const pair = e.target.closest(".sgb-pair"), watch = e.target.closest(".sgb-watch-btn");
      if (watch) {
        watchKind(host, watch.dataset.watch);
        return;
      }
      if (pair) {
        // both legs of a pair on the slip (a leg already on it keeps its place, its side set to the pair's)
        [pair.dataset.a, pair.dataset.b].forEach((x) => {
          const [i, want] = [Number(String(x).split(":")[0]), String(x).split(":")[1]];
          const at = BUILD.picks.findIndex(([j]) => j === i);
          if (at >= 0) BUILD.picks[at] = [i, want];
          else if (BUILD.picks.length < BUILD_MAX) BUILD.picks.push([i, want]);
        });
      } else if (side) {
        const i = Number(side.dataset.leg), want = side.dataset.side;
        const at = BUILD.picks.findIndex(([j]) => j === i);
        if (at >= 0 && BUILD.picks[at][1] === want) BUILD.picks.splice(at, 1);
        else if (at >= 0) BUILD.picks[at] = [i, want];
        else if (BUILD.picks.length < BUILD_MAX) BUILD.picks.push([i, want]);
      } else if (drop) {
        BUILD.picks.splice(Number(drop.dataset.drop), 1);
      } else if (e.target.closest(".sgb-clear")) {
        BUILD.picks = [];
      } else if (e.target.closest(".sgb-save-btn")) {
        saveSlip(el, doc);
        return;
      } else return;
      paintSlip(el, doc);
    });
    const find = el.querySelector(".sgb-find");
    if (find) {
      find.addEventListener("input", () => {
        const q = find.value.trim().toLowerCase();
        el.querySelectorAll(".sgb-p").forEach((row) => { row.hidden = !!q && !row.dataset.find.includes(q); });
      });
    }
  }
  // The tab itself always opens the list, whichever game was open last.
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("click", (e) => {
      if (e.target.closest && e.target.closest('.nav-btn[data-view="sim"]')) appState().simGame = "";
    }, true);
  }
  function renderSim() {
    const host = document.getElementById("sim-body");
    if (!host) return;
    const st = appState();
    // "<league>/<game>" (or a game alone, the current league's): a league the address names is opened first
    const parts = String(st.simGame || "").split("/").filter(Boolean);
    // "<league>/<game>/<kind>": the kind of game the link opens on (a pick page's game that fits its pick, pickSims)
    START_KIND = parts.length >= 3 && /^[a-z]+$/.test(parts[parts.length - 1]) ? parts.pop() : "";
    const slug = parts.pop() || "", want = parts.pop() || "";
    if (want && want !== st.sport && typeof SPORT_CODES !== "undefined" && SPORT_CODES.includes(want)
      && typeof applySport === "function" && typeof load === "function") {
      st.sport = want; applySport(); load();
    }
    const league = st.sport || "nfl";
    setLeague(league);
    const sub = document.getElementById("sim-sub");
    if (!slug) {
      if (sub) sub.textContent = league === "ufc" ? "— every bout fought 10,000 times, five seconds at a time"
        : league === "nhl" ? "— every game played 10,000 times, shot by shot"
        : league === "mlb" ? "— every game played 10,000 times, pitch by pitch"
        : league === "nba" || league === "cbb" || league === "wnba" ? "— every game played 10,000 times, possession by possession"
        : "— every game played 10,000 times, snap by snap";
      host.innerHTML = listHTML(league);
      wireTabs(host);
      const ixP = loadIndex(league), recP = loadRecord(league);
      ixP.then((ix) => { if (!appState().simGame) decorate(host, ix); });
      recP.then((rec) => {
        if (appState().simGame) return;
        if (rec) showRecord(host, rec);
        else paneNote(host.querySelector("#sg-record"), "how the sims have done on every graded game");
      });
      if (league !== "ufc") {
        Promise.all([ixP, recP]).then(([ix, rec]) => {
          if (appState().simGame) return;
          if (!showFinals(host, ix, rec)) paneNote(host.querySelector("#sg-finals"), "our final score for every game");
        }).catch(() => {});
      }
      return;
    }
    const g = boardGames().find((x) => slugOf(x) === slug);
    if (!g) {
      host.innerHTML = st.data ? `<p class="empty">That ${league === "ufc" ? "fight is not on the card" : "game is not on the board"} any more. <a href="#sim">See every ${league === "ufc" ? "fight" : "game"}</a>.</p>`
        : `<div class="card sg-wait"><span class="sg-spin"></span>Loading the board…</div>`;
      return;
    }
    if (sub) sub.textContent = `— ${g.away} ${g.fight ? "vs" : "at"} ${g.home}`;
    const have = host.querySelector(".sgp");
    // the board's refresh: the game keeps playing (a link to another kind of the same game opens that one)
    if (have && have.dataset.game === slug && (have.dataset.kind || "") === START_KIND) return;
    host.innerHTML = gameHTML(league, g, slug);
    const sgp = host.querySelector(".sgp");
    if (sgp) sgp.dataset.kind = START_KIND;
    if (startedOf(g)) loadRecord(league).then((rec) => showGraded(host, g, rec));
    const d = st.data || {};
    const locked = !!(d.locked && d.locked.game_reports);
    const ctx = { game: g, slug, bare: true, league, locked };
    mount(host.querySelector("#sgp-viewer"), ctx);
    if (!locked && league === "nfl" && !startedOf(g)) loadIndex(league).then((ix) => showSits(host, g, slug, ix, ctx));
    if (!locked && !g.fight) {
      // drawn only if the reader is still on this game when its file lands
      loadSim(fileFor(g)).then((doc) => {
        const page = host.querySelector(".sgp");
        if (!page || page.dataset.game !== slug) return;
        const note = host.querySelector("#sgp-moved");
        if (note) note.innerHTML = movedNote(doc, g);
        const cond = host.querySelector("#sgp-conditions");
        if (cond) {
          cond.innerHTML = conditionsNote(doc, g);
          checkOutNow(cond.querySelector(".sgp-inj") || cond, doc, g);
        }
        showBuilder(host, doc, slug);
      });
    }
  }
  /* THE SIMS BEHIND A PICK (Ethan, 2026-12-02, beside DET ML −245: "when u click on a money line ... it shows why the
     outcome of the sim that makes the most sense and matches the money line ... Like we are showing how we got to that
     conclusion"). A game pick's page (js/detail.js renderGameBetPage) asks the game's file how often the pick came in
     across the 10,000 games, and which game shown on the Sim Games page fits it: the typical game when the pick's side
     is the sims' favourite (the typical game is one of the favourite's wins), the upset when it is the underdog, and for
     a spread or a total the first shown game it comes in in. That game is told in brief (each league's recapOf) with a
     link that opens it on its kind (START_KIND). The sims are played from the game's line and our board's projections,
     so their count follows the market's number: the section shows how the pick comes in, and says it is not a second
     opinion on the price. */
  const FIT_ORDER = {
    win: ["typical", "upset", "thriller", "comeback", "blowout"],
    fav: ["typical", "blowout", "shootout", "goalfest", "slugfest", "defense", "grinder", "duel", "comeback", "thriller"],
    dog: ["typical", "thriller", "upset", "comeback", "defense", "grinder", "duel", "shootout", "goalfest", "slugfest"],
    over: ["typical", "shootout", "goalfest", "slugfest", "extras", "thriller", "blowout", "comeback", "upset"],
    under: ["typical", "defense", "grinder", "duel", "thriller", "upset", "blowout", "comeback"] };
  const FIT_WORDS = { typical: "the typical game", upset: "the upset", thriller: "the nail-biter", shootout: "the shootout",
    defense: "the defensive battle", blowout: "the blowout", grinder: "the grinder", comeback: "the comeback",
    goalfest: "the goal fest", duel: "the duel", slugfest: "the slugfest", extras: "the extra-innings game" };
  // a comfortable win and a close one, as each sport counts them (the split under a moneyline's count)
  const CLEAR_BY = { nfl: 8, cfb: 8, nba: 10, cbb: 10, wnba: 10, nhl: 2, mlb: 3 };
  const PICK_SIM_LEAGUES = ["nfl", "cfb", "nba", "cbb", "wnba", "nhl", "mlb"];
  // the pick as the file can read it: a side's win, its spread, the game's total or a side's own, or null
  function pickTermsOf(b, sim) {
    const market = String((b && (b.bet_type || b.market)) || "").toLowerCase();
    const team = String((b && (b.team || b.pick)) || "");
    const side = String((b && b.side) || "").toLowerCase();
    const line = Number(b && b.line);
    const isHome = team && team === sim.home ? true : team && team === sim.away ? false : null;
    const over = /over/.test(side) ? true : /under/.test(side) ? false : null;
    if (market === "moneyline" && isHome !== null) return { kind: "win", isHome, team };
    if (market === "spread" && isHome !== null && Number.isFinite(line)) return { kind: "spread", isHome, team, line };
    if (market === "total" && over !== null && Number.isFinite(line)) return { kind: "total", over, line };
    if (market === "team_total" && isHome !== null && over !== null && Number.isFinite(line)) {
      return { kind: "team_total", isHome, team, over, line };
    }
    return null;
  }
  // whether a game shown (its final, away and home) has the pick coming in
  function pickHits(t, g) {
    const a = Number(g && g.away), h = Number(g && g.home);
    if (!t || !Number.isFinite(a) || !Number.isFinite(h)) return false;
    const mine = t.isHome ? h - a : a - h;
    if (t.kind === "win") return mine > 0;
    if (t.kind === "spread") return mine + t.line > 0;
    if (t.kind === "total") return t.over ? a + h > t.line : a + h < t.line;
    const pts = t.isHome ? h : a;
    return t.over ? pts > t.line : pts < t.line;
  }
  /* How often the pick came in across the games played, { p, push, about }, or null: a win off the file's own count, a
     spread off its margins (every one kept, the far ends holding what lies past them), a total off its own count at the
     game's line and off its totals elsewhere (football's and basketball's three to a bucket, read evenly inside it:
     about). A side's own total has no count in the file. */
  function pickShare(t, sim) {
    if (!t || !sim) return null;
    if (t.kind === "win") {
      // a side's own wins, counted off the margins (the same count its typical game or upset is one of); football's
      // p_home_win counts a tie as half a home win, so without the margins a side's wins are its share less that half
      const wh = Array.isArray(sim.margin_hist) ? sim.margin_hist : [];
      if (wh.length >= 3) {
        const mid = (wh.length - 1) / 2;
        let won = 0, tied = 0, all = 0;
        wh.forEach((c, i) => {
          const k = Number(c) || 0, m = (i - mid) * (t.isHome ? 1 : -1);
          all += k;
          if (m > 0) won += k; else if (m === 0) tied += k;
        });
        if (all) return { p: won / all, push: tied / all, about: false };
      }
      const ph = Number(sim.p_home_win), tie = Number(sim.p_tie) || 0;
      return Number.isFinite(ph) ? { p: Math.max(0, (t.isHome ? ph : 1 - ph) - tie / 2), push: tie, about: false } : null;
    }
    if (t.kind === "spread") {
      const mh = Array.isArray(sim.margin_hist) ? sim.margin_hist : [];
      if (mh.length < 3) return null;
      const off = (mh.length - 1) / 2;
      let won = 0, push = 0, all = 0;
      mh.forEach((c, i) => {
        const n = Number(c) || 0, m = (i - off) * (t.isHome ? 1 : -1) + t.line;
        all += n;
        if (m > 0) won += n; else if (m === 0) push += n;
      });
      return all ? { p: won / all, push: push / all, about: Math.abs(t.line) >= off } : null;
    }
    if (t.kind !== "total") return null;
    if (Number(sim.total) === t.line && Number.isFinite(Number(sim.p_over)) && !Number.isInteger(t.line)) {
      const po = Number(sim.p_over);
      return { p: t.over ? po : Math.max(0, 1 - po), push: 0, about: false };
    }
    const th = Array.isArray(sim.total_hist) ? sim.total_hist : [];
    if (!th.length) return null;
    let over = 0, at = 0, all = 0;
    const bucketed = Array.isArray(th[0]);
    if (bucketed) {
      th.forEach(([s, c]) => {
        const n = Number(c) || 0, lo = Number(s);
        all += n;
        for (let k = lo; k < lo + 3; k++) {
          if (k > t.line) over += n / 3; else if (k === t.line) at += n / 3;
        }
      });
    } else {
      th.forEach((c, k) => { const n = Number(c) || 0; all += n; if (k > t.line) over += n; else if (k === t.line) at += n; });
    }
    if (!all) return null;
    return { p: t.over ? over / all : Math.max(0, (all - over - at) / all), push: at / all, about: bucketed };
  }
  // the game shown on the Sim Games page that fits the pick (FIT_ORDER), or "" when none of them has it coming in
  function fitKind(t, sim) {
    const reps = (sim && sim.replays) || {};
    if (!t) return "";
    const order = t.kind === "win" ? FIT_ORDER.win : t.kind === "spread" ? (t.line < 0 ? FIT_ORDER.fav : FIT_ORDER.dog)
      : t.over ? FIT_ORDER.over : FIT_ORDER.under;
    return order.find((k) => reps[k] && pickHits(t, reps[k])) || "";
  }
  // a moneyline's count split three ways: its side comfortably, its side narrowly, the other side (and a tie)
  function winSplit(t, sim, league) {
    const mh = Array.isArray(sim.margin_hist) ? sim.margin_hist : [];
    if (t.kind !== "win" || mh.length < 3) return null;
    const off = (mh.length - 1) / 2, by = CLEAR_BY[league] || 8;
    const out = { big: 0, close: 0, lose: 0, tie: 0, all: 0, by };
    mh.forEach((c, i) => {
      const n = Number(c) || 0, m = (i - off) * (t.isHome ? 1 : -1);
      out.all += n;
      if (m >= by) out.big += n; else if (m > 0) out.close += n; else if (m < 0) out.lose += n; else out.tie += n;
    });
    return out.all ? out : null;
  }
  const breakEven = (o) => {
    const v = Number(o);
    return !Number.isFinite(v) || v === 0 ? null : v < 0 ? -v / (-v + 100) : 100 / (v + 100);
  };
  function pickSimsHTML(b, sim, t, kind, recap, league, slug) {
    const n = Number(sim.trials) || 10000, many = (x) => Math.round(x).toLocaleString("en-US");
    const share = pickShare(t, sim);
    const other = t.isHome ? sim.away : sim.home;
    const lineTxt = (x) => `${x > 0 ? "+" : ""}${x}`;
    let said = "";
    if (share && t.kind === "win") said = `${esc(t.team)} won ${many(share.p * n)} of the ${many(n)} simulated games.`;
    else if (share && t.kind === "spread") {
      said = `${esc(t.team)} covered ${esc(lineTxt(t.line))} in ${share.about ? "about " : ""}${many(share.p * n)} of the ${
        many(n)} simulated games${share.push >= 0.0005 ? `, with ${many(share.push * n)} landing on it` : ""}.`;
    } else if (share && t.kind === "total") {
      said = `The game went ${t.over ? "over" : "under"} ${esc(t.line)} in ${share.about ? "about " : ""}${many(share.p * n)} of the ${
        many(n)} simulated games${share.push >= 0.0005 ? `, with ${share.about ? "about " : ""}${many(share.push * n)} landing on it` : ""}.`;
    }
    const chance = Number(b.kind === "game" ? b.model_prob : b.win_prob);
    const need = breakEven(b.odds);
    const vs = [Number.isFinite(chance) ? `our chance ${pct(chance)}` : "",
      need != null && b.odds ? `the price ${esc(typeof oddsTxt === "function" ? oddsTxt(b.odds) : lineTxt(b.odds))} needs ${pct(need)} to break even` : ""]
      .filter(Boolean);
    const split = winSplit(t, sim, league);
    const splitTxt = split ? [`${esc(t.team)} by ${split.by} or more ${pct(split.big / split.all)}`,
      `${esc(t.team)} by ${split.by - 1 === 1 ? "1" : `1–${split.by - 1}`} ${pct(split.close / split.all)}`,
      `${esc(other)} ${pct(split.lose / split.all)}`, split.tie ? `tied ${pct(split.tie / split.all, 1)}` : ""].filter(Boolean).join(" · ") : "";
    const g = kind ? sim.replays[kind] : null;
    let fit = "";
    if (g) {
      const kn = Math.round((Number(g.share) || 0) * n);
      const winner = Number(g.home) > Number(g.away) ? sim.home : sim.away;
      const note = kind === "typical" ? `the game nearest the middle of all ${many(n)}, one of ${esc(winner)}’s ${many(kn)} wins`
        : kind === "upset" ? `the most typical of ${esc(winner)}’s ${many(kn)} wins as the underdog`
        : `the most typical of the ${many(kn)} games like it`;
      fit = `<div class="pps-fit">
        <div class="pps-fit-h">The game that fits this pick: <b>${esc(FIT_WORDS[kind] || kind)}</b><small>${note}</small></div>
        <div class="pps-final"><span>${mark(sim.away, 28)}<b>${esc(sim.away)}</b> ${esc(g.away)}</span><i>–</i>
          <span>${esc(g.home)} <b>${esc(sim.home)}</b>${mark(sim.home, 28)}</span></div>
        ${recap ? `<div class="pps-recap">${recap}</div>` : ""}
        <div class="pps-links"><a class="btn pps-watch" href="#sim/${esc(league)}/${esc(slug)}/${esc(kind)}">▶ Watch this game</a>
          <a class="btn-quiet" href="#sim/${esc(league)}/${esc(slug)}">All ${many(n)} games ›</a></div></div>`;
    } else if (share) {
      fit = `<p class="pps-lede">None of the games shown on the Sim Games page has this pick coming in.
        <a href="#sim/${esc(league)}/${esc(slug)}">See them ›</a></p>`;
    }
    const big = share ? `<b class="pps-big">${pct(share.p)}</b>` : "";
    const avg = !share && t.kind === "team_total" && sim.points
      ? `The sims had ${esc(t.team)} scoring ${esc(Number(sim.points[t.isHome ? "home" : "away"]).toFixed(1))} a game on average.` : "";
    return `<div class="card pps">
      ${said || avg ? `<div class="pps-top">${big}<span>${said || avg}</span></div>` : ""}
      ${share ? `<div class="pps-bar" role="img" aria-label="${pct(share.p)}"><i style="width:${(100 * share.p).toFixed(1)}%"></i></div>` : ""}
      ${vs.length ? `<p class="pps-vs">${vs.join(" · ")}</p>` : ""}
      ${splitTxt ? `<p class="pps-vs">${splitTxt}</p>` : ""}
      ${fit}
      <p class="pps-note">The sims are played from this game’s line and our board’s projections, so their count follows the
        market’s number rather than checking it: what they add is how the game gets there.</p></div>`;
  }
  function pickSims(el, b, league) {
    if (!el || !b) return;
    const lg = String(league || appState().sport || "");
    if (!PICK_SIM_LEAGUES.includes(lg)) return;
    setLeague(lg);
    const g = boardGames().find((x) => x.away === b.away && x.home === b.home)
      || (b.away && b.home && b.date ? { away: b.away, home: b.home, date: b.date } : null);
    if (!g) return;
    const slug = slugOf(g);
    // the count is the file's own (every league plays 10,000), said once the file is read
    const headOf = (n) => `<div class="section-title">What the sims say <span class="sub">— the ${n
      ? `${Number(n).toLocaleString("en-US")} ` : ""}simulated games behind this pick</span></div>`;
    let head = headOf(0);
    el.innerHTML = `${head}<div class="card pps sg-wait"><span class="sg-spin"></span>Reading the simulated games…</div>`;
    Promise.all([loadSim(fileFor(g)), skippedOf(g)]).then(([doc, why]) => {
      if (!el.isConnected) return;
      setLeague(lg);
      if (!doc || doc.error) {
        const locked = doc && doc.error === "locked";
        el.innerHTML = `${head}<div class="card pps${locked ? " ms-locked sg-locked" : ""}">${locked
          ? `<p class="pps-lede">Members see how often this pick came in across the 10,000 simulated games, and watch the game
            that fits it.</p>${lockedHTML(g)}`
          : `<p class="pps-lede">${esc(notYet(why, "The sims have not played this game yet. They play every game on the board 10,000 times, the soonest first; this section fills in when its turn comes."))}</p>`}</div>`;
        return;
      }
      const t = pickTermsOf(b, doc);
      if (!t) { el.innerHTML = ""; return; }
      head = headOf(Number(doc.trials) || 10000);
      const kind = fitKind(t, doc);
      const game = kind ? doc.replays[kind] : null;
      const draw = (recap) => {
        if (!el.isConnected) return;
        el.innerHTML = head + pickSimsHTML(b, doc, t, kind, recap, lg, slug);
        checkOutNow(el.querySelector(".pps"), doc, g);
      };
      if (!game) { draw(""); return; }
      if (lg === "nfl" || lg === "cfb") { draw(recapOf(doc, game)); return; }
      // the game in brief comes with its league's viewer (loaded the first time): the game first, then its words
      const [js, name] = lg === "nhl" ? ["js/simrink.js", "QBSimRink"] : lg === "mlb" ? ["js/simdiamond.js", "QBSimDiamond"]
        : ["js/simcourt.js", "QBSimCourt"];
      const tell = () => { try { return window[name].recapOf(doc, game) || ""; } catch (e) { return ""; } };
      if (window[name] && window[name].recapOf) { draw(tell()); return; }
      draw("");
      if (typeof loadRoom === "function") {
        loadRoom(js).then((ok) => { if (ok && window[name] && window[name].recapOf) draw(tell()); });
      }
    });
  }

  /* THE PAGE KEEPS ITS SHAPE WHILE A GAME PLAYS (Ethan, 7 December 2026: "the sim pages are very glitch trying too
     scroll and use the pages"). Measured at a phone's width, every viewer grew as its game played: the NFL's box score
     from 278 to 863 px, the NBA's cards from 740 to 1,843 and its play panel from nothing to 384, the ballpark's stage
     by 770. Everything under them slid down every few seconds under the reader's thumb, and an iPhone keeps no place on
     a page that changes above it. So each part that grows is drawn at a few points of its game (`drawAt(f)`, f the
     share of the game played; `drawAt(null)` the game as it stands) and held at least as tall as the tallest of them
     from the first play (`holdShape`), and never shorter than it has been after any draw (`holdTall`); a new width (a
     phone turned) measures again. A viewer's own state is the viewer's to put back in drawAt(null). */
  const HOLD_AT = [1, 0.75, 0.5, 0.25];
  // `more`: a viewer's own extra points, where it knows a part is at its tallest (baseball's longest at-bat)
  function holdShape(root, sels, drawAt, more) {
    if (!root || typeof drawAt !== "function") return;
    const els = sels.map((s) => root.querySelector(s)).filter(Boolean);
    root._sgHolding = true;
    root.dataset.sgHoldW = String(root.clientWidth || 0);
    try {
      els.forEach((e) => { e.style.minHeight = ""; });
      const tall = els.map(() => 0);
      HOLD_AT.concat(Array.isArray(more) ? more : []).forEach((f) => {
        try { drawAt(f); } catch (err) { return; }
        els.forEach((e, i) => { tall[i] = Math.max(tall[i], e.offsetHeight); });
      });
      drawAt(null);
      // a held part keeps its room even while it is empty (a play's panel before the tip: css/simgame.css)
      els.forEach((e, i) => {
        const h = Math.max(tall[i], e.offsetHeight);
        e.style.minHeight = h ? `${h}px` : "";
        if (h) e.dataset.sgHeld = "1"; else delete e.dataset.sgHeld;
      });
    } finally {
      root._sgHolding = false;
    }
  }
  // after a draw: no held part gets shorter than it has been; at a new width, `again` measures afresh
  function holdTall(root, sels, again) {
    if (!root || root._sgHolding) return;
    if (typeof again === "function" && root.dataset.sgHoldW && root.dataset.sgHoldW !== String(root.clientWidth || 0)) {
      again();
      return;
    }
    sels.forEach((s) => {
      const e = root.querySelector(s);
      if (!e) return;
      const h = e.offsetHeight;
      if (h > (parseFloat(e.style.minHeight) || 0)) e.style.minHeight = `${h}px`;
    });
  }
  /* THE TYPICAL GAME'S TAB SAYS OUR FINAL (7 December 2026): the tab read "the median of all 10,000" while the list,
     the record and the page's own game call the typical game's final "our final", the one score we recommend; the tab
     says that score now, in every league's viewer (KIT.typicalSub). `old` where a file carries no typical game. */
  function typicalSub(sim, old) {
    const t = ((sim && sim.replays) || {}).typical || {};
    const a = Number(t.away), h = Number(t.home);
    return Number.isFinite(a) && Number.isFinite(h) && t.away != null && t.home != null
      ? `our final: ${sim.away} ${a}, ${sim.home} ${h}` : old;
  }
  // the NFL's and college's viewer: what grows, and the game drawn at a share of its plays
  const SG_HOLD = ["#sg-board", "#sg-ticker", "#sg-wp", "#sg-box", "#sg-boxscore", "#sg-more"];
  function holdField(st) {
    if (!st || !st.el) return;
    const keep = { i: st.i, p: st.p, hold: st.hold };
    const last = st.game.plays.length - 1;
    holdShape(st.el, SG_HOLD, (f) => {
      if (f == null) Object.assign(st, keep);
      else Object.assign(st, { i: Math.round(f * last), p: 1 });
      paintAll(st, true);
    });
  }

  /* HOW THIS LOSES (docs/IDEAS.md idea 1, engine/losepaths, 9 December 2026): the game scripts a pick loses in most
     beyond its own average, each with how often it comes up across the games played and how often the pick loses in
     it. Counted off the same games as the pick's own share; nothing here prices it. Every league's viewer draws it. */
  function losesHTML(r) {
    const ls = ((r && r.loses) || []).filter((l) => l && l.how && l.share > 0);
    if (!ls.length) return "";
    const one = (l) => `${esc(l.how)} (1 in ${Math.max(2, Math.round(1 / l.share))} games; it loses ${pct(l.rate)} of them)`;
    // folded under the pick, as the game in brief is: a phone's table stays a list of picks until one is opened
    return `<details class="sg-loses"><summary>How it loses</summary><span>Loses most when ${ls.map(one).join("; or when ")}.</span></details>`;
  }

  window.renderSim = renderSim;
  // the NHL's viewer (js/simrink.js), the NBA's (js/simcourt.js), the UFC's (js/simfight.js) and the MLB's
  // (js/simdiamond.js) draw with these
  const KIT = { loadSim, fileFor, teamInfo, brandColours, mark, lockedHTML: (g) => lockedHTML(g), skippedOf, notYet,
    startKind, urlKind: () => START_KIND, holdShape, holdTall, typicalSub };

  window.QBSim = { mount, fileFor, boxThrough, words, frame, pickSims, losesHTML,
    _test: { kindAvgHTML, kindCount, pickTermsOf, pickHits, pickShare, fitKind, winSplit, pickSimsHTML, normName, ruledOutNow, staleOutHTML, banner, stateFor, sideColours, driveStart: (plays, i) => plays.indexOf(driveStart(plays, i)), setLeague,
      qText, gameSec, recordHTML, learnedHTML, gradedPlayersHTML, gradedPicksHTML, buildCount, sinkerOf, watchKinds, watchSlipHTML, watchKind, conditionsNote, wxWords, turfOf,
      builderHTML, wxPlayWords, wxTagOf,
      buildSlipHTML, fairOdds, ridersOf, showBuilder, slipEntry, SLIP_MARKETS: [...SLIP_MARKETS], sitsHTML, showSits,
      decorate, picksNowHTML, withGameLegs, buildLegWords, movedNote, listHTML, renderBox, touchOf, recapOf,
      finalsHTML, showFinals, holdShape, holdTall, lineScoreHTML, bestHTML } };
})();
