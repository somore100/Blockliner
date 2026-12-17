# Blockliner: file_preview.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""What the right-hand side of the file picker shows for a file (pure, no Tk).

preview(path) -> {"kind", "title", "lines", "note"}; kind is one of
  "project"  a Blockliner project: its files, with language and node count
  "text"     the first lines of a text or code file
  "image"    a picture Tk can show itself (png, gif, ppm); "lines" is empty, the picker draws it
  "folder"   what a folder holds, in a few lines
  "binary"   a file that is not text (name and size only)
  "none"     nothing to show (unreadable, missing)
Reading is capped (bytes and lines) so a huge file or a slow disk never stalls the window."""

import json
import os

import file_browser as F

MAX_BYTES = 40_000  # read at most this much of a file
MAX_LINES = 60
MAX_PROJECT_BYTES = 8_000_000  # a project bigger than this is summarised by size only
IMAGE_ENDINGS = (".png", ".gif", ".ppm", ".pgm")


def _result(kind, title, lines=(), note=""):
    return {"kind": kind, "title": title, "lines": list(lines), "note": note}


def _is_text(raw):
    if b"\x00" in raw:
        return False
    try:
        raw.decode("utf-8")
        return True
    except UnicodeDecodeError as e:
        return e.start >= len(raw) - 4  # only the cut at the end of what was read


def _project_lines(data):
    """Summary lines of a loaded project (the current format, or an older one)."""
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, list):  # an older save is one file
        files = [data] if isinstance(data, dict) and (data.get("nodes") or data.get("blocks")) else []
    lines = []
    for f in files[:40]:
        if not isinstance(f, dict):
            continue
        nodes = f.get("nodes") if isinstance(f.get("nodes"), list) else []
        count = len(nodes) or len(f.get("blocks") or [])
        label = "node" if nodes else "block"
        lines.append(f"{f.get('title') or 'untitled'}   {f.get('language') or '?'}, {count} {label}{'' if count == 1 else 's'}")
    if len(files) > 40:
        lines.append(f"... and {len(files) - 40} more files")
    return lines


def preview(path):
    name = os.path.basename(path.rstrip("/\\")) or path
    try:
        if os.path.isdir(path):
            rows, _error = F.list_dir(path)
            lines = [("▸ " if e["is_dir"] else "  ") + e["name"] for e in rows[:MAX_LINES]]
            note = f"{len(rows)} item{'' if len(rows) == 1 else 's'}" + (" (first ones shown)" if len(rows) > MAX_LINES else "")
            return _result("folder", name, lines, note if rows else "empty folder")
        size = os.path.getsize(path)
        lower = name.lower()
        if lower.endswith(IMAGE_ENDINGS):
            return _result("image", name, note=F.size_text(size))
        if lower.endswith(".blockliner") and size <= MAX_PROJECT_BYTES:
            try:
                with open(path, encoding="utf-8") as f:
                    lines = _project_lines(json.load(f))
            except ValueError:
                lines = []  # not valid JSON: shown as the text it is
            if lines:
                return _result("project", name, lines, f"Blockliner project, {len(lines)} file{'' if len(lines) == 1 else 's'}")
        with open(path, "rb") as f:
            raw = f.read(MAX_BYTES)
        if not _is_text(raw):
            return _result("binary", name, note=f"{F.size_text(size)}, not a text file")
        text = raw.decode("utf-8", "ignore").replace("\r\n", "\n").replace("\t", "    ")
        lines = text.split("\n")
        more = size > len(raw) or len(lines) > MAX_LINES
        lines = [ln[:200] for ln in lines[:MAX_LINES]]
        return _result("text", name, lines, F.size_text(size) + (", first lines shown" if more else ""))
    except (OSError, ValueError):
        return _result("none", name, note="cannot be read")
