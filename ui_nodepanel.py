# Blockliner: ui_nodepanel.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""The side panel of the Nodes layer: ready-made nodes to click or drag onto the canvas (the starters, UI windows,
and the prebuilt and custom node templates), where the block palette sits on the Blocks layer."""

import tkinter as tk
from tkinter import ttk

import block_look
import node_templates
from ui_common import DARK_BG, DARK_BORDER, DARK_FG, DARK_PANEL

DRAG_AFTER = 6  # pixels the mouse must travel before a press becomes a drag
WIDTH = 240


class NodePanelMixin:
    def build_node_panel(self, frame):
        head = tk.Frame(frame, bg=DARK_PANEL)
        head.pack(fill=tk.X, pady=(8, 0))
        tk.Label(head, text="\U0001f9e9 Nodes", bg=DARK_PANEL, fg=DARK_FG, font=("Segoe UI", 11, "bold")).pack()
        tk.Label(head, text="Click or drag to add \u2192", bg=DARK_PANEL, fg="#888888", font=("Segoe UI", 8, "italic")).pack()
        self.node_search_var = tk.StringVar()
        entry = tk.Entry(
            frame,
            textvariable=self.node_search_var,
            bg=DARK_BG,
            fg=DARK_FG,
            insertbackground=DARK_FG,
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=DARK_BORDER,
        )
        entry.pack(fill=tk.X, padx=10, pady=6, ipady=3)
        entry.bind("<Escape>", lambda e: self.node_search_var.set(""))
        self.node_search_var.trace_add("write", lambda *_: self.refresh_node_panel())
        tree = self.node_tree = ttk.Treeview(frame, show="tree", selectmode="none", style="NodePanel.Treeview")
        tree.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 6))
        tree.bind("<ButtonPress-1>", self._np_press)
        tree.bind("<B1-Motion>", self._np_motion)
        tree.bind("<ButtonRelease-1>", self._np_release)
        self._np_items, self._np_drag = {}, None

    def node_panel_entries(self):
        """[(group, label, action(pos))] for the open file's language, in the order shown."""
        out = []
        popups = bool(self.ui_packs_for(self.current_language))
        for key, label in self.STARTER_NODES:
            if key in ("ui", "ui_popup"):
                if popups:
                    out.append(("UI windows", label, lambda pos, k=key: self.create_starter_node(k, pos)))
            elif key != "raw" or self.get_raw_code_block_id(self.current_language):
                out.append(("New", label, lambda pos, k=key: self.create_starter_node(k, pos)))
        ui_ids = {e["path"] for e in self.ui_templates()}
        for e in self.available_node_templates():
            name = e["template"]["name"]
            if e["path"] in ui_ids:
                group, name = "UI windows", name.removeprefix("UI: ")
            elif node_templates.ui_pack_id(e["template"]):
                continue  # made for a UI library this language doesn't have
            else:
                group = "Your nodes" if e["folder_kind"] == "custom" else "Prebuilt nodes"
            out.append((group, name, lambda pos, e=e: self.insert_node_template(e, pos)))
        order = ["New", "UI windows", "Your nodes", "Prebuilt nodes"]
        return sorted(out, key=lambda item: order.index(item[0]))  # stable: the order within a group stays

    def refresh_node_panel(self):
        tree = getattr(self, "node_tree", None)
        if tree is None:
            return
        style = ttk.Style()
        style.configure("NodePanel.Treeview", background=DARK_BG, fieldbackground=DARK_BG, foreground=DARK_FG, borderwidth=0, rowheight=28)
        tree.delete(*tree.get_children())
        self._np_items = {}
        term = self.node_search_var.get().strip().lower()
        colorful, groups = block_look.colorful(), {}
        for group, label, action in self.node_panel_entries():
            if term and term not in label.lower() and term not in group.lower():
                continue
            if group not in groups:
                n = len(groups)
                colour = block_look.designer_color(("New", "UI windows", "Your nodes", "Prebuilt nodes").index(group))
                if colorful:
                    tree.tag_configure(f"g{n}h", background=colour, foreground=block_look.text_on(colour), font=("Segoe UI", 9, "bold"))
                    tree.tag_configure(f"g{n}", background=block_look.mix(colour, DARK_BG, 0.2), foreground=DARK_FG)
                groups[group] = (tree.insert("", "end", text=group, open=True, tags=(f"g{n}h",)), f"g{n}")
            parent, tag = groups[group]
            self._np_items[tree.insert(parent, "end", text=label, tags=(tag,))] = (label, action)

    # ---- click and drag ------------------------------------------------------
    def _np_press(self, event):
        item = self._np_items.get(self.node_tree.identify_row(event.y))
        self._np_drag = {"item": item, "x": event.x_root, "y": event.y_root, "ghost": None} if item else None

    def _np_motion(self, event):
        drag = self._np_drag
        if not drag:
            return
        if drag["ghost"] is None:
            if abs(event.x_root - drag["x"]) < DRAG_AFTER and abs(event.y_root - drag["y"]) < DRAG_AFTER:
                return
            drag["ghost"] = tk.Label(self, text=drag["item"][0], bg="#007acc", fg="#ffffff", font=("Segoe UI", 9, "bold"), padx=8, pady=3)
        drag["ghost"].place(x=event.x_root - self.winfo_rootx() + 10, y=event.y_root - self.winfo_rooty() + 6)
        drag["ghost"].lift()

    def _np_release(self, event):
        drag, self._np_drag = self._np_drag, None
        if not drag:
            return
        label, action = drag["item"]
        canvas = self.workspace_canvas
        if drag["ghost"] is None:  # a click: near the middle of the view, a little further for each one so they don't stack
            step = self._np_clicks = (getattr(self, "_np_clicks", -1) + 1) % 6
            px, py = canvas.winfo_width() / 2 - 100 + step * 28, canvas.winfo_height() / 2 - 60 + step * 28
        else:
            drag["ghost"].destroy()
            px, py = event.x_root - canvas.winfo_rootx(), event.y_root - canvas.winfo_rooty()
            if not (0 <= px <= canvas.winfo_width() and 0 <= py <= canvas.winfo_height()):
                return  # let go outside the canvas: nothing is added
        z = self.canvas_zoom
        action((canvas.canvasx(px) / z, canvas.canvasy(py) / z))

    # ---- showing it ----------------------------------------------------------
    def nodes_canvas_showing(self):
        return self.view_mode == "file" and not getattr(self, "file_view_code_mode", False) and self.current_editor() is None

    def sync_node_panel(self):
        """Shown on the Nodes canvas unless the user closed it (remembered)."""
        if not hasattr(self, "node_tree"):
            return
        want = self.nodes_canvas_showing() and bool(self.settings.get("node_panel_open", True))
        if want:
            self.refresh_node_panel()  # the language or the saved templates may have changed
        self.panels.set_visible("nodes", want)

    def toggle_node_panel(self):
        self.settings["node_panel_open"] = not self.panels.is_visible("nodes")
        self.save_app_settings()
        self.sync_node_panel()
