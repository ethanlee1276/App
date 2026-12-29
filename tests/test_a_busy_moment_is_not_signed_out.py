"""A busy moment never makes a member look signed out.

29 December 2026, the security review: the page asks the server once who is
here and keeps the answer. A "busy" or a dropped connection was kept as
"signed out", so a paying member saw the locked page until they reloaded it.
web/js/app.js acctWho asks once more, and keeps only a real answer.

Run directly: `python3 tests/test_a_busy_moment_is_not_signed_out.py`
"""
import json
import os
import re
import shutil
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RUN = """
let n = 0, script = [], waited = 0;
const setTimeout = (f, ms) => { waited += ms; f(); };
const fetch = async () => {
  const s = script[Math.min(n++, script.length - 1)];
  if (s === "drop") throw new Error("offline");
  return { ok: s === 200, status: s, json: async () => ({ signed_in: true }) };
};
(async () => {
  const out = [];
  for (const [sc, was] of CASES) {
    n = 0; waited = 0; script = sc; _acctUser = was;
    const a = await acctWho(!!was), first = n, b = await acctWho();
    out.push([a.signed_in, first, b.signed_in, n, waited]);
  }
  console.log(JSON.stringify(out));
})();
"""


def test_only_a_real_answer_is_kept():
    node = shutil.which("node")
    if not node:
        print("  (skipped: no node)")
        return
    src = open(os.path.join(ROOT, "web", "js", "app.js"), encoding="utf-8").read()
    fn = "".join(re.search(rf"^{f}\(.*?^}}\n", src, re.S | re.M).group(0) for f in ("function oneAsk", "async function acctWho"))
    here = {"signed_in": True}
    cases = [([429, 200], None), ([502, 503, 200], None), (["drop", "drop", 200], None), ([200], None), ([401, 200], None),
             ([200], None), ([503, 503, 503], here)]
    js = "let _acctUser = null;\n" + fn + RUN.replace("CASES", json.dumps(cases))
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    got = json.loads(r.stdout)
    # [signed in at once, asks it took, signed in at the next look, asks in all, ms waited]
    assert got[0] == [True, 2, True, 2, 1500], got[0]
    assert got[1] == [False, 2, True, 3, 1500], ("a busy box was kept as signed out", got[1])
    assert got[2] == [False, 2, True, 3, 1500], got[2]
    assert got[3] == [True, 1, True, 1, 0], got[3]
    assert got[4] == [False, 1, False, 1, 0], ("a real no is kept and asked once", got[4])
    assert got[6][0] is True, ("a member already here stays here while the box is busy", got[6])


def test_signing_out_is_only_said_when_it_happened():
    """A sign-out the server never took was still called done: the next person at that computer found the account open."""
    node = shutil.which("node")
    if not node:
        print("  (skipped: no node)")
        return
    src = open(os.path.join(ROOT, "web", "js", "app.js"), encoding="utf-8").read()
    fn = re.search(r"^window\.acctSignOut = async function \(\) {\n.*?^};\n", src, re.S | re.M).group(0)
    js = """
const window = {}, ACCT_KEY = "k";
let _acctUser, _acctNote = "", n = 0, left = 0, said = "", script = [];
const localStorage = { removeItem() {} }, pushRelink = () => {}, acctPaintNote = () => {};
const tfToast = (s) => { said = s; }, acctLeave = () => { left += 1; };
const fetch = async () => {
  const s = script[Math.min(n++, script.length - 1)];
  if (s === "drop") throw new Error("offline");
  return { ok: s === 200, status: s };
};
""" + fn + """
(async () => {
  const out = [];
  for (const sc of [[200], [503, 200], [503, 503], ["drop", "drop"]]) {
    n = 0; left = 0; said = ""; script = sc; _acctUser = { signed_in: true };
    await window.acctSignOut();
    out.push([left, n, _acctUser.signed_in, said.includes("still signed in")]);
  }
  console.log(JSON.stringify(out));
})();
"""
    r = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    # [left the account, asks it took, signed in, told so]
    assert json.loads(r.stdout) == [[1, 1, False, False], [1, 2, False, False], [0, 2, True, True],
                                    [0, 2, True, True]], r.stdout


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
