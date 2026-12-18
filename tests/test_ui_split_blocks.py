# Blockliner: tests/test_ui_split_blocks.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Taking over a designer window's code (</> Code...) gives real, editable blocks that write the same code, and
"Back to designer" reads them back, edits included. Scripted UI test (run under Xvfb)."""

import os
import sys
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


def lines(code):
    return [ln.rstrip() for ln in code.splitlines() if ln.strip()]


def main():
    asked = []
    messagebox.askyesno = lambda *a, **k: asked.append(a[1]) or True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.geometry("1400x850")
    try:
        settle(app)
        node = app.create_starter_node("ui", (80, 80))
        app.open_node(node["id"])
        settle(app)
        ed = app.designer_editor
        for kind in ("label", "button"):
            ed._dz_add_type(kind)
            settle(app)
            if ed._dz_inline:
                ed._dz_inline["entry"].event_generate("<Return>")
                settle(app)
        before = app.generate_code_for_node(node, "python")
        check("one code block while the designer owns it", len(node["blocks"]) == 1)

        ed._dz_detach()
        settle(app)
        ids = [b[0] for b in node["blocks"]]
        check(f"code view: real blocks ({ids})", len(ids) > 3 and "func_def" in ids and "raw_code" not in ids)
        check("they write exactly the same code", lines(app.generate_code_for_node(node, "python")) == lines(before))
        check("the block list on screen is the node's", app.project_blocks is node["blocks"])

        app.reattach_ui_node()
        settle(app)
        check("Back to designer takes it", not node.get("ui_detached") and len(node["blocks"]) == 1)
        check("it was read back, not replaced", "read back" in asked[-1])
        check("with the same widgets", lines(app.generate_code_for_node(node, "python")) == lines(before))

        # an edit made in the blocks comes back into the design
        ed = app.designer_editor
        ed._dz_detach()
        settle(app)
        func = next(b for b in node["blocks"] if b[0] == "func_def")
        children = func[1]["_children"]
        title = next(i for i, c in enumerate(children) if "My app" in str(c[1]))
        key = next(k for k, v in children[title][1].items() if "My app" in str(v))
        children[title][1][key] = children[title][1][key].replace("My app", "Edited")
        app.reattach_ui_node()
        settle(app)
        check("the edited code is read back too", "read back" in asked[-1])
        check("the edited title is in the design", node["ui"]["root"]["props"].get("title") == "Edited")

        # a window left as one code block can be split by the button
        ed = app.designer_editor
        raw = app.get_raw_code_block_id("python")
        node["ui_detached"] = True
        param = app.get_raw_code_param_name(raw)
        node["blocks"][:] = [(raw, {param: app.generate_code_for_node(node, "python").rstrip()})]
        app.refresh_workspace()
        settle(app)
        texts = [w.cget("text") for w in app.node_nav_frame.winfo_children() if w.winfo_class() == "Button"]
        check(f"the button is offered ({texts})", "Split into blocks" in texts)
        app.split_ui_node_into_blocks()
        settle(app)
        check("and splits it", len(node["blocks"]) > 3)

        node["blocks"][:] = [(raw, {param: "x = (\n"})]
        app.split_ui_node_into_blocks()
        check("code it can't write back unchanged stays as it is", len(node["blocks"]) == 1 and node["blocks"][0][0] == raw)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
