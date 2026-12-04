"""Two builds of one board each write their own temp file, so neither finds the other's swapped away."""
import inspect

from engine import gate


def test_publish_temp_file_is_per_process():
    src = inspect.getsource(gate.publish)
    assert "os.getpid()" in src
    assert 'path.suffix + ".tmp"' not in src


def test_sidecars_temp_files_are_per_process():
    for fn in (gate._write_picks_sidecar, gate._write_served_sidecar):
        src = inspect.getsource(fn)
        assert "os.getpid()" in src, fn.__name__


if __name__ == "__main__":
    test_publish_temp_file_is_per_process()
    test_sidecars_temp_files_are_per_process()
    print("ok")
