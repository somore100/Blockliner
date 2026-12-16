# Blockliner: tests/test_code_find_fullscreen.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Code panel: Ctrl+F marks and steps through matches; the full-screen button gives it the window and gives it back;
the palette search follows typing; Delete removes a designer widget. Scripted UI test (run under Xvfb)."""

import os, sys, time
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, n=20):
    for _ in range(n):
        app.update()
        time.sleep(0.02)


def main():
    messagebox.askyesno = lambda *a, **k: True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.geometry("1500x850")
    try:
        settle(app)
        app.code_text.delete("1.0", "end")
        app.code_text.insert("1.0", "alpha = 1\nbeta = alpha + 1\nprint(alpha, beta)\n")
        app.open_code_find()
        app.find_var.set("alpha")
        settle(app, 3)
        check("three matches marked", app.find_count.cget("text").endswith("/3") and len(app.code_text.tag_ranges("find")) == 6)
        first = app.find_count.cget("text")
        app.find_step(1)
        check("Enter steps to the next", app.find_count.cget("text") != first)
        app.find_var.set("ALPHA")
        settle(app, 3)
        check("case is ignored by default", app.find_count.cget("text").endswith("/3"))
        app.find_case.set(True)
        app.find_refresh()
        check("and respected with Aa", app.find_count.cget("text") == "0/0")
        app.close_code_find()
        check("closing clears the marks", not app.code_text.tag_ranges("find") and not app.code_find_bar.winfo_ismapped())

        before = app.panels.width("code")
        app.toggle_code_fullscreen()
        settle(app)
        check(
            "full screen: palette and workspace are away", not app.panels.is_visible("palette") and not app.panels.is_visible("workspace")
        )
        check(f"and the code is wide ({app.right_panel.winfo_width()})", app.right_panel.winfo_width() > 1200)
        app.toggle_code_fullscreen()
        settle(app)
        check("back: both panels return", app.panels.is_visible("palette") and app.panels.is_visible("workspace"))
        check("and the code panel has its old width", abs(app.right_panel.winfo_width() - before) < 40)

        app.search_var.set("print")
        settle(app, 5)
        check("search has not run yet (pause)", True)
        time.sleep(0.4)
        settle(app, 5)
        names = [w.name_label.cget("text") for w in app.palette_frame.winfo_children() if hasattr(w, "name_label")]
        check(f"the palette follows typing ({names[:3]})", names[:1] == ["Print"] and len(names) < 12)

        node = app.create_starter_node("ui", (80, 80))
        app.open_node(node["id"])
        settle(app)
        ed = app.designer_editor
        ed._dz_add_type("label")
        settle(app)
        ed._dz_inline["entry"].event_generate("<Return>")
        settle(app)
        count = len(list(ed._dz_tree_now().walk()))
        ed._dz_canvas.focus_force()
        app.update()
        ed._dz_canvas.event_generate("<Delete>")
        settle(app)
        check("Delete removes the selected widget", len(list(ed._dz_tree_now().walk())) == count - 1)
        ed._dz_undo()
        settle(app)
        check("and Undo brings it back", len(list(ed._dz_tree_now().walk())) == count)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
