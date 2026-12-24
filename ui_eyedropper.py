# Blockliner: ui_eyedropper.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The eyedropper: point at a block and see its lines in the Code panel; point at a line of code and see its block.

It is a mode (the target button in the Code panel, Tools > Eyedropper, Esc to leave). While it is on nothing is clicked
by accident: it follows the pointer only. Over a block, the lines that block wrote are tinted in the Code panel and
scrolled into view. Over a line of code, the block that wrote it is outlined in amber (and its lines tinted). A click on
a line of code goes to its block even when that block is in another node. It reads the source map (source_map.py) and
works in the Blocks layer, where the Code panel is."""

import tkinter as tk

from ui_widgets import BlockWidget

AMBER = "#ffb000"
TINT = "#4a3b00"
THROTTLE_MS = 30


class EyedropperMixin:
    def install_eyedropper(self):
        self._eye_on = False
        self._eye_job = None
        self._eye_marked = None  # the block widget outlined in amber
        self._eye_map = None
        self.bind_all("<Motion>", self._eye_motion, add="+")
        self.bind("<Escape>", lambda _e: self.set_eyedropper(False) if self._eye_on else None, add="+")
        self.code_text.tag_config("eyedrop", background=TINT)
        self.code_text.bind("<Button-1>", self._eye_code_click, add="+")

    # ---- the mode ---------------------------------------------------------------------------------------
    def eyedropper_on(self):
        return bool(getattr(self, "_eye_on", False))

    def toggle_eyedropper(self):
        self.set_eyedropper(not self.eyedropper_on())

    def set_eyedropper(self, on):
        if on and self.view_mode != "node":
            self.show_change_bar("The eyedropper works in the Blocks layer, where the Code panel is. Open a node first.", undo=False)
            return False
        if on and getattr(self, "_code_panel_user_hidden", False):
            self._code_panel_user_hidden = False
            self.update_right_panel_visibility()
        self._eye_on = bool(on)
        self._eye_clear()
        btn = getattr(self, "eye_btn", None)
        if btn is not None:
            btn.configure(bg="#c58a00" if on else btn.default_bg, fg="#ffffff" if on else btn.default_fg)
        for widget in (self.code_text, self.workspace_canvas):
            try:
                widget.configure(cursor="crosshair" if on else "")
            except tk.TclError:
                pass
        if on:
            self.show_change_bar("Eyedropper: point at a block or at a line of code. Esc to stop.", undo=False)
        else:
            self.hide_change_bar()
        return True

    # ---- following the pointer ----------------------------------------------------------------------------
    def _eye_motion(self, _event=None):
        if not self._eye_on or self._eye_job is not None:
            return
        self._eye_job = self.after(THROTTLE_MS, self._eye_run)

    def _eye_run(self):
        self._eye_job = None
        if not self._eye_on:
            return
        if self.view_mode != "node":
            self.set_eyedropper(False)
            return
        try:
            x, y = self.winfo_pointerxy()
            under = self.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            return
        if under is self.code_text:
            self._eye_from_code(x - self.code_text.winfo_rootx(), y - self.code_text.winfo_rooty())
            return
        block = self._eye_block_widget(under)
        if block is not None:
            self._eye_from_block(block)
        else:
            self._eye_clear()

    def _eye_map_now(self):
        if self._eye_map is None:
            self._eye_map = self.active_source_map()
        return self._eye_map

    # ---- block -> lines -----------------------------------------------------------------------------------
    @staticmethod
    def _eye_block_widget(widget):
        while widget is not None and not isinstance(widget, BlockWidget):
            widget = getattr(widget, "master", None)
        return widget

    @staticmethod
    def _widget_path(widget):
        """Index path of a block widget inside the open node: (2, 0) is the first child of the third block."""
        path = []
        while widget is not None:
            if isinstance(widget, BlockWidget):
                path.append(widget.index)
            widget = getattr(widget, "master", None)
        return tuple(reversed(path))

    def _eye_from_block(self, widget):
        if widget.index is None or widget.index < 0 or widget.container_list is None:
            return
        smap = self._eye_map_now()
        node_id = self.tabs[self.active_tab_index].get("active_node_id")
        if smap is None or not smap.ok or not node_id:
            return
        path = self._widget_path(widget)
        span = None
        for k in range(len(path), 0, -1):  # a block whose lines were not found stands for the block around it
            span = smap.block_span(node_id, path[:k])
            if span:
                break
        span = span or smap.node_span(node_id)
        self._eye_set_widget(None)
        if span is not None:
            self._eye_tint(smap, span, scroll=True)

    # ---- lines -> block -----------------------------------------------------------------------------------
    def _eye_line_span(self, smap, y_line):
        shown = bool(self.show_markers_setting())
        clean = smap.clean_line(y_line) if shown else y_line
        return smap.innermost(clean) if clean else None

    def _eye_from_code(self, x, y):
        smap = self._eye_map_now()
        if smap is None or not smap.ok:
            return
        line = int(self.code_text.index(f"@{x},{y}").split(".")[0])
        span = self._eye_line_span(smap, line)
        if span is None:
            self._eye_clear()
            return
        self._eye_tint(smap, span, scroll=False)
        node_id = self.tabs[self.active_tab_index].get("active_node_id")
        widget = self._block_widget_at(span.path) if span.node_id == node_id and span.kind == "block" else None
        self._eye_set_widget(widget)

    def _eye_code_click(self, event):
        """In the mode, a click on a line of code goes to the block that wrote it."""
        if not self.eyedropper_on():
            return None
        smap = self._eye_map_now()
        if smap is None or not smap.ok:
            return None
        line = int(self.code_text.index(f"@{event.x},{event.y}").split(".")[0])
        span = self._eye_line_span(smap, line)
        if span is None:
            return None
        widget = self.open_block(span.node_id, span.path if span.kind == "block" else ())
        self._eye_marked = None  # the node was rebuilt: its widgets are new
        self._eye_set_widget(widget)
        self._eye_tint(smap, span, scroll=False)
        return "break"

    # ---- showing --------------------------------------------------------------------------------------------
    def _eye_tint(self, smap, span, scroll):
        text = self.code_text
        first, last = (smap.shown_line(span.start), smap.shown_line(span.end)) if self.show_markers_setting() else (span.start, span.end)
        text.tag_remove("eyedrop", "1.0", "end")
        text.tag_add("eyedrop", f"{first}.0", f"{last}.end + 1 chars")
        text.tag_lower("eyedrop", "sel")
        if scroll:
            text.see(f"{last}.0")
            text.see(f"{first}.0")

    def _eye_set_widget(self, widget):
        old = self._eye_marked
        if old is widget:
            return
        try:
            if old is not None and old.winfo_exists() and old.mark_color == AMBER:
                old.mark_color = None
                old.refresh_selection_border()
        except tk.TclError:
            pass
        self._eye_marked = widget
        if widget is not None:
            try:
                widget.mark_color = AMBER
                widget.refresh_selection_border()
            except tk.TclError:
                self._eye_marked = None

    def _eye_clear(self):
        self._eye_set_widget(None)
        try:
            self.code_text.tag_remove("eyedrop", "1.0", "end")
        except tk.TclError:
            pass
