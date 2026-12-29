/* A PICTURE WHERE THERE IS NOTHING YET (29 December 2026; the owner: "Better animations, better graphics"). A page with
   nothing on it was one small grey mark over a sentence. Each now carries a drawing of what will be there: the league's
   own field with the lights coming on, three parlay tickets, a play on a clipboard, a locker room, a podium. Drawn in
   the page itself, in the site's own colours, so it is right on the dark look and the light one and nothing is fetched.

   A room of its own (js/washfade.js fetches it after the first paint). app.js enhanceEmpties hands it each empty panel
   as it is drawn; the panel keeps the picture's place from the start (styles.css), so nothing moves when it comes in.
   It moves once, when the page is opened, and is still from then on: a board that draws itself again every minute must
   not start its lights again. */
const EA_PAGES = {
  field: ["recommended", "tonight", "live", "simple", "streak", "pbp", "game", "ufc", "longshots"],
  play: ["edge", "likely", "props", "reportpicks", "sim"],
  tickets: ["bestparlays", "mybets", "bankroll"],
  lockers: ["players", "rosters", "team"],
  podium: ["standings", "race", "futures", "fantasy"],
  radar: ["alerts", "scanner", "trending"],
  candles: ["crypto", "memes", "intel"],
  ledger: ["record", "lab", "verify", "zeno"],
  sky: ["weather"], kit: ["injuries"], mail: ["messages", "feed"], lens: ["prop"],
};
const EA_OF = Object.fromEntries(Object.entries(EA_PAGES).flatMap(([k, views]) => views.map((v) => [v, k])));

/* HOW A DRAWING IS MADE. The paper is 360 by 140 with its middle at 180, and stands in a place of that shape. Each part is
   one shape with a class from css/emptyart.css and no colour of its own: ea-f1 to ea-f4 are fills from faint to strong,
   ea-l1 to ea-l3 lines, ea-paper a sheet, ea-slot a place still empty, and ea-gold with its kin the one loud thing.
   What moves sits in a group: ea-drop falls, ea-rise comes up (--nth is its turn), ea-late comes in last. No words, as a
   screen reader would say them with the page's own, and nothing that could be taken for a result. */
const eaP = (c, d, more = "") => `<path class="${c}" d="${d}"${more}/>`;
const eaR = (c, x, y, w, h, r = 0, more = "") => `<rect class="${c}" x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}"${more}/>`;
const eaC = (c, x, y, r, more = "") => `<circle class="${c}" cx="${x}" cy="${y}" r="${r}"${more}/>`;
const eaE = (c, x, y, rx, ry, more = "") => `<ellipse class="${c}" cx="${x}" cy="${y}" rx="${rx}" ry="${ry}"${more}/>`;
const eaG = (c, inner, more = "") => `<g class="${c}"${more}>${inner}</g>`;
const eaTimes = (n, f) => Array.from({ length: n }, (_, i) => f(i)).join("");

/* ---- the field ---- */
//: The playing surface runs away from the reader: at height y it is this wide either side of the middle.
const eaHalf = (y) => 80 + (y - 72) * 1.42;
const eaSpan = (y, k = 1) => [180 - eaHalf(y) * k, 180 + eaHalf(y) * k].map((x) => Math.round(x * 10) / 10);
const eaFloor = (c, top = 72, foot = 136) => eaP(c, `M${eaSpan(top)[0]} ${top}H${eaSpan(top)[1]}L${eaSpan(foot)[1]} ${foot}H${eaSpan(foot)[0]}Z`);
//: Each league's own ground, with its ball coming to rest on it. The floodlights are the same for all of them (eaField).
const EA_FIELDS = {
  football: () => eaFloor("ea-turf") + eaP("ea-goldsoft", `M${eaSpan(72)[0]} 72H${eaSpan(72)[1]}L${eaSpan(79)[1]} 79H${eaSpan(79)[0]}Z`)
    + [79, 86, 95, 107, 122].map((y) => eaP("ea-l2", `M${eaSpan(y)[0]} ${y}H${eaSpan(y)[1]}`)).join("")
    + [82, 90, 100, 114, 129].map((y) => eaSpan(y, .34).map((x) => eaP("ea-l3", `M${x - 2.5} ${y}h5`)).join("")).join("")
    + eaP("ea-goldline", "M180 72V61M160 61H200M160 61V30M200 61V30")
    + eaG("ea-drop", eaE("ea-shade", 180, 125, 15, 3) + `<g transform="rotate(-20 180 113)">${eaE("ea-leather", 180, 113, 15, 9)}${
      eaP("ea-lace", "M173 113H187M176 110.5V115.5M180 110.5V115.5M184 110.5V115.5")}</g>`),
  basketball: () => eaFloor("ea-wood") + eaTimes(7, (i) => { const k = (i - 3) / 3.6; return eaP("ea-l1", `M${180 + eaHalf(72) * k} 72L${180 + eaHalf(136) * k} 136`); })
    + eaP("ea-goldsoft", `M156 72H204L${180 + 32} 96H${180 - 32}Z`) + eaP("ea-l3", "M156 72L148 96H212L204 72") + eaE("ea-l3", 180, 96, 32, 6)
    + eaP("ea-l3", "M112 72C112 122 248 122 248 72")
    + eaP("ea-l3", "M166 49L171 72M194 49L189 72") + eaR("ea-glass", 160, 22, 40, 27, 2) + eaR("ea-l3", 173, 33, 14, 10, 1)
    + eaP("ea-net", "M172 51L175 63M188 51L185 63M177 52L180 63L183 52M174 57H186") + eaE("ea-rim", 180, 50, 9, 2.6)
    + eaG("ea-drop", eaE("ea-shade", 238, 130, 13, 3) + eaC("ea-orange", 238, 117, 12) + eaP("ea-seam", "M226 117H250M238 105V129M229.5 108.5Q238 117 229.5 125.5M246.5 108.5Q238 117 246.5 125.5")),
  hockey: () => eaP("ea-ice", `M108 72H252Q262 72 266 78L${eaSpan(128)[1]} 124Q352 136 336 136H24Q8 136 20 124L94 78Q98 72 108 72Z`)
    + eaP("ea-blue", `M${eaSpan(84)[0] + 4} 84H${eaSpan(84)[1] - 4}`) + eaP("ea-red", `M${eaSpan(105)[0] + 2} 105H${eaSpan(105)[1] - 2}`)
    + eaE("ea-blueline", 180, 105, 36, 9) + eaE("ea-bluedot", 180, 105, 3.4, 1.4)
    + eaP("ea-net", "M165 72V58M172 72V54M180 72V54M188 72V54M195 72V58M163 60H197M163 66H197") + eaP("ea-redline", "M162 73V58Q162 53 167 53H193Q198 53 198 58V73")
    + eaP("ea-stick", "M300 58L254 119Q251 123 245 123H232") + eaP("ea-tape", "M247 123H233")
    + eaG("ea-drop", eaP("ea-puck", "M207 121V125Q207 129 218 129Q229 129 229 125V121Z") + eaE("ea-pucktop", 218, 121, 11, 3.6)),
  baseball: () => eaP("ea-turf", "M22 92Q180 34 338 92L180 138Z") + eaP("ea-l2", "M22 92Q180 34 338 92")
    + eaP("ea-clay", "M180 136L110 110Q180 72 250 110Z") + eaP("ea-turf", "M180 126L136 110L180 95L224 110Z")
    + eaP("ea-l3", "M180 136L22 92M180 136L338 92") + eaE("ea-clay", 180, 110, 11, 4)
    + [[180, 93], [228, 110], [132, 110], [180, 132]].map(([x, y]) => eaP("ea-base", `M${x} ${y - 2.6}l5 2.6l-5 2.6l-5 -2.6Z`)).join("")
    + eaG("ea-drop", eaE("ea-shade", 262, 131, 12, 3) + eaC("ea-white", 262, 119, 11) + eaP("ea-stitch", "M255 111Q260 119 255 127M269 111Q264 119 269 127")),
  octagon: () => { const v = [[128, 78], [232, 78], [304, 92], [304, 116], [232, 132], [128, 132], [56, 116], [56, 92]];
    const line = (up) => `M${v.map(([x, y]) => `${x} ${y - up}`).join("L")}Z`;
    return eaP("ea-f2", line(0)) + eaP("ea-l2", line(0)) + eaE("ea-goldsoft", 180, 106, 46, 14) + eaE("ea-goldline", 180, 106, 46, 14)
      + eaP("ea-l1", line(12)) + eaP("ea-l2", line(24)) + v.map(([x, y]) => eaR("ea-f4", x - 2.5, y - 26, 5, 27, 2)).join(""); },
};
const EA_SURFACE = { nfl: "football", cfb: "football", nba: "basketball", cbb: "basketball", wnba: "basketball", nhl: "hockey", mlb: "baseball", ufc: "octagon" };
function eaField(sport, n) {
  const tower = (x, side) => eaG(`ea-tower ea-${side}`, eaP(`ea-cone`, side === "west" ? "M30 26H62L226 136H34Z" : "M298 26H330L326 136H134Z", ` fill="url(#ea-cone${n})"`)
    + eaP("ea-l3", `M${x} 28V104M${x - 6} 104L${x} 60L${x + 6} 104`) + eaR("ea-f3", x - 22, 6, 44, 21, 4)
    + eaTimes(8, (i) => eaC("ea-lamp", x - 15 + (i % 4) * 10, i < 4 ? 12 : 21, 3.1)));
  return `<defs><linearGradient id="ea-cone${n}" x1="0" y1="0" x2="0" y2="1"><stop class="ea-c0" offset="0"/><stop class="ea-c1" offset="1"/></linearGradient></defs>`
    + eaTimes(4, (i) => eaP("ea-seats", `M${-6 + i * 5} ${74 - i * 9}Q180 ${34 - i * 11} ${366 - i * 5} ${74 - i * 9}`))
    + (EA_FIELDS[EA_SURFACE[sport]] || EA_FIELDS.football)() + tower(46, "west") + tower(314, "east");
}

/* ---- the rest ---- */
function eaTicket(turn, c) {
  const rows = eaTimes(3, (i) => { const y = 32 + i * 19; return eaC("ea-f3", 143, y, 7) + eaR("ea-f3", 155, y - 5, 36, 4.5, 2) + eaR("ea-f2", 155, y + 2, 24, 3.5, 1.7) + eaR("ea-goldsoft", 208, y - 5, 19, 10, 5); });
  return eaG(c, eaP("ea-paper", "M136 12H224Q234 12 234 22V84A6 6 0 0 0 234 96V120Q234 130 224 130H136Q126 130 126 120V96A6 6 0 0 0 126 84V22Q126 12 136 12Z")
    + rows + eaP("ea-dash", "M136 90H224") + eaR("ea-f3", 137, 104, 34, 5, 2.5) + eaR("ea-f2", 137, 113, 22, 4, 2)
    + eaC("ea-ring", 214, 110, 9.5) + eaC("ea-ringon", 214, 110, 9.5, ' pathLength="100"'), ` style="--turn: ${turn}deg"`);
}
const eaJersey = (x, c, i) => eaG("ea-swing", eaP("ea-l3", `M${x} 38V43M${x - 13} 50L${x} 43L${x + 13} 50`)
  + eaP(c, `M${x - 9} 48L${x - 23} 54L${x - 29} 70L${x - 20} 74L${x - 17} 67V103Q${x - 17} 106 ${x - 14} 106H${x + 14}Q${x + 17} 106 ${x + 17} 103V67L${x + 20} 74L${x + 29} 70L${x + 23} 54L${x + 9} 48Q${x} 56 ${x - 9} 48Z`)
  + (c === "ea-gold" ? eaP("ea-inkmark", `M${x - 9} 88L${x - 11} 75L${x - 5} 80L${x} 71L${x + 5} 80L${x + 11} 75L${x + 9} 88Z`) : eaR("ea-f2", x - 8, 71, 16, 18, 4)),
  ` style="--at: ${x}px; --nth: ${i}"`);
//: What a page will hold once it has something: its tickets, its play, its lockers. `plug` is for a page that is out.
const EA_REST = {
  tickets: () => eaTicket(-15, "ea-fan ea-back") + eaTicket(15, "ea-fan ea-back") + eaTicket(0, "ea-fan")
    + eaG("ea-late", eaC("ea-face", 236, 24, 15) + eaP("ea-hand", "M236 15V24L242 28")),
  play: () => eaR("ea-paper", 84, 12, 192, 122, 14) + eaR("ea-f4", 154, 5, 52, 15, 7) + eaC("ea-hole", 180, 12.5, 3)
    + [38, 62, 110].map((y) => eaP("ea-l1", `M98 ${y}H262`)).join("") + eaP("ea-dash", "M98 86H262")
    + [118, 148, 164, 180, 196, 212, 246].map((x, i) => (i === 3 ? eaR("ea-man", x - 5, 90, 10, 10, 1) : eaC("ea-man", x, 95, 5))).join("") + eaC("ea-man", 180, 117, 5)
    + [[148, 76], [166, 76], [186, 76], [208, 76], [122, 72], [242, 70], [164, 50], [206, 46]].map(([x, y]) => eaP("ea-cross", `M${x - 4} ${y - 4}l8 8m0 -8l-8 8`)).join("")
    + eaP("ea-route", "M246 88V62Q246 52 236 48L222 42", ' pathLength="100"') + eaP("ea-tip", "M229 39L221 41.5L226 48.5")
    + eaP("ea-route", "M118 88V56Q118 46 128 42L140 36", ' pathLength="100"') + eaP("ea-tip", "M133 34L141 35.5L137 43"),
  lockers: () => [104, 180, 256].map((x, i) => eaR("ea-paper", x - 35, 6, 70, 116, 6) + eaP("ea-l2", `M${x - 35} 32H${x + 35}`)
      + (i === 1 ? eaC("ea-goldsoft", x, 22, 8) : eaR("ea-f2", x - 14, 21, 28, 10, 4)) + eaJersey(x, i === 1 ? "ea-gold" : "ea-f3", i)).join("")
    + eaR("ea-f4", 58, 124, 244, 7, 3.5) + eaP("ea-l3", "M82 131V138M278 131V138"),
  podium: () => eaG("ea-rise", eaP("ea-f2", "M84 136V100Q84 94 90 94H148V136Z") + eaR("ea-f3", 84, 94, 64, 4, 2), ' style="--nth: 1"')
    + eaG("ea-rise", eaP("ea-f1", "M276 136V110Q276 104 270 104H212V136Z") + eaR("ea-f3", 212, 104, 64, 4, 2), ' style="--nth: 2"')
    + eaG("ea-rise", eaP("ea-f3", "M148 136V82Q148 76 154 76H206Q212 76 212 82V136Z") + eaR("ea-gold", 148, 76, 64, 4, 2), ' style="--nth: 0"')
    + eaG("ea-late", eaP("ea-goldline", "M166 22H156Q156 38 169 40M194 22H204Q204 38 191 40") + eaP("ea-gold", "M165 16H195V30Q195 48 180 50Q165 48 165 30Z") + eaR("ea-gold", 177, 49, 6, 11, 0) + eaR("ea-gold", 167, 60, 26, 8, 3)
      + eaP("ea-shine", "M171 21V31Q171 38 175 42"))
    + eaG("ea-late", eaC("ea-slot", 116, 76, 13) + eaC("ea-slot", 244, 86, 13) + eaP("ea-num", "M176 97L181 93V108M111 108Q112 104 116 104Q121 104 121 108Q121 111 111 119H121.5M240 113H249L244 119Q249 119 249 123Q249 128 244 128Q240 128 239 125")),
  radar: () => eaC("ea-f1", 180, 72, 62) + [62, 43, 23].map((r) => eaC("ea-l2", 180, 72, r)).join("") + eaP("ea-l1", "M118 72H242M180 10V134")
    + eaG("ea-sweep", eaP("ea-goldsoft", "M180 72L180 10A62 62 0 0 1 233.7 41Z") + eaP("ea-goldline", "M180 72L233.7 41")) + eaC("ea-gold", 180, 72, 3.5)
    + [[150, 48], [206, 98], [140, 90]].map(([x, y]) => eaC("ea-f3", x, y, 3)).join("") + eaG("ea-late", eaC("ea-gold", 218, 62, 3.4) + eaC("ea-goldline", 218, 62, 8)),
  candles: () => eaP("ea-l1", "M48 36H312M48 68H312M48 100H312") + eaP("ea-l2", "M48 130H312")
    + [[62, 84, 26], [82, 72, 30], [102, 80, 22], [122, 60, 34], [142, 50, 26], [162, 58, 30], [182, 44, 24], [202, 36, 26]].map(([x, y, h], i) =>
      eaG("ea-rise", eaP("ea-l3", `M${x} ${y - 9}V${y + h + 9}`) + eaR([0, 1, 3, 4, 6, 7].includes(i) ? "ea-up" : "ea-down", x - 6, y, 12, h, 2.5), ` style="--nth: ${i / 2}"`)).join("")
    + [[222, 44, 22], [242, 34, 26], [262, 26, 24]].map(([x, y, h]) => eaR("ea-slot", x - 6, y, 12, h, 2.5)).join("")
    + eaP("ea-route", "M56 110C90 108 104 92 126 84S176 66 206 56", ' pathLength="100"')
    + eaG("ea-late", eaC("ea-gold", 290, 98, 20) + eaC("ea-coin", 290, 98, 14) + eaP("ea-inkline", "M284 104L288.5 97L292.5 100.5L297 92")),
  ledger: () => eaP("ea-paper", "M180 32Q138 16 88 26V122Q138 112 180 128Q222 112 272 122V26Q222 16 180 32Z") + eaP("ea-l2", "M180 32V128")
    + eaTimes(4, (i) => { const y = 46 + i * 18; return eaC("ea-slot", 106, y, 5) + eaR("ea-f3", 118, y - 3 + i * .4, 44 - (i % 2) * 12, 5, 2.5) + eaC("ea-slot", 200, y + 1, 5) + eaR("ea-f3", 212, y - 2, 40 - (i % 2) * 10, 5, 2.5); })
    + eaP("ea-gold", "M236 18.5L250 20V52L243 45L236 52Z")
    + eaG("ea-late", eaP("ea-pencil", "M282 66L226 116") + eaP("ea-lead", "M229 109L219.5 121.5L234 116Z")),
  sky: () => eaC("ea-goldsoft", 232, 40, 33) + eaC("ea-gold", 232, 40, 21) + eaP("ea-paper", "M44 118C44 102 104 94 180 94S316 102 316 118V126C316 134 256 139 180 139S44 134 44 126Z") + eaE("ea-l1", 180, 116, 118, 17) + eaE("ea-turf", 180, 116, 88, 11)
    + eaP("ea-l2", "M44 118C44 126 104 133 180 133S316 126 316 118M112 113H248M107 119H253") + eaP("ea-l3", "M70 105V92M290 105V92")
    + eaP("ea-gold", "M70 92L82 95.5L70 99ZM290 92L302 95.5L290 99Z")
    + eaG("ea-drift", eaP("ea-cloud", "M118 86Q98 86 98 69Q98 54 114 52Q118 28 144 28Q164 28 171 44Q176 40 184 40Q200 40 203 55Q220 56 220 71Q220 86 203 86Z"))
    + eaG("ea-late", eaP("ea-rain", "M128 98L123 108M152 98L147 108M176 98L171 108M200 98L195 108")),
  kit: () => eaE("ea-f1", 180, 128, 120, 8) + eaP("ea-l3", "M154 46V36Q154 26 164 26H196Q206 26 206 36V46", ' stroke-width="5"') + eaR("ea-paper", 112, 46, 136, 80, 16) + eaP("ea-l2", "M112 74H156M204 74H248")
    + eaC("ea-goldsoft", 180, 84, 28) + eaG("ea-late", eaP("ea-gold", "M172 64H188V76H200V92H188V104H172V92H160V76H172Z"))
    + eaC("ea-tapeside", 280, 111, 12) + eaP("ea-l3", "M268 122Q258 128 248 127"),
  mail: () => eaR("ea-paper", 104, 38, 140, 90, 14) + eaP("ea-l3", "M108 46L174 92L240 46") + eaP("ea-l1", "M108 122L152 80M240 122L196 80")
    + eaG("ea-late", eaP("ea-gold", "M222 10H276Q288 10 288 22V38Q288 50 276 50H248L236 60V50H222Q210 50 210 38V22Q210 10 222 10Z") + [234, 249, 264].map((x) => eaC("ea-inkmark", x, 30, 3.4)).join("")),
  lens: () => [104, 168, 232].map((x) => eaR("ea-paper", x - 28, 18, 56, 92, 10) + eaC("ea-slot", x, 46, 13) + eaR("ea-f3", x - 16, 70, 32, 5, 2.5) + eaR("ea-f2", x - 11, 81, 22, 4, 2)).join("")
    + eaG("ea-late", eaC("ea-glass", 216, 78, 27) + eaC("ea-lens", 216, 78, 27) + eaP("ea-grip", "M236 98L258 122")),
  plug: () => eaP("ea-l3", "M0 98C52 98 60 70 112 70", ' stroke-width="5"') + eaR("ea-f4", 108, 50, 42, 40, 10) + eaP("ea-l3", "M150 61H168M150 79H168", ' stroke-width="5"')
    + eaR("ea-paper", 208, 46, 48, 48, 12) + eaP("ea-l3", "M220 61H230M220 79H230", ' stroke-width="4"') + eaP("ea-l3", "M256 70C308 70 308 104 360 104", ' stroke-width="5"')
    + eaG("ea-late", eaP("ea-goldline", "M188 56V42M179 60L170 50M197 60L206 50M188 84V98M179 80L170 90M197 80L206 90")),
};

let _eaNth = 0, _eaAt = null, _eaMoved = new Set();
function eaSVG(kind, sport) {
  const n = ++_eaNth;
  return `<svg class="ea" viewBox="0 0 360 140" aria-hidden="true" focusable="false">${kind === "field" ? eaField(sport, n) : EA_REST[kind]()}</svg>`;
}
/* One empty panel, on page `view`. The picture is the page's, but for a page that could not be read, which says so. */
function emptyArt(es, view) {
  const box = es.querySelector(":scope > .es-icon");
  if (!box || box.querySelector(".ea") || es.classList.contains("es-part")) return;
  const sport = view === "ufc" ? "ufc" : typeof state === "object" && state ? state.sport : "";
  const kind = es.classList.contains("outage") ? "plug" : EA_OF[view] || "field";
  box.innerHTML = eaSVG(kind, sport);
  // The lights come on once for each page the reader opens, not each time its board is drawn again (and one draw of the
  // board can draw several pages).
  const at = `${sport}|${typeof location === "undefined" ? "" : location.hash}`;
  if (at !== _eaAt) { _eaAt = at; _eaMoved = new Set(); }
  if (!_eaMoved.has(view)) { _eaMoved.add(view); box.firstElementChild.classList.add("ea-go"); }
}
if (typeof document !== "undefined" && document.querySelectorAll) {
  document.querySelectorAll(".view .empty-slate:not(.es-also)").forEach((es) =>
    emptyArt(es, String((es.closest(".view") || {}).id || "").replace(/^view-/, "")));
}
