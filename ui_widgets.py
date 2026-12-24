# Blockliner: ui_widgets.py - https://github.com/somore100/Blockliner
# Copyright (c) 2026-2027 somore100 (original author)
# SPDX-License-Identifier: PolyForm-Shield-1.0.0
"""Reusable widgets: palette item, block widget, expression slot."""

import tkinter as tk
from tkinter import ttk
import block_look
import block_zoom
from ui_common import (
    BLOCK_BG,
    BLOCK_HOVER,
    CATEGORY_COLORS,
    DIVIDER_COLORS,
    DARK_BG,
    DARK_ACCENT,
    DARK_BORDER,
    DARK_FG,
    DARK_HOVER,
    DARK_PANEL,
    get_block_attr,
    safe_grab_set,
)


class PaletteBlockItem(tk.Frame):
    """Block item in palette - click to add"""

    def __init__(self, parent, block_module, on_add, can_drop=None, on_drop=None, drag_feedback=None):
        super().__init__(parent, bg=DARK_PANEL, cursor="hand2", relief=tk.FLAT)
        self.block_module = block_module
        self.on_add = on_add
        # can_drop(x_root, y_root) -> bool says whether a drag released
        # there should add the block; without it, dragging never adds.
        self.can_drop = can_drop
        # on_drop(block_module, x_root, y_root): called instead of on_add
        # when a drag is released over a valid target, so the app can
        # insert at the drop position. drag_feedback(x_root, y_root) while
        # dragging over a valid target, drag_feedback(None, None) to clear.
        self.on_drop = on_drop
        self.drag_feedback = drag_feedback

        # Handle both dict (custom blocks) and module objects
        category = get_block_attr(block_module, "category", "Basic")
        display_name = get_block_attr(block_module, "display_name", "Unknown")
        description = get_block_attr(block_module, "block_ui_description", {}).get("description", "")

        self.color = CATEGORY_COLORS.get(category, "#ffffff")
        colorful = block_look.colorful()
        # "Plain": a dark row with a color stripe. "Colorful": a card in the category color with an icon.
        self.base = self.color if colorful else DARK_PANEL
        self.hover = block_look.mix(self.color, "#ffffff", 0.75) if colorful else DARK_HOVER
        ink = block_look.text_on(self.color) if colorful else DARK_FG
        quiet = block_look.mix(ink, self.color, 0.7) if colorful else "#888888"
        self.pack_options = {"pady": 4, "padx": 8} if colorful else {"pady": 1}
        self.configure(bg=self.base)

        if colorful:
            icon = tk.Label(self, text=block_look.icon(category), bg=self.base, fg=ink, font=("Segoe UI", 14), width=2)
            icon.pack(side=tk.LEFT, padx=(6, 0))
        else:
            icon = None
            tk.Frame(self, bg=self.color, width=4).pack(side=tk.LEFT, fill=tk.Y)

        # Block info
        info_frame = tk.Frame(self, bg=self.base)
        info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=8, pady=9 if colorful else 6)

        self.name_label = tk.Label(
            info_frame, text=display_name, bg=self.base, fg=ink, font=("Segoe UI", 10 if colorful else 9, "bold"), anchor="w"
        )
        self.name_label.pack(anchor="w")

        if description:
            self.desc_label = tk.Label(
                info_frame,
                text=description[:50] + "..." if len(description) > 50 else description,
                bg=self.base,
                fg=quiet,
                font=("Segoe UI", 8),
                anchor="w",
                justify=tk.LEFT,
                wraplength=165 if colorful else 180,
            )
            self.desc_label.pack(anchor="w")

        # Add button
        add_btn = tk.Label(self, text="＋", bg=self.base, fg=ink if colorful else self.color, font=("Segoe UI", 14, "bold"), cursor="hand2")
        add_btn.pack(side=tk.RIGHT, padx=8)
        self.add_button = add_btn  # the guided tour points at it

        # Bind events: a plain click still adds the block; pressing and
        # dragging past a small threshold drags it onto the workspace
        # instead (see _drag_motion/_drag_release).
        self._drag = None
        self._ghost = None
        self._press_xy = None
        widgets = [self, add_btn, self.name_label]
        if description:
            widgets.append(self.desc_label)
        if icon is not None:
            widgets.append(icon)
        for w in widgets:
            w.bind("<ButtonPress-1>", self._drag_press)
            w.bind("<B1-Motion>", self._drag_motion)
            w.bind("<ButtonRelease-1>", self._drag_release)

        self.bind("<Enter>", self.on_hover)
        self.bind("<Leave>", self.on_leave)

    def _drag_press(self, e):
        self._press_xy = (e.x_root, e.y_root)
        self._drag = False

    def _drag_motion(self, e):
        if self._press_xy is None:
            return
        if not self._drag:
            if abs(e.x_root - self._press_xy[0]) <= 5 and abs(e.y_root - self._press_xy[1]) <= 5:
                return
            self._drag = True
            self._make_ghost()
        ok = bool(self.can_drop and self.can_drop(e.x_root, e.y_root))
        if self.drag_feedback:
            self.drag_feedback(*((e.x_root, e.y_root) if ok else (None, None)))
        if self._ghost is not None:
            name = get_block_attr(self.block_module, "display_name", "Block")
            self._ghost_label.config(
                text=name if ok else "\u2715  " + name, bg=self.color if ok else "#555555", fg="#000000" if ok else "#dddddd"
            )
            self._ghost.geometry(f"+{e.x_root + 14}+{e.y_root + 10}")

    def _drag_release(self, e):
        was_drag = self._drag
        self._drag = False
        self._press_xy = None
        self._destroy_ghost()
        if self.drag_feedback:
            self.drag_feedback(None, None)
        if not was_drag:
            self.on_add(self.block_module)
            return
        if self.can_drop and self.can_drop(e.x_root, e.y_root):
            if self.on_drop:
                self.on_drop(self.block_module, e.x_root, e.y_root)
            else:
                self.on_add(self.block_module)

    def _make_ghost(self):
        try:
            ghost = tk.Toplevel(self)
            ghost.overrideredirect(True)
            ghost.attributes("-topmost", True)
            try:
                ghost.attributes("-alpha", 0.85)
            except tk.TclError:
                pass
            self._ghost_label = tk.Label(
                ghost,
                text=get_block_attr(self.block_module, "display_name", "Block"),
                bg=self.color,
                fg="#000000",
                font=("Segoe UI", 10, "bold"),
                padx=14,
                pady=6,
            )
            self._ghost_label.pack()
            self._ghost = ghost
        except tk.TclError:
            self._ghost = None

    def _destroy_ghost(self):
        if self._ghost is not None:
            try:
                self._ghost.destroy()
            except tk.TclError:
                pass
        self._ghost = None

    def _paint(self, color):
        def walk(widget):
            widget.configure(bg=color)
            for child in widget.winfo_children():
                if isinstance(child, (tk.Frame, tk.Label)) and child.winfo_width() > 4:  # not the color stripe
                    walk(child)

        walk(self)

    def on_hover(self, event):
        self.configure(relief=tk.RAISED)
        self._paint(self.hover)

    def on_leave(self, event):
        self.configure(relief=tk.FLAT)
        self._paint(self.base)


class BlockWidget(tk.Frame):
    """Visual representation of a block in the workspace. Also renders
    container blocks (like If) with a nested, indented body of child
    BlockWidgets and a way to add more blocks into that body."""

    def __init__(self, parent, block_id, block_module, params, index, container_list, app):
        # The outline is always 3 px thick (only its colour changes on hover/selection): a thickness that
        # changed on hover moved the layout under a resting pointer, which flickered forever.
        super().__init__(parent, bg=BLOCK_BG, highlightthickness=3, highlightbackground=DARK_BORDER, relief=tk.RAISED)
        self.block_id = block_id
        self.block_module = block_module
        self.params = params if isinstance(params, dict) else {}
        self.index = index
        self.container_list = container_list
        self.app = app
        self.mark_color = (
            None  # an outline colour set from outside (red for an error, amber for the eyedropper); hover and selection keep it
        )

        self.is_container = get_block_attr(block_module, "is_container", False)
        self.is_collapsed = bool(self.params.get("_collapsed", False))

        # Get category color
        category = get_block_attr(block_module, "category", "Basic")
        self.category_color = CATEGORY_COLORS.get(category, "#ffffff")
        self._take_look()

        self.create_widgets()
        self.bind("<Enter>", self.on_hover)
        self.bind("<Leave>", self.on_leave)
        self.refresh_selection_border()

        # Drag-reorder: only top-level blocks (a nested block keeps its
        # own up/down buttons). Grab anywhere except buttons and nested
        # blocks; a press that never moves past the threshold does nothing.
        self._drag_press_xy = None
        self._dragging = False
        if self.container_list is getattr(app, "project_blocks", None):
            self._bind_drag_tree(self)

    def _take_look(self):
        """Body and outline colors for the chosen look (the header is in the category color either way)."""
        colorful = block_look.colorful()
        self.body_bg = block_look.mix(self.category_color, BLOCK_BG, 0.28) if colorful else BLOCK_BG
        self.hover_bg = block_look.mix(self.category_color, BLOCK_BG, 0.4) if colorful else BLOCK_HOVER
        self.idle_outline = self.category_color if colorful else DARK_BORDER
        self.configure(bg=self.body_bg, highlightbackground=self.idle_outline)

    def _f(self, family, size, *style):
        """A font tuple at the Blocks layer's current zoom."""
        return (family, block_zoom.scaled_font_size(size, getattr(self.app, "block_scale", 1.0)), *style)

    def _px(self, px):
        return block_zoom.scaled_px(px, getattr(self.app, "block_scale", 1.0))

    def display_number(self):
        """The number in the header. Normally index + 1; in the Open-together
        view the separator rows are not blocks, so top-level numbers skip them."""
        app = self.app
        if self.container_list is getattr(app, "project_blocks", None) and getattr(app, "multi_active", None) and app.multi_active():
            return app.block_number_at(self.index)
        return self.index + 1

    def _bind_drag_tree(self, widget):
        widget.bind("<ButtonPress-1>", self._reorder_press, add="+")
        widget.bind("<B1-Motion>", self._reorder_motion, add="+")
        widget.bind("<ButtonRelease-1>", self._reorder_release, add="+")
        for child in widget.winfo_children():
            if isinstance(child, (tk.Button, BlockWidget)):
                continue
            self._bind_drag_tree(child)

    def _reorder_press(self, e):
        self._drag_press_xy = (e.x_root, e.y_root)
        self._dragging = False

    def _reorder_motion(self, e):
        if self._drag_press_xy is None:
            return
        if not self._dragging:
            if abs(e.x_root - self._drag_press_xy[0]) <= 5 and abs(e.y_root - self._drag_press_xy[1]) <= 5:
                return
            self._dragging = True
            self.configure(highlightbackground=DARK_ACCENT, highlightthickness=3)
        self.app.block_drag_feedback(self.index, e.x_root, e.y_root)

    def _reorder_release(self, e):
        was_drag = self._dragging
        self._dragging = False
        self._drag_press_xy = None
        if not was_drag:
            self.app.select_block(self.index, self.container_list, state=getattr(e, "state", 0))
            return
        self.app.block_drag_feedback(self.index, None, None)
        self.on_leave(None)
        self.app.drop_block_reorder(self.index, e.x_root, e.y_root)

    def toggle_collapsed(self):
        self.params["_collapsed"] = not self.is_collapsed
        self.app.refresh_workspace()

    def _create_divider(self):
        """A divider is one slim coloured line with its title on it and the usual buttons."""
        color = DIVIDER_COLORS.get(str(self.params.get("color", "yellow")), DIVIDER_COLORS["yellow"])
        self.category_color = color  # hover outline and buttons follow the line
        self._take_look()
        line = tk.Frame(self, bg=color, height=self._px(26))
        line.pack(fill=tk.X, padx=2, pady=2)
        line.pack_propagate(False)
        title = str(self.params.get("title", "")).strip() or "Divider"
        tk.Label(line, text=f"\u2500\u2500 {title}", bg=color, fg="#000000", anchor="w", font=self._f("Segoe UI", 10, "bold")).pack(
            side=tk.LEFT, padx=(10, 4), fill=tk.X, expand=True
        )
        self._build_tools(line, color)

    def _build_tools(self, bar, color):
        """Delete, edit and move buttons. They are placed over the right end of the header only while the block is
        hovered or selected (see sync_tools), so a column of blocks stays quiet and no name is squeezed."""
        self.tools = tk.Frame(bar, bg=color)
        cfg = {"bg": color, "fg": "#000000", "relief": tk.FLAT, "highlightthickness": 0, "width": 2, "cursor": "hand2"}
        tk.Button(self.tools, text="\u25b2", font=self._f("Segoe UI", 8), command=self._move_up, **cfg).pack(side=tk.RIGHT, padx=1)
        tk.Button(self.tools, text="\u25bc", font=self._f("Segoe UI", 8), command=self._move_down, **cfg).pack(side=tk.RIGHT, padx=1)
        tk.Button(self.tools, text="\u270e", font=self._f("Segoe UI", 10), command=self._edit, **cfg).pack(side=tk.RIGHT, padx=2)
        tk.Button(self.tools, text="\u2715", font=self._f("Segoe UI", 10, "bold"), command=self._delete, **cfg).pack(side=tk.RIGHT, padx=2)

    def sync_tools(self):
        tools = getattr(self, "tools", None)
        if tools is None:
            return
        hovered = getattr(self.app, "is_block_hovered", None)
        selected = getattr(self.app, "is_block_selected", None)
        if (hovered and hovered(self)) or (selected and selected(self.index, self.container_list)):
            tools.place(relx=1.0, rely=0.5, x=-4, anchor="e")
            tools.lift()
        else:
            tools.place_forget()

    def create_widgets(self):
        if get_block_attr(self.block_module, "style", None) == "divider":
            self._create_divider()
            return
        # Header with block name and buttons
        colorful = block_look.colorful()
        header = tk.Frame(self, bg=self.category_color, height=self._px(38 if colorful else 32))
        header.pack(fill=tk.X, padx=2, pady=2)
        header.pack_propagate(False)

        # Block index number
        tk.Label(
            header, text=f"{self.display_number()}", bg=self.category_color, fg="#000000", font=self._f("Segoe UI", 9, "bold"), width=3
        ).pack(side=tk.LEFT, padx=(8, 4))

        # Collapse/expand toggle - lets a big block (especially a
        # container with a long body, or eventually a function
        # definition) shrink down to just its header row.
        collapse_btn = tk.Button(
            header,
            text=("\u25b6" if self.is_collapsed else "\u25bc"),
            font=self._f("Segoe UI", 8),
            bg=self.category_color,
            fg="#000000",
            relief=tk.FLAT,
            highlightthickness=0,
            width=2,
            cursor="hand2",
            command=self.toggle_collapsed,
        )
        collapse_btn.pack(side=tk.LEFT, padx=(0, 2))
        if colorful:
            category = get_block_attr(self.block_module, "category", "Basic")
            tk.Label(header, text=block_look.icon(category), bg=self.category_color, fg="#000000", font=self._f("Segoe UI", 13)).pack(
                side=tk.LEFT
            )

        # Block name (with optional nickname). When a nickname is set,
        # it's shown as the PRIMARY label, not the type name - a
        # nickname exists specifically to explain what an otherwise
        # opaque block actually does (e.g. a raw C block containing
        # "sizeof(numbers) / sizeof(numbers[0])" nicknamed "calculates
        # how many elements the array contains"), so it needs to be
        # what a user's eye lands on first, not buried after the type.
        base_name = get_block_attr(self.block_module, "display_name", "Unknown")
        nickname = self.params.get("_nickname", "").strip()
        prefix = "\U0001f9e9 " if self.is_container else ""

        name_label = tk.Label(header, bg=self.category_color, fg="#000000", anchor="w")
        name_label.pack(side=tk.LEFT, padx=4, fill=tk.X, expand=True)

        if nickname:
            name_label.config(text=f'{prefix}{nickname}', font=self._f("Segoe UI", 10, "bold"))
            # Small secondary tag showing the underlying block type, so
            # the type is still visible on a glance/hover - just not
            # competing with the nickname for attention.
            tk.Label(header, text=f"({base_name})", bg=self.category_color, fg="#3a3a3a", font=self._f("Segoe UI", 8)).pack(
                side=tk.LEFT, padx=(0, 4)
            )
        else:
            name_label.config(text=f'{prefix}{base_name}', font=self._f("Segoe UI", 10, "bold"))

        self._build_tools(header, self.category_color)

        if self.is_collapsed:
            return

        # Parameters display
        visible_params = {k: v for k, v in self.params.items() if not k.startswith("_")}
        if visible_params:
            params_frame = tk.Frame(self, bg=self.body_bg)
            params_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

            for name, value in visible_params.items():
                param_row = tk.Frame(params_frame, bg=self.body_bg)
                param_row.pack(fill=tk.X, pady=2)

                tk.Label(
                    param_row,
                    text=f"{name}:",
                    bg=self.body_bg,
                    fg="#d0d0d0" if colorful else "#888888",
                    font=self._f("Consolas", 9),
                    anchor="w",
                    width=15,
                ).pack(side=tk.LEFT)

                # Truncate long values
                display_value = str(value)
                if "\n" in display_value:  # several lines (a docstring, a long call): first line + count
                    first, _sep, rest = display_value.partition("\n")
                    display_value = f"{first[:30]}  \u23ce +{rest.count(chr(10)) + 1} lines"
                if len(display_value) > 40:
                    display_value = display_value[:37] + "..."

                bubble = colorful and display_value != ""
                tk.Label(
                    param_row,
                    text=display_value,
                    bg="#ffffff" if bubble else self.body_bg,
                    fg="#111111" if bubble else DARK_FG,
                    font=self._f("Consolas", 9, "bold"),
                    anchor="w",
                    padx=8 if bubble else 1,
                ).pack(side=tk.LEFT, padx=4)

        if self.is_container:
            self._build_body()

    def _build_body(self):
        """Render this container's nested child blocks, indented, plus
        a button to add more - recursion happens naturally since each
        child is itself a full BlockWidget, which builds its own body
        the same way if it's also a container."""
        children_list = self.params.setdefault("_children", [])

        body_outer = tk.Frame(self, bg=self.body_bg)
        body_outer.pack(fill=tk.X, padx=(28, 8), pady=(0, 8))

        tk.Label(
            body_outer,
            text="Body:",
            bg=self.body_bg,
            fg="#d0d0d0" if block_look.colorful() else "#888888",
            font=self._f("Segoe UI", 8, "bold"),
        ).pack(anchor="w")

        body_frame = tk.Frame(body_outer, bg=DARK_BG, highlightthickness=1, highlightbackground=DARK_BORDER)
        body_frame.pack(fill=tk.X, pady=(2, 4))

        if children_list:
            for i, (child_id, child_params) in enumerate(children_list):
                child_module = self.app.blocks.get(child_id)
                if not child_module:
                    tk.Label(
                        body_frame, text=f"\u26a0 Block '{child_id}' not found", bg=DARK_BG, fg="#ff5555", font=self._f("Consolas", 9)
                    ).pack(anchor="w", padx=6, pady=3)
                    continue
                child_widget = BlockWidget(
                    body_frame,
                    child_id,
                    child_module,
                    child_params if isinstance(child_params, dict) else dict(child_params),
                    i,
                    children_list,
                    self.app,
                )
                child_widget.pack(fill=tk.X, padx=6, pady=4)
        else:
            tk.Label(
                body_frame, text="(empty - click below to add a block)", bg=DARK_BG, fg="#555555", font=self._f("Segoe UI", 9, "italic")
            ).pack(anchor="w", padx=6, pady=8)

        tk.Button(
            body_outer,
            text="+ Add Block",
            bg="#3a3a3a",
            fg=DARK_FG,
            relief=tk.FLAT,
            cursor="hand2",
            font=self._f("Segoe UI", 9),
            command=lambda: self.app.open_block_chooser_dialog(children_list),
        ).pack(anchor="w", pady=(2, 0))

    def _delete(self):
        self.app.delete_block(self.index, self.container_list)

    def _edit(self):
        self.app.edit_block(self.index, self.container_list)

    def _move_up(self):
        self.app.move_block_up(self.index, self.container_list)

    def _move_down(self):
        self.app.move_block_down(self.index, self.container_list)

    def on_hover(self, event):
        outline = self.mark_color or "#ffffff" if block_look.colorful() else self.category_color
        self.configure(bg=self.hover_bg, highlightbackground=outline, highlightthickness=3)
        schedule = getattr(self.app, "schedule_block_hover", None)
        if schedule:
            schedule()

    def on_leave(self, event):
        self.configure(bg=self.body_bg, highlightbackground=self.idle_outline, highlightthickness=3)
        self.refresh_selection_border()
        schedule = getattr(self.app, "schedule_block_hover", None)
        if schedule and event is not None:
            schedule()  # the pointer may have left the window, where no motion event follows

    def refresh_selection_border(self):
        """Cyan outline while this block is the selected one."""
        self.sync_tools()
        selected = getattr(self.app, "is_block_selected", None)
        if self.mark_color:
            self.configure(highlightbackground=self.mark_color, highlightthickness=3)
        elif selected and selected(self.index, self.container_list):
            self.configure(highlightbackground="#00e5ff", highlightthickness=3)
        else:
            self.configure(highlightbackground=self.idle_outline, highlightthickness=3)


class EventRowWidget(BlockWidget):
    """One line of a UI window's Behaviour view: "When <widget> <event>", the
    function it runs, and that function's own blocks as an editable body. The
    body IS the function node's block list (not a copy), so everything the
    nested-body editing already does works on it. Never saved, never part of
    any code: it only draws what the tree and the linked node already say."""

    def __init__(self, parent, row, app):
        self.row = row
        handler = row["handler"]
        blocks = handler["blocks"] if handler and not row["is_window"] and isinstance(handler.get("blocks"), list) else None
        self.body_list = blocks
        module = {
            "display_name": f"When {row['widget']}",
            "category": "GUI",
            "is_container": blocks is not None,
            "params": [],
            "block_ui_description": {},
        }
        super().__init__(
            parent, "_event_row", module, {"_children": blocks if blocks is not None else []}, -1, blocks if blocks is not None else [], app
        )

    def create_widgets(self):
        row, app = self.row, self.app
        header = tk.Frame(self, bg=self.category_color, height=self._px(32))
        header.pack(fill=tk.X, padx=2, pady=2)
        header.pack_propagate(False)
        what = f"When {row['widget']}  \u00b7  {row['label']}"
        tk.Label(header, text=what, bg=self.category_color, fg="#000000", font=self._f("Segoe UI", 10, "bold"), anchor="w").pack(
            side=tk.LEFT, padx=(8, 12)
        )
        handler = row["handler"]
        if handler is None:
            note = "\u26a0 the function is missing"
        elif row["is_window"]:
            note = f"opens the window {handler['name']}"
        else:
            note = f"runs {handler['name']}"
        tk.Label(header, text=note, bg=self.category_color, fg="#222222", font=self._f("Segoe UI", 9), anchor="w").pack(side=tk.LEFT)
        if handler is not None:
            tk.Button(
                header,
                text="Open",
                relief=tk.FLAT,
                cursor="hand2",
                font=self._f("Segoe UI", 9),
                bg="#3a3a3a",
                fg=DARK_FG,
                command=lambda: app.open_node(row["handler_id"]),
            ).pack(side=tk.RIGHT, padx=4, pady=3)
        if self.body_list is not None:
            for w in (self, header):
                w.bind("<Button-1>", lambda e: app.set_behaviour_target(self.body_list), add="+")
            self._build_body()

    def refresh_selection_border(self):
        """Cyan while new blocks from the palette would go into this body."""
        target = getattr(self.app, "behaviour_target_list", lambda: None)()
        if self.body_list is not None and target is self.body_list:
            self.configure(highlightbackground="#00e5ff", highlightthickness=3)
        else:
            self.configure(highlightbackground=DARK_BORDER, highlightthickness=3)

    def on_hover(self, event):
        pass

    def on_leave(self, event):
        pass


class MultiLineEntry(tk.Frame):
    """A small text box for a parameter that holds several lines (an imported docstring or multi-line statement).
    Same .get() / .focus_set() contract as tk.Entry, so the editor's save needs no special case."""

    def __init__(self, parent, initial_value, **entry_kwargs):
        super().__init__(parent, bg=DARK_PANEL)
        lines = str(initial_value).count("\n") + 1
        kwargs = {k: v for k, v in entry_kwargs.items() if k != "relief"}
        self._text = tk.Text(self, height=min(12, max(3, lines)), wrap="none", undo=True, relief=tk.FLAT, **kwargs)
        self._text.pack(fill=tk.BOTH, expand=True, pady=(3, 0))
        self._text.insert("1.0", str(initial_value))

    def get(self):
        return self._text.get("1.0", "end-1c")

    def focus_set(self):
        self._text.focus_set()


class ExpressionSlot(tk.Frame):
    """
    Phase F: the widget used for an "expression"-typed param field,
    Python only (see edit_block_params, which decides whether to use
    this or a plain tk.Entry per param). Exposes .get()/.focus_set()
    matching tk.Entry's own contract, so on_save's blanket
    `{name: w.get() for name, w in param_widgets.items()}` in
    edit_block_params needs no changes at all to handle this widget
    alongside plain Entries - the same "duck typing over duplication"
    approach the project already uses for Node.blocks vs
    Project.blocks (see engine/model.py).

    On <FocusOut>, the typed text is run through
    engine.slot_match.try_match_expression(); a clean match swaps the
    Entry for a small "chip" showing the recognized func_call instead
    of raw text, with Edit/Revert-to-text actions. An unrecognized or
    still-incomplete parse (a normal state while someone is mid-typing)
    just leaves the field as an ordinary Entry - never an error.
    """

    def __init__(self, parent, initial_value, header_color, **entry_kwargs):
        super().__init__(parent, bg=DARK_PANEL)
        self._header_color = header_color
        self._entry_kwargs = entry_kwargs
        self._chip_value = None
        self._entry = None

        if isinstance(initial_value, dict) and "_nested_block" in initial_value:
            self._show_chip(initial_value)
        else:
            self._show_entry("" if initial_value is None else str(initial_value))

    def get(self):
        if self._chip_value is not None:
            return self._chip_value
        return self._entry.get()

    def focus_set(self):
        if self._entry is not None:
            self._entry.focus_set()
        else:
            super().focus_set()

    def _clear(self):
        for child in self.winfo_children():
            child.destroy()

    def _show_entry(self, text):
        self._clear()
        self._chip_value = None
        self._entry = tk.Entry(self, **self._entry_kwargs)
        self._entry.pack(fill=tk.X, pady=(3, 0), ipady=4)
        self._entry.insert(0, text)
        self._entry.bind("<FocusOut>", self._on_focus_out)

    def _on_focus_out(self, event=None):
        try:
            from engine.slot_match import try_match_expression
        except ImportError:  # tree-sitter not installed: keep the text as typed
            return
        match = try_match_expression(self._entry.get(), lang="python")
        if match:
            self._show_chip(match)

    @staticmethod
    def _preview_text(chip_value):
        p = chip_value.get("_nested_params", {})
        return f"{p.get('name', '')}({p.get('args', '')})"

    def _show_chip(self, chip_value):
        self._clear()
        self._entry = None
        self._chip_value = chip_value

        chip = tk.Frame(self, bg=DARK_BG, highlightthickness=1, highlightbackground=self._header_color)
        chip.pack(fill=tk.X, pady=(3, 0))

        tk.Label(chip, text="\u25c9 Call Function", bg=DARK_BG, fg=self._header_color, font=("Segoe UI", 9, "bold")).pack(
            side=tk.LEFT, padx=(8, 4), pady=6
        )
        tk.Label(chip, text=self._preview_text(chip_value), bg=DARK_BG, fg=DARK_FG, font=("Consolas", 9)).pack(side=tk.LEFT, padx=4, pady=6)

        ttk.Button(chip, text="Edit", width=5, command=self._edit_chip).pack(side=tk.RIGHT, padx=(0, 4), pady=4)
        ttk.Button(chip, text="\u21a9 Text", width=6, command=self._revert_to_text).pack(side=tk.RIGHT, padx=4, pady=4)

    def _edit_chip(self):
        """A small two-field dialog for the nested call's name/args -
        deliberately not a recursive call into edit_block_params
        itself: func_call only has two fields, so a second dialog with
        the parent's full header/description/nickname chrome would be
        far more UI than the content warrants."""
        p = dict(self._chip_value.get("_nested_params", {}))
        win = tk.Toplevel(self)
        win.title("Edit Function Call")
        win.configure(bg=DARK_PANEL)
        win.transient(self.winfo_toplevel())
        safe_grab_set(win)

        tk.Label(win, text="Function name:", bg=DARK_PANEL, fg=DARK_FG).pack(anchor="w", padx=12, pady=(12, 0))
        name_entry = tk.Entry(win, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG)
        name_entry.pack(fill=tk.X, padx=12)
        name_entry.insert(0, p.get("name", ""))

        tk.Label(win, text="Arguments:", bg=DARK_PANEL, fg=DARK_FG).pack(anchor="w", padx=12, pady=(8, 0))
        args_entry = tk.Entry(win, bg=DARK_BG, fg=DARK_FG, insertbackground=DARK_FG)
        args_entry.pack(fill=tk.X, padx=12)
        args_entry.insert(0, p.get("args", ""))

        def save():
            self._show_chip(
                {
                    "_nested_block": "func_call",
                    "_nested_params": {"name": name_entry.get(), "args": args_entry.get()},
                }
            )
            win.destroy()

        btns = tk.Frame(win, bg=DARK_PANEL)
        btns.pack(fill=tk.X, padx=12, pady=12)
        ttk.Button(btns, text="Save", command=save).pack(side=tk.LEFT)
        ttk.Button(btns, text="Cancel", command=win.destroy).pack(side=tk.LEFT, padx=(6, 0))
        name_entry.focus_set()

    def _revert_to_text(self):
        self._show_entry(self._preview_text(self._chip_value))
