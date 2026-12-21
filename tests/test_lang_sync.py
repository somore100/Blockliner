# Blockliner: tests/test_lang_sync.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A packaged build's copy of languages/ follows upgrades without losing what the user changed."""

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import lang_sync

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def get(root, rel):
    path = os.path.join(root, rel)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return f.read()


with tempfile.TemporaryDirectory() as d:
    new, mine, backups = (os.path.join(d, n) for n in ("bundled", "mine", "backups"))
    # an old install: a copy without a record
    put(new, "python/a.json", "new a")
    put(new, "text/t.json", "t")
    put(mine, "python/a.json", "old a")
    put(mine, "python/own_block.json", "own")
    put(mine, "mylang/m.json", "mine")
    written, kept = lang_sync.sync(new, mine, backups)
    check("old copy is updated and new languages arrive", get(mine, "python/a.json") == "new a" and get(mine, "text/t.json") == "t")
    check("the old file is kept aside", kept == ["python/a.json"] and get(backups, "python/a.json") == "old a")
    check("own files and languages stay", get(mine, "python/own_block.json") == "own" and get(mine, "mylang/m.json") == "mine")
    check("a second start changes nothing", lang_sync.sync(new, mine, backups) == ([], []))

    put(mine, "python/a.json", "my edit")
    check("an edit stays while the shipped file does not change", lang_sync.sync(new, mine, backups) == ([], []))
    put(new, "text/t.json", "t2")
    written, kept = lang_sync.sync(new, mine, backups)
    check("an untouched file is updated without a backup", written == ["text/t.json"] and not kept)
    check("the edit is still there", get(mine, "python/a.json") == "my edit")
    os.remove(os.path.join(new, "text/t.json"))
    lang_sync.sync(new, mine, backups)
    check("a file no longer shipped goes", get(mine, "text/t.json") is None)
    put(new, "python/a.json", "newer a")
    _w, kept = lang_sync.sync(new, mine, os.path.join(d, "backups2"))
    check(
        "both changed: updated, the edit kept aside",
        get(mine, "python/a.json") == "newer a" and get(d, "backups2/python/a.json") == "my edit",
    )

print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
