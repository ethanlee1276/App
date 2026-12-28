"""Every row of Rankings & standings has room for its team's name.

28 December 2026: the ranking lists under the standings (offense and defense, "Under pressure", the model's profile; 90
rows on the NFL's page) are four cells drawn on the table's eleven columns, so the name got what was left. On a phone
"Under pressure" was a crest and a percentage, its names 0 px wide; on the upright open Duo all 90 were cut, and the
standings' own 32 names at 390 px. The lists have their own columns now; on a phone the table reads the nickname and
drops the streak column. CONTROL: both tests fail on the code before it."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "web" / "css" / "more.css").read_text(encoding="utf-8")
JS = (ROOT / "web" / "js" / "more.js").read_text(encoding="utf-8")


def _row(sport, team, meta):
    i = JS.index("function standingsRowHTML(t, label) {")
    fn = JS[i:JS.index("\n}\n", i) + 3]
    prog = ("const state={sport:%r}, escapeHtml=String, teamMarkIn=()=>'', teamsForSport=()=>(%s);\n"
            "const teamLinkHTML=(s,t,n)=>'<button>'+n+'</button>';\n%s\n"
            "console.log(standingsRowHTML({team:%r,rank:1,record:'9-1',pct:.9,diff:3,streak:2,streak_label:'W2',"
            "pf_per_game:1,pa_per_game:1,home:'',away:'',last10_label:''}));" % (sport, meta, fn, team))
    out = subprocess.run(["node", "-e", prog], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr[-400:]
    return out.stdout


def test_the_lists_have_their_own_columns_and_their_names_wrap():
    assert ".std-row.std-unit-row { grid-template-columns: 24px 34px minmax(0, 1fr) auto; }" in CSS
    assert ".std-unit-row .std-name { white-space: normal; }" in CSS
    assert "@media (max-width: 480px) { .pr-buckets { grid-template-columns: minmax(0, 1fr); } }" in CSS
    assert CSS.index(".std-row.std-unit-row {") > CSS.index("  .std-head, .std-row {\n    grid-template-columns: 20px")


def test_a_phone_reads_the_nickname_and_a_college_keeps_its_name():
    pro = _row("nfl", "SF", "{SF:{name:'San Francisco 49ers',nick:'49ers'}}")
    assert '<span class="std-f"><button>San Francisco 49ers</button></span><span class="std-s"><button>49ers</button></span>' in pro
    college = _row("cfb", "UGA", "{UGA:{name:'Georgia Bulldogs',nick:'Bulldogs'}}")
    assert "std-s" not in college and "<button>Georgia Bulldogs</button>" in college, "“Bulldogs” is a dozen teams"
    phone = CSS[CSS.index("@media (max-width: 480px) {\n  .std-head, .std-row {"):]
    phone = phone[:phone.index("\n}\n")]
    assert ".std-f { display: none; }" in phone and ".std-s { display: inline; }" in phone
    assert ".std-card .std-n:nth-child(10)" in phone, "the streak gives the name its room"


if __name__ == "__main__":
    ran = fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            ran += 1
            try:
                fn()
            except (AssertionError, ValueError) as e:
                fails += 1
                print("FAIL", name, str(e)[:200])
    print(f"{ran} tests, {fails} failed" if fails else f"{ran} tests passed.")
    raise SystemExit(1 if fails else 0)
