# Blockliner: tests/test_follow_guards.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Guards: cancelling 'save mine as a copy' keeps the edit; a node holding a multi-line string is not rewritten;
saving over a newer-format project asks. Run under Xvfb."""

import json, os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ui_filepicker as filedialog
from tkinter import messagebox

for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
asked = []
answer = [True]
messagebox.askyesno = lambda *a, **k: (asked.append(a[0] if a else "?"), answer[0])[1]
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, seconds=0.0):
    end = time.time() + seconds
    while True:
        app.update_idletasks()
        app.update()
        if time.time() >= end:
            break
        time.sleep(0.01)


def make(body):
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    shown = []
    app.show_change_bar = lambda text, undo=True: shown.append(text)
    settle(app, 0.3)
    d = tempfile.mkdtemp(prefix="bl_follow_")
    p = os.path.join(d, "a.py")
    open(p, "w").write(body)
    app.settings["follow_sync_mode"] = "manual"
    app.follow_folder(d, write=True)
    settle(app, 0.5)
    tab = app._follow_tab("a.py")
    app.switch_to_tab(app.tabs.index(tab))
    settle(app, 0.2)
    return app, d, p, tab, shown


def edit_node(app, tab, name, code):
    node = [n for n in tab["nodes"] if n["name"] == name][0]
    tab["active_node_id"] = node["id"]
    app.project_blocks = node["blocks"]
    app.project_blocks[:] = app.import_code_to_blocks(code)[0]
    app.mark_active_tab_dirty()
    settle(app, 0.1)


# F10
for choice, label in (("copy", "'Save mine as a copy' then Cancel"), ("cancel", "closing the question")):
    app, d, p, tab, shown = make("def alpha():\n    return 1\n")
    try:
        app.ask_follow_conflict = lambda rel, c=choice: c
        filedialog.asksaveasfilename = lambda *a, **k: ""
        edit_node(app, tab, "alpha", "def alpha():\n    return 'mine'\n")
        open(p, "w").write("def alpha():\n    return 'theirs'\n")
        wrote = app.follow_write_back(tab)
        check(f"{label}: nothing is written", wrote is False and "'theirs'" in open(p).read() and "mine" not in open(p).read())
        check(
            f"{label}: the edit is still waiting",
            len(app.follow_waiting_tabs()) == 1 or any("mine" in str(n["blocks"]) for n in tab["nodes"]),
        )
        check(f"{label}: the edit is still in the blocks", any("mine" in str(n["blocks"]) for n in app._follow_tab("a.py")["nodes"]))
    finally:
        app.destroy()

# F8 guard
body = 'def q():\n    return """SELECT *\nFROM t"""\n\n\ndef other():\n    return 1\n'
app, d, p, tab, shown = make(body)
try:
    check("the string node is flagged", len(tab["follow_state"].get("unsafe", ())) == 1)
    edit_node(app, tab, "other", "def other():\n    return 2\n")
    check("editing another node still writes", app.follow_write_back(tab) is True and "return 2" in open(p).read())
    check("and the string is untouched byte for byte", 'return """SELECT *\nFROM t"""' in open(p).read())
    edit_node(app, tab, "q", "def q():\n    return 'x'\n")
    before = open(p).read()
    check(
        "editing the string node is refused with a reason",
        app.follow_write_back(tab) is False and open(p).read() == before and any("multi-line string" in s for s in shown),
    )
finally:
    app.destroy()

# F9 save over a newer file
app = BlocklinerUI(initial_lang="python", languages_path="languages")
try:
    settle(app, 0.3)
    d = tempfile.mkdtemp()
    p = os.path.join(d, "p.json")
    future = {"format": "x", "type": "codebuilder.workspace", "version": 9, "future_key": 1, "files": []}
    json.dump(future, open(p, "w"))
    del asked[:]
    answer[0] = False
    check(
        "declining keeps the newer file",
        app._write_project_file(p, quiet=True) is False and json.load(open(p)).get("version") == 9 and len(asked) == 1,
    )
    answer[0] = True
    check("agreeing saves", app._write_project_file(p, quiet=True) is True and len(asked) == 2)
    check("the newer file is kept as .bak", json.load(open(p + ".bak")).get("future_key") == 1)
    check("and it asks only once per file", app._write_project_file(p, quiet=True) is True and len(asked) == 2)
finally:
    app.destroy()
# a Tk callback error is logged
import applog

app = BlocklinerUI(initial_lang="python", languages_path="languages")
try:
    settle(app, 0.2)
    app.after(10, lambda: 1 / 0)
    settle(app, 0.4)
    log = open(applog.log_file(), encoding="utf-8").read()
    check("an error in a Tk callback reaches the log file", "error in a Tk callback" in log and "ZeroDivisionError" in log)
finally:
    app.destroy()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
