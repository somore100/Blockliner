# Blockliner: tests/test_node_identity.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blocks layer: the open node's run order and id are shown, the order opens the dialog, the id copies. Run under Xvfb."""

import os, sys
from tkinter import simpledialog

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ui import BlocklinerUI, make_node

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(5):
        app.update_idletasks()
        app.update()


def click(app, widget):
    widget.event_generate("<Button-1>", x=3, y=3, rootx=widget.winfo_rootx() + 3, rooty=widget.winfo_rooty() + 3)
    settle(app)


def menu_labels(menu):
    return [str(menu.entrycget(i, "label")) for i in range(menu.index("end") + 1) if menu.type(i) != "separator"]


def main():
    app = BlocklinerUI()
    app.geometry("1300x720+0+0")
    settle(app)
    tab = app.tabs[app.active_tab_index]
    main_node = tab["nodes"][0]
    helper = make_node("helper", node_id="abc12345")
    tab["nodes"].append(helper)
    app.open_node("abc12345")
    settle(app)
    check("the id is shown", app.node_id_label.cget("text") == "id abc12345" and app.node_id_label.winfo_ismapped())
    check("the run order is shown", app.node_order_label.cget("text") == f"run order \u25b6{helper['order']}")
    right = app.crumb_bar.winfo_rootx() + app.crumb_bar.winfo_width()
    check("both are inside the trail", app.node_id_label.winfo_rootx() + app.node_id_label.winfo_width() <= right)

    asked = []
    simpledialog.askstring = lambda *a, **k: (asked.append(k.get("initialvalue")), "7")[1]
    click(app, app.node_order_label)
    check("clicking the order asks and applies it", asked and helper["order"] == 7)
    check("the label follows", app.node_order_label.cget("text") == "run order \u25b67")

    click(app, app.node_id_label)
    check("clicking the id copies it", app.clipboard_get() == "abc12345" and app.node_id_label.cget("text") == "id copied")

    main_node["locked"] = True  # as the entry point is in C, Java and the like
    app.open_node(main_node["id"])
    settle(app)
    check("a locked node shows a padlock", "\U0001f512" in app.node_order_label.cget("text"))
    before = len(asked)
    click(app, app.node_order_label)
    check("and clicking it does nothing", len(asked) == before)

    helper["frozen"] = True
    menu = app.build_node_menu("abc12345")
    label = "Copy id (abc12345)"
    check("the node menu has Copy id", label in menu_labels(menu))
    app.clipboard_clear()
    menu.invoke(label)
    check("it works on a frozen node too", app.clipboard_get() == "abc12345")

    app.goto_layer("nodes")
    settle(app)
    check("not shown outside the Blocks layer", app.node_id_label is None)
    app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
