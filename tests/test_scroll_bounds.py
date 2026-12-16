# Blockliner: tests/test_scroll_bounds.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The palette keeps its scrollbar at any width and its blocks fill it; a column shorter than its panel can't be
scrolled into empty space. Scripted UI test (run under Xvfb)."""

import os, sys, time
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(25):
        app.update()
        time.sleep(0.02)


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    try:
        app.geometry("1400x800")
        settle(app)
        canvas, work = app.palette_canvas, app.workspace_canvas
        bar = next(w for w in canvas.master.winfo_children() if w.winfo_class() == "TScrollbar")
        for width in (190, 420):
            app.panels.paned.sash_place(0, width, 1)
            settle(app)
            check(f"palette {width}px: the scrollbar is shown", bar.winfo_ismapped() and bar.winfo_width() > 5)
            inner = app.palette_frame.winfo_width()
            check(f"palette {width}px: the blocks are as wide as the panel ({inner}/{canvas.winfo_width()})", inner == canvas.winfo_width())

        def wheel(target, num, times=6):
            for _ in range(times):
                app._on_mousewheel(SimpleNamespace(num=num, delta=0, state=0), target)
            app.update()

        def top_of_view():
            return work.canvasy(0)

        app.project_blocks.append(["print_output", {"value": '"hi"'}])
        app.refresh_workspace()
        settle(app)
        for num in (4, 5):
            wheel(work, num)
            check(f"one block, wheel {'up' if num == 4 else 'down'}: it stays at the top ({top_of_view()})", abs(top_of_view()) <= 1)
        app.project_blocks.extend([["print_output", {"value": str(i)}] for i in range(30)])
        app.refresh_workspace()
        settle(app)
        work.yview_moveto(0)
        wheel(work, 5)
        check("many blocks scroll down", top_of_view() > 20)

        wheel(work, 4, 60)
        check(f"and back up only to the top ({top_of_view()})", abs(top_of_view()) <= 1)
        app.set_view_mode("file") if hasattr(app, "set_view_mode") else None
        app.view_mode = "file"
        app.refresh_workspace()
        settle(app)
        check("the Nodes layer still pans freely", str(work.cget("confine")) == "0")
        app.view_mode = "node"
        app.refresh_workspace()
        settle(app)
        work.yview_moveto(0)
        wheel(work, 4, 20)
        check(f"and back on Blocks it is bounded again ({top_of_view()})", abs(top_of_view()) <= 1)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
