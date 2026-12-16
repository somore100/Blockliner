# Blockliner: tests/test_safe_write_mode.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""safe_write keeps an existing file's permissions and gives a new file the normal ones (pure)."""

import os, stat, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import safe_write

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


def check_mode(label, p, want):
    if os.name == "nt":  # Windows has no such permission bits to keep
        print(f"[skip] {label}")
    else:
        check(label, mode(p) == want)


d = tempfile.mkdtemp()
p = os.path.join(d, "run.sh")
open(p, "w").write("old")
os.chmod(p, 0o755)
safe_write.write_text_atomic(p, "new")
check("the new text is written", open(p).read() == "new")
check_mode("an executable stays executable", p, 0o755)
safe_write.write_text_atomic(p, "newer", keep_backup=True)
check_mode("also with a backup", p, 0o755)
q = os.path.join(d, "fresh.txt")
safe_write.write_text_atomic(q, "x")
mask = os.umask(0)
os.umask(mask)
check_mode("a new file gets what open() would give", q, 0o666 & ~mask)
r = os.path.join(d, "secret.json")
safe_write.write_text_atomic(r, "x", new_mode=0o600)
check_mode("a private new file can be asked for", r, 0o600)
check("no temp files are left", sorted(os.listdir(d)) == sorted(["run.sh", "run.sh.bak", "fresh.txt", "secret.json"]))
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
