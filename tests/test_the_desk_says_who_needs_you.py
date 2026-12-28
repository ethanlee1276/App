"""The top of the owner's desk: who needs the owner today, and every card by name to jump to.

The owner, 28 December 2026: "add any more features to the owner's desk that you think would be useful as well".
web/js/owner.js odTodayHTML and odJumpHTML. These hold:

  * a line each, only when somebody is in it, for a payment that failed, a trial in its last three days, reports nobody
    has answered and accounts made since the owner's last look; the number is the list's own number for the same words;
  * who they are, three at most and the rest counted, and only while the list itself may say names;
  * the owner's own accounts are in none of it; a name is never read as HTML; with nobody in any line there is no card;
  * a tap shows exactly those people in the list, or goes to the reports; nothing is done to anybody from here;
  * every card on the desk is in the row across the top, in the order of the page, and its button goes to that card.

Run directly: `python3 tests/test_the_desk_says_who_needs_you.py`
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
NOW, DAY = time.time(), 86400

STUBS = """
  const escapeHtml = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const escapeAttr = escapeHtml; const safeHref = escapeHtml; const toneOf = () => "";
  const tzTime = () => "9 PM"; const HEARD = {}; const WENT = []; const DREW = [];
  const CARDS = Array.from({ length: 40 }, (_, i) => ({ scrollIntoView() { WENT.push(i); }, textContent: i === 7 ? " Reports to review 2" : "Card" }));
  const room = { querySelectorAll: () => CARDS };
  const box = (id) => ({ set innerHTML(v) { DREW.push(id); }, get innerHTML() { return ""; }, scrollIntoView() { WENT.push(id); }, querySelector: () => null, querySelectorAll: () => [] });
  const BOX = { "owner-body": room, "od-acct": box("od-acct"), "oa-every": box("oa-every") };
  const document = { addEventListener(k, fn) { (HEARD[k] = HEARD[k] || []).push(fn); }, getElementById: (id) => BOX[id] || null };
  const window = { scrollTo() { WENT.push("top"); }, scrollY: 0 };
  const localStorage = { getItem: () => null, setItem() {} };
  const press = (key, val) => { const el = { dataset: { [key]: val }, classList: { contains: () => false } };
    const attr = `[data-${key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase())}]`;
    HEARD.click.forEach((fn) => fn({ target: { closest: (sel) => (sel === attr ? el : null) }, preventDefault() {} })); };
"""


def _node(code):
    node = shutil.which("node")
    if not node:
        return None
    fd, path = tempfile.mkstemp(suffix=".js")
    with os.fdopen(fd, "w") as fh:
        fh.write(STUBS + READ("web", "js", "owner.js") + "\nconst OUT = [];\n" + code + "\nprocess.stdout.write(JSON.stringify(OUT));")
    try:
        out = subprocess.run([node, path], capture_output=True, text=True, timeout=30)
    finally:
        os.unlink(path)
    assert out.returncode == 0, out.stderr[-1500:]
    return [" ".join(x.split()) if isinstance(x, str) else x for x in json.loads(out.stdout)]


def _acct(n, handle="", **kw):
    row = {"id": n, "who": f"fan{n}@example.com", "handle": handle, "name": "", "joined": NOW - 40 * DAY, "seen": NOW - DAY, "days": 3,
           "status": "none", "entitled": False, "own": False, "suspended": None, "ends": None, "free": None}
    row.update(kw)
    return row


def _list():
    trial = {"status": "trialing", "entitled": True}
    return [
        _acct(20, "just_in", joined=NOW - 600, ends=NOW + 2.9 * DAY, **trial),
        _acct(19, "b<i>d", joined=NOW - 700), _acct(18, joined=NOW - 800), _acct(17, "fourth_one", joined=NOW - 900), _acct(16, "fifth", joined=NOW - 950),
        _acct(9, "nearly_out", ends=NOW + 0.5 * DAY, **trial), _acct(8, "weeks_left", ends=NOW + 9 * DAY, **trial),
        _acct(7, "card_no", status="past_due", ends=NOW + DAY),
        _acct(2, "the_site", own=True, joined=NOW - 60, status="past_due", ends=NOW + DAY)]


def _desk(rows, names=True, reports=2):
    return {"accounts": {"list": rows, "names": names, "total": 8, "own": 1}, "reports": {"open": [], "hidden": [], "open_n": reports, "hidden_n": 0}}


def _lines(html):
    return [(m[0], int(m[1]), " ".join(re.sub(r"<small>.*?</small>", "", m[2]).split()), "".join(re.findall(r"<small>(.*?)</small>", m[2])))
            for m in re.findall(r'data-od-today="(\w+)"><b>(\d+)</b><span>(.*?)</span></button>', html)]


def test_a_line_for_each_thing_somebody_is_in():
    d = _desk(_list())
    got = _node(f"const D = {json.dumps(d)}; _oa.acc = D.accounts; _odSince = {NOW - 3600}; OUT.push(odTodayHTML(D)); OUT.push(odEveryHTML());"
                "D.accounts.names = false; OUT.push(odTodayHTML(D));"
                "D.reports.open_n = 0; D.accounts.list = D.accounts.list.filter((a) => a.id === 8 || a.own); OUT.push(odTodayHTML(D));"
                "OUT.push(odHTML(D).includes('od-today')); D.reports = { error: 'x' }; OUT.push(odTodayHTML(D)); _oa.acc = null; OUT.push(odTodayHTML({}));")
    if got is None:
        return
    named, every, numbers, none, on_desk, unread, empty = got
    assert _lines(named) == [("failing", 1, "Payment failed", "@card_no"),
                             ("ending", 2, "Trial ends within 3 days", "@just_in, @nearly_out"),
                             ("reports", 2, "Reports to review", ""),
                             ("new", 5, "New since your last look", "@just_in, @b&lt;i&gt;d, fan18@example.com and 2 more")], _lines(named)
    assert "the_site" not in named, "the owner's own is in no line, whatever it says of itself"
    chips = {k: int(n) for k, n in re.findall(r'data-od-filter="(\w+)"[^>]*>[^<]*<b>(\d+)</b>', every)}
    assert {k: n for k, n, _w, _s in _lines(named) if k != "reports"} == {k: chips[k] for k in ("failing", "ending", "new")}, chips
    assert [(k, n, w) for k, n, w, _s in _lines(named)] == [(k, n, w) for k, n, w, _s in _lines(numbers)] and "<small>" not in numbers and "@" not in numbers, \
        "while the list says numbers, so does this"
    assert none == "" and on_desk is False and unread == "" and empty == "", "nobody: no card"


def test_a_tap_goes_to_them_and_does_nothing_else():
    d = _desk(_list())
    got = _node("const fetch = () => { throw new Error('a tap here asks the server for nothing'); };"
                f"_oa.acc = {json.dumps(d['accounts'])}; _odSince = {NOW - 3600}; _oa.q = 'someone'; _oa.card = {{ id: 3 }}; _oa.sel.add(8);"
                "press('odToday', 'ending'); OUT.push([_odFilter, _oa.q, _oa.card, oaShown().map((a) => a.id), WENT.slice(), [..._oa.sel]]);"
                "press('odToday', 'reports'); OUT.push([_odFilter, WENT.slice(1)]);")
    if got is None:
        return
    assert got[0] == ["ending", "", None, [20, 9], ["od-acct"], [8]], got[0]
    assert got[1] == ["ending", [7]], "the Reports card, wherever it is"


def test_every_card_is_in_the_row_and_its_button_goes_there():
    d = dict(_desk(_list()), needs=[{"title": "The odds feed is down", "body": "Since 4 PM"}])
    got = _node(f"const D = {json.dumps(d)}; _odSince = {NOW - 3600}; const H = odHTML(D); OUT.push(H);"
                "const K = [...H.matchAll(/data-od-jump=\"(\\w+)\"/g)].map((m) => m[1]); K.forEach((k) => press('odJump', k)); OUT.push(K); OUT.push(WENT);")
    if got is None:
        return
    html, keys, went = got
    cards = [w.strip() for w in re.findall(r'<section class="od-card[^>]*> ?<h2 class="od-h">([^<]+)', html)]
    assert len(cards) == html.count('<section class="od-card') > 15, "every card has its name at the top"
    row = re.search(r'<nav class="od-jump" aria-label="Jump to a card">(.*?)</nav>', html).group(1)
    chips = re.findall(r'data-od-jump="(\d+)">([^<]+)</button>', row)
    assert cards[:2] == ["Needs you", "Who needs you today"] and [w for _i, w in chips] == cards[2:], (chips, cards)
    assert all(cards[int(i)] == w for i, w in chips), "each number is that card's place on the page"
    assert html.index('class="od-jump"') < html.index("<section"), "at the very top"
    assert keys[-1] == "top" and went == [int(k) for k in keys[:-1]] + ["top"], went


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print(f"  ok  {name}")
    print(f"\n{sum(1 for n in globals() if n.startswith('test_'))} tests passed.")
