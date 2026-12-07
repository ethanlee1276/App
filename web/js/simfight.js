/* Qellys Book — the UFC's Sim Game (js/simfight.js).
   ==========================================================================
   Ethan, 2026-12-01: "...move on to every other sport ... we want this feature added for every single sport." and
   "the simulation game feature should also feature a full player stat chart of the game ... like what we have for
   the live page".

   engine/simfight fights each bout on the card 10,000 times in five-second steps: where the fight is (at range, tied
   up on the fence, on the mat and who is on top), what each man lands from his own volume and accuracy against the
   other's defence (to the head, the body and the legs), the knockdowns and the beating's stoppage, the takedowns and
   the stuffs, the control, the submission attempts from top, bottom and standing, the sweeps, each man's late-fight
   fade, and three judges scoring every round; anchored to tonight's prices and our method model, in this card's
   cage (a 25-foot cage is tighter than an arena's 30). simgame_build.py --league ufc keeps the typical fight and six
   of its kin, one members' file a bout (ufc_sim_<date>_<A>_<B>.json). This plays one of them in the octagon, drawn to
   the card's own cage: the two men moving through it as the fight goes, every strike flashing where it landed, a
   banner on a knockdown, a takedown, a submission attempt, a reversal, a round's end and the finish, the round clock
   and the significant strikes on the scoreboard, the red corner's chance through the fight, and the fight stats as
   they build (the live page's chart: round by round, knockdowns, significant strikes landed of thrown and where they
   landed, takedowns, submission attempts, reversals and control). Under it: the judges' cards, the play by play,
   what the 10,000 fights said (who wins, how and when, each man's range) and every market the board prices on this
   bout counted across the fights.

   Loaded by js/simgame.js (mount) the first time a fight opens. */
(function () {
  "use strict";
  const esc = (v) => (typeof escapeHtml === "function" ? escapeHtml(String(v == null ? "" : v))
    : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]));
  const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
  const pct = (x, d = 0) => `${(100 * (Number(x) || 0)).toFixed(d)}%`;
  const mmss = (s) => { s = Math.max(0, Math.round(Number(s) || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  // ---- a recorded event (engine/simfight FIELDS) ---------------------------------------------------------------------
  const T = 0, RND = 1, KIND = 2, SIDE = 3, A = 4, B = 5, C = 6, D = 7, SR = 8, SB = 9;
  const START = 0, END = 1, STRIKES = 2, KD = 3, TD = 4, SUB = 5, POS = 6, FINISH = 7, SWEEP = 8;
  const DIST = 0, CLINCH = 1, GROUND = 2;
  const KO = 0, SUBM = 1, DEC_U = 2, DEC_S = 3, DRAW = 5;
  //: A man's lines (engine STAT_NAMES): significant strikes landed and thrown, to the head, body and legs,
  //: knockdowns, takedowns landed and tried, control seconds, submission attempts, reversals.
  const SIG = 0, SIG_A = 1, HEAD = 2, BODY = 3, LEG = 4, KDN = 5, TDL = 6, TDA = 7, CTRL = 8, SUBA = 9, REV = 10;
  const ROUND_S = 300, TICK = 5, TICKS = 60;
  const KINDS = [["typical", "Typical fight"], ["upset", "The upset"], ["knockout", "Knockout"], ["submission", "Submission"],
    ["decision", "Decision"], ["war", "War"], ["early", "Early finish"]];
  //: Fight seconds a second, by speed: a five-minute round in half a minute at 1×.
  const RATE = { 1: 10, 2: 20, 4: 40, 8: 80 };
  const SPEEDS = [1, 2, 4, 8];
  //: The corners' colours: red and blue, as the promotion's own.
  const CORNER = ["#e0303e", "#2f7bf6"];
  //: A strike's flash, by where it landed: the head, the body, the legs.
  const HIT = ["#ffd23f", "#ff8c42", "#f4f1de"];
  //: How long a strike's flash stays, in fight seconds.
  const FLASH_S = 3.5;
  const MARKET = { moneyline: "Moneyline", method: "Method", distance: "Distance", fighter_finish: "Finish" };
  let ACTIVE = null, RAF = 0, UID = 0, KIT = null;

  function lastName(name) {
    const parts = String(name || "").trim().split(/\s+/).filter((w) => !/^(jr\.?|sr\.?|ii|iii|iv)$/i.test(w));
    return parts[parts.length - 1] || String(name || "");
  }
  function initials(name) {
    return String(name || "").trim().split(/\s+/).map((w) => w[0] || "").join("").slice(0, 2).toUpperCase();
  }
  const faceOf = (sim, i) => {
    const url = (sim.faces || {})[String(i)];
    return url ? (typeof facePreview === "function" ? facePreview(url, 96) : url) : "";
  };

  // ---- the fight, read -----------------------------------------------------------------------------------------
  /* EVERY FIVE SECONDS OF THE FIGHT, AS IT STOOD (the engine records every change of spot, so this is exact): where
     the fight is and who is on top, and both men's lines so far — every count off the rows themselves, and the
     control as each round's own (the replay's by_round): the mat's as it came, step by step, the clinch's (banked by
     whoever pressed, which the rows do not name) spread over that round's clinch steps. A frame a step, from each
     round's first second to its last (a finish's step the fight's last). */
  function framesOf(game) {
    const rows = game.plays || [];
    const byT = new Map();
    rows.forEach((r, j) => {
      const k = Math.round(r[T] * 10);
      if (!byT.has(k)) byT.set(k, []);
      byT.get(k).push(j);
    });
    const frames = [];
    const cum = [new Array(11).fill(0), new Array(11).fill(0)];
    const snap = () => [cum[0].slice(), cum[1].slice()];
    let done = [0, 0];
    const last = Math.max(1, Number(game.round) || 1);
    for (let rnd = 1; rnd <= last; rnd++) {
      const t0 = (rnd - 1) * ROUND_S;
      let pos = DIST, top = -1, over = false, clinch = 0;
      const ground = [0, 0];
      const from = frames.length;
      frames.push({ t: t0, rnd, pos, top, s: snap(), g: [0, 0], c: 0 });
      for (let k = 0; k < TICKS && !over; k++) {
        const tk = t0 + TICK * (k + 1);
        let ko = false;
        (byT.get(Math.round(tk * 10)) || []).forEach((j) => {
          const r = rows[j], o = r[SIDE];
          if (r[RND] !== rnd) return;
          if (r[KIND] === STRIKES) {
            cum[o][SIG] += r[A] + r[B] + r[C]; cum[o][SIG_A] += r[D];
            cum[o][HEAD] += r[A]; cum[o][BODY] += r[B]; cum[o][LEG] += r[C];
          } else if (r[KIND] === KD) {
            cum[o][KDN] += 1;
          } else if (r[KIND] === TD) {
            cum[o][TDA] += 1;
            if (r[A] === 1) { cum[o][TDL] += 1; pos = GROUND; top = o; }
          } else if (r[KIND] === SUB) {
            cum[o][SUBA] += 1;
          } else if (r[KIND] === POS) {
            pos = r[A]; top = r[A] === GROUND ? r[B] : -1;
          } else if (r[KIND] === SWEEP) {
            cum[o][REV] += 1; top = o;
          } else if (r[KIND] === FINISH) {
            over = true;
            if (r[A] === KO) ko = true;
          }
        });
        // a knockout ends the step before its control is counted; a submission after it
        if (!ko) {
          if (pos === GROUND && top >= 0) ground[top] += TICK;
          else if (pos === CLINCH) clinch += 1;
        }
        frames.push({ t: tk, rnd, pos, top, s: snap(), g: ground.slice(), c: clinch });
      }
      const exact = (((game.by_round || [])[rnd - 1]) || [[], []]).map((x) => Number((x || [])[CTRL]) || 0);
      const rest = [0, 1].map((i) => Math.max(0, exact[i] - ground[i]));
      for (let f = from; f < frames.length; f++) {
        const fr = frames[f];
        [0, 1].forEach((i) => { fr.s[i][CTRL] = done[i] + fr.g[i] + (clinch ? (rest[i] * fr.c) / clinch : 0); });
      }
      done = [0, 1].map((i) => done[i] + Math.max(exact[i], ground[i]));
      [0, 1].forEach((i) => { cum[i][CTRL] = done[i]; });
    }
    return frames;
  }
  /* The frame at fight second `t`: the newest at or before it (a round's first frame after the last one's). */
  function frameAt(st, t) {
    const fs = st.frames;
    let lo = 0, hi = fs.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (fs[mid].t <= t + 1e-6) lo = mid; else hi = mid - 1;
    }
    return lo;
  }
  /* The newest row at or before fight second `t`. */
  function rowAt(st, t) {
    const rows = st.game.plays;
    let lo = -1, hi = rows.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (rows[mid][T] <= t + 1e-6) lo = mid; else hi = mid - 1;
    }
    return lo;
  }
  /* When the spot the fight is in began (a clinch on the fence stays where it started). */
  function spellStart(st, fi) {
    const fs = st.frames, f = fs[fi];
    let k = fi;
    while (k > 0 && fs[k - 1].pos === f.pos && fs[k - 1].rnd === f.rnd) k--;
    return fs[k].t;
  }
  const roundOf = (t) => Math.floor(Math.max(0, t - 1e-6) / ROUND_S) + 1;

  // ---- the words -------------------------------------------------------------------------------------------------
  const holdName = (sim, h) => (sim.holds || [])[h] || "submission";
  const koWord = (sim, k) => String((sim.ko_words || [])[k] || "strikes").toLowerCase();
  const stamp = (r) => `R${r[RND]} ${mmss(r[T] - (r[RND] - 1) * ROUND_S)}`;
  function where(r) {
    const bits = [[r[A], "to the head"], [r[B], "to the body"], [r[C], "to the legs"]].filter(([n]) => n > 0)
      .map(([n, w]) => `${n} ${w}`);
    return bits.join(", ");
  }
  function cardsLine(game, w) {
    const cards = game.cards || [];
    if (!cards.length) return "";
    const side = w >= 0 ? w : 0;
    return cards.map((c) => `${c[side]}–${c[1 - side]}`).join(", ");
  }
  /* What a row says in the play by play: {tag, tone, text}, or null for a row the feed leaves out (a step's missed
     strikes, a round's start). */
  function words(st, r) {
    const sim = st.sim, names = [sim.a, sim.b];
    const o = r[SIDE], me = names[o] || "", them = names[1 - o] || "";
    const k = r[KIND];
    if (k === STRIKES) {
      const n = r[A] + r[B] + r[C];
      if (!n) return null;
      const gnp = r[A] && !r[C] && st.frames[frameAt(st, r[T])].pos === GROUND;
      return { tag: gnp ? "GROUND" : "STRIKES", tone: n >= 3 || r[A] >= 2 ? "hot" : "",
        text: `${me} lands ${n}${gnp ? " from the top" : ""}: ${where(r)}` };
    }
    if (k === KD) return { tag: "KNOCKDOWN", tone: "big", text: `${me} drops ${them}` };
    if (k === TD) {
      return r[A] === 1 ? { tag: "TAKEDOWN", tone: "good", text: `${me} takes ${them} down` }
        : { tag: "STUFFED", tone: "", text: `${them} stuffs ${me}’s takedown` };
    }
    if (k === SUB) {
      return { tag: "SUBMISSION", tone: r[B] ? "big" : "hot",
        text: `${me} goes for a ${holdName(sim, r[A]).toLowerCase()}${r[B] ? "" : ` — ${them} works free`}` };
    }
    if (k === POS) {
      if (r[A] === CLINCH) return { tag: "CLINCH", tone: "", text: "They tie up against the fence" };
      if (r[A] === GROUND) return { tag: "GROUND", tone: "good", text: `${me} follows him to the mat` };
      return { tag: "STAND", tone: "", text: "Back to the feet, apart" };
    }
    if (k === SWEEP) return { tag: "REVERSAL", tone: "good", text: `${me} sweeps and takes the top` };
    if (k === END) {
      const fr = st.frames[frameAt(st, r[T])];
      return { tag: "BELL", tone: "dim",
        text: `End of round ${r[RND]} · significant strikes ${lastName(sim.a)} ${fr.s[0][SIG]}, ${lastName(sim.b)} ${fr.s[1][SIG]}` };
    }
    if (k === FINISH) {
      const at = `${mmss(r[C])} of round ${r[RND]}`;
      if (r[A] === KO) return { tag: "FINISH", tone: "big", text: `${me} wins by KO/TKO (${koWord(sim, r[B])}) at ${at}` };
      if (r[A] === SUBM) return { tag: "FINISH", tone: "big", text: `${me} wins by submission (${holdName(sim, r[B]).toLowerCase()}) at ${at}` };
      if (r[A] === DRAW) return { tag: "DRAW", tone: "big", text: `A draw on the cards (${cardsLine(st.game, -1)})` };
      const how = r[A] === DEC_U ? "unanimous" : r[A] === DEC_S ? "split" : "majority";
      return { tag: "DECISION", tone: "big", text: `${me} wins by ${how} decision (${cardsLine(st.game, o)})` };
    }
    return null;
  }

  // ---- the banners -----------------------------------------------------------------------------------------------
  /* What a row says on the banner, if anything: the finish (and the cards read), a knockdown, a landed takedown, a
     submission attempt, a reversal, a round's end. */
  function bannerFor(st, j) {
    const rows = st.game.plays, r = rows[j];
    if (!r) return null;
    const sim = st.sim, names = [sim.a, sim.b], o = r[SIDE], k = r[KIND];
    const me = lastName(names[o] || ""), them = lastName(names[1 - o] || "");
    if (k === FINISH) {
      const at = `${mmss(r[C])} of round ${r[RND]}`;
      if (r[A] === KO) {
        return { side: o, big: true, face: o, title: r[B] === 6 ? "TKO — GROUND AND POUND" : "KNOCKOUT",
          sub: `${me} wins by KO/TKO (${koWord(sim, r[B])}) at ${at}` };
      }
      if (r[A] === SUBM) return { side: o, big: true, face: o, title: "SUBMISSION", sub: `${me} taps ${them} with a ${holdName(sim, r[B]).toLowerCase()} at ${at}` };
      if (r[A] === DRAW) return { side: -1, big: true, title: "A DRAW", sub: `The judges: ${cardsLine(st.game, -1)}` };
      const how = r[A] === DEC_U ? "UNANIMOUS" : r[A] === DEC_S ? "SPLIT" : "MAJORITY";
      return { side: o, big: true, face: o, title: `${me.toUpperCase()} BY ${how} DECISION`, sub: `The judges: ${cardsLine(st.game, o)}` };
    }
    if (k === KD) return { side: o, big: true, face: o, title: "KNOCKDOWN", sub: `${me} drops ${them} · ${stamp(r)}` };
    if (k === TD && r[A] === 1) return { side: o, small: true, title: "TAKEDOWN", sub: `${me} takes ${them} down · ${stamp(r)}` };
    if (k === SUB && !r[B]) return { side: o, small: true, title: "SUBMISSION ATTEMPT", sub: `${me} goes for a ${holdName(sim, r[A]).toLowerCase()}` };
    if (k === SWEEP) return { side: o, small: true, title: "REVERSAL", sub: `${me} sweeps ${them} and takes the top` };
    if (k === END && j < rows.length - 1 && rows[j + 1][KIND] !== FINISH) {
      return { side: -1, small: true, title: `END OF ROUND ${r[RND]}`, sub: `Significant strikes: ${lastName(sim.a)} ${r[SR]}, ${lastName(sim.b)} ${r[SB]}` };
    }
    return null;
  }
  function showBanner(st, bn) {
    const el = st.el.querySelector("#sft-banner");
    if (!el) return;
    st.banTok = (st.banTok || 0) + 1;
    if (!bn) { el.className = "sg-banner"; el.innerHTML = ""; return; }
    const tok = st.banTok;
    if (!st.playing) setTimeout(() => { if (st.banTok === tok && !st.playing) showBanner(st, null); }, bn.big ? 2600 : 1700);
    const sim = st.sim, side = bn.side;
    const url = bn.face != null ? faceOf(sim, bn.face) : "";
    // a photo that does not come leaves the man's initials (visuals.js IMG_ERR)
    const face = url ? `<span class="sg-face sft-fface">${esc(initials([sim.a, sim.b][bn.face]))}<img src="${esc(url)}" alt=""
      loading="eager" decoding="async" data-onerr="remove"></span>` : "";
    el.style.setProperty("--sg-c", side >= 0 ? CORNER[side] : "#888");
    el.className = `sg-banner on${bn.big ? " big" : ""}${bn.small ? " small" : ""}`;
    el.innerHTML = `<div class="sg-ban-in">${side >= 0 ? `<span class="sg-ban-team"><b>${esc(lastName([sim.a, sim.b][side]).toUpperCase())}</b></span>` : ""}
      ${face}<div class="sg-ban-words"><strong>${esc(bn.title)}</strong><small>${esc(bn.sub || "")}</small></div></div>`;
  }

  // ---- the state of one viewer -----------------------------------------------------------------------------------
  function stateFor(sim, kind, file) {
    const game = sim.replays[kind] || sim.replays.typical;
    const plays = game.plays || [];
    const end = plays.length ? plays[plays.length - 1][T] : ROUND_S * (sim.rounds || 3);
    return { sim, kind, game, file, frames: framesOf(game), i: -1, t: 0, end, playing: false, speed: 1, hold: 0,
      lastPaint: 0, lastI: -2, visible: true, uid: ++UID, cur: null, statTab: "tot", lastFrame: -1 };
  }

  // ---- the page --------------------------------------------------------------------------------------------------
  function mount(el, ctx, kit, head) {
    KIT = kit;
    const g = ctx.game || {};
    el.innerHTML = `${head || ""}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated fight…</div>`;
    Promise.all([kit.loadSim(kit.fileFor(g)), kit.skippedOf ? kit.skippedOf(g) : ""]).then(([doc, why]) => {
      if (!el.isConnected && !document.body.contains(el)) return;
      if (!doc || doc.error) {
        const usual = "This fight has not been simulated yet. The simulator fights every bout on the card 10,000 times, the soonest first, and again whenever its prices move; this page shows the fight as soon as its turn comes.";
        el.innerHTML = `${head || ""}<div class="card ${doc && doc.error === "locked" ? "ms-locked sg-locked" : "sg-wait"}">${
          doc && doc.error === "locked" ? kit.lockedHTML(g) : kit.notYet ? kit.notYet(why, usual) : usual}</div>`;
        return;
      }
      build(el, doc, head || "", kit.fileFor(g));
    });
  }

  /* THE OCTAGON, TO THE CARD'S OWN SCALE (js/visuals.js octagon(): a flat side to the reader, a 25-foot cage visibly
     tighter than an arena's 30): the canvas, the fence and its padding, the two corners' posts, the venue on the
     mat, and both men (their photos where we hold them), moved every frame. */
  function stageHTML(st) {
    const sim = st.sim, u = st.uid;
    const feet = Number(sim.cage_ft) === 25 ? 25 : 30;
    const R = feet === 25 ? 118 : 140, cx = 240, cy = 160;
    st.geo = { R, cx, cy };
    const ring = (k) => `M${Array.from({ length: 8 }, (_, i) => {
      const a = (Math.PI / 4) * i + Math.PI / 8;
      return `${(cx + R * k * Math.cos(a)).toFixed(1)} ${(cy + R * k * Math.sin(a)).toFixed(1)}`;
    }).join("L")}Z`;
    const post = (i, fill) => {
      const a = (Math.PI / 4) * i + Math.PI / 8;
      return `<circle cx="${(cx + R * 1.03 * Math.cos(a)).toFixed(1)}" cy="${(cy + R * 1.03 * Math.sin(a)).toFixed(1)}" r="${i === 0 || i === 4 ? 6 : 4}" fill="${fill}"/>`;
    };
    const man = (i) => {
      const url = faceOf(sim, i);
      return `<g id="sft-m${i}-${u}" class="sft-man"><ellipse rx="19" ry="7" cy="17" fill="rgba(0,0,0,.28)"/>
        <g class="sft-body"><circle r="18" fill="${CORNER[i]}" stroke="#fff" stroke-width="2.5"/>
          <text y="5" text-anchor="middle" font-size="13" font-weight="900" fill="#fff">${esc(initials([sim.a, sim.b][i]))}</text>${url
          ? `<image href="${esc(url)}" x="-15" y="-15" width="30" height="30" clip-path="url(#sft-c${i}-${u})" preserveAspectRatio="xMidYMid slice"
              data-onerr="remove"/>` : ""}</g>
        <g class="sft-name"><rect x="-38" y="22" width="76" height="15" rx="7.5" fill="rgba(10,14,18,.84)"/>
          <text y="33" text-anchor="middle" font-size="9.5" font-weight="800" fill="#fff" letter-spacing=".04em">${esc(lastName([sim.a, sim.b][i]).toUpperCase().slice(0, 14))}</text></g></g>`;
    };
    const rounds = Number(sim.rounds) || 3;
    return `<svg class="sft-oct" viewBox="0 0 480 320" role="img" aria-label="The octagon: where the fight is, and what lands">
      <defs><radialGradient id="sft-mat-${u}" cx="50%" cy="50%" r="55%"><stop offset="0" stop-color="#eef1f4"/><stop offset="1" stop-color="#c3cad2"/></radialGradient>
        <clipPath id="sft-c0-${u}"><circle r="15"/></clipPath><clipPath id="sft-c1-${u}"><circle r="15"/></clipPath></defs>
      <rect width="480" height="320" fill="#0b0f12"/>
      <path d="${ring(1.1)}" fill="#151a1f"/>
      <path d="${ring(1)}" fill="url(#sft-mat-${u})"/>
      <path d="${ring(0.985)}" fill="none" stroke="#11161b" stroke-width="7"/>
      <path d="${ring(1.035)}" fill="none" stroke="rgba(210,220,230,.38)" stroke-width="1.2" stroke-dasharray="2 3"/>
      ${Array.from({ length: 8 }, (_, i) => post(i, i === 4 ? CORNER[0] : i === 0 ? CORNER[1] : "#8792a0")).join("")}
      <circle cx="${cx}" cy="${cy}" r="${(R * 0.34).toFixed(1)}" fill="none" stroke="rgba(40,50,60,.12)" stroke-width="2"/>
      <text x="${cx}" y="${cy + 5}" text-anchor="middle" font-size="15" font-weight="900" fill="rgba(40,50,60,.16)" letter-spacing=".2em">QELLYS BOOK</text>
      <text x="${cx}" y="${(cy - R * 0.6).toFixed(1)}" text-anchor="middle" font-size="9" font-weight="800" fill="rgba(40,50,60,.42)" letter-spacing=".12em">${esc(String(sim.venue || "").toUpperCase().slice(0, 34))}</text>
      <text x="${cx}" y="${(cy + R * 0.68).toFixed(1)}" text-anchor="middle" font-size="8.5" font-weight="800" fill="rgba(40,50,60,.4)" letter-spacing=".12em">${feet}-FOOT CAGE · ${rounds} ROUNDS${sim.title ? " · TITLE" : ""}</text>
      <g id="sft-fx-${u}"></g>${man(0)}${man(1)}</svg>`;
  }

  /* OUR CALL ON THE TAB (7 December 2026): the typical fight's tab said "the median of all 10,000", where the list's
     card calls the same fight "Our call: Jones by KO/TKO, round 2"; the tab says that call now. The typical fight is
     the favourite winning his likeliest way (engine/simfight.kinds), nearest that way's middle. */
  function callSub(sim) {
    const g = ((sim && sim.replays) || {}).typical || {};
    if (g.winner == null) return "";
    if (g.method === DRAW) return "our call: a draw";
    const who = lastName([sim.a, sim.b][Number(g.winner) === 1 ? 1 : 0]);
    const how = g.method === KO ? "KO/TKO" : g.method === SUBM ? "submission" : "decision";
    return `our call: ${who} by ${how}${g.method === KO || g.method === SUBM ? `, round ${Number(g.round) || 1}` : ""}`;
  }

  /* THE FIGHT IN BRIEF (2026-12-02, as js/simgame.js recapOf): the fight shown in a sentence or two — who won, how and
     when (or the judges' cards), and the strikes, knockdowns, takedowns and control that told it, off the fight's own
     stat lines. Closed under the octagon until opened: it tells the ending. */
  const SMALL_N = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const nA = (n, one) => (n === 1 ? `a ${one}` : `${n >= 0 && n < 10 ? SMALL_N[n] : n} ${one}s`);
  const ROUND_WORDS = ["first", "second", "third", "fourth", "fifth"];
  function recapOf(sim, game) {
    if (!game || game.winner == null || !Array.isArray(game.lines)) return "";
    const names = [sim.a, sim.b], cards = game.cards || [];
    if (game.method === DRAW) {
      return `<p>${esc(names[0])} and ${esc(names[1])} fought to a draw${cards.length ? ` (${cards.map((c) => `${c[0]}–${c[1]}`).join(", ")})` : ""}.</p>`;
    }
    const w = Number(game.winner) === 1 ? 1 : 0, l = 1 - w, rnd = Number(game.round) || 1;
    const when = `${mmss(game.secs)} into the ${ROUND_WORDS[rnd - 1] || `${rnd}th`} round`;
    const how = game.method === KO ? `by knockout ${when}` : game.method === SUBM ? `by submission ${when}`
      : `by ${game.method === DEC_U ? "unanimous" : game.method === DEC_S ? "split" : "majority"} decision${
        cards.length ? ` (${cards.map((c) => `${c[w]}–${c[l]}`).join(", ")})` : ""}`;
    const out = [`${esc(names[w])} beat ${esc(names[l])} ${how}.`];
    const sw = game.lines[w] || [], sl = game.lines[l] || [], nw = esc(lastName(names[w])), nl = esc(lastName(names[l]));
    if (sw.length && sl.length) {
      const bits = [`${nw} landed ${sw[SIG]} significant strikes to ${nl}’s ${sl[SIG]}${sw[KDN] ? `, with ${nA(sw[KDN], "knockdown")}` : ""}`];
      [[w, sw, nw], [l, sl, nl]].forEach(([, s, n]) => {
        if (s[TDA] > 0 && s[TDL] > 0) bits.push(`${n} landed ${s[TDL]} of ${s[TDA]} takedown${s[TDA] === 1 ? "" : "s"}${s[CTRL] >= 60 ? ` and held ${mmss(s[CTRL])} of control` : ""}`);
      });
      out.push(`${bits.join("; ")}.`);
    }
    return `<p>${out.join(" ")}</p>`;
  }
  const recapBlock = (sim, game) => {
    const r = recapOf(sim, game);
    return r ? `<details class="sg-recap"><summary>The fight in brief <small>tells how it ends</small></summary>${r}</details>` : "";
  };
  function build(el, sim, head, file) {
    const prev = ACTIVE && ACTIVE.sim && ACTIVE.sim.key === sim.key && ACTIVE.sim.a === sim.a ? ACTIVE : null;
    // a link naming a kind opens on it, even over the same game left playing another (js/simgame.js START_KIND)
    const want = KIT && KIT.startKind ? KIT.startKind(sim) : "typical";
    const st = prev && (!(KIT && KIT.urlKind && KIT.urlKind()) || prev.kind === want) ? Object.assign(prev, { el })
      : stateFor(sim, want, file);
    st.el = el;
    ACTIVE = st;
    const kinds = KINDS.filter(([k]) => sim.replays[k]);
    const fav = sim.p_a_win >= sim.p_b_win ? sim.a : sim.b, dog = fav === sim.a ? sim.b : sim.a;
    const kindSub = { typical: callSub(sim) || `the median of all ${Number(sim.trials || 10000).toLocaleString()}`,
      upset: `${lastName(dog)} wins`,
      knockout: "it ends by KO/TKO", submission: "it ends by submission", decision: "it goes to the cards",
      war: "a split decision or a slugfest", early: "a first-round finish" };
    const title = (k) => (KINDS.find(([x]) => x === k) || [, ""])[1];
    const n = Number(sim.trials || 10000).toLocaleString();
    el.innerHTML = `${head}
      <div class="sg sft" style="--sg-a:${CORNER[0]};--sg-h:${CORNER[1]}">
        <div class="sg-top">
          <div class="sg-brand"><span class="sg-dot"></span><b>${st.kind === "typical" ? "THE TYPICAL FIGHT" : esc(title(st.kind)).toUpperCase()}</b>
            <small>${st.kind === "typical" ? "OUR CALL, FROM" : "ONE OF"} ${n} SIMS</small></div>
          <div class="sg-board" id="sft-board"></div>
          <div class="sg-kinds" role="tablist" aria-label="Which simulated fight">${kinds.map(([k, t]) => `<button type="button" role="tab"
            class="sg-kind${k === st.kind ? " on" : ""}" data-sft-kind="${k}" aria-selected="${k === st.kind}">${esc(t)}<small>${esc(kindSub[k] || "")}${
              k !== "typical" ? ` · ${pct(sim.replays[k].share)}` : ""}</small></button>`).join("")}</div>
        </div>
        <div class="sft-main">
          <div class="sft-left">
            <div class="sft-stagewrap"><div class="sft-stage" id="sft-stage">${stageHTML(st)}</div>
              <div class="sg-banner" id="sft-banner" aria-live="polite"></div>
              <button type="button" class="sg-start" id="sft-start"><span>▶</span>Watch the ${st.kind === "typical" ? "typical" : esc(title(st.kind).replace(/^the\s+/i, "")).toLowerCase()} fight</button></div>
            <div class="sg-controls">
              <button type="button" class="sg-btn" data-sft="back" title="Previous exchange" aria-label="Previous exchange">⏮</button>
              <button type="button" class="sg-btn sg-play" data-sft="play" title="Play or pause" aria-label="Play">▶</button>
              <button type="button" class="sg-btn" data-sft="next" title="Next exchange" aria-label="Next exchange">⏭</button>
              <button type="button" class="sg-btn sg-wide" data-sft="big" title="Jump to the next big moment">Next big moment</button>
              <button type="button" class="sg-btn sg-wide" data-sft="round" title="Jump to the next round">Next round</button>
              <input type="range" class="sg-scrub" id="sft-scrub" min="0" max="${Math.ceil(st.end)}" value="${Math.round(st.t)}" aria-label="The fight clock">
              <button type="button" class="sg-btn sg-wide" data-sft="speed" title="Speed">${st.speed}×</button>
              <button type="button" class="sg-btn sg-wide" data-sft="final" title="Skip to the end">End</button>
            </div>
            <div class="sft-now" id="sft-now"></div>
            <div class="sg-wp" id="sft-wp"></div>
          </div>
          <aside class="sg-box sft-sofar" id="sft-sofar" aria-label="The fight so far"></aside>
        </div>
        ${recapBlock(sim, st.game)}
        <section class="sg-panel sft-stats" id="sft-stats" aria-label="Fight stats"></section>
        <div class="sg-grid"><section class="sg-panel" id="sft-cards"></section>
          <section class="sg-panel"><h4>Play by play <small>newest first; tap one to see it</small></h4><ul class="sg-list sft-feed" id="sft-feed"></ul></section></div>
        <div class="sg-more" id="sft-more">${statsHTML(st)}</div>
        <p class="sg-foot">A simulation, not a pick: each man wins as often as tonight's prices say (the books' margin taken
          out; our model's chance where the card has no price), and by knockout, submission or decision as often as our
          method model says for these two; every five seconds of every round the sim decides where the fight is and what
          each man lands, from his own numbers — strikes landed and absorbed a minute, his defence, his takedowns and his
          takedown defence, his control and his submission attempts, his power and his chin, his late-round fade — in
          this card's cage. Three judges score every round. The counts below sit beside our picks, never in place of them.
          ${sim.built_at ? `Fought ${esc(String(sim.built_at).replace("T", " ").slice(0, 16))}.` : ""}</p>
      </div>`;
    st.svg = el.querySelector(".sft-oct");
    st.man = [0, 1].map((i) => {
      const g = el.querySelector(`#sft-m${i}-${st.uid}`);
      return { g, body: g ? g.querySelector(".sft-body") : null };
    });
    st.fx = el.querySelector(`#sft-fx-${st.uid}`);
    st.cur = null;
    wire(st);
    paint(st, true);
    holdPage(st);
    if (st.playing) loop(st);
  }

  function wire(st) {
    const el = st.el;
    el.querySelectorAll("[data-sft-kind]").forEach((b) => b.addEventListener("click", () => {
      const k = b.getAttribute("data-sft-kind");
      if (!k || k === st.kind) return;
      const fresh = stateFor(st.sim, k, st.file);
      fresh.speed = st.speed;
      ACTIVE = fresh;
      st.playing = false;
      fresh.playing = true;
      build(el, st.sim, el.querySelector(".section-title") ? el.querySelector(".section-title").outerHTML : "", st.file);
    }));
    const start = el.querySelector("#sft-start");
    if (start) start.addEventListener("click", () => play(st));
    el.querySelectorAll("[data-sft]").forEach((b) => b.addEventListener("click", () => {
      const what = b.getAttribute("data-sft");
      if (what === "play") return st.playing ? pause(st) : play(st);
      if (what === "back") return stepTo(st, prevShown(st));
      if (what === "next") return stepTo(st, nextShown(st, (r) => !!words(st, r)));
      if (what === "big") return stepTo(st, nextShown(st, (r) => [KD, TD, SUB, SWEEP, FINISH].includes(r[KIND]) && (r[KIND] !== TD || r[A] === 1)));
      if (what === "round") return stepTo(st, nextShown(st, (r) => r[KIND] === END || r[KIND] === FINISH));
      if (what === "final") return stepTo(st, st.game.plays.length - 1);
      if (what === "speed") {
        st.speed = SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length];
        b.textContent = `${st.speed}×`;
      }
      return null;
    }));
    const scrub = el.querySelector("#sft-scrub");
    if (scrub) scrub.addEventListener("input", () => {
      pause(st);
      st.t = Number(scrub.value) || 0;
      st.i = rowAt(st, st.t);
      paint(st, true);
    });
    const tabs = el.querySelector("#sft-stats");
    if (tabs) tabs.addEventListener("click", (e) => {
      const b = e.target.closest && e.target.closest("[data-sft-tab]");
      if (!b) return;
      st.statTab = b.getAttribute("data-sft-tab");
      renderStats(st, st.frames[frameAt(st, st.t)]);
    });
    const feed = el.querySelector("#sft-feed");
    if (feed) feed.addEventListener("click", (e) => {
      const b = e.target.closest && e.target.closest("[data-sft-j]");
      if (b) stepTo(st, Number(b.getAttribute("data-sft-j")) || 0);
    });
    // only while it can be seen: a viewer scrolled away rests
    if (typeof IntersectionObserver === "function") {
      const io = new IntersectionObserver((ents) => { st.visible = ents.some((x) => x.isIntersecting); if (st.visible && st.playing) loop(st); });
      io.observe(el);
    }
  }
  function nextShown(st, pred) {
    const rows = st.game.plays;
    for (let j = st.i + 1; j < rows.length; j++) if (pred(rows[j])) return j;
    return rows.length - 1;
  }
  function prevShown(st) {
    const rows = st.game.plays;
    for (let j = st.i - 1; j >= 0; j--) if (words(st, rows[j])) return j;
    return 0;
  }
  function stepTo(st, j) {
    pause(st);
    st.i = clamp(j, 0, st.game.plays.length - 1);
    st.t = st.game.plays[st.i][T];
    st.hold = 0;
    const s = st.el.querySelector("#sft-start"); if (s) s.hidden = true;
    showBanner(st, bannerFor(st, st.i));
    paint(st, true);
  }
  function play(st) {
    if (st.i >= st.game.plays.length - 1) { st.i = -1; st.t = 0; }
    st.playing = true;
    const s = st.el.querySelector("#sft-start"); if (s) s.hidden = true;
    renderControls(st);
    loop(st);
  }
  function pause(st) { st.playing = false; renderControls(st); }
  function renderControls(st) {
    const b = st.el.querySelector('[data-sft="play"]');
    if (b) { b.textContent = st.playing ? "❚❚" : "▶"; b.setAttribute("aria-label", st.playing ? "Pause" : "Play"); }
    const s = st.el.querySelector("#sft-start");
    if (s && !st.playing && st.i >= st.game.plays.length - 1) { s.hidden = false; s.innerHTML = "<span>↻</span>Watch it again"; }
  }

  /* THE CLOCK RUNS. Each frame moves the fight on RATE[speed] seconds a second; a knockdown and the finish hold the
     fight on their banner, a takedown, a submission attempt, a reversal and a round's end a little less; the men
     move every frame, the panels when a new exchange is passed. */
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
          paint(st, false, dt);
        } else {
          const rows = st.game.plays;
          st.t += (dt / 1000) * RATE[st.speed] * (reduced() ? 2 : 1);
          let moved = false;
          while (st.i < rows.length - 1 && rows[st.i + 1][T] <= st.t) {
            st.i += 1; moved = true;
            const bn = bannerFor(st, st.i);
            if (bn) {
              showBanner(st, bn);
              st.hold = bn.big ? 2600 : 1100;
              st.t = rows[st.i][T];
              break;
            }
          }
          if (st.i >= rows.length - 1 && st.t >= st.end) {
            st.t = st.end;
            st.playing = false;
            paint(st, true);
            renderControls(st);
            return;
          }
          paint(st, moved, dt);
        }
      }
      if (st.playing) RAF = requestAnimationFrame(tick);
    };
    RAF = requestAnimationFrame(tick);
  }

  // ---- what changes as the fight goes ----------------------------------------------------------------------------
  /* THE PAGE KEEPS ITS SHAPE WHILE THE GAME PLAYS (js/simgame.js holdShape, 7 December 2026: Ethan, "the sim
     pages are very glitch trying too scroll"): the parts that grow as it is played are drawn at a few points of it
     and held as tall as the tallest from the first play, so nothing under them slides under the reader. */
  const HOLD = ["#sft-board", ".sft-stagewrap", "#sft-now", "#sft-wp", "#sft-sofar", "#sft-stats", "#sft-cards", "#sft-feed"];
  function holdPage(st) {
    if (!KIT || typeof KIT.holdShape !== "function" || !st || !st.el) return;
    const keep = { i: st.i, t: st.t };
    KIT.holdShape(st.el, HOLD, (f) => {
      if (f == null) Object.assign(st, keep);
      else { st.t = f * st.end; st.i = rowAt(st, st.t); }
      paint(st, true);
    });
  }
  function paint(st, full, dt) {
    const fi = frameAt(st, st.t), fr = st.frames[fi];
    const now = performance.now();
    renderStage(st, fi, fr, full ? 1000 : dt || 16);
    renderBoard(st, fr);
    const scrub = st.el.querySelector("#sft-scrub");
    if (scrub) scrub.value = String(Math.round(st.t));
    const heavy = full || st.i !== st.lastI || fi !== st.lastFrame || now - st.lastPaint >= 1000;
    if (!heavy) return;
    st.lastI = st.i;
    st.lastFrame = fi;
    st.lastPaint = now;
    renderNow(st);
    renderSoFar(st, fr);
    renderWP(st);
    renderStats(st, fr);
    renderCards(st);
    renderFeed(st);
    renderControls(st);
    if (KIT && typeof KIT.holdTall === "function") KIT.holdTall(st.el, HOLD, () => holdPage(st));
  }

  /* The scoreboard: each man, his photo and his significant strikes landed; the round and its clock, and where the
     fight is; at the end, how it ended. */
  function renderBoard(st, fr) {
    const board = st.el.querySelector("#sft-board");
    if (!board) return;
    const sim = st.sim, rows = st.game.plays;
    const over = st.i >= rows.length - 1 && st.t >= st.end - 1e-6;
    const rnd = Math.min(Number(sim.rounds) || 3, roundOf(st.t));
    const left = ROUND_S - (st.t - (rnd - 1) * ROUND_S);
    const spot = fr.pos === GROUND && fr.top >= 0 ? `ON THE MAT · ${lastName([sim.a, sim.b][fr.top]).toUpperCase()} ON TOP`
      : fr.pos === CLINCH ? "IN THE CLINCH" : "AT DISTANCE";
    const g = st.game;
    const how = g.method === KO ? `KO/TKO · R${g.round} ${mmss(g.secs)}` : g.method === SUBM ? `SUBMISSION · R${g.round} ${mmss(g.secs)}`
      : g.method === DRAW ? "A DRAW" : `${g.method === DEC_U ? "UNANIMOUS" : g.method === DEC_S ? "SPLIT" : "MAJORITY"} DECISION`;
    const clock = over ? "FINAL" : st.i < 0 && st.t <= 0 ? `R1 · 5:00` : `R${rnd} · ${mmss(left)}`;
    const side = (i) => {
      const url = faceOf(sim, i);
      const face = `<span class="sft-bface">${esc(initials([sim.a, sim.b][i]))}${url
        ? `<img src="${esc(url)}" alt="" loading="lazy" decoding="async" data-onerr="remove">` : ""}</span>`;
      const won = over && g.winner === i;
      const label = `<span><b>${esc(lastName([sim.a, sim.b][i]).toUpperCase())}</b><small>${won ? "WINNER" : "SIG. STR."}</small></span>`;
      return `<div class="sg-team ${i ? "h" : "a"}${won ? " sft-won" : ""}" style="--c:${CORNER[i]}">${i ? `<em>${fr.s[i][SIG]}</em>${label}${face}` : `${face}${label}<em>${fr.s[i][SIG]}</em>`}</div>`;
    };
    board.innerHTML = `${side(0)}<div class="sg-clockbox"><b>${esc(clock)}</b><small>${esc(over ? how : st.i < 0 ? "BEFORE THE BELL" : spot)}</small></div>${side(1)}`;
  }

  /* Where the men are: apart and circling at range, tied up on the fence in the clinch (where the clinch began), on
     the mat with the top man over the other; eased toward where they belong every frame. Every strike landed in the
     last few seconds flashes on the man it hit (the head high, the body middle, the legs low), a knockdown bursts,
     a submission attempt rings them. */
  function renderStage(st, fi, fr, dt) {
    if (!st.man || !st.geo) return;
    const { R, cx, cy } = st.geo, t = st.t;
    const hash = (x) => { const s = Math.sin(x * 12.9898 + 78.233) * 43758.5453; return s - Math.floor(s); };
    let want;
    if (fr.pos === CLINCH || (fr.pos === GROUND && fr.top >= 0)) {
      const t0 = spellStart(st, fi), phi = hash(t0) * Math.PI * 2;
      const far = fr.pos === CLINCH ? 0.66 : 0.4;
      const px = cx + R * far * Math.cos(phi), py = cy + R * far * Math.sin(phi);
      if (fr.pos === CLINCH) {
        const tx = -Math.sin(phi) * 14, ty = Math.cos(phi) * 14;
        want = [[px - tx, py - ty], [px + tx, py + ty]];
      } else {
        const topP = [px + 7, py - 11], botP = [px - 3, py + 5];
        want = fr.top === 0 ? [topP, botP] : [botP, topP];
      }
    } else {
      const th = 0.6 + t * 0.0045 + 0.25 * Math.sin(t * 0.013);
      const c = [cx + 26 * Math.sin(t * 0.011), cy + 14 * Math.cos(t * 0.009)];
      const h = 34 + 7 * Math.sin(t * 0.07);
      want = [[c[0] - h * Math.cos(th), c[1] - h * Math.sin(th)], [c[0] + h * Math.cos(th), c[1] + h * Math.sin(th)]];
    }
    if (!st.cur) st.cur = want.map((p) => p.slice());
    const k = reduced() ? 1 : clamp((dt || 16) / 1000 * 5, 0, 1);
    [0, 1].forEach((i) => {
      st.cur[i][0] += (want[i][0] - st.cur[i][0]) * k;
      st.cur[i][1] += (want[i][1] - st.cur[i][1]) * k;
      const m = st.man[i];
      if (!m.g) return;
      m.g.setAttribute("transform", `translate(${st.cur[i][0].toFixed(1)} ${st.cur[i][1].toFixed(1)})`);
      const down = fr.pos === GROUND && fr.top >= 0 && fr.top !== i;
      if (m.body) m.body.setAttribute("transform", down ? "scale(1.12 0.74)" : "");
    });
    // the man on top drawn over the man under him
    if (st.svg && fr.pos === GROUND && fr.top >= 0) {
      const topG = st.man[fr.top].g;
      if (topG && topG.nextSibling !== null) st.svg.appendChild(topG);
    }
    if (!st.fx) return;
    const rows = st.game.plays;
    let out = "";
    for (let j = Math.min(st.i, rows.length - 1); j >= 0 && rows[j][T] > t - FLASH_S; j--) {
      const r = rows[j], age = clamp(t - r[T], 0, FLASH_S), o = 1 - age / FLASH_S, grow = reduced() ? 0 : age;
      const tgt = st.cur[1 - r[SIDE]] || st.cur[0], me = st.cur[r[SIDE]] || st.cur[0];
      if (r[KIND] === STRIKES) {
        [[r[A], -10, 0], [r[B], 2, 1], [r[C], 15, 2]].forEach(([n, dy, w]) => {
          if (n > 0) {
            out += `<circle cx="${(tgt[0] + (w - 1) * 4).toFixed(1)}" cy="${(tgt[1] + dy).toFixed(1)}" r="${(4 + 2.2 * n + grow * 3).toFixed(1)}"
              fill="${HIT[w]}" fill-opacity="${(0.85 * o).toFixed(2)}" stroke="#111" stroke-opacity="${(0.5 * o).toFixed(2)}"/>`;
          }
        });
      } else if (r[KIND] === KD) {
        const sz = 16 + grow * 10;
        const star = Array.from({ length: 16 }, (_, q) => {
          const a = (Math.PI / 8) * q, rr = q % 2 ? sz * 0.45 : sz;
          return `${(tgt[0] + rr * Math.cos(a)).toFixed(1)} ${(tgt[1] - 6 + rr * Math.sin(a)).toFixed(1)}`;
        }).join("L");
        out += `<path d="M${star}Z" fill="#fff6d5" fill-opacity="${o.toFixed(2)}" stroke="#ffb000" stroke-width="2" stroke-opacity="${o.toFixed(2)}"/>`;
      } else if (r[KIND] === SUB) {
        out += `<circle cx="${((tgt[0] + me[0]) / 2).toFixed(1)}" cy="${((tgt[1] + me[1]) / 2).toFixed(1)}" r="${(30 + grow * 5).toFixed(1)}" fill="none"
          stroke="#b57bff" stroke-width="3" stroke-opacity="${o.toFixed(2)}"/>`;
      } else if (r[KIND] === TD && r[A] === 1) {
        out += `<circle cx="${me[0].toFixed(1)}" cy="${me[1].toFixed(1)}" r="${(24 + grow * 6).toFixed(1)}" fill="none" stroke="#4ade80"
          stroke-width="3" stroke-opacity="${o.toFixed(2)}"/>`;
      }
    }
    st.fx.innerHTML = out;
  }

  /* The newest exchange in words, under the controls. */
  function renderNow(st) {
    const el = st.el.querySelector("#sft-now");
    if (!el) return;
    const rows = st.game.plays;
    for (let j = Math.min(st.i, rows.length - 1); j >= 0; j--) {
      const w = words(st, rows[j]);
      if (w) {
        const o = rows[j][SIDE];
        el.innerHTML = `<span class="sft-tag" style="--c:${o >= 0 && rows[j][KIND] !== POS ? CORNER[o] : "#5b6672"}">${esc(w.tag)}</span>
          <span class="sft-stamp">${esc(stamp(rows[j]))}</span><b>${esc(w.text)}</b>`;
        return;
      }
    }
    el.innerHTML = "";
  }

  /* THE FIGHT SO FAR, as a broadcast puts it beside the cage: each man's numbers this far, side by side. */
  function renderSoFar(st, fr) {
    const el = st.el.querySelector("#sft-sofar");
    if (!el) return;
    const sim = st.sim, s = fr.s;
    const row = (label, f) => `<li><b class="sft-l">${f(0)}</b><span>${esc(label)}</span><b class="sft-r">${f(1)}</b></li>`;
    const of = (i, l, a) => `${s[i][l]} <small>of ${s[i][a]}</small>`;
    el.innerHTML = `<h4 class="sft-sofar-h"><span style="--c:${CORNER[0]}">${esc(lastName(sim.a))}</span><small>the fight so far</small>
        <span style="--c:${CORNER[1]}">${esc(lastName(sim.b))}</span></h4>
      <ul class="sft-cmp">${[
        row("Significant strikes", (i) => of(i, SIG, SIG_A)),
        row("Head", (i) => s[i][HEAD]), row("Body", (i) => s[i][BODY]), row("Legs", (i) => s[i][LEG]),
        row("Knockdowns", (i) => s[i][KDN]),
        row("Takedowns", (i) => of(i, TDL, TDA)),
        row("Submission attempts", (i) => s[i][SUBA]),
        row("Reversals", (i) => s[i][REV]),
        row("Control", (i) => mmss(s[i][CTRL])),
      ].join("")}</ul>`;
  }

  /* The red corner's chance through the fight: a dot at every exchange the engine marked (engine/simfight.replay
     `wp`), a tick at each bell. */
  function renderWP(st) {
    const el = st.el.querySelector("#sft-wp");
    if (!el) return;
    const sim = st.sim, wp = st.game.wp || [];
    if (!wp.length) { el.innerHTML = ""; return; }
    const endT = ROUND_S * (Number(sim.rounds) || 3), W = 600, H = 110;
    const pts = wp.filter((p) => p[0] <= st.t + 0.01);
    const cur = pts.length ? pts[pts.length - 1][1] / 1000 : Number(sim.p_a_win) || 0.5;
    const x = (t) => (clamp(t / endT, 0, 1) * W).toFixed(1), y = (w) => ((1 - w / 1000) * H).toFixed(1);
    const line = pts.map((p, i) => `${i ? "L" : "M"}${x(p[0])} ${y(p[1])}`).join(" ");
    const ticks = Array.from({ length: (Number(sim.rounds) || 3) - 1 }, (_, k) => `<line x1="${x((k + 1) * ROUND_S)}" y1="0" x2="${x((k + 1) * ROUND_S)}" y2="${H}" class="srk-wp-tick"/>`).join("");
    el.innerHTML = `<div class="sg-wp-head"><span>WIN CHANCE</span><span><b style="color:${CORNER[0]}">${esc(lastName(sim.a))} ${pct(cur)}</b>
      <b style="color:${CORNER[1]}">${esc(lastName(sim.b))} ${pct(1 - cur)}</b></span></div>
      <svg class="srk-wp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="The red corner's chance through the fight">
        <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" class="srk-wp-mid"/>${ticks}
        <path d="${line}" class="srk-wp-line"/></svg>`;
  }

  /* THE FIGHT STATS, AS THE LIVE PAGE CHARTS A FIGHT (Ethan, 2026-12-01: "a full player stat chart ... like what we
     have for the live page"): the totals so far, or a round's own, each man a row — knockdowns, significant strikes
     landed of thrown and their rate, where they landed, takedowns landed of tried and their rate, submission
     attempts, reversals and control. */
  function renderStats(st, fr) {
    const el = st.el.querySelector("#sft-stats");
    if (!el) return;
    const sim = st.sim, fs = st.frames;
    const reached = st.i < 0 ? 0 : fr.rnd;
    if (st.statTab !== "tot" && Number(st.statTab) > reached) st.statTab = "tot";
    let lines = fr.s;
    if (st.statTab !== "tot") {
      const r = Number(st.statTab);
      const startF = fs.find((f) => f.rnd === r) || fs[0];
      const endF = r < fr.rnd ? fs.filter((f) => f.rnd === r).pop() : fr;
      lines = [0, 1].map((i) => endF.s[i].map((v, k) => v - startF.s[i][k]));
    }
    const rate = (a, b) => (b ? pct(a / b) : "—");
    const row = (i) => {
      const s = lines[i];
      return `<tr><td><span class="sft-dot" style="--c:${CORNER[i]}"></span><b>${esc([sim.a, sim.b][i])}</b></td><td class="num">${s[KDN]}</td>
        <td class="num">${s[SIG]} of ${s[SIG_A]}</td><td class="num">${rate(s[SIG], s[SIG_A])}</td>
        <td class="num">${s[HEAD]}</td><td class="num">${s[BODY]}</td><td class="num">${s[LEG]}</td>
        <td class="num">${s[TDL]} of ${s[TDA]}</td><td class="num">${rate(s[TDL], s[TDA])}</td>
        <td class="num">${s[SUBA]}</td><td class="num">${s[REV]}</td><td class="num">${mmss(s[CTRL])}</td></tr>`;
    };
    const tabs = [["tot", "Totals"], ...Array.from({ length: reached }, (_, k) => [String(k + 1), `Round ${k + 1}`])];
    el.innerHTML = `<h4>Fight stats <small>${st.i < 0 ? "they build as the fight goes" : st.i >= st.game.plays.length - 1 ? "the whole fight" : "so far"}</small></h4>
      <div class="sg-bxs-tabs" role="tablist" aria-label="Totals or a round">${tabs.map(([k, t]) => `<button type="button" role="tab" data-sft-tab="${k}"
        class="${st.statTab === k ? "on" : ""}" aria-selected="${st.statTab === k}">${esc(t)}</button>`).join("")}</div>
      <div class="sft-tw"><table class="sg-table sft-table"><thead><tr><th>Fighter</th><th class="num">KD</th><th class="num">Sig. str.</th>
        <th class="num">Sig. %</th><th class="num">Head</th><th class="num">Body</th><th class="num">Leg</th><th class="num">TD</th>
        <th class="num">TD %</th><th class="num">Sub. att</th><th class="num">Rev.</th><th class="num">Ctrl</th></tr></thead>
        <tbody>${row(0)}${row(1)}</tbody></table></div>`;
  }

  /* The judges' cards: read when the fight goes the distance; a finish leaves them unread. */
  function renderCards(st) {
    const el = st.el.querySelector("#sft-cards");
    if (!el) return;
    const sim = st.sim, g = st.game;
    const over = st.i >= g.plays.length - 1;
    let body;
    if (!over) {
      body = `<p class="sg-quiet">Three judges score every round 10–9 to the man who won it (10–8 for a round one man
        dominated); their cards are read if the fight goes the distance.</p>`;
    } else if (g.method === KO || g.method === SUBM) {
      body = `<p class="sg-quiet">No cards read: the fight was stopped at ${esc(mmss(g.secs))} of round ${g.round}.</p>`;
    } else {
      const w = g.winner >= 0 ? g.winner : 0;
      body = `<ul class="sft-judges">${(g.cards || []).map((c, n) => {
        const top = c[0] === c[1] ? -1 : c[0] > c[1] ? 0 : 1;
        return `<li><span>Judge ${n + 1}</span><b>${c[w]}–${c[1 - w]}</b><small${top >= 0 ? ` style="color:${CORNER[top]}"` : ""}>${
          top >= 0 ? esc(lastName([sim.a, sim.b][top])) : "even"}</small></li>`;
      }).join("")}</ul>`;
    }
    el.innerHTML = `<h4>The judges' cards</h4>${body}`;
  }

  /* The play by play, newest first: every exchange the feed has words for, a tap to see it. */
  function renderFeed(st) {
    const el = st.el.querySelector("#sft-feed");
    if (!el) return;
    const rows = st.game.plays, out = [];
    for (let j = Math.min(st.i, rows.length - 1); j >= 0 && out.length < 80; j--) {
      const r = rows[j], w = words(st, r);
      if (!w) continue;
      const c = r[SIDE] >= 0 && r[KIND] !== POS && r[KIND] !== END ? CORNER[r[SIDE]] : "#5b6672";
      out.push(`<li><button type="button" class="sg-moment" data-sft-j="${j}"><span class="sg-sc-q">${esc(stamp(r))}</span>
        <span class="sg-sc-t" style="--c:${c}">${esc(w.tag)}</span><span class="sg-sc-w${w.tone ? ` sft-${w.tone}` : ""}">${esc(w.text)}</span></button></li>`);
    }
    el.innerHTML = out.join("") || `<li class="sg-quiet">The fight starts when you press play.</li>`;
  }

  // ---- what the 10,000 fights said ----------------------------------------------------------------------------
  function statsHTML(st) {
    const sim = st.sim, names = [sim.a, sim.b], m = sim.method || {};
    const n = Number(sim.trials || 10000).toLocaleString();
    const fr = sim.finish_round || [];
    const tiles = [
      [`${lastName(sim.a)} wins`, pct(sim.p_a_win, 1), CORNER[0]], [`${lastName(sim.b)} wins`, pct(sim.p_b_win, 1), CORNER[1]],
      ["Goes the distance", pct(sim.p_distance, 1), ""], ["Ends by KO/TKO", pct((m.a_ko || 0) + (m.b_ko || 0), 1), ""],
      ["Ends by submission", pct((m.a_sub || 0) + (m.b_sub || 0), 1), ""], ["Goes to the cards", pct((m.a_dec || 0) + (m.b_dec || 0) + (m.draw || 0), 1), ""],
      ["Ends in round 1", pct(fr.length ? fr[0][1] + fr[0][2] : 0, 1), ""], ["A draw", pct(sim.p_draw, 1), ""],
    ].map(([t, v, c]) => `<div class="sg-tile"${c ? ` style="--c:${esc(c)}"` : ""}><b>${v}</b><small>${esc(t)}</small></div>`).join("");
    // how each man wins: his knockouts, submissions and decisions, a bar a man
    const way = (i) => {
      const s = i ? "b" : "a", parts = [["ko", "KO/TKO"], ["sub", "Submission"], ["dec", "Decision"]];
      const tot = parts.reduce((x, [k]) => x + (m[`${s}_${k}`] || 0), 0) || 1;
      return `<div class="sft-way"><div class="sft-way-h"><b style="color:${CORNER[i]}">${esc(names[i])}</b><span>wins ${pct(tot, 1)}</span></div>
        <div class="sft-bar" role="img" aria-label="${esc(names[i])}: how he wins">${parts.map(([k], q) => `<i style="flex:${(m[`${s}_${k}`] || 0).toFixed(4)};--c:${CORNER[i]};opacity:${[1, 0.72, 0.45][q]}"></i>`).join("")}</div>
        <small>${parts.map(([k, w]) => `${w} ${pct(m[`${s}_${k}`], 1)}`).join(" · ")}</small></div>`;
    };
    // when it ends: each round's finishes, each man's, and the cards
    const dec = (m.a_dec || 0) + (m.b_dec || 0) + (m.draw || 0);
    const cols = fr.map(([r, a, b]) => [`R${r}`, a, b]).concat([["Cards", m.a_dec || 0, m.b_dec || 0]]);
    const top = Math.max(...cols.map(([, a, b]) => a + b), 0.01);
    const bars = cols.map(([l, a, b]) => `<div class="sft-col"><div class="sft-stack" title="${esc(l)}: ${pct(a + b, 1)}">
        <i style="height:${((b / top) * 100).toFixed(1)}%;--c:${CORNER[1]}"></i><i style="height:${((a / top) * 100).toFixed(1)}%;--c:${CORNER[0]}"></i></div>
        <b>${pct(a + b)}</b><small>${esc(l)}</small></div>`).join("");
    const ou = Object.entries(sim.rounds_ou || {}).map(([line, p]) => `<li><span>Over ${esc(line)} rounds</span><b>${pct(p, 1)}</b></li>
      <li><span>Under ${esc(line)} rounds</span><b>${pct(1 - p, 1)}</b></li>`).join("");
    const dk = sim.dec_kind || {};
    // each man's range across the fights
    const lines = (i, k) => (((sim.fighters || [])[i] || {}).lines || {})[k] || null;
    const range = (l, f = (x) => x) => (l ? `${f(l.p50)} <small>(${f(l.p10)}–${f(l.p90)})</small>` : "—");
    const rangeRow = (label, k, f) => `<tr><td>${esc(label)}</td><td class="num">${range(lines(0, k), f)}</td><td class="num">${range(lines(1, k), f)}</td></tr>`;
    const nums = (i) => ((sim.fighters || [])[i] || {}).numbers || {};
    const numRow = (label, k, f) => `<tr><td>${esc(label)}</td><td class="num">${nums(0)[k] != null ? f(nums(0)[k]) : "—"}</td><td class="num">${nums(1)[k] != null ? f(nums(1)[k]) : "—"}</td></tr>`;
    const head = `<thead><tr><th></th><th class="num" style="color:${CORNER[0]}">${esc(lastName(sim.a))}</th><th class="num" style="color:${CORNER[1]}">${esc(lastName(sim.b))}</th></tr></thead>`;
    const recs = [0, 1].map((i) => ((sim.fighters || [])[i] || {}).record).filter(Boolean);
    // the board's markets on this bout, counted across the fights
    const props = (sim.props || []).slice().sort((a, b) => (b.hit || 0) - (a.hit || 0));
    const propRows = props.map((r) => `<tr><td>${esc(MARKET[r.market] || r.market)}${r.posted ? ` <small class="sg-kindtag">Our pick</small>` : ""}</td>
      <td>${esc(r.selection)}</td><td class="num">${r.p != null ? pct(r.p, 1) : "—"}</td>
      <td class="num ${r.hit >= 0.55 ? "up" : r.hit < 0.45 ? "down" : ""}"><b>${r.hit != null ? pct(r.hit, 1) : "—"}</b></td></tr>`).join("");
    const mk = sim.market || {};
    const anchor = mk.priced ? `Anchored to tonight's prices: ${esc(sim.a)} ${pct(mk.p_a, 1)}, ${esc(sim.b)} ${pct(1 - mk.p_a, 1)} (the books' margin taken out).`
      : `No price on this bout yet: the chances are our model's (${esc(sim.a)} ${pct(mk.p_a, 1)}).`;
    return `<div class="sg-said">
      <h4>What the ${n} fights said</h4>
      <div class="sg-tiles">${tiles}</div>
      <p class="sg-quiet">${anchor} The median fight lasts ${esc(mmss(sim.median_end))}${
        Number(sim.median_end) >= ROUND_S * (Number(sim.rounds) || 3) ? " (the distance)" : ""}.${recs.length === 2 ? ` Records: ${esc(sim.a)} ${esc(recs[0])}, ${esc(sim.b)} ${esc(recs[1])}.` : ""}</p>
      <div class="sg-grid">
        <section class="sg-panel"><h4>How each man wins</h4>${way(0)}${way(1)}</section>
        <section class="sg-panel"><h4>When it ends <small>each round's finishes, each man's colour, and the cards</small></h4>
          <div class="sft-cols" role="img" aria-label="When the fights ended">${bars}</div>
          <p class="sg-quiet">On the cards ${pct(dec, 1)}: unanimous ${pct(dk.unanimous, 1)}, split ${pct(dk.split, 1)}, majority ${pct(dk.majority, 1)}, a draw ${pct(sim.p_draw, 1)}.</p></section>
        ${ou ? `<section class="sg-panel"><h4>Rounds <small>still going 2:30 into the round after</small></h4><ul class="sg-list sft-ou">${ou}</ul></section>` : ""}
      </div>
      <div class="sg-grid">
        <section class="sg-panel"><h4>Each man across the ${n} fights <small>median (10th–90th)</small></h4>
          <div class="sft-tw"><table class="sg-table">${head}<tbody>
            ${rangeRow("Significant strikes", "sig")}${rangeRow("Thrown", "sig_att")}${rangeRow("To the head", "head")}
            ${rangeRow("Takedowns", "td")}${rangeRow("Takedown tries", "td_att")}${rangeRow("Knockdowns", "kd")}
            ${rangeRow("Submission attempts", "sub_att")}${rangeRow("Control", "ctrl", mmss)}</tbody></table></div></section>
        <section class="sg-panel"><h4>What each man brings <small>his numbers, shrunk toward the division's on a short record</small></h4>
          <div class="sft-tw"><table class="sg-table">${head}<tbody>
            ${numRow("Strikes landed a minute", "slpm", (x) => Number(x).toFixed(2))}${numRow("Strikes absorbed a minute", "sapm", (x) => Number(x).toFixed(2))}
            ${numRow("Striking defence", "str_def", (x) => pct(x))}${numRow("Takedowns a fifteen", "td15", (x) => Number(x).toFixed(2))}
            ${numRow("Takedown accuracy", "td_acc", (x) => pct(x))}${numRow("Takedown defence", "tdd", (x) => pct(x))}
            ${numRow("Submission tries a fifteen", "sub15", (x) => Number(x).toFixed(2))}${numRow("Knockdowns a 100 landed", "kd100", (x) => Number(x).toFixed(2))}</tbody></table></div></section>
      </div>
      ${propRows ? `<section class="sg-panel sg-props"><h4>Our markets on this fight, across the ${n} fights
        <small>our chance beside the share of simulated fights it came in</small></h4>
        <div class="sft-tw"><table class="sg-table"><thead><tr><th>Market</th><th>Selection</th><th class="num">Our chance</th><th class="num">In the sim</th></tr></thead><tbody>${propRows}</tbody></table></div></section>` : ""}
    </div>`;
  }

  window.QBSimFight = { mount, build,
    _test: { framesOf, frameAt, rowAt, words, bannerFor, stateFor, statsHTML, lastName, spellStart, recapOf,
      callSub } };
})();
