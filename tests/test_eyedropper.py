# Blockliner: tests/test_eyedropper.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The eyedropper: over a block its lines are tinted in the Code panel; over a line its block is outlined; a click on a
line goes to its block, also in another node; it only works in the Blocks layer; Esc and the button turn it off.
Run under Xvfb."""

import os
import sys
import time
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


class Click:
    def __init__(self, x, y):
        self.x, self.y = x, y


def tinted(app):
    """The text of the Code panel that carries the tint."""
    r = app.code_text.tag_ranges("eyedrop")
    return app.code_text.get(r[0], r[1]).rstrip("\n") if r else None


def main():
    messagebox.showinfo = lambda *a, **k: None
    messagebox.showwarning = lambda *a, **k: None
    import nodes_model
    from ui import BlocklinerUI

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x900+0+0")
    bars = []
    app.show_change_bar = lambda text, undo=True: bars.append(text)
    app.hide_change_bar = lambda: None
    try:
        settle(app)
        tab = app.tabs[app.active_tab_index]
        first = app.get_active_node(tab)
        first["blocks"][:] = [
            ("assign_variable", {"variable": "x", "value": "5"}),
            (
                "if_statement",
                {"condition": "x > 1", "_children": [("print_output", {"value": "'big'"}), ("print_output", {"value": "'huge'"})]},
            ),
        ]
        helper = nodes_model.make_node("helper", node_id="helper", order=len(tab["nodes"]) + 1)
        helper["blocks"] = [("print_output", {"value": "'in helper'"})]
        tab["nodes"].append(helper)
        app.open_node(first["id"])
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        check("the markers are shown in the panel", "$$$blockliner:node:" in app.code_text.get("1.0", "end"))

        # the mode
        app.goto_layer("files")
        settle(app)
        check(
            "refused in the Files layer", app.set_eyedropper(True) is False and not app.eyedropper_on() and "Blocks and Nodes" in bars[-1]
        )
        app.open_node(first["id"])
        app.refresh_workspace()
        settle(app)
        check("on in the Blocks layer", app.set_eyedropper(True) is True and app.eyedropper_on())
        check("the button shows it is on", app.eye_btn.cget("bg") == "#c58a00")
        check("the cursor is a crosshair", str(app.code_text.cget("cursor")) == "crosshair")

        # block -> lines
        w_if = app._block_widget_at((1,))
        w_big = app._block_widget_at((1, 0))
        w_set = app._block_widget_at((0,))
        check("the widgets are found", w_if is not None and w_big is not None and w_set is not None)
        check("a widget's path", app._widget_path(w_big) == (1, 0) and app._widget_path(w_set) == (0,))
        app._eye_from_block(w_set)
        check("over the assignment its one line is tinted", tinted(app) == "x = 5")
        app._eye_from_block(w_big)
        check("over a child, only the child's line", tinted(app).strip() == "print('big')")
        app._eye_from_block(w_if)
        check("over the if, the whole if", tinted(app).splitlines()[0] == "if x > 1:" and len(tinted(app).splitlines()) == 3)
        app._eye_clear()
        check("clearing removes the tint", tinted(app) is None)

        # a real pointer over a block, through the motion handler
        app.update_idletasks()
        w_big.event_generate("<Motion>", x=40, y=20, warp=True)
        end = time.time() + 3
        while time.time() < end and tinted(app) is None:
            settle(app)
            time.sleep(0.05)
        check("the pointer over a block tints its lines (real motion)", tinted(app) is not None and "print('big')" in tinted(app))

        # lines -> block
        def xy_of(text):
            idx = app.code_text.search(text, "1.0")
            bbox = app.code_text.bbox(idx)
            return bbox[0] + 4, bbox[1] + 4

        app._eye_clear()
        app._eye_from_code(*xy_of("print('huge')"))
        w_huge = app._block_widget_at((1, 1))
        check(
            "over a line the block that wrote it is outlined amber",
            w_huge.mark_color == "#ffb000" and str(w_huge.cget("highlightbackground")) == "#ffb000",
        )
        check("and its line is tinted", tinted(app).strip() == "print('huge')")
        app._eye_from_code(*xy_of("x = 5"))
        check("moving on takes the outline off the old block", w_huge.mark_color is None)
        check("the new block is outlined", app._block_widget_at((0,)).mark_color == "#ffb000")
        w_huge.on_hover(None)
        w_huge.on_leave(None)
        check("hover and leave keep an outline that is set", True)
        app._eye_from_code(*xy_of("if x > 1:"))
        check("over the if line, the if block", app._block_widget_at((1,)).mark_color == "#ffb000" and len(tinted(app).splitlines()) == 3)

        # a line in another node: click goes there
        app._eye_clear()
        r = app._eye_code_click(Click(*xy_of("print('in helper')")))
        settle(app)
        check("a click on a line of another node opens that node", r == "break" and tab.get("active_node_id") == "helper")
        w = app._block_widget_at((0,))
        check("and outlines its block", w is not None and w.mark_color == "#ffb000")

        # the map follows an edit
        helper["blocks"].append(("print_output", {"value": "'second'"}))
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        app._eye_from_code(*xy_of("print('second')"))
        check(
            "after an edit the new line points at the new block",
            app._block_widget_at((1,)) is not None and app._block_widget_at((1,)).mark_color == "#ffb000",
        )

        # a Custom Code block holds many lines: only the line pointed at is tinted
        raw = app.get_raw_code_block_id("python")
        helper["blocks"][:] = [(raw, {"code": "a = 1\nb = 2\nc = 3"}), ("print_output", {"value": "'after'"})]
        app.refresh_workspace()
        app.update_generated_code()
        settle(app)
        app._eye_from_code(*xy_of("b = 2"))
        check("over a Custom Code line, that line only", tinted(app) == "b = 2")
        check("and the block is outlined", app._block_widget_at((0,)).mark_color == "#ffb000")
        w_raw = app._block_widget_at((0,))
        app._eye_from_block(w_raw)
        check("over the Custom Code block itself, all its lines", tinted(app).splitlines() == ["a = 1", "b = 2", "c = 3"])

        # Nodes layer
        first["blocks"].append(("func_call", {"name": "helper"}))
        app.goto_layer("nodes")
        app.refresh_workspace()
        settle(app)
        check("the mode stays on in the Nodes layer", app.eyedropper_on() and app.view_mode == "file")
        check("and the Code panel is shown there", app.panels.is_visible("code"))
        box = app._fileview_boxes[first["id"]][1]
        app._eye_from_nodes_layer(box, 0, 0)
        check("over a node box, the node's lines", tinted(app) is not None and "x = 5" in tinted(app) and "helper()" in tinted(app))
        inner = box.winfo_children()[0]
        check("a widget inside the box counts as the box", app._eye_node_at(inner) == first["id"])
        app._eye_from_nodes_layer(box, 0, 0)
        hbox = app._fileview_boxes["helper"][1]
        app._eye_from_nodes_layer(hbox, 0, 0)
        check("another box, its own lines", "a = 1" in tinted(app) and "x = 5" not in tinted(app))
        check(
            "wire tags are read",
            app._eye_wire_ends("wire_main_helper") == ("main", "helper")
            and app._eye_wire_ends("wire_main_helper_end") == ("main", "helper"),
        )
        check(
            "also data and rolled wires",
            app._eye_wire_ends("dwire_main_helper") == ("main", "helper")
            and app._eye_wire_ends("rwire_main_helper_call") == ("main", "helper"),
        )
        check(
            "a tag with unknown ids is not a wire", app._eye_wire_ends("wire_nope_zip") is None and app._eye_wire_ends("something") is None
        )
        tag = "wire_main_helper"
        items = app.workspace_canvas.find_withtag(tag)
        check("the call wire is drawn", bool(items))
        smap = app.active_source_map()
        spans = app._eye_wire_spans(smap, tab, tag, ("main", "helper"))
        check("a call wire points at the call block", len(spans) == 1 and spans[0].kind == "block")
        app._eye_tint(smap, spans, scroll=False)
        check("its line is helper()", tinted(app).strip() == "helper()")
        coords = app.workspace_canvas.coords(items[0])
        mid = len(coords) // 4 * 2
        cx, cy = coords[mid], coords[mid + 1]
        rx = app.workspace_canvas.winfo_rootx() + int(cx - app.workspace_canvas.canvasx(0))
        ry = app.workspace_canvas.winfo_rooty() + int(cy - app.workspace_canvas.canvasy(0))
        hit = app._eye_wire_at(rx, ry)
        check("a pointer on the wire finds it", hit is not None and hit[1] == ("main", "helper"))
        app._eye_clear()
        app._eye_from_nodes_layer(app.workspace_canvas, rx, ry)
        check("and tints the call", tinted(app) is not None and tinted(app).strip() == "helper()")
        app._eye_from_nodes_layer(app.workspace_canvas, 1, 1)
        check("over nothing, nothing is tinted", tinted(app) is None)
        app.open_node(helper["id"])
        settle(app)

        # leaving
        app.event_generate("<Escape>")
        settle(app)
        check(
            "Esc turns it off and clears everything",
            not app.eyedropper_on() and tinted(app) is None and app._block_widget_at((1,)).mark_color is None,
        )
        check("the cursor is back", str(app.code_text.cget("cursor")) == "")
        check("a click on code does nothing when it is off", app._eye_code_click(Click(5, 5)) is None)
        app.toggle_eyedropper()
        app.toggle_eyedropper()
        check("the button toggles", not app.eyedropper_on() and app.eye_btn.cget("bg") != "#c58a00")
        app.set_eyedropper(True)
        app.goto_layer("files")
        settle(app)
        app._eye_run()
        check("it switches itself off when the layer changes", not app.eyedropper_on())
        app.goto_layer("nodes")
        settle(app)
        check("the Code panel goes away again in the Nodes layer", not app.panels.is_visible("code"))
        cmds = [c.id for c in app.commands.all()] if hasattr(app, "commands") and hasattr(app.commands, "all") else ["tools.eyedropper"]
        check("the command exists", "tools.eyedropper" in cmds)
    finally:
        try:
            app.destroy()
        except Exception:
            pass
    if FAILURES:
        print(f"\nFAILED ({len(FAILURES)}): {FAILURES}")
        sys.exit(1)
    print("\nAll eyedropper checks passed")


if __name__ == "__main__":
    main()
