# Blockliner: ui_canvas.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Node/file canvas rendering, dragging and wires."""

import keyword
import time
import tkinter as tk
from tkinter import messagebox
import node_ports
import nodes_model
import wire_kinds
import wire_rollup
import ui_node
from canvas_view import NODE_W, resize_node_rect
from ui_culling import BUILD_MARGIN as ui_culling_margin
from nodes_model import find_node_by_id, normalize_orders
from ui_common import BLOCK_BG, CATEGORY_COLORS, DARK_BG, DARK_BORDER, DARK_FG, get_block_attr

SELECT_COLOR = "#00e5ff"  # cyan: selected file / node / block
GRAY_BOX = "#5a5a5a"  # "plain gray boxes" zoomed-out look


class NodeBox(tk.Frame):
    """A Nodes-layer box. Its resize strips (see _add_node_resize_edges) are laid over its outer edge; they follow the
    ring colour whenever it changes, so selecting or flagging a box still shows."""

    def __init__(self, *a, **k):
        self._strips = []
        super().__init__(*a, **k)

    def configure(self, cnf=None, **kw):
        res = super().configure(cnf, **kw)
        color = (cnf or {}).get("highlightbackground") if isinstance(cnf, dict) else None
        color = kw.get("highlightbackground", color)
        if color is not None:
            for st in self._strips:
                try:
                    st.configure(bg=color)
                except tk.TclError:
                    pass
        return res

    config = configure


class CanvasMixin:
    def render_files_view(self):
        """Files layer: every open tab as a draggable box on
        workspace_canvas, reusing C2's box/wire canvas mechanics one
        level up - files as boxes instead of nodes, wires resolved
        from import_module blocks (recompute_file_references) the same
        way func_call resolves node-to-node in the Nodes layer. Shares
        the "fileview" canvas tag with the Nodes layer's own boxes/
        wires purely so _update_fileview_scrollregion's bbox lookup
        works unchanged for either layer."""
        self._filesview_boxes = {}
        self._begin_canvas_render()
        self.workspace_canvas.delete("wire_drag_temp")

        if not self.tabs:
            self.show_empty_state()
            return

        self.assign_default_tab_canvas_positions()

        self.draw_groups()
        for index, tab in enumerate(self.tabs):
            self.create_filesview_file_box(index, tab)

        self.workspace_frame.update_idletasks()
        self.draw_file_wires()
        self._update_fileview_scrollregion()
        self.redraw_grid()

    def create_filesview_file_box(self, index, tab):
        """Build one tab's draggable box and place it on
        workspace_canvas at its stored (canvas_x, canvas_y). Visually
        distinct from a Nodes-layer node box (blue accent, file icon)
        so the two layers are never mistaken for each other in a
        screenshot. No wire-drag port here - unlike func_call wires
        (C3), an import wire is created by typing into an
        import_module block's module field, not by dragging."""
        box_color = "#2a5a8a"
        box = tk.Frame(self.workspace_canvas, bg=BLOCK_BG, highlightthickness=2, highlightbackground=DARK_BORDER)

        def _open(_e=None, idx=index):
            self.open_file_from_files_view(idx)

        z = self.canvas_zoom
        compact = self._lod_compact()
        gray = self._lod_gray()
        if gray:
            box_color = GRAY_BOX
        header = tk.Frame(box, bg=box_color, cursor="fleur")
        self._zconf(header, height=36)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        label_text = tab["title"] + (" \u25cf" if tab.get("dirty") else "")
        name_label = tk.Label(
            header,
            text="" if gray else f"\U0001f4c4 {label_text}",
            bg=box_color,
            fg="#ffffff",
            font=self._zfont(10, "bold"),
            anchor="w",
            cursor="fleur",
        )
        self._zpack(name_label, side=tk.LEFT, padx=8, fill=tk.X, expand=True)

        if compact:
            self._fix_compact_size(box, header, 190)
        else:
            body = tk.Frame(box, bg=BLOCK_BG)
            self._zpack(body, fill=tk.X, padx=10, pady=8)
            node_count = len(tab.get("nodes", []))
            tk.Label(
                body,
                text=f"{node_count} node{'s' if node_count != 1 else ''} \u2022 {tab['language']}",
                bg=BLOCK_BG,
                fg="#888888",
                font=self._zfont(9),
            ).pack(side=tk.LEFT)
            tk.Button(
                body, text="Open \u2192", bg="#3a3a3a", fg=DARK_FG, relief=tk.FLAT, cursor="hand2", font=self._zfont(9), command=_open
            ).pack(side=tk.RIGHT)

        win_id = self.workspace_canvas.create_window(
            tab["canvas_x"] * z, tab["canvas_y"] * z, anchor="nw", window=box, tags=("fileview", "file_box")
        )
        self._filesview_boxes[index] = (win_id, box)
        if getattr(self, "_selected_file_index", None) == index:
            box.configure(highlightbackground=SELECT_COLOR)
        self._bind_context_recursive(box, lambda e, idx=index: self._on_file_box_right_click(e, idx))

        # Same press/motion/release-with-threshold drag pattern as
        # create_fileview_node_box(), operating on the tab's canvas_x/
        # canvas_y instead of a node's.
        drag_state = {"dragging": False, "start_x": 0, "start_y": 0, "tab_x0": 0, "tab_y0": 0}

        def _press(e, idx=index):
            self.select_file_box(idx)
            drag_state["dragging"] = False
            drag_state["start_x"] = e.x_root
            drag_state["start_y"] = e.y_root
            if not (0 <= idx < len(self.tabs)):
                return
            t = self.tabs[idx]
            drag_state["tab_x0"] = t["canvas_x"]
            drag_state["tab_y0"] = t["canvas_y"]

        def _motion(e, idx=index):
            dx = e.x_root - drag_state["start_x"]
            dy = e.y_root - drag_state["start_y"]
            if not drag_state["dragging"] and (abs(dx) > 4 or abs(dy) > 4):
                drag_state["dragging"] = True
            if not drag_state["dragging"]:
                return
            if not (0 <= idx < len(self.tabs)):
                return
            t = self.tabs[idx]
            new_x = drag_state["tab_x0"] + dx / self.canvas_zoom
            new_y = drag_state["tab_y0"] + dy / self.canvas_zoom
            t["canvas_x"], t["canvas_y"] = new_x, new_y
            wid, _ = self._filesview_boxes.get(idx, (None, None))
            if wid is not None:
                self.workspace_canvas.coords(wid, new_x * self.canvas_zoom, new_y * self.canvas_zoom)
            self.draw_file_wires()

        def _release(e, idx=index):
            drag_state["dragging"] = False
            self._update_fileview_scrollregion()

        for w in (header, name_label):
            w.bind("<ButtonPress-1>", _press)
            w.bind("<B1-Motion>", _motion)
            w.bind("<ButtonRelease-1>", _release)
            w.bind("<Double-Button-1>", _open)

    def draw_file_wires(self):
        """Files-layer equivalent of draw_wires(): redraw every derived
        import edge (tab['file_references']) as a curved connector
        between two file boxes. Pure rendering, never mutates."""
        self.workspace_canvas.delete("wire")
        for index, tab in enumerate(self.tabs):
            if index not in self._filesview_boxes:
                continue
            for target_index in tab.get("file_references", []):
                if target_index not in self._filesview_boxes:
                    continue
                self._draw_one_file_wire(index, target_index)

    def _draw_one_file_wire(self, source_index, target_index):
        _, src_widget = self._filesview_boxes[source_index]
        _, dst_widget = self._filesview_boxes[target_index]
        sw = src_widget.winfo_width() or 220
        sh = src_widget.winfo_height() or 70
        dh = dst_widget.winfo_height() or 70
        src_tab = self.tabs[source_index]
        dst_tab = self.tabs[target_index]

        z = self.canvas_zoom
        x0 = src_tab["canvas_x"] * z + sw
        y0 = src_tab["canvas_y"] * z + sh / 2
        x1 = dst_tab["canvas_x"] * z
        y1 = dst_tab["canvas_y"] * z + dh / 2

        pull = max(abs(x1 - x0) * 0.5, 40)
        p0 = (x0, y0)
        p1 = (x0 + pull, y0)
        p2 = (x1 - pull, y1)
        p3 = (x1, y1)

        tag = f"file_wire_{source_index}_{target_index}"
        st = wire_kinds.style_for("import")
        self.workspace_canvas.create_line(
            *self._bezier_points(p0, p1, p2, p3),
            smooth=True,
            fill=st["color"],
            width=st["width"],
            dash=st["dash"],
            tags=("fileview", "wire", tag),
        )
        self.workspace_canvas.create_oval(x1 - 4, y1 - 4, x1 + 4, y1 + 4, fill=st["color"], outline="", tags=("fileview", "wire", tag))

    def render_file_view(self):
        """Phase C2: freeform ComfyUI-style canvas. Node boxes sit at
        explicit, draggable (canvas_x, canvas_y) positions and are
        drawn directly on workspace_canvas (via create_window) rather
        than pack()-stacked into workspace_frame, so they can be placed
        anywhere. Curved wires are drawn between them from the derived
        `references` graph (see recompute_references/draw_wires) -
        double-clicking a wire removes the func_call block that
        produced it. Shows whichever level of the hierarchy
        file_view_path points at (top-level nodes, or a class's
        child_nodes). Double-click a box (or its Open button) enters
        that node via open_node()."""
        tab = self.tabs[self.active_tab_index]
        normalize_orders(tab["nodes"])
        nodes = self.get_current_node_list(tab)

        self._fileview_boxes = {}
        self._ghost_ids = set()
        self._widget_boxes = {}
        self._wb_pv = {}
        self._begin_canvas_render()
        # Defensive: a refresh mid wire-drag (e.g. triggered by something
        # else while dragging) would otherwise leave a dangling temp line
        # and stale hover state pointing at boxes that are about to be
        # destroyed and recreated.
        self.workspace_canvas.delete("wire_drag_temp")
        self._wire_drag_source = None
        self._wire_drag_temp_id = None
        self._wire_drag_hover_id = None
        self._wire_pick = None

        if not nodes:
            self.show_empty_state()
            return

        self.assign_default_canvas_positions(nodes)

        self.draw_groups()
        rect = self._view_rect(ui_culling_margin) if self._cull_on(nodes) else None
        for node in nodes:
            self.make_node_box(node, rect=rect)

        self.workspace_frame.update_idletasks()
        self.draw_wires()
        self._update_fileview_scrollregion()
        self.redraw_grid()
        if self._ghosts():
            self.schedule_cull()

    def refresh_after_node_added(self, node, target_list):
        """A node was just appended to target_list. On the Nodes canvas,
        add only its box (and redo the wires) instead of destroying and
        rebuilding every box; any other situation does the full refresh."""
        boxes = getattr(self, "_fileview_boxes", None)
        if (
            self.view_mode != "file"
            or self.file_view_code_mode
            or not boxes
            or target_list is not self.get_current_node_list(self.tabs[self.active_tab_index])
            or "canvas_x" not in node
            or "canvas_y" not in node
        ):
            self.refresh_workspace()
            return
        self.multi_check()
        self.recompute_references()
        self.update_generated_code()
        self.create_fileview_node_box(node)
        self.workspace_frame.update_idletasks()
        self.draw_wires()
        self._update_fileview_scrollregion()
        self.redraw_grid()
        self.refresh_node_nav()

    def refresh_nodes_in_place(self, rebuild_ids=()):
        """After nodes were removed from / changed in the shown list, bring
        the Nodes canvas up to date by dropping the boxes of nodes that are
        gone and rebuilding just rebuild_ids. Returns False (nothing
        touched) when that is not enough - empty list, a node without a
        box, shifted run orders - and the caller must refresh_workspace()."""
        boxes = getattr(self, "_fileview_boxes", None)
        if self.view_mode != "file" or self.file_view_code_mode or not boxes:
            return False
        tab = self.tabs[self.active_tab_index]
        nodes = self.get_current_node_list(tab)
        if not nodes:
            return False
        before = {n["id"]: n.get("order") for n, _p in self.iter_tab_nodes(tab)}
        normalize_orders(tab["nodes"])
        if any(n["id"] in before and before[n["id"]] != n.get("order") for n, _p in self.iter_tab_nodes(tab)):
            return False
        rebuild = set(rebuild_ids)
        shown = {n["id"] for n in nodes}
        if any(n["id"] not in boxes and n["id"] not in rebuild and n["id"] not in self._ghosts() for n in nodes):
            return False
        old = [boxes.pop(i) for i in [i for i in boxes if i not in shown or i in rebuild]]
        for win, _w in old:
            self.workspace_canvas.delete(win)
        self.destroy_boxes([w for _i, w in old])
        self.multi_check()
        self.recompute_references()
        self.update_generated_code()
        self._ghosts().intersection_update(shown)
        for n in nodes:
            if n["id"] in rebuild:
                self.make_node_box(n, nodes)
        self.workspace_canvas.delete("group")
        self.draw_groups()
        self.workspace_frame.update_idletasks()
        self.draw_wires()
        self._update_fileview_scrollregion()
        self.redraw_grid()
        self.refresh_node_nav()
        return True

    def assign_default_canvas_positions(self, nodes):
        """Give any node without a stored canvas position a sensible
        default grid slot (3 per row) so a freshly created node - or a
        file that predates C2 entirely - always has somewhere valid to
        render. Positions aren't a real persistence format yet (see
        carry-forward item 4 in the handoff) - they just live on the
        in-memory node dict like everything else in Phase B/C. Never
        overwrites a position the user has already dragged a node to."""
        col_width, row_height = 260, 150
        start_x, start_y = 30, 20
        per_row = 3
        idx = 0
        for node in nodes:
            if "canvas_x" not in node or "canvas_y" not in node:
                row, col = divmod(idx, per_row)
                node["canvas_x"] = start_x + col * col_width
                node["canvas_y"] = start_y + row * row_height
            idx += 1

    def create_fileview_node_box(self, node):
        """Build one node's draggable box and place it on
        workspace_canvas at its stored position. Visually identical to
        the pre-C2 B2/B3 box (same icon/lock/color scheme) - only how
        it's placed and how it responds to the mouse has changed.

        Phase D: a third kind, "category", joins "function"/"class" -
        a pure visual folder (zero codegen effect, unlike class) that
        can hold anything, styled distinctly (folder icon, gold) so
        it's never mistaken for a class node at a glance."""
        kind = node.get("kind", "function")
        is_class = kind == "class"
        is_category = kind == "category"
        is_container = is_class or is_category
        is_ui = ui_node.is_ui_node(node)
        if is_ui:
            box_color = "#1f7a6a"
        elif is_category:
            box_color = "#8a6a2a"
        elif is_class:
            box_color = "#5a4a8a"
        else:
            box_color = CATEGORY_COLORS.get("Basic", "#4a4a4a")
        text_fg = "#ffffff" if (is_container or is_ui) else "#000000"
        if nodes_model.clean_color(node.get("color")):  # the colour the user gave this node
            box_color = node["color"]
            text_fg = nodes_model.readable_on(box_color)
        ignored = bool(node.get("ignored"))
        if ignored:
            box_color, text_fg = "#555555", "#cccccc"
        skipped = bool(node.get("skipped"))
        if skipped:
            box_color, text_fg = "#7b3fb0", "#ffffff"
        box = NodeBox(self.workspace_canvas, bg=BLOCK_BG, highlightthickness=2, highlightbackground=DARK_BORDER)

        def _open(_e=None, nid=node["id"]):
            self.open_node(nid)

        if is_ui:
            icon = "\u25a6"  # window grid
        elif is_category:
            icon = "\U0001f4c1"  # folder
        elif is_class:
            icon = "\U0001f3db"  # classical building
        else:
            icon = "\U0001f9e9"  # puzzle piece
        z = self.canvas_zoom
        compact = self._lod_compact()
        gray = self._lod_gray()
        if gray:
            box_color, text_fg = GRAY_BOX, "#ffffff"
        header = tk.Frame(box, bg=box_color, cursor="fleur")
        node_w = lambda nid=node["id"]: self._node_size(nid)[0]
        self._zhook(header, lambda: header.configure(width=self._zi(node_w()), height=self._zi(36)))
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        name_label = tk.Label(
            header,
            text=""
            if gray
            else ("\u2744 " if node.get("frozen") else "")
            + ("\u2298 " if ignored else "")
            + ("\u23ed " if skipped else "")
            + f"{icon} {node['name']}",
            bg=box_color,
            fg=text_fg,
            font=self._zfont(10, "bold"),
            anchor="w",
            cursor="fleur",
        )
        name_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # Execution order badge (function nodes only): "#N" is this
        # node's place in the generated file; "#?" + a red outline
        # means it's unassigned and must be given a number. Click to
        # change it (locked nodes' badges are fixed).
        if not is_container and not compact:
            order_val = node.get("order")
            unassigned = "order" in node and order_val is None
            badge = tk.Label(
                header,
                text="\u25b6?" if unassigned else f"\u25b6{order_val}",
                bg="#c62828" if unassigned else box_color,
                fg="#ffffff" if unassigned else text_fg,
                font=self._zfont(10, "bold"),
                cursor="arrow" if node.get("locked") else "hand2",
            )
            self._zpack(badge, side=tk.LEFT, padx=(8, 0))
            if not node.get("locked"):
                badge.bind("<Button-1>", lambda e, nid=node["id"]: self.set_node_order_dialog(nid))
            if unassigned:
                box.configure(highlightbackground="#ff3b3b")

        if node["id"] in self.selected_nodes():
            box.configure(highlightbackground=SELECT_COLOR)

        # Phase C3: an output "port" handle, only on function-kind nodes
        # in a language that actually has a func_call block (HTML has
        # none, so wiring makes no sense there). Neither class nor
        # category nodes wire directly - they hold other nodes, not
        # blocks. Dragging from this handle to another node's box calls
        # that node - see _port_press/_port_motion/_port_release below.
        can_wire = (not is_container) and "func_call" in self.blocks and not compact
        port = None
        if can_wire:
            port = tk.Label(header, text="\u25cf", bg=box_color, fg=text_fg, font=self._zfont(12, "bold"), cursor="crosshair")
            self._zpack(port, side=tk.RIGHT, padx=(4, 8))

        if node.get("locked") and not compact:
            self._zpack(
                tk.Label(
                    header,
                    text="\U0001f512",
                    bg=box_color,
                    fg=text_fg,
                    font=self._zfont(9),
                ),
                side=tk.RIGHT,
                padx=8,
            )

        # Re-pack the name last so the badge, lock and port get their
        # full width first (the header has a fixed width, so a short
        # box would otherwise squeeze them out).
        name_label.pack_forget()
        self._zpack(name_label, side=tk.LEFT, padx=8, fill=tk.X, expand=True)

        if compact:
            self._fix_compact_size(box, header, node.get("canvas_w") or NODE_W)
        else:
            if not is_class:
                self._build_node_ports(box, node)

            body = tk.Frame(box, bg=BLOCK_BG)
            self._zpack(body, fill=tk.X, padx=10, pady=8)
            if is_container:
                count = len(node.get("child_nodes", []))
                label_text = f"{count} node{'s' if count != 1 else ''} inside"
            elif is_ui:
                count = ui_node.widget_count(node)
                label_text = f"UI \u00b7 {count} widget{'s' if count != 1 else ''}"
                if ui_node.is_detached(node):
                    label_text += " \u00b7 code only"
            else:
                count = len(node["blocks"])
                label_text = f"{count} block{'s' if count != 1 else ''}"
            info = tk.Frame(body, bg=BLOCK_BG)
            info.pack(side=tk.LEFT)
            tk.Label(
                info,
                text=label_text
                + ("  \u00b7  ignored" if ignored else "")
                + ("  \u00b7  skipped" if skipped else "")
                + ("  \u00b7  frozen" if node.get("frozen") else ""),
                bg=BLOCK_BG,
                fg="#888888",
                font=self._zfont(9),
                anchor="w",
            ).pack(anchor="w")
            # The id is NOT the run order (the \u25b6N badge in the header is);
            # it is the stable name wires and saved files refer to.
            id_label = tk.Label(info, text=f"id {node['id']}", bg=BLOCK_BG, fg="#b5b5b5", font=self._zfont(8), anchor="w", cursor="hand2")
            id_label.pack(anchor="w")
            id_label.bind("<Button-1>", lambda e, nid=node["id"], w=id_label: self.copy_node_id(nid, w))  # click: copy it
            who = self.presence_tag_for_node(node)  # someone else in the followed folder has this node open
            if who and who[0]:
                tk.Label(info, text=who[0], bg=BLOCK_BG, fg=who[1], font=self._zfont(8, "bold"), anchor="w").pack(anchor="w")
            who_runs = "" if (is_ui or is_container) else self.ui_triggers_text(node["id"])
            if who_runs:  # a widget event of a UI window runs this function
                tk.Label(info, text=who_runs, bg=BLOCK_BG, fg="#4ec9b0", font=self._zfont(8), anchor="w", justify=tk.LEFT).pack(anchor="w")
            tk.Button(
                body, text="Open \u2192", bg="#3a3a3a", fg=DARK_FG, relief=tk.FLAT, cursor="hand2", font=self._zfont(9), command=_open
            ).pack(side=tk.RIGHT)
            self._build_node_notes(box, node, is_container or is_ui)
            if is_ui and not ui_node.is_detached(node):
                opened = node.get("ui_open") is True
                boxed = node.get("ui_open") == "boxes"
                tk.Button(
                    body,
                    text=("\u25be Widgets" if opened else "\u25b8 Widgets"),
                    bg="#3a3a3a",
                    fg=DARK_FG,
                    relief=tk.FLAT,
                    cursor="hand2",
                    font=self._zfont(9),
                    command=lambda nid=node["id"]: self.toggle_ui_widgets(nid),
                ).pack(side=tk.RIGHT, padx=(0, 6))
                tk.Button(
                    body,
                    text=("\u25a3 Boxes \u2713" if boxed else "\u25a3 Boxes"),
                    bg="#3a3a3a",
                    fg=DARK_FG,
                    relief=tk.FLAT,
                    cursor="hand2",
                    font=self._zfont(9),
                    command=lambda nid=node["id"]: self.toggle_ui_boxes(nid),
                ).pack(side=tk.RIGHT, padx=(0, 6))
                if opened:
                    self.build_ui_widget_rows(box, node, self._zfont, 8)

        if node.get("canvas_h") and not compact:
            box.pack_propagate(False)
            self._zhook(
                box,
                lambda nid=node["id"]: box.configure(
                    width=self._zi(self._node_size(nid)[0]) + 4, height=self._zi(self._node_size(nid)[1]) + 4
                ),
            )
        win_id = self.workspace_canvas.create_window(
            node["canvas_x"] * z, node["canvas_y"] * z, anchor="nw", window=box, tags=("fileview", "node_box")
        )
        self._fileview_boxes[node["id"]] = (win_id, box)
        if not compact:
            self._add_node_resize_edges(box, header, node["id"])
        self._bind_context_recursive(box, lambda e, nid=node["id"]: self._on_node_box_right_click(e, nid))

        # Dragging is grabbed from the header only, so the Open button
        # and double-click-to-open both keep working undisturbed. A
        # small movement threshold distinguishes an actual drag from a
        # click/double-click, since a plain click never moves the
        # mouse far enough to cross it.
        drag_state = {"dragging": False, "start_x": 0, "start_y": 0, "node_x0": 0, "node_y0": 0, "starts": {}}

        def _press(e, nid=node["id"]):
            drag_state["dragging"] = False
            drag_state["start_x"] = e.x_root
            drag_state["start_y"] = e.y_root
            n = find_node_by_id(self.tabs[self.active_tab_index]["nodes"], nid)
            if n is None:
                return
            drag_state["node_x0"] = n["canvas_x"]
            drag_state["node_y0"] = n["canvas_y"]
            # Shift+right-click selection: dragging one selected node
            # drags them all by the same amount.
            drag_state["starts"] = {}
            sel = self.selected_nodes()
            if nid in sel:
                tab = self.tabs[self.active_tab_index]
                for sid in sel:
                    sn = find_node_by_id(tab["nodes"], sid)
                    if sn is not None and "canvas_x" in sn:
                        drag_state["starts"][sid] = (sn["canvas_x"], sn["canvas_y"])

        def _motion(e, nid=node["id"]):
            dx = e.x_root - drag_state["start_x"]
            dy = e.y_root - drag_state["start_y"]
            if not drag_state["dragging"] and (abs(dx) > 4 or abs(dy) > 4):
                drag_state["dragging"] = True
            if not drag_state["dragging"]:
                return
            n = find_node_by_id(self.tabs[self.active_tab_index]["nodes"], nid)
            if n is None:
                return
            starts = drag_state["starts"] or {nid: (drag_state["node_x0"], drag_state["node_y0"])}
            tab = self.tabs[self.active_tab_index]
            for sid, (sx0, sy0) in starts.items():
                sn = n if sid == nid else find_node_by_id(tab["nodes"], sid)
                if sn is None:
                    continue
                new_x = sx0 + dx / self.canvas_zoom
                new_y = sy0 + dy / self.canvas_zoom
                sn["canvas_x"], sn["canvas_y"] = new_x, new_y
                wid, _ = self._fileview_boxes.get(sid, (None, None))
                if wid is not None:
                    self.workspace_canvas.coords(wid, new_x * self.canvas_zoom, new_y * self.canvas_zoom)
                self.draw_wires_for(sid)
                self.place_widget_boxes(sid)
            self.draw_widget_wires()  # once for the whole drag step, not once per dragged node

        def _release(e, nid=node["id"]):
            if drag_state["dragging"]:
                self.mark_active_tab_dirty()
                self._update_fileview_scrollregion()
            drag_state["dragging"] = False

        for w in (header, name_label):
            w.bind("<ButtonPress-1>", _press)
            w.bind("<B1-Motion>", _motion)
            w.bind("<ButtonRelease-1>", _release)
            w.bind("<Double-Button-1>", _open)

        if port is not None:
            port.bind("<ButtonPress-1>", lambda e, nid=node["id"]: self._port_press(e, nid))
            port.bind("<B1-Motion>", self._port_motion)
            port.bind("<ButtonRelease-1>", self._port_release)

    def _build_node_notes(self, box, node, skip_variables):
        """Under the box's main row: the node's own note and the variables its code sets."""
        note = node.get("description")
        names, more = ([], 0) if skip_variables else nodes_model.variables_set_in(node)
        if not (note or names):
            return
        notes = tk.Frame(box, bg=BLOCK_BG)
        self._zpack(notes, fill=tk.X, padx=10, pady=(0, 8))
        if note:
            width = self._zi((self._node_size(node["id"])[0] if node.get("canvas_w") else NODE_W) - 30)
            tk.Label(notes, text=note, bg=BLOCK_BG, fg="#cfcfcf", font=self._zfont(9), anchor="w", justify=tk.LEFT, wraplength=width).pack(
                anchor="w"
            )
        if names:
            shown = ", ".join(names) + (f" +{more}" if more else "")
            tk.Label(notes, text="variables: " + shown, bg=BLOCK_BG, fg="#7fb2d9", font=self._zfont(8), anchor="w", justify=tk.LEFT).pack(
                anchor="w", pady=(2, 0)
            )

    # ---- resizing a node box (all edges and corners) -----------------------
    RESIZE_EDGE = 3  # px strip along each side that grabs the edge (laid over the box's own 2 px ring)
    RESIZE_CURSORS = {
        "n": "sb_v_double_arrow",
        "s": "sb_v_double_arrow",
        "e": "sb_h_double_arrow",
        "w": "sb_h_double_arrow",
        "nw": "top_left_corner",
        "ne": "top_right_corner",
        "sw": "bottom_left_corner",
        "se": "bottom_right_corner",
    }

    def _node_size(self, nid):
        """(w, h) of a node box in model units; h is None while it fits its contents."""
        n = find_node_by_id(self.tabs[self.active_tab_index]["nodes"], nid)
        n = n or {}
        return n.get("canvas_w") or NODE_W, n.get("canvas_h")

    def _add_node_resize_edges(self, box, header, nid):
        """Thin strips laid over the box's four sides; dragging one (near a
        corner: two sides at once) resizes the node, the opposite side stays."""
        e = self.RESIZE_EDGE
        state = {}

        def edges_at(side, ev):
            x, y = ev.x_root - box.winfo_rootx(), ev.y_root - box.winfo_rooty()
            w, h, c = box.winfo_width(), box.winfo_height(), 3 * e
            v = "n" if y < c else "s" if y > h - c else ""
            hz = "w" if x < c else "e" if x > w - c else ""
            if side in "ns":
                return side + hz
            return (v + side) if v else side

        def press(ev, side):
            n = find_node_by_id(self.tabs[self.active_tab_index]["nodes"], nid)
            if n is None:
                return
            z = self.canvas_zoom
            state.update(
                n=n,
                edges=edges_at(side, ev),
                sx=ev.x_root,
                sy=ev.y_root,
                rect=(n["canvas_x"], n["canvas_y"], n.get("canvas_w") or NODE_W, n.get("canvas_h") or box.winfo_height() / z),
                moved=False,
            )

        def motion(ev):
            if not state:
                return
            z = self.canvas_zoom
            x, y, w, h = resize_node_rect(*state["rect"], state["edges"], (ev.x_root - state["sx"]) / z, (ev.y_root - state["sy"]) / z)
            n = state["n"]
            n["canvas_x"], n["canvas_y"], n["canvas_w"], n["canvas_h"] = x, y, round(w), round(h)
            state["moved"] = True
            box.pack_propagate(False)
            header.configure(width=self._zi(w))
            box.configure(width=self._zi(w) + 4, height=self._zi(h) + 4)
            wid, _b = self._fileview_boxes.get(nid, (None, None))
            if wid is not None:
                self.workspace_canvas.coords(wid, x * z, y * z)
            self.draw_wires_for(nid)

        def release(_ev):
            moved = state.get("moved")
            state.clear()
            if moved:
                self.mark_active_tab_dirty()
                self.after_idle(self.rerender_canvas_layer)  # rebuild zoom hooks with the new size

        def hover(ev, side, strip):
            strip.configure(cursor=self.RESIZE_CURSORS.get(edges_at(side, ev), "fleur"))

        # the strips sit on the box's outer edge (over its ring) in the ring's colour, so the box looks like any other
        # box (a Files-layer box has the same 2 px ring); NodeBox keeps their colour in step with the ring (selected, error)
        places = {
            "n": dict(relx=0, rely=0, relwidth=1, height=e),
            "s": dict(relx=0, rely=1, relwidth=1, height=e, anchor="sw"),
            "w": dict(relx=0, rely=0, relheight=1, width=e),
            "e": dict(relx=1, rely=0, relheight=1, width=e, anchor="ne"),
        }
        for side, opts in places.items():
            strip = tk.Frame(box, bg=box.cget("highlightbackground"))
            strip.place(bordermode="outside", **opts)
            box._strips.append(strip)
            strip.bind("<ButtonPress-1>", lambda ev, s=side: press(ev, s))
            strip.bind("<B1-Motion>", motion)
            strip.bind("<ButtonRelease-1>", release)
            strip.bind("<Motion>", lambda ev, s=side, st=strip: hover(ev, s, st))

    # ---- ports (inputs = function parameters, outputs = returned values) ----
    def _build_node_ports(self, box, node):
        """Coloured input ports on the left and output ports on the right,
        derived from a def named like the node (node_ports.py). Click a dot
        to pick its colour. Nothing is drawn when the node has no ports."""
        ports = node_ports.category_ports(node) if node.get("kind") == "category" else node_ports.node_ports(node)
        if not ports:
            return
        row = tk.Frame(box, bg=BLOCK_BG)
        self._zpack(row, fill=tk.X, padx=8, pady=(6, 0))
        left = tk.Frame(row, bg=BLOCK_BG)
        left.pack(side=tk.LEFT, anchor="n")
        right = tk.Frame(row, bg=BLOCK_BG)
        right.pack(side=tk.RIGHT, anchor="n")
        box._in_port_lines = []
        for p in ports:
            line = tk.Frame(left if p["side"] == "in" else right, bg=BLOCK_BG)
            line.pack(anchor="w" if p["side"] == "in" else "e")
            if p["side"] == "in":
                box._in_port_lines.append((p["name"], line))
            dot = tk.Label(line, text="\u25cf", bg=BLOCK_BG, fg=p["color"], font=self._zfont(11, "bold"), cursor="hand2")
            name = tk.Label(line, text=p.get("label", p["name"]), bg=BLOCK_BG, fg="#bbbbbb", font=self._zfont(9))
            # a category's port belongs to a node inside it: that node is the
            # real source of a drag and the owner of the port colour
            owner = p.get("src") or node["id"]
            if p["side"] == "in":
                dot.pack(side=tk.LEFT)
                self._zpack(name, side=tk.LEFT, padx=(2, 0))
            else:
                self._zpack(name, side=tk.LEFT, padx=(0, 2))
                dot.pack(side=tk.LEFT)
            if p["side"] == "out" and ("func_call" in self.blocks or "print_output" in self.blocks):
                # drag = pass this node's result into another node;
                # a plain click still opens the colour menu
                dot.configure(cursor="crosshair")
                dot.bind("<ButtonPress-1>", lambda e, nid=node["id"], n=p["name"], o=owner: self._oport_press(e, nid, n, owner=o))
                dot.bind("<B1-Motion>", self._port_motion)
                dot.bind("<ButtonRelease-1>", self._port_release)
            else:
                # a click opens the colour menu; on an input dot a drag picks up the wire ending at this node (ui_wirepick)
                dot.bind(
                    "<ButtonPress-1>",
                    lambda e, box=node["id"], nid=owner, s=p["side"], n=p["name"]: self._port_dot_press(e, box, nid, s, n),
                )
                dot.bind("<B1-Motion>", self.wire_pick_motion)
                dot.bind("<ButtonRelease-1>", self.wire_pick_release)

    def _port_dot_press(self, e, box_id, owner, side, name):
        """A press on a port dot that has nothing to drag: its colour menu, at once. On an input dot of a node a call
        wire ends at: a drag picks that wire up, and only a click (no movement) opens the menu."""

        def menu():
            return self._popup(self.build_port_color_menu(owner, side, name), e)

        source = self.incoming_call_source(box_id) if side == "in" else None
        if source is None:
            return menu()
        self.wire_pick_press(e, source, box_id, click=menu)
        return None

    def _oport_press(self, e, source_id, port_name, owner=None):
        """Start a data-direction wire: from this node's output port to the
        node that should USE its result (the call is added to that node).
        `owner` = the node inside a category that really owns the port (the
        wire is drawn from the category's box, the call comes from `owner`)."""
        self._port_press(e, source_id)
        self._wire_drag_owner = owner
        if self._wire_drag_source is not None:
            self._wire_drag_mode = ("out", port_name)
            self._oport_press_xy = (e.x_root, e.y_root)

    def _input_port_at(self, target_id, x_root, y_root):
        """Name of the target node's INPUT port under the screen point, or None."""
        pair = self._fileview_boxes.get(target_id)
        if pair is None:
            return None
        for name, line in getattr(pair[1], "_in_port_lines", []):
            try:
                x, y = line.winfo_rootx(), line.winfo_rooty()
                w, h = line.winfo_width(), line.winfo_height()
            except tk.TclError:
                continue
            if x <= x_root <= x + w and y <= y_root <= y + h:
                return name
        return None

    def _highlight_input_port(self, node_id, name):
        """Cyan background on one input port line while a wire hovers it."""
        prev = getattr(self, "_in_port_hl", None)
        if prev is not None:
            try:
                prev.configure(bg=BLOCK_BG)
                for ch in prev.winfo_children():
                    ch.configure(bg=BLOCK_BG)
            except tk.TclError:
                pass
        self._in_port_hl = None
        pair = self._fileview_boxes.get(node_id) if node_id else None
        if pair is None or name is None:
            return
        for n, line in getattr(pair[1], "_in_port_lines", []):
            if n == name:
                line.configure(bg="#1f4b52")
                for ch in line.winfo_children():
                    ch.configure(bg="#1f4b52")
                self._in_port_hl = line

    def add_port_wire(self, source_id, target_id, input_name=None, output_name=None):
        """Output port dropped on another node: add to the TARGET node the
        ready-made call of the source's function. If the source returns
        values the call is stored in variables named like its output
        ports ("approved, declined = verify(username, password)");
        otherwise it is a plain call. The wire is derived as always
        (target calls source), never stored."""
        tab = self.tabs[self.active_tab_index]
        source = find_node_by_id(tab["nodes"], source_id)
        target = find_node_by_id(tab["nodes"], target_id)
        if source is None or target is None:
            return False
        inputs, outputs = node_ports.node_interface(source)
        if not node_ports.has_function(source):
            return self._add_variable_use(source, target, outputs, input_name, output_name)
        call = {"name": source["name"], "args": ", ".join(inputs)}
        names = [n for n in outputs if n.isidentifier() and not keyword.iskeyword(n)]
        multi_ok = getattr(self, "current_language", None) in ("python", "go")
        target_inputs = node_ports.node_interface(target)[0]
        if (
            input_name in target_inputs
            and input_name.isidentifier()
            and not keyword.iskeyword(input_name)
            and len(names) == len(outputs)
            and "assign_variable" in self.blocks
            and (len(outputs) == 1 or multi_ok)
        ):
            # dropped on a specific input port: the value lands in a variable
            # named like that port ("password = gen_pw()"); with several
            # outputs the dragged one is renamed, the others keep their names
            if len(outputs) == 1 or output_name not in outputs:
                names = [input_name] if len(outputs) == 1 else names
            else:
                names = [input_name if n == output_name else n for n in outputs]
        if "assign_variable" in self.blocks and names and len(names) == len(outputs) and (len(names) == 1 or multi_ok):
            target["blocks"].append(
                ("assign_variable", {"variable": ", ".join(names), "value": {"_nested_block": "func_call", "_nested_params": call}})
            )
        else:
            target["blocks"].append(("func_call", call))
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        return True

    def _add_variable_use(self, source, target, outputs, input_name, output_name):
        """Output port of a node WITHOUT a function = a variable its code
        assigns. Dropped on a node, the target gets a print of it (change it
        however you like); dropped on a specific input port it gets
        "<input> = <variable>". The variable is visible there because nodes
        run in order in one file - keep the source's run order lower."""
        var = output_name if output_name in outputs else (outputs[0] if outputs else None)
        if var is None:
            return False
        target_inputs = node_ports.node_interface(target)[0]
        if (
            input_name in target_inputs
            and input_name != var
            and input_name.isidentifier()
            and not keyword.iskeyword(input_name)
            and "assign_variable" in self.blocks
        ):
            target["blocks"].append(("assign_variable", {"variable": input_name, "value": var}))
        elif "print_output" in self.blocks:
            target["blocks"].append(("print_output", {"value": var}))
        else:
            return False
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        return True

    def build_port_color_menu(self, node_id, side, name):
        menu = self._new_menu(self)
        for label, col in node_ports.PORT_COLORS:
            menu.add_command(label=label, foreground=col, command=lambda c=col: self.set_port_color(node_id, side, name, c))
        menu.add_separator()
        menu.add_command(label="Automatic", command=lambda: self.set_port_color(node_id, side, name, None))
        return menu

    def set_port_color(self, node_id, side, name, color):
        tab = self.tabs[self.active_tab_index]
        node = find_node_by_id(tab["nodes"], node_id)
        if node is None:
            return
        node_ports.set_port_color(node, side, name, color)
        self.mark_active_tab_dirty()
        self.refresh_workspace()

    def _canvas_screen_from_event(self, e):
        """Mouse event -> canvas (screen-scale) coordinates, accounting for
        scroll offset. canvasx/canvasy expect a position relative to the
        canvas widget itself, so root coordinates are translated first."""
        rel_x = e.x_root - self.workspace_canvas.winfo_rootx()
        rel_y = e.y_root - self.workspace_canvas.winfo_rooty()
        return self.workspace_canvas.canvasx(rel_x), self.workspace_canvas.canvasy(rel_y)

    def _canvas_coords_from_event(self, e):
        """Same point in MODEL units (what nodes/files store as canvas_x/y):
        on the zoomable layers that is the screen point divided by the zoom."""
        x, y = self._canvas_screen_from_event(e)
        z = self.canvas_zoom if getattr(self, "view_mode", None) in ("files", "file") else 1.0
        return x / z, y / z

    def _port_press(self, e, source_id):
        """Phase C3: start dragging a wire from source_id's output port.
        Draws a temporary dashed line that follows the mouse until
        release; the real wire only gets created (as a func_call block
        inserted into the source node) if release lands on a valid
        target box - see _port_release."""
        tab = self.tabs[self.active_tab_index]
        src_node = find_node_by_id(tab["nodes"], source_id)
        wid_pair = self._fileview_boxes.get(source_id)
        if src_node is None or wid_pair is None:
            return
        _, src_widget = wid_pair
        sw = src_widget.winfo_width() or 220
        sh = src_widget.winfo_height() or 70
        x0 = src_node["canvas_x"] * self.canvas_zoom + sw
        y0 = src_node["canvas_y"] * self.canvas_zoom + sh / 2

        self._wire_drag_source = source_id
        self._wire_drag_start = (x0, y0)
        self._wire_drag_temp_id = self.workspace_canvas.create_line(
            x0, y0, x0, y0, fill="#e8a33d", width=2, dash=(5, 3), tags=("wire_drag_temp",)
        )

    def _port_motion(self, e):
        """Redraw the in-progress wire-drag line to follow the mouse,
        and highlight whichever node box (if any) the cursor is
        currently over, so it's clear where releasing would connect
        to. Purely visual - no data changes until _port_release."""
        if self._wire_drag_source is None or self._wire_drag_temp_id is None:
            return
        cx, cy = self._canvas_screen_from_event(e)
        x0, y0 = self._wire_drag_start
        self.workspace_canvas.coords(self._wire_drag_temp_id, x0, y0, cx, cy)

        target_id = self._node_box_at(cx, cy, exclude_id=self._wire_drag_source)
        if target_id != self._wire_drag_hover_id:
            if self._wire_drag_hover_id is not None:
                prev = self._fileview_boxes.get(self._wire_drag_hover_id)
                if prev is not None:
                    prev[1].configure(highlightbackground=DARK_BORDER)
            if target_id is not None:
                cur = self._fileview_boxes.get(target_id)
                if cur is not None:
                    cur[1].configure(highlightbackground="#e8a33d")
            self._wire_drag_hover_id = target_id
        if getattr(self, "_wire_drag_mode", None) is not None:
            self._highlight_input_port(target_id, self._input_port_at(target_id, e.x_root, e.y_root) if target_id else None)

    def _port_release(self, e):
        """Finish a wire-drag: if the mouse was released on top of a
        valid, different function-kind node's box, insert a func_call
        block (targeting that node's name) into the source node's
        top-level blocks - the same underlying data change a user
        adding that block by hand through the palette would produce.
        Always cleans up the temp line/hover highlight regardless of
        whether a connection was actually made."""
        source_id = self._wire_drag_source
        cx, cy = self._canvas_screen_from_event(e) if source_id is not None else (0, 0)

        if self._wire_drag_temp_id is not None:
            self.workspace_canvas.delete(self._wire_drag_temp_id)
            self._wire_drag_temp_id = None
        if self._wire_drag_hover_id is not None:
            hovered = self._fileview_boxes.get(self._wire_drag_hover_id)
            if hovered is not None:
                hovered[1].configure(highlightbackground=DARK_BORDER)
            self._wire_drag_hover_id = None

        target_id = self._node_box_at(cx, cy, exclude_id=source_id) if source_id is not None else None
        self._wire_drag_source = None
        mode = getattr(self, "_wire_drag_mode", None)
        self._wire_drag_mode = None
        if mode is not None:
            # output-port drag: connect to a node, or (a click that never
            # left the dot) open the colour menu; empty canvas = cancel
            self._highlight_input_port(None, None)
            real_source = getattr(self, "_wire_drag_owner", None) or source_id
            self._wire_drag_owner = None
            if target_id is not None:
                self.add_port_wire(real_source, target_id, self._input_port_at(target_id, e.x_root, e.y_root), mode[1])
            else:
                x0, y0 = getattr(self, "_oport_press_xy", (e.x_root, e.y_root))
                if abs(e.x_root - x0) <= 4 and abs(e.y_root - y0) <= 4:
                    self._popup(self.build_port_color_menu(real_source, "out", mode[1]), e)
            return
        if target_id is not None:
            self.add_wire_by_drag(source_id, target_id)
        elif source_id is not None:
            # Dropped on empty canvas: offer to create a node right there.
            z = self.canvas_zoom
            self.show_drop_menu(source_id, (max(0, cx / z), max(0, cy / z)), e.x_root, e.y_root)

    def _node_box_at(self, cx, cy, exclude_id=None, functions_only=True):
        """Return the id of whichever currently-drawn function-kind node
        box contains canvas point (cx, cy), or None. Used both to
        highlight a hover target mid-drag and to resolve the actual
        drop target on release, so the two always agree on hit-testing."""
        tab = self.tabs[self.active_tab_index]
        for node in self.get_current_node_list(tab):
            if node["id"] == exclude_id:
                continue
            if functions_only and node.get("kind", "function") != "function":
                continue
            wid_pair = self._fileview_boxes.get(node["id"])
            if wid_pair is None:
                continue
            _, widget = wid_pair
            nx, ny = node["canvas_x"] * self.canvas_zoom, node["canvas_y"] * self.canvas_zoom
            nw = widget.winfo_width() or 220
            nh = widget.winfo_height() or 70
            if nx <= cx <= nx + nw and ny <= cy <= ny + nh:
                return node["id"]
        return None

    def add_wire_by_drag(self, source_id, target_id, notify=True, record=None):
        """A wire drawn from source to target.

        Target is a FUNCTION node (it defines a function named like itself): insert a func_call
        block (targeting that name) into source's top-level blocks, so the wire is a real call.
        Target is an ordinary node (a chunk of code, nothing to call): a call would be a NameError,
        so the wire only means "run after": target gets the run order right after source.
        Everything drawn afterwards is still derived from the code, same as ever.
        notify=False for a node that was just created for the wire (nothing surprising to explain).
        notify=True also says what was done, with an Undo button (the change is easy to miss: it is a call block
        added to the source node's code). `record` (default: as notify) makes it one Undo step. True when changed."""
        tab = self.tabs[self.active_tab_index]
        source = find_node_by_id(tab["nodes"], source_id)
        target = find_node_by_id(tab["nodes"], target_id)
        if source is None or target is None or source is target:
            return False
        record = notify if record is None else record
        if target.get("kind", "function") == "function" and not node_ports.has_function(target):
            if record:
                self.record_project_undo("Connect nodes")
            if nodes_model.run_after(tab["nodes"], target, source):
                self.mark_active_tab_dirty()
                self.refresh_workspace()
                if notify:
                    self.maybe_notify(
                        "Run order",
                        f"\u2018{target['name']}\u2019 is not a function, so it can't be called. "
                        f"It now runs right after \u2018{source['name']}\u2019 instead (run order {target['order']}).",
                    )
                return True
            if record:
                self.drop_project_undo()
            messagebox.showinfo(
                "Run order",
                f"\u2018{source['name']}\u2019 is not set to run, so \u2018{target['name']}\u2019 "
                "can't be placed after it. Give it a run order number first.",
            )
            return False
        if record:
            self.record_project_undo("Connect nodes")
        source["blocks"].append(("func_call", {"name": target["name"], "args": ""}))
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        if notify:
            self.show_change_bar(
                f"\u2018{source['name']}\u2019 now calls \u2018{target['name']}()\u2019 "
                f"(a call block added at the end of \u2018{source['name']}\u2019). Drag the wire's end away to remove it."
            )
        return True

    def draw_wires(self):
        """Redraw every wire (a derived call-graph edge between two
        function nodes) as a curved connector on workspace_canvas.
        Pure rendering of node['references'] - never mutates it, and
        only draws an edge when both endpoints are boxes actually shown
        at the current file-view depth (a class's internal nodes don't
        draw wires out to their siblings' external callers, etc.).
        Called after every file-view refresh and on every drag motion,
        so wires always track the boxes they connect live."""
        self.workspace_canvas.delete("wire")
        self._wire_kinds_seen = set()
        tab = self.tabs[self.active_tab_index]
        nodes_shown = self.get_current_node_list(tab)
        shown_ids = {n["id"] for n in nodes_shown}

        for node in nodes_shown:
            if node.get("kind", "function") != "function":
                continue
            if not self._wireable(node["id"]):
                continue
            for target_id in node.get("references", []):
                if target_id not in shown_ids or not self._wireable(target_id):
                    continue
                self._draw_one_wire(node["id"], target_id)
            for use in node.get("data_uses", []):
                if use["id"] in shown_ids and self._wireable(use["id"]):
                    self._draw_one_wire(use["id"], node["id"], data_vars=use["vars"])
        for edge in wire_rollup.rolled_edges(nodes_shown):
            self._draw_rolled_wire(edge)
        self._update_wire_legend()
        self.draw_widget_wires()

    def _note_wire_kind(self, kind):
        if not hasattr(self, "_wire_kinds_seen"):
            self._wire_kinds_seen = set()
        self._wire_kinds_seen.add(kind)

    def _update_wire_legend(self):
        """Small key in the bottom-right corner of the canvas: one line sample
        per wire kind drawn right now (solid / dashed / dotted + what it
        means). A dot marks the end the wire points to. Hidden when no wires."""
        entries = wire_kinds.legend_entries(getattr(self, "_wire_kinds_seen", ()))
        legend = getattr(self, "_wire_legend", None)
        if legend is not None:
            legend.destroy()
            self._wire_legend = None
        if not entries:
            return
        legend = tk.Frame(self.workspace_canvas, bg=DARK_BG, highlightthickness=1, highlightbackground=DARK_BORDER)
        for kind, label, st in entries:
            row = tk.Frame(legend, bg=DARK_BG)
            row.pack(anchor="w", padx=6, pady=1)
            sample = tk.Canvas(row, width=34, height=10, bg=DARK_BG, highlightthickness=0)
            sample.create_line(1, 5, 27, 5, fill=st["color"], width=st["width"], dash=st["dash"])
            sample.create_oval(26, 2, 32, 8, fill=st["color"], outline="")
            sample.pack(side="left")
            tk.Label(row, text=label, bg=DARK_BG, fg=DARK_FG, font=("TkDefaultFont", 8)).pack(side="left", padx=(4, 0))
        legend.place(relx=1.0, rely=1.0, x=-8, y=-8, anchor="se")
        self._wire_legend = legend

    def draw_wires_for(self, node_id):
        """Redraw only the wires touching `node_id` (drag-motion fast path).
        Same edge rules as draw_wires(); every other wire is left as is, so
        a drag costs O(that node's edges) instead of O(all edges)."""
        tab = self.tabs[self.active_tab_index]
        nodes_shown = self.get_current_node_list(tab)
        shown_ids = {n["id"] for n in nodes_shown}
        if node_id not in shown_ids or not self._wireable(node_id):
            self.draw_wires()
            return
        edges = []
        for node in nodes_shown:
            if node.get("kind", "function") != "function" or not self._wireable(node["id"]):
                continue
            for target_id in node.get("references", []):
                if target_id not in shown_ids or not self._wireable(target_id):
                    continue
                if node["id"] == node_id or target_id == node_id:
                    edges.append((node["id"], target_id))
        data_edges = []
        for node in nodes_shown:
            if not self._wireable(node["id"]):
                continue
            for use in node.get("data_uses", []):
                if use["id"] in shown_ids and self._wireable(use["id"]) and node_id in (use["id"], node["id"]):
                    data_edges.append((use["id"], node["id"], use["vars"]))
        for source_id, target_id in edges:
            self.workspace_canvas.delete(f"wire_{source_id}_{target_id}")
            self.workspace_canvas.delete(f"wire_{source_id}_{target_id}_end")
        for source_id, target_id, _v in data_edges:
            self.workspace_canvas.delete(f"dwire_{source_id}_{target_id}")
        for source_id, target_id in edges:
            self._draw_one_wire(source_id, target_id)
        for source_id, target_id, names in data_edges:
            self._draw_one_wire(source_id, target_id, data_vars=names)
        for edge in wire_rollup.rolled_edges(nodes_shown):
            if node_id in (edge["src"], edge["dst"]):
                self.workspace_canvas.delete(self._rolled_tag(edge))
                self._draw_rolled_wire(edge)

    @staticmethod
    def _rolled_tag(edge):
        return f"rwire_{edge['src']}_{edge['dst']}_{edge['kind']}"

    def _draw_rolled_wire(self, edge):
        """A wire with an end inside a shown category/class box, drawn to that
        box (wire_rollup.py). Same colour/dash as its kind, one pixel thicker,
        labelled "xN" when it stands for several connections (data: the
        variable names). Derived only - nothing to select or delete."""
        if not self._wireable(edge["src"]) or not self._wireable(edge["dst"]):
            return
        tab = self.tabs[self.active_tab_index]
        src_node = find_node_by_id(tab["nodes"], edge["src"])
        dst_node = find_node_by_id(tab["nodes"], edge["dst"])
        if not src_node or not dst_node:
            return
        src_widget = self._box_pair(edge["src"])[1]
        dst_widget = self._box_pair(edge["dst"])[1]
        z = self.canvas_zoom
        sw = src_widget.winfo_width() or 220
        sh = src_widget.winfo_height() or 70
        dh = dst_widget.winfo_height() or 70
        shift = 8 * z if edge["kind"] == "data" else 0
        x0 = src_node["canvas_x"] * z + sw
        y0 = src_node["canvas_y"] * z + sh / 2 + shift
        x1 = dst_node["canvas_x"] * z
        y1 = dst_node["canvas_y"] * z + dh / 2 + shift
        pull = max(abs(x1 - x0) * 0.5, 40)
        st = wire_kinds.style_for(edge["kind"])
        self._note_wire_kind(edge["kind"])
        tag = self._rolled_tag(edge)
        color = st["color"]
        self.workspace_canvas.create_line(
            *self._bezier_points((x0, y0), (x0 + pull, y0), (x1 - pull, y1), (x1, y1)),
            smooth=True,
            fill=color,
            width=st["width"] + 1,
            dash=st["dash"],
            tags=("fileview", "wire", tag),
        )
        self.workspace_canvas.create_oval(x1 - 4, y1 - 4, x1 + 4, y1 + 4, fill=color, outline="", tags=("fileview", "wire", tag))
        label = ", ".join(edge["vars"]) if edge["kind"] == "data" and edge["vars"] else ""
        if edge["count"] > 1:
            label = (label + " " if label else "") + f"\u00d7{edge['count']}"
        if label:
            if len(label) > 28:
                label = label[:27] + "\u2026"
            self.workspace_canvas.create_text(
                (x0 + x1) / 2,
                (y0 + y1) / 2 - 8,
                text=label,
                fill=color,
                font=("TkDefaultFont", max(7, int(9 * z))),
                tags=("fileview", "wire", tag),
            )

    def _draw_one_wire(self, source_id, target_id, data_vars=None, src_y=None):
        """data_vars given = a DATA wire (dashed blue, labelled with the
        variable names): the producer's variable is read in the target's code.
        Derived only, nothing to select or delete here - change the code."""
        if data_vars is None and src_y is None:  # a window with its widgets open: one wire from each linked dot
            offsets = self.ui_port_offsets(source_id, target_id)
            if offsets:
                for off in offsets:
                    self._draw_one_wire(source_id, target_id, src_y=off)
                return
        _, src_widget = self._box_pair(source_id)
        _, dst_widget = self._box_pair(target_id)
        sw = src_widget.winfo_width() or 220
        sh = src_widget.winfo_height() or 70
        dh = dst_widget.winfo_height() or 70
        tab = self.tabs[self.active_tab_index]
        src_node = find_node_by_id(tab["nodes"], source_id)
        dst_node = find_node_by_id(tab["nodes"], target_id)
        if not src_node or not dst_node:
            return
        z = self.canvas_zoom
        x0 = src_node["canvas_x"] * z + sw
        y0 = src_node["canvas_y"] * z + (sh / 2 if src_y is None else src_y)
        x1 = dst_node["canvas_x"] * z
        y1 = dst_node["canvas_y"] * z + dh / 2
        if data_vars is not None:  # sit a little below a call wire
            y0 += 8 * z
            y1 += 8 * z

        # ComfyUI-style cubic bezier: control points pulled
        # horizontally outward from each endpoint, so the curve leaves
        # and arrives roughly perpendicular to the box edge no matter
        # the relative position of the two boxes (including one
        # stacked directly above/below the other).
        pull = max(abs(x1 - x0) * 0.5, 40)
        p0 = (x0, y0)
        p1 = (x0 + pull, y0)
        p2 = (x1 - pull, y1)
        p3 = (x1, y1)

        self._note_wire_kind("data" if data_vars is not None else (src_node.get("ref_kinds") or {}).get(target_id, "call"))
        if data_vars is not None:
            tag = f"dwire_{source_id}_{target_id}"
            st = wire_kinds.style_for("data")
            color = st["color"]
            self.workspace_canvas.create_line(
                *self._bezier_points(p0, p1, p2, p3),
                smooth=True,
                fill=color,
                width=st["width"],
                dash=st["dash"],
                tags=("fileview", "wire", tag),
            )
            self.workspace_canvas.create_oval(x1 - 4, y1 - 4, x1 + 4, y1 + 4, fill=color, outline="", tags=("fileview", "wire", tag))
            label = ", ".join(data_vars)
            if len(label) > 28:
                label = label[:27] + "…"
            self.workspace_canvas.create_text(
                (x0 + x1) / 2,
                (y0 + y1) / 2 - 8,
                text=label,
                fill=color,
                font=("TkDefaultFont", max(7, int(9 * z))),
                tags=("fileview", "wire", tag),
            )
            return
        tag = f"wire_{source_id}_{target_id}"
        selected = self._fileview_selected_wire == (source_id, target_id)
        kind = (src_node.get("ref_kinds") or {}).get(target_id, "call")
        st = wire_kinds.style_for(kind, selected)
        color, width = st["color"], st["width"]
        self.workspace_canvas.create_line(
            *self._bezier_points(p0, p1, p2, p3), smooth=True, fill=color, width=width, dash=st["dash"], tags=("fileview", "wire", tag)
        )
        branch = (src_node.get("ref_branches") or {}).get(target_id)
        if branch:  # the call only runs inside this if / else
            if len(branch) > 30:
                branch = branch[:29] + "\u2026"
            self.workspace_canvas.create_text(
                (x0 + x1) / 2,
                (y0 + y1) / 2 - 8,
                text=branch,
                fill=color,
                font=("TkDefaultFont", max(7, int(9 * z)), "italic"),
                tags=("fileview", "wire", tag),
            )
        # The dot where the wire meets its box is a handle: drag it off to take the wire away, onto another node to move
        # it (ui_wirepick). It sits just outside the box (the box covers whatever is under it) and has its own tag, so
        # that pressing it does not select the wire, which redraws every wire, before the drag starts.
        end_tag = tag + "_end"
        c = self.workspace_canvas
        c.create_oval(x1 - 9, y1 - 5, x1 + 1, y1 + 5, fill=color, outline="", tags=("fileview", "wire", end_tag))
        c.tag_bind(tag, "<Button-1>", lambda e, s=source_id, t=target_id: self.select_wire(s, t))
        c.tag_bind(tag, "<Double-Button-1>", lambda e, s=source_id, t=target_id: self.delete_wire(s, t))
        c.tag_bind(
            end_tag,
            "<ButtonPress-1>",
            lambda e, s=source_id, t=target_id: self.wire_pick_press(e, s, t, click=lambda: self.select_wire(s, t)),
        )
        c.tag_bind(end_tag, "<Double-Button-1>", lambda e, s=source_id, t=target_id: self.delete_wire(s, t))
        c.tag_bind(end_tag, "<Enter>", lambda e: c.configure(cursor="hand2"))
        c.tag_bind(end_tag, "<Leave>", lambda e: c.configure(cursor=""))

    def _bezier_points(self, p0, p1, p2, p3, segments=24):
        """Flatten a cubic bezier into a polyline for Canvas's own
        smooth=True line drawing (Tkinter has no native bezier item)."""
        pts = []
        for i in range(segments + 1):
            t = i / segments
            mt = 1 - t
            x = (mt**3) * p0[0] + 3 * (mt**2) * t * p1[0] + 3 * mt * (t**2) * p2[0] + (t**3) * p3[0]
            y = (mt**3) * p0[1] + 3 * (mt**2) * t * p1[1] + 3 * mt * (t**2) * p2[1] + (t**3) * p3[1]
            pts.extend([x, y])
        return pts

    def select_wire(self, source_id, target_id):
        """Single-click a wire to highlight it (orange, thicker) -
        purely visual feedback that a specific call edge is what a
        follow-up double-click would delete."""
        self._fileview_selected_wire = (source_id, target_id)
        self.draw_wires()

    def delete_wire(self, source_id, target_id):
        """Double-clicking a drawn wire removes the underlying
        func_call block from the source node - never the reverse (the
        wire itself is never hand-editable, only what produces it is).
        If the source calls the target more than once, this removes
        just the first matching func_call found; the wire stays drawn
        until every call to that target is gone, matching one
        double-click removing one edge's worth of calls at a time."""
        tab = self.tabs[self.active_tab_index]
        source = find_node_by_id(tab["nodes"], source_id)
        target = find_node_by_id(tab["nodes"], target_id)
        if not source or not target:
            return
        if not self._calls_removable(source, target):
            self._say_not_removable(source, target)
            return
        self.record_project_undo("Remove wire")
        self.remove_first_func_call_targeting(source["blocks"], target["name"])
        self._fileview_selected_wire = None
        self.mark_active_tab_dirty()
        self.refresh_workspace()
        self.show_change_bar(f"\u2018{source['name']}\u2019 no longer calls \u2018{target['name']}\u2019.")

    def remove_first_func_call_targeting(self, block_list, target_name):
        """Recursively find and remove the first func_call block (at
        any nesting depth, including inside a container block's
        _children) whose name matches target_name. Returns True if
        something was removed. Mirrors iter_all_blocks_recursive's
        traversal order so "first" is well-defined and matches what a
        user would read top-to-bottom in the block editor."""
        for i, (block_id, params) in enumerate(block_list):
            if block_id == "func_call" and (params.get("name") or "").strip() == target_name:
                del block_list[i]
                return True
        for block_id, params in block_list:
            module = self.blocks.get(block_id)
            if module and get_block_attr(module, "is_container", False):
                if self.remove_first_func_call_targeting(params.get("_children", []), target_name):
                    return True
        return False

    def _update_fileview_scrollregion(self):
        """Size workspace_canvas's scrollregion to whatever the
        freeform boxes/wires currently occupy, so dragging a node far
        out lets the existing scrollbar reach it instead of clipping
        it. Pan/zoom proper is deferred (see handoff carry-forward
        item 1) - this first pass reuses the plain vertical/horizontal
        scrollbar machinery already in place for the block editor."""
        self.workspace_canvas.configure(confine=False)  # the Blocks layer confines it; here it pans freely
        bbox = self.workspace_canvas.bbox("fileview")
        if self._ghosts():  # unbuilt boxes still count: the region comes from the model
            z = self.canvas_zoom
            tab = self.tabs[self.active_tab_index]
            far = [
                (n["canvas_x"] + (n.get("canvas_w") or NODE_W), n["canvas_y"] + (n.get("canvas_h") or 110))
                for n in self.get_current_node_list(tab)
                if "canvas_x" in n
            ]
            if far:
                mx, my = max(p[0] for p in far) * z, max(p[1] for p in far) * z
                bbox = (0, 0, max(mx, bbox[2] if bbox else 0), max(my, bbox[3] if bbox else 0))
        if bbox:
            x0, y0, x1, y1 = bbox
            self.workspace_canvas.configure(scrollregion=(0, 0, x1 + 60, y1 + 60))
        else:
            self.workspace_canvas.configure(scrollregion=self.workspace_canvas.bbox("all"))

    def assign_default_tab_canvas_positions(self):
        """Files-layer equivalent of assign_default_canvas_positions():
        give any tab without a stored canvas position a sensible
        default grid slot (3 per row), never overwriting a position
        the user has already dragged a file box to."""
        col_width, row_height = 260, 150
        start_x, start_y = 30, 20
        per_row = 3
        for idx, tab in enumerate(self.tabs):
            if "canvas_x" not in tab or "canvas_y" not in tab:
                row, col = divmod(idx, per_row)
                tab["canvas_x"] = start_x + col * col_width
                tab["canvas_y"] = start_y + row * row_height

    # ---- left-drag panning (ComfyUI style), all layers -----------------

    def install_canvas_pan(self):
        """Hold left mouse on EMPTY canvas and drag to move the view.
        Boxes, blocks and wires are separate widgets/items, so a press on
        them never starts a pan. The canvas is unconfined and its
        scrollregion grows to include wherever you pan to."""
        c = self.workspace_canvas
        c.configure(confine=False)
        self._pan_active = False
        self.bind_all("<ButtonPress-1>", self._on_any_press, add="+")
        for w in (c, self.workspace_frame):
            w.bind("<ButtonPress-1>", self._pan_press, add="+")
            w.bind("<B1-Motion>", self._pan_motion, add="+")
            w.bind("<ButtonRelease-1>", self._pan_release, add="+")
        c.bind("<B1-Motion>", self.wire_pick_motion, add="+")  # a wire carried off by its end (ui_wirepick)
        c.bind("<ButtonRelease-1>", self.wire_pick_release, add="+")

    def _on_any_press(self, e):  # noqa: D401
        """Click-away closes the wire-drop menu - but a click ON the menu
        (one of its entries or a cascade) must not, or the entry's command
        never runs (the menu is unposted before the button is released)."""
        widget = getattr(e, "widget", None)
        if isinstance(widget, str):  # Tk hands over only a path name for a widget Python does not know (a combobox popdown)
            widget = None
        if isinstance(widget, tk.Menu):
            return
        # The press that OPENED a menu (a top-bar menu button, the Run arrow) reaches this
        # handler right after the menu is posted; closing it here made those menus flash and vanish.
        if widget is not None and widget.winfo_class() == "Menubutton":
            return
        if time.monotonic() - getattr(self, "_popup_born", 0.0) < 0.35:
            return
        self._dismiss_popup()

    def _pan_press(self, e):
        self._pan_active = False
        c = self.workspace_canvas
        rx, ry = e.x_root - c.winfo_rootx(), e.y_root - c.winfo_rooty()
        self._pan_active = False
        self._pan_moved = False
        if e.widget is c:
            x, y = c.canvasx(rx), c.canvasy(ry)
            if self._pan_blocking_items(x, y):
                return
        c.scan_mark(rx, ry)
        self._pan_last = (rx, ry)
        self._pan_active = True
        c.configure(cursor="fleur")

    def _pan_motion(self, e):
        if not getattr(self, "_pan_active", False):
            return
        self._pan_moved = True
        c = self.workspace_canvas
        self._pan_last = (e.x_root - c.winfo_rootx(), e.y_root - c.winfo_rooty())
        c.scan_dragto(*self._pan_last, gain=1)
        vx0, vy0 = c.canvasx(0), c.canvasy(0)
        vx1, vy1 = c.canvasx(c.winfo_width()), c.canvasy(c.winfo_height())
        try:
            sx0, sy0, sx1, sy1 = [float(v) for v in str(c.cget("scrollregion")).split()]
        except ValueError:
            sx0, sy0, sx1, sy1 = vx0, vy0, vx1, vy1
        c.configure(scrollregion=(min(sx0, vx0), min(sy0, vy0), max(sx1, vx1), max(sy1, vy1)))

    def _pan_release(self, e):
        if getattr(self, "_pan_active", False):
            self._pan_active = False
            self.workspace_canvas.configure(cursor="")
            if not getattr(self, "_pan_moved", False):
                self.clear_node_selection()  # plain click on empty canvas
