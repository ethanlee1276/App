#!/usr/bin/env python3
"""The arena behind a page's title: one small picture a sport, faded and faint already.

    python3 tools/venue_backdrop.py        # writes web/img/venues/backdrop/<sport>.webp

The Record and the picks pages stand their title in front of the sport's own stadium (app.js paintVenueBands). The
fade to the page and the faintness are in the file, so a phone draws one flat picture and blends nothing.

THE TWO NUMBERS were measured on 29 December 2026, on the Record and Most Likely with real boards, football,
basketball and hockey, on a computer and a phone, every line of text over the picture read against the brightest 2%
of what is behind it:
  STRENGTH .18  the strongest that puts no line under the reading bar (4.5 to 1; 3 to 1 for large words).
                At .24 seven lines fall under it, at .30 thirteen, at .46 fifty.
  the light theme takes no picture: at .10, the faintest tried, forty-four lines fall under it.
Run again after new renders land (tools/venues_ingest.py), and raise VENUE_ART_V in app.js so browsers fetch them.
"""
from pathlib import Path

from PIL import Image

VENUES = Path(__file__).resolve().parents[1] / "web" / "img" / "venues"
W, H = 1100, 260
STRENGTH = .18
MIDS = .75          # lifts the dark stands a little and leaves the brightest lamp where it was
QUALITY = 6         # at this faintness 6 and 60 look the same, for a third of the bytes
#: the sport's render, and how far down it the strip is cut
SOURCES = {"football": ("variants/football-gold.webp", .38), "basketball": ("variants/basketball-gold.webp", .38),
           "baseball": ("variants/baseball-gold.webp", .38), "hockey": ("variants/hockey-gold.webp", .38),
           "octagon": ("ufc-hero.jpg", .42)}
#: how much of the picture shows, from the top edge to the foot, and from side to side
DOWN = [(0, 0), (.18, 1), (.44, .72), (1, 0)]
ACROSS = [(0, 0), (.16, 1), (.84, 1), (1, 0)]


def _at(x: float, stops) -> float:
    for (x0, y0), (x1, y1) in zip(stops, stops[1:]):
        if x <= x1:
            t = (x - x0) / (x1 - x0)
            return y0 + (y1 - y0) * t * t * (3 - 2 * t)
    return stops[-1][1]


def build(out: Path = VENUES / "backdrop") -> list:
    out.mkdir(parents=True, exist_ok=True)
    down = [_at(y / (H - 1), DOWN) for y in range(H)]
    across = [_at(x / (W - 1), ACROSS) for x in range(W)]
    alpha = Image.new("L", (W, H))
    alpha.putdata([round(255 * STRENGTH * d * a) for d in down for a in across])
    curve = [round(255 * (i / 255) ** MIDS) for i in range(256)] * 3
    made = []
    for name, (path, where) in SOURCES.items():
        im = Image.open(VENUES / path).convert("RGB")
        cut = im.width * H / W
        top = (im.height - cut) * where
        im = im.crop((0, round(top), im.width, round(top + cut))).resize((W, H), Image.LANCZOS).point(curve)
        im.putalpha(alpha)
        im.save(out / f"{name}.webp", "WEBP", quality=QUALITY, method=6, alpha_quality=80)
        made.append((name, (out / f"{name}.webp").stat().st_size))
    return made


if __name__ == "__main__":
    for name, size in build():
        print(f"  {name}.webp  {size / 1024:.1f} KB")
