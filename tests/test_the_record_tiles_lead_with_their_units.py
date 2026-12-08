"""The record's tiles lead with their units (8 December 2026). Ethan, circling every tile's headline on the Record
page: "we should be showing the units it's up then show the roi% where we show the units. Seeing units up is more
interesting and better too look at". Each tile of recordRibbonsHTML (the Record page, Home's record, the wall) now
shows its W-L and its units big, coloured by their sign, and its ROI first on the line under it: Most Likely's hit
rate there in its place, Zeno's dollars beside his ROI."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
FN = APP[APP.index("function recordRibbonsHTML("):APP.index("\nfunction zenoWhoHTML(")]


def test_every_tile_leads_with_its_units_and_says_its_roi_under_them():
    assert "tile(k, wl(ev), units(u), tone(u), `${roiBig(roi)} · ${ev.settled} graded · ${bits}`" in FN
    assert "tile(lead, wl(ov), units(u), tone(u),\n             `${roiBig(roi)} · ${ov.settled} settled${tracked}`" in FN
    assert '"Edge picks · on the price ladder", wl(eb), units(u), tone(u),\n                    `${roiBig(roi)} · ' in FN
    assert '"Most Likely · tracked for its hit rate", wl(lo), units(lu), tone(lu),' in FN
    assert "`${Math.round(hit * 1000) / 10}% hit · ${lo.settled} graded${need} · units at its paper stakes`" in FN
    assert '"As placed · before the Oct 31 stake rule", wl(po), units(u), tone(u),' in FN
    assert "tile(k, wl(cb), units(u), tone(u),\n             `${roiBig(roi)} · model " in FN
    assert "zun == null ? money : units(zun)" in FN and "`${roi}${zu}${zenoMoney(zo.staked || 0)} risked" in FN
    assert "roiBig(roi), tone(roi)" not in FN, "no tile leads with its ROI any more"


def test_a_price_is_said_with_a_true_minus():
    assert "at ${trueMinus(`${lo.avg_price > 0 ? \"+\" : \"\"}${lo.avg_price}`)}" in FN


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
