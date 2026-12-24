# Blockliner: tests/test_source_map_ui.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The source map of a real tab: every span holds exactly the text its node or block wrote, in the clean view and in
the Code panel (with node markers). Run under Xvfb."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def lines_of(text, span):
    return text.split("\n")[span.start - 1 : span.end]


def main():
    try:
        from tkinter import messagebox
        from ui import BlocklinerUI
        import nodes_model
    except ImportError:
        return
    messagebox.showinfo = messagebox.showwarning = messagebox.showerror = lambda *a, **k: "ok"
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.save_app_settings = lambda: None
    try:
        app.update()
        tab = app.tabs[app.active_tab_index]
        first = app.get_active_node(tab)
        first["blocks"][:] = [
            ("assign_variable", {"variable": "x", "value": "5"}),
            (
                "if_statement",
                {
                    "condition": "x > 1",
                    "_children": [
                        ("print_output", {"value": "'big'"}),
                        ("if_statement", {"condition": "x > 4", "_children": [("print_output", {"value": "'huge'"})]}),
                    ],
                },
            ),
            ("print_output", {"value": "'done'"}),
        ]
        helper = nodes_model.make_node("helper", node_id="helper", order=len(tab["nodes"]) + 1)
        helper["blocks"] = [("print_output", {"value": "'in helper'"}), ("assign_variable", {"variable": "y", "value": "2"})]
        tab["nodes"].append(helper)
        app.goto_layer("nodes")
        app.refresh_workspace()
        app.update()

        lang = tab["language"]
        clean = app.generate_code_for_tab(tab, lang)
        m = app.source_map_for_tab(tab, lang)
        check("the map is made and matches the code", m.ok and m.total == len(clean.rstrip("\n").split("\n")))

        n1, n2 = m.node_span(first["id"]), m.node_span(helper["id"])
        check("both nodes have a span", n1 is not None and n2 is not None)
        check("node 1 holds exactly its code", "\n".join(lines_of(clean, n1)).startswith("x = 5") and "'done'" in lines_of(clean, n1)[-1])
        check("node 2 holds its code", lines_of(clean, n2) == ["print('in helper')", "y = 2"])
        check("the nodes follow each other", n2.start == n1.end + 1)

        b = m.block_span
        check("block 0 is the assignment", lines_of(clean, b(first["id"], (0,))) == ["x = 5"])
        check(
            "block 1 is the whole if, with its children",
            lines_of(clean, b(first["id"], (1,)))[0].startswith("if x > 1") and len(lines_of(clean, b(first["id"], (1,)))) == 4,
        )
        check("child (1, 0) is the first print", lines_of(clean, b(first["id"], (1, 0)))[0].strip() == "print('big')")
        check("child (1, 1) is the inner if, 2 lines", len(lines_of(clean, b(first["id"], (1, 1)))) == 2)
        deep = b(first["id"], (1, 1, 0))
        check("a child of a child is found", deep is not None and lines_of(clean, deep)[0].strip() == "print('huge')")
        check("the last block is after the if", lines_of(clean, b(first["id"], (2,)))[0] == "print('done')")
        check("innermost at the deep line is that child", m.innermost(deep.start).path == (1, 1, 0))

        # the Code panel shows markers: shown_line / clean_line follow it
        panel = app.code_text.get("1.0", "end-1c")
        if "$$$blockliner:node:" in panel:
            shown = panel.split("\n")
            ok = all(shown[m.shown_line(n) - 1] == clean.split("\n")[n - 1] for n in range(1, m.total + 1))
            check("every clean line sits where shown_line says in the panel", ok)
            marker_rows = [i + 1 for i, ln in enumerate(shown) if "$$$blockliner:node:" in ln]
            check("marker lines have no clean line", all(m.clean_line(r) is None for r in marker_rows) and len(marker_rows) >= 4)
        else:
            check("(markers are off in this run: panel view skipped)", True)

        # reused while nothing changed, new after an edit
        check("the map is reused", app.source_map_for_tab(tab, lang) is m)
        first["blocks"].append(("print_output", {"value": "'more'"}))
        m2 = app.source_map_for_tab(tab, lang)
        check("an edit makes a new map with the new block", m2 is not m and m2.block_span(first["id"], (3,)) is not None)
        check("active_source_map is the active tab's", app.active_source_map().total == m2.total)

        # a skipped node is written as comments: still mapped, line for line
        helper["skipped"] = True
        m3 = app.source_map_for_tab(tab, lang)
        code3 = app.generate_code_for_tab(tab, lang)
        n3 = m3.node_span(helper["id"])
        check("a skipped node keeps its lines (as comments)", n3 is not None and all("#" in ln for ln in lines_of(code3, n3)))

        # an imported class: methods are indented in the file, the map still holds each method's own lines
        import portable

        src = "import os\n\nclass Dog:\n    legs = 4\n\n    def __init__(self, name):\n        self.name = name\n        print(name)\n\n    def bark(self):\n        for i in range(2):\n            print('woof', i)\n\n\ndef helper():\n    return Dog('a')\n"
        app.load_portable_text(portable.wrap_with_classes(portable.split_top_level(src), "#", "python"), "Dog")
        app.update()
        tab2 = app.tabs[app.active_tab_index]
        code2 = app.generate_code_for_tab(tab2, "python")
        m4 = app.source_map_for_tab(tab2, "python")
        check("the class tab maps (ok)", m4.ok and len(m4.spans) > 3)
        texts = code2.split("\n")
        nodes_spans = [s for s in m4.spans if s.kind == "node"]
        check(
            "node spans follow each other with no gap or overlap", all(b.start == a.end + 1 for a, b in zip(nodes_spans, nodes_spans[1:]))
        )
        check(
            "every node's lines hold its own name or code",
            any("def bark" in ln for s in nodes_spans for ln in texts[s.start - 1 : s.end])
            and any("def __init__" in ln for s in nodes_spans for ln in texts[s.start - 1 : s.end]),
        )
        ok_nest = True
        for s in m4.spans:
            if s.kind == "block" and len(s.path) > 1:
                parent = m4.block_span(s.node_id, s.path[:-1])
                ok_nest = ok_nest and parent is not None and parent.start <= s.start and s.end <= parent.end
            if s.kind == "block":
                node = m4.node_span(s.node_id)
                ok_nest = ok_nest and node.start <= s.start and s.end <= node.end
        check("every block sits inside its parent block and node", ok_nest)
        loop = next((s for s in m4.spans if s.kind == "block" and "for i in range" in texts[s.start - 1]), None)
        check("the loop in the method is found as a block", loop is not None and loop.end - loop.start == 1)
    finally:
        try:
            app.destroy()
        except Exception:
            pass
    if FAILURES:
        print(f"\nFAILED ({len(FAILURES)}): {FAILURES}")
        sys.exit(1)
    print("\nAll source-map UI checks passed")


if __name__ == "__main__":
    main()
