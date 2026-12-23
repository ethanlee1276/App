"""A new visitor's first screen: the server is asked again when it is busy, and the sign-up's files come first.

23 December 2026, before daily videos about the site. The page asked the
server one question on opening (is this visitor walled?) and once only: a
server busy or restarting at that moment left a stranger on the whole site
over redacted boards, with no sign-up, until a timer asked again five minutes
later. And the sign-up's own two files were asked for only once the app had
run and the server had answered, 0.9 s later than they could be on a slow
phone line (3.8 s to usable where it was 4.7 s, five runs each way).

Run directly: `python3 tests/test_the_first_screen_waits_for_its_answer.py`
"""
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
READ = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")   # noqa: E731
APP = READ("web", "js", "app.js")


def _run(js):
    if not shutil.which("node"):
        print("      (skipped: no node)")
        return None
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-2500:]
    return json.loads(r.stdout)


def test_the_first_answer_is_waited_for():
    fn = APP[APP.index("const BOOT_ASK_MS"):APP.index("/* Should the wall be up for this visitor?")]
    js = lambda up, static="false": (  # noqa: E731
        "let _pwStatus = null, asked = 0; const waits = [], state = { static: " + static + " };"
        "globalThis.setTimeout = (f, ms) => { waits.push(ms); f(); };"
        "const paywallCheck = async () => { asked++; if (asked >= " + str(up) + ") _pwStatus = {}; return !!_pwStatus; };\n" + fn
        + "\npaywallCheckBoot().then((w) => console.log(JSON.stringify([w, asked, waits])));")
    if _run(js(1)) is None:
        return
    assert _run(js(1)) == [True, 1, []], "answered at once: nothing waits"
    assert _run(js(2)) == [True, 2, [3000]]
    assert _run(js(9)) == [False, 3, [3000, 7000]], "three times, then the page stands as it is"
    assert _run(js(9, "true")) == [False, 1, []]
    assert "paidReturnWait().then((paid) => paywallCheckBoot().then((walled) => {" in APP, "the page's opening question uses it"


def test_the_sign_up_s_files_are_asked_for_first():
    boot = READ("web", "js", "boot.js")
    part = boot[boot.index("try {\n  if (!localStorage.getItem(\"qb_acct_v1\")"):]
    part = part[:part.index("} catch (e) {}\n") + 15]
    js = lambda had: ("const links = [], cls = []; const document = { documentElement: { classList: { add: (...a) => cls.push(...a) } },"  # noqa: E731
                      "createElement: () => ({}), head: { appendChild: (l) => links.push([l.rel, l.as, l.href]) } };"
                      "const location = { search: '', hash: '' }, localStorage = { getItem: (k) => (k === '" + had + "' ? '1' : null) };\n"
                      + part + "\nconsole.log(JSON.stringify([links, cls]));")
    if _run(js("")) is None:
        return
    links, cls = _run(js(""))
    assert cls == ["walled", "on-wall"] and links == [["preload", "style", "css/account.css"], ["preload", "script", "js/account.js"]]
    for _, _, href in links:
        assert (ROOT / "web" / href).exists() and f'"{href}"' in APP, "the very address app.js asks for"
    assert _run(js("qb_acct_v1")) == [[], []], "a member's page asks for neither"


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
