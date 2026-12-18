# Blockliner: tests/test_zoom_pan.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Zooming while dragging the view on the Nodes canvas must not throw the view far away (the zoom used to reset the
drag's reference point, so the next mouse move jumped by the pointer's position). Scripted UI test (run under Xvfb)."""

import os
import sys
import time
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.01)


def main():
    messagebox.askyesno = lambda *a, **k: True
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.geometry("1300x800")
    try:
        settle(app, 0.3)
        for i in range(3):
            app.create_starter_node("ui", (80 + i * 260, 120))
        app.view_mode = "file"
        app.refresh_workspace()
        settle(app, 0.4)
        for feel in ("smooth", "classic"):
            app.settings["zoom_feel"] = feel
            app.set_zoom(1.0)
            settle(app, 0.4)
            c = app.workspace_canvas
            x0, y0 = c.canvasx(0), c.canvasy(0)
            px, py = 700, 600  # empty canvas
            rx, ry = c.winfo_rootx(), c.winfo_rooty()
            c.event_generate("<ButtonPress-1>", x=px, y=py, rootx=rx + px, rooty=ry + py)
            app.update()
            check(f"{feel}: a drag starts on empty canvas", getattr(app, "_pan_active", False))
            moved = 0
            for step in range(24):
                if step in (3, 8, 13):
                    app.zoom_step(-1, 500, 300)  # the wheel turns while the mouse is held
                moved += 10
                c.event_generate("<B1-Motion>", x=px + moved, y=py + moved, rootx=rx + px + moved, rooty=ry + py + moved)
                app.update()
                time.sleep(0.016)
            c.event_generate("<ButtonRelease-1>", x=px + moved, y=py + moved, rootx=rx + px + moved, rooty=ry + py + moved)
            settle(app, 0.6)
            x1, y1 = c.canvasx(0), c.canvasy(0)
            far = max(abs(x1 - x0), abs(y1 - y0))
            check(f"{feel}: the view stays near where it was ({far:.0f} px)", far < 1500)
            check(f"{feel}: the real boxes are back", app._zprev is None)

            # the view is moved by something else while the stand-ins are still up, just before the real boxes return
            app.settings["zoom_style"] = "fast"
            app.set_zoom(1.0)
            settle(app, 0.4)
            app.zoom_step(-1, 500, 300)
            settle(app, 0.1)
            check(f"{feel}: still settling", app._zoom_anchor is not None)
            z = app.shown_canvas_zoom()
            before = c.canvasx(0) / z
            app._set_view_origin(c.canvasx(0) + 300, c.canvasy(0))
            settle(app, 0.8)
            shift = c.canvasx(0) / app.canvas_zoom - before
            check(f"{feel}: that movement survives the settle ({shift:.0f} units)", app._zprev is None and shift > 180)

            # holding the drag keeps the flat shapes; the real boxes come back after the release
            app.set_zoom(1.0)
            settle(app, 0.4)
            c.event_generate("<ButtonPress-1>", x=px, y=py, rootx=rx + px, rooty=ry + py)
            app.update()
            app.zoom_step(-1, 500, 300)
            settle(app, 0.8)
            check(f"{feel}: no swap while the button is held", app._pan_active and app._zprev is not None)
            c.event_generate("<ButtonRelease-1>", x=px, y=py, rootx=rx + px, rooty=ry + py)
            settle(app, 0.6)
            check(f"{feel}: swapped after the release", app._zprev is None and abs(app._rendered_zoom - app.canvas_zoom) < 1e-6)
            app.settings["zoom_style"] = "auto"
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
