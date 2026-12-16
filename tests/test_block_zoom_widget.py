# Blockliner: tests/test_block_zoom_widget.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Scripted UI test (run under Xvfb): Ctrl+wheel zooms the Blocks layer, the plain wheel scrolls,
and a setting swaps them."""

import os
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import block_zoom
from ui import BlocklinerUI
from ui_widgets import BlockWidget

FAILURES = []
CTRL = 0x4


def check(label, cond):
    print(f"[{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def settle(app, seconds=0.25):
    """Run the event loop for a moment (a zoom redraws 60 ms after the last wheel step)."""
    end = time.time() + seconds
    while time.time() < end:
        app.update_idletasks()
        app.update()
        time.sleep(0.01)


def first_block_height(app):
    for c in app.workspace_frame.winfo_children():
        if isinstance(c, BlockWidget):
            return c.winfo_reqheight()
    return None


def wheel(app, up, state=0):
    app._on_mousewheel(SimpleNamespace(num=4 if up else 5, delta=0, state=state), app.workspace_canvas)
    settle(app)


def main():
    app = BlocklinerUI(initial_lang="python", languages_path="languages")
    app.geometry("1400x900")
    try:
        settle(app)
        app.goto_layer("blocks")
        del app.project_blocks[:]
        app.project_blocks.extend(("comment", {"text": str(i)}) for i in range(40))
        app.refresh_workspace()
        settle(app)
        h0 = first_block_height(app)
        check("starts at 100%", getattr(app, "block_scale", 1.0) == 1.0)

        wheel(app, up=False, state=0)
        check("the plain wheel scrolls and does not zoom", getattr(app, "block_scale", 1.0) == 1.0 and app.workspace_canvas.yview()[0] > 0)

        app.workspace_canvas.yview_moveto(0.2)
        before = app.workspace_canvas.yview()[0]
        wheel(app, up=True, state=CTRL)
        check("Ctrl+wheel up zooms in", app.block_scale > 1.0)
        check("the blocks were drawn bigger", first_block_height(app) > h0)
        check("the scroll position is kept", abs(app.workspace_canvas.yview()[0] - before) < 0.05)
        for _ in range(20):
            wheel(app, up=True, state=CTRL)
        check("zoom stops at the largest step", app.block_scale == block_zoom.STEPS[-1])
        for _ in range(40):
            wheel(app, up=False, state=CTRL)
        check("zoom out stops at the smallest step", app.block_scale == block_zoom.STEPS[0] and first_block_height(app) < h0)

        c = app.workspace_canvas  # a panned Nodes layer leaves a scroll area above the blocks
        c.configure(scrollregion=(-300, -900, 900, 900))
        wheel(app, up=True, state=0)
        check("the Blocks layer has nothing to scroll to above its first block", float(str(c.cget("scrollregion")).split()[1]) == 0.0)

        app.settings["block_zoom_wheel"] = "wheel"
        app.block_scale = 1.0
        app.refresh_workspace()
        settle(app)
        wheel(app, up=True, state=0)
        check("swapped: the plain wheel zooms", app.block_scale > 1.0)
        # the zoomed blocks are redrawn a moment after the last wheel step; on a slow machine that can come later
        # than the fixed pause above, and scrolling a canvas that is not tall yet does nothing - so wait for it
        end = time.time() + 5
        while time.time() < end and app.workspace_canvas.yview() == (0.0, 1.0):
            settle(app, 0.1)
        app.workspace_canvas.yview_moveto(0.0)  # start from the top: a canvas already at its end cannot scroll
        settle(app, 0.1)
        top = app.workspace_canvas.yview()[0]
        wheel(app, up=False, state=CTRL)
        check("swapped: Ctrl+wheel scrolls", app.block_scale > 1.0 and app.workspace_canvas.yview()[0] > top)
    finally:
        app.destroy()
    print("ALL OK" if not FAILURES else f"FAILURES: {FAILURES}")
    sys.exit(1 if FAILURES else 0)


if __name__ == "__main__":
    main()
