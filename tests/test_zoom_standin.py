# Blockliner: tests/test_zoom_standin.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The flat stand-ins shown while the wheel is turning have the size of the real boxes that replace them, also across
the "zoomed out" limit where a box becomes just its title strip, and they stay until the new boxes are drawn.
Scripted UI test (run under Xvfb)."""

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


def stand_in_sizes(app):
    c = app.workspace_canvas
    return sorted((round(b[2] - b[0]), round(b[3] - b[1])) for b in (c.bbox(i) for i in c.find_withtag("zprev")) if False) or sorted(
        (round(c.coords(e["frame"])[2] - c.coords(e["frame"])[0]), round(c.coords(e["frame"])[3] - c.coords(e["frame"])[1]))
        for e in app._zprev["entries"]
    )


def real_sizes(app):
    return sorted((b.winfo_width(), b.winfo_height()) for _w, b in app._fileview_boxes.values())


def close(a, b, tol=0.12):
    return len(a) == len(b) and all(abs(x - y) <= max(6, tol * max(x, y)) for pa, pb in zip(a, b) for x, y in zip(pa, pb))


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["zoom_feel"] = "classic"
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
        app.switch_to_file_view()
        settle(app)

        for start, end, what in (
            (1.0, 0.4, "full to compact"),
            (0.4, 0.4, "compact to compact"),
            (0.4, 1.0, "compact to full"),
            (1.0, 0.8, "full to full"),
        ):
            app.canvas_zoom = start
            app.apply_zoom()
            settle(app)
            app.canvas_zoom = end
            app._zoom_anchor = (0, 0, 0, 0)
            app.zoom_preview_update(0, 0, 0, 0, end)
            settle(app)
            shapes = stand_in_sizes(app)
            app.apply_zoom()
            settle(app)
            real = real_sizes(app)
            check(f"{what}: the stand-ins match the real boxes ({shapes} / {real})", close(shapes, real))
            check(f"{what}: no stand-in is left", not app.workspace_canvas.find_withtag("zprev"))

        # the shapes stay while the boxes are rebuilt, then go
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
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
