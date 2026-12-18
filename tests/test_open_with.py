# Blockliner: tests/test_open_with.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
""" "Open with": paths given at start are opened (source linked, project loaded), the packages list Blockliner for code
files, and the source-checkout script writes a desktop entry. Run under Xvfb."""

import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import build
import main as entry_point

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


tmp = tempfile.mkdtemp()
code = os.path.join(tmp, "my file.py")
with open(code, "w", encoding="utf-8") as f:
    f.write("def greet():\n    print('hi')\n")

check("only existing paths are taken, flags ignored", entry_point.paths_to_open(["--x", code, "nope.py"]) == [code])
desktop = build.desktop_entry("blockliner")
check("the desktop file hands over files and lists code types", "Exec=blockliner %F\n" in desktop and "text/x-python;" in desktop)
check("it does not claim plain text", "text/plain" not in desktop)

if os.name != "nt":
    env = dict(os.environ, XDG_DATA_HOME=tmp)
    subprocess.run(["bash", os.path.join(ROOT, "add_to_open_with.sh")], env=env, check=True, capture_output=True)
    made = os.path.join(tmp, "applications", "blockliner-source.desktop")
    text = open(made, encoding="utf-8").read() if os.path.exists(made) else ""
    check("the script writes an entry for this checkout", "main.py\" %F" in text and "MimeType=" in text)
    types = text.split("MimeType=")[-1].strip().strip(";").split(";")
    check("with the same file types as the packages", tuple(types) == build.MIME_TYPES)
    subprocess.run(["bash", os.path.join(ROOT, "add_to_open_with.sh"), "--remove"], env=env, check=True, capture_output=True)
    check("and removes it", not os.path.exists(made))


def window():
    try:
        from tkinter import messagebox
        from ui import BlocklinerUI
    except ImportError:
        return
    messagebox.askyesno = lambda *a, **k: True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path=os.path.join(ROOT, "languages"))
    try:
        app.offer_recovery = lambda: 0
        app.maybe_start_tour = lambda: None
        app.startup_sequence([code])
        for _ in range(20):
            app.update()
            time.sleep(0.02)
        check("a source file is linked", app._follow is not None and app._follow["only"] == "my file.py")
        check("and shows as its file", any("greet" in n["name"] for f in app.tabs for n in f["nodes"]))
        app.stop_following(forget=True)

        project = os.path.join(tmp, "p.json")
        with open(project, "w", encoding="utf-8") as f:
            node = {"id": "n1", "name": "from_project", "kind": "function", "blocks": []}
            json.dump({"version": 3, "files": [{"title": "t", "language": "python", "nodes": [node]}]}, f)
        app.open_path(project)
        app.update()
        check("a project is loaded", any(n["name"] == "from_project" for f in app.tabs for n in f["nodes"]))
        other = os.path.join(tmp, "picture.bin")
        open(other, "wb").write(b"\x00")
        check("something else is refused, not guessed", app.open_path(other) is None)
    finally:
        app.destroy()


window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
