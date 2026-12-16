# Blockliner: tests/test_close_pending.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Followed-file edits that are still waiting are not lost on close (manual and automatic sync), write-back keeps the
file's permissions, and a symlinked file is read-only. Run under Xvfb."""

import os, stat, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tkinter import messagebox

asked = []
answer = [True]
for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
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


def scenario(mode, delay=None, say=True):
    answer[0] = say
    del asked[:]
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1200x800+0+0")
    app.show_change_bar = lambda text, undo=True: None
    app.settings["follow_sync_mode"] = mode
    if delay is not None:
        app.settings["follow_sync_seconds"] = delay
    settle(app, 0.3)
    d = tempfile.mkdtemp(prefix="bl_follow_")
    p = os.path.join(d, "a.py")
    open(p, "w").write("def alpha():\n    return 1\n")
    os.chmod(p, 0o755)
    target = os.path.join(d, "real.py")
    open(target, "w").write("def real():\n    return 1\n")
    os.symlink(target, os.path.join(d, "linked.py"))
    app.follow_folder(d, write=True)
    settle(app, 0.5)
    tab = app._follow_tab("a.py")
    app.switch_to_tab(app.tabs.index(tab))
    settle(app, 0.2)
    node = [n for n in tab["nodes"] if n["name"] == "alpha"][0]
    tab["active_node_id"] = node["id"]
    app.project_blocks = node["blocks"]
    app.project_blocks[:] = app.import_code_to_blocks("def alpha():\n    return 'my edit'\n")[0]
    app.mark_active_tab_dirty()
    settle(app, 0.2)
    link_tab = app._follow_tab("linked.py")
    link_ro = link_tab is None or not (link_tab.get("follow_state") or {}).get("writable")
    app._ext_close()
    return p, asked[:], link_ro


p, q, link_ro = scenario("manual")
check("manual: asked, and the edit is in the file", len(q) >= 1 and "'my edit'" in open(p).read())
check("manual: the file's permissions were kept", stat.S_IMODE(os.stat(p).st_mode) == 0o755)
check("a symlinked file is not writable", link_ro)
p, q, _ = scenario("auto", delay=5)
check("auto (5 s delay): written on close", "'my edit'" in open(p).read())
p, q, _ = scenario("manual", say=False)
check("manual, answered No: not written, and closing asks again", "'my edit'" not in open(p).read() and len(q) >= 2)
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
