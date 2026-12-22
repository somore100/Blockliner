# Blockliner: tests/test_node_look.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""A node's own colour and note: cleaned, saved in the project file and in the code's metadata, drawn on the box, set from
the right-click menu, one undo step each; and the box shows its variables and a readable id. Scripted UI test."""

import json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import nodes_model as nm
import portable
import project_file
from nodes_model import find_node_by_id, make_node

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def walk(w):
    yield w
    for c in w.winfo_children():
        yield from walk(c)


def main():
    # ---- pure
    check(
        "a colour must be #rrggbb", nm.clean_color("#AABBCC") == "#aabbcc" and nm.clean_color("red") is None and nm.clean_color(5) is None
    )
    check(
        "a note is trimmed and cut",
        nm.clean_description("  a \n b  ") == "a b" and len(nm.clean_description("x" * 999)) == nm.DESCRIPTION_MAX,
    )
    check("an empty note is none", nm.clean_description("   ") is None and nm.clean_description(None) is None)
    check("text is readable on dark and light", nm.readable_on("#101010") == "#ffffff" and nm.readable_on("#f0f0a0") == "#000000")
    some = make_node(
        "f",
        blocks=[
            ("assign_variable", {"variable": "a", "value": "1"}),
            ("if_statement", {"cond": "a", "_children": [("assign_variable", {"variable": "b, c", "value": "2"})]}),
        ],
    )
    check("variables are found, nested too", nm.variables_set_in(some) == (["a", "b", "c"], 0))
    check("and counted past the limit", nm.variables_set_in(some, 2) == (["a", "b"], 1))

    # ---- saved
    n = make_node("styled", node_id="s1", blocks=[])
    n["color"], n["description"] = "#336699", "does the thing"
    plain = make_node("plain", node_id="p1", blocks=[])
    data = json.loads(project_file.dumps("python", [n, plain], "s1"))
    _lang, back, _active, _notes = project_file.parse_project_data(data, ["python"])
    check("colour and note survive a project file", back[0].get("color") == "#336699" and back[0].get("description") == "does the thing")
    check("a node without them has neither", "color" not in back[1] and "description" not in back[1])
    data["nodes"][0]["color"] = "javascript:alert(1)"
    _l, bad, _a, _n = project_file.parse_project_data(data, ["python"])
    check("a damaged colour is dropped", "color" not in bad[0])
    meta = portable.build_metadata([n, plain], "python", "s1")
    check(
        "colour and note go into the code's metadata",
        meta["nodes"]["s1"].get("color") == "#336699" and "p1" in meta["nodes"] and "color" not in meta["nodes"]["p1"],
    )

    # ---- on screen
    from ui import BlocklinerUI

    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x800")
    try:
        for _ in range(3):
            app.update()
        tab = app.tabs[0]
        node = make_node(
            "main",
            node_id="main",
            blocks=[("assign_variable", {"variable": "total", "value": "1"}), ("assign_variable", {"variable": "name", "value": "'x'"})],
        )
        node["canvas_x"], node["canvas_y"] = 40, 40
        tab["nodes"], tab["active_node_id"], tab["file_view_path"] = [node], "main", []
        app.project_blocks = node["blocks"]
        app.switch_to_file_view()
        for _ in range(3):
            app.update()

        def box():
            return app._fileview_boxes["main"][1]

        def header_bg():
            return [w for w in box().winfo_children() if w.winfo_class() == "Frame"][0].cget("bg")

        labels = lambda: [str(w.cget("text")) for w in walk(box()) if w.winfo_class() == "Label"]
        check(f"the box lists the variables ({[t for t in labels() if 'variables' in t]})", "variables: total, name" in labels())
        ident = [w for w in walk(box()) if w.winfo_class() == "Label" and str(w.cget("text")) == "id main"][0]
        check("the id is easy to read", ident.cget("fg") != "#7a7a7a" and int(app._zoom_fonts[(8,)].cget("size")) >= 8)
        ident.event_generate("<Button-1>")
        app.update()
        check("clicking the id copies it", app.clipboard_get() == "main")

        before = header_bg()
        check("a colour is applied", app.set_node_color("main", "#aa3355") and header_bg() == "#aa3355" and before != "#aa3355")
        check("the same colour again does nothing", app.set_node_color("main", "#aa3355") is False)
        check("a bad colour is refused", app.set_node_color("main", "red") is False and node["color"] == "#aa3355")
        app.undo_project()
        app.update()
        check("one undo takes it back", "color" not in find_node_by_id(app.tabs[0]["nodes"], "main"))
        app.set_node_color("main", "#aa3355")
        app.set_node_color("main", None)
        check("the default colour comes back", "color" not in find_node_by_id(app.tabs[0]["nodes"], "main") and header_bg() == before)

        app.set_node_description("main", "adds things up")
        check("the note is shown on the box", "adds things up" in labels())
        app.set_node_description("main", "")
        check("an empty note removes it", "adds things up" not in labels())

        menu = app.build_node_menu("main")
        entries = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]
        check(
            f"the right-click menu has Color and Description ({entries[:8]})", "Color\u2026" in entries and "Description\u2026" in entries
        )
        check("Default color only shows once there is one", "Default color" not in entries)
        app.set_node_color("main", "#112233")
        menu = app.build_node_menu("main")
        check(
            "and then it does",
            "Default color" in [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"],
        )
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
