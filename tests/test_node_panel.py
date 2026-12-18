# Blockliner: tests/test_node_panel.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The node panel of the Nodes layer: shown there only, click and drag add nodes, search, closing it is remembered,
a saved template appears. Scripted UI test (run under Xvfb)."""

import os
import sys
import tempfile
import time
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, n=12):
    for _ in range(n):
        app.update()
        time.sleep(0.02)


def main():
    messagebox.askyesno = lambda *a, **k: True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.ask_template_variables = lambda t: {v["name"]: v["default"] for v in t["variables"]}
    mine = tempfile.mkdtemp()
    shipped = app.node_template_roots()[0]
    app.node_template_roots = lambda: [shipped, mine]
    app.node_template_save_root = lambda: mine
    app.geometry("1400x850")
    try:
        settle(app)
        check("not on the Blocks layer", not app.panels.is_visible("nodes"))
        app.view_mode = "file"
        app.refresh_workspace()
        settle(app)
        check("shown on the Nodes layer, the block palette is not", app.panels.is_visible("nodes") and not app.panels.is_visible("palette"))
        check("its edge strip is there", bool(app.palette_strip.winfo_manager()))
        entries = app.node_panel_entries()
        groups = {g for g, _l, _a in entries}
        check(f"starters, windows and templates are listed {sorted(groups)}", {"New", "UI windows", "Prebuilt nodes"} <= groups)

        def rows():
            tree = app.node_tree
            return {tree.item(i, "text"): i for g in tree.get_children() for i in tree.get_children(g)}

        def nodes():
            return app.get_current_node_list(app.tabs[app.active_tab_index])

        def press(item, x_root, y_root):
            x, y, w, h = app.node_tree.bbox(item)
            tx, ty = app.node_tree.winfo_rootx() + x + 20, app.node_tree.winfo_rooty() + y + h // 2
            app.node_tree.event_generate("<ButtonPress-1>", x=x + 20, y=y + h // 2, rootx=tx, rooty=ty)
            app.update()
            if x_root is not None:
                app.node_tree.event_generate("<B1-Motion>", rootx=x_root, rooty=y_root, x=200, y=200)
                app.update()
            app.node_tree.event_generate("<ButtonRelease-1>", rootx=x_root or tx, rooty=y_root or ty, x=200, y=200)
            settle(app)

        before = len(nodes())
        press(rows()["Empty function"], None, None)
        check("a click adds one", len(nodes()) == before + 1)

        c = app.workspace_canvas
        px, py = 420, 330
        press(rows()["Empty function"], c.winfo_rootx() + px, c.winfo_rooty() + py)
        z = app.canvas_zoom
        node = nodes()[-1]
        check(
            "a drag puts it where it was let go",
            len(nodes()) == before + 2 and abs(node["canvas_x"] - c.canvasx(px) / z) < 3 and abs(node["canvas_y"] - c.canvasy(py) / z) < 3,
        )
        press(rows()["Empty function"], app.winfo_rootx() + 2, app.winfo_rooty() + 2)
        check("let go outside the canvas adds nothing", len(nodes()) == before + 2)

        app.node_search_var.set("class")
        settle(app)
        check(f"search filters ({sorted(rows())})", "Class" in rows() and "Empty function" not in rows())
        app.node_search_var.set("")
        settle(app)

        app.save_node_as_template(nodes()[0]["id"], name="My helper")
        app.sync_node_panel()
        settle(app)
        check("a saved node shows under your nodes", "My helper" in rows())
        press(rows()["My helper"], None, None)
        check("and can be added", len(nodes()) == before + 3)

        app.toggle_palette()
        settle(app)
        check("the strip closes it", not app.panels.is_visible("nodes"))
        app.view_mode = "node"
        app.refresh_workspace()
        settle(app)
        check("the block palette is back on Blocks", app.panels.is_visible("palette") and not app.panels.is_visible("nodes"))
        app.view_mode = "file"
        app.refresh_workspace()
        settle(app)
        check("closed stays closed", not app.panels.is_visible("nodes") and app.settings["node_panel_open"] is False)
        app.toggle_palette()
        settle(app)
        check("and opens again", app.panels.is_visible("nodes"))
        app.file_view_code_mode = True
        app.refresh_workspace()
        settle(app)
        check("not over the code view", not app.panels.is_visible("nodes"))
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
