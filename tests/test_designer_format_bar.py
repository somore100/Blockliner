# Blockliner: tests/test_designer_format_bar.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The designer's formatting bar: font, size, bold / italic / underline / strike, colours and reset for the selected
widget, each one undoable. Scripted UI test (run under Xvfb)."""

import os, sys
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ui_paper
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app):
    for _ in range(4):
        app.update_idletasks()
        app.update()


def labels(bar):
    return {w.cget("text"): w for w in bar.winfo_children() if w.winfo_class() == "Label"}


def click(widget):
    widget.event_generate("<Button-1>")


def main():
    check("restyle: size", ui_paper.restyle("Arial 12", size=20) == "Arial 20")
    check("restyle: step and floor", ui_paper.restyle("Arial 5", step=-3) == "Arial 4")
    check("restyle: style on then off", ui_paper.restyle(ui_paper.restyle(None, toggle="bold"), toggle="bold") == "Helvetica 9")
    check("restyle: keeps the rest", ui_paper.restyle("{Segoe UI} 12 italic", toggle="bold") == "{Segoe UI} 12 bold italic")

    messagebox.askyesno = lambda *a, **k: True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.geometry("1400x900")
    try:
        settle(app)
        node = app.create_starter_node("ui", (80, 80))
        app.open_node(node["id"])
        settle(app)
        ed = app.designer_editor
        check("nothing selected: a hint", any("Select" in t for t in labels(ed._dz_fmt)))
        ed._dz_add_type("label")
        settle(app)
        ed._dz_inline["entry"].event_generate("<Return>")
        settle(app)
        wid = ed.state["sel"]

        def font():
            return ed._dz_tree_now().find(wid)["props"].get("font")

        bar = labels(ed._dz_fmt)
        colours = [w for h in ed._dz_fmt.winfo_children() for w in h.winfo_children() if w.winfo_class() == "Label"]
        check("a label shows the bar", "B" in bar and "I" in bar and {"A", "\u25a7"} <= {w.cget("text") for w in colours})
        click(bar["B"])
        settle(app)
        check(f"Bold ({font()})", "bold" in str(font()))
        check("and the button shows it", labels(ed._dz_fmt)["B"].cget("bg") != labels(ed._dz_fmt)["I"].cget("bg"))
        click(labels(ed._dz_fmt)["+"])
        settle(app)
        check(f"+ makes it one point bigger ({font()})", ui_paper.parse_font(font())[1] == 10)
        click(labels(ed._dz_fmt)["U"])
        settle(app)
        check("Underline joins", "underline" in str(font()) and "bold" in str(font()))
        ed._dz_undo()
        settle(app)
        check("Undo takes back the last change", "underline" not in str(font()) and "bold" in str(font()))
        click(labels(ed._dz_fmt)["reset"])
        settle(app)
        check("reset goes back to the default font", font() is None)
        click(labels(ed._dz_fmt)["B"])  # a set font, so that reset is there too
        settle(app)
        for size in ("1400x900", "1100x800", "1060x800", "1400x900"):
            app.geometry(size)
            settle(app)
            fmt = ed._dz_fmt
            cut = [
                w.winfo_class()
                for w in fmt.winfo_children()
                if not w.winfo_ismapped() or w.winfo_x() + w.winfo_width() > fmt.winfo_width() or w.winfo_y() > fmt.winfo_height()
            ]
            check(f"{size}: every control fits in the bar ({fmt.winfo_width()}x{fmt.winfo_height()}) {cut}", not cut)
        ed._dz()["sel"] = ed._dz_tree_now().root["id"]
        ed._dz_update(code=False)
        settle(app)
        check("a widget without text shows the hint", any("no text" in t for t in labels(ed._dz_fmt)))
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
