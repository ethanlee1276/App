/* Qellys Book — the NBA's, college basketball's and the WNBA's Sim Game (js/simcourt.js).
   ==========================================================================
   Ethan, 2026-12-01: "...after you're all done with the NFL simulation games and perfected that ... move on to every
   other sport, starting with college football, then NHL, NBA, MLB ... we want this feature added for every single
   sport." and "the simulation game feature should also feature a full player stat chart of the game ... like what
   we have for the live page".

   engine/simcourt plays each NBA game on the board 10,000 times, possession by possession (each side's rotation
   through the night by its players' own minutes, each try from its shooter's own spots on the floor and made as often
   as his own shooting from there says, the fouls and the bonus, the free throws, the turnovers and steals, the
   boards at both ends, the late-game fouling and the last shot), anchored to tonight's moneyline and total and to
   our board's projections; simgame_build.py --league nba keeps the median game and six of its kin, one members' file
   a game (nba_sim_<date>_<away>_<home>.json). College basketball's the same way by college's rules (2026-12-02: --league
   cbb, cbb_sim_<date>_<away>_<home>.json): two halves of twenty minutes, five fouls and out, the one-and-one and the
   double bonus — the file says its league, and every clock, foul and bonus here reads that league's game (RULES); the
   WNBA's by its own (2026-12-02: --league wnba, wnba_sim_<date>_<away>_<home>.json): four quarters of ten minutes,
   the NBA's fouls and bonus. This plays one of them ON THE LIVE BASKETBALL PAGE'S OWN COURT (js/
   hoopscast.js: the same arena, the same four views — Live, Shot Chart, Player Tracker, Flow — the ball's run from
   shot to shot, the same words for every play), with the scoreboard, a banner on a buzzer-beater, a big run, a late
   lead change, a man fouling out and every period's end, the home side's chance through the game, who is on the
   floor right now with his line and his fouls, and both box scores building as the game plays (the live page's own
   cards, detail.js). Under it: the line score, the runs, the best players, the lineups that played most, what the
   10,000 games said, each player's range, and every pick and parlay the board posts on this game counted across the
   games played.

   Loaded by js/simgame.js (mount) the first time a basketball sim opens; the court and the cards come with it (js/
   hoopscast.js, js/detail.js, js/gamecast.js, each loaded once). */
(function () {
  "use strict";
  const esc = (v) => (typeof escapeHtml === "function" ? escapeHtml(String(v == null ? "" : v))
    : String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]));
  const clamp = (x, lo, hi) => (x < lo ? lo : x > hi ? hi : x);
  const pct = (x, d = 0) => `${(100 * (Number(x) || 0)).toFixed(d)}%`;
  const mmss = (s) => { s = Math.max(0, Math.round(s)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
  const reduced = () => !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  // ---- a recorded event (engine/simcourt FIELDS; a short row for a change, a period's start and end, a tip, a timeout)
  const T = 0, PER = 1, KIND = 2, SIDE = 3, A = 4, B = 5, ZONE = 6, MADE = 7, PTS = 8, X = 9, Y = 10, SA = 11, SH = 12,
    FLAG = 13, EXTRA = 14;
  const SHOT = 0, FT = 1, REB = 2, TOV = 3, FOUL = 4, CHANGE = 5, START = 6, END = 7, JUMP = 8, TIMEOUT = 9;
  // a try's flags: fouled on it, a put-back, on the break, at the buzzer, a heave; a foul's: on purpose
  const F_FOULED = 1, F_BREAK = 4, F_BUZZER = 8;
  // a foul's types (engine FOUL_TYPES): the offensive one is no team foul
  const SHOOTING_F = 0, OFFENSIVE_F = 2;
  //: The zones (engine ZONES): the three from the corner and from above the break.
  const C3 = 3;
  // EACH KIND'S OWN AVERAGE (engine/simgame.kind_average, 2026-12-03; Ethan: "If we should be using the average outcome of
  // each of theses sims for each one or just 1 of 10,000"): a game to watch is one game, the middle of its own kind;
  // beside it, the average of that kind's games: the score, and the lines that moved most from every game's (in the
  // typical game, the lines the board prices), each with the book's line where the board has one.
  const AVG_STATS = { pts: "pts", reb: "reb", ast: "ast", fg3m: "3s" };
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
  const KINDS = [["typical", "Typical game"], ["upset", "The upset"], ["thriller", "Nail-biter"], ["shootout", "Shootout"],
    ["grinder", "Grinder"], ["blowout", "Blowout"], ["comeback", "Comeback"]];
  //: Game seconds a second, by speed: forty-eight minutes of basketball in four at 1× (college's forty and the WNBA's
  //: in a little over three).
  const RATE = { 1: 12, 2: 24, 4: 48, 8: 96 };
  /* Each league's game (engine/simcourt Rules): its periods and their seconds, the fouls that end a man's night, and
     the team fouls that bring the bonus. The NBA: a quarter's fifth (an overtime's fourth), or a second in the last
     two minutes. College: the one-and-one from a half's seventh, two shots from its tenth, a half's fouls running on
     into overtime. The WNBA: the NBA's fouls in four ten-minute quarters. */
  const RULES = {
    nba: { league: "nba", periods: 4, len: 720, ot: 300, foulOut: 6, bonus: 4, bonusOt: 3, double: null, lastTwo: true, intoOt: false },
    cbb: { league: "cbb", periods: 2, len: 1200, ot: 300, foulOut: 5, bonus: 6, bonusOt: 6, double: 9, lastTwo: false, intoOt: true },
    wnba: { league: "wnba", periods: 4, len: 600, ot: 300, foulOut: 6, bonus: 4, bonusOt: 3, double: null, lastTwo: true, intoOt: false },
  };
  //: The game being read (one sim is open at a time): set from the file by `use`.
  let R = RULES.nba;
  const use = (sim) => { R = RULES[sim && RULES[sim.league] ? sim.league : "nba"]; return R; };
  const SPEEDS = [1, 2, 4, 8];
  const MARKET = { pts: "Points", points: "Points", reb: "Rebounds", rebounds: "Rebounds", ast: "Assists", assists: "Assists",
    fg3m: "Threes", threes: "Threes", pra: "Pts + Reb + Ast", pts_reb_ast: "Pts + Reb + Ast", pts_reb: "Pts + Reb",
    pts_ast: "Pts + Ast", reb_ast: "Reb + Ast", stl: "Steals", blk: "Blocks", tov: "Turnovers", stl_blk: "Steals + Blocks" };
  let ACTIVE = null, KIT = null, RAF = 0;

  // ---- the clock -------------------------------------------------------------------------------------------------
  const regEnd = () => R.periods * R.len;
  const periodLen = (per) => (per <= R.periods ? R.len : R.ot);
  const periodStart = (per) => (per <= R.periods ? (per - 1) * R.len : regEnd() + (per - R.periods - 1) * R.ot);
  const leftIn = (per, t) => clamp(periodLen(per) - (t - periodStart(per)), 0, periodLen(per));
  const perShort = (p) => (p <= R.periods ? `${R.periods === 2 ? "H" : "Q"}${p}` : p === R.periods + 1 ? "OT" : `${p - R.periods}OT`);
  const perWord = (p) => (p <= R.periods ? (R.periods === 2 ? ["1st half", "2nd half"] : ["1st", "2nd", "3rd", "4th"])[p - 1]
    : p === R.periods + 1 ? "overtime" : `${p - R.periods}OT`);
  //: The bonus in words: college's double bonus is said.
  const bonusWord = (b) => (b === 2 && R.double != null ? "in the double bonus" : "in the bonus");

  // ---- the game, read --------------------------------------------------------------------------------------------
  const nameOf = (sim, i) => (i != null && i >= 0 && (sim.roster || [])[i] ? sim.roster[i][0] : "");
  const posOf = (sim, i) => ((sim.roster || [])[i] || [])[2] || "";
  const lastName = (name) => String(name || "").split(" ").slice(-1)[0];
  function scoreOf(r) {
    if (r.length >= 15) return [r[SA], r[SH]];
    if (r[KIND] !== CHANGE && r.length >= 6) return [r[4], r[5]];
    return null;
  }
  /* Every row as the live page's play (js/hoopscast reads it: its type label, the side, the names, made or not, the
     points it tried for, the spot in feet — x across, y out from the rim — and the score after it), in the order a
     box score's feed lists them: a basket before the foul that came with it. A line change is said as the feed says
     one, a man in for a man out; the tip names each side's big man. `j` is the row a play came from. */
  function decode(sim, game) {
    use(sim);
    const rows = game.plays || [], codes = [sim.away, sim.home];
    const nm = (i) => nameOf(sim, i);
    const words = sim.shot_words || [], fouls = sim.fouls || [], tovs = sim.turnovers || [];
    const on = [[], []];
    const out = [];
    let id = 0;
    const push = (r, j, extra) => {
      const per = r[PER], t = r[T];
      out.push(Object.assign({ id: id++, j, period: per, clock: mmss(leftIn(per, t)), team: "", player: "", players: [],
        shot: false, scoring: false, points_attempted: 0 }, extra));
    };
    const score = (r) => ({ away_score: r[SA], home_score: r[SH] });
    const big = (q) => on[q].find((p) => posOf(sim, p) === "C") ?? on[q][on[q].length - 1] ?? -1;
    for (let j = 0; j < rows.length; j++) {
      const r = rows[j], k = r[KIND], o = r[SIDE];
      if (k === CHANGE) {
        const next = (r[4] || []).slice(), prev = on[o];
        if (prev.length) {
          const ins = next.filter((p) => !prev.includes(p)), outs = prev.filter((p) => !next.includes(p));
          ins.forEach((p, n) => {
            if (outs[n] == null) return;
            push(r, j, { event: "Substitution", team: codes[o], player: nm(p), players: [nm(p), nm(outs[n])] });
          });
        }
        on[o] = next;
        continue;
      }
      if (k === START) continue;
      if (k === JUMP) {
        const a = big(o), b = big(1 - o);
        push(r, j, { event: "Jump Ball", team: codes[o], player: nm(a), players: [nm(a), nm(b)] });
        continue;
      }
      if (k === TIMEOUT) { push(r, j, { event: "Official TV Timeout" }); continue; }
      if (k === END) { push(r, j, Object.assign({ event: j === rows.length - 1 ? "End Game" : "End Period" }, score(r))); continue; }
      if (k === FOUL) {
        // the basket the foul came on is said first, then the foul (the feed's order)
        const nx = rows[j + 1];
        if (r[ZONE] === SHOOTING_F && nx && nx[KIND] === SHOT && nx[MADE] && (nx[FLAG] & F_FOULED) && nx[T] === r[T]) {
          shotPlay(nx, j + 1);
          foulPlay(r, j, nx);
          j += 1;
          continue;
        }
        foulPlay(r, j);
        continue;
      }
      if (k === SHOT) { shotPlay(r, j); continue; }
      if (k === FT) {
        push(r, j, Object.assign({ event: `Free Throw - ${r[ZONE]} of ${r[EXTRA]}`, team: codes[o], player: nm(r[A]),
          players: [nm(r[A])], shot: true, scoring: !!r[MADE], points_attempted: 1 }, score(r)));
        continue;
      }
      if (k === REB) {
        push(r, j, Object.assign({ event: r[ZONE] === 1 ? "Offensive Rebound" : "Defensive Rebound", team: codes[o],
          player: nm(r[A]), players: r[A] >= 0 ? [nm(r[A])] : [] }, score(r)));
        continue;
      }
      if (k === TOV) {
        push(r, j, Object.assign({ event: tovs[r[ZONE]] || "Turnover", team: codes[o], player: nm(r[A]),
          players: [nm(r[A]), nm(r[B])].filter(Boolean) }, score(r)));
      }
    }
    function shotPlay(r, j) {
      const o = r[SIDE];
      push(r, j, Object.assign({ event: words[r[EXTRA]] || "Jump Shot", team: codes[o], player: nm(r[A]),
        players: [nm(r[A]), nm(r[B])].filter(Boolean), shot: true, scoring: !!r[MADE],
        points_attempted: r[ZONE] >= C3 ? 3 : 2, x: 25 + r[X] / 10, y: r[Y] / 10 }, score(r)));
    }
    // a foul said after the basket it came on carries the score the basket left (`after`), never the one before it
    function foulPlay(r, j, after) {
      const o = r[SIDE];
      push(r, j, Object.assign({ event: fouls[r[ZONE]] || "Personal Foul", team: codes[o], player: nm(r[A]),
        players: [nm(r[A]), nm(r[B])].filter(Boolean) }, score(after || r)));
    }
    return out;
  }

  /* Each player's game through row `upto` (and the clock run on to `tNow`): his minutes off the line changes, his
     points, tries and makes from two, three and the line, his boards at both ends, assists, steals, blocks,
     turnovers, fouls and plus-minus; each side's five, its team fouls this period and whether it is in the bonus
     (engine/simcourt.bonus). The last row's count is the game's own box (engine/simcourt.replay). */
  function tally(sim, game, upto, tNow) {
    use(sim);
    const rows = game.plays || [];
    const P = new Map();
    const get = (i) => {
      let x = P.get(i);
      if (!x) {
        x = { min: 0, pts: 0, fgm: 0, fga: 0, tpm: 0, tpa: 0, ftm: 0, fta: 0, oreb: 0, dreb: 0, ast: 0, stl: 0, blk: 0, tov: 0, pf: 0, pm: 0 };
        P.set(i, x);
      }
      return x;
    };
    const on = [[], []], since = [0, 0], tf = [0, 0], tf2 = [0, 0];
    let live = false, per = 1;
    const last = Math.min(upto, rows.length - 1);
    const scored = (o, pts) => {
      on[o].forEach((p) => { get(p).pm += pts; });
      on[1 - o].forEach((p) => { get(p).pm -= pts; });
    };
    for (let j = 0; j <= last; j++) {
      const r = rows[j], k = r[KIND], t = r[T], o = r[SIDE];
      if (k === CHANGE) {
        on[o].forEach((p) => { get(p).min += t - since[o]; });
        on[o] = (r[4] || []).slice(); since[o] = t;
        continue;
      }
      if (k === START) {
        per = r[PER];
        // a period's team fouls start again (college's second half's run on into overtime)
        if (per <= R.periods || !R.intoOt) tf[0] = tf[1] = tf2[0] = tf2[1] = 0;
        live = true;
        continue;
      }
      if (k === END) {
        [0, 1].forEach((q) => { on[q].forEach((p) => { get(p).min += t - since[q]; }); since[q] = t; });
        live = false;
        continue;
      }
      if (k === SHOT) {
        const s = get(r[A]), three = r[ZONE] >= C3;
        s.fga++; if (three) s.tpa++;
        if (r[MADE]) {
          s.fgm++; s.pts += r[PTS]; if (three) s.tpm++;
          if (r[B] >= 0) get(r[B]).ast++;
          scored(o, r[PTS]);
        } else if (r[B] >= 0) get(r[B]).blk++;
        continue;
      }
      if (k === FT) {
        const s = get(r[A]);
        s.fta++;
        if (r[MADE]) { s.ftm++; s.pts++; scored(o, 1); }
        continue;
      }
      if (k === REB) { if (r[A] >= 0) { if (r[ZONE] === 1) get(r[A]).oreb++; else get(r[A]).dreb++; } continue; }
      if (k === TOV) { if (r[A] >= 0) get(r[A]).tov++; if (r[B] >= 0) get(r[B]).stl++; continue; }
      if (k === FOUL) {
        if (r[A] >= 0) get(r[A]).pf++;
        if (r[ZONE] !== OFFENSIVE_F) {
          tf[o]++;
          if (leftIn(r[PER], t) <= 120) tf2[o]++;
        }
      }
    }
    if (live && tNow != null) [0, 1].forEach((q) => { on[q].forEach((p) => { get(p).min += Math.max(0, tNow - since[q]); }); });
    // the next defensive foul's shots (RULES): the NBA's fifth team foul of a quarter (an overtime's fourth), or a
    // second in its last two minutes; college's seventh of a half the one-and-one (1), its tenth two shots (2)
    let bonus;
    if (R.double == null) {
      const lim = per <= R.periods ? R.bonus : R.bonusOt;
      const tLeft = tNow != null ? leftIn(per, tNow) : R.len;
      bonus = [0, 1].map((q) => tf[q] >= lim || (R.lastTwo && tLeft <= 120 && tf2[q] >= 1));
    } else {
      bonus = [0, 1].map((q) => (tf[q] >= R.double ? 2 : tf[q] >= R.bonus ? 1 : 0));
    }
    return { P, on, tf, bonus, per };
  }

  /* The box score as the live page reads it (detail.js gpBoxHTML: a side's one table, its starters and its bench). */
  const BOX_LABELS = ["MIN", "FG", "3PT", "FT", "OREB", "DREB", "REB", "AST", "STL", "BLK", "TO", "PF", "+/-", "PTS"];
  function boxOf(sim, T_, starters) {
    const sides = [[], []];
    (sim.roster || []).forEach((p, i) => {
      const x = T_.P.get(i), first = ((starters || [])[p[1]] || []).includes(i);
      if (!x || (!(x.min > 0) && !first)) return;
      sides[p[1]].push({ name: p[0], pos: p[2], starter: first, i, stats: [String(Math.round(x.min / 60)), `${x.fgm}-${x.fga}`,
        `${x.tpm}-${x.tpa}`, `${x.ftm}-${x.fta}`, String(x.oreb), String(x.dreb), String(x.oreb + x.dreb), String(x.ast),
        String(x.stl), String(x.blk), String(x.tov), String(x.pf), `${x.pm > 0 ? "+" : ""}${x.pm}`, String(x.pts)] });
    });
    return [0, 1].map((o) => ({ team: [sim.away, sim.home][o], groups: [{ name: "", labels: BOX_LABELS.slice(),
      rows: sides[o].sort((a, b) => (b.starter - a.starter) || (Number(b.stats[0]) - Number(a.stats[0])) || (a.i - b.i)) }] }));
  }

  /* The team stats as the live page reads them (detail.js gpTeamStatsHTML: ESPN's names), counted off the rows: the
     shooting, the boards, the assists, turnovers, steals and blocks, the points in the paint, on the break and from
     the bench, and the largest lead. */
  function teamStatsOf(sim, game, T_, upto, starters) {
    const rows = game.plays || [];
    const sum = [0, 1].map(() => ({ fgm: 0, fga: 0, tpm: 0, tpa: 0, ftm: 0, fta: 0, oreb: 0, dreb: 0, ast: 0, stl: 0, blk: 0, tov: 0, pf: 0, bench: 0 }));
    (sim.roster || []).forEach((p, i) => {
      const x = T_.P.get(i);
      if (!x) return;
      const s = sum[p[1]];
      ["fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"].forEach((k) => { s[k] += x[k]; });
      if (!((starters || [])[p[1]] || []).includes(i)) s.bench += x.pts;
    });
    const paint = [0, 0], brk = [0, 0], big = [0, 0], tov = [0, 0];
    // a side's ball won off the other's turnover, until it scores its last point, misses for the other side's
    // board, loses it again or the period ends: its points are points off turnovers
    const fromTov = [false, false];
    for (let j = 0; j <= Math.min(upto, rows.length - 1); j++) {
      const r = rows[j], k = r[KIND], o = r[SIDE];
      if (k === END) fromTov[0] = fromTov[1] = false;
      else if (k === TOV) { fromTov[o] = false; fromTov[1 - o] = true; }
      else if (k === REB && r[ZONE] === 0) fromTov[1 - o] = false;
      else if (k === SHOT && r[MADE]) {
        if (r[ZONE] <= 1) paint[o] += r[PTS];
        if (r[FLAG] & F_BREAK) brk[o] += r[PTS];
        if (fromTov[o]) tov[o] += r[PTS];
        if (!(r[FLAG] & F_FOULED)) fromTov[o] = false;
      } else if (k === FT) {
        if (r[MADE] && fromTov[o]) tov[o] += 1;
        if (r[MADE] && r[ZONE] === r[EXTRA]) fromTov[o] = false;
      }
      const sc = scoreOf(r);
      if (sc) { big[0] = Math.max(big[0], sc[0] - sc[1]); big[1] = Math.max(big[1], sc[1] - sc[0]); }
    }
    const out = {};
    [0, 1].forEach((o) => {
      const s = sum[o];
      out[[sim.away, sim.home][o]] = [
        { name: "fieldGoalsMade-fieldGoalsAttempted", label: "FG", value: `${s.fgm}-${s.fga}` },
        { name: "threePointFieldGoalsMade-threePointFieldGoalsAttempted", label: "3PT", value: `${s.tpm}-${s.tpa}` },
        { name: "freeThrowsMade-freeThrowsAttempted", label: "FT", value: `${s.ftm}-${s.fta}` },
        { name: "totalRebounds", label: "Rebounds", value: String(s.oreb + s.dreb) },
        { name: "assists", label: "Assists", value: String(s.ast) },
        { name: "totalTurnovers", label: "Turnovers", value: String(s.tov) },
        { name: "steals", label: "Steals", value: String(s.stl) },
        { name: "blocks", label: "Blocks", value: String(s.blk) },
        { name: "pointsInPaint", label: "Points in the paint", value: String(paint[o]) },
        { name: "fastBreakPoints", label: "Fast break points", value: String(brk[o]) },
        { name: "largestLead", label: "Largest lead", value: String(big[o]) },
        { name: "offensiveRebounds", label: "Offensive rebounds", value: String(s.oreb) },
        { name: "defensiveRebounds", label: "Defensive rebounds", value: String(s.dreb) },
        { name: "turnoverPoints", label: "Points off turnovers", value: String(tov[o]) },
        { name: "benchPoints", label: "Bench points", value: String(s.bench) },
        { name: "fouls", label: "Fouls", value: String(s.pf) },
      ];
    });
    return out;
  }

  // ---- the state of one viewer -----------------------------------------------------------------------------------
  function stateFor(sim, kind, file) {
    use(sim);
    const game = sim.replays[kind] || sim.replays.typical;
    const plays = game.plays || [];
    const end = plays.length ? plays[plays.length - 1][T] : regEnd();
    // the court finds a face by its lower-cased name (js/gamecast faceURL); the file keeps them by roster place
    const faces = {};
    Object.entries(sim.faces || {}).forEach(([i, url]) => { const p = (sim.roster || [])[Number(i)]; if (p && url) faces[String(p[0]).toLowerCase()] = url; });
    return { sim, kind, game, file, events: decode(sim, game), faces, i: -1, t: 0, end, playing: false, speed: 1, hold: 0,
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
  function lastScore(rows, upto) {
    for (let j = Math.min(upto, rows.length - 1); j >= 0; j--) {
      const s = scoreOf(rows[j]);
      if (s) return s;
    }
    return [0, 0];
  }
  /* The live page's game, as far as the sim has played it (js/hoopscast parts reads it). */
  function dOf(st) {
    const sim = st.sim, rows = st.game.plays;
    const upto = Math.max(0, st.i);
    const r = rows[upto] || rows[0];
    const per = r ? r[PER] : 1;
    const over = st.i >= rows.length - 1;
    const T_ = tally(sim, st.game, st.i, over ? null : st.t);
    st.tal = T_;
    const sc = st.i >= 0 ? lastScore(rows, st.i) : [0, 0];
    const starters = st.game.starters || [];
    const ot = st.game.ot ? (st.game.ot > 1 ? `/${st.game.ot}OT` : "/OT") : "";
    return { event_id: `sim-${st.file}-${st.kind}`, league: R.league, home: sim.home, away: sim.away, home_abbr: sim.home,
      away_abbr: sim.away,
      live: over ? { state: "final", period: `Final${ot}`, away_score: sc[0], home_score: sc[1] }
        : { state: "live", period: perShort(per), clock: mmss(leftIn(per, st.t)), away_score: sc[0], home_score: sc[1] },
      plays: st.events.filter((e) => e.j <= st.i), box: boxOf(sim, T_, starters),
      team_stats: teamStatsOf(sim, st.game, T_, st.i, starters),
      situation: over ? {} : { bonus: { away: T_.bonus[0], home: T_.bonus[1] }, fouls: { away: T_.tf[0], home: T_.tf[1] } } };
  }

  // ---- the page --------------------------------------------------------------------------------------------------
  function mount(el, ctx, kit, head) {
    KIT = kit;
    const g = ctx.game || {};
    el.innerHTML = `${head || ""}<div class="card sg-wait"><span class="sg-spin"></span>Loading the simulated game…</div>`;
    Promise.all([kit.loadSim(kit.fileFor(g)), ready(), kit.skippedOf ? kit.skippedOf(g) : ""]).then(([doc, , why]) => {
      if (!el.isConnected && !document.body.contains(el)) return;
      if (!doc || doc.error) {
        const usual = "This game has not been simulated yet. The simulator plays every game on the board 10,000 times, the soonest first, and again whenever its line or the injury report moves; this page shows the game as soon as its turn comes.";
        el.innerHTML = `${head || ""}<div class="card ${doc && doc.error === "locked" ? "ms-locked sg-locked" : "sg-wait"}">${
          doc && doc.error === "locked" ? kit.lockedHTML(g) : kit.notYet ? kit.notYet(why, usual) : usual}</div>`;
        return;
      }
      build(el, doc, head || "", kit.fileFor(g));
    });
  }
  /* The court and the cards it is drawn with: the live page's (js/detail.js), the court's (js/hoopscast.js) and the
     moving ball's (js/gamecast.js), each fetched once. */
  function ready() {
    const need = [];
    if (typeof loadRoom === "function") {
      if (typeof gpStageHTML !== "function") need.push(loadRoom("js/detail.js", "css/detail.css"));
      if (!window.QBHoops) need.push(loadRoom("js/hoopscast.js", "css/hoopscast.css"));
    }
    if (!window.QBGamecast && typeof loadGamecast === "function") need.push(loadGamecast());
    return Promise.all(need);
  }

  function build(el, sim, head, file) {
    use(sim);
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
      || `the median of all ${Number(sim.trials || 10000).toLocaleString()}`, upset: `${dog} wins`,
      thriller: "by 3 or fewer, or overtime", shootout: kindCut("shootout", "points", "", "the top tenth of scoring"),
      grinder: kindCut("grinder", "", "points", "the bottom tenth of scoring"),
      blowout: `${fav} by ${(sim.replays.blowout || {}).cut ?? 20} or more`, comeback: "won from 15 down" };
    const title = (k) => (KINDS.find(([x]) => x === k) || [, ""])[1];
    el.innerHTML = `${head}
      <div class="sg scr" style="--sg-a:${esc(st.brand[0])};--sg-h:${esc(st.brand[1])};--wa:${esc(st.brand[0])};--wh:${esc(st.brand[1])}">
        <div class="sg-top">
          <div class="sg-brand"><span class="sg-dot"></span><b>${st.kind === "typical" ? "THE TYPICAL GAME" : esc(title(st.kind)).toUpperCase()}</b>
            <small>${kindCount(sim, st.kind)}</small></div>
          <div class="sg-board" id="scr-board"></div>
          <div class="sg-kinds" role="tablist" aria-label="Which simulated game">${kinds.map(([k, t]) => `<button type="button" role="tab"
            class="sg-kind${k === st.kind ? " on" : ""}" data-scr-kind="${k}" aria-selected="${k === st.kind}">${esc(t)}<small>${esc(kindSub[k] || "")}${
              k !== "typical" ? ` · ${pct(sim.replays[k].share)}` : ""}</small></button>`).join("")}</div>
        </div>
        ${kindAvgHTML(sim, st.kind)}
        <div class="scr-main">
          <div class="scr-left">
            <div class="scr-stagewrap"><div id="scr-stage" class="scr-stage"></div>
              <div class="sg-banner" id="scr-banner" aria-live="polite"></div>
              <button type="button" class="sg-start" id="scr-start"><span>▶</span>Watch the ${st.kind === "typical" ? "typical" : esc(title(st.kind).replace(/^the\s+/i, "")).toLowerCase()} game</button></div>
            <div class="sg-controls">
              <button type="button" class="sg-btn" data-scr="back" title="Previous play" aria-label="Previous play">⏮</button>
              <button type="button" class="sg-btn sg-play" data-scr="play" title="Play or pause" aria-label="Play">▶</button>
              <button type="button" class="sg-btn" data-scr="next" title="Next play" aria-label="Next play">⏭</button>
              <button type="button" class="sg-btn sg-wide" data-scr="three" title="Jump to the next three">Next three</button>
              <button type="button" class="sg-btn sg-wide" data-scr="period" title="Jump to the next ${R.periods === 2 ? "half" : "quarter"}">Next ${R.periods === 2 ? "half" : "quarter"}</button>
              <button type="button" class="sg-btn sg-wide" data-scr="touch" title="Jump to his next play" hidden>Next play</button>
              <input type="range" class="sg-scrub" id="scr-scrub" min="0" max="${Math.ceil(st.end)}" value="${Math.round(st.t)}" aria-label="The game clock">
              <button type="button" class="sg-btn sg-wide" data-scr="speed" title="Speed">${st.speed}×</button>
              <button type="button" class="sg-btn sg-wide" data-scr="final" title="Skip to the final">Final</button>
            </div>
            <div id="scr-now" class="scr-now"></div>
            <div class="sg-wp" id="scr-wp"></div>
          </div>
          <aside class="sg-box scr-floor" id="scr-floor" aria-label="Who is on the floor"></aside>
        </div>
        ${recapBlock(sim, st.game)}
        <section class="scr-cards" id="scr-cards" aria-label="Team stats and box scores"></section>
        <div class="sg-more" id="scr-more"></div>
        <p class="sg-foot">A simulation, not a pick: each team wins and the game goes over as often as tonight's moneyline and
          the prediction markets' total say, each player plays the minutes and gets the numbers our board projects for him,
          and every try is one of the shooter's own, from his own spots, made as often as he makes them from there. The
          counts below sit beside our picks, never in place of them.
          ${sim.built_at ? `Played ${esc(String(sim.built_at).replace("T", " ").slice(0, 16))}.` : ""}</p>
      </div>`;
    wire(st);
    const stage = el.querySelector("#scr-stage");
    if (stage) stage._hcRedraw = () => paint(st, true);
    paint(st, true);
    renderMore(st);
    holdPage(st);
    if (st.playing) loop(st);
  }

  function wire(st) {
    const el = st.el;
    el.querySelectorAll("[data-scr-kind]").forEach((b) => b.addEventListener("click", () => {
      const k = b.getAttribute("data-scr-kind");
      if (!k || k === st.kind) return;
      const fresh = stateFor(st.sim, k, st.file);
      fresh.speed = st.speed;
      ACTIVE = fresh;
      st.playing = false;
      fresh.playing = true;
      build(el, st.sim, el.querySelector(".section-title") ? el.querySelector(".section-title").outerHTML : "", st.file);
    }));
    const start = el.querySelector("#scr-start");
    if (start) start.addEventListener("click", () => { if (st.i >= st.game.plays.length - 1) { st.i = -1; st.t = 0; } play(st); });
    el.querySelectorAll("[data-scr]").forEach((b) => b.addEventListener("click", () => {
      const what = b.getAttribute("data-scr");
      if (what === "play") return st.playing ? pause(st) : play(st);
      if (what === "back") return stepTo(st, prevShown(st));
      if (what === "next") return stepTo(st, nextShown(st, (r) => r[KIND] !== CHANGE && r[KIND] !== START));
      if (what === "three") return stepTo(st, nextShown(st, (r) => r[KIND] === SHOT && r[MADE] && r[ZONE] >= C3));
      if (what === "period") return stepTo(st, nextShown(st, (r) => r[KIND] === END));
      if (what === "touch") return stepTo(st, nextShown(st, (r) => touchOf(r, st.follow)));
      if (what === "final") return stepTo(st, st.game.plays.length - 1);
      if (what === "speed") {
        st.speed = SPEEDS[(SPEEDS.indexOf(st.speed) + 1) % SPEEDS.length];
        b.textContent = `${st.speed}×`;
      }
      return null;
    }));
    // FOLLOW A PLAYER (2026-12-02, as js/simgame.js's): a man in the on-the-floor list is followed, and "Next: <name>"
    // jumps to his next play (his shot, free throw, rebound, assist, block, steal, turnover or foul)
    const floor = el.querySelector("#scr-floor");
    if (floor) {
      const follow = (e) => {
        const li = e.target.closest && e.target.closest("[data-scr-follow]");
        if (!li) return;
        const p = Number(li.getAttribute("data-scr-follow"));
        st.follow = st.follow === p ? null : p;
        followLabel(st);
        renderFloor(st);
      };
      floor.addEventListener("click", follow);
      floor.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); follow(e); } });
    }
    followLabel(st);
    const scrub = el.querySelector("#scr-scrub");
    if (scrub) scrub.addEventListener("input", () => {
      pause(st);
      st.t = Number(scrub.value) || 0;
      st.i = rowAt(st, st.t);
      paint(st, true);
    });
    // the court's own buttons (views, sides, replay, full screen): js/hoopscast's wire, redrawing this page
    const stage = el.querySelector("#scr-stage");
    if (stage && window.QBHoops) {
      const parts = window.QBHoops.parts({ d: dOf(st), league: R.league, faces: st.faces });
      if (parts && parts.wire) parts.wire(stage);
    }
    // only while it can be seen: a viewer scrolled away rests
    if (typeof IntersectionObserver === "function") {
      const io = new IntersectionObserver((ents) => { st.visible = ents.some((x) => x.isIntersecting); if (st.visible && st.playing) loop(st); });
      io.observe(el);
    }
  }
  const quiet = (r) => r[KIND] === CHANGE || r[KIND] === START;
  // his play: the man doing it (a try, a free throw, a board, a turnover, a foul), or the other man named on it (the
  // assist on a make, the block on a miss, the steal, the man fouled)
  const TOUCHES = [SHOT, FT, REB, TOV, FOUL];
  const touchOf = (r, p) => p != null && p >= 0 && TOUCHES.includes(r[KIND]) && (r[A] === p || r[B] === p);
  function followLabel(st) {
    const b = st.el && st.el.querySelector('[data-scr="touch"]');
    if (!b) return;
    const who = st.follow != null && (st.sim.roster || [])[st.follow];
    b.hidden = !who;
    b.textContent = who ? `Next: ${lastName(who[0])}` : "Next play";
    b.setAttribute("title", who ? `Jump to ${who[0]}’s next play` : "Jump to his next play");
  }
  function nextShown(st, pred) {
    const rows = st.game.plays;
    for (let j = st.i + 1; j < rows.length; j++) if (pred(rows[j])) return j;
    return rows.length - 1;
  }
  function prevShown(st) {
    const rows = st.game.plays;
    for (let j = st.i - 1; j >= 0; j--) if (!quiet(rows[j])) return j;
    return 0;
  }
  function stepTo(st, j) {
    pause(st);
    st.i = clamp(j, 0, st.game.plays.length - 1);
    st.t = st.game.plays[st.i][T];
    st.hold = 0;
    const s = st.el && st.el.querySelector("#scr-start");
    if (s && st.i > 0 && st.i < st.game.plays.length - 1) s.hidden = true;
    showBanner(st, bannerFor(st, st.i));
    paint(st, true);
  }
  function play(st) {
    if (st.i >= st.game.plays.length - 1) { st.i = -1; st.t = 0; }
    st.playing = true;
    const s = st.el.querySelector("#scr-start"); if (s) s.hidden = true;
    renderControls(st);
    loop(st);
  }
  function pause(st) { st.playing = false; renderControls(st); }
  function renderControls(st) {
    const b = st.el.querySelector('[data-scr="play"]');
    if (b) { b.textContent = st.playing ? "❚❚" : "▶"; b.setAttribute("aria-label", st.playing ? "Pause" : "Play"); }
    const s = st.el.querySelector("#scr-start");
    if (s && !st.playing && st.i >= st.game.plays.length - 1) { s.hidden = false; s.innerHTML = "<span>↻</span>Watch it again"; }
  }

  /* THE CLOCK RUNS. Each frame moves the game on RATE[speed] seconds a second; a buzzer-beater and the final hold the
     game on their banner, a run, a late lead change, a man fouling out and a period's end a little less; the court is
     drawn again when a new play is passed (its ball runs on from the last shot to the next: js/hoopscast liveMarks),
     the scoreboard's clock every frame. */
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
            const bn = bannerFor(st, st.i);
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
  /* What a row says on the banner, if anything: a buzzer-beater, the final, a period's end, overtime's start, a run
     reaching ten unanswered, a lead change in the last five minutes, a man's sixth foul. Read off the rows before it
     (the run, the lead) so a jump to any row says the same. */
  function bannerFor(st, j) {
    const rows = st.game.plays, r = rows[j];
    if (!r) return null;
    const sim = st.sim, k = r[KIND], o = r[SIDE];
    const codes = [sim.away, sim.home], nm = (i) => nameOf(sim, i);
    if (k === END) {
      const sc = scoreOf(r) || [0, 0];
      if (j === rows.length - 1) {
        const tag = st.game.ot ? (st.game.ot > 1 ? `/${st.game.ot}OT` : "/OT") : "";
        const w = sc[1] > sc[0] ? 1 : 0;
        return { side: w, big: true, title: `FINAL${tag}`, sub: `${codes[w]} win ${Math.max(sc[0], sc[1])}–${Math.min(sc[0], sc[1])}` };
      }
      const p = r[PER];
      const tie = sc[0] === sc[1] && p >= R.periods;
      return { side: -1, small: true, title: p === R.periods / 2 ? "HALFTIME" : p === R.periods ? "END OF REGULATION" : `END OF THE ${perWord(p).toUpperCase()}`,
        sub: `${sim.away} ${sc[0]}, ${sim.home} ${sc[1]}${tie ? " · five minutes of overtime next" : ""}` };
    }
    if (k === START && r[PER] > R.periods) {
      return { side: -1, small: true, title: r[PER] === R.periods + 1 ? "OVERTIME" : `${r[PER] - R.periods} OVERTIMES`, sub: "Five more minutes" };
    }
    if (k === SHOT && r[MADE] && (r[FLAG] & F_BUZZER)) {
      return { side: o, big: true, face: r[A], title: "AT THE BUZZER",
        sub: `${nm(r[A])} ${r[ZONE] >= C3 ? "from three" : "scores"} as the ${perShort(r[PER])} clock runs out · ${sim.away} ${r[SA]}, ${sim.home} ${r[SH]}` };
    }
    if (k === FOUL && r[A] >= 0) {
      let n = 0;
      for (let q = 0; q <= j; q++) if (rows[q][KIND] === FOUL && rows[q][A] === r[A]) n++;
      if (n === R.foulOut) {
        return { side: o, small: true, bad: true, face: r[A], title: "FOULED OUT", sub: `${nm(r[A])} picks up his ${n === 5 ? "fifth" : "sixth"} foul` };
      }
    }
    if ((k === SHOT || k === FT) && r[MADE]) {
      const sc = [r[SA], r[SH]];
      // a run: this side's points since the other side last scored
      let run = 0;
      for (let q = j; q >= 0; q--) {
        const x = rows[q];
        if ((x[KIND] === SHOT || x[KIND] === FT) && x[MADE]) {
          if (x[SIDE] !== o) break;
          run += x[PTS];
        }
      }
      const before = run - r[PTS];
      if (run >= 10 && before < 10) return { side: o, small: true, title: `${run}–0 RUN`, sub: `${codes[o]} with ten straight · ${sim.away} ${sc[0]}, ${sim.home} ${sc[1]}` };
      const late = r[PER] >= R.periods && leftIn(r[PER], r[T]) <= 300;
      if (late) {
        const prevSc = lastScore(rows, j - 1);
        const was = Math.sign(prevSc[1] - prevSc[0]), now = Math.sign(sc[1] - sc[0]);
        if (now !== 0 && was !== now) {
          return { side: o, small: true, face: r[A], title: "LEAD CHANGE",
            sub: `${nm(r[A])} puts ${codes[o]} ahead with ${mmss(leftIn(r[PER], r[T]))} left · ${sim.away} ${sc[0]}, ${sim.home} ${sc[1]}` };
        }
      }
    }
    return null;
  }
  function showBanner(st, bn) {
    const el = st.el.querySelector("#scr-banner");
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
  const HOLD = ["#scr-board", ".scr-stagewrap", "#scr-now", "#scr-wp", "#scr-floor", "#scr-cards", "#scr-more"];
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
    // the court, the box scores and the panels when a new play is passed (or a second goes by); the clock every frame
    const heavy = full || st.i !== st.lastI || now - st.lastPaint >= 1000 || !st.parts;
    if (heavy) {
      st.d = dOf(st);
      st.parts = window.QBHoops ? window.QBHoops.parts({ d: st.d, league: R.league, faces: st.faces }) : null;
    }
    const parts = st.parts;
    const board = st.el.querySelector("#scr-board");
    if (board && st.tal) {
      const r = rows[Math.max(0, st.i)] || rows[0];
      const sc = st.i >= 0 ? lastScore(rows, st.i) : [0, 0];
      const T_ = st.tal;
      const fg = [[0, 0], [0, 0]];
      (sim.roster || []).forEach((p, i) => { const x = T_.P.get(i); if (x) { fg[p[1]][0] += x.fgm; fg[p[1]][1] += x.fga; } });
      const over = st.i >= rows.length - 1;
      const per = r ? r[PER] : 1;
      const tag = st.game.ot ? (st.game.ot > 1 ? `/${st.game.ot}OT` : "/OT") : "";
      const clock = over ? `FINAL${tag}` : `${perShort(per)} ${mmss(leftIn(per, st.t))}`;
      const dbl = T_.bonus[0] === 2 || T_.bonus[1] === 2;
      const fouls = over ? "" : `FOULS ${T_.tf[0]}–${T_.tf[1]}${T_.bonus[0] || T_.bonus[1] ? ` · ${dbl ? "DOUBLE BONUS" : "BONUS"} ${[T_.bonus[1] ? sim.away : "", T_.bonus[0] ? sim.home : ""].filter(Boolean).join(" ")}` : ""}`;
      // the side's shooting as a rate: a phone's scoreboard has room for six characters under a name
      const line = (o) => `FG ${fg[o][1] ? Math.round((100 * fg[o][0]) / fg[o][1]) : 0}%`;
      board.innerHTML = `<div class="sg-team a" style="--c:${esc(st.brand[0])}">${KIT.mark(sim.away, 26)}<span><b>${esc(sim.away)}</b><small>${line(0)}</small></span><em>${sc[0]}</em></div>
        <div class="sg-clockbox"><b>${esc(clock)}</b><small>${esc(fouls)}</small></div>
        <div class="sg-team h" style="--c:${esc(st.brand[1])}"><em>${sc[1]}</em><span><b>${esc(sim.home)}</b><small>${line(1)}</small></span>${KIT.mark(sim.home, 26)}</div>`;
    }
    const scrub = st.el.querySelector("#scr-scrub");
    if (scrub) scrub.value = String(Math.round(st.t));
    if (!heavy) return;
    st.lastI = st.i;
    st.lastPaint = now;
    // the court: the live page's, the picture kept across redraws (detail.js gpHoldTake/gpHoldGive)
    const stage = st.el.querySelector("#scr-stage");
    if (stage && parts) {
      const held = typeof gpHoldTake === "function" ? gpHoldTake(stage, `sim:${st.file}`) : null;
      stage.innerHTML = parts.stage || `<div class="card scr-before">The ball goes up when you press play.</div>`;
      if (held && typeof gpHoldGive === "function") gpHoldGive(stage, held);
    }
    const nowEl = st.el.querySelector("#scr-now");
    if (nowEl && parts) nowEl.innerHTML = parts.now || "";
    renderFloor(st);
    renderWP(st);
    renderCards(st, parts);
    renderControls(st);
    if (st.i >= rows.length - 1 || full) renderSummary(st);
    if (KIT && typeof KIT.holdTall === "function") KIT.holdTall(st.el, HOLD, () => holdPage(st));
  }

  /* WHO IS ON THE FLOOR, RIGHT NOW (the sim plays every substitution, so it knows): each side's five with his line so
     far and his fouls, the side's team fouls and the bonus. */
  /* THE GAME IN BRIEF (2026-12-02, as js/simgame.js recapOf): the game shown told in a few sentences — the final, the
     basket that put the winner ahead for good (with the hole it came back from and how often the lead changed hands),
     and each side's leader off the game's own box. Closed under the court until opened: it tells the ending. */
  const SMALL_N = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
  const nWord = (n, one, many) => `${n >= 0 && n < 10 ? SMALL_N[n] : n} ${n === 1 ? one : many || `${one}s`}`;
  const ORDINAL = ["first", "second", "third", "fourth", "fifth", "sixth"];
  const perLong = (p) => (p <= R.periods ? `the ${ORDINAL[p - 1]} ${R.periods === 2 ? "half" : "quarter"}`
    : p === R.periods + 1 ? "overtime" : `the ${ORDINAL[p - R.periods - 1] || `${p - R.periods}th`} overtime`);
  const andList = (xs) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`);
  function recapOf(sim, game) {
    use(sim);
    const rows = (game && game.plays) || [];
    const fa = Number(game && game.away), fh = Number(game && game.home);
    if (!rows.length || !Number.isFinite(fa) || !Number.isFinite(fh) || fa === fh) return "";
    const codes = [sim.away, sim.home], ro = sim.roster || [];
    const w = fh > fa ? 1 : 0, ot = Number(game.ot) || 0;
    // the lead through the game, the winner's side of it
    let pa = 0, ph = 0, prev = 0, worst = 0, took = -1, swaps = 0, sign = 0, first = -1;
    rows.forEach((r, j) => {
      if (r[KIND] !== SHOT && r[KIND] !== FT) return;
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
    const otWord = ot >= 1 ? ` in ${["", "", "double ", "triple "][ot] ?? `${ot} `}overtime${ot > 3 ? "s" : ""}` : "";
    const out = [`${esc(codes[w])} beat ${esc(codes[1 - w])} ${Math.max(fa, fh)}–${Math.min(fa, fh)}${otWord}.`];
    if (took >= 0) {
      const r = rows[took], who = esc(nameOf(sim, r[A]));
      const what = r[KIND] === FT ? `${who}’s free throw` : `${who}’s ${Number(r[PTS]) === 3 ? "three-pointer" : "basket"}`;
      const left = leftIn(r[PER], r[T]);
      const when = left < 1 ? `at the buzzer ending ${perLong(r[PER])}` : `with ${mmss(left)} left in ${perLong(r[PER])}`;
      out.push(took === first ? `${esc(codes[w])} scored first, on ${what} ${when}, and was never caught.`
        : `${esc(codes[w])} ${worst <= -10 ? `came back from ${-worst} points down and ` : ""}went ahead for good on ${what} ${
          when}${swaps >= 2 ? `, after the lead had changed hands ${swaps === 2 ? "twice" : nWord(swaps, "time")}` : ""}.`);
    }
    // each side's leading scorer, and the game's leading rebounder when it is someone else
    const T_ = tally(sim, game, rows.length - 1, rows[rows.length - 1][T]);
    const reb = (x) => (x.oreb || 0) + (x.dreb || 0);
    const best = (f, side) => {
      let b = null;
      T_.P.forEach((x, i) => { if (ro[i] && (side == null || ro[i][1] === side) && (!b || f(x) > f(b[1]))) b = [i, x]; });
      return b;
    };
    const who = (i) => `${esc(nameOf(sim, i))} (${esc(codes[ro[i][1]] || "")})`;
    const lead = [];
    const tops = [w, 1 - w].map((side) => best((x) => x.pts || 0, side)).filter((b) => b && b[1].pts > 0);
    tops.forEach(([i, x]) => {
      const bits = [`${x.pts} points`];
      if (reb(x) >= 8) bits.push(`${reb(x)} rebounds`);
      if ((x.ast || 0) >= 6) bits.push(`${x.ast} assists`);
      lead.push(`${who(i)} had ${andList(bits)}`);
    });
    const glass = best(reb);
    if (glass && reb(glass[1]) >= 10 && !tops.some(([i]) => i === glass[0])) {
      lead.push(`${who(glass[0])} pulled down ${reb(glass[1])} rebounds`);
    }
    if (lead.length) out.push(`${lead.join("; ")}.`);
    return `<p>${out.join(" ")}</p>`;
  }
  const recapBlock = (sim, game) => {
    const r = recapOf(sim, game);
    return r ? `<details class="sg-recap"><summary>The game in brief <small>tells how it ends</small></summary>${r}</details>` : "";
  };
  // nobody on yet (before the tip): the five a side sends out at its next change, so a man can be followed at once
  function nextOn(rows, i, side) {
    for (let j = Math.max(0, i + 1); j < rows.length; j++) {
      if (rows[j][KIND] === CHANGE && rows[j][SIDE] === side) return (rows[j][A] || []).filter((p) => p >= 0);
    }
    return [];
  }
  function renderFloor(st) {
    const el = st.el.querySelector("#scr-floor");
    if (!el || !st.tal) return;
    const sim = st.sim, T_ = st.tal, ro = sim.roster || [];
    const over = st.i >= st.game.plays.length - 1;
    const order = { G: 0, F: 1, C: 2 };
    const col = (side) => {
      const now = T_.on[side] || [];
      const on = (now.length || over ? now : nextOn(st.game.plays, st.i, side)).slice()
        .sort((a, b) => (order[ro[a][2]] ?? 1) - (order[ro[b][2]] ?? 1));
      const rows = on.map((p) => {
        const x = T_.P.get(p) || {};
        const pf = x.pf || 0;
        return `<li data-scr-follow="${p}" role="button" tabindex="0" aria-pressed="${st.follow === p}"${
          st.follow === p ? ' class="on"' : ""} title="Follow ${esc(ro[p][0])}"><span class="srk-pos">${esc(ro[p][2])}</span><b>${esc(ro[p][0])}</b><small>${x.pts || 0} PTS · ${(x.oreb || 0) + (x.dreb || 0)} REB · ${x.ast || 0} AST · ${mmss(x.min || 0)}${
          pf ? ` · <span class="scr-pf${pf >= R.foulOut - 1 ? " hot" : ""}">${pf} PF</span>` : ""}</small></li>`;
      }).join("");
      const tf = T_.tf[side];
      const state = over ? "Final" : !now.length ? "Before the tip"
        : `${tf} team foul${tf === 1 ? "" : "s"}${T_.bonus[1 - side] ? ` · ${bonusWord(T_.bonus[1 - side])}` : ""}`;
      return `<div class="srk-side" style="--c:${esc(st.brand[side])}"><h4>${KIT.mark([sim.away, sim.home][side], 20)} ${esc([sim.away, sim.home][side])}
        <small>${esc(state)}</small></h4><ul>${rows}</ul></div>`;
    };
    el.innerHTML = `<h4 class="srk-ice-h">On the floor <small>the sim plays every substitution</small></h4>${col(0)}${col(1)}${
      picksNowHTML(sim, T_, over)}`;
  }

  /* OUR PICKS IN THIS GAME (2026-12-02, as js/simgame.js picksNowHTML): each pick we post on the game followed through
     the game on the court — his number so far against the line, won once an over clears it or lost once an under
     passes it, the rest at the final. One game of the 10,000: the table under the court keeps each pick's share. */
  const PICK_SUM = { pts: ["pts"], points: ["pts"], reb: ["oreb", "dreb"], rebounds: ["oreb", "dreb"], ast: ["ast"],
    assists: ["ast"], fg3m: ["tpm"], threes: ["tpm"], pra: ["pts", "oreb", "dreb", "ast"],
    pts_reb_ast: ["pts", "oreb", "dreb", "ast"], pts_reb: ["pts", "oreb", "dreb"], pts_ast: ["pts", "ast"],
    reb_ast: ["oreb", "dreb", "ast"], stl: ["stl"], blk: ["blk"], tov: ["tov"], stl_blk: ["stl", "blk"] };
  const nameKey = (n) => String(n || "").toLowerCase().replace(/[^a-z]/g, "");
  function picksNowHTML(sim, T_, done) {
    const ro = sim.roster || [];
    const idx = new Map(ro.map((r, i) => [nameKey(r[0]), i]));
    const rows = (sim.props || []).map((r) => {
      const keys = PICK_SUM[r.market], i = idx.get(nameKey(r.player)), line = Number(r.line);
      if (!keys || i == null || !Number.isFinite(line)) return "";
      const x = (T_ && T_.P.get(i)) || {};
      const v = keys.reduce((a, k) => a + (Number(x[k]) || 0), 0), under = /^(under|no)$/i.test(String(r.side || "").trim());
      const state = v > line ? (under ? "miss" : "hit") : !done ? "" : v === line ? "push" : under ? "hit" : "miss";
      return `<div class="sg-bx-row sg-pk${state ? ` ${state}` : ""}"><small>${esc(`${under ? "Under" : "Over"} ${r.line} ${
        MARKET[r.market] || r.market}`.toUpperCase())}</small><b>${esc(ro[i][0])}</b><span>${v}${
        state === "hit" ? " ✓" : state === "miss" ? " ✗" : ""}</span></div>`;
    }).filter(Boolean);
    return rows.length ? `<div class="sg-bx-title sg-pk-title">OUR PICKS IN THIS GAME</div>${rows.join("")}` : "";
  }

  /* The home side's chance through the game: a dot a minute and at every basket (engine/simcourt.replay `wp`). */
  function renderWP(st) {
    const el = st.el.querySelector("#scr-wp");
    if (!el) return;
    const sim = st.sim, wp = st.game.wp || [];
    if (!wp.length) { el.innerHTML = ""; return; }
    const endT = Math.max(regEnd(), st.end), W = 600, H = 120;
    const pts = wp.filter((p) => p[0] <= st.t + 0.01);
    const cur = pts.length ? pts[pts.length - 1][1] / 1000 : sim.p_home_win;
    const x = (t) => (clamp(t / endT, 0, 1) * W).toFixed(1), y = (w) => ((1 - w / 1000) * H).toFixed(1);
    const line = pts.map((p, i) => `${i ? "L" : "M"}${x(p[0])} ${y(p[1])}`).join(" ");
    const ends = Array.from({ length: R.periods }, (_, k) => (k + 1) * R.len);
    for (let t = regEnd() + R.ot; t <= endT + 1; t += R.ot) ends.push(t);
    const ticks = ends.map((t) => `<line x1="${x(t)}" y1="0" x2="${x(t)}" y2="${H}" class="srk-wp-tick"/>`).join("");
    el.innerHTML = `<div class="sg-wp-head"><span>WIN PROBABILITY</span><span><b style="color:${esc(st.brand[0])}">${esc(sim.away)} ${pct(1 - cur)}</b>
      <b style="color:${esc(st.brand[1])}">${esc(sim.home)} ${pct(cur)}</b></span></div>
      <svg class="srk-wp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="The home side's chance through the game">
        <line x1="0" y1="${H / 2}" x2="${W}" y2="${H / 2}" class="srk-wp-mid"/>${ticks}
        <path d="${line}" class="srk-wp-line"/></svg>`;
  }

  /* THE BOX SCORE, AS THE LIVE PAGE'S IS (Ethan, 2026-12-01: "a full player stat chart ... like what we have for the
     live page"): the team stats and each side's starters and bench, the live page's own cards (detail.js), and the
     shot chart from above with the trends (js/hoopscast), building as the game plays. */
  function renderCards(st, parts) {
    const el = st.el.querySelector("#scr-cards");
    if (!el || !st.d) return;
    const d = st.d, faces = st.faces || {};
    const ts = typeof gpTeamStatsHTML === "function" ? gpTeamStatsHTML(d, R.league) : "";
    const boxes = typeof gpBoxHTML === "function" ? ["away", "home"].map((ha) => gpBoxHTML(d, R.league, faces, ha)).join("") : "";
    el.innerHTML = `${ts}<div class="srk-boxes">${boxes}</div>${parts ? parts.statsExtra || "" : ""}`;
  }

  /* The game so far: the line score, the runs and the leads, and once it is over, the best three players and the
     lineups that played most. */
  function renderSummary(st) {
    const el = st.el.querySelector("#scr-summary");
    if (!el) return;
    const sim = st.sim, rows = st.game.plays, codes = [sim.away, sim.home];
    const upto = Math.min(st.i, rows.length - 1);
    // the line score: each period's points off the score at its end (the one under way so far)
    const byPer = [];
    let prevEnd = [0, 0], cur = 1;
    for (let j = 0; j <= upto; j++) {
      const r = rows[j];
      cur = r[PER];
      if (r[KIND] === END) {
        const sc = scoreOf(r);
        byPer[r[PER] - 1] = [sc[0] - prevEnd[0], sc[1] - prevEnd[1]];
        prevEnd = sc;
      }
    }
    const now = upto >= 0 ? lastScore(rows, upto) : [0, 0];
    if (upto >= 0 && byPer[cur - 1] == null && st.i < rows.length - 1) byPer[cur - 1] = [now[0] - prevEnd[0], now[1] - prevEnd[1]];
    const nPer = Math.max(R.periods, byPer.length);
    const heads = Array.from({ length: nPer }, (_, k) => `<th class="num">${esc(perShort(k + 1))}</th>`).join("");
    const lineRow = (o) => `<tr><td><b>${esc(codes[o])}</b></td>${Array.from({ length: nPer }, (_, k) =>
      `<td class="num">${byPer[k] ? byPer[k][o] : ""}</td>`).join("")}<td class="num"><b>${now[o]}</b></td></tr>`;
    const lineScore = `<section class="sg-panel"><h4>Line score</h4><table class="sg-table"><thead><tr><th></th>${heads}<th class="num">T</th></tr></thead>
      <tbody>${lineRow(0)}${lineRow(1)}</tbody></table></section>`;
    // the runs and the leads
    let lead = 0, changes = 0, ties = 0, runSide = -1, run = 0;
    const best = [0, 0], most = [0, 0];
    let prevSign = 0;
    for (let j = 0; j <= upto; j++) {
      const r = rows[j];
      if (!((r[KIND] === SHOT || r[KIND] === FT) && r[MADE])) continue;
      const o = r[SIDE];
      run = o === runSide ? run + r[PTS] : r[PTS];
      runSide = o;
      if (run > best[o]) best[o] = run;
      lead = r[SH] - r[SA];
      const s = Math.sign(lead);
      if (s === 0 && prevSign !== 0) ties++;
      if (s !== 0 && prevSign !== 0 && s !== prevSign) changes++;
      if (s !== 0) prevSign = s;
      most[1] = Math.max(most[1], lead); most[0] = Math.max(most[0], -lead);
    }
    const flow = [`<li><b>${changes}</b> lead change${changes === 1 ? "" : "s"} and <b>${ties}</b> tie${ties === 1 ? "" : "s"}</li>`,
      ...[0, 1].map((o) => `<li><b style="color:${esc(st.brand[o])}">${esc(codes[o])}</b> led by as many as <b>${most[o]}</b>; their longest run <b>${best[o]}–0</b></li>`)];
    let stars = "", lineups = "";
    if (st.i >= rows.length - 1 && st.tal) {
      const T_ = st.tal, ro = sim.roster || [];
      const score = [];
      // the night's best by the box score's own sum (points, makes and misses, boards, assists, steals, blocks, fouls, turnovers)
      T_.P.forEach((x, i) => {
        if (!ro[i]) return;
        const v = x.pts + 0.4 * x.fgm - 0.7 * x.fga - 0.4 * (x.fta - x.ftm) + 0.7 * x.oreb + 0.3 * x.dreb + x.stl + 0.7 * x.ast
          + 0.7 * x.blk - 0.4 * x.pf - x.tov;
        score.push([v, i]);
      });
      score.sort((a, b) => b[0] - a[0]);
      stars = score.slice(0, 3).map(([, i], n) => {
        const p = ro[i], x = T_.P.get(i);
        const line = `${x.pts} PTS, ${x.oreb + x.dreb} REB, ${x.ast} AST${x.stl + x.blk >= 3 ? `, ${x.stl} STL, ${x.blk} BLK` : ""} · ${x.fgm}-${x.fga} FG`;
        return `<li><span class="srk-star">${"★".repeat(3 - n)}</span><b>${esc(p[0])}</b> <small>${esc(codes[p[1]])} · ${esc(line)}</small></li>`;
      }).join("");
      lineups = lineupsHTML(st);
    }
    el.innerHTML = `<div class="sg-grid">${lineScore}
      <section class="sg-panel"><h4>Runs and leads</h4><ul class="sg-list scr-flow">${flow.join("")}</ul></section>
      ${stars ? `<section class="sg-panel"><h4>Best in the game <small>by the box score's own sum</small></h4><ol class="sg-list srk-stars">${stars}</ol></section>` : ""}
    </div>${lineups}`;
  }

  /* THE FIVES THAT PLAYED MOST (basketball's "who was out against whom"): each side's three most-used lineups in the
     game shown, off the substitutions: their minutes together and the score while they were out there. */
  function lineups(sim, game) {
    const rows = game.plays || [];
    const on = [[], []], since = [0, 0], key = [null, null];
    const M = [new Map(), new Map()];
    const close = (o, t) => {
      if (key[o] == null) return;
      const m = M[o].get(key[o]) || { five: on[o].slice(), secs: 0, pm: 0 };
      m.secs += t - since[o];
      M[o].set(key[o], m);
    };
    rows.forEach((r) => {
      const k = r[KIND], t = r[T], o = r[SIDE];
      if (k === CHANGE) {
        close(o, t);
        on[o] = (r[4] || []).slice();
        key[o] = on[o].slice().sort((a, b) => a - b).join(",");
        since[o] = t;
      } else if (k === END) {
        [0, 1].forEach((q) => { close(q, t); since[q] = t; });
      } else if ((k === SHOT || k === FT) && r[MADE]) {
        [0, 1].forEach((q) => {
          if (key[q] == null) return;
          const m = M[q].get(key[q]) || { five: on[q].slice(), secs: 0, pm: 0 };
          m.pm += q === o ? r[PTS] : -r[PTS];
          M[q].set(key[q], m);
        });
      }
    });
    return [0, 1].map((o) => [...M[o].values()].sort((a, b) => b.secs - a.secs).slice(0, 3));
  }
  function lineupsHTML(st) {
    const sim = st.sim, ro = sim.roster || [], codes = [sim.away, sim.home];
    const L = lineups(sim, st.game);
    const table = (o) => `<section class="sg-panel"><h4>${esc(KIT.teamInfo(codes[o]).nick || codes[o])} lineups <small>the fives that played most together in this game, and the score while they did</small></h4>
      <table class="sg-table"><thead><tr><th>Five</th><th class="num">Time</th><th class="num">+/−</th></tr></thead><tbody>${
        L[o].map((m) => `<tr><td>${m.five.map((p) => esc(lastName((ro[p] || [""])[0]))).join(" · ")}</td><td class="num">${mmss(m.secs)}</td>
          <td class="num ${m.pm > 0 ? "up" : m.pm < 0 ? "down" : ""}">${m.pm > 0 ? "+" : ""}${m.pm}</td></tr>`).join("")}</tbody></table></section>`;
    return `<div class="sg-grid scr-lineups">${table(0)}${table(1)}</div>`;
  }

  // ---- what the 10,000 games said ------------------------------------------------------------------------------
  function renderMore(st) {
    const el = st.el.querySelector("#scr-more");
    if (!el) return;
    el.innerHTML = `<div id="scr-summary"></div>${statsHTML(st)}`;
    renderSummary(st);
  }
  function statsHTML(st) {
    const sim = st.sim, codes = [sim.away, sim.home], [ca, ch] = st.brand;
    use(sim);
    const n = Number(sim.trials || 10000);
    const hw = sim.p_home_win, aw = 1 - hw;
    const spread = Number(sim.spread), total = Number(sim.total);
    const favHome = spread <= 0;
    const coverText = favHome ? `${sim.home} ${spread.toFixed(1)}` : `${sim.away} ${(-spread).toFixed(1)}`;
    const coverP = favHome ? sim.p_home_cover : 1 - sim.p_home_cover;
    const h1 = sim.first_half || {}, q1 = sim.first_quarter || {};
    const lead = (x) => ((x.home || 0) >= (x.away || 0) ? [sim.home, x.home || 0] : [sim.away, x.away || 0]);
    const [h1t, h1p] = lead(h1), [q1t, q1p] = lead(q1);
    const tiles = [
      [`${sim.away} wins`, pct(aw, 1), ca], [`${sim.home} wins`, pct(hw, 1), ch],
      [`${coverText} covers`, pct(coverP, 1), ""], [`Over ${total.toFixed(1)} points`, pct(sim.p_over, 1), ""],
      ["Goes to overtime", pct(sim.p_ot, 1), ""], [`${h1t} leads at the half`, pct(h1p, 1), ""],
      // a quarter's line where the game plays quarters (college plays halves)
      ...(sim.first_quarter ? [[`${q1t} wins the 1st quarter`, pct(q1p, 1), ""]] : []),
      ["A comeback from 15 down", pct(sim.p_comeback, 1), ""],
    ].map(([t, v, c]) => `<div class="sg-tile"${c ? ` style="--c:${esc(c)}"` : ""}><b>${v}</b><small>${esc(t)}</small></div>`).join("");
    // the margins and the totals, as bars
    const hist = sim.margin_hist || [];
    const nh = hist.reduce((a, b) => a + b, 0) || 1, top = Math.max(...hist, 1);
    const shown = st.game.home - st.game.away;
    const bars = hist.map((c, j) => {
      const m = j - 30, col = m > 0 ? ch : m < 0 ? ca : "#9aa";
      return `<span class="sg-bar${m === clamp(shown, -30, 30) ? " here" : ""}" style="height:${(c / top * 100).toFixed(1)}%;--c:${esc(col)}"
        title="${m > 0 ? `${sim.home} by ${m}${m === 30 ? "+" : ""}` : m < 0 ? `${sim.away} by ${-m}${m === -30 ? "+" : ""}` : "Level"}: ${pct(c / nh, 1)}"></span>`;
    }).join("");
    const th = (sim.total_hist || []).slice().sort((a, b) => a[0] - b[0]);
    const tt = Math.max(...th.map(([, c]) => c), 1), ntt = th.reduce((a, [, c]) => a + c, 0) || 1;
    const gameTotal = st.game.home + st.game.away;
    const tbars = th.map(([b, c]) => `<span class="sg-bar${gameTotal >= b && gameTotal < b + 3 ? " here" : ""}" style="height:${(c / tt * 100).toFixed(1)}%;--c:${b + 1.5 > total ? "#4ade80" : "#9aa"}"
        title="${b}–${b + 2} points: ${pct(c / ntt, 1)}"></span>`).join("");
    // the players' ranges
    const range = (l) => (l ? `${l.p50} <small>(${l.p10}–${l.p90})</small>` : "—");
    const mean = (p, k) => ((p.lines || {})[k] || {}).mean || 0;
    const playerRows = (o) => (sim.players || []).filter((p) => p.side === o && mean(p, "min") >= 4).sort((a, b) => mean(b, "pts") - mean(a, "pts")).slice(0, 10)
      .map((p) => `<tr><td><b>${esc(p.name)}</b> <small>${esc(p.pos)}</small></td><td class="num">${mean(p, "min").toFixed(1)}</td>
        <td class="num">${range(p.lines.pts)}</td><td class="num">${range(p.lines.reb)}</td><td class="num">${range(p.lines.ast)}</td>
        <td class="num">${range(p.lines.fg3m)}</td><td class="num">${p.dd != null ? pct(p.dd) : "—"}</td></tr>`).join("");
    const teamTable = (o) => `<section class="sg-panel"><h4>${esc(KIT.teamInfo(codes[o]).nick || codes[o])} in the sim <small>minutes, then points, rebounds, assists and threes (median, 10th–90th), a double-double</small></h4>
      <div class="scr-tw"><table class="sg-table"><thead><tr><th>Player</th><th class="num">MIN</th><th class="num">PTS</th><th class="num">REB</th><th class="num">AST</th><th class="num">3PM</th><th class="num">DD</th></tr></thead>
      <tbody>${playerRows(o)}</tbody></table></div></section>`;
    // the board's picks on this game, counted across the games played
    const props = (sim.props || []).slice().sort((a, b) => (b.hit || 0) - (a.hit || 0));
    const short = (name) => { const w = String(name || "").split(" "); return w.length > 1 ? `${w[0][0]}. ${w.slice(1).join(" ")}` : String(name || ""); };
    const propRows = props.map((r) => {
      const side = String(r.side || "").toLowerCase();
      // a double-double (triple-double) Long Shot is a yes, not a line (engine/simcourtboard.DOUBLES_KIND)
      const counted = { double_double: "Double-double", triple_double: "Triple-double" }[r.market];
      const what = counted ? `${side === "under" || side === "no" ? "No " : ""}${counted}`
        : `${side === "under" || side === "no" ? "Under" : "Over"} ${r.line} ${MARKET[r.market] || r.market}`;
      const tone = r.hit >= 0.55 ? "up" : r.hit < 0.45 ? "down" : "";
      const tag = r.kind === "edge" ? "Edge" : r.kind === "longshot" ? "Long shot" : "Most likely";
      return `<tr><td><b>${esc(short(r.player))}</b> <small>${esc(r.team || "")}</small></td><td>${esc(what)}<small class="sg-kindtag">${tag}</small>${
        window.QBSim && window.QBSim.losesHTML ? window.QBSim.losesHTML(r) : ""}</td>
        <td class="num">${r.hit_prob != null ? pct(r.hit_prob) : "—"}</td><td class="num ${tone}"><b>${pct(r.hit)}</b></td></tr>`;
    }).join("");
    const TICKET = { threes: "Three-leg parlay", twos: "Two-leg parlay" };
    const legWords = (l) => `${short(l.player)} ${/^(under|no)$/i.test(String(l.side || "").trim()) ? "under" : "over"} ${l.line} ${MARKET[l.market] || l.market}`;
    const parlayRows = (sim.parlays || []).map((t) => `<tr><td><b>${esc(`${TICKET[t.kind] || "Parlay"} ${t.n}`)}</b>
        <small class="sg-legs">${(t.legs || []).map((l) => esc(legWords(l))).join(" · ")}</small></td>
        <td class="num">${t.joint != null ? pct(t.joint) : "—"}</td><td class="num"><b>${pct(t.hit)}</b></td><td class="num">${pct(t.apart)}</td></tr>`).join("");
    const mk = sim.market || {};
    const anchors = [mk.p_home != null ? `${sim.home} win ${pct(mk.p_home, 1)} (the books, vig-free)` : "",
      mk.p_over != null ? `over ${total.toFixed(1)} ${pct(mk.p_over, 1)} (the prediction markets)` : "",
      mk.p_cover != null ? `${sim.home} cover ${pct(mk.p_cover, 1)} (the prediction markets; not fitted, the sim says ${pct(sim.p_home_cover, 1)})` : ""].filter(Boolean);
    // the commonest finals (7 December 2026: every league's page carries them; a file played before has none)
    const finals = (sim.finals || []).slice(0, 6).map(([a, h, c]) => `<li><b>${esc(sim.away)} ${a} – ${h} ${esc(sim.home)}</b><span>${pct(c / n, 1)}</span></li>`).join("");
    const pts = sim.points || {}, med = sim.median || {};
    // the one typical score (7 December): the typical game's own final, the list's card's; each side's median before
    const tg = (sim.replays || {}).typical || {};
    const typ = tg.away != null && tg.home != null ? [tg.away, tg.home] : [med.away, med.home];
    return `<div class="sg-said">
      <h4>What the ${n.toLocaleString()} games said</h4>
      <div class="sg-tiles">${tiles}</div>
      ${anchors.length ? `<p class="sg-quiet srk-anchor">Anchored to the market: ${esc(anchors.join("; "))}. About ${Number(sim.pace || 0).toFixed(1)} possessions a side.</p>` : ""}
      <div class="sg-grid">
        <section class="sg-panel"><h4>Final margin <small>each bar a final margin; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each final margin came up">${bars}</div>
          <div class="sg-hist-ax"><span>${esc(codes[0])} by 30+</span><span>level</span><span>${esc(codes[1])} by 30+</span></div>
          <p class="sg-quiet">Our final (the typical game): ${esc(sim.away)} ${typ[0]}, ${esc(sim.home)} ${typ[1]} · average ${Number(pts.away).toFixed(1)}–${Number(pts.home).toFixed(1)}</p></section>
        <section class="sg-panel"><h4>Total points <small>over ${total.toFixed(1)} in green; the shown game is lit</small></h4>
          <div class="sg-hist srk-hist" role="img" aria-label="How often each total came up">${tbars}</div>
          <div class="sg-hist-ax"><span>${th.length ? th[0][0] : ""}</span><span>${total.toFixed(1)}</span><span>${th.length ? th[th.length - 1][0] + 2 : ""}</span></div></section>
        ${finals ? `<section class="sg-panel"><h4>Most common finals <small>a basketball final is a rare thing: each of these is one game in a few hundred</small></h4><ol class="sg-finals">${finals}</ol></section>` : ""}
      </div>
      <div class="sg-grid">${teamTable(0)}${teamTable(1)}</div>
      ${propRows ? `<section class="sg-panel sg-props"><h4>Our picks on this game, across the ${n.toLocaleString()} games
        <small>our chance beside the share of simulated games the pick came in</small></h4>
        <table class="sg-table"><thead><tr><th>Player</th><th>Pick</th><th class="num">Our chance</th><th class="num">In the sim</th></tr></thead><tbody>${propRows}</tbody></table></section>` : ""}
      ${parlayRows ? `<section class="sg-panel sg-props"><h4>This game's parlays, across the ${n.toLocaleString()} games
        <small>our chance for each ticket beside the share of simulated games in which every leg came in; apart: the legs' own shares multiplied</small></h4>
        <table class="sg-table"><thead><tr><th>Ticket</th><th class="num">Our chance</th><th class="num">In the sim</th><th class="num">Apart</th></tr></thead><tbody>${parlayRows}</tbody></table></section>` : ""}
    </div>`;
  }

  window.QBSimCourt = { mount, build, recapOf,
    _test: { kindAvgHTML, kindCount, decode, tally, boxOf, teamStatsOf, stateFor, rowAt, leftIn, perShort, bannerFor, statsHTML, dOf, lineups, use,
      picksNowHTML, renderFloor, touchOf, nextOn, recapOf } };
})();
