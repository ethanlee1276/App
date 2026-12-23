"""Local export boundaries. The browser half runs the CLI on each actual app hash."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import ui_capture as ui


def test_map():
    from tools.capture_map import build
    data = json.loads((ROOT / "docs/capture-map.json").read_text())
    assert data == build()
    assert data["capture_default"] == "blocked" and data["publish"] is False
    assert set(data["verified_local_fixture_crops"]) == set(ui.ROOMS)
    for rows in data["catalogue"].values():
        assert all(target is None or target in data["shell_view_ids"] for _, target in rows)


def test_projection():
    for scope, data in ui.FIXTURES.items():
        assert ui.payload(scope, data)
        for key in ("picks", "email", "holdings", "url", "cookie"):
            try:
                ui.payload(scope, dict(data, **{key: "private"}))
            except ValueError:
                continue
            raise AssertionError(key)


def test_bad_snapshots():
    for scope, snapshot in (("compare", {}), ("audit", {"approved_public": False}),
                            ("crypto", {"approved_public": True, "as_of": "2099-01-01T00:00:00Z",
                                        "scope": "crypto", "source": "crypto.json", "data": {}})):
        try:
            ui.capture(None, "", scope, 390, None, snapshot)
        except ValueError:
            continue
        raise AssertionError(scope)


def test_cli():
    if os.environ.get("QB_BROWSER_TESTS") != "1":
        return
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "review"
        cmd = [sys.executable, str(ROOT / "tools/ui_capture.py"), "all", str(out)]
        subprocess.run(cmd, check=True, timeout=150)
        assert len(list(out.iterdir())) == 16
        for scope in ui.ROOMS:
            for width in (390, 1440):
                stem = out / f"{scope}-illustrative-{width}"
                png = stem.with_suffix(".png").read_bytes()
                meta = json.loads(stem.with_suffix(".json").read_text())
                assert png.startswith(b"\x89PNG") and meta["sha256"] == hashlib.sha256(png).hexdigest()
                assert meta["kind"] == "illustrative" and meta["as_of"] is None
                assert meta["scope"] == scope and meta["viewport"] == width
        assert subprocess.run(cmd, capture_output=True).returncode != 0


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} tests passed.")
