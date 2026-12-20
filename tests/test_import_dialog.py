# Blockliner: tests/test_import_dialog.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The Import Code dialog: its buttons are always reachable (even in a small window) and 'Add as nodes' puts nodes into the current file, 'Nodes in new tab' opens them apart. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from tkinter import messagebox
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def buttons(w):
    out = []
    for c in w.winfo_children():
        out += ([c] if c.winfo_class() == "Button" else []) + buttons(c)
    return out


def main():
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        app.view_mode = "files"
        dlg = app.open_code_to_blocks_dialog()
        dlg.geometry("500x300")
        dlg.update()
        texts = {b.cget("text"): b for b in buttons(dlg)}
        check("the blocks and nodes buttons exist", any("blocks" in t for t in texts) and any("nodes" in t for t in texts))
        bottom = dlg.winfo_height()
        check(
            "every button is inside the window",
            all(b.winfo_rooty() + b.winfo_height() <= dlg.winfo_rooty() + bottom for b in texts.values()),
        )
        text = [c for c in dlg.winfo_children() if c.winfo_class() == "Text"][0]
        text.insert("1.0", "import os\n\nclass A:\n    def f(self):\n        return 1\n\n    def g(self):\n        return 2\n")
        before = len(app.tabs)
        texts["Nodes in new tab"].invoke()
        check("a new tab opened", len(app.tabs) == before + 1)
        names = [n["name"] for n in app.tabs[-1]["nodes"]]
        check(f"it holds imports and the class ({names})", names == ["imports", "A"])

        tabs = len(app.tabs)
        for turn, want in ((1, ["imports", "A"]), (2, ["imports", "A", "imports 2", "A"])):
            dlg = app.open_code_to_blocks_dialog()
            [c for c in dlg.winfo_children() if c.winfo_class() == "Text"][0].insert("1.0", "import os\n\n\ndef A():\n    return 1\n")
            if turn == 1:
                app.new_tab()
                dlg.lift()
            next(b for b in buttons(dlg) if b.cget("text") == "Add as nodes").invoke()
            tab = app.tabs[app.active_tab_index]
            names = [n["name"] for n in tab["nodes"]]
            check(f"added into the current file, no new tab ({names})", len(names) == 2 * turn and len(app.tabs) == tabs + 1)
            ids = [n["id"] for n in tab["nodes"]]
            check("every node has its own id", len(set(ids)) == len(ids))
        ys = [n["canvas_y"] for n in tab["nodes"]]
        check(f"the second batch sits below the first ({ys})", min(ys[2:]) > max(ys[:2]))
        app.undo_project()
        check("undo takes the last batch back", len(app.tabs[app.active_tab_index]["nodes"]) == 2)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
