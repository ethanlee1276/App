/* THE SITE DRESSED FOR A HOLIDAY (30 December 2026). The owner: "Christmas time gets snow on the site and New Year's Day
   and eve gets a new years theme and all the other holidays ... literally all of them get themes too", and the same
   night: "There should NOT be a setting toggle for the themes, they wouldn't take over forever, just around those
   holiday times". So a look comes on by itself in the reader's own days around its holiday and goes by itself.

   A look is four things, all of them beside the page and none of them in it: what falls (one canvas over the page and
   under its bars, which nobody can tap), a string hung from the top bar, something small on the crown, and a sign that
   swings down once a day to say what day it is. No number, pick or button is moved, covered for long or restyled.
   A phone set to less movement gets the string, the crown's dress and the sign, and nothing falls.

   app.js (holidayLook) asks for this file only on the days named there, after the page is drawn: on every other day of
   the year it costs nobody anything. ?look=<key> shows any of them on any day (?look=xmas, ?look=july4).

   TO ADD A HOLIDAY: a row in DAYS (its key, its day, how many days before and after it), its look in LOOKS under the
   same key, any new picture in ART (a square of 24 by 24), and its row in WHEN in the test. The test then prints the
   list of days app.js should carry (LOOK_DAYS); it ends with 2031, and so do the moon's days below. */
(function () {
  "use strict";
  const root = document.documentElement;

  /* ------------------------------------------------------------------ the days */
  const nth = (y, m, wd, n) => {                       // the nth weekday of a month, or its last (n < 0)
    if (n < 0) { const e = new Date(y, m, 0); return [m, e.getDate() - (e.getDay() - wd + 7) % 7]; }
    return [m, 1 + (wd - new Date(y, m - 1, 1).getDay() + 7) % 7 + 7 * (n - 1)];
  };
  const plus = (y, [m, d], n) => { const e = new Date(y, m - 1, d + n); return [e.getMonth() + 1, e.getDate()]; };
  const easter = (y) => {                              // the Gregorian reckoning (Meeus)
    const a = y % 19, b = Math.floor(y / 100), c = y % 100, d = Math.floor(b / 4), e = b % 4;
    const g = Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3), h = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), l = (32 + 2 * e + 2 * i - h - c % 4) % 7, m = Math.floor((a + 11 * h + 22 * l) / 451);
    const n = h + l - 7 * m + 114;
    return [Math.floor(n / 31), n % 31 + 1];
  };
  /* Kept by the moon and not by our calendar: each year's first full day, 2027 to 2031, as the published tables have
     it (tests/test_the_site_dresses_for_every_holiday.py works the Hebrew ones out again by arithmetic). The new
     moon's own day can differ by one from country to country: each look has a day either side. */
  const MOON = {
    lunar: { 2027: [2, 6], 2028: [1, 26], 2029: [2, 13], 2030: [2, 3], 2031: [1, 23] },
    eid: { 2027: [3, 10], 2028: [2, 27], 2029: [2, 15], 2030: [2, 5], 2031: [1, 25] },
    adha: { 2027: [5, 16], 2028: [5, 5], 2029: [4, 24], 2030: [4, 14], 2031: [4, 3] },
    holi: { 2027: [3, 22], 2028: [3, 11], 2029: [3, 1], 2030: [3, 20], 2031: [3, 9] },
    passover: { 2027: [4, 22], 2028: [4, 11], 2029: [3, 31], 2030: [4, 18], 2031: [4, 8] },
    rosh: { 2027: [10, 2], 2028: [9, 21], 2029: [9, 10], 2030: [9, 28], 2031: [9, 18] },
    diwali: { lie: [["diya", "#C2562D", "#FFB347"], ["flower", "#F58A1F", "#FFD36B"], ["diya", "#A8326B", "#FFB347"], ["flower", "#FFB52E", "#C2562D"]], 2027: [10, 29], 2028: [10, 17], 2029: [11, 5], 2030: [10, 26], 2031: [11, 14] },
    hanukkah: { 2026: [12, 5], 2027: [12, 25], 2028: [12, 13], 2029: [12, 2], 2030: [12, 21], 2031: [12, 10] },
  };
  const moon = (k) => (y) => MOON[k][y] || null;
  const on = (m, d) => () => [m, d];
  /* [look, its day, days before, days after]: "just around those holiday times". Two that share a day: the one whose own
     day it is leads (New Year's always does), then the first in this list; it has the crown and the string, and the
     other its line on the sign and, on its own day, its pieces in the air. */
  const DAYS = [
    ["newyear", on(1, 1), 2, 0], ["xmas", on(12, 25), 10, 1], ["bowl", (y) => nth(y, 2, 0, 2), 0, 0],
    ["thanks", (y) => nth(y, 11, 4, 4), 2, 1], ["july4", on(7, 4), 1, 0], ["halloween", on(10, 31), 4, 0],
    ["easter", easter, 2, 0], ["love", on(2, 14), 2, 0], ["patrick", on(3, 17), 1, 0],
    ["lunar", moon("lunar"), 1, 2], ["mlk", (y) => nth(y, 1, 1, 3), 0, 0], ["presidents", (y) => nth(y, 2, 1, 3), 0, 0],
    ["mardi", (y) => plus(y, easter(y), -47), 1, 0], ["mother", (y) => nth(y, 5, 0, 2), 1, 0],
    ["memorial", (y) => nth(y, 5, 1, -1), 0, 0], ["juneteenth", on(6, 19), 0, 0], ["father", (y) => nth(y, 6, 0, 3), 1, 0],
    ["labor", (y) => nth(y, 9, 1, 1), 0, 0], ["columbus", (y) => nth(y, 10, 1, 2), 0, 0], ["veterans", on(11, 11), 0, 0],
    ["muertos", on(11, 2), 1, 0],
    ["hanukkah", moon("hanukkah"), 1, 7], ["kwanzaa", on(12, 26), 0, 6], ["passover", moon("passover"), 1, 1],
    ["rosh", moon("rosh"), 1, 1], ["eid", moon("eid"), 1, 1], ["adha", moon("adha"), 1, 1],
    ["diwali", moon("diwali"), 1, 1], ["holi", moon("holi"), 0, 1],
    // Last, so that a holy day on the same date leads them (Passover on Earth Day in 2027, Eid al-Adha on 5 May 2028).
    ["fools", on(4, 1), 0, 0], ["cinco", on(5, 5), 0, 0], ["earth", on(4, 22), 0, 0],
  ];
  const midnight = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  /* The looks of a day, first the one that leads: [{key, day}], day 0 its own day, -1 its eve, 1 the day after. */
  function looksOn(date) {
    const today = midnight(date), out = [];
    for (const [key, when, before, after] of DAYS) {
      for (const y of [today.getFullYear(), today.getFullYear() + 1, today.getFullYear() - 1]) {
        const md = when(y);
        if (!md) continue;
        const n = Math.round((today - new Date(y, md[0] - 1, md[1])) / 86400000);
        if (n >= -before && n <= after) { out.push({ key, day: n, year: y }); break; }
      }
    }
    const first = (k) => (k.key === "newyear" ? 0 : k.day === 0 ? 1 : 2);
    return out.sort((a, b) => first(a) - first(b)).slice(0, 2);
  }

  /* ------------------------------------------------------------------ the pictures, each in a box of 24 */
  const P = (d, f, more = "") => `<path d="${d}" fill="${f}" ${more}/>`;
  const L = (d, c, w = 1.4, more = "") => `<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" ${more}/>`;
  const C = (x, y, r, f, more = "") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" ${more}/>`;
  const turn = (n, inner, x = 12, y = 12) => Array.from({ length: n }, (_, i) => `<g transform="rotate(${360 / n * i} ${x} ${y})">${inner}</g>`).join("");
  const STAR = "M12 1.6l3.1 7 7.6.7-5.7 5 1.7 7.5-6.7-3.9-6.7 3.9 1.7-7.5-5.7-5 7.6-.7z";
  const HEART = "M12 21.2C5.2 15.8 2.2 12.4 2.2 8.6 2.2 5.4 4.6 3.4 7.2 3.4c2 0 3.8 1.1 4.8 3 1-1.9 2.8-3 4.8-3 2.6 0 5 2 5 5.2 0 3.8-3 7.2-9.8 12.6z";
  const ART = {
    flake: (c) => turn(6, L("M12 12V1.8M9.5 3.6L12 6.1 14.5 3.6M10.2 7.4L12 9.2 13.8 7.4", c, 1.25)),
    star: (c, d) => P(STAR, c) + P("M12 1.6l3.1 7 7.6.7L12 12z M12 12l6.7 9.8-6.7-3.9z M12 12L5.3 21.8 7 14.3z M1.3 9.3l7.6-.7L12 12z", d || "#fff", 'opacity=".22"'),
    glint: (c) => P("M12 .8Q12.9 11.1 23.2 12 12.9 12.9 12 23.2 11.1 12.9.8 12 11.1 11.1 12 .8z", c),
    ball: (c, d) => P("M10.2 1.8h3.6v4.4h-3.6z", d) + C(12, 14, 8.2, c) + P("M12 22.2a8.2 8.2 0 0 0 7.6-11.3c.4 6-4 9.6-9.6 9.7l-2.5-.2A8.2 8.2 0 0 0 12 22.2z", "#000", 'opacity=".2"')
      + P("M7.2 12.6a5.4 5.4 0 0 1 4.2-4.1c.9-.1 1 .9.2 1.2a5 5 0 0 0-3 3.2c-.3.9-1.6.6-1.4-.3z", "#fff", 'opacity=".6"'),
    bulb: (c, d) => P("M9.8 1.5h4.4v5H9.8z", d) + P("M12 22.6C6.6 17.6 6.4 10.6 9.6 6.4h4.8c3.2 4.2 3 11.2-2.4 16.2z", c) + P("M9.6 9.6c-.9 2-.8 4.4.2 6.4", "none", `stroke="#fff" stroke-width="1.3" stroke-linecap="round" opacity=".65"`),
    heart: (c) => P(HEART, c) + P("M5 9.2c-.2-2 1-3.5 2.7-3.6", "none", 'stroke="#fff" stroke-width="1.5" stroke-linecap="round" opacity=".6"'),
    clover: (c, d) => L("M12 12.5c.4 4 1.4 7 3.6 9.6", d, 1.7) + [0, 120, 240].map((r) => `<g transform="rotate(${r} 12 11.4) translate(6.6 .2) scale(.45)">${P(HEART, c)}</g>`).join("")
      + [0, 120, 240].map((r) => `<g transform="rotate(${r} 12 11.4)">${L("M12 10.6V4.4", d, .8, 'opacity=".55"')}</g>`).join(""),
    egg: (c, d, e) => P("M12 1.6c4.6 0 8 7 8 12a8 8 0 0 1-16 0c0-5 3.4-12 8-12z", c) + P("M4.9 9.6l2.4 2 2.4-2 2.3 2 2.3-2 2.4 2 2.4-2c.5 1.3.8 2.6.9 3.8H4c.1-1.2.4-2.5.9-3.8z", d)
      + [6.8, 10.3, 13.8, 17.3].map((x) => C(x, 16.8, 1.1, e)).join("") + P("M7.4 7.2c.6-1.7 1.5-3 2.5-3.7", "none", 'stroke="#fff" stroke-width="1.2" stroke-linecap="round" opacity=".7"'),
    pumpkin: (c, d) => P("M11 6.4c-.2-2 .3-3.6 1.9-4.6l1.6 1c-1 .8-1.3 2-1.2 3.6z", "#5E8F3A") + `<ellipse cx="6.8" cy="14" rx="5" ry="7.4" fill="${c}"/><ellipse cx="17.2" cy="14" rx="5" ry="7.4" fill="${c}"/><ellipse cx="12" cy="14" rx="5.4" ry="8" fill="${c}"/>`
      + L("M9.1 7.4c-1.8 4-1.8 9.2 0 13.2M14.9 7.4c1.8 4 1.8 9.2 0 13.2", "#000", .8, 'opacity=".22"') + P("M5.9 13.2L8 9.8l2.1 3.4zM13.9 13.2L16 9.8l2.1 3.4zM6 15.6l2 .8 1-1 1.4 1.2 1.6-1 1.6 1 1.4-1.2 1 1 2-.8c-.8 2.8-3.2 4.2-6 4.2s-5.2-1.4-6-4.2z", d),
    bat: (c) => P("M12 8.4l1.2-2 .9 2.2c1.5-.5 2.6-1.6 3.2-3.4 3 .6 5.2 2.8 6.2 6.4-1.8-.7-3.3-.4-4.3 1-1.3-.9-2.6-.8-3.6.4-1.1 1.2-2.3 2.7-3.6 4.8-1.3-2.1-2.5-3.6-3.6-4.8-1-1.2-2.3-1.3-3.6-.4-1-1.4-2.5-1.7-4.3-1 1-3.6 3.2-5.8 6.2-6.4.6 1.8 1.7 2.9 3.2 3.4l.9-2.2z", c),
    ghost: (c, d) => P("M12 2c4.5 0 7.4 3.4 7.4 8.2v11.2l-2.5-1.9-2.4 2-2.5-2-2.5 2-2.4-2-2.5 1.9V10.2C4.6 5.4 7.5 2 12 2z", c) + `<ellipse cx="9.2" cy="10" rx="1.3" ry="1.9" fill="${d}"/><ellipse cx="14.8" cy="10" rx="1.3" ry="1.9" fill="${d}"/><ellipse cx="12" cy="14.3" rx="1.4" ry="1.8" fill="${d}"/>`,
    maple: (c, d) => P("M12 1.2l2 4.2 2.6-1.5-.8 5 4.7-1.4-1.3 2.9 3.2 1.4-5 4.3.9 2-6-.7.2 5h-1l.2-5-6 .7.9-2-5-4.3 3.2-1.4-1.3-2.9 4.7 1.4-.8-5L10 5.4z", c) + L("M12 6.5v11M12 13.5l4.6-2.7M12 13.5l-4.6-2.7", d, .8, 'opacity=".5"'),
    oak: (c, d) => P("M12 1.5c1.8.7 2.6 2 2.3 3.8 1.9.1 2.9 1.3 2.5 3.3 1.9.5 2.4 2 1.4 3.8 1.3 1.1 1.2 2.7-.3 3.8-1.4 1.1-3.2 1.7-5.2 1.8l.3 4.5h-2l.3-4.5c-2-.1-3.8-.7-5.2-1.8-1.5-1.1-1.6-2.7-.3-3.8-1-1.8-.5-3.3 1.4-3.8-.4-2 .6-3.2 2.5-3.3-.3-1.8.5-3.1 2.3-3.8z", c) + L("M12 5v12.5M12 10l3-2.2M12 10L9 7.8M12 14.2l3.6-2.4M12 14.2l-3.6-2.4", d, .8, 'opacity=".5"'),
    petal: (c, d) => P("M12 2c5 3.5 7.5 8 6 13.5C17 19 14.7 21 12 22c-2.7-1-5-3-6-6.5C4.5 10 7 5.5 12 2z", c) + P("M12 5c1.6 4.5 1.6 9.5 0 15-1.6-5.5-1.6-10.5 0-15z", d, 'opacity=".45"'),
    flower: (c, d) => turn(5, `<ellipse cx="12" cy="6" rx="4" ry="5" fill="${c}"/>`) + C(12, 12, 3.2, d),
    tulip: (c, d) => L("M12 12v10.5", d, 1.7) + P("M12 21c-3.8-.3-6-2.4-6.6-6 3.6.2 5.8 2 6.6 6zM12.2 20c.5-3 2.3-4.7 5.4-5-.2 3-2.2 4.8-5.4 5z", d) + P("M5.8 2.5l3.1 2.6L12 1.5l3.1 3.6 3.1-2.6c1 6.6-1.2 10.7-6.2 11-5-.3-7.2-4.4-6.2-11z", c) + P("M12 1.5l3.1 3.6c.4 3.7-.6 6.6-3.1 8.4-2.5-1.8-3.5-4.7-3.1-8.4z", "#fff", 'opacity=".22"'),
    lantern: (c, d) => L("M12 .8v3", d, 1.2) + P("M8.5 3.4h7v2h-7zM8.5 16.8h7v2h-7z", d) + `<ellipse cx="12" cy="11.1" rx="8.6" ry="6.2" fill="${c}"/>` + L("M12 5v12.2M8.3 5.7c-1.7 3.5-1.7 7.3 0 10.8M15.7 5.7c1.7 3.5 1.7 7.3 0 10.8", d, .8, 'opacity=".75"') + L("M12 19v4.2M10.4 19v3M13.6 19v3", d, .9),
    football: (c, d) => `<g transform="rotate(-35 12 12)"><path d="M1 12C4 6.6 7.6 4.6 12 4.6S20 6.6 23 12c-3 5.4-6.6 7.4-11 7.4S4 17.4 1 12z" fill="${c}"/>${L("M7.5 12h9M9.3 10.4v3.2M12 10.2v3.6M14.7 10.4v3.2", d, 1.3)}${L("M4.6 8.4c1 2.4 1 4.8 0 7.2M19.4 8.4c-1 2.4-1 4.8 0 7.2", d, 1.2, 'opacity=".9"')}</g>`,
    candle: (c, d) => P("M12 1c2.6 2.9 3 5 0 7.4C9 6 9.4 3.9 12 1z", d) + P("M12 4c1.1 1.4 1.2 2.4 0 3.6-1.2-1.2-1.1-2.2 0-3.6z", "#FFF3C4") + `<rect x="8.6" y="9.4" width="6.8" height="13.6" rx="1.4" fill="${c}"/>` + P("M9.8 10.5h1.3v11.3H9.8z", "#fff", 'opacity=".4"'),
    diya: (c, d) => P("M12.4 1.2c3 3.6 3.2 6.2.2 9.2-3.2-2.8-3.2-5.6-.2-9.2z", d) + P("M12.5 5c1.3 1.7 1.3 3 0 4.5-1.4-1.5-1.3-2.8 0-4.5z", "#FFF3C4") + P("M1.5 11.5c6 1.9 15 1.9 21 0-.6 6.7-4.6 10.3-10.5 10.3S2.1 18.2 1.5 11.5z", c) + L("M4.3 15.6c4.9 1.6 10.5 1.6 15.4 0", "#fff", .9, 'opacity=".45" stroke-dasharray=".1 2.2"'),
    dreidel: (c, d) => P("M11 1.2h2v5h-2z", d) + P("M4.8 6h14.4v8.6L12 22.8l-7.2-8.2z", c) + L("M9.2 9v4.2h5.4M14.6 9v4.2M11.8 9.2v2.2", d, 1.3),
    crescent: (c, d) => P("M15.6 2.6A10 10 0 1 0 21.8 16 8.4 8.4 0 1 1 15.6 2.6z", c) + `<g transform="translate(13.2 5) scale(.38)">${P(STAR, d || c)}</g>`,
    globe: (c, d) => C(12, 12, 10.2, c) + P("M5.2 5.6c2.4-.6 4.2.2 5.2 1.6.6 1.6-1.2 2-1.7 3.4-.4 1.5-2 1.2-2.7 2.8-.6 1.3-2.2 1-3.9-.5a10.2 10.2 0 0 1 3.1-7.3zM13 3c2.3-.2 4.6.6 6.2 2.2-.4 1.2-1.8 1.3-2.9.8C15 5.6 13 4.8 13 3zM13.5 10.5c2-.8 4.8-.4 6.3 1 .4 2.7-1 4.6-2.3 6.3-1.6 1-2.4-.4-2.3-2.2.1-1.9-2.7-2.6-1.7-5.1zM7.5 15.5c1.7 0 2.6 1.3 2 3-.5 1-1.5 1.4-2.2.7-.9-1-.9-2.9.2-3.7z", d) + P("M6.2 7.4a7.6 7.6 0 0 1 4-3", "none", 'stroke="#fff" stroke-width="1.2" stroke-linecap="round" opacity=".5"'),
    leaf: (c, d) => P("M21.5 2.5C10 2.5 3 8 3 15.2c0 2 .6 3.8 1.5 5.3C13.5 21.5 21.5 15 21.5 2.5z", c) + L("M2.5 22.5C6 15.5 11 10.5 17 7", d, 1.3),
    flag: (c, d) => L("M5 1.5v21.5", "#C9A24A", 1.7) + P("M5.8 3c4.6-2 8.6 2 14.7.2v9.6c-6.1 1.8-10.1-2.2-14.7-.2z", "#fff") + P("M5.8 5.1c4.6-2 8.6 2 14.7.2v1.7c-6.1 1.8-10.1-2.2-14.7-.2zM5.8 8.7c4.6-2 8.6 2 14.7.2v1.7c-6.1 1.8-10.1-2.2-14.7-.2zM5.8 12c4.6-2 8.6 2 14.7.2v1c-6.1 1.8-10.1-2.2-14.7-.2z", c) + P("M5.8 3c2.2-1 4.3-.5 6.5.1v5.2c-2.2-.6-4.3-1.1-6.5-.1z", d),
    skull: (c, d, e) => P("M12 1.8c5.4 0 9 3.6 9 8.6 0 3-1.4 5-3.5 6.2v3.2c0 1.6-1.1 2.6-2.7 2.6H9.2c-1.6 0-2.7-1-2.7-2.6v-3.2C4.4 15.4 3 13.4 3 10.4c0-5 3.6-8.6 9-8.6z", c) + C(8.3, 11, 2.7, d) + C(15.7, 11, 2.7, d) + C(8.3, 11, 1.1, e) + C(15.7, 11, 1.1, e) + P("M12 13.6l1.3 2.2h-2.6z", d) + L("M9 18.6h6M10.5 17.8v1.7M12 17.8v1.7M13.5 17.8v1.7", d, .9) + turn(5, `<ellipse cx="12" cy="3.9" rx=".9" ry="1.3" fill="${e}"/>`, 12, 5.6),
    apple: (c, d) => L("M12 7c-.2-2.3.5-4 2-5.2", "#7A5230", 1.5) + P("M13 5c.8-2.2 2.7-3.2 5.3-2.9-.3 2.4-2.2 3.6-5.3 2.9z", d) + P("M12 7.2c2.3-1.6 5-1.5 6.9.1 2.5 2.2 2.3 6.8-.2 11-1.8 3-3.9 4.5-6.7 3.3-2.8 1.2-4.9-.3-6.7-3.3-2.5-4.2-2.7-8.8-.2-11C7 5.7 9.7 5.6 12 7.2z", c) + P("M6 11.5c.1-1.6.8-2.7 2-3.2", "none", 'stroke="#fff" stroke-width="1.5" stroke-linecap="round" opacity=".6"'),
    cup: (c, d) => P("M6 2h12c.6 5.4-1.3 9.5-5 10.5v6.3l4 1.6V22H7v-1.6l4-1.6v-6.3C7.3 11.5 5.4 7.4 6 2z", c) + P("M7.4 5.6h9.2c-.4 2.8-2 4.9-4.6 5.1-2.6-.2-4.2-2.3-4.6-5.1z", d),
    tie: (c, d) => P("M9 1.5h6l1.2 3.3-2.4 2.4h-3.6L7.8 4.8z", d) + P("M10.2 7.2h3.6l3 11-4.8 4.6-4.8-4.6z", c) + P("M9.3 10.6l5.3 2.7.5 1.9-6.4-3.2zM8.2 14.6l7.7 3.9-.8.9-7.3-3.7z", "#fff", 'opacity=".45"'),
    bunny: (c, d) => `<ellipse cx="8.3" cy="7" rx="2.7" ry="6.5" fill="${c}" transform="rotate(-9 8.3 7)"/><ellipse cx="15.7" cy="7" rx="2.7" ry="6.5" fill="${c}" transform="rotate(9 15.7 7)"/><ellipse cx="8.4" cy="7.3" rx="1.2" ry="4.5" fill="${d}" transform="rotate(-9 8.4 7.3)"/><ellipse cx="15.6" cy="7.3" rx="1.2" ry="4.5" fill="${d}" transform="rotate(9 15.6 7.3)"/>` + C(12, 16.2, 6.8, c, 'stroke="#D9C9BC" stroke-width=".6"') + C(9.5, 15.3, 1, "#3B2F2A") + C(14.5, 15.3, 1, "#3B2F2A") + P("M12 18.9l-1.2-1.3h2.4z", d),
    bead: (c) => C(12, 12, 9, c) + C(8.9, 8.7, 2.3, "#fff", 'opacity=".6"'),
    dove: (c, d) => P("M2 13.5c2.7.3 4.6-.4 6-2.2C6.9 8 7 4.8 8.6 1.8c1.9 3 4.4 4.7 7.6 5.3 1.6-1.9 3.6-2.5 5.9-1.7-.7.6-1.1 1.3-1.3 2.1l1.9 1-2.3.6c-.6 5.2-3.7 8.5-8.8 9.1-1.7.9-3 2.3-4 4.2-.7-1.3-.8-2.6-.3-3.9-2.5-.8-4.3-2.5-5.3-5z", c) + L("M9.6 4.5c.4 3.6 2.1 6.3 5.2 7.9", d, .9, 'opacity=".6"') + C(19.3, 7.7, .7, d),
    poppy: (c, d) => turn(4, `<ellipse cx="12" cy="6.6" rx="5.4" ry="5" fill="${c}"/>`) + turn(4, L("M12 9.5V6", "#000", .7, 'opacity=".25"')) + C(12, 12, 3, d) + turn(8, C(12, 8, .55, d)),
    pennant: (c, d) => P("M1.5 0h21L12 21.5z", c) + P("M4.8 0h14.4l-1.3 2.7H6.1z", d || "#fff", 'opacity=".35"'),
    papel: (c, d) => P("M1 0h22v17.5q-2.2 4-4.4 0-2.2 4-4.4 0-2.2 4-4.4 0-2.2 4-4.4 0Q3.2 21.5 1 17.5z", c) + `<g fill="${d}">` + turn(6, `<ellipse cx="12" cy="6" rx="1.3" ry="2.1"/>`, 12, 9.2) + C(12, 9.2, 1.1, d) + [[4.5, 4], [19.5, 4], [4.5, 14.4], [19.5, 14.4]].map(([x, y]) => `<path d="M${x} ${y - 1.7}l1.5 1.7-1.5 1.7-1.5-1.7z"/>`).join("") + "</g>",
    sun: (c, d) => turn(8, L("M12 1.5v3.4", c, 1.9)) + C(12, 12, 5.6, c) + C(12, 12, 3.6, d, 'opacity=".5"'),
    /* what the crown wears */
    santa: () => P("M3.5 17.5C4.5 8 10 2.5 17 4.5c3 .9 4.4 3 4.7 6l-2.7.6c-.6-1.6-1.4-2.3-2.6-2.4 1.7 2.6 2.6 5.4 2.8 8.8z", "#D8342B") + P("M10.5 16.5c.5-4 2.2-7 5.9-7.8 1.7 2.6 2.6 5.4 2.8 8.8z", "#000", 'opacity=".16"') + `<rect x="1.5" y="16.5" width="20" height="5" rx="2.5" fill="#fff" stroke="#B9C6D6" stroke-width=".7"/>` + C(20.9, 12.3, 2.7, "#fff", 'stroke="#B9C6D6" stroke-width=".7"'),
    party: () => P("M12.5 1.5L21 21c-5.5 2.2-11.5 2.2-17 0z", "#E9A400") + P("M10.3 6.6l4.6 1.7 1.7 3.9L8.4 11zM7 14.2l11 3 1.5 3.4-14 .1z", "#fff", 'opacity=".75"') + turn(7, L("M12.5 2.6V.2", "#FFE7A8", 1.3), 12.5, 2.6) + C(12.5, 2.6, 1.7, "#FFF3D0"),
    witch: () => P("M10 16.5C10.5 10 12 5 18.5 1.5c-.9 2.6-.6 4.5.3 6.7.9 2.3 1.3 5 1.2 8.3z", "#5B3B8C") + `<ellipse cx="12.8" cy="18.2" rx="11" ry="3" fill="#432A6B"/>` + P("M9.9 14.5c3.3 1.3 6.9 1.3 10.1 0v2.8c-3.3 1.1-6.9 1.1-10.2 0z", "#F28C1E") + `<rect x="13.3" y="14.9" width="3.4" height="2.9" rx=".5" fill="none" stroke="#FFD36B" stroke-width="1"/>`,
    tophat: () => P("M6.5 3.5c3.6-1.3 7.4-1.3 11 0l-.7 13H7.2z", "#1F8A4C") + P("M7 12.2c3.3.9 6.7.9 10 0l-.2 3.5c-3.1.9-6.5.9-9.6 0z", "#14351F") + `<rect x="10" y="12.3" width="4" height="3.6" rx=".6" fill="none" stroke="#FFC93C" stroke-width="1.3"/>` + `<ellipse cx="12" cy="18" rx="10.5" ry="2.9" fill="#1F8A4C"/>`,
    samhat: () => P("M6.5 3.2c3.6-1.3 7.4-1.3 11 0l-.7 13.3H7.2z", "#fff") + P("M7 3.1l1.9-.5.4 13.9H7.4zM11.1 2.3h1.9v14.2h-1.9zM15.2 2.6l1.9.5-.4 13.4h-1.9z", "#C8202F") + P("M7 11.8c3.3.9 6.7.9 10 0l-.2 3.9c-3.1.9-6.5.9-9.6 0z", "#26407F") + `<g transform="translate(9.9 11.7) scale(.18)">${P(STAR, "#fff")}</g>` + `<ellipse cx="12" cy="18" rx="10.5" ry="2.9" fill="#26407F"/>`,
    jester: () => P("M12 20c-5 0-7.5-.6-9-2C4 11 3.5 8 1.5 5.5 6 5 9 7.5 10 11c.3-4.5 1.3-7 4-9.5 1.5 3 1.7 6 1 9.5 1.5-2.8 4-4.5 7.5-4-2.5 3-2.5 6-1.5 11-1.5 1.4-4 2-9 2z", "#7A3FA8") + P("M10 11c.3-4.5 1.3-7 4-9.5 1.5 3 1.7 6 1 9.5l-1.5 9h-3z", "#23A35A") + C(1.7, 5.7, 1.6, "#F5B301") + C(14, 1.7, 1.6, "#F5B301") + C(22.3, 7, 1.6, "#F5B301") + P("M3 18c5.5 1.8 12.5 1.8 18 0v2.8c-5.5 1.7-12.5 1.7-18 0z", "#F5B301"),
  };
  const svg = (inner, w = 24, h = 24, box = `0 0 ${w} ${h}`) => `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${box}">${inner}</svg>`;
  const uri = (s) => `data:image/svg+xml,${encodeURIComponent(s)}`;
  /* A white picture (a dove, a star, a pennant) has a thin grey edge on the light look: without it, it was not there. */
  const lightLook = () => root.getAttribute("data-theme") === "light";
  const drawn = (a, c) => (lightLook() && c.length && [1, 3, 5].every((i) => parseInt(c[0].slice(i, i + 2), 16) > 212) ? `<g stroke="#8592A6" stroke-width=".9">${ART[a](...c)}</g>` : ART[a](...c));

  /* ------------------------------------------------------------------ the looks
     fall: what comes down (or up, or across): `a` its picture ("paper" is confetti, "soft" a snow dot), `c` its colours,
     `l` those of the light look where the first would not be seen on it, `n` how many beside the others, `s` its size.
     show: fireworks. crown: [picture, colours, left, top, size, turned]. hang: what hangs on the string, in turn.
     lie: what has come to rest along the phone's bottom bar or a computer's last line: "snow", or [picture, colours]s.
     say(day, date): the sign's two lines. */
  const GOLD = "#FFC93C", CREAM = "#F6E7BC", SILVER = "#C9D1DC", RED = "#D8342B", GREEN = "#2FA45B", BLUE = "#3C7DD9", NAVY = "#2B4C9B", WHITE = "#FFFFFF";
  const FLAG = [["pennant", "#C8202F"], ["pennant", WHITE, "#C8202F"], ["pennant", NAVY]];
  const paper = (n, ...c) => ({ a: "paper", n, s: [5, 9], v: 62, c, l: c.map((x) => (x === WHITE ? "#9AA7B8" : x === CREAM ? "#D9A520" : x === SILVER ? "#8E9AAB" : x)) });
  const glints = (n, ...c) => ({ a: "glint", n, s: [6, 15], v: 26, blink: 1, c, l: c.map(() => "#D9960A") });
  const WEEK = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  const BEASTS = ["Rat", "Ox", "Tiger", "Rabbit", "Dragon", "Snake", "Horse", "Goat", "Monkey", "Rooster", "Dog", "Pig"];
  const LOOKS = {
    newyear: { lie: [["paper", GOLD], ["paper", CREAM], ["paper", SILVER], ["star", GOLD]], fall: [paper(.75, GOLD, CREAM, SILVER, GOLD), glints(.4, "#FFE7A8", WHITE)], show: [GOLD, "#FFE7A8", WHITE, "#FF9F43", "#9FD0FF"],
      crown: ["party", [], 25, -9, 25, 16], hang: [["star", GOLD], ["ball", SILVER, "#8E9AAB"], ["star", CREAM], ["ball", GOLD, "#A87A12"]], glow: GOLD,
      say: (day, d) => (day === 0 ? ["Happy New Year", `Welcome to ${d.getFullYear()}`] : [day === -1 ? "Happy New Year’s Eve" : "Happy New Year", day === -1 ? "" : `${d.getFullYear() + 1} is almost here`]) },
    xmas: { lie: "snow", fall: [{ a: "soft", n: 1.6, s: [4, 10], v: 38, sway: 14, c: [WHITE], l: ["#A9C1DB"] }, { a: "flake", n: .45, s: [9, 17], v: 46, sway: 18, spin: .5, c: [WHITE, "#DCEBFA"], l: ["#8FB0D2", "#A9C1DB"] }],
      crown: ["santa", [], 22, -7, 25, 12], hang: [["bulb", RED, "#8C7A55"], ["bulb", "#3FC36B", "#8C7A55"], ["bulb", GOLD, "#8C7A55"], ["bulb", "#4AA3F0", "#8C7A55"]], glow: 1,
      say: (day) => (day === 0 ? ["Merry Christmas", ""] : day === 1 ? ["Happy Holidays", ""] : day === -1 ? ["Merry Christmas Eve", ""] : [`${-day} days to Christmas`, ""]) },
    bowl: { fall: [paper(.7, GOLD, WHITE, GREEN, SILVER), { a: "football", n: .16, s: [15, 22], v: 60, spin: 1.4, c: [["#9A5527", WHITE]] }], burst: 1,
      crown: ["football", ["#9A5527", WHITE], 26, -6, 21, 0], hang: [["pennant", GOLD], ["football", "#9A5527", WHITE], ["pennant", GREEN], ["football", "#9A5527", WHITE]],
      say: () => ["Super Bowl Sunday", "The last game of the season"] },
    thanks: { lie: [["maple", "#D9531E", "#7A2A0C"], ["oak", "#C98A2B", "#6B430F"], ["maple", "#E9A227", "#8A5A0B"], ["maple", "#B5341C", "#5E170A"]], fall: [{ a: "maple", n: .34, s: [13, 22], v: 44, sway: 30, spin: .9, flip: 1, c: [["#D9531E", "#7A2A0C"], ["#E9A227", "#8A5A0B"], ["#B5341C", "#5E170A"]] }, { a: "oak", n: .22, s: [12, 20], v: 40, sway: 34, spin: .8, flip: 1, c: [["#C98A2B", "#6B430F"], ["#A8622A", "#5A3110"]] }],
      crown: ["maple", ["#D9531E", "#7A2A0C"], 27, -7, 21, 14], hang: [["maple", "#D9531E", "#7A2A0C"], ["pumpkin", "#F28C1E", "#F28C1E"], ["oak", "#C98A2B", "#6B430F"], ["pumpkin", "#F28C1E", "#F28C1E"]],
      say: (day) => (day === 0 ? ["Happy Thanksgiving", ""] : day > 0 ? ["Happy Thanksgiving weekend", ""] : [day === -1 ? "Thanksgiving is tomorrow" : "Thanksgiving is Thursday", ""]) },
    july4: { fall: [{ a: "star", n: .4, s: [8, 15], v: 48, spin: 1.2, flip: 1, c: ["#E0313F", WHITE, "#4C82E0"], l: ["#C8202F", "#8FA3C4", NAVY] }, paper(.4, "#E0313F", WHITE, "#4C82E0")], show: ["#FF5A5F", WHITE, "#6FA8FF", GOLD],
      crown: ["samhat", [], 24, -8, 24, 13], hang: FLAG, say: (day) => (day === 0 ? ["Happy Fourth of July", ""] : ["The Fourth of July is tomorrow", ""]) },
    halloween: { lie: [["oak", "#C96A1E", "#6B330F"], ["pumpkin", "#F28C1E", "#2A1605"], ["oak", "#8E5A2A", "#4A2C10"], ["maple", "#B5541C", "#5E2A0A"]], fall: [{ a: "bat", n: .2, s: [18, 32], v: 70, across: 1, c: ["#7B62A8", "#5B4A7A"], l: ["#4A3A68", "#5B4A7A"] }, { a: "oak", n: .22, s: [11, 18], v: 42, sway: 32, spin: .9, flip: 1, c: [["#C96A1E", "#6B330F"], ["#8E5A2A", "#4A2C10"]] }, { a: "ghost", n: .07, s: [18, 26], v: 16, up: 1, sway: 22, c: [["#F4F1FA", "#2B2440"]], l: [["#CFC7E2", "#2B2440"]] }],
      crown: ["witch", [], 21, -9, 27, 10], hang: [["pumpkin", "#F28C1E", "#2A1605"], ["bat", "#7B62A8"], ["pumpkin", "#F28C1E", "#2A1605"], ["ghost", "#F4F1FA", "#2B2440"]], glow: "#F28C1E",
      say: (day) => (day === 0 ? ["Happy Halloween", ""] : [day === -1 ? "Halloween is tomorrow" : `Halloween in ${-day} days`, ""]) },
    // The first of its days is Good Friday, which nobody is wished happy.
    easter: { lie: [["tulip", "#F48FB1", "#3E9B54"], ["egg", "#F7A8C4", "#7CC8F2", "#FFE27A"], ["flower", "#F9D14B", "#B5651D"], ["egg", "#9BDCB0", "#F7F1A0", "#F7A8C4"]], fall: [{ a: "petal", n: .5, s: [8, 14], v: 34, sway: 34, spin: .8, flip: 1, c: [["#F7B6CC", "#E57FA3"], ["#FBD9E5", "#F0A5BF"], ["#FFFFFF", "#F3C3D3"]], l: [["#EF8FB0", "#D45F88"], ["#F3AFC6", "#DB7A9C"]] }, { a: "flower", n: .1, s: [11, 16], v: 32, sway: 26, spin: .7, c: [["#F9D14B", "#B5651D"], ["#B79CF0", "#F9D14B"]] }],
      crown: ["bunny", ["#F7F1EA", "#F2A9BE"], 26, -9, 23, 8], hang: [["egg", "#F7A8C4", "#7CC8F2", "#FFE27A"], ["egg", "#9BDCB0", "#F7F1A0", "#F7A8C4"], ["egg", "#8EC5F5", "#FFE27A", "#FFFFFF"], ["egg", "#D3B4F5", "#9BDCB0", "#FFE27A"]],
      say: (day) => (day === 0 ? ["Happy Easter", ""] : [day === -2 ? "Easter is Sunday" : "Happy Easter weekend", ""]) },
    love: { fall: [{ a: "heart", n: .5, s: [9, 19], v: 34, up: 1, sway: 20, c: ["#F0486E", "#FF8FA8", "#C9264B"] }], crown: ["heart", ["#F0486E"], 28, -5, 18, 14], hang: [["heart", "#F0486E"], ["heart", "#FFB3C4"], ["heart", "#C9264B"], ["heart", "#FF8FA8"]],
      say: (day, d) => (day === 0 ? ["Happy Valentine’s Day", ""] : [`Valentine’s Day is ${day === -1 ? "tomorrow" : WEEK[(d.getDay() - day) % 7]}`, ""]) },
    patrick: { lie: [["clover", "#2FA45B", "#1C6B3A"], ["clover", "#5CC46F", "#2A7F45"], ["bead", GOLD]], fall: [{ a: "clover", n: .42, s: [11, 20], v: 42, sway: 24, spin: .9, flip: 1, c: [["#2FA45B", "#1C6B3A"], ["#5CC46F", "#2A7F45"]] }, paper(.25, GOLD, "#2FA45B")], crown: ["tophat", [], 23, -8, 25, 13], hang: [["clover", "#2FA45B", "#1C6B3A"], ["bead", GOLD], ["clover", "#5CC46F", "#2A7F45"], ["bead", GOLD]],
      say: (day) => (day === 0 ? ["Happy St. Patrick’s Day", ""] : ["St. Patrick’s Day is tomorrow", ""]) },
    lunar: { fall: [{ a: "lantern", n: .14, s: [18, 30], v: 20, up: 1, sway: 16, c: [["#D3202A", "#F6C445"], ["#E0452A", "#FFD978"]] }, paper(.45, "#D3202A", GOLD, "#F6C445")], show: ["#FF5247", GOLD, "#FFE7A8"], crown: ["lantern", ["#D3202A", "#F6C445"], 28, -5, 22, 0], hang: [["lantern", "#D3202A", "#F6C445"], ["bead", GOLD], ["lantern", "#D3202A", "#F6C445"], ["bead", GOLD]], glow: "#FF6A3C",
      say: (day, d) => ["Happy Lunar New Year", `Year of the ${BEASTS[((day < 0 && d.getMonth() === 11 ? d.getFullYear() + 1 : d.getFullYear()) - 4) % 12]}`] },
    mlk: { fall: [{ a: "soft", n: .35, s: [3, 7], v: 12, up: 1, sway: 10, c: ["#FFE7A8"], l: ["#D9A520"] }], crown: ["dove", [WHITE, "#7E8AA0"], 26, -7, 21, 0], hang: [["bead", "#6E93D6"], ["dove", WHITE, "#7E8AA0"], ["bead", GOLD], ["dove", WHITE, "#7E8AA0"]], say: () => ["Martin Luther King Jr. Day", "Remembering Dr. King"] },
    presidents: { fall: [{ a: "star", n: .22, s: [7, 13], v: 30, spin: .8, flip: 1, c: ["#E0313F", WHITE, "#4C82E0"], l: ["#C8202F", "#8FA3C4", NAVY] }], crown: ["flag", ["#C8202F", NAVY], 27, -6, 21, 6], hang: FLAG, say: () => ["Presidents’ Day", ""] },
    mardi: { fall: [paper(.6, "#8E44C9", GREEN, GOLD), glints(.2, GOLD)], crown: ["jester", [], 22, -8, 25, 10], hang: [["bead", "#8E44C9"], ["bead", GOLD], ["bead", GREEN], ["bead", GOLD]], say: (day) => (day === 0 ? ["Happy Mardi Gras", "Let the good times roll"] : ["Mardi Gras is tomorrow", ""]) },
    fools: { fall: [Object.assign(paper(.6, "#F0486E", GOLD, GREEN, "#4AA3F0", "#8E44C9"), { up: 1 })], crown: ["jester", [], 22, -8, 25, 10], hang: [["pennant", "#F0486E"], ["pennant", GOLD], ["pennant", GREEN], ["pennant", "#4AA3F0"]], say: () => ["Happy April Fools’ Day", "The confetti is the joke. The picks are real."] },
    mother: { lie: [["tulip", "#E8487A", "#3E9B54"], ["flower", "#F48FB1", GOLD], ["tulip", "#F9B233", "#3E9B54"]], fall: [{ a: "petal", n: .5, s: [8, 14], v: 34, sway: 34, spin: .8, flip: 1, c: [["#F48FB1", "#D45F88"], ["#FBD9E5", "#F0A5BF"]], l: [["#EF8FB0", "#D45F88"], ["#F3AFC6", "#DB7A9C"]] }], crown: ["tulip", ["#E8487A", "#3E9B54"], 28, -6, 22, 14], hang: [["flower", "#F48FB1", GOLD], ["tulip", "#E8487A", "#3E9B54"], ["flower", "#FFFFFF", GOLD], ["tulip", "#F9B233", "#3E9B54"]], say: (day) => (day === 0 ? ["Happy Mother’s Day", ""] : ["Mother’s Day is tomorrow", ""]) },
    memorial: { fall: [], crown: ["flag", ["#C8202F", NAVY], 27, -6, 21, 6], hang: [["poppy", "#D3202A", "#241A1A"], ["star", WHITE], ["poppy", "#D3202A", "#241A1A"], ["star", "#6E93D6"]], say: () => ["Memorial Day", "Remembering those who gave their lives"] },
    juneteenth: { fall: [{ a: "star", n: .28, s: [8, 14], v: 40, spin: 1, flip: 1, c: [WHITE, "#E0313F", "#4C82E0"], l: ["#C8202F", NAVY, "#D9A520"] }, paper(.35, "#E0313F", GREEN, GOLD)], crown: ["star", [WHITE, "#C8202F"], 28, -6, 20, 12], hang: [["pennant", "#C8202F"], ["star", WHITE], ["pennant", NAVY], ["star", GOLD]], say: () => ["Happy Juneteenth", "Freedom Day"] },
    father: { fall: [paper(.4, "#3C6FB5", SILVER, GOLD)], crown: ["tie", ["#3C6FB5", "#26487A"], 29, -3, 22, 8], hang: [["tie", "#3C6FB5", "#26487A"], ["bead", GOLD], ["tie", "#A33A3A", "#6E2222"], ["bead", GOLD]], say: (day) => (day === 0 ? ["Happy Father’s Day", ""] : ["Father’s Day is tomorrow", ""]) },
    labor: { fall: [{ a: "star", n: .2, s: [7, 13], v: 32, spin: .8, flip: 1, c: ["#E0313F", WHITE, "#4C82E0"], l: ["#C8202F", "#8FA3C4", NAVY] }], crown: ["sun", ["#F6B73C", WHITE], 27, -7, 21, 0], hang: FLAG, say: () => ["Happy Labor Day", ""] },
    columbus: { fall: [{ a: "maple", n: .22, s: [12, 20], v: 40, sway: 30, spin: .8, flip: 1, c: [["#D9531E", "#7A2A0C"], ["#E9A227", "#8A5A0B"]] }], crown: ["maple", ["#D9531E", "#7A2A0C"], 27, -7, 21, 14], hang: [["maple", "#D9531E", "#7A2A0C"], ["sun", "#F6B73C", WHITE], ["oak", "#C98A2B", "#6B430F"], ["sun", "#F6B73C", WHITE]], say: () => ["Indigenous Peoples’ Day", "and Columbus Day"] },
    veterans: { fall: [], crown: ["flag", ["#C8202F", NAVY], 27, -6, 21, 6], hang: FLAG, say: () => ["Veterans Day", "Thank you to everyone who served"] },
    muertos: { lie: [["flower", "#F58A1F", "#B9560A"], ["flower", "#FFB52E", "#C77A0A"], ["candle", "#F4EBDD", "#FFB347"]], fall: [{ a: "petal", n: .6, s: [7, 12], v: 34, sway: 30, spin: .9, flip: 1, c: [["#F58A1F", "#B9560A"], ["#FFB52E", "#C77A0A"]] }], crown: ["skull", ["#FBF7EE", "#2B2440", "#E8487A"], 26, -7, 21, 8], hang: [["papel", "#8E44C9", "#241433"], ["papel", "#F0486E", "#3A0F1C"], ["papel", "#F58A1F", "#3A1E05"], ["papel", "#23A35A", "#08290F"]], flat: 1, glow: "#F58A1F", say: () => ["Día de los Muertos", "Day of the Dead"] },
    cinco: { fall: [paper(.6, "#23A35A", WHITE, "#D8342B", GOLD)], crown: ["flower", ["#F0486E", GOLD], 28, -5, 19, 0], hang: [["papel", "#23A35A", "#08290F"], ["papel", "#F0486E", "#3A0F1C"], ["papel", "#FFB52E", "#3A2505"], ["papel", "#4AA3F0", "#0A2238"]], flat: 1, say: () => ["Happy Cinco de Mayo", ""] },
    earth: { lie: [["leaf", "#58B368", "#2E7A43"], ["flower", WHITE, GOLD], ["leaf", "#8CCB5E", "#4B8A2C"]], fall: [{ a: "leaf", n: .4, s: [9, 16], v: 38, sway: 32, spin: .9, flip: 1, c: [["#58B368", "#2E7A43"], ["#8CCB5E", "#4B8A2C"]] }], crown: ["globe", ["#3C8FD9", "#58B368"], 27, -6, 20, 0], hang: [["leaf", "#58B368", "#2E7A43"], ["globe", "#3C8FD9", "#58B368"], ["leaf", "#8CCB5E", "#4B8A2C"], ["flower", WHITE, GOLD]], say: () => ["Happy Earth Day", ""] },
    hanukkah: { fall: [glints(.35, "#9FC9FF", WHITE), { a: "star", n: .2, s: [7, 13], v: 28, spin: .7, c: ["#6FA8FF", SILVER], l: [BLUE, "#8E9AAB"] }], crown: ["dreidel", ["#3C7DD9", WHITE], 28, -6, 21, 12], hang: [["dreidel", "#3C7DD9", WHITE], ["candle", "#8FC1FF", "#FFB347"], ["dreidel", SILVER, NAVY], ["candle", WHITE, "#FFB347"]], glow: "#FFC46B",
      say: (day) => (day < 0 ? ["Happy Hanukkah", "It begins tonight"] : day === 7 ? ["Happy Hanukkah", "The last day"] : ["Happy Hanukkah", `Tonight is night ${day + 2} of 8`]) },
    kwanzaa: { fall: [paper(.45, "#D3202A", GREEN, GOLD)], crown: ["candle", ["#D3202A", "#FFB347"], 30, -7, 22, 0], hang: [["candle", "#D3202A", "#FFB347"], ["candle", "#3A3532", "#FFB347"], ["candle", "#2FA45B", "#FFB347"], ["bead", GOLD]], glow: "#FFB347", say: (day) => ["Happy Kwanzaa", `Day ${day + 1} of 7`] },
    passover: { fall: [{ a: "petal", n: .32, s: [8, 13], v: 30, sway: 30, spin: .7, flip: 1, c: [["#FFFFFF", "#D9C7F0"], ["#E3D4F7", "#B79CE0"]], l: [["#C9B2E8", "#9B7BC9"]] }], crown: ["cup", ["#E3B23C", "#7A1F3D"], 28, -5, 21, 0], hang: [["cup", "#E3B23C", "#7A1F3D"], ["leaf", "#58B368", "#2E7A43"], ["cup", SILVER, "#7A1F3D"], ["leaf", "#58B368", "#2E7A43"]], say: (day) => ["Happy Passover", day < 0 ? "It begins tonight" : ""] },
    rosh: { fall: [glints(.35, GOLD, "#FFE7A8")], crown: ["apple", [RED, "#58B368"], 28, -5, 20, 6], hang: [["apple", RED, "#58B368"], ["bead", "#F0A81E"], ["apple", "#C8202F", "#58B368"], ["bead", "#F0A81E"]], say: (day) => ["Shanah Tovah", day < 0 ? "Rosh Hashanah begins tonight" : "Happy Rosh Hashanah"] },
    eid: { fall: [glints(.4, GOLD, "#FFE7A8"), { a: "star", n: .15, s: [7, 12], v: 22, spin: .5, c: [GOLD, "#7FD6C2"], l: ["#D9960A", "#1F8F78"] }], crown: ["crescent", ["#F0C14B", "#FFE7A8"], 27, -6, 20, 0], hang: [["crescent", "#F0C14B", "#FFE7A8"], ["lantern", "#1F8F78", "#F0C14B"], ["star", GOLD], ["lantern", "#1F8F78", "#F0C14B"]], glow: GOLD, say: (day) => ["Eid Mubarak", day < 0 ? "Eid al-Fitr" : "Happy Eid al-Fitr"] },
    adha: { fall: [glints(.4, GOLD, "#FFE7A8"), { a: "star", n: .15, s: [7, 12], v: 22, spin: .5, c: [GOLD, "#9FC9FF"], l: ["#D9960A", BLUE] }], crown: ["crescent", ["#F0C14B", "#FFE7A8"], 27, -6, 20, 0], hang: [["crescent", "#F0C14B", "#FFE7A8"], ["lantern", "#2B5FA8", "#F0C14B"], ["star", GOLD], ["lantern", "#2B5FA8", "#F0C14B"]], glow: GOLD, say: (day) => ["Eid Mubarak", day < 0 ? "Eid al-Adha" : "Happy Eid al-Adha"] },
    diwali: { fall: [{ a: "petal", n: .35, s: [7, 12], v: 32, sway: 30, spin: .9, flip: 1, c: [["#F58A1F", "#B9560A"], ["#FFB52E", "#C77A0A"], ["#E0457B", "#97204A"]] }, glints(.35, "#FFE7A8", GOLD)], show: [GOLD, "#FF9F43", "#FF6FA8", "#FFE7A8"], crown: ["diya", ["#C2562D", "#FFB347"], 27, -7, 22, 0], hang: [["diya", "#C2562D", "#FFB347"], ["flower", "#F58A1F", "#FFD36B"], ["diya", "#A8326B", "#FFB347"], ["flower", "#FFB52E", "#C2562D"]], glow: "#FFB347", say: (day) => ["Happy Diwali", day < 0 ? "The festival of lights" : ""] },
    holi: { fall: [{ a: "soft", n: 1.1, s: [7, 20], v: 30, up: 1, sway: 26, c: ["#FF5FA2", "#FFC93C", "#4AC6F0", "#7BD65A", "#B06BF0", "#FF8A3C"] }], crown: ["flower", ["#FF5FA2", GOLD], 28, -5, 19, 0], hang: [["bead", "#FF5FA2"], ["bead", GOLD], ["bead", "#4AC6F0"], ["bead", "#7BD65A"], ["bead", "#B06BF0"], ["bead", "#FF8A3C"]], say: () => ["Happy Holi", "The festival of colors"] },
  };

  /* ------------------------------------------------------------------ the sky (js/holidaysky.js draws it, beside the page)
     It comes with the day's sign, once a day, for five seconds, and as the year turns for ten; then its canvas goes. The
     page only says how large the screen is, what the pieces look like, and when to hold still: while something is typed,
     on the pages with a moving picture of their own, in a tab nobody sees. */
  const SKY_MS = 9000, NIGHT_MS = 14000;
  // On the light page a firework of white, cream or pale blue is not seen: the same one, deeper.
  const DEEP = { [WHITE]: "#8E9AAB", "#FFE7A8": "#D9960A", [GOLD]: "#D9960A", "#9FD0FF": BLUE, "#6FA8FF": BLUE };
  const sparks = (look) => (look.show || []).map((c) => (lightLook() && DEEP[c]) || c);
  function sky(looks, midnight) {
    const lead = LOOKS[looks[0].key], light = lightLook();
    const fall = lead.fall.concat(...looks.slice(1).filter((k) => k.day === 0 && looks[0].key !== "newyear").map((k) => LOOKS[k.key].fall.map((f) => Object.assign({}, f, { n: f.n * .7 }))));
    if (!fall.length && !lead.show) return null;       // a day of remembrance: nothing falls
    const cv = document.createElement("canvas");
    cv.className = "hol-sky"; cv.setAttribute("aria-hidden", "true");
    let W = 0, H = 0, R = 1, tell = null, over = null, said = "";
    const waiting = [], say = (m) => (tell ? tell(m) : waiting.push(m));
    const size = () => {
      const w = root.clientWidth, h = Math.max(window.innerHeight, root.clientHeight);
      // An iPhone's address bar folds and opens as a page is scrolled: the canvas keeps the tallest it has been.
      if (w === W && h <= H) return;
      H = w === W ? Math.max(h, H) : h; W = w;
      cv.style.width = `${W}px`; cv.style.height = `${H}px`;
      if (tell || waiting.length) say({ size: [W, H] });
    };
    size(); R = Math.min(window.devicePixelRatio || 1, W < 900 ? 1.5 : 1.25);
    /* A piece's picture is drawn once, at its largest, on a small canvas of its own, and handed over. */
    let count = 0;
    const picture = (f, col) => {
      const i = count++, px = Math.ceil(f.s[1] * R * 1.15), c = document.createElement("canvas"), g = c.getContext("2d", { willReadFrequently: true });
      c.width = c.height = px;
      const send = () => { try { say({ pic: over ? { i, data: g.getImageData(0, 0, px, px) } : { i, from: c } }); } catch (e) { /* never drawn: that piece is not seen */ } };
      if (f.a === "soft") {
        const s = g.createRadialGradient(px / 2, px / 2, 0, px / 2, px / 2, px / 2);
        s.addColorStop(0, col); s.addColorStop(.45, col); s.addColorStop(1, `${col}00`);
        g.fillStyle = s; g.fillRect(0, 0, px, px); setTimeout(send, 0);
      } else {
        const img = new Image();
        img.onload = () => { if (g) g.drawImage(img, 0, 0, px, px); send(); };
        img.src = uri(svg(ART[f.a](...[].concat(col)), px, px, "0 0 24 24"));
      }
      return i;
    };
    over = cv.transferControlToOffscreen && window.Worker ? new Worker("js/holidaysky.js") : null;
    const conf = { w: W, h: H, r: R, light, short: !over, midnight: !!midnight, burst: !!lead.burst, show: lead.show ? sparks(lead) : null, fall: fall.map((f) => {
      const c = (light && f.l) || f.c;
      return Object.assign({}, f, { a: 0, c: 0, l: 0, paper: f.a === "paper" ? c : null, pics: f.a === "paper" ? null : c.map((x) => picture(f, x)) });
    }) };
    const ready = (fn) => { tell = fn; waiting.splice(0).forEach(tell); };
    if (over) {
      const off = cv.transferControlToOffscreen();
      over.postMessage({ conf, canvas: off }, [off]); over.onerror = () => stop();
      ready((m) => over.postMessage(m));
    } else loadRoom("js/holidaysky.js").then((ok) => ok && window.QBSky && ready(window.QBSky(cv, conf)));
    const away = () => {
      const v = typeof state !== "undefined" && state ? state.view : "", e = document.activeElement;
      return document.hidden || v === "pbp" || v === "sim" || !!(e && /^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) && !/^(checkbox|radio|range|button)$/.test(e.type));
    };
    const heed = () => { const m = { away: away() }, s = JSON.stringify(m); if (s !== said) { said = s; say(m); } };
    const HEEDS = ["focusin", "focusout", "hashchange"];
    const stop = () => {
      clearInterval(beat); clearTimeout(done); window.removeEventListener("resize", size); document.removeEventListener("visibilitychange", heed);
      HEEDS.forEach((e) => window.removeEventListener(e, heed));
      if (over) over.terminate(); else say({ stop: 1 });
      cv.remove(); if (worn && worn.sky === it) worn.sky = null;
    };
    const beat = setInterval(heed, 1000), done = setTimeout(stop, midnight ? NIGHT_MS : SKY_MS);
    window.addEventListener("resize", size, { passive: true }); document.addEventListener("visibilitychange", heed);
    HEEDS.forEach((e) => window.addEventListener(e, heed));
    document.body.appendChild(cv); heed();
    const it = { stop,
      look: () => new Promise((ok) => { if (!over) return ok(tell ? tell({ look: 1 }) : null); over.onmessage = (e) => ok(e.data); say({ look: 1 }); }) };
    return it;
  }

  /* ------------------------------------------------------------------ the string under the top bar
     A tile of the string is one picture, repeated by the browser: nothing is drawn or measured as the page moves. */
  const HANG = 24, STEP = 24;                          // its height, and the room each piece has on the string
  function stringTile(look) {
    const all = look.hang.length * STEP, swags = Math.max(1, Math.round(all / 96)), w = all / swags;
    let wire = "", hung = "", glow = "";
    for (let i = 0; i < swags; i++) wire += `M${i * w} 1Q${(i + .5) * w} ${look.flat ? 3 : 13} ${(i + 1) * w} 1`;
    look.hang.forEach(([a, ...c], i) => {
      const x = (i + .5) * STEP, k = (x % w) / w, y = 1 + (look.flat ? 4 : 24) * k * (1 - k), big = a === "bead" ? .42 : a === "pennant" || a === "papel" ? .62 : .58;
      const w2 = 24 * big, tilt = a === "pennant" || a === "papel" ? (k - .5) * (look.flat ? 0 : -14) : (i % 2 ? 6 : -5);
      hung += `<g transform="translate(${(x - w2 / 2).toFixed(2)} ${(y - .4).toFixed(2)}) rotate(${tilt.toFixed(1)} ${w2 / 2} 0) scale(${big})">${drawn(a, c)}</g>`;
      if (look.glow) glow += `<circle cx="${x}" cy="${(y + w2 * .62).toFixed(1)}" r="9" fill="url(#g${i})" class="g"/><radialGradient id="g${i}"><stop offset="0" stop-color="${look.glow === 1 ? c[0] : look.glow}" stop-opacity=".75"/><stop offset="1" stop-color="${look.glow === 1 ? c[0] : look.glow}" stop-opacity="0"/></radialGradient>`;
    });
    const part = (odd) => glow.split("<circle").slice(1).filter((x, i) => i % 2 === odd).map((x) => `<circle${x}`).join("");
    const box = `0 0 ${all} ${HANG}`;
    return { w: all, base: uri(svg(L(wire, look.wire || "#8C7A55", 1.1) + hung, all, HANG, box)), glows: look.glow ? [0, 1].map((o) => uri(svg(part(o), all, HANG, box))) : [] };
  }

  /* What has come to rest: one tile again, along the top of the phone's bottom bar, or a computer's last line. */
  function lieTile(look) {
    const h = 18;
    if (look.lie === "snow") {
      const w = 240, top = "M0 11C12 5 26 6 40 10S66 13 84 7 116 4 134 9 166 13 184 8 222 6 240 11";
      return uri(svg(`<path d="${top}V${h}H0Z" fill="${lightLook() ? "#E4ECF5" : "#F4F8FD"}"/>${L(top, lightLook() ? "#A9C1DB" : "#C6D8EC", 1.1)}`, w, h, `0 0 ${w} ${h}`));
    }
    const n = 15, w = 264; let out = "";
    for (let i = 0; i < n; i++) {                      // laid by the counting numbers, so that it lies the same on every page
      const [a, ...c] = look.lie[(i * 7) % look.lie.length], q = (i * 0.618) % 1, up = /tulip|candle|egg|diya|pumpkin/.test(a);
      const s = (a === "paper" ? 7 : up ? 15 : 12) + q * 4, x = i * w / n + q * 6, y = h - s * (up ? .98 : .74) + (q - .3) * 2, r = up ? (q - .5) * 16 : q * 330;
      const one = a === "paper" ? `<rect x="7" y="3" width="10" height="17" fill="${c[0]}"/>` : drawn(a, c);
      for (const dx of x + s > w ? [0, -w] : [0]) out += `<g transform="translate(${(x + dx).toFixed(1)} ${y.toFixed(1)}) rotate(${r.toFixed(0)} ${s / 2} ${s / 2}) scale(${(s / 24).toFixed(3)})">${one}</g>`;
    }
    return uri(svg(out, w, h, `0 0 ${w} ${h}`));
  }

  /* ------------------------------------------------------------------ putting a look on */
  const SEEN = "qb_look";                              // the day this device has read its sign for
  const FELL = "qb_look_fell";                         // the day something last fell on it
  let worn = null, read = "", skied = "";
  const el = (cls, html = "", tag = "div") => { const e = document.createElement(tag); e.className = cls; if (html) e.innerHTML = html; return e; };
  const wall = () => !!document.querySelector(".on-wall");   // on <html> it is boot.js's guess, until the server has answered
  const FADE = 48;                                     // pixels read down: the string has gone up with the page and faded away
  const fade = (n) => {
    if (!n) return;
    const y = Math.max(0, window.scrollY);
    n.style.opacity = y >= FADE ? "0" : String(1 - y / FADE);
    n.classList.toggle("up", y >= FADE);
  };
  /* Where the top bar ends (the sign-up page has none: the string hangs from the edge), and how high the phone's
     bottom bar stands. With no bar at the foot (a phone on its side, a field being typed in) nothing lies there;
     a computer has its last line. */
  const place = () => {
    if (!worn) return;
    const bar = document.querySelector(".topbar"), r = bar && bar.getBoundingClientRect();
    root.style.setProperty("--hol-top", `${r && r.height ? Math.max(9, Math.round(r.bottom + Math.min(0, window.scrollY))) : 9}px`);
    const tabs = document.getElementById("tabbar"), b = tabs && tabs.getBoundingClientRect(), pile = document.querySelector(".hol-lie");
    if (!pile) return;
    const under = b && b.width > root.clientWidth * .6 && b.height, desk = !under && root.clientWidth > 900 && matchMedia("(hover: hover)").matches;
    pile.hidden = !(under || desk); pile.style.bottom = `${under ? Math.round(b.height) : 0}px`;
  };
  const words = (k, date) => LOOKS[k.key].say(k.day, date);
  const isEve = (looks) => looks[0].key === "newyear" && looks[0].day === -1;
  function signHTML(looks, date) {
    const [head, line] = words(looks[0], date), [a, c] = LOOKS[looks[0].key].crown;
    const also = looks[1] ? words(looks[1], date)[0] : "";
    return `<span class="hol-pic" aria-hidden="true">${svg(drawn(a, c), 38, 38, "0 0 24 24")}</span><span class="hol-words"><b${head.length > 22 ? ' class="long"' : ""}>${head}</b>${
      isEve(looks) ? `<span class="hol-clock" aria-hidden="true">${date.getFullYear() + 1} in <b>${left(date)}</b></span>` : line ? `<span>${line}</span>` : ""}${also ? `<span>${also}</span>` : ""}</span>`;
  }
  // Seconds to midnight, on the reader's own clock.
  const secs = (now) => Math.max(0, Math.ceil((new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1) - now) / 1000));
  const left = (now) => {
    const s = secs(now), two = (n) => String(n).padStart(2, "0");
    return `${s >= 3600 ? `${Math.floor(s / 3600)}:` : ""}${s >= 3600 ? two(Math.floor(s / 60) % 60) : Math.floor(s / 60)}:${two(s % 60)}`;
  };
  /* Nobody can read the sign now: a tab behind another, the sign-up page, or something fixed over the place it comes
     down to (a sheet, a menu, the first visit's tour, a field at full screen). It waits until it can be read. */
  const unread = () => {
    if (document.hidden || wall()) return true;
    const bar = parseInt(root.style.getPropertyValue("--hol-top"), 10) || 0;
    for (let n = document.elementFromPoint(root.clientWidth / 2, bar + 50); n && n !== document.body; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.position === "fixed" && +s.zIndex > 39) return true;               // the sign's own layer (css .hol-sign)
    }
    return false;
  };
  const noSign = () => document.querySelectorAll(".hol-sign").forEach((n) => n.remove());
  /* It swings down, stays a few seconds, and goes; a tap or Escape sends it off. The strip is on the page a moment before
     its words are: a screen reader says what comes into a status it knows, and is silent about one born with its words. */
  function sign(html, stay) {
    noSign();
    const n = el("hol-sign"), key = (e) => { if (e.key === "Escape") go(); };
    const go = () => { document.removeEventListener("keydown", key); if (!n.isConnected || n.classList.contains("off")) return; n.classList.add("off"); setTimeout(() => n.remove(), 420); };
    n.setAttribute("role", "status");
    n.addEventListener("click", go); document.addEventListener("keydown", key);
    document.body.appendChild(n);
    setTimeout(() => { n.innerHTML = `<button type="button" class="hol-board">${html}</button>`; }, 90);
    if (stay) setTimeout(go, stay);
    return go;
  }
  // Nothing falls for a reader who asked for less movement, for the system's own high-contrast colours, or for less data.
  const calm = () => (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce), (forced-colors: active)").matches) || !!(navigator.connection && navigator.connection.saveData);
  function takeOff() {
    if (!worn) return;
    if (worn.sky) worn.sky.stop();
    worn.nodes.forEach((n) => n.remove()); clearInterval(worn.clock); clearTimeout(worn.hello);
    noSign(); root.removeAttribute("data-look"); worn = null;
  }
  /* The last hour of the year: a small clock at the foot of the bar, on every page. Its last minute is on the sign, and at
     midnight the new year's look goes on with its fireworks, on whatever page is open. */
  function countdown() {
    const now = new Date(), s = secs(now);
    if (now.getMonth() !== 11 || now.getDate() !== 31) return wear();
    let tag = document.querySelector(".hol-tag");
    if (s <= 3600 && s > 60 && !tag) { tag = el("hol-tag"); tag.setAttribute("aria-hidden", "true"); document.body.appendChild(tag); worn.nodes.push(tag); }
    if (tag) { tag.hidden = wall(); if (s > 60) tag.textContent = `${now.getFullYear() + 1} in ${left(now)}`; else tag.remove(); }
    // Whoever opens the page in it, or comes back to it, has the count too, and the day's own sign does not take its place.
    if (s <= 60 && !worn.last && !unread()) { worn.last = 1; clearTimeout(worn.hello); sign(signHTML(worn.looks, now), 0); }
    const clock = document.querySelector(".hol-sign .hol-clock b");
    if (clock) clock.textContent = left(now);
  }
  /* A look asked for by its name is shown as on its own day, the next one to come (?look=eve: this last evening). */
  const EVE = [{ key: "newyear", day: -1 }];
  const ownDay = (key) => { const d = new Date(); for (let i = 0; i < 400; i++) { const x = new Date(d.getFullYear(), d.getMonth(), d.getDate() + i, 12); if (looksOn(x).some((k) => k.key === key && k.day === 0)) return x; } return d; };
  // Its sheet is in (css :root names --hol-top). Bare, the canvas is a box as tall as the screen at the foot of the page.
  const dressed = () => !!getComputedStyle(root).getPropertyValue("--hol-top");
  function wear(asked) {
    // In a tab nobody looks at nothing changes: a year that turned behind another window had spent its sign and its
    // fireworks before anybody came back to it. Looked at again, it is asked again (the last lines of this file).
    if (!document.body || document.hidden || !dressed()) return worn;
    const now = new Date(), named = asked === "eve" || LOOKS[asked];
    const looks = asked === "eve" ? EVE : named ? [{ key: asked, day: 0 }] : looksOn(now);
    const id = looks.map((k) => k.key + k.day).join() + lightLook() + calm();
    if (worn && worn.id === id) return worn;
    const midnight = worn && isEve(worn.looks) && looks.length && looks[0].key === "newyear" && looks[0].day === 0 && now - new Date(now.getFullYear(), 0, 1) < 60000;
    takeOff();
    if (!looks.length) return null;
    const lead = LOOKS[looks[0].key], tile = stringTile(lead), nodes = [], date = named && asked !== "eve" ? ownDay(asked) : now;
    root.setAttribute("data-look", looks[0].key);
    const add = (cls, html, style) => { const n = el(cls, html); n.setAttribute("aria-hidden", "true"); Object.assign(n.style, style); document.body.appendChild(n); nodes.push(n); return n; };
    const line = add("hol-string", tile.glows.map((g) => `<i style="background-image:url('${g}')"></i>`).join(""), { backgroundImage: `url("${tile.base}")` });
    fade(line);
    line.addEventListener("animationend", () => line.classList.remove("tw"));
    if (lead.lie) add("hol-lie", "", { backgroundImage: `url("${lieTile(lead)}")` });
    const home = document.getElementById("brand-home"), mark = document.getElementById("brand-logo"), [a, c, x, y, s, r] = lead.crown;
    if (home && mark) {                                // the places are for a mark of 44 pixels, a phone's
      const k = (mark.offsetWidth || 44) / 44, hat = el("hol-crown", svg(drawn(a, c), s * k, s * k, "0 0 24 24"), "span");
      hat.setAttribute("aria-hidden", "true");
      hat.style.cssText = `left:${mark.offsetLeft + x * k}px;top:${mark.offsetTop + y * k}px;transform:rotate(${r}deg)`;
      home.appendChild(hat); nodes.push(hat);
    }
    worn = { id, looks, nodes, sky: null, clock: 0, hello: 0, last: 0 };
    place();
    const eve = isEve(looks), day = `${looks[0].key}${looks[0].day}:${now.toDateString()}`, shelf = () => (eve ? sessionStorage : localStorage);
    let seen = ""; try { seen = shelf().getItem(SEEN) || ""; } catch (e) { /* no storage: at every visit */ }
    const greet = () => {                              // the day's sign, once, and only when it can be read
      if (eve && !asked && secs(new Date()) <= 60) return;                     // the last minute has its own (countdown)
      if (unread()) { worn.hello = setTimeout(greet, 500); return; }
      // What falls comes down with it, and the string's lights go round: once a day, though the last evening's sign comes at every visit.
      let fell = ""; try { fell = localStorage.getItem(FELL) || ""; localStorage.setItem(FELL, day); } catch (e) { /* the same */ }
      if (midnight || named || (fell !== day && skied !== day)) {
        skied = day; line.classList.toggle("tw", !!lead.glow);
        if (!calm()) try { worn.sky = sky(looks, midnight); } catch (e) { /* no canvas or no worker to be had: the rest of the look stays */ }
      }
      sign(signHTML(looks, named ? date : new Date()), midnight ? 10000 : eve ? 9000 : 6500);
      read = day; try { shelf().setItem(SEEN, day); } catch (e) { /* the same */ }
    };
    if (midnight) greet(); else if (read !== day && (named || seen !== day)) worn.hello = setTimeout(greet, 900);
    if (eve) {                                         // as the second turns: a beat of its own skipped one now and then, and was up to a second late for midnight
      const mine = worn, count = asked ? () => { const b = document.querySelector(".hol-sign .hol-clock b"); if (b) b.textContent = left(new Date()); } : countdown;
      const beat = () => { count(); if (worn === mine) mine.clock = setTimeout(beat, 1015 - Date.now() % 1000); };
      beat();
    }
    return worn;
  }
  window.QBHoliday = { DAYS, looksOn, ART, LOOKS, svg, uri, stringTile, lieTile, sparks, signHTML, left, sign, wear, takeOff, worn: () => worn };
  if (!document.body) return;                          // read by a test
  const asked = (/[?&]look=([a-z0-9]+)/.exec(location.search) || [])[1];
  wear(asked);
  // The sheet and this file are fetched side by side: where the sheet is the later one, once it is in (loadRoom answers then).
  if (!dressed() && typeof loadRoom === "function") loadRoom("js/holidays.js", "css/holidays.css").then(() => wear(asked));
  const eyes = window.ResizeObserver && new ResizeObserver(place);
  for (const n of [document.querySelector(".topbar"), document.getElementById("tabbar")]) if (eyes && n) eyes.observe(n);
  window.addEventListener("resize", place, { passive: true });
  window.addEventListener("scroll", () => fade(document.querySelector(".hol-string")), { passive: true });
  // From dark to light, a day that ended with the page open, a phone woken the next morning.
  new MutationObserver(() => wear(asked)).observe(root, { attributes: true, attributeFilter: ["data-theme"] });
  document.addEventListener("visibilitychange", () => { if (!document.hidden) { place(); wear(asked); } });
  setInterval(() => wear(asked), 60000);
})();
