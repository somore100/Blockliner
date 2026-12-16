# Blockliner: tests/test_project_files.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Which tabs make up Run Whole Project (pure)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import project_files as P

fails = []


def check(label, ok):
    print(f"[{'OK' if ok else 'FAIL'}] {label}")
    if not ok:
        fails.append(label)


tab = lambda title, code="x = 1\n", lang="python", followed=None: {"title": title, "language": lang, "code": code, "followed": followed}
check(
    "names: spaces, dots and the unsaved dot",
    P.file_name("My file \u25cf") == "My_file.py"
    and P.file_name("helper.py") == "helper.py"
    and P.file_name("") == "untitled.py"
    and P.file_name("a (missing)") == "a.py",
)
files, entry, notes = P.plan([tab("main"), tab("helper")], 1)
check("every python tab is a file; the open one starts", sorted(files) == ["helper.py", "main.py"] and entry == "helper.py")
files, entry, notes = P.plan([tab("a"), tab("a"), tab("a")], 2)
check("same titles are numbered", sorted(files) == ["a.py", "a_2.py", "a_3.py"] and entry == "a_3.py")
files, entry, notes = P.plan([tab("web", lang="html"), tab("main")], 0)
check("other languages are left out; the entry falls back", list(files) == ["main.py"] and entry == "main.py" and notes)
files, entry, notes = P.plan([tab("empty", code=""), tab("main")], 1)
check("empty files are left out, and said so", list(files) == ["main.py"] and any("empty" in n for n in notes))
files, entry, notes = P.plan([tab("x", code="")], 0)
check("nothing to run", files == {} and entry is None)
files, entry, notes = P.plan([tab("m", followed="pkg/mod.py"), tab("evil", followed="../evil.py"), tab("abs", followed="/etc/x.py")], 0)
check(
    "followed files keep their path; paths leaving the folder don't",
    "pkg/mod.py" in files and "evil.py" in files and "abs.py" in files and not any(".." in f or f.startswith("/") for f in files),
)
sys.exit(1 if fails else 0)
