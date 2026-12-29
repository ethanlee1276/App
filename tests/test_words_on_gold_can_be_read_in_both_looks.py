"""Words on a gold button can be read in the light look too (29 December 2026).

Light's gold is a dark bronze, so its ink is white (--brand-ink changes with the look). The Social pages' gold buttons, chips
and switches wrote --ink-on-gold, the dark ink made for the bright gold, in both looks: "Sign in (free) to post" read at 2.7
to 3.9 to 1 on light's bronze, where words this size need 4.5.

    python3 tests/test_words_on_gold_can_be_read_in_both_looks.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = ROOT / "web" / "css"


def _lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def _ratio(a, b):
    a, b = _lum(a), _lum(b)
    return (max(a, b) + .05) / (min(a, b) + .05)


def _looks():
    """The gold's two ends, the plain brand and both inks, in each look, from the sheet itself."""
    css = (CSS / "styles.css").read_text(encoding="utf-8")
    at = [m.start() for m in re.finditer(r"(?m)^  --brand-ink: ", css)]
    assert len(at) == 2, at
    out = {}
    for look, i in zip(("dark", "light"), at):
        part = css[max(0, i - 2500):i + 5000]
        near = lambda pat: min(re.finditer(pat, part), key=lambda m: abs(m.start() - min(i, 2500))).groups()  # noqa: E731
        out[look] = {"--brand-ink": near(r"--brand-ink: (#[0-9A-Fa-f]{6})")[0], "gold": near(r"--grad-brand: linear-gradient\(135deg, (#\w{6}), (#\w{6})\)"),
                     "--brand": near(r"\n  --brand: (#\w{6})")[0]}
    out["dark"]["--ink-on-gold"] = out["light"]["--ink-on-gold"] = re.search(r"--ink-on-gold: (#\w{6})", css).group(1)
    return out


def test_every_rule_that_puts_words_on_the_gold_reads_in_both_looks():
    looks, seen, bad = _looks(), 0, []
    for f in sorted(CSS.glob("*.css")):
        css = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            ground = re.search(r"background(?:-color|-image)?: var\((--grad-brand|--brand)\)", body)
            ink = re.search(r"(?:^|[;\s])color: var\((--ink-on-gold|--brand-ink)\)", body)
            if not (ground and ink):
                continue
            seen += 1
            for look, v in looks.items():
                ends = v["gold"] if ground.group(1) == "--grad-brand" else (v["--brand"],)
                worst = min(_ratio(v[ink.group(1)], e) for e in ends)
                if worst < 4.5:
                    bad.append((f.name, sel.strip()[-60:], look, round(worst, 1)))
    assert seen >= 20, f"only {seen} rules read: the test has gone blind"
    assert not bad, bad


def test_words_on_a_tint_of_their_own_colour_read_in_the_light_look():
    """The same day, on every page a member opens: the light look's chips wrote gold, blue and orange words on a 16% tint of
    the same colour, 3.8 to 4.4 to 1 (the Pick of the Day's tag, Most Likely's places and tiers, a fantasy position, LIVE)."""
    css = (CSS / "styles.css").read_text(encoding="utf-8")
    light = css[css.index("\n  --brand-ink: #FFFFFF;") - 3000:]
    tok = lambda n: re.search(rf"\n  {n}: (#[0-9A-Fa-f]{{6}});", light).group(1)  # noqa: E731
    mix = lambda a, b, k: "#" + "".join(f"{round(int(a[i:i + 2], 16) * k + int(b[i:i + 2], 16) * (1 - k)):02x}" for i in (1, 3, 5))  # noqa: E731
    paper = "#FAF9F7"
    for word, ground in (("--brand-2", "--brand"), ("--sky", "--sky"), ("--warn", "--warn")):
        got = _ratio(tok(word), mix(tok(ground), paper, .16))
        assert got >= 4.5, (word, round(got, 2))
    for sel in (".ob-pill.gold {", ".ob-rank { grid-area", ".pd-tag {"):
        sheet = css if sel != ".pd-tag {" else (CSS / "potd.css").read_text(encoding="utf-8")
        rule = sheet[sheet.index("\n" + sel) + 1:]
        assert re.search(r"[;{\s]color: var\(--brand-2\);", rule[:rule.index("}")]), sel
    fan = (CSS / "fantasy.css").read_text(encoding="utf-8")
    assert "  color: color-mix(in oklab, var(--pos) 80%, var(--text)); background: color-mix(in oklab, var(--pos) 16%" in fan


#: Marks, not words (a star, a tick, a button's line), and three of the site's own names in large type or in the bar.
SHAPES = {".rec-cal .rc-day.pos .rc-mark", ".rec-cal .rc-key .up", ".rpk-fx-star", ".ask-intro-ic", ".ask-sug-ic",
          '.ask-clip[aria-expanded="true"]', ".sportbar-in .sport-btn.active", "body.ask-open .sportbar-in .sport-btn.active",
          ".ask-title-sm em, .ask-title em"}


def test_small_gold_words_wear_the_deep_gold():
    """The light look's --gold is the gold of a shape, 3.4 to 1 on white: "Strong" on a Parlays card read 2.8 on its own tint,
    a slip's better number 2.9, a league's tag on Report Picks 3.0. Words wear --brand-2, which is the same gold in the dark
    look and a deep one in the light. (account.css is another task's, and its sign-up words are left to it.)"""
    seen, bad = 0, []
    for f in sorted(CSS.glob("*.css")):
        if f.name == "account.css":
            continue
        css = re.sub(r"/\*.*?\*/", "", f.read_text(encoding="utf-8"), flags=re.S)
        for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
            name = " ".join(sel.split())
            if re.search(r"(?<![-\w])color: var\(--brand-2\)", body):
                seen += 1
            if re.search(r"(?<![-\w])color: var\(--gold\)", body) and name not in SHAPES and "%" not in name:
                bad.append((f.name, name[-60:]))
    assert seen >= 60, f"only {seen} rules read: the test has gone blind"
    assert not bad, bad


def test_a_parlays_tier_and_a_live_legs_mark_read_on_their_own_tint():
    css = (CSS / "styles.css").read_text(encoding="utf-8")
    light = css[css.index("\n  --brand-ink: #FFFFFF;") - 3000:]
    tok = lambda n: re.search(rf"\n  {n}: (#[0-9A-Fa-f]{{6}});", light).group(1)  # noqa: E731
    mix = lambda a, b, k: "#" + "".join(f"{round(int(a[i:i + 2], 16) * k + int(b[i:i + 2], 16) * (1 - k)):02x}" for i in (1, 3, 5))  # noqa: E731
    for sheet, sel in (("bestparlays.css", ".bp-tier.tier-top"), ("bestparlays.css", ".bp-tier.tier-strong"), ("simple.css", ".sf-tier.tier-top"),
                       ("simple.css", ".sf-tier.tier-strong"), ("overunder.css", ".ovu-tier.tier-strong"), ("report.css", ".grl-chip.won"),
                       ("report.css", ".grl-chip.lost")):
        s = (CSS / sheet).read_text(encoding="utf-8")
        rule = s[s.index("\n" + sel + " {") + 1:]
        rule = rule[:rule.index("}")]
        ground, k = re.search(r"background: color-mix\(in oklab, var\((--[\w-]+)\) (\d+)%, transparent\)", rule).groups()
        word = re.search(r"[;{\s]color: var\((--[\w-]+)\)", rule).group(1)
        got = _ratio(tok(word), mix(tok(ground), "#FAF9F7", int(k) / 100))
        assert got >= 4.5, (sel, round(got, 2))


def test_the_calendar_and_the_reports_day_read():
    """The record calendar's strongest green and red carry white words in the dark look: 3.8 to 4.0 to 1 at half strength,
    4.5 and over now. "Today so far" on Report Picks read 2.9 in the light look, and the count beside a record tab 3.1."""
    css = (CSS / "styles.css").read_text(encoding="utf-8")
    rec, rep = ((CSS / f).read_text(encoding="utf-8") for f in ("record.css", "reportpicks.css"))
    dark = css[:css.index("\n  --brand-ink: #FFFFFF;") - 3000]
    tok = lambda n: re.search(rf"\n  {n}: (#[0-9A-Fa-f]{{6}});", dark).group(1)  # noqa: E731
    for sheet, sel, tone in ((css, ".rc-day.pos.rc-3 {", "--good"), (css, ".rc-day.neg.rc-3 {", "--bad"),
                             (rec, '.rec-cal .rc-day.neg[data-big="2"] {', "--bad"), (rec, '.rec-cal .rc-day.pos[data-big="2"] {', "--gold")):
        k = int(re.search(rf"var\({tone}\) (\d+)%", sheet[sheet.index("\n" + sel):][:160]).group(1)) / 100
        a, b = tok(tone), tok("--panel-3")
        ground = "#" + "".join(f"{round(int(a[i:i + 2], 16) * k + int(b[i:i + 2], 16) * (1 - k)):02x}" for i in (1, 3, 5))
        assert _ratio(tok("--text"), ground) >= 4.5, (sel, round(_ratio(tok("--text"), ground), 2))
    assert "text-transform: uppercase; color: var(--brand); }\n.rpk-slate-h span" in rep
    assert "font-weight: 600; opacity: .95;" in rec[rec.index("\n.rec-scope-n {"):][:140]


def test_a_small_note_is_not_faded_past_reading():
    css = (CSS / "styles.css").read_text(encoding="utf-8")
    assert '.mini[style*="opacity"] { opacity: .9 !important; }' in css
    assert re.search(r"\n\.lb-league \{[^}]*color: var\(--text-mute\)", css), "the league's name on a live card read 2.3 to 1"
    # The Live tab's own (the checker, the same day): a bet still to start was faded to .75, so its price and its start read
    # 3.1 to 1; "graded on the Record page" 3.7.
    look = css[css.index("\n  --brand-ink: #FFFFFF;") - 3000:]
    ink = re.search(r"\n  --text-mute: (#[0-9A-Fa-f]{6});", look).group(1)
    app = (ROOT / "web" / "js" / "app.js").read_text(encoding="utf-8")
    fades = re.findall(r"\n\.(?:rec-row\.dim|lv-done-note) \{[^}]*opacity: ([\d.]+)", css) + re.findall(r'<span style="opacity:([\d.]+)">', app)
    assert len(fades) >= 4, fades
    for k in map(float, fades):
        seen = "#" + "".join(f"{round(int(ink[i:i + 2], 16) * k + int('#FAF9F7'[i:i + 2], 16) * (1 - k)):02x}" for i in (1, 3, 5))
        assert _ratio(seen, "#FAF9F7") >= 4.5, (k, round(_ratio(seen, "#FAF9F7"), 2))


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
    print(f"{len(fns)} tests passed.")
