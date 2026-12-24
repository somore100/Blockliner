# Blockliner: error_locations.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Where a program's output says an error happened (pure, no Tk).

A Python traceback names its places as `File "name", line 12, in func`. This finds them in the text of a Run window, so
each can be made clickable and pointed at the node and block whose code it was (see source_map.py, ui_errorpoint.py).
`name` is "your program" for a single file, and the file's own relative path for a whole-project run."""

import re
from typing import NamedTuple

PLACE = re.compile(r'File "(?P<file>[^"\n]+)", line (?P<line>\d+)')
# `name:12: message` at the start of a line: Python warnings ("your program:3: UserWarning: ...") and most compilers and
# linters. Only names the caller knows are kept (own()), so other colon-and-number lines are never taken for places.
LINE_PLACE = re.compile(r"^(?P<file>[^\s\"':][^\n\"':]*?):(?P<line>\d+):", re.MULTILINE)


class Hit(NamedTuple):
    start: int  # offsets into the text: the part to make clickable is text[start:end]
    end: int
    file: str
    line: int


def find(text):
    """Every `File "x", line N` and every line starting `x:N:` in the text, in order."""
    # (a Windows traceback separates folders with backslashes; the program's file names use "/")
    text = text or ""
    hits = [
        Hit(m.start(), m.end(), m["file"].replace("\\", "/"), int(m["line"]))
        for pattern in (PLACE, LINE_PLACE)
        for m in pattern.finditer(text)
    ]
    return sorted(hits, key=lambda h: h.start)


def own(hits, files):
    """Only the hits whose file is one of `files` (the program's own files, not the standard library's)."""
    names = set(files)
    return [h for h in hits if h.file in names]


def last_own(hits, files):
    """The deepest place of the program's own code: Python lists a call chain from the outside in, so the last one that
    is the program's own is where the error happened (or the nearest of its own lines to it)."""
    mine = own(hits, files)
    return mine[-1] if mine else None
