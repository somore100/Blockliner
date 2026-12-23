# Blockliner: tests/test_zoom_standin_flash.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The stand-ins shown while the wheel is turning are never on screen before they are placed (a lone title at the canvas
origin, seen when the zoom started with the boxes drawn small, in the all-details look), and the boxes' sizes at zoom 1
are measured once, not at every zoom. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from nodes_model import find_node_by_id, make_node, normalize_orders
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def visible_items(app):
    """(kind, coords) of every stand-in item that would be painted right now."""
    c = app.workspace_canvas
    seen = []
    for i in c.find_withtag("zprev"):
        if c.itemcget(i, "state") != "hidden":
            seen.append((c.type(i), [round(v, 1) for v in c.coords(i)]))
    return seen


def at_origin(items):
    """Items still where they were created: a 1 px rectangle, or text at (0, 0)."""
    return [it for it in items if it[1][:2] == [0, 0] and (it[0] == "text" or it[1][2:] == [1, 1])]


def real_rect(app, key):
    boxes = app._filesview_boxes if app.view_mode == "files" else app._fileview_boxes
    win, box = boxes[key]
    x, y = app.workspace_canvas.coords(win)
    return [round(x), round(y), round(x + box.winfo_width()), round(y + box.winfo_height())]


def run_layer(app, layer):
    app.goto_layer(layer)
    settle(app)
    app.canvas_zoom = 1.0
    app.apply_zoom()
    settle(app)
    flushes, measures = [], []
    orig_idle, orig_resize = app.update_idletasks, app._resize_boxes_now
    app.update_idletasks = lambda: (flushes.append(visible_items(app)), orig_idle())[1]
    app._resize_boxes_now = lambda: (measures.append(1), orig_resize())[1]
    try:
        for z in (0.45, 0.4):  # drawn small: where the boxes are measured
            app.canvas_zoom = z
            app.apply_zoom()
            settle(app)
        flushes.clear()
        measures.clear()
        c = app.workspace_canvas
        keys = list((app._filesview_boxes if layer == "files" else app._fileview_boxes).keys())
        before = {k: real_rect(app, k) for k in keys}

        app._zoom_anchor = (0, 0, 0, 0)
        app.zoom_preview_update(0, 0, 0, 0, 0.45)
        check(f"{layer}: the first zoom step measures the boxes", len(measures) == 1)
        check(f"{layer}: the screen is redrawn while measuring", len(flushes) >= 1)
        check(f"{layer}: nothing is shown at the canvas origin then ({flushes})", all(not at_origin(f) for f in flushes))
        shown = flushes[0] if flushes else []
        check(
            f"{layer}: the stand-ins are on screen then, where the boxes were",
            len([s for s in shown if s[0] == "rectangle"]) >= 2 * len(keys),
        )
        frames = [s[1] for s in shown if s[0] == "rectangle"]
        check(
            f"{layer}: at the boxes' own place and size {sorted(before.values())[:2]}",
            all(any(all(abs(a - b) <= 1.5 for a, b in zip(f, r)) for f in frames) for r in before.values()),
        )
        check(f"{layer}: placed for the new zoom afterwards", not at_origin(visible_items(app)))
        app.apply_zoom()
        settle(app)

        # a second zoom, boxes untouched: sizes are known
        measures.clear()
        app._zoom_anchor = (0, 0, 0, 0)
        app.zoom_preview_update(0, 0, 0, 0, 0.5)
        check(f"{layer}: the next zoom does not measure again", not measures)
        app.apply_zoom()
        settle(app)

        # boxes rebuilt: new widgets, measured again
        app.rerender_canvas_layer()
        settle(app)
        measures.clear()
        app._zoom_anchor = (0, 0, 0, 0)
        app.zoom_preview_update(0, 0, 0, 0, 0.45)
        check(f"{layer}: rebuilt boxes are measured again", len(measures) == 1)
        app.apply_zoom()
        settle(app)

        if layer == "nodes":  # a node given another size
            tab = app.tabs[app.active_tab_index]
            n = find_node_by_id(tab["nodes"], keys[0])
            n["canvas_w"] = 360
            app.apply_zoom()
            settle(app)
            measures.clear()
            app._zoom_anchor = (0, 0, 0, 0)
            app.zoom_preview_update(0, 0, 0, 0, 0.5)
            check("nodes: a resized node is measured again", len(measures) == 1)
            app.apply_zoom()
            settle(app)
    finally:
        app.update_idletasks, app._resize_boxes_now = orig_idle, orig_resize
        del app.update_idletasks, app._resize_boxes_now


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.settings["zoom_feel"] = "classic"
    app.settings["lod_auto"] = False
    app.settings["lod_mode"] = "details"  # boxes stay full when small: the case in the video
    app.save_app_settings = lambda: None
    app.geometry("1400x800")
    try:
        settle(app)
        tab = app.tabs[0]
        nodes = [make_node(f"n{i}", node_id=f"n{i}", blocks=[("print_output", {"value": "'hi'"})]) for i in range(3)]
        for i, n in enumerate(nodes):
            n["canvas_x"], n["canvas_y"] = 20 + i * 300, 40
        tab["nodes"], tab["active_node_id"], tab["file_view_path"] = nodes, "n0", []
        app.project_blocks = find_node_by_id(nodes, "n0")["blocks"]
        normalize_orders(nodes)
        app.switch_to_file_view()
        settle(app)
        for layer in ("files", "nodes"):
            run_layer(app, layer)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
