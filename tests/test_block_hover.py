# Blockliner: tests/test_block_hover.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blocks layer: the list is as wide as the panel, buttons show only on the hovered or selected block, and the "+" in
a gap searches the blocks and inserts right there (workspace and container bodies). Run under Xvfb."""

import os, sys, time, tkinter as tk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ui import BlocklinerUI
from ui_widgets import BlockWidget, PaletteBlockItem

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(5):
        app.update_idletasks()
        app.update()


def walk(w):
    for c in w.winfo_children():
        yield c
        yield from walk(c)


def tops(app):
    found = [w for w in app.workspace_frame.winfo_children() if isinstance(w, BlockWidget)]
    return sorted(found, key=lambda w: w.winfo_y())


def over(app, widget, fraction):
    app.update_block_hover(widget.winfo_rootx() + 30, widget.winfo_rooty() + int(widget.winfo_height() * fraction))
    settle(app)


def shown(widget):
    return bool(widget.tools.winfo_manager())


def save_dialog(app):
    """Press the parameter dialog's Save button (the newest Toplevel)."""
    dialog = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel) and w.title().startswith("Add ")][-1]
    [b for b in walk(dialog) if b.winfo_class() == "TButton" and str(b.cget("text")) == "Save & Add"][0].invoke()
    settle(app)


def main():
    app = BlocklinerUI()
    app.geometry("1300x720+0+0")
    settle(app)
    tab = app.tabs[app.active_tab_index]
    node = tab["nodes"][0]
    code = "a = 1\nif a:\n    b = 2\n    c = 3\nd = 4\n"
    with app._language_scope("python"):
        node["blocks"] = app.import_code_to_blocks(code)[0]
    app.open_node(node["id"])
    settle(app)

    visible = app.workspace_canvas.winfo_width()
    check("the block list fits the visible width", app.workspace_frame.winfo_width() <= visible)
    first, cond, last = tops(app)
    check("no block reaches past the panel", all(w.winfo_x() + w.winfo_width() <= visible for w in tops(app)))
    app.geometry("1700x720+0+0")
    settle(app)
    check("it follows the panel when the window grows", app.workspace_frame.winfo_width() > visible)

    first, cond, last = tops(app)
    check("buttons are hidden until a block is hovered", not any(shown(w) for w in tops(app)))
    app.event_generate("<Motion>", warp=True, x=first.winfo_rootx() - app.winfo_rootx() + 40, y=first.winfo_rooty() - app.winfo_rooty() + 8)
    end = time.time() + 5
    while time.time() < end and not shown(first):
        settle(app)
        time.sleep(0.02)
    check("a real pointer move is enough", shown(first))
    over(app, first, 0.2)
    check("the hovered block shows its buttons", shown(first) and not shown(last))
    buttons = [b for b in walk(first.tools) if isinstance(b, tk.Button)]
    right = max(b.winfo_rootx() + b.winfo_width() for b in buttons)
    check(
        "all four are inside the panel",
        len(buttons) == 4 and right <= app.workspace_canvas.winfo_rootx() + app.workspace_canvas.winfo_width(),
    )

    plus = app._insert_button
    check("upper half: the + is on the gap above", plus is not None and app._insert_target[1] == 0)
    over(app, first, 0.8)
    plus = app._insert_button
    check("lower half: the + is on the gap below", app._insert_target[1] == 1 and plus.winfo_y() > first.winfo_y())
    app.update_block_hover(plus.winfo_rootx() + 3, plus.winfo_rooty() + 3)
    check("moving onto the + keeps it", app._insert_button is plus)

    dialog = app.insert_here()
    settle(app)
    check("the + opens a search box", dialog is not None and dialog.listbox.size() > 20)
    dialog.term.set("print")
    check("typing narrows it with the best match first", "Print" in dialog.listbox.get(0))
    before = [b[0] for b in node["blocks"]]
    dialog.choose()
    settle(app)
    save_dialog(app)
    after = [b[0] for b in node["blocks"]]
    check("the block lands in that gap", after == before[:1] + ["print_output"] + before[1:])

    # a container's body
    cond = [w for w in tops(app) if w.is_container][0]
    inner = sorted([w for w in walk(cond) if isinstance(w, BlockWidget)], key=lambda w: w.winfo_rooty())
    over(app, inner[1], 0.2)
    check("a nested block gets its own buttons, not its parent", shown(inner[1]) and not shown(cond))
    check("its + targets the body", app._insert_target[0] is inner[1].container_list and app._insert_target[1] == 1)
    body = inner[1].container_list
    dialog = app.insert_here()
    dialog.term.set("print")
    dialog.choose()
    settle(app)
    save_dialog(app)
    check("inserted between the two body blocks", [b[0] for b in body][1] == "print_output" and len(body) == 3)

    first = tops(app)[0]
    over(app, first, 0.2)
    check("the floating + is not a rigid-scroll stop", app._insert_button.winfo_y() not in app._snap_targets(app.workspace_canvas))
    app.hide_insert_button()
    first = tops(app)[0]
    app.select_block(first.index, first.container_list)
    settle(app)
    app._set_hover_block(None)
    check("a selected block keeps its buttons", shown(first))

    dialog = app.open_block_chooser_dialog(body)
    dialog.term.set("zzzzqqqq")
    check("no match: Enter does nothing", dialog.listbox.size() == 0 and dialog.choose() == "break" and dialog.winfo_exists())
    dialog.destroy()

    desc = [w for w in walk(app.palette_frame) if isinstance(w, PaletteBlockItem) and hasattr(w, "desc_label")]
    check("wrapped palette descriptions are left aligned", desc and str(desc[0].desc_label.cget("justify")) == "left")

    app.view_mode = "file"
    app.refresh_workspace()
    settle(app)
    app.update_block_hover(app.workspace_canvas.winfo_rootx() + 50, app.workspace_canvas.winfo_rooty() + 50)
    check("no + outside the Blocks layer", app._insert_button is None)

    app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
