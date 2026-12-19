#!/usr/bin/env python3
# Blockliner: provenance.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Ownership headers: who wrote a file and where it came from, so a copied file still says so.

    python provenance.py          add or update the headers
    python provenance.py --check  exit 1 and list the files that lack them (the tests run this)

What goes in is read from provenance.json next to this script, so the same script works in another project
with its own file ("license": "" when no license has been chosen: the license line is then left out).
A file that already carries someone else's copyright or SPDX line is left alone. Code a program built with
Blockliner generates is its user's and never gets these headers."""

import json
import os
import re
import sys

SKIP_DIRS = {"venv", ".venv", "__pycache__", "build", "dist", "user_data", "node_modules", ".git"}
STYLES = {  # file ending: (line opening, line closing)
    ".py": ("# ", ""),
    ".sh": ("# ", ""),
    ".yml": ("# ", ""),
    ".yaml": ("# ", ""),
    ".toml": ("# ", ""),
    ".gs": ("// ", ""),
    ".js": ("// ", ""),
    ".html": ("<!-- ", " -->"),
}
NAMED = {"githooks/pre-push": ("# ", "")}  # scripts without an ending
# JSON has no comments: the manifests carry an "origin" key instead (a copied pack still names its source)
MANIFESTS = re.compile(r"^(languages/[^/]+/manifest|ui_packs/[^/]+/[^/]+/pack|extensions/builtin/[^/]+/manifest)\.json$")
_FIRST_LINES = re.compile(r"^(#!|# -\*- coding|<!DOCTYPE|<\?xml)", re.IGNORECASE)


def config(root):
    with open(os.path.join(root, "provenance.json"), encoding="utf-8") as f:
        return json.load(f)


def files(root):
    """Paths (with /) of everything that should say where it came from."""
    for folder, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and (not d.startswith(".") or d == ".github"))
        for name in sorted(names):
            rel = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
            if os.path.splitext(name)[1] in STYLES or rel in NAMED or MANIFESTS.match(rel):
                yield rel


def header(cfg, rel):
    start, end = NAMED.get(rel) or STYLES[os.path.splitext(rel)[1]]
    lines = [f"{cfg['project']}: {rel} - {cfg['repo']}", f"Copyright (c) {cfg['years']} {cfg['author']} (original author)"]
    if cfg.get("license"):
        lines.append("SPDX-License-Identifier: " + cfg["license"])
    return [start + line + end + "\n" for line in lines]


def stamped(text, cfg, rel):
    """`text` with the current header; unchanged when it is already there or someone else's notice is."""
    if MANIFESTS.match(rel):
        return _stamped_manifest(text, cfg)
    lines = text.splitlines(keepends=True)
    at = 0
    while at < len(lines) and at < 2 and _FIRST_LINES.match(lines[at]):
        at += 1
    start, _end = NAMED.get(rel) or STYLES[os.path.splitext(rel)[1]]
    ours = f"{start}{cfg['project']}: "
    rest = lines[at:]
    if rest and rest[0].startswith(ours) and cfg["repo"] in rest[0]:  # ours already: replace it (new name, years)
        size = 1
        while size < min(3, len(rest)) and ("Copyright (c)" in rest[size] or "SPDX-License-Identifier" in rest[size]):
            size += 1
        rest = rest[size:]
    elif any(re.match(r"\s*(#|//|<!--|\*)\s*(Copyright\b|SPDX-)", line) for line in lines[:30]):
        return text  # a third party's notice: keep the file as it is
    newline = "\r\n" if "\r\n" in text else "\n"  # a Windows checkout has CRLF: that is not a different header
    ours_now = [line.rstrip("\n") + newline for line in header(cfg, rel)]
    return "".join(lines[:at] + ours_now + rest)


def _stamped_manifest(text, cfg):
    data = json.loads(text)
    origin = {"author": cfg["author"], "project": cfg["project"], "repo": cfg["repo"]}
    if "origin" in data:
        return text
    newline = "\r\n" if "\r\n" in text else "\n"
    brace = text.index("{") + 1
    return text[:brace] + f'{newline}  "origin": {json.dumps(origin)},' + text[brace:]


def run(root, check=False):
    """The files that needed (check) or got a header."""
    cfg, out = config(root), []
    for rel in files(root):
        path = os.path.join(root, *rel.split("/"))
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        new = stamped(text, cfg, rel)
        if new != text:
            out.append(rel)
            if not check:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
    return out


if __name__ == "__main__":
    checking = "--check" in sys.argv[1:]
    changed = run(os.path.dirname(os.path.abspath(__file__)), check=checking)
    for rel in changed:
        print(("missing: " if checking else "stamped: ") + rel)
    print(f"{len(changed)} file(s) {'need a header' if checking else 'updated'}")
    sys.exit(1 if checking and changed else 0)
