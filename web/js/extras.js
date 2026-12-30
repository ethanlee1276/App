/* Qellys Book — the Toolbox, and My Bets' report card.
   ==========================================================================
   Ethan, 2026-10-15, after a brainstorm of sixteen things the site could
   grow next: "do every one for every sport. i want every feature and idea
   u listed done and finished and pushed to the site."

   THE RULE EVERY TOOL HERE KEEPS: none of them changes a pick. A tool
   that shows our number shows the number the board already published, and
   anything that would move a number is measured first, somewhere else,
   before it is allowed to. What lives here is arithmetic on prices the
   reader types, the board's own published fields laid out a new way, and
   the reader's own log read back to them.

   LOADED ON FIRST USE (app.js loadExtras), like js/social.js and
   js/slip.js. It runs in the page's global scope beside app.js and uses
   its helpers (escapeHtml, teamMark, state, mbLoad …) by name, only when
   drawing; the math below uses nothing outside this file, so the tests
   run it alone in Node.

   ONE LISTENER PER EVENT for the whole page, on `data-xc` (a calculator's
   inputs: redo its numbers as the reader types) and `data-xt` (a button).
   Every card is redrawn wholesale, so nothing is bound to an element a
   redraw would orphan, and nothing in the markup is code. */
(function () {
  "use strict";

  // ---- odds math --------------------------------------------------------
  /* American odds to the decimal multiplier, or null for anything that is
     not a price (|odds| under 100, blank, text). */
  function dec(a) {
    const n = Number(String(a == null ? "" : a).replace("−", "-").replace(/[\s+]/g, ""));
    if (!Number.isFinite(n) || Math.abs(n) < 100) return null;
    return n > 0 ? 1 + n / 100 : 1 + 100 / Math.abs(n);
  }
  const implied = (a) => { const d = dec(a); return d ? 1 / d : null; };
  /* A chance (0..1) to the American price that pays it fairly. */
  function toAm(p) {
    if (!(p > 0 && p < 1)) return null;
    return p >= 0.5 ? -Math.round((100 * p) / (1 - p)) : Math.round((100 * (1 - p)) / p);
  }
  /* A decimal multiplier to American. */
  function decToAm(d) {
    if (!(d > 1)) return null;
    return d >= 2 ? Math.round((d - 1) * 100) : -Math.round(100 / (d - 1));
  }
  const amTxt = (n) => (n == null ? "—" : n > 0 ? `+${n}` : n < 0 ? `−${Math.abs(n)}` : "EV");
  const pctTxt = (p, d = 1) => (p == null || !Number.isFinite(p) ? "—" : `${(p * 100).toFixed(d)}%`);
  const ptsTxt = (p) => (p == null ? "—" : `${p >= 0 ? "+" : "−"}${Math.abs(p * 100).toFixed(1)}`);
  const money = (v) => `$${Math.abs(v).toFixed(2).replace(/\B(?=(\d{3})+(?!\d))/g, ",")}`;

  /* Every side of one market, its hold, and the fair chance of each side
     with the hold taken out — multiplicative (each side shrunk by the same
     share) and power (the exponent that makes them sum to one, which leans
     more of the hold onto the long side). Null if any side is not a price
     or there are fewer than two. */
  function noVig(prices) {
    const ps = (prices || []).map(implied);
    if (ps.length < 2 || ps.some((p) => p == null)) return null;
    const sum = ps.reduce((a, b) => a + b, 0);
    const mult = ps.map((p) => p / sum);
    let lo = 0.5, hi = 3;
    for (let i = 0; i < 80; i++) {
      const k = (lo + hi) / 2;
      if (ps.reduce((a, p) => a + Math.pow(p, k), 0) > 1) lo = k; else hi = k;
    }
    const k = (lo + hi) / 2;
    const power = ps.map((p) => Math.pow(p, k));
    return { implied: ps, overround: sum, hold: 1 - 1 / sum, mult, power };
  }

  /* A parlay of up to twelve legs: what it pays, what the prices say it
     hits, and — where the reader gave a chance for every leg — what they
     think it hits and its value. Legs are treated as independent; the card
     says so, because same-game legs are not. */
  function parlay(legs) {
    const ok = (legs || []).filter((l) => dec(l.odds));
    if (ok.length < 2) return null;
    const d = ok.reduce((a, l) => a * dec(l.odds), 1);
    const priced = ok.reduce((a, l) => a * implied(l.odds), 1);
    const mine = ok.every((l) => l.p > 0 && l.p < 1) ? ok.reduce((a, l) => a * l.p, 1) : null;
    return { legs: ok.length, dec: d, american: decToAm(d), priced, mine,
             ev: mine == null ? null : mine * d - 1 };
  }

  /* Kelly's stake for a chance at a price: the fraction of the bankroll,
     full and at the fraction asked for, and zero for a bet with no edge. */
  function kelly(p, odds, frac, roll) {
    const d = dec(odds);
    if (!d || !(p > 0 && p < 1)) return null;
    const b = d - 1;
    const full = (b * p - (1 - p)) / b;
    const f = Math.max(0, full) * (frac > 0 ? frac : 1);
    return { full, stake: f, dollars: roll > 0 ? roll * f : null, ev: p * d - 1, need: 1 / d };
  }

  // ---- seeded draws and the normal ---------------------------------------
  /* A small seeded generator (mulberry32), so a simulation the reader runs
     twice reads the same — and a test can pin it. */
  function rng(seed) {
    let a = (seed >>> 0) || 1;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  /* The normal's CDF (Abramowitz–Stegun 7.1.26 on erf, |error| < 1.5e-7). */
  function phi(z) {
    const x = Math.abs(z) / Math.SQRT2, t = 1 / (1 + 0.3275911 * x);
    const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
    return z >= 0 ? 0.5 * (1 + y) : 0.5 * (1 - y);
  }
  /* Its inverse (Acklam's rational approximation, |error| < 1.2e-9). */
  function phiInv(p) {
    if (!(p > 0 && p < 1)) return p <= 0 ? -Infinity : Infinity;
    const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
    const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
    const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
    const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
    const lo = 0.02425;
    if (p < lo) { const q = Math.sqrt(-2 * Math.log(p)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    if (p > 1 - lo) { const q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
    const q = p - 0.5, r2 = q * q;
    return (((((a[0] * r2 + a[1]) * r2 + a[2]) * r2 + a[3]) * r2 + a[4]) * r2 + a[5]) * q / (((((b[0] * r2 + b[1]) * r2 + b[2]) * r2 + b[3]) * r2 + b[4]) * r2 + 1);
  }

  // ---- the middle finder ----------------------------------------------------
  /* An over at one book and an under at another, on two different numbers.
     When the over's number sits BELOW the under's, a result between them
     wins both bets — the middle — and outside it one wins and one loses.
     The stakes are split so either single win returns the same, which
     makes the outside a fixed small loss (the two holds) or, when the
     prices are generous enough, a fixed profit: an arbitrage.

     The chance of landing in the middle is read off a normal around the
     reader's projection (the midpoint of the two numbers when none is
     given), and a counted stat — catches, shots, strikeouts — is counted
     one result at a time, so a whole number on either line pushes that bet
     rather than winning or losing it. EV is the stake-weighted average over
     every result; the break-even is the middle chance at which EV is zero. */
  function middle(o) {
    const L1 = Number(o.overLine), L2 = Number(o.underLine), S = Number(o.stake) > 0 ? Number(o.stake) : 100;
    const d1 = dec(o.overOdds), d2 = dec(o.underOdds);
    if (!Number.isFinite(L1) || !Number.isFinite(L2) || !d1 || !d2) return null;
    const mu = Number.isFinite(Number(o.mean)) && o.mean !== "" && o.mean != null ? Number(o.mean) : (L1 + L2) / 2;
    const sd = Number(o.sd) > 0 ? Number(o.sd) : Math.max(1, Math.abs(L2 - L1) * 2, Math.abs(mu) * 0.3);
    const s1 = S * d2 / (d1 + d2), s2 = S * d1 / (d1 + d2);
    const ret = s1 * d1;                                       // one bet wins, the other loses
    const pay = (x) => {
      const over = x > L1 ? s1 * d1 : x === L1 ? s1 : 0;
      const under = x < L2 ? s2 * d2 : x === L2 ? s2 : 0;
      return over + under - S;
    };
    let ev = 0, pMid = 0, pPush = 0;
    if (o.counted) {
      const lo = Math.floor(Math.min(L1, L2, mu - 6 * sd)), hi = Math.ceil(Math.max(L1, L2, mu + 6 * sd));
      for (let k = Math.max(0, lo); k <= hi; k++) {
        const pk = phi((k + 0.5 - mu) / sd) - phi((k - 0.5 - mu) / sd);
        ev += pk * pay(k);
        if (k > L1 && k < L2) pMid += pk;
        if (k === L1 || k === L2) pPush += pk;
      }
    } else {
      const a = Math.min(L1, L2), b = Math.max(L1, L2);
      const pin = phi((b - mu) / sd) - phi((a - mu) / sd);
      pMid = L1 < L2 ? pin : 0;
      const mid = L1 < L2 ? 2 * ret - S : L1 > L2 ? -S : ret - S;
      ev = (1 - pin) * (ret - S) + pin * mid;
    }
    const breakeven = L1 < L2 && ret < S ? (S - ret) / ret : null;
    return { stakes: [s1, s2], outside: ret - S, both: 2 * ret - S, pMiddle: pMid, pPush, ev,
             breakeven, arb: ret > S, reverse: L1 > L2, width: L2 - L1, mean: mu, sd };
  }

  // ---- the bankroll simulator --------------------------------------------
  /* Where a staking plan takes a bankroll: PATHS seasons of BETS bets at one
     price and one true chance, each played out bet by bet. Flat stakes a
     fixed amount; percent stakes a share of the bankroll as it stands;
     Kelly stakes the given fraction of what the true chance earns at the
     price. A path that can no longer cover a stake (or falls to a cent) is
     ruined and stops. Returns the ending bankroll's spread, the chance of
     finishing up, of ever being down half, of ruin, the median worst
     drawdown, and the percentile band at twenty checkpoints for a chart. */
  function bankrollSim(o) {
    const start = Number(o.bankroll) > 0 ? Number(o.bankroll) : 1000;
    const n = Math.max(1, Math.min(5000, Math.round(Number(o.bets) || 0)));
    const d = dec(o.price), p = Number(o.hit);
    if (!d || !(p > 0 && p < 1)) return null;
    const paths = Math.max(100, Math.min(5000, Math.round(Number(o.paths) || 2000)));
    const r = rng(o.seed == null ? 7 : o.seed);
    const rule = o.rule || "flat", size = Number(o.size) || 0;
    const kellyF = Math.max(0, ((d - 1) * p - (1 - p)) / (d - 1));
    const marks = 20, at = [];
    for (let i = 1; i <= marks; i++) at.push(Math.max(1, Math.round((i * n) / marks)));
    const atSet = new Map(at.map((v, i) => [v, i]));
    const bands = at.map(() => []);
    const ends = [], dds = [];
    let up = 0, half = 0, ruin = 0;
    for (let k = 0; k < paths; k++) {
      let b = start, peak = start, dd = 0, halfHit = false, dead = false;
      for (let i = 1; i <= n; i++) {
        if (!dead) {
          const stake = rule === "pct" ? b * size / 100 : rule === "kelly" ? b * kellyF * size : size;
          if (b < 0.01 || stake > b + 1e-9) {
            dead = true;                      // can no longer cover the stake
          } else if (stake > 0) {
            b += r() < p ? stake * (d - 1) : -stake;
            peak = Math.max(peak, b);
            dd = Math.max(dd, peak > 0 ? (peak - b) / peak : 0);
            if (b <= start / 2) halfHit = true;
          }
        }
        if (atSet.has(i)) bands[atSet.get(i)].push(b);
      }
      ends.push(b); dds.push(dd);
      if (b > start) up += 1;
      if (halfHit) half += 1;
      if (dead) ruin += 1;
    }
    const q = (arr, f) => { const a = arr.slice().sort((x, y) => x - y); return a[Math.min(a.length - 1, Math.floor(f * a.length))]; };
    return { start, bets: n, paths, ev: p * d - 1, kelly: kellyF,
             median: q(ends, 0.5), p10: q(ends, 0.1), p90: q(ends, 0.9),
             upChance: up / paths, halfChance: half / paths, ruinChance: ruin / paths, medianDrawdown: q(dds, 0.5),
             band: bands.map((v, i) => ({ bet: at[i], p10: q(v, 0.1), p50: q(v, 0.5), p90: q(v, 0.9) })) };
  }

  // ---- the slate sizer (Kelly for bets that move together) ---------------
  /* Kelly sizes ONE bet. Sizing a slate as if each bet were alone over-bets
     it the moment two of them move together — a quarterback's yards and his
     receiver's, two sides of one game — because a bad night takes them both.
     This finds the stakes that grow the bankroll fastest for the slate as a
     whole, exactly rather than by simulation (a simulation's noise is the
     size of a small edge):

       * the outcomes are joined by a one-factor Gaussian copula — each bet
         keeps its own chance exactly, and bets in the same group share a
         common draw with correlation RHO; bets in different groups, or in
         none, are independent;
       * given its group's common draw z a bet wins with chance
         Φ((Φ⁻¹(p) − √ρ·z) / √(1−ρ)), so each group's win/lose patterns are
         an integral over z (a fine grid on ±6σ), and the slate's patterns
         are the groups' multiplied together — every one of the 2ⁿ, n ≤ 8;
       * the stakes climb E[log(1 + Σ fᵢ·rᵢ)] over those patterns by
         projected gradient ascent, never staking more than all of it.

     The answer is then cut to the fraction asked for, as Kelly always
     should be. */
  const MAX_SLATE = 8;
  function slatePatterns(legs, rho) {
    // Each group's own patterns: [{wins: [bool...], p}] over its members.
    const byGroup = new Map();
    legs.forEach((l, i) => {
      const key = l.g || `solo-${i}`;
      if (!byGroup.has(key)) byGroup.set(key, []);
      byGroup.get(key).push(i);
    });
    const Z = [];
    for (let k = -120; k <= 120; k++) Z.push(k / 20);
    const wz = Z.map((z) => Math.exp(-0.5 * z * z));
    const wsum = wz.reduce((a, b) => a + b, 0);
    const parts = [];
    for (const [key, idx] of byGroup) {
      const solo = key.startsWith("solo-") || rho <= 0;
      const pats = [];
      for (let m = 0; m < (1 << idx.length); m++) {
        let pr = 0;
        if (solo && idx.length === 1) {
          pr = (m & 1) ? legs[idx[0]].p : 1 - legs[idx[0]].p;
        } else {
          for (let j = 0; j < Z.length; j++) {
            let q = 1;
            idx.forEach((li, b) => {
              const pw = rho > 0 ? phi((phiInv(legs[li].p) - Math.sqrt(rho) * Z[j]) / Math.sqrt(1 - rho)) : legs[li].p;
              q *= (m >> b) & 1 ? pw : 1 - pw;
            });
            pr += wz[j] * q;
          }
          pr /= wsum;
        }
        pats.push({ m, p: pr });
      }
      parts.push({ idx, pats });
    }
    // The slate's patterns: every combination of the groups' patterns.
    let all = [{ wins: legs.map(() => false), p: 1 }];
    for (const part of parts) {
      const next = [];
      for (const a of all) {
        for (const pt of part.pats) {
          const wins = a.wins.slice();
          part.idx.forEach((li, b) => { wins[li] = Boolean((pt.m >> b) & 1); });
          next.push({ wins, p: a.p * pt.p });
        }
      }
      all = next;
    }
    return all.filter((x) => x.p > 1e-15);
  }
  function slateKelly(bets, o = {}) {
    const legs = (bets || []).map((b) => ({ p: Number(b.p), d: dec(b.odds), g: String(b.group || "").trim().toUpperCase() }))
      .filter((b) => b.p > 0 && b.p < 1 && b.d).slice(0, MAX_SLATE);
    if (!legs.length) return null;
    const rho = Math.max(0, Math.min(0.95, o.rho == null ? 0.3 : Number(o.rho)));
    const frac = Number(o.frac) > 0 ? Number(o.frac) : 0.25;
    const pats = slatePatterns(legs, rho).map((x) => ({ p: x.p, r: x.wins.map((w, i) => (w ? legs[i].d - 1 : -1)) }));
    const growth = (f) => pats.reduce((g, x) => {
      let w = 1;
      for (let i = 0; i < f.length; i++) w += f[i] * x.r[i];
      return g + x.p * Math.log(Math.max(w, 1e-12));
    }, 0);
    const alone = legs.map((l) => Math.max(0, ((l.d - 1) * l.p - (1 - l.p)) / (l.d - 1)));
    let f = alone.slice();
    const t0 = f.reduce((a, b) => a + b, 0);
    if (t0 > 0.95) f = f.map((x) => x * 0.95 / t0);
    let step = 0.2, g0 = growth(f);
    for (let it = 0; it < 2000 && step > 1e-7; it++) {
      const grad = f.map(() => 0);
      for (const x of pats) {
        let w = 1;
        for (let i = 0; i < f.length; i++) w += f[i] * x.r[i];
        w = Math.max(w, 1e-12);
        for (let i = 0; i < f.length; i++) grad[i] += x.p * x.r[i] / w;
      }
      let nf = f.map((v, i) => Math.max(0, v + step * grad[i]));
      const t = nf.reduce((a, b) => a + b, 0);
      if (t > 0.99) nf = nf.map((v) => v * 0.99 / t);
      const g1 = growth(nf);
      if (g1 > g0 + 1e-15) { f = nf; g0 = g1; step *= 1.1; } else step *= 0.5;
    }
    const allLose = pats.filter((x) => x.r.every((v) => v < 0)).reduce((a, x) => a + x.p, 0);
    const indepLose = legs.reduce((a, l) => a * (1 - l.p), 1);
    return { legs: legs.length, rho, frac, alone, joint: f, stake: f.map((x) => x * frac),
             totalAlone: alone.reduce((a, b) => a + b, 0), totalJoint: f.reduce((a, b) => a + b, 0),
             growthJoint: g0, growthAlone: growth(alone.map((x) => Math.min(x, 0.99 / Math.max(1, legs.length)))),
             allLose, indepLose, patterns: pats.length };
  }

  // ---- the strategy lab ------------------------------------------------------
  /* Test a rule against every pick the record has graded, honestly. A rule
     found by looking at the record will always look good on the record —
     that is what looking does — so beside the ROI it says three things a
     backtest usually hides:

       * how wide the ROI really is (a 95% range, from the spread of each
         bet's return on its stake);
       * whether it held in BOTH halves of the time it covers, in order —
         a rule fitted to noise tends to work in one;
       * how often LUCK ALONE does as well: the same bets replayed LUCK_RUNS
         times, each winning exactly as often as its own price says it
         should (a fair price, no edge at all). A rule that pure luck beats a
         third of the time has shown nothing yet. */
  const LUCK_RUNS = 2000;
  const LAB = { rows: null, cols: null, loading: null, failed: false };
  const LAB_COL = (name) => (LAB.cols || []).indexOf(name);
  function labFilter(rows, cols, f = {}) {
    const ix = (n) => cols.indexOf(n);
    const [D, SP, K, SD, O, C, B] = ["day", "sport", "kind", "side", "odds", "claimed", "book"].map(ix);
    return (rows || []).filter((r) => {
      if (f.book && f.book !== "all" && r[B] !== f.book) return false;
      if (f.sport && f.sport !== "all" && r[SP] !== f.sport) return false;
      if (f.kind && f.kind !== "all" && r[K] !== f.kind) return false;
      if (f.side && f.side !== "any" && !String(r[SD] || "").startsWith(f.side === "under" ? "UNDER" : "OVER")) return false;
      const d = dec(r[O]);
      if (f.minOdds != null && d && d < dec(f.minOdds)) return false;    // shorter than the floor
      if (f.maxOdds != null && d && d > dec(f.maxOdds)) return false;    // longer than the ceiling
      if (f.minChance != null && !(r[C] != null && r[C] * 100 >= f.minChance)) return false;
      if (f.maxChance != null && !(r[C] != null && r[C] * 100 <= f.maxChance)) return false;
      if (f.since && String(r[D]) < f.since) return false;
      return true;
    });
  }
  function labStats(rows, cols, seed = 5) {
    const ix = (n) => cols.indexOf(n);
    const [O, R, U, S, C] = ["odds", "result", "units", "staked", "claimed"].map(ix);
    const n = rows.length;
    if (!n) return null;
    let w = 0, l = 0, p = 0, units = 0, staked = 0, peak = 0, dd = 0, run = 0, claimSum = 0, claimN = 0;
    const rets = [], curve = [];
    rows.forEach((r) => {
      if (r[R] === "w") w += 1; else if (r[R] === "l") l += 1; else p += 1;
      units += r[U]; staked += r[S];
      run += r[U]; peak = Math.max(peak, run); dd = Math.max(dd, peak - run);
      curve.push(run);
      if (r[S] > 0) rets.push(r[U] / r[S]);
      if (r[C] != null && r[R] !== "p") { claimSum += r[C]; claimN += 1; }
    });
    const roi = staked > 0 ? units / staked : 0;
    const mean = rets.reduce((a, b) => a + b, 0) / (rets.length || 1);
    const sd = Math.sqrt(rets.reduce((a, b) => a + (b - mean) * (b - mean), 0) / Math.max(1, rets.length - 1));
    const half = Math.floor(n / 2);
    const part = (xs) => { const st = xs.reduce((a, r) => a + r[S], 0); return st > 0 ? xs.reduce((a, r) => a + r[U], 0) / st : null; };
    // Luck: every bet replayed at its own fair price, LUCK_RUNS times.
    const rnd = rng(seed);
    const fair = rows.map((r) => { const d = dec(r[O]); return d ? { q: 1 / d, win: r[S] * (d - 1), lose: -r[S] } : null; });
    let beat = 0;
    for (let k = 0; k < LUCK_RUNS; k++) {
      let u = 0;
      for (let i = 0; i < n; i++) {
        const f = fair[i];
        if (!f || rows[i][R] === "p") continue;
        u += rnd() < f.q ? f.win : f.lose;
      }
      if (u >= units - 1e-9) beat += 1;
    }
    const decided = w + l;
    return { n, w, l, p, units, staked, roi, lo: mean - 1.96 * sd / Math.sqrt(rets.length || 1),
             hi: mean + 1.96 * sd / Math.sqrt(rets.length || 1), drawdown: dd, curve,
             first: part(rows.slice(0, half)), second: part(rows.slice(half)),
             luck: beat / LUCK_RUNS, hit: decided ? w / decided : null, claimed: claimN ? claimSum / claimN : null };
  }
  function curveSVG(curve) {
    if (!curve || curve.length < 2) return "";
    const W = 320, H = 90, pad = 4;
    const hi = Math.max(0, ...curve), lo = Math.min(0, ...curve);
    const X = (i) => pad + (W - 2 * pad) * (i / (curve.length - 1));
    const Y = (v) => H - pad - (H - 2 * pad) * ((v - lo) / ((hi - lo) || 1));
    const path = curve.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join("");
    return `<svg class="xt-band" viewBox="0 0 ${W} ${H}" role="img" aria-label="Running units, ${curve.length} bets">
      <line class="xt-band-start" x1="${pad}" x2="${W - pad}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}"/>
      <path class="xt-band-mid" d="${path}"/></svg>`;
  }
  function labLoad(box) {
    if (LAB.rows || LAB.loading) return;
    LAB.loading = fetch("/api/record/lab", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (d && Array.isArray(d.rows)) { LAB.rows = d.rows; LAB.cols = d.cols; } else LAB.failed = true; })
      .catch(() => { LAB.failed = true; })
      .then(() => { LAB.loading = null; const b = document.querySelector('[data-calc="lab"]'); if (b) calc(b); });
  }
  function labCardHTML() {
    const sel = (name, label, opts) => `<label class="xt-f"><span>${label}</span><select data-xc="${name}">${opts.map(([v, t]) => `<option value="${v}">${t}</option>`).join("")}</select></label>`;
    return calcCard("lab", "Strategy lab", "Test a rule against every pick we have graded — and see how much of what it finds luck alone could have done.",
      `${sel("lb-book", "Book", [["all", "Whole record"], ["edge", "Edge picks"], ["likely", "Most Likely"]])}
       ${sel("lb-sport", "League", [["all", "Every league"], ["nfl", "NFL"], ["cfb", "College football"], ["mlb", "MLB"], ["nba", "NBA"], ["cbb", "College basketball"], ["wnba", "WNBA"], ["nhl", "NHL"], ["ufc", "UFC"]])}
       ${sel("lb-kind", "Kind", [["all", "All kinds"], ["prop", "Props"], ["line", "Game lines"]])}
       ${sel("lb-side", "Side", [["any", "Either"], ["over", "Overs / yes"], ["under", "Unders"]])}
       ${field("Price from", "lb-o1", "", 'placeholder="−250"')}${field("Price to", "lb-o2", "", 'placeholder="+150"')}
       ${field("Our chance from %", "lb-c1", "", 'placeholder="—"')}${field("to %", "lb-c2", "", 'placeholder="—"')}
       <label class="xt-f"><span>Since</span><input data-xc="lb-since" type="date"></label>`);
  }
  // ---- the college upset meter ------------------------------------------
  /* Tonight's college underdogs, from the moneyline cards the board
     already publishes: the dog is the side the market's fair price makes
     less likely; ours is the board's own chance for that side; the gap is
     ours minus the market's. A sharp-anchored card is the sharp book's
     number, not ours, and a game under way has no pre-game read — both are
     left out. Ranked by our chance, so the top is the likeliest upset. */
  function upsets(rows) {
    const out = [], seen = new Set();
    for (const b of rows || []) {
      if (!b || b.market !== "moneyline" || b.sharp_anchored || b.started || b.live) continue;
      const wp = Number(b.win_prob);
      const fair = noVig([b.home_odds, b.away_odds]);
      if (!fair || !(wp > 0 && wp < 1) || !b.home || !b.away) continue;
      const key = `${b.away}@${b.home}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const [fh, fa] = fair.mult;
      if (Math.abs(fh - fa) < 1e-9) continue;
      const home = b.pick_is_home ? wp : 1 - wp;
      const dogHome = fh < fa;
      const ours = dogHome ? home : 1 - home, mkt = dogHome ? fh : fa;
      out.push({ dog: dogHome ? b.home : b.away, fav: dogHome ? b.away : b.home, home: b.home, away: b.away,
                 dogHome, ours, market: mkt, gap: ours - mkt, price: Number(dogHome ? b.home_odds : b.away_odds),
                 kickoff: b.kickoff || "", date: b.date || "" });
    }
    return out.sort((a, b) => b.ours - a.ours || b.gap - a.gap);
  }
  /* The meter's word: our chance and our gap over the market, both. */
  function upsetTier(r) {
    if (r.ours >= 0.4 && r.gap >= 0.05) return ["alert", "Upset alert"];
    if (r.ours >= 0.33) return ["live", "Live dog"];
    return ["long", "Long shot"];
  }

  // ---- the report card --------------------------------------------------
  const BANDS = [["Big favorites", "−200 or shorter", (a) => a <= -200],
                 ["Favorites", "−199 to −101", (a) => a > -200 && a <= -101],
                 ["Near even", "−100 to +149", (a) => a > -101 && a < 150],
                 ["Underdogs", "+150 to +399", (a) => a >= 150 && a < 400],
                 ["Long shots", "+400 and longer", (a) => a >= 400]];
  const MIN_SAY = 20;

  function oddsNum(a) {
    const n = Number(String(a == null ? "" : a).replace("−", "-"));
    return Number.isFinite(n) ? n : null;
  }
  /* The kind of bet, from the log's own words: a ticket of several legs,
     a player prop, or a game line. */
  function kind(b) {
    if (b.src === "slip" && Array.isArray(b.legs) && b.legs.length > 1) return "Parlays";
    const d = String(b.desc || "");
    if (/\bparlay\b|\bsgp\b|same game/i.test(d)) return "Parlays";
    if (typeof mbMarket === "function") {
      const m = mbMarket(d);
      if (m) return m.market === "parlays" ? "Parlays" : m.prop ? "Player props" : "Game lines";
    }
    return /\b(over|under|o\d|u\d)/i.test(d) && /[a-z]{3,} [a-z]{3,}/i.test(d) ? "Player props" : "Game lines";
  }

  /* Wins against what the prices needed. Expected wins are the sum of
     each bet's implied chance (vig in: the break-even the price set), so
     beating it means beating the book's own number, not a coin. The
     spread is the binomial's, so the verdict says when a run is still
     inside ordinary luck. */
  function tally(rows) {
    const dec_ = rows.filter((b) => b.result === "win" || b.result === "loss");
    const n = dec_.length;
    if (!n) return { n: 0 };
    const wins = dec_.filter((b) => b.result === "win").length;
    const ps = dec_.map((b) => implied(b.odds));
    const exp = ps.reduce((a, p) => a + p, 0);
    const sd = Math.sqrt(ps.reduce((a, p) => a + p * (1 - p), 0));
    return { n, wins, hit: wins / n, need: exp / n, exp, z: sd > 0 ? (wins - exp) / sd : 0 };
  }
  function verdict(t) {
    if (!t.n) return ["", "Nothing settled yet."];
    if (t.n < MIN_SAY) return ["", `${t.n} settled — too few to tell skill from a run. The card firms up past ${MIN_SAY}.`];
    if (t.z >= 2) return ["good", "Well above what your prices needed — more than two standard deviations. Keep logging: it holds up or it doesn’t."];
    if (t.z >= 1) return ["good", "Above what your prices needed, but inside the range a good run reaches by luck."];
    if (t.z > -1) return ["", "About what your prices needed — the book’s number has been right about you so far."];
    if (t.z > -2) return ["bad", "Below what your prices needed, though still inside the range a cold run reaches."];
    return ["bad", "Well below what your prices needed — more than two standard deviations. Worth a look at what you bet and where."];
  }
  /* Closing-line value in implied points: the close's chance minus the
     chance your price implied. Positive is a better price than the
     market settled on. */
  function clv(odds, close) {
    const a = implied(odds), c = implied(close);
    return a == null || c == null ? null : c - a;
  }
  function report(bets, ours) {
    const settled = (bets || []).filter((b) => b && ["win", "loss", "push"].includes(b.result) && implied(b.odds) != null);
    const all = tally(settled);
    const group = (keyOf) => {
      const m = new Map();
      for (const b of settled) {
        const k = keyOf(b);
        if (!k) continue;
        if (!m.has(k)) m.set(k, []);
        m.get(k).push(b);
      }
      return [...m.entries()].map(([k, rows]) => ({ key: k, ...tally(rows) })).filter((g) => g.n);
    };
    const bands = BANDS.map(([name, range, test]) => ({ key: name, range,
      ...tally(settled.filter((b) => test(oddsNum(b.odds)))) })).filter((g) => g.n);
    const closes = [];
    for (const b of settled) {
      const mine = b.close != null && b.close !== "" ? clv(b.odds, b.close) : null;
      const theirs = ours && ours[b.id] ? clv(b.odds, ours[b.id].close) : null;
      if (mine != null) closes.push({ id: b.id, v: mine, from: "yours" });
      else if (theirs != null) closes.push({ id: b.id, v: theirs, from: "ours", pick: ours[b.id] });
    }
    const beat = closes.filter((c) => c.v > 0).length;
    return { all, verdict: verdict(all), bands,
             sports: group((b) => String(b.sport || "").toUpperCase() || "Other"),
             kinds: group(kind),
             clv: { n: closes.length, beat, avg: closes.length ? closes.reduce((a, c) => a + c.v, 0) / closes.length : null,
                    ours: closes.filter((c) => c.from === "ours").length, rows: closes },
             asked: settled.filter((b) => b.sport && b.date && b.desc && (b.close == null || b.close === "")).length };
  }

  // ---- drawing ------------------------------------------------------------
  const esc = (s) => (typeof escapeHtml === "function" ? escapeHtml(String(s == null ? "" : s))
    : String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])));
  const mark = (abbr, sport) => (typeof teamMark === "function" ? teamMark(abbr, 26, null, sport) : "");
  const sportNow = () => (typeof state !== "undefined" && state ? state.sport : "") || "";
  const board = () => (typeof state !== "undefined" && state && state.data) || null;

  /* A calculator card: its title, its one-line purpose, its inputs and the
     box its numbers land in. */
  function calcCard(id, title, sub, inputs) {
    return `<section class="xt-card" data-calc="${id}">
      <header class="xt-card-h"><h3>${title}</h3><p>${sub}</p></header>
      <div class="xt-in">${inputs}</div>
      <div class="xt-out" aria-live="polite"></div>
    </section>`;
  }
  const field = (label, name, value, extra = "") =>
    `<label class="xt-f"><span>${label}</span><input data-xc="${name}" inputmode="decimal" value="${esc(value)}" ${extra}></label>`;

  function calculatorsHTML() {
    const roll = (typeof state !== "undefined" && state && state.bankroll) || 1000;
    return `<div class="xt-grid">
      ${calcCard("conv", "Odds converter", "One price, every way it is written.",
        field("Price", "conv-in", "-110", 'placeholder="−110, 2.50 or 45%"'))}
      ${calcCard("vig", "No-vig and hold", "Every side of one market. What the book keeps, and each side’s fair chance with it taken out.",
        `${field("Side 1", "vig-1", "-115")}${field("Side 2", "vig-2", "-105")}${field("Side 3", "vig-3", "", 'placeholder="optional"')}${field("Side 4", "vig-4", "", 'placeholder="optional"')}`)}
      ${calcCard("parlay", "Parlay", "Up to six legs. What it pays and what the prices say it hits; add your own chances to see its value.",
        [1, 2, 3, 4, 5, 6].map((i) => `<div class="xt-leg">${field(`Leg ${i}`, `pl-o${i}`, i < 3 ? "-110" : "", i > 2 ? 'placeholder="odds"' : "")}${field("Your %", `pl-p${i}`, "", 'placeholder="—"')}</div>`).join(""))}
      ${calcCard("kelly", "Kelly stake", "How much of a bankroll a bet earns at your chance — usually less than it feels like, and sometimes nothing.",
        `${field("Your chance %", "ky-p", "55")}${field("Price", "ky-o", "-110")}${field("Bankroll $", "ky-r", String(roll))}
         <label class="xt-f"><span>Fraction</span><select data-xc="ky-f"><option value="1">Full</option><option value="0.5">Half</option><option value="0.25" selected>Quarter</option><option value="0.1">Tenth</option></select></label>`)}
      ${calcCard("ev", "Break-even and value", "What a price needs to hit, and what it is worth at your chance.",
        `${field("Price", "ev-o", "+150")}${field("Your chance %", "ev-p", "42")}${field("Stake $", "ev-s", "100")}`)}
      ${calcCard("mid", "Middle finder", "An over at one book and an under at another on two numbers: the stakes that balance them, the chance a result lands between and wins both, and whether it is worth it.",
        `${field("Over line", "md-l1", "44.5")}${field("Over price", "md-o1", "-110")}${field("Under line", "md-l2", "47.5")}${field("Under price", "md-o2", "-110")}
         ${field("Your projection", "md-mu", "", 'placeholder="midpoint"')}${field("Spread (1 sd)", "md-sd", "13")}${field("Both stakes $", "md-s", "200")}
         <label class="xt-f"><span>Counted stat</span><select data-xc="md-c"><option value="0">No (yards)</option><option value="1">Yes (catches)</option></select></label>`)}
      ${calcCard("roll", "Bankroll simulator", "Where a staking plan takes a bankroll over a run of bets at one price and one true chance — played out two thousand times.",
        `${field("Bankroll $", "br-b", String(roll))}${field("Bets", "br-n", "500")}${field("Price", "br-o", "-110")}${field("True chance %", "br-p", "54")}
         <label class="xt-f"><span>Stake by</span><select data-xc="br-r"><option value="flat">Flat $</option><option value="pct" selected>% of roll</option><option value="kelly">Kelly ×</option></select></label>
         ${field("Size", "br-s", "2", 'placeholder="$, % or fraction"')}`)}
      ${calcCard("slate", "Slate sizer", "Kelly for a slate, not one bet. Bets that move together — one game, one quarterback and that quarterback’s receiver — share a bad night, so they earn less together than each would alone.",
        `${[1, 2, 3, 4, 5, 6].map((i) => `<div class="xt-leg">${field(`Bet ${i} chance %`, `sk-p${i}`, i < 3 ? "56" : "", i > 2 ? 'placeholder="—"' : "")}${field("Price", `sk-o${i}`, i < 3 ? "-110" : "", i > 2 ? 'placeholder="odds"' : "")}${field("Game", `sk-g${i}`, i < 3 ? "A" : "", 'placeholder="A, B …" maxlength="2"')}</div>`).join("")}
         <label class="xt-f"><span>Same-game pull</span><select data-xc="sk-r"><option value="0">None</option><option value="0.15">Light</option><option value="0.3" selected>Usual</option><option value="0.5">Strong</option></select></label>
         <label class="xt-f"><span>Fraction</span><select data-xc="sk-f"><option value="1">Full</option><option value="0.5">Half</option><option value="0.25" selected>Quarter</option><option value="0.1">Tenth</option></select></label>`)}
    </div>`;
  }

  /* The bankroll's percentile band as a small chart: the 10th–90th shaded,
     the median drawn, the starting bankroll a dashed rule. */
  function bandSVG(r) {
    const W = 320, H = 120, pad = 6;
    const pts = [{ bet: 0, p10: r.start, p50: r.start, p90: r.start }].concat(r.band);
    const hi = Math.max(r.start * 1.05, ...pts.map((x) => x.p90)), lo = Math.min(0, ...pts.map((x) => x.p10));
    const X = (b) => pad + (W - 2 * pad) * (b / r.bets), Y = (v) => H - pad - (H - 2 * pad) * ((v - lo) / ((hi - lo) || 1));
    const line = (k) => pts.map((x, i) => `${i ? "L" : "M"}${X(x.bet).toFixed(1)},${Y(x[k]).toFixed(1)}`).join("");
    const area = `${line("p90")}${pts.slice().reverse().map((x) => `L${X(x.bet).toFixed(1)},${Y(x.p10).toFixed(1)}`).join("")}Z`;
    return `<svg class="xt-band" viewBox="0 0 ${W} ${H}" role="img" aria-label="Bankroll from ${money(r.start)}: median ${money(r.median)} after ${r.bets} bets">
      <path class="xt-band-area" d="${area}"/><path class="xt-band-mid" d="${line("p50")}"/>
      <line class="xt-band-start" x1="${pad}" x2="${W - pad}" y1="${Y(r.start).toFixed(1)}" y2="${Y(r.start).toFixed(1)}"/></svg>`;
  }

  const val = (box, k) => {
    const el = box.querySelector(`[data-xc="${k}"]`);
    return el ? String(el.value || "").trim() : "";
  };
  const num = (s) => { const n = Number(String(s).replace("−", "-").replace(/[%$,\s]/g, "")); return Number.isFinite(n) && String(s).trim() !== "" ? n : null; };
  const stat = (k, v, tone = "") => `<div class="xt-stat${tone ? ` ${tone}` : ""}"><span>${k}</span><b>${v}</b></div>`;

  /* Each calculator's numbers, from its own inputs. */
  const CALC = {
    conv(box) {
      const raw = val(box, "conv-in");
      const s = raw.replace("−", "-");
      let d = null;
      if (/%$/.test(s)) { const p = num(s) / 100; if (p > 0 && p < 1) d = 1 / p; }
      else if (/^[+-]?\d{3,}$/.test(s)) d = dec(s);
      else { const n = num(s); if (n != null && n > 1 && n < 100) d = n; else if (n != null) d = dec(n); }
      if (!d) return `<p class="xt-hint">Type an American price (−110, +250), a decimal (2.50) or a chance (45%).</p>`;
      const am = decToAm(d);
      return `<div class="xt-stats">${stat("American", amTxt(am))}${stat("Decimal", d.toFixed(3))}${stat("Implied chance", pctTxt(1 / d))}
        ${stat("$100 returns", money(100 * d))}</div>`;
    },
    vig(box) {
      const prices = [1, 2, 3, 4].map((i) => val(box, `vig-${i}`)).filter((s) => s !== "");
      const r = noVig(prices);
      if (!r) return `<p class="xt-hint">Type at least two sides as American prices.</p>`;
      const tone = r.hold <= 0 ? "good" : r.hold <= 0.03 ? "good" : r.hold <= 0.06 ? "warn" : "bad";
      const word = r.hold <= 0 ? "Under 100% — the sides disagree enough to lock a margin across books."
        : r.hold <= 0.03 ? "A low-hold market: cheap to bet." : r.hold <= 0.06 ? "Ordinary main-line juice."
        : "Prop-level juice: you need a real edge just to break even.";
      return `<div class="xt-stats">${stat("Adds up to", pctTxt(r.overround))}${stat("Book’s hold", pctTxt(r.hold, 2), tone)}</div>
        <p class="xt-note">${word}</p>
        <table class="xt-tbl"><thead><tr><th>Side</th><th>Price</th><th>Implied</th><th>Fair</th><th>Fair price</th></tr></thead><tbody>
        ${prices.map((p, i) => `<tr><td>${i + 1}</td><td>${amTxt(Math.round(num(p)))}</td><td>${pctTxt(r.implied[i])}</td>
          <td><b>${pctTxt(r.mult[i])}</b><small>${pctTxt(r.power[i])} power</small></td><td>${amTxt(toAm(r.mult[i]))}</td></tr>`).join("")}
        </tbody></table>`;
    },
    parlay(box) {
      const legs = [1, 2, 3, 4, 5, 6].map((i) => ({ odds: val(box, `pl-o${i}`), p: (num(val(box, `pl-p${i}`)) || 0) / 100 }))
        .filter((l) => l.odds !== "");
      const r = parlay(legs);
      if (!r) return `<p class="xt-hint">Type at least two legs’ prices.</p>`;
      const noVigEach = r.priced / Math.pow(1.0476, r.legs);
      return `<div class="xt-stats">${stat("Pays", amTxt(r.american))}${stat("$10 returns", money(10 * r.dec))}
          ${stat("Prices say it hits", pctTxt(r.priced))}${r.mine == null ? "" : stat("You say it hits", pctTxt(r.mine), r.ev >= 0 ? "good" : "bad")}</div>
        ${r.ev == null
          ? `<p class="xt-note">With a standard two-way hold taken out of each leg it is worth about ${pctTxt(noVigEach)} — the hold compounds on every leg you add. Add your own chances to see its value.</p>`
          : `<p class="xt-note">At your chances the ticket is worth <b class="${r.ev >= 0 ? "pos" : "neg"}">${ptsTxt(r.ev)}%</b> per dollar.</p>`}
        <p class="xt-fine">Legs are treated as independent. Two legs from one game are not — a quarterback’s yards and that quarterback’s receiver’s move together — which is why books price same-game parlays on their own.</p>`;
    },
    kelly(box) {
      const r = kelly((num(val(box, "ky-p")) || 0) / 100, val(box, "ky-o"), Number(val(box, "ky-f")) || 0.25, num(val(box, "ky-r")) || 0);
      if (!r) return `<p class="xt-hint">Type your chance (1–99%) and a price.</p>`;
      if (r.full <= 0) {
        return `<p class="xt-note"><b class="neg">No bet.</b> This price needs ${pctTxt(r.need)} and you give it ${pctTxt((num(val(box, "ky-p")) || 0) / 100)}. Kelly’s stake for a bet with no edge is zero.</p>`;
      }
      return `<div class="xt-stats">${stat("Value", `${ptsTxt(r.ev)}%`, "good")}${stat("Full Kelly", pctTxt(r.full, 2))}
        ${stat("Your stake", pctTxt(r.stake, 2))}${r.dollars == null ? "" : stat("In dollars", money(r.dollars))}</div>
        <p class="xt-fine">Full Kelly assumes your chance is exactly right, and it never is. Half of it keeps three quarters of the growth and half the swing; a quarter keeps a little under half the growth and a quarter of the swing.</p>`;
    },
    ev(box) {
      const d = dec(val(box, "ev-o"));
      if (!d) return `<p class="xt-hint">Type a price.</p>`;
      const p = (num(val(box, "ev-p")) || 0) / 100, s = num(val(box, "ev-s")) || 100;
      const ev = p > 0 && p < 1 ? p * d - 1 : null;
      return `<div class="xt-stats">${stat("Needs to hit", pctTxt(1 / d))}${stat("Wins", money(s * (d - 1)))}
        ${ev == null ? "" : stat("Worth", `${ev >= 0 ? "+" : "−"}${money(s * Math.abs(ev))}`, ev >= 0 ? "good" : "bad")}</div>
        ${ev == null ? "" : `<p class="xt-note">At ${pctTxt(p)} the bet ${ev >= 0 ? "earns" : "loses"} ${pctTxt(Math.abs(ev))} of the stake on average${ev >= 0 ? "" : " — the price wants more than you give it"}.</p>`}`;
    },
  };
  CALC.lab = function (box) {
    if (!LAB.rows) {
      if (LAB.failed) return `<p class="xt-hint">The record could not be read just now — try again in a minute.</p>`;
      labLoad(box);
      return `<p class="xt-hint">Reading the record…</p>`;
    }
    const f = { book: val(box, "lb-book"), sport: val(box, "lb-sport"), kind: val(box, "lb-kind"), side: val(box, "lb-side"),
                minOdds: val(box, "lb-o1") === "" ? null : val(box, "lb-o1"), maxOdds: val(box, "lb-o2") === "" ? null : val(box, "lb-o2"),
                minChance: num(val(box, "lb-c1")), maxChance: num(val(box, "lb-c2")), since: val(box, "lb-since") };
    const rows = labFilter(LAB.rows, LAB.cols, f);
    const r = labStats(rows, LAB.cols);
    if (!r) return `<p class="xt-hint">No graded pick fits that rule.</p>`;
    const roiTxt = (x) => (x == null ? "—" : `${x >= 0 ? "+" : "−"}${Math.abs(x * 100).toFixed(1)}%`);
    const thin = r.n < 100;
    const both = r.first != null && r.second != null && Math.sign(r.first) === Math.sign(r.second);
    const luckWord = r.luck <= 0.05 ? `<b class="pos">Luck rarely does this well</b> — only ${pctTxt(r.luck, 0)} of fair-price replays matched it.`
      : r.luck <= 0.2 ? `Luck matches it ${pctTxt(r.luck, 0)} of the time — promising, not proven.`
      : `<b class="neg">Luck alone does this well ${pctTxt(r.luck, 0)} of the time</b> — nothing shown yet.`;
    return `<div class="xt-stats">${stat("Bets", r.n.toLocaleString())}${stat("Record", `${r.w}-${r.l}${r.p ? `-${r.p}` : ""}`)}
        ${stat("Units", `${r.units >= 0 ? "+" : "−"}${Math.abs(r.units).toFixed(2)}`, r.units >= 0 ? "good" : "bad")}
        ${stat("ROI", roiTxt(r.roi), r.roi >= 0 ? "good" : "bad")}${stat("95% range", `${roiTxt(r.lo)} to ${roiTxt(r.hi)}`)}
        ${stat("Worst drop", `−${r.drawdown.toFixed(2)}u`, "bad")}</div>
      ${curveSVG(r.curve)}
      <p class="xt-note">${luckWord} ${both ? `It made money in both halves of its time (${roiTxt(r.first)}, then ${roiTxt(r.second)}).`
        : `The halves disagree (${roiTxt(r.first)}, then ${roiTxt(r.second)}) — the kind of split a rule fitted to noise shows.`}
        ${thin ? " Under a hundred bets: read it as a lead, not a finding." : ""}</p>
      ${r.claimed != null ? `<p class="xt-fine">We said these would hit ${pctTxt(r.claimed)}; they hit ${pctTxt(r.hit)}.</p>` : ""}
      <p class="xt-fine">Every pick the record graded since ${esc((LAB.rows[0] || [])[LAB_COL("day")] || "it began")}, at the price we posted. A rule you found by looking will look good here; the luck check and the halves are what keep it honest.</p>`;
  };

  CALC.mid = function (box) {
    const r = middle({ overLine: num(val(box, "md-l1")), overOdds: val(box, "md-o1"), underLine: num(val(box, "md-l2")),
                       underOdds: val(box, "md-o2"), mean: val(box, "md-mu") === "" ? null : num(val(box, "md-mu")),
                       sd: num(val(box, "md-sd")), stake: num(val(box, "md-s")), counted: val(box, "md-c") === "1" });
    if (!r) return `<p class="xt-hint">Type both lines and both prices.</p>`;
    const word = r.arb ? `<b class="pos">An arbitrage.</b> Either single win returns more than both stakes — a locked ${money(r.outside)} whatever happens${r.width > 0 ? `, and ${money(r.both)} if it lands between` : ""}.`
      : r.reverse ? `<b class="neg">The gap runs the wrong way.</b> The over's number is above the under's, so a result between them loses both bets.`
      : r.width === 0 ? `Same number at both books: a hedge, not a middle. It costs ${money(-r.outside)} whatever happens.`
      : `${r.ev >= 0 ? `<b class="pos">Worth it</b>` : `<b class="neg">Not worth it</b>`} at this spread: it lands between ${pctTxt(r.pMiddle)} of the time and needs ${pctTxt(r.breakeven)} to break even.`;
    return `<div class="xt-stats">${stat("Over stake", money(r.stakes[0]))}${stat("Under stake", money(r.stakes[1]))}
        ${stat("Outside", `${r.outside >= 0 ? "+" : "−"}${money(r.outside)}`, r.outside >= 0 ? "good" : "")}
        ${r.width > 0 ? stat("Lands between", `${r.both >= 0 ? "+" : "−"}${money(r.both)}`, "good") : ""}
        ${stat("Chance between", pctTxt(r.pMiddle))}${stat("Worth", `${r.ev >= 0 ? "+" : "−"}${money(r.ev)}`, r.ev >= 0 ? "good" : "bad")}</div>
      <p class="xt-note">${word}</p>
      <p class="xt-fine">The chance is a normal around ${r.mean.toFixed(1)} with a spread of ${r.sd.toFixed(1)}${val(box, "md-c") === "1" ? ", counted one result at a time, so a whole-number line pushes" : ""}. A player's own spread is on the pick page; a game total's is about 13 in the NFL and 18 in college.</p>`;
  };
  CALC.roll = function (box) {
    const rule = val(box, "br-r") || "pct";
    const r = bankrollSim({ bankroll: num(val(box, "br-b")), bets: num(val(box, "br-n")), price: val(box, "br-o"),
                            hit: (num(val(box, "br-p")) || 0) / 100, rule, size: num(val(box, "br-s")) });
    if (!r) return `<p class="xt-hint">Type a price and a true chance (1–99%).</p>`;
    const edge = r.ev >= 0;
    return `<div class="xt-stats">${stat("Middle outcome", money(r.median), r.median >= r.start ? "good" : "bad")}
        ${stat("Bad run (1 in 10)", money(r.p10), "bad")}${stat("Good run (1 in 10)", money(r.p90), "good")}
        ${stat("Finish up", pctTxt(r.upChance, 0))}${stat("Down half at some point", pctTxt(r.halfChance, 0), r.halfChance > 0.2 ? "bad" : "")}
        ${stat("Wiped out", pctTxt(r.ruinChance, 0), r.ruinChance > 0.05 ? "bad" : "")}</div>
      ${bandSVG(r)}
      <p class="xt-note">${edge ? `Each bet is worth ${ptsTxt(r.ev)}% at this chance; the typical worst drop along the way is ${pctTxt(r.medianDrawdown, 0)} from a high.`
        : `<b class="neg">No edge:</b> at this chance the price takes ${pctTxt(-r.ev)} of every dollar, and no staking plan turns that around.`}
        ${rule === "kelly" ? ` Kelly's full stake here is ${pctTxt(r.kelly, 2)} of the bankroll.` : ""}</p>
      <p class="xt-fine">${r.paths.toLocaleString()} runs of ${r.bets.toLocaleString()} bets, every bet at the same price and chance. Real chances are never known exactly — the band is wider in life.</p>`;
  };
  CALC.slate = function (box) {
    const bets = [1, 2, 3, 4, 5, 6].map((i) => ({ p: (num(val(box, `sk-p${i}`)) || 0) / 100, odds: val(box, `sk-o${i}`), group: val(box, `sk-g${i}`) }))
      .filter((b) => b.odds !== "" && b.p > 0);
    const r = slateKelly(bets, { rho: Number(val(box, "sk-r")), frac: Number(val(box, "sk-f")) || 0.25 });
    if (!r) return `<p class="xt-hint">Type each bet's chance and price; give bets from one game the same letter.</p>`;
    const kept = bets.filter((b) => b.p > 0 && b.p < 1 && dec(b.odds));
    const rows = kept.map((b, i) => `<tr><td>${i + 1}${b.group ? ` <small>${esc(String(b.group).toUpperCase())}</small>` : ""}</td>
      <td>${pctTxt(r.alone[i], 2)}</td><td><b>${pctTxt(r.joint[i], 2)}</b></td><td>${pctTxt(r.stake[i], 2)}</td></tr>`).join("");
    const cut = r.totalAlone > 0 ? 1 - r.totalJoint / r.totalAlone : 0;
    return `<table class="xt-tbl"><thead><tr><th>Bet</th><th>Alone</th><th>Together</th><th>Your stake</th></tr></thead><tbody>${rows}</tbody></table>
      <div class="xt-stats">${stat("Slate stakes", pctTxt(r.totalJoint * r.frac, 2))}${stat("Every bet loses", pctTxt(r.allLose, 1), r.allLose > r.indepLose + 0.01 ? "bad" : "")}
        ${stat("Growth per slate", `${(r.growthJoint * 100).toFixed(2)}%`, r.growthJoint > 0 ? "good" : "")}</div>
      <p class="xt-note">${cut > 0.02 ? `Taken together the slate earns ${pctTxt(cut, 0)} less than the bets would sized one at a time — ${r.allLose > r.indepLose + 0.01 ? `the same-game bets lose together ${pctTxt(r.allLose, 1)} of the time, not ${pctTxt(r.indepLose, 1)}` : "the stakes overlap"}.`
        : "These bets barely overlap: sizing them together changes little."}</p>
      <p class="xt-fine">"Alone" is each bet's own Kelly; "Together" is the full-Kelly stakes that grow the bankroll fastest for the whole slate, computed over every way it can land (${r.patterns}). Your stake is that, cut to the fraction you chose.</p>`;
  };
  function calc(box) {
    const f = CALC[box.dataset.calc];
    const out = box.querySelector(".xt-out");
    if (f && out) out.innerHTML = f(box);
  }

  /* The college upset meter, from the college board in hand. */
  function upsetsHTML(d) {
    const rows = upsets((d && d.game_bets) || []);
    const head = `<header class="xt-card-h"><h3>Upset meter</h3><p>Every college underdog on the board, ranked by
      our chance it wins outright, beside the chance the market’s price gives it with the hold taken out.</p></header>`;
    if (!rows.length) {
      const locked = d && d.locked && d.locked.game_bets;
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">${locked
        ? `The meter reads the board’s college game cards, which come with a membership — <a href="#paywall">see the plans</a>.`
        : "No college moneylines on the board yet — the meter fills when the week’s prices post."}</p></section>`;
    }
    const li = rows.slice(0, 25).map((r) => {
      const [tone, word] = upsetTier(r);
      return `<li class="xt-up t-${tone}">
        <div class="xt-up-t">${mark(r.dog, "cfb")}<div><b>${esc(r.dog)}</b><span>${r.dogHome ? "vs" : "at"} ${esc(r.fav)} · ${amTxt(r.price)}</span></div>
          <em class="xt-pill t-${tone}">${word}</em></div>
        <div class="xt-meter" role="img" aria-label="Our chance ${pctTxt(r.ours, 0)}, market ${pctTxt(r.market, 0)}">
          <i style="width:${(r.ours * 100).toFixed(1)}%"></i><u style="left:${(r.market * 100).toFixed(1)}%"></u></div>
        <div class="xt-up-n"><span>Ours <b>${pctTxt(r.ours, 0)}</b></span><span>Market <b>${pctTxt(r.market, 0)}</b></span>
          <span class="${r.gap >= 0 ? "pos" : "neg"}">${ptsTxt(r.gap)} pts</span></div>
      </li>`;
    }).join("");
    return `<section class="xt-card xt-wide">${head}<ul class="xt-ups">${li}</ul>
      <p class="xt-fine">Context, not a pick. College game cards are priced from our ratings and shown, never staked, and the
      meter is that same published number — it moves nothing on the board. The fill is ours; the tick is the market’s.</p></section>`;
  }

  // ---- basketball: tonight's schedule spots, and what if he sits ---------
  /* A spot's words, from the build's flags (engine/nba/schedspots). Tone:
     "bad" for the ones the minutes model already reads as a cost, "warn"
     for the context that moves nothing. */
  function spotChips(t) {
    const out = [];
    for (const f of t.flags || []) {
      if (f === "b2b_home") out.push(["bad", "Back-to-back"]);
      else if (f === "3in4") out.push(["bad", "3 in 4 nights"]);
      else if (f === "4in6_road") out.push(["bad", "4 in 6 nights"]);
      else if (f === "long_trip") out.push(["warn", `${Number(t.miles || 0).toLocaleString("en-US")} mi from ${t.from}`]);
      else if (f === "clock") out.push(["warn", `Clock ${t.tz_shift > 0 ? "+" : "−"}${Math.abs(t.tz_shift)} h`]);
      else if (f === "altitude") out.push(["warn", "Up to altitude"]);
      else if (f === "blowout") out.push(["warn", "Blowout watch"]);
    }
    return out;
  }
  function spotsHTML(d) {
    const sport = sportNow();
    const rows = ((d && d.schedule_spots) || []).slice()
      .sort((a, b) => spotChips(b.teams.home).length + spotChips(b.teams.away).length
                    - spotChips(a.teams.home).length - spotChips(a.teams.away).length);
    const head = `<header class="xt-card-h"><h3>Schedule spots</h3><p>Tonight’s games, each side’s rest, the trip
      from its last arena, the clock it crossed, the altitude and the blowout watch.</p></header>`;
    if (!rows.length) {
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">No games on the board tonight — the spots fill with the slate.</p></section>`;
    }
    const side = (t) => `<div class="xt-sp-t">${mark(t.team, sport)}<b>${esc(t.team)}</b><span>${esc(t.rest_word || "")}</span>
      <span class="xt-chips">${spotChips(t).map(([tone, w]) => `<em class="xt-chip t-${tone}">${esc(w)}</em>`).join("")}</span></div>`;
    const li = rows.map((g) => `<li class="xt-sp">
      <div class="xt-sp-h"><b>${esc(g.away)} @ ${esc(g.home)}</b><span>${esc(g.arena || "")}${g.feet != null ? ` · ${Number(g.feet).toLocaleString("en-US")} ft` : ""}</span>
        ${g.spread != null ? `<span>${esc(g.home)} ${g.spread > 0 ? "+" : g.spread < 0 ? "−" : ""}${Math.abs(g.spread)}</span>` : ""}</div>
      ${side(g.teams.away)}${side(g.teams.home)}</li>`).join("");
    return `<section class="xt-card xt-wide">${head}<ul class="xt-sps">${li}</ul>
      <p class="xt-fine">Context, not a price. The minutes model already reads the rest it was fitted on (rested, a day
      off, the back-to-back); the trip, the clock, the altitude and the blowout watch move nothing until a measurement
      says they should.</p></section>`;
  }

  const WI_STATS = [["min", "Minutes"], ["pts", "Points"], ["reb", "Rebounds"], ["ast", "Assists"]];
  function whatifHTML(d) {
    const sport = sportNow();
    const tonight = [...new Set(((d && d.schedule_spots) || (d && d.games) || []).flatMap((g) => [g.away, g.home]).filter(Boolean))];
    const every = typeof teamsForSport === "function" ? Object.keys(teamsForSport(sport) || {}) : [];
    const teams = tonight.length ? tonight : every;
    return `<section class="xt-card xt-wide" data-xw-league="${esc(sport)}">
      <header class="xt-card-h"><h3>What if a player sits</h3><p>Pick a club and a player in its rotation: in the games that player missed for
        this club, how each teammate’s share of the minutes, points, rebounds and assists moved against the games the player played.</p></header>
      <div class="xt-in">
        <label class="xt-f"><span>${tonight.length ? "Tonight’s clubs" : "Club"}</span><select data-xw="team"><option value="">Pick a club</option>${
          teams.map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("")}</select></label>
        <label class="xt-f"><span>If this man sits</span><select data-xw="player" disabled><option value="">Pick a club first</option></select></label>
      </div>
      <div class="xt-wi-out" aria-live="polite"></div>
      <p class="xt-fine">Evidence only: the board’s numbers do not move for it. A share is of the team’s total that night,
        so pace cancels; a game missed is read from the box score, not a report; the games before the player joined the club
        don’t count as sitting.</p>
    </section>`;
  }
  function whatifOut(r, stat) {
    if (!r || r.error) return `<p class="xt-hint">${esc((r && r.error) || "Nothing came back.")}</p>`;
    const s = (r.stats || {})[stat];
    if (!s) return "";
    const chips = WI_STATS.map(([k, w]) => `<button type="button" class="xt-tab${k === stat ? " on" : ""}" data-xt="wi-stat" data-arg="${k}">${w}</button>`).join("");
    const warn = s.enough ? "" : `<p class="xt-verdict bad">Missed ${s.n_out} game${s.n_out === 1 ? "" : "s"} for this club since ${esc(r.since || "")} —
      under ${r.floor}, so what follows is the shape, not evidence.</p>`;
    const rows = (s.rows || []).map((x) => `<tr><td>${esc(x.player)}</td><td>${pctTxt(x.with)}</td><td>${pctTxt(x.without)}</td>
      <td class="${x.delta >= 0 ? "pos" : "neg"}">${ptsTxt(x.delta)}</td><td>${x.n_with}/${x.n_without}</td></tr>`).join("");
    return `<div class="xt-tabs">${chips}</div>
      <p class="xt-note">${esc(r.player)}: ${s.n_played} game${s.n_played === 1 ? "" : "s"} played, ${s.n_out} missed for ${esc(r.team)} since ${esc(r.since || "")}.</p>
      ${warn}${rows ? `<table class="xt-tbl"><thead><tr><th>Teammate</th><th>With</th><th>Without</th><th>±</th><th>Games</th></tr></thead><tbody>${rows}</tbody></table>`
        : `<p class="xt-hint">No teammate played enough games on both sides to compare.</p>`}`;
  }
  async function whatifAsk(box, player) {
    const league = box.dataset.xwLeague, team = (box.querySelector('[data-xw="team"]') || {}).value || "";
    const out = box.querySelector(".xt-wi-out"), sel = box.querySelector('[data-xw="player"]');
    if (!team) return;
    if (out) out.innerHTML = `<p class="xt-hint">Reading the box scores…</p>`;
    try {
      const q = new URLSearchParams({ league, team, ...(player ? { player } : {}) });
      const res = await fetch(`/api/hoops/whatif?${q}`);
      const r = res.ok ? await res.json() : null;
      if (!r) throw new Error("no answer");
      if (!player) {
        sel.innerHTML = `<option value="">Pick a man</option>${(r.rotation || []).map((p) =>
          `<option value="${esc(p.player)}">${esc(p.player)} · ${p.minutes} min</option>`).join("")}`;
        sel.disabled = !(r.rotation || []).length;
        if (out) out.innerHTML = (r.rotation || []).length ? "" : `<p class="xt-hint">No games stored for ${esc(team)} yet.</p>`;
        return;
      }
      box._wi = r;
      if (out) out.innerHTML = whatifOut(r, box._wiStat || "min");
    } catch (e) {
      if (out) out.innerHTML = `<p class="xt-hint">The box scores could not be read just now.</p>`;
    }
  }

  // ---- hockey: the goalie board and the line matchups --------------------
  const SOURCE_WORD = { confirmed: ["good", "Confirmed"], probable: ["warn", "Probable"], "recent starts": ["", "Our guess"] };
  /* Tonight's starting goalies off each game's tape, best goals saved
     above expected first; a goalie with no number yet sorts last. */
  function goalies(d) {
    const out = [];
    for (const g of (d && d.games) || []) {
      const t = g.nhl_tape;
      if (!t || !t.sides) continue;
      for (const [team, opp] of [[g.away, g.home], [g.home, g.away]]) {
        const s = t.sides[team], o = t.sides[opp];
        if (!s || !s.starter) continue;
        out.push({ team, opp, home: team === g.home, goalie: s.starter, sure: !!s.starter_sure,
                   source: s.starter_source || "", sv: s.starter_sv, gsax: s.starter_gsax, share: s.starter_share,
                   b2b: !!s.b2b, faces: o && o.xg != null ? o.xg : null,
                   backup: s.likely_backup || "", backupRate: s.likely_backup_rate == null ? null : s.likely_backup_rate });
      }
    }
    return out.sort((a, b) => (b.gsax == null ? -1e9 : b.gsax) - (a.gsax == null ? -1e9 : a.gsax));
  }
  function goaliesHTML(d) {
    const sport = sportNow();
    const rows = goalies(d);
    const head = `<header class="xt-card-h"><h3>Goalie board</h3><p>Tonight’s starters, best goals saved above expected
      first: whether the club has named them, the save rate, the share of the starts and what the shooters they face are
      expected to score.</p></header>`;
    if (!rows.length) {
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">No starters on the board yet — they fill with the slate.</p></section>`;
    }
    const li = rows.map((r) => {
      const [tone, word] = SOURCE_WORD[r.source] || (r.sure ? ["good", "Expected"] : ["", "Unsure"]);
      // The night after he started: who usually takes it (measured, the NHL lab).
      const backup = r.backup ? `<small class="xt-gk-backup">Started last night · ${esc(r.backup)} starts
        ${r.backupRate == null ? "most" : pctTxt(r.backupRate, 0)} of these nights</small>` : "";
      return `<tr><td><span class="xt-gk">${mark(r.team, sport)}<span><b>${esc(r.goalie)}</b><small>${esc(r.team)} ${r.home ? "vs" : "at"} ${esc(r.opp)}</small>${backup}</span></span></td>
        <td><em class="xt-chip t-${tone || "none"}">${word}</em>${r.b2b ? ` <em class="xt-chip t-bad">B2B</em>` : ""}</td>
        <td>${r.gsax == null ? "—" : `<b class="${r.gsax >= 0 ? "pos" : "neg"}">${r.gsax > 0 ? "+" : r.gsax < 0 ? "−" : ""}${Math.abs(r.gsax).toFixed(1)}</b>`}</td>
        <td>${r.sv == null ? "—" : Number(r.sv).toFixed(3).replace(/^0/, "")}</td>
        <td>${r.share == null ? "—" : pctTxt(r.share, 0)}</td>
        <td>${r.faces == null ? "—" : Number(r.faces).toFixed(2)}</td></tr>`;
    }).join("");
    return `<section class="xt-card xt-wide">${head}<div class="xt-scroll"><table class="xt-tbl xt-gk-tbl"><thead><tr><th>Goalie</th><th>Named</th>
      <th>GSAx</th><th>Save %</th><th>Starts</th><th>Faces</th></tr></thead><tbody>${li}</tbody></table></div>
      <p class="xt-fine">GSAx: goals saved above what our shot model expected on the shots faced, over the recent games.
      Save % is regressed toward the league, as the board prices it. “Faces” is the opponent’s expected goals tonight. The
      board already prices every one of these; this lays them side by side.</p></section>`;
  }
  /* One team's units, its forward lines then its pairs, each with its
     on-ice expected goals at even strength. */
  function unitsHTML(team, lines) {
    const row = (u, i, pre) => {
      const n = (u.att_for || 0) + (u.att_against || 0);
      return `<tr><td><b>${pre}${i + 1}</b> <small>${(u.players || []).map((p) => esc(String(p).split(" ").slice(-1)[0])).join(" · ")}</small></td>
        <td>${u.xgf == null ? "—" : Number(u.xgf).toFixed(2)}</td><td>${u.xga == null ? "—" : Number(u.xga).toFixed(2)}</td>
        <td>${u.xgf_pct == null ? "—" : `<b class="${u.xgf_pct >= 0.5 ? "pos" : "neg"}">${pctTxt(u.xgf_pct, 0)}</b>`}</td>
        <td>${u.att_for == null ? "—" : n}</td><td>${u.together == null ? "—" : pctTxt(u.together, 0)}</td></tr>`;
    };
    const f = (lines.forwards || []).map((u, i) => row(u, i, "F")).join("");
    const dd = (lines.defence || []).map((u, i) => row(u, i, "D")).join("");
    return `<div class="xt-split"><h4>${esc(team)}</h4><div class="xt-scroll"><table class="xt-tbl"><thead><tr><th>Unit</th><th>xGF</th><th>xGA</th>
      <th>xGF%</th><th>Att</th><th>Together</th></tr></thead><tbody>${f}${dd}</tbody></table></div></div>`;
  }
  function linesHTML(d) {
    const lines = (d && d.lines) || {};
    const games = ((d && d.games) || []).filter((g) => lines[g.home] || lines[g.away]);
    const head = `<header class="xt-card-h"><h3>Line matchups</h3><p>Each club’s forward lines and defense pairs from the
      shift charts of its newest games, with what each unit’s shots and its opponents’ shots were worth in expected goals
      while all of it was on the ice at even strength.</p></header>`;
    if (!games.length) {
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">No lines read yet — they fill once a club’s newest games have shift charts.</p></section>`;
    }
    const body = games.map((g) => `<div class="xt-lm"><div class="xt-sp-h"><b>${esc(g.away)} @ ${esc(g.home)}</b></div>
      <div class="xt-splits">${lines[g.away] ? unitsHTML(g.away, lines[g.away]) : ""}${lines[g.home] ? unitsHTML(g.home, lines[g.home]) : ""}</div></div>`).join("");
    return `<section class="xt-card xt-wide">${head}${body}
      <p class="xt-fine">Context only, and small: two games of one line is a handful of attempts, so the attempt count sits
      beside every rate. “Together” is how much of its members’ ice they spent with each other. The home coach gets the last
      change, so who meets whom tonight is the home coach’s call.</p></section>`;
  }

  // ---- UFC: each fight's path (drawn on the UFC page, under its card) -----
  /* The model's six-way read of a fight (each man by knockout, submission
     or decision; engine/ufc/model `method`, corner a first) beside how each
     man's own stored fights ended (engine/ufc/fightpath `path`) and, where
     the finishes on file allow, the round it ends in (engine/ufc/rounds). */
  const FP_KEYS = [["ko", "KO/TKO"], ["sub", "Sub"], ["dec", "Dec"]];
  function fightPaths(d) {
    const rows = [].concat((d && d.picks) || [], (d && d.pass_list) || []);
    return rows.filter((r) => r && r.method && (r.fighters || []).length === 2).map((r) => {
      const m = r.method, ends = {};
      for (const c of r.market_board || []) {
        const k = c.market === "exact_round" && /round (\d)/i.exec(c.selection || "");
        if (k) ends[k[1]] = c.p_model;
      }
      const side = (i) => {
        const x = i ? "b" : "a", f = r.fighters[i] || {};
        const how = { ko: m[`${x}_ko`] || 0, sub: m[`${x}_sub`] || 0, dec: m[`${x}_dec`] || 0 };
        return { name: f.name || "", record: f.record || "", path: f.path || null, how, win: how.ko + how.sub + how.dec };
      };
      return { fight: r.fight || "", division: String(r.division || "").replace(/_/g, " "), rounds: r.scheduled_rounds || 3,
               a: side(0), b: side(1), distance: m.distance, ends, pick: r.kind === "pick" ? r.pick || "" : "" };
    });
  }
  const fpCount = (o) => FP_KEYS.map(([k, w]) => `${o[k] || 0} ${w}`).join(" · ");
  function fpSide(s, tone) {
    const p = s.path;
    const won = p ? Object.entries(p.won_in || {}).sort((x, y) => x[0] - y[0]).map(([r, n]) => `R${r} ${n}`).join(" · ") : "";
    const last = p ? (p.last || []).map(([res, how, rnd, opp, date]) => `<em class="xt-fp-l t-${res === "W" ? "good" : res === "L" ? "bad" : "none"}"
        title="${esc(`${date} vs ${opp}`)}">${esc(res)}${how ? ` ${esc(how === "KO/TKO" ? "KO" : how)}` : ""}${rnd ? ` R${rnd}` : ""}</em>`).join("") : "";
    return `<div class="xt-fp-s ${tone}"><h4>${esc(s.name)}${s.record ? ` <small>${esc(s.record)}</small>` : ""}</h4>
      <p><span>Our read</span><i><b>${pctTxt(s.win, 0)}</b> to win · ${FP_KEYS.map(([k, w]) => `${w} ${pctTxt(s.how[k], 0)}`).join(" · ")}</i></p>
      ${p ? `<p><span>Last ${p.n}</span><i>Won: ${fpCount(p.wins)}</i></p><p><span></span><i>Lost: ${fpCount(p.losses)}${p.draws ? ` · ${p.draws} drawn or no contest` : ""}</i></p>
        ${won ? `<p><span>Finishes</span><i>${won}</i></p>` : ""}${last ? `<div class="xt-fp-last">${last}</div>` : ""}`
        : `<p class="xt-hint">No fights on file yet.</p>`}</div>`;
  }
  function pathsHTML(d) {
    const rows = fightPaths(d);
    const head = `<header class="xt-card-h"><h3>Fight path</h3><p>How each fighter wins by our read — knockout, submission or
      decision — beside how their own recent fights ended, and when this one ends.</p></header>`;
    if (!rows.length) {
      const locked = d && d.locked && (d.locked.picks || d.locked.pass_list);
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">${locked
        ? `The paths read the card’s fight reads, which come with a membership — <a href="#paywall">see the plans</a>.`
        : "No fights read on the card yet — the paths fill when the card’s prices post."}</p></section>`;
    }
    const li = rows.map((r) => {
      const segs = [["a", "ko"], ["a", "sub"], ["a", "dec"], ["b", "dec"], ["b", "sub"], ["b", "ko"]]
        .map(([x, k]) => `<i class="xt-fp-${x} k-${k}" style="width:${(100 * (r[x].how[k] || 0)).toFixed(1)}%"></i>`).join("");
      const ends = Object.keys(r.ends).sort().map((k) => `R${k} ${pctTxt(r.ends[k], 0)}`);
      return `<li class="xt-fp">
        <div class="xt-fp-h"><b>${esc(r.fight)}</b><span>${esc([r.division, `${r.rounds} rounds`].filter(Boolean).join(" · "))}</span>${r.pick ? `<em class="xt-pill t-alert">Pick: ${esc(r.pick)}</em>` : ""}</div>
        <div class="xt-fp-bar" role="img" aria-label="${esc(`${r.a.name} ${pctTxt(r.a.win, 0)}, ${r.b.name} ${pctTxt(r.b.win, 0)}`)}">${segs}</div>
        <div class="xt-fp-key"><span class="xt-fp-a">${esc(r.a.name)}: KO · Sub · Dec</span><span class="xt-fp-b">Dec · Sub · KO: ${esc(r.b.name)}</span></div>
        <div class="xt-fp-cols">${fpSide(r.a, "xt-fp-a")}${fpSide(r.b, "xt-fp-b")}</div>
        <p class="xt-fp-end"><span>When it ends</span>${ends.length ? `${ends.join(" · ")} · ` : ""}Distance ${pctTxt(r.distance, 0)}</p>
      </li>`;
    }).join("");
    return `<section class="xt-card xt-wide">${head}<ul class="xt-fps">${li}</ul>
      <p class="xt-fine">Context, not a pick. The read is the card’s own published number (the same one its picks come from) and the
      record is each man’s stored fights, counted — nothing here moves a price. A round appears only where enough finishes are on file.</p></section>`;
  }

  // ---- every book's line, and the steam (the pick page) -------------------
  /* engine/linebooks through /api/lines/books: each book's own quotes on
     this market, minute by minute as the builds saw them, with a mark
     where several books moved the same way inside a few minutes. A step
     line per book; the line itself when any book moved it, otherwise the
     over's price as a chance. A mark, not a signal: nothing reads it. */
  const BK_KEEP = new Map();
  const bkT = (at) => Date.parse(String(at || "").slice(0, 16) + ":00Z");
  const bkTime = (ms) => new Date(ms).toLocaleString("en-US", { weekday: "short", hour: "numeric", minute: "2-digit" });
  function bookModel(d) {
    const books = Object.entries((d && d.books) || {}).filter(([, p]) => (p || []).length);
    const all = [].concat(...books.map(([, p]) => p));
    if (!all.length) return null;
    const lines = all.map((p) => p.line).filter((v) => v != null);
    const byLine = lines.length && Math.max(...lines) > Math.min(...lines);
    const val = (p) => (byLine ? p.line : implied(p.over));
    const ts = all.map((p) => bkT(p.at)).filter(Number.isFinite);
    const vs = all.map(val).filter((v) => v != null && Number.isFinite(v));
    if (!ts.length || !vs.length) return null;
    return { books, byLine, val, t0: Math.min(...ts), t1: Math.max(...ts), v0: Math.min(...vs), v1: Math.max(...vs) };
  }
  function bookLinesHTML(d) {
    const m = bookModel(d);
    const head = `<div class="section-title">Every book’s line<span class="sub">— each book’s own number on this market as our
      builds saw it, with the steam marked: three or more books moving the same way within ${(d && d.rule && d.rule.minutes) || 15} minutes.</span></div>`;
    if (!m) return `${head}<div class="card xb-card"><p class="xt-hint">No book-by-book history for this market yet. It is kept,
      on every change, for anyone with an open pick or on an injury report.</p></div>`;
    const W = 640, H = 220, L = 46, R = 12, T = 14, B = 26;
    const span = Math.max(1, m.t1 - m.t0), pad = (m.v1 - m.v0) * 0.12 || (m.byLine ? 0.5 : 0.02);
    const lo = m.v0 - pad, hi = m.v1 + pad;
    const x = (t) => L + (W - L - R) * ((t - m.t0) / span), y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
    const fmt = (v) => (m.byLine ? String(Math.round(v * 2) / 2) : pctTxt(v, 0));
    const paths = m.books.map(([b, pts], i) => {
      let dd = "";
      pts.forEach((p, j) => {
        const t = bkT(p.at), v = m.val(p);
        if (!Number.isFinite(t) || v == null) return;
        dd += dd ? `H${x(t).toFixed(1)}V${y(v).toFixed(1)}` : `M${x(t).toFixed(1)} ${y(v).toFixed(1)}`;
        if (j === pts.length - 1) dd += `H${x(m.t1).toFixed(1)}`;
      });
      return `<path class="xb-l xb-c${i % 10}" d="${dd}"><title>${esc(b)}</title></path>`;
    }).join("");
    const marks = ((d && d.steam) || []).map((s) => {
      const t = bkT(s.at);
      if (!Number.isFinite(t)) return "";
      const up = s.sign > 0, xx = x(t).toFixed(1);
      return `<g class="xb-steam ${up ? "up" : "dn"}"><line x1="${xx}" x2="${xx}" y1="${T}" y2="${H - B}"/>
        <text x="${xx}" y="${T + 10}" text-anchor="middle">${up ? "▲" : "▼"}</text>
        <title>${esc(`Steam toward the ${up ? "over" : "under"} at ${bkTime(t)}: ${(s.books || []).join(", ")}`)}</title></g>`;
    }).join("");
    const axis = `<text class="xb-ax" x="${L - 6}" y="${y(m.v1).toFixed(1)}" text-anchor="end">${esc(fmt(m.v1))}</text>
      <text class="xb-ax" x="${L - 6}" y="${y(m.v0).toFixed(1)}" text-anchor="end">${esc(fmt(m.v0))}</text>
      <text class="xb-ax" x="${L}" y="${H - 6}">${esc(bkTime(m.t0))}</text>
      <text class="xb-ax" x="${W - R}" y="${H - 6}" text-anchor="end">${esc(bkTime(m.t1))}</text>`;
    const rows = m.books.map(([b, pts], i) => {
      const a = pts[0], z = pts[pts.length - 1];
      const q = (p) => `${p.line == null ? "" : `${p.line} `}${p.over == null ? "" : amTxt(p.over)}`;
      return `<tr><td><i class="xb-key xb-c${i % 10}"></i>${esc(b)}</td><td>${esc(q(a))}</td><td>${esc(q(z))}</td><td>${pts.length - 1}</td></tr>`;
    }).join("");
    const st = (d.steam || []).map((s) => `<li class="${s.sign > 0 ? "up" : "dn"}">${esc(bkTime(bkT(s.at)))} · toward the ${s.sign > 0 ? "over" : "under"}
      · ${esc((s.books || []).join(", "))}${s.kind === "price" ? " (the price)" : " (the line)"}</li>`).join("");
    return `${head}<div class="card xb-card">
      <svg class="xb-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${m.books.length} books, ${m.byLine ? "the line" : "the over's price as a chance"} over time`)}">
        <line class="xb-g" x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}"/>${marks}${paths}${axis}</svg>
      <p class="xt-fine">${m.byLine ? "The line each book hung." : "No book moved the line, so this is the over’s price, as a chance."}
        ${(d.more || []).length ? `Also quoting: ${esc(d.more.join(", "))}.` : ""}</p>
      ${st ? `<ul class="xb-st">${st}</ul>` : ""}
      <div class="xt-scroll"><table class="xt-tbl xb-tbl"><thead><tr><th>Book</th><th>First</th><th>Now</th><th>Moves</th></tr></thead>
        <tbody>${rows}</tbody></table></div>
      <p class="xt-fine">Steam is a mark, not a signal: it has not been scored against results, and nothing on the board reads it.</p></div>`;
  }
  function bookLines(el, sport, player, market) {
    if (!el || !sport || !player || !market) return;
    const key = [sport, player, market].join("|"), hit = BK_KEEP.get(key);
    if (hit && Date.now() - hit.at < 60000) { el.innerHTML = hit.html; return; }
    const q = `/api/lines/books?sport=${encodeURIComponent(sport)}&player=${encodeURIComponent(player)}&market=${encodeURIComponent(market)}`;
    fetch(q).then((r) => (r.status === 401 || r.status === 402 ? { locked: true } : r.ok ? r.json() : null)).then((d) => {
      if (!d) return;
      const html = d.locked ? `<div class="section-title">Every book’s line</div><div class="card xb-card"><p class="xt-hint">Every book’s
        number on this market, and the steam, come with a membership — <a href="#paywall">see the plans</a>.</p></div>` : bookLinesHTML(d);
      BK_KEEP.set(key, { at: Date.now(), html });
      el.innerHTML = html;
    }).catch(() => {});
  }

  // ---- the parlay builder (every sport's Toolbox) --------------------------
  /* engine/parlaybuild through /api/parlay/build: pick legs off tonight's
     board, see the chance they all hit with the correlation between them
     beside the chance as if they were independent, the fair price, and the
     board's legs that stack with them. The engine's own rules refuse a
     pair its taxonomy kills. Context: the board's numbers, not a pick. */
  const PB = { rows: [], legs: [], game: "", out: null, sport: "", cap: 0, seq: 0 };
  const pbLeg = (r) => ({ player: r.player || "", market: r.market || "", side: r.side || "", line: r.line,
    team: r.team || "", opponent: r.opponent || "", home: r.home || "", away: r.away || "",
    game_date: r.game_date || "", position: r.position || "", odds: r.odds,
    p: r.model_prob != null ? r.model_prob : r.hit_prob, label: r.market_label || r.market || "" });
  const pbGame = (l) => [l.home || l.team, l.away || l.opponent].filter(Boolean).sort().join(" · ");
  // A game line's row already names its side ("GB ML", "Over 43", "CHI +6.5"): the game goes beside it.
  const PB_GAME = new Set(["moneyline", "spread", "total", "h2h", "spreads", "totals", "run_line", "puck_line"]);
  const pbName = (l) => {
    if (l.home && l.away && PB_GAME.has(l.market)) return `${l.player} · ${l.away} @ ${l.home}`;
    const side = /^yes$/i.test(l.side || "") ? "" : String(l.side || "").replace(/^(\w)(\w*)$/, (_m, a, b) => a.toUpperCase() + b.toLowerCase());
    return `${l.player} ${side} ${l.line != null ? l.line : ""} ${l.label || l.market}`.replace(/\s+/g, " ").trim();
  };
  function pbRows(d) {
    const seen = new Set(), out = [];
    for (const r of [].concat((d && d.most_likely) || [], (d && d.recommendations) || [])) {
      const l = pbLeg(r || {}), k = `${l.player}|${l.market}|${l.side}`;
      if (!l.player || !l.market || l.p == null || !(l.p > 0 && l.p < 1) || seen.has(k)) continue;
      seen.add(k);
      out.push(l);
    }
    return out;
  }
  function pbTicketHTML() {
    const o = PB.out;
    const legs = PB.legs.map((l, i) => `<li><span>${esc(pbName(l))}<small>${pctTxt(l.p, 0)}${l.odds != null ? ` · ${amTxt(l.odds)}` : ""}</small></span>
      <button type="button" class="xt-x" data-xt="pb-del" data-arg="${i}" aria-label="Remove">×</button></li>`).join("");
    if (!PB.legs.length) return `<p class="xt-hint">Add a leg from the list to start a ticket.</p>`;
    let res = o ? "" : `<p class="xt-hint">Working it out…</p>`;
    if (o && o.ok === false) res = `<p class="xt-pb-no">${esc(o.reason || "The engine refuses this ticket.")}</p>`;
    else if (o && o.ok) {
      const who = (i) => esc((o.sent[i] || {}).player || "");
      const pairs = (o.pairs || []).map((p) => `<li><b class="${p.rho >= 0 ? "pos" : "neg"}">${p.rho > 0 ? "+" : ""}${p.rho.toFixed(2)}</b>
        ${who(p.pair[0])} &amp; ${who(p.pair[1])} — ${esc(p.why)}</li>`).join("");
      const st = (o.stacks || []).map((c) => `<li><span>${esc(pbName(PB.rows.find((x) => x.player === c.player && x.market === c.market
        && x.side === c.side) || Object.assign({ label: c.market }, c)))}<small>${pctTxt(c.p, 0)} · moves with it ${c.rho > 0 ? "+" : ""}${c.rho.toFixed(2)}</small></span>
        <button type="button" class="xt-btn" data-xt="pb-stack" data-arg="${esc(`${c.player}|${c.market}|${c.side}`)}">Add</button></li>`).join("");
      res = `<div class="xt-stats"><div class="xt-stat"><span>All hit, with the correlation</span><b>${pctTxt(o.joint, 1)}</b></div>
        <div class="xt-stat"><span>As if independent</span><b>${pctTxt(o.independent, 1)}</b></div>
        <div class="xt-stat"><span>Fair price</span><b>${o.fair != null ? amTxt(o.fair) : "—"}</b></div>
        <div class="xt-stat"><span>Legs’ prices multiplied</span><b>${o.pays != null ? amTxt(o.pays) : "—"}</b></div></div>
        ${o.same_game ? `<p class="xt-fine">A same-game ticket: a book prices it with its own correlation, never as these legs multiplied —
          compare its price with the fair one.</p>` : o.ev != null ? `<p class="xt-fine">${o.legs > 1 ? "Across games the legs are priced as independent: at their own prices it is"
          : "At its own price it is"} worth <b class="${o.ev >= 0 ? "pos" : "neg"}">${ptsTxt(o.ev)}¢</b> a dollar by our chances.</p>` : ""}
        ${pairs ? `<ul class="xt-pb-pairs">${pairs}</ul>` : ""}
        ${st ? `<h4 class="xt-sub">Stacks with it</h4><ul class="xt-pb-list">${st}</ul>` : ""}`;
    }
    return `<ul class="xt-pb-legs">${legs}</ul>${res}`;
  }
  function pbListHTML() {
    const games = [...new Set(PB.rows.map(pbGame))].filter(Boolean);
    const rows = PB.rows.map((l, i) => [l, i]).filter(([l]) => !PB.game || pbGame(l) === PB.game).slice(0, 40);
    const full = PB.cap > 0 && PB.legs.length >= PB.cap;
    return `<label class="xt-f"><span>Game</span><select data-xw="pb-game"><option value="">Every game</option>${games.map((g) =>
      `<option value="${esc(g)}"${g === PB.game ? " selected" : ""}>${esc(g)}</option>`).join("")}</select></label>
      <ul class="xt-pb-list">${rows.map(([l, i]) => `<li><span>${esc(pbName(l))}<small>${pctTxt(l.p, 0)}${l.odds != null ? ` · ${amTxt(l.odds)}` : ""}</small></span>
        <button type="button" class="xt-btn" data-xt="pb-add" data-arg="${i}"${PB.legs.includes(l) || full ? " disabled" : ""}>Add</button></li>`).join("")}</ul>`;
  }
  function pbDraw() {
    const box = document.querySelector("[data-pb]");
    if (!box) return;
    box.querySelector(".xt-pb-ticket").innerHTML = pbTicketHTML();
    box.querySelector(".xt-pb-pick").innerHTML = pbListHTML();
  }
  function pbAsk() {
    PB.out = null;
    if (!PB.legs.length) return pbDraw();
    const pool = PB.rows.filter((l) => !PB.legs.includes(l) && PB.legs.some((x) => pbGame(x) === pbGame(l))).slice(0, 40);
    const sent = PB.legs.slice(), seq = ++PB.seq;
    pbDraw();
    // The last ask wins: an answer to a ticket since changed is dropped.
    fetch("/api/parlay/build", { method: "POST", headers: { "Content-Type": "application/json" },
                                 body: JSON.stringify({ sport: PB.sport, legs: sent, pool }) })
      .then((r) => r.json()).then((o) => { if (seq !== PB.seq) return; PB.out = Object.assign(o || {}, { sent }); PB.cap = (o && o.cap) || PB.cap; pbDraw(); })
      .catch(() => { if (seq === PB.seq) { PB.out = { ok: false, reason: "The builder could not be reached — try again in a moment." }; pbDraw(); } });
  }
  function builderHTML(d) {
    const sport = sportNow();
    if (PB.sport !== sport) Object.assign(PB, { legs: [], game: "", out: null, sport, cap: 0 });
    PB.rows = pbRows(d);
    const key = (l) => `${l.player}|${l.market}|${l.side}`;
    PB.legs = PB.legs.map((l) => PB.rows.find((x) => key(x) === key(l)) || l);
    const head = `<header class="xt-card-h"><h3>Parlay builder</h3><p>Put tonight’s legs together and see the chance they all hit,
      counting how the legs move together, beside the chance as if they were unrelated.</p></header>`;
    if (!PB.rows.length) {
      const locked = d && d.locked && (d.locked.most_likely || d.locked.recommendations);
      return `<section class="xt-card xt-wide">${head}<p class="xt-hint">${locked
        ? `The builder reads the board’s picks, which come with a membership — <a href="#paywall">see the plans</a>.`
        : "No legs on the board yet — the builder fills when tonight’s picks post."}</p></section>`;
    }
    return `<section class="xt-card xt-wide" data-pb>${head}<div class="xt-pb">
      <div class="xt-pb-pick">${pbListHTML()}</div><div class="xt-pb-ticket">${pbTicketHTML()}</div></div>
      <p class="xt-fine">Context, not a pick: our published chance on each leg and the engine’s correlation priors. A pair the
      engine’s rules kill is refused with the reason. Up to the sport’s own ticket size.</p></section>`;
  }

  // ---- the bet replay (My Bets) -------------------------------------------
  /* engine/slipreplay through /api/mybets/replay: a saved slip's chance as
     the box kept it while it watched — before kickoff, every swing while
     the games ran, and how it ended — drawn in, start to finish. */
  const rpTime = (s) => new Date(s * 1000).toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
  function replayFacts(points) {
    const pts = (points || []).filter((p) => p && Number.isFinite(p[0]) && p[1] != null);
    if (pts.length < 2) return null;
    const live = pts.filter((p) => p[2] === "live"), pre = pts.find((p) => p[2] === "pre"), end = pts[pts.length - 1];
    let swing = null;
    for (let i = 1; i < pts.length; i++) {
      const d = pts[i][1] - pts[i - 1][1];
      if (pts[i][2] !== "won" && pts[i][2] !== "lost" && (!swing || Math.abs(d) > Math.abs(swing.d))) swing = { d, at: pts[i][0] };
    }
    return { pts, pre: pre ? pre[1] : null, end: end[2] === "won" || end[2] === "lost" ? end[2] : "",
             lo: live.length ? live.reduce((a, p) => (p[1] < a[1] ? p : a)) : null,
             hi: live.length ? live.reduce((a, p) => (p[1] > a[1] ? p : a)) : null, swing };
  }
  function replayHTML(d) {
    const f = replayFacts(d && d.points);
    if (!f) return `<p class="xt-hint">No replay for this slip yet. The box keeps a saved slip’s chance while it watches it,
      from the first grade after 2026-10-15; a slip it never graded has none.</p>`;
    const W = 640, H = 170, L = 40, R = 12, T = 12, B = 22, t0 = f.pts[0][0], span = Math.max(1, f.pts[f.pts.length - 1][0] - t0);
    const x = (t) => L + (W - L - R) * ((t - t0) / span), y = (p) => T + (H - T - B) * (1 - p);
    const path = f.pts.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)} ${y(p[1]).toFixed(1)}`).join("");
    const last = f.pts[f.pts.length - 1];
    const bits = [f.pre != null ? `Before kickoff <b>${pctTxt(f.pre, 0)}</b>` : "",
                  f.lo ? `low <b>${pctTxt(f.lo[1], 0)}</b> at ${esc(rpTime(f.lo[0]))}` : "",
                  f.hi ? `high <b>${pctTxt(f.hi[1], 0)}</b> at ${esc(rpTime(f.hi[0]))}` : "",
                  f.swing && Math.abs(f.swing.d) >= 0.05 ? `biggest swing <b>${f.swing.d > 0 ? "+" : "−"}${Math.round(Math.abs(f.swing.d) * 100)} points</b> at ${esc(rpTime(f.swing.at))}` : "",
                  f.end ? `<b class="${f.end === "won" ? "pos" : "neg"}">${f.end === "won" ? "Cashed" : "Lost"}</b>` : "still live"];
    return `<svg class="xr-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Our chance this slip hit, from the first read to the last">
      <line class="xr-mid" x1="${L}" x2="${W - R}" y1="${y(0.5)}" y2="${y(0.5)}"/>
      <text class="xb-ax" x="${L - 6}" y="${y(1) + 4}" text-anchor="end">100%</text><text class="xb-ax" x="${L - 6}" y="${y(0.5) + 4}" text-anchor="end">50%</text>
      <text class="xb-ax" x="${L - 6}" y="${y(0) + 4}" text-anchor="end">0%</text>
      <text class="xb-ax" x="${L}" y="${H - 4}">${esc(rpTime(t0))}</text><text class="xb-ax" x="${W - R}" y="${H - 4}" text-anchor="end">${esc(rpTime(last[0]))}</text>
      <path class="xr-path" pathLength="1" d="${path}"/><circle class="xr-end ${f.end || "live"}" cx="${x(last[0]).toFixed(1)}" cy="${y(last[1]).toFixed(1)}" r="5"/></svg>
      <p class="xr-sum">${bits.filter(Boolean).join(" · ")}</p>
      <p class="xt-fine">Our chance as the box read it about once a minute: before kickoff, our chance it all hits; once it ran, our
      chance for the rest. Our own number, not the book’s.</p>`;
  }
  function replayInto(btn) {
    const row = btn.closest("[data-mbid]"), id = btn.dataset.id;
    if (!row || !id) return;
    const next = row.nextElementSibling;
    if (next && next.classList.contains("xr-wrap")) { next.remove(); return; }
    const tr = row.tagName === "TR";
    const wrap = document.createElement(tr ? "tr" : "div");
    wrap.className = "xr-wrap";
    const set = (html) => { wrap.innerHTML = tr ? `<td colspan="8"><div class="xr-box">${html}</div></td>` : `<div class="xr-box">${html}</div>`; };
    set(`<p class="xt-hint">Reading the replay…</p>`);
    row.after(wrap);
    fetch(`/api/mybets/replay?id=${encodeURIComponent(id)}`, { credentials: "same-origin" })
      .then((r) => (r.status === 401 ? { gate: "Sign in to see the replay." } : r.status === 402 ? { gate: "The replay comes with a membership." } : r.ok ? r.json() : null))
      .then((d) => set(!d ? `<p class="xt-hint">The replay could not be read — try again in a minute.</p>`
        : d.gate ? `<p class="xt-hint">${esc(d.gate)} <a href="#paywall">See the plans</a>.</p>` : replayHTML(d)))
      .catch(() => set(`<p class="xt-hint">The replay could not be read — try again in a minute.</p>`));
  }

  /* Each sport's own tools, drawn above the calculators when that sport
     is the one selected. */
  const SPORT_TOOLS = {
    nfl: [builderHTML],
    cfb: [upsetsHTML, builderHTML],
    mlb: [builderHTML],
    nba: [spotsHTML, whatifHTML, builderHTML],
    wnba: [spotsHTML, whatifHTML, builderHTML],
    cbb: [spotsHTML, whatifHTML, builderHTML],
    nhl: [goaliesHTML, linesHTML, builderHTML],
  };
  const SPORT_NAME = { nfl: "NFL", cfb: "College football", mlb: "MLB", nba: "NBA", wnba: "WNBA", nhl: "NHL", ufc: "UFC",
                       cbb: "College basketball" };

  function tools(host) {
    if (!host) return;
    const sport = sportNow();
    const own = (SPORT_TOOLS[sport] || []).map((f) => f(board())).join("");
    host.innerHTML = `${own ? `<h2 class="xt-sec">${esc(SPORT_NAME[sport] || sport.toUpperCase())}</h2><div class="xt-grid">${own}</div>` : ""}
      <h2 class="xt-sec">Every sport · calculators</h2>${calculatorsHTML()}
      <h2 class="xt-sec">The record · strategy lab</h2><div class="xt-grid">${labCardHTML()}</div>`;
    // The bankroll simulation (2,000 runs) goes after the page has painted,
    // so opening the Toolbox shows the Toolbox at once rather than after it.
    host.querySelectorAll("[data-calc]").forEach((box) => {
      if (box.dataset.calc !== "roll") { calc(box); return; }
      const out = box.querySelector(".xt-out");
      if (out) out.innerHTML = `<p class="xt-hint">Running the simulation…</p>`;
      setTimeout(() => calc(box), 80);
    });
  }

  // ---- My Bets' report card ---------------------------------------------
  const CLOSES_KEY = "qb_rc_closes";
  function loadCloses() {
    try { const o = JSON.parse(localStorage.getItem(CLOSES_KEY) || "{}"); return o && typeof o === "object" ? o : {}; }
    catch (e) { return {}; }
  }
  function saveCloses(o) { try { localStorage.setItem(CLOSES_KEY, JSON.stringify(o)); } catch (e) { /* private window */ } }

  const rowHTML = (g, label) => {
    const diff = g.hit - g.need;
    return `<tr><td>${esc(label || g.key)}${g.range ? `<small>${esc(g.range)}</small>` : ""}</td><td>${g.wins}-${g.n - g.wins}</td>
      <td>${pctTxt(g.hit)}</td><td>${pctTxt(g.need)}</td><td class="${diff >= 0 ? "pos" : "neg"}">${ptsTxt(diff)}</td></tr>`;
  };
  const splitTable = (title, groups) => !groups.length ? "" : `<div class="xt-split"><h4>${title}</h4>
    <table class="xt-tbl"><thead><tr><th></th><th>W-L</th><th>Hit</th><th>Needed</th><th>±</th></tr></thead>
    <tbody>${groups.map((g) => rowHTML(g)).join("")}</tbody></table></div>`;

  function reportHTML(bets, ours) {
    const r = report(bets, ours);
    const a = r.all;
    const [tone, word] = r.verdict;
    if (!a.n) {
      return `<section class="xt-rc"><header class="xt-card-h"><h3>Your report card</h3>
        <p>Grade a few bets won or lost and this fills in: your hit rate against what your prices needed, by sport, kind and price, and your closing-line value.</p></header></section>`;
    }
    const pos = a.hit - a.need;
    const c = r.clv;
    const clvBlock = c.n
      ? `<div class="xt-stats">${stat("Bets with a close", String(c.n))}${stat("Beat the close", pctTxt(c.beat / c.n, 0), c.beat / c.n >= 0.5 ? "good" : "bad")}
          ${stat("Average", `${ptsTxt(c.avg)} pts`, c.avg >= 0 ? "good" : "bad")}</div>
         <p class="xt-fine">${c.ours ? `${c.ours} of these closes are ours — the price the market settled at on a pick we published that your bet matched.` : "These are the closes you logged yourself."}
          Beating the close is the earliest honest sign of skill; it shows up long before a win rate can.</p>`
      : `<p class="xt-note">No closes yet. Log a closing price with a bet, or let us look up the ones that match picks we published.</p>`;
    const ask = r.asked
      ? `<button class="xt-btn" type="button" data-xt="rc-closes">Look up our closes</button>
         <p class="xt-fine">Sends the sport, date and description of your ${r.asked} settled bet${r.asked === 1 ? "" : "s"} without a close — never the stake or the book — and we answer only from picks of ours that are already settled. Nothing is kept.</p>`
      : "";
    return `<section class="xt-rc">
      <header class="xt-card-h"><h3>Your report card</h3><p>Graded against the prices you took, not against a coin.</p></header>
      <div class="xt-rc-top">
        <div class="xt-ring ${pos >= 0 ? "good" : "bad"}"><b>${pctTxt(a.hit)}</b><span>hit rate</span></div>
        <div class="xt-stats">${stat("Record", `${a.wins}-${a.n - a.wins}`)}${stat("Prices needed", pctTxt(a.need))}
          ${stat("Above or below", `${ptsTxt(pos)} pts`, pos >= 0 ? "good" : "bad")}${stat("Wins vs expected", `${a.wins} / ${a.exp.toFixed(1)}`)}</div>
      </div>
      <p class="xt-verdict${tone ? ` ${tone}` : ""}">${word}</p>
      <div class="xt-splits">${splitTable("By sport", r.sports)}${splitTable("By kind", r.kinds)}${splitTable("By price", r.bands)}</div>
      <h4 class="xt-sub">Closing-line value</h4>${clvBlock}${ask}<div class="xt-rc-msg" aria-live="polite"></div>
    </section>`;
  }
  /* HOW EACH LEG ENDED, ON THE BET'S CARD (29 December 2026): My Bets drew a settled parlay as its legs' names and
     "Lost". A slip the box score settled keeps how each leg stood (js/slip.js settleOne, engine/slipwatch.legs_end): each
     leg says so with its number (none for a leg still to play when another lost the ticket, or whose man did not play),
     and the table names the ones that missed. Every saved slip's legs are drawn from the slip, not cut out of its one-line name, which put "3-leg
     parlay:" in front of the first and stopped at 160 characters. The cards are My Bets' own (js/account.js); this runs
     once they are drawn. */
  function legsOnCards(bets) {
    const slips = bets.filter((b) => b && b.src === "slip" && (b.legs || []).length > 1);
    if (!slips.length || typeof loadSlip !== "function") return;
    loadSlip().then(() => {
      const Q = window.QBSlip, root = document.getElementById("mybets-body"), by = new Map(slips.map((b) => [String(b.id), b]));
      if (!root || !Q) return;
      root.querySelectorAll("[data-mbid]").forEach((el) => {
        const b = by.get(el.dataset.mbid);
        if (!b) return;
        const ends = b.result !== "pending" && (b.legs_end || []).length === b.legs.length ? b.legs_end : null;
        const list = el.querySelector(".mbc-legs"), pick = el.querySelector(".mbt-pick"), name = (l) => escapeHtml(Q.legName(l));
        if (list) {
          el.querySelector(".mbc-title").textContent = `${b.legs.length}-leg parlay`;
          list.innerHTML = b.legs.map((l, i) => {
            if (!ends) return `<li>${name(l)}</li>`;
            const [r, at] = ends[i], word = { won: "Won", lost: "Missed", push: "Pushed", void: "Did not play" }[r] || "Still to play then";
            return `<li class="xt-leg ${{ won: "won", lost: "lost" }[r] || "even"}"><span>${name(l)}</span><b>${
              icon(r === "won" ? "check" : r === "lost" ? "cross" : "dash", 13)}${r === "void" ? ` ${word}`
                : `${!r || at == null ? "" : ` ${escapeHtml(String(at))}`}<i class="xt-sr"> ${word}</i>`}</b></li>`;
          }).join("");
        }
        const said = pick && ends && Q.missedWords(b);
        if (said) pick.insertAdjacentHTML("beforeend", `<span class="mbt-book">${escapeHtml(said)}</span>`);
      });
    }).catch(() => {});
  }
  function reportCard(host) {
    if (!host || typeof mbLoad !== "function") return;
    legsOnCards(mbLoad());
    host.innerHTML = reportHTML(mbLoad(), loadCloses());
  }
  async function askCloses(btn) {
    const host = btn.closest(".xt-rc") && btn.closest(".xt-rc").parentElement;
    const msg = host && host.querySelector(".xt-rc-msg");
    const bets = (typeof mbLoad === "function" ? mbLoad() : [])
      .filter((b) => ["win", "loss", "push"].includes(b.result) && b.sport && b.date && b.desc && (b.close == null || b.close === ""))
      .slice(0, 300).map((b) => ({ id: b.id, sport: String(b.sport).toLowerCase(), date: b.date, desc: b.desc }));
    btn.disabled = true;
    if (msg) msg.textContent = "Looking…";
    try {
      const res = await fetch("/api/mybets/closes", { method: "POST", headers: { "Content-Type": "application/json" },
                                                       body: JSON.stringify({ bets }) });
      const out = res.ok ? await res.json() : null;
      if (!out) throw new Error("no answer");
      const got = out.closes || {};
      saveCloses(Object.assign(loadCloses(), got));
      reportCard(host);
      const m2 = host.querySelector(".xt-rc-msg");
      const n = Object.keys(got).length;
      if (m2) m2.textContent = n ? `Found ${n} of ${bets.length}.` : "None of these matched a settled pick of ours — the close stays yours to log.";
    } catch (e) {
      btn.disabled = false;
      if (msg) msg.textContent = "Could not reach the record just now. Try again in a minute.";
    }
  }

  // ---- one risk view of every open bet (engine/risk, /api/mybets/risk) ---
  /* Ethan, 2026-10-16: "add everything now. 1-13" — idea 13. The open
     tickets together: the night simulated with every open leg once, our
     chance where a board prices it, legs in one game joined the way the
     parlay engine joins them. Sends the open tickets' stakes, prices and
     legs; nothing is kept. A locked or failed answer draws nothing. */
  const openBets = () => (typeof mbLoad === "function" ? mbLoad() : [])
    .filter((b) => b && String(b.result || "pending") === "pending" && Number(b.stake) > 0)
    .slice(0, 60).map((b) => ({ id: b.id, stake: b.stake, odds: b.odds, desc: b.desc, sport: b.sport, legs: b.legs || [] }));
  function riskHTML(r) {
    if (!r || !r.bets) return "";
    const h = r.hedge;
    const ex = (r.exposure && r.exposure.players) || [];
    const lean = ex.length && ex[0].share >= 0.3
      ? `<p class="xt-verdict bad">${pctTxt(ex[0].share, 0)} of your money rides on <b>${esc(ex[0].name)}</b>.</p>` : "";
    return `<section class="xt-rc">
      <header class="xt-card-h"><h3>Your open bets, together</h3><p>${r.bets} ticket${r.bets === 1 ? "" : "s"}, ${r.legs} leg${r.legs === 1 ? "" : "s"}, ${money(r.at_risk)} at risk — played out ${Number(r.nights).toLocaleString()} times at once.</p></header>
      <div class="xt-stats">${stat("Average night", `${r.expected >= 0 ? "+" : "−"}${money(r.expected)}`, r.expected >= 0 ? "good" : "bad")}
        ${stat("Chance you finish up", pctTxt(r.profit_chance, 0))}${stat("A bad night (1 in 20)", `${r.bad_night >= 0 ? "+" : "−"}${money(r.bad_night)}`, "bad")}
        ${stat("Every ticket loses", pctTxt(r.all_lose, 0), r.all_lose > r.independent_all_lose + 0.02 ? "bad" : "")}</div>
      ${r.all_lose > r.independent_all_lose + 0.02 ? `<p class="xt-fine">If your tickets were unrelated, all of them would lose ${pctTxt(r.independent_all_lose, 0)} of the time; they share legs and games, so it is ${pctTxt(r.all_lose, 0)}.</p>` : ""}
      ${lean}
      ${h ? `<h4 class="xt-sub">The hedge that helps most</h4><p class="xt-fine"><b>${esc(h.leg)}</b> — the other side, about ${money(h.stake)} at ${esc(String(decToAm(h.other_side_price)))}: your bad night goes from −${money(h.bad_night_before)} to ${h.bad_night_after >= 0 ? "+" : "−"}${money(h.bad_night_after)}, and it costs about ${money(h.cost)} a night on average.</p>`
        : `<p class="xt-fine">No single hedge lifts your bad night by much.</p>`}
      <p class="xt-fine">${r.ours} of ${r.legs} legs carry our own chance (a board prices them); the rest carry their price's. A reading, not advice: nothing is placed.</p>
    </section>`;
  }
  async function riskView(host) {
    if (!host) return;
    const bets = openBets();
    if (!bets.length) { host.innerHTML = ""; return; }
    legsOnCards(mbLoad());
    try {
      const res = await fetch("/api/mybets/risk", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ bets }) });
      host.innerHTML = res.ok ? riskHTML(await res.json()) : "";
    } catch (e) {
      host.innerHTML = "";
    }
  }

  // ---- one listener per event -------------------------------------------
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("input", (e) => {
      const t = e.target;
      if (!t || !t.matches || !t.matches("[data-xc]")) return;
      const box = t.closest("[data-calc]");
      if (box) calc(box);
    });
    document.addEventListener("change", (e) => {
      const t = e.target;
      if (!t || !t.matches) return;
      if (t.dataset.xw === "pb-game") { PB.game = t.value; pbDraw(); return; }
      if (t.matches("[data-xw]")) {
        const box = t.closest("[data-xw-league]");
        if (box) whatifAsk(box, t.dataset.xw === "player" ? t.value : "");
        return;
      }
      if (!t.matches("select[data-xc]")) return;
      const box = t.closest("[data-calc]");
      if (box) calc(box);
    });
    document.addEventListener("click", (e) => {
      const t = e.target && e.target.closest && e.target.closest("[data-xt]");
      if (!t) return;
      if (t.dataset.xt === "rc-closes") askCloses(t);
      if (t.dataset.xt === "replay") replayInto(t);
      if (t.dataset.xt === "pb-add" && PB.rows[+t.dataset.arg]) { PB.legs.push(PB.rows[+t.dataset.arg]); pbAsk(); }
      if (t.dataset.xt === "pb-del") { PB.legs.splice(+t.dataset.arg, 1); pbAsk(); }
      if (t.dataset.xt === "pb-stack") {
        const l = PB.rows.find((x) => `${x.player}|${x.market}|${x.side}` === t.dataset.arg);
        if (l && !PB.legs.includes(l)) { PB.legs.push(l); pbAsk(); }
      }
      if (t.dataset.xt === "wi-stat") {
        const box = t.closest("[data-xw-league]");
        if (!box || !box._wi) return;
        box._wiStat = t.dataset.arg;
        box.querySelector(".xt-wi-out").innerHTML = whatifOut(box._wi, box._wiStat);
      }
    });
  }

  // ---- the inventions (js/lab.js) ------------------------------------------
  /* Ethan, 2026-10-16: "add everything now. 1-13". Each invention's
     reading of a pick or a game lives in js/lab.js and css/lab.css, loaded
     the first time a pick or game page asks for one. */
  let labLoading = null;
  function loadLab() {
    if (window.QBLab) return Promise.resolve(window.QBLab);
    return labLoading || (labLoading = new Promise((resolve) => {
      const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "css/lab.css";
      document.head.appendChild(css);
      const s = document.createElement("script"); s.src = "js/lab.js";
      s.onload = () => resolve(window.QBLab || null);
      s.onerror = () => { labLoading = null; resolve(null); };
      document.head.appendChild(s);
    }));
  }
  function pickLab(el, sport, r) { if (el) loadLab().then((L) => L && L.pickLab(el, sport, r)); }
  function gameLab(el, sport, g) { if (el) loadLab().then((L) => L && L.gameLab(el, sport, g)); }

  window.QBExtras = { tools, reportCard, riskView, riskHTML, dec, implied, toAm, decToAm, noVig, parlay, kelly, upsets, upsetTier,
                      rng, phi, phiInv, middle, bankrollSim, slateKelly, slatePatterns, bandSVG, labFilter, labStats, LAB,
                      report, clv, tally, verdict, calculatorsHTML, upsetsHTML, reportHTML, CALC,
                      spotChips, spotsHTML, whatifHTML, whatifOut, goalies, goaliesHTML, linesHTML, fightPaths, pathsHTML,
                      bookModel, bookLinesHTML, bookLines, replayFacts, replayHTML,
                      pbRows, builderHTML, pbTicketHTML, PB, pickLab, gameLab, loadLab };
})();
