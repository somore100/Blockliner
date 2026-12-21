# Blockliner: lang_sync.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Keeps a packaged build's copy of languages/ up to date (no Tk).

A packaged app runs its language packs from a copy in the data folder, so that they can be edited and added to. That copy
used to be made once and never touched again: a newer version's blocks and languages never showed up. Now, at every start:

  - a file that is new, or that nobody changed since it was shipped, gets the version in this build;
  - a file you edited stays yours;
  - when it can't be told whether you edited it (a copy made before this record existed, or both you and the app
    changed it), it is updated and the old one is kept in languages_backup/<version>/;
  - files and languages of your own are never touched.

What was shipped is remembered in .shipped.json inside the copy."""

import hashlib
import json
import os
import shutil

RECORD = ".shipped.json"


def _digest(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _files(root):
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in names:
            yield os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")


def _copy(source, target):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(source, target)


def sync(bundled, mine, backups):
    """Bring `mine` up to date with `bundled`. Returns (files written, files backed up first)."""
    record_path = os.path.join(mine, RECORD)
    try:
        with open(record_path, encoding="utf-8") as f:
            before = dict(json.load(f))
    except (OSError, ValueError, TypeError):
        before = {}
    written, kept, now = [], [], {}
    for rel in sorted(_files(bundled)):
        source, target = os.path.join(bundled, rel), os.path.join(mine, rel)
        now[rel] = shipped = _digest(source)
        if os.path.exists(target):
            have = _digest(target)
            if have == shipped or before.get(rel) == shipped:  # already right, or only you changed it
                continue
            if before.get(rel) != have:
                old = os.path.join(backups, rel)
                if not os.path.exists(old):
                    _copy(target, old)
                kept.append(rel)
        _copy(source, target)
        written.append(rel)
    for rel, shipped in before.items():  # no longer shipped: go, unless it was edited
        target = os.path.join(mine, rel)
        if rel not in now and os.path.isfile(target) and _digest(target) == shipped:
            os.remove(target)
    os.makedirs(mine, exist_ok=True)
    with open(record_path, "w", encoding="utf-8") as f:
        json.dump(now, f, indent=0, sort_keys=True)
    return written, kept
