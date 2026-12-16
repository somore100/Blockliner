# Blockliner: tests/test_code_cache.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Generated code is reused while nothing changed and made again after any edit; references are worked out again only
after an edit. Run under Xvfb."""

import os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import portable

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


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
        first["blocks"][:] = [("print_output", {"value": "'one'"})]
        helper = nodes_model.make_node("helper", order=len(tab["nodes"]) + 1)
        helper["blocks"] = [("print_output", {"value": "'in helper'"})]
        tab["nodes"].append(helper)
        app.goto_layer("nodes")
        app.refresh_workspace()
        app.update()
        panel = lambda: portable.strip_portable(app.code_text.get("1.0", "end-1c"))  # noqa: E731
        check("the code shows both nodes", "'one'" in panel() and "'in helper'" in panel())

        calls = {"n": 0}
        real = app._generate_code_for_tab

        def counted(*a, **k):
            calls["n"] += 1
            return real(*a, **k)

        app._generate_code_for_tab = counted
        app.refresh_workspace()
        check("a redraw with nothing changed makes no code", calls["n"] == 0)

        first["blocks"][0][1]["value"] = "'changed in place'"
        app.refresh_workspace()
        check("a parameter changed in place is seen", "'changed in place'" in panel() and calls["n"] == 1)

        first["blocks"].append(("assign_variable", {"variable": "x", "value": "5"}))
        app.refresh_workspace()
        check("an added block is seen", "x = 5" in panel())

        helper["order"], first["order"] = 0, 5
        app.refresh_workspace()
        check("a new run order is seen", panel().index("'in helper'") < panel().index("'changed in place'"))

        app.blocks_changed()
        n = calls["n"]
        app.refresh_workspace()
        check("new blocks (pack or custom blocks reloaded) make the code again", calls["n"] == n + 1)
        n = calls["n"]
        app.load_and_merge_custom_blocks()
        app.refresh_workspace()
        check("reloading custom blocks counts as new blocks", calls["n"] == n + 1)

        with app._language_scope("javascript"):
            app.generate_code_for_tab(tab, "python")  # the wrong pack is loaded: never kept
        n = calls["n"]
        app.refresh_workspace()
        check("code made while another language's blocks were loaded is not reused", "print(" in panel())

        app.code_text.insert("1.0", "# typed by hand\n")
        app.update_generated_code()
        check("a hand edit in the panel is replaced by the code from the blocks", "typed by hand" not in panel())

        first["blocks"].append(("func_call", {"name": "helper"}))
        app.refresh_workspace()
        check("a call adds a reference", helper["id"] in first.get("references", []))
        stamp = app._refs_stamp
        app.refresh_workspace()
        check("a redraw keeps the references and skips the work", app._refs_stamp == stamp and helper["id"] in first["references"])
        first["blocks"].pop()
        app.refresh_workspace()
        check("removing the call removes the reference", helper["id"] not in first.get("references", []))
        helper["name"] = "renamed"
        first["blocks"].append(("func_call", {"name": "renamed"}))
        app.refresh_workspace()
        check("a rename is seen too", helper["id"] in first.get("references", []))

        for lang in ("markdown", "html"):  # their comment token is a pair: ["<!--", "-->"]
            app.new_tab() if hasattr(app, "new_tab") else None
            app.lang_var.set(lang)
            app.on_language_pick()
            app.update()
            t = app.tabs[app.active_tab_index]
            app.get_active_node(t)["blocks"][:] = [("raw_code", {"code": f"hello {lang}"})]
            app.settings["show_markers"] = True
            app.refresh_workspace()
            app.refresh_workspace()
            shown = app.code_text.get("1.0", "end-1c")
            check(
                f"{lang}: a redraw with markers works with a two-part comment token",
                f"hello {lang}" in shown and "<!-- $$$blockliner" in shown,
            )
    finally:
        app.destroy()


main()
print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
sys.exit(1 if FAILURES else 0)
