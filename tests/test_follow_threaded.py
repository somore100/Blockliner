# Blockliner: tests/test_follow_threaded.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The follow watcher walks the folder on a helper thread: the window keeps running during a slow walk, an outside change is
still picked up by itself, and a walk that started before our own write is thrown away. Run under Xvfb."""

import os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tkinter import messagebox

for n in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, n, lambda *a, **k: None)
import ui_follow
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
        time.sleep(0.005)


ui_follow.FOLLOW_MS = 100
app = BlocklinerUI(initial_lang="python", languages_path="languages")
app.geometry("1000x700+0+0")
app.show_change_bar = lambda text, undo=True: None
try:
    settle(app, 0.3)
    d = tempfile.mkdtemp(prefix="bl_follow_")
    p = os.path.join(d, "a.py")
    open(p, "w").write("def alpha():\n    return 1\n")
    app.follow_folder(d, write=True)
    settle(app, 0.3)
    tab = app._follow_tab("a.py")

    # 1. an outside change is picked up with no explicit check
    open(p, "w").write("def alpha():\n    return 'outside'\n")
    end = time.time() + 6
    while time.time() < end and "outside" not in str(app._follow_tab("a.py")["nodes"]):
        settle(app, 0.05)
    check("an outside change is picked up by the background look", "outside" in str(app._follow_tab("a.py")["nodes"]))

    # 2. a slow walk does not stall the window
    real = app._follow_snapshot

    def slow(*a, **k):
        time.sleep(1.0)
        return real(*a, **k)

    app._follow_snapshot = slow
    ticks, gaps, last = [], [], [time.time()]

    def beat():
        now = time.time()
        gaps.append(now - last[0])
        last[0] = now
        app.after(10, beat)

    app.after(10, beat)
    settle(app, 2.5)
    check("the window kept ticking during a 1 s folder walk (longest stall under 0.3 s)", len(gaps) > 20 and max(gaps) < 0.3)
    app._follow_snapshot = real

    # 3. a walk that started before our own write is not applied
    f = app._follow
    stale = {
        "gen": f.get("gen", 0),
        "t0": time.time(),
        "done": True,
        "took": 0.0,
        "snap": {"a.py": dict(f["snap"]["a.py"], hash="not-what-is-on-disk")},
    }
    app._follow_stale()
    f["scan"] = stale
    app._follow_poll()
    check("a stale walk is dropped", f["snap"]["a.py"]["hash"] != "not-what-is-on-disk")
finally:
    app.destroy()
# the extension snapshot check backs off on a big project
app = BlocklinerUI(initial_lang="python", languages_path="languages")
try:
    settle(app, 0.2)
    calls = []
    import extensions_api

    real_fp = extensions_api.fingerprint

    def slow_fp(snap):
        calls.append(time.time())
        time.sleep(0.05)
        return real_fp(snap)

    extensions_api.fingerprint = slow_fp

    class Fake:
        state, permissions = "running", ["project.read"]

    app._ext_host.procs["x/y"] = Fake()
    for _ in range(10):
        app._announce_project_changes()
    check("a slow snapshot check is not repeated at once (10 calls, 1 look)", len(calls) == 1)
    time.sleep(0.6)
    app._announce_project_changes()
    check("it looks again after waiting ten times its cost", len(calls) == 2)
    del app._ext_host.procs["x/y"]
    extensions_api.fingerprint = real_fp
finally:
    app.destroy()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
