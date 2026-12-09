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
    # The main record's line ends with what is at our take price since 9 December 2026 (the December audit's
    # section 11; tests/test_the_main_record_holds_the_reports_and_sgpx.py reads its words).
    assert "tile(k, wl(ev), units(u), tone(u), `${roiBig(roi)} · ${ev.settled} graded · ${bits}${tk && ` · ${tk}`}`" in FN
    assert "tile(lead, wl(ov), units(u), tone(u),\n             `${roiBig(roi)} · ${ov.settled} settled${tracked}`" in FN
    # The Edge picks alone, Most Likely and the record as placed are the Record page's rows since 8 December 2026,
    # units first there too (record.js recordTableHTML), and Most Likely's hit rate in its return column.
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    table = rec[rec.index("function recTableRow("):rec.index("\n/* The rooms of the Record page.")]
    assert "<th class=\"num\">Units</th><th class=\"num\">Return</th>" in table
    assert "if (r.hit != null) row.ret = `${Math.round(r.hit * 1000) / 10}% hit`;" in table
    assert "tile(k, wl(cb), units(u), tone(u),\n             `${roiBig(roi)} · model " in FN
    assert "zun == null ? money : units(zun)" in FN and "`${roi}${zu}${zenoMoney(zo.staked || 0)} risked" in FN
    assert "roiBig(roi), tone(roi)" not in FN, "no tile leads with its ROI any more"


def test_a_price_is_said_with_a_true_minus():
    # Most Likely's price note is the Record page's row since 8 December 2026 (record.js recTableRow).
    rec = (ROOT / "web" / "js" / "record.js").read_text(encoding="utf-8")
    assert "at ${trueMinus(`${t.avg_price > 0 ? \"+\" : \"\"}${t.avg_price}`)}" in rec


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
