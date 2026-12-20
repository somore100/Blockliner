# Blockliner: tests/test_window_stacking.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A window opened from another one opens on top of it: About and Self-check from Settings, a window asked for again,
and Tk's message boxes. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(6):
        app.update_idletasks()
        app.update()


def parent_of(app, win):
    return str(app.tk.call("wm", "transient", str(win)))


def order(app, *wins):
    """The given windows, bottom to top."""
    stack = [str(w) for w in app.tk.splitlist(app.tk.call("wm", "stackorder", "."))]
    return sorted((str(w) for w in wins), key=stack.index)


def toplevels(app):
    return [w for w in app.winfo_children() if w.winfo_class() == "Toplevel" and not w.wm_overrideredirect()]


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x900")
    try:
        settle(app)
        about = app.show_about()  # opened first, so it is the older window
        settle(app)
        before = set(toplevels(app))
        app.settings_dialog()
        settle(app)
        settings = [w for w in toplevels(app) if w not in before][-1]

        app.show_about()  # asked for again while Settings holds the input
        settle(app)
        check("About comes to the front, tied to Settings", parent_of(app, about) == str(settings))
        check("and is above it", order(app, settings, about)[-1] == str(about))

        check_win = app.show_self_check(start=False)
        settle(app)
        check(f"Self-check opens on top ({parent_of(app, check_win)})", order(app, settings, about, check_win)[-1] == str(check_win))
        check("no two windows are each other's child", parent_of(app, about) != str(check_win) or parent_of(app, check_win) != str(about))
        check_win.destroy()

        seen = {}

        def look():
            box = ".__tk__messagebox"
            if app.tk.call("winfo", "exists", box) and app.tk.call("winfo", "ismapped", box):
                seen["parent"] = str(app.tk.call("wm", "transient", box))
                app.tk.call(f"{box}.ok", "invoke")
            else:
                app.after(100, look)

        settings.grab_set()
        app.after(200, look)
        app.tk.call("tk_messageBox", "-message", "A message while Settings is open")  # past the test runner's answers
        check(f"a message box stays above the dialog in use ({seen.get('parent')})", seen.get("parent") == str(settings))

        settings.destroy()
        about.destroy()
        settle(app)
        lone = app.show_about()
        settle(app)
        check(f"from the main window nothing changes ({parent_of(app, lone)})", parent_of(app, lone) == ".")
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
