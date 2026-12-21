"""Run python3 -m docs.growth_nfl.preview from the repo. Never writes to web/."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import os

HERE = Path(__file__).resolve().parent


def render():
    return (HERE / "sample-nfl.html").read_text(encoding="utf8")


def build(dest):
    shutil.copytree(HERE.parents[1] / "web", dest, ignore=shutil.ignore_patterns("min", "*.gz", "*.br"))
    (dest / "sample-nfl.html").write_text(render(), encoding="utf8")
    shutil.copy(HERE / "sample.js", dest)
    index = dest / "index.html"
    html = index.read_text(encoding="utf8")
    assert html.count("</body>") == 1
    index.write_text(html.replace("</body>", '<script src="/sample.js"></script></body>'), encoding="utf8")


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "web"
        build(dest)
        os.environ.update(QB_WEB_DIR=str(dest), QB_PAYWALL="1", QB_ANALYTICS="0")
        import server
        with server.BoundedHTTPServer(("127.0.0.1", 8742), server.Handler) as http:
            http.live_mode = False
            http.serve_forever()
