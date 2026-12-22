# Blockliner: tests/test_zoom_standin.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The flat stand-ins shown while the wheel is turning have the size of the real boxes that replace them: exactly when
the boxes are only resized (also in the "all details" look, where they do not scale in a straight line), within a few
pixels where they are rebuilt (the title strip below the zoomed-out limit); and they stay until the new boxes are
drawn. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from nodes_model import find_node_by_id, make_node, normalize_orders
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def fn(name, params, ret):
    return make_node(
        name, node_id=name, blocks=[("func_def", {"name": name, "params": params, "_children": [("return_statement", {"value": ret})]})]
    )


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def run_for(app, ms):
    end = app.tk.call("clock", "milliseconds") + ms
    while app.tk.call("clock", "milliseconds") < end:
        app.update()
        app.after(5)


def stand_in_sizes(app):
    c = app.workspace_canvas
    return sorted((round(b[2] - b[0]), round(b[3] - b[1])) for b in (c.coords(e["frame"]) for e in app._zprev["entries"]))


def real_sizes(app):
    boxes = app._filesview_boxes if app.view_mode == "files" else app._fileview_boxes
    return sorted((b.winfo_width(), b.winfo_height()) for _w, b in boxes.values())


def close(a, b, tol, rel=0.0):
    return len(a) == len(b) and all(abs(x - y) <= max(tol, rel * max(x, y)) for pa, pb in zip(a, b) for x, y in zip(pa, pb))


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["zoom_feel"] = "classic"
    app.settings["lod_auto"] = False  # these tests are about the fixed 60% rule (test_zoom_auto_look.py is the automatic one)
    app.save_app_settings = lambda: None
    app.geometry("1400x800")
    try:
        settle(app)
        tab = app.tabs[0]
        nodes = [
            fn("verify", "username, password", "approved, declined"),
            fn("gen_pw", "", "text"),
            make_node("ui", node_id="ui", blocks=[("print_output", {"value": "'hi'"})]),
        ]
        for i, n in enumerate(nodes):
            n["canvas_x"], n["canvas_y"] = 20 + i * 300, 40
        tab["nodes"], tab["active_node_id"], tab["file_view_path"] = nodes, "ui", []
        app.project_blocks = find_node_by_id(nodes, "ui")["blocks"]
        normalize_orders(nodes)

        for layer in ("files", "nodes"):
            app.goto_layer(layer)
            settle(app)
            for mode in ("names", "details"):
                app.settings["lod_mode"] = mode
                for start, end in ((1.0, 0.7), (1.0, 0.4), (0.4, 1.0), (1.0, 1.5), (1.5, 0.5)):
                    app.canvas_zoom = start
                    app.apply_zoom()
                    settle(app)
                    rebuilt = app._look_now() != app._rendered_look
                    app.canvas_zoom = end
                    app._zoom_anchor = (0, 0, 0, 0)
                    app.zoom_preview_update(0, 0, 0, 0, end)
                    rebuilt = app._look_now() != app._rendered_look
                    seen = {}
                    real_apply = app.apply_zoom

                    def take_over(seen=seen, real_apply=real_apply):
                        seen["shapes"] = stand_in_sizes(app)
                        real_apply()

                    app.apply_zoom = take_over
                    app._settle_zoom()
                    run_for(app, 400)
                    app.apply_zoom = real_apply
                    settle(app)
                    shapes, real = seen.get("shapes"), real_sizes(app)
                    what = f"{layer} {mode} {start}->{end}"
                    check(
                        f"{what}: stand-ins {shapes} / real {real}",
                        shapes is not None and close(shapes, real, 2 if not rebuilt else 6, 0 if not rebuilt else 0.1),
                    )
                    check(f"{what}: no stand-in is left", not app.workspace_canvas.find_withtag("zprev"))

        # zooming in from far out in the all-details look: the shapes are not blown up on the way
        app.settings["lod_mode"] = "details"
        for layer in ("files", "nodes"):
            app.goto_layer(layer)
            settle(app)
            for start, mid in ((0.4, 0.7), (0.4, 1.0), (0.5, 0.8)):
                app.canvas_zoom = start
                app.apply_zoom()
                settle(app)
                app.canvas_zoom = mid
                app._zoom_anchor = (0, 0, 0, 0)
                app.zoom_preview_update(0, 0, 0, 0, mid)
                shapes = stand_in_sizes(app)
                app.apply_zoom()
                settle(app)
                check(
                    f"{layer} {start}->{mid} in the middle of a zoom: {shapes} / {real_sizes(app)}", close(shapes, real_sizes(app), 8, 0.1)
                )

        # the shapes stay while the boxes are rebuilt, then go
        app.settings["lod_mode"] = "names"
        app.canvas_zoom = 1.0
        app.apply_zoom()
        settle(app)
        app.canvas_zoom = 0.4
        app._zoom_anchor = (0, 0, 0, 0)
        app.zoom_preview_update(0, 0, 0, 0, 0.4)
        seen = []
        real_rerender = app.rerender_canvas_layer
        app.rerender_canvas_layer = lambda: (seen.append(len(app.workspace_canvas.find_withtag("zprev"))), real_rerender())[1]
        app.apply_zoom()
        check(f"the stand-ins are still there when the rebuild starts ({seen})", seen and seen[0] > 0)

        # a new wheel step while the shapes ease out cancels the hand-over
        app.rerender_canvas_layer = real_rerender
        app.settings["lod_mode"] = "details"
        app.canvas_zoom = 1.0
        app.apply_zoom()
        settle(app)
        app.canvas_zoom = 0.8
        app._zoom_anchor = (0, 0, 0, 0)
        app.zoom_preview_update(0, 0, 0, 0, 0.8)
        app._settle_zoom()
        app._cancel_zoom_job()
        run_for(app, 150)
        check("cancelling during the ease leaves the shapes up", app._zprev is not None)
        app.apply_zoom()
        settle(app)
        check("and the real boxes can still take over", app._zprev is None and not app.workspace_canvas.find_withtag("zprev"))
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
