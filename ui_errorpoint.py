# Blockliner: ui_errorpoint.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Point at the node and block an error came from.

A line of a traceback in the Run window ("your program", line 7) is looked up in the source map of the file that was
run (source_map.py) and the app goes there: the right file, the node opened in the Blocks layer, the block outlined in
red. Only when the blocks still make the code that ran; after an edit the line numbers mean nothing, and it says so."""

import tkinter as tk

import portable
from nodes_model import find_node_by_id
from ui_common import get_block_attr
from ui_widgets import BlockWidget

FLASH = "#ff5555"
FLASH_MS = 3000


class ErrorPointMixin:
    def locate_error(self, tab, ran_text, line):
        """(where, "") for line `line` (1-based) of the text that was run from `tab`, or (None, why not).
        `where` has tab, node_id (None for a line outside every node: imports, wrapper), path (the block, or () for a
        node), line (in the generated code) and line_in_node."""
        if not any(t is tab for t in self.tabs):
            return None, "That file is no longer open."
        lang = tab.get("language") or "python"
        with self._language_scope(lang):
            code = self.generate_code_for_tab(tab, lang)
            if portable.strip_portable(code).strip() != (ran_text or "").strip():
                return None, "The blocks changed since that run, so its line numbers no longer match."
            smap = self.source_map_for_tab(tab, lang)
        if not smap.ok:
            return None, "This code could not be matched to its blocks."
        leading = code[: len(code) - len(code.lstrip())].count("\n")  # blank lines the run text started without
        at = line + leading
        panel_line = smap.shown_line(at) if self.show_markers_setting() else at  # where it is in the Code panel text
        spans = smap.at_line(at)
        if not spans:
            return {"tab": tab, "node_id": None, "path": (), "line": at, "line_in_node": None, "panel_line": panel_line}, ""
        node, inner = spans[0], spans[-1]
        return {
            "tab": tab,
            "node_id": node.node_id,
            "path": inner.path if inner.kind == "block" else (),
            "line": at,
            "line_in_node": at - node.start + 1,
            "panel_line": panel_line,
        }, ""

    def point_at_error(self, view, file, line):
        """Go to where `file` line `line` of a Run window's output came from. True when it went somewhere."""
        tab = (getattr(view, "ran_tabs", None) or {}).get(file)
        files = getattr(view, "ran_files", None)
        text = files.get(file) if files else getattr(view, "ran_code", None)
        if tab is None or text is None:
            self.show_change_bar("That line is not in a file of this project.", undo=False)
            return False
        where, why = self.locate_error(tab, text, line)
        if where is None:
            self.show_change_bar(why, undo=False)
            return False
        self.deiconify()
        self.lift()
        self.switch_to_tab(next(i for i, t in enumerate(self.tabs) if t is tab))
        node = find_node_by_id(tab["nodes"], where["node_id"]) if where["node_id"] else None
        if node is None or node.get("kind") != "function":
            self.show_change_bar(
                f"Line {where['line']} is outside the nodes (the imports or the wrapper), so there is no block to show.", undo=False
            )
            return True
        widget = self.open_block(node["id"], where["path"])
        self._tint_error_line(where["panel_line"])
        what = ""
        if widget is not None:
            self._flash_block(widget)
            what = f", block '{get_block_attr(widget.block_module, 'display_name', widget.block_id)}'"
        self.show_change_bar(f"Error in '{node.get('name') or node['id']}', line {where['line_in_node']}{what}", undo=False)
        return True

    def open_block(self, node_id, path):
        """Open the node in the Blocks layer with the block at `path` built and in view; its widget (or None)."""
        self.open_node(node_id)
        if path:
            self.reveal_block(path[0])
            self.refresh_workspace()
        self.update_idletasks()
        return self._block_widget_at(path)

    def _tint_error_line(self, panel_line):
        """The exact line, in the Code panel (a block that holds many lines, like Custom Code, shows only its first one)."""
        text = self.code_text
        text.tag_config("errline", background="#5a1f1f")
        text.tag_remove("errline", "1.0", "end")
        text.tag_add("errline", f"{panel_line}.0", f"{panel_line}.end + 1 chars")
        text.tag_lower("errline", "sel")
        text.see(f"{panel_line}.0")
        self.after(FLASH_MS, lambda: text.winfo_exists() and text.tag_remove("errline", "1.0", "end"))

    # ---- finding and outlining the block widget ------------------------------------------------------
    def _block_widget_at(self, path):
        """The widget of the block at index `path` in the open node (the deepest one that is built: a collapsed
        container has no widgets for what is inside it), or None."""
        found = []

        def walk(widget):
            for child in widget.winfo_children():
                if isinstance(child, BlockWidget):
                    found.append(child)
                walk(child)

        walk(self.workspace_frame)
        blocks, hit = self.project_blocks, None
        for index in path:
            nxt = next((w for w in found if w.container_list is blocks and w.index == index), None)
            if nxt is None:
                break
            hit = nxt
            params = blocks[index][1]
            blocks = params.get("_children") if isinstance(params, dict) else None
            if blocks is None:
                break
        return hit

    def _flash_block(self, widget):
        """Outline the block in red for a few seconds and bring it into view."""
        try:
            widget.mark_color = FLASH
            widget.configure(highlightbackground=FLASH)
            canvas, frame = self.workspace_canvas, self.workspace_frame
            total = max(frame.winfo_height(), 1)
            top = widget.winfo_rooty() - frame.winfo_rooty()
            canvas.yview_moveto(max(0.0, (top - 80) / total))
            self.after(FLASH_MS, lambda: self._unflash_block(widget))
        except tk.TclError:
            pass

    @staticmethod
    def _unflash_block(widget):
        try:
            if widget.winfo_exists() and widget.mark_color == FLASH:
                widget.mark_color = None
                widget.refresh_selection_border()
        except tk.TclError:
            pass
