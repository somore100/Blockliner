# Blockliner: file_browser.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What the file picker shows (pure, no Tk): listing a folder, the file-type filter, and searching its subfolders."""

import fnmatch
import os

SKIP_DIRS = {".git", "node_modules", "venv", ".venv", "__pycache__", "target", "build", "dist"}
MAX_RESULTS = 500
MAX_SCANNED = 40000


def patterns_of(spec):
    """["*.py", "*.md"] from "*.py *.md" (or a tuple); [] means every file."""
    items = spec.split() if isinstance(spec, str) else list(spec or [])
    return [] if not items or "*" in items or "*.*" in items else items


def matches(name, patterns):
    return not patterns or any(fnmatch.fnmatch(name.lower(), p.lower()) for p in patterns)


def entry(path, name, is_dir):
    try:
        st = os.stat(path)
        size, when = st.st_size, st.st_mtime
    except OSError:
        size, when = 0, 0.0
    return {"name": name, "path": path, "is_dir": is_dir, "size": size, "mtime": when}


def list_dir(folder, patterns=(), hidden=False, dirs_only=False):
    """(entries, error text): folders first, then files that pass the filter, each group by name."""
    found = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                if not hidden and e.name.startswith("."):
                    continue
                try:
                    is_dir = e.is_dir()
                except OSError:
                    continue
                if is_dir or (not dirs_only and matches(e.name, patterns)):
                    found.append(entry(e.path, e.name, is_dir))
    except OSError as err:
        return [], f"Can't open this folder: {err.strerror or err}"
    found.sort(key=lambda e: (not e["is_dir"], e["name"].lower()))
    return found, ""


def search(folder, term, patterns=(), hidden=False, dirs_only=False):
    """Search `folder` and everything below it for names holding every word of `term`. A generator, so the window
    stays responsive: it yields an entry (its name is the path from `folder`) for a match and None after each folder
    looked at. Links to folders are not followed; dependency and build folders are skipped."""
    words = term.lower().split()
    queue, scanned, found = [folder], 0, 0
    while queue and words and scanned < MAX_SCANNED and found < MAX_RESULTS:
        current = queue.pop(0)  # nearest first
        try:
            with os.scandir(current) as it:
                children = sorted(it, key=lambda e: e.name.lower())
        except OSError:
            children = []
        for e in children:
            scanned += 1
            if not hidden and e.name.startswith("."):
                continue
            try:
                is_dir = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            if is_dir and e.name not in SKIP_DIRS:
                queue.append(e.path)
            if (is_dir if dirs_only else not is_dir and matches(e.name, patterns)) and all(w in e.name.lower() for w in words):
                found += 1
                yield entry(e.path, os.path.relpath(e.path, folder), is_dir)
                if found >= MAX_RESULTS:
                    break
        yield None


def size_text(size):
    for unit in ("B", "KB", "MB"):
        if size < 1024:
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


def with_extension(name, extension):
    """`name` with the default extension added when it has none."""
    if extension and not os.path.splitext(name)[1]:
        return name + (extension if extension.startswith(".") else "." + extension)
    return name
