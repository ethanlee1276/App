/* Qellys Book — the NHL's Sim Game (js/simrink.js).
   ==========================================================================
   Ethan, 2026-12-01: "...after you're all done with the NFL simulation games and perfected that ... move on to every
   other sport, starting with college football, then NHL, NBA, MLB ... we want this feature added for every single
   sport." and "the simulation game feature should also feature a full player stat chart of the game ... like what
   we have for the live page".

   engine/simrink plays each NHL game on the board 10,000 times, shift by shift and shot by shot (every shot from
   the shooter's own spots on the ice and worth what our expected-goals model says, every save by the goalie's own
   numbers, the power plays, the pulled goalie, three on three and the shootout), anchored to tonight's moneyline
   and total; simgame_build.py --league nhl keeps the median game and six of its kin, one members' file a game
   (nhl_sim_<date>_<away>_<home>.json). This plays one of them ON THE LIVE HOCKEY PAGE'S OWN ARENA (js/rinkcast.js:
   the same art, the same five views — Live, Shots, Ice, Players, Flow — the puck's run between the events, the same
   words for every play), with the scoreboard, a banner on every goal, penalty and pulled goalie, the home side's
   chance after every minute, who is on the ice right now (the sim knows: the live feed does not), and both box
   scores building as the game plays (the live page's own cards, detail.js). Under it: what the 10,000 games said,
   each player's range, the lines and the power-play units, the goalies, and every pick and parlay the board posts
   on this game counted across the games played.

   Loaded by js/simgame.js (mount) the first time a hockey sim opens; the arena and the cards come with it (js/
   rinkcast.js, js/detail.js, js/gamecast.js, each loaded once). */
(function () {
  "use strict";
  const esc = (v) => (typeof escapeHtml === "function" ? escapeHtml(String(v == null ? "" : v))
    : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]));
  const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
  const pct = (x, d = 0) => `${(100 * (Number(x) || 0)).toFixed(d)}%`;
  const mmss = (s) => { s = Math.max(0, Math.round(s)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  // ---- a recorded event (engine/simrink FIELDS; a short row for a change, a hit, a faceoff, a whistle) ----------
  const T = 0, PER = 1, KIND = 2, SIDE = 3, A = 4, B = 5, X = 6, Y = 7, CODE = 8, XG = 9, A1 = 10, A2 = 11, SA = 12,
    SH = 13, EXTRA = 16;
  const SOG = 0, MISS = 1, BLOCK = 2, GOAL = 3, PEN = 4, FIGHT = 5, CHANGE = 6, PULL = 7, BACK = 8, HOOK = 9, START = 10,
    END = 11, SO = 12, HIT = 13, FO = 14, STOP = 15, TAKE = 16, GIVE = 17, PPEND = 18;
  // the moments whose short row carries the score at its 7th and 8th places
  const MOMENT = new Set([START, END, PPEND, PULL, BACK, HOOK]);
  // a goal's flags (EXTRA): a rebound, the power play, shorthanded, an empty net
  const G_REB = 1, G_PP = 2, G_SH = 4, G_EN = 8;
  // EACH KIND'S OWN AVERAGE (engine/simgame.kind_average, 2026-12-03; Ethan: "If we should be using the average outcome of
  // each of theses sims for each one or just 1 of 10,000"): a game to watch is one game, the middle of its own kind;
  // beside it, the average of that kind's games: the score, and the lines that moved most from every game's (in the
  // typical game, the lines the board prices), each with the book's line where the board has one.
  const AVG_STATS = { goals: "goals", assists: "assists", sog: "shots", saves: "saves" };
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
  const KINDS = [["typical", "Typical game"], ["upset", "The upset"], ["thriller", "Nail-biter"], ["goalfest", "Goal fest"],
    ["duel", "Goalie duel"], ["blowout", "Blowout"], ["comeback", "Comeback"]];
  //: Game seconds a second, by speed: an hour of hockey in four minutes at 1×.
  const RATE = { 1: 15, 2: 30, 4: 60, 8: 120 };
  const SPEEDS = [1, 2, 4, 8];
  const MISS_WHY = ["wide-of-net", "high-and-wide", "over-the-net", "hit-left-post", "hit-right-post", "wide-of-net",
    "hit-crossbar", "wide-of-net"];
  const MARKET = { sog: "Shots on goal", goals: "Goals", assists: "Assists", points: "Points", blocks: "Blocked shots",
    saves: "Saves", anytime_goal: "Anytime goal", goals_against: "Goals against", shots_against: "Shots against" };
  let ACTIVE = null, KIT = null, RAF = 0;

  // ---- the clock -------------------------------------------------------------------------------------------------
  const otLen = (sim) => (sim.playoff ? 1200 : 300);
  function periodStart(per, sim) {
    if (per <= 3) return (per - 1) * 1200;
    return 3600 + (sim.playoff ? (per - 4) * 1200 : 0);
  }
  function leftIn(per, t, sim) {
    if (per <= 3) return clamp(1200 - (t - (per - 1) * 1200), 0, 1200);
    if (per >= 5 && !sim.playoff) return 0;
    return clamp(otLen(sim) - (t - periodStart(per, sim)), 0, otLen(sim));
  }
  const perWord = (p, sim) => (p <= 3 ? ["1st", "2nd", "3rd"][p - 1] : p === 4 ? "OT" : sim.playoff ? `${p - 3}OT` : "SO");
  const perShort = (p, sim) => (p <= 3 ? `P${p}` : perWord(p, sim));

  // ---- the game, read --------------------------------------------------------------------------------------------
  const nameOf = (sim, i) => (i != null && i >= 0 && (sim.roster || [])[i] ? sim.roster[i][0] : "");
  function scoreOf(r) {
    const k = r[KIND];
    if (r.length >= 17) return [r[SA], r[SH]];
    if (MOMENT.has(k) && r.length >= 8) return [r[6], r[7]];
    return null;
  }
  /* Every row as the live page's event (js/rinkcast reads it: kind, team, players, the spot in feet with the home side
     attacking the right-hand net, the shot, the situation code, the clock), and the situation through the game. A
     line change, a pulled goalie, a power play's end and a shootout try are the sim's own and draw no mark. */
  function decode(sim, game) {
    const codes = [sim.away, sim.home];
    const nm = (i) => nameOf(sim, i);
    const n = [5, 5], gin = [1, 1];
    const events = [];
    (game.plays || []).forEach((r, j) => {
      const k = r[KIND], per = r[PER], t = r[T], o = r[SIDE];
      if (k === START) { const three = per === 4 && !sim.playoff; n[0] = n[1] = three ? 3 : 5; gin[0] = gin[1] = 1; }
      if (k === CHANGE) { n[o] = (r[4] || []).length; return; }
      if (k === PULL) gin[o] = 0;
      if (k === BACK || k === HOOK) gin[o] = 1;
      if (k === SO || per >= 5 && !sim.playoff) return;
      const sc = `${gin[0]}${clamp(n[0], 3, 6)}${clamp(n[1], 3, 6)}${gin[1]}`;
      const base = { id: j, period: Math.min(per, sim.playoff ? per : 4), clock: mmss(leftIn(per, t, sim)), elapsed: t, sc,
        team: o >= 0 ? codes[o] : "" };
      const shot = (c) => (sim.shot_types || [])[c] || "";
      switch (k) {
        case SOG: events.push({ ...base, kind: "sog", player: nm(r[A]), player2: nm(r[B]), x: r[X], y: r[Y], shot: shot(r[CODE]),
          xg: r[XG] / 1000 }); break;
        case MISS: events.push({ ...base, kind: "miss", player: nm(r[A]), x: r[X], y: r[Y], shot: shot(r[CODE]), xg: r[XG] / 1000,
          reason: MISS_WHY[(j * 7) % MISS_WHY.length] }); break;
        case BLOCK: events.push({ ...base, kind: "block", player: nm(r[A]), player2: nm(r[B]), team2: codes[1 - o], x: r[X], y: r[Y] });
          break;
        case GOAL: events.push({ ...base, kind: "goal", player: nm(r[A]), player2: nm(r[B]), x: r[X], y: r[Y], shot: shot(r[CODE]),
          xg: r[XG] / 1000, assists: [nm(r[A1]), nm(r[A2])].filter(Boolean), score: [r[SA], r[SH]] }); break;
        case PEN: events.push({ ...base, kind: "penalty", player: nm(r[A]), player2: nm(r[B]),
          penalty: (sim.penalties || [])[r[CODE]] || "", minutes: r[EXTRA] }); break;
        case FIGHT:
          events.push({ ...base, kind: "penalty", player: nm(r[A]), player2: nm(r[B]), penalty: "fighting", minutes: 5 });
          events.push({ ...base, id: j + 0.5, kind: "penalty", team: codes[1 - o], player: nm(r[B]), player2: nm(r[A]),
            penalty: "fighting", minutes: 5 }); break;
        case HIT: events.push({ ...base, kind: "hit", player: nm(r[A]), player2: nm(r[B]), x: r[X], y: r[Y] }); break;
        case TAKE: events.push({ ...base, kind: "takeaway", player: nm(r[A]), x: r[X], y: r[Y] }); break;
        case GIVE: events.push({ ...base, kind: "giveaway", player: nm(r[A]), x: r[X], y: r[Y] }); break;
        case FO: events.push({ ...base, kind: "faceoff", team: codes[o], player: nm(r[A]), player2: nm(r[B]), x: r[X], y: r[Y] }); break;
        case STOP: events.push({ ...base, kind: "stoppage", team: "", reason: (sim.stops || [])[r[4]] || "" }); break;
        case START: events.push({ ...base, kind: "start", team: "" }); break;
        case END: events.push({ ...base, kind: "end", team: "" }); break;
        default: break;
      }
    });
    return events;
  }

  /* Each player's game through row `upto` (and the clock run on to `tNow`): goals, assists, shots, plus-minus, hits,
     blocks, penalty minutes, ice time off the line changes, faceoffs, takeaways and giveaways; a goalie's shots,
     saves, goals and time in net. The last row's count is the game's own box (engine/simrink.replay). */
  function tally(sim, game, upto, tNow) {
    const rows = game.plays || [];
    const P = new Map();
    const get = (i) => {
      let x = P.get(i);
      if (!x) { x = { g: 0, a: 0, sog: 0, pm: 0, hits: 0, pim: 0, blk: 0, toi: 0, sa: 0, ga: 0, gtoi: 0, tk: 0, gv: 0, foWon: 0, foLost: 0, ppg: 0 }; P.set(i, x); }
      return x;
    };
    const units = sim.units || {};
    const gk = [((units.goalies || [])[0] || [])[0], ((units.goalies || [])[1] || [])[0]].map((g) => (g == null ? -1 : g));
    const pulled = gk.slice();
    const on = [[], []], since = [0, 0], gSince = [0, 0];
    let live = false;
    const last = Math.min(upto, rows.length - 1);
    for (let j = 0; j <= last; j++) {
      const r = rows[j], k = r[KIND], t = r[T], o = r[SIDE];
      if (k === CHANGE) {
        on[o].forEach((p) => { get(p).toi += t - since[o]; });
        on[o] = (r[4] || []).filter((p) => p >= 0); since[o] = t;
        continue;
      }
      if (k === START) {
        [0, 1].forEach((q) => { if (gk[q] < 0) gk[q] = pulled[q]; on[q] = []; since[q] = t; gSince[q] = t; });
        live = r[PER] <= 4 || sim.playoff;
        continue;
      }
      if (k === END) {
        [0, 1].forEach((q) => {
          on[q].forEach((p) => { get(p).toi += t - since[q]; }); on[q] = []; since[q] = t;
          // the goalie pulled for an extra attacker is back in his net when the period ends (the engine's rule)
          if (gk[q] >= 0) get(gk[q]).gtoi += t - gSince[q]; else gk[q] = pulled[q];
          gSince[q] = t;
        });
        live = false;
        continue;
      }
      if (k === PULL) { if (gk[o] >= 0) { get(gk[o]).gtoi += t - gSince[o]; pulled[o] = gk[o]; } gk[o] = -1; continue; }
      if (k === BACK) { gk[o] = r[A] >= 0 ? r[A] : pulled[o]; gSince[o] = t; continue; }
      if (k === HOOK) { if (r[B] >= 0) get(r[B]).gtoi += t - gSince[o]; gk[o] = r[A]; pulled[o] = r[A]; gSince[o] = t; continue; }
      if (k === SOG) { get(r[A]).sog++; if (r[B] >= 0) get(r[B]).sa++; continue; }
      if (k === GOAL) {
        const s = get(r[A]); s.g++; s.sog++;
        if (r[EXTRA] & G_PP) s.ppg++;
        [r[A1], r[A2]].forEach((h) => { if (h != null && h >= 0) get(h).a++; });
        if (r[B] >= 0) { get(r[B]).sa++; get(r[B]).ga++; }
        if (!(r[EXTRA] & G_PP)) {
          on[o].forEach((p) => { get(p).pm++; });
          on[1 - o].forEach((p) => { get(p).pm--; });
        }
        continue;
      }
      if (k === BLOCK) { if (r[B] >= 0) get(r[B]).blk++; continue; }
      if (k === PEN) { if (r[A] >= 0) get(r[A]).pim += Number(r[EXTRA]) || 0; continue; }
      if (k === FIGHT) { if (r[A] >= 0) get(r[A]).pim += 5; if (r[B] >= 0) get(r[B]).pim += 5; continue; }
      if (k === HIT) { if (r[A] >= 0) get(r[A]).hits++; continue; }
      if (k === TAKE) { if (r[A] >= 0) get(r[A]).tk++; continue; }
      if (k === GIVE) { if (r[A] >= 0) get(r[A]).gv++; continue; }
      if (k === FO) { if (r[A] >= 0) get(r[A]).foWon++; if (r[B] >= 0) get(r[B]).foLost++; continue; }
    }
    if (live && tNow != null) {
      [0, 1].forEach((q) => {
        on[q].forEach((p) => { get(p).toi += Math.max(0, tNow - since[q]); });
        if (gk[q] >= 0) get(gk[q]).gtoi += Math.max(0, tNow - gSince[q]);
      });
    }
    return { P, on, gk };
  }

  /* The box score as the live page reads it (js/rinkcast boxHTML: a side's skaters and goalies). */
  function boxOf(sim, T_) {
    const out = {};
    (sim.roster || []).forEach((p, i) => {
      const code = [sim.away, sim.home][p[1]];
      const x = T_.P.get(i);
      const b = out[code] || (out[code] = { skaters: [], goalies: [] });
      if (p[2] === "G") {
        if (x && (x.gtoi > 0 || x.sa > 0)) b.goalies.push({ name: p[0], num: p[3], sa: x.sa, sv: x.sa - x.ga, ga: x.ga, toi: mmss(x.gtoi) });
        return;
      }
      if (!x || !(x.toi > 0)) return;
      b.skaters.push({ name: p[0], num: p[3], pos: p[2], g: x.g, a: x.a, sog: x.sog, pm: x.pm, hits: x.hits, toi: mmss(x.toi),
        pim: x.pim, blk: x.blk });
    });
    return out;
  }

  // ---- the state of one viewer -----------------------------------------------------------------------------------
  function stateFor(sim, kind, file) {
    const game = sim.replays[kind] || sim.replays.typical;
    const plays = game.plays || [];
    const end = plays.length ? plays[plays.length - 1][T] : 3600;
    const men = {};
    (sim.roster || []).forEach((p, i) => {
      men[i] = { name: p[0], num: p[3], team: [sim.away, sim.home][p[1]], pos: p[2], face: (sim.faces || {})[String(i)] || "" };
    });
    return { sim, kind, game, file, events: decode(sim, game), men, i: -1, t: 0, end, playing: false, speed: 1, hold: 0,
      lastPaint: 0, lastI: -2, banner: null, visible: true, parts: null, tal: null };
  }
  /* The newest row at or before the game second `t`. */
  function rowAt(st, t) {
    const rows = st.game.plays;
    let lo = -1, hi = rows.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (rows[mid][T] <= t + 1e-6) lo = mid; else hi = mid - 1;
    }
    return lo;
  }
  function dOf(st) {
    const sim = st.sim, rows = st.game.plays;
    const upto = Math.max(0, st.i);
    const r = rows[upto] || rows[0];
    const per = r ? r[PER] : 1;
    const over = st.i >= rows.length - 1;
    const left = over ? 0 : leftIn(per, st.t, sim);
    const ev = st.events.filter((e) => e.id <= st.i);
    const T_ = tally(sim, st.game, st.i, over ? null : st.t);
    st.tal = T_;
    return { event_id: `sim-${st.file}-${st.kind}`, home: sim.home, away: sim.away, home_abbr: sim.home, away_abbr: sim.away,
      live: over ? { state: "final" } : { state: "live", period: `P${Math.min(per, 4)}`, clock: mmss(left) },
      rink: { events: ev, players: st.men, clock: { period: Math.min(per, 4), left: mmss(left), intermission: false }, xg: true,
        box: boxOf(sim, T_), game_type: sim.playoff ? 3 : 2 } };
  }

  // ---- the page --------------------------------------------------------------------------------------------------
  function mount(el, ctx, kit, head) {
    KIT = kit;
    const g = ctx.game || {};
    el.innerHTML = `${head || ""}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
    Promise.all([kit.loadSim(kit.fileFor(g)), ready(), kit.skippedOf ? kit.skippedOf(g) : ""]).then(([doc, , why]) => {
      if (!el.isConnected && !document.body.contains(el)) return;
      if (!doc || doc.error) {
        const usual = "This game has not been simulated yet. The simulator plays every game on the board 10,000 times, the soonest first, and again whenever its line or the starting goalies change; this page shows the game as soon as its turn comes.";
        el.innerHTML = `${head || ""}<div class="card ${doc && doc.error === "locked" ? "ms-locked sg-locked" : "sg-wait"}">${
          doc && doc.error === "locked" ? kit.lockedHTML(g) : kit.notYet ? kit.notYet(why, usual) : usual}</div>`;
        return;
      }
      build(el, doc, head || "", kit.fileFor(g));
    });
  }
  /* The arena and the cards it is drawn with: the live page's (js/detail.js), the rink's (js/rinkcast.js) and the
     moving puck's (js/gamecast.js), each fetched once. */
  function ready() {
    const need = [];
    if (typeof loadRoom === "function") {
      if (typeof gpStageHTML !== "function") need.push(loadRoom("js/detail.js", "css/detail.css"));
      if (!window.QBRink) need.push(loadRoom("js/rinkcast.js", "css/rinkcast.css"));
    }
    if (!window.QBGamecast && typeof loadGamecast === "function") need.push(loadGamecast());
    return Promise.all(need);
  }

  function build(el, sim, head, file) {
    const prev = ACTIVE && ACTIVE.sim && ACTIVE.sim.key === sim.key && ACTIVE.sim.home === sim.home ? ACTIVE : null;
    // a link naming a kind opens on it, even over the same game left playing another (js/simgame.js START_KIND)
    const want = KIT && KIT.startKind ? KIT.startKind(sim) : "typical";
    const st = prev && (!(KIT && KIT.urlKind && KIT.urlKind()) || prev.kind === want) ? Object.assign(prev, { el })
      : stateFor(sim, want, file);
    st.el = el;
    const away = KIT.teamInfo(sim.away), home = KIT.teamInfo(sim.home);
    st.brand = KIT.brandColours(away, home);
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
      || `the median of all ${Number(sim.trials || 10000).toLocaleString()}`, upset: `${dog} wins`, thriller: "one goal, or extra time",
      goalfest: kindCut("goalfest", "goals", "", "the top tenth of goals"),
      duel: kindCut("duel", "", "goals", "the bottom tenth of goals"),
      blowout: `${fav} by ${(sim.replays.blowout || {}).cut ?? 4} or more`,
      comeback: "won from two goals down" };
    const title = (k) => (KINDS.find(([x]) => x === k) || [, ""])[1];
    el.innerHTML = `${head}
      <div class="sg srk" style="--sg-a:${esc(st.brand[0])};--sg-h:${esc(st.brand[1])};--wa:${esc(st.brand[0])};--wh:${esc(st.brand[1])}">
        <div class="sg-top">
          <div class="sg-brand"><span class="sg-dot"></span><b>${st.kind === "typical" ? "THE TYPICAL GAME" : esc(title(st.kind)).toUpperCase()}</b>
            <small>${kindCount(sim, st.kind)}</small></div>
          <div class="sg-board" id="srk-board"></div>
          <div class="sg-kinds" role="tablist" aria-label="Which simulated game">${kinds.map(([k, t]) => `<button type="button" role="tab"
            class="sg-kind${k === st.kind ? " on" : ""}" data-srk-kind="${k}" aria-selected="${k === st.kind}">${esc(t)}<small>${esc(kindSub[k] || "")}${
              k !== "typical" ? ` · ${pct(sim.replays[k].share)}` : ""}</small></button>`).join("")}</div>
        </div>
        ${kindAvgHTML(sim, st.kind)}
        <div class="srk-main">
          <div class="srk-left">
            <div class="srk-stagewrap"><div id="srk-stage" class="srk-stage"></div>
              <div class="sg-banner" id="srk-banner" aria-live="polite"></div>
              <button type="button" class="sg-start" id="srk-start"><span>▶</span>Watch the ${st.kind === "typical" ? "typical" : esc(title(st.kind).replace(/^the\s+/i, "")).toLowerCase()} game</button></div>
            <div class="sg-controls">
              <button type="button" class="sg-btn" data-srk="back" title="Previous play" aria-label="Previous play">⏮</button>
              <button type="button" class="sg-btn sg-play" data-srk="play" title="Play or pause" aria-label="Play">▶</button>
              <button type="button" class="sg-btn" data-srk="next" title="Next play" aria-label="Next play">⏭</button>
              <button type="button" class="sg-btn sg-wide" data-srk="goal" title="Jump to the next goal">Next goal</button>
              <button type="button" class="sg-btn sg-wide" data-srk="period" title="Jump to the next period">Next period</button>
              <button type="button" class="sg-btn sg-wide" data-srk="touch" title="Jump to his next play" hidden>Next play</button>
              <input type="range" class="sg-scrub" id="srk-scrub" min="0" max="${Math.ceil(st.end)}" value="${Math.round(st.t)}" aria-label="The game clock">
              <button type="button" class="sg-btn sg-wide" data-srk="speed" title="Speed">${st.speed}×</button>
              <button type="button" class="sg-btn sg-wide" data-srk="final" title="Skip to the final">Final</button>
            </div>
            <div id="srk-now" class="srk-now"></div>
            <div class="sg-wp" id="srk-wp"></div>
          </div>
          <aside class="sg-box srk-ice" id="srk-ice" aria-label="Who is on the ice"></aside>
        </div>
        ${recapBlock(sim, st.game)}
        <section class="srk-cards" id="srk-cards" aria-label="Team stats and box scores"></section>
        <div class="sg-more" id="srk-more"></div>
        <p class="sg-foot">A simulation, not a pick: each team wins and the game goes over as often as tonight's moneyline and
          the prediction markets' total say, each team shoots as its season and our projections say, and every shot is one
          of the shooter's own, worth what our expected-goals model says against the goalie in net. The counts below sit
          beside our picks, never in place of them.
          ${sim.built_at ? `Played ${esc(String(sim.built_at).replace("T", " ").slice(0, 16))}.` : ""}</p>
      </div>`;
    wire(st);
    const stage = el.querySelector("#srk-stage");
    if (stage) stage._rcRedraw = () => paint(st, true);
    paint(st, true);
    renderMore(st);
    holdPage(st);
    if (st.playing) loop(st);
  }

  function wire(st) {
    const el = st.el;
    el.querySelectorAll("[data-srk-kind]").forEach((b) => b.addEventListener("click", () => {
      const k = b.getAttribute("data-srk-kind");
      if (!k || k === st.kind) return;
      const fresh = stateFor(st.sim, k, st.file);
      fresh.speed = st.speed;
      ACTIVE = fresh;
      st.playing = false;
      fresh.playing = true;
      build(el, st.sim, el.querySelector(".section-title") ? el.querySelector(".section-title").outerHTML : "", st.file);
    }));
    const start = el.querySelector("#srk-start");
    if (start) start.addEventListener("click", () => { if (st.i >= st.game.plays.length - 1) { st.i = -1; st.t = 0; } play(st); });
    el.querySelectorAll("[data-srk]").forEach((b) => b.addEventListener("click", () => {
      const what = b.getAttribute("data-srk");
      if (what === "play") return st.playing ? pause(st) : play(st);
      if (what === "back") return stepTo(st, prevShown(st));
      if (what === "next") return stepTo(st, nextShown(st, (r) => r[KIND] !== CHANGE));
      if (what === "goal") return stepTo(st, nextShown(st, (r) => r[KIND] === GOAL || r[KIND] === SO));
      if (what === "period") return stepTo(st, nextShown(st, (r) => r[KIND] === START));
      if (what === "touch") return stepTo(st, nextShown(st, (r) => touchOf(r, st.follow)));
      if (what === "final") return stepTo(st, st.game.plays.length - 1);
      if (what === "speed") {
        st.speed = SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length];
        b.textContent = `${st.speed}×`;
      }
      return null;
    }));
    // FOLLOW A PLAYER (2026-12-02, as js/simgame.js's): a man in the on-the-ice list (the goalie too) is followed, and
    // "Next: <name>" jumps to his next play: his shot, his goal or assist, the shot he blocked or faced, his penalty
    const ice = el.querySelector("#srk-ice");
    if (ice) {
      const follow = (e) => {
        const li = e.target.closest && e.target.closest("[data-srk-follow]");
        if (!li) return;
        const p = Number(li.getAttribute("data-srk-follow"));
        st.follow = st.follow === p ? null : p;
        followLabel(st);
        renderIce(st);
      };
      ice.addEventListener("click", follow);
      ice.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); follow(e); } });
    }
    followLabel(st);
    const scrub = el.querySelector("#srk-scrub");
    if (scrub) scrub.addEventListener("input", () => {
      pause(st);
      st.t = Number(scrub.value) || 0;
      st.i = rowAt(st, st.t);
      paint(st, true);
    });
    // the arena's own buttons (views, chips, replay, full screen): js/rinkcast's wire, redrawing this page
    const stage = el.querySelector("#srk-stage");
    if (stage && window.QBRink) {
      const parts = window.QBRink.parts({ d: dOf(st), faces: {} });
      if (parts && parts.wire) parts.wire(stage);
    }
    // only while it can be seen: a viewer scrolled away rests
    if (typeof IntersectionObserver === "function") {
      const io = new IntersectionObserver((ents) => { st.visible = ents.some((x) => x.isIntersecting); if (st.visible && st.playing) loop(st); });
      io.observe(el);
    }
  }
  // his play: the shooter (on goal, wide, blocked, scoring), the man on its other end (the goalie who faced it, the
  // blocker), an assist, a penalty taken or drawn, a fight
  const TOUCHES = [SOG, MISS, BLOCK, GOAL, PEN, FIGHT];
  const touchOf = (r, p) => p != null && p >= 0 && TOUCHES.includes(r[KIND])
    && (r[A] === p || r[B] === p || (r[KIND] === GOAL && (r[A1] === p || r[A2] === p)));
  function followLabel(st) {
    const b = st.el && st.el.querySelector('[data-srk="touch"]');
    if (!b) return;
    const who = st.follow != null && (st.sim.roster || [])[st.follow];
    b.hidden = !who;
    b.textContent = who ? `Next: ${String(who[0]).split(" ").slice(-1)[0]}` : "Next play";
    b.setAttribute("title", who ? `Jump to ${who[0]}’s next play` : "Jump to his next play");
  }
  function nextShown(st, pred) {
    const rows = st.game.plays;
    for (let j = st.i + 1; j < rows.length; j++) if (pred(rows[j])) return j;
    return rows.length - 1;
  }
  function prevShown(st) {
    const rows = st.game.plays;
    for (let j = st.i - 1; j >= 0; j--) if (rows[j][KIND] !== CHANGE) return j;
    return 0;
  }
  function stepTo(st, j) {
    pause(st);
    st.i = clamp(j, 0, st.game.plays.length - 1);
    st.t = st.game.plays[st.i][T];
    st.hold = 0;
    const s = st.el && st.el.querySelector("#srk-start");
    if (s && st.i > 0 && st.i < st.game.plays.length - 1) s.hidden = true;
    showBanner(st, bannerFor(st, st.game.plays[st.i]));
    paint(st, true);
  }
  function play(st) {
    if (st.i >= st.game.plays.length - 1) { st.i = -1; st.t = 0; }
    st.playing = true;
    const s = st.el.querySelector("#srk-start"); if (s) s.hidden = true;
    renderControls(st);
    loop(st);
  }
  function pause(st) { st.playing = false; renderControls(st); }
  function renderControls(st) {
    const b = st.el.querySelector('[data-srk="play"]');
    if (b) { b.textContent = st.playing ? "❚❚" : "▶"; b.setAttribute("aria-label", st.playing ? "Pause" : "Play"); }
    const s = st.el.querySelector("#srk-start");
    if (s && !st.playing && st.i >= st.game.plays.length - 1) { s.hidden = false; s.innerHTML = "<span>↻</span>Watch it again"; }
  }

  /* THE CLOCK RUNS. Each frame moves the game on RATE[speed] seconds a second; a goal holds the game on its banner,
     a penalty, a pulled goalie and a period's end a little less; the arena is drawn again when a new event is passed
     (its puck runs on from where it stopped: js/rinkcast liveMarks), the scoreboard's clock every frame. */
  function loop(st) {
    cancelAnimationFrame(RAF);
    let lastT = performance.now();
    const tick = (now) => {
      if (ACTIVE !== st || !st.el || !document.body.contains(st.el)) return;
      const dt = Math.min(100, now - lastT); lastT = now;
      if (st.playing && st.visible !== false) {
        if (st.hold > 0) {
          st.hold -= dt * Math.max(1, st.speed * 0.7);
          if (st.hold <= 0) showBanner(st, null);
        } else {
          const rows = st.game.plays;
          st.t += (dt / 1000) * RATE[st.speed] * (reduced() ? 2 : 1);
          let moved = false;
          while (st.i < rows.length - 1 && rows[st.i + 1][T] <= st.t) {
            st.i += 1; moved = true;
            const bn = bannerFor(st, rows[st.i]);
            if (bn) {
              showBanner(st, bn);
              st.hold = bn.big ? 2600 : bn.small ? 1100 : 1700;
              st.t = rows[st.i][T];
              break;
            }
          }
          if (st.i >= rows.length - 1 && st.t >= st.end) {
            st.playing = false;
            paint(st, true);
            renderControls(st);
            return;
          }
          paint(st, moved);
        }
      }
      if (st.playing) RAF = requestAnimationFrame(tick);
    };
    RAF = requestAnimationFrame(tick);
  }

  // ---- the banners -----------------------------------------------------------------------------------------------
  function bannerFor(st, r) {
    if (!r) return null;
    const sim = st.sim, k = r[KIND], o = r[SIDE];
    const codes = [sim.away, sim.home], nm = (i) => nameOf(sim, i);
    if (k === GOAL) {
      const fl = r[EXTRA] || 0;
      const what = fl & G_EN ? "EMPTY-NET GOAL" : fl & G_PP ? "POWER-PLAY GOAL" : fl & G_SH ? "SHORTHANDED GOAL" : "GOAL!";
      const helpers = [nm(r[A1]), nm(r[A2])].filter(Boolean);
      return { side: o, big: true, face: r[A], title: what,
        sub: `${nm(r[A])}${helpers.length ? `, from ${helpers.join(" and ")}` : ", unassisted"} · ${sim.away} ${r[SA]}, ${sim.home} ${r[SH]}` };
    }
    if (k === PEN) {
      const name = String((sim.penalties || [])[r[CODE]] || "penalty").replace(/-/g, " ");
      return { side: o, small: true, bad: true, face: r[A], title: "PENALTY",
        sub: `${nm(r[A]) || codes[o]}: ${name}, ${r[EXTRA]} min${r[XG] === 1 ? " (matching minors)" : ` · ${codes[1 - o]} power play`}` };
    }
    if (k === FIGHT) return { side: o, small: true, bad: true, title: "FIGHT", sub: `${nm(r[A])} and ${nm(r[B])}, five minutes each` };
    if (k === PULL) {
      const left = leftIn(r[PER], r[T], sim);
      return { side: o, small: true, title: "GOALIE PULLED", sub: `${codes[o]} go to six skaters with ${mmss(left)} left` };
    }
    if (k === HOOK) return { side: o, small: true, bad: true, face: r[A], title: "GOALIE CHANGE", sub: `${nm(r[A])} in for ${nm(r[B])}` };
    if (k === SO) {
      const made = (r[EXTRA] || 0) === 1;
      return { side: o, small: true, face: r[A], title: made ? "SHOOTOUT: SCORES" : "SHOOTOUT: STOPPED",
        sub: `${nm(r[A])} against ${nm(r[B])} · ${sim.away} ${r[SA]}, ${sim.home} ${r[SH]} in the shootout` };
    }
    if (k === END) {
      const sc = scoreOf(r) || [0, 0];
      const last = st.game.plays.length - 1 === st.game.plays.indexOf(r);
      if (last) {
        const tag = st.game.ot === 2 ? "/SO" : st.game.ot ? "/OT" : "";
        const w = sc[1] > sc[0] ? 1 : 0;
        return { side: w, big: true, title: `FINAL${tag}`, sub: `${codes[w]} win ${Math.max(sc[0], sc[1])}–${Math.min(sc[0], sc[1])}` };
      }
      const p = r[PER];
      return { side: -1, small: true, title: p === 3 ? "END OF REGULATION" : `END OF THE ${perWord(p, sim).toUpperCase()}`,
        sub: `${sim.away} ${sc[0]}, ${sim.home} ${sc[1]}${p === 3 && sc[0] === sc[1] ? (sim.playoff ? " · sudden-death overtime next" : " · three on three next") : ""}` };
    }
    if (k === START && r[PER] === 4) return { side: -1, small: true, title: "OVERTIME", sub: sim.playoff ? "Twenty minutes, sudden death" : "Five minutes, three on three, sudden death" };
    return null;
  }
  function showBanner(st, bn) {
    const el = st.el.querySelector("#srk-banner");
    if (!el) return;
    st.banTok = (st.banTok || 0) + 1;
    if (!bn) { el.className = "sg-banner"; el.innerHTML = ""; return; }
    // stepped to while paused, it goes after its moment (playing, the clock's hold takes it down)
    const tok = st.banTok;
    if (!st.playing) setTimeout(() => { if (st.banTok === tok && !st.playing) showBanner(st, null); }, bn.big ? 2600 : 1700);
    const sim = st.sim, codes = [sim.away, sim.home], side = bn.side;
    const faceURL = bn.face != null && bn.face >= 0 ? (sim.faces || {})[String(bn.face)] : "";
    const face = faceURL ? `<span class="sg-face"><img src="${esc(typeof facePreview === "function" ? facePreview(faceURL, 96) : faceURL)}" alt="" loading="eager" decoding="async"></span>` : "";
    el.style.setProperty("--sg-c", side >= 0 ? st.brand[side] : "#888");
    el.className = `sg-banner on${bn.big ? " big" : ""}${bn.small ? " small" : ""}${bn.bad ? " bad" : ""}`;
    el.innerHTML = `<div class="sg-ban-in">${side >= 0 ? `<span class="sg-ban-team">${KIT.mark(codes[side], 22)}<b>${esc(codes[side])}</b></span>` : ""}
      ${face}<div class="sg-ban-words"><strong>${esc(bn.title)}</strong><small>${esc(bn.sub || "")}</small></div></div>`;
  }

  // ---- what changes as the game plays ----------------------------------------------------------------------------
  /* THE PAGE KEEPS ITS SHAPE WHILE THE GAME PLAYS (js/simgame.js holdShape, 7 December 2026: Ethan, "the sim
     pages are very glitch trying too scroll"): the parts that grow as it is played are drawn at a few points of it
     and held as tall as the tallest from the first play, so nothing under them slides under the reader. */
  const HOLD = ["#srk-board", ".srk-stagewrap", "#srk-now", "#srk-wp", "#srk-ice", "#srk-cards", "#srk-more"];
  function holdPage(st) {
    if (!KIT || typeof KIT.holdShape !== "function" || !st || !st.el) return;
    const keep = { i: st.i, t: st.t };
    KIT.holdShape(st.el, HOLD, (f) => {
      if (f == null) Object.assign(st, keep);
      else { st.t = f * st.end; st.i = rowAt(st, st.t); }
      paint(st, true);
    });
  }
  function paint(st, full) {
    const sim = st.sim, rows = st.game.plays;
    const now = performance.now();
    // the arena, the box scores and the panels when a new event is passed (or a second goes by); the clock every frame
    const heavy = full || st.i !== st.lastI || now - st.lastPaint >= 1000 || !st.parts;
    if (heavy) {
      st.d = dOf(st);
      st.parts = window.QBRink ? window.QBRink.parts({ d: st.d, faces: {} }) : null;
    }
    const parts = st.parts;
    const board = st.el.querySelector("#srk-board");
    if (board && st.tal) {
      const r = rows[Math.max(0, st.i)] || rows[0];
      const sc = st.i >= 0 ? lastScore(rows, st.i) : [0, 0];
      const T_ = st.tal;
      const sog = [0, 0];
      (sim.roster || []).forEach((p, i) => { const x = T_.P.get(i); if (x && p[2] !== "G") sog[p[1]] += x.sog; });
      const over = st.i >= rows.length - 1;
      const per = r ? r[PER] : 1;
      const clock = over ? `FINAL${st.game.ot === 2 ? "/SO" : st.game.ot ? "/OT" : ""}` : per >= 5 && !sim.playoff ? "SHOOTOUT"
        : `${perShort(per, sim)} ${mmss(leftIn(per, st.t, sim))}`;
      const down = parts && parts.down ? parts.down : (T_.gk[0] < 0 ? `${sim.away} EMPTY NET` : T_.gk[1] < 0 ? `${sim.home} EMPTY NET` : "");
      board.innerHTML = `<div class="sg-team a" style="--c:${esc(st.brand[0])}">${KIT.mark(sim.away, 26)}<span><b>${esc(sim.away)}</b><small>SOG ${sog[0]}</small></span><em>${sc[0]}</em></div>
        <div class="sg-clockbox"><b>${esc(clock)}</b><small>${esc(over ? "" : down)}</small></div>
        <div class="sg-team h" style="--c:${esc(st.brand[1])}"><em>${sc[1]}</em><span><b>${esc(sim.home)}</b><small>SOG ${sog[1]}</small></span>${KIT.mark(sim.home, 26)}</div>`;
    }
    const scrub = st.el.querySelector("#srk-scrub");
    if (scrub) scrub.value = String(Math.round(st.t));
    if (!heavy) return;
    st.lastI = st.i;
    st.lastPaint = now;
    // the arena: the live page's, the picture kept across redraws (detail.js gpHoldTake/gpHoldGive)
    const stage = st.el.querySelector("#srk-stage");
    if (stage && parts) {
      const held = typeof gpHoldTake === "function" ? gpHoldTake(stage, `sim:${st.file}`) : null;
      stage.innerHTML = parts.stage || `<div class="card srk-before">The puck drops when you press play.</div>`;
      if (held && typeof gpHoldGive === "function") gpHoldGive(stage, held);
    }
    const nowEl = st.el.querySelector("#srk-now");
    if (nowEl && parts) nowEl.innerHTML = parts.now || "";
    renderIce(st);
    renderWP(st);
    renderCards(st, parts);
    renderControls(st);
    if (st.i >= rows.length - 1 || full) renderSummary(st);
    if (KIT && typeof KIT.holdTall === "function") KIT.holdTall(st.el, HOLD, () => holdPage(st));
  }
  function lastScore(rows, upto) {
    for (let j = Math.min(upto, rows.length - 1); j >= 0; j--) {
      const s = scoreOf(rows[j]);
      if (s) return s;
    }
    return [0, 0];
  }

  /* WHO IS ON THE ICE, RIGHT NOW. The live feed cannot say; the sim plays every shift, so it can: each side's five
     (or six, or four) with the line or unit they are, and the goalie in net. */
  function unitName(sim, side, on) {
    const u = sim.units || {}, set = new Set(on);
    const same = (grp) => grp && grp.length && grp.every((p) => set.has(p));
    const f = (u.forwards || [])[side] || [], dd = (u.defence || [])[side] || [], pp = (u.pp || [])[side] || [], pk = (u.pk || [])[side] || [];
    if (on.length >= 6) return "Extra attacker";
    for (let k = 0; k < pp.length; k++) if (same(pp[k]) || (on.length === 4 && pp[k].slice(0, 4).every((p) => set.has(p)))) return `Power play, unit ${k + 1}`;
    for (let k = 0; k < pk.length; k++) if (same(pk[k])) return `Penalty kill, unit ${k + 1}`;
    if (on.length === 3) return "Three on three";
    const li = f.findIndex((ln) => ln.filter((p) => set.has(p)).length >= 2);
    const di = dd.findIndex((pr) => same(pr));
    return [li >= 0 ? `Line ${li + 1}` : "", di >= 0 ? `Pair ${di + 1}` : ""].filter(Boolean).join(" · ") || "On the ice";
  }
  /* THE GAME IN BRIEF (2026-12-02, as js/simgame.js recapOf): the game shown told in a few sentences — the final, the
     goal that put the winner ahead for good (with the hole it came back from), or the shootout that settled it, the
     game's multi-goal scorers and its top point-getter, and the winning goalie's saves, off the game's own box. Closed
     under the rink until opened: it tells the ending. */
  const SMALL_N = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const nWord = (n, one, many) => `${n >= 0 && n < 10 ? SMALL_N[n] : n} ${n === 1 ? one : many || `${one}s`}`;
  const nA = (n, one, many) => (n === 1 ? `${/^[aeiou]/.test(one) ? "an" : "a"} ${one}` : nWord(n, one, many));
  const ORDINAL = ["first", "second", "third"];
  function recapOf(sim, game) {
    const rows = (game && game.plays) || [];
    const fa = Number(game && game.away), fh = Number(game && game.home);
    if (!rows.length || !Number.isFinite(fa) || !Number.isFinite(fh) || fa === fh) return "";
    const codes = [sim.away, sim.home], ro = sim.roster || [];
    const w = fh > fa ? 1 : 0, so = Number(game.ot) === 2, ot = Number(game.ot) === 1;
    const W = esc(codes[w]);
    // the lead through regulation and overtime, the winner's side of it (a shootout's rows keep its own tally)
    let pa = 0, ph = 0, prev = 0, worst = 0, took = -1, swaps = 0, sign = 0, first = -1;
    rows.forEach((r, j) => {
      if (r[KIND] !== GOAL) return;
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
    const out = [`${W} beat ${esc(codes[1 - w])} ${Math.max(fa, fh)}–${Math.min(fa, fh)}${so ? " in a shootout" : ot ? " in overtime" : ""}.`];
    if (so) {
      out.push(`The teams were level after overtime, and ${W} won the shootout${worst <= -2 ? `, having come back from ${nWord(-worst, "goal")} down` : ""}.`);
    } else if (took >= 0) {
      const r = rows[took], flags = Number(r[EXTRA]) || 0;
      const kind = flags & G_EN ? "empty-net goal" : flags & G_PP ? "power-play goal" : flags & G_SH ? "shorthanded goal" : "goal";
      const helpers = [r[A1], r[A2]].filter((h) => h != null && h >= 0).map((h) => esc(nameOf(sim, h)));
      const what = `${esc(nameOf(sim, r[A]))}’s ${kind}${helpers.length ? ` (from ${helpers.join(" and ")})` : ""}`;
      const per = r[PER], into = (per <= 3 ? 1200 : otLen(sim)) - leftIn(per, r[T], sim);
      const when = per <= 3 ? `${mmss(into)} into the ${ORDINAL[per - 1]} period` : `${mmss(into)} into overtime`;
      out.push(took === first ? `${W} scored first, on ${what} ${when}, and was never caught.`
        : `${W} ${worst <= -2 ? `came back from ${nWord(-worst, "goal")} down and ` : ""}went ahead for good on ${what} ${when}${
          swaps >= 2 ? `, after the lead had changed hands ${swaps === 2 ? "twice" : nWord(swaps, "time")}` : ""}.`);
    }
    // the multi-goal scorers, the top point-getter, the winning goalie
    const T_ = tally(sim, game, rows.length - 1, rows[rows.length - 1][T]);
    const who = (i) => `${esc(nameOf(sim, i))} (${esc(codes[ro[i][1]] || "")})`;
    const lead = [], named = new Set();
    const skaters = [];
    T_.P.forEach((x, i) => { if (ro[i] && ro[i][2] !== "G") skaters.push([i, x]); });
    skaters.filter(([, x]) => x.g >= 2).sort((a, b) => b[1].g - a[1].g).slice(0, 2).forEach(([i, x]) => {
      lead.push(`${who(i)} scored ${x.g === 2 ? "twice" : x.g === 3 ? "a hat trick" : nWord(x.g, "goal")}`);
      named.add(i);
    });
    const pts = skaters.filter(([i, x]) => !named.has(i) && x.g + x.a >= 2).sort((a, b) => (b[1].g + b[1].a) - (a[1].g + a[1].a));
    if (pts.length) {
      const [i, x] = pts[0];
      lead.push(`${who(i)} had ${[x.g ? nA(x.g, "goal") : "", x.a ? nA(x.a, "assist") : ""].filter(Boolean).join(" and ")}`);
    }
    const wg = Object.entries(game.decision || {}).find(([, d]) => d === "W");
    if (wg) {
      const i = Number(wg[0]), x = T_.P.get(i);
      if (x && ro[i]) lead.push(`${who(i)} made ${(x.sa || 0) - (x.ga || 0)} saves`);
    }
    if (lead.length) out.push(`${lead.join("; ")}.`);
    return `<p>${out.join(" ")}</p>`;
  }
  const recapBlock = (sim, game) => {
    const r = recapOf(sim, game);
    return r ? `<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>${r}</details>` : "";
  };
  // nobody on (before a period's first faceoff): the unit a side sends out at its next change, so a man can be followed
  function nextOn(rows, i, side) {
    for (let j = Math.max(0, i + 1); j < rows.length; j++) {
      if (rows[j][KIND] === CHANGE && rows[j][SIDE] === side) return (rows[j][4] || []).filter((p) => p >= 0);
    }
    return [];
  }
  function renderIce(st) {
    const el = st.el.querySelector("#srk-ice");
    if (!el) return;
    const sim = st.sim, T_ = st.tal, ro = sim.roster || [];
    const over = st.i >= st.game.plays.length - 1;
    const col = (side) => {
      const now = T_.on[side] || [];
      const on = (now.length || over ? now : nextOn(st.game.plays, st.i, side)).slice()
        .sort((a, b) => (ro[a][2] === "D") - (ro[b][2] === "D"));
      const g = T_.gk[side];
      const rows = on.map((p) => {
        const x = T_.P.get(p) || {};
        return `<li data-srk-follow="${p}" role="button" tabindex="0" aria-pressed="${st.follow === p}"${st.follow === p ? ' class="on"' : ""}
          title="Follow ${esc(ro[p][0])}"><span class="srk-pos">${esc(ro[p][2])}</span><b>${esc(ro[p][0])}</b><small>${x.g || 0}G ${x.a || 0}A · ${x.sog || 0} SOG · ${mmss(x.toi || 0)}</small></li>`;
      }).join("");
      const gl = g >= 0 ? `<li class="srk-g${st.follow === g ? " on" : ""}" data-srk-follow="${g}" role="button" tabindex="0"
          aria-pressed="${st.follow === g}" title="Follow ${esc(ro[g][0])}"><span class="srk-pos">G</span><b>${esc(ro[g][0])}</b><small>${(T_.P.get(g) || {}).sa - (T_.P.get(g) || {}).ga || 0} saves</small></li>`
        : `<li class="srk-g srk-empty"><span class="srk-pos">G</span><b>Empty net</b></li>`;
      return `<div class="srk-side" style="--c:${esc(st.brand[side])}"><h4>${KIT.mark([sim.away, sim.home][side], 20)} ${esc([sim.away, sim.home][side])}
        <small>${esc(now.length ? unitName(sim, side, now) : over ? "Final"
          : on.length ? `Next out: ${unitName(sim, side, on)}` : "Between whistles")}</small></h4><ul>${rows}${gl}</ul></div>`;
    };
    el.innerHTML = `<h4 class="srk-ice-h">On the ice <small>the sim plays every shift</small></h4>${col(0)}${col(1)}${
      picksNowHTML(sim, T_, over)}`;
  }

  /* OUR PICKS IN THIS GAME (2026-12-02, as js/simgame.js picksNowHTML): each pick we post on the game followed through
     the game on the ice — his number so far against the line, won once an over clears it or lost once an under passes
     it, the rest at the final. One game of the 10,000: the table under the rink keeps each pick's share. */
  const PICK_STAT = { sog: (x) => x.sog, goals: (x) => x.g, anytime_goal: (x) => x.g, assists: (x) => x.a,
    points: (x) => (x.g || 0) + (x.a || 0), blocks: (x) => x.blk, saves: (x) => (x.sa || 0) - (x.ga || 0),
    goals_against: (x) => x.ga, shots_against: (x) => x.sa };
  const nameKey = (n) => String(n || "").toLowerCase().replace(/[^a-z]/g, "");
  function picksNowHTML(sim, T_, done) {
    const ro = sim.roster || [];
    const idx = new Map(ro.map((r, i) => [nameKey(r[0]), i]));
    const rows = (sim.props || []).map((r) => {
      const f = PICK_STAT[r.market], i = idx.get(nameKey(r.player));
      const line = r.market === "anytime_goal" ? 0.5 : Number(r.line);
      if (!f || i == null || !Number.isFinite(line)) return "";
      // a no is an under (7 December 2026: a scorer's no read as his yes everywhere)
      const v = Number(f((T_ && T_.P.get(i)) || {}) || 0), under = /^(under|no)$/i.test(String(r.side || "").trim());
      const state = v > line ? (under ? "miss" : "hit") : !done ? "" : v === line ? "push" : under ? "hit" : "miss";
      const what = r.market === "anytime_goal" ? (under ? "No goal" : "Anytime goal") : `${under ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      return `<div class="sg-bx-row sg-pk${state ? ` ${state}` : ""}"><small>${esc(what.toUpperCase())}</small><b>${
        esc(ro[i][0])}</b><span>${v}${state === "hit" ? " ✓" : state === "miss" ? " ✗" : ""}</span></div>`;
    }).filter(Boolean);
    return rows.length ? `<div class="sg-bx-title sg-pk-title">OUR PICKS IN THIS GAME</div>${rows.join("")}` : "";
  }

  /* The home side's chance through the game: a dot a minute, and every goal (engine/simrink.replay `wp`). */
  function renderWP(st) {
    const el = st.el.querySelector("#srk-wp");
    if (!el) return;
    const sim = st.sim, wp = st.game.wp || [];
    if (!wp.length) { el.innerHTML = ""; return; }
    const endT = Math.max(3600, st.end), W = 600, H = 120;
    const pts = wp.filter((p) => p[0] <= st.t + 0.01);
    const cur = pts.length ? pts[pts.length - 1][1] / 1000 : sim.p_home_win;
    const x = (t) => (clamp(t / endT, 0, 1) * W).toFixed(1), y = (w) => ((1 - w / 1000) * H).toFixed(1);
    const line = pts.map((p, i) => `${i ? "L" : "M"}${x(p[0])} ${y(p[1])}`).join(" ");
    const goals = (st.game.plays || []).filter((r) => r[KIND] === GOAL && r[T] <= st.t).map((r) =>
      `<circle cx="${x(r[T])}" cy="${r[SIDE] === 1 ? 8 : H - 8}" r="4" style="fill:${esc(st.brand[r[SIDE]])}"/>`).join("");
    const ticks = [1200, 2400, 3600].map((t) => `<line x1="${x(t)}" y1="0" x2="${x(t)}" y2="${H}" class="srk-wp-tick"/>`).join("");
    el.innerHTML = `<div class="sg-wp-head"><span>WIN PROBABILITY</span><span><b style="color:${esc(st.brand[0])}">${esc(sim.away)} ${pct(1 - cur)}</b>
      <b style="color:${esc(st.brand[1])}">${esc(sim.home)} ${pct(cur)}</b></span></div>
      <svg class="srk-wp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="The home side's chance through the game">
        <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" class="srk-wp-mid"/>${ticks}
        <path d="${line}" class="srk-wp-line"/>${goals}</svg>`;
  }

  /* THE BOX SCORE, AS THE LIVE PAGE'S IS (Ethan, 2026-12-01: "a full player stat chart ... like what we have for the
     live page"): the team stats and each side's skaters and goalies, the live hockey page's own cards (js/rinkcast,
     detail.js), building as the game plays. */
  function renderCards(st, parts) {
    const el = st.el.querySelector("#srk-cards");
    if (!el || !parts) return;
    const extra = st.i >= st.game.plays.length - 1 ? (parts.statsExtra || "") : "";
    el.innerHTML = `${parts.teamStats || ""}<div class="srk-boxes">${parts.boxes || ""}</div>${extra}`;
  }

  /* THE LINE SCORE (7 December 2026; Ethan: every sport's sim page should carry the same parts): each period's goals
     off the goals so far, as basketball's and baseball's pages carry theirs; overtime once it is played, and the
     shootout's one goal to its winner once it is decided (a shootout try's own tally is the shootout's, not the game's). */
  function lineScoreHTML(st) {
    const sim = st.sim, rows = st.game.plays, codes = [sim.away, sim.home];
    const per = [], so = [0, 0];
    let reached = 1, shootout = false;
    for (let j = 0; j <= st.i && j < rows.length; j++) {
      const r = rows[j];
      if (r[KIND] === SO) { shootout = true; so[0] = Number(r[SA]) || 0; so[1] = Number(r[SH]) || 0; continue; }
      const p = Number(r[PER]) || 1;
      if (sim.playoff || p <= 4) reached = Math.max(reached, p);
      if (r[KIND] === GOAL) {
        if (!per[p]) per[p] = [0, 0];
        per[p][r[SIDE]]++;
      }
    }
    // the three periods always; a period not reached yet stands empty, as basketball's quarters do
    const cols = [];
    for (let p = 1; p <= Math.max(3, reached); p++) cols.push([perShort(p, sim), p <= reached ? per[p] || [0, 0] : null]);
    const over = st.i >= rows.length - 1;
    const tot = [0, 1].map((o) => cols.reduce((a, [, g]) => a + (g ? g[o] : 0), 0));
    if (shootout) {
      const w = over && so[0] !== so[1] ? (so[1] > so[0] ? 1 : 0) : -1;
      cols.push(["SO", w < 0 ? null : [w === 0 ? 1 : 0, w === 1 ? 1 : 0]]);
      if (w >= 0) tot[w] += 1;
    }
    const heads = cols.map(([h]) => `<th class="num">${esc(h)}</th>`).join("");
    const row = (o) => `<tr><td><b>${esc(codes[o])}</b></td>${cols.map(([, g]) => `<td class="num">${g ? g[o] : ""}</td>`).join("")}<td class="num"><b>${tot[o]}</b></td></tr>`;
    return `<section class="sg-panel"><h4>Line score</h4><table class="sg-table"><thead><tr><th></th>${heads}<th class="num">T</th></tr></thead>
      <tbody>${row(0)}${row(1)}</tbody></table></section>`;
  }

  /* The game so far, in words: its goals, its penalties and, once it is over, its three stars and the shootout. */
  function renderSummary(st) {
    const el = st.el.querySelector("#srk-summary");
    if (!el) return;
    const sim = st.sim, rows = st.game.plays, codes = [sim.away, sim.home], nm = (i) => nameOf(sim, i);
    const goals = [], pens = [], shoot = [];
    for (let j = 0; j <= st.i && j < rows.length; j++) {
      const r = rows[j];
      if (r[KIND] === GOAL) {
        const fl = r[EXTRA] || 0, tag = fl & G_EN ? "EN" : fl & G_PP ? "PP" : fl & G_SH ? "SH" : "";
        const helpers = [nm(r[A1]), nm(r[A2])].filter(Boolean);
        goals.push(`<li><span class="sg-sc-q">${esc(perShort(r[PER], sim))} ${mmss(r[PER] <= 3 ? r[T] - (r[PER] - 1) * 1200 : r[T] - periodStart(r[PER], sim))}</span>
          <span class="sg-sc-t" style="--c:${esc(st.brand[r[SIDE]])}">${esc(codes[r[SIDE]])}</span><span class="sg-sc-w"><b>${esc(nm(r[A]))}</b>${tag ? ` <small>${tag}</small>` : ""}
          <small>${helpers.length ? `from ${esc(helpers.join(", "))}` : "unassisted"}</small></span><span class="sg-sc-s">${r[SA]}–${r[SH]}</span></li>`);
      } else if (r[KIND] === PEN || r[KIND] === FIGHT) {
        const name = r[KIND] === FIGHT ? "fighting" : String((sim.penalties || [])[r[CODE]] || "").replace(/-/g, " ");
        pens.push(`<li><span class="sg-sc-q">${esc(perShort(r[PER], sim))} ${mmss(r[T] - periodStart(Math.min(r[PER], 4), sim))}</span>
          <span class="sg-sc-t" style="--c:${esc(st.brand[r[SIDE]])}">${esc(codes[r[SIDE]])}</span><span class="sg-sc-w">${esc(nm(r[A]) || "bench")}: ${esc(name)}</span>
          <span class="sg-sc-s">${r[KIND] === FIGHT ? 5 : r[EXTRA]} min</span></li>`);
      } else if (r[KIND] === SO) {
        shoot.push(`<li><span class="sg-sc-t" style="--c:${esc(st.brand[r[SIDE]])}">${esc(codes[r[SIDE]])}</span><span class="sg-sc-w">${esc(nm(r[A]))}</span>
          <b class="${r[EXTRA] ? "up" : "down"}">${r[EXTRA] ? "Scores" : "Stopped"}</b></li>`);
      }
    }
    let stars = "";
    if (st.i >= rows.length - 1) {
      const T_ = st.tal, ro = sim.roster || [];
      const score = [];
      T_.P.forEach((x, i) => {
        const p = ro[i];
        if (!p) return;
        const v = p[2] === "G" ? (x.sa - x.ga) * 0.12 - x.ga * 0.9 + (x.ga === 0 && x.sa > 15 ? 2 : 0) : x.g * 3 + x.a * 1.6 + x.sog * 0.15 + x.blk * 0.1 + x.pm * 0.2;
        score.push([v, i]);
      });
      score.sort((a, b) => b[0] - a[0]);
      stars = score.slice(0, 3).map(([, i], n) => {
        const p = ro[i], x = T_.P.get(i);
        const line = p[2] === "G" ? `${x.sa - x.ga} saves on ${x.sa}` : `${x.g} G, ${x.a} A, ${x.sog} SOG`;
        return `<li><span class="srk-star">${"★".repeat(3 - n)}</span><b>${esc(p[0])}</b> <small>${esc(codes[p[1]])} · ${esc(line)}</small></li>`;
      }).join("");
    }
    el.innerHTML = `<div class="sg-grid">
      ${lineScoreHTML(st)}
      <section class="sg-panel"><h4>Scoring</h4>${goals.length ? `<ol class="sg-list">${goals.join("")}</ol>` : `<p class="sg-quiet">No goals yet.</p>`}</section>
      <section class="sg-panel"><h4>Penalties</h4>${pens.length ? `<ol class="sg-list">${pens.join("")}</ol>` : `<p class="sg-quiet">None called yet.</p>`}</section>
      ${shoot.length ? `<section class="sg-panel"><h4>Shootout</h4><ol class="sg-list">${shoot.join("")}</ol></section>` : ""}
      ${stars ? `<section class="sg-panel"><h4>Three stars <small>by what they did in this game</small></h4><ol class="sg-list srk-stars">${stars}</ol></section>` : ""}
    </div>${matchupHTML(st)}`;
  }

  /* WHO WAS OUT AGAINST WHOM (the NFL's "Who's guarding who", on ice): each side's forward lines and the other side's
     lines they shared the most even-strength ice with in the game shown, off the line changes. */
  function matchupHTML(st) {
    if (st.i < st.game.plays.length - 1) return "";
    const sim = st.sim, rows = st.game.plays, u = sim.units || {};
    const lines = [(u.forwards || [])[0] || [], (u.forwards || [])[1] || []];
    const lineOf = (side, on) => lines[side].findIndex((ln) => ln.filter((p) => on.includes(p)).length >= 2);
    const on = [[], []];
    let t0 = 0;
    const M = {};
    rows.forEach((r) => {
      const k = r[KIND];
      if (k !== CHANGE && k !== END && k !== START) return;
      const t = r[T];
      if (on[0].length === 5 && on[1].length === 5) {
        const a = lineOf(0, on[0]), h = lineOf(1, on[1]);
        if (a >= 0 && h >= 0) M[`${a}|${h}`] = (M[`${a}|${h}`] || 0) + (t - t0);
      }
      t0 = t;
      if (k === CHANGE) on[r[SIDE]] = (r[4] || []).slice();
      else { on[0] = []; on[1] = []; }
    });
    const top = Object.entries(M).sort((a, b) => b[1] - a[1]).slice(0, 5);
    if (!top.length) return "";
    const ro = sim.roster || [];
    const names = (side, k) => (lines[side][k] || []).map((p) => String(ro[p][0]).split(" ").slice(-1)[0]).join("–");
    return `<section class="sg-panel srk-match"><h4>Who was out against whom <small>the forward lines that shared the most even-strength ice in this game</small></h4>
      <table class="sg-table"><thead><tr><th>${esc(sim.away)} line</th><th>${esc(sim.home)} line</th><th class="num">Together</th></tr></thead><tbody>${
        top.map(([key, secs]) => { const [a, h] = key.split("|").map(Number);
          return `<tr><td><b>Line ${a + 1}</b> <small>${esc(names(0, a))}</small></td><td><b>Line ${h + 1}</b> <small>${esc(names(1, h))}</small></td><td class="num">${mmss(secs)}</td></tr>`; }).join("")}
      </tbody></table></section>`;
  }

  // ---- what the 10,000 games said ------------------------------------------------------------------------------
  function renderMore(st) {
    const el = st.el.querySelector("#srk-more");
    if (!el) return;
    el.innerHTML = `<div id="srk-summary"></div>${statsHTML(st)}`;
    renderSummary(st);
  }
  function statsHTML(st) {
    const sim = st.sim, codes = [sim.away, sim.home], [ca, ch] = st.brand;
    const n = Number(sim.trials || 10000);
    const hw = sim.p_home_win, aw = 1 - hw;
    const spread = Number(sim.spread), total = Number(sim.total);
    const favHome = spread <= 0;
    const coverText = favHome ? `${sim.home} ${spread.toFixed(1)}` : `${sim.away} ${(-spread).toFixed(1)}`;
    const coverP = favHome ? sim.p_home_cover : 1 - sim.p_home_cover;
    const first = sim.p_first || {};
    const tiles = [
      [`${sim.away} wins`, pct(aw, 1), ca], [`${sim.home} wins`, pct(hw, 1), ch],
      [`${coverText} covers`, pct(coverP, 1), ""], [`Over ${total.toFixed(1)} goals`, pct(sim.p_over, 1), ""],
      ["Tied after 60 minutes", pct((sim.p_reg || {}).tie, 1), ""], ["Goes to a shootout", pct(sim.p_so, 1), ""],
      [`${(first.home || 0) >= (first.away || 0) ? sim.home : sim.away} scores first`, pct(Math.max(first.home || 0, first.away || 0), 1), ""],
      ["An empty-net goal", pct(sim.p_en, 1), ""],
    ].map(([t, v, c]) => `<div class="sg-tile"${c ? ` style="--c:${esc(c)}"` : ""}><b>${v}</b><small>${esc(t)}</small></div>`).join("");
    // the margins and the totals, as bars
    const hist = sim.margin_hist || [];
    const nh = hist.reduce((a, b) => a + b, 0) || 1, top = Math.max(...hist, 1);
    const shown = st.game.home - st.game.away;
    const bars = hist.map((c, j) => {
      const m = j - 6, col = m > 0 ? ch : m < 0 ? ca : "#9aa";
      return `<span class="sg-bar${m === clamp(shown, -6, 6) ? " here" : ""}" style="height:${(c / top * 100).toFixed(1)}%;--c:${esc(col)}"
        title="${m > 0 ? `${sim.home} by ${m}` : m < 0 ? `${sim.away} by ${-m}` : "Level"}: ${pct(c / nh, 1)}"></span>`;
    }).join("");
    const th = sim.total_hist || [], tt = Math.max(...th, 1), ntt = th.reduce((a, b) => a + b, 0) || 1;
    const tbars = th.map((c, j) => `<span class="sg-bar${j === Math.min(12, st.game.home + st.game.away) ? " here" : ""}" style="height:${(c / tt * 100).toFixed(1)}%;--c:${j > total ? "#4ade80" : "#9aa"}"
        title="${j}${j === 12 ? "+" : ""} goals: ${pct(c / ntt, 1)}"></span>`).join("");
    const finals = (sim.finals || []).slice(0, 6).map(([a, h, c]) => `<li><b>${esc(sim.away)} ${a} – ${h} ${esc(sim.home)}</b><span>${pct(c / n, 1)}</span></li>`).join("");
    // the players' ranges
    const range = (l) => (l ? `${l.p50} <small>(${l.p10}–${l.p90})</small>` : "—");
    const pts = (p) => ((p.lines || {}).points || {}).mean || 0;
    const skaterRows = (o) => (sim.players || []).filter((p) => p.side === o && p.pos !== "G").sort((a, b) => pts(b) - pts(a)).slice(0, 9)
      .map((p) => `<tr><td><b>${esc(p.name)}</b> <small>${esc(p.pos)}</small></td><td class="num">${p.goal == null ? "—" : pct(p.goal)}</td>
        <td class="num">${p.point == null ? "—" : pct(p.point)}</td><td class="num">${range(p.lines.sog)}</td><td class="num">${range(p.lines.blocks)}</td>
        <td class="num">${(p.lines.toi || {}).mean != null ? mmss(p.lines.toi.mean * 60) : "—"}</td></tr>`).join("");
    const goalieRows = (sim.players || []).filter((p) => p.pos === "G" && (p.starts || 0) > 0.02).sort((a, b) => a.side - b.side || (b.starts || 0) - (a.starts || 0))
      .map((p) => `<tr><td><b>${esc(p.name)}</b> <small>${esc(codes[p.side])}${p.starts < 0.97 ? ` · in ${pct(p.starts)} of games` : ""}</small></td>
        <td class="num">${range(p.lines.saves)}</td><td class="num">${((p.lines.goals_against || {}).mean || 0).toFixed(2)}</td><td class="num">${pct(p.shutout || 0, 1)}</td></tr>`).join("");
    const teamTable = (o) => `<section class="sg-panel"><h4>${esc(KIT.teamInfo(codes[o]).nick)} in the sim <small>goal chance, a point, shots on goal and blocks (median, 10th–90th), ice time</small></h4>
      <table class="sg-table"><thead><tr><th>Skater</th><th class="num">Goal</th><th class="num">Point</th><th class="num">SOG</th><th class="num">BLK</th><th class="num">TOI</th></tr></thead><tbody>${skaterRows(o)}</tbody></table></section>`;
    // the lines and units the games were played with
    const ro = sim.roster || [], u = sim.units || {};
    const who = (ps) => (ps || []).map((p) => esc(String((ro[p] || [""])[0]).split(" ").slice(-1)[0])).join(" – ");
    const unitTable = (o) => {
      const fl = ((u.forwards || [])[o] || []).map((ln, k) => `<tr><td><b>Line ${k + 1}</b></td><td>${who(ln)}</td><td class="num">${pct(((u.f_share || [])[o] || [])[k] || 0)}</td></tr>`).join("");
      const dl = ((u.defence || [])[o] || []).map((pr, k) => `<tr><td><b>Pair ${k + 1}</b></td><td>${who(pr)}</td><td class="num">${pct(((u.d_share || [])[o] || [])[k] || 0)}</td></tr>`).join("");
      const pp = ((u.pp || [])[o] || []).map((x, k) => `<tr><td><b>PP${k + 1}</b></td><td>${who(x)}</td><td class="num"></td></tr>`).join("");
      const pk = ((u.pk || [])[o] || []).map((x, k) => `<tr><td><b>PK${k + 1}</b></td><td>${who(x)}</td><td class="num"></td></tr>`).join("");
      const gs = ((u.goalies || [])[o] || []).filter((g) => g >= 0);
      const gf = (g) => (sim.goalie_factor || {})[String(g)];
      const gl = gs.map((g, k) => `<tr><td><b>${k ? "Backup" : "Starter"}</b></td><td>${esc((ro[g] || [""])[0])}</td><td class="num">${
        gf(g) != null ? `${gf(g) < 1 ? "−" : "+"}${Math.abs(Math.round((gf(g) - 1) * 100))}%` : ""}</td></tr>`).join("");
      return `<section class="sg-panel"><h4>${esc(KIT.teamInfo(codes[o]).nick)} lines and units <small>each line's share of the even-strength ice; a goalie's goals allowed against an average goalie's on the same shots</small></h4>
        <table class="sg-table"><tbody>${fl}${dl}${pp}${pk}${gl}</tbody></table></section>`;
    };
    // the board's picks on this game, counted across the games played
    const props = (sim.props || []).slice().sort((a, b) => (b.hit || 0) - (a.hit || 0));
    const short = (name) => { const w = String(name || "").split(" "); return w.length > 1 ? `${w[0][0]}. ${w.slice(1).join(" ")}` : String(name || ""); };
    const propRows = props.map((r) => {
      const side = String(r.side || "").toLowerCase(), down = side === "under" || side === "no";
      const what = r.market === "anytime_goal" ? (down ? "No goal" : "Anytime goal") : `${down ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      // a goal scorer is a long shot: his share reads against the chance his price says, not against a coin
      const odds = Number(r.odds), paid = r.kind === "scorer" && odds ? (odds > 0 ? 100 / (odds + 100) : -odds / (100 - odds)) : 0;
      const tone = paid ? (r.hit >= paid ? "up" : "down") : r.hit >= 0.55 ? "up" : r.hit < 0.45 ? "down" : "";
      const tag = r.kind === "edge" ? "Edge" : r.kind === "scorer" ? "Goal scorer" : "Most likely";
      return `<tr><td><b>${esc(short(r.player))}</b> <small>${esc(r.team || "")}</small></td><td>${esc(what)}<small class="sg-kindtag">${tag}</small>${
        window.QBSim && window.QBSim.losesHTML ? window.QBSim.losesHTML(r) : ""}</td>
        <td class="num">${r.hit_prob != null ? pct(r.hit_prob) : "—"}</td><td class="num ${tone}"><b>${pct(r.hit)}</b></td></tr>`;
    }).join("");
    const TICKET = { threes: "Three-leg parlay", twos: "Two-leg parlay", scorers: "Goal-scorer pair" };
    const legDown = (l) => /^(under|no)$/i.test(String(l.side || "").trim());
    const legWords = (l) => (l.market === "anytime_goal" ? `${short(l.player)} ${legDown(l) ? "no goal" : "anytime goal"}`
      : `${short(l.player)} ${legDown(l) ? "under" : "over"} ${l.line} ${MARKET[l.market] || l.market}`);
    const parlayRows = (sim.parlays || []).map((t) => `<tr><td><b>${esc(`${TICKET[t.kind] || "Parlay"} ${t.n}`)}</b>
        <small class="sg-legs">${(t.legs || []).map((l) => esc(legWords(l))).join(" · ")}</small></td>
        <td class="num">${t.joint != null ? pct(t.joint) : "—"}</td><td class="num"><b>${pct(t.hit)}</b></td><td class="num">${pct(t.apart)}</td></tr>`).join("");
    const mk = sim.market || {};
    // the one typical score (7 December): the typical game's own final, the list's card's; each side's median before
    const tg = (sim.replays || {}).typical || {}, med = sim.median || {};
    const typ = tg.away != null && tg.home != null ? [tg.away, tg.home] : [med.away, med.home];
    const anchors = [mk.p_home != null ? `${sim.home} win ${pct(mk.p_home, 1)} (the moneyline, vig-free)` : "",
      mk.p_over != null ? `over ${total.toFixed(1)} ${pct(mk.p_over, 1)} (the prediction markets)` : "",
      mk.p_cover != null ? `the puck line ${pct(mk.p_cover, 1)} for ${sim.home} (the prediction markets; not fitted, the sim says ${pct(sim.p_home_cover, 1)})` : ""].filter(Boolean);
    return `<div class="sg-said">
      <h4>What the ${n.toLocaleString()} games said</h4>
      <div class="sg-tiles">${tiles}</div>
      ${anchors.length ? `<p class="sg-quiet srk-anchor">Anchored to the market: ${esc(anchors.join("; "))}.</p>` : ""}
      <div class="sg-grid">
        <section class="sg-panel"><h4>Final margin <small>each bar a final margin; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each final margin came up">${bars}</div>
          <div class="sg-hist-ax"><span>${esc(codes[0])} by 6+</span><span>level</span><span>${esc(codes[1])} by 6+</span></div>
          <p class="sg-quiet">Our final (the typical game): ${esc(sim.away)} ${typ[0]}, ${esc(sim.home)} ${typ[1]} · average ${Number(sim.points.away).toFixed(2)}–${Number(sim.points.home).toFixed(2)}</p></section>
        <section class="sg-panel"><h4>Total goals <small>over ${total.toFixed(1)} in green; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each total came up">${tbars}</div>
          <div class="sg-hist-ax"><span>0</span><span>6</span><span>12+</span></div></section>
        <section class="sg-panel"><h4>Most common finals</h4><ol class="sg-finals">${finals}</ol></section>
      </div>
      <div class="sg-grid">${teamTable(0)}${teamTable(1)}</div>
      ${goalieRows ? `<section class="sg-panel"><h4>The goalies <small>saves (median, 10th–90th), goals against a game, shutouts</small></h4>
        <table class="sg-table"><thead><tr><th>Goalie</th><th class="num">Saves</th><th class="num">GA</th><th class="num">Shutout</th></tr></thead><tbody>${goalieRows}</tbody></table></section>` : ""}
      <div class="sg-grid">${unitTable(0)}${unitTable(1)}</div>
      ${propRows ? `<section class="sg-panel sg-props"><h4>Our picks on this game, across the ${n.toLocaleString()} games
        <small>our chance beside the share of simulated games the pick came in</small></h4>
        <table class="sg-table"><thead><tr><th>Player</th><th>Pick</th><th class="num">Our chance</th><th class="num">In the sim</th></tr></thead><tbody>${propRows}</tbody></table></section>` : ""}
      ${parlayRows ? `<section class="sg-panel sg-props"><h4>This game's parlays, across the ${n.toLocaleString()} games
        <small>our chance for each ticket beside the share of simulated games in which every leg came in; apart: the legs' own shares multiplied</small></h4>
        <table class="sg-table"><thead><tr><th>Ticket</th><th class="num">Our chance</th><th class="num">In the sim</th><th class="num">Apart</th></tr></thead><tbody>${parlayRows}</tbody></table></section>` : ""}
    </div>`;
  }

  window.QBSimRink = { mount, build, recapOf,
    _test: { lineScoreHTML, kindAvgHTML, kindCount, decode, tally, boxOf, stateFor, rowAt, leftIn, perWord, bannerFor, unitName, statsHTML, dOf, picksNowHTML,
      renderIce, touchOf, nextOn, recapOf } };
})();
