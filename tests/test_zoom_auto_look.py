# Blockliner: tests/test_zoom_auto_look.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The automatic zoomed-out look: boxes stay full while they do not run into each other and become title strips only
below the zoom where they would; the checkbox in Settings turns it off (the fixed 60% rule). Pure rules, then the
canvas. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import canvas_view as cv
from nodes_model import find_node_by_id, make_node, normalize_orders

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def row(step, n=4):
    return [(i * step, 40, 215, 94) for i in range(n)]


def main():
    # ---- pure
    check("off unless switched on", not cv.lod_auto({}) and not cv.lod_auto(None) and cv.lod_auto({"lod_auto": True}))
    check("spread-out boxes never need strips", cv.auto_compact_zoom(row(300)) == cv.ZOOM_MIN)
    tight = cv.auto_compact_zoom(row(230))
    check(f"close boxes need them below some zoom ({tight:.2f})", cv.ZOOM_MIN < tight < cv.AUTO_TOP)
    check("closer boxes need them sooner", cv.auto_compact_zoom(row(222)) > tight)
    check(
        "boxes that already overlap in the model do not count", cv.auto_compact_zoom([(0, 0, 215, 94), (100, 10, 215, 94)]) == cv.ZOOM_MIN
    )
    check("one box, or none, never", cv.auto_compact_zoom([(0, 0, 215, 94)]) == cv.ZOOM_MIN and cv.auto_compact_zoom([]) == cv.ZOOM_MIN)
    check("compact_at uses the limit when given", cv.compact_at(0.5, True, 0.4) is False and cv.compact_at(0.3, True, 0.4) is True)
    check("and 60% when not", cv.compact_at(0.5) is True and cv.compact_at(0.7) is False)
    check("box_look follows the limit", cv.box_look(0.5, "names", 0.4) == "full" and cv.box_look(0.3, "names", 0.4) == "names")
    check("details mode is always full", cv.box_look(0.3, "details", 0.8) == "full")

    # ---- on the canvas
    from ui import BlocklinerUI

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["zoom_feel"] = "classic"
    app.save_app_settings = lambda: None
    app.geometry("1400x800")
    try:
        for _ in range(3):
            app.update()
        tab = app.tabs[0]

        def lay_out(step):
            nodes = [make_node(f"n{i}", node_id=f"n{i}", blocks=[("print_output", {"value": "1"})]) for i in range(4)]
            for i, n in enumerate(nodes):
                n["canvas_x"], n["canvas_y"] = 20 + i * step, 40
            tab["nodes"], tab["active_node_id"], tab["file_view_path"] = nodes, "n0", []
            app.project_blocks = find_node_by_id(nodes, "n0")["blocks"]
            normalize_orders(nodes)
            app._auto_limit_cache = None
            app.switch_to_file_view()
            for _ in range(3):
                app.update()

        def look_at(z):
            app.canvas_zoom = z
            return app._look_now()

        check("default: off", app.settings.get("lod_auto") is False)
        app.settings["lod_auto"] = True
        lay_out(300)
        check("spread out: still full far out", look_at(0.35) == "full" and look_at(1.0) == "full")
        lay_out(230)
        limit = app._auto_limit()
        check(f"close together: full above {limit:.2f}, strips below", look_at(limit + 0.05) == "full" and look_at(limit - 0.05) == "names")
        app.settings["lod_auto"] = False
        check("switched off: the fixed 60% rule", look_at(0.65) == "full" and look_at(0.55) == "names")
        app.settings["lod_auto"] = True
        app.settings["lod_mode"] = "gray"
        check("the chosen strip look is used", look_at(limit - 0.05) == "gray")
        app.settings["lod_mode"] = "details"
        check("details mode never switches", look_at(0.3) == "full")
        app.settings["lod_mode"] = "names"

        # the settings dialog
        app.canvas_zoom = 1.0
        app.settings_dialog()
        for _ in range(3):
            app.update()
        dlg = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"][-1]

        def walk(w):
            yield w
            for c in w.winfo_children():
                yield from walk(c)

        box = [w for w in walk(dlg) if w.winfo_class() == "Checkbutton" and "overlap" in str(w.cget("text"))]
        check(
            "Settings > Canvas has the checkbox, ticked",
            len(box) == 1 and box[0].tk.globalgetvar(str(box[0].cget("variable"))) in (1, "1", True),
        )
        box[0].invoke()
        save = [w for w in walk(dlg) if w.winfo_class() == "Button" and "Save" in str(w.cget("text"))][0]
        save.invoke()
        for _ in range(3):
            app.update()
        check("unticking and saving turns it off", app.settings.get("lod_auto") is False)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
