# Blockliner: tests/test_zoom_glide.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Smooth wheel zoom on the Nodes canvas: the view glides in steps, the point under the pointer stays put, the real boxes
come back at the end, and Classic still jumps. Scripted UI test (run under Xvfb)."""

import os
import sys
import time
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import canvas_view as cv
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    z, steps = 1.0, 0
    while z != 2.0 and steps < 100:
        z = cv.ease_zoom(z, 2.0)
        steps += 1
    check(f"easing reaches the target ({steps} frames)", z == 2.0 and 5 <= steps <= 30)
    up, down = cv.ease_zoom(1.0, 2.0), cv.ease_zoom(2.0, 1.0)
    check("in and out glide alike (log scale)", abs(up * down - 2.0) < 0.05 or abs(up / 1.0 - 2.0 / down) < 0.05)
    check("a tiny distance snaps", cv.ease_zoom(1.0, 1.002) == 1.002)
    check(
        "the setting falls back to smooth",
        cv.zoom_feel({"zoom_feel": "nope"}) == "smooth" and cv.zoom_feel({"zoom_feel": "classic"}) == "classic",
    )
    check("the lowest zoom is sensible", 0.25 <= cv.ZOOM_MIN <= 0.5)


def settle(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.01)


def window():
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
        settle(app, 0.3)
        c = app.workspace_canvas
        app.settings["zoom_feel"] = "smooth"
        start = app.canvas_zoom
        seen = []
        app.zoom_step(-1, 300, 200)
        app.zoom_step(-1, 300, 200)
        target = app.canvas_zoom
        for _ in range(40):
            app.update()
            seen.append(app._zprev["zoom"] if app._zprev else None)
            time.sleep(0.016)
            if app._zprev is None:
                break
        mid = [s for s in seen if s]
        check("the zoom is already the target while it glides", target > start)
        check(f"it passes through values between ({len(mid)} frames)", len(mid) >= 3 and any(start < s < target for s in mid))
        settle(app, 0.5)
        check("the real boxes are back after it settles", app._zprev is None and abs(app._rendered_zoom - target) < 1e-6)
        check("no stand-ins are left on the canvas", not c.find_withtag("zprev"))

        app.settings["zoom_feel"] = "classic"
        before = app.canvas_zoom
        app.zoom_step(-1, 300, 200)
        check("classic jumps at once", app._zoom_job is not None and abs(app.canvas_zoom / before - cv.zoom_factor(app.settings)) < 1e-6)
        settle(app, 0.5)
        check("and settles", app._zprev is None)

        app.settings["zoom_feel"] = "smooth"
        for _ in range(90):
            app.zoom_step(1, 300, 200)
        settle(app, 1.2)
        check("zooming far out stops at the limit", abs(app.canvas_zoom - cv.ZOOM_MIN) < 1e-6 and app._zprev is None)
    finally:
        app.destroy()


pure()
window()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
