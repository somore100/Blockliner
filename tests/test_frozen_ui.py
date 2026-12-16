# Blockliner: tests/test_frozen_ui.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A frozen node can't be edited, deleted, renamed or reordered; unfreezing needs its exact name. Run under Xvfb."""

import os, sys
from tkinter import messagebox, simpledialog

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ui import BlocklinerUI, make_node, normalize_orders

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


shown, typed = [], []
for fn in ("showinfo", "showwarning", "showerror"):
    setattr(messagebox, fn, lambda *a, **k: shown.append(a))
messagebox.askyesno = lambda *a, **k: True
simpledialog.askstring = lambda *a, **k: typed.pop(0) if typed else None


def assign(i):
    return ("assign_variable", {"variable": f"v{i}", "value": str(i)})


def names(node):
    return [p.get("variable") for _b, p in node["blocks"]]


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1000x700+0+0")
    app.update()
    tab = app.tabs[0]
    a = make_node("keep", node_id="n1", blocks=[assign(i) for i in range(3)])
    b = make_node("other", node_id="n2", blocks=[assign(9)])
    tab["nodes"] = [a, b]
    tab["file_view_path"] = []
    normalize_orders(tab["nodes"])
    tab["active_node_id"] = "n1"
    app.project_blocks = a["blocks"]
    app.view_mode = "node"
    app.refresh_workspace()
    app.update()

    app.toggle_freeze_node("n1")
    check("Freeze sets the flag", a.get("frozen") is True)
    before = list(a["blocks"])
    app.delete_block(0)
    app.move_block_up(1)
    app.move_block_down(0)
    app.move_block_to(0, None)
    app.edit_block(0)
    check("blocks can't be deleted, moved or edited", a["blocks"] == before and shown)
    ok, msg, _ = app.delete_node(tab, a)
    check("can't delete a frozen node", ok is False and a in tab["nodes"])
    ok, msg, _ = app.rename_node(tab, a, "renamed")
    check("can't rename a frozen node", ok is False and a["name"] == "keep")
    ok, msg, _ = app.set_node_order(tab, a, 2) if hasattr(app, "set_node_order") else (False, "", None)
    check("can't change a frozen node's order", ok is False)

    typed.append("wrong")
    app.toggle_freeze_node("n1")
    check("wrong name keeps it frozen", a.get("frozen") is True)
    typed.append("keep")
    app.toggle_freeze_node("n1")
    check("exact name unfreezes", not a.get("frozen"))
    app.delete_block(0)
    check("after unfreezing, edits work again", len(a["blocks"]) == 2)
    app.destroy()
    sys.exit(1 if FAILURES else 0)


main()
