# Blockliner: tests/test_designer_colorful.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Colorful designer: the widget list has a coloured bar per group, the settings panel coloured headings; Plain look
keeps both dark; zoomed-out text shrinks with its box. Scripted UI test (run under Xvfb)."""

import os, sys, time
from tkinter import messagebox

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import block_look
import block_order
from ui import BlocklinerUI

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, n=15):
    for _ in range(n):
        app.update()
        time.sleep(0.02)


def main():
    messagebox.askyesno = lambda *a, **k: True
    messagebox.showinfo = lambda *a, **k: None
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.ask_ui_pack = lambda packs: packs[0]
    app.geometry("1500x850")
    try:
        settle(app)
        rank = block_order.rank_of("languages")
        check("print comes before assign_variable before input_value", rank["print_output"] < rank["assign_variable"] < rank["input_value"])
        basic = [app.blocks_by_category["Basic"][i] for i in range(3)]
        names = [b["display_name"] for b in basic]
        check(f"the Basic category starts simple ({names})", names[0] == "Print")
        check("every language still loads blocks in order", all(app.blocks_by_category.values()))

        block_look.configure("colorful")
        node = app.create_starter_node("ui", (80, 80))
        app.open_node(node["id"])
        settle(app)
        ed = app.designer_editor
        pal = ed._dz_pal
        tags = [pal.item(c, "tags") for c in pal.get_children("")]
        check(f"every group has its own bar ({tags[:2]})", all(t and t[0].endswith("h") for t in tags))
        bar = pal.tag_configure(tags[0][0], "background")
        check("the bar is coloured", bar and str(bar).startswith("#"))
        child = pal.get_children(pal.get_children("")[0])[0]
        check("rows under it are tinted", pal.item(child, "tags")[0] + "h" == tags[0][0])
        ed._dz_add_type("label")
        settle(app)
        colours = {w.cget("bg") for w in ed._dz_props_frame.winfo_children() if w.winfo_class() == "Frame"}
        check("the settings panel has coloured bars", any(str(c).startswith("#") and c != "#252526" for c in colours) or len(colours) > 1)

        block_look.configure("plain")
        ed._dz_update()
        settle(app)
        bars = [
            w
            for w in ed._dz_props_frame.winfo_children()
            if w.winfo_class() == "Frame" and w.winfo_children() and w.winfo_children()[0].winfo_class() == "Label"
        ]
        check(
            "Plain: no coloured heading bars",
            not [
                w
                for w in bars
                if w.cget("bg") != ed._dz_props_frame.cget("bg") and w.winfo_children()[0].cget("text") in ("Layout", "Events")
            ],
        )
        block_look.configure("colorful")

        clipped = ed._dz_clip("A very long caption that cannot fit", ed._dz_font("Segoe UI", 9, 1.0), 60)
        check(f"text is cut to its box ({clipped!r})", 0 < len(clipped) < 20)
        check("short text is left alone", ed._dz_clip("Hi", ed._dz_font("Segoe UI", 9, 1.0), 200) == "Hi")
        small, big = ed._dz_font("Segoe UI", 10, 0.5), ed._dz_font("Segoe UI", 10, 2.0)
        check(f"text follows the zoom ({small[1]}, {big[1]})", small[1] < 0 and big[1] < small[1] and abs(big[1]) >= 3.5 * abs(small[1]))
    finally:
        block_look.configure("colorful")
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
