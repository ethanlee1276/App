"""The record file every visit downloads holds what the pages read, and nothing else.

29 December 2026, the owner: "making sure ... every page loads fast". Measured on the live file of 28 December: every
visit, whatever page it opened, downloaded record_head.json at 1,243,892 bytes (210 KB on the wire), three quarters as
much as the site's whole program, and the phone read all of it to draw a line or two. Half was one block a league that
no page but the Record reads (and the Record page downloads the whole record itself). Now 304 KB and 60 KB
(engine/ledger.head_copy).

The numbers a page shows must not move by it: the page's own function that picks the record's headline
(js/app.js adoptPooledRecord) is run on both copies here and must say the same.
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine import ledger                                        # noqa: E402

JS = ROOT / "web" / "js"
#: Every function outside the Record page that is handed the slim copy (loadRecordOnce, or a fetch of its own).
READERS = {
    "app.js": ("renderPickOfTheDay", "renderBestBets", "renderTeamForm", "renderStandingRecord", "deckRecordHTML",
               "recordRibbonsHTML", "zenoWhoHTML", "zenoLockedHTML"),
    "more.js": ("labFreeHTML", "renderZeno", "renderMethodology"),
    "account.js": ("paywallHTML", "storePaywallHTML", "pwResultsHTML", "paywallProofHTML", "pwLapseHTML", "introHTML", "introSteps"),
    "potd.js": ("renderPotd",),
}


def _code(name):
    src = (JS / name).read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", src, flags=re.S)


def _fn(src, name):
    m = re.search(r"^(?:async )?function " + re.escape(name) + r"\(.*?^}", src, re.M | re.S)
    return m.group(0) if m else ""


def _day(i):
    return {"date": f"2026-12-{i:02d}", "day_u": 0.1 * i, "cum": i, "n": 3, "w": 2, "l": 1}


def _book(n):
    return {"settled": n, "wins": n - 2, "losses": 2, "net_units": 1.5, "roi": 0.1}


def _record(staked=True, pooled=True):
    def scope():
        s = {"overall": _book(9), "curve": [_day(1)], "recent": [{"player": "own"}]}
        if pooled:
            s["pooled"] = {"books": ["edge"], "overall": _book(30), "edge": _book(12), "likely": _book(18),
                           "curve": [_day(2)], "recent": [{"player": "pool"}],
                           "edge_curve": [_day(3)], "edge_recent": [{"player": "edge"}]}
        if staked:
            s["staked"] = {"overall": _book(20), "curve": [_day(4)], "recent": [{"player": "stake"}], "plan": {"a": 1}}
        return s
    rec = dict(scope(), by_sport={"nba": scope()}, parlays={"by_grade": {"A": [1] * 50}}, likely=_book(18),
               all_time=_book(99), zeno={"overall": _book(5)}, two_leg={"game": {}}, everything={"sgpx": _book(4)})
    rec.update({k: {"x": 1} for k in ledger.RECORD_PAGE_ONLY})
    return rec


def test_the_first_copy_leaves_out_what_only_the_record_page_reads():
    rec = _record()
    head = ledger.head_copy(rec)
    for k in tuple(ledger.RECORD_PAGE_ONLY) + ("by_sport", "parlays"):
        assert k not in head, f"{k} is in the file every visit downloads"
    for k in ("overall", "pooled", "staked", "zeno", "two_leg", "everything"):
        assert k in head, k
    assert set(head["pooled"]) == {"books", "overall", "edge", "likely"}, head["pooled"].keys()
    assert "curve" in rec["pooled"] and "by_sport" in rec, "the whole record was changed by making the small one"
    assert len(json.dumps(head)) < 0.5 * len(json.dumps(rec)), "the small copy is not small"


def test_the_record_is_written_with_its_small_copy():
    src = (ROOT / "engine" / "ledger.py").read_text(encoding="utf-8")
    at = src.index('hp = p.with_name("record_head.json")')
    assert "head = head_copy(out)" in src[at - 200:at]


def test_every_page_says_the_same_record_off_either_copy():
    """The page's own choice of the headline, on the whole record and on the small one, in every shape a record has:
    with staked picks, before any settled, and with no pooled book at all."""
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    app = (JS / "app.js").read_text(encoding="utf-8")
    fn = _fn(app, "adoptPooledRecord")
    # A stake plan with nothing settled under it does not lead the page: the pooled book's own rows are still needed.
    unsettled = _record()
    unsettled["staked"]["overall"]["settled"] = 0
    pairs = [(r, ledger.head_copy(r)) for r in (_record(), _record(staked=False), _record(pooled=False),
                                                _record(staked=False, pooled=False), unsettled)]
    js = fn + "\nconst P = " + json.dumps(pairs) + """;
const pick = (r) => { const a = adoptPooledRecord(r); const o = {};
  for (const k of ["overall", "curve", "recent", "edge", "edge_board", "pooled_overall", "likely_overall", "stake_plan", "zeno"]) o[k] = a[k];
  return JSON.stringify(o); };
console.log(JSON.stringify(P.map(([a, b]) => [pick(a), pick(b)])));"""
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    for a, b in json.loads(r.stdout):
        assert a == b, f"the small copy shows a different record:\n{a[:400]}\n{b[:400]}"


def test_the_sign_up_tour_still_counts_every_graded_pick():
    """The tour a stranger sees before the form (js/account.js introSteps) says "6,226-4,414, 10,641 picks graded since
    August 6" on its last step, off the small copy. Leaving ``all_time`` out whole took the numbers away and drew the
    words "The Record" alone, and the look below did not see it: the page reads it behind ``(_introRecord || {})``."""
    node = shutil.which("node")
    if not node:
        print("  SKIP node not installed")
        return
    rec = dict(_record(), all_time={"overall": dict(_book(10641), by_market={"pts": [1] * 200}), "curve_from": 1},
               record_epoch="2026-08-06")
    head = ledger.head_copy(rec)
    assert head["all_time"] == {"overall": {"settled": 10641, "wins": 10639, "losses": 2}}, head["all_time"]
    fn = _fn((JS / "account.js").read_text(encoding="utf-8"), "introSteps")
    js = ("const INTRO_CARD = ''; let _introRecord;\n" + fn + "\nconst P = " + json.dumps([rec, head]) +
          ";\nconsole.log(JSON.stringify(P.map((r) => { _introRecord = r; return introSteps()[3].art; })));")
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    whole, small = json.loads(r.stdout)
    assert "10,641 picks graded since" in small and small == whole, small


def test_no_page_that_is_handed_the_small_copy_reads_a_part_it_lacks():
    """RECORD_PAGE_ONLY is held to every file by tests/test_the_site_feels_quick.py. The four left out by
    HEAD_ALSO_LEAVES_OUT are ordinary words, so they are looked for as a part of the record, in the functions that
    hold one."""
    seen = 0
    for name, fns in READERS.items():
        src = _code(name)
        for fn in fns:
            body = _fn(src, fn)
            if not body:
                continue
            seen += 1
            for k in ledger.HEAD_ALSO_LEAVES_OUT:
                hit = re.search(r"(?:\b(?:rec|d|_introRecord)|\((?:rec|d|_introRecord) \|\| \{\}\))\??\." + k + r"\b", body)
                if (fn, k) == ("introSteps", "all_time"):       # the counts it reads are kept (the test above)
                    continue
                assert not hit, f"{name} {fn} reads {hit.group(0)}, which record_head.json does not carry"
    assert seen >= 12, f"only {seen} readers were found: were they renamed?"
    calls = {n.name for n in JS.glob("*.js") if "loadRecordOnce()" in _code(n.name)}
    assert calls <= {"app.js", "more.js", "potd.js", "prodline.js", "reportpicks.js"}, \
        f"a new page reads the small record: add its function to READERS ({calls})"


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(list(globals().items())):
        if name.startswith("test_") and callable(fn):
            fn()
            print("  ok ", name)
            n += 1
    print(f"{n} tests passed.")
