# Blockliner: tests/test_structure_help.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Pure + window check of the "How is a project built?" explainer."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import structure_help as SH

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def pure():
    check("three levels, big to small: file, node, block", [l["key"] for l in SH.LEVELS] == ["file", "node", "block"])
    check("each level points at its own layer", [l["layer"] for l in SH.LEVELS] == ["files", "nodes", "blocks"])
    out = []
    code = SH.example_code()
    env = {"input": lambda _p="": "20", "print": lambda *a: out.append(" ".join(map(str, a)))}
    exec(compile(code, "<example>", "exec"), env)
    check("the example is a real program that runs", out == ["allow entry", "bye"])
    rows = SH.code_rows()
    check(
        "every node has a start and an end marker row",
        all(sum(1 for n, t in rows if n == name and "$$$" in t) == 2 for name, _ in SH.EXAMPLE),
    )
    check("the rows contain every line of the program", [t for _n, t in rows if "$$$" not in t] == code.rstrip("\n").split("\n"))


def window():
    try:
        from ui import BlocklinerUI
    except ImportError:
        return
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x900+0+0")
    try:
        for _ in range(4):
            app.update()
        check("the layer bar no longer carries a How it fits button", not hasattr(app, "structure_btn"))
        app.show_structure_help()
        win = app.__dict__.get("_structure_win")
        for _ in range(4):
            app.update()
        check("the Help command opens the window", win is not None and win.winfo_exists())
        texts = []

        def walk(w):
            for c in w.winfo_children():
                try:
                    texts.append(c.cget("text"))
                except Exception:
                    pass
                walk(c)

        walk(win)
        joined = "\n".join(texts)
        check("it shows a file, nodes and blocks", "entry.py" in joined and "check_age" in joined and 'print("allow entry")' in joined)
        check("opening it again reuses the window", app.show_structure_help() is win)
        goto = [b for b in [c for c in _buttons(win)] if "Nodes layer" in b.cget("text")]
        check("a Show me button exists per level", len([b for b in _buttons(win) if b.cget("text").startswith("Show me")]) == 3)
        goto[0].invoke()
        for _ in range(4):
            app.update()
        check("Show me goes to that layer and closes the window", app.view_mode == "file" and not win.winfo_exists())
        check("Help lists it and the palette can find it", app.command_registry.get("help.structure") is not None)
        # Settings > Help has the same window, and leaving it does not close Settings
        import tkinter as tk

        app.settings_dialog()
        app.update()
        dlg = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)][-1]
        pages = [b for b in _buttons(dlg) if b.cget("text") == "Help"]
        check("Settings has a Help page", len(pages) == 1)
        pages[0].invoke()
        app.update()
        names = [b.cget("text") for b in _buttons(dlg)]
        check(
            "it offers the explainer, the tour and About",
            "How is a project built?" in names and "About Blockliner" in names and any("tour" in n for n in names),
        )
        app.after(
            300,
            lambda: [w.destroy() for w in app.winfo_children() if isinstance(w, tk.Toplevel) and w.title() == "How is a project built?"],
        )
        [b for b in _buttons(dlg) if b.cget("text") == "How is a project built?"][0].invoke()
        app.update()
        check("the explainer opened over Settings and Settings is still there", dlg.winfo_exists())
        dlg.destroy()
    finally:
        app.destroy()


def _buttons(w):
    out = []
    for c in w.winfo_children():
        if c.winfo_class() == "Button":
            out.append(c)
        out.extend(_buttons(c))
    return out


if __name__ == "__main__":
    pure()
    window()
    print("ALL OK" if not FAILURES else f"{len(FAILURES)} FAILED")
    sys.exit(1 if FAILURES else 0)
