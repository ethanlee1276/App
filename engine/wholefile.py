"""A file the site reads is replaced whole, or left as it was.

``open(path, "w")`` and ``Path.write_text`` empty the file before the first word goes in. On a full disk (the box, 1 and
4 October 2026) or with a restart in that moment nothing goes in after it, and every reader of these files answers an
empty one with "nothing here": a fit as if it had never been made, the feed's budget as if the month had just begun.
Most of them hold every league in one file and are written by reading them first, so the next league's fit then wrote
itself over an empty file and the other leagues' were gone too. Found by the audit of what happens when something
breaks (30 December 2026): 50-odd stores in engine/ were written that way.

``put`` writes beside the file and swaps it in. An error is the caller's, as it was with a plain write; the half-written
copy is taken away and the old file stands. The name beside carries the writer (process and thread): two builds and the
server write the same files. `engine/sources/fetch.keep_copy` does the same for a feed's pages and answers False instead.
"""
from __future__ import annotations

import os
import threading


def put(path, text: str) -> None:
    tmp = f"{path}.{os.getpid()}.{threading.get_ident():x}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
