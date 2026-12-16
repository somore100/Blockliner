# Blockliner: ui_blockhover.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Blocks layer: what follows the pointer, and keeping the blocks as wide as the panel.

The block under the pointer shows its buttons, and a "+" sits on the gap above or below it (whichever half the pointer
is in) that opens the block search and inserts right there. Both are placed over the layout, never packed into it, so
nothing moves under a resting pointer."""

import tkinter as tk
from ui_common import DARK_ACCENT
from ui_widgets import BlockWidget, EventRowWidget

GAP = 4  # half the space between two blocks (their pady)
REACH = 14  # how far from the "+" the pointer may be, in a gap, before it goes away
MIN_WIDTH = 260


class BlockHoverMixin:
    def install_block_hover(self):
        self._hover_block = None
        self._hover_job = None
        self._insert_button = None
        self._insert_target = None
        self.bind_all("<Motion>", self._pointer_moved, add="+")
        self.workspace_canvas.bind("<Configure>", self._fit_workspace_width, add="+")

    def _fit_workspace_width(self, _event=None):
        """The block list is exactly as wide as what is visible (a fixed width cut the right-hand buttons off)."""
        c = self.workspace_canvas
        width = max(c.winfo_width() - 2 * int(c.cget("highlightthickness")), MIN_WIDTH)
        if width != self.workspace_frame_width:
            self.workspace_frame_width = width
            c.itemconfigure(self.workspace_frame_window_id, width=width)

    def _pointer_moved(self, event=None):
        if getattr(event, "state", 0) and isinstance(event.state, int) and event.state & 0x100:
            self.hide_insert_button()  # dragging with button 1: the drop line is the feedback
            return
        self.schedule_block_hover()

    def schedule_block_hover(self):
        if getattr(self, "_hover_job", None) is None and getattr(self, "view_mode", None) == "node":
            self._hover_job = self.after(15, self._run_block_hover)

    def _run_block_hover(self):
        self._hover_job = None
        try:
            self.update_block_hover(*self.winfo_pointerxy())
        except tk.TclError:
            pass

    def update_block_hover(self, x_root, y_root):
        """Show the buttons and the "+" that belong to screen position (x_root, y_root)."""
        try:
            under = self.winfo_containing(x_root, y_root)
        except (tk.TclError, KeyError):
            under = None
        plus = self._insert_button
        if plus is not None and plus.winfo_exists():
            if under is plus:
                return
            if under is plus.master and abs(y_root - (plus.winfo_rooty() + plus.winfo_height() // 2)) <= REACH:
                return  # in the gap, on the way to it
        block = under
        while block is not None and not isinstance(block, BlockWidget):
            block = getattr(block, "master", None)
        if self.view_mode != "node":
            block = None
        self._set_hover_block(block)
        if block is None or isinstance(block, EventRowWidget):
            self.hide_insert_button()
        else:
            self._show_insert_button(block, y_root)

    def _set_hover_block(self, block):
        old = self._hover_block
        self._hover_block = block
        for widget in (old, block):
            if widget is not None and widget.winfo_exists():
                widget.sync_tools()

    def is_block_hovered(self, widget):
        return widget is getattr(self, "_hover_block", None)

    def _show_insert_button(self, block, y_root):
        before = y_root < block.winfo_rooty() + block.winfo_height() / 2
        parent = block.master
        plus = self._insert_button
        if plus is None or not plus.winfo_exists() or plus.master is not parent:
            self.hide_insert_button()
            plus = tk.Label(parent, text="+", bg=DARK_ACCENT, fg="#ffffff", font=("Segoe UI", 11, "bold"), width=2, cursor="hand2")
            plus.bind("<ButtonRelease-1>", lambda _e: self.insert_here())
            self._insert_button = plus
        y = block.winfo_y() - GAP if before else block.winfo_y() + block.winfo_height() + GAP
        plus.place(x=block.winfo_x() + block.winfo_width() // 2, y=max(y, 9), anchor="center", height=18)
        plus.lift()
        self._insert_target = (block.container_list, block.index if before else block.index + 1)

    def hide_insert_button(self):
        plus, self._insert_button = getattr(self, "_insert_button", None), None
        self._insert_target = None
        if plus is not None:
            try:
                plus.destroy()
            except tk.TclError:
                pass

    def insert_here(self):
        """The "+" was clicked: search for a block and put it in that gap."""
        if self._insert_target is None:
            return None
        block_list, at = self._insert_target
        self.hide_insert_button()
        if self.frozen_block():
            return None
        return self.open_block_chooser_dialog(None if block_list is self.project_blocks else block_list, insert_at=at)
