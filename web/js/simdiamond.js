/* Qellys Book — the MLB's Sim Game (js/simdiamond.js).
   ==========================================================================
   Ethan, 2026-12-01: "...after you're all done with the NFL simulation games and perfected that ... move on to every
   other sport, starting with college football, then NHL, NBA, MLB ... we want this feature added for every single
   sport." and "the simulation game feature should also feature a full player stat chart of the game ... like what
   we have for the live page".

   engine/simdiamond plays each MLB game on the board 10,000 times, plate appearance by plate appearance: each hitter
   against each pitcher by their own results by hand (mlb_pa), the third and fourth time through the order, the park,
   the weather and the plate umpire, the runners on base, the steals and the wild pitches, the starter's pitch count
   and the bullpen behind him, anchored to tonight's moneyline and total and to our board's projections;
   simgame_build.py --league mlb keeps the median game and six of its kin, one members' file a game
   (mlb_sim_<date>_<away>_<home>.json, a doubleheader's later game ..._G<n>.json). This plays one of them ON THE LIVE
   BASEBALL PAGE'S OWN BALLPARK (app.js pbpParkHTML: the same photograph with this park's distances on its wall, the
   scoreboard lit with the score, the runners on base; js/gamecast.js: every pitch flying in from the mound to where it
   crossed the plate, the strike zone from the catcher's side with the at-bat's pitches, and the ball in play off the
   bat to where it came down), pitch by pitch, with the at-bat and the pitcher, a banner on a home run, a late lead
   change, a pitching change, a walk-off and the final, both lineups with each man's line so far, the home side's
   chance through the game, and both box scores building as the game plays (the live page's own cards, detail.js
   gpBaseballKit). Under it: the line score with the runs, hits and errors, the scoring plays, the best on the night,
   what the 10,000 games said, each player's range, and every pick and parlay the board posts on this game counted
   across the games played.

   Loaded by js/simgame.js (mount) the first time a baseball sim opens; the ballpark and the cards come with it (js/
   detail.js, js/gamecast.js, each loaded once). */
(function () {
  "use strict";
  const esc = (v) => (typeof escapeHtml === "function" ? escapeHtml(String(v == null ? "" : v))
    : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]));
  const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
  const pct = (x, d = 0) => `${(100 * (Number(x) || 0)).toFixed(d)}%`;
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  const ord = (n) => (typeof pbpOrd === "function" ? pbpOrd(n) : `${n}${["th", "st", "nd", "rd"][(n % 100 > 10 && n % 100 < 14) || n % 10 > 3 ? 0 : n % 10]}`);

  // ---- a recorded event (engine/simdiamond FIELDS, then the page's two: the pitches and the ball in play) ----------
  const N = 0, INN = 1, HALF = 2, KIND = 3, SIDE = 4, A = 5, B = 6, CAT = 7, RBI = 8, OUTS = 9, BASES = 10, SA = 11,
    SH = 12, NP = 13, FLAG = 14, SCORED = 15, PITCHES = 16, BATTED = 17;
  const PA = 0, SB = 1, CS = 2, WP = 3, SUB = 4, START = 5, END = 6, FINAL = 7;
  // a plate appearance's result (engine CAT_NAMES)
  const K = 0, BB = 1, HBP = 2, S1 = 3, S2 = 4, S3 = 5, HR = 6, GO = 7, FO = 8, LO = 9, PO = 10;
  const HITS = new Set([S1, S2, S3, HR]);
  // its flags: a double play, a sacrifice fly, an error, a force at second, a runner thrown out, a walk-off
  const F_DP = 1, F_SF = 2, F_ERR = 4, F_FORCE = 8, F_WALKOFF = 32;
  // EACH KIND'S OWN AVERAGE (engine/simgame.kind_average, 2026-12-03; Ethan: "If we should be using the average outcome of
  // each of theses sims for each one or just 1 of 10,000"): a game to watch is one game, the middle of its own kind;
  // beside it, the average of that kind's games: the score, and the lines that moved most from every game's (in the
  // typical game, the lines the board prices), each with the book's line where the board has one.
  const AVG_STATS = { hits: "hits", total_bases: "total bases", home_runs: "HR", rbis: "RBI", strikeouts_pitched: "Ks", outs: "outs" };
  const AVG_PROP = { strikeouts_pitched: "strikeouts" };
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
  const KINDS = [["typical", "Typical game"], ["upset", "The upset"], ["slugfest", "Slugfest"], ["duel", "Pitchers’ duel"],
    ["blowout", "Blowout"], ["extras", "Extra innings"], ["comeback", "Comeback"]];
  const SPEEDS = [1, 2, 4, 8];
  /* How long each moment holds at 1×, in milliseconds: a pitch (the zone's own beat, js/gamecast pitchArt: a pitch
     leaves the hand, flies 0.42 s and lands), the pitch that ends an at-bat (the ball in play flies on another 1.2 s),
     a steal or a wild pitch, a pitching change, a half-inning's start and end. A nine-inning game runs about five
     minutes at 1×. */
  const BEAT = { pitch: 700, inplay: 2000, ending: 1100, other: 1100, change: 1000, start: 600, end: 700 };
  //: The pitch tracker's words for a pitch type (the live feed names them; the sim keeps the code).
  const PITCH_NAMES = { FF: "Four-seam fastball", SI: "Sinker", FC: "Cutter", SL: "Slider", ST: "Sweeper", CU: "Curveball",
    KC: "Knuckle curve", CH: "Changeup", FS: "Splitter", SV: "Slurve", FO: "Forkball", KN: "Knuckleball", EP: "Eephus",
    SC: "Screwball", CS: "Slow curve", FA: "Fastball" };
  const CALL_WORDS = { B: "Ball", C: "Called strike", S: "Swinging strike", F: "Foul", X: "In play", H: "Hit by pitch" };
  const MARKET = { hits: "Hits", total_bases: "Total bases", home_runs: "Home runs", rbis: "RBIs", runs: "Runs",
    hits_runs_rbis: "Hits + runs + RBIs", singles: "Singles", doubles: "Doubles", walks: "Walks", stolen_bases: "Stolen bases",
    batter_strikeouts: "Strikeouts", strikeouts: "Strikeouts", outs: "Outs recorded", pitcher_outs: "Outs recorded",
    earned_runs: "Earned runs", hits_allowed: "Hits allowed", walks_allowed: "Walks allowed" };
  //: The strike zone the tracker draws (feet over the plate, top and bottom): the league's, the sim keeps no stance.
  const ZONE = [3.4, 1.6];
  let ACTIVE = null, KIT = null, RAF = 0;

  // ---- the game, read --------------------------------------------------------------------------------------------
  const nameOf = (sim, i) => (i != null && i >= 0 && (sim.roster || [])[i] ? sim.roster[i][0] : "");
  const lastName = (s) => {
    const w = String(s || "").trim().split(/\s+/).filter((x) => !/^(jr\.?|sr\.?|ii|iii|iv)$/i.test(x));
    return w.length ? w[w.length - 1] : String(s || "");
  };
  const ip = (outs) => `${Math.floor(outs / 3)}.${outs % 3}`;
  const halfWord = (h) => (h ? "Bottom" : "Top");
  /* What a plate appearance was, as the live feed names it ("Single", "Grounded Into DP") with the type the at-bat's
     sentence reads (app.js gpAtBatWords). */
  function eventOf(r) {
    const c = r[CAT], fl = r[FLAG];
    if (c === K) return ["Strikeout", "strikeout"];
    if (c === BB) return ["Walk", "walk"];
    if (c === HBP) return ["Hit By Pitch", "hit_by_pitch"];
    if (c === S1) return ["Single", "single"];
    if (c === S2) return ["Double", "double"];
    if (c === S3) return ["Triple", "triple"];
    if (c === HR) return ["Home Run", "home_run"];
    if (fl & F_ERR) return ["Field Error", "field_error"];
    if (c === GO) return fl & F_DP ? ["Grounded Into DP", "grounded_into_double_play"] : fl & F_FORCE ? ["Forceout", "force_out"] : ["Groundout", ""];
    if (c === FO) return fl & F_SF ? ["Sac Fly", "sac_fly"] : ["Flyout", ""];
    if (c === LO) return fl & F_DP ? ["Lineout Double Play", "double_play"] : fl & F_SF ? ["Sac Fly", "sac_fly"] : ["Lineout", ""];
    return ["Pop Out", ""];
  }
  //: The count after each of a plate appearance's first `n` pitches ([balls, strikes]).
  function countOf(pitches, n) {
    let b = 0, s = 0;
    for (let i = 0; i < Math.min(n, pitches.length); i++) {
      const c = pitches[i][4];
      if (c === "B") b = Math.min(4, b + 1);
      else if (c === "C" || c === "S") s = Math.min(3, s + 1);
      else if (c === "F" && s < 2) s += 1;
    }
    return [b, s];
  }
  const basesOf = (mask) => [1, 2, 3].filter((n) => mask & (1 << (n - 1)));

  /* THE MOMENTS THE GAME PLAYS IN: each pitch of each plate appearance, the last one with how the at-bat ended (so the
     ball in play flies on from the pitch that put it there), and each steal, wild pitch, pitching change and half-inning
     on its own. */
  function stepsOf(game) {
    const out = [];
    (game.plays || []).forEach((r, j) => {
      const k = r[KIND];
      if (k === PA) {
        const n = Math.max(1, (r[PITCHES] || []).length);
        for (let q = 1; q < n; q++) out.push({ j, k: q, done: false, ms: BEAT.pitch });
        out.push({ j, k: n, done: true, ms: r[BATTED] ? BEAT.inplay : BEAT.ending });
      } else {
        out.push({ j, k: 0, done: true, ms: k === START ? BEAT.start : k === END ? BEAT.end : k === SUB ? BEAT.change
          : k === FINAL ? 0 : BEAT.other });
      }
    });
    return out;
  }

  /* THE GAME SO FAR, AT A MOMENT: every man's line, the score, the hits and errors, the inning, the outs, the runners,
     the count, who is pitching. Read off the rows before it, so a jump to any moment says the same; the last moment
     takes the box score the engine kept (replay `box`), to the run. */
  function tally(sim, game, steps, s) {
    const rows = game.plays || [];
    const P = new Map();
    const get = (i) => {
      let x = P.get(i);
      if (!x) {
        x = { pa: 0, ab: 0, h: 0, b2: 0, b3: 0, hr: 0, r: 0, rbi: 0, bb: 0, so: 0, sb: 0, cs: 0, tb: 0, bf: 0, outs: 0,
          ha: 0, er: 0, bba: 0, soa: 0, hra: 0, np: 0 };
        P.set(i, x);
      }
      return x;
    };
    const st0 = sim.starters || [-1, -1];
    const T_ = { P, score: [0, 0], hits: [0, 0], errs: [0, 0], outs: 0, mask: 0, inn: 1, half: 0, count: [0, 0],
      mound: [st0[0], st0[1]], row: -1, pa: -1, k: 0, done: true, started: false, over: false };
    const step = s >= 0 ? steps[s] : null;
    const upto = step ? step.j : -1;
    const unearned = new Set();
    for (let j = 0; j <= upto; j++) {
      const r = rows[j], k = r[KIND], o = r[SIDE];
      T_.row = j;
      if (k === START) {
        T_.started = true; T_.inn = r[INN]; T_.half = r[HALF]; T_.outs = 0; T_.mask = r[BASES] || 0; T_.count = [0, 0];
        if (r[B] >= 0) T_.mound[1 - o] = r[B];
      } else if (k === END) {
        T_.outs = 3; T_.mask = 0;
      } else if (k === SUB) {
        T_.mound[1 - o] = r[B];
      } else if (k === PA) {
        const pitches = r[PITCHES] || [];
        const partial = j === upto && !step.done;
        const n = partial ? step.k : pitches.length;
        const p = get(r[B]);
        p.np += n;
        T_.pa = j; T_.k = n; T_.done = !partial;
        T_.count = countOf(pitches, n);
        if (partial) break;
        const b = get(r[A]), c = r[CAT], fl = r[FLAG];
        b.pa += 1; p.bf += 1;
        if (c !== BB && c !== HBP && !(fl & F_SF)) b.ab += 1;
        if (HITS.has(c)) {
          b.h += 1; p.ha += 1; T_.hits[o] += 1;
          b.tb += c - S1 + 1;
          if (c === S2) b.b2 += 1;
          if (c === S3) b.b3 += 1;
          if (c === HR) { b.hr += 1; p.hra += 1; }
        }
        if (c === BB) { b.bb += 1; p.bba += 1; }
        if (c === K) { b.so += 1; p.soa += 1; }
        b.rbi += r[RBI] || 0;
        const scored = r[SCORED] || [];
        scored.forEach((x) => { get(x).r += 1; });
        if (!(fl & F_ERR)) p.er += scored.filter((x) => !unearned.has(x)).length;
        else { unearned.add(r[A]); T_.errs[1 - o] += 1; }
        p.outs += Math.max(0, r[OUTS] - T_.outs);
        T_.outs = r[OUTS]; T_.mask = r[BASES]; T_.score = [r[SA], r[SH]];
      } else if (k === SB || k === CS) {
        const x = get(r[A]);
        if (k === SB) x.sb += 1;
        else { x.cs += 1; get(r[B]).outs += Math.max(0, r[OUTS] - T_.outs); }
        T_.outs = r[OUTS]; T_.mask = r[BASES];
      } else if (k === WP) {
        const scored = r[SCORED] || [];
        scored.forEach((x) => { get(x).r += 1; });
        get(r[B]).er += scored.filter((x) => !unearned.has(x)).length;
        T_.mask = r[BASES]; T_.score = [r[SA], r[SH]];
      } else if (k === FINAL) {
        T_.score = [r[SA], r[SH]]; T_.over = true;
      }
    }
    // the last moment: the engine's own box score (its earned runs, its pitch counts), to the run
    if (step && s === steps.length - 1 && game.box) {
      const ix = {};
      (sim.stats || []).forEach((name, i) => { ix[name] = i; });
      const at = (row, name) => (ix[name] != null ? Number(row[ix[name]]) || 0 : 0);
      P.clear();
      Object.entries(game.box).forEach(([i, row]) => {
        const x = get(Number(i));
        Object.assign(x, { pa: at(row, "pa"), ab: at(row, "ab"), h: at(row, "hits"), b2: at(row, "doubles"), b3: at(row, "triples"),
          hr: at(row, "home_runs"), r: at(row, "runs"), rbi: at(row, "rbis"), bb: at(row, "walks"), so: at(row, "strikeouts"),
          sb: at(row, "stolen_bases"), cs: at(row, "caught_stealing"), tb: at(row, "total_bases"), bf: at(row, "batters_faced"),
          outs: at(row, "outs"), ha: at(row, "hits_allowed"), er: at(row, "earned_runs"), bba: at(row, "walks_allowed"),
          soa: at(row, "strikeouts_pitched"), hra: at(row, "home_runs_allowed"), np: at(row, "pitches"),
          w: at(row, "win"), l: at(row, "loss"), sv: at(row, "save") });
      });
      if (game.hits) T_.hits = game.hits.slice();
      if (game.errors) T_.errs = game.errors.slice();
      T_.score = [game.away, game.home];
      T_.over = true;
    }
    return T_;
  }

  /* THE LIVE PAGE'S GAME, AS FAR AS THE SIM HAS PLAYED IT (detail.js gpBaseballKit reads it): the scoreboard's state,
     who is up and who is pitching, this at-bat's pitches (and the ball in play before it, faint), the plays, and each
     man's box score line. The ballpark stays "live" to the last pitch: the photograph keeps the game's last at-bat. */
  function dOf(st) {
    const sim = st.sim, rows = st.game.plays || [], T_ = tally(sim, st.game, st.steps, st.s);
    st.tal = T_;
    const codes = [sim.away, sim.home];
    const nm = (i) => nameOf(sim, i);
    // the at-bat on the stage: the one under way or just ended, else the next one up in this half
    let cur = T_.pa >= 0 ? rows[T_.pa] : null;
    let nextUp = null;
    for (let j = T_.row + 1; j < rows.length; j++) {
      const r = rows[j];
      if (r[KIND] === PA) { nextUp = r; break; }
      if (r[KIND] === FINAL) break;
    }
    const between = st.s >= 0 && rows[T_.row] && rows[T_.row][KIND] !== PA;
    const up = between && nextUp ? nextUp : cur || nextUp;
    const events = [];
    // the last ball in play before this at-bat, drawn faint under its pitches (gamecast pitchArt)
    for (let j = (cur ? T_.pa : T_.row) - 1; j >= 0; j--) {
      const r = rows[j];
      if (r[KIND] === PA && r[BATTED]) { events.push(atbatRow(sim, r)); break; }
    }
    if (cur) {
      const ps = cur[PITCHES] || [];
      const n = T_.pa === T_.row ? T_.k : ps.length;
      let b = 0, s = 0;
      for (let q = 0; q < n; q++) {
        const [type, speed, x, z, call] = ps[q];
        if (call === "B") b = Math.min(4, b + 1);
        else if (call === "C" || call === "S") s = Math.min(3, s + 1);
        else if (call === "F" && s < 2) s += 1;
        events.push({ kind: "pitch", at_bat: cur[N], px: x, pz: z, code: call, call: CALL_WORDS[call] || "", sz: ZONE,
          speed, pitch: PITCH_NAMES[type] || type, balls: Math.min(b, 3), strikes: Math.min(s, 2), batter: nm(cur[A]),
          pitcher: nm(cur[B]) });
      }
      if (T_.pa !== T_.row || T_.done) events.push(atbatRow(sim, cur));
    }
    // the plays so far, each at-bat said as the live page says it; a steal, a caught stealing and a wild pitch too
    const plays = [];
    for (let j = 0; j <= T_.row && j < rows.length; j++) {
      const r = rows[j], k = r[KIND];
      if (k === PA && !(j === T_.pa && !T_.done)) {
        const [event, type] = eventOf(r);
        plays.push({ at_bat: r[N], inning: r[INN], half: r[HALF] ? "B" : "T", away_score: r[SA], home_score: r[SH], event,
          event_type: type, batter: nm(r[A]), pitcher: nm(r[B]), rbi: r[RBI] || 0, scoring: (r[SCORED] || []).length > 0,
          distance: r[BATTED] && r[CAT] !== GO ? r[BATTED][2] : null });
      } else if (k === SB || k === CS || k === WP) {
        const base = r[CAT] === 3 ? "third" : "second";
        const event = k === SB ? `Steals ${base}` : k === CS ? `Caught stealing ${base}` : "Wild pitch";
        plays.push({ at_bat: r[N], inning: r[INN], half: r[HALF] ? "B" : "T", away_score: r[SA], home_score: r[SH], event,
          event_type: "", batter: k === WP ? nm(r[B]) : nm(r[A]), pitcher: "", rbi: 0, scoring: (r[SCORED] || []).length > 0 });
      }
    }
    // each man's line, the live page's box score rows (detail.js gpBaseballKit)
    const players = [];
    (sim.roster || []).forEach((p, i) => {
      const x = T_.P.get(i), side = p[1], team = codes[side];
      if (p[2] === "B") {
        const spot = (sim.lineups && sim.lineups[side] ? sim.lineups[side].indexOf(i) : -1) + 1;
        if (!spot && !x) return;
        const v = x || {};
        players.push({ player: p[0], team, position: p[3] || "", spot: spot || 10,
          line: { batting: { ab: v.ab || 0, h: v.h || 0, rbi: v.rbi || 0, bb: v.bb || 0, k: v.so || 0, hr: v.hr || 0, r: v.r || 0 } } });
      } else if (x && (x.bf || x.np || i === T_.mound[side])) {
        players.push({ player: p[0], team, position: "P",
          line: { pitching: { ip: ip(x.outs), k: x.soa, er: x.er, bb: x.bba, p: x.np, h: x.ha } } });
      }
    });
    const over = T_.over && st.s >= st.steps.length - 1;
    const sc = T_.score;
    const half = T_.half ? "B" : "T";
    const mid = rows[T_.row] && rows[T_.row][KIND] === END;
    const period = over ? "Final" : !T_.started ? "Top 1st" : mid ? `${T_.half ? "End" : "Mid"} ${ord(T_.inn)}`
      : `${T_.half ? "Bot" : "Top"} ${ord(T_.inn)}`;
    const atBat = up || cur;
    const count = T_.pa === T_.row ? T_.count : [0, 0];
    return { event_id: `sim-${st.file}-${st.kind}`, league: "mlb", home: sim.home, away: sim.away, home_abbr: sim.home,
      away_abbr: sim.away,
      live: { state: "live", period, inning: T_.inn, outs: Math.min(T_.outs, 3), balls: Math.min(count[0], 3),
        strikes: Math.min(count[1], 2), bases: basesOf(T_.mask), away_score: sc[0], home_score: sc[1] },
      current: atBat ? { batter: nm(atBat[A]), pitcher: nm(atBat[B]), pitcher_id: atBat[B], half: atBat[HALF] ? "B" : "T",
        inning: atBat[INN], pitches: atBat === cur && T_.pa === T_.row ? T_.k : null } : { half, inning: T_.inn },
      events, plays, players };
  }
  function atbatRow(sim, r) {
    const [event, type] = eventOf(r);
    const bt = r[BATTED];
    return { kind: "atbat", at_bat: r[N], event, event_type: type, scoring: (r[SCORED] || []).length > 0,
      batter: nameOf(sim, r[A]), pitcher: nameOf(sim, r[B]),
      hit: bt ? { x: bt[0], y: bt[1], distance: bt[2], trajectory: bt[3], launch_speed: bt[4], launch_angle: bt[5] } : null };
  }
  /* The board's game, for the ballpark (its dimensions, its factors, the roof and the weather): the page's own when it
     has it, else what the sim kept of it. */
  function boardOf(st) {
    const g = st.boardGame || {}, park = st.sim.park || {};
    if (g.park && (g.park.lf_ft || g.park.cf_ft)) return g;
    return { park, weather: st.sim.weather || {}, factors: { hr: park.hr, run: park.run, k: park.k }, roof: park.roof,
      surface: park.surface, park_name: park.name, home: st.sim.home, away: st.sim.away };
  }

  // ---- the page --------------------------------------------------------------------------------------------------
  function stateFor(sim, kind, file, boardGame) {
    const game = sim.replays[kind] || sim.replays.typical;
    const steps = stepsOf(game);
    const faces = {};
    Object.entries(sim.faces || {}).forEach(([i, url]) => { const p = (sim.roster || [])[Number(i)]; if (p && url) faces[String(p[0]).toLowerCase()] = url; });
    return { sim, kind, game, file, steps, faces, boardGame, s: -1, acc: 0, playing: false, speed: 2, hold: 0, visible: true,
      lastS: -2, tal: null, d: null };
  }
  function mount(el, ctx, kit, head) {
    KIT = kit;
    const g = ctx.game || {};
    el.innerHTML = `${head || ""}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
    Promise.all([kit.loadSim(kit.fileFor(g)), ready(), kit.skippedOf ? kit.skippedOf(g) : ""]).then(([doc, , why]) => {
      if (!el.isConnected && !document.body.contains(el)) return;
      if (!doc || doc.error) {
        const usual = "This game has not been simulated yet. The simulator plays every game on the board 10,000 times, the soonest first, and again whenever its line, the lineups or the probable starters change; this page shows the game as soon as its turn comes.";
        el.innerHTML = `${head || ""}<div class="card ${doc && doc.error === "locked" ? "ms-locked sg-locked" : "sg-wait"}">${
          doc && doc.error === "locked" ? kit.lockedHTML(g) : kit.notYet ? kit.notYet(why, usual) : usual}</div>`;
        return;
      }
      build(el, doc, head || "", kit.fileFor(g), g);
    });
  }
  /* The ballpark and the cards it is drawn with: the live page's (js/detail.js) and the pitch tracker's (js/gamecast.js),
     each fetched once. */
  function ready() {
    const need = [];
    if (typeof loadRoom === "function" && typeof gpBaseballKit !== "function") need.push(loadRoom("js/detail.js", "css/detail.css"));
    if (!window.QBGamecast && typeof loadGamecast === "function") need.push(loadGamecast());
    return Promise.all(need);
  }

  function build(el, sim, head, file, boardGame) {
    const prev = ACTIVE && ACTIVE.sim && ACTIVE.sim.key === sim.key && ACTIVE.sim.home === sim.home && ACTIVE.file === file ? ACTIVE : null;
    // a link naming a kind opens on it, even over the same game left playing another (js/simgame.js START_KIND)
    const want = KIT && KIT.startKind ? KIT.startKind(sim) : "typical";
    const st = prev && (!(KIT && KIT.urlKind && KIT.urlKind()) || prev.kind === want) ? Object.assign(prev, { el })
      : stateFor(sim, want, file, boardGame);
    st.el = el;
    st.brand = KIT.brandColours(KIT.teamInfo(sim.away), KIT.teamInfo(sim.home));
    ACTIVE = st;
    const kinds = KINDS.filter(([k]) => sim.replays[k]);
    const fav = sim.p_home_win >= 0.5 ? sim.home : sim.away, dog = fav === sim.home ? sim.away : sim.home;
    // a tail kind's own cut, as its file says it (engine/simgame.tail_cut, 2026-12-02: the outer fifth, its game one a book
    // lists); a file played before it keeps its words
    const kindCut = (k, more, fewer, old) => {
      const c = (sim.replays[k] || {}).cut;
      return c == null ? old : more ? `${c} or more ${more}` : `${c} or fewer ${fewer}`;
    };
    const kindSub = { typical: (KIT && KIT.typicalSub ? KIT.typicalSub(sim, "") : "")
      || `the median of all ${Number(sim.trials || 10000).toLocaleString()}`, upset: `${dog} wins`,
      slugfest: kindCut("slugfest", "runs", "", "the top tenth of runs"),
      duel: kindCut("duel", "", "runs", "the bottom tenth of runs"),
      blowout: `${fav} by ${(sim.replays.blowout || {}).cut ?? 5} or more`,
      extras: "past the ninth", comeback: "won from 3 or more down" };
    const title = (k) => (KINDS.find(([x]) => x === k) || [, ""])[1];
    el.innerHTML = `${head}
      <div class="sg sdm" style="--sg-a:${esc(st.brand[0])};--sg-h:${esc(st.brand[1])};--wa:${esc(st.brand[0])};--wh:${esc(st.brand[1])}">
        <div class="sg-top">
          <div class="sg-brand"><span class="sg-dot"></span><b>${st.kind === "typical" ? "THE TYPICAL GAME" : esc(title(st.kind)).toUpperCase()}</b>
            <small>${kindCount(sim, st.kind)}</small></div>
          <div class="sg-board" id="sdm-board"></div>
          <div class="sg-kinds" role="tablist" aria-label="Which simulated game">${kinds.map(([k, t]) => `<button type="button" role="tab"
            class="sg-kind${k === st.kind ? " on" : ""}" data-sdm-kind="${k}" aria-selected="${k === st.kind}">${esc(t)}<small>${esc(kindSub[k] || "")}${
              k !== "typical" ? ` · ${pct(sim.replays[k].share)}` : ""}</small></button>`).join("")}</div>
        </div>
        ${kindAvgHTML(sim, st.kind)}
        <div class="sdm-main">
          <div class="sdm-left">
            <div class="sdm-stagewrap"><div id="sdm-stage" class="sdm-stage"></div>
              <div class="sg-banner" id="sdm-banner" aria-live="polite"></div>
              <button type="button" class="sg-start" id="sdm-start"><span>▶</span>Watch the ${st.kind === "typical" ? "typical" : esc(title(st.kind).replace(/^the\s+/i, "")).toLowerCase()} game</button></div>
            <div class="sg-controls">
              <button type="button" class="sg-btn" data-sdm="back" title="Previous at-bat" aria-label="Previous at-bat">⏮</button>
              <button type="button" class="sg-btn sg-play" data-sdm="play" title="Play or pause" aria-label="Play">▶</button>
              <button type="button" class="sg-btn" data-sdm="next" title="Next at-bat" aria-label="Next at-bat">⏭</button>
              <button type="button" class="sg-btn sg-wide" data-sdm="run" title="Jump to the next run">Next run</button>
              <button type="button" class="sg-btn sg-wide" data-sdm="inning" title="Jump to the next half-inning">Next inning</button>
              <button type="button" class="sg-btn sg-wide" data-sdm="touch" title="Jump to his next at-bat" hidden>Next at-bat</button>
              <input type="range" class="sg-scrub" id="sdm-scrub" min="0" max="${Math.max(0, st.steps.length - 1)}" value="${Math.max(0, st.s)}" aria-label="The game, pitch by pitch">
              <button type="button" class="sg-btn sg-wide" data-sdm="speed" title="Speed">${st.speed}×</button>
              <button type="button" class="sg-btn sg-wide" data-sdm="final" title="Skip to the final">Final</button>
            </div>
            <div id="sdm-now" class="sdm-now"></div>
            <div class="sg-wp" id="sdm-wp"></div>
          </div>
          <aside class="sg-box sdm-order" id="sdm-order" aria-label="Both lineups"></aside>
        </div>
        ${recapBlock(sim, st.game)}
        <section class="srk-cards" id="sdm-cards" aria-label="Team stats and box scores"></section>
        <div class="sg-more" id="sdm-more"></div>
        <p class="sg-foot">A simulation, not a pick: each team wins and the game goes over as often as tonight's moneyline and
          total say, each hitter gets the hits, total bases and home runs our board projects for him and each starter his
          strikeouts and outs, and every plate appearance is the hitter's own against the pitcher's own, by hand, in this
          park, in this weather, behind this plate umpire. The counts below sit beside our picks, never in place of them.
          ${sim.built_at ? `Played ${esc(String(sim.built_at).replace("T", " ").slice(0, 16))}.` : ""}</p>
      </div>`;
    wire(st);
    paint(st, true);
    renderMore(st);
    holdPage(st);
    if (st.playing) loop(st);
  }

  function wire(st) {
    const el = st.el;
    el.querySelectorAll("[data-sdm-kind]").forEach((b) => b.addEventListener("click", () => {
      const k = b.getAttribute("data-sdm-kind");
      if (!k || k === st.kind) return;
      const fresh = stateFor(st.sim, k, st.file, st.boardGame);
      fresh.speed = st.speed;
      ACTIVE = fresh;
      st.playing = false;
      fresh.playing = true;
      build(el, st.sim, el.querySelector(".section-title") ? el.querySelector(".section-title").outerHTML : "", st.file, st.boardGame);
    }));
    const start = el.querySelector("#sdm-start");
    if (start) start.addEventListener("click", () => { if (st.s >= st.steps.length - 1) st.s = -1; play(st); });
    el.querySelectorAll("[data-sdm]").forEach((b) => b.addEventListener("click", () => {
      const what = b.getAttribute("data-sdm");
      const rows = st.game.plays || [];
      if (what === "play") return st.playing ? pause(st) : play(st);
      if (what === "back") return stepTo(st, prevAtBat(st));
      if (what === "next") return stepTo(st, nextWhere(st, (x) => x.done && rows[x.j][KIND] === PA));
      if (what === "run") return stepTo(st, nextWhere(st, (x) => x.done && (rows[x.j][SCORED] || []).length > 0));
      if (what === "inning") return stepTo(st, nextWhere(st, (x) => rows[x.j][KIND] === START));
      // his next at-bat from its first pitch (a pitcher's: the next man he faces), or his next steal try
      if (what === "touch") return stepTo(st, nextWhere(st, (x) => x.k <= 1 && touchOf(rows[x.j], st.follow)));
      if (what === "final") return stepTo(st, st.steps.length - 1);
      if (what === "speed") {
        st.speed = SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length];
        b.textContent = `${st.speed}×`;
      }
      return null;
    }));
    // FOLLOW A PLAYER (2026-12-02, as js/simgame.js's): a man in either lineup, or a pitcher on the mound, is followed
    const order = el.querySelector("#sdm-order");
    if (order) {
      const follow = (e) => {
        const li = e.target.closest && e.target.closest("[data-sdm-follow]");
        if (!li) return;
        const p = Number(li.getAttribute("data-sdm-follow"));
        st.follow = st.follow === p ? null : p;
        followLabel(st);
        renderOrder(st);
      };
      order.addEventListener("click", follow);
      order.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); follow(e); } });
    }
    followLabel(st);
    const scrub = el.querySelector("#sdm-scrub");
    if (scrub) scrub.addEventListener("input", () => {
      pause(st);
      st.s = clamp(Number(scrub.value) || 0, 0, st.steps.length - 1);
      paint(st, true);
    });
    // only while it can be seen: a viewer scrolled away rests
    if (typeof IntersectionObserver === "function") {
      const io = new IntersectionObserver((ents) => { st.visible = ents.some((x) => x.isIntersecting); if (st.visible && st.playing) loop(st); });
      io.observe(el);
    }
  }
  /* THE GAME IN BRIEF (2026-12-02, as js/simgame.js recapOf): the game shown told in a few sentences — the final, the
     hit (or walk, fly or wild pitch) that put the winner ahead for good (with the hole it came back from), the game's
     big bats and the winner's starter's line, off the game's own box. Closed under the park until opened: it tells
     the ending. */
  const SMALL_N = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const nWord = (n, one, many) => `${n >= 0 && n < 10 ? SMALL_N[n] : n} ${n === 1 ? one : many || `${one}s`}`;
  const andList = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
  const INNINGS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth"];
  const innWord = (n) => INNINGS[n - 1] || `${n}th`;
  const PA_WORDS = { [S1]: "single", [S2]: "double", [S3]: "triple", [HR]: "home run", [GO]: "groundout", [FO]: "flyout",
    [LO]: "lineout", [PO]: "popout", [K]: "strikeout", [BB]: "walk", [HBP]: "hit-by-pitch" };
  function runWords(sim, r) {
    const who = esc(nameOf(sim, r[A])), c = r[CAT], rbi = Number(r[RBI]) || 0, fl = Number(r[FLAG]) || 0;
    if (r[KIND] === WP) return "a wild pitch";
    if (r[KIND] !== PA) return "a run";
    if (fl & F_ERR) return `an error on ${who}’s ${PA_WORDS[c] || "ball in play"}`;
    if (fl & F_SF) return `${who}’s sacrifice fly`;
    if (c === HR) return `${who}’s ${rbi >= 4 ? "grand slam" : rbi <= 1 ? "solo home run" : `${SMALL_N[rbi]}-run home run`}`;
    if (c === BB) return `${who}’s bases-loaded walk`;
    if (c === HBP) return `a bases-loaded hit-by-pitch to ${who}`;
    return `${who}’s ${rbi >= 2 ? `${SMALL_N[rbi] || rbi}-run ` : rbi === 1 ? "RBI " : ""}${PA_WORDS[c] || "ball in play"}`;
  }
  const inningsPitched = (outs) => {
    const n = Math.floor(outs / 3), f = ["", "⅓", "⅔"][outs % 3];
    return `${n}${f} inning${n === 1 && !f ? "" : "s"}`;
  };
  function recapOf(sim, game) {
    const rows = (game && game.plays) || [];
    const fa = Number(game && game.away), fh = Number(game && game.home);
    if (!rows.length || !Number.isFinite(fa) || !Number.isFinite(fh) || fa === fh) return "";
    const codes = [sim.away, sim.home], ro = sim.roster || [];
    const w = fh > fa ? 1 : 0, W = esc(codes[w]), inns = Number(game.innings) || 9;
    let pa = 0, ph = 0, prev = 0, worst = 0, took = -1, first = -1;
    rows.forEach((r, j) => {
      const sa = Number(r[SA]), sh = Number(r[SH]);
      if (!Number.isFinite(sa) || !Number.isFinite(sh) || (sa === pa && sh === ph)) return;
      if (first < 0) first = j;
      const m = w === 1 ? sh - sa : sa - sh;
      if (m > 0 && prev <= 0) took = j;
      worst = Math.min(worst, m);
      prev = m; pa = sa; ph = sh;
    });
    const out = [`${W} beat ${esc(codes[1 - w])} ${Math.max(fa, fh)}–${Math.min(fa, fh)}${inns > 9 ? ` in ${inns} innings` : ""}.`];
    if (took >= 0) {
      const r = rows[took];
      const when = `in the ${r[HALF] === 0 ? "top" : "bottom"} of the ${innWord(r[INN])}`;
      out.push(took === first ? `${W} scored first, ${when} on ${runWords(sim, r)}, and was never caught.`
        : `${W} ${worst <= -2 ? `came back from ${nWord(-worst, "run")} down and ` : ""}went ahead for good ${when} on ${
          runWords(sim, r)}.`);
    }
    // the big bats (a home run, three hits or three driven in), then the winner's starter
    const steps = stepsOf(game);
    const T_ = tally(sim, game, steps, steps.length - 1);
    const who = (i) => `${esc(nameOf(sim, i))} (${esc(codes[ro[i][1]] || "")})`;
    const lead = [], bats = [];
    T_.P.forEach((x, i) => { if (ro[i] && x.pa > 0 && (x.hr >= 1 || x.h >= 3 || x.rbi >= 3)) bats.push([i, x]); });
    bats.sort((a, b) => (b[1].hr - a[1].hr) || (b[1].rbi - a[1].rbi) || (b[1].h - a[1].h)).slice(0, 2).forEach(([i, x]) => {
      const bits = [];
      if (x.hr) bits.push(x.hr === 1 ? "a home run" : nWord(x.hr, "home run"));
      if (x.rbi) bits.push(nWord(x.rbi, "RBI", "RBIs"));
      lead.push(`${who(i)} went ${x.h} for ${x.ab}${bits.length ? ` with ${andList(bits)}` : ""}`);
    });
    const sp = (sim.starters || [])[w], x = sp != null && sp >= 0 ? T_.P.get(sp) : null;
    if (x && ro[sp] && x.outs > 0) {
      lead.push(`${who(sp)} pitched ${inningsPitched(x.outs)}, allowing ${nWord(x.er, "earned run")} on ${
        nWord(x.ha, "hit")} with ${nWord(x.soa, "strikeout")}`);
    }
    if (lead.length) out.push(`${lead.join("; ")}.`);
    return `<p>${out.join(" ")}</p>`;
  }
  const recapBlock = (sim, game) => {
    const r = recapOf(sim, game);
    return r ? `<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>${r}</details>` : "";
  };
  // his: a plate appearance he batted in or pitched, a steal he tried or pitched to
  const touchOf = (r, p) => p != null && p >= 0 && !!r && [PA, SB, CS].includes(r[KIND]) && (r[A] === p || r[B] === p);
  function followLabel(st) {
    const b = st.el && st.el.querySelector('[data-sdm="touch"]');
    if (!b) return;
    const who = st.follow != null && st.follow >= 0 ? nameOf(st.sim, st.follow) : "";
    b.hidden = !who;
    b.textContent = who ? `Next: ${String(who).split(" ").slice(-1)[0]}` : "Next at-bat";
    b.setAttribute("title", who ? `Jump to ${who}’s next at-bat` : "Jump to his next at-bat");
  }
  function nextWhere(st, pred) {
    for (let s = st.s + 1; s < st.steps.length; s++) if (pred(st.steps[s])) return s;
    return st.steps.length - 1;
  }
  function prevAtBat(st) {
    const rows = st.game.plays || [];
    for (let s = st.s - 1; s >= 0; s--) {
      const x = st.steps[s];
      if (x.done && rows[x.j][KIND] === PA) return s;
    }
    return 0;
  }
  function stepTo(st, s) {
    pause(st);
    st.s = clamp(s, 0, st.steps.length - 1);
    st.acc = 0;
    st.hold = 0;
    const g = st.el && st.el.querySelector("#sdm-start");
    if (g && st.s > 0 && st.s < st.steps.length - 1) g.hidden = true;
    showBanner(st, bannerFor(st, st.s));
    paint(st, true);
  }
  function play(st) {
    if (st.s >= st.steps.length - 1) st.s = -1;
    st.playing = true;
    const s = st.el.querySelector("#sdm-start"); if (s) s.hidden = true;
    renderControls(st);
    loop(st);
  }
  function pause(st) { st.playing = false; renderControls(st); }
  function renderControls(st) {
    const b = st.el.querySelector('[data-sdm="play"]');
    if (b) { b.textContent = st.playing ? "❚❚" : "▶"; b.setAttribute("aria-label", st.playing ? "Pause" : "Play"); }
    const s = st.el.querySelector("#sdm-start");
    if (s && !st.playing && st.s >= st.steps.length - 1) { s.hidden = false; s.innerHTML = "<span>↻</span>Watch it again"; }
  }

  /* THE GAME PLAYS. Each moment holds its beat (BEAT, quicker at each speed); a home run, a walk-off and the final hold
     the game on their banner, a late lead change and a pitching change a little less; the ballpark is drawn again at
     each moment (the pitch flies in, the ball flies out: js/gamecast pitchArt keeps the clock of the at-bat). */
  function loop(st) {
    cancelAnimationFrame(RAF);
    let lastT = performance.now();
    const tick = (now) => {
      if (ACTIVE !== st || !st.el || !document.body.contains(st.el)) return;
      const dt = Math.min(120, now - lastT); lastT = now;
      if (st.playing && st.visible !== false) {
        if (st.hold > 0) {
          st.hold -= dt * Math.max(1, st.speed * 0.7);
          if (st.hold <= 0) showBanner(st, null);
        } else {
          st.acc += dt * st.speed * (reduced() ? 2 : 1);
          const need = st.s < 0 ? 300 : (st.steps[st.s] || {}).ms || 0;
          if (st.acc >= need) {
            st.acc = 0;
            if (st.s >= st.steps.length - 1) {
              st.playing = false;
              paint(st, true);
              renderControls(st);
              return;
            }
            st.s += 1;
            const bn = bannerFor(st, st.s);
            if (bn) {
              showBanner(st, bn);
              st.hold = bn.big ? 2600 : bn.small ? 1200 : 1700;
            }
            paint(st, false);
          }
        }
      }
      if (st.playing) RAF = requestAnimationFrame(tick);
    };
    RAF = requestAnimationFrame(tick);
  }

  // ---- the banners -----------------------------------------------------------------------------------------------
  /* What a moment says on the banner, if anything: a home run (a grand slam, a walk-off), a walk-off, a lead taken in the
     seventh or later, a pitching change, the final. Read off the rows before it, so a jump to any moment says the same. */
  function bannerFor(st, s) {
    const x = st.steps[s];
    if (!x || !x.done) return null;
    const sim = st.sim, rows = st.game.plays || [], r = rows[x.j];
    const k = r[KIND], o = r[SIDE], codes = [sim.away, sim.home], nm = (i) => nameOf(sim, i);
    const score = `${sim.away} ${r[SA]}, ${sim.home} ${r[SH]}`;
    if (k === FINAL) {
      const g = st.game, win = g.home > g.away ? 1 : 0;
      return { side: win, big: true, title: g.innings > 9 ? `FINAL/${g.innings}` : "FINAL",
        sub: `${codes[win]} win ${Math.max(g.home, g.away)}–${Math.min(g.home, g.away)}` };
    }
    if (k === SUB) {
      return { side: 1 - o, small: true, face: r[B], title: "PITCHING CHANGE",
        sub: `${nm(r[B])} takes the mound for ${codes[1 - o]} · ${halfWord(r[HALF])} ${ord(r[INN])}` };
    }
    if (k !== PA) return null;
    const n = (r[SCORED] || []).length, fl = r[FLAG];
    if (r[CAT] === HR) {
      const slam = n === 4, walk = fl & F_WALKOFF;
      const ft = r[BATTED] ? `, ${r[BATTED][2]} ft` : "";
      return { side: o, big: slam || walk || n >= 3, face: r[A],
        title: walk ? "WALK-OFF HOME RUN" : slam ? "GRAND SLAM" : "HOME RUN",
        sub: `${nm(r[A])}${n > 1 ? `'s ${n}-run homer` : " goes deep"}${ft} · ${score}` };
    }
    if (fl & F_WALKOFF) {
      const [event] = eventOf(r);
      return { side: o, big: true, face: r[A], title: "WALK-OFF", sub: `${nm(r[A])}: ${event.toLowerCase()} · ${score}` };
    }
    if (r[INN] >= 7 && n) {
      // the score before the play, read off the row before it
      let before = [0, 0];
      for (let j = x.j - 1; j >= 0; j--) {
        const q = rows[j];
        if (q[KIND] !== SUB) { before = [q[SA], q[SH]]; break; }
      }
      const was = Math.sign(before[1] - before[0]), now = Math.sign(r[SH] - r[SA]);
      if (now !== 0 && was !== now) {
        return { side: o, small: true, face: r[A], title: was === 0 ? "GO-AHEAD RUN" : "LEAD CHANGE",
          sub: `${nm(r[A])} puts ${codes[o]} ahead in the ${ord(r[INN])} · ${score}` };
      }
    }
    return null;
  }
  function showBanner(st, bn) {
    const el = st.el.querySelector("#sdm-banner");
    if (!el) return;
    st.banTok = (st.banTok || 0) + 1;
    if (!bn) { el.className = "sg-banner"; el.innerHTML = ""; return; }
    const tok = st.banTok;
    if (!st.playing) setTimeout(() => { if (st.banTok === tok && !st.playing) showBanner(st, null); }, bn.big ? 2600 : 1700);
    const sim = st.sim, codes = [sim.away, sim.home], side = bn.side;
    const faceURL = bn.face != null && bn.face >= 0 ? (sim.faces || {})[String(bn.face)] : "";
    const face = faceURL ? `<span class="sg-face"><img src="${esc(typeof facePreview === "function" ? facePreview(faceURL, 96) : faceURL)}" alt="" loading="eager" decoding="async"></span>` : "";
    el.style.setProperty("--sg-c", side >= 0 ? st.brand[side] : "#888");
    el.className = `sg-banner on${bn.big ? " big" : ""}${bn.small ? " small" : ""}`;
    el.innerHTML = `<div class="sg-ban-in">${side >= 0 ? `<span class="sg-ban-team">${KIT.mark(codes[side], 22)}<b>${esc(codes[side])}</b></span>` : ""}
      ${face}<div class="sg-ban-words"><strong>${esc(bn.title)}</strong><small>${esc(bn.sub || "")}</small></div></div>`;
  }

  // ---- what changes as the game plays ----------------------------------------------------------------------------
  /* THE PAGE KEEPS ITS SHAPE WHILE THE GAME PLAYS (js/simgame.js holdShape, 7 December 2026: Ethan, "the sim
     pages are very glitch trying too scroll"): the parts that grow as it is played are drawn at a few points of it
     and held as tall as the tallest from the first play, so nothing under them slides under the reader. */
  const HOLD = ["#sdm-board", ".sdm-stagewrap", "#sdm-now", "#sdm-wp", "#sdm-order", "#sdm-cards", "#sdm-more"];
  function holdPage(st) {
    if (!KIT || typeof KIT.holdShape !== "function" || !st || !st.el) return;
    const keep = { s: st.s, lastS: st.lastS };
    const last = Math.max(0, st.steps.length - 1);
    // the at-bat with the most pitches, at its last: the pitch list's longest (the ratchet takes anything taller)
    let long = -1, most = 0;
    st.steps.forEach((x, i) => { if (x.done && x.k > most) { most = x.k; long = i; } });
    KIT.holdShape(st.el, HOLD, (f) => {
      if (f == null) Object.assign(st, keep);
      else st.s = Math.round(f * last);
      paint(st, true);
    }, long > 0 && last ? [long / last] : []);
  }
  function paint(st, full) {
    const sim = st.sim;
    st.d = dOf(st);
    const d = st.d, T_ = st.tal;
    const GC = window.QBGamecast || {};
    const kit = typeof gpBaseballKit === "function"
      ? gpBaseballKit({ d, league: "mlb", lv: d.live, boardGame: boardOf(st), faces: st.faces, GC }) : null;
    // the scoreboard: the runs, each side's hits and errors, the inning, the outs and the count
    const board = st.el.querySelector("#sdm-board");
    if (board) {
      const over = T_.over && st.s >= st.steps.length - 1;
      const rows = st.game.plays || [];
      const mid = rows[T_.row] && rows[T_.row][KIND] === END;
      const inning = over ? (st.game.innings > 9 ? `FINAL/${st.game.innings}` : "FINAL")
        : `${mid ? (T_.half ? "END" : "MID") : T_.half ? "▼" : "▲"} ${ord(T_.inn).toUpperCase()}`;
      const sub = over || mid || st.s < 0 ? "" : `${d.live.outs} OUT${d.live.outs === 1 ? "" : "S"} · ${d.live.balls}-${d.live.strikes}`;
      const line = (o) => `H ${T_.hits[o]} · E ${T_.errs[o]}`;
      board.innerHTML = `<div class="sg-team a" style="--c:${esc(st.brand[0])}">${KIT.mark(sim.away, 26)}<span><b>${esc(sim.away)}</b><small>${line(0)}</small></span><em>${T_.score[0]}</em></div>
        <div class="sg-clockbox"><b>${esc(inning)}</b><small>${esc(sub)}</small></div>
        <div class="sg-team h" style="--c:${esc(st.brand[1])}"><em>${T_.score[1]}</em><span><b>${esc(sim.home)}</b><small>${line(1)}</small></span>${KIT.mark(sim.home, 26)}</div>`;
    }
    const scrub = st.el.querySelector("#sdm-scrub");
    if (scrub) scrub.value = String(Math.max(0, st.s));
    // the ballpark: the live page's, its photograph kept across redraws (a new one paints black until it decodes)
    const stage = st.el.querySelector("#sdm-stage");
    if (stage) {
      if (st.s < 0) {
        stage.innerHTML = kit && kit.stage ? kit.stage : `<div class="card sdm-before">First pitch when you press play.</div>`;
      } else if (kit) {
        const old = stage.querySelector(".pbp-park > picture");
        stage.innerHTML = kit.stage || "";
        const fresh = stage.querySelector(".pbp-park > picture");
        if (old && fresh && old !== fresh) fresh.replaceWith(old);
      }
    }
    const nowEl = st.el.querySelector("#sdm-now");
    if (nowEl) nowEl.innerHTML = kit && st.s >= 0 ? kit.now || "" : "";
    renderOrder(st);
    renderWP(st);
    renderCards(st, kit);
    renderControls(st);
    if (full || st.s >= st.steps.length - 1 || st.lastS < 0 || (st.steps[st.s] || {}).done) renderSummary(st);
    st.lastS = st.s;
    if (KIT && typeof KIT.holdTall === "function") KIT.holdTall(st.el, HOLD, () => holdPage(st));
  }

  /* BOTH LINEUPS, AS THE GAME STANDS: each side's nine in order with his line so far, the man at the plate lit, the
     man on deck marked, and the pitcher on the mound with his count and his line. */
  function renderOrder(st) {
    const el = st.el.querySelector("#sdm-order");
    if (!el || !st.tal) return;
    const sim = st.sim, T_ = st.tal, ro = sim.roster || [], codes = [sim.away, sim.home];
    const cur = st.d && st.d.current ? st.d.current.batter : "";
    const batSide = st.d && st.d.current ? (st.d.current.half === "B" ? 1 : 0) : 0;
    const col = (side) => {
      const order = (sim.lineups || [[], []])[side] || [];
      // who took each spot last (a pinch hitter is not played: the nine bat through)
      const lis = order.map((p, n) => {
        const x = T_.P.get(p) || {};
        const line = `${x.h || 0}-${x.ab || 0}${x.hr ? `, ${x.hr} HR` : ""}${x.rbi ? `, ${x.rbi} RBI` : ""}${x.bb ? `, ${x.bb} BB` : ""}${x.sb ? `, ${x.sb} SB` : ""}`;
        const now = side === batSide && ro[p] && ro[p][0] === cur && !T_.over;
        return `<li class="${now ? "sdm-up" : ""}${st.follow === p ? " on" : ""}" data-sdm-follow="${p}" role="button" tabindex="0"
          aria-pressed="${st.follow === p}" title="Follow ${esc(ro[p] ? ro[p][0] : "")}"><span class="srk-pos">${n + 1}</span><b>${esc(ro[p] ? ro[p][0] : "")}</b><small>${esc(ro[p] ? ro[p][3] || "" : "")}${
          ro[p] && ro[p][3] ? " · " : ""}${esc(line)}</small></li>`;
      }).join("");
      // the side's own man on the mound (the tally keeps each side's pitcher)
      const m = T_.mound[side] != null ? T_.mound[side] : -1;
      const x = m >= 0 ? T_.P.get(m) || {} : {};
      const arm = m >= 0 ? `<div class="sdm-mound${st.follow === m ? " on" : ""}" data-sdm-follow="${m}" role="button" tabindex="0"
        aria-pressed="${st.follow === m}" title="Follow ${esc(nameOf(sim, m))}"><span class="srk-pos">P</span><b>${esc(nameOf(sim, m))}</b>
        <small>${ip(x.outs || 0)} IP · ${x.soa || 0} K · ${x.er || 0} ER · ${x.np || 0} pitches</small></div>` : "";
      const state = T_.over ? "Final" : !T_.started ? "Before the first pitch" : side === batSide ? "Batting" : "In the field";
      return `<div class="srk-side" style="--c:${esc(st.brand[side])}"><h4>${KIT.mark(codes[side], 20)} ${esc(codes[side])}
        <small>${esc(state)}</small></h4><ul>${lis}</ul>${arm}</div>`;
    };
    el.innerHTML = `<h4 class="srk-ice-h">Lineups <small>the sim bats each nine in order</small></h4>${col(0)}${col(1)}${
      picksNowHTML(sim, T_, !!T_.over)}`;
  }

  /* OUR PICKS IN THIS GAME (2026-12-02, as js/simgame.js picksNowHTML): each pick we post on the game followed through
     the game in the ballpark — his number so far against the line (a pitcher's off his own line), won once an over
     clears it or lost once an under passes it, the rest at the final. One game of the 10,000: the table under the
     park keeps each pick's share. */
  const PICK_STAT = { hits: (x) => x.h, total_bases: (x) => x.tb, home_runs: (x) => x.hr, rbis: (x) => x.rbi,
    runs: (x) => x.r, hits_runs_rbis: (x) => (x.h || 0) + (x.r || 0) + (x.rbi || 0),
    singles: (x) => (x.h || 0) - (x.b2 || 0) - (x.b3 || 0) - (x.hr || 0), doubles: (x) => x.b2, walks: (x) => x.bb,
    stolen_bases: (x) => x.sb, batter_strikeouts: (x) => x.so, strikeouts: (x) => x.soa, outs: (x) => x.outs,
    pitcher_outs: (x) => x.outs, earned_runs: (x) => x.er, hits_allowed: (x) => x.ha, walks_allowed: (x) => x.bba };
  const nameKey = (n) => String(n || "").toLowerCase().replace(/[^a-z]/g, "");
  function picksNowHTML(sim, T_, done) {
    const ro = sim.roster || [];
    const idx = new Map(ro.map((r, i) => [nameKey(r[0]), i]));
    const rows = (sim.props || []).map((r) => {
      const f = PICK_STAT[r.market], i = idx.get(nameKey(r.player)), line = Number(r.line);
      if (!f || i == null || !Number.isFinite(line)) return "";
      const v = Number(f((T_ && T_.P.get(i)) || {}) || 0), under = /^(under|no)$/i.test(String(r.side || "").trim());
      const state = v > line ? (under ? "miss" : "hit") : !done ? "" : v === line ? "push" : under ? "hit" : "miss";
      return `<div class="sg-bx-row sg-pk${state ? ` ${state}` : ""}"><small>${esc(`${under ? "Under" : "Over"} ${r.line} ${
        MARKET[r.market] || r.market}`.toUpperCase())}</small><b>${esc(ro[i][0])}</b><span>${v}${
        state === "hit" ? " ✓" : state === "miss" ? " ✗" : ""}</span></div>`;
    }).filter(Boolean);
    return rows.length ? `<div class="sg-bx-title sg-pk-title">OUR PICKS IN THIS GAME</div>${rows.join("")}` : "";
  }

  /* The home side's chance through the game: a point after every play (engine/simdiamond.replay `wp`), each inning
     marked. */
  function renderWP(st) {
    const el = st.el.querySelector("#sdm-wp");
    if (!el) return;
    const sim = st.sim, wp = st.game.wp || [], rows = st.game.plays || [];
    if (!wp.length) { el.innerHTML = ""; return; }
    const lastN = rows.length ? rows[rows.length - 1][N] : 1;
    const nowN = st.s >= 0 && st.steps[st.s] ? rows[st.steps[st.s].j][N] - (st.steps[st.s].done ? 0 : 1) : 0;
    const W = 600, H = 120;
    const pts = wp.filter((p) => p[0] <= nowN);
    const cur = pts.length ? pts[pts.length - 1][1] / 1000 : sim.p_home_win;
    const x = (n) => (clamp(n / Math.max(1, lastN), 0, 1) * W).toFixed(1), y = (w) => ((1 - w / 1000) * H).toFixed(1);
    const line = [`M0 ${y(1000 * sim.p_home_win)}`].concat(pts.map((p) => `L${x(p[0])} ${y(p[1])}`)).join(" ");
    const ticks = rows.filter((r) => r[KIND] === START && r[HALF] === 0 && r[INN] > 1)
      .map((r) => `<line x1="${x(r[N])}" y1="0" x2="${x(r[N])}" y2="${H}" class="srk-wp-tick"/>`).join("");
    el.innerHTML = `<div class="sg-wp-head"><span>WIN PROBABILITY</span><span><b style="color:${esc(st.brand[0])}">${esc(sim.away)} ${pct(1 - cur)}</b>
      <b style="color:${esc(st.brand[1])}">${esc(sim.home)} ${pct(cur)}</b></span></div>
      <svg class="srk-wp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="The home side's chance through the game">
        <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" class="srk-wp-mid"/>${ticks}
        <path d="${line}" class="srk-wp-line"/></svg>`;
  }

  /* THE BOX SCORE, AS THE LIVE PAGE'S IS (Ethan, 2026-12-01: "a full player stat chart ... like what we have for the
     live page"): the team stats and each side's batting and pitching, the live page's own cards (detail.js
     gpBaseballKit), building as the game plays. */
  function renderCards(st, kit) {
    const el = st.el.querySelector("#sdm-cards");
    if (!el || !kit) return;
    el.innerHTML = `${kit.teamStats || ""}<div class="srk-boxes">${kit.boxes || ""}</div>`;
  }

  /* The game so far: the line score (runs a half-inning, then runs, hits and errors), every scoring play in a sentence,
     and once it is over, the best three on the night. */
  function renderSummary(st) {
    const el = st.el.querySelector("#sdm-summary");
    if (!el || !st.tal) return;
    const sim = st.sim, rows = st.game.plays || [], codes = [sim.away, sim.home], T_ = st.tal;
    const upto = T_.row;
    // each half-inning's runs, off the score at its start
    const line = [[], []], start = [0, 0];
    for (let j = 0; j <= upto && j < rows.length; j++) {
      const r = rows[j], k = r[KIND], o = r[SIDE];
      if (k === START) {
        while (line[o].length < r[INN]) line[o].push(null);
        line[o][r[INN] - 1] = 0;
        start[o] = o === 0 ? r[SA] : r[SH];
      } else if ((k === PA || k === WP) && line[o].length >= r[INN] && !(j === T_.pa && !T_.done)) {
        line[o][r[INN] - 1] = (o === 0 ? r[SA] : r[SH]) - start[o];
      }
    }
    const nInn = Math.max(9, line[0].length, line[1].length);
    const heads = Array.from({ length: nInn }, (_, k) => `<th class="num">${k + 1}</th>`).join("");
    const lineRow = (o) => `<tr><td><b>${esc(codes[o])}</b></td>${Array.from({ length: nInn }, (_, k) =>
      `<td class="num">${line[o][k] == null ? (T_.over && o === 1 && k === nInn - 1 && k < line[0].length ? "X" : "") : line[o][k]}</td>`).join("")}
      <td class="num"><b>${T_.score[o]}</b></td><td class="num">${T_.hits[o]}</td><td class="num">${T_.errs[o]}</td></tr>`;
    const lineScore = `<section class="sg-panel"><h4>Line score</h4><div class="scr-tw"><table class="sg-table"><thead><tr><th></th>${heads}
      <th class="num">R</th><th class="num">H</th><th class="num">E</th></tr></thead><tbody>${lineRow(0)}${lineRow(1)}</tbody></table></div></section>`;
    // the scoring plays, in the at-bat's own sentence (app.js gpAtBatWords)
    const scoring = (st.d ? st.d.plays : []).filter((p) => p.scoring).map((p) => {
      const said = typeof gpAtBatWords === "function" ? gpAtBatWords(p).html : esc(`${p.batter}: ${p.event}`);
      return `<li><small>${esc(p.half === "B" ? "Bot" : "Top")} ${esc(ord(p.inning))} · ${esc(sim.away)} ${p.away_score}, ${esc(sim.home)} ${p.home_score}</small><span>${said}</span></li>`;
    }).join("");
    let stars = "";
    if (T_.over) {
      const ro = sim.roster || [], score = [];
      T_.P.forEach((x, i) => {
        if (!ro[i]) return;
        const v = ro[i][2] === "B"
          ? x.tb + 1.2 * x.r + 1.2 * x.rbi + 0.8 * x.bb + 0.8 * x.sb - 0.35 * (x.ab - x.h)
          : 0.55 * x.outs + 0.7 * x.soa - 2.2 * x.er - 0.6 * (x.ha + x.bba) + (x.w ? 2 : 0) + (x.sv ? 2 : 0);
        score.push([v, i]);
      });
      score.sort((a, b) => b[0] - a[0]);
      stars = score.slice(0, 3).map(([, i], n) => {
        const p = ro[i], x = T_.P.get(i);
        const said = p[2] === "B"
          ? `${x.h}-for-${x.ab}${x.hr ? `, ${x.hr} HR` : x.b2 ? `, ${x.b2} 2B` : ""}${x.rbi ? `, ${x.rbi} RBI` : ""}${x.r ? `, ${x.r} R` : ""}${x.sb ? `, ${x.sb} SB` : ""}`
          : `${ip(x.outs)} IP, ${x.soa} K, ${x.er} ER, ${x.ha} H${x.w ? " · the win" : x.sv ? " · the save" : ""}`;
        return `<li><span class="srk-star">${"★".repeat(3 - n)}</span><b>${esc(p[0])}</b> <small>${esc(codes[p[1]])} · ${esc(said)}</small></li>`;
      }).join("");
    }
    el.innerHTML = `${lineScore}<div class="sg-grid">
      <section class="sg-panel"><h4>Scoring plays</h4>${scoring ? `<ul class="sg-list sdm-scoring">${scoring}</ul>` : `<p class="sg-quiet">No runs yet.</p>`}</section>
      ${stars ? `<section class="sg-panel"><h4>Best in the game <small>by the box score's own sum</small></h4><ol class="sg-list srk-stars">${stars}</ol></section>` : ""}
    </div>`;
  }

  // ---- what the 10,000 games said ------------------------------------------------------------------------------
  function renderMore(st) {
    const el = st.el.querySelector("#sdm-more");
    if (!el) return;
    el.innerHTML = `<div id="sdm-summary"></div>${statsHTML(st)}`;
    renderSummary(st);
  }
  function statsHTML(st) {
    const sim = st.sim, codes = [sim.away, sim.home], [ca, ch] = st.brand;
    const n = Number(sim.trials || 10000);
    const hw = sim.p_home_win, aw = 1 - hw;
    const rl = Number(sim.run_line != null ? sim.run_line : sim.spread), total = Number(sim.total);
    const favHome = rl <= 0;
    const coverText = favHome ? `${sim.home} ${rl.toFixed(1)}` : `${sim.away} ${(-rl).toFixed(1)}`;
    const coverP = favHome ? sim.p_home_cover : 1 - sim.p_home_cover - (sim.p_push || 0);
    const f5 = sim.first_five || {};
    const f5lead = (f5.home || 0) >= (f5.away || 0) ? [sim.home, f5.home || 0] : [sim.away, f5.away || 0];
    const tiles = [
      [`${sim.away} wins`, pct(aw, 1), ca], [`${sim.home} wins`, pct(hw, 1), ch],
      [`${coverText} covers`, pct(coverP, 1), ""], [`Over ${total.toFixed(1)} runs`, pct(sim.p_over, 1), ""],
      ["No run in the 1st", pct(sim.p_nrfi, 1), ""], [`${f5lead[0]} leads after 5`, pct(f5lead[1], 1), ""],
      ["Goes to extra innings", pct(sim.p_extras, 1), ""], ["A comeback from 3 down", pct(sim.p_comeback, 1), ""],
    ].map(([t, v, c]) => `<div class="sg-tile"${c ? ` style="--c:${esc(c)}"` : ""}><b>${v}</b><small>${esc(t)}</small></div>`).join("");
    // the margins and the totals, as bars (the shown game lit)
    const hist = sim.margin_hist || [];
    const nh = hist.reduce((a, b) => a + b, 0) || 1, top = Math.max(...hist, 1);
    const shown = st.game.home - st.game.away;
    const bars = hist.map((c, j) => {
      const m = j - 8, col = m > 0 ? ch : m < 0 ? ca : "#9aa";
      return `<span class="sg-bar${m === clamp(shown, -8, 8) ? " here" : ""}" style="height:${(c / top * 100).toFixed(1)}%;--c:${esc(col)}"
        title="${m > 0 ? `${sim.home} by ${m}${m === 8 ? "+" : ""}` : m < 0 ? `${sim.away} by ${-m}${m === -8 ? "+" : ""}` : "Level"}: ${pct(c / nh, 1)}"></span>`;
    }).join("");
    const th = sim.total_hist || [];
    const tt = Math.max(...th, 1), ntt = th.reduce((a, b) => a + b, 0) || 1;
    const gameTotal = st.game.home + st.game.away;
    const tbars = th.map((c, t) => `<span class="sg-bar${clamp(gameTotal, 0, th.length - 1) === t ? " here" : ""}" style="height:${(c / tt * 100).toFixed(1)}%;--c:${t > total ? "#4ade80" : "#9aa"}"
        title="${t}${t === th.length - 1 ? "+" : ""} runs: ${pct(c / ntt, 1)}"></span>`).join("");
    // each man's range
    const range = (l) => (l ? `${l.p50} <small>(${l.p10}–${l.p90})</small>` : "—");
    const mean = (p, k) => ((p.lines || {})[k] || {}).mean || 0;
    const hitRows = (o) => (sim.players || []).filter((p) => p.side === o && p.role === "B").sort((a, b) => (a.spot || 99) - (b.spot || 99))
      .map((p) => `<tr><td><b>${esc(p.name)}</b> <small>${esc(p.spot ? `${p.spot}. ` : "")}${esc(p.pos || "")}${p.bats ? ` · bats ${esc(p.bats)}` : ""}</small></td>
        <td class="num">${mean(p, "pa").toFixed(1)}</td><td class="num">${range(p.lines.hits)}</td><td class="num">${range(p.lines.total_bases)}</td>
        <td class="num">${p.hit != null ? pct(p.hit) : "—"}</td><td class="num">${p.homer != null ? pct(p.homer) : "—"}</td>
        <td class="num">${mean(p, "rbis").toFixed(2)}</td></tr>`).join("");
    const armRows = (o) => (sim.players || []).filter((p) => p.side === o && p.role === "P" && (p.pitched || 0) >= 0.05)
      .sort((a, b) => mean(b, "outs") - mean(a, "outs")).slice(0, 6)
      .map((p) => `<tr><td><b>${esc(p.name)}</b> <small>${esc(p.role_p === "SP" ? "starter" : "bullpen")}${p.throws ? ` · ${esc(p.throws)}HP` : ""}</small></td>
        <td class="num">${p.role_p === "SP" ? "—" : pct(p.pitched)}</td><td class="num">${p.lines.outs ? `${ip(Math.round(p.lines.outs.p50))} <small>(${ip(p.lines.outs.p10)}–${ip(p.lines.outs.p90)})</small>` : "—"}</td>
        <td class="num">${range(p.lines.strikeouts_pitched)}</td><td class="num">${range(p.lines.earned_runs)}</td>
        <td class="num">${p.lines.pitches ? Math.round(p.lines.pitches.mean) : "—"}</td><td class="num">${p.quality_start != null && p.role_p === "SP" ? pct(p.quality_start) : "—"}</td>
        <td class="num">${p.win != null ? pct(p.win) : "—"}</td></tr>`).join("");
    const teamTables = (o) => `<section class="sg-panel"><h4>${esc(KIT.teamInfo(codes[o]).nick || codes[o])} at the plate <small>trips to the plate, then hits and total bases (median, 10th–90th), a hit, a home run, runs batted in</small></h4>
      <div class="scr-tw"><table class="sg-table"><thead><tr><th>Hitter</th><th class="num">PA</th><th class="num">H</th><th class="num">TB</th><th class="num">1+ H</th><th class="num">HR</th><th class="num">RBI</th></tr></thead>
      <tbody>${hitRows(o)}</tbody></table></div>
      <h4>${esc(KIT.teamInfo(codes[o]).nick || codes[o])} on the mound <small>how often he pitched, then his innings, strikeouts and earned runs (median, 10th–90th), his pitches, a quality start, the win</small></h4>
      <div class="scr-tw"><table class="sg-table"><thead><tr><th>Pitcher</th><th class="num">Pitched</th><th class="num">IP</th><th class="num">K</th><th class="num">ER</th><th class="num">P</th><th class="num">QS</th><th class="num">W</th></tr></thead>
      <tbody>${armRows(o)}</tbody></table></div></section>`;
    // the board's picks on this game, counted across the games played
    const props = (sim.props || []).slice().sort((a, b) => (b.hit || 0) - (a.hit || 0));
    const short = (name) => { const w = String(name || "").split(" "); return w.length > 1 ? `${w[0][0]}. ${w.slice(1).join(" ")}` : String(name || ""); };
    const propRows = props.map((r) => {
      const side = String(r.side || "").toLowerCase();
      const what = `${side === "under" || side === "no" ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      const tone = r.hit >= 0.55 ? "up" : r.hit < 0.45 ? "down" : "";
      return `<tr><td><b>${esc(short(r.player))}</b> <small>${esc(r.team || "")}</small></td><td>${esc(what)}<small class="sg-kindtag">${r.kind === "edge" ? "Edge" : "Most likely"}</small></td>
        <td class="num">${r.hit_prob != null ? pct(r.hit_prob) : "—"}</td><td class="num ${tone}"><b>${pct(r.hit)}</b></td></tr>`;
    }).join("");
    const TICKET = { threes: "Three-leg parlay", twos: "Two-leg parlay" };
    const legWords = (l) => `${short(l.player)} ${/^(under|no)$/i.test(String(l.side || "").trim()) ? "under" : "over"} ${l.line} ${MARKET[l.market] || l.market}`;
    const parlayRows = (sim.parlays || []).map((t) => `<tr><td><b>${esc(`${TICKET[t.kind] || "Parlay"} ${t.n}`)}</b>
        <small class="sg-legs">${(t.legs || []).map((l) => esc(legWords(l))).join(" · ")}</small></td>
        <td class="num">${t.joint != null ? pct(t.joint) : "—"}</td><td class="num"><b>${pct(t.hit)}</b></td><td class="num">${pct(t.apart)}</td></tr>`).join("");
    const mk = sim.market || {}, park = sim.park || {}, w = sim.weather || {};
    const anchors = [mk.p_home != null ? `${sim.home} win ${pct(mk.p_home, 1)} (the books, vig-free)` : "",
      mk.p_over != null ? `over ${total.toFixed(1)} ${pct(mk.p_over, 1)}` : ""].filter(Boolean);
    const factor = (x) => (x == null ? "" : `×${Number(x).toFixed(2)}`);
    const venue = [park.name || "", park.hr ? `home runs ${factor(park.hr)}` : "", park.run ? `runs ${factor(park.run)}` : "",
      w.dome ? "under a roof" : w.temp_f != null ? `${Math.round(w.temp_f)}°F${w.wind_mph != null ? `, wind ${Math.round(w.wind_mph)} mph${w.wind_dir ? ` ${w.wind_dir}` : ""}` : ""}` : "",
      sim.ump_k != null ? `the plate umpire's strikeouts ${factor(sim.ump_k)}` : ""].filter(Boolean);
    const pts = sim.points || {}, med = sim.median || {}, hits = sim.hits || {};
    // the one typical score (7 December): the typical game's own final, the list's card's; each side's median before
    const tg = (sim.replays || {}).typical || {};
    const typ = tg.away != null && tg.home != null ? [tg.away, tg.home] : [med.away, med.home];
    // the commonest finals (7 December 2026: every league's page carries them, as hockey's and football's did)
    const finals = (sim.finals || []).slice(0, 6).map(([a, h, c]) => `<li><b>${esc(sim.away)} ${a} – ${h} ${esc(sim.home)}</b><span>${pct(c / n, 1)}</span></li>`).join("");
    return `<div class="sg-said">
      <h4>What the ${n.toLocaleString()} games said</h4>
      <div class="sg-tiles">${tiles}</div>
      ${anchors.length ? `<p class="sg-quiet srk-anchor">Anchored to the market: ${esc(anchors.join("; "))}.${venue.length ? ` Played at ${esc(venue.join(", "))}.` : ""}</p>` : ""}
      <div class="sg-grid">
        <section class="sg-panel"><h4>Final margin <small>each bar a final margin; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each final margin came up">${bars}</div>
          <div class="sg-hist-ax"><span>${esc(codes[0])} by 8+</span><span>level</span><span>${esc(codes[1])} by 8+</span></div>
          <p class="sg-quiet">Our final (the typical game): ${esc(sim.away)} ${typ[0]}, ${esc(sim.home)} ${typ[1]} · average ${Number(pts.away).toFixed(1)}–${Number(pts.home).toFixed(1)}, hits ${Number(hits.away || 0).toFixed(1)}–${Number(hits.home || 0).toFixed(1)}</p></section>
        <section class="sg-panel"><h4>Total runs <small>over ${total.toFixed(1)} in green; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each total came up">${tbars}</div>
          <div class="sg-hist-ax"><span>0</span><span>${total.toFixed(1)}</span><span>${th.length ? `${th.length - 1}+` : ""}</span></div></section>
        ${finals ? `<section class="sg-panel"><h4>Most common finals</h4><ol class="sg-finals">${finals}</ol></section>` : ""}
      </div>
      <div class="sg-grid">${teamTables(0)}${teamTables(1)}</div>
      ${propRows ? `<section class="sg-panel sg-props"><h4>Our picks on this game, across the ${n.toLocaleString()} games
        <small>our chance beside the share of simulated games the pick came in</small></h4>
        <table class="sg-table"><thead><tr><th>Player</th><th>Pick</th><th class="num">Our chance</th><th class="num">In the sim</th></tr></thead><tbody>${propRows}</tbody></table></section>` : ""}
      ${parlayRows ? `<section class="sg-panel sg-props"><h4>This game's parlays, across the ${n.toLocaleString()} games
        <small>our chance for each ticket beside the share of simulated games in which every leg came in; apart: the legs' own shares multiplied</small></h4>
        <table class="sg-table"><thead><tr><th>Ticket</th><th class="num">Our chance</th><th class="num">In the sim</th><th class="num">Apart</th></tr></thead><tbody>${parlayRows}</tbody></table></section>` : ""}
    </div>`;
  }

  window.QBSimDiamond = { mount, build, recapOf,
    _test: { kindAvgHTML, kindCount, stepsOf, tally, dOf, eventOf, countOf, bannerFor, stateFor, statsHTML, basesOf, picksNowHTML,
      renderOrder, touchOf, recapOf } };
})();
