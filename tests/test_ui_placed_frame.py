# Blockliner: tests/test_ui_placed_frame.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A label placed in a placed frame is really visible when the generated window runs; the Computer paper is the
window's Size; Program Output can be copied. Scripted UI test (run under Xvfb)."""

import os, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from tkinter import messagebox

import ui_designer_model as dm
import ui_gen
import ui_pack
import ui_paper
import ui_runwindow
from ui import BlocklinerUI
from ui_tree import UITree

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def main():
    messagebox.showinfo = lambda *a, **k: None
    pack = ui_pack.load_pack(os.path.join("ui_packs", "python", "tkinter"))[0]
    tree = UITree.new(pack.id, is_container=pack.is_container, props=pack.defaults("window"))
    frame = dm.add_widget(tree, pack, "frame")
    dm.add_widget(tree, pack, "label", frame)
    source = ui_gen.render(ui_gen.generate(tree, pack), include_run=False)
    check("the frame is placed with a size", "frame" in source and "width=200, height=120" in source)
    scope = {}
    exec(source, scope)
    ui = scope["ui"]
    ui.root.update()
    label = next(w for w in vars(ui).values() if w.winfo_class() == "TLabel")
    check(f"the label is visible ({label.winfo_width()}x{label.winfo_height()})", label.winfo_viewable() and label.winfo_width() > 20)
    ui.root.destroy()

    check("Computer paper is the window's size", ui_paper.paper_size(tree, "desktop") == (400, 300))
    check("Phone keeps its shape", ui_paper.paper_size(tree, "phone") == ui_paper.device_size("phone"))

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        run = ui_runwindow.RunView(app, lambda: "print('hello there')", sys.executable)
        deadline = time.time() + 15
        while time.time() < deadline and run.run is not None:
            app.update()
            time.sleep(0.02)
        run.copy()
        everything = run.text.get("1.0", "end-1c")
        check("Copy takes all the output", bool(everything.strip()) and app.clipboard_get() == everything)
        run.text.tag_add("sel", "1.0", "1.5")
        run.copy()
        check("or just the selection", app.clipboard_get() == everything[:5])
        run.close()
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
