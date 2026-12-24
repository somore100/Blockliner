# Blockliner: ui_eyedropper.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The eyedropper: point at something and see its lines in the Code panel; point at a line of code and see what wrote it.

It is a mode (the target button in the Code panel, Tools > Eyedropper, Esc to leave). While it is on nothing is clicked
by accident: it follows the pointer only. It reads the source map (source_map.py).

Blocks layer: over a block, the lines it wrote are tinted in the Code panel and scrolled into view; over a line of code
the block that wrote it is outlined in amber (a Custom Code block, which holds many lines, tints only the line pointed
at). A click on a line of code goes to its block, also in another node.
Nodes layer (the Code panel is shown while the mode is on): over a node box, its lines (a class or category: the lines
of everything inside); over a call wire, the call blocks that make it; over another kind of wire, the lines of both
nodes it joins."""

import tkinter as tk

import source_map
from nodes_model import find_node_by_id, function_nodes_in_tree_order
from ui_widgets import BlockWidget

AMBER = "#ffb000"
TINT = "#4a3b00"
THROTTLE_MS = 30
WIRE_REACH = 5  # pixels around the pointer in which a wire counts as pointed at


def call_paths(blocks, name, prefix=()):
    """Index paths of every call block to `name` in a block list, at any depth (containers' _children included)."""
    found = []
    for i, (block_id, params) in enumerate(blocks):
        if not isinstance(params, dict):
            continue
        if block_id == "func_call" and (params.get("name") or "").strip() == name:
            found.append(prefix + (i,))
        found.extend(call_paths(params.get("_children") or [], name, prefix + (i,)))
    return found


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
        if on and self.view_mode not in ("node", "file"):
            self.show_change_bar("The eyedropper works in the Blocks and Nodes layers. Open a file first.", undo=False)
            return False
        self._eye_on = bool(on)
        if on:
            self._code_panel_user_hidden = False
        self.update_right_panel_visibility()  # the Nodes layer shows the Code panel while the mode is on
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
            self.show_change_bar("Eyedropper: point at a block, a box, a wire or a line of code. Esc to stop.", undo=False)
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
        if self.view_mode not in ("node", "file"):
            self.set_eyedropper(False)
            return
        try:
            x, y = self.winfo_pointerxy()
            under = self.winfo_containing(x, y)
        except (tk.TclError, KeyError):
            return
        if under is self.code_text:
            self._eye_from_code(x - self.code_text.winfo_rootx(), y - self.code_text.winfo_rooty())
        elif self.view_mode == "node":
            block = self._eye_block_widget(under)
            if block is not None:
                self._eye_from_block(block)
            else:
                self._eye_clear()
        else:
            self._eye_from_nodes_layer(under, x, y)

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
            self._eye_tint(smap, [span], scroll=True)

    # ---- lines -> block -----------------------------------------------------------------------------------
    def _is_raw_block(self, span):
        """True when the block of `span` is a Custom Code block (it holds many lines, each written by hand)."""
        if span.kind != "block":
            return False
        tab = self.tabs[self.active_tab_index]
        node = find_node_by_id(tab["nodes"], span.node_id)
        blocks = node.get("blocks") if node else None
        entry = None
        for index in span.path:
            try:
                entry = blocks[index]
            except (IndexError, TypeError):
                return False
            blocks = entry[1].get("_children") if isinstance(entry[1], dict) else None
        return entry is not None and self._is_raw_code_block(entry[0], self.blocks.get(entry[0]))

    def _eye_line_span(self, smap, shown_line):
        """The span that wrote the panel line `shown_line`: the innermost block; a Custom Code block narrows to the one
        line pointed at."""
        clean = smap.clean_line(shown_line) if self.show_markers_setting() else shown_line
        span = smap.innermost(clean) if clean else None
        if span is not None and span.end > span.start and self._is_raw_block(span):
            return source_map.Span(span.kind, span.node_id, span.path, clean, clean)
        return span

    def _eye_from_code(self, x, y):
        smap = self._eye_map_now()
        if smap is None or not smap.ok:
            return
        line = int(self.code_text.index(f"@{x},{y}").split(".")[0])
        span = self._eye_line_span(smap, line)
        if span is None:
            self._eye_clear()
            return
        self._eye_tint(smap, [span], scroll=False)
        node_id = self.tabs[self.active_tab_index].get("active_node_id")
        in_view = self.view_mode == "node" and span.node_id == node_id and span.kind == "block"
        self._eye_set_widget(self._block_widget_at(span.path) if in_view else None)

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
        self._eye_tint(smap, [span], scroll=False)
        return "break"

    # ---- Nodes layer: boxes and wires -------------------------------------------------------------------
    def _eye_node_at(self, widget):
        """Id of the node box `widget` is part of, or None."""
        boxes = {id(pair[1]): nid for nid, pair in getattr(self, "_fileview_boxes", {}).items()}
        while widget is not None:
            if id(widget) in boxes:
                return boxes[id(widget)]
            widget = getattr(widget, "master", None)
        return None

    def _eye_wire_ends(self, tag):
        """(source id, target id) from a wire tag (wire_S_T, dwire_S_T, rwire_S_T_kind, wire_S_T_end), or None. Ids may
        hold underscores, so every split is tried against the ids that are shown."""
        ids = set(getattr(self, "_fileview_boxes", {}))
        for prefix in ("rwire_", "dwire_", "wire_"):
            if tag.startswith(prefix):
                rest = tag[len(prefix) :]
                break
        else:
            return None
        parts = rest.split("_")
        for cut in range(1, len(parts)):
            src, dst = "_".join(parts[:cut]), "_".join(parts[cut:])
            for tail in (dst, dst.rsplit("_", 1)[0] if "_" in dst else None):
                if src in ids and tail in ids:
                    return src, tail
        return None

    def _eye_wire_at(self, x_root, y_root):
        canvas = self.workspace_canvas
        cx = canvas.canvasx(x_root - canvas.winfo_rootx())
        cy = canvas.canvasy(y_root - canvas.winfo_rooty())
        for item in reversed(canvas.find_overlapping(cx - WIRE_REACH, cy - WIRE_REACH, cx + WIRE_REACH, cy + WIRE_REACH)):
            for tag in canvas.gettags(item):
                if tag.startswith(("wire_", "dwire_", "rwire_")) and tag != "wire_drag_temp":
                    ends = self._eye_wire_ends(tag)
                    if ends:
                        return tag, ends
        return None

    def _eye_node_spans(self, smap, node):
        """Spans of a node's lines: its own, or for a class or category those of every function node inside."""
        own = smap.node_span(node["id"])
        if own is not None:
            return [own]
        inner = [smap.node_span(n["id"]) for n in function_nodes_in_tree_order(node.get("child_nodes") or [])]
        spans = [s for s in inner if s is not None]
        if not spans:
            return []
        return [source_map.Span("node", node["id"], (), min(s.start for s in spans), max(s.end for s in spans))]

    def _eye_from_nodes_layer(self, under, x_root, y_root):
        smap = self._eye_map_now()
        tab = self.tabs[self.active_tab_index]
        if smap is None or not smap.ok:
            return
        spans = []
        node_id = self._eye_node_at(under)
        if node_id is not None:
            node = find_node_by_id(tab["nodes"], node_id)
            spans = self._eye_node_spans(smap, node) if node else []
        elif under is self.workspace_canvas:
            hit = self._eye_wire_at(x_root, y_root)
            if hit:
                spans = self._eye_wire_spans(smap, tab, *hit)
        if spans:
            self._eye_tint(smap, spans, scroll=True)
        else:
            self._eye_clear()

    def _eye_wire_spans(self, smap, tab, tag, ends):
        source = find_node_by_id(tab["nodes"], ends[0])
        target = find_node_by_id(tab["nodes"], ends[1])
        if source is None or target is None:
            return []
        if tag.startswith("wire_"):  # a call wire: the call blocks that make it
            spans = [smap.block_span(source["id"], p) for p in call_paths(source.get("blocks") or [], target["name"])]
            spans = [s for s in spans if s is not None]
            if spans:
                return spans
        return self._eye_node_spans(smap, source) + self._eye_node_spans(smap, target)

    # ---- showing --------------------------------------------------------------------------------------------
    def _eye_tint(self, smap, spans, scroll):
        text = self.code_text
        text.tag_remove("eyedrop", "1.0", "end")
        shown = self.show_markers_setting()
        first_line = None
        for span in spans:
            first, last = (smap.shown_line(span.start), smap.shown_line(span.end)) if shown else (span.start, span.end)
            text.tag_add("eyedrop", f"{first}.0", f"{last}.end + 1 chars")
            first_line = first if first_line is None else min(first_line, first)
            if scroll:
                text.see(f"{last}.0")
        text.tag_lower("eyedrop", "sel")
        if scroll and first_line is not None:
            text.see(f"{first_line}.0")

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
