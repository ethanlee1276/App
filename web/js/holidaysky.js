/* WHAT FALLS ON A HOLIDAY (js/holidays.js, 30 December 2026): snow, confetti, leaves, fireworks, on one canvas over the
   page. This file runs beside the page, in a worker with the canvas handed to it, so nothing here can hold up a scroll
   or a tap: drawn on the page's own thread the same sky took 610 ms of every second on a phone four times slower than
   the machine it was measured on, and 17 ms with the page alone. A browser that cannot hand a canvas over runs it on
   the page for the first ten seconds only.

   One canvas and not a layer a piece: an iPhone keeps every moving layer in the graphics memory whose running out once
   restarted the owner's phone (css/styles.css, .topbar), and a canvas of a phone's screen is one of 3 MB. */
(function (self) {
  "use strict";
  const HELLO_S = 10;                                  // the first seconds, when everything falls
  const REST = .42;                                    // the share that goes on falling after them, at half the frames
  const LATE = [16, 26];                               // seconds between two fireworks after them, at the top of a page only
  const rnd = (a, b) => a + Math.random() * (b - a);
  const pick = (list) => list[Math.floor(Math.random() * list.length)];
  const raf = self.requestAnimationFrame ? (f) => self.requestAnimationFrame(f) : (f) => setTimeout(() => f(performance.now()), 16);
  /* conf: { w, h, r, light, short, burst, show: [colours] or null, fall: [{ n, s, v, sway, spin, flip, up, across, blink,
     paper: [colours] or null, pics: [numbers] }] }. A picture's number has nothing on it until its picture has come. */
  self.QBSky = function (canvas, conf) {
    const cx = canvas.getContext("2d"), light = conf.light, specs = conf.fall, pics = {};
    let W = 0, H = 0, R = conf.r, pieces = [], booms = [], shells = [], dues = [], t = 0, last = 0, cut = conf.short ? .5 : 1, quiet = 0, nextShell = 0;
    let away = false, top = true, party = 0, going = false, ended = false, frames = 0, late = 0, cost = 0;
    const size = (w, h) => { W = w; H = h; canvas.width = Math.round(w * R); canvas.height = Math.round(h * R); };
    const born = (f, anywhere) => {
      const deep = Math.random(), s = f.s[0] + (f.s[1] - f.s[0]) * deep * deep, turns = f.paper || f.spin;
      const p = { f, i: Math.floor(Math.random() * (f.paper || f.pics).length), s, x: rnd(-10, W + 10), y: rnd(-20, H), v: f.v * rnd(.7, 1.05) * (.72 + .5 * deep), a: .55 + .4 * deep,
        ph: rnd(0, 6.28), fq: rnd(.5, 1.1), sw: (f.sway || 10) * rnd(.5, 1.2), r: turns ? rnd(0, 6.28) : 0, vr: (f.paper ? 2.2 : f.spin || 0) * rnd(-1, 1), fl: f.paper || f.flip ? rnd(2, 5) : 0, age: 0 };
      if (f.across) { p.dir = Math.random() < .5 ? 1 : -1; p.y = rnd(H * .1, H * .75); if (!anywhere) p.x = p.dir > 0 ? -40 : W + 40; }
      else if (!anywhere) p.y = f.up ? H + 24 : -24;
      return p;
    };
    // How many, by the screen: 26 of a look's first kind on a phone of 390 by 844, about 50 on a computer.
    const want = (f) => f.n * .045 * Math.sqrt(W * H) * cut * (t < HELLO_S ? 1 : conf.short ? 0 : Math.max(REST, 1 - (t - HELLO_S) / 6));
    const wanted = () => specs.reduce((n, f) => n + want(f), 0);
    const fill = (anywhere) => { for (const f of specs) for (let have = pieces.filter((p) => p.f === f).length; have < want(f); have++) pieces.push(born(f, anywhere)); };
    const later = (s, fn) => dues.push([t + s, fn]);
    /* A firework: it climbs, flashes, opens as a ball or a ring, and falls. All its sparks are one stroke of the pen. */
    const launch = (x, y, big) => shells.push({ x: x + rnd(-26, 26), y: Math.min(H * .9, y + H * .42), tx: x, ty: y, c: pick(conf.show), k: 0, big });
    const open = (s) => {
      const ring = Math.random() < .35, willow = !ring && Math.random() < .3, n = Math.round((W < 700 ? 46 : 70) * (cut < 1 ? .5 : 1)), r = Math.min(Math.min(W, H) * .62, 330) * s.big;
      const two = Math.random() < .45 ? pick(conf.show) : s.c;
      const spark = (v, a) => ({ x: s.tx, y: s.ty, vx: Math.cos(a) * v, vy: Math.sin(a) * v, q: Math.random() });
      booms.push({ x: s.tx, y: s.ty, c: s.c, k: 0, life: willow ? 2.2 : 1.55, g: willow ? 96 : 58, r,
        p: Array.from({ length: n }, (_, i) => spark(ring ? r * rnd(.94, 1) : r * Math.sqrt(1 - Math.pow(rnd(-1, 1), 2)) * rnd(.86, 1), i / n * 6.283 + rnd(-.07, .07))) });
      if (ring || two !== s.c) booms.push({ x: s.tx, y: s.ty, c: two, k: 0, life: 1.25, g: 50, r: 0, p: Array.from({ length: Math.round(n * .4) }, (_, i) => spark(r * rnd(.3, .5), i / n * 15.7)) });
    };
    const show = (many, over) => { if (conf.show) for (let i = 0; i < many; i++) later(rnd(0, .4) + i * over / many, () => launch(rnd(W * .14, W * .86), rnd(H * .13, H * .42), rnd(.7, 1.15))); };
    const burst = (n) => {                             // paper thrown up from the two corners at the foot of the screen
      const f = specs.find((x) => x.paper);
      if (f) for (let i = 0; i < n; i++) { const p = born(f, true); Object.assign(p, { x: W * (i % 2 ? .06 : .94), y: H * .98, bx: (i % 2 ? 1 : -1) * rnd(40, W * .8), by: -rnd(H * .7, H * 1.4), once: 1, a: 1, s: p.s * 1.25 }); pieces.push(p); }
    };
    const drawPiece = (p, dt) => {
      const f = p.f;
      p.age += dt; p.ph += dt * p.fq * 2; p.r += p.vr * dt;
      if (p.once) { p.x += p.bx * dt; p.y += p.by * dt; p.bx *= 1 - 1.5 * dt; p.by += (H * .9 - p.by * .9) * dt; if (p.y > H + 30 && p.by > 0) return false; }
      else if (f.across) p.x += p.dir * p.v * dt;
      else p.y += (f.up ? -1 : 1) * p.v * dt;
      if (!p.once && (f.across ? p.x < -50 || p.x > W + 50 : f.up ? p.y < -34 : p.y > H + 30)) {
        if (pieces.length > Math.ceil(wanted())) return false;
        Object.assign(p, born(f, false));
      }
      const x = p.x + (p.once ? 0 : Math.sin(p.ph) * p.sw), y = f.across ? p.y + Math.sin(p.ph * 1.7) * 9 : p.y;
      let a = p.a * Math.min(1, p.age * 1.4) * quiet;
      if (f.blink) a *= .25 + .75 * Math.abs(Math.sin(p.ph * .9));
      if (W > 1000 && !p.once && x > W * .17 && x < W * .79 && y > 120) a *= .62;      // over a computer's reading column, fainter
      cx.setTransform(R, 0, 0, R, 0, 0); cx.translate(x, y); if (p.r) cx.rotate(p.r);
      cx.globalAlpha = a;
      if (f.paper) { cx.scale(1, Math.cos(p.age * p.fl)); cx.fillStyle = f.paper[p.i]; cx.fillRect(-p.s * .32, -p.s / 2, p.s * .64, p.s); return true; }
      const pic = pics[f.pics[p.i]];
      if (!pic) return true;
      if (f.across) cx.scale(1, .62 + .38 * Math.abs(Math.sin(p.age * 7)));        // a bat's wings
      else if (p.fl) cx.scale(.35 + .65 * Math.abs(Math.cos(p.age * p.fl * .35)), 1);
      cx.drawImage(pic, -p.s / 2, -p.s / 2, p.s, p.s);
      return true;
    };
    const drawBoom = (b, dt) => {
      b.k += dt / b.life; if (b.k >= 1) return false;
      const drag = Math.pow(.09, dt), a = (b.k < .45 ? 1 : (1 - b.k) / .55) * quiet, end = b.k > .55;
      if (b.r && b.k < .12) {                          // the flash it opens with
        const f = cx.createRadialGradient(b.x, b.y, 0, b.x, b.y, b.r * .42); f.addColorStop(0, b.c); f.addColorStop(1, `${b.c}00`);
        cx.globalAlpha = .5 * (1 - b.k / .12) * quiet; cx.fillStyle = f; cx.fillRect(b.x - b.r, b.y - b.r, b.r * 2, b.r * 2);
      }
      const tail = .05 + .07 * Math.min(1, b.k * 4), heads = [];
      cx.beginPath();
      for (const s of b.p) {
        s.vx *= drag; s.vy = s.vy * drag + b.g * dt; s.x += s.vx * dt; s.y += s.vy * dt;
        cx.moveTo(s.x - s.vx * tail, s.y - s.vy * tail); cx.lineTo(s.x, s.y);
        if (!end || (s.q * 9 + b.k * 22) % 1 > .5) heads.push(s);                  // they twinkle as they go out
      }
      cx.globalAlpha = a * .5; cx.strokeStyle = b.c; cx.lineWidth = 1.3; cx.stroke();
      const h = 2.6 - b.k * 1.1;
      cx.globalAlpha = a; cx.fillStyle = b.k < .16 && !light ? "#fff" : b.c;
      for (const s of heads) cx.fillRect(s.x - h / 2, s.y - h / 2, h, h);
      return true;
    };
    const drawShell = (s, dt) => {
      s.k += dt / .66; if (s.k >= 1) { open(s); return false; }
      const e = 1 - (1 - s.k) * (1 - s.k), x = s.x + (s.tx - s.x) * e, y = s.y + (s.ty - s.y) * e;
      cx.globalAlpha = .85 * quiet * (1 - s.k * .6); cx.strokeStyle = s.c; cx.lineWidth = 2;
      cx.beginPath(); cx.moveTo(x, y); cx.lineTo(x + (s.x - s.tx) * .05, y + 26 * (1 - s.k) + 4); cx.stroke();
      return true;
    };
    const go = () => { if (!going && !ended) { going = true; last = 0; raf(frame); } };
    const frame = (now) => {
      if (ended) return;
      const gap = last ? now - last : 16;
      // Every other frame. The first one after a rest has none before it, and is drawn: skipped, it was skipped for ever.
      if (last && t > HELLO_S && !booms.length && !shells.length && gap < 30) return raf(frame);
      const dt = Math.min(.05, gap / 1000), began = performance.now(), out = away && t >= party;
      last = now; t += dt;
      quiet += ((out ? 0 : 1) - quiet) * Math.min(1, dt * 5);
      cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, canvas.width, canvas.height);
      if (out && quiet < .02) { going = false; return; }                             // told to go on, it goes on
      for (let i = dues.length; i--;) if (dues[i][0] <= t) dues.splice(i, 1)[0][1]();
      if (conf.show && !conf.short && t > HELLO_S && t > nextShell) { if (nextShell && top && quiet > .9) launch(rnd(W * .15, W * .85), rnd(H * .12, H * .3), .8); nextShell = t + rnd(...LATE); }
      fill(false);
      pieces = pieces.filter((p) => drawPiece(p, dt));
      cx.setTransform(R, 0, 0, R, 0, 0); cx.lineCap = "round";
      if (!light) cx.globalCompositeOperation = "lighter";
      shells = shells.filter((s) => drawShell(s, dt));
      booms = booms.filter((b) => drawBoom(b, dt));
      cx.globalCompositeOperation = "source-over"; cx.globalAlpha = 1;
      if (conf.short && t > HELLO_S && !pieces.length && !booms.length && !shells.length) return end();
      /* Too much for this phone? A hundred frames from the third second on: more than 12 ms of its own a frame, or two
         frames in three later than a twentieth of a second, and there is a third of it; again, and there is none. */
      if (t > 3 && frames < 100) {
        frames++; cost += performance.now() - began; if (gap > 50) late++;
        if (frames === 100 && (cost / 100 > 12 || late > 66)) { if (cut < 1) return end(); cut = .34; pieces.length = Math.ceil(pieces.length / 3); frames = late = cost = 0; }
      }
      raf(frame);
    };
    const end = () => { ended = true; cx.setTransform(1, 0, 0, 1, 0, 0); cx.clearRect(0, 0, canvas.width, canvas.height); };
    size(conf.w, conf.h); fill(true); show(W < 700 ? 6 : 9, 6); if (conf.burst) burst(W < 700 ? 46 : 80);
    go();
    return (m) => {                                    // what the page has to say
      if (m.pic) pics[m.pic.i] = m.pic.from;
      if (m.size) size(...m.size);
      if ("top" in m) top = m.top;
      if ("away" in m) { away = m.away; go(); }
      if (m.midnight) { party = t + 13; go(); show(18, 10); burst(W < 700 ? 60 : 110); later(4, () => burst(W < 700 ? 40 : 70)); }
      if (m.stop) end();
      if (m.look) return { pieces: pieces.length, booms: booms.length, shells: shells.length, pics: Object.keys(pics).length, t: +t.toFixed(1), quiet: +quiet.toFixed(2), cut, W, H, R, going, ended,
        ms: +(cost / Math.max(1, frames)).toFixed(2), late, frames };
    };
  };
  if (self.document) return;                           // on the page: js/holidays.js calls it
  let tell = null;
  self.onmessage = (e) => {
    const m = e.data;
    if (m.conf) { tell = self.QBSky(m.canvas, m.conf); return; }
    if (!tell) return;
    if (m.pic) { const c = new OffscreenCanvas(m.pic.data.width, m.pic.data.height); c.getContext("2d").putImageData(m.pic.data, 0, 0); m.pic.from = c; }
    const said = tell(m);
    if (said) self.postMessage(said);
  };
})(self);
