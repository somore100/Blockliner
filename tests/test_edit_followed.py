# Blockliner: tests/test_edit_followed.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""AI-tool / extension edits on followed files: an edit to a file that is not the open one still gets written, and an
edit approved while another program changed the file is not applied over that change. Run under Xvfb."""

import os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tkinter import messagebox

for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
import ui_extensions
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


def make():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    app.show_change_bar = lambda text, undo=True: None
    asked = []
    app.ask_follow_conflict = lambda rel: (asked.append(rel), "theirs")[1]
    settle(app, 0.3)
    d = tempfile.mkdtemp(prefix="bl_follow_")
    for name, body in (("a.py", "def alpha():\n    return 1\n"), ("b.py", "def beta():\n    return 2\n")):
        open(os.path.join(d, name), "w").write(body)
    app.follow_folder(d, write=True)
    settle(app, 0.5)
    return app, d, asked


def node_of(tab, name):
    return [n for n in tab["nodes"] if n["name"] == name][0]


def edit(app, tab, name, code):
    return {"op": "set_code", "file": app.tabs.index(tab), "node": node_of(tab, name)["id"], "code": code}


# F2: the edited file is not the open one
app, d, asked = make()
try:
    a, b = app._follow_tab("a.py"), app._follow_tab("b.py")
    app.switch_to_tab(app.tabs.index(a))
    settle(app, 0.2)
    res = app._apply_project_edits("An AI tool", [edit(app, b, "beta", "def beta():\n    return 'AI'\n")])
    check("the edit is accepted", res.get("ok") is True)
    settle(app, app.follow_delay_ms() / 1000 + 1.0)
    check("a file that is not open is written", "'AI'" in open(os.path.join(d, "b.py")).read())
    check("the open file is untouched", open(os.path.join(d, "a.py")).read() == "def alpha():\n    return 1\n")
finally:
    app.destroy()

# F1: another program edits the same file while the question is open
app, d, asked = make()
try:
    a = app._follow_tab("a.py")
    app.switch_to_tab(app.tabs.index(a))
    settle(app, 0.2)
    p = os.path.join(d, "a.py")
    open(p, "w").write("def alpha():\n    return 1\n\n\ndef extra():\n    return 'x'\n")

    def dialog(*args, **kw):
        open(p, "w").write("def alpha():\n    return 'other program'\n")
        app.follow_check_now()
        return True

    ui_extensions.messagebox.askyesno = dialog
    app.follow_check_now()
    settle(app, 0.3)
    res = app._apply_project_edits("An AI tool", [edit(app, a, "alpha", "def alpha():\n    return 'AI'\n")], confirm=True)
    settle(app, app.follow_delay_ms() / 1000 + 1.0)
    on_disk = open(p).read()
    check("the other program's change survives", "other program" in on_disk)
    check("the edit is refused with an explanation", getattr(res, "code", "") in ("busy", "invalid") or "ok" not in res)
    check("nothing from the AI reached the file", "'AI'" not in on_disk)
finally:
    app.destroy()
# F3: Undo / Redo reach the file, also for a file that is not the open one
app, d, asked = make()
try:
    a, b = app._follow_tab("a.py"), app._follow_tab("b.py")
    app.switch_to_tab(app.tabs.index(a))
    settle(app, 0.2)
    pb, wait_s = os.path.join(d, "b.py"), app.follow_delay_ms() / 1000 + 1.0
    app._apply_project_edits("An AI tool", [edit(app, b, "beta", "def beta():\n    return 'AI'\n")])
    settle(app, wait_s)
    check("the edit is on disk first", "'AI'" in open(pb).read())
    check("Undo reports success", app.undo_project() is True)
    settle(app, wait_s)
    check("Undo puts the old text back in the file", open(pb).read() == "def beta():\n    return 2\n")
    check("Redo reports success", app.undo_project(redo=True) is True)
    settle(app, wait_s)
    check("Redo writes the edit again", "'AI'" in open(pb).read())
    check("the other file was never touched", open(os.path.join(d, "a.py")).read() == "def alpha():\n    return 1\n")
finally:
    app.destroy()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
