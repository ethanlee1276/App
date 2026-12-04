"""Two builds of one board each write their own temp file, so neither finds the other's swapped away."""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from engine import gate  # noqa: E402


def test_publish_temp_file_is_per_process():
    src = inspect.getsource(gate.publish)
    assert "os.getpid()" in src
    assert 'path.suffix + ".tmp"' not in src


def test_sidecars_temp_files_are_per_process():
    for fn in (gate._write_picks_sidecar, gate._write_served_sidecar):
        src = inspect.getsource(fn)
        assert "os.getpid()" in src, fn.__name__


if __name__ == "__main__":
    tests = [test_publish_temp_file_is_per_process, test_sidecars_temp_files_are_per_process]
    fails = 0
    for fn in tests:
        try:
            fn()
            print(f"  ok  {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            fails += 1
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - fails} tests passed.")
    sys.exit(1 if fails else 0)
