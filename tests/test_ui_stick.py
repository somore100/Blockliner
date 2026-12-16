# Blockliner: tests/test_ui_stick.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Placed widgets follow a window resize as their stick settings say; at the drawn size nothing moves; reading the
code back gives the same design. Scripted UI test (run under Xvfb)."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ui_designer_model as dm
import ui_gen
import ui_import_reader
import ui_pack
from ui_tree import UITree

FAILURES = []


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def geometry(ui, name):
    w = getattr(ui, name)
    return w.winfo_x(), w.winfo_y(), w.winfo_width(), w.winfo_height()


def main():
    pack = ui_pack.load_pack(os.path.join("ui_packs", "python", "tkinter"))[0]
    tree = UITree.new(pack.id, is_container=pack.is_container, props=pack.defaults("window"))

    def add(wtype, parent=None, **layout):
        wid = dm.add_widget(tree, pack, wtype, parent)
        tree.find(wid)["layout"].update(layout)
        return tree.find(wid)["name"], wid

    corner, _ = add("button", x=290, y=250, width=100, height=30, stick_x="right", stick_y="bottom")
    mid, _ = add("button", x=150, y=100, width=100, height=30, stick_x="center", stick_y="middle")
    bar, bar_id = add("frame", x=10, y=10, width=380, height=50, stick_x="stretch")
    inside, _ = add("button", bar_id, x=300, y=10, width=70, height=30, stick_x="right")
    source = ui_gen.render(ui_gen.generate(tree, pack), include_run=False)
    scope = {}
    exec(source, scope)
    ui = scope["ui"]
    ui.root.update()
    before = [geometry(ui, n) for n in (corner, mid, bar, inside)]
    drawn = [(290, 250, 100, 30), (150, 100, 100, 30), (10, 10, 380, 50), (300, 10, 70, 30)]
    check(f"at the drawn size everything is where it was drawn {before}", before == drawn)
    ui.root.geometry("600x500")
    ui.root.update()
    after = [geometry(ui, n) for n in (corner, mid, bar, inside)]
    check(f"bigger window: corner, centre, stretch and nested follow {after}",
          after == [(490, 450, 100, 30), (250, 200, 100, 30), (10, 10, 580, 50), (500, 10, 70, 30)])  # fmt: skip
    ui.root.destroy()

    back = ui_import_reader.read(source, pack).tree
    want = {n["name"]: n["layout"] for n in tree.walk() if n is not tree.root}
    got = {n["name"]: n["layout"] for n in back.walk() if n is not back.root}
    check(f"reading the code gives the same design {got}", got == want)
    again = ui_gen.render(ui_gen.generate(back, pack), include_run=False)
    check(
        "and the same place() lines",
        [ln for ln in again.splitlines() if ".place(" in ln] == [ln for ln in source.splitlines() if ".place(" in ln],
    )
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


main()
