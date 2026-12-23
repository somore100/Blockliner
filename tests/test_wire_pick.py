# Blockliner: tests/test_wire_pick.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Wires on the Nodes layer: drag a wire's end (or an input dot of the node it ends at) off to remove the call, onto another
node to move it; a click on that dot still opens its colour menu; connecting says what it did and can be undone; and an
open menu goes away when the view zooms or scrolls. Scripted UI test (run under Xvfb)."""

import os, sys
import tkinter as tk
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from nodes_model import find_node_by_id, make_node, normalize_orders
from ui import BlocklinerUI
import ui_wirepick

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def fn(name, params=""):
    return make_node(
        name, node_id=name, blocks=[("func_def", {"name": name, "params": params, "_children": [("print_output", {"value": "'x'"})]})]
    )


APP = []


def node_of(node_id):
    """The node now in the project (Undo puts in copies, so earlier references go stale)."""
    return find_node_by_id(APP[0].tabs[APP[0].active_tab_index]["nodes"], node_id)


def calls(node_id):
    return sorted(p.get("name") for b, p in node_of(node_id)["blocks"] if b == "func_call")


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    APP.append(app)
    app.settings["zoom_feel"] = "classic"
    app.save_app_settings = lambda: None
    app.geometry("1400x800")
    try:
        settle(app)
        tab = app.tabs[0]
        caller = make_node("caller", node_id="caller", blocks=[("func_call", {"name": "one", "args": ""})])
        one, two, plain = fn("one", "x"), fn("two", "y"), make_node("plain", node_id="plain", blocks=[("print_output", {"value": "1"})])
        group = make_node("group", node_id="group", kind="category", child_nodes=[])
        nodes = [caller, one, two, plain, group]
        for n, (x, y) in zip(nodes, [(20, 40), (400, 40), (400, 320), (20, 320), (760, 40)]):
            n["canvas_x"], n["canvas_y"] = x, y
        tab["nodes"], tab["active_node_id"], tab["file_view_path"] = nodes, "caller", []
        app.project_blocks = caller["blocks"]
        normalize_orders(nodes)
        app.switch_to_file_view()
        settle(app)
        c = app.workspace_canvas
        z = app.canvas_zoom

        def at(node_id, fx=0.5, fy=0.5):
            """A mouse event over a node's box (fx, fy = fractions of its size), or over empty canvas for node_id None."""
            if node_id is None:
                x, y = 1100.0, 600.0
            else:
                n = node_of(node_id)
                w = app._fileview_boxes[node_id][1]
                x, y = n["canvas_x"] * z + w.winfo_width() * fx, n["canvas_y"] * z + w.winfo_height() * fy
            return SimpleNamespace(x_root=c.winfo_rootx() + x - c.canvasx(0), y_root=c.winfo_rooty() + y - c.canvasy(0))

        def wire(s="caller", t="one"):
            return c.find_withtag(f"wire_{s}_{t}")

        def handle(s="caller", t="one"):
            return c.find_withtag(f"wire_{s}_{t}_end")

        def pick(release_on, motion_through=()):
            """Press on the wire end, drag over each point of motion_through, let go on release_on."""
            start = at("one", 0.0, 0.5)
            app.wire_pick_press(start, "caller", "one", click=lambda: app.select_wire("caller", "one"))
            for p in motion_through:
                app.wire_pick_motion(p)
            app.wire_pick_motion(release_on)
            seen = {
                "temp": c.find_withtag("wire_drag_temp"),
                "colour": c.itemcget(c.find_withtag("wire_drag_temp")[0], "fill") if c.find_withtag("wire_drag_temp") else None,
                "hidden": [c.itemcget(i, "state") for i in wire()],
            }
            app.wire_pick_release(release_on)
            return seen

        # ---- the wire and its handle
        check("a call wire from caller to one is drawn", len(wire()) >= 1)
        check(
            "its end is a handle with its own tag and bindings",
            len(handle()) == 1 and c.tag_bind("wire_caller_one_end", "<ButtonPress-1>"),
        )
        check("the handle is outside the box edge", c.coords(handle()[0])[0] < c.coords(app._fileview_boxes["one"][0])[0])
        check("the wire to pick up is found from the node it ends at", app.incoming_call_source("one") == "caller")
        check("no wire ends at the others", all(app.incoming_call_source(n) is None for n in ("caller", "two", "plain")))

        # ---- a click is a click
        start = at("one", 0.0, 0.5)
        app.wire_pick_press(start, "caller", "one", click=lambda: app.select_wire("caller", "one"))
        app.wire_pick_motion(SimpleNamespace(x_root=start.x_root + 2, y_root=start.y_root + 1))
        check("a press that hardly moves is not a drag", not c.find_withtag("wire_drag_temp"))
        app.wire_pick_release(start)
        check("so it only selects the wire", app._fileview_selected_wire == ("caller", "one") and calls("caller") == ["one"])
        app._fileview_selected_wire = None
        app.draw_wires()

        # ---- carried off into empty canvas: the call goes
        undo = app._undo_stack()
        seen = pick(at(None))
        check(
            "while carried: a dashed line follows, red over empty canvas", len(seen["temp"]) == 1 and seen["colour"] == ui_wirepick.DETACH
        )
        check("while carried: the picked wire is hidden", seen["hidden"] and all(s == "hidden" for s in seen["hidden"]))
        check("let go over empty canvas: the call is removed", calls("caller") == [])
        check("the wire is gone, the dashed line too", not wire() and not c.find_withtag("wire_drag_temp"))
        check("it is one Undo step with a name", undo.undo_label() == "Disconnect nodes")
        check("and a bar says what happened", app._change_bar is not None)
        app.undo_project()
        settle(app)
        check("Undo brings the call and the wire back", calls("caller") == ["one"] and len(wire()) >= 1)

        # ---- moved onto another node
        seen = pick(at("two"), motion_through=(at(None),))
        check("over another function node: orange", seen["colour"] == ui_wirepick.MOVE)
        check(
            "let go there: caller calls two instead of one", calls("caller") == ["two"] and len(wire("caller", "two")) >= 1 and not wire()
        )
        check("one Undo step: Move connection", undo.undo_label() == "Move connection")
        app.undo_project()
        settle(app)
        check("Undo puts it back on one", calls("caller") == ["one"])

        # ---- let go over the nodes it already joins, or over something that cannot take a call: nothing changes
        for label, target in (("its own source", "caller"), ("its own target", "one"), ("a category box", "group")):
            before = len(undo._undo)
            pick(at(target))
            check(f"let go over {label}: nothing changes", calls("caller") == ["one"] and len(undo._undo) == before)
            check(f"let go over {label}: the wire is shown again", wire() and all(c.itemcget(i, "state") != "hidden" for i in wire()))

        # ---- a call that sits inside another block's value cannot be taken out: says so, changes nothing
        caller["blocks"].append(
            ("assign_variable", {"variable": "r", "value": {"_nested_block": "func_call", "_nested_params": {"name": "two", "args": ""}}})
        )
        before = (len(undo._undo), list(caller["blocks"]))
        check("detaching a call held inside another block is refused", app.detach_wire("caller", "two") is False)
        check("... without changing anything or adding an Undo step", (len(undo._undo), caller["blocks"]) == before)
        caller["blocks"].pop()

        # ---- the input dot of the node the wire ends at
        app.refresh_workspace()
        settle(app)
        box = app._fileview_boxes["one"][1]
        dots = [ln.winfo_children()[0] for _n, ln in box._in_port_lines]
        check("node one shows an input dot", len(dots) == 1)
        check(
            "the dot reacts to press, motion and release",
            all(dots[0].bind(s) for s in ("<ButtonPress-1>", "<B1-Motion>", "<ButtonRelease-1>")),
        )
        app._dismiss_popup()
        app._port_dot_press(at("one", 0.1, 0.5), "one", "one", "in", "x")
        check("pressing it does not open the colour menu yet", getattr(app, "_active_popup", None) is None)
        check("it picks up the wire coming in", app._wire_pick and app._wire_pick["source"] == "caller")
        opened = []
        app.popup_menu = lambda m, x, y: opened.append(m)
        app.wire_pick_release(at("one", 0.1, 0.5))
        check("a click (no movement) opens the colour menu", len(opened) == 1 and calls("caller") == ["one"])
        app._port_dot_press(at("one", 0.1, 0.5), "one", "one", "in", "x")
        app.wire_pick_motion(at(None))
        app.wire_pick_release(at(None))
        check("a drag from the dot carries the wire off", calls("caller") == [] and len(opened) == 1)
        app.undo_project()
        settle(app)
        opened.clear()
        app._port_dot_press(at("two", 0.1, 0.5), "two", "two", "in", "y")
        check("an input dot with no wire ending there opens the menu at once", len(opened) == 1 and app._wire_pick is None)
        del app.popup_menu

        # ---- connecting from the black dot says what it did, and can be undone
        app.refresh_workspace()
        settle(app)
        app.hide_change_bar()
        before = len(undo._undo)
        app.add_wire_by_drag("plain", "two")
        check("connecting adds the call to the source", calls("plain") == ["two"])
        check(
            "it says so, with an Undo button",
            app._change_bar is not None and "now calls" in str(app._change_bar.winfo_children()[0].cget("text")),
        )
        check("as one Undo step", len(undo._undo) == before + 1 and undo.undo_label() == "Connect nodes")
        app.undo_project()
        settle(app)
        check("Undo takes the call out again", calls("plain") == [])
        app.hide_change_bar()
        before = len(undo._undo)
        app.add_wire_by_drag("plain", "two", notify=False)
        check("a node made for the wire (notify off) adds no step and no bar", len(undo._undo) == before and app._change_bar is None)
        node_of("plain")["blocks"][:] = [("print_output", {"value": "1"})]
        app.refresh_workspace()
        app.delete_wire("caller", "one")
        check("double-click remove is one Undo step too", calls("caller") == [] and undo.undo_label() == "Remove wire")
        app.undo_project()
        settle(app)

        # ---- an open menu does not stay behind when the view zooms or scrolls
        for label, action in (
            ("the wheel scrolls or zooms", lambda: app._on_mousewheel(SimpleNamespace(num=5, delta=0, state=0), c)),
            ("a zoom step", lambda: app.zoom_step(1, 50, 50)),
            ("a programmatic zoom", lambda: app.set_zoom(1.0)),
        ):
            app._active_popup = tk.Menu(app, tearoff=0)
            action()
            settle(app)
            check(f"an open menu is closed when {label}", app._active_popup is None)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
